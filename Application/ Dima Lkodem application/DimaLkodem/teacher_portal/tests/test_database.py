import sqlite3

import pytest

from teacher_portal.core.ids import is_valid_id
from teacher_portal.database import schema
from teacher_portal.database.repo import Repository, ValidationError


def test_migration_is_idempotent_and_preserves_data(tmp_path):
    path = str(tmp_path / "a.db")
    c = schema.connect(path); schema.migrate(c)
    r = Repository(c); sid = r.add_student("Amel", 1)
    c.close()
    c2 = schema.connect(path); schema.migrate(c2)           # reopening must not reset anything
    assert Repository(c2).get_student(sid)["display_name"] == "Amel"
    assert c2.execute("PRAGMA user_version").fetchone()[0] == 1
    assert c2.execute("SELECT COUNT(*) FROM subjects").fetchone()[0] == 5


def test_newer_database_is_refused(tmp_path):
    c = schema.connect(str(tmp_path / "n.db")); schema.migrate(c)
    c.execute("PRAGMA user_version = 99")
    with pytest.raises(RuntimeError):
        schema.migrate(c)


def test_foreign_keys_enforced(repo):
    with pytest.raises(sqlite3.IntegrityError):
        repo.conn.execute("INSERT INTO exercise_options VALUES ('EX-00000000',0,'x',NULL)")


def test_student_crud_and_search(repo):
    sid = repo.add_student("Yassine Ben Ali", 3, "3B", "1234")
    assert is_valid_id("student", sid)
    assert repo.list_students("yass")[0]["student_id"] == sid
    repo.update_student(sid, "Yassine B.", 4, "4A")           # pin=None keeps the PIN
    s = repo.get_student(sid)
    assert (s["display_name"], s["grade"]) == ("Yassine B.", 4) and s["pin_sha256"]
    repo.update_student(sid, "Yassine B.", 4, "4A", pin="")   # '' removes it
    assert repo.get_student(sid)["pin_sha256"] is None
    repo.delete_student(sid)
    assert repo.get_student(sid) is None


@pytest.mark.parametrize("name,grade,pin", [("", 1, ""), ("x" * 31, 1, ""), ("A", 7, ""), ("A", 1, "12"), ("A", 1, "abcd")])
def test_student_validation(repo, name, grade, pin):
    with pytest.raises(ValidationError):
        repo.add_student(name, grade, "", pin)


def test_student_ids_are_unique(repo):
    assert len({repo.add_student(f"S{i}", 1) for i in range(50)}) == 50


def test_module_crud_filters_and_version(repo):
    mid = repo.add_module("arabic", 1, "Alphabet")
    assert repo.list_modules(subject_code="arabic")[0]["module_id"] == mid
    assert repo.list_modules(subject_code="french") == []
    repo.update_module(mid, "arabic", 1, "Alphabet 2")
    assert repo.get_module(mid)["module_version"] == 2
    with pytest.raises(ValidationError):
        repo.add_module("klingon", 1, "x")
    repo.delete_module(mid)
    assert repo.get_module(mid) is None


def test_exercise_crud(populated):
    r, e1 = populated["repo"], populated["e1"]
    ex, opts = r.get_exercise(e1)
    assert ex["correct_answer"] == 1 and len(opts) == 3
    r.save_exercise(exercise_id=e1, module_id=populated["mid"], title="T", question="Q",
                    options=[{"text": "a"}, {"text": "b"}], correct_answer=0, points=2)
    assert len(r.get_exercise(e1)[1]) == 2
    r.delete_exercise(e1)
    assert r.get_exercise(e1) is None
    assert r.conn.execute("SELECT COUNT(*) FROM exercise_options WHERE exercise_id=?", (e1,)).fetchone()[0] == 0


@pytest.mark.parametrize("opts,correct,points", [
    ([{"text": "a"}], 0, 1), ([{"text": "a"}, {"text": ""}], 0, 1),
    ([{"text": "a"}, {"text": "b"}], 2, 1), ([{"text": "a"}, {"text": "b"}], 0, 0)])
def test_exercise_validation(populated, opts, correct, points):
    with pytest.raises(ValidationError):
        populated["repo"].save_exercise(exercise_id=None, module_id=populated["mid"], title="t", question="q",
                                        options=opts, correct_answer=correct, points=points)


def test_delete_module_cascades_exercises_only(populated):
    r = populated["repo"]
    r.delete_module(populated["mid"])
    assert r.list_exercises() == []
    assert r.get_student(populated["sid"]) is not None


def test_transaction_rolls_back(repo):
    with pytest.raises(RuntimeError):
        with repo.tx():
            repo.conn.execute("INSERT INTO devices VALUES ('BOX-1','f','now')")
            raise RuntimeError
    assert repo.conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 0
