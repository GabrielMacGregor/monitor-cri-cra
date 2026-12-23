import sys

import duckdb
import pytest

from monitor import check


@pytest.fixture
def run(tmp_path, monkeypatch):
    def folder(name, rows):
        path = tmp_path / name
        path.mkdir()
        if rows is not None:
            target = (path / check.TABLE).as_posix()
            with duckdb.connect() as db:
                db.execute(f"copy (select * from range({rows})) to '{target}' (format parquet)")
        return str(path)

    def run(before, after, *options):
        published, new = folder("published", before), folder("new", after)
        arguments = ["check", "--published", published, "--new", new, *options]
        monkeypatch.setattr(sys, "argv", arguments)
        return check.main()

    return run


@pytest.mark.parametrize(("before", "after"), [(1000, 1200), (1000, 1000), (1000, 990)])
def test_growing_or_almost_equal_is_published(run, before, after):
    assert run(before, after) == 0


def test_losing_reports_stops_the_publication(run, capsys):
    assert run(1000, 989) == 1
    assert "::error::The number of reports fell from 1,000 to 989." in capsys.readouterr().out


def test_an_intended_loss_is_only_a_warning(run, capsys):
    assert run(1000, 10, "--allow-fewer") == 0
    assert "::warning::" in capsys.readouterr().out


def test_first_publication_has_nothing_to_compare_with(run):
    assert run(None, 1000) == 0
