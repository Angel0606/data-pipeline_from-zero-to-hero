# 📊 Visitors Daily Metrics Pipeline

Pipeline de données *end-to-end* orchestré avec **Apache Airflow**, utilisant **Python**, **DuckDB** et **Pandas** pour extraire, nettoyer, agréger et historiser des métriques journalières de fréquentation au format **Parquet**.

---

## ✨ Fonctionnalités

- **Extraction incrémentale & anti-futur** (`src/fetch_visitors.py`) : récupération des données par date (`YYYY-MM-DD`) en filtrant les horodatages futurs.
- **Transformation performante** (`src/read_raw_visitors.py`) : lecture multi-fichiers CSV via DuckDB, nettoyage des valeurs nulles/invalides, agrégation journalière par magasin et capteur.
- **Métriques analytiques** : calcul de la moyenne glissante sur 4 occurrences du même jour de la semaine (`avg_daily_traffic_4d`) et de la variation en pourcentage (`pct_change`).
- **Chargement idempotent (Upsert Parquet)** : mise à jour ciblée par date sans écraser l'historique existant, avec écriture atomique via fichier temporaire.
- **Orchestration Airflow** (`dags/visitors_pipeline_dag.py`) : exécution horaire automatisée (`extract_visitors >> transform_visitors`).

---

## 🔀 Flux du pipeline

![Schéma du flux du pipeline Visitors Daily Metrics](./docs/data_pipeline.png)

Le DAG Airflow **`visitors_daily_metrics_pipeline`** s'exécute toutes les heures (`0 * * * *`) et enchaîne les étapes suivantes :

1. **Extraction (`extract_visitors`)** : appelle `src/fetch_visitors.py` avec la date d'exécution Airflow (`{{ ds }}`), récupère les données horaires depuis l'API source, applique un filtre anti-futur et écrit les fichiers mensuels bruts dans `data/raw/*.csv`.
2. **Transformation & Upsert (`transform_visitors`)** : exécute `src/read_raw_visitors.py`, lit les CSV via DuckDB, nettoie les valeurs nulles et agrège les volumes par jour, magasin et capteur. Il calcule ensuite la moyenne glissante sur 4 occurrences du même jour de la semaine (`avg_daily_traffic_4d`) ainsi que la variation (`pct_change`).
3. **Export atomique (Parquet)** : fusionne les nouvelles dates avec l'historique existant sans écraser les autres jours (upsert idempotent), puis écrit le résultat dans `data/filtered/visitors_daily_metrics.parquet` via un fichier temporaire pour éviter toute corruption.

---

## 🗂️ Structure du projet

```text
data-pipeline_from-zero-to-hero/
├── dags/
│   └── visitors_pipeline_dag.py   # DAG Airflow (extract >> transform)
├── src/
│   ├── fetch_visitors.py          # Extraction des données brutes (CSV)
│   └── read_raw_visitors.py       # Nettoyage, agrégation DuckDB & upsert Parquet
├── docs/
│   └── data_pipeline.png          # Schéma du flux du pipeline
├── data/                          # Ignoré par Git (.gitignore)
│   ├── raw/                       # Fichiers CSV bruts mensuels
│   └── filtered/                  # Sortie Parquet (visitors_daily_metrics.parquet)
├── requirements.txt               # Dépendances Python du pipeline
└── README.md
```

---

## 🛠️ Prérequis & Installation

### Prérequis

- **Python 3.10+** (testé avec Python 3.13)
- **Apache Airflow** (dans un environnement virtuel dédié recommandé)
- **WSL2 / Linux / macOS**

### Installation des dépendances

Clone le dépôt puis installe les paquets dans l'environnement Python **utilisé par ton worker Airflow** :

```bash
git clone git@github.com:Angel0606/data-pipeline_from-zero-to-hero.git
cd data-pipeline_from-zero-to-hero

# Installation standard avec pip
python -m pip install -r requirements.txt
```

Si Airflow tourne dans un environnement virtuel dédié (recommandé) :

```bash
/chemin/vers/ton/venv_airflow/bin/python -m pip install -r requirements.txt
```

*(Optionnel — avec `uv` : `uv pip install --python /chemin/vers/ton/venv_airflow/bin/python -r requirements.txt`.)*

Contenu attendu de `requirements.txt` :

```text
pandas
numpy
pyarrow
duckdb
requests
```

---

## ⚙️ Configuration Airflow

Dans `dags/visitors_pipeline_dag.py`, vérifie que `PYTHON_BIN` pointe bien vers l'interpréteur Python qui contient tes dépendances (ex. ton venv Airflow) et non un `python3` système vide.

Exemple portable (recommandé) :

```python
import os
import sys

PYTHON_BIN = os.getenv("PIPELINE_PYTHON_BIN", sys.executable)
```

---

## ▶️ Utilisation

### 1. Exécution manuelle (CLI)

Pour tester chaque étape hors Airflow :

```bash
# Extraction pour une date donnée
PYTHONPATH=. python -m src.fetch_visitors 2026-12-28

# Transformation & upsert Parquet
PYTHONPATH=. python -m src.read_raw_visitors
```

Le fichier final est généré ici : `data/filtered/visitors_daily_metrics.parquet`.

### 2. Exécution via Airflow

1. Assure-toi que le dossier `dags/` est bien référencé dans ton `AIRFLOW_HOME` (ou via un lien symbolique dans `~/airflow/dags/`).
2. Active le DAG **`visitors_daily_metrics_pipeline`** dans l'interface web Airflow.
3. Lance un run manuel ou laisse le scheduler exécuter le pipeline toutes les heures (`0 * * * *`).

---

## 📦 Format Parquet (vs CSV)

Pour `data/filtered/visitors_daily_metrics.parquet`, le pipeline utilise **Apache Parquet** plutôt qu'un CSV :

- **Stockage orienté colonnes** : les valeurs sont regroupées par colonne (et non ligne par ligne), ce qui compresse mieux les colonnes répétitives (`CAP-VIS-01`, `MAG-PARIS-01`, `Visiteurs`) et permet de ne relire que les colonnes utiles.
- **Typage conservé** : les types (`DATE`, numériques, `NULL`) restent natifs dans le schéma, sans re-deviner le format à chaque lecture.
- **Lecture analytique** : les métadonnées (min/max/nulls par bloc) aident des moteurs comme DuckDB à ignorer des blocs non pertinents.
- **Compromis** : fichier binaire (non lisible directement dans un éditeur texte) et peu adapté aux modifications ligne par ligne ; l'export peut passer par DuckDB (`COPY ... (FORMAT PARQUET)`) sans dépendre de `pyarrow` côté Pandas.

---

## 🏗️ Architecture & Note de production

Cette configuration locale exécute `src.fetch_visitors` et `src.read_raw_visitors` directement sur la machine via `BashOperator` afin de pouvoir lancer le pipeline *end-to-end* sans infrastructure cloud externe.

En environnement de production, Airflow **ne doit pas exécuter les tâches d'extraction ou de transformation localement** sur le host du scheduler ou du worker. Airflow agit strictement comme un orchestrateur qui déclenche et supervise du calcul et du stockage distants :

- **Extraction (`extract_visitors`)** : déclenche un job/service dédié (ex. tâche ECS/Fargate, Kubernetes Job, Cloud Run ou worker serverless) qui interroge l'API source et écrit les données brutes dans un stockage objet (ex. Amazon S3 `s3://<bucket>/raw/visitors/...`).
- **Transformation (`transform_visitors`)** : lance un moteur de calcul séparé (ex. dbt, Spark/EMR, DuckDB sur workers éphémères ou job batch conteneurisé) qui lit les données brutes/staging depuis S3 et publie les jeux de données curés vers S3 (`s3://<bucket>/curated/...`) ou un data warehouse.
- **État & isolation** : les métadonnées résident dans une base managée (ex. PostgreSQL), les logs sont envoyés vers S3/CloudWatch, et les DAGs/dépendances sont versionnés et déployés via CI/CD sans dépendre d'un `PYTHONPATH` local.

---

## 🐛 Dépannage rapide

| Symptôme | Cause probable | Solution |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'pandas'` | Paquets installés dans un autre Python que celui du worker Airflow | Lance `<PYTHON_BIN> -m pip install -r requirements.txt` |
| `extract_visitors` échoue avec `exit code 1` | Argument date manquant ou format invalide (`--date` passé au lieu de `YYYY-MM-DD`) | Vérifie que le DAG passe `{{ ds }}` en argument positionnel |
| `No CSV files found in data/raw/` | Dossier `data/raw/` vide ou mauvais répertoire courant (`cwd`) | Lance d'abord `extract_visitors` et vérifie `PROJECT_ROOT` dans le DAG |

Pour consulter le traceback exact d'une tâche dans Airflow :
- **UI Airflow** : DAG → run rouge → tâche → onglet **Logs** (lis les lignes *juste au-dessus* de `ERROR - Task failed with exception`).

---

## 🔒 Bonnes pratiques Git

Les données générées et l'environnement virtuel ne doivent **pas** être versionnés. Vérifie que ton `.gitignore` contient :

```gitignore
data/raw/
data/filtered/
*.parquet
.venv/
__pycache__/
```