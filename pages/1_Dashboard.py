import logging
import os

import streamlit as st
import pandas as pd
from dotenv import load_dotenv

from Home import check_session_timeout, reset_activity, initialise_session_state, initialise_sidebar, add_background, button_color, add_footer, hide_password_reveal_icon
from app_model.db import get_connection
from app_model.config import get_setting
from app_model.cyber_incidents import get_all_cyber_incidents
from app_model.it_tickets import get_all_it_tickets
from app_model.metadatas import get_all_datasets_metadata
from app_model.users import get_all_users, get_admins, get_users, update_username, delete_user, unlock_account, get_user, send_account_unlocked_email


# Loding environment variables from the .env file
load_dotenv()

ADMIN_SECRET = get_setting("ADMIN_SECRET")  # Streamlit Cloud secrets or local environment.

# Configuring the page
st.set_page_config(
    page_title="Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialising session variables
initialise_session_state() 

# Checking if user needs to be locked out if inactivity reached
check_session_timeout()

# Applying styling to the page using CSS
add_background()
button_color()
initialise_sidebar()
hide_password_reveal_icon()


# Guest view if not logged in
if not st.session_state['logged_in']:
    st.title("🖥️ Dashboard (Guest View)")
    st.info("You are currently not logged in. Log in to see live data and interactive charts.")

    # Empty display, same format as when logged in
    col1, col2, col3 = st.columns(3)
    with col1:
        with st.container(border=True):
            st.metric("Cyber Incidents", "-")     # using st.metric for clean display
    with col2:
        with st.container(border=True):
            st.metric("Datasets", "-")
    with col3:
        with st.container(border=True):
            st.metric("IT Tickets", "-")

    if st.button("Go to Login Page"):
        st.switch_page("pages/0_Login_or_Register.py")
        reset_activity()  # refresh inactivity timer

    add_footer()
    
    st.stop()   # stop further execution of the dashboard for guests


#  Full dashboard for logged-in users
st.title("🖥️ Multi-Domain Intelligence Dashboard")
st.subheader(f"Welcome back, {st.session_state['user'].username}!")
st.caption(
    "Monitor cyber incidents, datasets metadata, and IT tickets at a glance. "
    "Use the sidebar to navigate to detailed reports and administrative features."
)
st.divider()  # horizontal bar for better display

try:
    with get_connection() as conn:
        # Overview of the 3 csv files, each column for each csv
        col1, col2, col3 = st.columns(3)
        # Cyber Incidents column
        with col1:
            with st.container(border=True):  # a rectangular box with an border containing the below metrics
                cyber_incidents_df = get_all_cyber_incidents(conn)
                st.subheader("🛡️ Cyber Incidents")
                st.metric("Total Incidents", len(cyber_incidents_df['incident_id']))
                st.metric("Open Incidents", len(cyber_incidents_df[cyber_incidents_df['status'] == 'Open']['incident_id']))
                st.metric("Critical Incidents", len(cyber_incidents_df[cyber_incidents_df['severity'] == 'Critical']['incident_id']))
        # Datasets Metadata column
        with col2:
            with st.container(border=True):
                metadatas_df = get_all_datasets_metadata(conn)
                st.subheader("🗃️ Datasets Metadata")
                st.metric("Total Datasets", len(metadatas_df['dataset_id'].unique()))
                st.metric("Number of Uploaders", metadatas_df["uploaded_by"].nunique())
                st.metric("Avg Rows/Columns", f"{int(metadatas_df['rows'].mean())} / {int(metadatas_df['columns'].mean())}")
        # IT Tickets column
        with col3:
            with st.container(border=True):
                it_tickets_df = get_all_it_tickets(conn)
                st.subheader("🎫 IT Tickets")
                st.metric("Total Tickets", len(it_tickets_df['ticket_id']))
                st.metric("Open Tickets", len(it_tickets_df[it_tickets_df['status'] == 'Open']['ticket_id']))
                st.metric("In Progress", len(it_tickets_df[it_tickets_df['status'] == 'In Progress']['ticket_id']))

        st.divider()

        # ROLE-SPECIFIC FEATURES

        st.title("👤 My Profile")
        # Expander to show profile info (for both USER and ADMIN)
        with st.expander("View My Profile"):
            user = get_user(conn, st.session_state['user'].username)  # fetches the row from database for the username stored in session_state
            if user:  # if row fetched
                st.table({
                    "Username": [user.username],
                    "Role": [user.role],
                    "Email": [user.email],
                    "Phone": [user.phone_num],
                    "Failed Attempts": [user.failed_attempts],
                    "Locked": ["Yes" if user.locked else "No"]  # locked shown as 'Yes' or 'No' instead of 1 or 0
                })
            else:  # if username does not exist in database
                st.error("User not found.")

        # ADMIN ONLY features
        if st.session_state['user'].role == "ADMIN":
            st.title("🔧 Admin Features")

            # A table of log messages stored in app.log
            st.subheader("System Log Viewer")
            try:
                with open("app.log", "r") as f:  # opening in read mode
                    log_lines = f.readlines()

                # Parsing logs into structured rows
                log_data = []  # initialising empty list to store each log
                for line in log_lines:
                    parts = line.strip().split(" - ", 2)  # splitting into 3 parts: time, level, message
                    if len(parts) == 3:
                        log_data.append({"Time": parts[0], "Level": parts[1], "Message": parts[2]})  # appending the complete formatted log line to log_data

                # Converting the list log_data to a pandas DataFrame
                df_logs = pd.DataFrame(log_data)

                # Dividing the page into 2 parts
                col1, col2 = st.columns(2)
                # Left column with a level filter for the table using dropdown
                with col1:
                    level_filter = st.multiselect("Filter by Level", options=["All"] + list(df_logs["Level"].unique()), default=["All"])  # default filter is 'All'
                # Right column with a message filter using search box
                with col2:
                    keyword_filter = st.text_input("Search keyword in message")

                # Filtering according to the level filter
                if "All" in level_filter or not level_filter:
                    filtered_logs = df_logs.copy()
                else:
                    filtered_logs = df_logs[df_logs["Level"].isin(level_filter)]

                # Filtering according to the message filter
                if keyword_filter:
                    filtered_logs = filtered_logs[filtered_logs["Message"].str.contains(keyword_filter, case=False, na=False)]

                # Styling the DataFrame by adding colors according to the log level
                # Using pandas' styler object to format the DataFrame, mapping the lambda to every cell in the column 'Level'
                styled_logs = (
                    filtered_logs.style.map(  
                        lambda val: (
                            "background-color: #ff6961; color: #ffffff" if val == "ERROR"         # if level is ERROR, pastel red background, white text
                            else "background-color: #ffd1ad; color: #000000" if val == "WARNING"  # if level is WARNING, pastel orange background, black text
                            else "background-color: #e3fffe; color: #000000" if val == "INFO"     # if level is INFO, pastel blue background, black text
                            else ""                                                               # otherwise, no styling
                        ),
                        subset=["Level"]  # apply styling only to the column 'Level'
                    )
                    .set_properties(**{       # CSS properties for all other cells
                        "font-size": "13px"  # font size slightly smaller
                    })
                )

                # Displaying the table in Streamlit
                st.dataframe(styled_logs, width="stretch", height=400)

                # Caption for the table
                st.caption("System logs filtered by level and keyword.")

                # Converting the DataFrame to a CSV string and encodes it to uft-8 bytes. the column index is excluded.
                csv = filtered_logs.to_csv(index=False).encode('utf-8')

                # Download button for the filtered table
                if st.download_button(                     # creates the button
                    label="⬇️ Download filtered logs",    # label text on the button
                    data=csv,                              # the actual data to be downloaded
                    file_name="system_logs_filtered.csv",  # default name for the file to be downloaded
                    mime="text/csv"                        # specifies the file type to the browser
                ):
                    reset_activity()
            except FileNotFoundError:  # if app.log does not exist
                st.warning("No logs yet.")

            st.divider()
            
            # Search box used by all tables below (View All Users, View Admins, View Regular Users)
            search_text = st.text_input("🔍 Search by username", placeholder="Enter username").strip().lower()

            # Expander to show table of all users in the database
            with st.expander("View All Users"):
                all_users = get_all_users(conn)
                if all_users:  
                    df = pd.DataFrame(all_users, columns=["ID", "Username", "Password Hash", "Role", "Email", "Phone Number", "Failed Login Attempts", "Account Locked", "Profile Picture"])
                    
                    # Dropping database id column
                    df = df.drop(columns=["ID"])
                    # Removing the column 'hash' because this is sensitive info even admins should not see
                    df = df.drop(columns=["Password Hash"])  
                    # Displaying 'Yes' or 'No' instead of 1 or 0 for column 'Account Locked
                    df["Account Locked"] = df["Account Locked"].apply(lambda x: "Yes" if x else "No")
                    # Displaying 'Uploaded' or 'None' instead of image bytes for column 'Profile Picture'
                    df["Profile Picture"] = df["Profile Picture"].apply(lambda x: "Uploaded" if x else "None")

                    # Filtering usernames
                    if search_text:
                        df = df[ df["Username"].astype(str).str.lower().str.contains(search_text, na=False)]

                    # Sorting dataframe alphabetically
                    df = df.sort_values(by="Username", key=lambda col: col.str.lower())

                    # Displaying final dataframe
                    st.dataframe(df)
                else:
                    st.info("No users found.")  # to avoid empty display

            # Expander to show table of all admins in the database
            with st.expander("View Admins"):
                admins = get_admins(conn)
                if admins:
                    df = pd.DataFrame(admins, columns=["Username", "Role"])
                    if search_text:
                        df = df[df["Username"].astype(str).str.lower().str.contains(search_text, na=False)]

                    df = df.sort_values(by="Username", key=lambda col: col.str.lower())
                    st.dataframe(df)
                else:
                    st.info("No admins found.")

            # Expander to show table of all regular users (users who are not admins) in the database
            with st.expander("View Regular Users"):
                users = get_users(conn)
                if users:
                    df = pd.DataFrame(users, columns=["Username", "Role"])
                    if search_text:
                        df = df[df["Username"].astype(str).str.lower().str.contains(search_text, na=False)]

                    df = df.sort_values(by="Username", key=lambda col: col.str.lower())
                    st.dataframe(df)
                else:
                    st.info("No users found.")

            # Expander to update any user's username, requires the admin key to proceed
            # Only admins can update usernames to ensure consistency in the database.
            with st.expander("Update Username"):  
                with st.form("update_user_form"):  
                    old_name = st.text_input("Old Username")
                    new_name = st.text_input("New Username")
                    secret_key_input= st.text_input("Admin Secret Key", type="password")
                    submitted = st.form_submit_button("Update Username")
                    if submitted:  # if button clicked
                        reset_activity()
                        if secret_key_input == ADMIN_SECRET: # if button clicked and secret key is correct
                            success, message = update_username(conn, old_name, new_name)
                            if success:
                                st.toast(message, icon="✏️")
                                logging.info(f"Admin {st.session_state['user'].username} updated username {old_name} to {new_name}")
                            else:
                                st.error(message)
                                logging.error(f"Username Update failed: {message}")
                        else:  # if button clicked and secret key is incorrect
                            st.error("Invalid Admin Secret Key.")

            # Expander to delete any user from the database, requires the admin key to proceed
            # Only admins can delete to ensure consistency in the database.
            with st.expander("Delete User"):
                with st.form("delete_user_form"):   
                    del_name = st.text_input("Username to delete")
                    secret_key_input= st.text_input("Admin Secret Key", type="password")
                    submitted = st.form_submit_button("Delete User")
                    if submitted:   # if button clicked
                        reset_activity()
                        if secret_key_input == ADMIN_SECRET:   # if button clicked and secret key is correct
                            success, message = delete_user(conn, del_name)
                            if success:
                                st.toast(message, icon="🗑️")
                                logging.warning(f"Admin {st.session_state['user'].username} deleted user {del_name}")
                            else:
                                st.error(message)
                                logging.error(f"Deletion failed: {message}")
                        else:  # if button clicked and secret key is incorrect
                            st.error("Invalid Admin Secret Key.")

            # Expander to unlock locked accounts, requires secret key to proceed
            unlock_user = None
            with st.expander("Unlock User Account"):
                with st.form("unlock_user_form"):  
                    username = st.text_input("Username to unlock")
                    secret_key_input= st.text_input("Admin Secret Key", type="password")
                    submitted = st.form_submit_button("Unlock Account")
                    if submitted:   # if button clicked
                        reset_activity()
                        unlock_user = get_user(conn, username)
                        if unlock_user is not None:
                            if not unlock_user.is_locked():
                                st.error(f"User {username} is not locked.")
                            elif unlock_user.is_locked() and secret_key_input == ADMIN_SECRET:   # if button clicked, user is locked and secret key is correct
                                success, message = unlock_account(conn, username)
                                if success:
                                    st.toast(message, icon="🔓")
                                    logging.warning(f"Admin {st.session_state['user'].username} unlocked account {unlock_user.username}")
                                    email_success = send_account_unlocked_email(unlock_user.username, unlock_user.email)
                                    if not email_success:
                                        logging.warning(f"Account unlocked email could not be sent to {unlock_user.username}")
                                else:
                                    st.error(message)
                                    logging.error(f"Admin {st.session_state['user'].username} failed to unlock account {unlock_user.username}: {message}")
                            else:  # if button clicked and secret key is incorrect
                                st.error("Invalid Admin Secret Key.")
                        else:
                            st.error("User does not exist.")
    add_footer()      # footer
    reset_activity()  # reset inactivity timer every time the page reloads (click on expander, apply filter, etc)
except Exception as e:
    st.error(f"Database connection failed.")
    logging.error(f"Database connection failed: {e}")