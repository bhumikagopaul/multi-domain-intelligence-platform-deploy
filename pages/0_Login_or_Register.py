import time
import logging
import os

import streamlit as st
from dotenv import load_dotenv

from hashing import generate_hash, is_valid_hash
from main import add_user, get_user, is_valid_name, is_valid_password, is_valid_role, password_strength, password_strength_label, is_valid_email, is_valid_phone
from Home import initialise_session_state, initialise_sidebar,hide_password_reveal_icon, add_background, button_color, reset_activity, add_footer
from app_model.users import User, reset_attempts, update_failed_attempts, get_email_user, reset_password, send_welcome_email, send_password_reset_email, lock_account, send_account_locked_email
from app_model.db import get_connection
from app_model.config import get_setting

# Loading environment variables from the .env file
load_dotenv()

# Constants
ADMIN_SECRET = get_setting("ADMIN_SECRET")  # Streamlit Cloud secrets or local environment.
ALLOWED_ROLES = ["USER"]  # Public self-registration cannot grant administrator privileges.

# Configuring the Streamlit page
st.set_page_config(
    page_title = "Login/Register",
    page_icon = "🔒",
    layout = "wide",
    initial_sidebar_state="expanded"
)

# Initialising session variables
initialise_session_state() 

# Applying styling to the page using CSS
add_background()
button_color()
hide_password_reveal_icon()
initialise_sidebar()


# Creating login and register tabs
tab_login, tab_register = st.tabs(["🔐 Login", "📝 Register"])

try:
    with get_connection() as conn:   # connection closes automatically using 'with'
        # Login Tab
        with tab_login:
            # Login form
            with st.form(key="login_form"):                                                         # 'form' groups input so they run only when submit button is pressed
                login_username = st.text_input("Username", key="login_username")
                login_password = st.text_input("Password", type="password", key="login_password")   # masking password with type="password"
                login_submit = st.form_submit_button("Log In")                                      # button to submit the login form
                st.caption("Enter your credentials.")

            if login_submit:  # runs only when 'Log In' button is clicked (Login form submitted)
                    if not login_username or not login_password:
                        st.error("All fields are required.")
                        logging.warning("Login failed: field(s) empty.")
                    else:
                        user = get_user(conn, login_username)  # fetching the user with username login_username from the database
                        if not user:                           # login_username does not exist in the database
                            st.error("Invalid username or password.")
                            logging.warning(f"Login failed: user {login_username} not found.")
                        else:
                            if user.is_locked():
                                st.error("Account locked. Contact admin.")
                                logging.warning(f"Locked account login attempt: {login_username}")
                            else:
                                # no empty fields in Login form, login_username exists in database, account is not locked
                                if is_valid_hash(login_password, user.password_hash):
                                    # if hashed login_password matches stored hash, set session_state variables 
                                    st.session_state['logged_in'] = True
                                    st.session_state['user'] = user
                                    st.session_state['last_activity'] = time.time() 
                                    st.toast("Logged in successfully!", icon="✅")   # displays a pop-up message on the screen
                                    time.sleep(2)   # for the toast to show properly before switching pages
                                    logging.info(f"User {login_username} logged in successfully.")
                                    reset_attempts(conn, user)
                                    st.switch_page("pages/1_Dashboard.py")
                                    st.stop()
                                else:
                                    # login_password does not match the stored hash
                                    success, message = update_failed_attempts(conn, user)
                                    if user.failed_attempts >= 3:
                                        suc, msg = lock_account(conn, user)
                                        st.warning(msg)
                                        email_success = send_account_locked_email(user)
                                        if not email_success:
                                            logging.warning(f"Account locked email could not be sent to {user.username}.")
                                    else:
                                        logging.warning(message)
                                        st.warning(message)
                                    

            # Password reset is intentionally disabled for public deployment.
            # The previous form allowed anyone who knew an email address to take over that account.
            with st.expander("Forgot Password?"):
                st.info("For security, password resets must be handled by the platform administrator. If you are signed in, change your password under Account Settings.")

        # Register Tab
        with tab_register:
                # Register form
                with st.form(key="register_form"):
                    register_username = st.text_input("New Username", key="register_username")
                    register_email = st.text_input("Email", key="register_email")
                    register_phone = st.text_input("Phone (+countrycode)", key="register_phone")
                    register_password = st.text_input("New Password", type="password", key="register_password")
                    # Live password strength checking
                    if register_password:
                        password_score = password_strength(register_password)
                        password_label = password_strength_label(password_score)

                        st.progress(password_score / 5)
                        if password_label == "Weak":
                            st.error(f"Password strength: {password_label}")
                        elif password_label == "Medium":
                            st.warning(f"Password strength: {password_label}")
                        else:
                            st.success(f"Password strength: {password_label}")
                    password_again = st.text_input("New Password again", type="password", key="password_again")
                    register_role = st.selectbox("Role", ALLOWED_ROLES)  # drop down allowing choice between "USER" or "ADMIN"
                    secret_key_input= st.text_input("Admin Secret Key (only if ADMIN chosen above)", type="password", key="secret_key_input")
                    register_submit = st.form_submit_button("Register")  # button for Register form

                    if register_submit:   # if Register button is clicked
                        valid_name, msg_name = is_valid_name(register_username)    # validate username
                        valid_email, msg_email = is_valid_email(register_email)    # validate email address
                        valid_phone, msg_phone = is_valid_phone(register_phone)    # validate phone number
                        valid_psw, msg_psw = is_valid_password(register_password)  # validate password
                        valid_role, msg_role = is_valid_role(register_role)        # validate role
                        
                        if not register_username or not register_password or not register_role:
                            st.error("All fields are required.")
                            logging.warning("Registration failed: field(s) empty.")
                        elif get_user(conn, register_username):   # register_username already exists in the database
                            st.error("Username already exists. Please choose another.")
                            logging.warning(f"Registration failed: username {register_username} already exists.")
                        elif not valid_name:     # invalid username
                            st.error(msg_name)
                            logging.warning(f"Registration failed: {msg_name}")
                        elif get_email_user(conn, register_email):
                            st.error("Email already exists.")
                            logging.warning(f"Registration failed: email {register_email} already exists.")
                        elif not valid_psw:      # invalid password
                            st.error(msg_psw)
                            logging.warning(f"Registration failed: {msg_psw}")
                        elif not valid_role:     # invalid role
                            st.error(msg_role)
                            logging.warning(f"Registration failed: {msg_role}")
                        elif register_password != password_again:
                            st.error("Passwords do not match.")
                            logging.warning("Registration failed: passwords do not match.")
                        elif register_role == "ADMIN" and not ADMIN_SECRET:                  # if "ADMIN" is chosen but ADMIN_SECRET is None
                                st.error("Server misconfiguration.")
                                logging.warning("Registration failed: ADMIN_SECRET empty.")
                        elif register_role == "ADMIN" and secret_key_input != ADMIN_SECRET:  # if "ADMIN" is chosen and the secret key does not match ADMIN_SECRET
                                st.error("Invalid admin secret key.")
                                logging.warning("Registration failed: invalid admin secret key.")
                        else:
                            # all good so far, so add user to database
                            hash_password = generate_hash(register_password)
                            if hash_password is None:
                                st.error("Registration failed. Please try again.")
                            else:
                                success, message = add_user(conn, User(None, register_username, hash_password, register_role, register_email, register_phone, 0, 0, None))
                                if success:
                                    st.toast(message, icon="📝")
                                    logging.info(f"New user {register_username} registered with role {register_role}.")
                                    email_success = send_welcome_email(User(None, register_username, hash_password, register_role, register_email, register_phone, 0, 0, None))
                                    if not email_success:
                                        logging.warning(f"Welcome email could not be sent to {register_username}.")
                                    time.sleep(2)  # for the toast to show well before re-running the page
                                    st.rerun()
                                else:
                                    st.error(message)
    add_footer()  # footer
except Exception as e:
    st.error("Database connection failed.")
    logging.error(f"Database connection failed: {e}")
