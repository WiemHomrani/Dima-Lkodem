
import json
import sqlite3
from pathlib import Path


# ================= DATABASE LOCATION =================

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "rurall​​earn.db"


# ================= CONNECTION =================

def get_connection():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# ================= INITIALIZATION =================

def initialize_database():

    connection = get_connection()
    cursor = connection.cursor()

    # STUDENTS
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            grade TEXT NOT NULL
        )
    """)

    # MODULES
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS modules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            grade TEXT NOT NULL,
            description TEXT
        )
    """)

    # EXERCISES
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            module_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            exercise_type TEXT NOT NULL,
            grade TEXT NOT NULL,
            question TEXT NOT NULL,
            image_path TEXT,
            audio_question_path TEXT,
            audio_feedback_path TEXT,
            explanation TEXT,
            points INTEGER DEFAULT 1,
            FOREIGN KEY (module_id)
                REFERENCES modules(id)
                ON DELETE CASCADE
        )
    """)
    cursor.execute("PRAGMA table_info(exercises)")
    columns = [column[1] for column in cursor.fetchall()]

    if "source" not in columns:
        cursor.execute("""
            ALTER TABLE exercises
            ADD COLUMN source TEXT NOT NULL DEFAULT 'teacher'
        """)

    # EXERCISE OPTIONS
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS exercise_options (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exercise_id INTEGER NOT NULL,
            option_text TEXT NOT NULL,
            image_path TEXT,
            audio_path TEXT,
            is_correct INTEGER DEFAULT 0,
            option_order INTEGER DEFAULT 0,
            FOREIGN KEY (exercise_id)
                REFERENCES exercises(id)
                ON DELETE CASCADE
        )
    """)

    # PREDEFINED MODULES
        # EXERCISE RESULTS
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS exercise_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            exercise_id INTEGER NOT NULL,
            selected_option_id INTEGER,
            is_correct INTEGER NOT NULL DEFAULT 0,
            points_earned INTEGER NOT NULL DEFAULT 0,
            max_points INTEGER NOT NULL DEFAULT 1,
            completed_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (student_id)
                REFERENCES students(id)
                ON DELETE CASCADE,

            FOREIGN KEY (exercise_id)
                REFERENCES exercises(id)
                ON DELETE CASCADE,

            FOREIGN KEY (selected_option_id)
                REFERENCES exercise_options(id)
                ON DELETE SET NULL
        )
    """)
    predefined_modules = [

        ("الحروف والأصوات", "Arabic"),
        ("المفردات", "Arabic"),
        ("القراءة والفهم", "Arabic"),
        ("التراكيب والتعبير", "Arabic"),

        ("Alphabet et phonétique", "French"),
        ("Vocabulaire", "French"),
        ("Lecture et compréhension", "French"),
        ("Grammaire et conjugaison", "French"),

        ("Addition et soustraction", "Mathematics"),
        ("Multiplication et division", "Mathematics"),
        ("Fractions", "Mathematics"),
        ("Géométrie et mesures", "Mathematics"),

        ("Le corps humain", "Science"),
        ("Les êtres vivants", "Science"),
        ("Matière et environnement", "Science"),
        ("Nature et phénomènes", "Science"),

        ("Alphabet and Sounds", "English"),
        ("Vocabulary", "English"),
        ("Greetings and Expressions", "English"),
        ("Simple Sentences", "English")
    ]

    for title, subject in predefined_modules:

        cursor.execute("""
            SELECT id FROM modules
            WHERE title = ? AND subject = ?
        """, (title, subject))

        if cursor.fetchone() is None:

            cursor.execute("""
                INSERT INTO modules
                (title, subject, grade, description)
                VALUES (?, ?, ?, ?)
            """, (
                title,
                subject,
                "All Grades",
                "Predefined educational module."
            ))

    connection.commit()
    connection.close()


# ================= STUDENTS =================

def add_student(first_name, last_name, grade):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO students (first_name, last_name, grade)
        VALUES (?, ?, ?)
    """, (first_name, last_name, grade))

    connection.commit()
    connection.close()


def count_students():
    return len(get_students())


def get_students():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM students
        ORDER BY id DESC
    """)

    students = cursor.fetchall()
    connection.close()

    return students


def delete_student(student_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM students WHERE id = ?
    """, (student_id,))

    connection.commit()
    connection.close()


def search_students(keyword):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM students
        WHERE first_name LIKE ?
        OR last_name LIKE ?
        OR grade LIKE ?
        ORDER BY id DESC
    """, (
        f"%{keyword}%",
        f"%{keyword}%",
        f"%{keyword}%"
    ))

    students = cursor.fetchall()
    connection.close()

    return students


# ================= MODULES =================

def add_module(title, subject, grade, description):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO modules (title, subject, grade, description)
        VALUES (?, ?, ?, ?)
    """, (title, subject, grade, description))

    connection.commit()
    connection.close()


def count_modules():
    return len(get_modules())


def get_modules():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM modules
        ORDER BY id DESC
    """)

    modules = cursor.fetchall()
    connection.close()

    return modules


def delete_module(module_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM modules WHERE id = ?
    """, (module_id,))

    connection.commit()
    connection.close()


def search_modules(keyword):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM modules
        WHERE title LIKE ?
        OR subject LIKE ?
        OR grade LIKE ?
        ORDER BY id DESC
    """, (
        f"%{keyword}%",
        f"%{keyword}%",
        f"%{keyword}%"
    ))

    modules = cursor.fetchall()
    connection.close()

    return modules


# ================= EXERCISES =================

def add_exercise(module_id, title, exercise_type, grade,
                 question, image_path=None,
                 audio_question_path=None,
                 audio_feedback_path=None,
                 explanation=None, points=1,
                 source="teacher"):

    title = (title or "").strip()
    question = (question or "").strip()
    if not title or not question:
        raise ValueError("Exercise title and question are required.")
    if exercise_type not in ("mcq_single", "multiple_choice"):
        raise ValueError("Unsupported exercise type.")
    if not 1 <= int(points) <= 100:
        raise ValueError("Points must be between 1 and 100.")

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO exercises (
            module_id, title, exercise_type, grade,
            question, image_path, audio_question_path,
            audio_feedback_path, explanation, points, source
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        module_id, title, exercise_type, grade,
        question, image_path, audio_question_path,
        audio_feedback_path, explanation, int(points), source
    ))

    exercise_id = cursor.lastrowid
    connection.commit()
    connection.close()
    return exercise_id


def update_exercise(exercise_id, module_id, title, exercise_type, grade,
                   question, image_path=None, audio_question_path=None,
                   audio_feedback_path=None, explanation=None, points=1,
                   source="teacher"):

    title = (title or "").strip()
    question = (question or "").strip()
    if not title or not question:
        raise ValueError("Exercise title and question are required.")
    if exercise_type not in ("mcq_single", "multiple_choice"):
        raise ValueError("Unsupported exercise type.")
    if not 1 <= int(points) <= 100:
        raise ValueError("Points must be between 1 and 100.")

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE exercises
        SET module_id = ?, title = ?, exercise_type = ?, grade = ?,
            question = ?, image_path = ?, audio_question_path = ?,
            audio_feedback_path = ?, explanation = ?, points = ?, source = ?
        WHERE id = ?
    """, (
        module_id, title, exercise_type, grade,
        question, image_path, audio_question_path,
        audio_feedback_path, explanation, int(points), source,
        exercise_id
    ))

    if cursor.rowcount == 0:
        connection.close()
        raise ValueError("Exercise not found.")

    connection.commit()
    connection.close()


def count_exercises():
    return len(get_exercises())


def get_exercises():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT exercises.*, modules.title, modules.subject
        FROM exercises
        JOIN modules ON exercises.module_id = modules.id
        ORDER BY exercises.id DESC
    """)

    exercises = cursor.fetchall()
    connection.close()

    return exercises


def get_module_by_id(module_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM modules WHERE id = ?
    """, (module_id,))

    module = cursor.fetchone()
    connection.close()
    return module


def delete_exercise(exercise_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM exercises WHERE id = ?
    """, (exercise_id,))

    connection.commit()
    connection.close()


def get_exercise_by_id(exercise_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT exercises.*, modules.title AS module_title, modules.subject, modules.grade AS module_grade
        FROM exercises
        JOIN modules ON exercises.module_id = modules.id
        WHERE exercises.id = ?
    """, (exercise_id,))

    exercise = cursor.fetchone()
    connection.close()
    return exercise


def validate_exercise_data(module_id, title, question, options,
                          correct_answer_index, points, explanation=""):
    errors = []
    title = (title or "").strip()
    question = (question or "").strip()
    explanation = (explanation or "").strip()

    if not module_id:
        errors.append("Please select a module.")
    if not title:
        errors.append("Exercise title is required.")
    if not question:
        errors.append("Exercise question is required.")
    if len(options) < 2:
        errors.append("At least two answer options are required.")
    if any((option or "").strip() == "" for option in options):
        errors.append("Remove empty answer options before saving.")
    if not 0 <= int(correct_answer_index) < len(options):
        errors.append("Select the correct answer from the available options.")
    if not 1 <= int(points) <= 100:
        errors.append("Points must be between 1 and 100.")
    if len(options) > 4:
        errors.append("A maximum of four answers is allowed.")

    return errors


def export_exercise_json(exercise_id):
    exercise = get_exercise_by_id(exercise_id)
    if not exercise:
        raise ValueError("Exercise not found.")

    options = get_exercise_options(exercise_id)
    normalized = []
    for order, option in enumerate(options):
        option_text = option[2] if len(option) > 2 else option[1]
        normalized.append({
            "text": option_text,
            "audio": option[4] if len(option) > 4 and option[4] else None,
            "is_correct": bool(option[5]) if len(option) > 5 else (order == 0)
        })

    errors = validate_exercise_data(
        exercise[1],
        exercise[2],
        exercise[4],
        [row[2] for row in options],
        next((index for index, option in enumerate(options) if option[5]), 0),
        exercise[10],
        exercise[9]
    )
    if errors:
        raise ValueError("; ".join(errors))

    module = get_module_by_id(exercise[1])
    subject_name = (module[2] if module else "").strip()
    export_data = {
        "module": module[1] if module else "",
        "subject": subject_name,
        "grade": module[3] if module else exercise[3],
        "title": exercise[2],
        "type": exercise[3],
        "question": exercise[4],
        "image": exercise[5],
        "audio_question": exercise[6],
        "audio_feedback": exercise[7],
        "explanation": exercise[9],
        "points": exercise[10],
        "options": [
            {
                "text": option[2],
                "image": option[3] if len(option) > 3 else None,
                "audio": option[4] if len(option) > 4 else None,
                "is_correct": bool(option[5]) if len(option) > 5 else False,
            }
            for option in options
        ],
        "correct_answer": next((index for index, option in enumerate(options) if option[5]), 0)
    }
    return export_data


def export_module_json(module_id):
    module = get_module_by_id(module_id)
    if not module:
        raise ValueError("Module not found.")

    exercises = get_exercises_by_module(module_id)
    export_data = {
        "module": module[1],
        "subject": module[2],
        "grade": module[3],
        "description": module[4],
        "exercises": [export_exercise_json(exercise[0]) for exercise in exercises]
    }
    return export_data

# ================= EXERCISE OPTIONS =================

def add_exercise_option(exercise_id, option_text,
                        is_correct=False, option_order=0,
                        image_path=None, audio_path=None):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO exercise_options (
            exercise_id, option_text, image_path,
            audio_path, is_correct, option_order
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        exercise_id,
        option_text,
        image_path,
        audio_path,
        1 if is_correct else 0,
        option_order
    ))

    connection.commit()
    connection.close()


def get_exercise_options(exercise_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM exercise_options
        WHERE exercise_id = ?
        ORDER BY option_order ASC
    """, (exercise_id,))

    options = cursor.fetchall()
    connection.close()

    return options


def delete_exercise_options(exercise_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM exercise_options WHERE exercise_id = ?
    """, (exercise_id,))

    connection.commit()
    connection.close()


def get_exercises_by_module(module_id, source=None):

    connection = get_connection()
    cursor = connection.cursor()

    if source:
        cursor.execute("""
            SELECT * FROM exercises
            WHERE module_id = ? AND source = ?
            ORDER BY id ASC
        """, (module_id, source))
    else:
        cursor.execute("""
            SELECT * FROM exercises
            WHERE module_id = ?
            ORDER BY id ASC
        """, (module_id,))

    exercises = cursor.fetchall()
    connection.close()

    return exercises


# ================= EXERCISE RESULTS =================

def add_exercise_result(student_id, exercise_id,
                        selected_option_id=None,
                        is_correct=False,
                        points_earned=0,
                        max_points=1):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO exercise_results (
            student_id,
            exercise_id,
            selected_option_id,
            is_correct,
            points_earned,
            max_points
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        student_id,
        exercise_id,
        selected_option_id,
        1 if is_correct else 0,
        points_earned,
        max_points
    ))

    connection.commit()
    connection.close()


def get_student_results(student_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            exercise_results.id,
            exercises.title,
            modules.title,
            modules.subject,
            exercise_results.is_correct,
            exercise_results.points_earned,
            exercise_results.max_points,
            exercise_results.completed_at
        FROM exercise_results
        JOIN exercises
            ON exercise_results.exercise_id = exercises.id
        JOIN modules
            ON exercises.module_id = modules.id
        WHERE exercise_results.student_id = ?
        ORDER BY exercise_results.completed_at DESC
    """, (student_id,))

    results = cursor.fetchall()
    connection.close()

    return results


def count_completed_activities():
    return len(get_all_results())


def get_filtered_results(student_id="", subject="", date_from="", date_to=""):
    connection = get_connection()
    cursor = connection.cursor()

    sql = """
        SELECT
            exercise_results.id,
            students.id AS student_id,
            students.first_name,
            students.last_name,
            exercises.id AS exercise_id,
            exercises.title AS exercise_title,
            modules.title AS module_title,
            modules.subject,
            exercise_results.is_correct,
            exercise_results.points_earned,
            exercise_results.max_points,
            exercise_results.completed_at
        FROM exercise_results
        JOIN students
            ON exercise_results.student_id = students.id
        JOIN exercises
            ON exercise_results.exercise_id = exercises.id
        JOIN modules
            ON exercises.module_id = modules.id
        WHERE 1 = 1
    """
    params = []

    if student_id:
        sql += " AND students.id = ?"
        params.append(student_id)
    if subject:
        sql += " AND modules.subject = ?"
        params.append(subject)
    if date_from:
        sql += " AND DATE(exercise_results.completed_at) >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND DATE(exercise_results.completed_at) <= ?"
        params.append(date_to)

    sql += " ORDER BY exercise_results.completed_at DESC"

    rows = cursor.execute(sql, params).fetchall()
    connection.close()
    return rows


def get_result_statistics(rows):
    total = len(rows)
    correct = sum(1 for row in rows if row[8] == 1)
    success_rate = round((correct / total) * 100, 1) if total else 0.0
    performance = 0.0
    if total:
        points_total = 0.0
        max_total = 0.0
        for row in rows:
            points_total += float(row[9] or 0)
            max_total += float(row[10] or 0)
        performance = round((points_total / max_total) * 100, 1) if max_total else 0.0
    return {
        "total_attempts": total,
        "correct_answers": correct,
        "success_rate": success_rate,
        "student_performance": performance,
    }


def get_all_results():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            exercise_results.id,
            students.first_name,
            students.last_name,
            exercises.title,
            modules.subject,
            exercise_results.is_correct,
            exercise_results.points_earned,
            exercise_results.max_points,
            exercise_results.completed_at
        FROM exercise_results
        JOIN students
            ON exercise_results.student_id = students.id
        JOIN exercises
            ON exercise_results.exercise_id = exercises.id
        JOIN modules
            ON exercises.module_id = modules.id
        ORDER BY exercise_results.completed_at DESC
    """)

    results = cursor.fetchall()
    connection.close()

    return results


def prepare_box_result_record(student_id, exercise_id, selected_option_id, is_correct,
                             points_earned, max_points, completed_at=None, extra=None):
    """Normalize a result payload from the educational box for storage in the local schema."""
    record = {
        "student_id": student_id,
        "exercise_id": exercise_id,
        "selected_option_id": selected_option_id,
        "is_correct": bool(is_correct),
        "points_earned": int(points_earned),
        "max_points": int(max_points),
        "completed_at": completed_at or __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if extra:
        record.update(extra)
    return record


def import_box_results(records):
    """Insert a list of box result dictionaries into the local results table after validation."""
    inserted = []
    for record in records:
        prepared = prepare_box_result_record(**record)
        student_id = prepared["student_id"]
        exercise_id = prepared["exercise_id"]
        if not student_id or not exercise_id:
            raise ValueError("Box result records require student_id and exercise_id.")
        if get_student(student_id) is None:
            raise ValueError(f"Unknown student: {student_id}")
        if get_exercise_by_id(exercise_id) is None:
            raise ValueError(f"Unknown exercise: {exercise_id}")
        add_exercise_result(
            student_id,
            exercise_id,
            selected_option_id=prepared.get("selected_option_id"),
            is_correct=prepared["is_correct"],
            points_earned=prepared["points_earned"],
            max_points=prepared["max_points"],
        )
        inserted.append(prepared)
    return inserted


def get_dashboard_stats():
    return {
        "students": count_students(),
        "modules": count_modules(),
        "exercises": count_exercises(),
        "completed_activities": count_completed_activities(),
    }

# ================= IMPORT DEFAULT EXERCISES =================

def import_default_exercises():

    json_path = BASE_DIR / "exercises" / "default_exercises.json"

    with open(json_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    connection = get_connection()
    cursor = connection.cursor()

    imported = 0
    skipped = 0

    for exercise in data["exercises"]:

        # FIND MODULE
        cursor.execute("""
            SELECT id FROM modules
            WHERE title = ? AND subject = ?
        """, (
            exercise["module"],
            exercise["subject"]
        ))

        module = cursor.fetchone()

        if module is None:
            print("Module introuvable :", exercise["module"])
            continue

        module_id = module[0]

        # CHECK DUPLICATES
        cursor.execute("""
            SELECT id FROM exercises
            WHERE title = ? AND module_id = ? AND source = 'default'
        """, (
            exercise["title"],
            module_id
        ))

        if cursor.fetchone() is not None:
            skipped += 1
            continue

        # INSERT EXERCISE
        cursor.execute("""
            INSERT INTO exercises (
                module_id, title, exercise_type, grade,
                question, image_path, audio_question_path,
                audio_feedback_path, explanation, points, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'default')
        """, (
            module_id,
            exercise["title"],
            exercise["type"],
            exercise["grade"],
            exercise["question"],
            exercise.get("image_path"),
            exercise.get("audio_question_path"),
            exercise.get("audio_feedback_path"),
            exercise.get("explanation"),
            exercise.get("points", 1)
        ))

        exercise_id = cursor.lastrowid

        # INSERT OPTIONS
        for index, option in enumerate(exercise.get("options", [])):

            cursor.execute("""
                INSERT INTO exercise_options (
                    exercise_id, option_text, image_path,
                    is_correct, option_order
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                exercise_id,
                option["text"],
                option.get("image_path"),
                1 if option.get("is_correct", False) else 0,
                index
            ))

        imported += 1

    connection.commit()
    connection.close()

    print("Exercices importés :", imported)
    print("Exercices ignorés (déjà existants) :", skipped)