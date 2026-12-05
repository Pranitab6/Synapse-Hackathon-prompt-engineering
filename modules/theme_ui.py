"""Centralized 4-theme design system, CSS variables, Lucide icons, and reusable UI components."""

from __future__ import annotations

import html
import urllib.parse
from typing import Any

import streamlit as st

from config import BASE_DIR, DEFAULT_THEME_NAME, NAV_PAGES, THEMES


# ---------------------------------------------------------------------------
# Lucide Line Icon Paths (24x24 viewBox, stroke-width 2)
# ---------------------------------------------------------------------------

_LUCIDE_PATHS: dict[str, str] = {
    "layout-dashboard": (
        '<rect width="7" height="9" x="3" y="3" rx="2"/>'
        '<rect width="7" height="5" x="14" y="3" rx="2"/>'
        '<rect width="7" height="9" x="14" y="12" rx="2"/>'
        '<rect width="7" height="5" x="3" y="16" rx="2"/>'
    ),
    "timer": (
        '<line x1="10" x2="14" y1="2" y2="2"/>'
        '<line x1="12" x2="15" y1="14" y2="11"/>'
        '<circle cx="12" cy="14" r="8"/>'
    ),
    "book-open": (
        '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/>'
        '<path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>'
    ),
    "sparkles": (
        '<path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/>'
    ),
    "graduation-cap": (
        '<path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z"/>'
        '<path d="M22 10v6"/>'
        '<path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5"/>'
    ),
    "brain": (
        '<path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z"/>'
        '<path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.77 4 4 0 0 1-.556 6.588A4 4 0 1 1 12 18Z"/>'
        '<path d="M15 13a4.5 4.5 0 0 1-3-4 4.5 4.5 0 0 1-3 4"/>'
    ),
    "settings": (
        '<circle cx="12" cy="12" r="3"/>'
        '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>'
    ),
    "flame": (
        '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 '
        '.5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>'
    ),
    "calendar": (
        '<rect width="18" height="18" x="3" y="4" rx="2"/>'
        '<line x1="16" x2="16" y1="2" y2="6"/>'
        '<line x1="8" x2="8" y1="2" y2="6"/>'
        '<line x1="3" x2="21" y1="10" y2="10"/>'
    ),
    "layers": (
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
        '<polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/>'
    ),
    "check-circle": (
        '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>'
        '<polyline points="22 4 12 14.01 9 11.01"/>'
    ),
    "zap": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "palette": (
        '<circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/>'
        '<circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/>'
        '<circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/>'
        '<circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/>'
        '<path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>'
    ),
}

NAV_ICONS: dict[str, str] = {
    "Dashboard": "layout-dashboard",
    "Study Timer": "timer",
    "Subjects & Syllabus": "book-open",
    "AI Study Assistant": "sparkles",
    "Exam Preparation Studio": "graduation-cap",
    "Study Techniques": "brain",
    "Settings": "settings",
}


def get_active_theme_name(settings: dict[str, str] | None = None) -> str:
    """Resolve active theme name, defaulting to Playful Modern."""
    if settings is not None:
        cand = settings.get("theme_preset", DEFAULT_THEME_NAME)
    else:
        cand = st.session_state.get("_syn_theme_name", DEFAULT_THEME_NAME)
    return cand if cand in THEMES else DEFAULT_THEME_NAME


def get_active_theme(settings: dict[str, str] | None = None) -> dict[str, Any]:
    """Return full token dictionary for the active theme."""
    return THEMES[get_active_theme_name(settings)]


def get_theme_chart_colors(settings: dict[str, str] | None = None) -> list[str]:
    """Return theme-aligned chart palette colors."""
    return list(get_active_theme(settings)["chart_colors"])


def lucide_svg(name: str, size: int = 18, color: str = "currentColor") -> str:
    """Return an inline Lucide-style SVG icon string."""
    paths = _LUCIDE_PATHS.get(name, _LUCIDE_PATHS["sparkles"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" style="display:inline-block;vertical-align:middle;">'
        f"{paths}</svg>"
    )


def _nav_icon_css(nav_order: list[str]) -> str:
    """Generate CSS ::before rules giving each sidebar nav item a crisp Lucide line icon."""
    rules: list[str] = []
    for idx, page in enumerate(nav_order, start=1):
        icon_key = NAV_ICONS.get(page, "sparkles")
        paths = _LUCIDE_PATHS.get(icon_key, _LUCIDE_PATHS["sparkles"])
        svg_raw = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" '
            'fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f"{paths}</svg>"
        )
        encoded = urllib.parse.quote(svg_raw, safe="")
        data_uri = f"url(\"data:image/svg+xml,{encoded}\")"
        rules.append(
            f'[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type({idx}) > div:last-child::before {{'
            f'content: ""; display: inline-block; width: 17px; height: 17px; margin-right: 0.55rem; '
            f'vertical-align: -3px; background-color: currentColor; '
            f'-webkit-mask-image: {data_uri}; mask-image: {data_uri}; '
            f'-webkit-mask-size: contain; mask-size: contain; '
            f'-webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;'
            f'}}'
        )
    return "\n    ".join(rules)


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    """Convert a #RRGGBB hex string into an rgba(...) CSS color."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        return f"rgba(255, 255, 255, {alpha:.2f})"
    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


_hex_to_rgba = hex_to_rgba


def apply_active_theme(settings: dict[str, str]) -> dict[str, Any]:
    """Inject complete CSS variables and component styles for the selected independent theme."""
    t = get_active_theme(settings)
    st.session_state["_syn_theme_name"] = t["name"]
    nav_icon_rules = _nav_icon_css(NAV_PAGES)

    active_nav_bg = t["elevated"] if t["is_dark_base"] else t["card"]
    hover_nav_bg = t["elevated"] if t["is_dark_base"] else "rgba(41, 39, 53, 0.05)"
    active_nav_border = t["accent"]
    active_nav_glow = t["glow"] if t["glow"] != "none" else t["shadow"]
    input_bg = t["elevated"] if t["is_dark_base"] else t["card"]

    show_bg = str(settings.get("show_theme_bg", "true")).lower() == "true"
    st.session_state["_syn_show_bg"] = show_bg
    bg_rel = t.get("bg_image", "")
    has_bg_img = bool(show_bg and bg_rel and (BASE_DIR / "static" / bg_rel).is_file())

    # 50% translucent frosted-glass box tokens across every theme
    box_alpha = 0.50
    card_bg_value = hex_to_rgba(t["card"], box_alpha)
    elevated_glass_value = hex_to_rgba(t["elevated"], box_alpha)
    secondary_glass_value = hex_to_rgba(t["secondary"], box_alpha)
    sidebar_bg_value = hex_to_rgba(t["secondary"], box_alpha)
    input_bg = hex_to_rgba(t["elevated"] if t["is_dark_base"] else t["card"], box_alpha)
    active_nav_bg = hex_to_rgba(t["elevated"] if t["is_dark_base"] else t["card"], box_alpha)
    glass_border = (
        "rgba(255, 255, 255, 0.18)"
        if t["is_dark_base"]
        else "rgba(255, 255, 255, 0.62)"
    )
    glass_inner_highlight = (
        "inset 0 1px 0 rgba(255, 255, 255, 0.14)"
        if t["is_dark_base"]
        else "inset 0 1px 0 rgba(255, 255, 255, 0.72)"
    )
    card_shadow_value = f"{t['shadow']}, {glass_inner_highlight}"
    card_glass_css = (
        "backdrop-filter: blur(16px) saturate(140%);\n"
        "        -webkit-backdrop-filter: blur(16px) saturate(140%);"
    )
    sidebar_glass_css = (
        "backdrop-filter: blur(18px) saturate(140%);\n"
        "        -webkit-backdrop-filter: blur(18px) saturate(140%);"
    )

    if has_bg_img:
        veil_top = hex_to_rgba(t["bg"], 0.36 if t["is_dark_base"] else 0.40)
        veil_bot = hex_to_rgba(t["bg"], 0.52 if t["is_dark_base"] else 0.56)
        app_bg_css = (
            f'background-image: linear-gradient(160deg, {veil_top} 0%, {veil_bot} 100%), '
            f'url("/app/static/{bg_rel}") !important;\n'
            "        background-size: cover !important;\n"
            "        background-position: center center !important;\n"
            "        background-attachment: fixed !important;\n"
            "        background-repeat: no-repeat !important;"
        )
        main_bg_css = "background: transparent !important;"
    else:
        app_bg_css = "background-image: none !important;"
        main_bg_css = "background-color: var(--syn-bg) !important;"

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600;700&family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..700&family=Inter:wght@400;500;600;700&family=Lora:wght@400;500;600&family=Playfair+Display:wght@600;700;800&family=Plus+Jakarta+Sans:wght@500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');

    :root {{
        --syn-bg: {t['bg']};
        --syn-secondary: {t['secondary']};
        --syn-card: {t['card']};
        --syn-elevated: {t['elevated']};
        --syn-accent: {t['accent']};
        --syn-accent-text: {t['accent_text']};
        --syn-accent2: {t['accent2']};
        --syn-highlight: {t['highlight']};
        --syn-text: {t['text']};
        --syn-text-sec: {t['text_sec']};
        --syn-text-muted: {t['text_muted']};
        --syn-border: {t['border']};
        --syn-shadow: {t['shadow']};
        --syn-shadow-hover: {t['shadow_hover']};
        --syn-radius-card: {t['radius_card']};
        --syn-radius-btn: {t['radius_btn']};
        --syn-font-head: {t['font_head']};
        --syn-font-body: {t['font_body']};
    }}

    html, body, [data-testid="stAppViewContainer"], .stApp {{
        background-color: var(--syn-bg) !important;
        {app_bg_css}
        color: var(--syn-text) !important;
        font-family: var(--syn-font-body) !important;
    }}

    [data-testid="stMain"] {{
        {main_bg_css}
        color: var(--syn-text) !important;
        font-family: var(--syn-font-body) !important;
    }}

    [data-testid="stHeader"] {{
        background-color: transparent !important;
    }}

    h1, h2, h3, h4, .syn-heading,
    [data-testid="stMetricValue"],
    [data-testid="stSidebar"] h1 {{
        font-family: var(--syn-font-head) !important;
        letter-spacing: -0.015em;
        color: var(--syn-text) !important;
    }}

    p, span, label, div, li {{
        font-family: var(--syn-font-body);
        color: inherit;
    }}

    [data-testid="stCaptionContainer"], .stCaption {{
        color: var(--syn-text-sec) !important;
    }}

    /* Cards */
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: {card_bg_value} !important;
        {card_glass_css}
        border: 1px solid {glass_border} !important;
        border-radius: var(--syn-radius-card) !important;
        box-shadow: {card_shadow_value} !important;
        padding: 0.5rem 0.6rem !important;
        transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"]:hover {{
        transform: translateY(-2px);
        box-shadow: var(--syn-shadow-hover) !important;
        border-color: var(--syn-accent) !important;
    }}

    /* Metrics */
    [data-testid="stMetricLabel"] {{
        color: var(--syn-text-sec) !important;
        font-weight: 500 !important;
    }}
    [data-testid="stMetricValue"] {{
        color: var(--syn-text) !important;
        font-weight: 700 !important;
    }}

    /* Buttons & Popovers */
    .stButton > button,
    .stFormSubmitButton > button,
    .stDownloadButton > button,
    [data-testid="stPopover"] > button {{
        border-radius: var(--syn-radius-btn) !important;
        font-family: var(--syn-font-head) !important;
        font-weight: 600 !important;
        padding: 0.48rem 1rem !important;
        background-color: {elevated_glass_value} !important;
        {card_glass_css}
        color: var(--syn-text) !important;
        border: 1px solid var(--syn-border) !important;
        transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease !important;
    }}
    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"] {{
        background-color: var(--syn-accent) !important;
        color: var(--syn-accent-text) !important;
        border: 1px solid var(--syn-accent) !important;
        box-shadow: {active_nav_glow} !important;
    }}
    .stButton > button:hover,
    .stFormSubmitButton > button:hover,
    .stDownloadButton > button:hover,
    [data-testid="stPopover"] > button:hover {{
        transform: translateY(-1px);
        border-color: var(--syn-accent) !important;
    }}

    /* Expanders & Forms */
    [data-testid="stExpander"],
    [data-testid="stForm"] {{
        background-color: {card_bg_value} !important;
        {card_glass_css}
        border: 1px solid {glass_border} !important;
        border-radius: var(--syn-radius-card) !important;
        box-shadow: {card_shadow_value} !important;
        overflow: hidden;
    }}
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary span {{
        color: var(--syn-text) !important;
    }}

    /* Inputs, Dropdowns & Menus */
    .stTextInput > div > div,
    .stTextArea > div > div,
    .stSelectbox > div > div,
    .stMultiSelect > div > div,
    .stNumberInput > div > div,
    .stDateInput > div > div {{
        background-color: {input_bg} !important;
        color: var(--syn-text) !important;
        border: 1px solid var(--syn-border) !important;
        border-radius: var(--syn-radius-btn) !important;
    }}
    .stTextInput input,
    .stTextArea textarea,
    .stNumberInput input,
    .stDateInput input,
    [data-baseweb="select"] * {{
        color: var(--syn-text) !important;
    }}
    [data-baseweb="popover"] > div,
    [data-baseweb="menu"],
    [data-testid="stPopoverBody"],
    [data-testid="stDialog"],
    [role="dialog"] {{
        background-color: {card_bg_value} !important;
        {card_glass_css}
        color: var(--syn-text) !important;
        border: 1px solid {glass_border} !important;
        border-radius: var(--syn-radius-card) !important;
    }}
    [data-baseweb="tooltip"] {{
        background-color: {elevated_glass_value} !important;
        {card_glass_css}
        color: var(--syn-text) !important;
        border: 1px solid {glass_border} !important;
        border-radius: 10px !important;
    }}

    /* Tabs */
    [data-baseweb="tab-list"] {{
        gap: 0.35rem !important;
        background-color: {secondary_glass_value} !important;
        {card_glass_css}
        padding: 0.35rem !important;
        border-radius: var(--syn-radius-card) !important;
        border: 1px solid {glass_border} !important;
    }}
    [data-baseweb="tab"] {{
        border-radius: var(--syn-radius-btn) !important;
        padding: 0.45rem 0.85rem !important;
        font-family: var(--syn-font-head) !important;
        font-weight: 600 !important;
        color: var(--syn-text-sec) !important;
    }}
    [data-baseweb="tab"][aria-selected="true"] {{
        background-color: {elevated_glass_value} !important;
        color: var(--syn-text) !important;
        box-shadow: var(--syn-shadow) !important;
    }}
    [data-baseweb="tab-highlight"] {{
        display: none !important;
    }}

    /* Progress Bars */
    [data-testid="stProgress"] > div > div {{
        background-color: var(--syn-secondary) !important;
        border-radius: 999px !important;
        height: 10px !important;
    }}
    [data-testid="stProgress"] > div > div > div {{
        background: linear-gradient(90deg, var(--syn-accent), var(--syn-accent2)) !important;
        border-radius: 999px !important;
        transition: width 0.5s ease !important;
    }}

    /* Sidebar & Navigation */
    [data-testid="stSidebar"] {{
        background-color: {sidebar_bg_value} !important;
        {sidebar_glass_css}
        border-right: 1px solid var(--syn-border) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadio"] > div {{
        gap: 0.32rem !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadio"] label {{
        border-radius: var(--syn-radius-btn) !important;
        padding: 0.55rem 0.85rem !important;
        transition: background-color 0.16s ease, transform 0.16s ease, border-color 0.16s ease !important;
        border: 1px solid transparent !important;
        color: var(--syn-text-sec) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child {{
        display: none !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
        background-color: {hover_nav_bg} !important;
        color: var(--syn-text) !important;
        transform: translateX(2px);
    }}
    [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
        background-color: {active_nav_bg} !important;
        border-color: {active_nav_border} !important;
        box-shadow: {active_nav_glow} !important;
        color: var(--syn-text) !important;
        font-weight: 700 !important;
    }}
    {nav_icon_rules}

    /* Tables, Alerts, Chat & Spinners */
    [data-testid="stDataFrame"] {{
        background-color: {card_bg_value} !important;
        {card_glass_css}
        border-radius: var(--syn-radius-card) !important;
        overflow: hidden;
        border: 1px solid {glass_border} !important;
    }}
    [data-testid="stAlert"] {{
        background-color: {card_bg_value} !important;
        border-radius: var(--syn-radius-card) !important;
        border: 1px solid {glass_border} !important;
        {card_glass_css}
    }}
    [data-testid="stChatMessage"] {{
        background-color: {card_bg_value} !important;
        {card_glass_css}
        border: 1px solid {glass_border} !important;
        border-radius: var(--syn-radius-card) !important;
        box-shadow: {card_shadow_value} !important;
        padding: 0.75rem 1rem !important;
    }}
    [data-testid="stSpinner"] > div {{
        color: var(--syn-accent) !important;
    }}

    /* Reusable Layout Classes */
    .syn-page-header {{
        display: flex;
        align-items: center;
        gap: 0.9rem;
        margin-bottom: 0.65rem;
    }}
    .syn-icon-badge {{
        width: 48px;
        height: 48px;
        border-radius: var(--syn-radius-btn);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        border: 1px solid var(--syn-border);
    }}
    .syn-page-title {{
        font-family: var(--syn-font-head);
        font-size: 1.85rem;
        font-weight: 800;
        line-height: 1.15;
        margin: 0;
        color: var(--syn-text);
    }}
    .syn-page-sub {{
        font-size: 0.95rem;
        color: var(--syn-text-sec);
        margin: 0.18rem 0 0 0;
    }}
    .syn-pill {{
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        padding: 0.25rem 0.72rem;
        border-radius: 999px;
        font-family: var(--syn-font-head);
        font-size: 0.78rem;
        font-weight: 700;
    }}
    .syn-welcome {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1.2rem;
        padding: 1.1rem 1.35rem;
        border-radius: var(--syn-radius-card);
        background-color: {card_bg_value};
        {card_glass_css}
        border: 1px solid {glass_border};
        box-shadow: {card_shadow_value};
        margin-bottom: 0.75rem;
    }}
    .syn-subject-strip {{
        height: 7px;
        border-radius: 999px;
        margin-bottom: 0.65rem;
    }}
    .syn-flashcard-face {{
        border-radius: var(--syn-radius-card);
        padding: 1.4rem 1.5rem;
        margin: 0.5rem 0 0.85rem 0;
        border: 1px solid var(--syn-border);
    }}

    @media (max-width: 768px) {{
        .syn-welcome {{
            flex-direction: column;
            align-items: flex-start;
        }}
        .syn-page-title {{
            font-size: 1.45rem;
        }}
    }}
    </style>
    """
    st.html(css)
    return t


def _pill_colors(pill_key: str) -> tuple[str, str]:
    t = get_active_theme()
    pills = t["pills"]
    return pills.get(pill_key, pills["primary"])


def render_brand_logo(settings: dict[str, str] | None = None) -> None:
    """Render distinctive Synapse sidebar logo adapting to the active theme."""
    t = get_active_theme(settings)
    markup = f"""
    <div style="display:flex;align-items:center;gap:0.75rem;padding:0.2rem 0 0.35rem 0;">
      <svg width="42" height="42" viewBox="0 0 44 44" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="2" y="2" width="40" height="40" rx="12" fill="{t['accent']}"/>
        <circle cx="31" cy="13" r="5.5" fill="{t['highlight']}" opacity="0.9"/>
        <circle cx="14" cy="30" r="4.5" fill="{t['accent2']}" opacity="0.9"/>
        <path d="M15 22C15 17.8 18.4 14.5 22.5 14.5C25.5 14.5 27.6 16.2 28.4 18.2M29 22C29 26.2 25.6 29.5 21.5 29.5C18.5 29.5 16.4 27.8 15.6 25.8" stroke="{t['accent_text']}" stroke-width="2.5" stroke-linecap="round"/>
        <circle cx="22" cy="22" r="2.6" fill="{t['accent_text']}"/>
      </svg>
      <div>
        <div style="font-family:{t['font_head']};font-weight:800;font-size:1.35rem;line-height:1.1;color:{t['text']};letter-spacing:-0.02em;">SYNAPSE</div>
        <div style="font-family:{t['font_body']};font-size:0.78rem;color:{t['text_sec']};margin-top:2px;">{html.escape(t['name'])}</div>
      </div>
    </div>
    """
    st.html(markup)


def render_page_header(
    title: str,
    subtitle: str,
    icon_name: str = "sparkles",
    pastel_key: str = "primary",
) -> None:
    """Render consistent page header with Lucide icon badge themed to active aesthetic."""
    bg, fg = _pill_colors(pastel_key)
    svg = lucide_svg(icon_name, size=22, color=fg)
    st.html(
        f"""
        <div class="syn-page-header">
          <div class="syn-icon-badge" style="background:{bg};">{svg}</div>
          <div>
            <div class="syn-page-title">{html.escape(title)}</div>
            <div class="syn-page-sub">{html.escape(subtitle)}</div>
          </div>
        </div>
        """
    )


def render_pastel_pill(text: str, pastel_key: str = "primary", icon_name: str | None = None) -> str:
    """Return HTML snippet for a theme-aware pill badge."""
    bg, fg = _pill_colors(pastel_key)
    icon_html = lucide_svg(icon_name, size=14, color=fg) if icon_name else ""
    return f'<span class="syn-pill" style="background:{bg};color:{fg};">{icon_html}{html.escape(text)}</span>'


def render_progress_ring_svg(pct: float, label: str, accent_hex: str | None = None, size: int = 86) -> str:
    """Render a compact SVG circular progress ring themed to active colors."""
    t = get_active_theme()
    ring_color = accent_hex or t["accent"]
    clamped = max(0.0, min(100.0, float(pct)))
    radius = 34
    circ = 2 * 3.14159 * radius
    offset = circ * (1.0 - clamped / 100.0)
    track_col = t["secondary"]
    return (
        f'<div style="display:flex;flex-direction:column;align-items:center;gap:0.25rem;">'
        f'<svg width="{size}" height="{size}" viewBox="0 0 84 84">'
        f'<circle cx="42" cy="42" r="{radius}" fill="none" stroke="{track_col}" stroke-width="8"/>'
        f'<circle cx="42" cy="42" r="{radius}" fill="none" stroke="{ring_color}" stroke-width="8" '
        f'stroke-linecap="round" stroke-dasharray="{circ:.2f}" stroke-dashoffset="{offset:.2f}" '
        f'transform="rotate(-90 42 42)"/>'
        f'<text x="42" y="46" text-anchor="middle" font-family="{t["font_head"]}" '
        f'font-size="15" font-weight="800" fill="{t["text"]}">{int(round(clamped))}%</text>'
        f'</svg>'
        + (f'<div style="font-size:0.78rem;font-weight:600;color:{t["text_sec"]};text-align:center;">{html.escape(label)}</div>' if label else "")
        + "</div>"
    )


def render_welcome_banner(
    username: str | None,
    date_label: str,
    streak_days: int,
    today_hours: float,
    daily_goal_hours: float,
    pending_topics: int,
    total_subjects: int = 1,
) -> None:
    """Render a theme-aware welcome card featuring Bluvy, current date, streak, and daily stats."""
    from modules.bluvy import build_bluvy_svg

    t = get_active_theme()
    greeting = f"Hello, {username} — ready to study?" if username else "Hello! Welcome to SYNAPSE"
    sub_msg = (
        f"You've logged {today_hours}h toward your {daily_goal_hours}h goal today · {pending_topics} topic(s) pending."
    )
    date_pill = render_pastel_pill(date_label, "lavender", "calendar")
    streak_pill = render_pastel_pill(
        f"{streak_days} day streak" if streak_days > 0 else "Start your streak today",
        "yellow" if streak_days > 0 else "peach",
        "flame",
    )
    today_pill = render_pastel_pill(f"Today: {today_hours}h", "mint", "timer")

    if streak_days >= 3 or (daily_goal_hours > 0 and today_hours >= daily_goal_hours):
        bluvy_state = "celebrating"
    elif today_hours > 0:
        bluvy_state = "happy"
    elif total_subjects == 0:
        bluvy_state = "sleeping"
    else:
        bluvy_state = "idle"

    reduced = st.session_state.get("_syn_reduced_motion", False)
    bluvy_html = build_bluvy_svg(state=bluvy_state, size=104, reduced_motion=reduced, uid="dash_welcome")

    bluvy_css = """
    <style>
    @keyframes bluvyFloat { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-5px); } }
    @keyframes bluvyBounce { 0%, 100% { transform: translateY(0px) scale(1, 1); } 40% { transform: translateY(-7px) scale(0.98, 1.03); } 70% { transform: translateY(1px) scale(1.02, 0.98); } }
    @keyframes bluvySleep { 0%, 100% { transform: translateY(0px) scale(1.02, 0.98); } 50% { transform: translateY(-2px) scale(1.0, 1.0); } }
    .bluvy-anim-idle { animation: bluvyFloat 3.6s ease-in-out infinite; }
    .bluvy-anim-happy, .bluvy-anim-celebrating { animation: bluvyBounce 2.2s ease-in-out infinite; }
    .bluvy-anim-sleeping { animation: bluvySleep 4.8s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) { .bluvy-wrap { animation: none !important; } }
    </style>
    """
    st.html(
        f"""
        {bluvy_css}
        <div class="syn-welcome">
          <div>
            <div style="margin-bottom:0.45rem;">{date_pill}</div>
            <div style="font-family:{t['font_head']};font-size:1.4rem;font-weight:800;color:{t['text']};margin-bottom:0.25rem;">
              {html.escape(greeting)}
            </div>
            <div style="font-size:0.93rem;color:{t['text_sec']};margin-bottom:0.65rem;">
              {html.escape(sub_msg)}
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:0.45rem;">
              {streak_pill}
              {today_pill}
            </div>
          </div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:0.15rem;">
            {bluvy_html}
            <span style="font-size:0.72rem;font-weight:600;color:{t['text_muted']};">Bluvy</span>
          </div>
        </div>
        """
    )


def render_right_stat_card(
    title: str,
    pct: float,
    metric_text: str,
    subtitle: str,
    ring_slot: str = "accent",
    pastel_key: str = "primary",
) -> None:
    """Render a compact vertical progress card for the Dashboard's right-side column."""
    t = get_active_theme()
    ring_hex = t.get(ring_slot, t["accent"])
    bg_pill, fg_pill = _pill_colors(pastel_key)
    ring_svg = render_progress_ring_svg(pct, "", accent_hex=ring_hex, size=74)
    st.html(
        f"""
        <div style="display:flex;align-items:center;justify-content:space-between;gap:0.8rem;">
          <div>
            <span style="display:inline-block;padding:0.18rem 0.6rem;border-radius:999px;background:{bg_pill};color:{fg_pill};font-family:{t['font_head']};font-size:0.74rem;font-weight:700;margin-bottom:0.35rem;">
              {html.escape(title)}
            </span>
            <div style="font-family:{t['font_head']};font-size:1.35rem;font-weight:800;color:{t['text']};line-height:1.15;">
              {html.escape(metric_text)}
            </div>
            <div style="font-size:0.82rem;color:{t['text_sec']};margin-top:0.2rem;">
              {html.escape(subtitle)}
            </div>
          </div>
          <div style="flex-shrink:0;">{ring_svg}</div>
        </div>
        """
    )


def render_subject_accent_strip(index: int) -> str:
    """Render a theme-aware top accent bar for cards and return a pill key."""
    t = get_active_theme()
    swatches = t["chart_colors"]
    hex_col = swatches[index % len(swatches)]
    pill_keys = ["lavender", "mint", "peach", "sky", "yellow", "pink"]
    st.html(f'<div class="syn-subject-strip" style="background:{hex_col};"></div>')
    return pill_keys[index % len(pill_keys)]


def render_flashcard_face(
    is_front: bool,
    question: str,
    answer: str,
    topic_name: str,
    mastery: str,
    card_num: int,
    total_cards: int,
    hint: str = "",
) -> None:
    """Render a tactile physical flashcard face using the active theme's tokens."""
    t = get_active_theme()
    raw_face_bg = t["flashcard_front_bg"] if is_front else t["flashcard_back_bg"]
    face_bg = hex_to_rgba(raw_face_bg, 0.50)

    side_pill = render_pastel_pill(
        "FRONT · QUESTION" if is_front else "BACK · ANSWER",
        "primary" if is_front else "mint",
        "layers" if is_front else "check-circle",
    )
    topic_pill = render_pastel_pill(topic_name or "General", "sky")
    mastery_pill = render_pastel_pill(f"{mastery.upper()} · {card_num}/{total_cards}", "yellow")

    safe_q = html.escape(question)
    safe_a = html.escape(answer)
    safe_hint = html.escape(hint)

    body_html = (
        f'<div style="font-family:{t["font_head"]};font-size:1.38rem;font-weight:700;line-height:1.45;color:{t["text"]};margin-top:0.9rem;">{safe_q}</div>'
        if is_front
        else (
            f'<div style="font-size:0.92rem;color:{t["text_sec"]};margin-top:0.85rem;"><b>Question:</b> {safe_q}</div>'
            f'<div style="height:1px;background:{t["border"]};margin:0.75rem 0;"></div>'
            f'<div style="font-family:{t["font_head"]};font-size:1.32rem;font-weight:700;line-height:1.45;color:{t["text"]};">{safe_a}</div>'
            + (
                f'<div style="margin-top:0.7rem;font-size:0.85rem;color:{t["text_sec"]};"><b>Memory Clue:</b> {safe_hint}</div>'
                if safe_hint
                else ""
            )
        )
    )

    st.html(
        f"""
        <div class="syn-flashcard-face" style="background:{face_bg};backdrop-filter:blur(16px) saturate(140%);-webkit-backdrop-filter:blur(16px) saturate(140%);">
          <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.45rem;">
            <div style="display:flex;flex-wrap:wrap;gap:0.4rem;">
              {side_pill}
              {topic_pill}
            </div>
            {mastery_pill}
          </div>
          {body_html}
        </div>
        """
    )


def render_theme_preview_card(theme_dict: dict[str, Any], is_active: bool) -> None:
    """Render an attractive visual mini-preview card inside Settings -> Appearance & Themes."""
    t = theme_dict
    badge = (
        f'<span style="padding:0.2rem 0.65rem;border-radius:999px;background:{t["accent"]};'
        f'color:{t["accent_text"]};font-size:0.72rem;font-weight:800;">ACTIVE</span>'
        if is_active
        else f'<span style="padding:0.2rem 0.65rem;border-radius:999px;border:1px solid {t["border"]};'
        f'color:{t["text_sec"]};font-size:0.72rem;font-weight:600;">Preview</span>'
    )
    dots = "".join(
        f'<span style="width:16px;height:16px;border-radius:999px;background:{hex_c};'
        f'border:1px solid {t["border"]};display:inline-block;"></span>'
        for hex_c in t["swatches"]
    )
    bg_rel = t.get("bg_image", "")
    if bg_rel and (BASE_DIR / "static" / bg_rel).is_file():
        mini_veil_a = _hex_to_rgba(t["bg"], 0.40)
        mini_veil_b = _hex_to_rgba(t["bg"], 0.56)
        mini_bg_css = (
            f"background-color:{t['bg']};"
            f"background-image:linear-gradient(155deg,{mini_veil_a},{mini_veil_b}),url('/app/static/{bg_rel}');"
            "background-size:cover;background-position:center;"
        )
    else:
        mini_bg_css = f"background:{t['bg']};"
    mini_sidebar_bg = hex_to_rgba(t["secondary"], 0.50)
    mini_card_bg = hex_to_rgba(t["card"], 0.50)
    outer_card_bg = hex_to_rgba(t["card"], 0.50)
    st.html(
        f"""
        <div style="background:{outer_card_bg};backdrop-filter:blur(16px) saturate(140%);-webkit-backdrop-filter:blur(16px) saturate(140%);
             border:2px solid {t['accent'] if is_active else t['border']};
             border-radius:{t['radius_card']};padding:0.9rem 1rem;box-shadow:{t['shadow']};margin-bottom:0.45rem;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">
            <div style="font-family:{t['font_head']};font-size:1.12rem;font-weight:800;color:{t['text']};">
              {html.escape(t['name'])}
            </div>
            {badge}
          </div>
          <div style="font-family:{t['font_body']};font-size:0.84rem;color:{t['text_sec']};margin-bottom:0.75rem;min-height:2.4rem;">
            {html.escape(t['description'])}
          </div>
          <!-- Mini App Layout Preview (Wallpaper + Sidebar + Card + Button) -->
          <div style="display:flex;gap:0.55rem;{mini_bg_css}border:1px solid {t['border']};
               border-radius:10px;padding:0.55rem;height:96px;margin-bottom:0.65rem;">
            <div style="width:30%;background:{mini_sidebar_bg};border-radius:7px;padding:0.35rem;
                 display:flex;flex-direction:column;gap:0.25rem;border:1px solid {t['border']};">
              <div style="height:8px;width:75%;border-radius:4px;background:{t['accent']};"></div>
              <div style="height:6px;width:85%;border-radius:4px;background:{t['border']};"></div>
              <div style="height:6px;width:65%;border-radius:4px;background:{t['border']};"></div>
            </div>
            <div style="flex:1;background:{mini_card_bg};border:1px solid {t['border']};border-radius:8px;
                 padding:0.45rem;display:flex;flex-direction:column;justify-content:space-between;">
              <div>
                <div style="height:7px;width:55%;border-radius:4px;background:{t['text']};opacity:0.85;margin-bottom:0.25rem;"></div>
                <div style="height:5px;width:85%;border-radius:4px;background:{t['text_sec']};opacity:0.45;"></div>
              </div>
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="padding:0.15rem 0.55rem;border-radius:{t['radius_btn']};background:{t['accent']};
                      color:{t['accent_text']};font-size:0.68rem;font-weight:700;">Action</span>
                <span style="width:24px;height:6px;border-radius:999px;background:{t['accent2']};display:inline-block;"></span>
              </div>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:0.4rem;">{dots}</div>
        </div>
        """
    )
