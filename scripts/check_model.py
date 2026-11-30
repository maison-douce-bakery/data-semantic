#!/usr/bin/env python3
"""Check a running Cube image against the model, without a database (standard library only).

Reads /meta, expects every cube of columns.csv with its measures (semantics.toml) and one primary key each, then asks Cube to generate SQL for queries
that cross the joins. Both only compile the model, so a bad measure or join fails here instead of at the first request.
"""

import argparse
import base64
import csv
import hashlib
import hmac
import json
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Queries that use every join and the measure types of the semantics.
QUERIES = [
    {"measures": ["fct_sales.order_count", "fct_sales.receipt_revenue", "fct_sales.average_order_value"],
     "dimensions": ["dim_branches.branch_name", "dim_date.month_name", "dim_customers.full_name",
                    "dim_employees.full_name"]},
    {"measures": ["fct_sale_items.net_line_sales_after_refund", "fct_sale_items.quantity_net"],
     "dimensions": ["dim_products.category_name", "dim_units_of_measure.uom_code", "fct_sales.channel",
                    "dim_branches.branch_name", "dim_customers.full_name", "dim_date.year"]},
    {"measures": ["fct_returns.refunded_total", "fct_returns.returned_quantity_total"],
     "dimensions": ["dim_products.product_name", "dim_units_of_measure.uom_code", "dim_branches.branch_name",
                    "dim_customers.full_name", "dim_employees.full_name", "dim_date.year"]},
    {"measures": ["fct_payments.collected_total", "fct_payments.payment_count"],
     "dimensions": ["dim_branches.branch_name", "dim_customers.full_name", "dim_date.year"]},
]


def token(secret: str) -> str:
    def part(value: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()

    signing_input = f"{part({'alg': 'HS256', 'typ': 'JWT'})}.{part({'exp': int(time.time()) + 300})}"
    signature = hmac.new(secret.encode(), signing_input.encode(), hashlib.sha256).digest()
    return f"{signing_input}.{base64.urlsafe_b64encode(signature).rstrip(b'=').decode()}"


def get(url: str, secret: str) -> dict:
    request = urllib.request.Request(url, headers={"Authorization": token(secret)})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def expected_members() -> dict[str, set[str]]:
    with (ROOT / "columns.csv").open(newline="") as handle:
        cubes = {row["table_name"] for row in csv.DictReader(handle)}
    semantics = tomllib.loads((ROOT / "semantics.toml").read_text())
    return {cube: {"count"} | {m["name"] for m in semantics.get(cube, {}).get("measures", [])} for cube in cubes}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:4000")
    parser.add_argument("--secret", required=True)
    parser.add_argument("--wait", type=int, default=120, help="seconds to wait for Cube to answer")
    args = parser.parse_args()
    api = f"{args.url}/cubejs-api/v1"

    deadline = time.time() + args.wait
    while True:
        try:
            meta = get(f"{api}/meta", args.secret)
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError) as error:
            if time.time() > deadline:
                sys.exit(f"Cube did not answer /meta in {args.wait}s: {error}")
            time.sleep(3)

    found = {cube["name"]: {m["name"].split(".", 1)[1] for m in cube["measures"]} for cube in meta["cubes"]}
    keyless = sorted(c["name"] for c in meta["cubes"] if not any(d.get("primaryKey") for d in c["dimensions"]))
    expected = expected_members()
    problems = [f"missing cube {c}" for c in sorted(set(expected) - set(found))]
    problems += [f"unexpected cube {c}" for c in sorted(set(found) - set(expected))]
    problems += [f"{cube} has no primary key" for cube in keyless]
    for cube in sorted(set(expected) & set(found)):
        if found[cube] != expected[cube]:
            problems.append(f"{cube}: measures {sorted(found[cube])} differ from {sorted(expected[cube])}")

    for query in QUERIES:
        url = f"{api}/sql?{urllib.parse.urlencode({'query': json.dumps(query)})}"
        try:
            if "sql" not in get(url, args.secret):
                problems.append(f"no SQL for {query['measures']}")
        except urllib.error.HTTPError as error:
            problems.append(f"{query['measures']}: {error.code} {error.read().decode()[:300]}")

    if problems:
        sys.exit("model check failed:\n- " + "\n- ".join(problems))
    print(f"model ok: {len(found)} cubes, {len(QUERIES)} join queries compile")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
