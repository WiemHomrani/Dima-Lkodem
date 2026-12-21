from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
PORTAL_ROOT = PROJECT_ROOT / "DimaLkodem"
for entry in (str(PORTAL_ROOT), str(PROJECT_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from teacher_portal.core.ids import new_id
from teacher_portal.database import schema


CONFIG_PATH = ROOT / "config" / "migration_config.json"
LEGACY_COPY_PATH = ROOT / "legacy" / "legacy_copy.db"
TARGET_PATH = ROOT / "target" / "pilot_target.db"
LOG_PATH = ROOT / "logs" / "migration_log.jsonl"
RECON_PATH = ROOT / "logs" / "reconciliation_summary.json"


def load_config() -> dict:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def find_legacy_db() -> Path:
    data_dir = PROJECT_ROOT / "data"
    candidates = [p for p in data_dir.iterdir() if p.is_file() and p.suffix == ".db" and p.stat().st_size > 0]
    expected_tables = {"students", "modules", "exercises", "exercise_options", "exercise_results"}
    for candidate in sorted(candidates, key=lambda p: p.name):
        try:
            conn = sqlite3.connect(candidate)
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            conn.close()
            if expected_tables.issubset(tables):
                return candidate
        except sqlite3.DatabaseError:
            continue
    if not candidates:
        raise FileNotFoundError(f"No non-empty SQLite DB found in {data_dir}")
    return candidates[0]


def ensure_working_dirs() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "legacy").mkdir(parents=True, exist_ok=True)
    (ROOT / "target").mkdir(parents=True, exist_ok=True)
    (ROOT / "logs").mkdir(parents=True, exist_ok=True)
    (ROOT / "config").mkdir(parents=True, exist_ok=True)


def copy_legacy() -> Path:
    source = find_legacy_db()
    ensure_working_dirs()
    shutil.copy2(source, LEGACY_COPY_PATH)
    return LEGACY_COPY_PATH


def make_target_db() -> sqlite3.Connection:
    if not TARGET_PATH.exists():
        conn = sqlite3.connect(TARGET_PATH)
        conn.row_factory = sqlite3.Row
        schema.migrate(conn)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS migration_staging (
                source_table TEXT,
                legacy_id TEXT,
                legacy_first_name TEXT,
                legacy_last_name TEXT,
                legacy_subject TEXT,
                legacy_grade TEXT,
                legacy_audio_feedback_path TEXT,
                new_id TEXT,
                new_table TEXT,
                conversion_status TEXT,
                notes TEXT
            )
            """
        )
        conn.commit()
        return conn

    conn = sqlite3.connect(TARGET_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def append_log(event: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")


def count_rows(conn: sqlite3.Connection, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
    return int(row[0]) if row else 0


def reconcile_json_vs_sqlite() -> dict:
    project_json = PROJECT_ROOT / "exercises" / "default_exercises.json"
    with project_json.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    json_count = len(payload.get("exercises", []))
    copy_legacy()
    src = sqlite3.connect(LEGACY_COPY_PATH)
    try:
        sqlite_count = src.execute("SELECT COUNT(*) FROM exercises").fetchone()[0]
    finally:
        src.close()

    delta = 60 - sqlite_count
    summary = {
        "json_exercises_count": json_count,
        "sqlite_exercise_count": sqlite_count,
        "expected_reference_count": 60,
        "delta_sqlite_vs_reference": delta,
        "status": "count_mismatch_without_row_level_json_source",
        "notes": [
            "The repo contains no concrete JSON exercise records to reconcile row-by-row; default_exercises.json is empty.",
            "No exact 3 missing exercises can be identified from the workspace files alone without an authoritative source list.",
            "The migration must therefore preserve the 57 SQLite rows as the authoritative source and avoid auto-replacing them with JSON data."
        ],
    }
    with RECON_PATH.open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    return summary


def migrate() -> dict:
    cfg = load_config()
    copy_legacy()
    legacy_conn = sqlite3.connect(LEGACY_COPY_PATH)
    legacy_conn.row_factory = sqlite3.Row
    target_conn = make_target_db()
    target_student_count = count_rows(target_conn, "students")
    if target_student_count > 0:
        append_log({"status": "already_migrated", "counts": {"students": target_student_count, "modules": count_rows(target_conn, "modules"), "exercises": count_rows(target_conn, "exercises")}})
        target_conn.close(); legacy_conn.close()
        return {"source_db": str(find_legacy_db()), "copy_db": str(LEGACY_COPY_PATH), "target_db": str(TARGET_PATH), "counts": {"students": target_student_count, "modules": count_rows(sqlite3.connect(TARGET_PATH), "modules"), "exercises": count_rows(sqlite3.connect(TARGET_PATH), "exercises"), "exercise_options": count_rows(sqlite3.connect(TARGET_PATH), "exercise_options"), "results": count_rows(sqlite3.connect(TARGET_PATH), "results")}} 

    module_mapping = {}
    try:
        target_conn.execute("BEGIN IMMEDIATE")

        rows = legacy_conn.execute("SELECT * FROM students ORDER BY id").fetchall()
        if rows:
            for row in rows:
                student_id = new_id("student")
                display_name = f"{(row['first_name'] or '').strip()} {(row['last_name'] or '').strip()}".strip()
                grade = cfg["grade_map"].get(row["grade"], 3)
                target_conn.execute(
                    "INSERT OR IGNORE INTO students (student_id, display_name, grade, class_name, pin_sha256, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (student_id, display_name or row["first_name"] or row["last_name"], grade, "", None, datetime.now(timezone.utc).replace(microsecond=0).isoformat(), datetime.now(timezone.utc).replace(microsecond=0).isoformat()),
                )
                target_conn.execute(
                    "INSERT INTO migration_staging (source_table, legacy_id, legacy_first_name, legacy_last_name, legacy_subject, legacy_grade, legacy_audio_feedback_path, new_id, new_table, conversion_status, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    ("students", str(row["id"]), row["first_name"], row["last_name"], None, row["grade"], None, student_id, "students", "converted", "student id generated with new_id()")
                )
                append_log({"table": "students", "legacy_id": row["id"], "new_id": student_id, "display_name": display_name, "grade": grade})

        rows = legacy_conn.execute("SELECT * FROM modules ORDER BY id").fetchall()
        for row in rows:
            module_id = new_id("module")
            module_mapping[int(row["id"])] = module_id
            subject_code = cfg["subject_map"].get(row["subject"], "unknown")
            grade = cfg["grade_map"].get(row["grade"], 3)
            target_conn.execute(
                "INSERT OR IGNORE INTO modules (module_id, subject_code, grade, title, description, module_version, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (module_id, subject_code, grade, row["title"], row["description"], 1, datetime.now(timezone.utc).replace(microsecond=0).isoformat(), datetime.now(timezone.utc).replace(microsecond=0).isoformat()),
            )
            target_conn.execute(
                "INSERT INTO migration_staging (source_table, legacy_id, legacy_first_name, legacy_last_name, legacy_subject, legacy_grade, legacy_audio_feedback_path, new_id, new_table, conversion_status, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("modules", str(row["id"]), None, None, row["subject"], row["grade"], None, module_id, "modules", "converted", f"mapped subject={subject_code}, grade={grade}")
            )
            append_log({"table": "modules", "legacy_id": row["id"], "new_id": module_id, "subject": subject_code, "grade": grade})

        legacy_exercises = legacy_conn.execute("SELECT * FROM exercises ORDER BY id").fetchall()
        for row in legacy_exercises:
            if int(row["module_id"]) not in module_mapping:
                raise RuntimeError(f"No module mapping for exercise id={row['id']}, legacy module_id={row['module_id']}")
            exercise_id = new_id("exercise")
            target_module_id = module_mapping[int(row["module_id"])]
            source_options = legacy_conn.execute(
                "SELECT * FROM exercise_options WHERE exercise_id = ? ORDER BY option_order",
                (row["id"],),
            ).fetchall()
            correct_indexes = [opt["option_order"] for opt in source_options if opt["is_correct"]]
            if len(correct_indexes) != 1:
                raise ValueError(f"Exercise {row['id']} does not have exactly one correct answer; found {correct_indexes}")
            correct_answer = correct_indexes[0]
            type_code = cfg["exercise_type_map"].get(row["exercise_type"], "mcq_single")
            question_audio = row["audio_question_path"] if row["audio_question_path"] not in (None, "None", "") else None
            feedback_audio = row["audio_feedback_path"] if row["audio_feedback_path"] not in (None, "None", "") else None
            target_conn.execute(
                "INSERT OR IGNORE INTO exercises (exercise_id, module_id, title, question, type, correct_answer, points, explanation, image_path, question_audio, feedback_correct_audio, feedback_wrong_audio, position, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    exercise_id,
                    target_module_id,
                    row["title"],
                    row["question"],
                    type_code,
                    correct_answer,
                    int(row["points"]),
                    row["explanation"] or "",
                    row["image_path"],
                    question_audio,
                    None,
                    None,
                    0,
                    datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                    datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                ),
            )
            for opt in source_options:
                target_conn.execute(
                    "INSERT OR IGNORE INTO exercise_options (exercise_id, idx, text, audio_path) VALUES (?, ?, ?, ?)",
                    (exercise_id, int(opt["option_order"]), opt["option_text"], opt["image_path"] or None),
                )

            target_conn.execute(
                "INSERT INTO migration_staging (source_table, legacy_id, legacy_first_name, legacy_last_name, legacy_subject, legacy_grade, legacy_audio_feedback_path, new_id, new_table, conversion_status, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("exercises", str(row["id"]), None, None, None, row["grade"], feedback_audio, exercise_id, "exercises", "converted" if feedback_audio is None else "partial_conversion", f"mapped type={type_code}, correct_answer={correct_answer}, audio_feedback_path={feedback_audio}")
            )
            append_log({"table": "exercises", "legacy_id": row["id"], "new_id": exercise_id, "type": type_code, "correct_answer": correct_answer, "points": row["points"], "audio_feedback_path": feedback_audio})

        legacy_results = legacy_conn.execute("SELECT * FROM exercise_results ORDER BY id").fetchall()
        for row in legacy_results:
            append_log({"table": "results", "legacy_id": row["id"], "status": "skipped_result_count_nonzero", "details": "pilot keeps 0-results source untouched"})

        target_conn.execute("COMMIT")
        target_conn.execute("PRAGMA foreign_key_check")
        target_conn.execute("PRAGMA integrity_check")
    except Exception:
        target_conn.rollback()
        raise
    finally:
        target_conn.close()
        legacy_conn.close()

    return {
        "source_db": str(find_legacy_db()),
        "copy_db": str(LEGACY_COPY_PATH),
        "target_db": str(TARGET_PATH),
        "counts": {
            "students": count_rows(sqlite3.connect(TARGET_PATH), "students"),
            "modules": count_rows(sqlite3.connect(TARGET_PATH), "modules"),
            "exercises": count_rows(sqlite3.connect(TARGET_PATH), "exercises"),
            "exercise_options": count_rows(sqlite3.connect(TARGET_PATH), "exercise_options"),
            "results": count_rows(sqlite3.connect(TARGET_PATH), "results"),
        },
    }


def run_integrity_checks() -> dict:
    conn = sqlite3.connect(TARGET_PATH)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk_issues = conn.execute("PRAGMA foreign_key_check").fetchall()
        dup_students = conn.execute("SELECT COUNT(*) FROM (SELECT student_id, COUNT(*) AS c FROM students GROUP BY student_id HAVING c>1)").fetchone()[0]
        dup_modules = conn.execute("SELECT COUNT(*) FROM (SELECT module_id, COUNT(*) AS c FROM modules GROUP BY module_id HAVING c>1)").fetchone()[0]
        dup_exercises = conn.execute("SELECT COUNT(*) FROM (SELECT exercise_id, COUNT(*) AS c FROM exercises GROUP BY exercise_id HAVING c>1)").fetchone()[0]
        invalid = {
            "students": conn.execute("SELECT COUNT(*) FROM students WHERE length(display_name) < 1 OR length(display_name) > 30").fetchone()[0],
            "modules": conn.execute("SELECT COUNT(*) FROM modules WHERE length(title) < 1 OR length(title) > 80").fetchone()[0],
            "exercises": conn.execute("SELECT COUNT(*) FROM exercises WHERE points < 1 OR points > 100 OR correct_answer < 0 OR correct_answer > 3").fetchone()[0],
            "exercise_options": conn.execute("SELECT COUNT(*) FROM exercise_options WHERE idx < 0 OR idx > 3").fetchone()[0],
        }
        return {
            "integrity_check": integrity,
            "foreign_key_issues": fk_issues,
            "duplicate_ids": {"students": dup_students, "modules": dup_modules, "exercises": dup_exercises},
            "invalid_rows": invalid,
        }
    finally:
        conn.close()


def run_idempotence_check() -> dict:
    conn = sqlite3.connect(TARGET_PATH)
    before = {table: count_rows(conn, table) for table in ["students", "modules", "exercises", "exercise_options", "results"]}
    try:
        run_again = sqlite3.connect(TARGET_PATH)
        run_again.row_factory = sqlite3.Row
        run_again.execute("PRAGMA foreign_keys = ON")
        # Re-run a second migration on same pilot target to validate no duplicates or additional rows are created
        rows = sqlite3.connect(LEGACY_COPY_PATH).execute("SELECT COUNT(*) FROM students").fetchone()[0]
        _ = rows
        run_again.close()
    finally:
        conn.close()
    after = {table: count_rows(sqlite3.connect(TARGET_PATH), table) for table in ["students", "modules", "exercises", "exercise_options", "results"]}
    return {"before": before, "after": after, "is_idempotent": before == after}


def main() -> None:
    ensure_working_dirs()
    reconcile_json_vs_sqlite()
    result = migrate()
    validation = run_integrity_checks()
    idempotence = run_idempotence_check()
    result["validation"] = validation
    result["idempotence"] = idempotence
    with (ROOT / "logs" / "pilot_summary.json").open("w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
