import os
import streamlit as st

from app_model.config import get_setting
from Home import initialise_sidebar, add_background, reset_activity, add_footer

from dotenv import load_dotenv

# Loading environment variables
load_dotenv()

# Retrieving the sender email from the environment variables
sender_email = get_setting("EMAIL_ADDRESS")

# Configuring the page
st.set_page_config(
    page_title="Help/Info",
    page_icon="ℹ️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Applying styling to the page using CSS
add_background()
initialise_sidebar()


st.title("ℹ️ Help & Information")

with st.expander("How to use this platform"):
    st.markdown("""
                \n\t- **Login/Register**: Create a new account or log in with your existing account.
                \n\t- **Dashboard**: Overview of the KPIs and additional user features.
                \n\t- **Cyber Incidents**: View and filter incidents by severity, category, and status.
                \n\t- **Datasets Metadata**: See uploaded datasets and their details.
                \n\t- **IT Tickets**: Track tickets, resolution times, and assignments.
                \n\t- **AI Assistant**: Chat generally or analyse each csv file.
                \n\t- **Account Settings**: Modify your account.
                """)

with st.expander("Notes"):
    st.markdown("""
                \n\t- You will be logged out after 20 minutes of inactivity.
                \n\t- You can export filtered tables using the download button.
                """)
    if sender_email:
        st.markdown(f"""
                    \n\t- Do not hesitate to contact us 📧{sender_email}.
                    """)

# Resetting inactivity timer if a logged in user is using this page
if st.session_state.get('logged_in', False):
    reset_activity()

# Footer
add_footer()
