"""Refuse to publish tables that lost reports compared with the published ones.

Every version ever collected is kept, so the number of reports only falls when the model changes
or when something went wrong.

Usage: python -m monitor.check --published published    # compares with data/dashboard
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

TABLE = "fct_delinquency.parquet"
TOLERANCE = 0.01


def reports(folder: Path) -> int:
    path = (folder / TABLE).as_posix()
    with duckdb.connect() as db:
        return db.execute("select count(*) from read_parquet(?)", [path]).fetchone()[0]


def lost_too_many(before: int, after: int) -> bool:
    return after < before * (1 - TOLERANCE)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--published", type=Path, required=True)
    parser.add_argument("--new", type=Path, default=Path("data/dashboard"))
    parser.add_argument("--allow-fewer", action="store_true", help="warn instead of failing")
    args = parser.parse_args()

    after = reports(args.new)
    if not (args.published / TABLE).exists():
        print(f"{after:,} reports. Nothing published to compare with.")
        return 0
    before = reports(args.published)
    print(f"{before:,} reports published, {after:,} now.")
    if not lost_too_many(before, after):
        return 0
    level = "warning" if args.allow_fewer else "error"
    print(f"::{level}::The number of reports fell from {before:,} to {after:,}.")
    return 0 if args.allow_fewer else 1


if __name__ == "__main__":
    sys.exit(main())
