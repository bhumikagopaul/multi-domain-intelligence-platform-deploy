import logging

import streamlit as st
import pandas as pd
import plotly.express as px

from Home import check_session_timeout, reset_activity, initialise_session_state, require_login, initialise_sidebar, log_page_visit, add_background, button_color, add_footer
from app_model.it_tickets import migrate_it_tickets, get_all_it_tickets
from app_model.db import get_connection


# Configuring the page
st.set_page_config(
    page_title="IT Tickets Dashboard",
    page_icon="🎫",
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


# Checking is user is logged in and displaying welcome message for the specific page
if require_login():
    log_page_visit("IT Tickets Dashboard")

try:
    with get_connection() as conn:
        # Checking if session_state has a flag 'migrated_it_tickets'. If it doesn't exist or is False, migration not done yet.
        if not st.session_state.get("migrated_it_tickets", False):
            # Migrating and querying it_tickets.csv
            success, message = migrate_it_tickets(conn)
            if success:
                st.session_state["migrated_it_tickets"] = True

        # Creating a DataFrame with the it_tickets retrieved
        data = get_all_it_tickets(conn)

        st.title("🎫 IT Tickets Dashboard")
        st.caption("Use the sidebar filters to explore specific statuses.")

        st.divider()

        # Sidebar filter for status
        status_filter = st.sidebar.multiselect("Filter by status", data["status"].unique())
        if status_filter:  # the dataframe includes only rows with the statuses chosen
            data = data[data["status"].isin(status_filter)]

        # Pie chart for showing ticket status distribution
        st.subheader("◴ Ticket Status Distribution")
        status_counts = data['status'].value_counts().reset_index()        # count the number of tickets in each status category
        status_counts.columns = ['Status', 'Count']                        # rename columns
        fig = px.pie(status_counts, names='Status', values='Count')
        fig.update_traces(textinfo='percent+label')
        st.plotly_chart(fig)
        st.caption("This pie chart shows the proportion of tickets by status.")
        st.write("")
        st.write("""
        The pie chart displays the distribution of tickets across different statuses.
        The majority of tickets are resolved, but open and in-progress cases reveal ongoing workload.""")

        st.divider()

        # Splitting the page into two columns
        col1, col2 = st.columns(2)

        # Left column with histogram
        with col1:
            # Counting the number of tickets in each priority category
            priority_counts = data['priority'].value_counts().reset_index()
            priority_counts.columns = ['Priority', 'Count']
            # Creating histogram
            fig = px.bar(priority_counts, x='Priority', y='Count', color='Priority', title="Ticket Priority Distribution")
            # Displaying histogram in Streamlit
            st.subheader("📊 Ticket Priority Distribution")
            st.plotly_chart(fig, height=350)
            st.caption("This histogram shows the number of tickets by priority level.")

        # Right column with line chart
        with col2:
            st.subheader("📈 Tickets Over Time")
            data['created_at'] = pd.to_datetime(data['created_at'])            # convert created_at column from string to a datetime object
            data['month'] = data['created_at'].dt.to_period('M').astype(str)   # extract the month
            monthly_counts = data.groupby('month')['ticket_id'].count()        # group by month and count tickets using ticket_id (unique)
            monthly_counts = monthly_counts.rename("Tickets")                  # rename to "Tickets" for better display
            st.line_chart(monthly_counts)
            st.caption("This line chart shows the monthly trend of IT tickets.")

        st.write("")
        st.write("""
                    The histogram displays the distribution of tickets across different priorities, while the line chart above shows the trend of IT tickets over time.
                    
                    The majority of tickets are of medium priority.
                    Monthly ticket creation shows peaks in mid-year, reflecting periods of higher IT demand.
        """)

        st.divider()

        # Table of all it tickets with priority filter
        st.subheader("🗂️ IT Ticket Records")

        # Creating a multiselect filter on 'priority'
        priority_filter = st.multiselect("Select Priorities", options=["All"] + list(data["priority"].unique()), default=["All"])

        # Creating a dataframe with the filter selected
        if "All" in priority_filter or not priority_filter:
            filtered_data = data
        else:
            filtered_data = data[data["priority"].isin(priority_filter)]

        # Copying the filtered dataframe
        display_data = filtered_data.copy()

        # Renaming the column names for aesthetics
        display_data = display_data.rename(columns={
            "ticket_id": "Ticket ID",
            "priority": "Priority",
            "description": "Description",
            "status": "Status",
            "assigned_to": "Assigned To",
            "created_at": "Created At",
            "resolution_time_hours": "Resolution Time (hrs)"
        })

        # Styling the DataFrame by adding colors according to the priority and status
        # Using pandas' styler object to format the DataFrame, mapping the lambda to every cell in the columns 'Priority' and 'Status'
        styled_data = (
            display_data.style.map(  
                lambda val: (
                    "background-color: #ff6961; color: #ffffff" if val == "Critical"      # if priority is Critical, pastel red background, white text
                    else "background-color: #ffd1ad; color: #000000" if val == "High"     # if priority is High, pastel orange background, black text
                    else "background-color: #fffeeb; color: #000000" if val == "Medium"   # if priority is Medium, pastel yellow background, black text
                    else "background-color: #e8f7da; color: #000000" if val == "Low"      # if priority is Low, pastel green background, black text
                    else ""                                                               # otherwise, no styling
                ),
                subset=["Priority"]  # apply styling only to the column 'Priority'
            )
            .map(
                lambda val: (
                    "background-color: #e3fffe; color: #000000" if val == "Open"                   # if status is Open, pastel blue background, black text
                    else "background-color: #fffeeb; color: #000000" if val == "In Progress"       # if status is In Progress, pastel yellow background, black text
                    else "background-color: #e8f7da; color: #000000" if val == "Resolved"          # if status is Resolved, pastel green background, black text
                    else "background-color: #ffd1ad; color: #000000" if val == "Waiting for User"  # if status is Waiting for User, pastel orange background, black text
                    else ""                                                                        # otherwise, no styling
                ),
                subset=["Status"]   # apply styling only to the column 'Status'
            )
            .set_properties(**{       # CSS properties for all other cells
                "font-size": "13px"   # font size slightly smaller
            })
        )

        # # Displaying the dataframe in Streamlit
        st.dataframe(styled_data, width="stretch", height=400)

        # Caption for the dataframe
        st.caption("Table of IT tickets filtered by priority.")

        # Converting the DataFrame to a CSV string and encodes it to uft-8 bytes. the column index is excluded.
        csv = filtered_data.to_csv(index=False).encode('utf-8')

        # Download button for the filtered table
        if st.download_button(  # creates the button
            label="⬇️ Download filtered IT Tickets",  # label text on the button
            data=csv,  # the actual data to be downloaded
            file_name="it_tickets_filtered.csv",  # default name for the file to be downloaded
            mime="text/csv"   # specifies the file type to the browser
        ):
            reset_activity()

        st.write("")
        st.write("The table enables inspection of ticket details, including priority and resolution time, for performance monitoring.")
        add_footer()       # footer
        reset_activity()   # reset inactivity timer every time the page reloads (apply filter, etc)
except Exception as e:
    st.error("Database connection failed.")
    logging.error(f"Database connection failed: {e}")