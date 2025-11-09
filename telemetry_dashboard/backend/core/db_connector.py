import os
import pandas as pd
import traceback
import pyarrow
from dotenv import load_dotenv
from influxdb_client_3 import InfluxDBClient3

class InfluxDBConnector:
    """
    InfluxDB3 Connector:
    - Loads .env configuration automatically
    - Executes queries safely
    - Converts results to pandas DataFrame
    - Provides detailed debug output
    """

    def __init__(self):
        try:
            # ✅ Load environment variables
            base_dir = os.path.dirname(os.path.abspath(__file__))
            env_path = os.path.join(base_dir, "..", "..", "..", "configs", ".env")
            load_dotenv(dotenv_path=env_path)

            self.host = os.getenv("INFLUXDB_HOST")
            self.token = os.getenv("INFLUXDB_TOKEN")
            self.database = os.getenv("INFLUXDB_DATABASE")

            if not all([self.host, self.token, self.database]):
                raise EnvironmentError("❌ Missing one or more InfluxDB connection variables")

            # ✅ Initialize client
            self.client = InfluxDBClient3(
                host=self.host,
                token=self.token,
                database=self.database
            )

        except Exception as e:
            traceback.print_exc()
            self.client = None
            raise


    def query(self, query_str: str) -> pd.DataFrame:
        """
        Execute an InfluxDB SQL query and return results as a pandas DataFrame.
        Includes extensive debug output and fallback handling.
        """
        if not self.client:
            raise ConnectionError("InfluxDB client not initialized")

        try:
            result = self.client.query(query=query_str)
            if isinstance(result, pyarrow.Table):
                df = result.to_pandas()
            elif isinstance(result, list):
                if not result:
                    return pd.DataFrame()
                df = pd.DataFrame(result)
            elif isinstance(result, pd.DataFrame):
                df = result
            else:
                raise ValueError(f"Unsupported query result type: {type(result)}")

            if "time" not in df.columns:
                renamed = False
                for col in df.columns:
                    if "time" in col.lower() or "timestamp" in col.lower():
                        df.rename(columns={col: "time"}, inplace=True)
                        renamed = True
                        break
                if not renamed:
                    df["time"] = pd.Timestamp.now()

            return df
        except Exception as e:
            traceback.print_exc()
            raise RuntimeError(f"InfluxDB query failed: {e}")


    def close(self):
        """
        Close the InfluxDB connection gracefully.
        """
        try:
            if self.client:
                self.client.close()
        except Exception as e:
            print(f"⚠️ Error while closing InfluxDB connection: {e}")