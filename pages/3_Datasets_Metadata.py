import logging

import streamlit as st
import plotly.express as px

from Home import check_session_timeout, reset_activity, initialise_session_state, require_login, initialise_sidebar, log_page_visit, add_background, button_color, add_footer
from app_model.metadatas import migrate_datasets_metadata, get_all_datasets_metadata
from app_model.db import get_connection


# Configuring the page
st.set_page_config(
    page_title="Datasets Metadata Dashboard",
    page_icon="🗃️",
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
    log_page_visit("Datasets Metadata Dashboard")

try:
    with get_connection() as conn:
        # Checking if session_state has a flag 'migrated_datasets_metadata'. If it doesn't exist or is False, migration not done yet.
        if not st.session_state.get("migrated_datasets_metadata", False):
            # Migrating and querying datasets_metadata.csv
            success, message = migrate_datasets_metadata(conn)
            if success:
                st.session_state["migrated_datasets_metadata"] = True

        # Creating a DataFrame with the datasets_metadata retrieved
        data = get_all_datasets_metadata(conn)

        st.title("🗃️ Datasets Metadata Dashboard")
        st.caption("Use the sidebar filters to explore specific uploaders.")

        st.divider()

        # Sidebar filter for uploaded_by
        uploaded_by_filter = st.sidebar.multiselect("Filter by uploader", data["uploaded_by"].unique())
        if uploaded_by_filter:  # the dataframe includes only rows with the uploaders chosen
            data = data[data["uploaded_by"].isin(uploaded_by_filter)]

        col1,col2, col3 = st.columns(3)

        # Bar chart
        with col1:
            st.subheader("📊 Dataset Sizes (Rows)")
            st.bar_chart(data.set_index('name')['rows'], height=450)
            st.caption("This bar chart shows dataset sizes by number of rows.")
            st.write("")
            st.write("The bar chart above shows the sizes of datasets in terms of rows. Some datasets are more complex, with higher column counts indicating richer structures.")

        # Pie chart showing proportions of datasets by uploader
        with col2:
            st.subheader("◴ Uploader Distribution")
            uploader_counts = data['uploaded_by'].value_counts().reset_index()     # count the number of datasets by uploader
            uploader_counts.columns = ['Uploader', 'Count']                        # rename columns
            fig = px.pie(uploader_counts, names='Uploader', values='Count')
            fig.update_traces(textinfo='percent+label')
            st.plotly_chart(fig)
            st.caption("This pie chart shows the proportion of datasets metadata by uploader..")
            st.write("")
            st.write("""
            The pie chart displays the distribution of metadata by different uploaders.
            The majority of datasets metadata was uploaded by data_scientist.""")

        # Scatter plot using Plotly Express
        with col3:
            st.subheader("🔵 Size Scatter Plot")
            fig = px.scatter(
                data,
                x="columns",
                y="rows",
                color="uploaded_by",
                size=data["rows"].clip(upper=50000) / 1000,   # scale down the size for better visualisation
                hover_name="name",   
                labels={"columns": "Columns", "rows": "Rows"}   # custom axis labels
            )
            st.plotly_chart(fig)
            st.caption("This scatter plot shows dataset Rows vs Columns, coloured by uploader.")
            st.write("")
            st.write("The scatter plot above visualises the relationship between rows and columns, coloured by uploader. Bigger datasets vary in complexity, and uploader roles highlight distinct contribution patterns.")

        st.divider()

        # Table of all datasets metadata with uploader filter
        st.subheader("🗂️ Datasets Metadata Records")

        # Creating a multiselect filter on 'uploaded_by'
        source_filter = st.multiselect("Select Uploaders", options=["All"] + list(data["uploaded_by"].unique()), default=["All"])

        # Creating a dataframe with the filter selected
        if "All" in source_filter or not source_filter:
            filtered_data = data
        else:
            filtered_data = data[data["uploaded_by"].isin(source_filter)]

        # # Copying the filtered dataframe
        display_data = filtered_data.copy()

        # Renaming the column names for aesthetics
        display_data = display_data.rename(columns={
            "dataset_id": "Dataset ID",
            "name": "Dataset Name",
            "rows": "Rows",
            "columns": "Columns",
            "uploaded_by": "Uploaded By",
            "upload_date": "Upload Date"
        })

        # Formatting columns 'Rows' and 'Columns' to use commas as thousands seperators
        display_data["Rows"] = display_data["Rows"].apply(lambda x: f"{x:,}")
        display_data["Columns"] = display_data["Columns"].apply(lambda x: f"{x:,}")

        # Styling the DataFrame by adding colors according to the uploader
        # Using pandas' styler object to format the DataFrame, mapping the lambda to every cell in the column 'Uploaded By'
        styled_data = (
            display_data.style.map(  
                lambda val: (
                    "background-color: #e8f7da; color: #000000" if val == "data_scientist"      # if uploader is data_scientist, pastel green background, black text
                    else "background-color: #ffd1ad; color: #000000" if val == "cyber_admin"    # if uploader is cyber_admin, pastel orange background, black text
                    else "background-color: #e3fffe; color: #000000" if val == "it_admin"       # if uploader is it_admin, pastel blue background, black text
                    else ""                                                                     # otherwise, no styling
                ),
                subset=["Uploaded By"]  # apply styling only to the column 'Uploaded By'
            )
            .set_properties(**{       # CSS properties for all other cells
                "font-size": "13px"   # font size slightly smaller
            })
        )

        # Displaying the dataframe in Streamlit
        st.dataframe(styled_data, width="stretch")

        # Caption for the dataframe
        st.caption("Table of dataset metadata filtered by uploader.")

        # Converting the DataFrame to a CSV string and encodes it to uft-8 bytes. the column index is excluded.
        csv = filtered_data.to_csv(index=False).encode('utf-8')

        # Download button for the filtered table
        if st.download_button(                                 # creates the button
            label="⬇️ Download filtered Datasets Metadata",   # label text on the button
            data=csv,                                          # the actual data to be downloaded
            file_name="datasets_metadata_filtered.csv",        # default name for the file to be downloaded
            mime="text/csv"                                    # specifies the file type to the browser
        ):
            reset_activity()

        st.write("")
        st.write(" The table provides a full overview of dataset properties, enabling quick comparison of size, structure, and uploader.")
        add_footer()       # footer
        reset_activity()   # reset inactivity timer every time the page reloads (apply filter, etc)
except Exception as e:
    st.error("Database connection failed.")
    logging.error(f"Database connection failed: {e}")