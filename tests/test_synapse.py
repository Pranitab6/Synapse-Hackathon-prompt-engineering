"""Automated test suite for SYNAPSE core modules and services."""

from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from docx import Document as DocxDocument
from pptx import Presentation

# Ensure synapse/ is importable
SYNAPSE_DIR = Path(__file__).resolve().parent.parent
if str(SYNAPSE_DIR) not in sys.path:
    sys.path.insert(0, str(SYNAPSE_DIR))

import database as db
from config import STUDY_UPLOAD_EXTENSIONS
from modules import analytics, techniques
from services import ai_service, file_processing, pdf_generator, youtube_service


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_synapse.db"
    db.init_db(db_path=db_file, seed_if_empty=False)
    return db_file


def test_seed_demo_data_and_overall_stats(tmp_path: Path) -> None:
    db_file = tmp_path / "seeded.db"
    db.init_db(db_path=db_file, seed_if_empty=True)

    overall = analytics.get_overall_statistics(db_path=db_file)
    assert overall["total_subjects"] == 3
    assert overall["total_topics"] >= 10
    assert overall["completed_topics"] >= 4
    assert overall["total_actual_hours"] > 0


def test_syllabus_hierarchy_and_completion(temp_db: Path) -> None:
    sid = db.create_subject("Algorithms", code="CS201", allocated_hours=20.0, db_path=temp_db)
    uid = db.create_unit(sid, "Unit 1: Sorting", db_path=temp_db)
    t1 = db.create_topic(uid, sid, "Merge Sort", "Medium", db_path=temp_db)
    t2 = db.create_topic(uid, sid, "Quick Sort", "Medium", db_path=temp_db)
    sub1 = db.create_subtopic(t1, "Divide and Conquer Recurrence", db_path=temp_db)

    db.set_topic_completed(t1, True, db_path=temp_db)
    db.set_subtopic_completed(sub1, True, db_path=temp_db)

    hierarchy = db.get_subject_hierarchy(sid, db_path=temp_db)
    assert len(hierarchy) == 1
    assert hierarchy[0]["completion_pct"] == 50.0
    assert hierarchy[0]["topics"][0]["subtopics"][0]["is_completed"] == 1

    db.rename_topic(t2, "Randomized Quick Sort", "Hard", db_path=temp_db)
    topics = db.list_topics(unit_id=uid, db_path=temp_db)
    assert any(t["name"] == "Randomized Quick Sort" for t in topics)


def test_study_timer_and_break_isolation(temp_db: Path) -> None:
    sid = db.create_subject("Physics", allocated_hours=10.0, db_path=temp_db)

    # Start study session and simulate 30 minutes elapsed via timestamp
    sess_id = db.start_study_session(sid, notes="Wave optics", db_path=temp_db)
    thirty_mins_ago = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    with db.db_session(temp_db) as conn:
        conn.execute(
            "UPDATE study_sessions SET started_at = ?, last_resumed_at = ? WHERE id = ?",
            (thirty_mins_ago, thirty_mins_ago, sess_id),
        )

    paused_secs = db.pause_study_session(sess_id, db_path=temp_db)
    assert 1790 <= paused_secs <= 1810

    db.resume_study_session(sess_id, db_path=temp_db)
    completed_secs = db.complete_study_session(sess_id, db_path=temp_db)
    assert completed_secs >= 1790

    sub = db.get_subject(sid, db_path=temp_db)
    assert 29.5 <= sub["actual_minutes"] <= 30.5

    # Break timer MUST NOT increment subject actual_minutes
    brk_id = db.start_break_session("Walking", db_path=temp_db)
    ten_mins_ago = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    with db.db_session(temp_db) as conn:
        conn.execute(
            "UPDATE break_sessions SET started_at = ?, last_resumed_at = ? WHERE id = ?",
            (ten_mins_ago, ten_mins_ago, brk_id),
        )
    brk_secs = db.complete_break_session(brk_id, db_path=temp_db)
    assert brk_secs >= 590

    sub_after_break = db.get_subject(sid, db_path=temp_db)
    assert sub_after_break["actual_minutes"] == sub["actual_minutes"]


def test_docx_and_pptx_extraction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(file_processing, "UPLOADS_DIR", tmp_path / "uploads")

    # Build DOCX in memory
    doc = DocxDocument()
    doc.add_heading("Normalization", level=1)
    doc.add_paragraph("BCNF requires every determinant to be a superkey.")
    docx_buf = io.BytesIO()
    doc.save(docx_buf)

    res_docx = file_processing.process_and_save_upload(
        "notes.docx", docx_buf.getvalue(), STUDY_UPLOAD_EXTENSIONS, category="resources"
    )
    assert res_docx.status == "ok"
    assert "BCNF requires every determinant" in res_docx.extracted_text

    # Build PPTX in memory
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "CPU Scheduling"
    slide.placeholders[1].text = "Round Robin uses fixed time quantum."
    pptx_buf = io.BytesIO()
    prs.save(pptx_buf)

    res_pptx = file_processing.process_and_save_upload(
        "slides.pptx", pptx_buf.getvalue(), STUDY_UPLOAD_EXTENSIONS, category="resources"
    )
    assert res_pptx.status == "ok"
    assert "[Slide 1]" in res_pptx.extracted_text
    assert "Round Robin" in res_pptx.extracted_text

    # Reject unsupported extension
    with pytest.raises(ValueError):
        file_processing.process_and_save_upload("bad.exe", b"123", STUDY_UPLOAD_EXTENSIONS)


def test_youtube_url_parsing() -> None:
    assert youtube_service.extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert youtube_service.extract_youtube_video_id("https://youtu.be/dQw4w9WgXcQ?t=10") == "dQw4w9WgXcQ"
    assert youtube_service.extract_youtube_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert youtube_service.extract_youtube_video_id("https://example.com/not-youtube") is None


def test_youtube_non_english_translation_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    import types

    class _FakeTranslated:
        def fetch(self):
            return [{"text": "Welcome to calculus integration.", "start": 0.0}]

    class _FakeHindiTranscript:
        language_code = "hi"
        is_generated = True
        is_translatable = True

        def translate(self, lang: str):
            assert lang == "en"
            return _FakeTranslated()

    class _FakeTranscriptList(list):
        def find_transcript(self, langs):
            raise RuntimeError("No English captions")

    class _FakeYTApi:
        def list(self, vid: str):
            return _FakeTranscriptList([_FakeHindiTranscript()])

    fake_mod = types.SimpleNamespace(YouTubeTranscriptApi=_FakeYTApi)
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", fake_mod)

    ok, vid, txt, msg = youtube_service.fetch_youtube_transcript("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert ok is True
    assert vid == "dQw4w9WgXcQ"
    assert "Welcome to calculus integration" in txt
    assert "translated to English" in msg


def test_demo_ai_notes_flashcards_quiz_and_sample_paper(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    sample_text = (
        "Dijkstra's algorithm finds shortest paths from a source vertex in graphs with non-negative weights. "
        "Bellman-Ford relaxes all edges V-1 times and detects negative weight cycles."
    )
    notes_res = ai_service.generate_structured_notes(sample_text, "Algorithms", "Shortest Paths")
    assert notes_res["mode"] == "demo"
    assert "Demo Mode" in notes_res["notes_md"]

    cards_res = ai_service.generate_flashcards(sample_text, "Algorithms", "Shortest Paths", count=4)
    assert len(cards_res["cards"]) >= 2

    quiz_res = ai_service.generate_mcq_quiz(sample_text, "Algorithms", "Shortest Paths", difficulty="Hard", count=4)
    assert len(quiz_res["questions"]) == 4
    assert all(len(q["options"]) == 4 for q in quiz_res["questions"])

    pattern = {
        "total_marks": 30,
        "duration_minutes": 60,
        "instructions": "Attempt all questions.",
        "sections": [
            {"name": "Section A", "question_type": "MCQ", "num_questions": 5, "marks_per_question": 2, "compulsory": True, "internal_choice": False},
            {"name": "Section B", "question_type": "Long Answer", "num_questions": 2, "marks_per_question": 10, "compulsory": False, "internal_choice": True},
        ],
    }
    sp_out = ai_service.generate_sample_paper(
        "Algorithms",
        pattern,
        ["Dijkstra", "Bellman-Ford"],
        [],
        {"difficulty": "Hard", "repeat_mode": "Include Repeated"},
    )
    paper = sp_out["paper"]
    total_marks = sum(q["marks"] for sec in paper["sections"] for q in sec["questions"])
    assert total_marks == 30
    assert "never claims that generated papers predict actual examination" in paper["disclaimer"].lower()
    for sec in paper["sections"]:
        for q in sec["questions"]:
            assert q["origin"] in {"Exact Historical", "Modified Historical", "New Question"}

    # Generate PDF from paper + answer key
    pdf_bytes = pdf_generator.generate_sample_paper_pdf(
        {"title": "Test Paper", "subject_name": "Algorithms", "total_marks": 30, "duration_minutes": 60, "difficulty": "Hard"},
        paper,
        sp_out["answer_key"],
        include_answers=True,
    )
    assert pdf_bytes.startswith(b"%PDF")


def test_export_import_and_techniques(temp_db: Path) -> None:
    sid = db.create_subject("Operating Systems", allocated_hours=12.0, db_path=temp_db)
    db.assign_technique(sid, "feynman", "Great for synchronization concepts", db_path=temp_db)

    exported = db.export_all_data(db_path=temp_db)
    db.reset_database(load_demo=False, db_path=temp_db)
    assert db.list_subjects(db_path=temp_db) == []

    db.import_all_data(exported, db_path=temp_db)
    restored = db.list_subjects(db_path=temp_db)
    assert len(restored) == 1
    assert restored[0]["name"] == "Operating Systems"
    assert len(techniques.TECHNIQUES) == 14
    assert len(techniques.TECHNIQUE_CATEGORIES) == 4
    assert all("summary_4line" in t for t in techniques.TECHNIQUES.values())


def test_username_password_and_qr_login(temp_db: Path) -> None:
    from services import auth_qr_service

    # 1. Username + password account (no email/phone)
    user1 = db.create_user_account("prani_dev", "pass1234", allow_qr_only=False, db_path=temp_db)
    assert user1["username"] == "prani_dev"
    assert db.authenticate_user_password("prani_dev", "pass1234", db_path=temp_db) is not None
    assert db.authenticate_user_password("prani_dev", "wrong", db_path=temp_db) is None

    # 2. Password-only QR account + PNG encode/decode + direct QR login
    user2 = db.create_user_account("", "secret99", allow_qr_only=True, db_path=temp_db)
    assert user2["username"].startswith("student_")
    qr_png = auth_qr_service.generate_qr_png(user2["qr_token"])
    assert qr_png.startswith(b"\x89PNG")

    decoded_tok = auth_qr_service.decode_qr_from_image_bytes(qr_png)
    assert decoded_tok == user2["qr_token"]
    logged_in = db.authenticate_user_qr(decoded_tok, db_path=temp_db)
    assert logged_in is not None
    assert logged_in["id"] == user2["id"]

    # 3. Password reset after QR recovery + QR token rotation invalidating old QR
    db.update_user_password(user2["id"], "newpass2026", db_path=temp_db)
    assert db.authenticate_user_password(user2["username"], "newpass2026", db_path=temp_db) is not None

    new_tok = db.rotate_user_qr_token(user2["id"], db_path=temp_db)
    assert db.authenticate_user_qr(decoded_tok, db_path=temp_db) is None
    assert db.authenticate_user_qr(new_tok, db_path=temp_db) is not None

    db.delete_user_account(user1["id"], db_path=temp_db)
    assert db.get_user(user1["id"], db_path=temp_db) is None


def test_delete_study_session_quiz_and_mock_attempt(temp_db: Path) -> None:
    sid = db.create_subject("Chemistry", allocated_hours=10.0, db_path=temp_db)
    sess_id = db.start_study_session(sid, db_path=temp_db)
    ten_mins_ago = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    with db.db_session(temp_db) as conn:
        conn.execute(
            "UPDATE study_sessions SET started_at = ?, last_resumed_at = ? WHERE id = ?",
            (ten_mins_ago, ten_mins_ago, sess_id),
        )
    db.complete_study_session(sess_id, db_path=temp_db)
    assert db.get_subject(sid, db_path=temp_db)["actual_minutes"] >= 9.5

    db.delete_study_session(sess_id, db_path=temp_db)
    assert db.get_subject(sid, db_path=temp_db)["actual_minutes"] == 0.0
    assert db.list_study_sessions(subject_id=sid, db_path=temp_db) == []

    qid = db.create_quiz(
        sid,
        "Quick Chem Quiz",
        "Easy",
        [{"question": "H2O is?", "options": ["Water", "Salt", "Acid", "Base"], "correct_index": 0}],
        db_path=temp_db,
    )
    att_id = db.save_quiz_attempt(qid, sid, 1.0, 1.0, [], [], db_path=temp_db)
    db.delete_quiz_attempt(att_id, db_path=temp_db)
    assert db.list_quiz_attempts(subject_id=sid, db_path=temp_db) == []
    db.delete_quiz(qid, db_path=temp_db)
    assert db.list_quizzes(subject_id=sid, db_path=temp_db) == []

    sp_id = db.save_sample_paper(
        sid, "Chem Practice", "Sem 1", "Easy", 10, 30, {"sections": []}, {}, db_path=temp_db
    )
    mock_id = db.create_mock_attempt(sp_id, sid, 10.0, db_path=temp_db)
    db.submit_mock_attempt(mock_id, 120, {}, {}, 5.0, 0.0, 5.0, 10.0, [], db_path=temp_db)
    assert len(db.list_mock_attempts(subject_id=sid, db_path=temp_db)) == 1
    db.delete_mock_attempt(mock_id, db_path=temp_db)
    assert db.list_mock_attempts(subject_id=sid, db_path=temp_db) == []


def test_twelve_independent_themes_and_bluvy_tokens() -> None:
    from PIL import Image
    import streamlit as st
    from config import BASE_DIR, DEFAULT_SETTINGS, DEFAULT_THEME_NAME, THEMES
    from modules import bluvy

    expected_themes = {
        "Cyber Noir",
        "Dark Academia",
        "Soft Editorial",
        "Playful Modern",
        "Botanical",
        "Ocean Breeze",
        "Sunset",
        "Desert Dusk",
        "Retro Pop",
        "Dreamscape",
        "Monochrome",
        "Japanese Zen",
    }
    assert DEFAULT_THEME_NAME == "Playful Modern"
    assert DEFAULT_SETTINGS["show_theme_bg"] == "true"
    assert set(THEMES.keys()) == expected_themes
    required_keys = {
        "bg", "secondary", "card", "elevated", "accent", "accent_text",
        "accent2", "highlight", "text", "text_sec", "border", "swatches",
        "chart_colors", "pills", "bluvy", "bg_image",
    }
    bluvy_keys = {"refract_a", "refract_b", "core_tint", "rim_light", "caustic", "ambient_glow", "face_ink", "sparkle"}

    for name, tokens in THEMES.items():
        missing = required_keys - set(tokens.keys())
        assert not missing, f"Theme '{name}' missing keys: {missing}"
        b_missing = bluvy_keys - set(tokens["bluvy"].keys())
        assert not b_missing, f"Theme '{name}' bluvy missing keys: {b_missing}"

        bg_path = BASE_DIR / "static" / tokens["bg_image"]
        assert bg_path.is_file(), f"Theme '{name}' background missing: {bg_path}"
        with Image.open(bg_path) as im:
            w, h = im.size
            assert w >= 1000 and h >= 500, f"Theme '{name}' background too small: {w}x{h}"

        # Verify Bluvy renders transparently across all 6 expressions for every theme
        st.session_state["_syn_theme_name"] = name
        for state in ("idle", "happy", "thinking", "studying", "sleeping", "celebrating"):
            svg = bluvy.build_bluvy_svg(state=state, size=88, reduced_motion=False, uid=f"t_{state}")
            assert "radialGradient" in svg
            assert "rgba(" in svg
            assert tokens["bluvy"]["face_ink"] in svg
            svg_reduced = bluvy.build_bluvy_svg(state=state, size=88, reduced_motion=True, uid=f"tr_{state}")
            assert "bluvy-static" in svg_reduced


def test_search_deadlines_streak_and_notifications(temp_db: Path) -> None:
    sid = db.create_subject("Linear Algebra", code="MA202", allocated_hours=15.0, db_path=temp_db)
    uid = db.create_unit(sid, "Unit 1: Eigenvalues", db_path=temp_db)
    db.create_topic(uid, sid, "Diagonalization", "Medium", db_path=temp_db)
    db.create_note(sid, "Eigenvalue Summary", "Av = lambda v", db_path=temp_db)

    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).date().isoformat()
    dl_id = db.create_exam_deadline("MA202 Quiz 1", tomorrow, sid, "Exam", db_path=temp_db)
    assert len(db.list_exam_deadlines(db_path=temp_db)) == 1

    hits = analytics.search_workspace("eigen", db_path=temp_db)
    assert len(hits) >= 1
    assert any(h["kind"] == "Note" for h in hits)

    notifs = analytics.get_workspace_notifications(db_path=temp_db)
    assert any(n["kind"] == "Deadline" for n in notifs)

    db.delete_exam_deadline(dl_id, db_path=temp_db)
    assert db.list_exam_deadlines(db_path=temp_db) == []

    streak = analytics.get_study_streak_and_today(db_path=temp_db)
    assert streak["streak_days"] == 0


def test_legacy_users_table_migration(tmp_path: Path) -> None:
    import sqlite3

    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, "
        "display_name TEXT DEFAULT '', password_hash TEXT NOT NULL, salt TEXT NOT NULL, qr_token TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL)"
    )
    conn.commit()
    conn.close()

    db.init_db(db_path=legacy_db, seed_if_empty=False)
    user = db.create_user_account("migrated_user", "pass1234", db_path=legacy_db)
    assert user["username"] == "migrated_user"
