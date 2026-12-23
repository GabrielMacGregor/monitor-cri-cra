import json

import pytest

duckdb = pytest.importorskip("duckdb")

from monitor.web import MOVEMENTS, build, last_check, main  # noqa: E402


@pytest.fixture
def tables(tmp_path):
    def write(name, query):
        duckdb.sql(query).write_parquet((tmp_path / f"{name}.parquet").as_posix())

    write(
        "dim_month",
        "select * from (values (date '2026-09-01', true, false), (date '2026-10-01', true, true), "
        "(date '2026-11-01', false, false)) as t(reference_month, is_complete, is_latest_complete)",
    )
    write("dim_issuer", "select '1' as issuer_cnpj, 'ISSUER' as issuer_name")
    write(
        "dim_certificate",
        "select * from (values ('CRI-A', 'CRI', 'A', 'Debtor Ltda'), "
        "('CRI-B', 'CRI', 'B', 'Other')) as t(certificate_key, "
        "security_type, certificate_code, issue_name)",
    )
    write(
        "fct_delinquency",
        "select * from (values ('CRI-A', date '2026-10-01', '1', true, 0.0, false), "
        "('CRI-B', date '2026-10-01', '1', null, 5.0, false), "
        "('CRI-B', date '2026-11-01', '1', false, 0.0, false)) as t(certificate_key, "
        "reference_month, issuer_cnpj, is_on_alert, balance_overdue_amount, has_late_class)",
    )
    write(
        "fct_alert_movements",
        "select 'CRI-A' as certificate_key, date '2026-10-01' as reference_month, "
        "'1' as issuer_cnpj, 'entered' as movement, date '2026-10-01' as alert_started_month, "
        "true as start_is_known, 2500000::double as unpaid_over_90, "
        "0.25::double as unpaid_over_90_ratio",
    )
    return tmp_path.as_posix()


def test_counts_only_complete_months(tables):
    data = build(tables, "2026-12-23")
    assert (data["latest"], data["months"]) == ("2026-10", ["2026-09", "2026-10"])
    assert data["reports"] == [[1, 0, "CRI", 2, 1, 1]]
    assert data["alerts"] == [
        [1, 0, "CRI", "A", MOVEMENTS.index("entered"), 2.5, 0.25, "2026-10", 1]
    ]


def test_issue_names_stay_out(tables):
    assert "Debtor" not in json.dumps(build(tables, None))


def test_last_check_comes_from_the_manifest(tmp_path):
    manifest = tmp_path / "manifest.jsonl"
    assert last_check(manifest) is None
    manifest.write_text('{"run_id": "20261222T010101Z"}\n{"run_id": "20261223T134505Z"}\n')
    assert last_check(manifest) == "2026-12-23"


def test_writes_the_latest_complete_month_for_the_story(tables, tmp_path, monkeypatch):
    target = tmp_path / "data.json"
    command = ["web", "--tables", tables, "--manifest", str(tmp_path / "none"), "--target"]
    monkeypatch.setattr("sys.argv", [*command, str(target)])
    assert main() == 0
    assert json.loads(target.read_text(encoding="utf-8"))["latest"] == "2026-10"
    assert json.loads((tmp_path / "latest.json").read_text()) == {"latest": "2026-10"}
