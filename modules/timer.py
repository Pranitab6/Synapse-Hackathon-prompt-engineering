"""Timestamp-accurate Study Timer module."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
from modules import analytics
from modules.bluvy import render_bluvy
from modules.theme_ui import render_page_header, render_pastel_pill
from modules.ui_helpers import (
    format_hms,
    render_quick_add_subject_popover,
    resolve_subject_index,
)


def _render_study_clock_fragment(active_study: dict, focus_suggest_mins: int) -> None:
    """Auto-refreshing 1-second fragment while study timer is running."""
    run_interval = 1 if active_study["status"] == "running" else None

    @st.fragment(run_every=run_interval)
    def _clock() -> None:
        fresh = db.get_active_study_session()
        if not fresh:
            return
        elapsed = db.compute_live_elapsed_seconds(fresh)
        st.metric(
            label=f"Active Study Session — {fresh['subject_name']}"
            + (f" ({fresh['topic_name']})" if fresh.get("topic_name") else ""),
            value=format_hms(elapsed),
            delta="Running" if fresh["status"] == "running" else "Paused",
        )
        if elapsed >= focus_suggest_mins * 60:
            st.warning(
                f"You have studied for **{elapsed // 60} minutes** (reminder threshold: {focus_suggest_mins} mins). "
                "Consider saving this session and taking a short rest!"
            )

    _clock()


def render_timer() -> None:
    render_page_header(
        "Study Timer",
        "Stay focused with accurate time tracking that keeps running even if you switch pages.",
        icon_name="timer",
        pastel_key="mint",
    )

    settings = db.get_all_settings()
    focus_suggest_mins = int(float(settings.get("break_suggest_minutes") or 50))
    subjects = db.list_subjects()
    sub_stats = {s["subject_id"]: s for s in analytics.get_subject_statistics()}

    with st.container(border=True):
        st.subheader("Study Session Timer")
        active_study = db.get_active_study_session()

        if st.session_state.pop("timer_just_saved", False):
            render_bluvy("celebrating", "Awesome focus block saved! Keep that momentum going.", size=62, uid="timer_saved")
        elif active_study and active_study["status"] == "running":
            render_bluvy("studying", f"Focusing alongside you on {active_study['subject_name']}.", size=60, uid="timer_run")
        elif active_study and active_study["status"] == "paused":
            render_bluvy("sleeping", "Taking a quick breather — resume whenever you're ready!", size=60, uid="timer_pause")
        else:
            render_bluvy("idle", "Pick a subject below and start a focused study session.", size=58, uid="timer_idle")

        if not subjects:
            st.warning("No subjects yet. Add your own subject right here:")
            render_quick_add_subject_popover("timer_empty", label="+ Add Subject")
        elif active_study is None:
            st.metric("Digital Timer", "00:00:00", delta="Ready")
            def_t_idx = resolve_subject_index(subjects, "timer_sub_select", 0)
            ts_col1, ts_col2 = st.columns([3.0, 1.2])
            with ts_col1:
                sel_idx = st.selectbox(
                    "Select Subject",
                    range(len(subjects)),
                    index=def_t_idx,
                    format_func=lambda i: subjects[i]["name"],
                    key="timer_sub_select",
                )
            with ts_col2:
                st.write("")
                st.write("")
                render_quick_add_subject_popover(
                    "timer_inline",
                    label="+ Add Subject",
                    select_state_key="timer_sub_select",
                )
            chosen_sub = subjects[sel_idx]
            sstat = sub_stats.get(chosen_sub["id"], {})
            st.caption(
                f"Allocated: **{sstat.get('allocated_hours', 0)}h**  |  "
                f"Actual: **{sstat.get('actual_hours', 0)}h**  |  "
                f"Remaining: **{sstat.get('remaining_hours', 0)}h**"
            )

            topics = db.list_topics(subject_id=chosen_sub["id"])
            topic_opts = [None] + topics
            t_idx = st.selectbox(
                "Optional Topic",
                range(len(topic_opts)),
                format_func=lambda i: "General / Unspecified" if topic_opts[i] is None else topic_opts[i]["name"],
                key="timer_topic_select",
            )
            chosen_topic_id = topic_opts[t_idx]["id"] if topic_opts[t_idx] is not None else None
            session_note = st.text_input("Session Goal / Note (optional)", key="timer_start_note")

            if st.button("Start Study Session", type="primary", use_container_width=True):
                try:
                    db.start_study_session(chosen_sub["id"], chosen_topic_id, session_note)
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        else:
            _render_study_clock_fragment(active_study, focus_suggest_mins)
            sstat = sub_stats.get(active_study["subject_id"], {})
            st.caption(
                f"Subject Remaining Allocated Time: **{sstat.get('remaining_hours', 0)}h** "
                f"(Actual logged prior to this session: {sstat.get('actual_hours', 0)}h)"
            )

            end_notes = st.text_input(
                "Session Notes",
                value=active_study.get("notes") or "",
                key="active_study_notes_input",
            )

            b1, b2, b3 = st.columns(3)
            if active_study["status"] == "running":
                if b1.button("Pause", use_container_width=True):
                    db.pause_study_session(active_study["id"])
                    st.rerun()
            else:
                if b1.button("Resume", type="primary", use_container_width=True):
                    db.resume_study_session(active_study["id"])
                    st.rerun()

            if b2.button("Complete & Save", type="primary", use_container_width=True):
                secs = db.complete_study_session(active_study["id"], notes=end_notes)
                st.session_state["timer_just_saved"] = True
                st.toast(f"Saved {format_hms(secs)} to {active_study['subject_name']}!")
                if secs >= 60:
                    st.balloons()
                st.success(f"Saved {format_hms(secs)} to {active_study['subject_name']}!")
                st.rerun()

            if b3.button("Reset / Discard", use_container_width=True):
                db.discard_study_session(active_study["id"])
                st.info("Active study timer reset without logging time.")
                st.rerun()

    st.divider()
    st.subheader("Study Session History")
    s_rows = db.list_study_sessions(limit=50)
    if not s_rows:
        st.caption("No completed study sessions yet.")
    else:
        df_s = pd.DataFrame(
            [
                {
                    "Started": (r["started_at"] or "")[:16].replace("T", " "),
                    "Subject": r["subject_name"],
                    "Topic": r.get("topic_name") or "General",
                    "Duration": format_hms(r["duration_seconds"]),
                    "Minutes": round(r["duration_seconds"] / 60.0, 1),
                    "Notes": r.get("notes") or "",
                }
                for r in s_rows
            ]
        )
        st.dataframe(df_s, use_container_width=True, hide_index=True)
        d1, d2 = st.columns([3.2, 1.1])
        del_idx = d1.selectbox(
            "Remove a Study Session",
            range(len(s_rows)),
            format_func=lambda i: (
                f"{(s_rows[i]['started_at'] or '')[:16].replace('T', ' ')} — "
                f"{s_rows[i]['subject_name']} ({format_hms(s_rows[i]['duration_seconds'])})"
            ),
            key="timer_del_sess_sel",
        )
        with d2:
            st.write("")
            st.write("")
            if st.button("Delete Session", key="timer_del_sess_btn", use_container_width=True):
                db.delete_study_session(s_rows[del_idx]["id"])
                st.success("Study session deleted and subject hours updated.")
                st.rerun()
