# import logging

# def setup_logging(level=logging.INFO):
#     """
#     Setup project-wide logging.
#     """
#     logging.basicConfig(
#         level=level,
#         format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
#         datefmt="%Y-%m-%d %H:%M:%S"
#     )
#     return logging.getLogger("telecruncher")

# src/utils/logging_config.py
import logging
import sys

from .influx_logging_handler import InfluxLoggingHandler  # חדש

def setup_logging(level=logging.INFO, enable_influx: bool = True) -> logging.Logger:
    """
    Create a project-wide logger with console + optional InfluxDB handler.
    """
    logger = logging.getLogger("telecruncher")
    logger.setLevel(level)
    logger.propagate = False  # שלא יכפיל פלט דרך ה-root logger

    # ננקה handlers ישנים אם הוגדר בעבר
    if logger.handlers:
        for h in list(logger.handlers):
            logger.removeHandler(h)

    # Console handler
    ch = logging.StreamHandler(stream=sys.stdout)
    ch.setLevel(level)
    ch.setFormatter(logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(module)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    logger.addHandler(ch)

    if enable_influx:
        ih = InfluxLoggingHandler(measurement="logging", level=level)
        logger.addHandler(ih)

    return logger
