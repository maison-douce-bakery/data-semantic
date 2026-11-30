#!/usr/bin/env python3
"""Ask Cube's SQL API to list the rows of every cube, without a database (needs `pip install "psycopg[binary]"`).

Cube plans the query before it touches the database, and refuses a cube without a primary key at that point. With no
database the query then fails for another reason, which is fine here: only the planner's refusal is a problem.
"""

import argparse
import csv
import sys
import time
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=15432)
    parser.add_argument("--user", default="ci")
    parser.add_argument("--password", required=True)
    parser.add_argument("--wait", type=int, default=120, help="seconds to wait for the SQL API")
    args = parser.parse_args()

    deadline = time.time() + args.wait
    while True:
        try:
            connection = psycopg.connect(host=args.host, port=args.port, user=args.user, password=args.password,
                                         dbname="db", sslmode="disable", autocommit=True, connect_timeout=5)
            break
        except psycopg.OperationalError as error:
            if time.time() > deadline:
                sys.exit(f"the SQL API did not answer in {args.wait}s: {error}")
            time.sleep(3)

    with (ROOT / "columns.csv").open(newline="") as handle:
        cubes = sorted({row["table_name"] for row in csv.DictReader(handle)})
    problems = []
    for cube in cubes:
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT * FROM {cube} LIMIT 1")
        except psycopg.Error as error:
            message = str(error).splitlines()[0]
            if "Primary key" in message or "primary key" in message:
                problems.append(f"{cube}: {message[:160]}")
    if problems:
        sys.exit("SQL API check failed:\n- " + "\n- ".join(problems))
    print(f"SQL API ok: no cube of {len(cubes)} is refused for a missing primary key")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
