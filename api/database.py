
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE = BASE_DIR / "taskflow.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():
    connection = get_db_connection()

    try:
        # Users table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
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
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                category TEXT DEFAULT 'Personal',
                due_date TEXT,
                due_time TEXT,
                completed INTEGER DEFAULT 0,
                reminder_sent INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Check existing user columns
        existing_user_columns = connection.execute(
            "PRAGMA table_info(users)"
        ).fetchall()

        user_column_names = [
            column["name"] for column in existing_user_columns
        ]

        # Add email reminder preference to existing users
        if "email_reminders" not in user_column_names:
            connection.execute("""
                ALTER TABLE users
                ADD COLUMN email_reminders INTEGER DEFAULT 1
            """)

        # Check existing task columns
        existing_task_columns = connection.execute(
            "PRAGMA table_info(tasks)"
        ).fetchall()

        task_column_names = [
            column["name"] for column in existing_task_columns
        ]

        # Add reminder tracking to existing tasks
        if "reminder_sent" not in task_column_names:
            connection.execute("""
                ALTER TABLE tasks
                ADD COLUMN reminder_sent INTEGER DEFAULT 0
            """)

        connection.commit()

    finally:
        connection.close()


if __name__ == "__main__":
    create_tables()
    print("TaskFlow database updated successfully!")
