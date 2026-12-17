import sqlite3
import logging
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "DATA"
DB_PATH = Path("/tmp/mdip_analytics.db")


def get_connection():
    """Return a local, rebuildable SQLite database for the read-only sample datasets.

    Account records are stored separately in Supabase. The analytics database is
    recreated from the checked-in CSV files whenever the hosting container starts.
    """
    try:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        for table, filename in (
            ("cyber_incidents", "cyber_incidents.csv"),
            ("datasets_metadata", "datasets_metadata.csv"),
            ("it_tickets", "it_tickets.csv"),
        ):
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if not exists:
                df = pd.read_csv(DATA_DIR / filename)
                df.to_sql(table, conn, if_exists="replace", index=False)
        conn.commit()
        return conn
    except Exception as exc:
        logging.exception("Analytics database connection failed")
        raise
