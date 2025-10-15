import os
from dotenv import load_dotenv
import pandas as pd
from influxdb_client_3 import InfluxDBClient3

# load variables from .env
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, "..", "..", "configs", ".env")
ENV_PATH = os.path.normpath(ENV_PATH)
load_dotenv(dotenv_path=ENV_PATH)

class InfluxReader:
    def __init__(self):

        self.client = InfluxDBClient3(
            host=os.getenv("INFLUXDB_HOST", "http://localhost:8181"),
            token=os.getenv("INFLUXDB_TOKEN"),
            database=os.getenv("INFLUXDB_DATABASE", "")
        )

    def query(self, flux_query: str) -> pd.DataFrame:
        # Query data from InfluxDB and return as DataFrame
        table = self.client.query(query=flux_query, language="sql")
        return table.to_pandas()
