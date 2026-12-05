"""Exam Preparation Studio: Exam Patterns, Previous Year Papers, and Sample Paper Generator."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import streamlit as st

import database as db
from config import DIFFICULTY_LEVELS, EXAM_TYPES, PATTERN_UPLOAD_EXTENSIONS, PYQ_UPLOAD_EXTENSIONS
from modules.mock_exam import render_mock_exam_tab
from modules.theme_ui import get_theme_chart_colors, render_page_header, render_subject_accent_strip
from modules.ui_helpers import (
    get_runtime_ai_config,
    render_ai_mode_banner,
    render_quick_add_subject_popover,
    resolve_subject_index,
)
from services import ai_service, file_processing, pdf_generator


def render_exam_studio() -> None:
    render_page_header(
        "Exam Preparation Studio",
        "Everything you need to prepare for exams in 4 simple steps.",
        icon_name="graduation-cap",
        pastel_key="sky",
    )

    # Easy on-sight 4-step guide with coordinated pastel strips
    g1, g2, g3, g4 = st.columns(4)
    with g1:
        with st.container(border=True):
            render_subject_accent_strip(0)
            st.markdown("**1. Exam Format**")
            st.caption("Set total marks, time limit, and sections (or upload your pattern).")
    with g2:
        with st.container(border=True):
            render_subject_accent_strip(4)
            st.markdown("**2. Past Papers**")
            st.caption("Add old exam papers so SYNAPSE spots repeated topics.")
    with g3:
        with st.container(border=True):
            render_subject_accent_strip(1)
            st.markdown("**3. Practice Paper**")
            st.caption("Make a custom practice paper and download it as a PDF.")
    with g4:
        with st.container(border=True):
            render_subject_accent_strip(2)
            st.markdown("**4. Timed Test**")
            st.caption("Take a practice test under a timer and see weak areas.")

    render_ai_mode_banner(compact=True)

    subjects = db.list_subjects()
    if not subjects:
        st.warning("No subjects yet. Add your own subject right here:")
        render_quick_add_subject_popover("exam_empty", label="+ Add Subject")
        return

    sub_names = [s["name"] for s in subjects]
    def_ex_idx = resolve_subject_index(subjects, "exam_studio_sub_sel", 0)
    ex_c1, ex_c2 = st.columns([3.2, 1.1])
    with ex_c1:
        sel_idx = st.selectbox(
            "Choose Subject",
            range(len(subjects)),
            index=def_ex_idx,
            format_func=lambda i: sub_names[i],
            key="exam_studio_sub_sel",
        )
    with ex_c2:
        st.write("")
        st.write("")
        render_quick_add_subject_popover("exam_inline", label="+ Add Subject", select_state_key="exam_studio_sub_sel")
    subject = subjects[sel_idx]
    sid = subject["id"]

    # Quick live counts for this subject
    pat_cnt = len(db.list_exam_patterns(subject_id=sid))
    pyq_cnt = len(db.list_pyq_papers(subject_id=sid))
    sp_cnt = len(db.list_sample_papers(subject_id=sid))
    st.caption(
        f"Ready for **{subject['name']}**:  **{pat_cnt}** Exam Format(s)  |  "
        f"**{pyq_cnt}** Past Paper(s)  |  **{sp_cnt}** Practice Paper(s)"
    )

    tab_patterns, tab_pyqs, tab_sample, tab_mock = st.tabs(
        [
            "1. Exam Format",
            "2. Past Papers",
            "3. Practice Paper Maker",
            "4. Answer Keys & Timed Test",
        ]
    )

    with tab_patterns:
        _render_exam_patterns_tab(subject)

    with tab_pyqs:
        _render_pyqs_tab(subject)

    with tab_sample:
        _render_sample_generator_tab(subject)

    with tab_mock:
        render_mock_exam_tab(default_subject_id=sid)


# ----------------------------------------------------------------------
# Tab 1: Exam Pattern Management
# ----------------------------------------------------------------------

def _render_exam_patterns_tab(subject: dict) -> None:
    sid = subject["id"]
    st.subheader(f"Step 1: Set Exam Format — {subject['name']}")
    st.caption("Tell SYNAPSE how your exam is structured (marks, time, sections) so practice papers match your real test.")

    with st.expander("Create or Upload Exam Format", expanded=(len(db.list_exam_patterns(subject_id=sid)) == 0)):
        input_method = st.radio(
            "Provide Pattern Via",
            ["Manual Description / Rules", "Upload Pattern File (PDF, DOCX, Image)"],
            horizontal=True,
            key=f"pat_method_{sid}",
        )
        raw_text = ""
        saved_file_path = ""
        img_bytes = None
        img_mime = "image/png"

        if input_method == "Upload Pattern File (PDF, DOCX, Image)":
            up = st.file_uploader(
                "Upload Exam Pattern",
                type=sorted(PATTERN_UPLOAD_EXTENSIONS),
                key=f"pat_upload_{sid}",
            )
            if up is not None:
                raw_bytes = up.getvalue()
                ext = Path(up.name).suffix.lower().lstrip(".")
                if ext in {"png", "jpg", "jpeg", "webp", "bmp", "tiff"}:
                    img_bytes = raw_bytes
                    img_mime = f"image/{'jpeg' if ext == 'jpg' else ext}"
                if st.button("Extract Pattern from File", key=f"pat_ext_file_{sid}"):
                    with st.spinner("Processing file and extracting pattern..."):
                        res = file_processing.process_and_save_upload(
                            up.name, raw_bytes, PATTERN_UPLOAD_EXTENSIONS, category="patterns"
                        )
                        saved_file_path = res.file_path
                        raw_text = res.extracted_text
                        if not raw_text and img_bytes:
                            ok_v, v_txt, v_msg = ai_service.ocr_image_with_ai_vision(
                                img_bytes, img_mime, ai_cfg=get_runtime_ai_config()
                            )
                            if ok_v:
                                raw_text = v_txt
                            else:
                                st.warning(res.message)
                        out = ai_service.extract_exam_pattern(
                            raw_text,
                            subject["name"],
                            image_bytes=img_bytes,
                            image_mime=img_mime,
                            ai_cfg=get_runtime_ai_config(),
                        )
                        st.session_state[f"pat_draft_{sid}"] = {
                            "pattern": out["pattern"],
                            "raw_text": raw_text,
                            "file_path": saved_file_path,
                            "mode": out["mode"],
                        }
                        if out.get("error"):
                            st.warning(out["error"])
        else:
            manual_desc = st.text_area(
                "Describe or Paste Your University Exam Pattern",
                placeholder=(
                    "Example:\nTotal Marks: 60 | Duration: 2 hours\n"
                    "Section A: 5 MCQs x 2 marks = 10 marks (Compulsory)\n"
                    "Section B: 4 Short Answer questions x 5 marks = 20 marks (Internal choice)\n"
                    "Section C: 3 Long Answer questions x 10 marks = 30 marks (Attempt any 3)"
                ),
                height=140,
                key=f"pat_manual_txt_{sid}",
            )
            if st.button("Parse Pattern Structure", key=f"pat_parse_btn_{sid}"):
                out = ai_service.extract_exam_pattern(
                    manual_desc, subject["name"], ai_cfg=get_runtime_ai_config()
                )
                st.session_state[f"pat_draft_{sid}"] = {
                    "pattern": out["pattern"],
                    "raw_text": manual_desc,
                    "file_path": "",
                    "mode": out["mode"],
                }

        # Review & Edit before Saving
        draft = st.session_state.get(
            f"pat_draft_{sid}",
            {
                "pattern": {
                    "total_marks": 60,
                    "duration_minutes": 120,
                    "instructions": "Attempt all sections. Internal choices apply where indicated.",
                    "sections": [
                        {"name": "Section A", "question_type": "MCQ", "num_questions": 5, "marks_per_question": 2, "compulsory": True, "internal_choice": False, "notes": "Compulsory"},
                        {"name": "Section B", "question_type": "Short Answer", "num_questions": 4, "marks_per_question": 5, "compulsory": False, "internal_choice": True, "notes": "Internal OR choice"},
                        {"name": "Section C", "question_type": "Long Answer", "num_questions": 3, "marks_per_question": 10, "compulsory": False, "internal_choice": True, "notes": "Long analytical"},
                    ],
                },
                "raw_text": "",
                "file_path": "",
            },
        )
        pat = draft["pattern"]
        st.markdown("#### Review & Edit Pattern Before Saving")
        c1, c2, c3, c4 = st.columns([2, 1.2, 1, 1])
        pat_name = c1.text_input("Pattern Name *", value=f"{subject['name']} Standard Pattern", key=f"pat_name_{sid}")
        pat_type = c2.selectbox("Exam Type", EXAM_TYPES, key=f"pat_type_{sid}")
        pat_marks = c3.number_input("Total Marks", min_value=5, max_value=300, value=int(pat.get("total_marks", 60)), key=f"pat_marks_{sid}")
        pat_dur = c4.number_input("Duration (mins)", min_value=15, max_value=360, value=int(pat.get("duration_minutes", 120)), key=f"pat_dur_{sid}")
        pat_instr = st.text_area("Examination Instructions", value=pat.get("instructions", ""), height=70, key=f"pat_instr_{sid}")

        sec_df_init = pd.DataFrame(pat.get("sections", []))
        edited_sec_df = st.data_editor(
            sec_df_init,
            num_rows="dynamic",
            use_container_width=True,
            key=f"pat_sec_editor_{sid}",
            column_config={
                "name": st.column_config.TextColumn("Section Name"),
                "question_type": st.column_config.SelectboxColumn(
                    "Question Type",
                    options=["MCQ", "Short Answer", "Long Answer", "Numerical", "Case Study", "Descriptive"],
                ),
                "num_questions": st.column_config.NumberColumn("# Questions", min_value=1, max_value=50, step=1),
                "marks_per_question": st.column_config.NumberColumn("Marks/Question", min_value=1, max_value=50, step=1),
                "compulsory": st.column_config.CheckboxColumn("Compulsory"),
                "internal_choice": st.column_config.CheckboxColumn("Internal Choice"),
                "notes": st.column_config.TextColumn("Section Notes"),
            },
        )
        edited_sections = edited_sec_df.fillna("").to_dict(orient="records")
        calc_marks = sum(int(r.get("num_questions") or 0) * int(r.get("marks_per_question") or 0) for r in edited_sections)
        st.caption(f"Calculated Section Marks Sum: **{calc_marks}** (Target Total Marks: **{pat_marks}**)")
        if calc_marks != pat_marks:
            st.warning("Note: Section marks sum differs from Total Marks. Adjust section counts/marks or Total Marks for exact alignment.")

        if st.button("Save Exam Pattern", type="primary", key=f"pat_save_btn_{sid}"):
            if not pat_name.strip() or not edited_sections:
                st.error("Pattern name and at least one section are required.")
            else:
                try:
                    db.save_exam_pattern(
                        subject_id=sid,
                        name=pat_name,
                        exam_type=pat_type,
                        total_marks=int(pat_marks),
                        duration_minutes=int(pat_dur),
                        sections=edited_sections,
                        instructions=pat_instr,
                        source_file_path=draft.get("file_path", ""),
                        raw_text=draft.get("raw_text", ""),
                    )
                    st.session_state.pop(f"pat_draft_{sid}", None)
                    st.success("Exam pattern saved!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not save pattern: {exc}")

    st.divider()
    patterns = db.list_exam_patterns(subject_id=sid)
    st.markdown(f"#### Saved Patterns ({len(patterns)})")
    for p in patterns:
        secs = json.loads(p["sections_json"])
        with st.expander(f"{p['name']} ({p['exam_type']}) — {p['total_marks']} Marks | {p['duration_minutes']} mins"):
            st.write(f"**Instructions:** {p['instructions']}")
            st.dataframe(pd.DataFrame(secs), use_container_width=True, hide_index=True)
            if st.button("Delete Pattern", key=f"del_pat_{p['id']}"):
                db.delete_exam_pattern(p["id"])
                st.rerun()


# ----------------------------------------------------------------------
# Tab 2: Previous Year Question Papers
# ----------------------------------------------------------------------

def _render_pyqs_tab(subject: dict) -> None:
    sid = subject["id"]
    units = db.list_units(sid)
    topics = db.list_topics(subject_id=sid)
    topic_names = [t["name"] for t in topics]

    st.subheader(f"Step 2: Past Exam Papers — {subject['name']}")
    st.caption("Upload old question papers (or paste questions) so SYNAPSE finds which topics come up most often.")

    with st.expander("Add a Past Exam Paper", expanded=(len(db.list_pyq_papers(subject_id=sid)) == 0)):
        c1, c2, c3, c4 = st.columns(4)
        pyq_title = c1.text_input("Paper Title *", placeholder="e.g., CS301 End-Sem 2023", key=f"pyq_title_{sid}")
        pyq_sem = c2.text_input("Semester", placeholder="e.g., Semester 5", key=f"pyq_sem_{sid}")
        pyq_year = c3.number_input("Exam Year", min_value=1990, max_value=2035, value=2024, step=1, key=f"pyq_yr_{sid}")
        pyq_type = c4.selectbox("Exam Type", EXAM_TYPES, key=f"pyq_type_{sid}")

        u_opts = [None] + units
        u_idx = st.selectbox(
            "Optional Unit Scope",
            range(len(u_opts)),
            format_func=lambda i: "Full Subject / All Units" if u_opts[i] is None else u_opts[i]["name"],
            key=f"pyq_unit_{sid}",
        )
        chosen_uid = u_opts[u_idx]["id"] if u_opts[u_idx] is not None else None

        up_pyq = st.file_uploader(
            "Upload PYQ File (PDF, DOC/DOCX, PPT/PPTX, Image)",
            type=sorted(PYQ_UPLOAD_EXTENSIONS),
            key=f"pyq_file_{sid}",
        )
        pasted_pyq = st.text_area("Or Paste / Supplement Question Paper Text", height=120, key=f"pyq_paste_{sid}")

        if st.button("Process, Extract Questions & Analyze", type="primary", key=f"pyq_proc_btn_{sid}"):
            file_path = ""
            fmt = "text"
            extracted_txt = pasted_pyq.strip()

            if up_pyq is not None:
                with st.spinner("Extracting text from uploaded paper..."):
                    res = file_processing.process_and_save_upload(
                        up_pyq.name, up_pyq.getvalue(), PYQ_UPLOAD_EXTENSIONS, category="pyqs"
                    )
                    file_path = res.file_path
                    fmt = res.file_ext
                    if res.extracted_text:
                        extracted_txt = (res.extracted_text + "\n\n" + extracted_txt).strip()
                    elif res.file_ext in {"png", "jpg", "jpeg", "webp", "bmp", "tiff"}:
                        ok_v, v_txt, _ = ai_service.ocr_image_with_ai_vision(
                            up_pyq.getvalue(),
                            f"image/{'jpeg' if res.file_ext == 'jpg' else res.file_ext}",
                            ai_cfg=get_runtime_ai_config(),
                        )
                        if ok_v:
                            extracted_txt = v_txt
                        else:
                            st.warning(res.message)

            if not extracted_txt and not file_path:
                st.error("Please upload a file or paste question paper text.")
            else:
                with st.spinner("Analyzing questions and mapping to syllabus..."):
                    analysis_out = ai_service.analyze_pyq_paper(
                        extracted_txt, subject["name"], topic_names, ai_cfg=get_runtime_ai_config()
                    )
                if analysis_out.get("error"):
                    st.warning(analysis_out["error"])
                data = analysis_out["data"]
                pid = db.create_pyq_paper(
                    subject_id=sid,
                    title=pyq_title.strip() or (up_pyq.name if up_pyq else f"{subject['name']} {pyq_year}"),
                    semester=pyq_sem,
                    exam_year=int(pyq_year),
                    exam_type=pyq_type,
                    file_path=file_path,
                    file_format=fmt,
                    extracted_text=extracted_txt,
                    analysis=data.get("analysis", {}),
                    unit_id=chosen_uid,
                )
                added = db.add_pyq_questions(pid, sid, data.get("questions", []), unit_id=chosen_uid)
                st.success(f"Saved PYQ paper and extracted {added} questions!")
                st.rerun()

    st.divider()

    # Cross-Year AI Analysis
    all_pyq_qs = db.list_pyq_questions(subject_id=sid)
    papers = db.list_pyq_papers(subject_id=sid)

    with st.container(border=True):
        st.markdown("#### Multi-Year PYQ Analytics & Recurring Trends")
        if not all_pyq_qs:
            st.caption("No PYQ questions stored for this subject yet.")
        else:
            if st.button("Run Cross-Year Comparison Analysis", key=f"cmp_pyq_{sid}"):
                st.session_state[f"pyq_cmp_{sid}"] = ai_service.compare_multiple_pyqs(
                    subject["name"], all_pyq_qs, ai_cfg=get_runtime_ai_config()
                )
            cmp_res = st.session_state.get(f"pyq_cmp_{sid}") or ai_service.compare_multiple_pyqs(
                subject["name"], all_pyq_qs, ai_cfg=None
            )
            st.write(cmp_res["summary"])

            c_left, c_right = st.columns(2)
            with c_left:
                if cmp_res["recurring_topics"]:
                    st.markdown("**Frequently Repeated Syllabus Areas**")
                    st.dataframe(pd.DataFrame(cmp_res["recurring_topics"]), use_container_width=True, hide_index=True)
            with c_right:
                if cmp_res["marks_by_topic"]:
                    st.markdown("**Marks Distribution by Topic**")
                    if st.toggle("Show Graph", value=False, key=f"pyq_show_graph_{sid}"):
                        m_df = pd.DataFrame(
                            [{"Topic": k, "Total Marks": v} for k, v in cmp_res["marks_by_topic"].items()]
                        ).set_index("Topic")
                        st.bar_chart(m_df, color=get_theme_chart_colors()[1])

            if cmp_res["recurring_questions"]:
                st.markdown("**Recurring / High-Frequency Questions**")
                st.dataframe(pd.DataFrame(cmp_res["recurring_questions"]), use_container_width=True, hide_index=True)

    # Uploaded Papers & Editable Extracted Questions
    st.markdown(f"#### Uploaded Papers ({len(papers)})")
    for p in papers:
        ana = json.loads(p.get("analysis_json") or "{}")
        with st.expander(f"{p['title']} — {p['exam_year']} | {p['semester']} | {p['exam_type']}"):
            if ana.get("summary"):
                st.info(ana["summary"])
            if p.get("file_path") and Path(p["file_path"]).exists():
                fpath = Path(p["file_path"])
                st.download_button(
                    f"Download Original File ({fpath.name})",
                    data=fpath.read_bytes(),
                    file_name=fpath.name,
                    key=f"dl_pyq_{p['id']}",
                )
            p_qs = db.list_pyq_questions(pyq_id=p["id"])
            st.caption(f"Extracted Questions: {len(p_qs)} (Edit below if any extraction needs correction)")
            for pq in p_qs:
                with st.form(f"edit_pq_{pq['id']}"):
                    e1, e2, e3, e4 = st.columns([1.2, 1, 1, 1.2])
                    esec = e1.text_input("Section", value=pq["section_name"])
                    emarks = e2.number_input("Marks", min_value=0.5, max_value=100.0, value=float(pq["marks"]), step=0.5)
                    ediff = e3.selectbox(
                        "Difficulty",
                        ["Easy", "Medium", "Hard"],
                        index=["Easy", "Medium", "Hard"].index(pq["difficulty"]) if pq["difficulty"] in ["Easy", "Medium", "Hard"] else 1,
                    )
                    etopic = e4.text_input("Topic Label", value=pq.get("topic_label") or "")
                    etext = st.text_area("Question Text", value=pq["question_text"], height=70)
                    eqtype = st.selectbox(
                        "Type",
                        ["MCQ", "Short Answer", "Long Answer", "Numerical", "Descriptive"],
                        index=["MCQ", "Short Answer", "Long Answer", "Numerical", "Descriptive"].index(pq["question_type"])
                        if pq["question_type"] in ["MCQ", "Short Answer", "Long Answer", "Numerical", "Descriptive"]
                        else 4,
                    )
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("Save Correction"):
                        db.update_pyq_question(pq["id"], etext, emarks, eqtype, ediff, etopic, esec)
                        st.success("Question updated.")
                        st.rerun()
                    if b2.form_submit_button("Delete Question"):
                        db.delete_pyq_question(pq["id"])
                        st.rerun()

            if st.button("Delete Paper", key=f"del_pyq_paper_{p['id']}"):
                db.delete_pyq_paper(p["id"])
                st.rerun()


# ----------------------------------------------------------------------
# Tab 3: AI Sample Question Paper Generator
# ----------------------------------------------------------------------

def _render_sample_generator_tab(subject: dict) -> None:
    sid = subject["id"]
    patterns = db.list_exam_patterns(subject_id=sid)
    units = db.list_units(sid)
    topics = db.list_topics(subject_id=sid)
    pyq_qs = db.list_pyq_questions(subject_id=sid)

    st.subheader(f"Step 3: Practice Paper Maker — {subject['name']}")
    st.caption("Build a custom practice paper from your syllabus and exam format. Note: Practice papers help you revise — they do not predict real exam questions.")

    if not patterns:
        st.warning("First, save an Exam Format in **Tab 1 (Exam Format)** so SYNAPSE knows your marks and sections.")
        return

    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        pat_idx = c1.selectbox(
            "Saved Exam Pattern",
            range(len(patterns)),
            format_func=lambda i: f"{patterns[i]['name']} ({patterns[i]['total_marks']}m)",
            key=f"sp_pat_{sid}",
        )
        chosen_pat = patterns[pat_idx]
        pat_dict = {
            "total_marks": chosen_pat["total_marks"],
            "duration_minutes": chosen_pat["duration_minutes"],
            "instructions": chosen_pat["instructions"],
            "sections": json.loads(chosen_pat["sections_json"]),
        }

        difficulty = c2.selectbox("Difficulty Level", DIFFICULTY_LEVELS, index=3, key=f"sp_diff_{sid}")
        semester = c3.text_input("Semester", value="Semester 5", key=f"sp_sem_{sid}")

        c4, c5, c6 = st.columns(3)
        override_marks = c4.number_input("Total Marks", min_value=5, max_value=300, value=int(chosen_pat["total_marks"]), key=f"sp_marks_{sid}")
        override_dur = c5.number_input("Duration (mins)", min_value=15, max_value=360, value=int(chosen_pat["duration_minutes"]), key=f"sp_dur_{sid}")
        num_papers = c6.number_input("Number of Sample Papers", min_value=1, max_value=3, value=1, key=f"sp_num_{sid}")

        # Units & Topics selection
        u_names = [u["name"] for u in units]
        sel_u_names = st.multiselect("Select Units (leave empty for entire syllabus)", u_names, default=u_names, key=f"sp_units_{sid}")
        sel_u_ids = {u["id"] for u in units if u["name"] in sel_u_names}
        eligible_topics = [t["name"] for t in topics if not sel_u_ids or t["unit_id"] in sel_u_ids]
        sel_topics = st.multiselect("Select Topics", eligible_topics, default=eligible_topics, key=f"sp_topics_{sid}")

        repeat_mode = st.selectbox(
            "Previous-Year Repeated Questions Policy",
            ["Include Repeated", "Balanced Mix", "Exclude Frequently Repeated"],
            key=f"sp_rep_{sid}",
        )
        custom_instr = st.text_area(
            "Custom Student Prompt / Constraints (optional)",
            placeholder="e.g., Focus on numericals from Unit 2 and avoid trivial definitions.",
            height=70,
            key=f"sp_instr_{sid}",
        )
        base_title = st.text_input("Paper Title Prefix", value=f"{subject['name']} Sample Paper", key=f"sp_title_{sid}")

        if st.button("Generate Sample Paper(s)", type="primary", key=f"sp_gen_btn_{sid}"):
            pat_dict["total_marks"] = int(override_marks)
            pat_dict["duration_minutes"] = int(override_dur)
            cfg = {
                "difficulty": difficulty,
                "repeat_mode": repeat_mode,
                "instructions": custom_instr,
                "units": sel_u_names,
            }
            created_ids = []
            with st.spinner(f"Generating {num_papers} sample paper(s)..."):
                for n_i in range(int(num_papers)):
                    out = ai_service.generate_sample_paper(
                        subject["name"],
                        pat_dict,
                        sel_topics,
                        pyq_qs,
                        cfg,
                        ai_cfg=get_runtime_ai_config(),
                    )
                    if out.get("error"):
                        st.warning(out["error"])
                    title_full = f"{base_title} #{n_i + 1}" if num_papers > 1 else base_title
                    sp_id = db.save_sample_paper(
                        subject_id=sid,
                        pattern_id=chosen_pat["id"],
                        title=title_full,
                        semester=semester,
                        difficulty=difficulty,
                        total_marks=int(override_marks),
                        duration_minutes=int(override_dur),
                        paper_data=out["paper"],
                        answer_key=out["answer_key"],
                        config_data=cfg,
                        is_ai_generated=(out["mode"] == "live"),
                    )
                    created_ids.append(sp_id)
            st.session_state["active_sample_paper_id"] = created_ids[0]
            st.success(f"Generated and saved {len(created_ids)} sample paper(s)!")
            st.rerun()

    st.divider()
    saved_papers = db.list_sample_papers(subject_id=sid)
    if not saved_papers:
        st.caption("No sample papers saved for this subject yet.")
        return

    st.markdown(f"#### Saved Sample Question Papers ({len(saved_papers)})")
    active_sp = st.session_state.get("active_sample_paper_id")
    def_sp_idx = next((i for i, p in enumerate(saved_papers) if p["id"] == active_sp), 0)
    sp_idx = st.selectbox(
        "Preview / Edit / Export Paper",
        range(len(saved_papers)),
        index=def_sp_idx,
        format_func=lambda i: f"{saved_papers[i]['title']} ({saved_papers[i]['difficulty']}, {saved_papers[i]['total_marks']}m)",
        key=f"sp_view_sel_{sid}",
    )
    sp_row = saved_papers[sp_idx]
    sp_data = json.loads(sp_row["paper_json"])
    sp_ak = json.loads(sp_row["answer_key_json"])

    p_tab, e_tab = st.tabs(["Preview & Print / PDF Export", "Edit Questions"])
    with p_tab:
        with st.container(border=True):
            st.markdown(f"### {sp_row['title']}")
            st.caption(
                f"Subject: **{sp_row['subject_name']}**  |  Semester: **{sp_row.get('semester') or 'N/A'}**  |  "
                f"Marks: **{sp_row['total_marks']}**  |  Duration: **{sp_row['duration_minutes']} mins**"
            )
            st.info(sp_data.get("disclaimer", ai_service.DISCLAIMER_TEXT))
            if sp_data.get("instructions"):
                st.write(f"**Instructions:** {sp_data['instructions']}")

            for sec in sp_data.get("sections", []):
                st.markdown(f"#### {sec.get('name', 'Section')}")
                if sec.get("notes"):
                    st.caption(sec["notes"])
                for q in sec.get("questions", []):
                    st.markdown(
                        f"**{q['id']}.** {q['question']} *[{q['marks']} Marks]* "
                        f"— `{q.get('origin', 'New Question')}` | Topic: `{q.get('topic', 'General')}`"
                    )
                    if q.get("options"):
                        for oi, opt in enumerate(q["options"]):
                            st.write(f"    ({['A', 'B', 'C', 'D'][oi] if oi < 4 else oi + 1}) {opt}")

        dl1, dl2, dl3 = st.columns(3)
        pdf_q = pdf_generator.generate_sample_paper_pdf(sp_row, sp_data, sp_ak, include_answers=False)
        pdf_qa = pdf_generator.generate_sample_paper_pdf(sp_row, sp_data, sp_ak, include_answers=True)
        dl1.download_button(
            "Export Question Paper (PDF)",
            data=pdf_q,
            file_name=f"{sp_row['title'].replace(' ', '_')}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
        dl2.download_button(
            "Export Paper + Answer Key (PDF)",
            data=pdf_qa,
            file_name=f"{sp_row['title'].replace(' ', '_')}_key.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
        if dl3.button("Delete Paper", key=f"del_sp_{sp_row['id']}", use_container_width=True):
            db.delete_sample_paper(sp_row["id"])
            st.rerun()

    with e_tab:
        with st.form(f"edit_sp_form_{sp_row['id']}"):
            new_sp_title = st.text_input("Paper Title", value=sp_row["title"])
            for s_i, sec in enumerate(sp_data.get("sections", [])):
                st.markdown(f"**{sec.get('name', '')}**")
                for q_i, q in enumerate(sec.get("questions", [])):
                    q["question"] = st.text_area(
                        f"{q['id']} ({q['marks']}m)",
                        value=q["question"],
                        height=70,
                        key=f"ed_sp_q_{sp_row['id']}_{s_i}_{q_i}",
                    )
            if st.form_submit_button("Save Edited Paper", type="primary"):
                db.update_sample_paper(sp_row["id"], new_sp_title, sp_data, sp_ak)
                st.success("Sample paper updated!")
                st.rerun()
