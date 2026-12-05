"""Bluvy — the transparent living water companion, dynamically adapting to all 12 SYNAPSE themes."""

from __future__ import annotations

import html
from typing import Literal

import streamlit as st

from modules.theme_ui import get_active_theme, hex_to_rgba


BluvyState = Literal["idle", "happy", "thinking", "studying", "sleeping", "celebrating"]

# Smooth organic, non-teardrop, irregular rounded blob silhouettes (120x100 viewBox)
_BLOB_FRAMES = {
    "idle": (
        "M26,48 C22,30 35,16 56,15 C78,14 96,26 98,46 C100,67 86,84 62,85 C39,86 29,67 26,48 Z",
        "M24,50 C22,31 38,15 58,16 C79,17 97,29 96,49 C95,69 82,84 59,84 C36,84 26,69 24,50 Z",
        "M27,47 C24,29 37,17 55,14 C77,12 95,28 97,48 C99,66 84,85 61,85 C38,85 30,66 27,47 Z",
    ),
    "sleeping": (
        "M20,56 C19,38 35,28 60,28 C85,28 101,38 100,56 C99,76 84,86 60,86 C36,86 21,75 20,56 Z",
        "M21,57 C20,40 36,29 60,29 C84,29 100,40 99,57 C98,75 83,85 60,85 C37,85 22,74 21,57 Z",
        "M20,56 C19,38 35,28 60,28 C85,28 101,38 100,56 C99,76 84,86 60,86 C36,86 21,75 20,56 Z",
    ),
}


def _face_svg(state: str, ink: str, sparkle_col: str) -> str:
    """Return subtle, naturally integrated eyes and tiny smile for the given expression."""
    if state == "sleeping":
        return (
            f'<path d="M44,50 Q48,54 52,50" fill="none" stroke="{ink}" stroke-width="2" stroke-linecap="round" opacity="0.72"/>'
            f'<path d="M68,50 Q72,54 76,50" fill="none" stroke="{ink}" stroke-width="2" stroke-linecap="round" opacity="0.72"/>'
            f'<path d="M56,59 Q60,61.5 64,59" fill="none" stroke="{ink}" stroke-width="1.8" stroke-linecap="round" opacity="0.62"/>'
        )
    if state in ("happy", "celebrating"):
        smile = (
            f'<path d="M52,58 Q60,66 68,58" fill="none" stroke="{ink}" stroke-width="2.1" stroke-linecap="round" opacity="0.82"/>'
            if state == "celebrating"
            else f'<path d="M53,58 Q60,64 67,58" fill="none" stroke="{ink}" stroke-width="2" stroke-linecap="round" opacity="0.78"/>'
        )
        eyes = (
            f'<path d="M44,49 Q48,44 52,49" fill="none" stroke="{ink}" stroke-width="2.2" stroke-linecap="round" opacity="0.82"/>'
            f'<path d="M68,49 Q72,44 76,49" fill="none" stroke="{ink}" stroke-width="2.2" stroke-linecap="round" opacity="0.82"/>'
        )
        ripples = (
            f'<ellipse cx="60" cy="86" rx="28" ry="4.5" fill="none" stroke="{sparkle_col}" stroke-width="1.5" opacity="0.55">'
            f'<animate attributeName="rx" values="22;36;22" dur="2.2s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0.65;0.1;0.65" dur="2.2s" repeatCount="indefinite"/>'
            f'</ellipse>'
            if state == "celebrating"
            else ""
        )
        sparkles = (
            f'<circle cx="22" cy="28" r="2.2" fill="{sparkle_col}" opacity="0.75">'
            f'<animate attributeName="opacity" values="0.2;0.9;0.2" dur="1.6s" repeatCount="indefinite"/></circle>'
            f'<circle cx="98" cy="24" r="2.6" fill="{sparkle_col}" opacity="0.75">'
            f'<animate attributeName="opacity" values="0.9;0.2;0.9" dur="1.9s" repeatCount="indefinite"/></circle>'
            if state == "celebrating"
            else ""
        )
        return eyes + smile + ripples + sparkles

    if state == "thinking":
        return (
            f'<ellipse cx="47" cy="46" rx="2.5" ry="3.1" fill="{ink}" opacity="0.78"/>'
            f'<ellipse cx="72" cy="48" rx="2.3" ry="2.6" fill="{ink}" opacity="0.78"/>'
            f'<circle cx="48" cy="44.8" r="0.8" fill="#FFFFFF" opacity="0.75"/>'
            f'<circle cx="73" cy="46.8" r="0.8" fill="#FFFFFF" opacity="0.75"/>'
            f'<path d="M56,59 Q60,57.5 64,59.5" fill="none" stroke="{ink}" stroke-width="1.8" stroke-linecap="round" opacity="0.72"/>'
        )

    # Idle or Studying (subtle blinking eyes + gentle tiny smile)
    blink_anim = (
        '<animate attributeName="ry" values="3;3;0.4;3;3" keyTimes="0;0.46;0.49;0.52;1" dur="4.6s" repeatCount="indefinite"/>'
        if state == "idle"
        else ""
    )
    smile_d = "M55,58.5 Q60,62 65,58.5" if state == "idle" else "M56,59 Q60,61.5 64,59"
    return (
        f'<ellipse cx="48" cy="48" rx="2.4" ry="3" fill="{ink}" opacity="0.78">{blink_anim}</ellipse>'
        f'<ellipse cx="72" cy="48" rx="2.4" ry="3" fill="{ink}" opacity="0.78">{blink_anim}</ellipse>'
        f'<circle cx="49" cy="46.7" r="0.85" fill="#FFFFFF" opacity="0.78"/>'
        f'<circle cx="73" cy="46.7" r="0.85" fill="#FFFFFF" opacity="0.78"/>'
        f'<path d="{smile_d}" fill="none" stroke="{ink}" stroke-width="1.9" stroke-linecap="round" opacity="0.74"/>'
    )


def build_bluvy_svg(
    state: BluvyState = "idle",
    size: int = 88,
    reduced_motion: bool = False,
    uid: str = "bluvy0",
) -> str:
    """Build translucent multi-layered living water SVG adapting automatically to the active theme."""
    t = get_active_theme()
    b = t["bluvy"]

    frames = _BLOB_FRAMES["sleeping"] if state == "sleeping" else _BLOB_FRAMES["idle"]
    morph_dur = "5.5s" if state == "sleeping" else ("2.8s" if state in ("happy", "celebrating") else "4.2s")
    morph_anim = (
        ""
        if reduced_motion
        else f'<animate attributeName="d" values="{frames[0]};{frames[1]};{frames[2]};{frames[0]}" dur="{morph_dur}" repeatCount="indefinite"/>'
    )

    anim_class = "bluvy-static" if reduced_motion else f"bluvy-anim-{state}"
    grad_id = f"bluvyGrad_{uid}"
    caustic_id = f"bluvyCaustic_{uid}"
    blur_id = f"bluvySoft_{uid}"

    face = _face_svg(state, b["face_ink"], b["sparkle"])

    # Note: no stroke outline on the water blob; realistic translucency + specular highlights + internal caustic
    return (
        f'<div class="bluvy-wrap {anim_class}" style="width:{size}px;height:{int(size * 0.88)}px;display:inline-flex;align-items:center;justify-content:center;pointer-events:none;flex-shrink:0;">'
        f'<svg viewBox="0 0 120 100" width="{size}" height="{int(size * 0.88)}" xmlns="http://www.w3.org/2000/svg" style="overflow:visible;filter:drop-shadow({b["ambient_glow"]});">'
        f'<defs>'
        f'  <radialGradient id="{grad_id}" cx="36%" cy="30%" r="72%">'
        f'    <stop offset="0%" stop-color="{b["core_tint"]}"/>'
        f'    <stop offset="52%" stop-color="{b["refract_a"]}"/>'
        f'    <stop offset="100%" stop-color="{b["refract_b"]}"/>'
        f'  </radialGradient>'
        f'  <radialGradient id="{caustic_id}" cx="62%" cy="74%" r="48%">'
        f'    <stop offset="0%" stop-color="{b["caustic"]}"/>'
        f'    <stop offset="100%" stop-color="rgba(255,255,255,0)"/>'
        f'  </radialGradient>'
        f'  <filter id="{blur_id}" x="-20%" y="-20%" width="140%" height="140%">'
        f'    <feGaussianBlur stdDeviation="2.2"/>'
        f'  </filter>'
        f'</defs>'
        # Subtle water refraction shadow pool underneath
        f'<ellipse cx="60" cy="89" rx="28" ry="4.5" fill="{b["caustic"]}" opacity="0.45" filter="url(#{blur_id})"/>'
        # Main translucent water volume (no hard outline!)
        f'<path d="{frames[0]}" fill="url(#{grad_id})">{morph_anim}</path>'
        # Subtle internal refraction glow near bottom-right
        f'<path d="{frames[0]}" fill="url(#{caustic_id})" opacity="0.85">{morph_anim}</path>'
        # Soft inner rim light reflection (gives wet liquid surface depth without a dark border)
        f'<path d="{frames[0]}" fill="none" stroke="{b["rim_light"]}" stroke-width="1.35" opacity="0.65">{morph_anim}</path>'
        # Natural specular water highlights (top-left curved sheen + secondary tiny reflection)
        f'<path d="M36,34 C41,23 54,19 67,21" fill="none" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round" opacity="0.72" filter="url(#{blur_id})"/>'
        f'<ellipse cx="42" cy="29" rx="5.5" ry="2.4" transform="rotate(-24 42 29)" fill="#FFFFFF" opacity="0.65"/>'
        f'<circle cx="77" cy="68" r="3.2" fill="#FFFFFF" opacity="0.28" filter="url(#{blur_id})"/>'
        # Subtle integrated facial expression
        f'{face}'
        f'</svg>'
        f'</div>'
    )


def render_bluvy(
    state: BluvyState = "idle",
    message: str = "",
    size: int = 84,
    uid: str = "main",
) -> None:
    """Render Bluvy alongside an optional compact speech/status note."""
    t = get_active_theme()
    reduced = st.session_state.get("_syn_reduced_motion", False)
    svg_html = build_bluvy_svg(state=state, size=size, reduced_motion=reduced, uid=uid)

    anim_css = """
    <style>
    @keyframes bluvyFloat {
        0%, 100% { transform: translateY(0px); }
        50% { transform: translateY(-5px); }
    }
    @keyframes bluvyBounce {
        0%, 100% { transform: translateY(0px) scale(1, 1); }
        40% { transform: translateY(-7px) scale(0.98, 1.03); }
        70% { transform: translateY(1px) scale(1.02, 0.98); }
    }
    @keyframes bluvyThink {
        0%, 100% { transform: translateY(0px) rotate(-2deg); }
        50% { transform: translateY(-4px) rotate(2deg); }
    }
    @keyframes bluvySleep {
        0%, 100% { transform: translateY(0px) scale(1.02, 0.98); }
        50% { transform: translateY(-2px) scale(1.0, 1.0); }
    }
    .bluvy-anim-idle, .bluvy-anim-studying { animation: bluvyFloat 3.6s ease-in-out infinite; }
    .bluvy-anim-happy, .bluvy-anim-celebrating { animation: bluvyBounce 2.2s ease-in-out infinite; }
    .bluvy-anim-thinking { animation: bluvyThink 3.0s ease-in-out infinite; }
    .bluvy-anim-sleeping { animation: bluvySleep 4.8s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) {
        .bluvy-wrap { animation: none !important; }
    }
    </style>
    """

    if message:
        st.html(
            f"""
            {anim_css}
            <div style="display:flex;align-items:center;gap:0.85rem;padding:0.55rem 0.9rem;border-radius:{t['radius_card']};
                 background:{hex_to_rgba(t['secondary'], 0.50)};backdrop-filter:blur(16px) saturate(140%);-webkit-backdrop-filter:blur(16px) saturate(140%);border:1px solid {t['border']};margin:0.25rem 0 0.6rem 0;">
              {svg_html}
              <div style="font-family:{t['font_body']};font-size:0.9rem;color:{t['text']};line-height:1.45;">
                <span style="font-family:{t['font_head']};font-weight:700;color:{t['text']};">Bluvy</span>
                <span style="color:{t['text_sec']};"> · {html.escape(message)}</span>
              </div>
            </div>
            """
        )
    else:
        st.html(anim_css + svg_html)
