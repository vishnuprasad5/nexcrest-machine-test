from getpass import getpass

from .db import connect, initialize
from .repositories.users import find_by_username
from .security import hash_password


def main():
    initialize()
    for username, role in (("admin", "admin"), ("staff1", "staff"), ("staff2", "staff")):
        with connect() as db:
            if find_by_username(db, username):
                continue
            password = getpass(f"Choose a password for {username}: ")
            if not password.strip():
                raise SystemExit("Password must not be blank. Run the seed command again.")
            db.execute(
                "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, hash_password(password), role),
            )


if __name__ == "__main__":
    main()
