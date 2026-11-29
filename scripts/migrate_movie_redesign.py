"""Add movie presentation metadata and 3-image storage, without resetting data.

Usage from Cinema repo root:
    python scripts/migrate_movie_redesign.py          # dry run
    python scripts/migrate_movie_redesign.py --apply  # local SQLite; backup made

Only after separately backing up MariaDB:
    python scripts/migrate_movie_redesign.py --apply --allow-mariadb

This does NOT run on import. It does NOT drop or truncate tables.
"""

import argparse
import datetime
import sqlite3
import sys
from pathlib import Path

# Make `python scripts/migrate_movie_redesign.py` work from the repository root.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from sqlalchemy import inspect, text

from cinema import create_app, db
from cinema.model import MovieStill


MOVIE_ADDITIONS = {
    # Fixes older local SQLite databases that predate the release-date feature.
    "release_date": "DATE",
    "director": "VARCHAR(200)",
    "cast_members": "VARCHAR(1000)",
    "trailer_youtube_id": "VARCHAR(11)",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply additive migration")
    parser.add_argument("--allow-mariadb", action="store_true",
                        help="Allow MariaDB after you have made a separate backup")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        engine = db.engine
        backend = engine.url.get_backend_name()
        print("Database URL (password hidden):", engine.url.render_as_string(hide_password=True))
        inspector = inspect(engine)
        if not inspector.has_table("movie"):
            raise SystemExit("STOP: 'movie' table does not exist. This is not a database initializer.")

        existing = {column["name"] for column in inspector.get_columns("movie")}
        missing = {name: sql_type for name, sql_type in MOVIE_ADDITIONS.items()
                   if name not in existing}
        still_table_missing = not inspector.has_table("movie_still")

        print("New columns:", ", ".join(missing) or "none")
        print("Create movie_still table:", still_table_missing)
        if not args.apply:
            print("DRY RUN — no changes made. Add --apply after reviewing the target DB.")
            return

        if backend == "sqlite":
            db_path = engine.url.database
            if not db_path or db_path == ":memory:":
                raise SystemExit("STOP: Expected a file-backed SQLite database.")
            source = Path(db_path)
            if not source.is_file():
                raise SystemExit(f"STOP: Database file not found: {source}")
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            destination = source.with_name(source.name + f".backup_{stamp}")
            with sqlite3.connect(str(source)) as con:
                with sqlite3.connect(str(destination)) as out:
                    con.backup(out)
            print("SQLite backup created:", destination)
        elif backend.startswith("mysql") or backend.startswith("mariadb"):
            if not args.allow_mariadb:
                raise SystemExit(
                    "STOP: MariaDB needs an independent verified backup first. "
                    "Re-run with --apply --allow-mariadb after backing it up."
                )
            print("WARNING: Applying to MariaDB. Ensure you have a verified backup.")
        else:
            raise SystemExit(f"STOP: Unsupported database backend: {backend}")

        # All SQL is additive and idempotent. No data rows are deleted.
        with engine.begin() as conn:
            for name, sql_type in missing.items():
                print(f"Adding column {name} ...")
                conn.execute(text(f"ALTER TABLE movie ADD COLUMN {name} {sql_type} NULL"))
            if still_table_missing:
                print("Creating movie_still table ...")
                MovieStill.__table__.create(bind=conn, checkfirst=True)

        final = inspect(engine)
        present = {c["name"] for c in final.get_columns("movie")}
        assert set(MOVIE_ADDITIONS) <= present
        assert final.has_table("movie_still")
        print("SUCCESS — columns and screenshot table verified.")
        print("Movies and existing showtimes/bookings preserved.")


if __name__ == "__main__":
    main()
