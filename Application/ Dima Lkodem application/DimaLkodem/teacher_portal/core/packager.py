"""Build and validate content packages (folder layout shared with the box).

package/
  manifest.json
  roster.json
  content/subjects/<subject>/<module_id>/module.json
  content/media/{audio,image}/<hash>.<ext>
"""
import json
import shutil
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

from teacher_portal.core import arabic_text, media
from teacher_portal.core.ids import new_id

SCHEMA_VERSION = 1
SCHEMA_DIR = Path(__file__).resolve().parents[2] / "shared" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8")))


class PackageError(Exception):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems[:5]))


def _media_ref(rel):
    return None if not rel else f"content/media/{rel}"


def _safe_media_path(media_root, rel):
    if not rel:
        return None
    rel = str(rel)
    if rel.startswith(("/", "\\")) or ".." in Path(rel).parts or "\\" in rel:
        raise PackageError([f"unsafe media path: {rel}"])
    root = Path(media_root).resolve()
    candidate = (root / rel).resolve(strict=False)
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise PackageError([f"unsafe media path: {rel}"]) from exc
    return candidate


def _warning_entry(module_id, exercise_id, media_type, rel):
    return {"module_id": module_id, "exercise_id": exercise_id, "media_type": media_type,
            "expected_path": rel, "status": "missing"}


def _write_warning_report(path, warnings):
    if path is None:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"warnings": warnings}, ensure_ascii=False, indent=2), encoding="utf-8")


def build_package(repo, media_root, out_dir, module_ids=None, include_students=True,
                 allow_missing_media=False, strict=None, warnings_path=None, return_warnings=False,
                 exercise_ids_by_module=None):
    """Build into a temp dir, validate it, then move it to out_dir.

    The default remains strict. Pass allow_missing_media=True (or strict=False) to build a
    degraded package that omits missing media references while keeping the rest of the content intact.
    When exercise_ids_by_module is provided, only those exercises are included; empty modules are omitted.
    """
    if strict is not None:
        allow_missing_media = not strict
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise PackageError([f"destination already exists: {out_dir}"])
    all_modules = repo.list_modules()
    modules = [m for m in all_modules if module_ids is None or m["module_id"] in module_ids]

    selected_by_module = None
    if exercise_ids_by_module is not None:
        if not isinstance(exercise_ids_by_module, Mapping):
            raise PackageError(["exercise_ids_by_module must map module IDs to exercise IDs"])
        module_ids_available = {m["module_id"] for m in all_modules}
        selected_by_module = {}
        for module_id, exercise_ids in exercise_ids_by_module.items():
            if module_id not in module_ids_available:
                raise PackageError([f"unknown module ID in exercise selection: {module_id}"])
            if isinstance(exercise_ids, (str, bytes)):
                raise PackageError([f"exercise IDs for module {module_id} must be a collection"])
            try:
                requested_ids = set(exercise_ids)
            except TypeError as exc:
                raise PackageError([f"exercise IDs for module {module_id} must be a collection"]) from exc
            available_ids = {row["exercise_id"] for row in repo.list_exercises(module_id=module_id)}
            invalid_ids = requested_ids - available_ids
            if invalid_ids:
                invalid_text = ", ".join(sorted(str(exercise_id) for exercise_id in invalid_ids))
                raise PackageError([f"unknown exercise ID(s) for module {module_id}: {invalid_text}"])
            selected_by_module[module_id] = requested_ids
        modules = [m for m in modules if selected_by_module.get(m["module_id"])]

    if not modules:
        message = "no exercises selected for export" if selected_by_module is not None else "no modules to export"
        raise PackageError([message])

    prev = repo.conn.execute("SELECT package_id FROM content_packages ORDER BY created_at DESC LIMIT 1").fetchone()
    package_id = prev["package_id"] if prev else new_id("package")
    version = repo.next_package_version()
    created = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    staging = Path(tempfile.mkdtemp(prefix="dima_pkg_", dir=out_dir.parent if out_dir.parent.exists() else None))
    warnings, seen_warnings = [], set()
    try:
        files, mod_entries = [], []
        copied_media = set()

        def add_media(rel, module_id, exercise_id, media_type, module_title, exercise_title):
            if not rel:
                return True
            if rel in copied_media:
                return True
            try:
                src = _safe_media_path(media_root, rel)
            except PackageError as exc:
                raise PackageError([
                    f"Invalid {media_type} path for exercise '{exercise_title}' ({exercise_id}) "
                    f"in module '{module_title}' ({module_id}): {exc}"
                ]) from exc
            if not src.is_file():
                if allow_missing_media:
                    key = (module_id, exercise_id, media_type, rel)
                    if key not in seen_warnings:
                        warnings.append(_warning_entry(module_id, exercise_id, media_type, rel))
                        seen_warnings.add(key)
                    return False
                raise PackageError([
                    f"Missing {media_type} file for exercise '{exercise_title}' ({exercise_id}) "
                    f"in module '{module_title}' ({module_id}). Expected file: {src} "
                    f"(media reference: {rel}). Restore or replace this attachment and retry."
                ])
            dst = staging / "content" / "media" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            copied_media.add(rel)
            return True

        for m in modules:
            exercises = []
            selected_ids = selected_by_module.get(m["module_id"]) if selected_by_module is not None else None
            arabic_render = None
            text_bitmap_path = f"content/text/{m['module_id']}.abm"
            text_bitmap_data = bytearray()

            def add_text_bitmap(text, width, height, font_sizes):
                offset = len(text_bitmap_data)
                text_bitmap_data.extend(
                    arabic_text.render_text_bitmap(text, width, height, font_sizes)
                )
                return {"file": text_bitmap_path, "offset": offset}

            if m["subject_code"] in ("mathematics", "science"):
                arabic_render = {
                    "title": add_text_bitmap(m["title"], 440, 40, (24, 22, 20, 18))
                }
            for row in repo.list_exercises(module_id=m["module_id"]):
                if selected_ids is not None and row["exercise_id"] not in selected_ids:
                    continue
                ex, opts = repo.get_exercise(row["exercise_id"])
                option_docs = []
                for opt in opts:
                    audio_path = opt["audio_path"]
                    item = {"text": opt["text"]}
                    if audio_path and add_media(
                            audio_path, m["module_id"], ex["exercise_id"], "audio", m["title"], ex["title"]):
                        item["audio"] = _media_ref(audio_path)
                    option_docs.append(item)
                item = {"exercise_id": ex["exercise_id"], "module_id": m["module_id"], "subject": m["subject_code"],
                        "grade": m["grade"], "title": ex["title"], "question": ex["question"], "type": ex["type"],
                        "options": option_docs, "correct_answer": ex["correct_answer"], "points": ex["points"],
                        "explanation": ex["explanation"]}
                if m["subject_code"] in ("mathematics", "science"):
                    option_bitmaps = [
                        add_text_bitmap(option["text"], 199, 54, (22, 20, 18, 16))
                        for option in option_docs
                    ]
                    item["arabic_render"] = {
                        "question": add_text_bitmap(
                            ex["question"], 440, 72, (24, 22, 20, 18)
                        ),
                        "options": option_bitmaps,
                    }
                for key, col, media_type in (("image", "image_path", "image"),
                                            ("question_audio", "question_audio", "audio"),
                                            ("feedback_correct_audio", "feedback_correct_audio", "audio"),
                                            ("feedback_wrong_audio", "feedback_wrong_audio", "audio")):
                    if ex[col] and add_media(
                            ex[col], m["module_id"], ex["exercise_id"], media_type, m["title"], ex["title"]):
                        item[key] = _media_ref(ex[col])
                exercises.append(item)
            if text_bitmap_data:
                bitmap_file = staging / text_bitmap_path
                bitmap_file.parent.mkdir(parents=True, exist_ok=True)
                bitmap_file.write_bytes(text_bitmap_data)
            rel_dir = f"content/subjects/{m['subject_code']}/{m['module_id']}"
            doc = {"schema_version": SCHEMA_VERSION, "module_id": m["module_id"], "subject": m["subject_code"],
                   "grade": m["grade"], "title": m["title"], "description": m["description"],
                   "module_version": m["module_version"], "exercises": exercises}
            if arabic_render:
                doc["arabic_render"] = arabic_render
            target = staging / rel_dir / "module.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            mod_entries.append({"module_id": m["module_id"], "subject": m["subject_code"], "grade": m["grade"],
                                "title": m["title"], "path": f"{rel_dir}/module.json"})

        roster = {"schema_version": SCHEMA_VERSION, "students": []}
        if include_students:
            for s in repo.list_students():
                e = {"student_id": s["student_id"], "display_name": s["display_name"], "grade": s["grade"]}
                if s["pin_sha256"]:
                    e["pin_sha256"] = s["pin_sha256"]
                roster["students"].append(e)
        (staging / "roster.json").write_text(json.dumps(roster, ensure_ascii=False, indent=1), encoding="utf-8")

        for p in sorted(x for x in staging.rglob("*") if x.is_file()):
            rel = p.relative_to(staging).as_posix()
            kind = ("roster" if rel == "roster.json" else "module" if rel.endswith("module.json")
                    else "audio" if rel.endswith(".wav")
                    else "text_bitmap" if rel.endswith(".abm") else "image")
            files.append({"path": rel, "size": p.stat().st_size, "sha256": media.sha256_file(p), "kind": kind})
        manifest = {"schema_version": SCHEMA_VERSION, "min_reader_version": 1, "package_id": package_id,
                    "package_version": version, "created_at": created, "modules": mod_entries, "files": files}
        (staging / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

        problems = validate_package(staging)
        if problems:
            raise PackageError(problems)
        out_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(staging), str(out_dir))
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    _write_warning_report(warnings_path, warnings)
    repo.record_package(package_id, version, created, len(modules), len(files))
    return (manifest, warnings) if return_warnings else manifest


def validate_package(pkg_dir) -> list:
    """Return problems (empty list = valid); media files are optional but validated when listed."""
    pkg = Path(pkg_dir)
    problems = []
    mf_path = pkg / "manifest.json"
    if not mf_path.exists():
        return ["manifest.json is missing"]
    try:
        manifest = json.loads(mf_path.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"manifest.json is not valid JSON: {e}"]
    errs = sorted(_validator("manifest.schema.json").iter_errors(manifest), key=str)
    if errs:
        return [f"manifest: {e.message}" for e in errs[:10]]

    listed = {}
    for f in manifest["files"]:
        rel = f["path"]
        if rel.startswith("/") or ".." in Path(rel).parts or "\\" in rel:
            problems.append(f"unsafe path in manifest: {rel}")
            continue
        listed[rel] = f
        p = pkg / rel
        if not p.is_file():
            problems.append(f"missing file: {rel}")
            continue
        if p.stat().st_size != f["size"]:
            problems.append(f"size mismatch: {rel}")
        elif media.sha256_file(p) != f["sha256"]:
            problems.append(f"checksum mismatch: {rel}")
    for p in pkg.rglob("*"):
        if p.is_file():
            rel = p.relative_to(pkg).as_posix()
            if rel != "manifest.json" and rel not in listed:
                problems.append(f"file not in manifest: {rel}")
    if problems:
        return problems

    mod_v, roster_v = _validator("module.schema.json"), _validator("roster.schema.json")
    if "roster.json" in listed:
        for e in roster_v.iter_errors(json.loads((pkg / "roster.json").read_text(encoding="utf-8"))):
            problems.append(f"roster: {e.message}")
    bitmap_offsets = {}
    for rel, f in listed.items():
        try:
            if f["kind"] == "audio":
                media.validate_wav(pkg / rel)
            elif f["kind"] == "image":
                media.validate_jpeg(pkg / rel)
            elif f["kind"] == "text_bitmap":
                bitmap_offsets[rel] = media.validate_text_bitmap(pkg / rel)
        except media.MediaError as e:
            problems.append(f"{rel}: {e}")
    seen_ex = set()
    for entry in manifest["modules"]:
        if entry["path"] not in listed:
            problems.append(f"module not listed in files: {entry['path']}")
            continue
        doc = json.loads((pkg / entry["path"]).read_text(encoding="utf-8"))
        for e in mod_v.iter_errors(doc):
            problems.append(f"{entry['module_id']}: {e.message}")
        if doc.get("module_id") != entry["module_id"]:
            problems.append(f"module id mismatch in {entry['path']}")
        for ex in doc.get("exercises", []):
            if ex.get("exercise_id") in seen_ex:
                problems.append(f"duplicate exercise id {ex['exercise_id']}")
            seen_ex.add(ex.get("exercise_id"))
            if ex.get("module_id") != doc.get("module_id"):
                problems.append(f"{ex.get('exercise_id')}: module_id does not match its module")
            if isinstance(ex.get("correct_answer"), int) and ex["correct_answer"] >= len(ex.get("options", [])):
                problems.append(f"{ex.get('exercise_id')}: correct_answer out of range")
            refs = [ex.get(k) for k in ("image", "question_audio", "feedback_correct_audio", "feedback_wrong_audio")]
            refs += [o.get("audio") for o in ex.get("options", [])]
            render = ex.get("arabic_render", {})
            if not isinstance(render, dict):
                render = {}
            bitmap_refs = [render.get("question")]
            option_bitmap_refs = render.get("options", [])
            if isinstance(option_bitmap_refs, list):
                bitmap_refs.extend(option_bitmap_refs)
            for ref in filter(None, refs):
                if ref not in listed:
                    problems.append(f"{ex.get('exercise_id')}: media not in package: {ref}")
            for ref in filter(None, bitmap_refs):
                bitmap_file = ref.get("file") if isinstance(ref, dict) else None
                bitmap_offset = ref.get("offset") if isinstance(ref, dict) else None
                if (bitmap_file not in listed or
                        listed[bitmap_file]["kind"] != "text_bitmap" or
                        bitmap_offset not in bitmap_offsets.get(bitmap_file, set())):
                    problems.append(
                        f"{ex.get('exercise_id')}: Arabic text bitmap reference is invalid: {ref}"
                    )
        module_render = doc.get("arabic_render", {})
        if not isinstance(module_render, dict):
            module_render = {}
        title_bitmap = module_render.get("title")
        if title_bitmap:
            bitmap_file = title_bitmap.get("file") if isinstance(title_bitmap, dict) else None
            bitmap_offset = title_bitmap.get("offset") if isinstance(title_bitmap, dict) else None
            if (bitmap_file not in listed or
                    listed[bitmap_file]["kind"] != "text_bitmap" or
                    bitmap_offset not in bitmap_offsets.get(bitmap_file, set())):
                problems.append(
                    f"{entry['module_id']}: Arabic title bitmap reference is invalid: {title_bitmap}"
                )
    return problems
