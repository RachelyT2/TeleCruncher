# tests/test_logging_console.py
import logging
from src.utils.logging_config import setup_logging

def test_console_output(caplog):
    logger = setup_logging(level=logging.INFO, enable_influx=False)
    with caplog.at_level(logging.INFO, logger="telecruncher"):
        logger.info("hello console")
    assert any("hello console" in rec.message for rec in caplog.records)
