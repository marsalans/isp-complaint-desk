"""Step 1: prove the app can reach Neon. Prints the server version and database name.

Run with:  uv run python -m scripts.check_db
The connection string is never printed.
"""

import sys

import psycopg

from desk.config import SettingMissing
from desk.db import connect


def main() -> int:
    try:
        with connect() as conn:
            version, database = conn.execute(
                "select version(), current_database()"
            ).fetchone()
    except SettingMissing as error:
        print(error)
        return 1
    except psycopg.OperationalError:
        print("Could not reach the database. Check DATABASE_URL in .env and your network.")
        return 1
    print(f"{version.split(',')[0]} | database: {database}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
