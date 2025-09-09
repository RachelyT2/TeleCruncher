import logging
from .influx_logging_handler import InfluxLoggingHandler

def setup_logging(level=logging.INFO):
    logger = logging.getLogger()  # root logger
    logger.setLevel(level)

    if not logger.hasHandlers(): 
        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(level)
        ch.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
        logger.addHandler(ch)

        # Influx v3 handler (batched)
        ih = InfluxLoggingHandler(
            measurement="logging",
            batch_size=300,
            flush_interval_sec=0.5,
        )
        logger.addHandler(ih)

    return logger
