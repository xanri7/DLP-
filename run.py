"""NEON SENTINEL launcher.

Run the Server with:  python run.py
Initialize only:      python run.py init-db
Reset demo admin:     python run.py reset-admin
"""
import argparse
import os


def start_server():
    from server.database.connection import initialize_database
    from server.real_world_rules import seed as seed_protection_rules
    from server.users.authentication import ensure_default_admin
    from server.api_routes import create_app

    db_path = os.environ.get("NEON_DB_PATH") or None

    print("[*] Initializing database...")
    initialize_database(db_path)

    created = ensure_default_admin(db_path)
    if created:
        print("[!] Default demo administrator created: username=xan password=1111")
        print("[!] Change this password immediately after your first login.")
    print("[*] Loading default and Real-World Protection rules...")
    seed_protection_rules(db_path)

    host = os.environ.get("NEON_HOST", "127.0.0.1")
    port = int(os.environ.get("NEON_PORT", "5000"))

    app = create_app(db_path=db_path)
    print(f"[*] NEON SENTINEL Server is running at http://{host}:{port}")
    print("[*] Press Ctrl+C to stop the Server.")
    app.run(host=host, port=port, debug=False, use_reloader=False)


def initialize_database_only():
    from server.database.connection import initialize_database

    db_path = os.environ.get("NEON_DB_PATH") or None
    location = initialize_database(db_path)
    print(f"NEON SENTINEL database initialized: {location}")


def reset_demo_admin():
    """Replace dashboard admins and clear login lockouts without touching project data."""
    import uuid

    from server.config import DB_PATH
    from server.database.connection import db
    from server.users.authentication import _hash

    db_path = os.environ.get("NEON_DB_PATH") or DB_PATH
    print(f"[*] Database: {db_path}")
    print("[!] This will replace ALL dashboard administrator accounts with xan / 1111.")
    print("[!] Devices, policies, rules, events, incidents, and audit history are preserved.")
    answer = input("Continue? [y/N] ").strip().casefold()
    if answer not in ("y", "yes"):
        print("[*] Admin reset cancelled.")
        return

    salt = os.urandom(16)
    password_hash = _hash("1111", salt)

    with db(db_path, True) as conn:
        admin_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='administrators'"
        ).fetchone()
        if not admin_table:
            raise RuntimeError(
                "Administrators table does not exist. Run 'python run.py init-db' first."
            )

        conn.execute("DELETE FROM administrators")
        conn.execute(
            """
            INSERT INTO administrators
                (admin_id, username, password_hash, password_salt, is_active)
            VALUES (?, ?, ?, ?, 1)
            """,
            (str(uuid.uuid4()), "xan", password_hash, salt.hex()),
        )

        lockout_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='login_failures'"
        ).fetchone()
        if lockout_table:
            conn.execute("DELETE FROM login_failures")

    print("[+] Admin reset successful.")
    print("[+] Username: xan")
    print("[+] Password: 1111")
    print("[+] Login cooldown cleared.")
    print("[!] Change the demo password after logging in.")


def main():
    parser = argparse.ArgumentParser(
        description="Start or administer the NEON SENTINEL Server."
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("server", "init-db", "reset-admin"),
        default="server",
        help="server (default), init-db, or reset-admin",
    )
    args = parser.parse_args()

    if args.command == "server":
        start_server()
    elif args.command == "init-db":
        initialize_database_only()
    else:
        reset_demo_admin()


if __name__ == "__main__":
    main()
