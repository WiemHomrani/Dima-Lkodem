"""USB CDC framing and message types, protocol v1 (spec: shared/protocols/USB_PROTOCOL.md)."""
import json
import struct
import zlib

PROTOCOL_VERSION = 1
MAGIC = b"\xD1\xA1"
MAX_PAYLOAD = 16 * 1024
HEADER = struct.Struct(">2sBHI")  # magic, type, seq, payload length

HELLO, PKG_BEGIN, FILE_BEGIN, CHUNK, FILE_END, PKG_COMMIT, PKG_ABORT = 0x01, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15
RESULTS_PULL, RESULTS_ACK = 0x20, 0x21
STUDENT_SELECT = 0x22
HELLO_OK, ACK, RESULTS_DATA, ERROR = 0x81, 0x80, 0xA0, 0xFF

E_BAD_FRAME, E_VERSION, E_SPACE, E_HASH, E_STATE, E_INCOMPLETE, E_UNSUPPORTED = (
    "BAD_FRAME", "VERSION", "NO_SPACE", "HASH_MISMATCH", "BAD_STATE", "INCOMPLETE", "UNSUPPORTED")


class ProtocolError(Exception):
    def __init__(self, code, message=""):
        self.code = code
        super().__init__(f"{code}: {message}")


def encode_frame(msg_type: int, seq: int, payload: bytes = b"") -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ProtocolError(E_BAD_FRAME, "payload too large")
    body = HEADER.pack(MAGIC, msg_type, seq & 0xFFFF, len(payload)) + payload
    return body + struct.pack(">I", zlib.crc32(body[2:]) & 0xFFFFFFFF)


def decode_frame(data: bytes):
    """Return (msg_type, seq, payload). Raises ProtocolError(BAD_FRAME) on any corruption."""
    if len(data) < HEADER.size + 4:
        raise ProtocolError(E_BAD_FRAME, "too short")
    magic, mtype, seq, length = HEADER.unpack_from(data)
    if magic != MAGIC or length > MAX_PAYLOAD or len(data) != HEADER.size + length + 4:
        raise ProtocolError(E_BAD_FRAME, "bad header or length")
    body, (crc,) = data[:-4], struct.unpack(">I", data[-4:])
    if zlib.crc32(body[2:]) & 0xFFFFFFFF != crc:
        raise ProtocolError(E_BAD_FRAME, "crc mismatch")
    return mtype, seq, data[HEADER.size:-4]


def jdump(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def jload(data: bytes):
    return json.loads(data.decode("utf-8"))
