import logging
from .influx_logging_handler import InfluxLoggingHandler

def setup_logging(level=logging.INFO):
    logger = logging.getLogger()           # root logger
    logger.setLevel(level)

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    logger.addHandler(ch)

    # Influx v3 handler (batched)
    ih = InfluxLoggingHandler(
        measurement="logging",
        batch_size=300,          # Adjust according to logging rate
        flush_interval_sec=0.5,  # 0.25–2.0 seconds are good for most cases
    )
    logger.addHandler(ih)

    return logger
