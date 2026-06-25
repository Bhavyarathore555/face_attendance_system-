"""
FaceAttend - Database Abstraction Layer
Handles all SQLite operations for the attendance management system.
"""

import sqlite3
import pickle
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent / "data" / "faceattend.db"


def get_connection() -> sqlite3.Connection:
    """Return a database connection with row factory enabled."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    """Create all tables if they don't exist."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS students (
                student_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no      TEXT    NOT NULL UNIQUE,
                name         TEXT    NOT NULL,
                department   TEXT    NOT NULL,
                year         TEXT    NOT NULL,
                photo_path   TEXT,
                encoding     BLOB,
                created_at   TEXT    DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS lectures (
                lecture_id        INTEGER PRIMARY KEY AUTOINCREMENT,
                subject           TEXT NOT NULL,
                faculty           TEXT NOT NULL,
                start_time        TEXT NOT NULL,
                duration_minutes  INTEGER NOT NULL DEFAULT 60,
                attendance_window INTEGER NOT NULL DEFAULT 15,
                status            TEXT NOT NULL DEFAULT 'active',
                created_at        TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS attendance (
                attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
                lecture_id    INTEGER NOT NULL,
                student_id    INTEGER NOT NULL,
                timestamp     TEXT    NOT NULL,
                status        TEXT    NOT NULL DEFAULT 'Present',
                FOREIGN KEY (lecture_id) REFERENCES lectures(lecture_id),
                FOREIGN KEY (student_id) REFERENCES students(student_id),
                UNIQUE(lecture_id, student_id)
            );

            CREATE INDEX IF NOT EXISTS idx_attendance_lecture
                ON attendance(lecture_id);
            CREATE INDEX IF NOT EXISTS idx_attendance_student
                ON attendance(student_id);
        """)
    logger.info("Database initialized at %s", DB_PATH)


# ─────────────────────────── STUDENT OPERATIONS ───────────────────────────


def add_student(
    roll_no: str, name: str, department: str, year: str, photo_path: str, encoding
) -> int:
    """Insert a new student. Returns new student_id."""
    encoding_blob = pickle.dumps(encoding) if encoding is not None else None
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO students (roll_no, name, department, year, photo_path, encoding)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (roll_no, name, department, year, photo_path, encoding_blob),
        )
        return cur.lastrowid


def update_student_encoding(student_id: int, encoding) -> None:
    """Update face encoding for a student."""
    blob = pickle.dumps(encoding) if encoding is not None else None
    with get_connection() as conn:
        conn.execute(
            "UPDATE students SET encoding = ? WHERE student_id = ?", (blob, student_id)
        )


def get_all_students() -> List[Dict]:
    """Return all students as a list of dicts."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM students ORDER BY name").fetchall()
    return [dict(r) for r in rows]


def get_student_by_roll(roll_no: str) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE roll_no = ?", (roll_no,)
        ).fetchone()
    return dict(row) if row else None


def get_student_by_id(student_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE student_id = ?", (student_id,)
        ).fetchone()
    return dict(row) if row else None


def delete_student(student_id):
    conn = get_connection()

    conn.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))

    conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))

    conn.commit()


def get_all_encodings() -> List[Tuple[int, Any]]:
    """Return list of (student_id, encoding) for all students with encodings."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT student_id, encoding FROM students WHERE encoding IS NOT NULL"
        ).fetchall()
    result = []
    for row in rows:
        try:
            enc = pickle.loads(row["encoding"])
            result.append((row["student_id"], enc))
        except Exception as e:
            logger.warning(
                "Failed to load encoding for student_id=%s: %s", row["student_id"], e
            )
    return result


# ─────────────────────────── LECTURE OPERATIONS ───────────────────────────


def create_lecture(
    subject: str,
    faculty: str,
    start_time: str,
    duration_minutes: int = 60,
    attendance_window: int = 15,
) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO lectures (subject, faculty, start_time, duration_minutes, attendance_window)
               VALUES (?, ?, ?, ?, ?)""",
            (subject, faculty, start_time, duration_minutes, attendance_window),
        )
        return cur.lastrowid


def close_lecture(lecture_id: int) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE lectures SET status = 'closed' WHERE lecture_id = ?", (lecture_id,)
        )


def get_lecture(lecture_id: int) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM lectures WHERE lecture_id = ?", (lecture_id,)
        ).fetchone()
    return dict(row) if row else None


def get_all_lectures() -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM lectures ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_active_lectures() -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM lectures WHERE status = 'active' ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


# ─────────────────────────── ATTENDANCE OPERATIONS ────────────────────────


def mark_attendance(lecture_id: int, student_id: int, status: str = "Present") -> bool:
    """
    Mark attendance for a student in a lecture.
    Returns True if newly marked, False if duplicate.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO attendance (lecture_id, student_id, timestamp, status)
                   VALUES (?, ?, ?, ?)""",
                (lecture_id, student_id, timestamp, status),
            )
        return True
    except sqlite3.IntegrityError:
        return False  # Duplicate


def mark_absent_for_lecture(lecture_id: int) -> int:
    """
    Mark all registered students not yet recorded as Absent.
    Returns count of absences marked.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        # Get all students who haven't marked attendance
        attended_ids = {
            row[0]
            for row in conn.execute(
                "SELECT student_id FROM attendance WHERE lecture_id = ?", (lecture_id,)
            ).fetchall()
        }
        all_students = conn.execute("SELECT student_id FROM students").fetchall()
        absent_ids = [r[0] for r in all_students if r[0] not in attended_ids]

        for sid in absent_ids:
            conn.execute(
                """INSERT OR IGNORE INTO attendance (lecture_id, student_id, timestamp, status)
                   VALUES (?, ?, ?, 'Absent')""",
                (lecture_id, sid, timestamp),
            )
    return len(absent_ids)


def get_attendance_for_lecture(lecture_id: int) -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT a.attendance_id, a.timestamp, a.status,
                      s.roll_no, s.name, s.department, s.year, s.student_id
               FROM attendance a
               JOIN students s ON a.student_id = s.student_id
               WHERE a.lecture_id = ?
               ORDER BY a.timestamp""",
            (lecture_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_attendance_for_student(student_id: int) -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT a.attendance_id, a.timestamp, a.status,
                      l.subject, l.faculty, l.start_time, l.lecture_id
               FROM attendance a
               JOIN lectures l ON a.lecture_id = l.lecture_id
               WHERE a.student_id = ?
               ORDER BY a.timestamp DESC""",
            (student_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_attendance_stats(lecture_id: int) -> Dict[str, int]:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        present = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE lecture_id = ? AND status = 'Present'",
            (lecture_id,),
        ).fetchone()[0]
        late = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE lecture_id = ? AND status = 'Late'",
            (lecture_id,),
        ).fetchone()[0]
        absent = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE lecture_id = ? AND status = 'Absent'",
            (lecture_id,),
        ).fetchone()[0]
    return {
        "total": total,
        "present": present,
        "late": late,
        "absent": absent,
        "percentage": round((present + late) / total * 100, 1) if total else 0,
    }


def check_already_marked(lecture_id: int, student_id: int) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM attendance WHERE lecture_id = ? AND student_id = ?",
            (lecture_id, student_id),
        ).fetchone()
    return row is not None


def get_dashboard_stats() -> Dict[str, Any]:
    with get_connection() as conn:
        total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        total_lectures = conn.execute("SELECT COUNT(*) FROM lectures").fetchone()[0]
        active_lectures = conn.execute(
            "SELECT COUNT(*) FROM lectures WHERE status = 'active'"
        ).fetchone()[0]
        today = datetime.now().strftime("%Y-%m-%d")
        today_present = conn.execute(
            """SELECT COUNT(DISTINCT student_id) FROM attendance
               WHERE date(timestamp) = ? AND status IN ('Present','Late')""",
            (today,),
        ).fetchone()[0]
    return {
        "total_students": total_students,
        "total_lectures": total_lectures,
        "active_lectures": active_lectures,
        "today_present": today_present,
    }
