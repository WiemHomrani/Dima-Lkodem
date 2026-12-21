import json
import shutil
from pathlib import Path

import pytest

from teacher_portal.core import media, packager
from teacher_portal.tests.conftest import make_jpeg, make_wav


def test_wav_validation(tmp_path):
    media.validate_wav(make_wav(tmp_path / "ok.wav"))
    with pytest.raises(media.MediaError):
        media.validate_wav(make_wav(tmp_path / "st.wav", channels=2))
    with pytest.raises(media.MediaError):
        media.validate_wav(make_wav(tmp_path / "r.wav", rate=44100))
    (tmp_path / "junk.wav").write_bytes(b"not a wav")
    with pytest.raises(media.MediaError):
        media.validate_wav(tmp_path / "junk.wav")


def test_wav_too_large(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "MAX_AUDIO_BYTES", 100)
    with pytest.raises(media.MediaError):
        media.validate_wav(make_wav(tmp_path / "big.wav"))


def test_jpeg_validation(tmp_path):
    media.validate_jpeg(make_jpeg(tmp_path / "ok.jpg", (480, 320)))
    with pytest.raises(media.MediaError):
        media.validate_jpeg(make_jpeg(tmp_path / "big.jpg", (800, 600)))
    (tmp_path / "x.jpg").write_bytes(b"GIF89a")
    with pytest.raises(media.MediaError):
        media.validate_jpeg(tmp_path / "x.jpg")


def test_progressive_jpeg_rejected(tmp_path):
    from PIL import Image
    p = tmp_path / "p.jpg"
    Image.new("RGB", (64, 64)).save(p, "JPEG", progressive=True)
    with pytest.raises(media.MediaError):
        media.validate_jpeg(p)


def test_import_media_dedupes_and_registers(repo, media_root, wav):
    a = media.import_media(repo, media_root, wav)
    b = media.import_media(repo, media_root, wav)
    assert a == b and a.startswith("audio/") and (media_root / a).exists()
    assert repo.conn.execute("SELECT COUNT(*) FROM media_assets").fetchone()[0] == 1


def test_unsupported_media_type(tmp_path):
    (tmp_path / "a.mp3").write_bytes(b"x")
    with pytest.raises(media.MediaError):
        media.kind_of(tmp_path / "a.mp3")


def build(populated, tmp_path, name="pkg"):
    return packager.build_package(populated["repo"], populated["media_root"], tmp_path / name)


def test_build_degraded_package_omits_missing_media_and_writes_report(populated, tmp_path):
    ex, _ = populated["repo"].get_exercise(populated["e1"])
    missing_rel = ex["image_path"]
    (populated["media_root"] / missing_rel).unlink()
    manifest = packager.build_package(
        populated["repo"],
        populated["media_root"],
        tmp_path / "degraded_pkg",
        allow_missing_media=True,
        warnings_path=tmp_path / "warnings.json",
    )
    pkg = tmp_path / "degraded_pkg"
    doc = json.loads((pkg / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    exercise = doc["exercises"][0]
    assert "image" not in exercise
    assert exercise["question_audio"]
    assert not any(f["path"] == f"content/media/{missing_rel}" for f in manifest["files"])
    report = json.loads((tmp_path / "warnings.json").read_text(encoding="utf-8"))
    warn = report["warnings"][0]
    assert warn["module_id"] == ex["module_id"]
    assert warn["exercise_id"] == ex["exercise_id"]
    assert warn["media_type"] == "image"
    assert warn["expected_path"] == missing_rel
    assert warn["status"] == "missing"
    assert packager.validate_package(pkg) == []


def test_degraded_export_keeps_source_database_unchanged(populated, tmp_path):
    ex, _ = populated["repo"].get_exercise(populated["e1"])
    missing_rel = ex["image_path"]
    (populated["media_root"] / missing_rel).unlink()
    packager.build_package(
        populated["repo"],
        populated["media_root"],
        tmp_path / "degraded_pkg2",
        allow_missing_media=True,
    )
    ex_after, _ = populated["repo"].get_exercise(populated["e1"])
    assert ex_after["image_path"] == missing_rel


def test_build_and_validate_package(populated, tmp_path):
    manifest = build(populated, tmp_path)
    assert manifest["package_version"] == 1 and manifest["modules"][0]["module_id"] == populated["mid"]
    assert packager.validate_package(tmp_path / "pkg") == []
    kinds = {f["kind"] for f in manifest["files"]}
    assert kinds == {"module", "roster", "audio", "image", "text_bitmap"}
    doc = json.loads((tmp_path / "pkg" / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    assert all(not p.startswith(("http", "/")) for p in
               [doc["exercises"][0]["image"], doc["exercises"][0]["question_audio"]])


def test_text_only_exercise_exports_without_media(repo, media_root, tmp_path):
    module_id = repo.add_module("mathematics", 2, "TEST Text Only")
    exercise_id = repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST No Media", question="What is 2 + 2?",
        options=[{"text": "3"}, {"text": "4"}], correct_answer=1, points=2, explanation="Add two and two.",
    )

    manifest = packager.build_package(repo, media_root, tmp_path / "text_only", module_ids=[module_id])

    package = tmp_path / "text_only"
    module_doc = json.loads((package / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    assert [exercise["exercise_id"] for exercise in module_doc["exercises"]] == [exercise_id]
    assert "image" not in module_doc["exercises"][0]
    assert "question_audio" not in module_doc["exercises"][0]
    assert {file["kind"] for file in manifest["files"]} == {"module", "roster", "text_bitmap"}
    assert not (package / "content" / "media").exists()
    assert packager.validate_package(package) == []


@pytest.mark.parametrize("media_type", ["image", "audio"])
def test_exercise_exports_selected_media(repo, media_root, tmp_path, media_type, wav, jpg):
    module_id = repo.add_module("mathematics", 2, f"TEST {media_type}")
    media_path = media.import_media(repo, media_root, jpg if media_type == "image" else wav)
    media_field = "image_path" if media_type == "image" else "question_audio"
    exercise_id = repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST Media", question="Select the answer.",
        options=[{"text": "A"}, {"text": "B"}], correct_answer=0, points=1, **{media_field: media_path},
    )

    manifest = packager.build_package(repo, media_root, tmp_path / f"{media_type}_only", module_ids=[module_id])

    package = tmp_path / f"{media_type}_only"
    module_doc = json.loads((package / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    exercise = module_doc["exercises"][0]
    exported_field = "image" if media_type == "image" else "question_audio"
    assert exercise["exercise_id"] == exercise_id
    assert exercise[exported_field] == f"content/media/{media_path}"
    assert {file["kind"] for file in manifest["files"]} == {
        "module", "roster", media_type, "text_bitmap"
    }
    assert packager.validate_package(package) == []


def test_package_can_mix_text_only_and_media_exercises(repo, media_root, tmp_path, wav, jpg):
    module_id = repo.add_module("science", 3, "TEST Mixed Media")
    text_only_id = repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST Text", question="Text question?",
        options=[{"text": "A"}, {"text": "B"}], correct_answer=0, points=1,
    )
    image_path = media.import_media(repo, media_root, jpg)
    image_id = repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST Image", question="Image question?",
        options=[{"text": "A"}, {"text": "B"}], correct_answer=0, points=1, image_path=image_path,
    )
    audio_path = media.import_media(repo, media_root, wav)
    audio_id = repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST Audio", question="Audio question?",
        options=[{"text": "A"}, {"text": "B"}], correct_answer=0, points=1, question_audio=audio_path,
    )

    manifest = packager.build_package(repo, media_root, tmp_path / "mixed_media", module_ids=[module_id])

    package = tmp_path / "mixed_media"
    module_doc = json.loads((package / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    exercises = module_doc["exercises"]
    assert [exercise["exercise_id"] for exercise in exercises] == [text_only_id, image_id, audio_id]
    assert "image" not in exercises[0] and "question_audio" not in exercises[0]
    assert exercises[1]["image"] == f"content/media/{image_path}"
    assert exercises[2]["question_audio"] == f"content/media/{audio_path}"
    assert {file["kind"] for file in manifest["files"]} == {
        "module", "roster", "image", "audio", "text_bitmap"
    }
    assert packager.validate_package(package) == []


def test_arabic_module_exports_valid_text_bitmaps(repo, media_root, tmp_path):
    module_id = repo.add_module("mathematics", 2, "الجمع والطرح")
    exercise_id = repo.save_exercise(
        exercise_id=None,
        module_id=module_id,
        title="جمع بسيط",
        question="احسب: 24 + 13 = ؟",
        options=[{"text": "37"}, {"text": "36"}],
        correct_answer=0,
        points=1,
    )

    manifest = packager.build_package(
        repo, media_root, tmp_path / "arabic_package", module_ids=[module_id]
    )

    package = tmp_path / "arabic_package"
    module_doc = json.loads(
        (package / manifest["modules"][0]["path"]).read_text(encoding="utf-8")
    )
    exercise = module_doc["exercises"][0]
    bitmap_refs = [
        module_doc["arabic_render"]["title"],
        exercise["arabic_render"]["question"],
        *exercise["arabic_render"]["options"],
    ]
    bitmap_paths = {ref["file"] for ref in bitmap_refs}
    assert all((package / path).is_file() for path in bitmap_paths)
    assert len(bitmap_paths) == 1
    assert len({ref["offset"] for ref in bitmap_refs}) == len(bitmap_refs)
    assert all(
        file["kind"] == "text_bitmap"
        for file in manifest["files"]
        if file["path"] in bitmap_paths
    )
    assert len(json.dumps(
        {"manifest": manifest}, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")) <= 16 * 1024
    assert packager.validate_package(package) == []


def test_text_bitmap_validator_rejects_bad_dimensions(tmp_path):
    path = tmp_path / "bad.abm"
    path.write_bytes(b"DAR1\xff\xff\x01\x00")
    with pytest.raises(media.MediaError, match="dimensions"):
        media.validate_text_bitmap(path)


def test_media_path_with_spaces_is_resolved_and_copied(repo, media_root, tmp_path):
    module_id = repo.add_module("arabic", 2, "TEST Arabic Images")
    media_rel = "images/english media/arabic photo.jpg"
    source = media_root / Path(media_rel)
    source.parent.mkdir(parents=True)
    make_jpeg(source)
    exercise_id = repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST Spaced Image", question="Choose the image.",
        options=[{"text": "A"}, {"text": "B"}], correct_answer=0, points=1, image_path=media_rel,
    )

    manifest = packager.build_package(repo, media_root, tmp_path / "space_path", module_ids=[module_id])

    package = tmp_path / "space_path"
    module_doc = json.loads((package / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    media_ref = module_doc["exercises"][0]["image"]
    assert module_doc["exercises"][0]["exercise_id"] == exercise_id
    assert media_ref == f"content/media/{media_rel}"
    assert (package / Path(media_ref)).read_bytes() == source.read_bytes()
    assert packager.validate_package(package) == []


def test_missing_referenced_media_reports_exercise_module_and_expected_path(repo, media_root, tmp_path):
    module_id = repo.add_module("english", 2, "TEST English Media")
    media_rel = "images/english media/arabic photo.png"
    exercise_id = repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST Missing Image", question="Choose an answer.",
        options=[{"text": "A"}, {"text": "B"}], correct_answer=0, points=1, image_path=media_rel,
    )
    expected_path = (media_root / Path(media_rel)).resolve()

    with pytest.raises(packager.PackageError) as exc_info:
        packager.build_package(repo, media_root, tmp_path / "missing_media", module_ids=[module_id])

    message = str(exc_info.value)
    assert exercise_id in message and module_id in message
    assert "TEST Missing Image" in message and "TEST English Media" in message
    assert str(expected_path) in message and media_rel in message
    assert "Restore or replace" in message
    assert not (tmp_path / "missing_media").exists()


def test_module_id_export_keeps_all_exercises(populated, tmp_path):
    manifest = packager.build_package(
        populated["repo"], populated["media_root"], tmp_path / "module_export",
        module_ids=[populated["mid"]],
    )
    assert [entry["module_id"] for entry in manifest["modules"]] == [populated["mid"]]
    doc = json.loads((tmp_path / "module_export" / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    assert [exercise["exercise_id"] for exercise in doc["exercises"]] == [populated["e1"], populated["e2"]]


def test_selected_exercise_export_preserves_and_copies_media(populated, tmp_path):
    manifest = packager.build_package(
        populated["repo"], populated["media_root"], tmp_path / "partial_export",
        exercise_ids_by_module={populated["mid"]: [populated["e1"]]},
    )
    doc = json.loads((tmp_path / "partial_export" / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    assert [exercise["exercise_id"] for exercise in doc["exercises"]] == [populated["e1"]]
    exercise = doc["exercises"][0]
    assert exercise["module_id"] == populated["mid"]
    assert exercise["question"] == "TEST 1+1 ?"
    assert exercise["correct_answer"] == 1
    assert exercise["points"] == 5
    assert exercise["explanation"] == "TEST"
    assert [option["text"] for option in exercise["options"]] == ["1", "2", "3"]
    media_paths = {file["path"] for file in manifest["files"]}
    media_refs = [exercise["image"], exercise["question_audio"]]
    media_refs.extend(option["audio"] for option in exercise["options"] if "audio" in option)
    assert media_refs and set(media_refs) <= media_paths
    assert all((tmp_path / "partial_export" / rel).is_file() for rel in media_refs)


def test_multiple_module_selections_omit_modules_without_selected_exercises(populated, tmp_path):
    repo = populated["repo"]
    second_mid = repo.add_module("science", 3, "TEST Second Module")
    second_exercise = repo.save_exercise(
        exercise_id=None, module_id=second_mid, title="TEST 3", question="TEST 3?",
        options=[{"text": "yes"}, {"text": "no"}], correct_answer=0, points=2,
    )
    empty_mid = repo.add_module("english", 3, "TEST Empty Selection")
    selected = {
        populated["mid"]: [populated["e2"]],
        second_mid: [second_exercise],
        empty_mid: [],
    }

    manifest = packager.build_package(
        repo, populated["media_root"], tmp_path / "multi_export",
        exercise_ids_by_module=selected,
    )

    expected_module_ids = [
        module["module_id"] for module in repo.list_modules()
        if module["module_id"] in {populated["mid"], second_mid}
    ]
    assert [entry["module_id"] for entry in manifest["modules"]] == expected_module_ids
    docs = {
        entry["module_id"]: json.loads(
            (tmp_path / "multi_export" / entry["path"]).read_text(encoding="utf-8")
        )
        for entry in manifest["modules"]
    }
    assert [exercise["exercise_id"] for exercise in docs[populated["mid"]]["exercises"]] == [populated["e2"]]
    assert [exercise["exercise_id"] for exercise in docs[second_mid]["exercises"]] == [second_exercise]
    assert empty_mid not in docs


def test_selected_exercise_ids_must_belong_to_their_module(populated, tmp_path):
    with pytest.raises(packager.PackageError, match="unknown exercise ID"):
        packager.build_package(
            populated["repo"], populated["media_root"], tmp_path / "invalid_export",
            exercise_ids_by_module={populated["mid"]: ["EX-FFFFFFFF"]},
        )
    other_mid = populated["repo"].add_module("science", 3, "TEST Other Module")
    with pytest.raises(packager.PackageError, match="unknown exercise ID"):
        packager.build_package(
            populated["repo"], populated["media_root"], tmp_path / "wrong_module_export",
            exercise_ids_by_module={other_mid: [populated["e1"]]},
        )


@pytest.mark.parametrize("empty_module_selection", [False, True])
def test_empty_exercise_selections_are_rejected(populated, tmp_path, empty_module_selection):
    selection = {populated["mid"]: []} if empty_module_selection else {}
    with pytest.raises(packager.PackageError, match="no exercises selected"):
        packager.build_package(
            populated["repo"], populated["media_root"], tmp_path / "empty_export",
            exercise_ids_by_module=selection,
        )
    assert not (tmp_path / "empty_export").exists()


def test_package_version_increments_and_id_is_stable(populated, tmp_path):
    m1, m2 = build(populated, tmp_path, "p1"), build(populated, tmp_path, "p2")
    assert m2["package_version"] == m1["package_version"] + 1 and m2["package_id"] == m1["package_id"]


def test_build_refuses_existing_destination(populated, tmp_path):
    (tmp_path / "exists").mkdir()
    with pytest.raises(packager.PackageError):
        build(populated, tmp_path, "exists")


def test_build_fails_cleanly_on_missing_media(populated, tmp_path):
    for p in (populated["media_root"] / "audio").glob("*.wav"):
        p.unlink()
    with pytest.raises(packager.PackageError):
        build(populated, tmp_path)
    assert not (tmp_path / "pkg").exists()
    assert not list(tmp_path.glob("dima_pkg_*"))        # staging cleaned up


def test_validation_detects_tampering_and_missing(populated, tmp_path):
    manifest = build(populated, tmp_path)
    pkg = tmp_path / "pkg"
    mod = pkg / manifest["modules"][0]["path"]
    mod.write_text(mod.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert any("mismatch" in p for p in packager.validate_package(pkg))
    mod.unlink()
    assert any("missing file" in p for p in packager.validate_package(pkg))


def test_validation_detects_extra_file_and_bad_manifest(populated, tmp_path):
    build(populated, tmp_path)
    pkg = tmp_path / "pkg"
    (pkg / "extra.txt").write_text("x")
    assert any("not in manifest" in p for p in packager.validate_package(pkg))
    (pkg / "manifest.json").write_text("{broken")
    assert packager.validate_package(pkg)
    shutil.rmtree(pkg)
    assert packager.validate_package(pkg) == ["manifest.json is missing"]


def test_validation_rejects_path_traversal(populated, tmp_path):
    build(populated, tmp_path)
    pkg = tmp_path / "pkg"
    mf = json.loads((pkg / "manifest.json").read_text())
    mf["files"][0]["path"] = "../evil.txt"
    (pkg / "manifest.json").write_text(json.dumps(mf))
    assert any("unsafe path" in p for p in packager.validate_package(pkg))


def test_exported_exercises_match_shared_schema(populated, tmp_path):
    """The portal never emits anything the shared schema (also used by the box) does not allow."""
    from jsonschema import Draft202012Validator
    manifest = build(populated, tmp_path)
    schema = json.loads((packager.SCHEMA_DIR / "module.schema.json").read_text(encoding="utf-8"))
    doc = json.loads((tmp_path / "pkg" / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    assert list(Draft202012Validator(schema).iter_errors(doc)) == []
