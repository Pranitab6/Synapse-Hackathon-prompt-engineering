"""File validation, safe storage, document text extraction, and image OCR."""

from __future__ import annotations

import io
import os
import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image
from pypdf import PdfReader
from docx import Document as DocxDocument
from pptx import Presentation

from config import MAX_UPLOAD_BYTES, MAX_UPLOAD_MB, UPLOADS_DIR, ensure_directories

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None


@dataclass
class ExtractionResult:
    """Result of saving and extracting text from an uploaded file."""

    file_path: str
    file_size_bytes: int
    file_ext: str
    extracted_text: str
    status: str  # "ok", "partial", "needs_ocr", "unsupported_legacy"
    message: str
    page_count: int = 0


def sanitize_filename(filename: str) -> str:
    """Strip unsafe path characters from a filename."""
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or f"upload_{uuid.uuid4().hex[:8]}"


def validate_uploaded_file(
    filename: str,
    file_bytes: bytes,
    allowed_extensions: Iterable[str],
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> tuple[bool, str, str]:
    """Validate file extension and size. Returns (is_valid, ext, error_msg)."""
    ext = Path(filename).suffix.lower().lstrip(".")
    allowed = {e.lower().lstrip(".") for e in allowed_extensions}
    if not ext or ext not in allowed:
        return (
            False,
            ext,
            f"Unsupported file type '.{ext}'. Allowed formats: {', '.join(sorted(allowed))}.",
        )
    if not file_bytes:
        return False, ext, "The uploaded file is empty."
    if len(file_bytes) > max_bytes:
        return (
            False,
            ext,
            f"File size ({len(file_bytes) / (1024 * 1024):.1f} MB) exceeds the {MAX_UPLOAD_MB} MB limit.",
        )
    return True, ext, ""


def save_uploaded_bytes(filename: str, file_bytes: bytes, category: str = "resources") -> Path:
    """Persist uploaded file safely under uploads/<category>/ with a unique prefix."""
    ensure_directories()
    safe_cat = re.sub(r"[^a-zA-Z0-9_-]", "", category) or "resources"
    dest_dir = UPLOADS_DIR / safe_cat
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:10]}_{sanitize_filename(filename)}"
    dest = dest_dir / safe_name
    dest.write_bytes(file_bytes)
    return dest


def is_tesseract_available() -> tuple[bool, str]:
    """Check if pytesseract and the Tesseract OCR binary are available."""
    if pytesseract is None:
        return False, "pytesseract library is not installed."
    env_cmd = os.getenv("TESSERACT_CMD", "").strip()
    if env_cmd and Path(env_cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = env_cmd
        return True, env_cmd
    found = shutil.which("tesseract")
    if found:
        return True, found
    win_default = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if win_default.exists():
        pytesseract.pytesseract.tesseract_cmd = str(win_default)
        return True, str(win_default)
    return False, "Tesseract OCR executable not found on PATH or TESSERACT_CMD."


def extract_pdf_text(file_bytes: bytes) -> tuple[str, int, str]:
    """Extract text page-by-page from a PDF, preserving [Page N] markers."""
    reader = PdfReader(io.BytesIO(file_bytes))
    pages_text: list[str] = []
    empty_pages = 0
    for idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages_text.append(f"[Page {idx}]\n{txt}")
        else:
            empty_pages += 1
    combined = "\n\n".join(pages_text).strip()
    total_pages = len(reader.pages)
    if not combined:
        return "", total_pages, "No selectable text found (this PDF appears to be scanned)."
    if empty_pages > 0:
        return (
            combined,
            total_pages,
            f"Extracted text from {total_pages - empty_pages}/{total_pages} pages ({empty_pages} pages had no selectable text).",
        )
    return combined, total_pages, f"Successfully extracted text from {total_pages} pages."


def extract_docx_text(file_bytes: bytes) -> tuple[str, int, str]:
    """Extract paragraphs and table text from a .docx file."""
    doc = DocxDocument(io.BytesIO(file_bytes))
    sections: list[str] = []
    para_idx = 0
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt:
            para_idx += 1
            if p.style and p.style.name and p.style.name.startswith("Heading"):
                sections.append(f"[Section: {txt}]")
            else:
                sections.append(txt)
    for t_idx, table in enumerate(doc.tables, start=1):
        rows_txt = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            sections.append(f"[Table {t_idx}]\n" + "\n".join(rows_txt))
    combined = "\n\n".join(sections).strip()
    if not combined:
        return "", 0, "The DOCX document contains no readable text."
    return combined, len(doc.paragraphs), f"Extracted {para_idx} paragraphs and {len(doc.tables)} tables."


def extract_pptx_text(file_bytes: bytes) -> tuple[str, int, str]:
    """Extract slide titles, body text, tables, and speaker notes from a .pptx deck."""
    prs = Presentation(io.BytesIO(file_bytes))
    slides_out: list[str] = []
    for s_idx, slide in enumerate(prs.slides, start=1):
        parts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                txt = "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
                if txt:
                    parts.append(txt)
            if shape.has_table:
                for row in shape.table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        parts.append(" | ".join(cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"[Speaker Notes]: {notes}")
        if parts:
            slides_out.append(f"[Slide {s_idx}]\n" + "\n".join(parts))
    combined = "\n\n".join(slides_out).strip()
    total = len(prs.slides)
    if not combined:
        return "", total, "No text found in presentation slides."
    return combined, total, f"Extracted text from {len(slides_out)}/{total} slides."


def extract_image_text(file_bytes: bytes) -> tuple[str, str, str]:
    """Validate image via Pillow and run Tesseract OCR if installed."""
    img = Image.open(io.BytesIO(file_bytes))
    img.verify()
    img = Image.open(io.BytesIO(file_bytes))
    width, height = img.size

    ok_tess, tess_info = is_tesseract_available()
    if not ok_tess:
        return (
            "",
            "needs_ocr",
            f"Image verified ({width}x{height}). Local OCR unavailable ({tess_info}). "
            "You can use AI Vision extraction if an AI API key is configured, or paste/edit the text manually.",
        )
    text = pytesseract.image_to_string(img).strip()
    if not text:
        return "", "partial", f"Image verified ({width}x{height}), but Tesseract OCR detected no readable text."
    return text, "ok", f"Extracted text via Tesseract OCR from {width}x{height} image."


def _extract_legacy_binary_strings(file_bytes: bytes, label: str) -> tuple[str, str, str]:
    """Best-effort ASCII/UTF-16 readable text extraction for legacy .doc/.ppt binary files."""
    ascii_runs = re.findall(rb"[A-Za-z0-9 ,.;:!?()\-/'\"\n\r]{12,}", file_bytes)
    decoded = "\n".join(r.decode("latin-1", errors="ignore").strip() for r in ascii_runs)
    # Filter obvious metadata noise
    lines = [ln.strip() for ln in decoded.splitlines() if len(ln.strip()) > 15 and not ln.strip().startswith("Root Entry")]
    text = "\n".join(lines[:400]).strip()
    if text:
        return (
            text,
            "partial",
            f"Legacy .{label} binary format detected: best-effort text extracted. "
            f"For full fidelity, convert .{label} to .{label}x or PDF.",
        )
    return (
        "",
        "unsupported_legacy",
        f"Legacy binary .{label} format could not be cleanly parsed without conversion. "
        f"Please save as .{label}x or PDF and re-upload.",
    )


def process_and_save_upload(
    filename: str,
    file_bytes: bytes,
    allowed_extensions: Iterable[str],
    category: str = "resources",
) -> ExtractionResult:
    """Validate, store to uploads/, and extract text according to file type."""
    valid, ext, err = validate_uploaded_file(filename, file_bytes, allowed_extensions)
    if not valid:
        raise ValueError(err)

    saved_path = save_uploaded_bytes(filename, file_bytes, category=category)
    size = len(file_bytes)

    try:
        if ext == "pdf":
            text, pages, msg = extract_pdf_text(file_bytes)
            status = "ok" if text else "needs_ocr"
            return ExtractionResult(str(saved_path), size, ext, text, status, msg, page_count=pages)
        if ext == "docx":
            text, count, msg = extract_docx_text(file_bytes)
            status = "ok" if text else "partial"
            return ExtractionResult(str(saved_path), size, ext, text, status, msg, page_count=count)
        if ext == "pptx":
            text, slides, msg = extract_pptx_text(file_bytes)
            status = "ok" if text else "partial"
            return ExtractionResult(str(saved_path), size, ext, text, status, msg, page_count=slides)
        if ext in {"doc", "ppt"}:
            text, status, msg = _extract_legacy_binary_strings(file_bytes, ext)
            return ExtractionResult(str(saved_path), size, ext, text, status, msg)
        if ext in {"png", "jpg", "jpeg", "webp", "bmp", "tiff"}:
            text, status, msg = extract_image_text(file_bytes)
            return ExtractionResult(str(saved_path), size, ext, text, status, msg, page_count=1)
        raise ValueError(f"Unhandled extension: .{ext}")
    except Exception as exc:
        return ExtractionResult(
            str(saved_path),
            size,
            ext,
            "",
            "partial",
            f"File saved, but text extraction encountered an error: {exc}",
        )
