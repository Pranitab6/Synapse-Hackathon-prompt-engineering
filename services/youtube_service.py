"""YouTube URL parsing and multi-language transcript extraction for SYNAPSE."""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, urlparse
from urllib.request import urlopen


YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
ENGLISH_LANG_CODES = ["en", "en-US", "en-GB", "en-IN", "en-AU", "en-CA", "en-NZ"]


def extract_youtube_video_id(url: str) -> str | None:
    """Extract an 11-character YouTube video ID from watch, share, shorts, or embed URLs."""
    raw = (url or "").strip()
    if not raw:
        return None
    if YOUTUBE_ID_RE.match(raw):
        return raw

    parsed = urlparse(raw)
    host = (parsed.netloc or "").lower()
    path = parsed.path or ""

    if "youtu.be" in host:
        vid = path.lstrip("/").split("/")[0]
        return vid if YOUTUBE_ID_RE.match(vid) else None

    if "youtube.com" in host or "youtube-nocookie.com" in host:
        if path == "/watch":
            vid = parse_qs(parsed.query).get("v", [""])[0]
            return vid if YOUTUBE_ID_RE.match(vid) else None
        for prefix in ("/embed/", "/shorts/", "/live/", "/v/"):
            if path.startswith(prefix):
                vid = path[len(prefix) :].split("/")[0]
                return vid if YOUTUBE_ID_RE.match(vid) else None
    return None


def _format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    mins, secs = divmod(total, 60)
    hrs, mins = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def _snippets_to_entries(fetched: object) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for snip in fetched:  # type: ignore[attr-defined]
        if isinstance(snip, dict):
            entries.append({"text": snip.get("text", ""), "start": snip.get("start", 0.0)})
        else:
            entries.append({"text": getattr(snip, "text", ""), "start": getattr(snip, "start", 0.0)})
    return entries


def _fetch_oembed_title(video_id: str) -> str:
    """Best-effort fetch of YouTube video title via public oEmbed endpoint."""
    try:
        oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        with urlopen(oembed_url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return (data.get("title") or "").strip()
    except Exception:
        return ""


def _format_entries_with_timestamps(entries: list[dict[str, object]]) -> str:
    chunks: list[str] = []
    current_bucket: list[str] = []
    bucket_start = 0.0
    for item in entries:
        start = float(item.get("start", 0.0))  # type: ignore[arg-type]
        txt = str(item.get("text") or "").replace("\n", " ").strip()
        if not txt:
            continue
        if not current_bucket:
            bucket_start = start
        current_bucket.append(txt)
        if start - bucket_start >= 45.0 or len(current_bucket) >= 10:
            chunks.append(f"[Timestamp {_format_timestamp(bucket_start)}]\n" + " ".join(current_bucket))
            current_bucket = []
    if current_bucket:
        chunks.append(f"[Timestamp {_format_timestamp(bucket_start)}]\n" + " ".join(current_bucket))
    return "\n\n".join(chunks).strip()


def fetch_youtube_transcript(url: str, ai_cfg: dict[str, str] | None = None) -> tuple[bool, str, str, str]:
    """Fetch transcript in English (using English captions, YouTube translation, any-language fallback + AI translation, or Gemini video URL).

    Returns (success, video_id, transcript_text, status_message).
    """
    video_id = extract_youtube_video_id(url)
    if not video_id:
        return False, "", "", "Invalid YouTube URL. Please enter a valid watch, youtu.be, or shorts URL."

    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        return False, video_id, "", "youtube-transcript-api is not installed."

    entries: list[dict[str, object]] = []
    source_lang = "en"
    translated_via = ""
    last_err = ""

    try:
        api = YouTubeTranscriptApi()
        if hasattr(api, "list"):
            t_list = api.list(video_id)
            chosen_transcript = None

            # 1. Try English captions first (manual or auto-generated)
            try:
                chosen_transcript = t_list.find_transcript(ENGLISH_LANG_CODES)
                source_lang = getattr(chosen_transcript, "language_code", "en")
                entries = _snippets_to_entries(chosen_transcript.fetch())
            except Exception:
                chosen_transcript = None

            # 2. Fallback: pick ANY available language transcript (manual first, then auto-generated)
            if not entries:
                all_transcripts = list(t_list)
                manual = [t for t in all_transcripts if not getattr(t, "is_generated", True)]
                ordered = manual + [t for t in all_transcripts if t not in manual]
                for cand in ordered:
                    cand_lang = getattr(cand, "language_code", "unknown")
                    # Try YouTube's built-in translation to English first
                    if getattr(cand, "is_translatable", False):
                        try:
                            entries = _snippets_to_entries(cand.translate("en").fetch())
                            if entries:
                                source_lang = cand_lang
                                translated_via = "youtube"
                                break
                        except Exception:
                            pass
                    # Otherwise fetch in the video's original language
                    try:
                        entries = _snippets_to_entries(cand.fetch())
                        if entries:
                            source_lang = cand_lang
                            break
                    except Exception:
                        continue
        elif hasattr(YouTubeTranscriptApi, "get_transcript"):
            entries = _snippets_to_entries(YouTubeTranscriptApi.get_transcript(video_id))
    except Exception as exc:
        last_err = str(exc)

    if entries:
        full_text = _format_entries_with_timestamps(entries)
        # If non-English captions couldn't be translated by YouTube, translate cleanly to English via AI
        if not source_lang.lower().startswith("en") and translated_via != "youtube":
            try:
                from services import ai_service

                ok_tr, eng_text = ai_service.translate_text_to_english(full_text, source_lang, ai_cfg=ai_cfg)
                if ok_tr and eng_text.strip():
                    return (
                        True,
                        video_id,
                        eng_text.strip(),
                        f"Fetched '{source_lang}' captions for '{video_id}' and translated them to English ({len(entries)} segments).",
                    )
            except Exception:
                pass
            return (
                True,
                video_id,
                full_text,
                f"Fetched '{source_lang}' captions for '{video_id}' ({len(entries)} segments). Notes & quizzes will generate in English.",
            )

        msg = (
            f"Fetched '{source_lang}' captions and translated to English for '{video_id}' ({len(entries)} segments)."
            if translated_via == "youtube"
            else f"Fetched English transcript for '{video_id}' ({len(entries)} segments)."
        )
        return True, video_id, full_text, msg

    # 3. Final fallback when captions are completely disabled: try Gemini direct YouTube URL understanding
    try:
        from services import ai_service

        ok_ai, ai_summary = ai_service.summarize_youtube_url_in_english(
            f"https://www.youtube.com/watch?v={video_id}",
            video_title=_fetch_oembed_title(video_id),
            ai_cfg=ai_cfg,
        )
        if ok_ai and ai_summary.strip():
            return (
                True,
                video_id,
                ai_summary.strip(),
                f"No captions were available on YouTube; generated English lecture summary directly via AI for '{video_id}'.",
            )
    except Exception:
        pass

    reason = f" ({last_err})" if last_err else ""
    return (
        False,
        video_id,
        "",
        f"No captions are enabled on this YouTube video{reason}. You can still paste a quick summary or transcript in the box below.",
    )
