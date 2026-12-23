"""Run the loader and dbt on three small simulated collections of the same files."""

import io
import zipfile
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")
dbt = pytest.importorskip("dbt.cli.main")

from monitor.load import TABLES, load  # noqa: E402

TRANSFORM = Path(__file__).parents[1] / "transform"
RUNS = ("20261221T120000Z", "20261228T120000Z", "20270104T120000Z")
BANDS = (
    "Ate30Dias 31a60Dias 61a90Dias 91a120Dias 121a150Dias 151a180Dias 181a360Dias Acima361Dias"
).split()


def report(
    code,
    unpaid,
    version=1,
    month="2026-09-01",
    issuer="1",
    not_due="900",
    over_90=False,
    size="1000",
    issue_value="1000",
):
    """`size` is the certificate in every other table: assets, receivables and amount paid in."""
    return {
        "Codigo_Identificacao_Certificado": code,
        "Data_Referencia": month,
        "Versao": version,
        "CNPJ_Emissora": issuer,
        "Companhia_Emissora": f"Issuer {issuer}",
        "Agente_Fiduciario": "Trustee",
        "Nome_Emissao": "Emissão",
        "Data_Emissao": "2020-01-01",
        "Data_Entrega": "2026-11-28",
        "Tipo_Lastro": "Créditos",
        "A_Vencer": not_due,
        "Nao_Pagos": unpaid,
        **{f"Nao_Pagos_{b}": "" if unpaid == "" else "0" for b in BANDS},
        f"Nao_Pagos_{'91a120Dias' if over_90 else 'Ate30Dias'}": unpaid,
        "Creditos_Vencidos": unpaid,
        "Ativo": size,
        # One name in the CRI files and another in the CRA ones.
        **dict.fromkeys(("Creditos", "Direitos_Creditorios"), size),
        **dict.fromkeys(("Total_Integralizado", "Valor_Total_Integralizado"), size),
        "Valor_Atualizado_Emissao": issue_value,
        "Classe": "Sênior",
        "Situacao": "Adimplente",
    }


def late(code, month, unpaid, not_due="900", **sizes):
    month = f"2026-{month:02}-01"
    return report(code, unpaid, month=month, not_due=not_due, over_90=True, **sizes)


def named(code, name, month="2026-09-01", issuer="9"):
    return {**report(code, "0", month=month, issuer=issuer), "Companhia_Emissora": name}


def save(folder, dataset, run_id, rows):
    text = "\n".join(";".join(map(str, r)) for r in [rows[0].keys(), *(r.values() for r in rows)])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for source in TABLES[dataset].values():
            name = f"inf_mensal_{dataset}_{source}_2026.csv"
            archive.writestr(name, text.encode("latin-1"))
    (folder / f"{dataset}_2026_{run_id}_abc.zip").write_bytes(buffer.getvalue())


@pytest.fixture(scope="module")
def query(tmp_path_factory):
    folder = tmp_path_factory.mktemp("models")
    stable = [
        report("STABLE", "100"),
        report("OLDFORM", ""),
        report("X", "100"),
        report("NEGATIVE", "100", not_due="-900"),
        report("NOTHING", "0", not_due="0"),
        report("MOVED", "0", month="2026-08-01", issuer="1"),
        report("MOVED", "0", month="2026-09-01", issuer="2"),
        report("TWICE", "5"),
        report("TWICE", "7"),
        report("SHARED", "0"),
        *[late("ENDED", month, unpaid) for month, unpaid in [(5, 0), (6, 300), (7, 600), (8, 0)]],
        *[late("AGAIN", month, unpaid) for month, unpaid in [(6, 300), (7, 0), (8, 300), (9, 300)]],
        *[late("SKIPPED", month, unpaid) for month, unpaid in [(6, 300), (8, 300), (9, 0)]],
        late("ATLIMIT", 9, 100),
        late("NEWEST", 10, 0),
        *[late("MONTHLY", month, 0) for month in range(1, 10)],  # no gaps in the calendar
        late("GONE", 1, 300),
        late("EMPTIED", 8, 300),
        late("EMPTIED", 9, 0, not_due="0"),
        # A portfolio nothing else in the report supports, in the middle of an alert.
        late("ABSURD", 6, 0),
        late("ABSURD", 7, 300),
        late("ABSURD", 8, 300, not_due="435000000"),
        late("ABSURD", 9, 300),
        # Off the list with nothing paid: the same debt, now filed as recently late.
        *[late("ROLLED", month, 300) for month in (6, 7)],
        report("ROLLED", 300, month="2026-08-01", not_due="900"),
        report("ROLLED", 300, not_due="900"),
        # Off the list with exactly the limit still unpaid.
        late("ATEDGE", 7, 300),
        report("ATEDGE", 100, month="2026-08-01", not_due="900"),
        report("ATEDGE", 100, not_due="900"),
        # Ten times the usual portfolio, and the rest of the report agrees: the issue grew.
        *[late("GREW", month, 300) for month in (6, 7)],
        late("GREW", 8, 300, not_due="12000", size="12300"),
        # Above any real issue, even though the rest of the report repeats the figure.
        late("HUGE", 9, 0, not_due="20000000000", size="20000000000"),
        # Exactly at the tolerance, against the issue value alone.
        late("TOLERATED", 7, 0, not_due="100", size="0", issue_value="100"),
        late("TOLERATED", 8, 0, not_due="100", size="0", issue_value="100"),
        late("TOLERATED", 9, 0, not_due="500", size="0", issue_value="100"),
        *[named(f"OLD{i}", "Former name", month="2025-08-01") for i in range(3)],
        *[named(f"TYPO{i}", "Acme Securtizadora") for i in range(2)],
        named("OTHER", "ACME S.A."),
        *[named(f"ZERO{i}", "0", issuer="8") for i in range(2)],
        named("LETTERS", "BETA SECURITIZADORA S.A4", issuer="8"),
    ]
    for run_id, restated, silent in zip(RUNS, [("0", 1), ("50", 2), ("50", 2)], "121", strict=True):
        changing = [report("RESTATED", *restated), report("SILENT", silent)]
        save(folder, "cri", run_id, stable + changing)
        save(folder, "cra", run_id, [report("SHARED", "100")])

    database = folder / "test.duckdb"
    load(folder, database)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("MONITOR_DB", database.as_posix())
        where = ["--project-dir", str(TRANSFORM), "--profiles-dir", str(TRANSFORM)]
        output = ["--target-path", str(folder / "target"), "--log-path", str(folder / "logs")]
        result = dbt.dbtRunner().invoke(["build", *where, *output])
    assert result.success, result.exception
    with duckdb.connect(str(database)) as db:
        yield lambda sql: db.execute(sql).fetchall()


def delinquency(query, code, column):
    return query(f"select {column} from gold.fct_delinquency where certificate_key = '{code}'")


def test_restatement_keeps_both_figures_and_the_fact_uses_the_new_one(query):
    columns = "previous_version, version, previous_unpaid_amount, unpaid_amount, unpaid_change"
    rows = query(
        f"select {columns} from gold.fct_restatements where certificate_key = 'CRI-RESTATED'"
    )
    assert rows == [(1, 2, 0, 50, 50)]
    assert delinquency(query, "CRI-RESTATED", "unpaid_amount") == [(50,)]


def test_change_without_new_version_is_seen_even_when_it_is_undone(query):
    rows = query(
        "select unpaid_change from gold.fct_restatements "
        "where certificate_key = 'CRI-SILENT' order by revision"
    )
    assert rows == [(1,), (-1,)]
    assert delinquency(query, "CRI-SILENT", "unpaid_amount") == [(1,)]


def test_only_real_changes_count_as_restatements(query):
    keys = query("select distinct certificate_key from gold.fct_restatements order by 1")
    assert keys == [("CRI-RESTATED",), ("CRI-SILENT",)]


def test_ratio_is_empty_when_it_would_mislead(query):
    assert delinquency(query, "CRI-STABLE", "unpaid_ratio") == [(0.1,)]
    assert delinquency(query, "CRI-NEGATIVE", "unpaid_ratio") == [(None,)]
    assert delinquency(query, "CRI-NOTHING", "unpaid_ratio") == [(None,)]


def test_empty_ratio_says_why(query):
    columns = "no_ratio_reason, unpaid_over_90_ratio, is_on_alert"
    assert delinquency(query, "CRI-NEGATIVE", columns) == [("negative_amount", None, None)]
    assert delinquency(query, "CRI-NOTHING", columns) == [("no_portfolio", None, None)]
    assert delinquency(query, "CRI-HUGE", columns) == [("implausible_portfolio", None, None)]
    assert delinquency(query, "CRI-STABLE", "no_ratio_reason") == [(None,)]


def test_portfolio_is_implausible_only_when_nothing_else_supports_it(query):
    def reasons(code):
        return query(
            "select month(reference_month), no_ratio_reason from gold.fct_delinquency "
            f"where certificate_key = 'CRI-{code}' order by reference_month"
        )

    assert reasons("ABSURD") == [(6, None), (7, None), (8, "implausible_portfolio"), (9, None)]
    assert reasons("GREW") == [(6, None), (7, None), (8, None)]
    assert reasons("TOLERATED") == [(7, None), (8, None), (9, None)]
    # Marked, not fixed.
    sql = "select not_due_amount from gold.fct_delinquency where certificate_key = 'CRI-ABSURD'"
    assert query(f"{sql} and month(reference_month) = 8") == [(435_000_000,)]


def test_reports_without_the_signal_or_a_code_stay_out_of_the_fact(query):
    assert delinquency(query, "CRI-OLDFORM", "*") == []
    assert query("select * from gold.dim_certificate where certificate_code = 'X'") == []


def test_transfer_is_one_certificate_with_the_current_issuer(query):
    sql = "select was_transferred, current_issuer_cnpj from gold.dim_certificate"
    assert query(f"{sql} where certificate_key = 'CRI-MOVED'") == [(True, "2")]


def test_issuer_goes_by_its_most_common_recent_name_without_the_known_typos(query):
    sql = "select issuer_name from gold.dim_issuer where issuer_cnpj = '9'"
    assert query(sql) == [("Acme Securitizadora",)]


def test_issuer_name_without_letters_is_the_last_choice(query):
    sql = "select issuer_name from gold.dim_issuer where issuer_cnpj = '8'"
    assert query(sql) == [("BETA SECURITIZADORA S.A.",)]


def test_last_line_wins_when_a_report_is_repeated(query):
    assert delinquency(query, "CRI-TWICE", "unpaid_amount") == [(7,)]


def test_same_code_in_cri_and_cra_is_two_certificates(query):
    assert delinquency(query, "CRI-SHARED", "unpaid_amount") == [(0,)]
    assert delinquency(query, "CRA-SHARED", "unpaid_amount") == [(100,)]


def alerts(query, code):
    return query(
        "select month(started_month), start_is_known, months_on_alert, is_confirmed, status "
        f"from gold.fct_alerts where certificate_key = 'CRI-{code}' order by alert_number"
    )


def test_alert_runs_from_the_first_report_over_the_limit_until_it_drops(query):
    assert alerts(query, "ENDED") == [(6, True, 2, True, "below_limit")]
    sql = "select month(ended_month), peak_ratio, last_ratio from gold.fct_alerts"
    assert query(f"{sql} where certificate_key = 'CRI-ENDED'") == [(8, 0.4, 0.4)]


def test_relapse_is_a_second_alert_and_an_unseen_start_is_marked(query):
    assert alerts(query, "AGAIN") == [
        (6, False, 1, False, "below_limit"),
        (8, True, 2, True, "open"),
    ]


def test_exactly_at_the_limit_or_recently_late_is_not_an_alert(query):
    assert alerts(query, "ATLIMIT") == []
    assert delinquency(query, "CRI-ATLIMIT", "unpaid_over_90_ratio") == [(0.1,)]
    assert delinquency(query, "CRI-TWICE", "is_on_alert") == [(False,)]


def test_implausible_portfolio_does_not_end_an_alert(query):
    assert alerts(query, "ABSURD") == [(7, True, 2, True, "open")]


def test_silence_is_not_reported_as_recovery(query):
    assert alerts(query, "GONE") == [(1, False, 1, False, "stopped_reporting")]
    assert alerts(query, "EMPTIED") == [(8, False, 1, False, "ratio_unavailable")]


def test_movements_say_what_happened_to_each_alert(query):
    def moves(code):
        return query(
            "select month(reference_month), movement from gold.fct_alert_movements "
            f"where certificate_key = 'CRI-{code}' order by reference_month"
        )

    assert moves("ENDED") == [(6, "entered"), (7, "stayed"), (8, "left")]
    # October is still being filed: a missing report there says nothing yet.
    october = (10, "no_usable_report")
    assert moves("AGAIN") == [
        (6, "first_seen"),
        (7, "left"),
        (8, "entered"),
        (9, "stayed"),
        october,
    ]
    assert moves("ROLLED") == [(6, "first_seen"), (7, "stayed"), (8, "still_unpaid")]
    assert moves("ATEDGE") == [(7, "first_seen"), (8, "left")]
    assert moves("EMPTIED") == [(8, "first_seen"), (9, "no_usable_report")]
    assert moves("ABSURD") == [
        (7, "entered"),
        (8, "no_usable_report"),
        (9, "returned"),
        october,
    ]
    assert moves("SKIPPED") == [
        (6, "first_seen"),
        (7, "no_usable_report"),
        (8, "returned"),
        (9, "left"),
    ]


def test_movements_keep_the_start_of_the_alert_across_a_gap(query):
    def starts(code):
        rows = query(
            "select month(alert_started_month) from gold.fct_alert_movements "
            f"where certificate_key = 'CRI-{code}' order by reference_month"
        )
        return [month for (month,) in rows]

    assert starts("SKIPPED") == [6, 6, 6, 6]
    assert starts("AGAIN") == [6, 6, 8, 8, 8]
    known = query(
        "select start_is_known from gold.fct_alert_movements "
        "where certificate_key = 'CRI-AGAIN' order by reference_month"
    )
    assert known == [(False,), (False,), (True,), (True,), (True,)]


def test_partial_month_is_not_the_latest_complete_one(query):
    rows = query(
        "select month(reference_month), is_complete, is_latest_complete from gold.dim_month"
    )
    assert (10, False, False) in rows
    assert (9, True, True) in rows
