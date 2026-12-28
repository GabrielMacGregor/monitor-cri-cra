# The slim image has Airflow and the bash operator, and nothing else this project needs.
FROM apache/airflow:slim-3.4.1-python3.11

USER root
# Owned by the airflow user, so that the empty Docker volumes mounted here are writable.
RUN install -d -o airflow -g root /data /state /opt/monitor /opt/project
USER airflow

# dbt-core 1.12.8 needs pathspec below 1.1 and Airflow 3.4.1 pins 1.1.1, so the pipeline has its own
# environment. Its versions come from pyproject.toml, the same ones GitHub Actions uses.
WORKDIR /opt/project
COPY --chown=airflow:root pyproject.toml ./
COPY --chown=airflow:root src ./src
RUN python -m venv /opt/monitor \
    && /opt/monitor/bin/pip install --no-cache-dir --editable ".[model]"
COPY --chown=airflow:root transform ./transform
COPY --chown=airflow:root orchestration/dags /opt/airflow/dags
