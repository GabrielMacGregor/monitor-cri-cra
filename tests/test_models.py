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


def report(code, unpaid, version=1, month="2026-09-01", issuer="1", not_due="900"):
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
        "Nao_Pagos_Ate30Dias": unpaid,
        **{f"Nao_Pagos_{b}": "" if unpaid == "" else "0" for b in BANDS[1:]},
        "Creditos_Vencidos": unpaid,
        "Valor_Atualizado_Emissao": "1000",
        "Classe": "Sênior",
        "Situacao": "Adimplente",
    }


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
    return query(f"select {column} from marts.fct_delinquency where certificate_key = '{code}'")


def test_restatement_keeps_both_figures_and_the_fact_uses_the_new_one(query):
    columns = "previous_version, version, previous_unpaid_amount, unpaid_amount, unpaid_change"
    rows = query(
        f"select {columns} from marts.fct_restatements where certificate_key = 'CRI-RESTATED'"
    )
    assert rows == [(1, 2, 0, 50, 50)]
    assert delinquency(query, "CRI-RESTATED", "unpaid_amount") == [(50,)]


def test_change_without_new_version_is_seen_even_when_it_is_undone(query):
    rows = query(
        "select unpaid_change from marts.fct_restatements "
        "where certificate_key = 'CRI-SILENT' order by revision"
    )
    assert rows == [(1,), (-1,)]
    assert delinquency(query, "CRI-SILENT", "unpaid_amount") == [(1,)]


def test_only_real_changes_count_as_restatements(query):
    keys = query("select distinct certificate_key from marts.fct_restatements order by 1")
    assert keys == [("CRI-RESTATED",), ("CRI-SILENT",)]


def test_ratio_is_empty_when_it_would_mislead(query):
    assert delinquency(query, "CRI-STABLE", "unpaid_ratio") == [(0.1,)]
    assert delinquency(query, "CRI-NEGATIVE", "unpaid_ratio") == [(None,)]
    assert delinquency(query, "CRI-NOTHING", "unpaid_ratio") == [(None,)]


def test_reports_without_the_signal_or_a_code_stay_out_of_the_fact(query):
    assert delinquency(query, "CRI-OLDFORM", "*") == []
    assert query("select * from marts.dim_certificate where certificate_code = 'X'") == []


def test_transfer_is_one_certificate_with_the_current_issuer(query):
    sql = "select was_transferred, current_issuer_cnpj from marts.dim_certificate"
    assert query(f"{sql} where certificate_key = 'CRI-MOVED'") == [(True, "2")]


def test_last_line_wins_when_a_report_is_repeated(query):
    assert delinquency(query, "CRI-TWICE", "unpaid_amount") == [(7,)]


def test_same_code_in_cri_and_cra_is_two_certificates(query):
    assert delinquency(query, "CRI-SHARED", "unpaid_amount") == [(0,)]
    assert delinquency(query, "CRA-SHARED", "unpaid_amount") == [(100,)]
