# tests/test_logging_influx.py
import logging
import types
from src.utils.logging_config import setup_logging
from src.utils.influx_logging_handler import InfluxLoggingHandler

def test_influx_write_called(monkeypatch):
    logger = setup_logging(level=logging.INFO, enable_influx=True)

    # מאתרים את ה-Inlfux handler
    ih = next(h for h in logger.handlers if isinstance(h, InfluxLoggingHandler))

    calls = []
    def fake_write(bucket, org, record):
        calls.append((bucket, org, record))

    monkeypatch.setattr(ih.write_api, "write", fake_write, raising=True)

    logger.info("hello influx")
    assert len(calls) == 1
    # אפשר גם לבדוק שהmeasurement הוא 'logging':
    lp = calls[0][2].to_line_protocol()
    assert lp.startswith("logging,")
    assert "message=\"hello influx\"" in lp
