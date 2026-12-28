## Format Parquet (vs CSV)

Pour `data/filtered/visitors_daily_metrics.parquet`, le pipeline utilise **Apache Parquet** plutôt qu'un CSV :

- **Stockage orienté colonnes** : les valeurs sont regroupées par colonne (et non ligne par ligne), ce qui compresse mieux les colonnes répétitives (`CAP-VIS-01`, `MAG-PARIS-01`, `Visiteurs`) et permet de ne relire que les colonnes utiles.
- **Typage conservé** : les types (`DATE`, numériques, `NULL`) restent natifs dans le schéma, sans re-deviner le format à chaque lecture.
- **Lecture analytique** : les métadonnées (min/max/nulls par bloc) aident des moteurs comme DuckDB à ignorer des blocs non pertinents.
- **Compromis** : fichier binaire (non lisible directement dans un éditeur texte) et peu adapté aux modifications ligne par ligne ; l'export peut passer par DuckDB (`COPY ... (FORMAT PARQUET)`) sans dépendre de `pyarrow` côté Pandas.