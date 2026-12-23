# CRI/CRA Monitor

[![CI](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/ci.yml/badge.svg)](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/ci.yml)
[![Weekly collection](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/collect.yml/badge.svg)](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/collect.yml)

Versioned history of Brazilian securitization reports (CRI and CRA), built from
[CVM open data](https://dados.cvm.gov.br/).

**Status:** the collection layer (bronze) runs every week. Modeling, orchestration and the dashboard are
planned and not built yet.

## Why keep versions

Securitization companies file a monthly report for each CRI/CRA and can restate it later. CVM
publishes the reports in yearly files and overwrites them, so only the latest version of each
report remains. In the files downloaded on 22 December 2026, 13% of the 2026 CRI reports and 17%
of the CRA ones had already been restated, and none of the earlier versions were available.

This project stores a new copy whenever a file's content changes, which makes it possible to see
what was restated, when, and by how much. That history starts on the first collection: versions
replaced before it cannot be recovered.

## How collection works

- Stores each distinct version as an immutable file and logs every run in
  [`data/manifest.jsonl`](data/manifest.jsonl).
- Compares the CSV contents, not the ZIP, so a regenerated archive is not a new version.
- Rejects corrupted files and files missing key tables or columns before they reach storage.
- Reports tables and columns that appear or disappear between versions.
- Retries temporary errors. One failing file does not stop the others, and the run exits with 1.

GitHub Actions collects every Monday. The copies are kept in
[Releases](https://github.com/GabrielMacGregor/monitor-cri-cra/releases), and the manifest is
committed only after they are uploaded.

## Run it

```bash
python -m venv .venv
.venv/Scripts/activate            # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
python -m monitor.collect --all-years   # first run: everything since 2019, about 35 MB
python -m monitor.collect               # later runs: the five years CVM still updates
pytest
```

A local run downloads its own copies to `data/bronze/`, which Git ignores.

## Data license

The reports belong to CVM (Comissão de Valores Mobiliários) and are published under the
[Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/). The files in Releases
are unmodified copies. Figures are as reported by the issuers and are not investment advice.
