"""Flashcards module: instant generation, real-card study deck, and visual memory wall."""

from __future__ import annotations

import streamlit as st

import database as db
from modules.bluvy import render_bluvy
from modules.theme_ui import render_flashcard_face, render_subject_accent_strip
from modules.ui_helpers import (
    get_runtime_ai_config,
    render_quick_add_subject_popover,
    resolve_subject_index,
)
from services import ai_service


def render_flashcards_tab(
    default_subject_id: int | None = None,
    default_unit_id: int | None = None,
    default_topic_id: int | None = None,
    resources: list[dict] | None = None,
) -> None:
    """Render Flashcard Creator, Interactive Flashcard Deck, and Visual Card Wall on one screen."""
    subjects = db.list_subjects()
    if not subjects:
        st.info("No subjects yet. Create your first subject here:")
        render_quick_add_subject_popover("fc_empty", label="+ Add Subject")
        return

    all_resources = resources if resources is not None else db.list_resources()
    sub_names = [s["name"] for s in subjects]
    def_idx = next((i for i, s in enumerate(subjects) if s["id"] == default_subject_id), 0)
    def_idx = resolve_subject_index(subjects, "fc_subject_sel", def_idx)

    fc_c1, fc_c2 = st.columns([3.2, 1.1])
    with fc_c1:
        sel_sub_idx = st.selectbox(
            "Subject",
            range(len(subjects)),
            index=def_idx,
            format_func=lambda i: sub_names[i],
            key="fc_subject_sel",
        )
    with fc_c2:
        st.write("")
        st.write("")
        render_quick_add_subject_popover("fc_inline", label="+ Add Subject", select_state_key="fc_subject_sel")

    subject = subjects[sel_sub_idx]
    sid = subject["id"]
    topics = db.list_topics(subject_id=sid)
    cards = db.list_flashcards(subject_id=sid)

    # Simple progress metrics
    total_cards = len(cards)
    mastered = sum(1 for c in cards if c["mastery_level"] == "mastered")
    reviewed = sum(1 for c in cards if c["times_reviewed"] > 0)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Cards", str(total_cards))
    m2.metric("Mastered", str(mastered))
    m3.metric("Practiced", str(reviewed))
    m4.metric("Memory Score", f"{round((mastered / total_cards) * 100, 1) if total_cards else 0.0}%")

    # ------------------------------------------------------------------
    # 1. Easy One-Click Create / Generate Bar (always visible right here!)
    # ------------------------------------------------------------------
    with st.expander("Create or Generate Flashcards", expanded=(total_cards == 0)):
        gen_mode = st.radio(
            "How do you want to make cards?",
            ["From My Uploaded Material", "Paste Notes / Text Right Here", "Write 1 Custom Card"],
            horizontal=True,
            key=f"fc_create_mode_{sid}",
        )

        if gen_mode == "From My Uploaded Material":
            sub_resources = [r for r in all_resources if r["subject_id"] == sid and (r.get("extracted_text") or "").strip()]
            if not sub_resources:
                st.info("No study files saved for this subject yet. Switch to **Paste Notes / Text Right Here** or add files in **Add Study Material**.")
            else:
                g1, g2 = st.columns([3, 1.3])
                res_idx = g1.selectbox(
                    "Pick Study Material",
                    range(len(sub_resources)),
                    format_func=lambda i: f"{sub_resources[i]['title']} ({sub_resources[i]['source_type'].upper()})",
                    key="fc_gen_res_sel",
                )
                count = g2.number_input("How many cards?", min_value=3, max_value=15, value=6, key="fc_gen_cnt")
                res = sub_resources[res_idx]
                if st.button("Generate & Start Flashcards", type="primary", key="fc_gen_btn", use_container_width=True):
                    with st.spinner("Creating flashcards..."):
                        out = ai_service.generate_flashcards(
                            res["extracted_text"],
                            subject["name"],
                            res.get("topic_name") or "",
                            count=int(count),
                            ai_cfg=get_runtime_ai_config(),
                        )
                    if out.get("error"):
                        st.warning(out["error"])
                    saved_n = db.bulk_create_flashcards(
                        sid,
                        out["cards"],
                        unit_id=res.get("unit_id"),
                        topic_id=res.get("topic_id"),
                        resource_id=res["id"],
                    )
                    st.session_state[f"fc_idx_{sid}_All Topics"] = 0
                    st.session_state[f"fc_flip_{sid}_All Topics"] = False
                    st.success(f"Created {saved_n} flashcards! Scroll down to study them right now.")
                    st.rerun()

        elif gen_mode == "Paste Notes / Text Right Here":
            p_c1, p_c2 = st.columns([3, 1])
            paste_topic = p_c1.text_input("Topic Name (optional)", placeholder="e.g., Laplace Transform", key=f"fc_paste_topic_{sid}")
            paste_cnt = p_c2.number_input("How many cards?", min_value=3, max_value=15, value=6, key=f"fc_paste_cnt_{sid}")
            paste_txt = st.text_area("Paste your notes or key points here", height=120, key=f"fc_paste_txt_{sid}")
            if st.button("Make Flashcards Now", type="primary", key=f"fc_paste_btn_{sid}", use_container_width=True):
                if not paste_txt.strip():
                    st.warning("Please paste some notes first.")
                else:
                    with st.spinner("Turning your notes into flashcards..."):
                        out = ai_service.generate_flashcards(
                            paste_txt.strip(),
                            subject["name"],
                            paste_topic.strip(),
                            count=int(paste_cnt),
                            ai_cfg=get_runtime_ai_config(),
                        )
                    saved_n = db.bulk_create_flashcards(sid, out["cards"])
                    st.session_state[f"fc_idx_{sid}_All Topics"] = 0
                    st.session_state[f"fc_flip_{sid}_All Topics"] = False
                    st.success(f"Created {saved_n} flashcards! Ready to study below.")
                    st.rerun()

        else:
            with st.form(f"add_custom_card_{sid}", clear_on_submit=True):
                t_opts = [None] + topics
                t_sel = st.selectbox(
                    "Topic (optional)",
                    range(len(t_opts)),
                    format_func=lambda i: "General" if t_opts[i] is None else t_opts[i]["name"],
                    key=f"fc_custom_t_{sid}",
                )
                c_q, c_a = st.columns(2)
                q_in = c_q.text_area("Front (Question / Prompt) *", height=90)
                a_in = c_a.text_area("Back (Answer / Formula) *", height=90)
                h_in = st.text_input("Memory Hint (optional)")
                if st.form_submit_button("Save Card", type="primary"):
                    if not q_in.strip() or not a_in.strip():
                        st.error("Please fill in both the Front and Back of the card.")
                    else:
                        chosen_t = t_opts[t_sel]
                        db.create_flashcard(
                            sid,
                            q_in,
                            a_in,
                            hint=h_in,
                            unit_id=chosen_t["unit_id"] if chosen_t else default_unit_id,
                            topic_id=chosen_t["id"] if chosen_t else default_topic_id,
                        )
                        st.success("Card added!")
                        st.rerun()

    st.divider()

    # ------------------------------------------------------------------
    # 2. Interactive Study Flashcard (Card Face UI — Front & Back)
    # ------------------------------------------------------------------
    st.subheader("Study Your Flashcards")
    if not cards:
        st.info("No flashcards yet for this subject. Use **Create or Generate Flashcards** above to get started in seconds!")
        return

    topic_filter_opts = ["All Topics"] + sorted({c.get("topic_name") or "General" for c in cards})
    f1, f2 = st.columns([2.5, 1.5])
    chosen_topic_lbl = f1.selectbox("Filter by Topic", topic_filter_opts, key="fc_rev_topic_filter")
    deck = [
        c for c in cards
        if chosen_topic_lbl == "All Topics" or (c.get("topic_name") or "General") == chosen_topic_lbl
    ]
    if not deck:
        st.info("No cards in this topic yet.")
        return

    idx_key = f"fc_idx_{sid}_{chosen_topic_lbl}"
    flip_key = f"fc_flip_{sid}_{chosen_topic_lbl}"
    cur_idx = st.session_state.get(idx_key, 0) % len(deck)
    card = deck[cur_idx]

    with f2:
        st.write("")
        st.progress((cur_idx + 1) / len(deck))
        st.caption(f"Card **{cur_idx + 1}** of **{len(deck)}**")

    # Physical-style Flashcard Container
    show_ans = st.session_state.get(flip_key, False)
    render_bluvy(
        "happy" if show_ans else "thinking",
        "Nice! Check your answer and mark how well you knew it." if show_ans else "Try recalling the answer in your head before flipping!",
        size=54,
        uid=f"fc_b_{card['id']}",
    )
    with st.container(border=True):
        render_flashcard_face(
            is_front=not show_ans,
            question=card["question"],
            answer=card["answer"],
            topic_name=card.get("topic_name") or "General",
            mastery=card["mastery_level"],
            card_num=cur_idx + 1,
            total_cards=len(deck),
            hint=card.get("hint") or "",
        )

        if not show_ans:
            if card.get("hint"):
                with st.expander("Need a Hint?"):
                    st.write(card["hint"])
            if st.button("Flip Card (Show Answer)", type="primary", use_container_width=True, key=f"flip_btn_{card['id']}"):
                st.session_state[flip_key] = True
                st.rerun()
        else:
            b1, b2, b3, b4 = st.columns(4)
            if b1.button("Show Question Only", use_container_width=True):
                st.session_state[flip_key] = False
                st.rerun()
            if b2.button("Got It! (Next)", type="primary", use_container_width=True):
                db.record_flashcard_review(card["id"], known=True)
                st.toast("Nice recall!")
                st.session_state[idx_key] = (cur_idx + 1) % len(deck)
                st.session_state[flip_key] = False
                st.rerun()
            if b3.button("Practice Again", use_container_width=True):
                db.record_flashcard_review(card["id"], known=False)
                st.session_state[idx_key] = (cur_idx + 1) % len(deck)
                st.session_state[flip_key] = False
                st.rerun()
            if b4.button("Next Card", use_container_width=True):
                st.session_state[idx_key] = (cur_idx + 1) % len(deck)
                st.session_state[flip_key] = False
                st.rerun()

    nav_prev, nav_jump, nav_next = st.columns([1, 2, 1])
    if nav_prev.button("Previous Card", use_container_width=True):
        st.session_state[idx_key] = (cur_idx - 1) % len(deck)
        st.session_state[flip_key] = False
        st.rerun()
    jump_choice = nav_jump.selectbox(
        "Jump to Card",
        range(len(deck)),
        index=cur_idx,
        format_func=lambda i: f"Card {i + 1}: {deck[i]['question'][:42]}",
        key=f"fc_jump_{sid}_{chosen_topic_lbl}",
        label_visibility="collapsed",
    )
    if jump_choice != cur_idx:
        st.session_state[idx_key] = jump_choice
        st.session_state[flip_key] = False
        st.rerun()
    if nav_next.button("Skip to Next", use_container_width=True):
        st.session_state[idx_key] = (cur_idx + 1) % len(deck)
        st.session_state[flip_key] = False
        st.rerun()

    st.divider()

    # ------------------------------------------------------------------
    # 3. Quick-Glance Memory Card Wall (3 cards per row)
    # ------------------------------------------------------------------
    st.subheader(f"All Cards at a Glance ({len(deck)})")
    st.caption("Scan your cards side by side for quick revision, or click Study This Card to practice it.")
    for row_start in range(0, len(deck), 3):
        cols = st.columns(3)
        for offset in range(3):
            if row_start + offset >= len(deck):
                break
            c_item = deck[row_start + offset]
            card_num = row_start + offset + 1
            with cols[offset]:
                with st.container(border=True):
                    render_subject_accent_strip(card_num - 1)
                    st.caption(f"Card #{card_num} · `{c_item['mastery_level']}`")
                    st.markdown(f"**Q:** {c_item['question']}")
                    st.divider()
                    st.info(f"**A:** {c_item['answer']}")
                    wb1, wb2 = st.columns([2, 1])
                    if wb1.button("Study Card", key=f"wall_study_{c_item['id']}", use_container_width=True):
                        st.session_state[idx_key] = row_start + offset
                        st.session_state[flip_key] = False
                        st.rerun()
                    if wb2.button("Delete", key=f"wall_del_{c_item['id']}", use_container_width=True):
                        db.delete_flashcard(c_item["id"])
                        st.rerun()

    with st.expander("Edit or Delete Cards"):
        for c in deck:
            with st.form(f"edit_fc_{c['id']}"):
                eq = st.text_area("Front (Question)", value=c["question"], height=65)
                ea = st.text_area("Back (Answer)", value=c["answer"], height=65)
                eh = st.text_input("Hint", value=c.get("hint") or "")
                ec1, ec2 = st.columns(2)
                if ec1.form_submit_button("Save Changes"):
                    db.update_flashcard(c["id"], eq, ea, eh)
                    st.success("Updated.")
                    st.rerun()
                if ec2.form_submit_button("Delete Card"):
                    db.delete_flashcard(c["id"])
                    st.rerun()
