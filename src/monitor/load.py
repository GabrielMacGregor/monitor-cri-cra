"""Load every stored version of the CVM files into DuckDB, as text and unchanged.

Usage: python -m monitor.load      # reads data/bronze, writes data/warehouse.duckdb
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import duckdb

# Name used in the warehouse -> name in the CVM file. CRI and CRA name one of them differently.
TABLES = {
    "cri": {
        "reports": "geral",
        "receivables": "creditos",
        "balance": "ativo_passivo",
        "classes": "classe",
    },
    "cra": {
        "reports": "geral",
        "receivables": "direitos_creditorios",
        "balance": "ativo_passivo",
        "classes": "classe",
    },
}
COPY_NAME = re.compile(r"(?P<dataset>cri|cra)_(?P<year>\d{4})_(?P<run_id>\d{8}T\d{6}Z)_\w+\.zip")


def load(bronze: Path, database: Path) -> dict[str, int]:
    """Rebuild the bronze schema from the stored copies and return the rows per table."""
    copies = [(p, m) for p in sorted(bronze.glob("*.zip")) if (m := COPY_NAME.fullmatch(p.name))]
    missing = TABLES.keys() - {m["dataset"] for _, m in copies}
    if missing:
        raise FileNotFoundError(f"no copies of {sorted(missing)} in {bronze}")

    database.parent.mkdir(parents=True, exist_ok=True)
    counts = {}
    with tempfile.TemporaryDirectory() as folder, duckdb.connect(str(database)) as db:
        for path, match in copies:
            with zipfile.ZipFile(path) as archive:
                for table, source in TABLES[match["dataset"]].items():
                    member = f"inf_mensal_{match['dataset']}_{source}_{match['year']}.csv"
                    # DuckDB expects UTF-8 and CVM publishes Latin-1.
                    text = archive.read(member).decode("latin-1")
                    target = Path(folder) / f"{match['dataset']}_{table}" / f"{path.stem}.csv"
                    target.parent.mkdir(exist_ok=True)
                    target.write_text(text, encoding="utf-8", newline="")
        db.execute("create schema if not exists bronze")
        for dataset, tables in TABLES.items():
            for table in tables:
                name = f"{dataset}_{table}"
                db.execute(
                    f"""
                    create or replace table bronze.{name} as
                    select
                        * exclude (filename),
                        strptime(regexp_extract(filename, '\\d{{8}}T\\d{{6}}Z'), '%Y%m%dT%H%M%SZ')
                            as _collected_at,
                        row_number() over () as _row
                    from read_csv(?, delim = ';', header = true, all_varchar = true, quote = '',
                                  union_by_name = true, filename = true)
                    """,
                    [(Path(folder) / name / "*.csv").as_posix()],
                )
                counts[name] = db.execute(f"select count(*) from bronze.{name}").fetchone()[0]
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bronze", type=Path, default=Path("data/bronze"))
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()
    for name, rows in load(args.bronze, args.database).items():
        print(f"bronze.{name:<16} {rows:>9,} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
