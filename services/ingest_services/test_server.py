import pytest
import asyncio
import types
import time
from unittest.mock import MagicMock, patch, AsyncMock

import sys
import os

# נייבא את הקובץ הנבדק
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "services", "ingest_services")))
from server import TelemetryIngestServicer, serve


@pytest.fixture
def mock_codec():
    codec = MagicMock()
    codec.decode_packets_batch.return_value = [
        MagicMock(ok=True, data={"_schema_id": 1, "temp": 42})
    ]
    codec.convert.return_value = ({"temp": 42, "timestamp_ns": int(time.time_ns())}, "telemetry_table")
    return codec


@pytest.fixture
def mock_db():
    db = MagicMock()
    db.write_batch_multi_measurement = MagicMock()
    db.flush_remaining = MagicMock()
    return db


@pytest.fixture
def mock_aggregator():
    agg = MagicMock()
    agg.add_record = MagicMock()
    return agg


@pytest.fixture
def ingest_servicer(mock_codec, mock_db, mock_aggregator):
    servicer = TelemetryIngestServicer()
    servicer.codec = mock_codec
    servicer.db = mock_db
    servicer.aggregator = mock_aggregator
    return servicer


def test_init_auto_detects_parameters(monkeypatch):
    monkeypatch.setattr("os.getenv", lambda key, default=None: "true" if key == "USE_MOCK_INFLUX" else default)
    s = TelemetryIngestServicer()
    assert s.batch_size > 0
    assert s.smart_threshold > 0
    assert s.cores >= 1
    assert hasattr(s, "db")
    assert hasattr(s, "codec")
    assert hasattr(s, "aggregator")


def test_process_batch_success(ingest_servicer):
    # נתוני קלט (payloads)
    payloads = [b"123", b"456"]

    result = ingest_servicer._process_batch(payloads)
    assert result == 1  # כי mock מחזיר רשומה אחת תקינה
    ingest_servicer.codec.decode_packets_batch.assert_called_once()
    ingest_servicer.db.write_batch_multi_measurement.assert_called()
    ingest_servicer.aggregator.add_record.assert_called()


def test_process_batch_handles_decode_exception(ingest_servicer):
    ingest_servicer.codec.decode_packets_batch.side_effect = Exception("decode failed")
    ingest_servicer.codec.decode_packet_with_schema_id.return_value = MagicMock(ok=False, error="bad")

    payloads = [b"1", b"2"]
    result = ingest_servicer._process_batch(payloads)
    assert result == 0


def test_process_batch_handles_missing_route(ingest_servicer):
    from src.telemetry import schema_loader
    schema_loader.SCHEMA_ROUTES.clear()  # אין route מתאים

    payloads = [b"x"]
    result = ingest_servicer._process_batch(payloads)
    assert result == 0


def test_process_batch_handles_db_failure(ingest_servicer):
    ingest_servicer.db.write_batch_multi_measurement.side_effect = Exception("db write failed")

    payloads = [b"x"]
    result = ingest_servicer._process_batch(payloads)
    assert result >= 0  # לא נזרקת חריגה
    # עדיין אמור לנסות לעדכן aggregator ו-redis


@pytest.mark.asyncio
async def test_ingest_stream_full_flow(ingest_servicer):
    # ניצור iterator של בקשות gRPC
    async def fake_stream():
        for _ in range(3):
            yield types.SimpleNamespace(payload=b"abc")

    mock_context = AsyncMock()
    ingest_servicer._process_batch = MagicMock(return_value=3)
    ingest_servicer.db.flush_remaining = MagicMock()

    resp = await ingest_servicer.IngestStream(fake_stream(), mock_context)
    assert resp.received_count == 3
    ingest_servicer._process_batch.assert_called()
    ingest_servicer.db.flush_remaining.assert_called_once()


@pytest.mark.asyncio
async def test_ingest_stream_with_error(ingest_servicer):
    async def bad_stream():
        raise Exception("Stream error")

    mock_context = AsyncMock()
    mock_context.abort = AsyncMock()

    resp = await ingest_servicer.IngestStream(bad_stream(), mock_context)
    # אמור לטפל בחריגה ולא לקרוס
    mock_context.abort.assert_called_once()


@pytest.mark.asyncio
async def test_serve_starts_server(monkeypatch):
    fake_server = AsyncMock()
    fake_server.start = AsyncMock()
    fake_server.wait_for_termination = AsyncMock()
    monkeypatch.setattr("grpc.aio.server", lambda: fake_server)
    monkeypatch.setattr("protos.telemetry_ingest_pb2_grpc.add_TelemetryIngestServicer_to_server", lambda servicer, srv: None)

    await serve()
    fake_server.start.assert_called_once()
    fake_server.wait_for_termination.assert_called_once()
