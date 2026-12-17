import logging
import sqlite3

# Create users table
def create_user_table(conn):
    """Creates users table if it does not already exist."""

    try:
        cur = conn.cursor()
        sql = '''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT CHECK(role IN ('USER','ADMIN')) DEFAULT 'USER',
            email TEXT NOT NULL UNIQUE,
            phone_num TEXT NOT NULL,
            failed_attempts INTEGER DEFAULT 0,
            locked INTEGER DEFAULT 0,
            profile_picture BLOB
        );'''  # BLOB = Binary Large Object. profile_picture stores raw bytes of the image
        cur.execute(sql)
        conn.commit()
        logging.info("users table created or already exists.")
    except sqlite3.Error as e:
        logging.error(f"Failed to create users table: {e}")