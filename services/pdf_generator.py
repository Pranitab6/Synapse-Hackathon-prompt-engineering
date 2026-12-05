"""ReportLab PDF generation for sample question papers, answer keys, and study notes."""

from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


LAVENDER_DARK = colors.HexColor("#5B4E96")
LAVENDER_LIGHT = colors.HexColor("#EFEAF8")
MINT_LIGHT = colors.HexColor("#E7F4ED")
TEXT_DARK = colors.HexColor("#2E2A3B")
MUTED_GRAY = colors.HexColor("#6B667A")
BORDER_COLOR = colors.HexColor("#D5CEE8")


def _safe_text(text: Any) -> str:
    """Escape XML special characters and preserve line breaks for ReportLab Paragraph."""
    raw = str(text or "")
    escaped = escape(raw)
    return escaped.replace("\n", "<br/>")


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "SynapseTitle",
            parent=base["Title"],
            fontSize=18,
            leading=22,
            textColor=LAVENDER_DARK,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "SynapseSubtitle",
            parent=base["Normal"],
            fontSize=10.5,
            leading=14,
            textColor=MUTED_GRAY,
            spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "SynapseH2",
            parent=base["Heading2"],
            fontSize=13,
            leading=16,
            textColor=LAVENDER_DARK,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "SynapseBody",
            parent=base["Normal"],
            fontSize=10.5,
            leading=14.5,
            textColor=TEXT_DARK,
            spaceAfter=5,
        ),
        "meta": ParagraphStyle(
            "SynapseMeta",
            parent=base["Normal"],
            fontSize=9,
            leading=12,
            textColor=MUTED_GRAY,
            spaceAfter=4,
        ),
        "disclaimer": ParagraphStyle(
            "SynapseDisclaimer",
            parent=base["Normal"],
            fontSize=8.5,
            leading=11.5,
            textColor=MUTED_GRAY,
            backColor=LAVENDER_LIGHT,
            borderPadding=6,
            spaceAfter=8,
        ),
    }


def generate_sample_paper_pdf(
    paper_meta: dict[str, Any],
    paper_data: dict[str, Any],
    answer_key: dict[str, Any] | None = None,
    include_answers: bool = False,
) -> bytes:
    """Render a sample question paper (and optional answer key) as printable PDF bytes."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=str(paper_meta.get("title", "SYNAPSE Sample Paper")),
    )
    styles = _build_styles()
    story: list[Any] = []

    title = paper_meta.get("title", "Sample Question Paper")
    subject = paper_meta.get("subject_name", "Subject")
    semester = paper_meta.get("semester", "")
    total_marks = paper_meta.get("total_marks", 0)
    duration = paper_meta.get("duration_minutes", 0)
    difficulty = paper_meta.get("difficulty", "Mixed")

    story.append(Paragraph(f"SYNAPSE — {_safe_text(title)}", styles["title"]))
    meta_parts = [f"Subject: {subject}", f"Total Marks: {total_marks}", f"Duration: {duration} mins", f"Difficulty: {difficulty}"]
    if semester:
        meta_parts.insert(1, f"Semester: {semester}")
    story.append(Paragraph(_safe_text("  |  ".join(meta_parts)), styles["subtitle"]))

    disclaimer = paper_data.get(
        "disclaimer",
        "Practice paper for revision only. Generated papers do not predict actual examination questions.",
    )
    story.append(Paragraph(_safe_text(disclaimer), styles["disclaimer"]))

    instructions = paper_data.get("instructions") or ""
    if instructions:
        story.append(Paragraph(f"<b>General Instructions:</b> {_safe_text(instructions)}", styles["body"]))
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER_COLOR, spaceBefore=4, spaceAfter=10))

    for sec in paper_data.get("sections", []):
        sec_name = sec.get("name", "Section")
        sec_note = sec.get("notes", "")
        story.append(Paragraph(_safe_text(sec_name), styles["h2"]))
        if sec_note:
            story.append(Paragraph(_safe_text(sec_note), styles["meta"]))

        for idx, q in enumerate(sec.get("questions", []), start=1):
            qid = q.get("id", f"Q{idx}")
            marks = q.get("marks", 0)
            qtype = q.get("type", "")
            origin = q.get("origin", "")
            topic = q.get("topic", "")
            qtext = q.get("question", "")
            header_line = f"<b>{escape(str(qid))}.</b> {_safe_text(qtext)} <i>[{marks} Marks]</i>"
            story.append(Paragraph(header_line, styles["body"]))

            tags = [t for t in [qtype, topic, origin] if t]
            if tags:
                story.append(Paragraph(_safe_text(" • ".join(tags)), styles["meta"]))

            options = q.get("options") or []
            if options:
                labels = ["A", "B", "C", "D", "E"]
                for opt_i, opt in enumerate(options):
                    lbl = labels[opt_i] if opt_i < len(labels) else str(opt_i + 1)
                    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;({lbl}) {_safe_text(opt)}", styles["body"]))
            story.append(Spacer(1, 4))

    if include_answers and answer_key:
        story.append(Spacer(1, 12))
        story.append(HRFlowable(width="100%", thickness=1.2, color=LAVENDER_DARK, spaceBefore=6, spaceAfter=8))
        story.append(Paragraph("Answer Key & Marking Scheme", styles["title"]))

        rows = [["Q.ID", "Model Answer / Correct Option", "Marking Scheme"]]
        for sec in paper_data.get("sections", []):
            for q in sec.get("questions", []):
                qid = str(q.get("id", ""))
                ans_obj = answer_key.get(qid, {})
                model_ans = ans_obj.get("model_answer", "")
                if "correct_index" in ans_obj and q.get("options"):
                    ci = int(ans_obj["correct_index"])
                    opts = q["options"]
                    if 0 <= ci < len(opts):
                        lbl = ["A", "B", "C", "D"][ci] if ci < 4 else str(ci + 1)
                        model_ans = f"({lbl}) {opts[ci]}" + (f" — {model_ans}" if model_ans else "")
                scheme = ans_obj.get("marking_scheme", f"{q.get('marks', '')} marks")
                rows.append([
                    Paragraph(_safe_text(qid), styles["body"]),
                    Paragraph(_safe_text(model_ans), styles["body"]),
                    Paragraph(_safe_text(scheme), styles["meta"]),
                ])

        table = Table(rows, colWidths=[1.8 * cm, 9.2 * cm, 6.0 * cm], repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LAVENDER_LIGHT),
                    ("TEXTCOLOR", (0, 0), (-1, 0), LAVENDER_DARK),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(table)

    doc.build(story)
    return buf.getvalue()


def generate_notes_pdf(title: str, subject_name: str, content_md: str) -> bytes:
    """Export structured Markdown study notes to a clean PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=title,
    )
    styles = _build_styles()
    story: list[Any] = [
        Paragraph(_safe_text(title), styles["title"]),
        Paragraph(_safe_text(f"Subject: {subject_name}  |  Exported from SYNAPSE"), styles["subtitle"]),
        HRFlowable(width="100%", thickness=1, color=BORDER_COLOR, spaceBefore=2, spaceAfter=10),
    ]

    for raw_line in (content_md or "").splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 5))
            continue
        if line.startswith("### "):
            story.append(Paragraph(f"<b>{_safe_text(line[4:])}</b>", styles["body"]))
        elif line.startswith("## ") or line.startswith("# "):
            clean = re.sub(r"^#+\s*", "", line)
            story.append(Paragraph(_safe_text(clean), styles["h2"]))
        elif line.startswith("- ") or line.startswith("* "):
            story.append(Paragraph(f"• {_safe_text(line[2:])}", styles["body"]))
        elif line.startswith("> "):
            story.append(Paragraph(_safe_text(line[2:]), styles["disclaimer"]))
        else:
            # Strip basic markdown bold/code markers gently for readable PDF prose
            cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
            cleaned = cleaned.replace("`", "")
            story.append(Paragraph(_safe_text(cleaned), styles["body"]))

    doc.build(story)
    return buf.getvalue()
