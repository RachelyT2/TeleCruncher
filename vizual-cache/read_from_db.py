import os
import sys
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)

from src.utils.logging_config import setup_logging
logger = setup_logging()

from src.io.influx_writer import InfluxWriterLP

def plot_gpu_cache(df: pd.DataFrame):
    if 'time' not in df.columns:
        logger.error("Column 'time' not found in DataFrame")
        return

    df['timestamp'] = pd.to_datetime(df['time'], unit='ns')

    for col in ['l1_hits', 'l2_hits']:
        if col in df.columns:
            mean, std = df[col].mean(), df[col].std()
            df = df[(df[col] < mean + 3*std)]
        else:
            logger.warning(f"Column {col} not found in DataFrame")

    fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)

    if 'l1_hits' in df.columns and 'l1_misses' in df.columns:
        axes[0].plot(df['timestamp'], df['l1_hits'], label='L1 Hits', color='blue')
        axes[0].plot(df['timestamp'], df['l1_misses'], label='L1 Misses', color='orange')
        axes[0].set_title("GPU L1 Cache Telemetry")
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)

    if 'l2_hits' in df.columns and 'l2_misses' in df.columns:
        axes[1].plot(df['timestamp'], df['l2_hits'], label='L2 Hits', color='green')
        axes[1].plot(df['timestamp'], df['l2_misses'], label='L2 Misses', color='red')
        axes[1].set_title("GPU L2 Cache Telemetry")
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)

    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    axes[1].xaxis.set_major_locator(mdates.MinuteLocator(interval=1))
    axes[1].xaxis.set_minor_locator(mdates.SecondLocator(interval=10))
    axes[1].tick_params(axis='x', which='major', labelsize=10, rotation=45)

    plt.xlabel("Time")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    try:
        query = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time DESC LIMIT 500'
        db = InfluxWriterLP()
        result_df = db.db.query(query).to_pandas()

        if isinstance(result_df, pd.DataFrame) and not result_df.empty:
            for col in ['seq_no', 'l1_hits', 'l1_misses', 'l2_hits', 'l2_misses']:
                if col in result_df.columns:
                    result_df[col] = pd.to_numeric(result_df[col], errors='coerce')

            plot_gpu_cache(result_df)
        else:
            logger.warning("No data returned from InfluxDB.")

    except Exception as e:
        logger.error(f"Error occurred: {e}")
