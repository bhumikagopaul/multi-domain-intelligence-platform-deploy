import pandas as pd
import logging
from pathlib import Path

# CSV → SQLite migration using pandas
def migrate_datasets_metadata(conn):
    """Converts datasets_metadata.csv to SQLite format."""
    try:
        # Start transaction
        conn.execute("BEGIN")

        # Reading datasets_metadata.csv into a pandas DataFrame
        data = pd.read_csv(Path(__file__).resolve().parent.parent / 'DATA' / 'datasets_metadata.csv')

        # Cleaning each field by converting to a string using .astype("string") then removing whitespace
        data['name'] = data['name'].astype("string").str.strip()
        data['uploaded_by'] = data['uploaded_by'].astype("string").str.strip()

        # Cleaning dataset_id to numeric form
        data['dataset_id'] = pd.to_numeric(data['dataset_id'], errors="coerce")  # coerce makes invalid values become NaN

        # Logging invalid ids
        invalid_ids = data['dataset_id'].isna().sum()   # finding total invalid ids
        if invalid_ids > 0:
            logging.warning(f"{invalid_ids} invalid dataset_id in datasets_metadata.csv")

        # Dropping duplicate dataset_id to ensure unique rows, keeping only the first occurrence
        num_original = len(data)
        data = data.drop_duplicates(subset=['dataset_id'])
        num_dropped = num_original - len(data)
        if num_dropped > 0:
            logging.warning(f"{num_dropped} duplicate dataset_id rows dropped")

        # Converting rows and columns to numeric values, invalid values become NaN
        data['rows'] = pd.to_numeric(data['rows'], errors='coerce')
        data['columns'] = pd.to_numeric(data['columns'], errors='coerce')

        # Converting upload_date to datetime
        data['upload_date'] = pd.to_datetime(data['upload_date'], errors='coerce')  # coerce makes invalid values become NaT

        # Writing cleaned data to SQLite
        data.to_sql('datasets_metadata', conn, if_exists='replace', index=False) # if table already exists, drop and recreate it. Exclude DataFrame index column from the table.

        conn.commit()

        logging.info(f"Migration complete: {len(data)} rows inserted into datasets_metadata table")
        return True, "datasets_metadata.csv migration successful."
    except Exception as e:
        conn.rollback()  # undo any partial changes if migration fails
        logging.error(f"Failed to migrate datasets_metadata.csv: {e}")
        return False, "datasets_metadata.csv migration failed."

# Querying SQLite into a DataFrame
def get_all_datasets_metadata(conn):
    """Fetches all rows from datasets_metadata table and returns it as a dataframe."""

    # Reading the entire datasets_metadata table into a DataFrame
    sql = 'SELECT * FROM datasets_metadata'
    return pd.read_sql(sql, conn)