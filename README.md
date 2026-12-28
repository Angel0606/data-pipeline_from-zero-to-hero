# 📊 Visitors Daily Metrics Pipeline

End-to-end data pipeline orchestrated with **Apache Airflow**, using **Python**, **DuckDB**, and **Pandas** to extract, clean, aggregate, and store daily visitor metrics in **Parquet** format.

---

## ✨ Features

- **Incremental & anti-future extraction** (`src/fetch_visitors.py`): fetches data by date (`YYYY-MM-DD`) while filtering out future timestamps.
- **High-performance transformation** (`src/read_raw_visitors.py`): multi-file CSV ingestion via DuckDB, null/invalid record cleaning, and daily aggregation by store and sensor.
- **Analytical metrics**: computes a 4-occurrence rolling average for the same day of the week (`avg_daily_traffic_4d`) and percentage change (`pct_change`).
- **Idempotent loading (Parquet upsert)**: targeted date-level updates without overwriting historical data, using atomic writes via a temporary file.
- **Airflow orchestration** (`dags/visitors_pipeline_dag.py`): automated hourly execution (`extract_visitors >> transform_visitors`).

---

## 🔀 Pipeline Flow

![Visitors Daily Metrics pipeline flow diagram](./docs/data_pipeline.png)

The **`visitors_daily_metrics_pipeline`** Airflow DAG runs hourly (`0 * * * *`) and executes the following stages:

1. **Extraction (`extract_visitors`)**: invokes `src/fetch_visitors.py` with the Airflow execution date (`{{ ds }}`), pulls hourly records from the source API, applies an anti-future filter, and writes monthly raw files to `data/raw/*.csv`.
2. **Transformation & Upsert (`transform_visitors`)**: runs `src/read_raw_visitors.py`, reads CSVs with DuckDB, cleans nulls, and aggregates traffic by day, store, and sensor. It then calculates the 4-occurrence same-weekday rolling average (`avg_daily_traffic_4d`) and percentage change (`pct_change`).
3. **Atomic Export (Parquet)**: merges new dates with existing history without clobbering other days (idempotent upsert), then writes `data/filtered/visitors_daily_metrics.parquet` via a temporary file to prevent corruption.

---

## 🗂️ Project Structure

```text
data-pipeline_from-zero-to-hero/
├── dags/
│   └── visitors_pipeline_dag.py   # Airflow DAG (extract >> transform)
├── src/
│   ├── fetch_visitors.py          # Raw data extraction (CSV)
│   └── read_raw_visitors.py       # Cleaning, DuckDB aggregation & Parquet upsert
├── docs/
│   └── data_pipeline.png          # Pipeline flow diagram
├── data/                          # Ignored by Git (.gitignore)
│   ├── raw/                       # Monthly raw CSV files
│   └── filtered/                  # Parquet output (visitors_daily_metrics.parquet)
├── requirements.txt               # Python dependencies for the pipeline
└── README.md
```

---

## 🛠️ Prerequisites & Installation

### Prerequisites

- **Python 3.10+** (tested with Python 3.13)
- **Apache Airflow** (dedicated virtual environment recommended)
- **WSL2 / Linux / macOS**

### Installing Dependencies

Clone the repository and install packages into the Python environment **used by your Airflow worker**:

```bash
git clone git@github.com:Angel0606/data-pipeline_from-zero-to-hero.git
cd data-pipeline_from-zero-to-hero

# Standard installation with pip
python -m pip install -r requirements.txt
```

If Airflow runs inside a dedicated virtual environment (recommended):

```bash
/path/to/your/venv_airflow/bin/python -m pip install -r requirements.txt
```

*(Optional — with `uv`: `uv pip install --python /path/to/your/venv_airflow/bin/python -r requirements.txt`.)*

Expected `requirements.txt` contents:

```text
pandas
numpy
pyarrow
duckdb
requests
```

---

## ⚙️ Airflow Configuration

In `dags/visitors_pipeline_dag.py`, make sure `PYTHON_BIN` points to the Python interpreter that has your project dependencies installed (e.g., your Airflow venv) rather than an empty system `python3`.

Portable example (recommended):

```python
import os
import sys

PYTHON_BIN = os.getenv("PIPELINE_PYTHON_BIN", sys.executable)
```

---

## ▶️ Usage

### 1. Manual Execution (CLI)

To test each stage outside Airflow:

```bash
# Extract data for a given date
PYTHONPATH=. python -m src.fetch_visitors 2026-12-28

# Transform & upsert Parquet
PYTHONPATH=. python -m src.read_raw_visitors
```

The output file is written to: `data/filtered/visitors_daily_metrics.parquet`.

### 2. Execution via Airflow

1. Ensure the `dags/` directory is referenced in your `AIRFLOW_HOME` (or symlinked inside `~/airflow/dags/`).
2. Enable the **`visitors_daily_metrics_pipeline`** DAG in the Airflow web UI.
3. Trigger a manual run or let the scheduler run the pipeline every hour (`0 * * * *`).

---

## 📦 Parquet Format (vs. CSV)

For `data/filtered/visitors_daily_metrics.parquet`, the pipeline uses **Apache Parquet** instead of CSV:

- **Columnar storage**: values are grouped by column rather than by row, compressing repetitive fields (`CAP-VIS-01`, `MAG-PARIS-01`, `Visiteurs`) better and enabling column pruning.
- **Preserved types**: native schema types (`DATE`, numeric, `NULL`) avoid re-inferring formats on every read.
- **Analytical reads**: row-group metadata (min/max/null counts) lets engines like DuckDB skip irrelevant blocks.
- **Trade-offs**: binary format (not human-readable in a text editor) and less suited for row-by-row edits; exports can also use DuckDB (`COPY ... (FORMAT PARQUET)`) without requiring `pyarrow` on the Pandas side.

---

## 🏗️ Architecture & Production Note

This local setup executes `src.fetch_visitors` and `src.read_raw_visitors` directly on the machine via `BashOperator` so the pipeline can run end-to-end without external cloud infrastructure.

In a production environment, Airflow **should not execute extraction or transformation workloads locally** on the scheduler or worker host. Airflow should act strictly as an orchestrator that triggers and monitors remote compute and storage:

- **Extraction (`extract_visitors`)**: triggers a dedicated job/service (e.g., ECS/Fargate task, Kubernetes Job, Cloud Run, or serverless worker) that queries the upstream API and writes raw payloads to object storage (e.g., Amazon S3 `s3://<bucket>/raw/visitors/...`).
- **Transformation (`transform_visitors`)**: dispatches a separate compute engine (e.g., dbt, Spark/EMR, DuckDB on ephemeral workers, or a containerized batch job) reading raw/staging data from S3 and publishing curated datasets to S3 (`s3://<bucket>/curated/...`) or a data warehouse.
- **State & isolation**: metadata lives in a managed database (e.g., PostgreSQL), logs are shipped to S3/CloudWatch, and DAGs/dependencies are versioned and deployed via CI/CD without relying on local `PYTHONPATH`.

---

## 🐛 Quick Troubleshooting

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'pandas'` | Packages installed in a different Python than the Airflow worker | Run `<PYTHON_BIN> -m pip install -r requirements.txt` |
| `extract_visitors` fails with `exit code 1` | Missing or invalid date argument (`--date` passed instead of `YYYY-MM-DD`) | Verify the DAG passes `{{ ds }}` as a positional argument |
| `No CSV files found in data/raw/` | Empty `data/raw/` directory or wrong working directory (`cwd`) | Run `extract_visitors` first and verify `PROJECT_ROOT` in the DAG |

To inspect the exact traceback for a task in Airflow:
- **Airflow UI**: DAG → failed run → task → **Logs** tab (read the lines *immediately above* `ERROR - Task failed with exception`).

---

## 🔒 Git Best Practices

Generated data and virtual environments should **not** be versioned. Verify that your `.gitignore` includes:

```gitignore
data/raw/
data/filtered/
*.parquet
.venv/
__pycache__/
```

---

## 🚀 Future Improvements (With More Time)

This roadmap outlines how the **Visitors Daily Metrics** pipeline could evolve beyond the local MVP to emphasize production readiness, reliability, and business value:

- **Cloud Storage & Lakehouse**: migrate `data/raw/` and `data/filtered/` to object storage (e.g., Amazon S3 `s3://<bucket>/raw/visitors/` and `s3://<bucket>/curated/`), partitioned by `year=/month=/`, with a table catalog (AWS Glue / Iceberg) to avoid full scans.
- **Remote Compute & Decoupled Orchestration**: move `src/fetch_visitors.py` and `src/read_raw_visitors.py` off the local host onto a dedicated EC2 instance, container (ECS/Fargate, Kubernetes Job), or ephemeral worker triggered by Airflow, keeping Airflow strictly as an orchestrator.
- **One-Year Historical Backfill**: add windowed backfill support (`start_date` / `end_date`, bounded `catchup`, rate limiting, and exponential retries on the API) to ingest 365 days of history without overloading the source or breaking idempotency.
- **Low-Threshold Sensor Alerting**: run a post-upsert check on daily metrics and send email notifications (via SES/SMTP or Airflow callbacks) whenever a sensor drops below a configured threshold (global or store-calibrated).
- **Cross-Sensor Spatial Anomaly Detection**: compare each sensor's `pct_change` against the median or dispersion of peer sensors at the **same location and on the same date** (z-score / MAD) to isolate hardware faults or stuck gates from store-wide traffic drops.
- **Additional Dashboards & Visualizations**: connect a BI tool (Metabase, Superset, Power BI) or lightweight app to the Parquet/warehouse layer to add:
  - a day-of-week × hour/store heatmap,
  - variance tracking vs. `avg_daily_traffic_4d`,
  - a sensor health view (completeness rates, ingestion lag, recent anomalies).
- **Data Quality, Observability & CI/CD**: add schema/contract checks (DuckDB assertions, Great Expectations, or Pandera), freshness monitoring (`max(date)`), Prometheus/OpenLineage metrics, and a GitHub Actions pipeline (linting, unit tests, DAG validation).
- **Security & Governance**: store secrets in a dedicated vault (AWS Secrets Manager / Vault), encrypt buckets at rest (KMS), mask/anonymize any sensitive identifiers, and version Parquet schema changes.