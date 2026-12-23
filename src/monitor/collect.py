"""Bronze layer: keep every distinct version of the CVM monthly CRI/CRA files.

CVM republishes each yearly file in place. When an issuer restates a report, the row
is replaced (its `Versao` goes up) and the previous figures disappear from the portal.
This collector stores a new immutable copy whenever the content of a file changes, so
the superseded figures can still be compared later.

Usage:
    python -m monitor.collect                 # files CVM still updates (last five years)
    python -m monitor.collect --all-years     # everything since 2019

Copies may live elsewhere (the weekly job keeps them in GitHub Releases). In that case pass
--stored with a text file listing the copies that exist there, one file name per line.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path

BASE_URL = "https://dados.cvm.gov.br/dados/SECURIT/DOC"
DATASETS = ("cri", "cra")
FIRST_YEAR = 2019
UPDATE_WINDOW_YEARS = 5
KEY_COLUMNS = ("CNPJ_Emissora", "Codigo_Identificacao_Certificado", "Data_Referencia", "Versao")
# Only what every year has. `cedente_devedor` is absent or empty in CRI files up to 2021; if
# it vanishes from a newer file, that shows up as a schema change instead of a rejection.
REQUIRED_TABLES = ("geral", "ativo_passivo", "classe")
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class InvalidFileError(Exception):
    """The download is not a usable CVM file, so it must not reach bronze."""


@dataclass
class Response:
    status: int  # 200, 304 or 404
    body: bytes = b""
    last_modified: str | None = None


@dataclass
class Result:
    """One manifest line: what happened to one file in one run."""

    run_id: str
    dataset: str
    year: int
    status: str  # new_version | unchanged | not_published | failed
    url: str
    path: str | None = None
    content_hash: str | None = None
    last_modified: str | None = None
    tables: dict[str, dict] = field(default_factory=dict)
    schema_changes: list[str] = field(default_factory=list)
    error: str | None = None


Fetch = Callable[[str, str | None], Response]


def fetch(url: str, if_modified_since: str | None = None, attempts: int = 4) -> Response:
    """GET with exponential backoff. 304 and 404 are answers, not errors."""
    headers = {"User-Agent": "monitor-cri-cra"}
    if if_modified_since:
        headers["If-Modified-Since"] = if_modified_since
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=60) as reply:
                return Response(200, reply.read(), reply.headers.get("Last-Modified"))
        except urllib.error.HTTPError as error:
            if error.code in (304, 404):
                return Response(error.code)
            if error.code not in RETRYABLE_STATUS or attempt == attempts:
                raise
        except (OSError, HTTPException):
            if attempt == attempts:
                raise
        time.sleep(2**attempt)
    raise AssertionError("unreachable")


def inspect_zip(body: bytes, dataset: str, year: int) -> tuple[str, dict[str, dict]]:
    """Validate the archive and return (content hash, row count and columns per table).

    The hash covers the CSVs and not the ZIP, because CVM regenerates the archives every
    week: new timestamps alone would otherwise look like a new version of the data.
    """
    prefix, suffix = f"inf_mensal_{dataset}_", f"_{year}.csv"
    digest, tables = hashlib.sha256(), {}
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            for name in sorted(archive.namelist()):
                content = archive.read(name)  # also checks the CRC
                digest.update(f"{name}:{hashlib.sha256(content).hexdigest()}\n".encode())
                if name.startswith(prefix) and name.endswith(suffix):
                    lines = content.decode("latin-1").splitlines()
                    table = name.removeprefix(prefix).removesuffix(suffix)
                    columns = lines[0].split(";") if lines else []
                    tables[table] = {"rows": max(len(lines) - 1, 0), "columns": columns}
    except zipfile.BadZipFile as error:
        raise InvalidFileError(f"corrupted ZIP: {error}") from error

    for table in REQUIRED_TABLES:
        if table not in tables:
            raise InvalidFileError(f"table missing: {table}")
        if tables[table]["rows"] == 0:
            raise InvalidFileError(f"table empty: {table}")
        absent = [c for c in KEY_COLUMNS if c not in tables[table]["columns"]]
        if absent:
            raise InvalidFileError(f"key columns missing in {table}: {absent}")
    return digest.hexdigest(), tables


def compare_schema(before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    """Describe tables and columns that appeared or vanished since the last version."""
    changes = [f"-{t}" for t in sorted(before.keys() - after.keys())]
    changes += [f"+{t}" for t in sorted(after.keys() - before.keys())]
    for table in sorted(before.keys() & after.keys()):
        old, new = set(before[table]["columns"]), set(after[table]["columns"])
        changes += [f"-{table}.{c}" for c in sorted(old - new)]
        changes += [f"+{table}.{c}" for c in sorted(new - old)]
    return changes


def load_latest(manifest: Path) -> dict[tuple[str, int], dict]:
    """Last stored version of each file, according to the manifest."""
    latest: dict[tuple[str, int], dict] = {}
    if manifest.exists():
        for line in manifest.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            if entry["status"] == "new_version":
                latest[entry["dataset"], entry["year"]] = entry
            elif entry["status"] == "unchanged":
                # Same content, but remember the newer date so the next request can get a 304.
                latest[entry["dataset"], entry["year"]]["last_modified"] = entry["last_modified"]
    return latest


def collect_file(
    dataset: str,
    year: int,
    run_id: str,
    root: Path,
    previous: dict | None,
    current_year: int,
    get: Fetch = fetch,
    stored: frozenset[str] = frozenset(),
) -> Result:
    url = f"{BASE_URL}/INF_MENSAL_{dataset.upper()}/DADOS/inf_mensal_{dataset}_{year}.zip"
    result = Result(run_id, dataset, year, "failed", url)
    if previous:
        copy = root / previous["path"]
        if not copy.exists() and copy.name not in stored:
            previous = None  # the copy was lost: download it again
    try:
        response = get(url, previous["last_modified"] if previous else None)
        if response.status == 404:
            if year != current_year or previous:
                raise InvalidFileError("file no longer on the portal (404)")
            result.status = "not_published"  # expected in the first weeks of the year
            return result
        if response.status == 304:
            result.status = "unchanged"
            result.path, result.content_hash = previous["path"], previous["content_hash"]
            result.last_modified = previous["last_modified"]
            return result

        content_hash, tables = inspect_zip(response.body, dataset, year)
        result.content_hash, result.last_modified = content_hash, response.last_modified
        if previous and previous["content_hash"] == content_hash:
            result.status, result.path = "unchanged", previous["path"]
            return result

        relative = Path("bronze") / f"{dataset}_{year}_{run_id}_{content_hash[:12]}.zip"
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        partial.write_bytes(response.body)
        partial.replace(target)  # atomic: a crash never leaves a half-written version
        result.status, result.path, result.tables = "new_version", relative.as_posix(), tables
        result.schema_changes = compare_schema(previous["tables"], tables) if previous else []
    except (OSError, HTTPException, InvalidFileError) as error:
        result.error = f"{type(error).__name__}: {error}"
    return result


def run(
    root: Path,
    years: list[int],
    now: datetime,
    get: Fetch = fetch,
    stored: frozenset[str] = frozenset(),
) -> list[Result]:
    """Collect every dataset/year. One failing file does not stop the others."""
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / "manifest.jsonl"
    latest = load_latest(manifest)
    run_id = now.strftime("%Y%m%dT%H%M%SZ")
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(collect_file, d, y, run_id, root, latest.get((d, y)), now.year, get, stored)
            for d in DATASETS
            for y in years
        ]
        results = [f.result() for f in futures]
    with manifest.open("a", encoding="utf-8", newline="\n") as out:
        for result in results:
            out.write(json.dumps(asdict(result), ensure_ascii=False) + "\n")
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--all-years", action="store_true", help=f"start in {FIRST_YEAR}")
    parser.add_argument("--stored", type=Path, help="file listing copies kept elsewhere")
    args = parser.parse_args()

    now = datetime.now(UTC)
    start = FIRST_YEAR if args.all_years else now.year - UPDATE_WINDOW_YEARS + 1
    stored = (
        frozenset(args.stored.read_text(encoding="utf-8").split()) if args.stored else frozenset()
    )
    results = run(args.root, list(range(start, now.year + 1)), now, stored=stored)
    for r in results:
        rows = f"{r.tables['geral']['rows']:>6} reports" if r.tables else ""
        print(f"{r.dataset} {r.year}  {r.status:<13} {rows}{r.error or ''}")
        for change in r.schema_changes:
            print(f"    schema: {change}")
    return 1 if any(r.status == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
