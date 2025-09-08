# import os
# from typing import List, Dict, Optional
# from influxdb_client import InfluxDBClient
# from dotenv import load_dotenv
# from src.utils.logging_config import setup_logging

# BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
# ENV_PATH = os.path.normpath(ENV_PATH)
# load_dotenv(dotenv_path=ENV_PATH)

# logger = setup_logging()


# class InfluxReader:
#     """
#     משיכת נתונים מ־InfluxDB, תומך ב־group by לפי device_id_ascii
#     """

#     def __init__(self):
#         self.url = os.getenv("INFLUXDB_URL", "")
#         self.token = os.getenv("INFLUXDB_TOKEN", "my-token")
#         self.org = os.getenv("INFLUXDB_ORG", "my-org")
#         self.bucket = os.getenv("INFLUXDB_BUCKET", "Try_1")

#         self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
#         self.query_api = self.client.query_api()

#     def query_histogram_per_device(
#         self,
#         start: str = "-1h",
#         stop: str = "now()",
#         field: str = "value_bits",
#         every: str = "1m"
#     ) -> Dict[str, List]:
#         """
#         מחזיר כמות נקודות לכל דקה לכל device_id_ascii
#         """
#         flux_query = f"""
#         from(bucket: "{self.bucket}")
#             |> range(start: {start}, stop: {stop})
#             |> filter(fn: (r) => r["_measurement"] == "telemetry" and r["_field"] == "{field}")
#             |> group(columns: ["device_id_ascii"])
#             |> aggregateWindow(every: {every}, fn: count, createEmpty: false)
#             |> yield(name: "histogram")
#         """

#         logger.info(f"Running histogram query: {flux_query}")

#         try:
#             tables = self.query_api.query(flux_query, org=self.org)
#             results = {}

#             for table in tables:
#                 device_id = table.records[0]["device_id_ascii"] if table.records else "Unknown"
#                 results[device_id] = []

#                 for record in table.records:
#                     ts = record.get_time().isoformat()
#                     val = record.get_value()
#                     results[device_id].append((ts, val))

#             return results

#         except Exception as e:
#             logger.error(f"Failed to query histogram: {e}")
#             return {}


import os
from typing import List, Dict
from influxdb_client import InfluxDBClient
from dotenv import load_dotenv
from src.utils.logging_config import setup_logging

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
ENV_PATH = os.path.normpath(ENV_PATH)
load_dotenv(dotenv_path=ENV_PATH)

logger = setup_logging()


class InfluxReader:
    """
    Reader for telemetry schema.
    Fetches aggregated time-series grouped by 'scope'.
    """

    def __init__(self):
        self.url = os.getenv("INFLUXDB_URL", "")
        self.token = os.getenv("INFLUXDB_TOKEN", "my-token")
        self.org = os.getenv("INFLUXDB_ORG", "my-org")
        self.bucket = os.getenv("INFLUXDB_BUCKET", "Try_1")

        self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
        self.query_api = self.client.query_api()

    def query_grouped_by_scope(
        self,
        start: str = "-100h",
        stop: str = "now()",
        field: str = "value_bits",
        every: str = "1m"
    ) -> Dict[str, List[tuple]]:
        """
        Query time-series data grouped by scope.
        Returns dict: {scope: [(timestamp, count), ...]}
        """

        flux_query = f"""
        from(bucket: "{self.bucket}")
            |> range(start: {start}, stop: {stop})
            |> filter(fn: (r) => r["_measurement"] == "telemetry")
            |> filter(fn: (r) => r["_field"] == "{field}")
            |> group(columns: ["scope"])
            |> aggregateWindow(every: {every}, fn: count, createEmpty: false)
            |> yield(name: "grouped")
        """

        logger.info(f"Running query: {flux_query}")

        try:
            tables = self.query_api.query(flux_query, org=self.org)
            result = {}

            for table in tables:
              
                scope = table.records[0].values.get("scope", "UNKNOWN") if table.records else "UNKNOWN"
                result.setdefault(scope, [])

                for record in table.records:
                    ts = record.get_time().isoformat()
                    value = record.get_value()
                    result[scope].append((ts, value))

            logger.info(f"Query returned grouped data for {len(result)} scopes")
            return result

        except Exception as e:
            logger.error(f"Failed to query InfluxDB: {e}")
            return {}


