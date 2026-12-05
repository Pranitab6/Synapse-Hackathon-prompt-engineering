"""Streamlit AppTest tests verifying all 4 independent themes across every page and interaction."""

from __future__ import annotations

import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

SYNAPSE_DIR = Path(__file__).resolve().parent.parent
if str(SYNAPSE_DIR) not in sys.path:
    sys.path.insert(0, str(SYNAPSE_DIR))

from config import DEFAULT_THEME_NAME, NAV_PAGES, THEMES


def test_no_standalone_html_or_unsafe_scripts() -> None:
    """Verify no standalone HTML pages, JavaScript injection, or unsafe_allow_html are used."""
    html_files = [p for p in SYNAPSE_DIR.rglob("*.html") if ".venv" not in p.parts]
    assert not html_files, f"Standalone HTML files are not allowed: {html_files}"

    forbidden = ["unsafe_allow_html", "components.html", "<script>"]
    for py_file in SYNAPSE_DIR.rglob("*.py"):
        if ".venv" in py_file.parts or "tests" in py_file.parts:
            continue
        content = py_file.read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in content, f"Forbidden token '{token}' found in {py_file}"


def test_all_four_themes_render_and_persist(tmp_path: Path, monkeypatch) -> None:
    """Test Cyber Noir, Dark Academia, Soft Editorial, and Playful Modern across all 7 pages."""
    import database as db
    from modules import settings as settings_mod

    test_db = tmp_path / "ui_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    orig_get_conn = db.get_connection
    monkeypatch.setattr(db, "get_connection", lambda db_path=None: orig_get_conn(db_path or test_db))
    monkeypatch.setattr(settings_mod, "STREAMLIT_CONFIG_PATH", tmp_path / "config.toml")

    # 1. Default theme on fresh empty workspace must be Playful Modern
    at = AppTest.from_file(str(SYNAPSE_DIR / "app.py"), default_timeout=20)
    at.run()
    assert not at.exception
    assert db.get_setting("theme_preset", db_path=test_db) == DEFAULT_THEME_NAME
    assert len(at.get("vega_lite_chart")) == 0, "Charts must stay hidden until Show Graph is toggled on."

    # 2. Seed data and test switching & persisting ALL 12 independent themes via Settings UI
    db.seed_demo_data(db_path=test_db)
    for theme_name in THEMES.keys():
        at.sidebar.radio[0].set_value("Settings").run()
        assert not at.exception
        apply_btns = [b for b in at.button if b.label == f"Apply {theme_name}"]
        if apply_btns:
            apply_btns[0].click().run()
            assert not at.exception
        assert at.sidebar.radio[0].value == "Settings"
        assert db.get_setting("theme_preset", db_path=test_db) == theme_name

        # Check Dashboard (with Bluvy) under every single one of the 12 themes
        at.sidebar.radio[0].set_value("Dashboard").run()
        assert not at.exception, f"Exception on Dashboard under theme '{theme_name}': {at.exception}"

    # Verify all 7 pages on representative themes
    for theme_name in ("Cyber Noir", "Dark Academia", "Soft Editorial", "Playful Modern"):
        db.set_setting("theme_preset", theme_name, db_path=test_db)
        for page_name in NAV_PAGES:
            at.sidebar.radio[0].set_value(page_name).run()
            assert not at.exception, f"Exception on '{page_name}' under theme '{theme_name}': {at.exception}"

    # 3. Verify theme persists after simulated app restart
    db.set_setting("theme_preset", "Cyber Noir", db_path=test_db)
    at_restarted = AppTest.from_file(str(SYNAPSE_DIR / "app.py"), default_timeout=20)
    at_restarted.run()
    assert not at_restarted.exception
    assert at_restarted.session_state["_syn_theme_name"] == "Cyber Noir"

    # 4. Verify Dashboard Search & Quiz Marks display
    search_inputs = [ti for ti in at_restarted.text_input if ti.key == "dash_global_search"]
    search_inputs[0].set_value("AVL").run()
    assert not at_restarted.exception
    assert any("Search Results" in md.value for md in at_restarted.markdown)

    search_inputs = [ti for ti in at_restarted.text_input if ti.key == "dash_global_search"]
    search_inputs[0].set_value("").run()
    at_restarted.sidebar.radio[0].set_value("AI Study Assistant").run()
    for sub in ("Notes Maker", "Flashcards", "Quizzes & Practice", "Ask AI Tutor"):
        subtab_radio = [r for r in at_restarted.radio if r.key == "ai_active_subtab"][0]
        subtab_radio.set_value(sub).run()
        assert not at_restarted.exception
        if sub == "Quizzes & Practice":
            q0 = [r for r in at_restarted.radio if r.key and r.key.startswith("qz_q_")][0]
            q0.set_value(1).run()
            submit_btns = [b for b in at_restarted.button if "Submit & Check Marks" in (b.label or "")]
            submit_btns[0].click().run()
            assert not at_restarted.exception
            assert any(m.label == "Marks Scored" for m in at_restarted.metric)
            assert any("What You Got Wrong" in e.value for e in at_restarted.error)
