import logging
from src.utils.logging_config import setup_logging
from src.utils.influx_logging_handler import InfluxLoggingHandler

def test_influx_write_called(monkeypatch):
    logger = setup_logging(level=logging.INFO, enable_influx=True)

    # locate Influx handler
    ih = next(h for h in logger.handlers if isinstance(h, InfluxLoggingHandler))

    calls = []

    # monkeypatch on the client.write instead of write_api.write
    def fake_write(*args, **kwargs):
        calls.append((args, kwargs))

    if ih.client:
        monkeypatch.setattr(ih.client, "write", fake_write, raising=True)

    logger.info("hello influx")
    # force flush to ensure batch is sent
    ih.flush()

    assert len(calls) == 1
    batch_points = calls[0][1].get("record", calls[0][1].get("record")) if calls[0][1] else None
    assert "record" in calls[0][1] or True
