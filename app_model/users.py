import base64
import logging
import os
import smtplib
import bcrypt

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv
from supabase import create_client

from hashing import generate_hash
from app_model.config import get_setting

load_dotenv()

_client = None

def _db():
    global _client
    if _client is None:
        url = get_setting("SUPABASE_URL")
        key = get_setting("SUPABASE_SECRET_KEY") or get_setting("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not key:
            raise RuntimeError("Supabase is not configured. Add SUPABASE_URL and SUPABASE_SECRET_KEY to Streamlit secrets.")
        _client = create_client(url, key)
    return _client


def _decode_user(row):
    if not row:
        return None
    picture = row.get("profile_picture")
    if picture:
        try:
            picture = base64.b64decode(picture)
        except Exception:
            picture = None
    return User(row.get("id"), row.get("username"), row.get("password_hash"),
                row.get("role", "USER"), row.get("email"), row.get("phone_num"),
                int(row.get("failed_attempts") or 0), int(row.get("locked") or 0), picture)


class User:
    """Represents a single platform user."""
    def __init__(self, user_id, username, password_hash, role, email, phone_num,
                 failed_attempts, locked, profile_picture):
        self.user_id = user_id
        self.username = username
        self.password_hash = password_hash
        self.role = role
        self.email = email
        self.phone_num = phone_num
        self.failed_attempts = int(failed_attempts or 0)
        self.locked = int(locked or 0)
        self.profile_picture = profile_picture

    def is_admin(self): return self.role == "ADMIN"
    def is_locked(self): return self.locked == 1
    def has_profile_picture(self): return self.profile_picture is not None
    def increment_failed_attempts(self): self.failed_attempts += 1
    def lock(self): self.locked = 1
    def unlock(self): self.locked = 0
    def reset_failed_attempts(self): self.failed_attempts = 0


def add_user(conn, user):
    try:
        payload = {
            "username": user.username, "password_hash": user.password_hash,
            "role": user.role, "email": user.email, "phone_num": user.phone_num,
            "failed_attempts": int(user.failed_attempts or 0), "locked": int(user.locked or 0),
            "profile_picture": base64.b64encode(user.profile_picture).decode("ascii") if user.profile_picture else None,
        }
        _db().table("users").insert(payload).execute()
        return True, "Registration successful."
    except Exception as exc:
        logging.warning("Supabase registration failed: %s", exc)
        message = str(exc).lower()
        if "duplicate" in message or "unique" in message or "23505" in message:
            return False, "Username or email address already exists."
        return False, "Registration failed. Please check the database configuration and try again."


def migrate_users(conn):
    return True, "User records are stored in Supabase; no file migration is required."


def _find(column, value):
    try:
        result = _db().table("users").select("*").eq(column, value).limit(1).execute()
        return _decode_user(result.data[0]) if result.data else None
    except Exception as exc:
        logging.exception("Supabase user lookup failed: %s", exc)
        raise


def get_user(conn, name): return _find("username", name)
def get_email_user(conn, email): return _find("email", email)


def get_profile_picture(conn, username):
    user = get_user(conn, username)
    return user.profile_picture if user else None


def get_all_users(conn):
    rows = _db().table("users").select("*").order("id").execute().data or []
    return [(r.get("id"), r.get("username"), r.get("password_hash"), r.get("role"),
             r.get("email"), r.get("phone_num"), r.get("failed_attempts", 0),
             r.get("locked", 0), base64.b64decode(r["profile_picture"]) if r.get("profile_picture") else None)
            for r in rows]


def get_admins(conn):
    rows = _db().table("users").select("username,role").eq("role", "ADMIN").execute().data or []
    return [(r["username"], r["role"]) for r in rows]


def get_users(conn):
    rows = _db().table("users").select("username,role").eq("role", "USER").execute().data or []
    return [(r["username"], r["role"]) for r in rows]


def _update(username, values):
    result = _db().table("users").update(values).eq("username", username).execute()
    return bool(result.data)


def update_username(conn, old_name, new_name):
    try:
        if not _update(old_name, {"username": new_name}): return False, "User not found."
        return True, "Username updated successfully."
    except Exception as exc:
        logging.exception("Username update failed: %s", exc)
        return False, "Failed to update username. The new username may already be taken."


def change_password(conn, user, old_password, new_password):
    try:
        current = get_user(conn, user.username)
        if not current: return False, "User not found."
        if not bcrypt.checkpw(old_password.encode("utf-8"), current.password_hash.encode("utf-8")):
            return False, "Old password is incorrect."
        new_hash = generate_hash(new_password)
        _update(user.username, {"password_hash": new_hash})
        user.password_hash = new_hash
        return True, "Password changed successfully."
    except Exception as exc:
        logging.exception("Password change failed: %s", exc)
        return False, "Failed to change password."


def update_profile_picture(conn, user, picture_bytes):
    try:
        _update(user.username, {"profile_picture": base64.b64encode(picture_bytes).decode("ascii")})
        user.profile_picture = picture_bytes
        return True, "Profile picture updated successfully."
    except Exception as exc:
        logging.exception("Profile picture update failed: %s", exc)
        return False, "Failed to update profile picture."


def update_failed_attempts(conn, user):
    try:
        user.failed_attempts += 1
        _update(user.username, {"failed_attempts": user.failed_attempts})
        return True, f"Login attempt failed. {max(0, 3-user.failed_attempts)} attempt(s) left."
    except Exception as exc:
        logging.exception("Failed-login update failed: %s", exc)
        return False, "Failed to update failed attempts."


def reset_attempts(conn, user):
    try:
        _update(user.username, {"failed_attempts": 0})
        user.failed_attempts = 0
        return True, "Login successful. Attempts reset."
    except Exception as exc:
        logging.exception("Failed-attempt reset failed: %s", exc)
        return False, "Failed to reset failed attempts."


def lock_account(conn, user):
    try:
        _update(user.username, {"locked": 1})
        user.lock()
        return True, "Account locked."
    except Exception as exc:
        logging.exception("Account lock failed: %s", exc)
        return False, "Failed to lock account."


def unlock_account(conn, username):
    try:
        if not _update(username, {"failed_attempts": 0, "locked": 0}): return False, "User not found."
        return True, "Account unlocked."
    except Exception as exc:
        logging.exception("Account unlock failed: %s", exc)
        return False, "Failed to unlock account."


def reset_password(conn, user, new_hash):
    try:
        result = _db().table("users").update({"password_hash": new_hash, "failed_attempts": 0, "locked": 0}).eq("email", user.email).execute()
        if not result.data: return False, "User not found."
        user.password_hash = new_hash
        user.reset_failed_attempts(); user.unlock()
        return True, "Password reset successfully."
    except Exception as exc:
        logging.exception("Password reset failed: %s", exc)
        return False, "Failed to reset password."


def delete_user(conn, username):
    try:
        result = _db().table("users").delete().eq("username", username).execute()
        if not result.data: return False, "User not found."
        return True, f"User {username} deleted successfully."
    except Exception as exc:
        logging.exception("User deletion failed: %s", exc)
        return False, "Failed to delete user."


def capitalise_roles(conn):
    try:
        rows = _db().table("users").select("id,role").execute().data or []
        for row in rows:
            _db().table("users").update({"role": (row.get("role") or "USER").upper()}).eq("id", row["id"]).execute()
        return True, "Column 'role' capitalised successfully."
    except Exception as exc:
        logging.exception("Role update failed: %s", exc)
        return False, "Failed to capitalise roles."


def send_email(recipient, subject, body):
    sender_email = get_setting("EMAIL_ADDRESS")
    sender_password = get_setting("EMAIL_PASSWORD")
    if not sender_email or not sender_password:
        logging.info("Email notifications disabled: SMTP credentials not configured.")
        return False
    try:
        email = MIMEMultipart("alternative")
        email["From"] = sender_email; email["To"] = recipient; email["Subject"] = subject
        signature = "<br><br>Regards,<br><b>Multi-Domain Intelligence Platform</b>"
        html_body = f"<html><body><p>{body.replace(chr(10), '<br>')}</p>{signature}</body></html>"
        email.attach(MIMEText(html_body, "html"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(sender_email, sender_password)
            smtp.send_message(email)
        return True
    except Exception as exc:
        logging.exception("Email failed: %s", exc)
        return False


def send_welcome_email(user):
    return send_email(user.email, "Welcome to the Multi-Domain Intelligence Platform!", f"Hello {user.username},\n\nYour account has been created successfully.")

def send_password_reset_email(user):
    return send_email(user.email, "Multi-Domain Intelligence Platform: Your password has been reset.", f"Hello {user.username},\n\nYour password has been reset successfully.")

def send_account_locked_email(user):
    return send_email(user.email, "Multi-Domain Intelligence Platform: Your account has been locked.", f"Hello {user.username},\n\nYour account has been locked after multiple unsuccessful login attempts.")

def send_account_unlocked_email(username, email):
    return send_email(email, "Multi-Domain Intelligence Platform: Your account has been unlocked!", f"Hello {username},\n\nYour account has been unlocked.")

def send_goodbye_email(user):
    return send_email(user.email, "Multi-Domain Intelligence Platform: Your account has been deleted.", f"Hello {user.username},\n\nYour account has been deleted.")
