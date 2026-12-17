import logging
import time
import base64

import streamlit as st

from Home import reset_activity, initialise_session_state, require_login, initialise_sidebar, hide_password_reveal_icon, log_page_visit, add_background, button_color, add_footer, check_session_timeout
from main import password_strength, password_strength_label
from app_model.db import get_connection
from app_model.users import delete_user, change_password, update_profile_picture, get_profile_picture, send_password_reset_email, send_goodbye_email

# Configuring the page
st.set_page_config(
    page_title="Account Settings",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Applying styling to the page using CSS
add_background()
button_color()
initialise_sidebar()
hide_password_reveal_icon()

# Initialising session variables
initialise_session_state()

# Checking if user needs to be locked out if inactivity reached
check_session_timeout()

# Checking is user is logged in and displaying welcome message for the specific page
if require_login():
    log_page_visit("Account settings")


st.title("⚙️ Account Settings")


# Profile Picture section
with st.container(border=True):
    with get_connection() as conn:
        st.subheader("Profile Picture")

        # Displaying the current profile picture
        try:
            # Retrieving the profile picture from the database and saving it in 'picture'
            picture = get_profile_picture(conn, st.session_state["user"].username)

            if picture:  # if a picture exists for the user
                # Encoding the raw image bytes into base64 so it can be embedded directly in HTML
                encoded_picture = base64.b64encode(picture).decode()

                # Displaying the profile picture in a circle with a border in the middle of the page
                st.markdown(
                    f"""
                    <div style="display:flex; justify-content:center;">
                        <img src="data:image/png;base64,{encoded_picture}"
                            style="
                                width:180px;
                                height:180px;
                                border-radius:50%;
                                object-fit:cover;
                                border:4px solid #cccccc;
                            ">
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:  # if no picture exists in the database for the user
                # Displaying a default avatar in the same circle format
                st.markdown(
                    """
                    <div style="display:flex; justify-content:center;">
                        <div style="
                            width:180px;
                            height:180px;
                            border-radius:50%;
                            background:#dddddd;
                            display:flex;
                            justify-content:center;
                            align-items:center;
                            font-size:80px;
                            border:4px solid #cccccc;
                        ">
                            👤
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        except Exception as e:
            st.error("Failed to display profile picture.")
            logging.error(f"Error displaying profile picture: {e}")

    st.write("")

    # File uploader widget foruploading a new profile picture, restricting file types to PNG, JPG and JPEG
    uploaded_picture = st.file_uploader("Change or Upload Profile Picture", type=["png", "jpg", "jpeg"])

    # Showing the save button only after a file has been selected
    if uploaded_picture is not None:
        # Creating 3 columns and using only the middle one for the save button
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("Save Profile Picture", width="stretch"):
                reset_activity()
                success, message = update_profile_picture(conn, st.session_state["user"], uploaded_picture.getvalue())  # .getvalue() converts the picture to its raw binary data
                if success:
                    st.toast(message, icon="💾")
                    st.rerun()      # to rerun the page so that the new picture is displayed immediately
                else:
                    st.error(message)


# Log out button
with st.container(border=True):
    st.subheader("Do you wish to log out?")
    if st.button("Log out"):
        reset_activity()
        # Logging out the user by deleting everything in session_state
        for key in st.session_state.keys():
            del st.session_state[key]
        st.success("You have been logged out.")
        st.toast("Redirecting to Home...", icon="⚙️")
        st.switch_page("Home.py")


# Change password section
try:
    with get_connection() as conn:
        with st.container(border=True):
            st.subheader("Change password")

            old_psw = st.text_input("Old Password", type="password", key="old_psw")
            new_psw = st.text_input("New Password", type="password", key="new_psw")
            if new_psw:   # live password strength check
                password_score = password_strength(new_psw)
                password_label = password_strength_label(password_score)
                st.progress(password_score / 5)
                if password_label == "Weak":
                    st.error(f"Password strength: {password_label}")
                elif password_label == "Medium":
                    st.warning(f"Password strength: {password_label}")
                else:
                    st.success(f"Password strength: {password_label}")
            confirm_psw = st.text_input("Confirm New Password", type="password", key="confirm_pw")

            if st.button("Change Password"):
                reset_activity()
                if new_psw != confirm_psw:  # if the two attempts for the new password do not match
                    st.error("New passwords do not match.")
                elif new_psw == old_psw:
                    st.error("New password cannot be same as old password.")
                else:
                    success, msg = change_password(conn, st.session_state['user'], old_psw, new_psw)
                    if success:
                        st.toast(f"{msg}", icon="🔑")
                        email_success = send_password_reset_email(st.session_state['user'])
                        if not email_success:
                            logging.warning(f"Password reset email could not be sent to {st.session_state['user'].username}.")
                        time.sleep(2)  # for the toast to show properly before being logged out and switching pages
                        st.session_state['logged_in'] = False  # forced re-login
                        st.switch_page("pages/0_Login_or_Register.py")
                        st.stop()
                    else:
                        st.error(msg)
except Exception as e:
    st.error(f"Failed to change password.")
    logging.error(f"Error changing password: {e}")


# Delete Account button
try:
    with st.container(border=True):
        st.subheader("Delete Account")
        if st.button("Delete Account"):
            reset_activity()
            if st.session_state['logged_in']:
                st.session_state['confirm_delete'] = True  # setting 'confirm_delete' as a flag to trigger the confirmation

        # Delete confirmation to avoid accidental deletion
        if st.session_state.get('confirm_delete', False):  # if 'confirm_delete' exists in session_state
            st.warning("Are you sure you want to delete your account? This action cannot be undone.")
            if st.button("Yes, delete my account"):
                reset_activity()
                success, message = delete_user(conn, st.session_state['user'].username)
                if success:
                    st.success(message)
                    email_success = send_goodbye_email(st.session_state['user'])
                    if not email_success:
                        logging.warning(f"Goodbye email could not be sent to {st.session_state['user'].username}")
                else:
                    st.error(message)

                # Resetting session_state after deletion
                st.session_state['logged_in'] = False
                st.session_state['user']= None   
                st.toast("Account deleted. Redirecting to Home...", icon="⚠️")
                st.switch_page("Home.py")
            if st.button("Cancel"):
                st.session_state['confirm_delete'] = False
except Exception as e:
    st.error(f"Failed to delete account.")
    logging.error(f"Error deleting account: {e}")

add_footer()  # footer
reset_activity()  # reset inactivity timer every time the page reloads (click on tab, etc)
