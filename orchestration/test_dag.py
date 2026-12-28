"""Runs inside the Airflow image, not with the other tests: see .github/workflows/ci.yml."""

from pathlib import Path

import pytest
from airflow.dag_processing.dagbag import DagBag

DAGS = Path(__file__).parent / "dags"


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder=str(DAGS))


@pytest.fixture(scope="module")
def dag(dagbag):
    return dagbag.dags["monitor_pipeline"]


def test_the_dag_loads_without_errors(dagbag):
    assert dagbag.import_errors == {}
    assert list(dagbag.dags) == ["monitor_pipeline"]


def test_tasks_run_one_after_the_other(dag):
    assert {task.task_id: task.downstream_task_ids for task in dag.tasks} == {
        "collect": {"load"},
        "load": {"dbt_build"},
        "dbt_build": {"export"},
        "export": {"check"},
        "check": set(),
    }


def test_two_runs_cannot_mix_their_steps(dag):
    assert dag.max_active_runs == 1
    assert dag.catchup is False
    assert set(dag.allowed_run_types) == {"scheduled", "manual"}  # no backfill


def test_only_the_collection_is_tried_again_with_growing_waits(dag):
    assert {task.task_id for task in dag.tasks if task.retries} == {"collect"}
    assert dag.get_task("collect").retry_exponential_backoff > 1


def test_every_task_explains_its_failure(dag):
    assert all(task.on_failure_callback for task in dag.tasks)


@pytest.mark.parametrize(("all_years", "expected"), [(False, False), (True, True)])
def test_all_years_reaches_the_command(dag, all_years, expected):
    template = dag.get_task("collect").bash_command
    command = dag.get_template_env().from_string(template).render(params={"all_years": all_years})
    assert ("--all-years" in command) is expected


def test_the_reference_is_replaced_only_after_the_check(dag):
    command = dag.get_task("check").bash_command
    check, *replace = command.split(" && ")
    assert "monitor.check" in check
    assert any(step.startswith("cp ") for step in replace)
