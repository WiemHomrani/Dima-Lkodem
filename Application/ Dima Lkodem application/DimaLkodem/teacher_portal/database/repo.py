"""Repository: all SQL for the Teacher Portal lives here."""
import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from teacher_portal.core.ids import new_id


class ValidationError(ValueError):
    pass


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def hash_pin(student_id: str, pin: str) -> str:
    return hashlib.sha256(f"{student_id}:{pin}".encode("utf-8")).hexdigest()


class Repository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @contextmanager
    def tx(self):
        self.conn.execute("BEGIN")
        try:
            yield
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise

    # ---------------------------------------------------------- students
    def add_student(self, display_name: str, grade: int, class_name: str = "", pin: str = "") -> str:
        name = self._check_student(display_name, grade, pin)
        sid, ts = new_id("student"), now_iso()
        with self.tx():
            self.conn.execute(
                "INSERT INTO students VALUES (?,?,?,?,?,?,?)",
                (sid, name, grade, class_name.strip(), hash_pin(sid, pin) if pin else None, ts, ts))
        return sid

    def update_student(self, student_id: str, display_name: str, grade: int, class_name: str = "",
                       pin: Optional[str] = None):
        """pin=None keeps the current PIN; pin='' removes it."""
        name = self._check_student(display_name, grade, pin or "")
        with self.tx():
            cur = self.conn.execute(
                "UPDATE students SET display_name=?, grade=?, class_name=?, updated_at=? WHERE student_id=?",
                (name, grade, class_name.strip(), now_iso(), student_id))
            if cur.rowcount == 0:
                raise ValidationError("unknown student")
            if pin is not None:
                self.conn.execute("UPDATE students SET pin_sha256=? WHERE student_id=?",
                                  (hash_pin(student_id, pin) if pin else None, student_id))

    def delete_student(self, student_id: str):
        """Also deletes that student's imported results (ON DELETE CASCADE). UI must confirm."""
        with self.tx():
            self.conn.execute("DELETE FROM students WHERE student_id=?", (student_id,))

    def get_student(self, student_id: str):
        return self.conn.execute("SELECT * FROM students WHERE student_id=?", (student_id,)).fetchone()

    def list_students(self, search: str = ""):
        like = f"%{search.strip()}%"
        return self.conn.execute(
            "SELECT * FROM students WHERE display_name LIKE ? OR student_id LIKE ? OR class_name LIKE ? "
            "ORDER BY display_name COLLATE NOCASE", (like, like, like)).fetchall()

    @staticmethod
    def _check_student(name: str, grade: int, pin: str) -> str:
        name = (name or "").strip()
        if not 1 <= len(name) <= 30:
            raise ValidationError("name must be 1-30 characters")
        if grade not in range(1, 7):
            raise ValidationError("grade must be 1-6")
        if pin and not (pin.isdigit() and 3 <= len(pin) <= 6):
            raise ValidationError("PIN must be 3-6 digits")
        return name

    # ------------------------------------------------------------ modules
    def add_module(self, subject_code: str, grade: int, title: str, description: str = "") -> str:
        title = (title or "").strip()
        if not 1 <= len(title) <= 80:
            raise ValidationError("title must be 1-80 characters")
        if grade not in range(1, 7):
            raise ValidationError("grade must be 1-6")
        mid, ts = new_id("module"), now_iso()
        try:
            with self.tx():
                self.conn.execute("INSERT INTO modules VALUES (?,?,?,?,?,?,?,?)",
                                  (mid, subject_code, grade, title, description.strip(), 1, ts, ts))
        except sqlite3.IntegrityError as e:
            raise ValidationError(str(e)) from e
        return mid

    def update_module(self, module_id: str, subject_code: str, grade: int, title: str, description: str = ""):
        title = (title or "").strip()
        if not 1 <= len(title) <= 80:
            raise ValidationError("title must be 1-80 characters")
        with self.tx():
            cur = self.conn.execute(
                "UPDATE modules SET subject_code=?, grade=?, title=?, description=?, "
                "module_version=module_version+1, updated_at=? WHERE module_id=?",
                (subject_code, grade, title, description.strip(), now_iso(), module_id))
            if cur.rowcount == 0:
                raise ValidationError("unknown module")

    def delete_module(self, module_id: str):
        """Deletes the module and its exercises. Imported results are kept (history)."""
        with self.tx():
            self.conn.execute("DELETE FROM modules WHERE module_id=?", (module_id,))

    def get_module(self, module_id: str):
        return self.conn.execute("SELECT * FROM modules WHERE module_id=?", (module_id,)).fetchone()

    def list_modules(self, search: str = "", subject_code: str = "", grade: int = 0):
        sql = ("SELECT m.*, (SELECT COUNT(*) FROM exercises e WHERE e.module_id=m.module_id) AS exercise_count "
               "FROM modules m WHERE m.title LIKE ?")
        args = [f"%{search.strip()}%"]
        if subject_code:
            sql += " AND m.subject_code=?"; args.append(subject_code)
        if grade:
            sql += " AND m.grade=?"; args.append(grade)
        return self.conn.execute(sql + " ORDER BY m.subject_code, m.grade, m.title", args).fetchall()

    def list_subjects(self):
        return self.conn.execute("SELECT * FROM subjects ORDER BY rowid").fetchall()

    # ---------------------------------------------------------- exercises
    def save_exercise(self, *, exercise_id: Optional[str], module_id: str, title: str, question: str,
                      options: list, correct_answer: int, points: int, explanation: str = "",
                      image_path=None, question_audio=None, feedback_correct_audio=None,
                      feedback_wrong_audio=None, type_: str = "mcq_single") -> str:
        """options: list of dicts {text, audio(optional)}. Creates or updates (exercise_id None = create)."""
        title, question = (title or "").strip(), (question or "").strip()
        if not title or not question:
            raise ValidationError("title and question are required")
        if type_ != "mcq_single":
            raise ValidationError("unsupported exercise type")
        options = [{"text": (o.get("text") or "").strip(), "audio": o.get("audio") or None} for o in options]
        if not 2 <= len(options) <= 4 or any(not o["text"] for o in options):
            raise ValidationError("2 to 4 non-empty options are required")
        if not 0 <= correct_answer < len(options):
            raise ValidationError("correct answer must be one of the options")
        if not 1 <= points <= 100:
            raise ValidationError("points must be 1-100")
        if self.get_module(module_id) is None:
            raise ValidationError("unknown module")
        ts = now_iso()
        with self.tx():
            if exercise_id is None:
                exercise_id = new_id("exercise")
                pos = self.conn.execute("SELECT COALESCE(MAX(position)+1,0) FROM exercises WHERE module_id=?",
                                        (module_id,)).fetchone()[0]
                self.conn.execute(
                    "INSERT INTO exercises VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (exercise_id, module_id, title, question, type_, correct_answer, points, explanation.strip(),
                     image_path, question_audio, feedback_correct_audio, feedback_wrong_audio, pos, ts, ts))
            else:
                cur = self.conn.execute(
                    "UPDATE exercises SET module_id=?, title=?, question=?, type=?, correct_answer=?, points=?, "
                    "explanation=?, image_path=?, question_audio=?, feedback_correct_audio=?, "
                    "feedback_wrong_audio=?, updated_at=? WHERE exercise_id=?",
                    (module_id, title, question, type_, correct_answer, points, explanation.strip(), image_path,
                     question_audio, feedback_correct_audio, feedback_wrong_audio, ts, exercise_id))
                if cur.rowcount == 0:
                    raise ValidationError("unknown exercise")
                self.conn.execute("DELETE FROM exercise_options WHERE exercise_id=?", (exercise_id,))
            self.conn.executemany("INSERT INTO exercise_options VALUES (?,?,?,?)",
                                  [(exercise_id, i, o["text"], o["audio"]) for i, o in enumerate(options)])
            self.conn.execute("UPDATE modules SET module_version=module_version+1, updated_at=? WHERE module_id=?",
                              (ts, module_id))
        return exercise_id

    def delete_exercise(self, exercise_id: str):
        with self.tx():
            row = self.conn.execute("SELECT module_id FROM exercises WHERE exercise_id=?", (exercise_id,)).fetchone()
            self.conn.execute("DELETE FROM exercises WHERE exercise_id=?", (exercise_id,))
            if row:
                self.conn.execute("UPDATE modules SET module_version=module_version+1, updated_at=? "
                                  "WHERE module_id=?", (now_iso(), row["module_id"]))

    def get_exercise(self, exercise_id: str):
        ex = self.conn.execute("SELECT * FROM exercises WHERE exercise_id=?", (exercise_id,)).fetchone()
        if ex is None:
            return None
        opts = self.conn.execute("SELECT idx, text, audio_path FROM exercise_options WHERE exercise_id=? "
                                 "ORDER BY idx", (exercise_id,)).fetchall()
        return dict(ex), [dict(o) for o in opts]

    def list_exercises(self, module_id: str = "", search: str = ""):
        sql = ("SELECT e.*, m.subject_code, m.grade, m.title AS module_title FROM exercises e "
               "JOIN modules m ON m.module_id=e.module_id WHERE (e.title LIKE ? OR e.question LIKE ?)")
        like = f"%{search.strip()}%"
        args = [like, like]
        if module_id:
            sql += " AND e.module_id=?"; args.append(module_id)
        return self.conn.execute(sql + " ORDER BY m.subject_code, m.grade, m.title, e.position", args).fetchall()

    # -------------------------------------------------------------- media
    def register_media(self, rel_path: str, kind: str, size: int, sha256: str):
        with self.tx():
            self.conn.execute("INSERT OR REPLACE INTO media_assets VALUES (?,?,?,?,?)",
                              (rel_path, kind, size, sha256, now_iso()))

    # ------------------------------------------------------------ results
    def list_results(self, student_id="", subject_code="", module_id="", date_from="", date_to=""):
        sql = ("SELECT r.*, s.display_name AS student_name, e.title AS exercise_title, m.title AS module_title "
               "FROM results r JOIN students s ON s.student_id=r.student_id "
               "LEFT JOIN exercises e ON e.exercise_id=r.exercise_id "
               "LEFT JOIN modules m ON m.module_id=r.module_id WHERE 1=1")
        args = []
        for col, val in (("r.student_id", student_id), ("r.subject_code", subject_code), ("r.module_id", module_id)):
            if val:
                sql += f" AND {col}=?"; args.append(val)
        if date_from:
            sql += " AND substr(r.completed_at,1,10)>=?"; args.append(date_from)
        if date_to:
            sql += " AND substr(r.completed_at,1,10)<=?"; args.append(date_to)
        return self.conn.execute(sql + " ORDER BY r.completed_at DESC", args).fetchall()

    @staticmethod
    def summarize(rows) -> dict:
        n = len(rows)
        if n == 0:
            return {"count": 0, "success_rate": 0.0, "average_score": 0.0, "points_rate": 0.0}
        correct = sum(1 for r in rows if r["selected_answer"] == r["correct_answer"])
        return {"count": n,
                "success_rate": 100.0 * correct / n,
                "average_score": sum(r["score"] for r in rows) / n,
                "points_rate": 100.0 * sum(r["score"] for r in rows) / sum(r["max_points"] for r in rows)}

    def student_progress(self, student_id: str) -> dict:
        """Completion = distinct exercises answered / exercises available for the student's grade."""
        st = self.get_student(student_id)
        if st is None:
            raise ValidationError("unknown student")
        total = self.conn.execute(
            "SELECT COUNT(*) FROM exercises e JOIN modules m ON m.module_id=e.module_id WHERE m.grade=?",
            (st["grade"],)).fetchone()[0]
        done = self.conn.execute(
            "SELECT COUNT(DISTINCT r.exercise_id) FROM results r JOIN exercises e ON e.exercise_id=r.exercise_id "
            "JOIN modules m ON m.module_id=e.module_id WHERE r.student_id=? AND m.grade=?",
            (student_id, st["grade"])).fetchone()[0]
        out = self.summarize(self.list_results(student_id=student_id))
        out.update(exercises_done=done, exercises_available=total,
                   completion_rate=100.0 * done / total if total else 0.0)
        return out

    # ---------------------------------------------------------- dashboard
    def dashboard_stats(self) -> dict:
        c = self.conn
        one = lambda q: c.execute(q).fetchone()[0]
        rows = c.execute("SELECT selected_answer, correct_answer, score, max_points FROM results").fetchall()
        stats = self.summarize(rows)
        last = c.execute("SELECT at, status FROM sync_history ORDER BY id DESC LIMIT 1").fetchone()
        recent = c.execute(
            "SELECT s.display_name, r.exercise_id, r.score, r.max_points, r.completed_at FROM results r "
            "JOIN students s ON s.student_id=r.student_id ORDER BY r.completed_at DESC LIMIT 8").fetchall()
        return {"students": one("SELECT COUNT(*) FROM students"),
                "modules": one("SELECT COUNT(*) FROM modules"),
                "exercises": one("SELECT COUNT(*) FROM exercises"),
                "completed": stats["count"],
                "success_rate": stats["success_rate"],
                "recent": [dict(r) for r in recent],
                "last_sync": dict(last) if last else None}

    # --------------------------------------------------------------- sync
    def log_sync(self, direction: str, transport: str, status: str, device_id=None, details: str = ""):
        with self.tx():
            self.conn.execute("INSERT INTO sync_history(at,direction,transport,device_id,status,details) "
                              "VALUES (?,?,?,?,?,?)", (now_iso(), direction, transport, device_id, status, details))

    def touch_device(self, device_id: str, firmware: str = ""):
        with self.tx():
            self.conn.execute("INSERT INTO devices VALUES (?,?,?) ON CONFLICT(device_id) DO UPDATE SET "
                              "firmware=excluded.firmware, last_seen_at=excluded.last_seen_at",
                              (device_id, firmware, now_iso()))

    def record_package(self, package_id: str, version: int, created_at: str, modules: int, files: int):
        with self.tx():
            self.conn.execute("INSERT OR REPLACE INTO content_packages VALUES (?,?,?,?,?)",
                              (package_id, version, created_at, modules, files))

    def next_package_version(self) -> int:
        return self.conn.execute("SELECT COALESCE(MAX(package_version),0)+1 FROM content_packages").fetchone()[0]
