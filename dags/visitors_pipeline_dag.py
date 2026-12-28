from datetime import datetime, timedelta
from pathlib import Path
from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT_ROOT = Path(__file__).resolve().parents[1].as_posix()
PYTHON_BIN = "/home/user/venvs/airflow/bin/python"

default_args = {
    "owner": "data-eng",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="visitors_daily_metrics_pipeline",
    default_args=default_args,
    start_date=datetime(2026, 12, 28),
    schedule="0 * * * *",
    catchup=False,
    max_active_runs=1,
    tags=["visitors", "duckdb", "parquet"],
) as dag:
    extract = BashOperator(
        task_id="extract_visitors",
        bash_command=(
            f"cd {PROJECT_ROOT} && "
            f"PYTHONPATH={PROJECT_ROOT} {PYTHON_BIN} -m src.fetch_visitors {{{{ ds }}}}"
        ),
    )

    transform = BashOperator(
        task_id="transform_visitors",
        bash_command=(
            f"cd {PROJECT_ROOT} && "
            f"PYTHONPATH={PROJECT_ROOT} {PYTHON_BIN} -u -m src.read_raw_visitors 2>&1"
        ),
    )

    extract >> transform