import pytest

duckdb = pytest.importorskip("duckdb")

from monitor.export import TABLES, export  # noqa: E402


def test_every_table_is_written_and_decimals_become_doubles(tmp_path):
    database = tmp_path / "test.duckdb"
    with duckdb.connect(str(database)) as db:
        db.execute("create schema marts")
        for table in TABLES:
            db.execute(f"create table marts.{table} as select 'a' as id, 1.5::decimal(9, 2) as v")

    assert export(database, tmp_path / "out") == dict.fromkeys(TABLES, 1)
    for table in TABLES:
        file = (tmp_path / "out" / f"{table}.parquet").as_posix()
        assert duckdb.sql(f"select id, v, typeof(v) from '{file}'").fetchall() == [
            ("a", 1.5, "DOUBLE")
        ]
