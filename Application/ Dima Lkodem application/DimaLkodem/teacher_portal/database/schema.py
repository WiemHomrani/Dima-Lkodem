"""SQLite schema with safe, versioned migrations (PRAGMA user_version).

Migrations only ever move forward and never drop user data.
"""
import sqlite3

SUBJECTS = [
    ("arabic", "العربية", "Arabe", "Arabic"),
    ("french", "الفرنسية", "Français", "French"),
    ("mathematics", "الرياضيات", "Mathématiques", "Mathematics"),
    ("science", "العلوم", "Sciences", "Science"),
    ("english", "الإنجليزية", "Anglais", "English"),
]

MIGRATION_1 = """
CREATE TABLE students (
    student_id   TEXT PRIMARY KEY CHECK (student_id GLOB 'STU-????????'),
    display_name TEXT NOT NULL CHECK (length(display_name) BETWEEN 1 AND 30),
    grade        INTEGER NOT NULL CHECK (grade BETWEEN 1 AND 6),
    class_name   TEXT NOT NULL DEFAULT '',
    pin_sha256   TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE TABLE subjects (
    code    TEXT PRIMARY KEY,
    name_ar TEXT NOT NULL, name_fr TEXT NOT NULL, name_en TEXT NOT NULL
);
CREATE TABLE modules (
    module_id      TEXT PRIMARY KEY CHECK (module_id GLOB 'MOD-????????'),
    subject_code   TEXT NOT NULL REFERENCES subjects(code),
    grade          INTEGER NOT NULL CHECK (grade BETWEEN 1 AND 6),
    title          TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 80),
    description    TEXT NOT NULL DEFAULT '',
    module_version INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
CREATE INDEX idx_modules_subject_grade ON modules(subject_code, grade);
CREATE TABLE exercises (
    exercise_id            TEXT PRIMARY KEY CHECK (exercise_id GLOB 'EX-????????'),
    module_id              TEXT NOT NULL REFERENCES modules(module_id) ON DELETE CASCADE,
    title                  TEXT NOT NULL,
    question               TEXT NOT NULL,
    type                   TEXT NOT NULL DEFAULT 'mcq_single',
    correct_answer         INTEGER NOT NULL CHECK (correct_answer BETWEEN 0 AND 3),
    points                 INTEGER NOT NULL CHECK (points BETWEEN 1 AND 100),
    explanation            TEXT NOT NULL DEFAULT '',
    image_path             TEXT,
    question_audio         TEXT,
    feedback_correct_audio TEXT,
    feedback_wrong_audio   TEXT,
    position               INTEGER NOT NULL DEFAULT 0,
    created_at             TEXT NOT NULL,
    updated_at             TEXT NOT NULL
);
CREATE INDEX idx_exercises_module ON exercises(module_id, position);
CREATE TABLE exercise_options (
    exercise_id TEXT NOT NULL REFERENCES exercises(exercise_id) ON DELETE CASCADE,
    idx         INTEGER NOT NULL CHECK (idx BETWEEN 0 AND 3),
    text        TEXT NOT NULL,
    audio_path  TEXT,
    PRIMARY KEY (exercise_id, idx)
);
CREATE TABLE media_assets (
    rel_path TEXT PRIMARY KEY,
    kind     TEXT NOT NULL CHECK (kind IN ('image','audio')),
    size     INTEGER NOT NULL,
    sha256   TEXT NOT NULL,
    added_at TEXT NOT NULL
);
CREATE TABLE devices (
    device_id    TEXT PRIMARY KEY,
    firmware     TEXT,
    last_seen_at TEXT NOT NULL
);
CREATE TABLE content_packages (
    package_id      TEXT NOT NULL,
    package_version INTEGER NOT NULL,
    created_at      TEXT NOT NULL,
    module_count    INTEGER NOT NULL,
    file_count      INTEGER NOT NULL,
    PRIMARY KEY (package_id, package_version)
);
CREATE TABLE results (
    result_id       TEXT PRIMARY KEY,
    device_id       TEXT NOT NULL,
    student_id      TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    exercise_id     TEXT NOT NULL,
    module_id       TEXT NOT NULL,
    subject_code    TEXT NOT NULL,
    package_id      TEXT,
    selected_answer INTEGER NOT NULL,
    correct_answer  INTEGER NOT NULL,
    score           INTEGER NOT NULL,
    max_points      INTEGER NOT NULL,
    attempt         INTEGER NOT NULL,
    completed_at    TEXT NOT NULL,
    time_trusted    INTEGER NOT NULL DEFAULT 1,
    imported_at     TEXT NOT NULL
);
CREATE INDEX idx_results_student ON results(student_id);
CREATE INDEX idx_results_module ON results(module_id);
CREATE INDEX idx_results_date ON results(completed_at);
CREATE TABLE sync_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    at          TEXT NOT NULL,
    direction   TEXT NOT NULL CHECK (direction IN ('to_box','from_box')),
    transport   TEXT NOT NULL,
    device_id   TEXT,
    status      TEXT NOT NULL,
    details     TEXT NOT NULL DEFAULT ''
);
"""

MIGRATIONS = [MIGRATION_1]


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None)  # explicit transactions
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL" if path != ":memory:" else "PRAGMA journal_mode = MEMORY")
    return conn


def migrate(conn: sqlite3.Connection) -> int:
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    if current > len(MIGRATIONS):
        raise RuntimeError(f"Database is newer (v{current}) than this application (v{len(MIGRATIONS)}).")
    for version in range(current, len(MIGRATIONS)):
        try:
            conn.execute("BEGIN")
            for stmt in _split(MIGRATIONS[version]):
                conn.execute(stmt)
            if version == 0:
                conn.executemany("INSERT INTO subjects VALUES (?,?,?,?)", SUBJECTS)
            conn.execute(f"PRAGMA user_version = {version + 1}")
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return len(MIGRATIONS)


def _split(script: str):
    return [s.strip() for s in script.split(";") if s.strip()]
