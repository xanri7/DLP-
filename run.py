"""NEON SENTINEL launcher.

Run the Server with:  python run.py
Run the Agent with:   python run.py agent
Initialize only:      python run.py init-db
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

    created=ensure_default_admin(db_path)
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


def start_agent():
    from agent.main import main

    main()


def initialize_database_only():
    from server.database.connection import initialize_database

    db_path = os.environ.get("NEON_DB_PATH") or None
    location = initialize_database(db_path)
    print(f"NEON SENTINEL database initialized: {location}")


def main():
    parser = argparse.ArgumentParser(
        description="Start the NEON SENTINEL Server or endpoint Agent."
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("server", "agent", "init-db"),
        default="server",
        help="server (default), agent, or init-db",
    )
    args = parser.parse_args()

    if args.command == "server":
        start_server()
    elif args.command == "agent":
        start_agent()
    else:
        initialize_database_only()


if __name__ == "__main__":
    main()
