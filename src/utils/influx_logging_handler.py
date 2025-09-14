import os
import logging
import threading
import atexit
from collections import deque
from datetime import datetime, timezone
from typing import Deque, List

from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3, Point


class InfluxLoggingHandler(logging.Handler):
    """
    InfluxDB v3 logging handler (batched & periodic flush).
    - Writes logs in batches to improve performance (fewer round-trips).
    - Automatically flushes either when batch_size is reached or every flush_interval_sec seconds (whichever comes first).
    - Does not stop writing after a temporary error (keeps records in buffer and retries on next rounds).
    """

    def __init__(
        self,
        measurement: str = "logging",
        env_path: str | None = None,
        level: int = logging.INFO,
        batch_size: int = 200,
        flush_interval_sec: float = 1.0,
    ):
        super().__init__(level=level)

        # ---- Load .env ----
        if env_path:
            load_dotenv(env_path)
        else:
            here = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
            for rel in [("configs", ".env"), ("ingest_service", ".env")]:
                candidate = os.path.join(here, *rel)
                if os.path.exists(candidate):
                    load_dotenv(candidate)
                    break

        # ---- ENV (v3) ----
        self.host = (os.getenv("INFLUXDB_HOST") or "").strip()
        self.token = (os.getenv("INFLUXDB_TOKEN") or "").strip()
        self.database = (os.getenv("INFLUXDB_DATABASE") or "").strip()
        self.enable = (os.getenv("INFLUXDB_ENABLE", "true").strip().lower() == "true")

        self.measurement = measurement
        self.batch_size = max(1, int(batch_size))
        self.flush_interval_sec = max(0.05, float(flush_interval_sec))

        self.client: InfluxDBClient3 | None = None
        if self.client:
            self.write_api = self.client  # מאפשר לטסטים ישנים להשתמש ב-write_api.write

        self._buf: Deque[Point] = deque()
        self._lock = threading.Lock()
        self._stop = threading.Event()

        essentials_ok = self.enable and self.host and self.token and self.database
        if not essentials_ok:
            print(
                "[InfluxLoggingHandler] disabled "
                f"(enable={self.enable}, host='{self.host}', token_len={len(self.token)}, database='{self.database}')"
            )
            return

        # ---- v3 client ----
        self.client = InfluxDBClient3(host=self.host, token=self.token, database=self.database)

        # ---- background flusher ----
        self._flusher = threading.Thread(target=self._flush_loop, name="InfluxLogFlusher", daemon=True)
        self._flusher.start()

        # ---- ensure final flush at exit ----
        atexit.register(self.close)

    # ------------------------------
    #  logging.Handler API
    # ------------------------------
    def emit(self, record: logging.LogRecord) -> None:
        if not self.client:
            return
        try:
            t = datetime.fromtimestamp(record.created, tz=timezone.utc)
            p = (
                Point(self.measurement)
                .tag("level", record.levelname)
                .tag("logger", record.name or "")
                .tag("module", record.module or "")
                .tag("func", record.funcName or "")
                .tag("thread", record.threadName or "")
                .tag("process", str(record.process) if record.process else "")
                .field("message", record.getMessage())
                .field("lineno", int(record.lineno) if record.lineno else 0)
                .time(t)
            )
            with self._lock:
                self._buf.append(p)
                if len(self._buf) >= self.batch_size:
                    self._flush_nolock()
        except Exception as e:
            # Do not disconnect the client—records will be retried on next flush
            print(f"[InfluxLoggingHandler] emit error (kept for retry): {e}")

    def flush(self) -> None:
        if not self.client:
            return
        with self._lock:
            self._flush_nolock()

    def close(self) -> None:
        try:
            self._stop.set()
            self.flush()
        finally:
            super().close()

    # ------------------------------
    #  Internal helpers
    # ------------------------------
    def _flush_loop(self):
        while not self._stop.wait(self.flush_interval_sec):
            try:
                self.flush()
            except Exception as e:
                print(f"[InfluxLoggingHandler] periodic flush error: {e}")

    def _flush_nolock(self):
        if not self.client or not self._buf:
            return
        # Take a snapshot of the buffer to minimize lock duration
        batch: List[Point] = list(self._buf)
        self._buf.clear()
        try:
            # v3: can pass a list of Points directly
            self.client.write(record=batch)
        except Exception as e:
            # Do not lose logs—restore them back into the buffer for retry
            print(f"[InfluxLoggingHandler] write error (will retry): {e}")
            # Restore in original order
            self._buf.extendleft(reversed(batch))
