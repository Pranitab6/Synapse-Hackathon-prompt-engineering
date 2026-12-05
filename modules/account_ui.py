"""Username + Password + Secure QR Recovery & Login UI."""

from __future__ import annotations

import streamlit as st

import database as db
from modules.bluvy import render_bluvy
from services.auth_qr_service import decode_qr_from_image_bytes, generate_qr_png


def render_account_panel(key_prefix: str = "acct") -> None:
    """Render account creation, password login, and secure forgot-password QR login."""
    active_user = st.session_state.get("auth_user")

    if active_user:
        with st.container(border=True):
            st.success(f"Signed in as **{active_user['username']}**")

            # Show QR ONLY right after account creation/login-setup, or if explicitly unlocked with password
            show_initial_qr = st.session_state.get("show_new_account_qr", False)
            unlocked_qr = st.session_state.get("unlocked_qr_user_id") == active_user["id"]

            if show_initial_qr or unlocked_qr:
                qr_bytes = generate_qr_png(active_user["qr_token"])
                st.warning(
                    "**Save this QR code now!** You can use it later to log in directly if you ever forget your password. "
                    "For security, this QR code is hidden once you close it."
                )
                c1, c2 = st.columns([1.2, 2.2])
                with c1:
                    st.image(qr_bytes, caption="Your Private Login QR Code", width=180)
                with c2:
                    st.download_button(
                        "Download My Login QR (.png)",
                        data=qr_bytes,
                        file_name=f"synapse_qr_{active_user['username']}.png",
                        mime="image/png",
                        key=f"{key_prefix}_dl_qr",
                    )
                    if st.button("Hide QR Code Now", key=f"{key_prefix}_hide_qr"):
                        st.session_state["show_new_account_qr"] = False
                        st.session_state.pop("unlocked_qr_user_id", None)
                        st.rerun()
            else:
                st.caption("Your backup Login QR is hidden for security. Verify your password if you need to view or replace it.")
                with st.expander("View or Replace My Backup Login QR"):
                    with st.form(f"{key_prefix}_verify_qr_form"):
                        v_pw = st.text_input("Enter Your Password to Unlock QR", type="password")
                        b1, b2 = st.columns(2)
                        if b1.form_submit_button("Show My QR"):
                            if db.authenticate_user_password(active_user["username"], v_pw):
                                st.session_state["unlocked_qr_user_id"] = active_user["id"]
                                st.rerun()
                            else:
                                st.error("Wrong password.")
                        if b2.form_submit_button("Generate New QR (Invalidates Old)"):
                            if db.authenticate_user_password(active_user["username"], v_pw):
                                new_tok = db.rotate_user_qr_token(active_user["id"])
                                active_user["qr_token"] = new_tok
                                st.session_state["auth_user"] = active_user
                                st.session_state["unlocked_qr_user_id"] = active_user["id"]
                                st.success("Created a fresh QR code! The old QR will no longer work.")
                                st.rerun()
                            else:
                                st.error("Wrong password.")

            # If user logged in via QR because they forgot their password, let them set a new password right away
            if st.session_state.get("logged_in_via_qr"):
                with st.expander("Forgot Your Password? Set a New Password Here", expanded=True):
                    with st.form(f"{key_prefix}_reset_pw_form", clear_on_submit=True):
                        np1 = st.text_input("New Password", type="password")
                        np2 = st.text_input("Confirm New Password", type="password")
                        if st.form_submit_button("Save New Password", type="primary"):
                            if np1 != np2:
                                st.error("Passwords do not match.")
                            else:
                                try:
                                    db.update_user_password(active_user["id"], np1)
                                    st.session_state["logged_in_via_qr"] = False
                                    st.success("Password updated! You can now log in with your username and new password too.")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(str(exc))

            if st.button("Sign Out", key=f"{key_prefix}_logout"):
                st.session_state.pop("auth_user", None)
                st.session_state.pop("show_new_account_qr", None)
                st.session_state.pop("unlocked_qr_user_id", None)
                st.session_state.pop("logged_in_via_qr", None)
                st.rerun()

            with st.expander("Delete Account"):
                st.warning("This permanently deletes your username and QR login from this device.")
                if st.button("Confirm Delete My Account", key=f"{key_prefix}_del_acct", type="primary"):
                    db.delete_user_account(active_user["id"])
                    st.session_state.pop("auth_user", None)
                    st.session_state.pop("show_new_account_qr", None)
                    st.session_state.pop("unlocked_qr_user_id", None)
                    st.session_state.pop("logged_in_via_qr", None)
                    st.success("Account deleted.")
                    st.rerun()
        return

    render_bluvy(
        "happy",
        "Currently browsing as Guest. Create a username & password to save your private Login QR!",
        size=54,
        uid=f"{key_prefix}_onboard",
    )

    tab_pw_login, tab_qr_login, tab_create, tab_quick_qr = st.tabs(
        [
            "Sign In",
            "Forgot Password? Use QR",
            "Create Account",
            "Quick QR Account (Password Only)",
        ]
    )

    # 1. Standard Username + Password Login
    with tab_pw_login:
        with st.form(f"{key_prefix}_pw_login_form"):
            l_user = st.text_input("Username")
            l_pw = st.text_input("Password", type="password")
            if st.form_submit_button("Sign In", type="primary"):
                user = db.authenticate_user_password(l_user, l_pw)
                if user:
                    st.session_state["auth_user"] = user
                    st.session_state["show_new_account_qr"] = False
                    st.session_state["logged_in_via_qr"] = False
                    st.success(f"Signed in as **{user['username']}**!")
                    st.rerun()
                else:
                    st.error("Wrong username or password. Forgot your password? Switch to **Forgot Password? Use QR**.")

    # 2. Forgot Password? Login Directly with Saved QR Code
    with tab_qr_login:
        st.caption(
            "Already have an account but forgot your password? Upload or scan the Login QR you received when you created your account."
        )
        up_qr = st.file_uploader(
            "Upload Your Saved Login QR Image (.png / .jpg)",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"{key_prefix}_up_qr",
        )
        if up_qr is not None:
            decoded = decode_qr_from_image_bytes(up_qr.getvalue())
            if decoded:
                user = db.authenticate_user_qr(decoded)
                if user:
                    st.session_state["auth_user"] = user
                    st.session_state["show_new_account_qr"] = False
                    st.session_state["logged_in_via_qr"] = True
                    st.success(f"Welcome back, **{user['username']}**! You can also set a new password now.")
                    st.rerun()
                else:
                    st.error("QR code read, but no matching account was found.")
            else:
                st.error("Could not read a QR code from that image. Try a clearer image.")

        with st.expander("Or Scan Your QR Using Webcam"):
            cam_photo = st.camera_input("Hold your QR code in front of the camera", key=f"{key_prefix}_cam_qr")
            if cam_photo is not None:
                decoded = decode_qr_from_image_bytes(cam_photo.getvalue())
                if decoded:
                    user = db.authenticate_user_qr(decoded)
                    if user:
                        st.session_state["auth_user"] = user
                        st.session_state["show_new_account_qr"] = False
                        st.session_state["logged_in_via_qr"] = True
                        st.success(f"Welcome back, **{user['username']}**!")
                        st.rerun()
                    else:
                        st.error("No matching account found for this QR code.")
                else:
                    st.warning("No QR code detected in the photo. Try holding it closer or upload the `.png` file.")

    # 3. Create Account (Username + Password -> provides one-time Login QR)
    with tab_create:
        st.caption("Pick any username and password — no email or phone number needed.")
        with st.form(f"{key_prefix}_create_form", clear_on_submit=True):
            c_user = st.text_input("Choose a Username *", placeholder="e.g., prani_studies")
            c_pw = st.text_input("Choose a Password *", type="password")
            c_pw2 = st.text_input("Confirm Password *", type="password")
            if st.form_submit_button("Create Account & Get My QR", type="primary"):
                if c_pw != c_pw2:
                    st.error("Passwords do not match.")
                else:
                    try:
                        user = db.create_user_account(c_user, c_pw, allow_qr_only=False)
                        st.session_state["auth_user"] = user
                        st.session_state["show_new_account_qr"] = True
                        st.session_state["logged_in_via_qr"] = False
                        st.success(f"Account **{user['username']}** created! Download your private Login QR right now.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not create account: {exc}")

    # 4. Quick QR Account (Password Only -> provides one-time Login QR)
    with tab_quick_qr:
        st.caption(
            "Only choose a password — SYNAPSE creates your account and gives you a private Login QR right now "
            "(for security, it is only shown once at creation unless you verify your password)."
        )
        with st.form(f"{key_prefix}_quick_qr_form", clear_on_submit=True):
            q_pw = st.text_input("Pick Your Password *", type="password")
            q_pw2 = st.text_input("Confirm Password *", type="password")
            if st.form_submit_button("Create QR Account", type="primary"):
                if q_pw != q_pw2:
                    st.error("Passwords do not match.")
                else:
                    try:
                        user = db.create_user_account("", q_pw, allow_qr_only=True)
                        st.session_state["auth_user"] = user
                        st.session_state["show_new_account_qr"] = True
                        st.session_state["logged_in_via_qr"] = False
                        st.success(f"QR Account ready (**{user['username']}**)! Save your QR image now.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not create QR account: {exc}")
