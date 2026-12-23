"""Write the tables the Power BI report reads as Parquet.

Usage: python -m monitor.export      # data/warehouse.duckdb -> data/dashboard/*.parquet
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

TABLES = (
    "dim_certificate",
    "dim_issuer",
    "dim_month",
    "fct_alert_movements",
    "fct_delinquency",
)


def export(database: Path, target: Path) -> dict[str, int]:
    target.mkdir(parents=True, exist_ok=True)
    counts = {}
    with duckdb.connect(str(database), read_only=True) as db:
        for table in TABLES:
            path = (target / f"{table}.parquet").as_posix()
            replace = f"replace ({casts(db, table)})" if casts(db, table) else ""
            db.execute(f"copy (select * {replace} from marts.{table}) to '{path}' (format parquet)")
            counts[table] = db.execute(f"select count(*) from marts.{table}").fetchone()[0]
    return counts


def casts(db: duckdb.DuckDBPyConnection, table: str) -> str:
    """Decimals become doubles, which Power Query reads without extra type handling."""
    columns = db.execute(
        "select column_name from information_schema.columns where table_schema = 'marts' "
        "and table_name = ? and data_type like 'DECIMAL%'",
        [table],
    ).fetchall()
    return ", ".join(f"{name}::double as {name}" for (name,) in columns)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    parser.add_argument("--target", type=Path, default=Path("data/dashboard"))
    args = parser.parse_args()
    for table, rows in export(args.database, args.target).items():
        print(f"{table:<20} {rows:>8,} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
