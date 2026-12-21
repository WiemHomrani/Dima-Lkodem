"""Portal-side synchronization client. Talks to any transport exposing request(type, payload)->(type, payload)."""
import hashlib
import json
import struct
import time
from pathlib import Path

from teacher_portal.core import protocol as P
from teacher_portal.core.packager import validate_package
from teacher_portal.core.results_import import import_results_text

CHUNK_SIZE = 4096
SERIAL_STARTUP_DELAY_SECONDS = 2.0


class SyncError(Exception):
    pass


class FrameTransport:
    """Adapter: any object with exchange(frame_bytes)->frame_bytes becomes a request/response transport."""

    def __init__(self, link):
        self.link, self.seq = link, 0

    def request(self, msg_type, payload=b""):
        self.seq = (self.seq + 1) & 0xFFFF
        reply = self.link.exchange(P.encode_frame(msg_type, self.seq, payload))
        rtype, rseq, rpayload = P.decode_frame(reply)
        if rseq != self.seq:
            raise P.ProtocolError(P.E_BAD_FRAME, "sequence mismatch")
        if rtype == P.ERROR:
            info = P.jload(rpayload)
            raise P.ProtocolError(info.get("code", "UNKNOWN"), info.get("message", ""))
        return rtype, rpayload

    def close(self):
        close = getattr(self.link, "close", None)
        if close:
            close()


class SerialLink:
    """Real USB CDC link via pyserial. NOT TESTED on hardware: needs the physical box and final firmware."""

    def __init__(self, port, timeout=5.0):
        import serial  # lazy import so the portal runs without pyserial
        self.ser = serial.Serial(port, 115200, timeout=timeout)
        time.sleep(SERIAL_STARTUP_DELAY_SECONDS)
        self.ser.reset_input_buffer()

    def _read_exact(self, size, deadline):
        data = bytearray()
        while len(data) < size and time.monotonic() < deadline:
            chunk = self.ser.read(size - len(data))
            if not chunk:
                break
            data.extend(chunk)
        if len(data) != size:
            raise P.ProtocolError(P.E_BAD_FRAME, "timeout waiting for complete reply")
        return bytes(data)

    def _read_reply_frame(self):
        timeout = self.ser.timeout if self.ser.timeout is not None else 5.0
        deadline = time.monotonic() + timeout
        matched = 0
        while matched < len(P.MAGIC):
            if time.monotonic() >= deadline:
                raise P.ProtocolError(P.E_BAD_FRAME, "timeout waiting for reply")
            byte = self.ser.read(1)
            if not byte:
                raise P.ProtocolError(P.E_BAD_FRAME, "timeout waiting for reply")
            if byte[0] == P.MAGIC[matched]:
                matched += 1
            else:
                matched = 1 if byte[0] == P.MAGIC[0] else 0

        header = P.MAGIC + self._read_exact(P.HEADER.size - len(P.MAGIC), deadline)
        magic, _msg_type, _sequence, length = P.HEADER.unpack(header)
        if magic != P.MAGIC or length > P.MAX_PAYLOAD:
            raise P.ProtocolError(P.E_BAD_FRAME, "bad reply header or payload length")
        return header + self._read_exact(length + 4, deadline)

    def exchange(self, frame: bytes) -> bytes:
        self.ser.write(frame)
        return self._read_reply_frame()

    def close(self):
        self.ser.close()


class SyncClient:
    def __init__(self, transport, repo, transport_name="usb-cdc"):
        self.t, self.repo, self.name = transport, repo, transport_name
        self.device = None
        self.handshake_attempted = False

    def hello(self) -> dict:
        self.handshake_attempted = True
        msg_type, payload = self.t.request(
            P.HELLO, P.jdump({"protocol": P.PROTOCOL_VERSION, "client": "teacher_portal"})
        )
        if msg_type != P.HELLO_OK:
            raise SyncError(f"unexpected response to HELLO: {msg_type:#x}")
        info = P.jload(payload)
        if info.get("protocol") != P.PROTOCOL_VERSION:
            raise SyncError(f"incompatible protocol version {info.get('protocol')}")
        self.device = info
        self.repo.touch_device(info["device_id"], info.get("firmware", ""))
        return info

    def close(self):
        close = getattr(self.t, "close", None)
        if close:
            close()

    def send_package(self, pkg_dir, progress_callback=None) -> None:
        """Send a validated package; progress callbacks receive phase, bytes sent, total bytes, and path."""
        pkg = Path(pkg_dir)
        problems = validate_package(pkg)
        if problems:
            raise SyncError("package is invalid, nothing was sent: " + "; ".join(problems[:3]))
        manifest = json.loads((pkg / "manifest.json").read_text(encoding="utf-8"))
        total_bytes = sum(f["size"] for f in manifest["files"])
        if progress_callback:
            progress_callback("connecting", 0, total_bytes, "")
        info = self.hello()
        dev_id = info["device_id"]
        active = info.get("active_package")
        if active and active["package_id"] == manifest["package_id"] and active["package_version"] >= manifest["package_version"]:
            self.repo.log_sync("to_box", self.name, "skipped", dev_id, "device already has this version or newer")
            raise SyncError("device already has this package version or a newer one")
        try:
            self.t.request(P.PKG_BEGIN, P.jdump({"manifest": manifest}))
            transferred = 0
            if progress_callback:
                progress_callback("sending", transferred, total_bytes, "")
            for f in manifest["files"]:
                self.t.request(P.FILE_BEGIN, P.jdump({"path": f["path"], "size": f["size"], "sha256": f["sha256"]}))
                file_size = 0
                file_hash = hashlib.sha256()
                with (pkg / f["path"]).open("rb") as source:
                    while True:
                        chunk = source.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        self.t.request(P.CHUNK, struct.pack(">I", file_size) + chunk)
                        file_hash.update(chunk)
                        file_size += len(chunk)
                        transferred += len(chunk)
                        if progress_callback:
                            progress_callback("sending", transferred, total_bytes, f["path"])
                if file_size != f["size"] or file_hash.hexdigest() != f["sha256"]:
                    raise SyncError(f"package file changed during transfer: {f['path']}")
                self.t.request(P.FILE_END, P.jdump({"path": f["path"]}))
            if progress_callback:
                progress_callback("verifying", total_bytes, total_bytes, "")
            self.t.request(P.PKG_COMMIT)
            after = self.hello().get("active_package") or {}
            if (after.get("package_id"), after.get("package_version")) != (manifest["package_id"], manifest["package_version"]):
                raise SyncError("device did not report the new package as active after commit")
            if progress_callback:
                progress_callback("complete", total_bytes, total_bytes, "")
        except Exception as e:
            try:
                self.t.request(P.PKG_ABORT)
            except Exception:
                pass  # link may be gone; the box discards staging data on its own at next boot
            self.repo.log_sync("to_box", self.name, "failed", dev_id, str(e))
            raise
        self.repo.log_sync("to_box", self.name, "ok", dev_id,
                           f"{manifest['package_id']} v{manifest['package_version']}, {len(manifest['files'])} files")

    def pull_results(self):
        info = self.hello()
        dev_id = info["device_id"]
        buf, offset = bytearray(), 0
        try:
            while True:
                _, payload = self.t.request(P.RESULTS_PULL, P.jdump({"offset": offset}))
                eof, chunk = payload[0], payload[1:]
                buf += chunk
                offset += len(chunk)
                if eof:
                    break
            report = import_results_text(self.repo, buf.decode("utf-8"))
            if not report.ok:
                self.repo.log_sync("from_box", self.name, "rejected", dev_id, f"{len(report.rejected)} invalid lines")
                return report
            self.t.request(P.RESULTS_ACK, P.jdump({"offset": offset}))
        except Exception as e:
            self.repo.log_sync("from_box", self.name, "failed", dev_id, str(e))
            raise
        self.repo.log_sync("from_box", self.name, "ok", dev_id,
                           f"{report.imported} imported, {report.duplicates} duplicates")
        return report

    def select_student(self, student_id: str) -> None:
        """Assign subsequent box results to a student present in the active package roster."""
        if (not isinstance(student_id, str) or len(student_id) != 12 or
                not student_id.startswith("STU-") or
                any(char not in "0123456789ABCDEF" for char in student_id[4:])):
            raise SyncError("invalid student ID")
        if not self.device:
            self.hello()
        dev_id = self.device["device_id"]
        try:
            msg_type, _ = self.t.request(P.STUDENT_SELECT, P.jdump({"student_id": student_id}))
            if msg_type != P.ACK:
                raise SyncError(f"unexpected response to STUDENT_SELECT: {msg_type:#x}")
        except Exception as exc:
            self.repo.log_sync("to_box", self.name, "failed", dev_id,
                               f"student {student_id}: {exc}")
            raise
        self.repo.log_sync("to_box", self.name, "ok", dev_id, f"student {student_id} assigned")
