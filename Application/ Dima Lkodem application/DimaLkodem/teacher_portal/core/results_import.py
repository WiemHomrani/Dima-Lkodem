"""Import results.jsonl exported by the box into SQLite (all-or-nothing, idempotent)."""
import json
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from teacher_portal.core.packager import SCHEMA_DIR
from teacher_portal.database.repo import now_iso

_validator = Draft202012Validator(json.loads((SCHEMA_DIR / "result.schema.json").read_text(encoding="utf-8")))


@dataclass
class ImportReport:
    imported: int = 0
    duplicates: int = 0
    rejected: list = field(default_factory=list)   # (line_number, reason)

    @property
    def ok(self):
        return not self.rejected


def import_results(repo, path, **kw) -> ImportReport:
    """Import a results.jsonl file."""
    return import_results_text(repo, Path(path).read_text(encoding="utf-8"), **kw)


def import_results_text(repo, text: str, *, commit_valid_if_some_rejected=False) -> ImportReport:
    """Default policy: if any line is invalid, nothing is imported (the box keeps its data,
    the teacher can fix the cause and retry). Already-imported result_ids are skipped silently."""
    report, accepted, seen = ImportReport(), [], set()
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            report.rejected.append((n, "not valid JSON"))
            continue
        errs = [e.message for e in _validator.iter_errors(rec)]
        if errs:
            report.rejected.append((n, errs[0]))
            continue
        reason = _semantic_problem(repo, rec)
        if reason:
            report.rejected.append((n, reason))
            continue
        if rec["result_id"] in seen or repo.conn.execute(
                "SELECT 1 FROM results WHERE result_id=?", (rec["result_id"],)).fetchone():
            report.duplicates += 1
            continue
        seen.add(rec["result_id"])
        accepted.append(rec)
    if report.rejected and not commit_valid_if_some_rejected:
        return report
    ts = now_iso()
    with repo.tx():
        for rec in accepted:
            subject = repo.conn.execute("SELECT subject_code FROM modules WHERE module_id=?",
                                        (rec["module_id"],)).fetchone()["subject_code"]
            repo.conn.execute(
                "INSERT INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rec["result_id"], rec["device_id"], rec["student_id"], rec["exercise_id"], rec["module_id"],
                 subject, rec.get("package_id"), rec["selected_answer"], rec["correct_answer"], rec["score"],
                 rec["max_points"], rec["attempt"], rec["completed_at"], int(rec.get("time_trusted", True)), ts))
    report.imported = len(accepted)
    return report


def _semantic_problem(repo, rec):
    if repo.get_student(rec["student_id"]) is None:
        return f"unknown student {rec['student_id']}"
    row = repo.conn.execute("SELECT module_id, correct_answer, points FROM exercises WHERE exercise_id=?",
                            (rec["exercise_id"],)).fetchone()
    if row is None:
        return f"unknown exercise {rec['exercise_id']}"
    if row["module_id"] != rec["module_id"]:
        return "exercise does not belong to the stated module"
    if row["correct_answer"] != rec["correct_answer"]:
        return "correct_answer does not match the exercise"
    if row["points"] != rec["max_points"]:
        return "max_points does not match the exercise"
    if rec["score"] > rec["max_points"]:
        return "score exceeds max_points"
    expected = rec["max_points"] if rec["selected_answer"] == rec["correct_answer"] else 0
    if rec["score"] != expected:
        return "score is inconsistent with the answer"
    return None
