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
            # Load environment variables
            base_dir = os.path.dirname(os.path.abspath(__file__))
            env_path = os.path.join(base_dir, "..", "..", "..", "configs", ".env")
            load_dotenv(dotenv_path=env_path)

            self.host = os.getenv("INFLUXDB_HOST")
            self.token = os.getenv("INFLUXDB_TOKEN")
            self.database = os.getenv("INFLUXDB_DATABASE")

            if not all([self.host, self.token, self.database]):
                raise EnvironmentError("Missing one or more InfluxDB connection variables")

            # Initialize client
            self.client = InfluxDBClient3(
                host=self.host,
                token=self.token,
                database=self.database
            )
            print(f"InfluxDBConnector initialized for host={self.host}, database={self.database}")

        except Exception as e:
            print(f"Failed to initialize InfluxDBConnector: {e}")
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

        print("=" * 80)
        print("Executing InfluxDB Query:")
        print(query_str)
        print("=" * 80)

        try:
            result = self.client.query(query=query_str)
            print(f"📥 Query result type: {type(result)}")

            # Handle pyarrow.Table results
            if isinstance(result, pyarrow.Table):
                print(f"📊 PyArrow table: {result.num_rows} rows, {result.num_columns} columns")
                df = result.to_pandas()
            # Handle list of dicts
            elif isinstance(result, list):
                if not result:
                    print("⚠️ Query returned an empty list.")
                    return pd.DataFrame()
                print(f"Query returned list with {len(result)} elements.")
                df = pd.DataFrame(result)
            # Handle DataFrame (if query returns directly)
            elif isinstance(result, pd.DataFrame):
                print(f"Query returned pandas DataFrame with {len(result)} rows.")
                df = result
            else:
                raise ValueError(f"Unsupported query result type: {type(result)}")

            # # Ensure 'time' column exists
            # if "time" not in df.columns:
            #     print("⚠️ 'time' column not found — attempting to detect and rename...")
            #     renamed = False
            #     for col in df.columns:
            #         if "time" in col.lower() or "timestamp" in col.lower():
            #             df.rename(columns={col: "time"}, inplace=True)
            #             print(f"✅ Renamed '{col}' → 'time'")
            #             renamed = True
            #             break
            #     if not renamed:
            #         print("⚠️ Could not find a column resembling 'time'. Adding synthetic index.")
            #         df["time"] = pd.Timestamp.now()

            print(f"✅ Final DataFrame: {len(df)} rows, columns = {list(df.columns)}")
            print("=" * 80)
            return df

        except Exception as e:
            print(f"❌ Query execution failed: {e}")
            traceback.print_exc()
            raise RuntimeError(f"InfluxDB query failed: {e}")


    def close(self):
        """
        Close the InfluxDB connection gracefully.
        """
        try:
            if self.client:
                self.client.close()
                print("🔒 InfluxDB connection closed successfully.")
        except Exception as e:
            print(f"⚠️ Error while closing InfluxDB connection: {e}")