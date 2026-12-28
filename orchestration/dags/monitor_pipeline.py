"""Local orchestration of the pipeline that GitHub Actions runs in production.

Each task calls a command that already exists, so there is no pipeline logic here: this file only
says when each step runs, what it depends on and what happens when it fails.
"""

from __future__ import annotations

import logging
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Param

BIN = "/opt/monitor/bin"  # the pipeline's own environment, separate from Airflow's
DATABASE = "/data/warehouse.duckdb"
CANDIDATE = "/data/candidate"  # tables just exported, not checked yet
APPROVED = "/data/approved"  # tables of the last run that passed the check


def explain_failure(context) -> None:
    """Runs after the last attempt. The message is the last thing in the task's log."""
    task = context["ti"]
    logging.getLogger("monitor").error(
        "PIPELINE STOPPED at '%s' after %s attempt(s). The next tasks did not run and the tables "
        "in %s are still the ones of the last approved run. Error: %s",
        task.task_id,
        task.try_number,
        APPROVED,
        context.get("exception"),
    )


with DAG(
    dag_id="monitor_pipeline",
    description="CVM files -> DuckDB -> dbt -> checked Parquet tables, on this computer only",
    doc_md=__doc__,
    # Later than the first production run of the week, due on Mondays at 6:17 in Sao Paulo.
    schedule="0 10 * * 1",
    start_date=pendulum.datetime(2026, 12, 1, tz="America/Sao_Paulo"),
    # CVM only serves today's files, so running a past date would collect the same thing again.
    catchup=False,
    # Two runs could mix their steps (one loading between the other's load and dbt). A backfill
    # ignores max_active_runs, so it is not accepted at all. Use all_years to reload old years.
    max_active_runs=1,
    allowed_run_types=["scheduled", "manual"],
    is_paused_upon_creation=False,
    params={
        "all_years": Param(
            False,
            type="boolean",
            title="All years",
            description="Check every year since 2019, not only the five that CVM still updates. "
            "It cannot recover versions that CVM has already replaced.",
        )
    },
    default_args={
        # A failed test or a corrupted table fails again in the same way, so only the collection,
        # which depends on the network, is worth another attempt.
        "retries": 0,
        "execution_timeout": timedelta(minutes=20),
        "on_failure_callback": explain_failure,
        "cwd": "/opt/project",
        "append_env": True,
        "env": {
            "MONITOR_DB": DATABASE,
            "DBT_TARGET_PATH": "/data/dbt/target",
            "DBT_LOG_PATH": "/data/dbt/logs",
        },
    },
) as dag:
    collect = BashOperator(
        task_id="collect",
        bash_command=f"{BIN}/python -m monitor.collect --root /data"
        "{{ ' --all-years' if params.all_years else '' }}",
        # The module already repeats each request for a few seconds. These cover longer problems.
        # The base wait is 1, 2 and 4 minutes, and Airflow stretches each one to at most twice that.
        # A file that was stored is not stored again.
        retries=3,
        retry_delay=timedelta(minutes=1),
        retry_exponential_backoff=2,
        max_retry_delay=timedelta(minutes=10),
    )
    load = BashOperator(
        task_id="load",
        bash_command=f"{BIN}/python -m monitor.load --bronze /data/bronze --database {DATABASE}",
    )
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{BIN}/dbt build --project-dir transform --profiles-dir transform",
    )
    export = BashOperator(
        task_id="export",
        bash_command=f"{BIN}/python -m monitor.export --database {DATABASE} --target {CANDIDATE}",
    )
    # The first run has nothing to compare with, so it is approved and becomes the reference. After
    # that, only a run that passes replaces it.
    check = BashOperator(
        task_id="check",
        bash_command=f"{BIN}/python -m monitor.check --published {APPROVED} --new {CANDIDATE}"
        f" && mkdir -p {APPROVED} && cp {CANDIDATE}/*.parquet {APPROVED}/",
    )

    collect >> load >> dbt_build >> export >> check
