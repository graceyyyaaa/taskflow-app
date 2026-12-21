
import sqlite3

from pathlib import Path
from api.database import get_db_connection


BASE_DIR = Path(__file__).resolve().parent
SQLITE_DATABASE = BASE_DIR / "taskflow.db"


def migrate_data():

    if not SQLITE_DATABASE.exists():
        print("SQLite database was not found.")
        return

    # Connect to the original SQLite database
    sqlite_connection = sqlite3.connect(SQLITE_DATABASE)
    sqlite_connection.row_factory = sqlite3.Row

    # Connect to Supabase PostgreSQL
    postgres_connection = get_db_connection()

    try:
        users = sqlite_connection.execute(
            "SELECT * FROM users"
        ).fetchall()

        tasks = sqlite_connection.execute(
            "SELECT * FROM tasks"
        ).fetchall()

        print(f"Found {len(users)} users.")
        print(f"Found {len(tasks)} tasks.")

        # Stop if destination is not empty
        existing_users = postgres_connection.execute(
            "SELECT COUNT(*) AS total FROM users"
        ).fetchone()["total"]

        existing_tasks = postgres_connection.execute(
            "SELECT COUNT(*) AS total FROM tasks"
        ).fetchone()["total"]

        if existing_users > 0 or existing_tasks > 0:
            print("Supabase is not empty. Migration cancelled.")
            return

        # Migrate users
        for user in users:
            postgres_connection.execute("""
                INSERT INTO users (
                    id,
                    google_id,
                    name,
                    email,
                    picture,
                    email_reminders
                )
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                user["id"],
                user["google_id"],
                user["name"],
                user["email"],
                user["picture"],
                user["email_reminders"]
                if "email_reminders" in user.keys() else 1
            ))

        # Migrate tasks
        for task in tasks:
            postgres_connection.execute("""
                INSERT INTO tasks (
                    id,
                    user_id,
                    title,
                    category,
                    due_date,
                    due_time,
                    completed,
                    reminder_sent,
                    created_at
                )
                VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
            """, (
                task["id"],
                task["user_id"],
                task["title"],
                task["category"],
                task["due_date"],
                task["due_time"],
                task["completed"],
                task["reminder_sent"]
                if "reminder_sent" in task.keys() else 0,
                task["created_at"]
            ))

        # Update PostgreSQL ID sequences
        postgres_connection.execute("""
            SELECT setval(
                pg_get_serial_sequence('users', 'id'),
                COALESCE((SELECT MAX(id) FROM users), 1),
                EXISTS(SELECT 1 FROM users)
            )
        """)

        postgres_connection.execute("""
            SELECT setval(
                pg_get_serial_sequence('tasks', 'id'),
                COALESCE((SELECT MAX(id) FROM tasks), 1),
                EXISTS(SELECT 1 FROM tasks)
            )
        """)

        postgres_connection.commit()

        print("\nMigration completed successfully!")
        print(f"Users transferred: {len(users)}")
        print(f"Tasks transferred: {len(tasks)}")

    except Exception as error:
        postgres_connection.rollback()
        print("Migration failed:", error)

    finally:
        sqlite_connection.close()
        postgres_connection.close()


if __name__ == "__main__":
    migrate_data()
