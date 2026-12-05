"""Subjects & Syllabus management plus central per-subject resource hub."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
from modules import analytics
from modules.bluvy import render_bluvy
from modules.techniques import TECHNIQUE_CATEGORIES, TECHNIQUES
from modules.theme_ui import render_page_header, render_pastel_pill, render_subject_accent_strip
from modules.ui_helpers import format_hms


COLOR_TAG_OPTIONS = ["Soft Lavender", "Sage & Mint", "Muted Peach", "Lilac Mist"]


def render_subjects() -> None:
    render_page_header(
        "Subjects & Syllabus",
        "Add your own subjects, organize units & topics, check off finished items, and pick study techniques.",
        icon_name="book-open",
        pastel_key="peach",
    )

    overall = analytics.get_overall_statistics()
    sub_stats = analytics.get_subject_statistics()

    with st.container(border=True):
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Your Subjects", str(overall["total_subjects"]))
        m2.metric("Finished So Far", f"{overall['overall_completion_pct']}%")
        m3.metric("Topics Done", str(overall["completed_topics"]))
        m4.metric("Topics Left", str(overall["pending_topics"]))
        st.progress(min(1.0, overall["overall_completion_pct"] / 100.0))

    # Add New Subject Expander (always expanded by default so it's immediately visible)
    with st.expander("+ Create New Subject", expanded=True):
        with st.form("create_subject_form", clear_on_submit=True):
            c1, c2, c3 = st.columns([2, 1, 1])
            new_name = c1.text_input("Subject Name *", placeholder="e.g., Maths 3 or Computer Networks")
            new_code = c2.text_input("Code (optional)", placeholder="e.g., CS402")
            new_hours = c3.number_input("Planned Study Hours", min_value=1.0, max_value=500.0, value=15.0, step=1.0)
            new_desc = st.text_area("Short Overview (optional)", height=70)
            new_color = st.selectbox("Color Tag", COLOR_TAG_OPTIONS)
            submitted = st.form_submit_button("Add Subject", type="primary")
            if submitted:
                try:
                    db.create_subject(new_name, new_code, new_desc, new_hours, new_color)
                    st.success(f"Subject '{new_name.strip()}' added.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not create subject: {exc}")

    subjects = db.list_subjects()
    if not subjects:
        render_bluvy("idle", "Create your first subject above to start organizing units and topics!", size=62, uid="sub_empty")
        return

    st.divider()
    stats_map = {s["subject_id"]: s for s in sub_stats}

    pending_sid = st.session_state.pop("pending_subject_id", None)
    if pending_sid is not None:
        for i, s in enumerate(subjects):
            if s["id"] == pending_sid:
                st.session_state["subjects_active_idx"] = i
                break

    sc_sel, sc_del = st.columns([3.5, 1.1])
    with sc_sel:
        sel_idx = st.selectbox(
            "Select Subject to Manage",
            range(len(subjects)),
            format_func=lambda i: f"{subjects[i]['name']} ({stats_map[subjects[i]['id']]['completion_pct']}% complete)",
            key="subjects_active_idx",
        )
    subject = subjects[sel_idx]
    sid = subject["id"]
    sstat = stats_map[sid]
    with sc_del:
        st.write("")
        st.write("")
        with st.popover("Delete Subject", use_container_width=True):
            st.warning(f"Delete **{subject['name']}** and all its topics, notes, cards, and sessions?")
            if st.button("Yes, Delete Subject", key=f"top_del_sub_{sid}", type="primary", use_container_width=True):
                db.delete_subject(sid)
                st.success(f"Deleted '{subject['name']}'.")
                st.rerun()

    # Subject Summary & Edit/Delete Controls
    with st.container(border=True):
        render_subject_accent_strip(sel_idx)
        top_left, top_right = st.columns([3, 1])
        with top_left:
            title_txt = subject["name"] + (f" ({subject['code']})" if subject["code"] else "")
            st.subheader(title_txt)
            if subject["description"]:
                st.write(subject["description"])
        with top_right:
            st.caption(f"Tag: **{subject.get('color_tag', 'Soft Lavender')}**")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Planned Time", f"{sstat['allocated_hours']}h")
        c2.metric("Time Studied", f"{sstat['actual_hours']}h")
        c3.metric("Hours Left", f"{sstat['remaining_hours']}h")
        c4.metric("Finished", f"{sstat['completion_pct']}%")
        st.progress(min(1.0, sstat["completion_pct"] / 100.0))

        with st.expander("Edit or Delete Subject"):
            with st.form(f"edit_subject_form_{sid}"):
                e1, e2, e3 = st.columns([2, 1, 1])
                ed_name = e1.text_input("Subject Name", value=subject["name"])
                ed_code = e2.text_input("Course Code", value=subject["code"])
                ed_alloc = e3.number_input(
                    "Allocated Hours",
                    min_value=1.0,
                    max_value=500.0,
                    value=float(subject["allocated_hours"]),
                    step=1.0,
                )
                ed_desc = st.text_area("Description", value=subject["description"], height=70)
                cur_tag = subject.get("color_tag", COLOR_TAG_OPTIONS[0])
                tag_idx = COLOR_TAG_OPTIONS.index(cur_tag) if cur_tag in COLOR_TAG_OPTIONS else 0
                ed_tag = st.selectbox("Pastel Tag", COLOR_TAG_OPTIONS, index=tag_idx)
                save_col, del_col = st.columns(2)
                if save_col.form_submit_button("Save Subject Changes", type="primary"):
                    try:
                        db.update_subject(sid, ed_name, ed_code, ed_desc, ed_alloc, ed_tag)
                        st.success("Subject updated.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Update failed: {exc}")
                if del_col.form_submit_button("Delete Subject"):
                    st.session_state[f"confirm_del_sub_{sid}"] = True

            if st.session_state.get(f"confirm_del_sub_{sid}"):
                st.warning(
                    f"Deleting **{subject['name']}** will permanently remove its units, topics, sessions, notes, flashcards, quizzes, and exam data."
                )
                y_col, n_col = st.columns(2)
                if y_col.button("Confirm Permanent Delete", key=f"yes_del_sub_{sid}", type="primary"):
                    db.delete_subject(sid)
                    st.session_state.pop(f"confirm_del_sub_{sid}", None)
                    st.success("Subject deleted.")
                    st.rerun()
                if n_col.button("Cancel", key=f"no_del_sub_{sid}"):
                    st.session_state.pop(f"confirm_del_sub_{sid}", None)
                    st.rerun()

    # Little quick section right inside each subject to choose Study Techniques with 4-line descriptions
    assigned_techs = db.list_technique_assignments(subject_id=sid)
    assigned_keys = {a["technique_key"] for a in assigned_techs}
    assigned_names = [TECHNIQUES[k]["name"] for k in assigned_keys if k in TECHNIQUES]
    with st.expander(
        f"Study Techniques for {subject['name']} ({len(assigned_names)} selected: {', '.join(assigned_names) or 'None yet'})",
        expanded=True,
    ):
        st.caption("Pick the study methods you want to use for this subject:")
        chosen_cat = st.selectbox("Browse Category", TECHNIQUE_CATEGORIES, key=f"sub_tech_cat_{sid}")
        cat_items = [(k, v) for k, v in TECHNIQUES.items() if v["category"] == chosen_cat]
        t_cols = st.columns(2)
        for idx, (tk, tv) in enumerate(cat_items):
            with t_cols[idx % 2]:
                with st.container(border=True):
                    chk = st.checkbox(tv["name"], value=(tk in assigned_keys), key=f"sub_tech_chk_{sid}_{tk}")
                    st.text(tv["summary_4line"])
                    if chk and tk not in assigned_keys:
                        db.assign_technique(sid, tk, tv["tagline"])
                        st.rerun()
                    elif not chk and tk in assigned_keys:
                        db.unassign_technique(sid, tk)
                        st.rerun()

    # Central Subject Container Tabs
    tab_syllabus, tab_sessions, tab_notes, tab_cards, tab_quizzes, tab_exams = st.tabs(
        [
            "Units & Topics",
            "Study Sessions",
            "Notes & Files",
            "Flashcards",
            "Quizzes",
            "Exam Prep",
        ]
    )

    with tab_syllabus:
        _render_syllabus_editor(sid)

    with tab_sessions:
        sessions = db.list_study_sessions(subject_id=sid, limit=50)
        if not sessions:
            st.info("No study sessions logged for this subject yet. Use **Study Timer** to start one.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "Date": (r["started_at"] or "")[:10],
                        "Topic": r.get("topic_name") or "General",
                        "Duration": format_hms(r["duration_seconds"]),
                        "Notes": r.get("notes") or "",
                    }
                    for r in sessions
                ]
            )
            st.dataframe(df, use_container_width=True, hide_index=True)

    with tab_notes:
        notes = db.list_notes(subject_id=sid)
        resources = db.list_resources(subject_id=sid)
        st.markdown(f"**Uploaded Resources ({len(resources)})**")
        if resources:
            res_df = pd.DataFrame(
                [
                    {
                        "Title": r["title"],
                        "Type": r["source_type"].upper(),
                        "Topic": r.get("topic_name") or "General",
                        "Status": r["extraction_status"],
                    }
                    for r in resources
                ]
            )
            st.dataframe(res_df, use_container_width=True, hide_index=True)
        else:
            st.caption("No study resources uploaded for this subject yet.")

        st.markdown(f"**Saved Notes ({len(notes)})**")
        for n in notes:
            with st.expander(f"{n['title']}  —  {n.get('topic_name') or 'General'}"):
                st.markdown(n["content_md"])

    with tab_cards:
        cards = db.list_flashcards(subject_id=sid)
        if not cards:
            st.caption("No flashcards created for this subject yet. Generate them in **AI Study Assistant**.")
        else:
            c_df = pd.DataFrame(
                [
                    {
                        "Topic": c.get("topic_name") or "General",
                        "Question": c["question"],
                        "Answer": c["answer"],
                        "Mastery": c["mastery_level"],
                        "Reviews": c["times_reviewed"],
                    }
                    for c in cards
                ]
            )
            st.dataframe(c_df, use_container_width=True, hide_index=True)

    with tab_quizzes:
        quizzes = db.list_quizzes(subject_id=sid)
        attempts = db.list_quiz_attempts(subject_id=sid)
        st.caption(f"Saved Quizzes: {len(quizzes)}  |  Completed Attempts: {len(attempts)}")
        if attempts:
            a_df = pd.DataFrame(
                [
                    {
                        "Quiz": a["quiz_title"],
                        "Difficulty": a["difficulty"],
                        "Score": f"{a['score']}/{a['max_score']} ({a['percentage']}%)",
                        "Completed": (a["completed_at"] or "")[:16].replace("T", " "),
                    }
                    for a in attempts
                ]
            )
            st.dataframe(a_df, use_container_width=True, hide_index=True)

    with tab_exams:
        patterns = db.list_exam_patterns(subject_id=sid)
        pyqs = db.list_pyq_papers(subject_id=sid)
        papers = db.list_sample_papers(subject_id=sid)
        mocks = db.list_mock_attempts(subject_id=sid)
        e1, e2, e3, e4 = st.columns(4)
        e1.metric("Exam Patterns", str(len(patterns)))
        e2.metric("PYQ Papers", str(len(pyqs)))
        e3.metric("Sample Papers", str(len(papers)))
        e4.metric("Mock Attempts", str(len(mocks)))


def _render_syllabus_editor(subject_id: int) -> None:
    with st.form(f"add_unit_form_{subject_id}", clear_on_submit=True):
        u_col1, u_col2 = st.columns([4, 1])
        unit_name = u_col1.text_input("Add New Unit", placeholder="e.g., Unit 4: Greedy Algorithms")
        if u_col2.form_submit_button("Add Unit", use_container_width=True):
            try:
                db.create_unit(subject_id, unit_name)
                st.success(f"Added unit '{unit_name.strip()}'.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not add unit: {exc}")

    hierarchy = db.get_subject_hierarchy(subject_id)
    if not hierarchy:
        st.info("No units added yet. Add a unit above to build your syllabus tree.")
        return

    for unit in hierarchy:
        uid = unit["id"]
        with st.container(border=True):
            uh1, uh2 = st.columns([3, 1])
            with uh1:
                st.markdown(f"### {unit['name']}")
                st.caption(
                    f"Unit Completion: **{unit['completion_pct']}%** "
                    f"({unit['completed_count']}/{unit['total_count']} topics)"
                )
            with uh2:
                st.progress(min(1.0, unit["completion_pct"] / 100.0))

            with st.expander("Rename or Remove Unit"):
                ru1, ru2, ru3 = st.columns([3, 1, 1])
                new_uname = ru1.text_input("Unit Name", value=unit["name"], key=f"rename_u_inp_{uid}")
                if ru2.button("Rename", key=f"rename_u_btn_{uid}"):
                    try:
                        db.rename_unit(uid, new_uname)
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
                if ru3.button("Delete Unit", key=f"del_u_btn_{uid}"):
                    db.delete_unit(uid)
                    st.rerun()

            # Add Topic inside Unit
            with st.form(f"add_topic_form_{uid}", clear_on_submit=True):
                tc1, tc2, tc3 = st.columns([3, 1, 1])
                t_name = tc1.text_input("New Topic", placeholder="e.g., Huffman Coding", key=f"new_t_inp_{uid}")
                t_diff = tc2.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1, key=f"new_t_diff_{uid}")
                if tc3.form_submit_button("Add Topic", use_container_width=True):
                    try:
                        db.create_topic(uid, subject_id, t_name, t_diff)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not add topic: {exc}")

            # List Topics
            for topic in unit["topics"]:
                tid = topic["id"]
                tcol1, tcol2, tcol3, tcol4 = st.columns([0.45, 3.2, 1.0, 0.8])
                checked = tcol1.checkbox(
                    "Done",
                    value=bool(topic["is_completed"]),
                    key=f"chk_topic_{tid}",
                    label_visibility="collapsed",
                )
                if checked != bool(topic["is_completed"]):
                    db.set_topic_completed(tid, checked)
                    st.rerun()

                status_lbl = "Completed" if topic["is_completed"] else "Pending"
                tcol2.markdown(f"**{topic['name']}** — `{topic['difficulty']}` · *{status_lbl}*")

                with tcol3.popover("Edit"):
                    ed_tname = st.text_input("Rename Topic", value=topic["name"], key=f"ed_t_name_{tid}")
                    ed_tdiff = st.selectbox(
                        "Difficulty",
                        ["Easy", "Medium", "Hard"],
                        index=["Easy", "Medium", "Hard"].index(topic["difficulty"])
                        if topic["difficulty"] in ["Easy", "Medium", "Hard"]
                        else 1,
                        key=f"ed_t_diff_{tid}",
                    )
                    if st.button("Save Topic", key=f"save_t_{tid}"):
                        try:
                            db.rename_topic(tid, ed_tname, ed_tdiff)
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

                if tcol4.button("Delete", key=f"del_t_{tid}"):
                    db.delete_topic(tid)
                    st.rerun()

                # Subtopics
                subtopics = topic.get("subtopics", [])
                with st.expander(f"Subtopics ({len(subtopics)})", expanded=False):
                    for sub in subtopics:
                        sub_id = sub["id"]
                        sc1, sc2, sc3, sc4 = st.columns([0.45, 3.2, 1.0, 0.8])
                        sub_chk = sc1.checkbox(
                            "Sub done",
                            value=bool(sub["is_completed"]),
                            key=f"chk_sub_{sub_id}",
                            label_visibility="collapsed",
                        )
                        if sub_chk != bool(sub["is_completed"]):
                            db.set_subtopic_completed(sub_id, sub_chk)
                            st.rerun()
                        sc2.write(sub["name"])
                        with sc3.popover("Rename"):
                            new_sname = st.text_input("Subtopic Name", value=sub["name"], key=f"ed_s_name_{sub_id}")
                            if st.button("Save", key=f"save_s_{sub_id}"):
                                try:
                                    db.rename_subtopic(sub_id, new_sname)
                                    st.rerun()
                                except Exception as exc:
                                    st.error(str(exc))
                        if sc4.button("Remove", key=f"del_s_{sub_id}"):
                            db.delete_subtopic(sub_id)
                            st.rerun()

                    with st.form(f"add_sub_form_{tid}", clear_on_submit=True):
                        as1, as2 = st.columns([4, 1])
                        sub_name = as1.text_input("Add Subtopic", placeholder="e.g., Prefix-free property proof", key=f"new_sub_{tid}")
                        if as2.form_submit_button("Add", use_container_width=True):
                            try:
                                db.create_subtopic(tid, sub_name)
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))
