"""Fixtures. All content created here is TEST DATA ONLY (clearly fake), never shipped to users."""
import json
import struct
import wave

import pytest

from teacher_portal.core import media
from teacher_portal.database import schema
from teacher_portal.database.repo import Repository


@pytest.fixture
def repo():
    conn = schema.connect(":memory:")
    schema.migrate(conn)
    return Repository(conn)


@pytest.fixture
def media_root(tmp_path):
    root = tmp_path / "media"
    root.mkdir()
    return root


def make_wav(path, seconds=0.2, rate=16000, channels=1):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(struct.pack("<h", 1000) * int(rate * seconds) * channels)
    return path


def make_jpeg(path, size=(64, 48)):
    from PIL import Image
    Image.new("RGB", size, (200, 30, 30)).save(path, "JPEG")
    return path


@pytest.fixture
def wav(tmp_path):
    return make_wav(tmp_path / "t.wav")


@pytest.fixture
def jpg(tmp_path):
    return make_jpeg(tmp_path / "t.jpg")


@pytest.fixture
def populated(repo, media_root, wav, jpg):
    """1 student, 1 module, 2 exercises (one with image+audio)."""
    sid = repo.add_student("TEST Student", 2, "2A", "123")
    mid = repo.add_module("mathematics", 2, "TEST Module")
    audio = media.import_media(repo, media_root, wav)
    image = media.import_media(repo, media_root, jpg)
    e1 = repo.save_exercise(exercise_id=None, module_id=mid, title="TEST 1", question="TEST 1+1 ?",
                            options=[{"text": "1"}, {"text": "2", "audio": audio}, {"text": "3"}],
                            correct_answer=1, points=5, explanation="TEST", image_path=image, question_audio=audio)
    e2 = repo.save_exercise(exercise_id=None, module_id=mid, title="TEST 2", question="TEST 2+2 ?",
                            options=[{"text": "4"}, {"text": "5"}], correct_answer=0, points=3)
    return {"repo": repo, "sid": sid, "mid": mid, "e1": e1, "e2": e2, "media_root": media_root}


def result_line(sid, ex, mod, sel, correct, pts, rid="RES-AAAAAAAA-00000001-0001", attempt=1, device="BOX-00000001"):
    return json.dumps({"schema_version": 1, "result_id": rid, "device_id": device, "student_id": sid,
                       "exercise_id": ex, "module_id": mod, "selected_answer": sel, "correct_answer": correct,
                       "score": pts if sel == correct else 0, "max_points": pts, "attempt": attempt,
                       "completed_at": "2026-11-03T09:30:00+00:00"})
