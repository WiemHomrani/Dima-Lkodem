"""Media validation/import. Box formats: WAV 16-bit mono PCM 16 kHz, baseline JPEG <= 480x320."""
import hashlib
import shutil
import struct
import subprocess
import wave
from pathlib import Path

MAX_AUDIO_BYTES = 4 * 1024 * 1024   # ~2 min at 16 kHz mono 16-bit; adjustable after hardware validation
MAX_IMAGE_BYTES = 200 * 1024
MAX_TEXT_BITMAP_BYTES = 256 * 1024
MAX_W, MAX_H = 480, 320
AUDIO_RATE = 16000


class MediaError(ValueError):
    pass


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def validate_wav(path) -> None:
    p = Path(path)
    if p.stat().st_size > MAX_AUDIO_BYTES:
        raise MediaError(f"audio larger than {MAX_AUDIO_BYTES} bytes")
    try:
        with wave.open(str(p), "rb") as w:
            if w.getcomptype() != "NONE":
                raise MediaError("WAV must be uncompressed PCM")
            if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != AUDIO_RATE:
                raise MediaError("WAV must be 16-bit mono 16000 Hz")
            if w.getnframes() == 0:
                raise MediaError("WAV is empty")
    except (wave.Error, EOFError) as e:
        raise MediaError(f"invalid WAV: {e}") from e


def jpeg_size(path):
    """Return (width, height) of a baseline JPEG; raises MediaError otherwise (progressive is rejected)."""
    data = Path(path).read_bytes()
    if data[:2] != b"\xff\xd8":
        raise MediaError("not a JPEG file")
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker == 0xC2:
            raise MediaError("progressive JPEG is not supported")
        if marker == 0xC0:
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 + seg_len
    raise MediaError("JPEG dimensions not found")


def validate_jpeg(path) -> None:
    if Path(path).stat().st_size > MAX_IMAGE_BYTES:
        raise MediaError(f"image larger than {MAX_IMAGE_BYTES} bytes")
    w, h = jpeg_size(path)
    if w > MAX_W or h > MAX_H:
        raise MediaError(f"image {w}x{h} exceeds {MAX_W}x{MAX_H}")


def validate_text_bitmap(path) -> set[int]:
    p = Path(path)
    size = p.stat().st_size
    if size > MAX_TEXT_BITMAP_BYTES:
        raise MediaError(f"text bitmap larger than {MAX_TEXT_BITMAP_BYTES} bytes")
    data = p.read_bytes()
    offsets = set()
    offset = 0
    while offset < len(data):
        if len(data) - offset < 8 or data[offset:offset + 4] != b"DAR1":
            raise MediaError("invalid Arabic text bitmap header")
        width, height = struct.unpack("<HH", data[offset + 4:offset + 8])
        if width == 0 or height == 0 or width > MAX_W or height > MAX_H:
            raise MediaError("Arabic text bitmap dimensions are invalid")
        row_bytes = (width + 1) // 2
        bitmap_size = 8 + height * row_bytes
        if offset + bitmap_size > len(data):
            raise MediaError("Arabic text bitmap pixel data has an invalid size")
        if width % 2:
            for row in range(height):
                padding_index = offset + 8 + row * row_bytes + width // 2
                if data[padding_index] & 0x0F:
                    raise MediaError("Arabic text bitmap has invalid row padding")
        offsets.add(offset)
        offset += bitmap_size
    if not offsets:
        raise MediaError("Arabic text bitmap file is empty")
    return offsets


def kind_of(path) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".wav":
        return "audio"
    if ext in (".jpg", ".jpeg"):
        return "image"
    raise MediaError(f"unsupported media type: {ext}")


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def convert_audio_with_ffmpeg(src, dst) -> None:
    """Optional helper: needs an ffmpeg binary on PATH (offline). Not exercised by the automated tests."""
    if not ffmpeg_available():
        raise MediaError("ffmpeg not found")
    r = subprocess.run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", str(AUDIO_RATE),
                        "-sample_fmt", "s16", str(dst)], capture_output=True)
    if r.returncode != 0:
        raise MediaError("ffmpeg conversion failed")


def import_media(repo, media_root, src) -> str:
    """Validate and copy a file into the portal media store. Returns a safe relative path (e.g. audio/ab12cd34ef.wav)."""
    src = Path(src)
    kind = kind_of(src)
    (validate_wav if kind == "audio" else validate_jpeg)(src)
    digest = sha256_file(src)
    ext = ".wav" if kind == "audio" else ".jpg"
    rel = f"{kind}/{digest[:16]}{ext}"
    dst = Path(media_root) / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copyfile(src, dst)
    repo.register_media(rel, kind, dst.stat().st_size, digest)
    return rel
