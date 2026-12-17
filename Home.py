# Streamlit entry point, following the structure demonstrated in the provided recordings.

import time
import logging
import base64
from pathlib import Path

import streamlit as st

SESSION_TIMEOUT = 1200  # constant for the inactivity timeout - 20 minutes

# (Helper functions are included below and not in a seperate file so as to respect the specifications's architecture)
# -------------------------------------------------------------------------------
# Helper functions for use across pages/

def initialise_session_state():
    """Initialise session state defaults."""

    # creating a dictionary of default values for different session_state keys
    # this does not include absolutely all the keys existing in this project
    # e.g ai_requests, general_messages, etc are initialised just in 5_AI_Assistant.py as they are used in only 1 page
    defaults = {"logged_in": False, "username": None, "role": "USER", "last_activity": time.time(), "messages": [], "profile_picture": None, "user": None}
    # Looping through the dictionary and setting each key-value pair
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val 

def reset_activity():
    """Refresh the inactivity timer on user interaction by resetting last_activity."""

    st.session_state["last_activity"] = time.time()

def check_session_timeout():
    """Log out the user if inactivity exceeds SESSION_TIMEOUT."""

    if "last_activity" not in st.session_state:
        return   # for the timer not to autoreset when the window is refreshed
    # Calculating how long since last recorded activity by substracting last_activity's timestamp from the current timestamp
    elapsed = time.time() - st.session_state["last_activity"]
    if elapsed > SESSION_TIMEOUT:   # if inactivity exceeds 20 mins
        # Logging out the user by deleting everything in session_state
        for key in st.session_state.keys():
            del st.session_state[key]
        st.warning("Session timed out. Please log in again.")
        st.toast("Session expired. Redirecting to login page...", icon="⏳")
        st.switch_page("pages/0_Login_or_Register.py")
        st.stop()
    else:   # refresh
        reset_activity()

def require_login():
    """Check log in status before showing a page. If not logged in, button to switch to Login/Register page."""

    if not st.session_state['logged_in']:
        st.warning("Please log in to access this page.")
        st.toast("Login required.", icon="🔒")
        if st.button("Go to Login Page"):
            reset_activity()   # refresh inactivity timer
            st.session_state['logged_in']= False
            st.switch_page("pages/0_Login_or_Register.py")
        add_footer()   # for the footer to show on the 'Please log in' screen
        st.stop()
        return False
    else:
        st.success(f"Welcome! You are logged in as {st.session_state['user'].username}  ({st.session_state['user'].role})!")
        return True
    
def log_page_visit(page_name):
    """Logs a user's first visit to a Streamlit page once per session to prevent duplicate log entries."""

    # Creating a unique key based on the page name
    key = f"visited_{page_name}"

    if not st.session_state.get(key, False):
        logging.info(f"User {st.session_state.get('user').username} ({st.session_state.get('user').role}) accessed {page_name}.")
        st.session_state[key] = True

# End of helper functions
# -------------------------------------------------------------------------------

# -------------------------------------------------------------------------------
# Styling helper functions using CSS for use across pages/

def initialise_sidebar():
    """Initialise the sidebar to be narrower using HTML/CSS."""

    # Constant when displaying 👤 if guest user or no profile picture available
    DEFAULT_AVATAR = """
    <div style="
        width:65px;
        height:65px;
        margin:auto;
        border-radius:50%;
        background:#dddddd;
        display:flex;
        justify-content:center;
        align-items:center;
        font-size:34px;
        border:2px solid #6d28d9;">
        👤
    </div>
    """

    # Preparing the profile picture and username

    # If the user is logged in
    if st.session_state.get("logged_in"):
        # Saving the user's username in 'display_name'
        display_name =  st.session_state.get("user").username
        # If the logged in user has a profile picture saved
        if st.session_state.get("user").profile_picture:
            # Converting the raw image bytes to a base64 string so it can be directly embedded in html and decoding to a regular string
            image_data = base64.b64encode(st.session_state['user'].profile_picture).decode()
            # HTML snippet to display the profile picture
            avatar_html = f"""
            <div style="display:flex;justify-content:center;">
                <img
                    src="data:image/png;base64,{image_data}"
                    style="
                        width:65px;
                        height:65px;
                        border-radius:50%;
                        object-fit:cover;
                        border:2px solid #6d28d9;
                    ">
            </div>
            """
        else:   # If the user is logged in but does not have a profile picture saved
            # Displaying 👤 in place of the profile picture
            avatar_html = DEFAULT_AVATAR

    else:   # If the user is not logged in
        # Showing 'Guest' inplace of the username
        display_name = "Guest"
        # Displaying 👤 in place of the profile picture
        avatar_html = DEFAULT_AVATAR

    # CSS to make the sidebar narrower
    st.markdown(
        """
        <style>

        section[data-testid="stSidebar"] {
            width:220px !important;
        }

        section[data-testid="stSidebar"] > div {
            width:220px !important;
        }

        </style>
        """, unsafe_allow_html=True,)

    # Displaying the profile picture and username
    with st.sidebar:
        st.markdown(
            avatar_html,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='text-align:center; font-weight:bold; margin-top:8px;'>{display_name}<hr></p>", unsafe_allow_html=True,)

def hide_password_reveal_icon():
    """CSS to hide the double 'reveal password eye' bug."""

    # Targetting the password input fields and hiding the default browser reveal and clear icons
    st.markdown(
    """
    <style>
    input[type="password"]::-ms-reveal,
    input[type="password"]::-ms-clear {
        display: none;
    }
    </style>
    """, unsafe_allow_html=True)

def add_background():
    """CSS to add a picture as a background on the Streamlit page."""

    # Opening the imaage for the background in binary mode 'rb'
    with open(Path(__file__).resolve().parent / "assets" / "streamlit_app_background.avif", "rb") as image:
        # Encode the raw image bytes to base64 string so that it can be embedded in HTML/CSS and decoding to a regular string
        encoded = base64.b64encode(image.read()).decode()

    # Targetting the main streamlit app container and setting the background image
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: url("data:image/jpg;base64,{encoded}");
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            background-attachment: fixed;
        }}
        </style>
        """, unsafe_allow_html=True)

def button_color():
    """CSS to style all buttons on the Streamlit page."""

    # Styling regular buttons, form submit buttons, and download buttons
    st.markdown(
        """
        <style>

        /* REGULAR BUTTONS */
        div.stButton > button {
            background-color: #c4b5fd;
            color: white;
            border-radius: 8px;
            border: none;
            padding: 0.5em 1em;
            font-weight: 500;
            transition: all 0.3s ease;
        }

        div.stButton > button:hover {
            background-color: #6d28d9;
            transform: scale(1.03);
        }

        /* FORM SUBMIT BUTTONS (EXCLUDING THE 'REVEAL PASSWORD' BUTTON) */
        div[data-testid="stFormSubmitButton"] > button {
            background-color: #c4b5fd;
            color: white;
            border-radius: 8px;
            border: none;
        }

        div[data-testid="stFormSubmitButton"] > button:hover {
            background-color: #6d28d9;
        }

        /* DOWNLOAD BUTTON */
        div.stDownloadButton > button {
            background-color: #c4b5fd;
            color: white;
            border-radius: 8px;
            border: none;
            padding: 0.5em 1em;
            font-weight: 500;
            transition: all 0.3s ease;
        }

        div.stDownloadButton > button:hover {
            background-color: #6d28d9;
            transform: scale(1.03);
        }

        /* STRIPS AWAY DEFAULT STYLES SO MY CUSTOM STYLES STAY CONSISTENT */
        button:focus {
            outline: none !important;
            box-shadow: none !important;
        }

        </style>
        """, unsafe_allow_html=True)

def add_footer():
    """HTML/CSS for a footer."""

    # Displays a divider and the text below it
    st.markdown(
    """
    <hr>
    <div style="text-align:center; color:grey; font-size:14px;">
        © 2026 Bhumika Gopaul | Multi-Domain Intelligence Dashboard
    </div>
    """, unsafe_allow_html=True)

# End of styling helper functions
# -------------------------------------------------------------------------------


def show_home():  # wrapped in a function to prevent automatic running. prevents "stacked pages" bug
    """Render the Home page."""

    # Configuring the Streamlit page
    st.set_page_config(
        page_title = "Home",
        page_icon = "🏠",
        layout = "wide",
        initial_sidebar_state="collapsed"
    )

    # Configuring logging
    logging.basicConfig(
        level=logging.INFO,  # minimum log level
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",   # no milliseconds
        handlers=[
            logging.FileHandler("app.log", encoding="utf-8"),
            logging.StreamHandler()
        ]
    )

    # Initialising session variables
    initialise_session_state() 

    # Applying styling to the page using CSS
    initialise_sidebar()
    add_background()
    
    
    st.title("🖥️ Welcome to the Multi-Domain Intelligence Platform!")
    st.write("This application brings together three critical datasets **(cyber_incidents.csv, datasets_metadata.csv, and it_tickets.csv)** into one interactive platform.")
    
    st.divider()
    st.write("**The purpose of this dashboard is to:**")
    st.markdown("""
    \n\t- Provide a centralized overview of Cyber Incidents, Datasets Metadata, and IT Tickets.
    \n\t- Allow dynamic filtering and exploration of incidents, datasets, and tickets for efficient analysis.
    \n\t- Display key metrics and summaries to help quickly monitor system activity and identify important trends.
    \n\t- Allow users to use an AI assistant for queries, providing insights into the data, and assisting with decision-making.
    """)

    st.divider()
    st.write("**Use the sidebar to navigate:**")
    st.markdown("""
    - 🔒 Login/Register
    - 📊 Dashboard
    - 🛡️ Cyber Incidents
    - 🗃️ Datasets Metadata
    - 🎫 IT Tickets
    - 🤖 AI Assistant
    - ⚙️ Account Settings
    - ℹ️ Help/Info
    """)


    # Footer
    add_footer()

    # Resetting inactivity timer if a logged in user is on this page
    if st.session_state['logged_in']:
        reset_activity()


if __name__ == "__main__":
    show_home()