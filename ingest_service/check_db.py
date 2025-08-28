import os
from influxdb_client import InfluxDBClient
from dotenv import load_dotenv
import logging

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# InfluxDB connection settings
url = os.getenv("INFLUXDB_URL")
token = os.getenv("INFLUXDB_TOKEN")
org = os.getenv("INFLUXDB_ORG")
bucket = "TeleCrunch"  # שם ה-bucket שלך
measurement = "telemetry"  # שם ה-measurement שלך

# Connect to InfluxDB
client = InfluxDBClient(url=url, token=token, org=org)
query_api = client.query_api()

# Flux query to get all data from the measurement
query = f'''
from(bucket: "{bucket}")
  |> range(start: 0)
  |> filter(fn: (r) => r._measurement == "{measurement}")
  |> sort(columns: ["_time"])
'''

# Execute query
tables = query_api.query(query)

# Count records
total_records = sum(len(table.records) for table in tables)
logging.info(f"Total records found: {total_records}")

