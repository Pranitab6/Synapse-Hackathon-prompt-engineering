"""Dashboard following the Playful Modern composition: top search/notifications, main study grid, and right-side statistics column."""

from __future__ import annotations

from datetime import date, datetime
import pandas as pd
import streamlit as st

import database as db
from modules import analytics
from modules.theme_ui import (
    get_theme_chart_colors,
    render_page_header,
    render_pastel_pill,
    render_right_stat_card,
    render_subject_accent_strip,
    render_welcome_banner,
)
from modules.ui_helpers import format_hms, render_ai_mode_banner, render_quick_add_subject_popover


def _jump_to(
    page: str,
    subject_id: int | None = None,
    ai_subtab: str | None = None,
    note_id: int | None = None,
    quiz_id: int | None = None,
) -> None:
    st.session_state["pending_nav_page"] = page
    if subject_id is not None:
        st.session_state["pending_subject_id"] = subject_id
    if ai_subtab is not None:
        st.session_state["pending_ai_subtab"] = ai_subtab
    if note_id is not None:
        st.session_state["active_note_id"] = note_id
    if quiz_id is not None:
        st.session_state["active_quiz_id"] = quiz_id
    st.rerun()


def render_dashboard() -> None:
    overall = analytics.get_overall_statistics()
    sub_stats = analytics.get_subject_statistics()
    streak_info = analytics.get_study_streak_and_today()
    insights = analytics.get_weak_topics_and_recommendations()
    deadlines = db.list_exam_deadlines()
    notifications = analytics.get_workspace_notifications()

    active_user = st.session_state.get("auth_user")
    username = active_user["username"] if active_user else None
    today_label = datetime.now().strftime("%A, %b %d, %Y")

    # ------------------------------------------------------------------
    # Top Navigation Area: Title + Search Bar + Notifications
    # ------------------------------------------------------------------
    top_l, top_search, top_notif = st.columns([2.2, 1.8, 0.9])
    with top_l:
        top_greeting = f"Hello, {username}!" if username else "Hello!"
        render_page_header(
            top_greeting,
            f"{today_label} · Your daily study dashboard",
            icon_name="layout-dashboard",
            pastel_key="lavender",
        )
    with top_search:
        st.write("")
        search_q = st.text_input(
            "Search",
            placeholder="Search subjects, topics, notes, cards, quizzes...",
            key="dash_global_search",
            label_visibility="collapsed",
        )
    with top_notif:
        st.write("")
        notif_lbl = f"Alerts ({len(notifications)})" if notifications else "Alerts"
        with st.popover(notif_lbl, use_container_width=True):
            st.markdown("**Notifications & Reminders**")
            if not notifications:
                st.caption("All caught up! No urgent reminders right now.")
            else:
                for n in notifications:
                    st.info(f"**{n['kind']}:** {n['message']}")

    # Live Global Search Results
    if search_q.strip():
        hits = analytics.search_workspace(search_q)
        with st.container(border=True):
            st.markdown(f"#### Search Results for `{search_q.strip()}` ({len(hits)})")
            if not hits:
                st.caption("No matching subjects, topics, notes, flashcards, quizzes, or papers found.")
            else:
                for h_idx, hit in enumerate(hits):
                    hc1, hc2 = st.columns([4, 1])
                    hc1.markdown(f"**{hit['title']}** — `{hit['kind']}` · {hit['subtitle']}")
                    if hc2.button("Open", key=f"srch_open_{h_idx}", use_container_width=True):
                        _jump_to(
                            hit["target_page"],
                            subject_id=hit.get("subject_id"),
                            ai_subtab=hit.get("ai_subtab"),
                            note_id=hit.get("note_id"),
                            quiz_id=hit.get("quiz_id"),
                        )

    # ------------------------------------------------------------------
    # Main Split Composition: Left Workspace Grid + Right Statistics Column
    # ------------------------------------------------------------------
    main_col, stats_col = st.columns([2.35, 1.05])

    with main_col:
        # Welcoming Greeting Section
        render_welcome_banner(
            username=username,
            date_label=today_label,
            streak_days=streak_info["streak_days"],
            today_hours=streak_info["today_hours"],
            daily_goal_hours=streak_info["daily_goal_hours"],
            pending_topics=overall["pending_topics"],
            total_subjects=overall["total_subjects"],
        )

        # E. Quick Actions (Create Notes, Start Study Session, Open Flashcards, Generate Quiz, Open AI Assistant)
        with st.container(border=True):
            st.markdown("#### Quick Actions")
            qa1, qa2, qa3, qa4, qa5 = st.columns(5)
            if qa1.button("Create Notes", type="primary", use_container_width=True):
                _jump_to("AI Study Assistant", ai_subtab="Notes Maker")
            if qa2.button("Study Timer", use_container_width=True):
                _jump_to("Study Timer")
            if qa3.button("Flashcards", use_container_width=True):
                _jump_to("AI Study Assistant", ai_subtab="Flashcards")
            if qa4.button("Make Quiz", use_container_width=True):
                _jump_to("AI Study Assistant", ai_subtab="Quizzes & Practice")
            if qa5.button("AI Tutor", use_container_width=True):
                _jump_to("AI Study Assistant", ai_subtab="Ask AI Tutor")

        # A. Study Overview
        with st.container(border=True):
            st.markdown("#### Study Overview")
            s1, s2, s3, s4, s5 = st.columns(5)
            s1.metric("Subjects", str(overall["total_subjects"]))
            s2.metric("Done Topics", str(overall["completed_topics"]))
            s3.metric("Pending", str(overall["pending_topics"]))
            s4.metric("Progress", f"{overall['overall_completion_pct']}%")
            s5.metric("Streak", f"{streak_info['streak_days']}d")

        # B. My Subjects
        sh1, sh2 = st.columns([3.2, 1.3])
        sh1.subheader("My Subjects")
        with sh2:
            render_quick_add_subject_popover("dashboard", label="+ Add Subject")

        if not sub_stats:
            st.info("No subjects yet. Click **+ Add Subject** above or go to **Subjects & Syllabus** to add your courses.")
        else:
            for idx in range(0, len(sub_stats), 2):
                cols = st.columns(2)
                for offset in range(2):
                    s_idx = idx + offset
                    if s_idx >= len(sub_stats):
                        break
                    s = sub_stats[s_idx]
                    with cols[offset]:
                        with st.container(border=True):
                            pastel_key = render_subject_accent_strip(s_idx)
                            head_l, head_r = st.columns([2.6, 1.2])
                            title = s["subject_name"] + (f" ({s['code']})" if s["code"] else "")
                            head_l.markdown(f"#### {title}")
                            if head_r.button("Open", key=f"dash_open_sub_{s['subject_id']}", use_container_width=True):
                                _jump_to("Subjects & Syllabus", subject_id=s["subject_id"])

                            m1, m2, m3 = st.columns(3)
                            m1.metric("Planned", f"{s['allocated_hours']}h")
                            m2.metric("Studied", f"{s['actual_hours']}h")
                            m3.metric("Left", f"{s['remaining_hours']}h")

                            st.caption(
                                f"Progress: **{s['completion_pct']}%** ({s['completed_topics']}/{s['total_topics']} topics)"
                            )
                            st.progress(min(1.0, s["completion_pct"] / 100.0))

                            badges = []
                            if s["avg_quiz_pct"] is not None:
                                badges.append(render_pastel_pill(f"Quiz {s['avg_quiz_pct']}%", pastel_key))
                            if s["avg_mock_pct"] is not None:
                                badges.append(render_pastel_pill(f"Test {s['avg_mock_pct']}%", "mint"))
                            if badges:
                                st.html(" ".join(badges))

        # C. Upcoming Exams & Tasks + D. Continue Studying
        mid_l, mid_r = st.columns(2)

        with mid_l:
            with st.container(border=True):
                dl_h1, dl_h2 = st.columns([2.3, 1.4])
                dl_h1.markdown("#### Upcoming Exams & Tasks")
                with dl_h2:
                    with st.popover("+ Add", use_container_width=True):
                        with st.form("add_deadline_form", clear_on_submit=True):
                            subjects = db.list_subjects()
                            sub_opts = [None] + subjects
                            s_i = st.selectbox(
                                "Subject",
                                range(len(sub_opts)),
                                format_func=lambda i: "General" if sub_opts[i] is None else sub_opts[i]["name"],
                            )
                            d_title = st.text_input("Exam or Task Title *", placeholder="e.g., Maths 3 Mid-Sem")
                            d_date = st.date_input("Date", value=date.today())
                            d_kind = st.selectbox("Type", ["Exam", "Assignment", "Quiz", "Project", "Task"])
                            d_notes = st.text_input("Notes (optional)")
                            if st.form_submit_button("Save", type="primary", use_container_width=True):
                                try:
                                    chosen_sid = sub_opts[s_i]["id"] if sub_opts[s_i] else None
                                    db.create_exam_deadline(d_title, d_date.isoformat(), chosen_sid, d_kind, d_notes)
                                    st.success("Saved!")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(str(exc))

                st.html(render_pastel_pill("Deadlines & Pending Work", "yellow", "calendar"))
                if not deadlines:
                    st.caption("No upcoming exams or tasks scheduled yet.")
                else:
                    today_d = date.today()
                    for d in deadlines[:6]:
                        try:
                            days_left = (date.fromisoformat(d["due_date"]) - today_d).days
                            due_lbl = "Today" if days_left == 0 else (f"In {days_left}d" if days_left > 0 else f"{abs(days_left)}d ago")
                        except ValueError:
                            due_lbl = d["due_date"]
                        dc1, dc2 = st.columns([3.4, 0.9])
                        dc1.markdown(f"**{d['title']}** · {d['subject_name']} · `{due_lbl}`")
                        if dc2.button("Del", key=f"del_dl_{d['id']}"):
                            db.delete_exam_deadline(d["id"])
                            st.rerun()

                # Also show top pending topics
                pending_topics = [t for t in db.list_topics() if not t["is_completed"]]
                if pending_topics:
                    st.caption(f"Pending syllabus topics ({len(pending_topics)}):")
                    for pt in pending_topics[:3]:
                        st.markdown(f"- {pt['name']} (`{pt['difficulty']}`)")

        with mid_r:
            with st.container(border=True):
                st.markdown("#### Continue Studying")
                st.html(render_pastel_pill("Resume Recent Activity", "peach", "zap"))
                recent_sessions = db.list_study_sessions(limit=3)
                recent_notes = db.list_notes()[:2]
                recent_cards = db.list_flashcards()[:1]

                if not recent_sessions and not recent_notes and not recent_cards:
                    st.caption("Start a study timer, save a note, or create flashcards to pick up right where you left off.")
                else:
                    for rs in recent_sessions:
                        rc1, rc2 = st.columns([3.2, 1.1])
                        rc1.markdown(
                            f"**{rs['subject_name']}** ({format_hms(rs['duration_seconds'])})\n\n"
                            f"{rs.get('topic_name') or 'Study session'}"
                        )
                        if rc2.button("Resume", key=f"cont_sess_{rs['id']}", use_container_width=True):
                            _jump_to("Study Timer")

                    for rn in recent_notes:
                        rc1, rc2 = st.columns([3.2, 1.1])
                        rc1.markdown(f"**Note:** {rn['title']} ({rn['subject_name']})")
                        if rc2.button("Open", key=f"cont_note_{rn['id']}", use_container_width=True):
                            _jump_to("AI Study Assistant", ai_subtab="Notes Maker", note_id=rn["id"])

                    if recent_cards:
                        rc1, rc2 = st.columns([3.2, 1.1])
                        rc1.markdown(f"**Flashcards:** {recent_cards[0]['subject_name']} deck")
                        if rc2.button("Practice", key="cont_fc_btn", use_container_width=True):
                            _jump_to("AI Study Assistant", ai_subtab="Flashcards")

        # Optional Graphs (hidden behind Show Graph toggle by default)
        if sub_stats:
            with st.container(border=True):
                gh1, gh2 = st.columns([3.5, 1.2])
                gh1.markdown("#### Study Hours Comparison")
                if gh2.toggle("Show Graph", value=False, key="dash_show_hours_graph"):
                    df_hours = pd.DataFrame(
                        [
                            {
                                "Subject": s["subject_name"],
                                "Planned Hours": s["allocated_hours"],
                                "Studied Hours": s["actual_hours"],
                            }
                            for s in sub_stats
                        ]
                    ).set_index("Subject")
                    chart_cols = get_theme_chart_colors()
                    st.bar_chart(df_hours, color=chart_cols[:2])

    # ------------------------------------------------------------------
    # Right-Side Statistics Column (Vertical Circular Progress Cards)
    # ------------------------------------------------------------------
    with stats_col:
        render_ai_mode_banner(compact=True)

        weekly_pct = (
            min(100.0, round((overall["total_actual_hours"] / overall["weekly_goal_hours"]) * 100.0, 1))
            if overall["weekly_goal_hours"] > 0
            else 0.0
        )
        with st.container(border=True):
            render_right_stat_card(
                title="Overall Study Progress",
                pct=weekly_pct,
                metric_text=f"{overall['total_actual_hours']}h",
                subtitle=f"of {overall['weekly_goal_hours']}h weekly target",
                ring_slot="accent",
                pastel_key="sky",
            )

        with st.container(border=True):
            render_right_stat_card(
                title="Subject Completion",
                pct=overall["overall_completion_pct"],
                metric_text=f"{overall['completed_topics']}/{overall['total_topics']}",
                subtitle="topics completed",
                ring_slot="accent2",
                pastel_key="mint",
            )

        all_cards = db.list_flashcards()
        mastered_cards = sum(1 for c in all_cards if c["mastery_level"] == "mastered")
        reviewed_cards = sum(1 for c in all_cards if c["times_reviewed"] > 0)
        rev_pct = round((reviewed_cards / len(all_cards)) * 100.0, 1) if all_cards else 0.0
        with st.container(border=True):
            render_right_stat_card(
                title="Revision Progress",
                pct=rev_pct,
                metric_text=f"{reviewed_cards}/{len(all_cards)}",
                subtitle=f"cards practiced · {mastered_cards} mastered",
                ring_slot="highlight",
                pastel_key="peach",
            )

        quiz_avg = overall["avg_quiz_pct"]
        mock_avg = overall["avg_mock_pct"]
        perf_vals = [v for v in (quiz_avg, mock_avg) if v is not None]
        perf_pct = round(sum(perf_vals) / len(perf_vals), 1) if perf_vals else 0.0
        perf_sub = (
            f"Quiz: {quiz_avg}% · Test: {mock_avg}%"
            if quiz_avg is not None and mock_avg is not None
            else (
                f"Quiz Avg: {quiz_avg}%"
                if quiz_avg is not None
                else (f"Test Avg: {mock_avg}%" if mock_avg is not None else "No quizzes/tests taken yet")
            )
        )
        with st.container(border=True):
            render_right_stat_card(
                title="Quiz Performance",
                pct=perf_pct,
                metric_text=f"{perf_pct}%" if perf_vals else "—",
                subtitle=perf_sub,
                ring_slot="warning",
                pastel_key="yellow",
            )

        with st.container(border=True):
            st.markdown("#### Review Suggestions")
            if insights["recommendations"]:
                for rec in insights["recommendations"][:4]:
                    st.markdown(f"- {rec}")
            else:
                st.caption("Complete a quiz, practice test, or add subjects to receive personalized revision tips.")

        with st.container(border=True):
            sa1, sa2 = st.columns([2.2, 1.4])
            sa1.markdown("#### Study Log")
            if sa2.toggle("Show Graph", value=False, key="dash_show_activity_graph"):
                df_act = analytics.get_study_activity_dataframe()
                if df_act.empty:
                    st.caption("No timed study sessions logged yet.")
                else:
                    st.bar_chart(df_act.set_index("Date"), color=get_theme_chart_colors()[0])
