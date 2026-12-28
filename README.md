## Format Parquet (vs CSV)

Pour `data/filtered/visitors_daily_metrics.parquet`, le pipeline utilise **Apache Parquet** plutôt qu'un CSV :

- **Stockage orienté colonnes** : les valeurs sont regroupées par colonne (et non ligne par ligne), ce qui compresse mieux les colonnes répétitives (`CAP-VIS-01`, `MAG-PARIS-01`, `Visiteurs`) et permet de ne relire que les colonnes utiles.
- **Typage conservé** : les types (`DATE`, numériques, `NULL`) restent natifs dans le schéma, sans re-deviner le format à chaque lecture.
- **Lecture analytique** : les métadonnées (min/max/nulls par bloc) aident des moteurs comme DuckDB à ignorer des blocs non pertinents.
- **Compromis** : fichier binaire (non lisible directement dans un éditeur texte) et peu adapté aux modifications ligne par ligne ; l'export peut passer par DuckDB (`COPY ... (FORMAT PARQUET)`) sans dépendre de `pyarrow` côté Pandas.

## Architecture & Production Note

This local setup runs `src.fetch_visitors` and `src.read_raw_visitors` directly on the machine via `BashOperator` so the pipeline can be executed end-to-end without external cloud infrastructure.

In a production environment, Airflow **should not execute extraction or transformation workloads locally on the scheduler/worker host**. Instead, Airflow acts strictly as an orchestrator that triggers and monitors remote compute and storage:

- **Extraction (`extract_visitors`)**: triggers a dedicated job/service (e.g., ECS/Fargate task, Kubernetes Job, Cloud Run, or serverless worker) that calls the upstream API and writes raw payloads to object storage (e.g., Amazon S3 `s3://<bucket>/raw/visitors/...`).
- **Transformation (`transform_visitors`)**: dispatches a separate compute engine (e.g., dbt, Spark/EMR, DuckDB on ephemeral workers, or a containerised batch job) reading from S3 raw/staging and publishing curated datasets back to S3 (`s3://<bucket>/curated/...` or a warehouse).
- **State & isolation**: metadata lives in a managed database (e.g., PostgreSQL), logs are shipped to S3/CloudWatch, and DAGs/dependencies are versioned and deployed via CI/CD rather than relying on local `PYTHONPATH` or host mounts.