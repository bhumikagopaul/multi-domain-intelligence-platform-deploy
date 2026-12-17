import pandas as pd
import logging
from pathlib import Path

# CSV → SQLite migration using pandas
def migrate_cyber_incidents(conn):
    """Converts cyber_incidents.csv to SQLite format."""

    try:  # to catch any errors
        # Start transaction
        conn.execute("BEGIN")

        # Reading cyber_incidents.csv into a pandas DataFrame
        data = pd.read_csv(Path(__file__).resolve().parent.parent / 'DATA' / 'cyber_incidents.csv')

        # Cleaning each field by converting to a string using .astype("string") then removing whitespace
        for column in ['severity', 'category', 'status', 'description']:
            data[column] = data[column].astype("string").str.strip()

        # Cleaning incident_id to numeric form
        data['incident_id'] = pd.to_numeric(data['incident_id'], errors="coerce")  # coerce makes invalid values become NaN

        # Logging invalid ids
        invalid_ids = data['incident_id'].isna().sum()  # finding total of invalid ids
        if invalid_ids > 0:
            logging.warning(f"{invalid_ids} invalid incident_id in cyber_incidents.csv")

        # Dropping duplicate incident_ids to ensure unique rows, keeping only the first occurrence
        num_original = len(data)
        data = data.drop_duplicates(subset=['incident_id'])
        num_dropped = num_original - len(data)
        if num_dropped > 0:
            logging.warning(f"{num_dropped} duplicate incident_id rows dropped")

        # Cleaning and converting timestamp to a datetime object
        data['timestamp'] = data['timestamp'].astype("string").str.strip()
        data['timestamp'] = data['timestamp'].str.replace(r'(\.\d+)$', '', regex=True)  # removing trailing fractional seconds (dot followed by digits at the end of the string)
        data['timestamp'] = pd.to_datetime(data['timestamp'], errors="coerce")

        # Logging invalid timestamps
        invalid_timestamps = data['timestamp'].isna().sum()   # finding total of invalid timestamps
        if invalid_timestamps > 0:
            logging.warning(f"{invalid_timestamps} invalid timestamps in cyber_incidents.csv")

        # Writing cleaned data to SQLite
        data.to_sql('cyber_incidents', conn, if_exists='replace', index=False)  # if table already exists, drop and recreate it. Exclude DataFrame index column from the table.

        conn.commit()

        logging.info(f"Migration complete: {len(data)} rows inserted into cyber_incidents table")
        return True, "cyber_incidents.csv migration successful."
    except Exception as e:
        conn.rollback()   # undo any partial changes if migration fails
        logging.error(f"Failed to migrate cyber_incidents.csv: {e}")
        return False, "cyber_incidents.csv migration failed."

# Querying SQLite into a DataFrame
def get_all_cyber_incidents(conn):
    """Fetches all rows from cyber_incidents table and returns it as a dataframe."""

    # Reading the entire cyber_incidents table into a DataFrame
    sql = 'SELECT * FROM cyber_incidents'
    return pd.read_sql(sql, conn)