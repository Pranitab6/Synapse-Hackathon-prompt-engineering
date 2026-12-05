"""SQLite database schema, persistence layer, and demo data seeding for SYNAPSE."""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from config import DB_PATH, DEFAULT_SETTINGS, ensure_directories


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def parse_iso(ts: str | None) -> datetime | None:
    """Parse an ISO-8601 string into an aware UTC datetime."""
    if not ts:
        return None
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and Row factory enabled."""
    ensure_directories()
    target = db_path or DB_PATH
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager that commits on success and rolls back on error."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    code TEXT DEFAULT '',
    description TEXT DEFAULT '',
    allocated_hours REAL NOT NULL DEFAULT 10.0,
    actual_minutes REAL NOT NULL DEFAULT 0.0,
    color_tag TEXT DEFAULT 'Soft Lavender',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS units (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    order_index INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    UNIQUE(subject_id, name COLLATE NOCASE)
);

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    unit_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    is_completed INTEGER NOT NULL DEFAULT 0,
    difficulty TEXT NOT NULL DEFAULT 'Medium',
    order_index INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (unit_id) REFERENCES units(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    UNIQUE(unit_id, name COLLATE NOCASE)
);

CREATE TABLE IF NOT EXISTS subtopics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    is_completed INTEGER NOT NULL DEFAULT 0,
    order_index INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE,
    UNIQUE(topic_id, name COLLATE NOCASE)
);

CREATE TABLE IF NOT EXISTS study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    last_resumed_at TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS break_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_type TEXT NOT NULL,
    custom_activity TEXT DEFAULT '',
    started_at TEXT NOT NULL,
    ended_at TEXT,
    last_resumed_at TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    unit_id INTEGER,
    topic_id INTEGER,
    title TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_url TEXT DEFAULT '',
    file_path TEXT DEFAULT '',
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    extracted_text TEXT DEFAULT '',
    extraction_status TEXT NOT NULL DEFAULT 'ok',
    metadata_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (unit_id) REFERENCES units(id) ON DELETE SET NULL,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    unit_id INTEGER,
    topic_id INTEGER,
    resource_id INTEGER,
    title TEXT NOT NULL,
    content_md TEXT NOT NULL,
    is_ai_generated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (unit_id) REFERENCES units(id) ON DELETE SET NULL,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL,
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS flashcards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    unit_id INTEGER,
    topic_id INTEGER,
    resource_id INTEGER,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    hint TEXT DEFAULT '',
    mastery_level TEXT NOT NULL DEFAULT 'new',
    times_reviewed INTEGER NOT NULL DEFAULT 0,
    times_correct INTEGER NOT NULL DEFAULT 0,
    last_reviewed_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (unit_id) REFERENCES units(id) ON DELETE SET NULL,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL,
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    unit_id INTEGER,
    topic_id INTEGER,
    resource_id INTEGER,
    title TEXT NOT NULL,
    difficulty TEXT NOT NULL DEFAULT 'Medium',
    question_count INTEGER NOT NULL DEFAULT 5,
    questions_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (unit_id) REFERENCES units(id) ON DELETE SET NULL,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL,
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER,
    score REAL NOT NULL,
    max_score REAL NOT NULL,
    percentage REAL NOT NULL,
    answers_json TEXT NOT NULL,
    weak_topics_json TEXT DEFAULT '[]',
    completed_at TEXT NOT NULL,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS exam_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    exam_type TEXT NOT NULL DEFAULT 'End-Semester',
    total_marks INTEGER NOT NULL DEFAULT 100,
    duration_minutes INTEGER NOT NULL DEFAULT 180,
    num_sections INTEGER NOT NULL DEFAULT 3,
    sections_json TEXT NOT NULL DEFAULT '[]',
    instructions TEXT DEFAULT '',
    source_file_path TEXT DEFAULT '',
    raw_text TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    UNIQUE(subject_id, name COLLATE NOCASE)
);

CREATE TABLE IF NOT EXISTS pyq_papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    unit_id INTEGER,
    title TEXT NOT NULL,
    semester TEXT DEFAULT '',
    exam_year INTEGER NOT NULL,
    exam_type TEXT NOT NULL DEFAULT 'End-Semester',
    file_path TEXT DEFAULT '',
    file_format TEXT DEFAULT 'text',
    extracted_text TEXT DEFAULT '',
    analysis_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (unit_id) REFERENCES units(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS pyq_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pyq_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    unit_id INTEGER,
    topic_id INTEGER,
    section_name TEXT DEFAULT 'Section A',
    question_text TEXT NOT NULL,
    marks REAL NOT NULL DEFAULT 5.0,
    question_type TEXT NOT NULL DEFAULT 'Descriptive',
    difficulty TEXT NOT NULL DEFAULT 'Medium',
    frequency_tag TEXT NOT NULL DEFAULT 'Standard',
    topic_label TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (pyq_id) REFERENCES pyq_papers(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (unit_id) REFERENCES units(id) ON DELETE SET NULL,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS sample_papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    pattern_id INTEGER,
    title TEXT NOT NULL,
    semester TEXT DEFAULT '',
    difficulty TEXT NOT NULL DEFAULT 'Mixed',
    total_marks INTEGER NOT NULL DEFAULT 60,
    duration_minutes INTEGER NOT NULL DEFAULT 120,
    config_json TEXT DEFAULT '{}',
    paper_json TEXT NOT NULL,
    answer_key_json TEXT NOT NULL DEFAULT '{}',
    is_ai_generated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (pattern_id) REFERENCES exam_patterns(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS mock_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sample_paper_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    submitted_at TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'in_progress',
    responses_json TEXT DEFAULT '{}',
    evaluation_json TEXT DEFAULT '{}',
    objective_score REAL NOT NULL DEFAULT 0.0,
    descriptive_score REAL NOT NULL DEFAULT 0.0,
    total_score REAL NOT NULL DEFAULT 0.0,
    max_score REAL NOT NULL DEFAULT 0.0,
    percentage REAL NOT NULL DEFAULT 0.0,
    weak_topics_json TEXT DEFAULT '[]',
    FOREIGN KEY (sample_paper_id) REFERENCES sample_papers(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS technique_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    technique_key TEXT NOT NULL,
    rationale TEXT DEFAULT '',
    assigned_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    UNIQUE(subject_id, technique_key)
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    qr_token TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exam_deadlines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER,
    title TEXT NOT NULL,
    due_date TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'Exam',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);
"""


def init_db(db_path: Path | None = None, seed_if_empty: bool = False) -> None:
    """Create tables if missing, migrate legacy users schema if needed, and ensure default settings."""
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)

        # Safe migration if an earlier database had users(email, display_name, ...) instead of users(username, ...)
        user_cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if user_cols and "username" not in user_cols:
            conn.execute(
                """
                CREATE TABLE users_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    qr_token TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                )
                """
            )
            if "email" in user_cols:
                conn.execute(
                    "INSERT INTO users_new (id, username, password_hash, salt, qr_token, created_at) "
                    "SELECT id, COALESCE(NULLIF(display_name, ''), email), password_hash, salt, qr_token, created_at FROM users"
                )
            conn.execute("DROP TABLE users")
            conn.execute("ALTER TABLE users_new RENAME TO users")

        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
                (k, str(v)),
            )
        count = conn.execute("SELECT COUNT(*) FROM subjects").fetchone()[0]
    if seed_if_empty and count == 0:
        seed_demo_data(db_path)


def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def get_all_settings(db_path: Path | None = None) -> dict[str, str]:
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    settings = dict(DEFAULT_SETTINGS)
    for row in rows:
        settings[row["key"]] = row["value"]
    return settings


def get_setting(key: str, default: str = "", db_path: Path | None = None) -> str:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else DEFAULT_SETTINGS.get(key, default)


def set_setting(key: str, value: Any, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )


# ---------------------------------------------------------------------------
# Subjects, Units, Topics, Subtopics
# ---------------------------------------------------------------------------

def list_subjects(db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT * FROM subjects ORDER BY name COLLATE NOCASE").fetchall()
    return _rows_to_dicts(rows)


def get_subject(subject_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()
    return dict(row) if row else None


def create_subject(
    name: str,
    code: str = "",
    description: str = "",
    allocated_hours: float = 10.0,
    color_tag: str = "Soft Lavender",
    db_path: Path | None = None,
) -> int:
    clean = name.strip()
    if not clean:
        raise ValueError("Subject name cannot be empty.")
    now = utc_now_iso()
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO subjects (name, code, description, allocated_hours, actual_minutes, color_tag, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 0.0, ?, ?, ?)",
            (clean, code.strip(), description.strip(), float(allocated_hours), color_tag, now, now),
        )
        return int(cur.lastrowid)


def update_subject(
    subject_id: int,
    name: str,
    code: str = "",
    description: str = "",
    allocated_hours: float = 10.0,
    color_tag: str = "Soft Lavender",
    db_path: Path | None = None,
) -> None:
    clean = name.strip()
    if not clean:
        raise ValueError("Subject name cannot be empty.")
    now = utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE subjects SET name = ?, code = ?, description = ?, allocated_hours = ?, color_tag = ?, updated_at = ? "
            "WHERE id = ?",
            (clean, code.strip(), description.strip(), float(allocated_hours), color_tag, now, subject_id),
        )


def delete_subject(subject_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))


def list_units(subject_id: int, db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM units WHERE subject_id = ? ORDER BY order_index, id",
            (subject_id,),
        ).fetchall()
    return _rows_to_dicts(rows)


def create_unit(subject_id: int, name: str, db_path: Path | None = None) -> int:
    clean = name.strip()
    if not clean:
        raise ValueError("Unit name cannot be empty.")
    with db_session(db_path) as conn:
        max_order = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) FROM units WHERE subject_id = ?", (subject_id,)
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO units (subject_id, name, order_index, created_at) VALUES (?, ?, ?, ?)",
            (subject_id, clean, int(max_order) + 1, utc_now_iso()),
        )
        return int(cur.lastrowid)


def rename_unit(unit_id: int, new_name: str, db_path: Path | None = None) -> None:
    clean = new_name.strip()
    if not clean:
        raise ValueError("Unit name cannot be empty.")
    with db_session(db_path) as conn:
        conn.execute("UPDATE units SET name = ? WHERE id = ?", (clean, unit_id))


def delete_unit(unit_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM units WHERE id = ?", (unit_id,))


def list_topics(
    unit_id: int | None = None,
    subject_id: int | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        if unit_id is not None:
            rows = conn.execute(
                "SELECT * FROM topics WHERE unit_id = ? ORDER BY order_index, id", (unit_id,)
            ).fetchall()
        elif subject_id is not None:
            rows = conn.execute(
                "SELECT * FROM topics WHERE subject_id = ? ORDER BY unit_id, order_index, id",
                (subject_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM topics ORDER BY subject_id, unit_id, order_index, id").fetchall()
    return _rows_to_dicts(rows)


def create_topic(
    unit_id: int,
    subject_id: int,
    name: str,
    difficulty: str = "Medium",
    db_path: Path | None = None,
) -> int:
    clean = name.strip()
    if not clean:
        raise ValueError("Topic name cannot be empty.")
    with db_session(db_path) as conn:
        max_order = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) FROM topics WHERE unit_id = ?", (unit_id,)
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO topics (unit_id, subject_id, name, is_completed, difficulty, order_index, created_at) "
            "VALUES (?, ?, ?, 0, ?, ?, ?)",
            (unit_id, subject_id, clean, difficulty, int(max_order) + 1, utc_now_iso()),
        )
        return int(cur.lastrowid)


def rename_topic(topic_id: int, new_name: str, difficulty: str | None = None, db_path: Path | None = None) -> None:
    clean = new_name.strip()
    if not clean:
        raise ValueError("Topic name cannot be empty.")
    with db_session(db_path) as conn:
        if difficulty:
            conn.execute("UPDATE topics SET name = ?, difficulty = ? WHERE id = ?", (clean, difficulty, topic_id))
        else:
            conn.execute("UPDATE topics SET name = ? WHERE id = ?", (clean, topic_id))


def set_topic_completed(topic_id: int, is_completed: bool, db_path: Path | None = None) -> None:
    completed_at = utc_now_iso() if is_completed else None
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE topics SET is_completed = ?, completed_at = ? WHERE id = ?",
            (1 if is_completed else 0, completed_at, topic_id),
        )


def delete_topic(topic_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))


def list_subtopics(topic_id: int, db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM subtopics WHERE topic_id = ? ORDER BY order_index, id", (topic_id,)
        ).fetchall()
    return _rows_to_dicts(rows)


def create_subtopic(topic_id: int, name: str, db_path: Path | None = None) -> int:
    clean = name.strip()
    if not clean:
        raise ValueError("Subtopic name cannot be empty.")
    with db_session(db_path) as conn:
        max_order = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) FROM subtopics WHERE topic_id = ?", (topic_id,)
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO subtopics (topic_id, name, is_completed, order_index, created_at) VALUES (?, ?, 0, ?, ?)",
            (topic_id, clean, int(max_order) + 1, utc_now_iso()),
        )
        return int(cur.lastrowid)


def rename_subtopic(subtopic_id: int, new_name: str, db_path: Path | None = None) -> None:
    clean = new_name.strip()
    if not clean:
        raise ValueError("Subtopic name cannot be empty.")
    with db_session(db_path) as conn:
        conn.execute("UPDATE subtopics SET name = ? WHERE id = ?", (clean, subtopic_id))


def set_subtopic_completed(subtopic_id: int, is_completed: bool, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE subtopics SET is_completed = ? WHERE id = ?",
            (1 if is_completed else 0, subtopic_id),
        )


def delete_subtopic(subtopic_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM subtopics WHERE id = ?", (subtopic_id,))


def get_subject_hierarchy(subject_id: int, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Return nested units -> topics -> subtopics with unit completion stats."""
    units = list_units(subject_id, db_path)
    topics = list_topics(subject_id=subject_id, db_path=db_path)
    with db_session(db_path) as conn:
        sub_rows = conn.execute(
            "SELECT s.* FROM subtopics s JOIN topics t ON s.topic_id = t.id "
            "WHERE t.subject_id = ? ORDER BY s.order_index, s.id",
            (subject_id,),
        ).fetchall()
    subs_by_topic: dict[int, list[dict[str, Any]]] = {}
    for s in sub_rows:
        subs_by_topic.setdefault(s["topic_id"], []).append(dict(s))

    topics_by_unit: dict[int, list[dict[str, Any]]] = {}
    for t in topics:
        t["subtopics"] = subs_by_topic.get(t["id"], [])
        topics_by_unit.setdefault(t["unit_id"], []).append(t)

    for u in units:
        u_topics = topics_by_unit.get(u["id"], [])
        u["topics"] = u_topics
        total = len(u_topics)
        done = sum(1 for t in u_topics if t["is_completed"])
        u["completed_count"] = done
        u["total_count"] = total
        u["completion_pct"] = round((done / total) * 100.0, 1) if total > 0 else 0.0
    return units


# ---------------------------------------------------------------------------
# Study Timer & Break Timer (Timestamp-based)
# ---------------------------------------------------------------------------

def compute_live_elapsed_seconds(session_row: dict[str, Any], now: datetime | None = None) -> int:
    """Compute exact elapsed seconds from accumulated duration + active timestamp delta."""
    base = int(session_row.get("duration_seconds") or 0)
    if session_row.get("status") == "running" and session_row.get("last_resumed_at"):
        ref_now = now or datetime.now(timezone.utc)
        started = parse_iso(session_row["last_resumed_at"])
        if started:
            delta = max(0, int((ref_now - started).total_seconds()))
            return base + delta
    return base


def get_active_study_session(db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT ss.*, s.name AS subject_name, t.name AS topic_name "
            "FROM study_sessions ss "
            "JOIN subjects s ON ss.subject_id = s.id "
            "LEFT JOIN topics t ON ss.topic_id = t.id "
            "WHERE ss.status IN ('running', 'paused') "
            "ORDER BY ss.id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def start_study_session(
    subject_id: int,
    topic_id: int | None = None,
    notes: str = "",
    db_path: Path | None = None,
) -> int:
    existing = get_active_study_session(db_path)
    if existing:
        raise ValueError("A study session is already active. Complete or reset it first.")
    now = utc_now_iso()
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO study_sessions "
            "(subject_id, topic_id, started_at, last_resumed_at, duration_seconds, status, notes, created_at) "
            "VALUES (?, ?, ?, ?, 0, 'running', ?, ?)",
            (subject_id, topic_id, now, now, notes.strip(), now),
        )
        return int(cur.lastrowid)


def pause_study_session(session_id: int, db_path: Path | None = None) -> int:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM study_sessions WHERE id = ?", (session_id,)).fetchone()
        if not row or row["status"] != "running":
            return int(row["duration_seconds"]) if row else 0
        elapsed = compute_live_elapsed_seconds(dict(row))
        conn.execute(
            "UPDATE study_sessions SET duration_seconds = ?, status = 'paused', last_resumed_at = NULL WHERE id = ?",
            (elapsed, session_id),
        )
        return elapsed


def resume_study_session(session_id: int, db_path: Path | None = None) -> None:
    now = utc_now_iso()
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM study_sessions WHERE id = ?", (session_id,)).fetchone()
        if not row or row["status"] != "paused":
            return
        conn.execute(
            "UPDATE study_sessions SET status = 'running', last_resumed_at = ? WHERE id = ?",
            (now, session_id),
        )


def complete_study_session(session_id: int, notes: str | None = None, db_path: Path | None = None) -> int:
    """Finish a study session and add its duration to the subject's actual_minutes."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM study_sessions WHERE id = ?", (session_id,)).fetchone()
        if not row or row["status"] == "completed":
            return 0
        elapsed = compute_live_elapsed_seconds(dict(row))
        new_notes = notes.strip() if notes is not None else row["notes"]
        conn.execute(
            "UPDATE study_sessions SET duration_seconds = ?, status = 'completed', ended_at = ?, "
            "last_resumed_at = NULL, notes = ? WHERE id = ?",
            (elapsed, now, new_notes, session_id),
        )
        added_minutes = round(elapsed / 60.0, 2)
        conn.execute(
            "UPDATE subjects SET actual_minutes = actual_minutes + ?, updated_at = ? WHERE id = ?",
            (added_minutes, now, row["subject_id"]),
        )
        return elapsed


def discard_study_session(session_id: int, db_path: Path | None = None) -> None:
    """Reset/discard an active uncompleted study session without logging subject time."""
    with db_session(db_path) as conn:
        conn.execute(
            "DELETE FROM study_sessions WHERE id = ? AND status IN ('running', 'paused')",
            (session_id,),
        )


def delete_study_session(session_id: int, db_path: Path | None = None) -> None:
    """Delete a completed study session and subtract its logged minutes from the subject."""
    with db_session(db_path) as conn:
        row = conn.execute("SELECT subject_id, duration_seconds, status FROM study_sessions WHERE id = ?", (session_id,)).fetchone()
        if not row:
            return
        if row["status"] == "completed":
            mins = round(float(row["duration_seconds"] or 0) / 60.0, 2)
            conn.execute(
                "UPDATE subjects SET actual_minutes = MAX(0.0, actual_minutes - ?), updated_at = ? WHERE id = ?",
                (mins, utc_now_iso(), row["subject_id"]),
            )
        conn.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))


def list_study_sessions(
    subject_id: int | None = None,
    limit: int = 50,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        if subject_id is not None:
            rows = conn.execute(
                "SELECT ss.*, s.name AS subject_name, t.name AS topic_name "
                "FROM study_sessions ss "
                "JOIN subjects s ON ss.subject_id = s.id "
                "LEFT JOIN topics t ON ss.topic_id = t.id "
                "WHERE ss.subject_id = ? AND ss.status = 'completed' "
                "ORDER BY ss.started_at DESC LIMIT ?",
                (subject_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT ss.*, s.name AS subject_name, t.name AS topic_name "
                "FROM study_sessions ss "
                "JOIN subjects s ON ss.subject_id = s.id "
                "LEFT JOIN topics t ON ss.topic_id = t.id "
                "WHERE ss.status = 'completed' "
                "ORDER BY ss.started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return _rows_to_dicts(rows)


def get_active_break_session(db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM break_sessions WHERE status IN ('running', 'paused') ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def start_break_session(activity_type: str, custom_activity: str = "", db_path: Path | None = None) -> int:
    existing = get_active_break_session(db_path)
    if existing:
        raise ValueError("A break timer is already active. End or reset it first.")
    now = utc_now_iso()
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO break_sessions "
            "(activity_type, custom_activity, started_at, last_resumed_at, duration_seconds, status, created_at) "
            "VALUES (?, ?, ?, ?, 0, 'running', ?)",
            (activity_type, custom_activity.strip(), now, now, now),
        )
        return int(cur.lastrowid)


def pause_break_session(break_id: int, db_path: Path | None = None) -> int:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM break_sessions WHERE id = ?", (break_id,)).fetchone()
        if not row or row["status"] != "running":
            return int(row["duration_seconds"]) if row else 0
        elapsed = compute_live_elapsed_seconds(dict(row))
        conn.execute(
            "UPDATE break_sessions SET duration_seconds = ?, status = 'paused', last_resumed_at = NULL WHERE id = ?",
            (elapsed, break_id),
        )
        return elapsed


def resume_break_session(break_id: int, db_path: Path | None = None) -> None:
    now = utc_now_iso()
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM break_sessions WHERE id = ?", (break_id,)).fetchone()
        if not row or row["status"] != "paused":
            return
        conn.execute(
            "UPDATE break_sessions SET status = 'running', last_resumed_at = ? WHERE id = ?",
            (now, break_id),
        )


def complete_break_session(break_id: int, db_path: Path | None = None) -> int:
    """Finish break session. Explicitly never adds to study_sessions or subject actual_minutes."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM break_sessions WHERE id = ?", (break_id,)).fetchone()
        if not row or row["status"] == "completed":
            return 0
        elapsed = compute_live_elapsed_seconds(dict(row))
        conn.execute(
            "UPDATE break_sessions SET duration_seconds = ?, status = 'completed', ended_at = ?, "
            "last_resumed_at = NULL WHERE id = ?",
            (elapsed, now, break_id),
        )
        return elapsed


def discard_break_session(break_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "DELETE FROM break_sessions WHERE id = ? AND status IN ('running', 'paused')",
            (break_id,),
        )


def list_break_sessions(limit: int = 30, db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM break_sessions WHERE status = 'completed' ORDER BY started_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return _rows_to_dicts(rows)


# ---------------------------------------------------------------------------
# Resources, Notes, Flashcards, Quizzes
# ---------------------------------------------------------------------------

def create_resource(
    subject_id: int,
    title: str,
    source_type: str,
    extracted_text: str,
    unit_id: int | None = None,
    topic_id: int | None = None,
    source_url: str = "",
    file_path: str = "",
    file_size_bytes: int = 0,
    extraction_status: str = "ok",
    metadata: dict[str, Any] | None = None,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO resources "
            "(subject_id, unit_id, topic_id, title, source_type, source_url, file_path, file_size_bytes, "
            "extracted_text, extraction_status, metadata_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                subject_id,
                unit_id,
                topic_id,
                title.strip(),
                source_type,
                source_url.strip(),
                file_path,
                int(file_size_bytes),
                extracted_text,
                extraction_status,
                json.dumps(metadata or {}),
                utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def list_resources(subject_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        if subject_id is not None:
            rows = conn.execute(
                "SELECT r.*, s.name AS subject_name, u.name AS unit_name, t.name AS topic_name "
                "FROM resources r "
                "JOIN subjects s ON r.subject_id = s.id "
                "LEFT JOIN units u ON r.unit_id = u.id "
                "LEFT JOIN topics t ON r.topic_id = t.id "
                "WHERE r.subject_id = ? ORDER BY r.created_at DESC",
                (subject_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT r.*, s.name AS subject_name, u.name AS unit_name, t.name AS topic_name "
                "FROM resources r "
                "JOIN subjects s ON r.subject_id = s.id "
                "LEFT JOIN units u ON r.unit_id = u.id "
                "LEFT JOIN topics t ON r.topic_id = t.id "
                "ORDER BY r.created_at DESC"
            ).fetchall()
    return _rows_to_dicts(rows)


def delete_resource(resource_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM resources WHERE id = ?", (resource_id,))


def create_note(
    subject_id: int,
    title: str,
    content_md: str,
    unit_id: int | None = None,
    topic_id: int | None = None,
    resource_id: int | None = None,
    is_ai_generated: bool = False,
    db_path: Path | None = None,
) -> int:
    now = utc_now_iso()
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO notes (subject_id, unit_id, topic_id, resource_id, title, content_md, is_ai_generated, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (subject_id, unit_id, topic_id, resource_id, title.strip(), content_md, 1 if is_ai_generated else 0, now, now),
        )
        return int(cur.lastrowid)


def update_note(note_id: int, title: str, content_md: str, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE notes SET title = ?, content_md = ?, updated_at = ? WHERE id = ?",
            (title.strip(), content_md, utc_now_iso(), note_id),
        )


def delete_note(note_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))


def list_notes(
    subject_id: int | None = None,
    topic_id: int | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    query = (
        "SELECT n.*, s.name AS subject_name, u.name AS unit_name, t.name AS topic_name "
        "FROM notes n "
        "JOIN subjects s ON n.subject_id = s.id "
        "LEFT JOIN units u ON n.unit_id = u.id "
        "LEFT JOIN topics t ON n.topic_id = t.id "
        "WHERE 1=1 "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "AND n.subject_id = ? "
        params.append(subject_id)
    if topic_id is not None:
        query += "AND n.topic_id = ? "
        params.append(topic_id)
    query += "ORDER BY n.updated_at DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



def create_flashcard(
    subject_id: int,
    question: str,
    answer: str,
    hint: str = "",
    unit_id: int | None = None,
    topic_id: int | None = None,
    resource_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO flashcards "
            "(subject_id, unit_id, topic_id, resource_id, question, answer, hint, mastery_level, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?)",
            (subject_id, unit_id, topic_id, resource_id, question.strip(), answer.strip(), hint.strip(), utc_now_iso()),
        )
        return int(cur.lastrowid)


def bulk_create_flashcards(
    subject_id: int,
    cards: list[dict[str, str]],
    unit_id: int | None = None,
    topic_id: int | None = None,
    resource_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    now = utc_now_iso()
    inserted = 0
    with db_session(db_path) as conn:
        for c in cards:
            q = (c.get("question") or "").strip()
            a = (c.get("answer") or "").strip()
            h = (c.get("hint") or "").strip()
            if not q or not a:
                continue
            conn.execute(
                "INSERT INTO flashcards "
                "(subject_id, unit_id, topic_id, resource_id, question, answer, hint, mastery_level, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?)",
                (subject_id, unit_id, topic_id, resource_id, q, a, h, now),
            )
            inserted += 1
    return inserted


def update_flashcard(card_id: int, question: str, answer: str, hint: str = "", db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE flashcards SET question = ?, answer = ?, hint = ? WHERE id = ?",
            (question.strip(), answer.strip(), hint.strip(), card_id),
        )


def record_flashcard_review(card_id: int, known: bool, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT times_reviewed, times_correct FROM flashcards WHERE id = ?", (card_id,)).fetchone()
        if not row:
            return
        reviewed = int(row["times_reviewed"]) + 1
        correct = int(row["times_correct"]) + (1 if known else 0)
        ratio = correct / reviewed
        if known and correct >= 3 and ratio >= 0.8:
            mastery = "mastered"
        elif known and correct >= 1:
            mastery = "review"
        else:
            mastery = "learning"
        conn.execute(
            "UPDATE flashcards SET times_reviewed = ?, times_correct = ?, mastery_level = ?, last_reviewed_at = ? "
            "WHERE id = ?",
            (reviewed, correct, mastery, utc_now_iso(), card_id),
        )


def delete_flashcard(card_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))


def list_flashcards(
    subject_id: int | None = None,
    topic_id: int | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    query = (
        "SELECT f.*, s.name AS subject_name, u.name AS unit_name, t.name AS topic_name "
        "FROM flashcards f "
        "JOIN subjects s ON f.subject_id = s.id "
        "LEFT JOIN units u ON f.unit_id = u.id "
        "LEFT JOIN topics t ON f.topic_id = t.id "
        "WHERE 1=1 "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "AND f.subject_id = ? "
        params.append(subject_id)
    if topic_id is not None:
        query += "AND f.topic_id = ? "
        params.append(topic_id)
    query += "ORDER BY f.created_at DESC, f.id DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



def create_quiz(
    subject_id: int,
    title: str,
    difficulty: str,
    questions: list[dict[str, Any]],
    unit_id: int | None = None,
    topic_id: int | None = None,
    resource_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO quizzes (subject_id, unit_id, topic_id, resource_id, title, difficulty, question_count, questions_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                subject_id,
                unit_id,
                topic_id,
                resource_id,
                title.strip(),
                difficulty,
                len(questions),
                json.dumps(questions),
                utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def list_quizzes(subject_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT q.*, s.name AS subject_name, u.name AS unit_name, t.name AS topic_name "
        "FROM quizzes q "
        "JOIN subjects s ON q.subject_id = s.id "
        "LEFT JOIN units u ON q.unit_id = u.id "
        "LEFT JOIN topics t ON q.topic_id = t.id "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "WHERE q.subject_id = ? "
        params.append(subject_id)
    query += "ORDER BY q.created_at DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)


def delete_quiz(quiz_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))


def delete_quiz_attempt(attempt_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM quiz_attempts WHERE id = ?", (attempt_id,))



def save_quiz_attempt(
    quiz_id: int,
    subject_id: int,
    score: float,
    max_score: float,
    answers: list[dict[str, Any]],
    weak_topics: list[str],
    topic_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    pct = round((score / max_score) * 100.0, 1) if max_score > 0 else 0.0
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO quiz_attempts (quiz_id, subject_id, topic_id, score, max_score, percentage, answers_json, weak_topics_json, completed_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                quiz_id,
                subject_id,
                topic_id,
                float(score),
                float(max_score),
                pct,
                json.dumps(answers),
                json.dumps(weak_topics),
                utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def list_quiz_attempts(subject_id: int | None = None, limit: int = 30, db_path: Path | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT qa.*, q.title AS quiz_title, q.difficulty, s.name AS subject_name, t.name AS topic_name "
        "FROM quiz_attempts qa "
        "JOIN quizzes q ON qa.quiz_id = q.id "
        "JOIN subjects s ON qa.subject_id = s.id "
        "LEFT JOIN topics t ON qa.topic_id = t.id "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "WHERE qa.subject_id = ? "
        params.append(subject_id)
    query += "ORDER BY qa.completed_at DESC LIMIT ?"
    params.append(limit)
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



# ---------------------------------------------------------------------------
# Exam Patterns, PYQs, Sample Papers, Mock Exams
# ---------------------------------------------------------------------------

def save_exam_pattern(
    subject_id: int,
    name: str,
    exam_type: str,
    total_marks: int,
    duration_minutes: int,
    sections: list[dict[str, Any]],
    instructions: str = "",
    source_file_path: str = "",
    raw_text: str = "",
    pattern_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    now = utc_now_iso()
    with db_session(db_path) as conn:
        if pattern_id is not None:
            conn.execute(
                "UPDATE exam_patterns SET subject_id = ?, name = ?, exam_type = ?, total_marks = ?, "
                "duration_minutes = ?, num_sections = ?, sections_json = ?, instructions = ?, "
                "source_file_path = ?, raw_text = ?, updated_at = ? WHERE id = ?",
                (
                    subject_id,
                    name.strip(),
                    exam_type,
                    int(total_marks),
                    int(duration_minutes),
                    len(sections),
                    json.dumps(sections),
                    instructions,
                    source_file_path,
                    raw_text,
                    now,
                    pattern_id,
                ),
            )
            return pattern_id
        cur = conn.execute(
            "INSERT INTO exam_patterns "
            "(subject_id, name, exam_type, total_marks, duration_minutes, num_sections, sections_json, "
            "instructions, source_file_path, raw_text, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                subject_id,
                name.strip(),
                exam_type,
                int(total_marks),
                int(duration_minutes),
                len(sections),
                json.dumps(sections),
                instructions,
                source_file_path,
                raw_text,
                now,
                now,
            ),
        )
        return int(cur.lastrowid)


def list_exam_patterns(subject_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT ep.*, s.name AS subject_name FROM exam_patterns ep "
        "JOIN subjects s ON ep.subject_id = s.id "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "WHERE ep.subject_id = ? "
        params.append(subject_id)
    query += "ORDER BY ep.updated_at DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



def delete_exam_pattern(pattern_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM exam_patterns WHERE id = ?", (pattern_id,))


def create_pyq_paper(
    subject_id: int,
    title: str,
    semester: str,
    exam_year: int,
    exam_type: str,
    file_path: str,
    file_format: str,
    extracted_text: str,
    analysis: dict[str, Any] | None = None,
    unit_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO pyq_papers "
            "(subject_id, unit_id, title, semester, exam_year, exam_type, file_path, file_format, extracted_text, analysis_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                subject_id,
                unit_id,
                title.strip(),
                semester.strip(),
                int(exam_year),
                exam_type,
                file_path,
                file_format,
                extracted_text,
                json.dumps(analysis or {}),
                utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def update_pyq_analysis(pyq_id: int, analysis: dict[str, Any], db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE pyq_papers SET analysis_json = ? WHERE id = ?",
            (json.dumps(analysis), pyq_id),
        )


def list_pyq_papers(subject_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT p.*, s.name AS subject_name, u.name AS unit_name "
        "FROM pyq_papers p "
        "JOIN subjects s ON p.subject_id = s.id "
        "LEFT JOIN units u ON p.unit_id = u.id "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "WHERE p.subject_id = ? "
        params.append(subject_id)
    query += "ORDER BY p.exam_year DESC, p.created_at DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



def delete_pyq_paper(pyq_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM pyq_papers WHERE id = ?", (pyq_id,))


def add_pyq_questions(
    pyq_id: int,
    subject_id: int,
    questions: list[dict[str, Any]],
    unit_id: int | None = None,
    db_path: Path | None = None,
) -> int:
    now = utc_now_iso()
    count = 0
    with db_session(db_path) as conn:
        for q in questions:
            text = (q.get("question_text") or "").strip()
            if not text:
                continue
            conn.execute(
                "INSERT INTO pyq_questions "
                "(pyq_id, subject_id, unit_id, topic_id, section_name, question_text, marks, question_type, difficulty, frequency_tag, topic_label, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    pyq_id,
                    subject_id,
                    q.get("unit_id", unit_id),
                    q.get("topic_id"),
                    q.get("section_name", "Section A"),
                    text,
                    float(q.get("marks", 5.0)),
                    q.get("question_type", "Descriptive"),
                    q.get("difficulty", "Medium"),
                    q.get("frequency_tag", "Standard"),
                    q.get("topic_label", ""),
                    now,
                ),
            )
            count += 1
    return count


def list_pyq_questions(
    subject_id: int | None = None,
    pyq_id: int | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    query = (
        "SELECT pq.*, p.title AS paper_title, p.exam_year, p.semester, s.name AS subject_name "
        "FROM pyq_questions pq "
        "JOIN pyq_papers p ON pq.pyq_id = p.id "
        "JOIN subjects s ON pq.subject_id = s.id "
        "WHERE 1=1 "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "AND pq.subject_id = ? "
        params.append(subject_id)
    if pyq_id is not None:
        query += "AND pq.pyq_id = ? "
        params.append(pyq_id)
    query += "ORDER BY p.exam_year DESC, pq.id ASC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



def update_pyq_question(
    question_id: int,
    question_text: str,
    marks: float,
    question_type: str,
    difficulty: str,
    topic_label: str,
    section_name: str,
    db_path: Path | None = None,
) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE pyq_questions SET question_text = ?, marks = ?, question_type = ?, difficulty = ?, "
            "topic_label = ?, section_name = ? WHERE id = ?",
            (question_text.strip(), float(marks), question_type, difficulty, topic_label.strip(), section_name.strip(), question_id),
        )


def delete_pyq_question(question_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM pyq_questions WHERE id = ?", (question_id,))


def save_sample_paper(
    subject_id: int,
    title: str,
    semester: str,
    difficulty: str,
    total_marks: int,
    duration_minutes: int,
    paper_data: dict[str, Any],
    answer_key: dict[str, Any],
    config_data: dict[str, Any] | None = None,
    pattern_id: int | None = None,
    is_ai_generated: bool = False,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO sample_papers "
            "(subject_id, pattern_id, title, semester, difficulty, total_marks, duration_minutes, config_json, paper_json, answer_key_json, is_ai_generated, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                subject_id,
                pattern_id,
                title.strip(),
                semester.strip(),
                difficulty,
                int(total_marks),
                int(duration_minutes),
                json.dumps(config_data or {}),
                json.dumps(paper_data),
                json.dumps(answer_key),
                1 if is_ai_generated else 0,
                utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)


def update_sample_paper(
    paper_id: int,
    title: str,
    paper_data: dict[str, Any],
    answer_key: dict[str, Any],
    db_path: Path | None = None,
) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE sample_papers SET title = ?, paper_json = ?, answer_key_json = ? WHERE id = ?",
            (title.strip(), json.dumps(paper_data), json.dumps(answer_key), paper_id),
        )


def list_sample_papers(subject_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT sp.*, s.name AS subject_name FROM sample_papers sp "
        "JOIN subjects s ON sp.subject_id = s.id "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "WHERE sp.subject_id = ? "
        params.append(subject_id)
    query += "ORDER BY sp.created_at DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



def get_sample_paper(paper_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT sp.*, s.name AS subject_name FROM sample_papers sp "
            "JOIN subjects s ON sp.subject_id = s.id WHERE sp.id = ?",
            (paper_id,),
        ).fetchone()
    return dict(row) if row else None


def delete_sample_paper(paper_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM sample_papers WHERE id = ?", (paper_id,))


def create_mock_attempt(
    sample_paper_id: int,
    subject_id: int,
    max_score: float,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO mock_attempts "
            "(sample_paper_id, subject_id, started_at, status, max_score) "
            "VALUES (?, ?, ?, 'in_progress', ?)",
            (sample_paper_id, subject_id, utc_now_iso(), float(max_score)),
        )
        return int(cur.lastrowid)


def submit_mock_attempt(
    attempt_id: int,
    duration_seconds: int,
    responses: dict[str, Any],
    evaluation: dict[str, Any],
    objective_score: float,
    descriptive_score: float,
    total_score: float,
    max_score: float,
    weak_topics: list[str],
    db_path: Path | None = None,
) -> None:
    pct = round((total_score / max_score) * 100.0, 1) if max_score > 0 else 0.0
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE mock_attempts SET submitted_at = ?, duration_seconds = ?, status = 'graded', "
            "responses_json = ?, evaluation_json = ?, objective_score = ?, descriptive_score = ?, "
            "total_score = ?, max_score = ?, percentage = ?, weak_topics_json = ? WHERE id = ?",
            (
                utc_now_iso(),
                int(duration_seconds),
                json.dumps(responses),
                json.dumps(evaluation),
                float(objective_score),
                float(descriptive_score),
                float(total_score),
                float(max_score),
                pct,
                json.dumps(weak_topics),
                attempt_id,
            ),
        )


def list_mock_attempts(subject_id: int | None = None, limit: int = 30, db_path: Path | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT ma.*, sp.title AS paper_title, s.name AS subject_name "
        "FROM mock_attempts ma "
        "JOIN sample_papers sp ON ma.sample_paper_id = sp.id "
        "JOIN subjects s ON ma.subject_id = s.id "
        "WHERE ma.status != 'in_progress' "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "AND ma.subject_id = ? "
        params.append(subject_id)
    query += "ORDER BY ma.submitted_at DESC LIMIT ?"
    params.append(limit)
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)


def delete_mock_attempt(attempt_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM mock_attempts WHERE id = ?", (attempt_id,))



# ---------------------------------------------------------------------------
# Study Techniques Assignments
# ---------------------------------------------------------------------------

def assign_technique(subject_id: int, technique_key: str, rationale: str = "", db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "INSERT INTO technique_assignments (subject_id, technique_key, rationale, assigned_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(subject_id, technique_key) DO UPDATE SET rationale = excluded.rationale, assigned_at = excluded.assigned_at",
            (subject_id, technique_key, rationale.strip(), utc_now_iso()),
        )


def unassign_technique(subject_id: int, technique_key: str, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "DELETE FROM technique_assignments WHERE subject_id = ? AND technique_key = ?",
            (subject_id, technique_key),
        )


def list_technique_assignments(subject_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT ta.*, s.name AS subject_name FROM technique_assignments ta "
        "JOIN subjects s ON ta.subject_id = s.id "
    )
    params: list[Any] = []
    if subject_id is not None:
        query += "WHERE ta.subject_id = ? "
        params.append(subject_id)
    query += "ORDER BY ta.assigned_at DESC"
    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return _rows_to_dicts(rows)



# ---------------------------------------------------------------------------
# User Accounts (Username + Password + QR Login — no email or phone required)
# ---------------------------------------------------------------------------

def _hash_password(password: str, salt: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return dk.hex()


def create_user_account(
    username: str,
    password: str,
    allow_qr_only: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Create an account with just a username (or auto QR username) + password and return its QR token."""
    clean_user = (username or "").strip()
    if not clean_user:
        if allow_qr_only:
            clean_user = f"student_{secrets.token_hex(3)}"
        else:
            raise ValueError("Please pick a username.")
    if len(clean_user) < 2:
        raise ValueError("Username must be at least 2 characters long.")
    if len(password or "") < 4:
        raise ValueError("Password must be at least 4 characters long.")

    salt = secrets.token_hex(16)
    pwd_hash = _hash_password(password, salt)
    qr_token = f"SYNAPSE-QR:{secrets.token_urlsafe(24)}"
    now = utc_now_iso()

    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, salt, qr_token, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (clean_user, pwd_hash, salt, qr_token, now),
        )
        uid = int(cur.lastrowid)
    return {
        "id": uid,
        "username": clean_user,
        "qr_token": qr_token,
        "created_at": now,
    }


def authenticate_user_password(username: str, password: str, db_path: Path | None = None) -> dict[str, Any] | None:
    clean_user = (username or "").strip()
    if not clean_user or not password:
        return None
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ? COLLATE NOCASE", (clean_user,)).fetchone()
    if not row:
        return None
    if _hash_password(password, row["salt"]) == row["password_hash"]:
        return {k: row[k] for k in ("id", "username", "qr_token", "created_at")}
    return None


def authenticate_user_qr(qr_token: str, db_path: Path | None = None) -> dict[str, Any] | None:
    clean_tok = (qr_token or "").strip()
    if not clean_tok:
        return None
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE qr_token = ?", (clean_tok,)).fetchone()
    if not row:
        return None
    return {k: row[k] for k in ("id", "username", "qr_token", "created_at")}


def get_user(user_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT id, username, qr_token, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def update_user_password(user_id: int, new_password: str, db_path: Path | None = None) -> None:
    if len(new_password or "") < 4:
        raise ValueError("Password must be at least 4 characters long.")
    salt = secrets.token_hex(16)
    pwd_hash = _hash_password(new_password, salt)
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
            (pwd_hash, salt, user_id),
        )


def rotate_user_qr_token(user_id: int, db_path: Path | None = None) -> str:
    new_tok = f"SYNAPSE-QR:{secrets.token_urlsafe(24)}"
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE users SET qr_token = ? WHERE id = ?",
            (new_tok, user_id),
        )
    return new_tok


def delete_user_account(user_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


# ---------------------------------------------------------------------------
# Upcoming Exams & Deadlines
# ---------------------------------------------------------------------------

def create_exam_deadline(
    title: str,
    due_date: str,
    subject_id: int | None = None,
    kind: str = "Exam",
    notes: str = "",
    db_path: Path | None = None,
) -> int:
    clean = (title or "").strip()
    if not clean:
        raise ValueError("Title cannot be empty.")
    with db_session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO exam_deadlines (subject_id, title, due_date, kind, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (subject_id, clean, due_date, kind, (notes or "").strip(), utc_now_iso()),
        )
        return int(cur.lastrowid)


def list_exam_deadlines(db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT ed.*, COALESCE(s.name, 'General') AS subject_name "
            "FROM exam_deadlines ed "
            "LEFT JOIN subjects s ON ed.subject_id = s.id "
            "ORDER BY ed.due_date ASC, ed.id ASC"
        ).fetchall()
    return _rows_to_dicts(rows)


def delete_exam_deadline(deadline_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM exam_deadlines WHERE id = ?", (deadline_id,))


# ---------------------------------------------------------------------------
# Export / Import / Reset / Demo Seed
# ---------------------------------------------------------------------------

EXPORT_TABLES = [
    "subjects",
    "units",
    "topics",
    "subtopics",
    "study_sessions",
    "break_sessions",
    "resources",
    "notes",
    "flashcards",
    "quizzes",
    "quiz_attempts",
    "exam_patterns",
    "pyq_papers",
    "pyq_questions",
    "sample_papers",
    "mock_attempts",
    "technique_assignments",
    "app_settings",
    "users",
    "exam_deadlines",
]


def export_all_data(db_path: Path | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"exported_at": utc_now_iso(), "app": "SYNAPSE", "tables": {}}
    with db_session(db_path) as conn:
        for tbl in EXPORT_TABLES:
            rows = conn.execute(f"SELECT * FROM {tbl}").fetchall()
            payload["tables"][tbl] = _rows_to_dicts(rows)
    return payload


def import_all_data(payload: dict[str, Any], db_path: Path | None = None) -> None:
    if "tables" not in payload or not isinstance(payload["tables"], dict):
        raise ValueError("Invalid SYNAPSE backup file: missing 'tables' dictionary.")
    tables = payload["tables"]
    with db_session(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = OFF;")
        for tbl in reversed(EXPORT_TABLES):
            conn.execute(f"DELETE FROM {tbl}")
        for tbl in EXPORT_TABLES:
            rows = tables.get(tbl, [])
            if not rows:
                continue
            cols = list(rows[0].keys())
            placeholders = ", ".join(["?"] * len(cols))
            col_names = ", ".join(cols)
            for row in rows:
                conn.execute(
                    f"INSERT INTO {tbl} ({col_names}) VALUES ({placeholders})",
                    [row.get(c) for c in cols],
                )
        conn.execute("PRAGMA foreign_keys = ON;")


def reset_database(load_demo: bool = False, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = OFF;")
        for tbl in reversed(EXPORT_TABLES):
            conn.execute(f"DELETE FROM {tbl}")
        conn.execute("DELETE FROM sqlite_sequence")
        conn.execute("PRAGMA foreign_keys = ON;")
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (k, str(v)))
    if load_demo:
        seed_demo_data(db_path)


def seed_demo_data(db_path: Path | None = None) -> None:
    """Populate realistic sample university study data for immediate exploration."""
    now = datetime.now(timezone.utc)
    with db_session(db_path) as conn:
        existing = conn.execute("SELECT COUNT(*) FROM subjects").fetchone()[0]
        if existing > 0:
            return

    # 1. Subjects
    dsa_id = create_subject(
        "Data Structures & Algorithms",
        code="CS301",
        description="Core algorithmic problem solving, trees, graphs, and dynamic programming.",
        allocated_hours=24.0,
        color_tag="Soft Lavender",
        db_path=db_path,
    )
    dbms_id = create_subject(
        "Database Management Systems",
        code="CS304",
        description="Relational algebra, normalization, SQL query optimization, and transactions.",
        allocated_hours=18.0,
        color_tag="Sage & Mint",
        db_path=db_path,
    )
    os_id = create_subject(
        "Operating Systems",
        code="CS306",
        description="Process scheduling, deadlocks, memory management, and file systems.",
        allocated_hours=16.0,
        color_tag="Muted Peach",
        db_path=db_path,
    )

    # 2. Units, Topics, Subtopics
    u_dsa_1 = create_unit(dsa_id, "Unit 1: Asymptotic Analysis & Recursion", db_path=db_path)
    u_dsa_2 = create_unit(dsa_id, "Unit 2: Trees & Balanced Search Trees", db_path=db_path)
    u_dsa_3 = create_unit(dsa_id, "Unit 3: Graph Algorithms & Dynamic Programming", db_path=db_path)

    t1 = create_topic(u_dsa_1, dsa_id, "Big-O, Theta & Omega Notations", "Easy", db_path=db_path)
    set_topic_completed(t1, True, db_path=db_path)
    create_subtopic(t1, "Time vs Space Complexity Trade-offs", db_path=db_path)
    t2 = create_topic(u_dsa_1, dsa_id, "Master Theorem & Recurrence Relations", "Medium", db_path=db_path)
    set_topic_completed(t2, True, db_path=db_path)
    t3 = create_topic(u_dsa_2, dsa_id, "AVL Tree Rotations", "Medium", db_path=db_path)
    set_topic_completed(t3, True, db_path=db_path)
    t4 = create_topic(u_dsa_2, dsa_id, "Red-Black Trees & B-Trees", "Hard", db_path=db_path)
    t5 = create_topic(u_dsa_3, dsa_id, "Dijkstra & Bellman-Ford Shortest Paths", "Medium", db_path=db_path)
    t6 = create_topic(u_dsa_3, dsa_id, "Dynamic Programming: Knapsack & LCS", "Hard", db_path=db_path)

    u_dbms_1 = create_unit(dbms_id, "Unit 1: ER Modeling & Relational Algebra", db_path=db_path)
    u_dbms_2 = create_unit(dbms_id, "Unit 2: Normalization & Functional Dependencies", db_path=db_path)
    t7 = create_topic(u_dbms_1, dbms_id, "ER to Relational Schema Mapping", "Easy", db_path=db_path)
    set_topic_completed(t7, True, db_path=db_path)
    t8 = create_topic(u_dbms_2, dbms_id, "1NF, 2NF, 3NF and BCNF Decomposition", "Hard", db_path=db_path)
    t9 = create_topic(u_dbms_2, dbms_id, "ACID Properties & Two-Phase Locking", "Medium", db_path=db_path)

    u_os_1 = create_unit(os_id, "Unit 1: CPU Scheduling & Synchronization", db_path=db_path)
    u_os_2 = create_unit(os_id, "Unit 2: Deadlocks & Virtual Memory", db_path=db_path)
    t10 = create_topic(u_os_1, os_id, "Round Robin & Multilevel Queue Scheduling", "Easy", db_path=db_path)
    set_topic_completed(t10, True, db_path=db_path)
    t11 = create_topic(u_os_2, os_id, "Banker's Algorithm for Deadlock Avoidance", "Medium", db_path=db_path)
    t12 = create_topic(u_os_2, os_id, "Page Replacement (LRU, Optimal, FIFO)", "Medium", db_path=db_path)

    # 3. Sample Study & Break Sessions
    with db_session(db_path) as conn:
        sample_sessions = [
            (dsa_id, t3, (now - timedelta(days=2, hours=2)).isoformat(), (now - timedelta(days=2, hours=1)).isoformat(), 3600, "Practiced LL, RR, LR, RL AVL rotations."),
            (dsa_id, t6, (now - timedelta(days=1, hours=3)).isoformat(), (now - timedelta(days=1, hours=1, minutes=30)).isoformat(), 5400, "Solved 0/1 Knapsack DP table."),
            (dbms_id, t8, (now - timedelta(days=1, hours=5)).isoformat(), (now - timedelta(days=1, hours=4)).isoformat(), 3600, "Reviewed BCNF lossless join check."),
            (os_id, t10, (now - timedelta(hours=6)).isoformat(), (now - timedelta(hours=5)).isoformat(), 3600, "Gantt charts for SRTF and Round Robin."),
        ]
        for sid, tid, st_at, en_at, dur, note in sample_sessions:
            conn.execute(
                "INSERT INTO study_sessions (subject_id, topic_id, started_at, ended_at, duration_seconds, status, notes, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'completed', ?, ?)",
                (sid, tid, st_at, en_at, dur, note, st_at),
            )
            conn.execute(
                "UPDATE subjects SET actual_minutes = actual_minutes + ? WHERE id = ?",
                (round(dur / 60.0, 2), sid),
            )

        conn.execute(
            "INSERT INTO break_sessions (activity_type, custom_activity, started_at, ended_at, duration_seconds, status, created_at) "
            "VALUES ('Walking', '', ?, ?, 600, 'completed', ?)",
            ((now - timedelta(hours=4, minutes=50)).isoformat(), (now - timedelta(hours=4, minutes=40)).isoformat(), now.isoformat()),
        )

    # 4. Sample Resource & Notes
    res_id = create_resource(
        dsa_id,
        "AVL Tree Rotations & Balance Factors (Sample)",
        "text",
        "An AVL tree is a self-balancing binary search tree where the balance factor of every node "
        "(height(left) - height(right)) lies in {-1, 0, +1}. Four rotation cases restore balance after insertion or deletion: "
        "LL (single right rotation), RR (single left rotation), LR (left then right), and RL (right then left). "
        "Search, insertion, and deletion all run in O(log n) worst-case time.",
        unit_id=u_dsa_2,
        topic_id=t3,
        db_path=db_path,
    )

    create_note(
        dsa_id,
        "AVL Trees Quick Revision Sheet",
        "## AVL Tree Core Concepts\n\n"
        "- **Definition**: Height-balanced Binary Search Tree.\n"
        "- **Balance Factor Formula**: `BF(node) = height(left) - height(right)`\n"
        "- **Valid Range**: `{-1, 0, +1}`\n\n"
        "### Four Rotation Cases\n"
        "1. **LL Imbalance**: Perform Single Right Rotation.\n"
        "2. **RR Imbalance**: Perform Single Left Rotation.\n"
        "3. **LR Imbalance**: Left Rotate child, then Right Rotate ancestor.\n"
        "4. **RL Imbalance**: Right Rotate child, then Left Rotate ancestor.\n\n"
        "> **Key Takeaway**: Worst-case time complexity for lookup, insert, and delete remains O(log n).",
        unit_id=u_dsa_2,
        topic_id=t3,
        resource_id=res_id,
        is_ai_generated=False,
        db_path=db_path,
    )

    # 5. Sample Flashcards
    bulk_create_flashcards(
        dsa_id,
        [
            {"question": "What is the allowed balance factor range in an AVL tree?", "answer": "-1, 0, or +1 (calculated as height(left) - height(right)).", "hint": "Three integer values"},
            {"question": "Which rotation fixes an LR imbalance?", "answer": "A Left Rotation on the left child followed by a Right Rotation on the unbalanced node.", "hint": "Double rotation"},
            {"question": "What is the worst-case search complexity of an AVL tree?", "answer": "O(log n), because height is strictly bounded by O(log n).", "hint": "Logarithmic"},
        ],
        unit_id=u_dsa_2,
        topic_id=t3,
        resource_id=res_id,
        db_path=db_path,
    )
    bulk_create_flashcards(
        dbms_id,
        [
            {"question": "When is a relation in BCNF (Boyce-Codd Normal Form)?", "answer": "For every non-trivial functional dependency X -> Y, X must be a superkey.", "hint": "Stronger than 3NF"},
        ],
        unit_id=u_dbms_2,
        topic_id=t8,
        db_path=db_path,
    )

    # 6. Sample Quiz & Attempt
    sample_qs = [
        {
            "question": "What is the maximum height difference allowed between left and right subtrees in an AVL tree?",
            "options": ["0", "1", "2", "log(n)"],
            "correct_index": 1,
            "explanation": "AVL trees enforce |height(left) - height(right)| <= 1 at every node.",
            "topic": "AVL Tree Rotations",
        },
        {
            "question": "Which algorithm fails when a graph contains negative-weight edges?",
            "options": ["Bellman-Ford", "Dijkstra's Algorithm", "Floyd-Warshall", "Kruskal's Algorithm"],
            "correct_index": 1,
            "explanation": "Dijkstra's greedy choice assumes edge weights are non-negative.",
            "topic": "Dijkstra & Bellman-Ford Shortest Paths",
        },
        {
            "question": "Which technique solves 0/1 Knapsack in O(nW) pseudo-polynomial time?",
            "options": ["Greedy Choice", "Dynamic Programming", "Binary Search", "Topological Sort"],
            "correct_index": 1,
            "explanation": "0/1 Knapsack exhibits overlapping subproblems and optimal substructure, suited for DP.",
            "topic": "Dynamic Programming: Knapsack & LCS",
        },
    ]
    quiz_id = create_quiz(
        dsa_id,
        "DSA Midterm Readiness Quiz",
        "Medium",
        sample_qs,
        unit_id=u_dsa_3,
        topic_id=t6,
        db_path=db_path,
    )
    save_quiz_attempt(
        quiz_id,
        dsa_id,
        score=2.0,
        max_score=3.0,
        answers=[
            {"q_index": 0, "selected": 1, "correct": 1, "is_correct": True},
            {"q_index": 1, "selected": 0, "correct": 1, "is_correct": False},
            {"q_index": 2, "selected": 1, "correct": 1, "is_correct": True},
        ],
        weak_topics=["Dijkstra & Bellman-Ford Shortest Paths", "Dynamic Programming: Knapsack & LCS"],
        topic_id=t6,
        db_path=db_path,
    )

    # 7. Sample Exam Pattern, PYQ, Sample Paper & Mock Attempt
    pattern_sections = [
        {"name": "Section A: Objective MCQs", "question_type": "MCQ", "num_questions": 4, "marks_per_question": 2, "compulsory": True, "internal_choice": False, "notes": "Answer all 4 MCQs."},
        {"name": "Section B: Short Descriptive", "question_type": "Short Answer", "num_questions": 2, "marks_per_question": 6, "compulsory": False, "internal_choice": True, "notes": "Attempt any 2 of 3 (or internal OR choice)."},
        {"name": "Section C: Long Analytical", "question_type": "Long Answer", "num_questions": 2, "marks_per_question": 10, "compulsory": False, "internal_choice": True, "notes": "Attempt 2 detailed problems with step-by-step analysis."},
    ]
    pat_id = save_exam_pattern(
        dsa_id,
        "University Mid-Sem Pattern (40 Marks)",
        "Mid-Semester",
        total_marks=40,
        duration_minutes=90,
        sections=pattern_sections,
        instructions="All sections are mandatory. Show step-by-step complexity derivation and dry runs.",
        db_path=db_path,
    )

    pyq_id = create_pyq_paper(
        dsa_id,
        "CS301 End-Semester Paper 2024",
        "Semester 5",
        2024,
        "End-Semester",
        file_path="",
        file_format="sample",
        extracted_text="Q1. Explain Master Theorem with an example. Q2. Perform AVL insertion for 10, 20, 30, 25. Q3. Compare Dijkstra and Bellman-Ford.",
        analysis={
            "summary": "High focus on Asymptotic Recurrences, AVL Rotations, and Shortest Path Algorithms.",
            "recurring_topics": ["AVL Tree Rotations", "Dynamic Programming: Knapsack & LCS", "Dijkstra & Bellman-Ford Shortest Paths"],
            "difficulty_breakdown": {"Easy": 20, "Medium": 50, "Hard": 30},
        },
        db_path=db_path,
    )
    add_pyq_questions(
        pyq_id,
        dsa_id,
        [
            {"section_name": "Section A", "question_text": "State the three cases of the Master Theorem and solve T(n) = 2T(n/2) + n.", "marks": 6, "question_type": "Short Answer", "difficulty": "Medium", "frequency_tag": "Frequently Repeated", "topic_label": "Master Theorem & Recurrence Relations"},
            {"section_name": "Section B", "question_text": "Insert keys 10, 20, 30, 15, 25 into an initially empty AVL tree, labeling every rotation.", "marks": 10, "question_type": "Long Answer", "difficulty": "Medium", "frequency_tag": "Frequently Repeated", "topic_label": "AVL Tree Rotations"},
            {"section_name": "Section C", "question_text": "Trace 0/1 Knapsack dynamic programming table for capacity W=7 and items (w=[1,3,4,5], v=[1,4,5,7]).", "marks": 10, "question_type": "Long Answer", "difficulty": "Hard", "frequency_tag": "High Weightage", "topic_label": "Dynamic Programming: Knapsack & LCS"},
        ],
        db_path=db_path,
    )

    sample_paper_data = {
        "disclaimer": "Practice paper generated from your syllabus and exam pattern for revision only. It does not predict actual examination questions.",
        "instructions": "All sections are mandatory. Show step-by-step complexity derivation.",
        "sections": [
            {
                "name": "Section A: Objective MCQs",
                "questions": [
                    {
                        "id": "A1",
                        "type": "MCQ",
                        "marks": 2,
                        "topic": "AVL Tree Rotations",
                        "origin": "New Question",
                        "question": "Which rotation is applied when a node is inserted into the right subtree of the left child?",
                        "options": ["LL Rotation", "RR Rotation", "LR Rotation", "RL Rotation"],
                    },
                    {
                        "id": "A2",
                        "type": "MCQ",
                        "marks": 2,
                        "topic": "Big-O, Theta & Omega Notations",
                        "origin": "New Question",
                        "question": "What is the tightest asymptotic upper bound for binary search on a sorted array of n elements?",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                    },
                ],
            },
            {
                "name": "Section B: Short Descriptive",
                "questions": [
                    {
                        "id": "B1",
                        "type": "Short Answer",
                        "marks": 6,
                        "topic": "Master Theorem & Recurrence Relations",
                        "origin": "Modified Historical",
                        "question": "Using the Master Theorem, solve T(n) = 4T(n/2) + n^2 and explain which case applies.",
                    },
                ],
            },
            {
                "name": "Section C: Long Analytical",
                "questions": [
                    {
                        "id": "C1",
                        "type": "Long Answer",
                        "marks": 10,
                        "topic": "Dynamic Programming: Knapsack & LCS",
                        "origin": "Exact Historical",
                        "question": "Trace the 0/1 Knapsack dynamic programming table for capacity W=7 and items (w=[1,3,4,5], v=[1,4,5,7]).",
                    },
                ],
            },
        ],
    }
    sample_answer_key = {
        "A1": {"correct_index": 2, "model_answer": "LR Rotation (Left-Right double rotation).", "marking_scheme": "2 marks for correct choice."},
        "A2": {"correct_index": 1, "model_answer": "O(log n).", "marking_scheme": "2 marks for correct choice."},
        "B1": {"model_answer": "Here a=4, b=2, f(n)=n^2, n^(log_2 4)=n^2. By Case 2, T(n) = Theta(n^2 log n).", "marking_scheme": "2m identifying a,b,f(n); 2m comparing n^log_b(a); 2m final Theta bound."},
        "C1": {"model_answer": "Construct 5x8 DP table; optimal value is 9 using weights 3 and 4 (values 4 + 5).", "marking_scheme": "3m recurrence; 5m DP table; 2m item backtracking."},
    }
    sp_id = save_sample_paper(
        dsa_id,
        "CS301 Practice Paper #1 (Demo)",
        "Semester 5",
        "Medium",
        total_marks=20,
        duration_minutes=45,
        paper_data=sample_paper_data,
        answer_key=sample_answer_key,
        config_data={"units": ["Unit 1", "Unit 2", "Unit 3"], "mode": "demo"},
        pattern_id=pat_id,
        is_ai_generated=False,
        db_path=db_path,
    )
    mock_id = create_mock_attempt(sp_id, dsa_id, 20.0, db_path=db_path)
    submit_mock_attempt(
        mock_id,
        duration_seconds=1850,
        responses={"A1": 2, "A2": 1, "B1": "By Case 2 of Master Theorem, T(n) = Theta(n^2 log n).", "C1": "Partial DP table constructed."},
        evaluation={"A1": {"awarded": 2, "max": 2}, "A2": {"awarded": 2, "max": 2}, "B1": {"awarded": 5, "max": 6}, "C1": {"awarded": 5, "max": 10}},
        objective_score=4.0,
        descriptive_score=10.0,
        total_score=14.0,
        max_score=20.0,
        weak_topics=["Dynamic Programming: Knapsack & LCS"],
        db_path=db_path,
    )

    # 8. Technique Assignments
    assign_technique(dsa_id, "feynman", "Ideal for grasping AVL rotations and DP state transitions.", db_path=db_path)
    assign_technique(dsa_id, "practice_testing", "High problem-solving weightage benefits from timed practice.", db_path=db_path)
    assign_technique(dbms_id, "active_recall", "Great for memorizing normal form rules and SQL properties.", db_path=db_path)
    assign_technique(os_id, "spaced_repetition", "Helps retain scheduling algorithms and page replacement policies.", db_path=db_path)
