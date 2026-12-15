import secrets
import time

from ..models.user import User
from ..security import hash_token


def find_by_username(db, username):
    return db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def find_by_id(db, user_id):
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def list_staff(db):
    return db.execute(
        "SELECT id, username FROM users WHERE role = 'staff' ORDER BY username"
    ).fetchall()


def create_session(db, user_id):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (hash_token(token), user_id, now + 3600),
    )
    return token


def find_by_token(db, token):
    row = db.execute(
        """SELECT users.id, username, role FROM users JOIN sessions
           ON sessions.user_id = users.id
           WHERE token_hash = ? AND expires_at > ?""",
        (hash_token(token), int(time.time())),
    ).fetchone()
    return User(**dict(row)) if row else None
