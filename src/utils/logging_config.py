import logging
from .influx_logging_handler import InfluxLoggingHandler

def setup_logging(level=logging.INFO, enable_influx=True):
    logger = logging.getLogger()           # root logger
    logger.setLevel(level)

    if not logger.hasHandlers(): 
        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(level)
        ch.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
        logger.addHandler(ch)

    if not enable_influx:
        return logger

    # Influx v3 handler (batched)
    ih = InfluxLoggingHandler(
        measurement="logging",
        batch_size=300,          # Adjust according to logging rate
        flush_interval_sec=0.5,  # 0.25–2.0 seconds are good for most cases
    )
    logger.addHandler(ih)

    return logger
