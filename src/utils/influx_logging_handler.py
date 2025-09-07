# import os
# import logging
# from datetime import datetime, timezone

# from dotenv import load_dotenv
# from influxdb_client import InfluxDBClient, Point
# from influxdb_client.client.write_api import SYNCHRONOUS

# class InfluxLoggingHandler(logging.Handler):
#     """
#     Logging handler that writes each log record to InfluxDB `logging` measurement.
#     Tags: level, logger, module, func, thread, process
#     Fields: message, lineno
#     Time: record.created (UTC)
#     """
#     def __init__(self, measurement: str = "logging", env_path: str | None = None, level=logging.INFO):
#         super().__init__(level=level)
#         # Load env (ברירת מחדל לתיקיית configs/.env כפי שנהוג אצלך)
#         if env_path:
#             load_dotenv(env_path)
#         else:
#             base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
#             env_path = os.path.join(base_dir, "ingest_service", ".env")
#             load_dotenv(env_path)


#         url = os.getenv("INFLUXDB_URL", "")
#         token = os.getenv("INFLUXDB_TOKEN", "my-token")
#         org = os.getenv("INFLUXDB_ORG", "my-org")
#         bucket = os.getenv("INFLUXDB_BUCKET", "telemetry")

#         self.client = InfluxDBClient(url=url, token=token, org=org)
#         self.write_api = self.client.write_api(write_options=SYNCHRONOUS)
#         self.org = org
#         self.bucket = bucket
#         self.measurement = measurement

#     def emit(self, record: logging.LogRecord) -> None:
#         try:
#             # זמן כרונולוגי מדויק לפי יצירת הרשומה
#             t = datetime.fromtimestamp(record.created, tz=timezone.utc)

#             # בניית Point
#             p = (
#                 Point(self.measurement)
#                 .tag("level", record.levelname)
#                 .tag("logger", record.name)
#                 .tag("module", record.module or "")
#                 .tag("func", record.funcName or "")
#                 .tag("thread", record.threadName or "")
#                 .tag("process", str(record.process) if record.process else "")
#                 .field("message", record.getMessage())
#                 .field("lineno", int(record.lineno) if record.lineno else 0)
#                 .time(t)
#             )

#             self.write_api.write(bucket=self.bucket, org=self.org, record=p)
#         except Exception:
#             # לעולם לא להפיל את האפליקציה בגלל לוגים – רק לדווח לקונסול אם יש בעיה
#             self.handleError(record)
# src/utils/influx_logging_handler.py
import os, logging
from datetime import datetime, timezone
from dotenv import load_dotenv
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

class InfluxLoggingHandler(logging.Handler):
    def __init__(self, measurement: str = "logging", env_path: str | None = None, level=logging.INFO):
        super().__init__(level=level)

        # Load .env
        if env_path:
            load_dotenv(env_path)
        else:
            # נסי קודם ingest_service/.env ואז configs/.env
            here = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
            tried = []
            for rel in [("ingest_service", ".env"), ("configs", ".env")]:
                candidate = os.path.join(here, *rel)
                tried.append(candidate)
                if os.path.exists(candidate):
                    load_dotenv(candidate)
                    break

        self.url = os.getenv("INFLUXDB_URL", "").strip()
        self.token = os.getenv("INFLUXDB_TOKEN", "").strip()
        self.org = os.getenv("INFLUXDB_ORG", "").strip()
        self.bucket = os.getenv("INFLUXDB_BUCKET", "").strip()
        self.enable = os.getenv("INFLUXDB_ENABLE", "true").strip().lower() == "true"

        # אם חסר משהו בסיסי – מבטלים כתיבה לאינפלוקס, משאירים קונסול
        essentials_ok = self.enable and self.url and self.token and self.org and self.bucket
        if not essentials_ok:
            self.client = None
            self.write_api = None
            self._disabled_reason = f"disabled (enable={self.enable}, url='{self.url}', token_len={len(self.token)}, org='{self.org}', bucket='{self.bucket}')"
            print("[InfluxLoggingHandler]", self._disabled_reason)
            return

        self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

        self.measurement = measurement
        self._failed_once = False  # אם תהיה תקלה – נשבית כדי לא להציף

    def emit(self, record: logging.LogRecord) -> None:
        if not self.write_api:
            return

        try:
            t = datetime.fromtimestamp(record.created, tz=timezone.utc)
            p = (Point(self.measurement)
                 .tag("level", record.levelname)
                 .tag("logger", record.name)
                 .tag("module", record.module or "")
                 .tag("func", record.funcName or "")
                 .tag("thread", record.threadName or "")
                 .tag("process", str(record.process) if record.process else "")
                 .field("message", record.getMessage())
                 .field("lineno", int(record.lineno) if record.lineno else 0)
                 .time(t))

            self.write_api.write(bucket=self.bucket, org=self.org, record=p)

        except Exception as e:
            # השבתה “שקטה” לאחר כשל ראשון כדי למנוע הצפת Errors בלוגים
            if not self._failed_once:
                self._failed_once = True
                print(f"[InfluxLoggingHandler] write disabled after error: {e}")
            self.write_api = None  # השבתה עד אתחול מחדש
            # לא נקרא self.handleError(record) כדי לא לזהם את ה-console
