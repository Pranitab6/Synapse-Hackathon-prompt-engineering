"""MCQ Quiz Creator and Live Quiz Runner on the same page."""

from __future__ import annotations

import json
import pandas as pd
import streamlit as st

import database as db
from modules.bluvy import render_bluvy
from modules.theme_ui import get_theme_chart_colors
from modules.ui_helpers import (
    get_runtime_ai_config,
    render_quick_add_subject_popover,
    resolve_subject_index,
)
from services import ai_service


def render_quizzes_tab(
    default_subject_id: int | None = None,
    resources: list[dict] | None = None,
) -> None:
    subjects = db.list_subjects()
    if not subjects:
        st.info("No subjects yet. Create your first subject here:")
        render_quick_add_subject_popover("qz_empty", label="+ Add Subject")
        return

    all_resources = resources if resources is not None else db.list_resources()
    sub_names = [s["name"] for s in subjects]
    def_idx = next((i for i, s in enumerate(subjects) if s["id"] == default_subject_id), 0)
    def_idx = resolve_subject_index(subjects, "qz_subject_sel", def_idx)

    qz_c1, qz_c2 = st.columns([3.2, 1.1])
    with qz_c1:
        sel_idx = st.selectbox(
            "Subject",
            range(len(subjects)),
            index=def_idx,
            format_func=lambda i: sub_names[i],
            key="qz_subject_sel",
        )
    with qz_c2:
        st.write("")
        st.write("")
        render_quick_add_subject_popover("qz_inline", label="+ Add Subject", select_state_key="qz_subject_sel")

    subject = subjects[sel_idx]
    sid = subject["id"]
    quizzes = db.list_quizzes(subject_id=sid)

    # ------------------------------------------------------------------
    # Section 1: Create / Generate Quiz (same page!)
    # ------------------------------------------------------------------
    with st.expander("Create a New Quiz", expanded=(len(quizzes) == 0)):
        sub_res = [r for r in all_resources if r["subject_id"] == sid and (r.get("extracted_text") or "").strip()]
        src_choice = st.radio(
            "Quiz Source",
            ["From My Uploaded Material", "Paste Notes / Text Right Here"],
            horizontal=True,
            key=f"qz_src_mode_{sid}",
        )

        chosen_text = ""
        chosen_topic = ""
        chosen_unit_id = None
        chosen_topic_id = None
        chosen_res_id = None
        default_title = f"{subject['name']} Practice Quiz"

        if src_choice == "From My Uploaded Material":
            if not sub_res:
                st.info("No study files uploaded for this subject yet. Switch to **Paste Notes / Text Right Here** or add a file in **Add Study Material**.")
            else:
                r_idx = st.selectbox(
                    "Pick Study Material",
                    range(len(sub_res)),
                    format_func=lambda i: f"{sub_res[i]['title']} ({sub_res[i]['source_type'].upper()})",
                    key="qz_res_sel",
                )
                res = sub_res[r_idx]
                chosen_text = res["extracted_text"]
                chosen_topic = res.get("topic_name") or ""
                chosen_unit_id = res.get("unit_id")
                chosen_topic_id = res.get("topic_id")
                chosen_res_id = res["id"]
                default_title = f"{res['title'][:35]} Quiz"
        else:
            chosen_topic = st.text_input("Topic Name (optional)", placeholder="e.g., Differential Equations", key=f"qz_paste_topic_{sid}")
            chosen_text = st.text_area("Paste your notes or topic text here", height=110, key=f"qz_paste_txt_{sid}")

        c1, c2, c3 = st.columns(3)
        q_title = c1.text_input("Quiz Title", value=default_title, key=f"qz_title_in_{sid}")
        difficulty = c2.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1, key="qz_diff_in")
        q_count = c3.slider("Number of Questions", min_value=3, max_value=15, value=5, key="qz_cnt_in")

        if st.button("Create Quiz & Start Below", type="primary", key="qz_gen_btn", use_container_width=True):
            if not chosen_text.strip():
                st.warning("Please select study material or paste some text first.")
            else:
                with st.spinner("Creating your quiz questions..."):
                    out = ai_service.generate_mcq_quiz(
                        chosen_text,
                        subject["name"],
                        chosen_topic,
                        difficulty=difficulty,
                        count=q_count,
                        ai_cfg=get_runtime_ai_config(),
                    )
                if out.get("error"):
                    st.warning(out["error"])
                qid = db.create_quiz(
                    sid,
                    q_title or f"{subject['name']} Quiz",
                    difficulty,
                    out["questions"],
                    unit_id=chosen_unit_id,
                    topic_id=chosen_topic_id,
                    resource_id=chosen_res_id,
                )
                st.session_state["active_quiz_id"] = qid
                st.success("Quiz ready! Answer the questions right below.")
                st.rerun()

    st.divider()

    # ------------------------------------------------------------------
    # Section 2: Attempt Quiz RIGHT HERE on the same page
    # ------------------------------------------------------------------
    st.subheader("Attempt Quiz")
    if not quizzes:
        st.info("No quizzes yet for this subject. Create one right above to start practicing!")
    else:
        active_id = st.session_state.get("active_quiz_id")
        q_def_idx = next((i for i, q in enumerate(quizzes) if q["id"] == active_id), 0)
        qs1, qs2 = st.columns([3.3, 1.0])
        with qs1:
            qz_idx = st.selectbox(
                "Choose Quiz to Take",
                range(len(quizzes)),
                index=q_def_idx,
                format_func=lambda i: f"{quizzes[i]['title']} ({quizzes[i]['difficulty']}, {quizzes[i]['question_count']} Questions)",
                key="qz_attempt_sel",
            )
        quiz = quizzes[qz_idx]
        with qs2:
            st.write("")
            st.write("")
            if st.button("Delete Quiz", key=f"del_quiz_btn_{quiz['id']}", use_container_width=True):
                db.delete_quiz(quiz["id"])
                st.success("Quiz deleted.")
                st.rerun()
        questions = json.loads(quiz["questions_json"])

        res_data = st.session_state.get(f"last_quiz_result_{quiz['id']}")

        with st.container(border=True):
            st.caption(f"Quiz: **{quiz['title']}**  |  Difficulty: `{quiz['difficulty']}`  |  {len(questions)} Questions ({len(questions)} Total Marks)")

            if res_data:
                pct = round((res_data["score"] / max(1, res_data["max"])) * 100.0, 1)
                wrong_items = [
                    (idx, q, ans)
                    for idx, (q, ans) in enumerate(zip(res_data["questions"], res_data["answers"]))
                    if not ans["is_correct"]
                ]
                correct_cnt = res_data["score"]
                wrong_cnt = len(wrong_items)

                if pct >= 80:
                    render_bluvy("celebrating", f"Awesome! You scored {res_data['score']}/{res_data['max']} ({pct}%)!", size=66, uid=f"qz_b_{quiz['id']}")
                elif pct >= 50:
                    render_bluvy("happy", f"Good effort — {res_data['score']}/{res_data['max']} ({pct}%). Let's check the missed ones!", size=62, uid=f"qz_b_{quiz['id']}")
                else:
                    render_bluvy("thinking", f"Scored {res_data['score']}/{res_data['max']} ({pct}%). Review these answers together!", size=62, uid=f"qz_b_{quiz['id']}")

                sc1, sc2, sc3, sc4 = st.columns(4)
                sc1.metric("Marks Scored", f"{res_data['score']} / {res_data['max']}")
                sc2.metric("Percentage", f"{pct}%")
                sc3.metric("Correct", str(correct_cnt))
                sc4.metric("Wrong", str(wrong_cnt))

                if wrong_items:
                    st.error(f"**What You Got Wrong ({wrong_cnt} question(s)):**")
                    for idx, q, ans in wrong_items:
                        opts = q.get("options", [])
                        sel_txt = opts[ans["selected"]] if ans["selected"] is not None and ans["selected"] < len(opts) else "Not answered"
                        cor_txt = opts[ans["correct"]] if ans["correct"] < len(opts) else ""
                        st.markdown(
                            f"- **Q{idx + 1} (0/1 mark):** {q['question']}\n"
                            f"  - Your answer: `{sel_txt}`  |  **Correct answer:** `{cor_txt}`\n"
                            f"  - *Explanation:* {q.get('explanation', '')}"
                        )
                else:
                    st.success("Perfect score! You got every question right!")

                if res_data["weak_topics"]:
                    st.warning("Topics to review: **" + ", ".join(res_data["weak_topics"]) + "**")

                with st.expander("Full Question-by-Question Breakdown (All Answers & Marks)", expanded=True):
                    for idx, (q, ans) in enumerate(zip(res_data["questions"], res_data["answers"])):
                        opts = q.get("options", [])
                        sel_txt = opts[ans["selected"]] if ans["selected"] is not None and ans["selected"] < len(opts) else "Not answered"
                        cor_txt = opts[ans["correct"]] if ans["correct"] < len(opts) else ""
                        if ans["is_correct"]:
                            st.success(f"**Q{idx + 1} [1 / 1 mark]:** {q['question']} — Your answer: **{cor_txt}**. {q.get('explanation', '')}")
                        else:
                            st.error(f"**Q{idx + 1} [0 / 1 mark]:** {q['question']} — You picked **{sel_txt}** | Correct: **{cor_txt}**. {q.get('explanation', '')}")

                if st.button("Retake This Quiz", type="primary", key=f"retake_quiz_{quiz['id']}", use_container_width=True):
                    st.session_state.pop(f"last_quiz_result_{quiz['id']}", None)
                    st.rerun()
            else:
                with st.form(f"quiz_attempt_form_{quiz['id']}"):
                    user_choices: list[int | None] = []
                    for idx, q in enumerate(questions):
                        st.markdown(f"**Q{idx + 1}. {q['question']}** *(1 Mark)*")
                        st.caption(f"Topic: {q.get('topic', 'General')}")
                        opts = q.get("options", [])
                        choice = st.radio(
                            f"Select answer for Q{idx + 1}",
                            range(len(opts)),
                            index=None,
                            format_func=lambda opt_i, o=opts: o[opt_i],
                            key=f"qz_q_{quiz['id']}_{idx}",
                            label_visibility="collapsed",
                        )
                        user_choices.append(choice)
                        if idx < len(questions) - 1:
                            st.divider()

                    submitted = st.form_submit_button("Submit & Check Marks", type="primary", use_container_width=True)
                    if submitted:
                        score = 0
                        answers_record = []
                        weak_topics_set: list[str] = []
                        for idx, q in enumerate(questions):
                            correct_idx = int(q.get("correct_index", 0))
                            sel = user_choices[idx]
                            is_ok = (sel is not None) and (int(sel) == correct_idx)
                            if is_ok:
                                score += 1
                            else:
                                t_lbl = q.get("topic") or quiz.get("topic_name") or subject["name"]
                                if t_lbl not in weak_topics_set:
                                    weak_topics_set.append(t_lbl)
                            answers_record.append(
                                {
                                    "q_index": idx,
                                    "selected": int(sel) if sel is not None else None,
                                    "correct": correct_idx,
                                    "is_correct": is_ok,
                                    "topic": q.get("topic", "General"),
                                }
                            )
                        db.save_quiz_attempt(
                            quiz["id"],
                            sid,
                            score=float(score),
                            max_score=float(len(questions)),
                            answers=answers_record,
                            weak_topics=weak_topics_set,
                            topic_id=quiz.get("topic_id"),
                        )
                        st.session_state[f"last_quiz_result_{quiz['id']}"] = {
                            "score": score,
                            "max": len(questions),
                            "answers": answers_record,
                            "weak_topics": weak_topics_set,
                            "questions": questions,
                        }
                        st.rerun()

    st.divider()

    # ------------------------------------------------------------------
    # Section 3: Past Quiz Scores (right below, collapsible)
    # ------------------------------------------------------------------
    with st.expander("Past Quiz Scores & History"):
        attempts = db.list_quiz_attempts(subject_id=sid, limit=30)
        if not attempts:
            st.caption("No completed quiz attempts yet.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "Quiz": a["quiz_title"],
                        "Difficulty": a["difficulty"],
                        "Score": f"{a['score']}/{a['max_score']}",
                        "Percentage": a["percentage"],
                        "Topics to Review": ", ".join(json.loads(a.get("weak_topics_json") or "[]")) or "None",
                        "Date": (a["completed_at"] or "")[:16].replace("T", " "),
                    }
                    for a in attempts
                ]
            )
            st.dataframe(df, use_container_width=True, hide_index=True)
            da1, da2 = st.columns([3.2, 1.1])
            del_a_idx = da1.selectbox(
                "Remove a Quiz Attempt",
                range(len(attempts)),
                format_func=lambda i: f"{attempts[i]['quiz_title']} — {attempts[i]['score']}/{attempts[i]['max_score']} ({(attempts[i]['completed_at'] or '')[:16].replace('T', ' ')})",
                key=f"qz_del_att_sel_{sid}",
            )
            with da2:
                st.write("")
                st.write("")
                if st.button("Delete Attempt", key=f"qz_del_att_btn_{sid}", use_container_width=True):
                    db.delete_quiz_attempt(attempts[del_a_idx]["id"])
                    st.rerun()
            if st.toggle("Show Graph", value=False, key=f"qz_show_graph_{sid}"):
                st.bar_chart(df.set_index("Quiz")[["Percentage"]], color=get_theme_chart_colors()[0])
