"""Timed Mock Examination runner, Answer Keys viewer, and Post-Exam Analytics."""

from __future__ import annotations

import json
from datetime import datetime, timezone
import pandas as pd
import streamlit as st

import database as db
from modules.ui_helpers import format_hms, get_runtime_ai_config
from services import ai_service, pdf_generator


def _flatten_questions(paper_data: dict) -> list[dict]:
    items = []
    for s_idx, sec in enumerate(paper_data.get("sections", [])):
        for q in sec.get("questions", []):
            item = dict(q)
            item["section_name"] = sec.get("name", f"Section {s_idx + 1}")
            item["section_idx"] = s_idx
            items.append(item)
    return items


def render_mock_exam_tab(default_subject_id: int | None = None) -> None:
    subjects = db.list_subjects()
    if not subjects:
        st.info("Create a subject first.")
        return

    papers = db.list_sample_papers(subject_id=default_subject_id) if default_subject_id else db.list_sample_papers()
    if not papers:
        st.info("Generate or save a sample question paper in **Sample Paper Generator** first.")
        return

    sub_tab_mock, sub_tab_keys, sub_tab_history = st.tabs(
        ["Timed Mock Examination", "Answer Keys & Marking Schemes", "Past Mock Attempts"]
    )

    # ------------------------------------------------------------------
    # Subtab 1: Timed Mock Examination
    # ------------------------------------------------------------------
    with sub_tab_mock:
        p_idx = st.selectbox(
            "Select Sample Paper for Mock Exam",
            range(len(papers)),
            format_func=lambda i: f"{papers[i]['subject_name']} — {papers[i]['title']} ({papers[i]['total_marks']}m, {papers[i]['duration_minutes']}m)",
            key="mock_paper_sel",
        )
        paper_row = papers[p_idx]
        paper_data = json.loads(paper_row["paper_json"])
        answer_key = json.loads(paper_row["answer_key_json"])
        flat_qs = _flatten_questions(paper_data)

        if not flat_qs:
            st.warning("This paper has no questions.")
            return

        state_key = f"mock_session_{paper_row['id']}"
        mock_state = st.session_state.get(state_key)

        if mock_state is None:
            with st.container(border=True):
                st.markdown(f"### {paper_row['title']}")
                st.caption(
                    f"Subject: **{paper_row['subject_name']}**  |  Total Marks: **{paper_row['total_marks']}**  |  "
                    f"Duration: **{paper_row['duration_minutes']} minutes**  |  Questions: **{len(flat_qs)}**"
                )
                if paper_data.get("instructions"):
                    st.info(f"**Instructions:** {paper_data['instructions']}")
                if st.button("Start Timed Mock Examination", type="primary"):
                    attempt_id = db.create_mock_attempt(
                        paper_row["id"], paper_row["subject_id"], float(paper_row["total_marks"])
                    )
                    st.session_state[state_key] = {
                        "attempt_id": attempt_id,
                        "started_at": datetime.now(timezone.utc).isoformat(),
                        "duration_limit_sec": int(paper_row["duration_minutes"]) * 60,
                        "current_q_idx": 0,
                        "responses": {},
                        "review_flags": set(),
                        "submitted": False,
                        "evaluation": {},
                    }
                    st.rerun()
        elif not mock_state.get("submitted"):
            # Active Mock Exam Runner
            started_dt = datetime.fromisoformat(mock_state["started_at"])
            limit_sec = mock_state["duration_limit_sec"]

            @st.fragment(run_every=1)
            def _exam_timer_bar() -> None:
                elapsed = max(0, int((datetime.now(timezone.utc) - started_dt).total_seconds()))
                remaining = max(0, limit_sec - elapsed)
                t1, t2, t3 = st.columns(3)
                t1.metric("Time Remaining", format_hms(remaining))
                t2.metric("Elapsed", format_hms(elapsed))
                answered_cnt = sum(1 for q in flat_qs if mock_state["responses"].get(q["id"]) not in (None, ""))
                t3.metric("Progress", f"{answered_cnt}/{len(flat_qs)} answered")
                if remaining == 0:
                    st.error("Time is up! Please submit your examination now.")

            _exam_timer_bar()

            # Section-wise & Question Navigation
            sections = paper_data.get("sections", [])
            sec_names = [s.get("name", f"Section {i + 1}") for i, s in enumerate(sections)]
            nav_col, q_col = st.columns([1.2, 2.8])

            with nav_col:
                with st.container(border=True):
                    st.markdown("#### Question Navigator")
                    sel_sec = st.selectbox("Jump to Section", range(len(sec_names)), format_func=lambda i: sec_names[i], key="mock_sec_jump")
                    if st.button("Go to Section", use_container_width=True):
                        first_idx = next((idx for idx, q in enumerate(flat_qs) if q["section_idx"] == sel_sec), 0)
                        mock_state["current_q_idx"] = first_idx
                        st.rerun()

                    st.caption("Status: [Done] Answered | [?] Review | [ ] Pending")
                    for idx, q in enumerate(flat_qs):
                        qid = q["id"]
                        is_ans = mock_state["responses"].get(qid) not in (None, "")
                        is_rev = qid in mock_state["review_flags"]
                        badge = "[?]" if is_rev else ("[Done]" if is_ans else "[ ]")
                        btn_type = "primary" if idx == mock_state["current_q_idx"] else "secondary"
                        if st.button(f"{badge} {qid} ({q['marks']}m)", key=f"nav_q_{qid}", type=btn_type, use_container_width=True):
                            mock_state["current_q_idx"] = idx
                            st.rerun()

            with q_col:
                cur_idx = mock_state["current_q_idx"] % len(flat_qs)
                q = flat_qs[cur_idx]
                qid = q["id"]
                with st.container(border=True):
                    st.caption(
                        f"**{q['section_name']}**  |  Question **{qid}** ({cur_idx + 1}/{len(flat_qs)})  |  "
                        f"**{q['marks']} Marks**  |  Topic: `{q.get('topic', 'General')}`  |  Origin: `{q.get('origin', 'New')}`"
                    )
                    st.markdown(f"### {q['question']}")

                    if q.get("type", "").upper() == "MCQ" and q.get("options"):
                        opts = q["options"]
                        prev_val = mock_state["responses"].get(qid, None)
                        choice = st.radio(
                            "Choose your answer:",
                            range(len(opts)),
                            index=prev_val if isinstance(prev_val, int) and 0 <= prev_val < len(opts) else None,
                            format_func=lambda i, o=opts: f"({['A', 'B', 'C', 'D'][i] if i < 4 else i + 1}) {o}",
                            key=f"mock_ans_mcq_{qid}",
                        )
                        mock_state["responses"][qid] = choice
                    else:
                        prev_txt = str(mock_state["responses"].get(qid) or "")
                        txt_ans = st.text_area(
                            "Write your answer:",
                            value=prev_txt,
                            height=200,
                            key=f"mock_ans_txt_{qid}",
                        )
                        mock_state["responses"][qid] = txt_ans

                    rev_chk = st.checkbox(
                        "Mark for Review",
                        value=(qid in mock_state["review_flags"]),
                        key=f"mock_rev_chk_{qid}",
                    )
                    if rev_chk:
                        mock_state["review_flags"].add(qid)
                    else:
                        mock_state["review_flags"].discard(qid)

                    nb1, nb2, nb3 = st.columns(3)
                    if nb1.button("Previous", disabled=(cur_idx == 0), use_container_width=True):
                        mock_state["current_q_idx"] = max(0, cur_idx - 1)
                        st.rerun()
                    if nb2.button("Save & Next", disabled=(cur_idx >= len(flat_qs) - 1), use_container_width=True):
                        mock_state["current_q_idx"] = min(len(flat_qs) - 1, cur_idx + 1)
                        st.rerun()
                    if nb3.button("Submit Examination", type="primary", use_container_width=True):
                        _evaluate_and_submit_mock(paper_row, flat_qs, answer_key, mock_state, started_dt)
                        st.rerun()
        else:
            # Post-Submission Evaluation, Manual Grading Override, and Analytics
            _render_mock_results(paper_row, flat_qs, answer_key, mock_state, state_key)

    # ------------------------------------------------------------------
    # Subtab 2: Answer Keys & Marking Schemes
    # ------------------------------------------------------------------
    with sub_tab_keys:
        p_idx = st.selectbox(
            "Select Sample Paper",
            range(len(papers)),
            format_func=lambda i: f"{papers[i]['subject_name']} — {papers[i]['title']}",
            key="ak_paper_sel",
        )
        p_row = papers[p_idx]
        p_data = json.loads(p_row["paper_json"])
        a_key = json.loads(p_row["answer_key_json"])

        pdf_with_ak = pdf_generator.generate_sample_paper_pdf(p_row, p_data, a_key, include_answers=True)
        st.download_button(
            "Download Question Paper + Answer Key (PDF)",
            data=pdf_with_ak,
            file_name=f"{p_row['title'].replace(' ', '_')}_with_answers.pdf",
            mime="application/pdf",
        )

        for sec in p_data.get("sections", []):
            st.markdown(f"### {sec.get('name', 'Section')}")
            for q in sec.get("questions", []):
                qid = str(q.get("id", ""))
                ak = a_key.get(qid, {})
                with st.expander(f"{qid} ({q.get('marks', 0)} Marks) — {q.get('question', '')[:85]}"):
                    st.write(f"**Question:** {q.get('question', '')}")
                    if "correct_index" in ak and q.get("options"):
                        ci = int(ak["correct_index"])
                        opts = q["options"]
                        if 0 <= ci < len(opts):
                            st.success(f"**Correct Option:** ({['A', 'B', 'C', 'D'][ci]}) {opts[ci]}")
                    st.info(f"**Model Answer:** {ak.get('model_answer', '')}")
                    st.caption(f"**Marking Scheme:** {ak.get('marking_scheme', '')}")

    # ------------------------------------------------------------------
    # Subtab 3: Past Mock Attempts
    # ------------------------------------------------------------------
    with sub_tab_history:
        attempts = db.list_mock_attempts(limit=30)
        if not attempts:
            st.caption("No mock examination attempts recorded yet.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "Paper": a["paper_title"],
                        "Subject": a["subject_name"],
                        "Objective": a["objective_score"],
                        "Descriptive": a["descriptive_score"],
                        "Total": f"{a['total_score']}/{a['max_score']}",
                        "Score %": a["percentage"],
                        "Time": format_hms(a["duration_seconds"]),
                        "Submitted": (a["submitted_at"] or "")[:16].replace("T", " "),
                    }
                    for a in attempts
                ]
            )
            st.dataframe(df, use_container_width=True, hide_index=True)
            ma1, ma2 = st.columns([3.2, 1.1])
            del_m_idx = ma1.selectbox(
                "Remove a Mock Test Attempt",
                range(len(attempts)),
                format_func=lambda i: f"{attempts[i]['paper_title']} — {attempts[i]['total_score']}/{attempts[i]['max_score']} ({(attempts[i]['submitted_at'] or '')[:16].replace('T', ' ')})",
                key="mock_del_att_sel",
            )
            with ma2:
                st.write("")
                st.write("")
                if st.button("Delete Attempt", key="mock_del_att_btn", use_container_width=True):
                    db.delete_mock_attempt(attempts[del_m_idx]["id"])
                    st.rerun()


def _evaluate_and_submit_mock(
    paper_row: dict,
    flat_qs: list[dict],
    answer_key: dict,
    mock_state: dict,
    started_dt: datetime,
) -> None:
    elapsed = max(1, int((datetime.now(timezone.utc) - started_dt).total_seconds()))
    evaluation: dict[str, dict] = {}
    obj_score = 0.0
    desc_score = 0.0
    weak_topics: list[str] = []
    ai_cfg = get_runtime_ai_config()

    with st.spinner("Evaluating objective & descriptive responses..."):
        for q in flat_qs:
            qid = str(q["id"])
            max_m = float(q.get("marks", 0))
            ak = answer_key.get(qid, {})
            ans = mock_state["responses"].get(qid)
            topic = q.get("topic") or "General"

            if q.get("type", "").upper() == "MCQ" and q.get("options"):
                correct_idx = int(ak.get("correct_index", 0))
                is_ok = isinstance(ans, int) and ans == correct_idx
                awarded = max_m if is_ok else 0.0
                obj_score += awarded
                if not is_ok and topic not in weak_topics:
                    weak_topics.append(topic)
                evaluation[qid] = {
                    "kind": "objective",
                    "awarded": awarded,
                    "max": max_m,
                    "is_correct": is_ok,
                    "feedback": "Correct!" if is_ok else f"Incorrect. Correct option: {['A','B','C','D'][correct_idx]}.",
                    "topic": topic,
                }
            else:
                res = ai_service.evaluate_descriptive_answer(
                    q.get("question", ""),
                    ak.get("model_answer", ""),
                    ak.get("marking_scheme", ""),
                    max_m,
                    str(ans or ""),
                    ai_cfg=ai_cfg,
                )
                awarded = float(res["suggested_marks"])
                desc_score += awarded
                if max_m > 0 and (awarded / max_m) < 0.6 and topic not in weak_topics:
                    weak_topics.append(topic)
                evaluation[qid] = {
                    "kind": "descriptive",
                    "awarded": awarded,
                    "max": max_m,
                    "feedback": res["feedback"],
                    "topic": topic,
                }

    total = round(obj_score + desc_score, 2)
    max_total = float(paper_row["total_marks"])
    db.submit_mock_attempt(
        mock_state["attempt_id"],
        duration_seconds=elapsed,
        responses=mock_state["responses"],
        evaluation=evaluation,
        objective_score=obj_score,
        descriptive_score=desc_score,
        total_score=total,
        max_score=max_total,
        weak_topics=weak_topics,
    )
    mock_state["submitted"] = True
    mock_state["elapsed"] = elapsed
    mock_state["evaluation"] = evaluation
    mock_state["weak_topics"] = weak_topics


def _render_mock_results(
    paper_row: dict,
    flat_qs: list[dict],
    answer_key: dict,
    mock_state: dict,
    state_key: str,
) -> None:
    evaluation = mock_state["evaluation"]
    obj_score = sum(v["awarded"] for v in evaluation.values() if v["kind"] == "objective")
    desc_score = sum(v["awarded"] for v in evaluation.values() if v["kind"] == "descriptive")
    total_score = round(obj_score + desc_score, 2)
    max_score = float(paper_row["total_marks"])
    pct = round((total_score / max_score) * 100.0, 1) if max_score else 0.0

    with st.container(border=True):
        st.subheader("Mock Examination Results")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Marks Scored", f"{total_score} / {max_score}")
        c2.metric("Percentage", f"{pct}%")
        c3.metric("Objective Marks", f"{obj_score}")
        c4.metric("Descriptive Marks", f"{desc_score}")

    # Immediate summary of what was wrong / missed right at the top
    missed_items = [
        (q, evaluation.get(str(q["id"]), {}))
        for q in flat_qs
        if float(evaluation.get(str(q["id"]), {}).get("awarded", 0)) < float(evaluation.get(str(q["id"]), {}).get("max", 0))
    ]
    if missed_items:
        st.error(f"**Questions Missed or Partial Marks ({len(missed_items)}):**")
        for q, ev in missed_items:
            qid = str(q["id"])
            ak = answer_key.get(qid, {})
            stu_ans = mock_state["responses"].get(qid)
            if ev.get("kind") == "objective" and q.get("options"):
                opts = q["options"]
                stu_txt = opts[stu_ans] if isinstance(stu_ans, int) and stu_ans < len(opts) else "Not answered"
                ci = int(ak.get("correct_index", 0))
                cor_txt = opts[ci] if 0 <= ci < len(opts) else ""
                st.markdown(f"- **{qid} ({ev.get('awarded', 0)}/{ev.get('max', 0)} marks):** You picked `{stu_txt}` | **Right answer:** `{cor_txt}`")
            else:
                st.markdown(f"- **{qid} ({ev.get('awarded', 0)}/{ev.get('max', 0)} marks):** {q.get('question', '')[:90]} — {ev.get('feedback', '')}")
    else:
        st.success("Full marks on every question!")

    # Unit/Topic-wise performance breakdown
    topic_perf: dict[str, dict[str, float]] = {}
    weak_topics: list[str] = []
    for q in flat_qs:
        qid = str(q["id"])
        ev = evaluation.get(qid, {})
        t = ev.get("topic", "General")
        topic_perf.setdefault(t, {"earned": 0.0, "max": 0.0})
        topic_perf[t]["earned"] += float(ev.get("awarded", 0.0))
        topic_perf[t]["max"] += float(ev.get("max", 0.0))

    perf_rows = []
    for t, vals in topic_perf.items():
        tpct = round((vals["earned"] / vals["max"]) * 100.0, 1) if vals["max"] > 0 else 0.0
        if tpct < 60.0:
            weak_topics.append(t)
        perf_rows.append({"Topic / Area": t, "Score": f"{vals['earned']}/{vals['max']}", "Accuracy %": tpct})

    st.markdown("#### Topic-Wise Performance & Revision Guidance")
    st.dataframe(pd.DataFrame(perf_rows), use_container_width=True, hide_index=True)

    if weak_topics:
        st.warning("Weak Topics Identified: **" + ", ".join(weak_topics) + "**")
        sid = paper_row["subject_id"]
        all_cards = db.list_flashcards(subject_id=sid)
        all_notes = db.list_notes(subject_id=sid)
        rel_cards = [c for c in all_cards if any(wt.lower() in (c.get("topic_name") or "").lower() or wt.lower() in c["question"].lower() for wt in weak_topics)]
        rel_notes = [n for n in all_notes if any(wt.lower() in (n.get("topic_name") or "").lower() or wt.lower() in n["title"].lower() for wt in weak_topics)]
        st.info(
            f"**Recommended Revision Activities:** Review {len(rel_notes)} matching saved note(s) and practice "
            f"{len(rel_cards)} relevant flashcard(s) in **AI Study Assistant**, or convert missed questions below into new flashcards."
        )
    else:
        st.success("Strong performance across all tested topics!")

    st.divider()
    st.markdown("#### Question-by-Question Review & Manual Descriptive Grading")
    manual_changed = False
    for q in flat_qs:
        qid = str(q["id"])
        ev = evaluation.get(qid, {})
        ak = answer_key.get(qid, {})
        stu_ans = mock_state["responses"].get(qid)
        is_missed = float(ev.get("awarded", 0)) < float(ev.get("max", 0))
        with st.expander(
            f"{qid} ({ev.get('awarded', 0)}/{ev.get('max', 0)} marks) — {q.get('question', '')[:80]}",
            expanded=is_missed,
        ):
            st.write(f"**Question:** {q.get('question', '')}")
            if ev.get("kind") == "objective" and q.get("options"):
                opts = q["options"]
                stu_txt = opts[stu_ans] if isinstance(stu_ans, int) and stu_ans < len(opts) else "Unanswered"
                st.write(f"**Your Choice:** {stu_txt}")
                st.write(f"**Feedback:** {ev.get('feedback', '')}")
            else:
                st.write(f"**Your Answer:** {stu_ans or '(No answer)'}")
                st.info(f"**Model Answer:** {ak.get('model_answer', '')}")
                st.caption(f"**Marking Scheme:** {ak.get('marking_scheme', '')}")
                st.caption(f"**Evaluation Note:** {ev.get('feedback', '')}")
                new_m = st.number_input(
                    f"Manual Grade Override ({qid})",
                    min_value=0.0,
                    max_value=float(ev.get("max", 10)),
                    value=float(ev.get("awarded", 0)),
                    step=0.5,
                    key=f"manual_grade_{mock_state['attempt_id']}_{qid}",
                )
                if new_m != float(ev.get("awarded", 0)):
                    ev["awarded"] = new_m
                    manual_changed = True

            if st.button("Convert to Flashcard", key=f"mock_to_fc_{mock_state['attempt_id']}_{qid}"):
                ans_text = ak.get("model_answer", "Review marking scheme.")
                db.create_flashcard(paper_row["subject_id"], q.get("question", ""), ans_text)
                st.success("Added to subject flashcards!")

    if manual_changed:
        new_obj = sum(v["awarded"] for v in evaluation.values() if v["kind"] == "objective")
        new_desc = sum(v["awarded"] for v in evaluation.values() if v["kind"] == "descriptive")
        db.submit_mock_attempt(
            mock_state["attempt_id"],
            duration_seconds=mock_state.get("elapsed", 0),
            responses=mock_state["responses"],
            evaluation=evaluation,
            objective_score=new_obj,
            descriptive_score=new_desc,
            total_score=round(new_obj + new_desc, 2),
            max_score=max_score,
            weak_topics=weak_topics,
        )
        st.success("Updated manual grades saved!")

    if st.button("Start Another Mock Attempt", key=f"reset_mock_{paper_row['id']}"):
        st.session_state.pop(state_key, None)
        st.rerun()
