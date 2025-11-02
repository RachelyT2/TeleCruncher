import logging
from .influx_logging_handler import InfluxLoggingHandler
from src.io.sqlite_logging_handler import SQLiteLoggingHandler 

def setup_logging(level=logging.INFO, enable_influx=False, enable_sqlite=True):
    """
    Configure logging to console, InfluxDB, and/or SQLite.
    """
    logger = logging.getLogger()  # root logger
    logger.setLevel(level)

    if not logger.hasHandlers():
        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(level)
        ch.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        logger.addHandler(ch)

    # SQLite handler
    if enable_sqlite:
        sh = SQLiteLoggingHandler(
            db_path="logs.db",
            batch_size=100,
            flush_interval=1.0
        )
        logger.addHandler(sh)

    # Influx handler
    if enable_influx:
        ih = InfluxLoggingHandler(
            measurement="logging",
            batch_size=300,
            flush_interval_sec=0.5,
        )
        logger.addHandler(ih)

    return logger
