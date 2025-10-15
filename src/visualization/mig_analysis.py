import os
import sys
import matplotlib.pyplot as plt
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)

from src.io.influx_reader import InfluxReader
# יצירת אובייקט של InfluxReader
reader = InfluxReader()

# ---------- שאילתת SQL לשליפת הנתונים ----------
sql_query = f'''
SELECT *
FROM gpu_mig_telemetry_v1'''
# WHERE time > now() - interval '1 hour'
# '''

# שליפת הנתונים
df = reader.query(sql_query)

# פילוח ל-GPU_UTILIZATION בלבד
util_df = df[df['metric_id'] == 'GPU_UTILIZATION']

# ---------- Throughput per profile ----------
throughput_df = util_df.groupby('gpu_i_profile')['value_bits'].mean().reset_index()

plt.figure(figsize=(8, 5))
plt.bar(throughput_df['gpu_i_profile'], throughput_df['value_bits'], color='skyblue')
plt.xlabel('MIG Profile')
plt.ylabel('Average Throughput (jobs/sec or FLOPS)')
plt.title('Throughput per GPU MIG Profile')
plt.show()

# ---------- Overhead visualization ----------
threshold = 10  # A usage percentage lower than 10% is considered idle.

def calc_idle_pct(sub_df):
    idle_time = (sub_df['value_bits'] < threshold).sum()
    total_time = len(sub_df)
    return (idle_time / total_time) * 100

overhead_df = util_df.groupby('gpu_i_profile').apply(calc_idle_pct).reset_index()
overhead_df.columns = ['gpu_i_profile', 'idle_pct']

plt.figure(figsize=(8, 5))
plt.bar(overhead_df['gpu_i_profile'], overhead_df['idle_pct'], color='salmon')
plt.xlabel('MIG Profile')
plt.ylabel('Idle Percentage (%)')
plt.title(f'Overhead per Profile (utilization < {threshold}%)')
plt.show()
