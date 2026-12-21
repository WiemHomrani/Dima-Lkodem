"""Host-side SIMULATION of the box's sync behaviour (replacement, verified commit, results export).

This is NOT firmware and says nothing about real USB behaviour; it exists to test the protocol logic
and the interrupted-transfer guarantees before the prototype is available.
"""
import hashlib
import json
import struct

from teacher_portal.core import protocol as P


class SimulatedBox:
    def __init__(self, device_id="BOX-00000001", free_bytes=10**9, results_log=b"", flash_available=True):
        self.device_id, self.free_bytes = device_id, free_bytes
        self.flash_available = flash_available
        self.active = None            # {"manifest":..., "files": {path: bytes}}  -> the working content
        self.staging = None           # in-progress package, never visible to students
        self.results_log = bytearray(results_log)
        self.exported_offset = 0
        self.selected_student = None
        self.drop_after_requests = None   # fault injection: raise ConnectionError after N requests
        self._count = 0

    # link interface used by FrameTransport
    def exchange(self, frame: bytes) -> bytes:
        self._count += 1
        if self.drop_after_requests is not None and self._count > self.drop_after_requests:
            raise ConnectionError("cable unplugged (simulated)")
        try:
            mtype, seq, payload = P.decode_frame(frame)
        except P.ProtocolError as e:
            return P.encode_frame(P.ERROR, 0, P.jdump({"code": e.code, "message": str(e)}))
        try:
            rtype, rpayload = self._handle(mtype, payload)
        except P.ProtocolError as e:
            rtype, rpayload = P.ERROR, P.jdump({"code": e.code, "message": str(e)})
        return P.encode_frame(rtype, seq, rpayload)

    def _handle(self, mtype, payload):
        if mtype == P.HELLO:
            act = None
            if self.active:
                m = self.active["manifest"]
                act = {"package_id": m["package_id"], "package_version": m["package_version"]}
            return P.HELLO_OK, P.jdump({"protocol": P.PROTOCOL_VERSION, "device_id": self.device_id,
                                        "firmware": "sim-0", "active_package": act, "free_bytes": self.free_bytes})
        if mtype == P.PKG_BEGIN:
            if not self.flash_available:
                raise P.ProtocolError(P.E_UNSUPPORTED, "ESP32 flash storage unavailable")
            manifest = P.jload(payload)["manifest"]
            if manifest.get("min_reader_version", 1) > 1:
                raise P.ProtocolError(P.E_VERSION, "package needs a newer reader")
            self.active = None
            self.selected_student = None
            self.staging = None
            if sum(f["size"] for f in manifest["files"]) > self.free_bytes:
                raise P.ProtocolError(P.E_SPACE, "not enough free space")
            self.staging = {"manifest": manifest, "files": {}, "current": None}
            return P.ACK, b""
        if mtype == P.FILE_BEGIN:
            st = self._need_staging()
            info = P.jload(payload)
            st["current"] = {"info": info, "data": bytearray()}
            return P.ACK, b""
        if mtype == P.CHUNK:
            cur = self._need_staging()["current"]
            if cur is None:
                raise P.ProtocolError(P.E_STATE, "chunk without file")
            (off,) = struct.unpack(">I", payload[:4])
            if off != len(cur["data"]):
                raise P.ProtocolError(P.E_STATE, "unexpected chunk offset")
            cur["data"] += payload[4:]
            return P.ACK, b""
        if mtype == P.FILE_END:
            st = self._need_staging()
            cur = st["current"]
            if cur is None:
                raise P.ProtocolError(P.E_STATE, "no file in progress")
            info, data = cur["info"], bytes(cur["data"])
            if len(data) != info["size"] or hashlib.sha256(data).hexdigest() != info["sha256"]:
                st["current"] = None
                raise P.ProtocolError(P.E_HASH, info["path"])
            st["files"][info["path"]] = data
            st["current"] = None
            return P.ACK, b""
        if mtype == P.PKG_COMMIT:
            st = self._need_staging()
            if {f["path"] for f in st["manifest"]["files"]} != set(st["files"]):
                raise P.ProtocolError(P.E_INCOMPLETE, "files missing")
            # real firmware: fsync, then write the CRC-protected active-slot pointer as the single commit point
            self.active = {"manifest": st["manifest"], "files": st["files"]}
            self.staging = None
            self.selected_student = None
            return P.ACK, b""
        if mtype == P.PKG_ABORT:
            self.staging = None
            return P.ACK, b""
        if mtype == P.STUDENT_SELECT:
            if self.active is None or "roster.json" not in self.active["files"]:
                raise P.ProtocolError(P.E_STATE, "no active student roster")
            student_id = P.jload(payload).get("student_id")
            roster = json.loads(self.active["files"]["roster.json"])
            if not any(student.get("student_id") == student_id for student in roster.get("students", [])):
                raise P.ProtocolError(P.E_STATE, "student is not present in the active roster")
            self.selected_student = student_id
            return P.ACK, b""
        if mtype == P.RESULTS_PULL:
            offset = P.jload(payload)["offset"]
            pending = len(self.results_log) - self.exported_offset
            if offset > pending:
                raise P.ProtocolError(P.E_STATE, "RESULTS_PULL offset is past end of results")
            chunk = bytes(self.results_log[self.exported_offset + offset:self.exported_offset + offset + 4000])
            eof = self.exported_offset + offset + len(chunk) >= len(self.results_log)
            return P.RESULTS_DATA, bytes([1 if eof else 0]) + chunk
        if mtype == P.RESULTS_ACK:
            offset = P.jload(payload)["offset"]
            if offset > len(self.results_log) - self.exported_offset:
                raise P.ProtocolError(P.E_STATE, "RESULTS_ACK offset is past end of results")
            self.exported_offset += offset
            if self.exported_offset == len(self.results_log):
                self.results_log.clear()
                self.exported_offset = 0
            return P.ACK, b""
        raise P.ProtocolError(P.E_UNSUPPORTED, hex(mtype))

    def _need_staging(self):
        if self.staging is None:
            raise P.ProtocolError(P.E_STATE, "no package in progress")
        return self.staging

    def power_cycle(self):
        """Staging data never survives a reboot; active content does."""
        self.staging = None
