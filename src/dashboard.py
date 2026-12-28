from pathlib import Path
import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PARQUET_PATH = PROJECT_ROOT / "data" / "filtered" / "visitors_daily_metrics.parquet"

st.set_page_config(page_title="Sensors Dashboard", layout="wide")
st.title("Visitor Sensors Monitor")

if not PARQUET_PATH.exists():
    st.error(f"File not found: {PARQUET_PATH}. Run src/read_raw_visitors.py first.")
    st.stop()

con = duckdb.connect()
parquet_uri = PARQUET_PATH.as_posix()

columns = {
    row[0]
    for row in con.execute("DESCRIBE SELECT * FROM read_parquet(?)", [parquet_uri]).fetchall()
}
has_store_col = "id_magasin" in columns

# --- Sidebar ---
with st.sidebar:
    st.header("Filters")

    if has_store_col:
        stores = [
            row[0]
            for row in con.execute(
                """
                SELECT DISTINCT id_magasin
                FROM read_parquet(?)
                WHERE id_magasin IS NOT NULL
                ORDER BY id_magasin
                """,
                [parquet_uri],
            ).fetchall()
        ]
        if not stores:
            st.warning("No stores found.")
            st.stop()

        selected_store = st.selectbox("Store (id_magasin)", options=stores)

        sensors = [
            row[0]
            for row in con.execute(
                """
                SELECT DISTINCT id_capteur
                FROM read_parquet(?)
                WHERE id_magasin = ? AND id_capteur IS NOT NULL
                ORDER BY id_capteur
                """,
                [parquet_uri, selected_store],
            ).fetchall()
        ]
    else:
        st.info("Column `id_magasin` is not in the Parquet file; showing all sensors.")
        selected_store = None
        sensors = [
            row[0]
            for row in con.execute(
                """
                SELECT DISTINCT id_capteur
                FROM read_parquet(?)
                WHERE id_capteur IS NOT NULL
                ORDER BY id_capteur
                """,
                [parquet_uri],
            ).fetchall()
        ]

    if not sensors:
        st.warning("No sensors found for this selection.")
        st.stop()

    selected_sensor = st.selectbox("Sensor (id_capteur)", options=sensors)
    period = st.radio("Period", options=["Week", "Month"], horizontal=True)

# --- Query & period filtering ---
if has_store_col:
    df_sensor = con.execute(
        """
        SELECT *
        FROM read_parquet(?)
        WHERE id_magasin = ? AND id_capteur = ?
        ORDER BY date
        """,
        [parquet_uri, selected_store, selected_sensor],
    ).df()
else:
    df_sensor = con.execute(
        """
        SELECT *
        FROM read_parquet(?)
        WHERE id_capteur = ?
        ORDER BY date
        """,
        [parquet_uri, selected_sensor],
    ).df()

if df_sensor.empty:
    st.warning("No data for this sensor.")
    st.stop()

df_sensor["date"] = pd.to_datetime(df_sensor["date"])
max_date = df_sensor["date"].max()
days_window = 7 if period == "Week" else 30
cutoff_date = max_date - pd.Timedelta(days=days_window - 1)

df_filtered = df_sensor[df_sensor["date"] >= cutoff_date].sort_values("date")

# --- Chart ---
y_cols = [col for col in ["daily_traffic", "avg_daily_traffic_4d"] if col in df_filtered.columns]
if y_cols:
    fig = px.line(
        df_filtered,
        x="date",
        y=y_cols,
        markers=True,
        title=f"{period} view — {selected_sensor}",
        labels={"date": "Date", "value": "Visitors", "variable": "Series"},
    )
    fig.update_layout(hovermode="x unified")
    st.plotly_chart(fig, width="stretch")

# --- Table ---
store_label = f" | Store {selected_store}" if selected_store is not None else ""
st.subheader(f"Sensor {selected_sensor}{store_label} ({period})")
st.caption(f"{len(df_filtered)} rows ({cutoff_date.date()} -> {max_date.date()})")
st.dataframe(df_filtered, width="stretch")