from pathlib import Path
import pandas as pd
import duckdb
import numpy as np

RAW_DIR = Path("data/raw")
VALID_UNITY = {"Visiteurs"}


def main() -> None:
    files = sorted(RAW_DIR.glob("*.csv"))
    if not files:
        print("No CSV filesfound in data/raw/")
        return

    con = duckdb.connect()
    # read_csv_auto lit tous les CSV mensuels et garde le nom de fichier source
    df = con.sql(
        """
        SELECT
            filename AS fichier_source,
            *
        FROM read_csv_auto('data/raw/*.csv', filename=true, union_by_name=true)
        ORDER BY date, hour
        """
    ).df()

    # Remove null/missing values
    colonnes_obligatoires = ["date", "hour", "id_capteur", "id_magasin", "value", "unit"]
    df_clean = df.dropna(subset=colonnes_obligatoires).copy()

    # Remove impossible values
    df_clean = df_clean[df_clean["unit"].isin(VALID_UNITY)].copy()
    
    daily_df = (
        df_clean.groupby(["date", "id_capteur", "id_magasin", "unit"], dropna=False, as_index=False)
        .agg(
            daily_traffic=("value", "sum"),
            nb_hours_read=("hour", "count"),
        )
        .sort_values(["date", "id_magasin", "id_capteur"])
    )
    result_df = con.execute(
        """
        WITH daily_with_dow AS (
        SELECT
            *,
            STRFTIME(CAST(date AS DATE), '%w') AS day_of_week
        FROM daily_df
       )
        SELECT
            *,
            AVG(daily_traffic) OVER (
                PARTITION BY day_of_week, id_magasin, id_capteur
                ORDER BY date
                ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
            ) AS avg_daily_traffic_4d,
        FROM daily_with_dow
        ORDER BY date, id_magasin, id_capteur
        """
    ).df()

    result_df["pct_change"] = np.where(
        result_df["avg_daily_traffic_4d"].notna() & (result_df["avg_daily_traffic_4d"] != 0),
        (result_df["daily_traffic"] - result_df["avg_daily_traffic_4d"]) / result_df["avg_daily_traffic_4d"] * 100,
        np.nan
    ).round(2)

    project_root = Path(__file__).resolve().parents[1]
    output_path = project_root / "data" / "filtered" / "visitors_daily_metrics.parquet"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        existing_df = pd.read_parquet(output_path)

        for col in existing_df.columns.difference(result_df.columns):
            result_df[col] = np.nan
        for col in result_df.columns.difference(existing_df.columns):
            existing_df[col] = np.nan
        result_df = result_df[existing_df.columns]

        # UPSERT on date YYYY-MM-DD
        existing_dates = pd.to_datetime(existing_df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        run_dates = set(pd.to_datetime(result_df["date"], errors="coerce").dt.strftime("%Y-%m-%d").dropna())
        existing_df = existing_df[~existing_dates.isin(run_dates)]

        result_df = (
            pd.concat([existing_df, result_df], ignore_index=True)
            .sort_values(["date", "id_magasin", "id_capteur"])
        )

        tmp_path = output_path.parent / f".{output_path.name}.tmp"
        result_df.to_parquet(tmp_path, index=False)
        tmp_path.replace(output_path)

    print(f"Export terminé : {output_path}")


if __name__ == "__main__":
    main()