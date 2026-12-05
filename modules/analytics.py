"""Dynamic academic analytics computed from live SQLite records."""

from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

import database as db


def get_subject_statistics(db_path: Path | None = None) -> list[dict[str, Any]]:
    """Compute real per-subject completion, study hours, remaining hours, and assessment averages."""
    subjects = db.list_subjects(db_path)
    topics = db.list_topics(db_path=db_path)
    quiz_attempts = db.list_quiz_attempts(limit=200, db_path=db_path)
    mock_attempts = db.list_mock_attempts(limit=200, db_path=db_path)

    topics_by_sub: dict[int, list[dict[str, Any]]] = {}
    for t in topics:
        topics_by_sub.setdefault(t["subject_id"], []).append(t)

    quiz_scores_by_sub: dict[int, list[float]] = {}
    for qa in quiz_attempts:
        quiz_scores_by_sub.setdefault(qa["subject_id"], []).append(float(qa["percentage"]))

    mock_scores_by_sub: dict[int, list[float]] = {}
    for ma in mock_attempts:
        mock_scores_by_sub.setdefault(ma["subject_id"], []).append(float(ma["percentage"]))

    results: list[dict[str, Any]] = []
    for s in subjects:
        sid = s["id"]
        sub_topics = topics_by_sub.get(sid, [])
        total_t = len(sub_topics)
        done_t = sum(1 for t in sub_topics if t["is_completed"])
        completion_pct = round((done_t / total_t) * 100.0, 1) if total_t > 0 else 0.0

        allocated_hrs = float(s.get("allocated_hours") or 0.0)
        actual_mins = float(s.get("actual_minutes") or 0.0)
        actual_hrs = round(actual_mins / 60.0, 2)
        remaining_hrs = round(max(0.0, allocated_hrs - actual_hrs), 2)

        q_list = quiz_scores_by_sub.get(sid, [])
        m_list = mock_scores_by_sub.get(sid, [])

        results.append(
            {
                "subject_id": sid,
                "subject_name": s["name"],
                "code": s.get("code", ""),
                "allocated_hours": allocated_hrs,
                "actual_hours": actual_hrs,
                "actual_minutes": round(actual_mins, 1),
                "remaining_hours": remaining_hrs,
                "completed_topics": done_t,
                "total_topics": total_t,
                "pending_topics": total_t - done_t,
                "completion_pct": completion_pct,
                "avg_quiz_pct": round(sum(q_list) / len(q_list), 1) if q_list else None,
                "avg_mock_pct": round(sum(m_list) / len(m_list), 1) if m_list else None,
            }
        )
    return results


def get_overall_statistics(db_path: Path | None = None) -> dict[str, Any]:
    """Aggregate platform-wide metrics from live subject, topic, session, and goal records."""
    sub_stats = get_subject_statistics(db_path)
    settings = db.get_all_settings(db_path)

    total_subjects = len(sub_stats)
    total_topics = sum(s["total_topics"] for s in sub_stats)
    completed_topics = sum(s["completed_topics"] for s in sub_stats)
    pending_topics = total_topics - completed_topics
    overall_completion_pct = round((completed_topics / total_topics) * 100.0, 1) if total_topics > 0 else 0.0

    total_actual_minutes = sum(s["actual_minutes"] for s in sub_stats)
    total_actual_hours = round(total_actual_minutes / 60.0, 2)
    total_allocated_hours = round(sum(s["allocated_hours"] for s in sub_stats), 2)

    weekly_goal = float(settings.get("weekly_study_goal_hours") or 25.0)
    target_syllabus = float(settings.get("target_syllabus_pct") or 85.0)

    quiz_attempts = db.list_quiz_attempts(limit=50, db_path=db_path)
    mock_attempts = db.list_mock_attempts(limit=50, db_path=db_path)

    avg_quiz = round(sum(a["percentage"] for a in quiz_attempts) / len(quiz_attempts), 1) if quiz_attempts else None
    avg_mock = round(sum(a["percentage"] for a in mock_attempts) / len(mock_attempts), 1) if mock_attempts else None

    return {
        "total_subjects": total_subjects,
        "total_topics": total_topics,
        "completed_topics": completed_topics,
        "pending_topics": pending_topics,
        "overall_completion_pct": overall_completion_pct,
        "total_actual_hours": total_actual_hours,
        "total_actual_minutes": round(total_actual_minutes, 1),
        "total_allocated_hours": total_allocated_hours,
        "weekly_goal_hours": weekly_goal,
        "target_syllabus_pct": target_syllabus,
        "avg_quiz_pct": avg_quiz,
        "avg_mock_pct": avg_mock,
    }


def get_weak_topics_and_recommendations(db_path: Path | None = None) -> dict[str, Any]:
    """Identify weak topics from quiz/mock attempts + hard pending topics, and generate revision suggestions."""
    weak_counter: Counter[str] = Counter()
    weak_details: dict[str, list[str]] = {}

    for qa in db.list_quiz_attempts(limit=50, db_path=db_path):
        try:
            w_list = json.loads(qa.get("weak_topics_json") or "[]")
        except json.JSONDecodeError:
            w_list = []
        for wt in w_list:
            clean = str(wt).strip()
            if clean:
                weak_counter[clean] += 1
                weak_details.setdefault(clean, []).append(f"Quiz '{qa['quiz_title']}' ({qa['percentage']}%)")

    for ma in db.list_mock_attempts(limit=50, db_path=db_path):
        try:
            w_list = json.loads(ma.get("weak_topics_json") or "[]")
        except json.JSONDecodeError:
            w_list = []
        for wt in w_list:
            clean = str(wt).strip()
            if clean:
                weak_counter[clean] += 2  # Weight mock exam gaps higher
                weak_details.setdefault(clean, []).append(f"Mock '{ma['paper_title']}' ({ma['percentage']}%)")

    notes = db.list_notes(db_path=db_path)
    flashcards = db.list_flashcards(db_path=db_path)
    subjects_map = {s["id"]: s["name"] for s in db.list_subjects(db_path)}

    weak_topics: list[dict[str, Any]] = []
    for topic_name, weight in weak_counter.most_common(8):
        matching_cards = [
            f for f in flashcards
            if (f.get("topic_name") or "").lower() == topic_name.lower()
            or topic_name.lower() in f.get("question", "").lower()
        ]
        matching_notes = [
            n for n in notes
            if (n.get("topic_name") or "").lower() == topic_name.lower()
            or topic_name.lower() in n.get("title", "").lower()
        ]
        weak_topics.append(
            {
                "topic": topic_name,
                "priority_score": weight,
                "sources": weak_details.get(topic_name, []),
                "flashcards_count": len(matching_cards),
                "notes_count": len(matching_notes),
            }
        )

    recommendations: list[str] = []
    for wt in weak_topics[:4]:
        msg = f"Revise **{wt['topic']}** (flagged in {', '.join(wt['sources'][:2])})."
        if wt["flashcards_count"] > 0:
            msg += f" Practice its {wt['flashcards_count']} saved flashcards."
        elif wt["notes_count"] > 0:
            msg += f" Review your {wt['notes_count']} saved note(s) and generate flashcards."
        else:
            msg += " Upload material in AI Study Assistant to generate structured notes & a quick MCQ drill."
        recommendations.append(msg)

    # Also check pending hard topics & under-studied subjects
    for t in db.list_topics(db_path=db_path):
        if not t["is_completed"] and t.get("difficulty") == "Hard":
            sname = subjects_map.get(t["subject_id"], "Subject")
            recommendations.append(
                f"Schedule a focused **Feynman Technique** session for hard pending topic **{t['name']}** ({sname})."
            )
            if len(recommendations) >= 6:
                break

    for s in get_subject_statistics(db_path):
        if s["allocated_hours"] > 0 and s["actual_hours"] < s["allocated_hours"] * 0.25 and s["pending_topics"] > 0:
            recommendations.append(
                f"**{s['subject_name']}** has {s['remaining_hours']}h remaining allocated time and {s['pending_topics']} pending topics — start a study timer block today."
            )

    return {
        "weak_topics": weak_topics,
        "recommendations": recommendations[:7],
    }


def get_study_activity_dataframe(db_path: Path | None = None) -> pd.DataFrame:
    """Build a date-indexed DataFrame of study minutes for optional charts."""
    study_rows = db.list_study_sessions(limit=200, db_path=db_path)

    daily: dict[str, dict[str, float]] = {}
    for s in study_rows:
        day = (s.get("started_at") or "")[:10]
        if not day:
            continue
        daily.setdefault(day, {"Date": day, "Study Minutes": 0.0})
        daily[day]["Study Minutes"] += round(float(s.get("duration_seconds") or 0) / 60.0, 1)

    if not daily:
        return pd.DataFrame(columns=["Date", "Study Minutes"])
    return pd.DataFrame(sorted(daily.values(), key=lambda r: r["Date"]))


def get_study_streak_and_today(db_path: Path | None = None) -> dict[str, Any]:
    """Compute today's studied minutes/hours and consecutive active study-day streak from real sessions."""
    sessions = db.list_study_sessions(limit=500, db_path=db_path)
    settings = db.get_all_settings(db_path)
    daily_goal_hours = float(settings.get("daily_study_goal_hours") or 4.0)

    today = datetime.now(timezone.utc).date()
    today_str = today.isoformat()
    today_seconds = 0
    active_days: set[date] = set()

    for s in sessions:
        day_txt = (s.get("started_at") or "")[:10]
        if not day_txt:
            continue
        try:
            d_obj = date.fromisoformat(day_txt)
        except ValueError:
            continue
        active_days.add(d_obj)
        if day_txt == today_str:
            today_seconds += int(s.get("duration_seconds") or 0)

    # Streak counts consecutive days up to today (or starting from yesterday if not studied yet today)
    streak = 0
    cursor = today if today in active_days else (today - timedelta(days=1))
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)

    today_minutes = round(today_seconds / 60.0, 1)
    today_hours = round(today_minutes / 60.0, 2)
    daily_goal_pct = min(100.0, round((today_hours / daily_goal_hours) * 100.0, 1)) if daily_goal_hours > 0 else 0.0

    return {
        "today_minutes": today_minutes,
        "today_hours": today_hours,
        "daily_goal_hours": daily_goal_hours,
        "daily_goal_pct": daily_goal_pct,
        "streak_days": streak,
        "total_active_days": len(active_days),
        "total_sessions": len(sessions),
    }


def search_workspace(query: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Search across subjects, topics, notes, flashcards, quizzes, and past papers."""
    q = (query or "").strip().lower()
    if not q:
        return []

    results: list[dict[str, Any]] = []
    subjects_map = {s["id"]: s["name"] for s in db.list_subjects(db_path)}

    for s in db.list_subjects(db_path):
        hay = f"{s['name']} {s.get('code', '')} {s.get('description', '')}".lower()
        if q in hay:
            results.append(
                {
                    "kind": "Subject",
                    "title": s["name"],
                    "subtitle": s.get("code") or "Subject",
                    "target_page": "Subjects & Syllabus",
                    "subject_id": s["id"],
                }
            )

    for t in db.list_topics(db_path=db_path):
        if q in t["name"].lower():
            results.append(
                {
                    "kind": "Topic",
                    "title": t["name"],
                    "subtitle": f"{subjects_map.get(t['subject_id'], 'Subject')} · {'Done' if t['is_completed'] else 'Pending'}",
                    "target_page": "Subjects & Syllabus",
                    "subject_id": t["subject_id"],
                }
            )

    for n in db.list_notes(db_path=db_path):
        if q in n["title"].lower() or q in (n.get("content_md") or "").lower():
            results.append(
                {
                    "kind": "Note",
                    "title": n["title"],
                    "subtitle": n["subject_name"],
                    "target_page": "AI Study Assistant",
                    "ai_subtab": "Notes Maker",
                    "note_id": n["id"],
                }
            )

    for f in db.list_flashcards(db_path=db_path):
        if q in f["question"].lower() or q in f["answer"].lower():
            results.append(
                {
                    "kind": "Flashcard",
                    "title": f["question"][:65],
                    "subtitle": f"{f['subject_name']} · {f['mastery_level']}",
                    "target_page": "AI Study Assistant",
                    "ai_subtab": "Flashcards",
                }
            )

    for qz in db.list_quizzes(db_path=db_path):
        if q in qz["title"].lower():
            results.append(
                {
                    "kind": "Quiz",
                    "title": qz["title"],
                    "subtitle": f"{qz['subject_name']} · {qz['difficulty']}",
                    "target_page": "AI Study Assistant",
                    "ai_subtab": "Quizzes & Practice",
                    "quiz_id": qz["id"],
                }
            )

    for pyq in db.list_pyq_papers(db_path=db_path):
        if q in pyq["title"].lower() or q in str(pyq.get("exam_year", "")):
            results.append(
                {
                    "kind": "Past Paper",
                    "title": pyq["title"],
                    "subtitle": f"{pyq['subject_name']} · {pyq['exam_year']}",
                    "target_page": "Exam Preparation Studio",
                }
            )

    return results[:15]


def get_workspace_notifications(db_path: Path | None = None) -> list[dict[str, str]]:
    """Build real notifications from active timers, upcoming deadlines, and weak topics."""
    notes: list[dict[str, str]] = []
    today_d = datetime.now(timezone.utc).date()

    active_sess = db.get_active_study_session(db_path)
    if active_sess:
        mins = db.compute_live_elapsed_seconds(active_sess) // 60
        notes.append(
            {
                "kind": "Timer",
                "message": f"Study timer active for {active_sess['subject_name']} ({mins} min elapsed).",
            }
        )

    for d in db.list_exam_deadlines(db_path):
        try:
            diff = (date.fromisoformat(d["due_date"]) - today_d).days
        except ValueError:
            continue
        if 0 <= diff <= 7:
            when = "today" if diff == 0 else ("tomorrow" if diff == 1 else f"in {diff} days")
            notes.append(
                {
                    "kind": "Deadline",
                    "message": f"{d['title']} ({d['subject_name']}) is due {when} ({d['due_date']}).",
                }
            )

    insights = get_weak_topics_and_recommendations(db_path)
    if insights["weak_topics"]:
        top_wt = ", ".join(w["topic"] for w in insights["weak_topics"][:2])
        notes.append({"kind": "Review", "message": f"Weak topics flagged for review: {top_wt}."})

    return notes


def get_study_vs_break_dataframe(db_path: Path | None = None) -> pd.DataFrame:
    """Build a date-indexed DataFrame of study minutes vs break minutes for charts."""
    study_rows = db.list_study_sessions(limit=200, db_path=db_path)
    break_rows = db.list_break_sessions(limit=200, db_path=db_path)

    daily: dict[str, dict[str, float]] = {}
    for s in study_rows:
        day = (s.get("started_at") or "")[:10]
        if not day:
            continue
        daily.setdefault(day, {"Date": day, "Study Minutes": 0.0, "Break Minutes": 0.0})
        daily[day]["Study Minutes"] += round(float(s.get("duration_seconds") or 0) / 60.0, 1)

    for b in break_rows:
        day = (b.get("started_at") or "")[:10]
        if not day:
            continue
        daily.setdefault(day, {"Date": day, "Study Minutes": 0.0, "Break Minutes": 0.0})
        daily[day]["Break Minutes"] += round(float(b.get("duration_seconds") or 0) / 60.0, 1)

    if not daily:
        return pd.DataFrame(columns=["Date", "Study Minutes", "Break Minutes"])
    df = pd.DataFrame(sorted(daily.values(), key=lambda r: r["Date"]))
    return df
