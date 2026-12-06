"""Recover a dashboard administrator account locally.

Run from the repository root with: python -m server.reset_admin
This does not delete or recreate the database.
"""
import getpass
import os

from server.config import DB_PATH
from server.database.connection import db
from server.users.authentication import _hash


def main():
    db_path = os.environ.get("NEON_DB_PATH") or DB_PATH
    username = input("Administrator username: ").strip()
    if not username:
        raise SystemExit("Username is required.")

    password = getpass.getpass("New password (at least 12 characters): ")
    confirm = getpass.getpass("Repeat new password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters.")

    import os as _os
    salt = _os.urandom(16)
    digest = _hash(password, salt)

    with db(db_path, True) as conn:
        admin = conn.execute(
            "SELECT admin_id FROM administrators WHERE username=? COLLATE NOCASE",
            (username,),
        ).fetchone()
        if not admin:
            raise SystemExit("No administrator with that username exists.")
        conn.execute(
            "UPDATE administrators SET password_hash=?, password_salt=? WHERE admin_id=?",
            (digest, salt.hex(), admin["admin_id"]),
        )
        # Login lockouts are keyed by IP + normalized username.
        conn.execute(
            "DELETE FROM login_failures WHERE substr(k, instr(k, '|') + 1) = ?",
            (username.casefold(),),
        )

    print(f"Password reset for administrator '{username}'.")
    print("Login lockout cleared for this username. You can sign in now.")


if __name__ == "__main__":
    main()
