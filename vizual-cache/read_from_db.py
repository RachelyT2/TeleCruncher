import os
import sys
import pandas as pd
import plotly.graph_objects as go
import plotly.offline as pyo

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)

from src.utils.logging_config import setup_logging
logger = setup_logging()

from src.io.influx_writer import InfluxWriterLP


def plot_one_second_interactive(df: pd.DataFrame):
    if 'time' not in df.columns:
        print("Column 'time' not found in DataFrame")
        return

    # המרה ל־datetime
    df['timestamp'] = pd.to_datetime(df['time'], unit='ns')

    # בוחרים טווח של שניה אחת
    start_time = df['timestamp'].min()
    end_time = start_time + pd.Timedelta(seconds=1)
    df_window = df[(df['timestamp'] >= start_time) & (df['timestamp'] < end_time)]

    if df_window.empty:
        print("No data found in the selected 1-second window.")
        return

    # יצירת גרף אינטראקטיבי
    fig = go.Figure()

    if 'l1_hits' in df_window.columns:
        fig.add_trace(go.Scatter(x=df_window['timestamp'], y=df_window['l1_hits'],
                                 mode='markers+lines', name='L1 Hits',
                                 line=dict(color='blue')))
    if 'l1_misses' in df_window.columns:
        fig.add_trace(go.Scatter(x=df_window['timestamp'], y=df_window['l1_misses'],
                                 mode='markers+lines', name='L1 Misses',
                                 line=dict(color='orange')))
    if 'l2_hits' in df_window.columns:
        fig.add_trace(go.Scatter(x=df_window['timestamp'], y=df_window['l2_hits'],
                                 mode='markers+lines', name='L2 Hits',
                                 line=dict(color='green')))
    if 'l2_misses' in df_window.columns:
        fig.add_trace(go.Scatter(x=df_window['timestamp'], y=df_window['l2_misses'],
                                 mode='markers+lines', name='L2 Misses',
                                 line=dict(color='red')))

    # עיצוב
    fig.update_layout(
        title="GPU Cache Telemetry (1 Second Window)",
        xaxis_title="Time",
        yaxis_title="Count",
        hovermode="x unified",
        legend=dict(x=0, y=1.1, orientation="h"),
        xaxis=dict(
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1s", step="second", stepmode="backward"),
                    dict(count=5, label="5s", step="second", stepmode="backward"),
                    dict(count=10, label="10s", step="second", stepmode="backward"),
                    dict(step="all", label="All")
                ])
            ),
            rangeslider=dict(visible=True),
            type="date"
        )
    )

    # שמירה כ־HTML
    pyo.plot(fig, filename="gpu_cache_telemetry.html", auto_open=True)


if __name__ == "__main__":
    try:
        query = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time'
        db = InfluxWriterLP()
        result_df = db.db.query(query).to_pandas()

        if isinstance(result_df, pd.DataFrame) and not result_df.empty:
            for col in ['seq_no', 'l1_hits', 'l1_misses', 'l2_hits', 'l2_misses']:
                if col in result_df.columns:
                    result_df[col] = pd.to_numeric(result_df[col], errors='coerce')

            plot_one_second_interactive(result_df)
        else:
            logger.warning("No data returned from InfluxDB.")

    except Exception as e:
        logger.error(f"Error occurred: {e}")
