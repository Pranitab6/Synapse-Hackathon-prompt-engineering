"""Shared native Streamlit UI helpers (strictly free of HTML/CSS/JS)."""

from __future__ import annotations

from typing import Any

import streamlit as st
from dotenv import load_dotenv

import database as db
from config import BASE_DIR
from services.ai_service import get_ai_status


def format_hms(total_seconds: int) -> str:
    """Format integer seconds as HH:MM:SS."""
    secs = max(0, int(total_seconds))
    hrs, rem = divmod(secs, 3600)
    mins, s = divmod(rem, 60)
    return f"{hrs:02d}:{mins:02d}:{s:02d}"


def get_runtime_ai_config() -> dict[str, str]:
    """Gather AI configuration from .env, SQLite settings, and optional session-only API keys."""
    load_dotenv(BASE_DIR / ".env", override=True)
    settings = db.get_all_settings()
    return {
        "preferred_provider": settings.get("ai_provider", "auto"),
        "gemini_key_override": st.session_state.get("session_gemini_key", ""),
        "openai_key_override": st.session_state.get("session_openai_key", ""),
        "gemini_model": settings.get("gemini_model", "gemini-3.5-flash-lite"),
        "openai_model": settings.get("openai_model", "gpt-4o-mini"),
    }


def render_ai_mode_banner(compact: bool = False) -> dict[str, Any]:
    """Display transparent Live AI vs Demo Mode status banner using native Streamlit alerts."""
    cfg = get_runtime_ai_config()
    status = get_ai_status(**cfg)
    if status["is_live"]:
        if not compact:
            st.success(f"Live AI Active: **{status['provider'].upper()}** (`{status['model']}`)")
    else:
        st.info(
            "**Demo Mode** — No AI key is added yet, so SYNAPSE uses built-in local templates. "
            "You can add a `GEMINI_API_KEY` or `OPENAI_API_KEY` in **Settings** anytime for live AI answers."
        )
    return status


def render_quick_add_subject_popover(
    key_prefix: str,
    label: str = "+ Add Subject",
    select_state_key: str | None = None,
) -> int | None:
    """Render a native Streamlit popover to add a subject from any module.

    If a new subject is created, stores its ID in session_state['last_created_subject_id']
    and triggers a rerun so dropdowns immediately include it.
    """
    with st.popover(label, use_container_width=True):
        with st.form(f"quick_add_sub_form_{key_prefix}", clear_on_submit=True):
            st.markdown("**Create Your Own Subject**")
            q_name = st.text_input("Subject Name *", placeholder="e.g., Linear Algebra")
            c1, c2 = st.columns(2)
            q_code = c1.text_input("Code (optional)", placeholder="e.g., MATH201")
            q_hours = c2.number_input("Allocated Hours", min_value=1.0, max_value=500.0, value=15.0, step=1.0)
            q_desc = st.text_input("Short Description (optional)")
            if st.form_submit_button("Create Subject", type="primary", use_container_width=True):
                try:
                    new_id = db.create_subject(q_name, code=q_code, description=q_desc, allocated_hours=q_hours)
                    st.session_state["last_created_subject_id"] = new_id
                    if select_state_key:
                        st.session_state[f"{select_state_key}_pending_id"] = new_id
                    st.success(f"Added '{q_name.strip()}'!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not create subject: {exc}")
    return None


def resolve_subject_index(subjects: list[dict[str, Any]], select_state_key: str, default_idx: int = 0) -> int:
    """If a subject was just created for this selector, return its index and clear pending state."""
    pending_id = st.session_state.pop(f"{select_state_key}_pending_id", None)
    if pending_id is not None:
        for i, s in enumerate(subjects):
            if s["id"] == pending_id:
                st.session_state[select_state_key] = i
                return i
    return default_idx


def render_subject_unit_topic_selectors(
    key_prefix: str,
    allow_all_units: bool = True,
    allow_all_topics: bool = True,
) -> tuple[dict[str, Any] | None, int | None, int | None, str, str]:
    """Render cascading Subject, Unit, and Topic selectboxes with an inline + Add Subject button.

    Returns (subject_dict, unit_id, topic_id, unit_name, topic_name).
    """
    subjects = db.list_subjects()
    if not subjects:
        st.warning("No subjects found yet. Add your first subject below:")
        render_quick_add_subject_popover(f"{key_prefix}_empty", label="+ Create Your First Subject")
        return None, None, None, "", ""

    sub_names = [s["name"] for s in subjects]
    sub_key = f"{key_prefix}_sub"
    def_idx = resolve_subject_index(subjects, sub_key, 0)

    c1, c_add, c2, c3 = st.columns([2.2, 1.1, 2.0, 2.0])
    with c1:
        sel_sub_idx = st.selectbox(
            "Subject",
            range(len(subjects)),
            index=def_idx,
            format_func=lambda i: sub_names[i],
            key=sub_key,
        )
    with c_add:
        st.write("")
        st.write("")
        render_quick_add_subject_popover(f"{key_prefix}_inline", label="+ Add Subject", select_state_key=sub_key)
    subject = subjects[sel_sub_idx]

    units = db.list_units(subject["id"])
    unit_options: list[dict[str, Any] | None] = ([None] if allow_all_units else []) + units
    unit_id: int | None = None
    unit_name = ""
    with c2:
        if unit_options:
            sel_u_idx = st.selectbox(
                "Unit",
                range(len(unit_options)),
                format_func=lambda i: "All / Unassigned" if unit_options[i] is None else unit_options[i]["name"],
                key=f"{key_prefix}_unit",
            )
            chosen_u = unit_options[sel_u_idx]
            if chosen_u is not None:
                unit_id = chosen_u["id"]
                unit_name = chosen_u["name"]
        else:
            st.selectbox("Unit", ["No units yet"], disabled=True, key=f"{key_prefix}_unit_empty")

    topics = db.list_topics(unit_id=unit_id) if unit_id is not None else db.list_topics(subject_id=subject["id"])
    topic_options: list[dict[str, Any] | None] = ([None] if allow_all_topics else []) + topics
    topic_id: int | None = None
    topic_name = ""
    with c3:
        if topic_options:
            sel_t_idx = st.selectbox(
                "Topic",
                range(len(topic_options)),
                format_func=lambda i: "All / General" if topic_options[i] is None else topic_options[i]["name"],
                key=f"{key_prefix}_topic",
            )
            chosen_t = topic_options[sel_t_idx]
            if chosen_t is not None:
                topic_id = chosen_t["id"]
                topic_name = chosen_t["name"]
        else:
            st.selectbox("Topic", ["No topics yet"], disabled=True, key=f"{key_prefix}_topic_empty")

    return subject, unit_id, topic_id, unit_name, topic_name
