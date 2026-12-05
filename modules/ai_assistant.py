"""AI Study Assistant: multi-source content input, Notes Generator, Flashcards, Quizzes, and Study Chat."""

from __future__ import annotations

import streamlit as st

import database as db
from config import STUDY_UPLOAD_EXTENSIONS
from modules.bluvy import render_bluvy
from modules.flashcards import render_flashcards_tab
from modules.quizzes import render_quizzes_tab
from modules.theme_ui import render_page_header
from modules.ui_helpers import (
    get_runtime_ai_config,
    render_ai_mode_banner,
    render_quick_add_subject_popover,
    render_subject_unit_topic_selectors,
)
from services import ai_service, file_processing, pdf_generator, youtube_service


def render_ai_assistant() -> None:
    render_page_header(
        "AI Study Assistant",
        "Add your notes, slides, PDFs, or YouTube videos to create notes, flashcards, quizzes, and ask questions.",
        icon_name="sparkles",
        pastel_key="pink",
    )
    render_ai_mode_banner()

    subjects = db.list_subjects()
    if not subjects:
        st.warning("No subjects yet. Add your own subject right here:")
        render_quick_add_subject_popover("ai_empty", label="+ Add Subject")
        return

    resources = db.list_resources()

    subtab_options = [
        "Add Study Material",
        "Notes Maker",
        "Flashcards",
        "Quizzes & Practice",
        "Ask AI Tutor",
    ]
    pending_subtab = st.session_state.pop("pending_ai_subtab", None)
    if pending_subtab in subtab_options:
        st.session_state["ai_active_subtab"] = pending_subtab

    active_sub = st.radio(
        "AI Assistant Mode",
        subtab_options,
        horizontal=True,
        key="ai_active_subtab",
        label_visibility="collapsed",
    )
    st.divider()

    # ------------------------------------------------------------------
    # Tab 1: Content Input (YouTube, PDF, PPT/PPTX, DOC/DOCX, Pasted Text)
    # ------------------------------------------------------------------
    if active_sub == "Add Study Material":
        st.subheader("Add Study Material")
        subject, unit_id, topic_id, unit_name, topic_name = render_subject_unit_topic_selectors("ai_input")
        if subject is None:
            return
        sid = subject["id"]

        src_mode = st.radio(
            "Input Method",
            ["Upload Document (PDF, PPT/PPTX, DOC/DOCX)", "YouTube Video URL", "Paste Text"],
            horizontal=True,
            key="ai_input_method",
        )

        if src_mode == "Upload Document (PDF, PPT/PPTX, DOC/DOCX)":
            up_file = st.file_uploader(
                "Upload Study File",
                type=sorted(STUDY_UPLOAD_EXTENSIONS),
                key="ai_doc_uploader",
            )
            custom_title = st.text_input("Resource Title (optional)", key="ai_doc_title")
            if up_file is not None and st.button("Process & Save Document", type="primary"):
                with st.spinner("Validating and extracting text..."):
                    try:
                        res = file_processing.process_and_save_upload(
                            up_file.name,
                            up_file.getvalue(),
                            STUDY_UPLOAD_EXTENSIONS,
                            category="resources",
                        )
                        rid = db.create_resource(
                            subject_id=sid,
                            unit_id=unit_id,
                            topic_id=topic_id,
                            title=custom_title.strip() or up_file.name,
                            source_type=res.file_ext,
                            file_path=res.file_path,
                            file_size_bytes=res.file_size_bytes,
                            extracted_text=res.extracted_text,
                            extraction_status=res.status,
                            metadata={"pages": res.page_count, "message": res.message},
                        )
                        st.session_state["last_resource_id"] = rid
                        if res.status == "ok":
                            st.success(f"Saved! {res.message}")
                        else:
                            st.warning(res.message)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Upload failed: {exc}")

        elif src_mode == "YouTube Video URL":
            yt_url = st.text_input("YouTube Video URL", placeholder="https://www.youtube.com/watch?v=...", key="yt_url_in")
            yt_title = st.text_input("Lecture Title", placeholder="e.g., AVL Trees Lecture", key="yt_title_in")
            manual_transcript = st.text_area(
                "Optional Manual Transcript / Notes (used if video has no captions)",
                height=100,
                key="yt_manual_tx",
            )
            if st.button("Fetch Transcript & Save", type="primary"):
                with st.spinner("Fetching video captions (any language) and preparing English text..."):
                    ok, vid, tx, msg = youtube_service.fetch_youtube_transcript(
                        yt_url, ai_cfg=get_runtime_ai_config()
                    )
                final_text = tx if ok else manual_transcript.strip()
                if not final_text:
                    st.error(msg)
                else:
                    rid = db.create_resource(
                        subject_id=sid,
                        unit_id=unit_id,
                        topic_id=topic_id,
                        title=yt_title.strip() or f"YouTube Video ({vid or 'Lecture'})",
                        source_type="youtube",
                        source_url=yt_url.strip(),
                        extracted_text=final_text,
                        extraction_status="ok" if ok else "manual",
                        metadata={"video_id": vid, "message": msg},
                    )
                    st.session_state["last_resource_id"] = rid
                    st.success(msg if ok else "Saved YouTube resource with your manual transcript.")
                    st.rerun()

        else:
            p_title = st.text_input("Material Title *", placeholder="e.g., Banker's Algorithm Lecture Notes", key="paste_title")
            p_text = st.text_area("Paste Educational Content *", height=200, key="paste_body")
            if st.button("Save Pasted Material", type="primary"):
                if not p_title.strip() or not p_text.strip():
                    st.error("Both title and content are required.")
                else:
                    rid = db.create_resource(
                        subject_id=sid,
                        unit_id=unit_id,
                        topic_id=topic_id,
                        title=p_title,
                        source_type="text",
                        extracted_text=p_text.strip(),
                    )
                    st.session_state["last_resource_id"] = rid
                    st.success("Study material saved.")
                    st.rerun()

        st.divider()
        st.subheader("Uploaded Study Library")
        sub_resources = [r for r in db.list_resources() if r["subject_id"] == sid]
        if not sub_resources:
            st.caption("No resources saved for this subject yet.")
        else:
            for r in sub_resources:
                with st.expander(
                    f"{r['title']}  [{r['source_type'].upper()}]  —  "
                    f"{r.get('unit_name') or 'All Units'} / {r.get('topic_name') or 'General'}"
                ):
                    st.caption(f"Status: `{r['extraction_status']}`  |  Characters: {len(r.get('extracted_text') or '')}")
                    st.text_area(
                        "Extracted Content Preview",
                        value=(r.get("extracted_text") or "")[:3000],
                        height=150,
                        disabled=True,
                        key=f"res_prev_{r['id']}",
                    )
                    if st.button("Delete Resource", key=f"del_res_{r['id']}"):
                        db.delete_resource(r["id"])
                        st.rerun()

    # ------------------------------------------------------------------
    # Tab 2: AI Notes Generator
    # ------------------------------------------------------------------
    elif active_sub == "Notes Maker":
        st.subheader("AI Structured Notes Generator")
        all_res = db.list_resources()
        if not all_res:
            st.info("Add study material in **Content Input & Library** first.")
        else:
            last_rid = st.session_state.get("last_resource_id")
            def_r_idx = next((i for i, r in enumerate(all_res) if r["id"] == last_rid), 0)
            r_idx = st.selectbox(
                "Select Source Material",
                range(len(all_res)),
                index=def_r_idx,
                format_func=lambda i: f"{all_res[i]['subject_name']} — {all_res[i]['title']}",
                key="notes_res_sel",
            )
            chosen_res = all_res[r_idx]
            note_title_in = st.text_input("Note Title", value=f"{chosen_res['title']} — Notes", key="notes_title_in")

            if st.button("Generate Structured Notes", type="primary", key="gen_notes_btn"):
                with st.spinner("Transforming material into structured notes..."):
                    out = ai_service.generate_structured_notes(
                        chosen_res["extracted_text"],
                        chosen_res["subject_name"],
                        chosen_res.get("topic_name") or "",
                        ai_cfg=get_runtime_ai_config(),
                    )
                if out.get("error"):
                    st.warning(out["error"])
                nid = db.create_note(
                    subject_id=chosen_res["subject_id"],
                    unit_id=chosen_res.get("unit_id"),
                    topic_id=chosen_res.get("topic_id"),
                    resource_id=chosen_res["id"],
                    title=note_title_in or f"{chosen_res['title']} Notes",
                    content_md=out["notes_md"],
                    is_ai_generated=(out["mode"] == "live"),
                )
                st.session_state["active_note_id"] = nid
                st.success("Notes generated and saved!")
                st.rerun()

        st.divider()
        st.subheader("Saved Notes (View, Edit, Export PDF)")
        saved_notes = db.list_notes()
        if not saved_notes:
            st.caption("No saved notes yet.")
        else:
            active_nid = st.session_state.get("active_note_id")
            def_n_idx = next((i for i, n in enumerate(saved_notes) if n["id"] == active_nid), 0)
            n_idx = st.selectbox(
                "Choose a Saved Note",
                range(len(saved_notes)),
                index=def_n_idx,
                format_func=lambda i: f"{saved_notes[i]['subject_name']} — {saved_notes[i]['title']}",
                key="saved_notes_sel",
            )
            note = saved_notes[n_idx]

            view_tab, edit_tab = st.tabs(["Read Note", "Edit Note"])
            with view_tab:
                with st.container(border=True):
                    st.caption(
                        f"Subject: **{note['subject_name']}**  |  Topic: **{note.get('topic_name') or 'General'}**"
                    )
                    st.markdown(note["content_md"])
                pdf_bytes = pdf_generator.generate_notes_pdf(note["title"], note["subject_name"], note["content_md"])
                nb1, nb2 = st.columns(2)
                nb1.download_button(
                    "Export Note as PDF",
                    data=pdf_bytes,
                    file_name=f"{note['title'].replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
                if nb2.button("Delete Note", key=f"read_del_note_{note['id']}", use_container_width=True):
                    db.delete_note(note["id"])
                    st.success("Note deleted.")
                    st.rerun()
            with edit_tab:
                with st.form(f"edit_note_form_{note['id']}"):
                    ed_title = st.text_input("Title", value=note["title"])
                    ed_body = st.text_area("Markdown Content", value=note["content_md"], height=300)
                    c1, c2 = st.columns(2)
                    if c1.form_submit_button("Save Changes", type="primary"):
                        db.update_note(note["id"], ed_title, ed_body)
                        st.success("Note updated.")
                        st.rerun()
                    if c2.form_submit_button("Delete Note"):
                        db.delete_note(note["id"])
                        st.rerun()

    # ------------------------------------------------------------------
    # Tab 3: Flashcards
    # ------------------------------------------------------------------
    elif active_sub == "Flashcards":
        render_flashcards_tab(resources=resources)

    # ------------------------------------------------------------------
    # Tab 4: MCQ Quizzes
    # ------------------------------------------------------------------
    elif active_sub == "Quizzes & Practice":
        render_quizzes_tab(resources=resources)

    # ------------------------------------------------------------------
    # Tab 5: Contextual AI Study Chat
    # ------------------------------------------------------------------
    elif active_sub == "Ask AI Tutor":
        st.subheader("Contextual AI Study Chat")
        st.caption("Ask questions, request simpler explanations, examples, or summaries grounded in your uploaded material.")
        all_res = db.list_resources()
        if not all_res:
            render_bluvy("idle", "Add study material first so I can answer questions using your exact notes!", size=58, uid="ai_empty_chat")
            return
        render_bluvy("thinking", "Ready to explain concepts, give examples, or summarize your material.", size=56, uid="ai_chat_ready")

        c_res_idx = st.selectbox(
            "Ground Chat in Resource",
            range(len(all_res)),
            format_func=lambda i: f"{all_res[i]['subject_name']} — {all_res[i]['title']}",
            key="chat_res_sel",
        )
        chat_res = all_res[c_res_idx]
        chat_key = f"study_chat_history_{chat_res['id']}"
        history: list[dict[str, str]] = st.session_state.setdefault(chat_key, [])

        q_col1, q_col2, q_col3, q_col4 = st.columns(4)
        quick_prompt = None
        if q_col1.button("Explain Simply", use_container_width=True):
            quick_prompt = "Explain the main concept of this material in simple terms with an everyday analogy."
        if q_col2.button("Give Examples", use_container_width=True):
            quick_prompt = "Provide two worked examples based on this material."
        if q_col3.button("Summarize Sections", use_container_width=True):
            quick_prompt = "Summarize the key sections and include page/slide/timestamp references."
        if q_col4.button("Clear Chat", use_container_width=True):
            st.session_state[chat_key] = []
            st.rerun()

        for msg in history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        user_msg = st.chat_input("Ask a question about this material...")
        prompt_to_send = quick_prompt or user_msg
        if prompt_to_send:
            history.append({"role": "user", "content": prompt_to_send})
            with st.chat_message("user"):
                st.markdown(prompt_to_send)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    resp = ai_service.answer_study_chat(
                        prompt_to_send,
                        chat_res.get("extracted_text") or "",
                        history[:-1],
                        chat_res["subject_name"],
                        ai_cfg=get_runtime_ai_config(),
                    )
                st.markdown(resp["answer"])
            history.append({"role": "assistant", "content": resp["answer"]})
