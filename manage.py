import sys

from app import create_app, db

USAGE = """Maintenance commands.

    python manage.py reset-db    rebuild the database with a fresh demo schedule
"""


def main(argv) -> int:
    if len(argv) != 2 or argv[1] != "reset-db":
        print(USAGE.strip())
        return 2
    app = create_app({"INIT_DATABASE": False})
    summary = db.reset_database(app.config["DATABASE"])
    print("Database rebuilt:", app.config["DATABASE"])
    for name, count in summary.items():
        print(f"  {name.replace('_', ' ')}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
