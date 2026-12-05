"""Study Techniques library (14 techniques across 4 categories), subject picks, and friendly tips."""

from __future__ import annotations

from typing import Any

import streamlit as st

import database as db
from modules import analytics
from modules.theme_ui import render_page_header, render_subject_accent_strip
from modules.ui_helpers import render_quick_add_subject_popover, resolve_subject_index


TECHNIQUE_CATEGORIES = [
    "1. Memory and Retention Techniques",
    "2. Understanding and Conceptual Learning",
    "3. Focus and Time Management Techniques",
    "4. Practice and Exam Preparation Techniques",
]

TECHNIQUES: dict[str, dict[str, Any]] = {
    # 1. Memory and Retention
    "active_recall": {
        "name": "Active Recall",
        "category": "1. Memory and Retention Techniques",
        "tagline": "Test yourself instead of just re-reading notes.",
        "summary_4line": (
            "1. Read one short topic, then close your book or hide your notes.\n"
            "2. Try to say or write everything you remember in your own words.\n"
            "3. Check your notes right after to spot what you missed.\n"
            "4. Example: Study SQL joins, close the page, and explain INNER JOIN from memory."
        ),
        "explanation": "Active Recall trains your brain to pull answers out of memory, which builds much stronger memory than reading the same page twice.",
        "benefits": [
            "Helps you remember facts twice as long as passive reading.",
            "Shows you right away which parts you actually know.",
            "Prepares you for closed-book exams.",
        ],
        "when_to_use": "Best for definitions, formulas, and reviewing right after class.",
        "steps": [
            "Read one short section and close the notes.",
            "Say or write what you remember without peeking.",
            "Open the notes and fix any gaps you missed.",
        ],
        "example": "Read about SQL joins, close your notes, and explain INNER JOIN out loud from memory.",
    },
    "spaced_repetition": {
        "name": "Spaced Repetition",
        "category": "1. Memory and Retention Techniques",
        "tagline": "Review at growing gaps so you never forget.",
        "summary_4line": (
            "1. Instead of cramming once, review the same topic over spaced-out days.\n"
            "2. Each time you remember it, wait a little longer before the next review.\n"
            "3. This keeps information fresh in long-term memory with less total effort.\n"
            "4. Example: Revise a topic after 1 day, 3 days, 7 days, 14 days, and 30 days."
        ),
        "explanation": "Spaced Repetition brings back topics right before your brain is about to forget them, locking them into long-term memory.",
        "benefits": [
            "Stops last-minute exam panic and cramming.",
            "Saves study time across a whole semester.",
            "Keeps older chapters fresh while you learn new ones.",
        ],
        "when_to_use": "Great for big subjects with lots of terms, formulas, or rules.",
        "steps": [
            "Study a topic today (Day 1).",
            "Do a quick 5-minute check on Day 3, Day 7, Day 14, and Day 30.",
            "Review tricky cards more often and easy cards less often.",
        ],
        "example": "Revise a chapter on Monday, Thursday, next Thursday, and two weeks later.",
    },
    "blurting": {
        "name": "Blurting Method",
        "category": "1. Memory and Retention Techniques",
        "tagline": "Brain-dump what you know, then fill in the blanks.",
        "summary_4line": (
            "1. Read a topic for a few minutes, then put all your study material away.\n"
            "2. Quickly write down everything you remember on a blank sheet.\n"
            "3. Compare what you wrote with your notes to catch missing points.\n"
            "4. Re-study only the parts you forgot so revision stays super fast."
        ),
        "explanation": "Blurting is a fast memory check: you dump everything on paper from memory and immediately see what is missing.",
        "benefits": [
            "Spots weak spots in just 10 minutes.",
            "Turns passive reading into active checking.",
            "Builds speed for writing exam answers.",
        ],
        "when_to_use": "Awesome for quick revision 1–2 weeks before an exam.",
        "steps": [
            "Skim one topic or unit.",
            "Put notes away and write down everything you recall.",
            "Check your notes and highlight anything you missed.",
        ],
        "example": "Write down all normalization forms (1NF to BCNF) in 10 minutes, then compare with your notes.",
    },
    "flashcard_method": {
        "name": "Flashcard Method",
        "category": "1. Memory and Retention Techniques",
        "tagline": "Quick question-and-answer cards for fast memory.",
        "summary_4line": (
            "1. Put a short question or term on the front of a card and the answer on the back.\n"
            "2. Look at the front, try to recall the answer, then flip the card to check.\n"
            "3. Sort cards into 'Got It' and 'Practice Again' so you focus on weak areas.\n"
            "4. Ideal for memorizing definitions, formulas, dates, and quick facts."
        ),
        "explanation": "Flashcards break big chapters into bite-sized Q&A prompts you can flip through anywhere.",
        "benefits": [
            "Makes studying fast, visual, and easy to start.",
            "Perfect for formulas, terms, and short facts.",
            "Easy to track which cards you already know.",
        ],
        "when_to_use": "Anytime you need to remember key definitions, rules, or formulas.",
        "steps": [
            "Create or generate Q&A cards for a topic.",
            "Try answering the front before flipping.",
            "Mark easy ones as 'Got It' and repeat the tricky ones.",
        ],
        "example": "Front: 'Worst-case search time in an AVL tree?' → Back: 'O(log n)'.",
    },
    # 2. Understanding and Conceptual Learning
    "feynman": {
        "name": "Feynman Technique",
        "category": "2. Understanding and Conceptual Learning",
        "tagline": "Explain a hard idea in simple words.",
        "summary_4line": (
            "1. Pick a tricky topic and pretend you are teaching it to a total beginner.\n"
            "2. Explain it in plain, everyday words without hiding behind big jargon.\n"
            "3. Whenever you get stuck or confused, go back to your material and fix that gap.\n"
            "4. Keep simplifying until the whole idea feels crystal clear."
        ),
        "explanation": "If you cannot explain something simply, you don't fully understand it yet. Teaching it simply reveals every hidden gap.",
        "benefits": [
            "Turns confusing ideas into clear intuition.",
            "Helps you write clear, logical long answers in exams.",
            "Stops fake confidence from just memorizing words.",
        ],
        "when_to_use": "Best for tough concepts, algorithms, and 'why does this work?' topics.",
        "steps": [
            "Write the topic name on a blank page.",
            "Explain it like you are talking to a friend with zero background.",
            "Notice where you get stuck, re-read that part, and simplify again.",
        ],
        "example": "Explain AVL tree rotations like balancing a seesaw before writing the code.",
    },
    "mind_mapping": {
        "name": "Mind Mapping",
        "category": "2. Understanding and Conceptual Learning",
        "tagline": "Connect ideas visually with branches and keywords.",
        "summary_4line": (
            "1. Write the main chapter or topic in the middle of a page.\n"
            "2. Draw branches out for subtopics, keywords, formulas, and examples.\n"
            "3. Connect related ideas with lines so you see how everything fits together.\n"
            "4. Great for visual learners and organizing big chapters on one page."
        ),
        "explanation": "Mind Mapping turns walls of text into a simple visual tree so you can see the big picture at a glance.",
        "benefits": [
            "Shows how different topics connect to each other.",
            "Makes big units easy to scan before an exam.",
            "Helps you organize multi-part essay answers.",
        ],
        "when_to_use": "Great when starting a new chapter or summarizing an entire unit.",
        "steps": [
            "Put the unit title at the center.",
            "Add main branches for each topic.",
            "Add short keywords and examples on smaller twigs.",
        ],
        "example": "Put 'CPU Scheduling' in the center with branches for FCFS, SJF, and Round Robin.",
    },
    "cornell_notes": {
        "name": "Cornell Note-Taking",
        "category": "2. Understanding and Conceptual Learning",
        "tagline": "Split notes into Cues, Main Notes, and a Summary.",
        "summary_4line": (
            "1. Divide your page into three parts: a narrow left Cue column, main Notes, and a bottom Summary.\n"
            "2. Write class notes on the right, and add short keywords or test questions on the left.\n"
            "3. Write a 2-sentence summary at the bottom in your own words.\n"
            "4. Cover the right side later and quiz yourself using only the left cues."
        ),
        "explanation": "Cornell Notes give every page built-in self-testing questions and a quick summary so you don't have to rewrite notes later.",
        "benefits": [
            "Keeps lecture notes neat and easy to review.",
            "Turns your notebook into an instant self-quiz.",
            "Forces you to summarize the main point.",
        ],
        "when_to_use": "Best during lectures, textbook reading, or video note-taking.",
        "steps": [
            "Write main points in the right section.",
            "Add short questions/keywords in the left column.",
            "Write a short summary at the bottom after class.",
        ],
        "example": "Left cue: 'What is BCNF?' | Right notes: formal rule + example | Bottom: 2-line takeaway.",
    },
    "worked_examples": {
        "name": "Worked Examples",
        "category": "2. Understanding and Conceptual Learning",
        "tagline": "Follow a solved problem step by step, then try one yourself.",
        "summary_4line": (
            "1. Pick a fully solved problem and read each step carefully.\n"
            "2. Ask yourself why each step was chosen instead of just copying it.\n"
            "3. Close the solution and solve a similar new problem on your own.\n"
            "4. Ideal for math, coding, physics, and numerical exam questions."
        ),
        "explanation": "Studying how an expert solves one problem first lowers mental overload before you tackle problems solo.",
        "benefits": [
            "Builds step-by-step problem-solving confidence.",
            "Helps you avoid silly formula or sign mistakes.",
            "Great bridge from theory to solving exam numericals.",
        ],
        "when_to_use": "Best for math, algorithms, circuits, accounting, and numericals.",
        "steps": [
            "Walk through one solved example slowly.",
            "Explain the 'why' behind every step.",
            "Solve a fresh problem without looking at the steps.",
        ],
        "example": "Trace one solved 0/1 Knapsack table, then solve a new weights/values problem alone.",
    },
    # 3. Focus and Time Management
    "pomodoro": {
        "name": "Pomodoro Technique",
        "category": "3. Focus and Time Management Techniques",
        "tagline": "Focused 25-minute bursts with short 5-minute rests.",
        "summary_4line": (
            "1. Pick one task and study with full focus for 25 minutes.\n"
            "2. Take a quick 5-minute rest when the timer finishes.\n"
            "3. After four rounds, reward yourself with a longer 15–30 minute rest.\n"
            "4. You can adjust the work time (e.g., 45 or 50 mins) to fit your focus."
        ),
        "explanation": "Short timed sprints make starting feel easy and keep your energy steady without burning out.",
        "benefits": [
            "Beats procrastination when a task feels huge.",
            "Keeps your brain fresh across long study days.",
            "Works smoothly with SYNAPSE's Study Timer.",
        ],
        "when_to_use": "Great when you feel distracted, tired, or stuck starting.",
        "steps": [
            "Pick one topic in Study Timer and start.",
            "Focus for 25 minutes with phone away.",
            "Rest for 5 minutes, then start the next round.",
        ],
        "example": "Do two 25-minute Study Timer sessions on Calculus problems with a 5-minute stretch in between.",
    },
    "time_blocking": {
        "name": "Time Blocking",
        "category": "3. Focus and Time Management Techniques",
        "tagline": "Give each subject its own planned time slot.",
        "summary_4line": (
            "1. Plan your day into clear blocks dedicated to specific subjects or tasks.\n"
            "2. Instead of wondering 'what should I study?', follow your planned slot.\n"
            "3. Keep harder subjects during the hours when your energy is highest.\n"
            "4. Helps you balance multiple subjects without neglecting any one."
        ),
        "explanation": "Time Blocking replaces guesswork with a simple daily schedule so every subject gets fair attention.",
        "benefits": [
            "Stops decision fatigue before studying.",
            "Ensures tough subjects don't get pushed off.",
            "Pairs directly with Planned Hours per subject.",
        ],
        "when_to_use": "Best when juggling 3+ subjects or preparing for finals.",
        "steps": [
            "Pick your study hours for the day.",
            "Assign each block to one subject and goal.",
            "Track each completed block in Study Timer.",
        ],
        "example": "9–10 AM: Maths 3 problems | 10:15–11:15 AM: OS notes & flashcards.",
    },
    "deep_work": {
        "name": "Deep Work",
        "category": "3. Focus and Time Management Techniques",
        "tagline": "Distraction-free focus on one demanding task.",
        "summary_4line": (
            "1. Pick one challenging study task that really needs your brainpower.\n"
            "2. Silence notifications, close extra tabs, and study in a quiet space.\n"
            "3. Stay locked on that single task for 60–90 uninterrupted minutes.\n"
            "4. Gets hard work done in half the time compared to multitasking."
        ),
        "explanation": "Deep Work protects a dedicated stretch of quiet time so your brain reaches full concentration on hard material.",
        "benefits": [
            "Helps you master difficult topics much faster.",
            "Eliminates constant phone/tab switching.",
            "Builds real focus stamina for long exams.",
        ],
        "when_to_use": "Ideal for hard proofs, coding labs, or full practice papers.",
        "steps": [
            "Put your phone in another room or Do Not Disturb.",
            "Pick one hard goal for the next 60–90 minutes.",
            "Work straight through without multitasking.",
        ],
        "example": "Spend 75 quiet minutes solving 3 tough Dynamic Programming problems with zero notifications.",
    },
    # 4. Practice and Exam Preparation
    "practice_testing": {
        "name": "Practice Testing",
        "category": "4. Practice and Exam Preparation Techniques",
        "tagline": "Solve real exam-style questions without looking at notes.",
        "summary_4line": (
            "1. Answer practice questions, quizzes, and past papers without checking your notes.\n"
            "2. Use a timer so you get used to real exam speed and pressure.\n"
            "3. Grade your answers honestly to spot weak topics right away.\n"
            "4. One of the strongest ways to boost actual exam scores."
        ),
        "explanation": "Practicing under real test conditions builds both memory and exam time-management at the same time.",
        "benefits": [
            "Shows what you can actually solve under time limits.",
            "Reduces exam-day stress and surprises.",
            "Tracks your score growth over time.",
        ],
        "when_to_use": "Essential after finishing a unit and in the weeks before exams.",
        "steps": [
            "Take an MCQ Quiz or a Timed Test in Exam Studio.",
            "Answer without peeking at notes.",
            "Review missed questions and turn them into flashcards.",
        ],
        "example": "Take a 45-minute practice paper in Exam Preparation Studio and review your weak topics.",
    },
    "interleaved_practice": {
        "name": "Interleaved Practice",
        "category": "4. Practice and Exam Preparation Techniques",
        "tagline": "Mix different question types in one study session.",
        "summary_4line": (
            "1. Instead of doing 20 identical problems in a row, mix topics together.\n"
            "2. Switch between different units or question styles inside one session.\n"
            "3. Forces your brain to spot *which* method each question needs.\n"
            "4. Matches real exams where questions jump across chapters."
        ),
        "explanation": "Real exams never label which chapter a question came from. Mixing topics trains you to pick the right method fast.",
        "benefits": [
            "Stops autopilot solving without thinking.",
            "Sharpens your ability to recognize question patterns.",
            "Improves transfer to tricky mixed-topic exams.",
        ],
        "when_to_use": "Great once you know the basics of 2–3 chapters.",
        "steps": [
            "Pick questions from 2 or 3 different units.",
            "Alternate between them instead of finishing all of one type first.",
            "Ask: 'What clue told me which formula to use here?'",
        ],
        "example": "Solve 1 integration problem, 1 differential equation, and 1 matrix problem in rotation.",
    },
    "cumulative_revision": {
        "name": "Cumulative Revision",
        "category": "4. Practice and Exam Preparation Techniques",
        "tagline": "Always mix older topics into every new study session.",
        "summary_4line": (
            "1. Whenever you study a new chapter, spend 20% of your time on older chapters.\n"
            "2. Revisit past notes, flashcards, or 2–3 old questions before moving on.\n"
            "3. Prevents Unit 1 from fading away by the time you reach Unit 5.\n"
            "4. Keeps the entire syllabus exam-ready all semester long."
        ),
        "explanation": "Cumulative Revision ensures older chapters stay warm in your memory instead of disappearing before finals.",
        "benefits": [
            "No nasty surprises when reviewing Unit 1 before finals.",
            "Turns final exam week into light polishing instead of relearning.",
            "Keeps your overall quiz and test scores steady.",
        ],
        "when_to_use": "Use every week as your course adds new chapters.",
        "steps": [
            "Spend the first 10–15 minutes reviewing 1 old topic.",
            "Spend the rest of your session on today's new topic.",
            "Include old units when building quizzes or practice papers.",
        ],
        "example": "Before studying Unit 4 today, answer 5 flashcards from Unit 1 and Unit 2.",
    },
}


def recommend_techniques_for_subject(subject: dict, sub_stat: dict, topics: list[dict]) -> list[dict[str, str]]:
    """Recommend study techniques tailored to subject traits in plain language."""
    recs: list[dict[str, str]] = []
    hard_pending = [t for t in topics if not t["is_completed"] and t.get("difficulty") == "Hard"]
    pending_count = sub_stat.get("pending_topics", 0)
    total_topics = sub_stat.get("total_topics", 0)
    completion = sub_stat.get("completion_pct", 0.0)
    avg_quiz = sub_stat.get("avg_quiz_pct")
    avg_mock = sub_stat.get("avg_mock_pct")

    if hard_pending:
        recs.append(
            {
                "key": "feynman",
                "name": TECHNIQUES["feynman"]["name"],
                "reason": (
                    f"You have {len(hard_pending)} tough topic(s) left (like '{hard_pending[0]['name']}'). "
                    "Explaining them in simple words helps clear up tricky parts fast."
                ),
            }
        )

    if total_topics >= 4 and completion >= 40.0:
        recs.append(
            {
                "key": "interleaved_practice",
                "name": TECHNIQUES["interleaved_practice"]["name"],
                "reason": (
                    f"You've covered {completion}% across {total_topics} topics — mixing different question types "
                    "helps you spot which method to use on exam day."
                ),
            }
        )

    if (avg_quiz is not None and avg_quiz < 75.0) or (avg_mock is not None and avg_mock < 75.0) or completion >= 50.0:
        recs.append(
            {
                "key": "practice_testing",
                "name": TECHNIQUES["practice_testing"]["name"],
                "reason": "Taking quick quizzes and timed practice tests helps turn your notes into real exam speed.",
            }
        )

    if sub_stat.get("actual_hours", 0.0) < sub_stat.get("allocated_hours", 0.0) * 0.4 and pending_count > 0:
        recs.append(
            {
                "key": "pomodoro",
                "name": TECHNIQUES["pomodoro"]["name"],
                "reason": (
                    f"You still have {sub_stat.get('remaining_hours', 0)}h planned and {pending_count} topics left — "
                    "short 25-minute focus rounds make it easy to build momentum."
                ),
            }
        )

    if not recs:
        recs.append(
            {
                "key": "active_recall",
                "name": TECHNIQUES["active_recall"]["name"],
                "reason": "Testing yourself from memory with flashcards and notes locks in formulas and definitions fast.",
            }
        )
    if len(recs) < 3:
        recs.append(
            {
                "key": "spaced_repetition",
                "name": TECHNIQUES["spaced_repetition"]["name"],
                "reason": "Reviewing over spaced-out days stops you from forgetting older chapters.",
            }
        )
    return recs[:3]


def render_techniques() -> None:
    render_page_header(
        "Study Techniques",
        "14 simple, proven ways to study smarter — browse all 4 groups or pick favorites for each subject.",
        icon_name="brain",
        pastel_key="yellow",
    )

    subjects = db.list_subjects()
    sub_stats = {s["subject_id"]: s for s in analytics.get_subject_statistics()}

    tab_library, tab_assign = st.tabs(["All 14 Techniques (4 Categories)", "Pick Techniques for a Subject"])

    # ------------------------------------------------------------------
    # Tab 1: Complete 14-Technique Guide grouped by 4 categories
    # ------------------------------------------------------------------
    with tab_library:
        for cat_idx, cat in enumerate(TECHNIQUE_CATEGORIES):
            st.subheader(cat)
            cat_items = [(k, v) for k, v in TECHNIQUES.items() if v["category"] == cat]
            cols = st.columns(2)
            for idx, (key, t) in enumerate(cat_items):
                with cols[idx % 2]:
                    with st.container(border=True):
                        render_subject_accent_strip(cat_idx)
                        st.markdown(f"#### {t['name']}")
                        st.caption(t["tagline"])
                        st.text(t["summary_4line"])
                        with st.expander("See Full Steps & Tips"):
                            st.write(t["explanation"])
                            st.markdown(f"**Best time to use:** {t['when_to_use']}")
                            st.markdown("**Why it works:**")
                            for b in t["benefits"]:
                                st.markdown(f"- {b}")
                            st.markdown("**How to do it:**")
                            for s_i, stp in enumerate(t["steps"], start=1):
                                st.markdown(f"{s_i}. {stp}")
                            st.info(f"**Example:** {t['example']}")
            st.divider()

    # ------------------------------------------------------------------
    # Tab 2: Subject Assignments & Recommendations
    # ------------------------------------------------------------------
    with tab_assign:
        if not subjects:
            st.info("No subjects yet. Add your first subject right here:")
            render_quick_add_subject_popover("tech_empty", label="+ Add Subject")
            return

        sub_names = [s["name"] for s in subjects]
        def_tech_idx = resolve_subject_index(subjects, "tech_sub_sel", 0)
        tc_1, tc_2 = st.columns([3.2, 1.1])
        with tc_1:
            s_idx = st.selectbox(
                "Choose a Subject",
                range(len(subjects)),
                index=def_tech_idx,
                format_func=lambda i: sub_names[i],
                key="tech_sub_sel",
            )
        with tc_2:
            st.write("")
            st.write("")
            render_quick_add_subject_popover("tech_inline", label="+ Add Subject", select_state_key="tech_sub_sel")

        subject = subjects[s_idx]
        sid = subject["id"]
        topics = db.list_topics(subject_id=sid)
        sstat = sub_stats.get(sid, {})

        with st.container(border=True):
            st.subheader(f"Suggested for {subject['name']}")
            recs = recommend_techniques_for_subject(subject, sstat, topics)
            for r in recs:
                rc1, rc2 = st.columns([4, 1])
                rc1.markdown(f"**{r['name']}** — {r['reason']}")
                if rc2.button("Use This", key=f"rec_assign_{sid}_{r['key']}", use_container_width=True):
                    db.assign_technique(sid, r["key"], r["reason"])
                    st.success(f"Added {r['name']} to {subject['name']}!")
                    st.rerun()

        st.divider()
        st.subheader(f"Pick Techniques for {subject['name']}")
        assigned_keys = {a["technique_key"] for a in db.list_technique_assignments(subject_id=sid)}
        for cat in TECHNIQUE_CATEGORIES:
            st.markdown(f"**{cat}**")
            cat_items = [(k, v) for k, v in TECHNIQUES.items() if v["category"] == cat]
            cols = st.columns(2)
            for idx, (k, t) in enumerate(cat_items):
                with cols[idx % 2]:
                    with st.container(border=True):
                        checked = st.checkbox(
                            f"{t['name']}",
                            value=(k in assigned_keys),
                            key=f"tech_chk_{sid}_{k}",
                        )
                        st.caption(t["summary_4line"])
                        if checked and k not in assigned_keys:
                            db.assign_technique(sid, k, t["tagline"])
                            st.rerun()
                        elif not checked and k in assigned_keys:
                            db.unassign_technique(sid, k)
                            st.rerun()
