# import os, logging
# from datetime import datetime, timezone
# from dotenv import load_dotenv
# from influxdb_client import InfluxDBClient, Point
# from influxdb_client.client.write_api import SYNCHRONOUS

# class InfluxLoggingHandler(logging.Handler):
#     def __init__(self, measurement: str = "logging", env_path: str | None = None, level=logging.INFO):
#         super().__init__(level=level)

#         # Load .env
#         if env_path:
#             load_dotenv(env_path)
#         else:
#             # Try first ingest_service/.env, then configs/.env
#             here = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
#             tried = []
#             for rel in [ ("configs", ".env"),("ingest_service", ".env")]:
#                 candidate = os.path.join(here, *rel)
#                 tried.append(candidate)
#                 if os.path.exists(candidate):
#                     load_dotenv(candidate)
#                     break

#         self.url = os.getenv("INFLUXDB_HOST", "").strip()
#         self.token = os.getenv("INFLUXDB_TOKEN", "").strip()
#         self.org = os.getenv("INFLUXDB_ORG", "").strip()
#         # self.bucket = os.getenv("INFLUXDB_BUCKET", "").strip()
#         self.database = os.getenv("INFLUXDB_DATABASE", "").strip()
#         self.enable = os.getenv("INFLUXDB_ENABLE", "true").strip().lower() == "true"


#         # If essentials are missing – disable Influx writing, keep console only
#         # essentials_ok = self.enable and self.url and self.token and self.org and self.bucket
#         essentials_ok = self.enable and self.url and self.token and self.org and self.database

#         if not essentials_ok:
#             self.client = None
#             self.write_api = None
#             self._disabled_reason = f"disabled (enable={self.enable}, url='{self.url}', token_len={len(self.token)}, org='{self.org}', bucket='{self.bucket}')"
#             print("[InfluxLoggingHandler]", self._disabled_reason)
#             return

#         self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
#         self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

#         self.measurement = measurement
#         self._failed_once = False  # If a failure occurs – disable further writes to avoid spamming

#     def emit(self, record: logging.LogRecord) -> None:
#         if not self.write_api:
#             return

#         try:
#             t = datetime.fromtimestamp(record.created, tz=timezone.utc)
#             p = (Point(self.measurement)
#                  .tag("level", record.levelname)
#                  .tag("logger", record.name)
#                  .tag("module", record.module or "")
#                  .tag("func", record.funcName or "")
#                  .tag("thread", record.threadName or "")
#                  .tag("process", str(record.process) if record.process else "")
#                  .field("message", record.getMessage())
#                  .field("lineno", int(record.lineno) if record.lineno else 0)
#                  .time(t))

#             # self.write_api.write(bucket=self.bucket, org=self.org, record=p)
#             self.write_api.write(bucket=self.bucket, org=self.org, record=p)

#         except Exception as e:
#             # Fail silently after the first error to avoid flooding logs
#             if not self._failed_once:
#                 self._failed_once = True
#                 print(f"[InfluxLoggingHandler] write disabled after error: {e}")
#             self.write_api = None  # Disable until restarted
#             # Intentionally not calling self.handleError(record) to avoid polluting console


import os, logging
from datetime import datetime, timezone
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3, Point   # <— v3
# אין SYNCHRONOUS ב-v3; הכתיבה סינכרונית כברירת מחדל

class InfluxLoggingHandler(logging.Handler):
    def __init__(self, measurement: str = "logging", env_path: str | None = None, level=logging.INFO):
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

        essentials_ok = self.enable and self.host and self.token and self.database
        if not essentials_ok:
            self.client = None
            self._disabled_reason = (
                f"disabled (enable={self.enable}, host='{self.host}', "
                f"token_len={len(self.token)}, database='{self.database}')"
            )
            print("[InfluxLoggingHandler]", self._disabled_reason)
            return

        # ---- Init v3 client ----
        self.client = InfluxDBClient3(host=self.host, token=self.token, database=self.database)
        self.measurement = measurement
        self._failed_once = False

    def emit(self, record: logging.LogRecord) -> None:
        if not self.client:
            return
        try:
            t = datetime.fromtimestamp(record.created, tz=timezone.utc)
            p = (
                Point(self.measurement)
                .tag("level", record.levelname)
                .tag("logger", record.name)
                .tag("module", record.module or "")
                .tag("func", record.funcName or "")
                .tag("thread", record.threadName or "")
                .tag("process", str(record.process) if record.process else "")
                .field("message", record.getMessage())
                .field("lineno", int(record.lineno) if record.lineno else 0)
                .time(t)
            )
            # v3: write(record=Point) — אין bucket/org
            self.client.write(record=p)

        except Exception as e:
            if not self._failed_once:
                self._failed_once = True
                print(f"[InfluxLoggingHandler] write disabled after error: {e}")
            self.client = None
