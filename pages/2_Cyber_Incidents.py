import logging

import streamlit as st
import pandas as pd
import plotly.express as px

from Home import check_session_timeout, reset_activity, initialise_session_state, require_login, initialise_sidebar, log_page_visit, add_background, button_color, add_footer
from app_model.cyber_incidents import migrate_cyber_incidents, get_all_cyber_incidents
from app_model.db import get_connection


# Configuring the page
st.set_page_config(
    page_title="Cyber Incidents Dashboard",
    page_icon="🛡️",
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
    log_page_visit("Cyber Incidents Dashboard")

try:
    with get_connection() as conn:
        # Checking if session_state has a flag 'migrated_cyber_incidents'. If it doesn't exist or is False, migration not done yet.
        if not st.session_state.get("migrated_cyber_incidents", False):
            # Migrating and querying cyber_incidents.csv
            success, message = migrate_cyber_incidents(conn)
            if success:
                st.session_state["migrated_cyber_incidents"] = True
        
        # Creating a DataFrame with the cyber_incidents retrieved
        data = get_all_cyber_incidents(conn)

        st.title("🛡️ Cyber Incidents Dashboard")
        st.caption("Use the sidebar filters to explore specific severities.")

        st.divider()

        # Sidebar filter for severity
        severity_filter = st.sidebar.multiselect("Filter by severity", data["severity"].unique())
        if severity_filter:  # the dataframe includes only rows with the severities chosen
            data = data[data["severity"].isin(severity_filter)]
            
        # Splitting the page into two columns of equal size
        col1, col2 = st.columns(2)

        # Left column with bar chart
        with col1:
            st.subheader("📊 Incidents by Category")
            st.bar_chart(data['category'].value_counts())
            st.caption("This bar chart shows the distribution of cyber incidents across different categories.")

        # Right column with line chart
        with col2:
            st.subheader("📈 Incidents Over Time")
            data['timestamp'] = pd.to_datetime(data['timestamp'])                      # convert timestamp column from string to a datetime object
            data['year'] = data['timestamp'].dt.year                                   # extract the year from the timestamp
            yearly_counts = data.groupby('year')['incident_id'].count().reset_index()  # group by year and count incidents
            yearly_counts.columns = ['Year', 'Incidents']                              # rename columns
            yearly_counts['Year'] = yearly_counts['Year'].astype(str)                  # convert year to string for more appropriate labels without decimals
            st.line_chart(yearly_counts.set_index('Year'))
            st.caption("This line chart shows the trend of cyber incidents over time.")

        st.write("")
        st.write("""
        The bar chart displays the distribution of incidents across different categories , while the line chart above shows the trend of cyber incidents over time.

        Most incidents cluster around a few dominant categories, highlighting key areas of vulnerability.
        The yearly trend shows fluctuations, with certain years experiencing noticeable spikes in incident volume.
        """)

        st.divider()

        # Pie chart showing proportions of incident status
        st.subheader("◴ Incidents Status Distribution")
        status_counts = data['status'].value_counts().reset_index()        # count the number of incidents in each status category
        status_counts.columns = ['Status', 'Count']                        # rename columns
        fig = px.pie(status_counts, names='Status', values='Count')
        fig.update_traces(textinfo='percent+label')
        st.plotly_chart(fig)
        st.caption("This pie chart shows the proportion of incidents by status.")
        st.write("")
        st.write("""
        This pie chart displays the percentage distribution of incidents across different status categories.
        It highlights the relative share of open, in-progress, and resolved cases, making it easy to see which status dominates.
        """)

        st.divider()
        
        # Table of all cyber incidents with status filter
        st.subheader("🗂️ Cyber Incident Records")

        # Creating a multiselect filter on 'status'
        status_filter = st.multiselect("Select Status", options=["All"] + list(data["status"].unique()), default=["All"])

        # Creating a dataframe with the filter selected
        if "All" in status_filter or not status_filter:
            filtered_data = data
        else:
            filtered_data = data[data["status"].isin(status_filter)]

        # Copying the filtered dataframe
        display_data = filtered_data.copy()

        # Renaming the column names for aesthetics
        display_data = display_data.rename(columns={
            "incident_id": "Incident ID",
            "timestamp": "Timestamp",
            "severity": "Severity",
            "category": "Category",
            "status": "Status",
            "description": "Description",
            "year": "Year"
        })

        # Styling the DataFrame by adding colors according to the severity
        # Using pandas' styler object to format the DataFrame, mapping the lambda to every cell in the column 'Severity'
        styled_data = (
            display_data.style.map(  
                lambda val: (
                    "background-color: #ff6961; color: #ffffff" if val == "Critical"      # if severity is Critical, pastel red background, white text
                    else "background-color: #ffd1ad; color: #000000" if val == "High"     # if severity is High, pastel orange background, black text
                    else "background-color: #fffeeb; color: #000000" if val == "Medium"   # if severity is Medium, pastel yellow background, black text
                    else "background-color: #e8f7da; color: #000000" if val == "Low"      # if severity is Low, pastel green background, black text
                    else ""                                                               # otherwise, no styling
                ),
                subset=["Severity"]  # apply styling only to the column 'Severity'
            )
            .set_properties(**{       # CSS properties for all other cells
                "font-size": "13px"   # font size slightly smaller
            })
        )

        # Displaying the dataframe in Streamlit
        st.dataframe(styled_data, width="stretch", height=400)

        # Caption for the dataframe
        st.caption("Table of cyber incidents filtered by status.")

        # Converting the DataFrame to a CSV string and encodes it to uft-8 bytes. the column index is excluded.
        csv = filtered_data.to_csv(index=False).encode('utf-8')

        # Download button for the filtered table
        if st.download_button(                               # creates the button
            label="⬇️ Download filtered Cyber Incidents",   # label text on the button
            data=csv,                                        # the actual data to be downloaded
            file_name="cyber_incidents_filtered.csv",        # default name for the file to be downloaded
            mime="text/csv"                                  # specifies the file type to the browser
        ):
            reset_activity()

        st.write("")
        st.write("The table provides a detailed view of each incident, allowing quick filtering by status for operational tracking.")
        add_footer()       # footer
        reset_activity()   # reset inactivity timer every time the page reloads (apply filter, etc)
except Exception as e:
    st.error("Database connection failed.")
    logging.error(f"Database connection failed: {e}")