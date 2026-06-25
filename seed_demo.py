"""
FaceAttend - Demo Data Seeder
Populates the database with sample students and lectures for testing.
Run: python seed_demo.py
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
import random

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))

import database as db

STUDENTS = [
    ("CS001", "Aarav Sharma",    "Computer Science", "2nd Year"),
    ("CS002", "Priya Patel",     "Computer Science", "2nd Year"),
    ("CS003", "Rohan Verma",     "Computer Science", "3rd Year"),
    ("CS004", "Ananya Singh",    "Computer Science", "1st Year"),
    ("CS005", "Karan Mehta",     "Computer Science", "3rd Year"),
    ("EC001", "Divya Nair",      "Electronics",      "2nd Year"),
    ("EC002", "Arjun Reddy",     "Electronics",      "2nd Year"),
    ("EC003", "Neha Gupta",      "Electronics",      "3rd Year"),
    ("ME001", "Vikram Joshi",    "Mechanical",       "1st Year"),
    ("ME002", "Sana Kapoor",     "Mechanical",       "2nd Year"),
    ("ME003", "Rahul Mishra",    "Mechanical",       "3rd Year"),
    ("CI001", "Pooja Iyer",      "Civil",            "2nd Year"),
]

SUBJECTS = [
    ("Data Structures",    "Dr. Kapoor"),
    ("DBMS",               "Prof. Sharma"),
    ("Operating Systems",  "Dr. Mehta"),
    ("Computer Networks",  "Prof. Reddy"),
    ("Machine Learning",   "Dr. Singh"),
]

STATUSES = ["Present", "Present", "Present", "Absent", "Late"]  # weighted


def seed():
    print("FaceAttend Demo Seeder")
    print("=" * 40)

    db.initialize_database()

    # Add students
    print("Adding students...")
    for roll, name, dept, year in STUDENTS:
        if not db.get_student_by_roll(roll):
            db.add_student(roll, name, dept, year, "", None)
            print(f"  + {roll} – {name}")
        else:
            print(f"  ~ {roll} – already exists")

    # Add lectures with attendance
    print("\nAdding lectures & attendance...")
    students = db.get_all_students()

    for i, (subject, faculty) in enumerate(SUBJECTS):
        dt = datetime.now() - timedelta(days=i)
        start_time = dt.replace(hour=9 + i, minute=0, second=0).strftime("%Y-%m-%d %H:%M")
        lid = db.create_lecture(subject, faculty, start_time, 60, 15)
        db.close_lecture(lid)

        # Random attendance
        for student in students:
            status = random.choice(STATUSES)
            import sqlite3
            ts = dt.replace(hour=9 + i, minute=random.randint(0, 14)).strftime("%Y-%m-%d %H:%M:%S")
            try:
                with db.get_connection() as conn:
                    conn.execute(
                        "INSERT OR IGNORE INTO attendance (lecture_id, student_id, timestamp, status) VALUES (?,?,?,?)",
                        (lid, student["student_id"], ts, status)
                    )
            except Exception:
                pass

        print(f"  + Lecture: {subject} ({start_time})")

    print("\n✓ Demo data seeded successfully!")
    print("  Run: python main.py  to start the application")


if __name__ == "__main__":
    seed()
