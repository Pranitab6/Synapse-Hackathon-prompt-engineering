"""SYNAPSE — Playful Modern Study Management & Learning Platform (Main Streamlit Entrypoint)."""

from __future__ import annotations

import streamlit as st

import database as db
from config import APP_NAME, NAV_PAGES, ensure_directories
from modules.account_ui import render_account_panel
from modules.ai_assistant import render_ai_assistant
from modules.dashboard import render_dashboard
from modules.exam_studio import render_exam_studio
from modules.settings import render_settings
from modules.subjects import render_subjects
from modules.techniques import render_techniques
from modules.theme_ui import apply_active_theme, render_brand_logo, render_pastel_pill
from modules.timer import render_timer
from modules.ui_helpers import format_hms, get_runtime_ai_config, render_quick_add_subject_popover
from services.ai_service import get_ai_status


def main() -> None:
    ensure_directories()
    db.init_db(seed_if_empty=False)

    settings = db.get_all_settings()
    layout_mode = "centered" if settings.get("compact_layout") == "true" else "wide"

    st.set_page_config(
        page_title=f"{APP_NAME} — Study Companion",
        layout=layout_mode,
        initial_sidebar_state="expanded",
    )

    # Apply active independent theme (across all 12 themes) & reduced-motion preference
    st.session_state["_syn_reduced_motion"] = (settings.get("reduced_motion", "false") == "true")
    apply_active_theme(settings)

    # Allow quick-action buttons on Dashboard to switch pages safely before st.radio renders
    pending_nav = st.session_state.pop("pending_nav_page", None)
    if pending_nav in NAV_PAGES:
        st.session_state["nav_page"] = pending_nav

    with st.sidebar:
        render_brand_logo(settings)
        active_user = st.session_state.get("auth_user")
        if active_user:
            st.html(render_pastel_pill(f"Hello, {active_user['username']}!", "mint"))
        st.divider()

        page = st.radio(
            "Navigation",
            NAV_PAGES,
            index=0,
            key="nav_page",
            label_visibility="collapsed",
        )
        render_quick_add_subject_popover("sidebar", label="+ Add New Subject")

        active_user = st.session_state.get("auth_user")
        acct_lbl = f"Account: {active_user['username']}" if active_user else "Account / QR Login"
        with st.popover(acct_lbl, use_container_width=True):
            render_account_panel("sidebar_acct")

        st.divider()

        # Live Timer Status Indicator across all pages
        active_study = db.get_active_study_session()
        if active_study:
            elapsed = db.compute_live_elapsed_seconds(active_study)
            st.info(
                f"Studying: **{active_study['subject_name']}**\n\n"
                f"Elapsed: `{format_hms(elapsed)}` ({active_study['status']})"
            )
            remind_mins = int(float(settings.get("break_suggest_minutes") or 50))
            if settings.get("enable_reminders", "true") == "true" and elapsed >= remind_mins * 60:
                st.warning(f"Reminder: {elapsed // 60} mins reached. Consider taking a rest!")

        # AI Backend Badge
        ai_stat = get_ai_status(**get_runtime_ai_config())
        if ai_stat["is_live"]:
            st.success(f"AI: {ai_stat['provider'].upper()} ({ai_stat['model']})")
        else:
            st.caption("AI Mode: Demo Mode (no API key set)")

    if page == "Dashboard":
        render_dashboard()
    elif page == "Study Timer":
        render_timer()
    elif page == "Subjects & Syllabus":
        render_subjects()
    elif page == "AI Study Assistant":
        render_ai_assistant()
    elif page == "Exam Preparation Studio":
        render_exam_studio()
    elif page == "Study Techniques":
        render_techniques()
    elif page == "Settings":
        render_settings()


if __name__ == "__main__":
    main()
