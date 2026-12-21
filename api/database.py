import os
import psycopg

from pathlib import Path
from dotenv import load_dotenv
from psycopg.rows import dict_row


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

# =========================================
# DATABASE CONNECTION
# =========================================

def get_db_connection():

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is missing from your environment."
        )

    connection = psycopg.connect(
        database_url,
        row_factory=dict_row
    )

    return connection


# =========================================
# CREATE DATABASE TABLES
# =========================================

def create_tables():

    connection = get_db_connection()

    try:
        # Users table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY,
                google_id TEXT UNIQUE NOT NULL,
                name TEXT,
                email TEXT UNIQUE NOT NULL,
                picture TEXT,
                email_reminders INTEGER DEFAULT 1
            )
        """)

        # Tasks table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                title TEXT NOT NULL,
                category TEXT DEFAULT 'Personal',
                due_date TEXT,
                due_time TEXT,
                completed INTEGER DEFAULT 0,
                reminder_sent INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                REFERENCES users(id)
                ON DELETE CASCADE
            )
        """)

        # Ensure existing tables have required columns
        connection.execute("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS email_reminders
            INTEGER DEFAULT 1
        """)

        connection.execute("""
            ALTER TABLE tasks
            ADD COLUMN IF NOT EXISTS reminder_sent
            INTEGER DEFAULT 0
        """)

        connection.commit()

        print("TaskFlow PostgreSQL tables are ready!")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# =========================================
# TEST DATABASE CONNECTION
# =========================================

if __name__ == "__main__":

    try:
        create_tables()

        connection = get_db_connection()

        result = connection.execute(
            "SELECT current_database() AS database_name"
        ).fetchone()

        print("Connected successfully!")
        print("Database:", result["database_name"])

        connection.close()

    except Exception as error:
        print("Database connection failed.")
        print(error)
