import pandas as pd
import logging
from pathlib import Path

# CSV → SQLite migration using pandas
def migrate_it_tickets(conn):
    """Converts it_tickets.csv to SQLite format."""
    try:
        # Start transaction
        conn.execute("BEGIN")

        # Reading it_tickets.csv into a pandas DataFrame
        data = pd.read_csv(Path(__file__).resolve().parent.parent / 'DATA' / 'it_tickets.csv')    

        # Cleaning each field by converting to a string using .astype("string") then removing whitespace
        for column in ['priority', 'status', 'description', 'assigned_to']:
            data[column] = data[column].astype("string").str.strip()

        # Cleaning ticket_id to numeric form
        data['ticket_id'] = pd.to_numeric(data['ticket_id'], errors="coerce")  # coerce makes invalid values become NaN

        # Logging invalid ids
        invalid_ids = data['ticket_id'].isna().sum()  # finding total invalid ids
        if invalid_ids > 0:
            logging.warning(f"{invalid_ids} invalid ticket_id in it_tickets.csv")

        # Dropping duplicate ticket_id to ensure unique rows, keeping only the first occurrence
        num_original = len(data)
        data = data.drop_duplicates(subset=['ticket_id'])
        num_dropped = num_original - len(data)
        if num_dropped > 0:
            logging.warning(f"{num_dropped} duplicate ticket_id rows dropped")

        # Converting created_at to datetime
        data['created_at'] = pd.to_datetime(data['created_at'], errors='coerce')  # coerce makes invalid values become NaT

        # Ensuring resolution_time_hours is numeric, invalid values become NaN
        data['resolution_time_hours'] = pd.to_numeric(data['resolution_time_hours'], errors='coerce')

        # Writing cleaned data to SQLite
        data.to_sql('it_tickets', conn, if_exists='replace', index=False) # if table already exists, drop and recreate it. Exclude DataFrame index column from the table.

        conn.commit()

        logging.info(f"Migration complete: {len(data)} rows inserted into it_tickets table")
        return True, "it_tickets.csv migration successful."
    except Exception as e:
        conn.rollback()   # undo any partial changes if migration fails
        logging.error(f"Failed to migrate it_tickets.csv: {e}")
        return False, "it_tickets.csv migration failed."

# Querying SQLite into a DataFrame
def get_all_it_tickets(conn):
    """Fetches all rows from it_tickets table and returns it as a dataframe."""

    # Reading the entire it_tickets table into a DataFrame
    sql = 'SELECT * FROM it_tickets'
    return pd.read_sql(sql, conn)