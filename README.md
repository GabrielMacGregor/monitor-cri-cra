# CRI/CRA Monitor

[![CI](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/ci.yml/badge.svg)](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/ci.yml)
[![Weekly collection](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/collect.yml/badge.svg)](https://github.com/GabrielMacGregor/monitor-cri-cra/actions/workflows/collect.yml)

Versioned history of Brazilian securitization reports (CRI and CRA), built from
[CVM open data](https://dados.cvm.gov.br/).

## See it online

| [Data story](https://gabrielmacgregor.github.io/monitor-cri-cra/?lang=en) | [Dashboard](https://gabrielmacgregor.github.io/monitor-cri-cra/dashboard/?lang=en) |
|:---:|:---:|
| [![Data story: Late payments are back in Brazilian farm credit](docs/images/data-story.jpg)](https://gabrielmacgregor.github.io/monitor-cri-cra/?lang=en) | [![Dashboard: Alerts of the month](docs/images/online-dashboard.jpg)](https://gabrielmacgregor.github.io/monitor-cri-cra/dashboard/?lang=en) |
| What the October 2026 reports say about agribusiness securities | Alerts by month and by issuer, updated after each collection |
| **[Read in English](https://gabrielmacgregor.github.io/monitor-cri-cra/?lang=en)** · **[Ler em português](https://gabrielmacgregor.github.io/monitor-cri-cra/?lang=pt)** | **[Open in English](https://gabrielmacgregor.github.io/monitor-cri-cra/dashboard/?lang=en)** · **[Abrir em português](https://gabrielmacgregor.github.io/monitor-cri-cra/dashboard/?lang=pt)** |

There is also a [Power BI report](#power-bi-report) with the same figures.

**Status:** every week, GitHub Actions collects the files, rebuilds and tests the delinquency model
(dbt and DuckDB) and publishes the tables that the dashboard and the Power BI report read. The same
steps also run [locally in Apache Airflow](#run-it-in-airflow), which publishes nothing.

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

GitHub Actions is scheduled to collect every Monday, and again on Wednesday in case GitHub delays or
skips the first run. If nothing changed in between, the second run stores no new copy. The copies are
kept in [Releases](https://github.com/GabrielMacGregor/monitor-cri-cra/releases), and the manifest is
committed only after they are uploaded.

After each collection, and whenever the model changes, GitHub Actions rebuilds silver and gold from
every stored copy and runs the dbt tests on the real data. If they pass, the tables the report reads
are published in the [`gold` release](https://github.com/GabrielMacGregor/monitor-cri-cra/releases/tag/gold).
If anything fails, the previous tables stay there.

## The model

The data goes through the three layers of a medallion architecture:

| Layer | Where | What it holds |
|---|---|---|
| Bronze | Releases, `data/manifest.jsonl` and the `bronze` schema | Every version of the CVM files, unchanged |
| Silver | `silver` schema (dbt `staging` and `intermediate`) | Typed data, CRI and CRA together, one row per report revision |
| Gold | `gold` schema (dbt `marts`) | Facts and dimensions ready for analysis |

```mermaid
graph LR
    A["CVM files"] --> B
    subgraph bronze [Bronze]
        B["Every version"]
    end
    subgraph silver [Silver]
        C["Typed, CRI + CRA"] --> D["Report revisions"]
    end
    subgraph gold [Gold]
        E["fct_delinquency"] --> H["fct_alerts"]
        E --> I["fct_alert_movements"]
        E --> K["dim_month"]
        H --> I
        F["fct_restatements"]
        G["dim_certificate, dim_issuer"]
    end
    B --> C
    D --> E
    D --> F
    D --> G
    E --> J["Power BI"]
    G --> J
    I --> J
    K --> J
```

- `fct_delinquency`: unpaid receivables by days late, per certificate and month.
- `fct_alerts`: periods with more than 10% of the portfolio unpaid for over 90 days, and how each
  one ended.
- `fct_alert_movements`: what happened to each alert in each month (entered, stayed, returned, left
  or stopped reporting). It feeds the dashboard.
- `fct_restatements`: what a report said before and after each correction. It starts empty and
  fills up as CVM replaces reports.

The reasoning behind the keys, the signal, the alert rule and the exclusions is in
[docs/decisions.md](docs/decisions.md).

## Power BI report

Open `powerbi/monitor.pbip` in Power BI Desktop and refresh. It reads the tables of the
[`gold` release](https://github.com/GabrielMacGregor/monitor-cri-cra/releases/tag/gold), so nothing
else has to run. The first time, Power BI asks how to connect to github.com: choose "Anonymous". If it
then says that there are pending changes, choose "Apply changes".

![Alerts of the month, October 2026](docs/images/alerts-of-the-month.jpg)

A second page, "Alerts by issuer", compares securitization companies. Selecting one shows its history
and its issues on alert.

![Alerts by issuer, October 2026](docs/images/alerts-by-issuer.jpg)

The online dashboard has the same two pages and rules. It identifies issues by code only, because many
names mention the debtor, and warns about the months with known problems in the source.

## Run it

```bash
python -m venv .venv
.venv/Scripts/activate            # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev,model]"
python -m monitor.collect --all-years   # first run: everything since 2019, about 35 MB
python -m monitor.collect               # later runs: the five years CVM still updates
python -m monitor.load                  # load the copies into DuckDB
dbt build --project-dir transform --profiles-dir transform
pytest
```

To see a change to the model in Power BI before it is published, export the tables and serve them
locally:

```bash
python -m monitor.export
python -m http.server 8765 --bind 127.0.0.1 --directory data/dashboard
```

Then set the `BaseUrl` parameter to `http://localhost:8765/` in Power BI Desktop and refresh. Saving
the project writes that address to `expressions.tmdl`, so do not commit it.

To see the website locally, after `python -m monitor.export`:

```bash
python -m monitor.web
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

A local run downloads its own copies to `data/bronze/`, which Git ignores.

## Run it in Airflow

The same pipeline also runs as an Airflow DAG on your own computer: collect the files, load them into
DuckDB, build and test the model with dbt, export the tables and check them. It needs only Docker:

```bash
docker compose up
```

The first start builds the image and takes a few minutes. Then open <http://localhost:8080>, which
only your computer can reach. The DAG runs once at the start and then every Monday at 10:00 (São
Paulo), if the container is on. The **Trigger** button runs it at any time.

![A finished run of the five tasks in Airflow](docs/images/airflow-run.jpg)

- **It publishes nothing.** It has no access to the Releases, to `data/manifest.jsonl` or to the
  website. Its files stay in Docker volumes.
- **A failed collection is tried again** up to three times, after 1 to 2, 2 to 4 and 4 to 8 minutes.
  Any other failure stops the run at once. The end of the task's log says where it stopped.
- **Past years:** turn on "All years" when you trigger the DAG. This downloads today's file for every
  year since 2019. It does not recover versions that CVM has already replaced: only the copies in the
  [Releases](https://github.com/GabrielMacGregor/monitor-cri-cra/releases) have those.
- **A run that loses reports is not approved.** The check compares it with the last approved run and
  keeps that run's tables. The first run has nothing to compare with, so it becomes the reference. To
  accept a real drop, delete the reference and run again:

```bash
docker compose exec airflow rm -r /data/approved
```

After a change to `pyproject.toml`, start with `docker compose up --build`. To stop, use
`docker compose down`. Adding `--volumes` also deletes the copies and the run history.

[docs/decisions.md](docs/decisions.md#github-actions-runs-production-and-airflow-runs-locally)
explains why the project has both Airflow and GitHub Actions.

## Data license

The reports belong to CVM (Comissão de Valores Mobiliários) and are published under the
[Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/). The files in the
`bronze` releases are unmodified copies. The tables in the `gold` release are derived from them and
under the same license. Figures are as reported by the issuers and are not investment advice.
