import logging
from .influx_logging_handler import InfluxLoggingHandler
from src.io.sqlite_logging_handler import SQLiteLoggingHandler 

<<<<<<< HEAD
def setup_logging(level=logging.INFO, enable_influx=False, enable_sqlite=True):
=======
def setup_logging(level=logging.INFO, enable_influx=True, enable_sqlite=True, source="unknown"):
>>>>>>> 308cfe7103fc73b7886f512564eddc5425eca0ba
    """
    Configure logging to console, InfluxDB, and/or SQLite.
    'source' indicates the origin of the logs (server/client/fake_gen).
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
            flush_interval=1.0,
            source=source
        )
        logger.addHandler(sh)

    # Influx handler (optional)
    # if enable_influx:
    #     ih = InfluxLoggingHandler(
    #         measurement="logging",
    #         batch_size=300,
    #         flush_interval_sec=0.5,
    #         source=source  # if supported
    #     )
    #     logger.addHandler(ih)

    return logger
