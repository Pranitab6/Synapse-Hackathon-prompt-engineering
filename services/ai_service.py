"""Unified AI service supporting Google Gemini, OpenAI, and transparent Demo Mode."""

from __future__ import annotations

import base64
import json
import os
import re
from typing import Any


DISCLAIMER_TEXT = (
    "Practice paper generated from your saved syllabus, pattern, and study material for revision purposes only. "
    "SYNAPSE never claims that generated papers predict actual examination questions."
)


def _extract_json_block(raw_text: str) -> Any:
    """Parse JSON from an LLM response, stripping optional markdown fences."""
    text = (raw_text or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try locating first { ... } or [ ... ]
        obj_match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", text)
        if obj_match:
            return json.loads(obj_match.group(1))
        raise


def get_ai_status(
    preferred_provider: str = "auto",
    gemini_key_override: str = "",
    openai_key_override: str = "",
    gemini_model: str = "gemini-3.5-flash-lite",
    openai_model: str = "gpt-4o-mini",
) -> dict[str, Any]:
    """Determine active AI backend without exposing secret keys."""
    g_key = (gemini_key_override or os.getenv("GEMINI_API_KEY", "")).strip()
    o_key = (openai_key_override or os.getenv("OPENAI_API_KEY", "")).strip()
    pref = (preferred_provider or os.getenv("SYNAPSE_AI_PROVIDER", "auto")).lower().strip()

    if pref == "gemini":
        if g_key:
            return {"is_live": True, "provider": "gemini", "model": gemini_model, "reason": "Google Gemini API active."}
        return {"is_live": False, "provider": "demo", "model": "demo-local", "reason": "GEMINI_API_KEY is not set."}

    if pref == "openai":
        if o_key:
            return {"is_live": True, "provider": "openai", "model": openai_model, "reason": "OpenAI API active."}
        return {"is_live": False, "provider": "demo", "model": "demo-local", "reason": "OPENAI_API_KEY is not set."}

    # Auto mode
    if g_key:
        return {"is_live": True, "provider": "gemini", "model": gemini_model, "reason": "Google Gemini API active."}
    if o_key:
        return {"is_live": True, "provider": "openai", "model": openai_model, "reason": "OpenAI API active."}
    return {
        "is_live": False,
        "provider": "demo",
        "model": "demo-local",
        "reason": "No API key configured (GEMINI_API_KEY or OPENAI_API_KEY). Running in Demo Mode.",
    }


def _call_llm(
    prompt: str,
    system_instruction: str = "",
    preferred_provider: str = "auto",
    gemini_key_override: str = "",
    openai_key_override: str = "",
    gemini_model: str = "gemini-3.5-flash-lite",
    openai_model: str = "gpt-4o-mini",
    expect_json: bool = False,
    image_bytes: bytes | None = None,
    image_mime: str = "image/png",
) -> tuple[str, dict[str, Any]]:
    """Invoke configured live LLM; raises RuntimeError if in demo mode or API call fails."""
    status = get_ai_status(preferred_provider, gemini_key_override, openai_key_override, gemini_model, openai_model)
    if not status["is_live"]:
        raise RuntimeError(status["reason"])

    if status["provider"] == "gemini":
        from google import genai
        from google.genai import types

        api_key = (gemini_key_override or os.getenv("GEMINI_API_KEY", "")).strip()
        client = genai.Client(api_key=api_key)
        contents: list[Any] = [prompt]
        if image_bytes:
            contents.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime))
        cfg = types.GenerateContentConfig(
            system_instruction=system_instruction or None,
            response_mime_type="application/json" if expect_json else None,
            temperature=0.35 if expect_json else 0.5,
        )
        resp = client.models.generate_content(
            model=status["model"],
            contents=contents,
            config=cfg,
        )
        return (resp.text or "").strip(), status

    # OpenAI provider
    from openai import OpenAI

    api_key = (openai_key_override or os.getenv("OPENAI_API_KEY", "")).strip()
    client = OpenAI(api_key=api_key)
    messages: list[dict[str, Any]] = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    if image_bytes:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{image_mime};base64,{b64}"}},
                ],
            }
        )
    else:
        messages.append({"role": "user", "content": prompt})

    kwargs: dict[str, Any] = {
        "model": status["model"],
        "messages": messages,
        "temperature": 0.35 if expect_json else 0.5,
    }
    if expect_json:
        kwargs["response_format"] = {"type": "json_object"}
    resp = client.chat.completions.create(**kwargs)
    return (resp.choices[0].message.content or "").strip(), status


def _truncate(text: str, limit: int = 24000) -> str:
    txt = (text or "").strip()
    if len(txt) <= limit:
        return txt
    return txt[:limit] + "\n\n[... content truncated for context window ...]"


def _split_sentences(text: str) -> list[str]:
    clean = re.sub(r"\[(?:Page|Slide|Timestamp|Section)[^\]]*\]", "", text or "")
    parts = re.split(r"(?<=[.!?])\s+|\n+", clean)
    return [p.strip() for p in parts if len(p.strip()) >= 25]


def translate_text_to_english(
    raw_text: str,
    source_lang: str = "auto",
    ai_cfg: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Translate a non-English lecture transcript into clear English while keeping [Timestamp ...] markers."""
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if not status["is_live"]:
        return False, ""
    try:
        prompt = (
            f"Translate the following educational transcript (language: {source_lang}) into clear, natural English. "
            f"Keep all `[Timestamp ...]` markers intact and preserve all technical terms accurately.\n\n"
            f"{_truncate(raw_text, 22000)}"
        )
        translated, _ = _call_llm(
            prompt,
            system_instruction="You accurately translate academic lectures into clear English.",
            **cfg,
        )
        return True, translated
    except Exception:
        return False, ""


def summarize_youtube_url_in_english(
    youtube_url: str,
    video_title: str = "",
    ai_cfg: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Fallback when YouTube captions are disabled: ask Gemini to extract/summarize the video in English."""
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if not status["is_live"] or status["provider"] != "gemini":
        return False, ""
    try:
        import os
        from google import genai
        from google.genai import types

        api_key = (cfg.get("gemini_key_override") or os.getenv("GEMINI_API_KEY", "")).strip()
        client = genai.Client(api_key=api_key)
        title_hint = f" (Title: {video_title})" if video_title else ""
        prompt = (
            f"Watch and transcribe/summarize the educational content of this YouTube video{title_hint} in clear English. "
            f"Include key explanations, definitions, formulas, and examples with approximate timestamps if observable."
        )
        resp = client.models.generate_content(
            model=status["model"],
            contents=[
                types.Part.from_uri(file_uri=youtube_url, mime_type="video/mp4"),
                prompt,
            ],
        )
        text = (resp.text or "").strip()
        return bool(text), text
    except Exception:
        return False, ""


# ---------------------------------------------------------------------------
# 1. AI Notes Generator
# ---------------------------------------------------------------------------

def generate_structured_notes(
    content_text: str,
    subject_name: str,
    topic_name: str = "",
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if status["is_live"]:
        try:
            prompt = (
                f"Create comprehensive, student-friendly structured study notes IN CLEAR ENGLISH for:\n"
                f"Subject: {subject_name}\nTopic: {topic_name or 'General'}\n"
                f"(Even if the source transcript is in Hindi, Hinglish, or any other language, translate and write ALL notes in clear English.)\n\n"
                f"Include clearly formatted Markdown sections:\n"
                f"1. Headings and Subheadings\n"
                f"2. Simple Explanations\n"
                f"3. Important Definitions\n"
                f"4. Key Concepts\n"
                f"5. Formulas / Rules / Algorithms (if applicable)\n"
                f"6. Worked Examples\n"
                f"7. Bullet-Point Summary\n"
                f"8. Important Exam Highlights (using > blockquotes)\n\n"
                f"Source Material:\n{_truncate(content_text)}"
            )
            md, used = _call_llm(
                prompt,
                system_instruction="You are SYNAPSE, an expert academic tutor creating clear, accurate study notes grounded in the supplied material.",
                **cfg,
            )
            return {"mode": "live", "provider": used["provider"], "notes_md": md}
        except Exception as exc:
            return {
                "mode": "demo",
                "provider": "demo",
                "error": f"Live AI call failed ({exc}). Showing Demo Mode structured outline instead.",
                "notes_md": _demo_notes(content_text, subject_name, topic_name),
            }
    return {"mode": "demo", "provider": "demo", "notes_md": _demo_notes(content_text, subject_name, topic_name)}


def _demo_notes(content_text: str, subject_name: str, topic_name: str) -> str:
    sentences = _split_sentences(content_text)
    bullets = "\n".join(f"- {s}" for s in sentences[:6]) or "- Add source text to see extracted bullet points."
    key_def = sentences[0] if sentences else f"Core foundation of {topic_name or subject_name}."
    example = sentences[1] if len(sentences) > 1 else "Apply the core rule step by step on a small input."
    return (
        f"## {topic_name or subject_name} — Structured Study Notes (Demo Mode)\n\n"
        f"> **Demo Mode Note**: Generated deterministically from your supplied material without an AI API key.\n\n"
        f"### 1. Simple Explanation\n"
        f"{key_def}\n\n"
        f"### 2. Important Definitions & Key Concepts\n"
        f"{bullets}\n\n"
        f"### 3. Formulas / Core Rules\n"
        f"- Identify inputs, constraints, and governing equations from the source material.\n"
        f"- Verify boundary conditions before applying shortcuts.\n\n"
        f"### 4. Practical Example\n"
        f"- **Walkthrough**: {example}\n\n"
        f"### 5. Bullet-Point Summary\n"
        f"- Focus area: **{topic_name or subject_name}**\n"
        f"- Extracted key statements: **{min(len(sentences), 6)}**\n\n"
        f"> **Important Highlight**: Revisit definitions and solve 2–3 practice questions to lock in active recall."
    )


# ---------------------------------------------------------------------------
# 2. AI Flashcards Generator
# ---------------------------------------------------------------------------

def generate_flashcards(
    content_text: str,
    subject_name: str,
    topic_name: str = "",
    count: int = 6,
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if status["is_live"]:
        try:
            prompt = (
                f"Generate exactly {count} high-yield question-and-answer flashcards IN CLEAR ENGLISH for "
                f"Subject: {subject_name}, Topic: {topic_name or 'General'}. "
                f"(Translate into English if the source material is in another language.)\n"
                f"Return JSON object: {{\"flashcards\": [{{\"question\": \"...\", \"answer\": \"...\", \"hint\": \"...\"}}]}}.\n\n"
                f"Source Material:\n{_truncate(content_text, 18000)}"
            )
            raw, used = _call_llm(
                prompt,
                system_instruction="You generate concise, accurate academic flashcards strictly grounded in the provided content.",
                expect_json=True,
                **cfg,
            )
            parsed = _extract_json_block(raw)
            cards = parsed.get("flashcards", parsed) if isinstance(parsed, dict) else parsed
            if isinstance(cards, list) and cards:
                return {"mode": "live", "provider": used["provider"], "cards": cards[:count]}
        except Exception as exc:
            return {
                "mode": "demo",
                "provider": "demo",
                "error": f"Live AI call failed ({exc}). Showing Demo Mode flashcards.",
                "cards": _demo_flashcards(content_text, subject_name, topic_name, count),
            }
    return {
        "mode": "demo",
        "provider": "demo",
        "cards": _demo_flashcards(content_text, subject_name, topic_name, count),
    }


def _demo_flashcards(content_text: str, subject_name: str, topic_name: str, count: int) -> list[dict[str, str]]:
    sentences = _split_sentences(content_text)
    cards: list[dict[str, str]] = []
    label = topic_name or subject_name
    for idx, sent in enumerate(sentences[:count], start=1):
        cards.append(
            {
                "question": f"[{label}] Key Concept #{idx}: Summarize what the material states about '{sent[:45]}...'?",
                "answer": sent,
                "hint": f"Review point #{idx} in your uploaded {label} material.",
            }
        )
    while len(cards) < min(count, 4):
        idx = len(cards) + 1
        cards.append(
            {
                "question": f"What is a core exam principle in {label} (Card {idx})?",
                "answer": f"Define {label}, state its primary condition/formula, and provide one concrete example.",
                "hint": "Definition + condition + example",
            }
        )
    return cards


# ---------------------------------------------------------------------------
# 3. AI MCQ Quiz Generator
# ---------------------------------------------------------------------------

def generate_mcq_quiz(
    content_text: str,
    subject_name: str,
    topic_name: str = "",
    difficulty: str = "Medium",
    count: int = 5,
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if status["is_live"]:
        try:
            prompt = (
                f"Generate a {count}-question MCQ quiz IN CLEAR ENGLISH at '{difficulty}' difficulty for "
                f"Subject: {subject_name}, Topic: {topic_name or 'General'}. "
                f"(Translate into English if the source material is in another language.)\n"
                f"Every question MUST have exactly 4 distinct options, 'correct_index' (0-3), 'explanation', and 'topic'.\n"
                f"Return JSON: {{\"questions\": [{{\"question\": \"...\", \"options\": [\"...\",\"...\",\"...\",\"...\"], "
                f"\"correct_index\": 0, \"explanation\": \"...\", \"topic\": \"...\"}}]}}.\n\n"
                f"Source Material:\n{_truncate(content_text, 18000)}"
            )
            raw, used = _call_llm(
                prompt,
                system_instruction="You are an academic assessment designer. Ground questions in the supplied text.",
                expect_json=True,
                **cfg,
            )
            parsed = _extract_json_block(raw)
            qs = parsed.get("questions", parsed) if isinstance(parsed, dict) else parsed
            valid_qs = []
            for q in qs:
                if isinstance(q, dict) and len(q.get("options", [])) == 4:
                    q["correct_index"] = max(0, min(3, int(q.get("correct_index", 0))))
                    q.setdefault("topic", topic_name or subject_name)
                    q.setdefault("explanation", "Derived from the supplied material.")
                    valid_qs.append(q)
            if valid_qs:
                return {"mode": "live", "provider": used["provider"], "questions": valid_qs[:count]}
        except Exception as exc:
            return {
                "mode": "demo",
                "provider": "demo",
                "error": f"Live AI call failed ({exc}). Showing Demo Mode quiz.",
                "questions": _demo_quiz(content_text, subject_name, topic_name, difficulty, count),
            }
    return {
        "mode": "demo",
        "provider": "demo",
        "questions": _demo_quiz(content_text, subject_name, topic_name, difficulty, count),
    }


def _demo_quiz(
    content_text: str, subject_name: str, topic_name: str, difficulty: str, count: int
) -> list[dict[str, Any]]:
    label = topic_name or subject_name
    sentences = _split_sentences(content_text)
    questions: list[dict[str, Any]] = []
    for i in range(count):
        if i < len(sentences):
            fact = sentences[i]
            questions.append(
                {
                    "question": f"({difficulty}) Based on your {label} material, which statement is accurate?",
                    "options": [
                        fact[:120],
                        f"{label} never requires boundary or prerequisite verification.",
                        "This concept applies only to constant-time O(1) static arrays.",
                        "None of the concepts in this section affect examination problem solving.",
                    ],
                    "correct_index": 0,
                    "explanation": f"Directly supported by your source material: {fact}",
                    "topic": label,
                }
            )
        else:
            questions.append(
                {
                    "question": f"({difficulty}) Which study check best verifies mastery of {label} (Q{i + 1})?",
                    "options": [
                        "Passive re-reading without self-testing",
                        "Explaining the concept from memory and solving an unseen example",
                        "Skipping edge cases and assumptions",
                        "Memorizing slide numbers only",
                    ],
                    "correct_index": 1,
                    "explanation": "Active explanation and practice testing verify true conceptual understanding.",
                    "topic": label,
                }
            )
    return questions


# ---------------------------------------------------------------------------
# 4. Contextual AI Study Chat
# ---------------------------------------------------------------------------

def answer_study_chat(
    user_question: str,
    content_text: str,
    chat_history: list[dict[str, str]],
    subject_name: str,
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if status["is_live"]:
        try:
            hist_str = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in chat_history[-6:])
            prompt = (
                f"Subject: {subject_name}\n"
                f"Recent Conversation:\n{hist_str}\n\n"
                f"Student Question: {user_question}\n\n"
                f"Instructions: Answer in clear, simple English using ONLY the provided material below when possible "
                f"(translate from any source language into English). "
                f"Cite section markers such as [Page N], [Slide N], [Timestamp MM:SS], or [Section: ...] whenever present. "
                f"If the material does not cover part of the question, state that clearly.\n\n"
                f"Material:\n{_truncate(content_text, 22000)}"
            )
            ans, used = _call_llm(
                prompt,
                system_instruction="You are SYNAPSE Study Chat, a grounded academic assistant.",
                **cfg,
            )
            return {"mode": "live", "provider": used["provider"], "answer": ans}
        except Exception as exc:
            return {
                "mode": "demo",
                "provider": "demo",
                "answer": f"(Live AI failed: {exc})\n\n" + _demo_chat_answer(user_question, content_text, subject_name),
            }
    return {
        "mode": "demo",
        "provider": "demo",
        "answer": _demo_chat_answer(user_question, content_text, subject_name),
    }


def _demo_chat_answer(user_question: str, content_text: str, subject_name: str) -> str:
    if not content_text.strip():
        return (
            f"**Demo Mode**: No study material text is selected yet for {subject_name}. "
            "Select or upload a document/video transcript above so I can ground answers in its sections."
        )
    keywords = [w.lower() for w in re.findall(r"[A-Za-z0-9]{4,}", user_question)]
    blocks = [b.strip() for b in content_text.split("\n\n") if b.strip()]
    scored: list[tuple[int, str]] = []
    for blk in blocks:
        low = blk.lower()
        score = sum(1 for k in keywords if k in low)
        scored.append((score, blk))
    scored.sort(key=lambda x: x[0], reverse=True)
    top_blocks = [b for sc, b in scored[:2] if sc > 0] or blocks[:2]
    excerpt = "\n\n".join(f"> {b[:420]}" for b in top_blocks)
    return (
        f"**Demo Mode (Keyword-Grounded Retrieval — {subject_name})**\n\n"
        f"Most relevant excerpts from your supplied material:\n\n{excerpt}\n\n"
        "*Configure `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` for full conversational AI explanations.*"
    )


# ---------------------------------------------------------------------------
# 5. Exam Pattern Extraction & Image OCR Vision
# ---------------------------------------------------------------------------

def ocr_image_with_ai_vision(
    image_bytes: bytes,
    image_mime: str = "image/png",
    ai_cfg: dict[str, str] | None = None,
) -> tuple[bool, str, str]:
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if not status["is_live"]:
        return False, "", "Live AI Vision requires GEMINI_API_KEY or OPENAI_API_KEY."
    try:
        text, used = _call_llm(
            "Transcribe all text, section headers, marks allocations, and questions from this image accurately in reading order.",
            system_instruction="You perform accurate academic document OCR.",
            image_bytes=image_bytes,
            image_mime=image_mime,
            **cfg,
        )
        return True, text, f"Extracted text via {used['provider']} Vision."
    except Exception as exc:
        return False, "", f"AI Vision extraction failed: {exc}"


def extract_exam_pattern(
    raw_text: str,
    subject_name: str,
    image_bytes: bytes | None = None,
    image_mime: str = "image/png",
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if status["is_live"]:
        try:
            prompt = (
                f"Extract the university examination pattern for {subject_name} from the input below.\n"
                f"Return JSON:\n"
                f"{{\n"
                f"  \"total_marks\": 100,\n"
                f"  \"duration_minutes\": 180,\n"
                f"  \"instructions\": \"...\",\n"
                f"  \"sections\": [\n"
                f"    {{\n"
                f"      \"name\": \"Section A\",\n"
                f"      \"question_type\": \"MCQ | Short Answer | Long Answer | Numerical | Case Study\",\n"
                f"      \"num_questions\": 5,\n"
                f"      \"marks_per_question\": 2,\n"
                f"      \"compulsory\": true,\n"
                f"      \"internal_choice\": false,\n"
                f"      \"notes\": \"...\"\n"
                f"    }}\n"
                f"  ]\n"
                f"}}\n\n"
                f"Pattern Text:\n{_truncate(raw_text, 15000)}"
            )
            raw, used = _call_llm(
                prompt,
                system_instruction="You extract structured exam pattern schemas accurately as JSON.",
                expect_json=True,
                image_bytes=image_bytes,
                image_mime=image_mime,
                **cfg,
            )
            parsed = _extract_json_block(raw)
            if isinstance(parsed, dict) and parsed.get("sections"):
                return {"mode": "live", "provider": used["provider"], "pattern": parsed}
        except Exception as exc:
            return {
                "mode": "demo",
                "provider": "demo",
                "error": f"Live AI extraction failed ({exc}). Parsed with local rule-based extractor.",
                "pattern": _heuristic_extract_pattern(raw_text),
            }
    return {"mode": "demo", "provider": "demo", "pattern": _heuristic_extract_pattern(raw_text)}


def _heuristic_extract_pattern(raw_text: str) -> dict[str, Any]:
    txt = raw_text or ""
    marks_m = re.search(r"(?:total\s*marks|max(?:imum)?\s*marks)\s*[:\-]?\s*(\d+)", txt, re.I)
    total_marks = int(marks_m.group(1)) if marks_m else 60
    dur_hrs = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)", txt, re.I)
    dur_mins = re.search(r"(\d+)\s*(?:minutes?|mins?)", txt, re.I)
    duration = int(float(dur_hrs.group(1)) * 60) if dur_hrs else (int(dur_mins.group(1)) if dur_mins else 120)

    sections: list[dict[str, Any]] = []
    sec_lines = re.findall(r"(Section\s+[A-Z0-9][^\n]*)", txt, re.I)
    if sec_lines:
        for line in sec_lines[:6]:
            q_m = re.search(r"(\d+)\s*(?:questions?|qs|mcqs?)", line, re.I)
            m_m = re.search(r"(\d+)\s*marks?", line, re.I)
            nq = int(q_m.group(1)) if q_m else 4
            mpq = int(m_m.group(1)) if m_m else max(1, total_marks // (len(sec_lines) * nq))
            qtype = "MCQ" if "mcq" in line.lower() or "objective" in line.lower() else "Descriptive"
            sections.append(
                {
                    "name": line.split(":")[0].strip(),
                    "question_type": qtype,
                    "num_questions": nq,
                    "marks_per_question": mpq,
                    "compulsory": "choice" not in line.lower() and "any" not in line.lower(),
                    "internal_choice": "or" in line.lower() or "choice" in line.lower() or "any" in line.lower(),
                    "notes": line.strip(),
                }
            )
    if not sections:
        sections = [
            {"name": "Section A", "question_type": "MCQ", "num_questions": 5, "marks_per_question": 2, "compulsory": True, "internal_choice": False, "notes": "Answer all objective questions."},
            {"name": "Section B", "question_type": "Short Answer", "num_questions": 4, "marks_per_question": 5, "compulsory": False, "internal_choice": True, "notes": "Attempt any 4 with internal choices."},
            {"name": "Section C", "question_type": "Long Answer", "num_questions": 3, "marks_per_question": 10, "compulsory": False, "internal_choice": True, "notes": "Detailed analytical questions."},
        ]
        total_marks = sum(s["num_questions"] * s["marks_per_question"] for s in sections)

    return {
        "total_marks": total_marks,
        "duration_minutes": duration,
        "instructions": "Read all questions carefully. Figures to the right indicate full marks.",
        "sections": sections,
    }


# ---------------------------------------------------------------------------
# 6. PYQ Extraction & Multi-Year Comparison
# ---------------------------------------------------------------------------

def analyze_pyq_paper(
    raw_text: str,
    subject_name: str,
    syllabus_topics: list[str],
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if status["is_live"]:
        try:
            prompt = (
                f"Analyze this Previous Year Question Paper for {subject_name}.\n"
                f"Known syllabus topics: {', '.join(syllabus_topics) or 'Not provided'}.\n"
                f"Extract every individual question and summarize paper patterns.\n"
                f"Return JSON:\n"
                f"{{\n"
                f"  \"questions\": [\n"
                f"    {{\"section_name\": \"Section A\", \"question_text\": \"...\", \"marks\": 5, "
                f"\"question_type\": \"MCQ|Short Answer|Long Answer|Numerical\", \"difficulty\": \"Easy|Medium|Hard\", "
                f"\"topic_label\": \"closest matching syllabus topic\"}}\n"
                f"  ],\n"
                f"  \"analysis\": {{\n"
                f"    \"summary\": \"...\",\n"
                f"    \"recurring_topics\": [\"...\"],\n"
                f"    \"question_styles\": [\"...\"],\n"
                f"    \"important_areas\": [\"...\"]\n"
                f"  }}\n"
                f"}}\n\n"
                f"Paper Text:\n{_truncate(raw_text, 20000)}"
            )
            raw, used = _call_llm(
                prompt,
                system_instruction="You extract and classify university exam questions accurately.",
                expect_json=True,
                **cfg,
            )
            parsed = _extract_json_block(raw)
            if isinstance(parsed, dict) and parsed.get("questions"):
                return {"mode": "live", "provider": used["provider"], "data": parsed}
        except Exception as exc:
            return {
                "mode": "demo",
                "provider": "demo",
                "error": f"Live AI analysis failed ({exc}). Using local question parser.",
                "data": _heuristic_analyze_pyq(raw_text, syllabus_topics),
            }
    return {"mode": "demo", "provider": "demo", "data": _heuristic_analyze_pyq(raw_text, syllabus_topics)}


def _heuristic_analyze_pyq(raw_text: str, syllabus_topics: list[str]) -> dict[str, Any]:
    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    questions: list[dict[str, Any]] = []
    cur_section = "Section A"
    for ln in lines:
        if re.match(r"^section\s+[a-z0-9]", ln, re.I):
            cur_section = ln[:40]
            continue
        if re.match(r"^(?:Q\.?\s*\d+|\d+[\.\)])\s+", ln, re.I) or ln.endswith("?"):
            m_match = re.search(r"[\[\(]\s*(\d+)\s*(?:marks?|m)\s*[\]\)]", ln, re.I)
            marks = float(m_match.group(1)) if m_match else 5.0
            matched_topic = ""
            low = ln.lower()
            for t in syllabus_topics:
                words = [w for w in t.lower().split() if len(w) > 3]
                if any(w in low for w in words):
                    matched_topic = t
                    break
            questions.append(
                {
                    "section_name": cur_section,
                    "question_text": re.sub(r"^(?:Q\.?\s*\d+|\d+[\.\)])\s*", "", ln),
                    "marks": marks,
                    "question_type": "Short Answer" if marks <= 5 else "Long Answer",
                    "difficulty": "Hard" if marks >= 10 else ("Easy" if marks <= 2 else "Medium"),
                    "topic_label": matched_topic or (syllabus_topics[0] if syllabus_topics else "General"),
                }
            )
    if not questions and raw_text.strip():
        questions.append(
            {
                "section_name": "Section A",
                "question_text": raw_text.strip()[:300],
                "marks": 10.0,
                "question_type": "Descriptive",
                "difficulty": "Medium",
                "topic_label": syllabus_topics[0] if syllabus_topics else "General",
            }
        )
    topic_counts: dict[str, int] = {}
    for q in questions:
        lbl = q["topic_label"]
        topic_counts[lbl] = topic_counts.get(lbl, 0) + 1
    top_topics = [k for k, _ in sorted(topic_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]]
    return {
        "questions": questions,
        "analysis": {
            "summary": f"Parsed {len(questions)} questions locally across {len(topic_counts)} syllabus areas.",
            "recurring_topics": top_topics,
            "question_styles": list({q["question_type"] for q in questions}),
            "important_areas": top_topics,
        },
    }


def compare_multiple_pyqs(
    subject_name: str,
    pyq_questions: list[dict[str, Any]],
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Cross-paper analysis across multiple years of PYQ questions."""
    if not pyq_questions:
        return {
            "mode": "demo",
            "total_questions": 0,
            "recurring_topics": [],
            "recurring_questions": [],
            "marks_by_topic": {},
            "difficulty_counts": {},
            "type_counts": {},
            "summary": "Upload or add previous-year paper questions to generate cross-year analytics.",
        }

    topic_counts: dict[str, int] = {}
    marks_by_topic: dict[str, float] = {}
    diff_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    years_by_topic: dict[str, set[int]] = {}

    for q in pyq_questions:
        topic = (q.get("topic_label") or "General").strip()
        topic_counts[topic] = topic_counts.get(topic, 0) + 1
        marks_by_topic[topic] = marks_by_topic.get(topic, 0.0) + float(q.get("marks") or 0)
        d = q.get("difficulty") or "Medium"
        diff_counts[d] = diff_counts.get(d, 0) + 1
        qt = q.get("question_type") or "Descriptive"
        type_counts[qt] = type_counts.get(qt, 0) + 1
        if q.get("exam_year"):
            years_by_topic.setdefault(topic, set()).add(int(q["exam_year"]))

    recurring_topics = [
        {
            "topic": t,
            "appearances": cnt,
            "total_marks": marks_by_topic[t],
            "years": sorted(years_by_topic.get(t, set())),
        }
        for t, cnt in sorted(topic_counts.items(), key=lambda kv: (kv[1], marks_by_topic[kv[0]]), reverse=True)
    ]

    # Simple text-similarity check for recurring questions across papers
    recurring_questions: list[dict[str, Any]] = []
    seen_sigs: dict[str, list[dict[str, Any]]] = {}
    for q in pyq_questions:
        words = sorted(set(re.findall(r"[a-z]{4,}", (q.get("question_text") or "").lower())))
        sig = " ".join(words[:6])
        if sig:
            seen_sigs.setdefault(sig, []).append(q)
    for sig, group in seen_sigs.items():
        if len(group) > 1 or any((g.get("frequency_tag") == "Frequently Repeated") for g in group):
            recurring_questions.append(
                {
                    "sample_question": group[0]["question_text"],
                    "topic": group[0].get("topic_label", "General"),
                    "count": len(group),
                    "years": sorted({g.get("exam_year") for g in group if g.get("exam_year")}),
                }
            )

    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    ai_summary = ""
    mode = "demo"
    if status["is_live"]:
        try:
            q_dump = "\n".join(
                f"[{q.get('exam_year', '?')}] ({q.get('marks', 0)}m, {q.get('topic_label', '')}) {q.get('question_text', '')}"
                for q in pyq_questions[:50]
            )
            raw, _ = _call_llm(
                f"Compare these previous-year exam questions for {subject_name}. "
                f"Highlight: (1) recurring themes across years, (2) question styles & marks trends, "
                f"(3) high-priority syllabus areas to revise.\n\n{q_dump}",
                system_instruction="You analyze university exam trends objectively without claiming to predict future exams.",
                **cfg,
            )
            ai_summary = raw
            mode = "live"
        except Exception:
            mode = "demo"

    if not ai_summary:
        top_names = ", ".join(r["topic"] for r in recurring_topics[:3]) or "N/A"
        ai_summary = (
            f"Analyzed {len(pyq_questions)} historical questions for {subject_name}. "
            f"Highest-frequency syllabus areas: {top_names}."
        )

    return {
        "mode": mode,
        "total_questions": len(pyq_questions),
        "recurring_topics": recurring_topics,
        "recurring_questions": recurring_questions,
        "marks_by_topic": marks_by_topic,
        "difficulty_counts": diff_counts,
        "type_counts": type_counts,
        "summary": ai_summary,
    }


# ---------------------------------------------------------------------------
# 7. AI Sample Question Paper Generator (9 Generation Rules Enforced)
# ---------------------------------------------------------------------------

def _enforce_pattern_arithmetic(
    paper_data: dict[str, Any],
    pattern: dict[str, Any],
    answer_key: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify & normalize generated sections so question counts and marks match the pattern exactly."""
    pattern_sections = pattern.get("sections", [])
    gen_sections = paper_data.get("sections", [])
    normalized_sections: list[dict[str, Any]] = []
    new_key: dict[str, Any] = {}

    for s_idx, psec in enumerate(pattern_sections):
        sec_name = psec.get("name", f"Section {chr(65 + s_idx)}")
        needed_n = int(psec.get("num_questions", 1))
        mpq = int(psec.get("marks_per_question", 5))
        qtype = psec.get("question_type", "Descriptive")

        src_sec = gen_sections[s_idx] if s_idx < len(gen_sections) else {}
        src_qs = list(src_sec.get("questions", []))
        final_qs: list[dict[str, Any]] = []

        for q_idx in range(needed_n):
            qid = f"{chr(65 + s_idx)}{q_idx + 1}"
            if q_idx < len(src_qs):
                qobj = dict(src_qs[q_idx])
                old_id = str(qobj.get("id", qid))
            else:
                qobj = {
                    "question": f"Explain and illustrate a core concept from {sec_name} ({qtype}).",
                    "topic": "Selected Syllabus",
                    "origin": "New Question",
                }
                old_id = qid

            qobj["id"] = qid
            qobj["marks"] = mpq
            qobj.setdefault("type", qtype)
            if qobj["type"].upper() == "MCQ" and len(qobj.get("options", [])) != 4:
                qobj["options"] = ["Option A", "Option B", "Option C", "Option D"]
            if qobj.get("origin") not in {"Exact Historical", "Modified Historical", "New Question"}:
                qobj["origin"] = "New Question"
            final_qs.append(qobj)

            k_entry = dict(answer_key.get(old_id) or answer_key.get(qid) or {})
            k_entry.setdefault("model_answer", "Refer to syllabus concepts and step-by-step derivation.")
            k_entry.setdefault("marking_scheme", f"Full {mpq} marks for complete, accurate explanation.")
            if qobj["type"].upper() == "MCQ":
                k_entry["correct_index"] = max(0, min(3, int(k_entry.get("correct_index", 0))))
            new_key[qid] = k_entry

        notes = psec.get("notes", "")
        if psec.get("internal_choice") and "choice" not in notes.lower():
            notes = (notes + " (Internal choices apply as per university pattern.)").strip()

        normalized_sections.append({"name": sec_name, "notes": notes, "questions": final_qs})

    paper_data["sections"] = normalized_sections
    paper_data["disclaimer"] = DISCLAIMER_TEXT
    return paper_data, new_key


def generate_sample_paper(
    subject_name: str,
    pattern: dict[str, Any],
    selected_topics: list[str],
    pyq_questions: list[dict[str, Any]],
    config: dict[str, Any],
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Generate a sample question paper + answer key respecting all 9 generation rules."""
    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    difficulty = config.get("difficulty", "Mixed")
    repeat_pref = config.get("repeat_mode", "Include Repeated")
    custom_instr = config.get("instructions", "")
    total_marks = int(pattern.get("total_marks", 60))

    if status["is_live"]:
        try:
            pyq_sample = [
                {
                    "question": q["question_text"],
                    "marks": q["marks"],
                    "topic": q.get("topic_label", ""),
                    "frequency": q.get("frequency_tag", "Standard"),
                }
                for q in pyq_questions[:25]
            ]
            prompt = (
                f"Generate a university-style sample question paper and complete answer key for {subject_name}.\n"
                f"STRICT GENERATION RULES:\n"
                f"1. Strictly follow this exact pattern schema (sections, question counts, marks per question, total_marks={total_marks}):\n"
                f"{json.dumps(pattern.get('sections', []), indent=2)}\n"
                f"2. Respect internal choices and exam instructions: {pattern.get('instructions', '')}\n"
                f"3. Stay strictly within these selected syllabus topics: {', '.join(selected_topics) or 'Full subject syllabus'}.\n"
                f"4. Requested difficulty: {difficulty}.\n"
                f"5. Repeated questions preference: {repeat_pref}.\n"
                f"6. Student custom instructions: {custom_instr or 'None'}.\n"
                f"7. Avoid repeating the same question inside the paper.\n"
                f"8. Tag every question's 'origin' as exactly one of: 'Exact Historical', 'Modified Historical', 'New Question'.\n"
                f"9. Never claim this paper predicts the actual exam.\n\n"
                f"Reference Previous-Year Questions:\n{json.dumps(pyq_sample, indent=2)}\n\n"
                f"Return JSON:\n"
                f"{{\n"
                f"  \"instructions\": \"...\",\n"
                f"  \"sections\": [\n"
                f"    {{\"name\": \"...\", \"notes\": \"...\", \"questions\": [\n"
                f"      {{\"id\": \"A1\", \"type\": \"MCQ\", \"marks\": 2, \"topic\": \"...\", \"origin\": \"New Question\", "
                f"\"question\": \"...\", \"options\": [\"...\",\"...\",\"...\",\"...\"]}}\n"
                f"    ]}}\n"
                f"  ],\n"
                f"  \"answer_key\": {{\n"
                f"    \"A1\": {{\"correct_index\": 0, \"model_answer\": \"...\", \"marking_scheme\": \"...\"}}\n"
                f"  }}\n"
                f"}}"
            )
            raw, used = _call_llm(
                prompt,
                system_instruction="You are SYNAPSE Exam Studio. Follow pattern arithmetic and syllabus constraints strictly.",
                expect_json=True,
                **cfg,
            )
            parsed = _extract_json_block(raw)
            paper_data = {
                "instructions": parsed.get("instructions", pattern.get("instructions", "")),
                "sections": parsed.get("sections", []),
            }
            answer_key = parsed.get("answer_key", {})
            paper_data, answer_key = _enforce_pattern_arithmetic(paper_data, pattern, answer_key)
            return {"mode": "live", "provider": used["provider"], "paper": paper_data, "answer_key": answer_key}
        except Exception as exc:
            paper_data, answer_key = _demo_sample_paper(subject_name, pattern, selected_topics, pyq_questions, config)
            return {
                "mode": "demo",
                "provider": "demo",
                "error": f"Live AI generation failed ({exc}). Generated using Demo Mode pattern engine.",
                "paper": paper_data,
                "answer_key": answer_key,
            }

    paper_data, answer_key = _demo_sample_paper(subject_name, pattern, selected_topics, pyq_questions, config)
    return {"mode": "demo", "provider": "demo", "paper": paper_data, "answer_key": answer_key}


def _demo_sample_paper(
    subject_name: str,
    pattern: dict[str, Any],
    selected_topics: list[str],
    pyq_questions: list[dict[str, Any]],
    config: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    topics = selected_topics or [f"{subject_name} Core Concepts"]
    difficulty = config.get("difficulty", "Mixed")
    repeat_mode = config.get("repeat_mode", "Include Repeated")

    # Filter PYQs according to repeat preference & selected topics
    eligible_pyqs = [
        q
        for q in pyq_questions
        if (not selected_topics or not q.get("topic_label") or q.get("topic_label") in selected_topics)
        and (repeat_mode != "Exclude Frequently Repeated" or q.get("frequency_tag") != "Frequently Repeated")
    ]
    used_texts: set[str] = set()
    pyq_iter_idx = 0
    topic_idx = 0

    sections_out: list[dict[str, Any]] = []
    answer_key: dict[str, Any] = {}

    for s_idx, psec in enumerate(pattern.get("sections", [])):
        sec_name = psec.get("name", f"Section {chr(65 + s_idx)}")
        nq = int(psec.get("num_questions", 2))
        mpq = int(psec.get("marks_per_question", 5))
        qtype = psec.get("question_type", "Descriptive")
        qs: list[dict[str, Any]] = []

        for q_idx in range(nq):
            qid = f"{chr(65 + s_idx)}{q_idx + 1}"
            topic = topics[topic_idx % len(topics)]
            topic_idx += 1

            # Decide origin
            q_item: dict[str, Any] | None = None
            while pyq_iter_idx < len(eligible_pyqs):
                cand = eligible_pyqs[pyq_iter_idx]
                pyq_iter_idx += 1
                if cand["question_text"] not in used_texts and (
                    qtype.upper() != "MCQ" or cand.get("question_type", "").upper() == "MCQ"
                ):
                    used_texts.add(cand["question_text"])
                    is_exact = (q_idx % 2 == 0)
                    q_text = (
                        cand["question_text"]
                        if is_exact
                        else f"Analyze and justify with a new example: {cand['question_text']}"
                    )
                    q_item = {
                        "id": qid,
                        "type": qtype,
                        "marks": mpq,
                        "topic": cand.get("topic_label") or topic,
                        "origin": "Exact Historical" if is_exact else "Modified Historical",
                        "question": q_text,
                    }
                    break

            if q_item is None:
                if qtype.upper() == "MCQ":
                    q_item = {
                        "id": qid,
                        "type": "MCQ",
                        "marks": mpq,
                        "topic": topic,
                        "origin": "New Question",
                        "question": f"[{difficulty}] Which statement accurately describes a key property of {topic}?",
                        "options": [
                            f"{topic} relies on clearly defined invariants and boundary checks.",
                            f"{topic} operates without any structural constraints.",
                            f"{topic} cannot be analyzed for correctness or efficiency.",
                            "None of the above apply.",
                        ],
                    }
                    answer_key[qid] = {
                        "correct_index": 0,
                        "model_answer": f"{topic} relies on clearly defined invariants and boundary checks.",
                        "marking_scheme": f"{mpq} marks for selecting option A.",
                    }
                else:
                    verb = "Derive and evaluate" if mpq >= 8 else "Define and illustrate"
                    q_item = {
                        "id": qid,
                        "type": qtype,
                        "marks": mpq,
                        "topic": topic,
                        "origin": "New Question",
                        "question": f"[{difficulty}] {verb} the core principles of {topic} with a worked example.",
                    }
            if qid not in answer_key:
                answer_key[qid] = {
                    "model_answer": f"1. Core definition of {q_item['topic']}. 2. Formal step/formula. 3. Concrete worked example and edge case.",
                    "marking_scheme": f"Definition ({max(1, mpq // 4)}m), Derivation/Steps ({max(1, mpq // 2)}m), Example ({max(1, mpq - mpq // 4 - mpq // 2)}m).",
                }
            qs.append(q_item)

        sections_out.append({"name": sec_name, "notes": psec.get("notes", ""), "questions": qs})

    paper = {
        "instructions": pattern.get("instructions") or config.get("instructions") or "Attempt all sections as instructed.",
        "sections": sections_out,
        "disclaimer": DISCLAIMER_TEXT,
    }
    return _enforce_pattern_arithmetic(paper, pattern, answer_key)


# ---------------------------------------------------------------------------
# 8. Descriptive Mock Answer Evaluation
# ---------------------------------------------------------------------------

def evaluate_descriptive_answer(
    question: str,
    model_answer: str,
    marking_scheme: str,
    max_marks: float,
    student_answer: str,
    ai_cfg: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not (student_answer or "").strip():
        return {"suggested_marks": 0.0, "feedback": "No answer submitted.", "mode": "local"}

    cfg = ai_cfg or {}
    status = get_ai_status(**cfg)
    if status["is_live"]:
        try:
            prompt = (
                f"Evaluate this student answer fairly against the model answer and marking scheme.\n"
                f"Question: {question}\n"
                f"Max Marks: {max_marks}\n"
                f"Model Answer: {model_answer}\n"
                f"Marking Scheme: {marking_scheme}\n"
                f"Student Answer: {student_answer}\n\n"
                f"Return JSON: {{\"suggested_marks\": 0.0, \"feedback\": \"...\"}}"
            )
            raw, _ = _call_llm(
                prompt,
                system_instruction="You are a fair university examiner providing constructive grading suggestions.",
                expect_json=True,
                **cfg,
            )
            parsed = _extract_json_block(raw)
            suggested = max(0.0, min(float(max_marks), float(parsed.get("suggested_marks", 0.0))))
            return {
                "suggested_marks": round(suggested, 1),
                "feedback": parsed.get("feedback", "Evaluated against marking scheme."),
                "mode": "live",
            }
        except Exception:
            pass

    # Local keyword-overlap rubric suggestion (transparent, never overrides manual grading)
    ref_words = set(re.findall(r"[a-z]{4,}", (model_answer + " " + question).lower()))
    ans_words = set(re.findall(r"[a-z]{4,}", student_answer.lower()))
    overlap = len(ref_words & ans_words) / max(1, min(len(ref_words), 12))
    length_factor = min(1.0, len(student_answer.split()) / 25.0)
    ratio = min(0.95, 0.55 * overlap + 0.45 * length_factor)
    suggested = round(max_marks * ratio * 2) / 2.0
    return {
        "suggested_marks": min(float(max_marks), suggested),
        "feedback": (
            f"Suggested rubric estimate based on concept coverage ({int(ratio * 100)}%). "
            "Review against the model answer and adjust marks manually if needed."
        ),
        "mode": "demo",
    }
