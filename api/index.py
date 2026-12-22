
import os
import html
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import resend

from flask import (
    Flask,
    redirect,
    url_for,
    session,
    send_from_directory,
    jsonify,
    request
)

from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
from apscheduler.schedulers.background import BackgroundScheduler

from api.database import get_db_connection, create_tables


# =========================================
# PROJECT CONFIGURATION
# =========================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

CATEGORIES = [
    "Personal",
    "Work",
    "School",
    "Shopping",
    "Health",
    "Other",
]

MAX_TITLE_LENGTH = 150
MAX_CATEGORY_LENGTH = 50


# =========================================
# EMAIL CONFIGURATION
# =========================================

RESEND_API_KEY = os.getenv("RESEND_API_KEY")

if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY

EMAIL_SENDER = "TaskFlow <onboarding@resend.dev>"

APP_TIMEZONE = ZoneInfo("Africa/Accra")


# =========================================
# CREATE FLASK APPLICATION
# =========================================

app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.getenv("COOKIE_SECURE", "false").lower() == "true"
    ),
    SESSION_COOKIE_PATH="/",
)

if not app.secret_key:
    raise RuntimeError(
        "FLASK_SECRET_KEY is missing from your .env file."
    )

create_tables()


# =========================================
# GOOGLE OAUTH CONFIGURATION
# =========================================

oauth = OAuth(app)

google = oauth.register(
    name="google",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url=(
        "https://accounts.google.com/.well-known/openid-configuration"
    ),
    client_kwargs={
        "scope": "openid email profile"
    }
)


# =========================================
# AUTHENTICATION HELPERS
# =========================================

def credentials_available():
    return all([
        app.secret_key,
        os.getenv("GOOGLE_CLIENT_ID"),
        os.getenv("GOOGLE_CLIENT_SECRET")
    ])


def login_required():
    return "user_id" in session


def login_error():
    return jsonify({
        "error": "Please log in first."
    }), 401


# =========================================
# INPUT VALIDATION HELPERS
# =========================================

def get_json_data():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    return data


def validate_task_data(data, editing=False):

    if not isinstance(data, dict):
        return None, "Invalid request data."

    title = data.get("title")

    if not isinstance(title, str):
        return None, "Task title is required."

    title = title.strip()

    if not title:
        return None, "Task title is required."

    if len(title) > MAX_TITLE_LENGTH:
        return None, (
            f"Task title cannot exceed {MAX_TITLE_LENGTH} characters."
        )

    category = data.get("category")

    if category is None and not editing:
        category = "Personal"

    if not isinstance(category, str):
        return None, "Please select a valid task category."

    category = category.strip()

    if not category:
        return None, "Task category is required."

    if len(category) > MAX_CATEGORY_LENGTH:
        return None, (
            f"Category cannot exceed {MAX_CATEGORY_LENGTH} characters."
        )

    if category not in CATEGORIES:
        return None, "Please select a valid task category."

    due_date = data.get("due_date")
    due_time = data.get("due_time")

    if due_date == "":
        due_date = None

    if due_time == "":
        due_time = None

    if due_date is not None:

        if not isinstance(due_date, str):
            return None, "Invalid due date."

        try:
            datetime.strptime(due_date, "%Y-%m-%d")
        except ValueError:
            return None, "Please enter a valid due date."

    if due_time is not None:

        if not isinstance(due_time, str):
            return None, "Invalid due time."

        try:
            datetime.strptime(due_time, "%H:%M")
        except ValueError:
            return None, "Invalid due time."

        if due_date is None:
            return None, "A due date is required when entering a due time."

    return {
        "title": title,
        "category": category,
        "due_date": due_date,
        "due_time": due_time,
    }, None


# =========================================
# DATE AND TIME HELPERS
# =========================================

def parse_created_at(value):

    if not value:
        return None

    try:
        if isinstance(value, datetime):
            created_at = value
        else:
            created_at = datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            )

        if created_at.tzinfo is None:
            created_at = created_at.replace(
                tzinfo=timezone.utc
            )

        return created_at.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


# =========================================
# EMAIL REMINDER FUNCTION
# =========================================

def send_task_reminder(email, name, title, due_at):

    if not RESEND_API_KEY:
        raise RuntimeError("RESEND_API_KEY is missing.")

    safe_name = html.escape(name or "there")
    safe_title = html.escape(title)

    formatted_due_date = due_at.strftime(
        "%A, %d %B %Y at %I:%M %p"
    )

    email_html = f"""
    <div style="
        font-family: Arial, sans-serif;
        max-width: 600px;
        margin: auto;
        padding: 30px;
        color: #333;
        background-color: #ffffff;
    ">
        <h2 style="color: #6c4ce6;">
            TaskFlow Reminder
        </h2>

        <p>Hello {safe_name},</p>

        <p>
            This is a friendly reminder that one of your
            tasks is due in approximately 30 minutes.
        </p>

        <div style="
            background-color: #f4f0ff;
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
        ">
            <h3 style="margin-top: 0;">
                {safe_title}
            </h3>

            <p>
                <strong>Deadline:</strong>
                {formatted_due_date} (Ghana time)
            </p>
        </div>

        <p>
            Remember to complete your task before the deadline.
        </p>

        <p>
            Best regards,<br>
            <strong>TaskFlow Team</strong>
        </p>
    </div>
    """

    return resend.Emails.send({
        "from": EMAIL_SENDER,
        "to": [email],
        "subject": "TaskFlow: Your task is due in 30 minutes",
        "html": email_html
    })


# =========================================
# AUTOMATIC TASK REMINDERS
# =========================================

def check_task_reminders():

    connection = get_db_connection()

    try:
        tasks = connection.execute("""
            SELECT
                tasks.id,
                tasks.title,
                tasks.due_date,
                tasks.due_time,
                tasks.created_at,
                tasks.reminder_sent,
                users.name,
                users.email,
                users.email_reminders
            FROM tasks
            JOIN users
                ON tasks.user_id = users.id
            WHERE
                tasks.completed = 0
                AND tasks.reminder_sent = 0
                AND tasks.due_date IS NOT NULL
                AND tasks.due_time IS NOT NULL
        """).fetchall()

        now_utc = datetime.now(timezone.utc)

        for task in tasks:

            try:
                if not int(task["email_reminders"] or 0):
                    continue

                due_naive = datetime.strptime(
                    f"{task['due_date']} {task['due_time']}",
                    "%Y-%m-%d %H:%M"
                )

                due_local = due_naive.replace(
                    tzinfo=APP_TIMEZONE
                )

                due_utc = due_local.astimezone(timezone.utc)

                reminder_time = due_utc - timedelta(minutes=30)

                created_at = parse_created_at(
                    task["created_at"]
                )

                if created_at is None:
                    app.logger.warning(
                        "Could not read creation date for task %s",
                        task["id"]
                    )
                    continue

                if created_at > reminder_time:

                    if now_utc >= reminder_time:
                        connection.execute("""
                            UPDATE tasks
                            SET reminder_sent = 1
                            WHERE id = %s
                        """, (task["id"],))

                        connection.commit()

                    continue

                if reminder_time <= now_utc < due_utc:

                    send_task_reminder(
                        email=task["email"],
                        name=task["name"],
                        title=task["title"],
                        due_at=due_local
                    )

                    connection.execute("""
                        UPDATE tasks
                        SET reminder_sent = 1
                        WHERE id = %s
                    """, (task["id"],))

                    connection.commit()

                    app.logger.info(
                        "Reminder sent for task %s",
                        task["id"]
                    )

            except Exception:
                app.logger.exception(
                    "Reminder failed for task %s",
                    task["id"]
                )

    except Exception:
        app.logger.exception(
            "Task reminder scheduler encountered an error."
        )

    finally:
        connection.close()


# =========================================
# DASHBOARD AND FRONTEND ROUTES
# =========================================

@app.route("/")
def home():

    if not login_required():
        return redirect(url_for("login"))

    return send_from_directory(BASE_DIR, "index.html")


@app.route("/login")
def login():
    return send_from_directory(BASE_DIR, "login.html")


@app.route("/register")
def register():
    return send_from_directory(BASE_DIR, "register.html")


@app.route("/style.css")
def serve_css():

    return send_from_directory(
        BASE_DIR,
        "style.css",
        mimetype="text/css"
    )


@app.route("/script.js")
def serve_js():

    return send_from_directory(
        BASE_DIR,
        "script.js",
        mimetype="application/javascript"
    )


# =========================================
# TASKFLOW PWA FILES
# =========================================

@app.route("/manifest.json")
def serve_manifest():

    return send_from_directory(
        BASE_DIR,
        "manifest.json",
        mimetype="application/manifest+json"
    )


@app.route("/sw.js")
def serve_service_worker():

    response = send_from_directory(
        BASE_DIR,
        "sw.js",
        mimetype="application/javascript"
    )

    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"

    return response


# Serve TaskFlow application icons
@app.route("/icons/<path:filename>")
def serve_icons(filename):

    return send_from_directory(
        BASE_DIR / "icons",
        filename,
        mimetype="image/png"
    )


# =========================================
# GOOGLE AUTHENTICATION
# =========================================

@app.route("/auth/google")
def google_login():

    if not credentials_available():
        return "Authentication configuration is incomplete.", 500

    redirect_uri = url_for(
        "google_callback",
        _external=True
    )

    return google.authorize_redirect(redirect_uri)


@app.route("/auth/google/callback")
def google_callback():

    try:
        token = google.authorize_access_token()

        user_info = token.get("userinfo")

        if not user_info:
            return "Could not retrieve Google user information.", 400

        google_id = user_info.get("sub")
        name = user_info.get("name")
        email = user_info.get("email")
        picture = user_info.get("picture")
        email_verified = user_info.get("email_verified", False)

        if not google_id or not email:
            return "Google account information is incomplete.", 400

        if email_verified is not True:
            return "Your Google email address must be verified.", 403

        connection = get_db_connection()

        try:
            connection.execute("""
                INSERT INTO users (
                    google_id,
                    name,
                    email,
                    picture
                )
                VALUES (%s, %s, %s, %s)

                ON CONFLICT(google_id)
                DO UPDATE SET
                    name = EXCLUDED.name,
                    email = EXCLUDED.email,
                    picture = EXCLUDED.picture
            """, (
                google_id,
                name,
                email,
                picture
            ))

            connection.commit()

            user = connection.execute("""
                SELECT *
                FROM users
                WHERE google_id = %s
            """, (google_id,)).fetchone()

        finally:
            connection.close()

        if user is None:
            return "Could not create your account.", 500

        session.clear()

        session["user_id"] = user["id"]

        session["user"] = {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "picture": user["picture"]
        }

        return redirect(url_for("home"))

    except Exception:
        app.logger.exception("Google authentication failed.")

        return "Google sign in failed. Please try again.", 500


# =========================================
# CURRENT USER
# =========================================

@app.route("/api/me")
def current_user():

    if not login_required():
        return login_error()

    return jsonify(session["user"])


# =========================================
# EMAIL NOTIFICATION SETTINGS
# =========================================

@app.route("/api/settings/notifications", methods=["GET"])
def get_notification_settings():

    if not login_required():
        return login_error()

    connection = get_db_connection()

    try:
        user = connection.execute("""
            SELECT email_reminders
            FROM users
            WHERE id = %s
        """, (session["user_id"],)).fetchone()

        if user is None:
            return jsonify({
                "error": "User not found."
            }), 404

        return jsonify({
            "email_reminders": bool(user["email_reminders"])
        })

    finally:
        connection.close()


@app.route("/api/settings/notifications", methods=["PUT"])
def update_notification_settings():

    if not login_required():
        return login_error()

    data = get_json_data()

    if data is None:
        return jsonify({
            "error": "Invalid request data."
        }), 400

    value = data.get("email_reminders")

    if not isinstance(value, bool):
        return jsonify({
            "error": "A valid notification preference is required."
        }), 400

    connection = get_db_connection()

    try:
        cursor = connection.execute("""
            UPDATE users
            SET email_reminders = %s
            WHERE id = %s
        """, (
            int(value),
            session["user_id"]
        ))

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "User not found."
            }), 404

        return jsonify({
            "message": "Notification preference updated successfully.",
            "email_reminders": value
        })

    finally:
        connection.close()


# =========================================
# TASK MANAGEMENT
# =========================================

@app.route("/api/tasks", methods=["GET"])
def get_tasks():

    if not login_required():
        return login_error()

    connection = get_db_connection()

    try:
        tasks = connection.execute("""
            SELECT *
            FROM tasks
            WHERE user_id = %s
            ORDER BY created_at DESC
        """, (session["user_id"],)).fetchall()

        return jsonify({
            "tasks": tasks
        })

    finally:
        connection.close()


# =========================================
# CREATE TASK
# =========================================

@app.route("/api/tasks", methods=["POST"])
def create_task():

    if not login_required():
        return login_error()

    data = get_json_data()

    if data is None:
        return jsonify({
            "error": "Invalid request data."
        }), 400

    validated, error = validate_task_data(data)

    if error:
        return jsonify({
            "error": error
        }), 400

    connection = get_db_connection()

    try:
        task = connection.execute("""
            INSERT INTO tasks (
                user_id,
                title,
                category,
                due_date,
                due_time,
                reminder_sent
            )
            VALUES (%s, %s, %s, %s, %s, 0)
            RETURNING *
        """, (
            session["user_id"],
            validated["title"],
            validated["category"],
            validated["due_date"],
            validated["due_time"]
        )).fetchone()

        connection.commit()

        return jsonify({
            "message": "Task created successfully.",
            "task": task
        }), 201

    finally:
        connection.close()


# =========================================
# EDIT TASK
# =========================================

@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def edit_task(task_id):

    if not login_required():
        return login_error()

    data = get_json_data()

    if data is None:
        return jsonify({
            "error": "Invalid request data."
        }), 400

    validated, error = validate_task_data(
        data,
        editing=True
    )

    if error:
        return jsonify({
            "error": error
        }), 400

    connection = get_db_connection()

    try:
        task = connection.execute("""
            UPDATE tasks
            SET
                title = %s,
                category = %s,
                reminder_sent = CASE
                    WHEN due_date IS DISTINCT FROM %s
                      OR due_time IS DISTINCT FROM %s
                    THEN 0
                    ELSE reminder_sent
                END,
                due_date = %s,
                due_time = %s
            WHERE id = %s AND user_id = %s
            RETURNING *
        """, (
            validated["title"],
            validated["category"],
            validated["due_date"],
            validated["due_time"],
            validated["due_date"],
            validated["due_time"],
            task_id,
            session["user_id"]
        )).fetchone()

        connection.commit()

        if task is None:
            return jsonify({
                "error": "Task not found."
            }), 404

        return jsonify({
            "message": "Task updated successfully.",
            "task": task
        })

    finally:
        connection.close()


# =========================================
# UPDATE TASK COMPLETION
# =========================================

@app.route("/api/tasks/<int:task_id>", methods=["PATCH"])
def update_task(task_id):

    if not login_required():
        return login_error()

    data = get_json_data()

    if data is None:
        return jsonify({
            "error": "Invalid request data."
        }), 400

    connection = get_db_connection()

    try:
        task = connection.execute("""
            SELECT completed
            FROM tasks
            WHERE id = %s AND user_id = %s
        """, (
            task_id,
            session["user_id"]
        )).fetchone()

        if task is None:
            return jsonify({
                "error": "Task not found."
            }), 404

        if "completed" in data:

            completed_value = data["completed"]

            if (
                type(completed_value) not in (bool, int)
                or completed_value not in (0, 1)
            ):
                return jsonify({
                    "error": "Invalid completion status."
                }), 400

            completed = int(completed_value)

        else:
            completed = 0 if int(task["completed"]) == 1 else 1

        connection.execute("""
            UPDATE tasks
            SET completed = %s
            WHERE id = %s AND user_id = %s
        """, (
            completed,
            task_id,
            session["user_id"]
        ))

        connection.commit()

        return jsonify({
            "message": "Task completion updated successfully.",
            "completed": completed
        })

    finally:
        connection.close()


# =========================================
# DELETE TASK
# =========================================

@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):

    if not login_required():
        return login_error()

    connection = get_db_connection()

    try:
        cursor = connection.execute("""
            DELETE FROM tasks
            WHERE id = %s AND user_id = %s
        """, (
            task_id,
            session["user_id"]
        ))

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "Task not found."
            }), 404

        return jsonify({
            "message": "Task deleted successfully."
        })

    finally:
        connection.close()


# =========================================
# LOGOUT
# =========================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# =========================================
# BACKEND TEST
# =========================================

@app.route("/api/test")
def test():

    return jsonify({
        "message": "TaskFlow Python backend is working!"
    })


# =========================================
# AUTOMATIC REMINDER SCHEDULER
# =========================================

scheduler = BackgroundScheduler(timezone="UTC")

scheduler.add_job(
    func=check_task_reminders,
    trigger="interval",
    minutes=1,
    id="task_reminders",
    replace_existing=True,
    max_instances=1,
    coalesce=True
)

if (
    not app.debug
    or os.environ.get("WERKZEUG_RUN_MAIN") == "true"
):
    scheduler.start()


# =========================================
# START SERVER
# =========================================

if __name__ == "__main__":
    app.run(debug=True)
