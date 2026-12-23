import io
import json
import urllib.error
import zipfile
from datetime import UTC, datetime

import pytest

from monitor import collect
from monitor.collect import InvalidFileError, Response, compare_schema, inspect_zip, run

HEADER = ";".join(collect.KEY_COLUMNS) + ";Valor"
MONDAY = datetime(2026, 12, 21, 12, tzinfo=UTC)
NEXT_WEEK = datetime(2026, 12, 28, 12, tzinfo=UTC)


def make_zip(dataset="cri", year=2026, value="100", stamp=(2026, 12, 20, 0, 0, 0), skip=(), **csv):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for table in collect.REQUIRED_TABLES:
            if table in skip:
                continue
            text = csv.get(table, f"{HEADER}\n1;ABC;2026-10-01;1;{value}\n")
            name = f"inf_mensal_{dataset}_{table}_{year}.csv"
            archive.writestr(zipfile.ZipInfo(name, stamp), text.encode("latin-1"))
    return buffer.getvalue()


class Portal:
    """Stands in for CVM: serves the CRI file it is given and a constant CRA file."""

    def __init__(self, cri):
        self.cri, self.asked = cri, []

    def __call__(self, url, since):
        self.asked.append((url, since))
        if "CRA" in url:
            return Response(200, make_zip("cra"), "cra-date")
        if isinstance(self.cri, Exception):
            raise self.cri
        return self.cri


def cri_result(root, portal, now, years=(2026,)):
    return next(r for r in run(root, list(years), now, portal) if r.dataset == "cri")


def stored(root):
    return sorted(p.name for p in (root / "bronze").glob("cri_*"))


def test_restated_file_is_stored_next_to_the_old_one(tmp_path):
    old, new = make_zip(value="100"), make_zip(value="250")
    first = cri_result(tmp_path, Portal(Response(200, old, "d1")), MONDAY)
    second = cri_result(tmp_path, Portal(Response(200, new, "d2")), NEXT_WEEK)
    assert (first.status, second.status) == ("new_version", "new_version")
    assert (tmp_path / first.path).read_bytes() == old
    assert (tmp_path / second.path).read_bytes() == new


def test_regenerated_zip_with_same_data_is_not_a_new_version(tmp_path):
    cri_result(tmp_path, Portal(Response(200, make_zip(), "d1")), MONDAY)
    again = make_zip(stamp=(2026, 12, 27, 0, 0, 0))
    assert again != make_zip()
    assert cri_result(tmp_path, Portal(Response(200, again, "d2")), NEXT_WEEK).status == "unchanged"
    assert len(stored(tmp_path)) == 1
    # The next request must use the newer date, or the server would never answer 304.
    portal = Portal(Response(304))
    assert cri_result(tmp_path, portal, NEXT_WEEK).status == "unchanged"
    assert [since for url, since in portal.asked if "CRI" in url] == ["d2"]


def test_lost_copy_is_downloaded_again(tmp_path):
    first = cri_result(tmp_path, Portal(Response(200, make_zip(), "d1")), MONDAY)
    (tmp_path / first.path).unlink()
    portal = Portal(Response(200, make_zip(), "d1"))
    assert cri_result(tmp_path, portal, NEXT_WEEK).status == "new_version"
    assert [since for url, since in portal.asked if "CRI" in url] == [None]


def test_copy_kept_elsewhere_counts_as_stored(tmp_path):
    first = cri_result(tmp_path, Portal(Response(200, make_zip(), "d1")), MONDAY)
    copy = tmp_path / first.path
    copy.unlink()
    portal = Portal(Response(304))
    results = run(tmp_path, [2026], NEXT_WEEK, portal, stored=frozenset({copy.name}))
    assert next(r for r in results if r.dataset == "cri").status == "unchanged"
    assert [since for url, since in portal.asked if "CRI" in url] == ["d1"]


def test_failure_is_recorded_and_does_not_stop_other_files(tmp_path):
    results = run(tmp_path, [2026], MONDAY, Portal(urllib.error.URLError("down")))
    assert {r.dataset: r.status for r in results} == {"cri": "failed", "cra": "new_version"}
    lines = [json.loads(x) for x in (tmp_path / "manifest.jsonl").read_text("utf-8").splitlines()]
    assert "down" in next(x["error"] for x in lines if x["dataset"] == "cri")


def test_failure_does_not_erase_the_known_version(tmp_path):
    cri_result(tmp_path, Portal(Response(200, make_zip(), "d1")), MONDAY)
    cri_result(tmp_path, Portal(urllib.error.URLError("down")), NEXT_WEEK)
    assert cri_result(tmp_path, Portal(Response(200, make_zip(), "d1")), NEXT_WEEK).status == (
        "unchanged"
    )


def test_404_is_only_accepted_for_a_current_year_never_seen(tmp_path):
    january = datetime(2027, 1, 4, tzinfo=UTC)
    missing = Portal(Response(404))
    assert cri_result(tmp_path / "a", missing, january, [2027]).status == "not_published"
    assert cri_result(tmp_path / "b", missing, january, [2025]).status == "failed"
    cri_result(tmp_path / "c", Portal(Response(200, make_zip(), "d1")), MONDAY)
    assert cri_result(tmp_path / "c", missing, NEXT_WEEK).status == "failed"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"<html>maintenance</html>", "corrupted"),
        (make_zip(skip=("classe",)), "table missing: classe"),
        (make_zip(geral=HEADER + "\n"), "table empty: geral"),
        (make_zip(geral="A;B\n1;2\n"), "key columns missing in geral"),
    ],
)
def test_bad_files_never_reach_bronze(tmp_path, body, message):
    with pytest.raises(InvalidFileError, match=message):
        inspect_zip(body, "cri", 2026)
    assert cri_result(tmp_path, Portal(Response(200, body)), MONDAY).status == "failed"
    assert stored(tmp_path) == []


def test_schema_changes_are_named():
    before = {"geral": {"columns": ["A", "B"]}, "old": {"columns": []}}
    after = {"geral": {"columns": ["A", "C"]}, "new": {"columns": []}}
    assert compare_schema(before, after) == ["-old", "+new", "-geral.B", "+geral.C"]


def test_optional_table_may_be_missing_but_its_loss_is_reported(tmp_path):
    def with_optional(body):
        buffer = io.BytesIO(body)
        with zipfile.ZipFile(buffer, "a") as archive:
            archive.writestr("inf_mensal_cri_cedente_devedor_2026.csv", HEADER + "\n")
        return buffer.getvalue()

    full, reduced = with_optional(make_zip()), make_zip()
    assert cri_result(tmp_path, Portal(Response(200, full)), MONDAY).status == "new_version"
    second = cri_result(tmp_path, Portal(Response(200, reduced)), NEXT_WEEK)
    assert (second.status, second.schema_changes) == ("new_version", ["-cedente_devedor"])


def http_error(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


@pytest.mark.parametrize(
    ("errors", "calls"), [([http_error(503), TimeoutError()], 3), ([http_error(403)], 1)]
)
def test_only_temporary_errors_are_retried(monkeypatch, errors, calls):
    made = []

    class Reply(io.BytesIO):
        headers = {"Last-Modified": "d1"}

    def urlopen(request, timeout):
        made.append(request)
        if len(made) <= len(errors):
            raise errors[len(made) - 1]
        return Reply(b"ok")

    monkeypatch.setattr(collect.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(collect.time, "sleep", lambda seconds: None)
    if calls == 1:
        with pytest.raises(urllib.error.HTTPError):
            collect.fetch("https://example.test")
    else:
        assert collect.fetch("https://example.test").body == b"ok"
    assert len(made) == calls
