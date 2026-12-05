"""Settings module: 4-theme Appearance & Themes selector, Account & QR login, goals, AI config, backup/reset."""

from __future__ import annotations

import json
import streamlit as st

import database as db
from config import STREAMLIT_CONFIG_PATH, THEMES
from modules.account_ui import render_account_panel
from modules.theme_ui import (
    get_active_theme_name,
    render_page_header,
    render_theme_preview_card,
)
from modules.ui_helpers import get_runtime_ai_config
from services.ai_service import get_ai_status


def _write_streamlit_theme(theme_name: str) -> None:
    """Sync .streamlit/config.toml with the chosen independent theme."""
    t = THEMES.get(theme_name) or THEMES["Playful Modern"]
    base = "dark" if t["is_dark_base"] else "light"
    toml_content = (
        "[theme]\n"
        f'base = "{base}"\n'
        f'primaryColor = "{t["accent"]}"\n'
        f'backgroundColor = "{t["bg"]}"\n'
        f'secondaryBackgroundColor = "{t["secondary"]}"\n'
        f'textColor = "{t["text"]}"\n'
        'font = "sans serif"\n\n'
        "[theme.sidebar]\n"
        f'backgroundColor = "{t["secondary"]}"\n'
        f'secondaryBackgroundColor = "{t["card"]}"\n'
        f'borderColor = "{t["border"]}"\n\n'
        "[browser]\n"
        "gatherUsageStats = false\n\n"
        "[server]\n"
        "enableStaticServing = true\n"
    )
    STREAMLIT_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    STREAMLIT_CONFIG_PATH.write_text(toml_content, encoding="utf-8")


def render_settings() -> None:
    render_page_header(
        "Settings",
        "Choose your visual theme, manage your account & QR login, study goals, AI setup, and backups.",
        icon_name="settings",
        pastel_key="primary",
    )

    settings = db.get_all_settings()
    active_theme = get_active_theme_name(settings)

    tab_themes, tab_goals, tab_account, tab_ai, tab_data = st.tabs(
        [
            "Appearance & Themes",
            "Study Goals & Reminders",
            "Account & QR Login",
            "AI Setup",
            "Backup & Reset",
        ]
    )

    # ------------------------------------------------------------------
    # Tab 1: Appearance & Themes (12 Independent Themes + Background)
    # ------------------------------------------------------------------
    with tab_themes:
        st.subheader("Appearance & Themes")
        st.caption(
            f"Current Theme: **{active_theme}** — Pick any of the 12 themes below and it updates across the entire app right away."
        )
        show_bg_val = str(settings.get("show_theme_bg", "true")).lower() == "true"
        new_show_bg = st.toggle(
            "Show Theme Background Image",
            value=show_bg_val,
            key="toggle_show_theme_bg",
            help="Display a theme-matched full-bleed background photograph with a soft readability veil behind cards.",
        )
        if new_show_bg != show_bg_val:
            db.set_setting("show_theme_bg", "true" if new_show_bg else "false")
            st.rerun()

        theme_list = list(THEMES.values())
        for row_start in range(0, len(theme_list), 2):
            cols = st.columns(2)
            for offset in range(2):
                idx = row_start + offset
                if idx >= len(theme_list):
                    break
                t_obj = theme_list[idx]
                t_name = t_obj["name"]
                is_active = (t_name == active_theme)
                with cols[offset]:
                    render_theme_preview_card(t_obj, is_active=is_active)
                    btn_label = f"Selected: {t_name}" if is_active else f"Apply {t_name}"
                    if st.button(
                        btn_label,
                        key=f"apply_theme_{t_name}",
                        type="primary" if not is_active else "secondary",
                        disabled=is_active,
                        use_container_width=True,
                    ):
                        db.set_setting("theme_preset", t_name)
                        _write_streamlit_theme(t_name)
                        st.session_state["_syn_theme_name"] = t_name
                        st.toast(f"Theme changed to {t_name}!")
                        st.rerun()

    # ------------------------------------------------------------------
    # Tab 2: Study Goals, Layout & Reminders
    # ------------------------------------------------------------------
    with tab_goals:
        with st.form("prefs_form"):
            st.subheader("Study Goals")
            g1, g2, g3 = st.columns(3)
            daily_goal = g1.number_input(
                "Daily Goal (hours)",
                min_value=0.5,
                max_value=16.0,
                value=float(settings.get("daily_study_goal_hours") or 4.0),
                step=0.5,
            )
            weekly_goal = g2.number_input(
                "Weekly Goal (hours)",
                min_value=1.0,
                max_value=100.0,
                value=float(settings.get("weekly_study_goal_hours") or 25.0),
                step=1.0,
            )
            target_syl = g3.number_input(
                "Target Topics Done (%)",
                min_value=10,
                max_value=100,
                value=int(float(settings.get("target_syllabus_pct") or 85)),
                step=5,
            )

            st.divider()
            st.subheader("Layout, Accessibility & Focus Reminders")
            lc1, lc2 = st.columns(2)
            compact_layout = lc1.checkbox(
                "Use Compact Centered Layout",
                value=(settings.get("compact_layout", "false") == "true"),
            )
            reduced_motion = lc2.checkbox(
                "Reduced Motion (Static Bluvy & Fewer Animations)",
                value=(settings.get("reduced_motion", "false") == "true"),
            )
            b1, b2 = st.columns(2)
            break_suggest = b1.number_input(
                "Remind Me to Rest After (minutes)",
                min_value=15,
                max_value=180,
                value=int(float(settings.get("break_suggest_minutes") or 50)),
                step=5,
            )
            rem_interval = b2.number_input(
                "Reminder Check Interval (minutes)",
                min_value=15,
                max_value=240,
                value=int(float(settings.get("reminder_interval_minutes") or 60)),
                step=15,
            )
            enable_rem = st.checkbox(
                "Show In-App Study Reminders",
                value=(settings.get("enable_reminders", "true") == "true"),
            )

            if st.form_submit_button("Save Preferences", type="primary"):
                db.set_setting("compact_layout", "true" if compact_layout else "false")
                db.set_setting("reduced_motion", "true" if reduced_motion else "false")
                db.set_setting("daily_study_goal_hours", daily_goal)
                db.set_setting("weekly_study_goal_hours", weekly_goal)
                db.set_setting("target_syllabus_pct", target_syl)
                db.set_setting("break_suggest_minutes", break_suggest)
                db.set_setting("reminder_interval_minutes", rem_interval)
                db.set_setting("enable_reminders", "true" if enable_rem else "false")
                st.success("Preferences saved!")

    # ------------------------------------------------------------------
    # Tab 3: Account & QR Login
    # ------------------------------------------------------------------
    with tab_account:
        st.subheader("Account & Instant QR Login")
        render_account_panel("settings_acct")

    # ------------------------------------------------------------------
    # Tab 4: AI Setup
    # ------------------------------------------------------------------
    with tab_ai:
        st.subheader("AI Connection Status")
        status = get_ai_status(**get_runtime_ai_config())
        if status["is_live"]:
            st.success(f"Connected to **{status['provider'].upper()}** (`{status['model']}`).")
        else:
            st.info(f"**Demo Mode** — {status['reason']}")

        with st.form("ai_cfg_form"):
            prov_opts = ["auto", "gemini", "openai"]
            cur_prov = settings.get("ai_provider", "auto")
            prov_idx = prov_opts.index(cur_prov) if cur_prov in prov_opts else 0
            chosen_prov = st.selectbox("AI Provider", prov_opts, index=prov_idx)
            c1, c2 = st.columns(2)
            gem_model = c1.text_input("Gemini Model", value=settings.get("gemini_model", "gemini-3.5-flash-lite"))
            oai_model = c2.text_input("OpenAI Model", value=settings.get("openai_model", "gpt-4o-mini"))

            st.caption("Paste a key for this session only (or put it in `.env` so it stays saved locally).")
            sess_gem = st.text_input(
                "Gemini API Key (optional)",
                value=st.session_state.get("session_gemini_key", ""),
                type="password",
            )
            sess_oai = st.text_input(
                "OpenAI API Key (optional)",
                value=st.session_state.get("session_openai_key", ""),
                type="password",
            )

            if st.form_submit_button("Save AI Settings", type="primary"):
                db.set_setting("ai_provider", chosen_prov)
                db.set_setting("gemini_model", gem_model.strip() or "gemini-3.5-flash-lite")
                db.set_setting("openai_model", oai_model.strip() or "gpt-4o-mini")
                st.session_state["session_gemini_key"] = sess_gem.strip()
                st.session_state["session_openai_key"] = sess_oai.strip()
                st.success("AI settings updated.")
                st.rerun()

    # ------------------------------------------------------------------
    # Tab 5: Backup & Reset
    # ------------------------------------------------------------------
    with tab_data:
        c_exp, c_imp = st.columns(2)
        with c_exp:
            with st.container(border=True):
                st.subheader("Save a Backup")
                st.write("Download all your subjects, notes, flashcards, quiz scores, and accounts as one JSON file.")
                export_payload = json.dumps(db.export_all_data(), indent=2)
                st.download_button(
                    "Download Backup (.json)",
                    data=export_payload,
                    file_name="synapse_backup.json",
                    mime="application/json",
                    use_container_width=True,
                )

        with c_imp:
            with st.container(border=True):
                st.subheader("Restore a Backup")
                st.write("Upload a saved SYNAPSE JSON backup file to restore your data.")
                up_json = st.file_uploader("Choose Backup File", type=["json"], key="settings_import_json")
                if up_json is not None and st.button("Restore Backup", type="primary", use_container_width=True):
                    try:
                        parsed = json.loads(up_json.getvalue().decode("utf-8"))
                        db.import_all_data(parsed)
                        st.success("Backup restored!")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not restore backup: {exc}")

        st.divider()
        with st.container(border=True):
            st.subheader("Reset All Data")
            st.warning("This deletes all your subjects, notes, flashcards, sessions, and papers.")
            confirm_txt = st.text_input("Type RESET to confirm", key="reset_confirm_input")
            r1, r2 = st.columns(2)
            if r1.button("Clear Everything (Empty Workspace)", disabled=(confirm_txt.strip() != "RESET"), use_container_width=True):
                db.reset_database(load_demo=False)
                st.session_state.pop("auth_user", None)
                st.success("Workspace cleared.")
                st.rerun()
            if r2.button("Reset & Load Sample Data", disabled=(confirm_txt.strip() != "RESET"), type="primary", use_container_width=True):
                db.reset_database(load_demo=True)
                st.success("Loaded sample data.")
                st.rerun()
