# """
# gpu_cache_socketio.py

# Flask + Flask-SocketIO server that:
# - reads telemetry directly from Influx (via InfluxWriterLP or InfluxDBClient3)
# - or falls back to simulated data if DB not available
# - serves an HTML/JS frontend using Chart.js + chartjs-plugin-zoom
# - pushes data updates to connected browsers in real-time (push every N seconds)
# - frontend provides play/pause, zoom/pan, toggle datasets, download PNG, etc.
# """

# import os
# import sys
# import json
# import time
# import threading
# from datetime import datetime, timezone
# from pathlib import Path

# import pandas as pd
# import numpy as np

# from flask import Flask, render_template_string, request, send_file
# from flask_socketio import SocketIO, emit

# # Try to import your Influx helper; if not found, fallback to simulation
# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# sys.path.append(BASE_DIR)
# try:
#     from src.io.influx_writer import InfluxWriterLP
# except Exception:
#     InfluxWriterLP = None

# # Flask + SocketIO setup
# app = Flask(__name__)
# app.config['SECRET_KEY'] = 'dev-secret'
# # Using eventlet for production-ish socket support (you can switch to gevent or threading)
# socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# # Config
# PUSH_INTERVAL_SECONDS = int(os.getenv("PUSH_INTERVAL_SECONDS", "2"))  # how often to push new data
# MAX_POINTS_SENT = int(os.getenv("MAX_POINTS_SENT", "2000"))  # limit to avoid huge payloads

# # Shared state
# _thread = None
# _thread_stop = threading.Event()

# def fetch_from_influx(query: str = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time'):
#     """
#     Try to read from Influx via InfluxWriterLP if available.
#     Return pandas DataFrame with a 'timestamp' datetime column and l1/l2 fields.
#     If InfluxWriterLP missing or error, return simulated data.
#     """
#     try:
#         if InfluxWriterLP is None:
#             raise RuntimeError("InfluxWriterLP not available; running simulation")

#         db = InfluxWriterLP()
#         df = db.db.query(query).to_pandas()
#         if not isinstance(df, pd.DataFrame) or df.empty:
#             raise RuntimeError("Query returned no DataFrame / empty")
#         # convert 'time' to timestamp if present
#         if 'time' in df.columns:
#             try:
#                 df['timestamp'] = pd.to_datetime(df['time'].astype('int64'), unit='ns', utc=True)
#             except Exception:
#                 df['timestamp'] = pd.to_datetime(df['time'], utc=True)
#         else:
#             df['timestamp'] = pd.to_datetime(df.index)
#         # numeric conversions
#         for c in ['l1_hits', 'l1_misses', 'l2_hits', 'l2_misses', 'seq_no']:
#             if c in df.columns:
#                 df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)
#             else:
#                 df[c] = 0
#         df = df.sort_values('timestamp').reset_index(drop=True)
#         return df
#     except Exception as e:
#         # Simulation fallback
#         now = datetime.now(timezone.utc)
#         n = 600
#         ts = pd.date_range(end=now, periods=n, freq='S')
#         rng = np.random.default_rng(12345)
#         df = pd.DataFrame({
#             'timestamp': ts,
#             'l1_hits': rng.poisson(200, size=n) + (np.sin(np.linspace(0, 20, n)) * 40).astype(int),
#             'l1_misses': rng.poisson(5, size=n),
#             'l2_hits': rng.poisson(80, size=n),
#             'l2_misses': rng.poisson(2, size=n),
#             'seq_no': np.arange(n)
#         })
#         return df

# def build_payload(df: pd.DataFrame, max_points: int = MAX_POINTS_SENT):
#     """
#     Build minimal JSON payload to push to client:
#     { timestamps: [...], l1_hits: [...], l1_misses: [...], l2_hits: [...], l2_misses: [...] }
#     """
#     if df is None or df.empty:
#         return {}
#     df = df.copy().sort_values('timestamp').reset_index(drop=True)
#     if len(df) > max_points:
#         # downsample by simple slicing to keep payload small — could also resample
#         step = int(np.ceil(len(df) / max_points))
#         df = df.iloc[::step].reset_index(drop=True)
#     payload = {
#         'timestamps': [t.isoformat() for t in df['timestamp'].tolist()],
#         'l1_hits': df['l1_hits'].astype(int).tolist(),
#         'l1_misses': df['l1_misses'].astype(int).tolist(),
#         'l2_hits': df['l2_hits'].astype(int).tolist(),
#         'l2_misses': df['l2_misses'].astype(int).tolist(),
#     }
#     return payload

# def background_pusher():
#     """Background thread that fetches data every N seconds and emits to all connected clients."""
#     while not _thread_stop.is_set():
#         try:
#             df = fetch_from_influx()
#             payload = build_payload(df)
#             if payload:
#                 socketio.emit('telemetry', payload)
#         except Exception as e:
#             app.logger.exception("Error in background_pusher: %s", e)
#         # sleep with early stop support
#         for _ in range(PUSH_INTERVAL_SECONDS * 10):
#             if _thread_stop.is_set():
#                 break
#             time.sleep(0.1)

# # HTML template (rendered by Flask). Uses Chart.js + socket.io client
# INDEX_HTML = r"""
# <!doctype html>
# <html lang="en">
# <head>
#   <meta charset="utf-8">
#   <title>GPU Cache Telemetry - Live (SocketIO + Chart.js)</title>
#   <meta name="viewport" content="width=device-width,initial-scale=1">

#   <!-- Chart.js -->
#   <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
#   <!-- chartjs-plugin-zoom -->
#   <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-zoom@2.0.1/dist/chartjs-plugin-zoom.min.js"></script>
#   <!-- socket.io client (served by Flask-SocketIO) -->
#   <script src="//cdnjs.cloudflare.com/ajax/libs/socket.io/4.6.1/socket.io.min.js"></script>

#   <style>
#     body { font-family: "Segoe UI", Roboto, Arial; background: #f2f6ff; color: #222; margin: 12px; }
#     .container { max-width: 1400px; margin: 0 auto; }
#     .header { display:flex; justify-content:space-between; align-items:center; gap:12px; }
#     h1 { margin: 0; }
#     .controls { margin-top: 12px; display:flex; gap:8px; flex-wrap:wrap; }
#     button { padding:8px 12px; border-radius:6px; border:none; cursor:pointer; font-weight:600; }
#     .btn-primary { background: linear-gradient(90deg,#667eea,#764ba2); color:white; }
#     .btn-ghost { background: white; border:1px solid #ddd; }
#     .charts { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-top:12px; }
#     .card { background:white; padding:12px; border-radius:10px; box-shadow: 0 6px 20px rgba(100,100,140,0.06); }
#     canvas { width:100% !important; height:380px !important; }
#     .stats { margin-top:12px; display:flex; gap:12px; flex-wrap:wrap; }
#     .stat { background:#fff; padding:10px 14px; border-radius:8px; box-shadow:0 4px 12px rgba(0,0,0,0.04); }
#     .small { font-size:0.85em; color:#666; }
#   </style>
# </head>
# <body>
#   <div class="container">
#     <div class="header">
#       <div>
#         <h1>📊 GPU Cache Telemetry — Live</h1>
#         <div class="small">Real-time via Socket.IO — Chart.js frontend</div>
#       </div>
#       <div>
#         <div id="connectionStatus" class="small">Connecting...</div>
#       </div>
#     </div>

#     <div class="controls">
#       <button id="btnPause" class="btn-primary">⏸ Pause</button>
#       <button id="btnPlay" class="btn-ghost">▶ Play</button>
#       <button id="btnZoomIn" class="btn-ghost">🔍+</button>
#       <button id="btnZoomOut" class="btn-ghost">🔍-</button>
#       <button id="btnReset" class="btn-ghost">🔁 Reset Zoom</button>
#       <button id="btnLeft" class="btn-ghost">⬅️ Pan Left</button>
#       <button id="btnRight" class="btn-ghost">➡️ Pan Right</button>
#       <button id="btnDownload" class="btn-ghost">💾 Download PNG</button>
#       <label style="display:flex;align-items:center;gap:8px;margin-left:auto;">
#         Max points:
#         <input id="maxPoints" type="number" value="1000" style="width:80px;padding:6px;border-radius:6px;border:1px solid #ddd;margin-left:6px;">
#       </label>
#     </div>

#     <div class="stats" id="statsBox">
#       <div class="stat"><div class="small">Total points</div><div id="statTotal">-</div></div>
#       <div class="stat"><div class="small">Range</div><div id="statRange">-</div></div>
#       <div class="stat"><div class="small">L1 Hits avg</div><div id="statL1Avg">-</div></div>
#       <div class="stat"><div class="small">L2 Hits avg</div><div id="statL2Avg">-</div></div>
#     </div>

#     <div class="charts">
#       <div class="card">
#         <h3>🔷 L1 Cache</h3>
#         <canvas id="l1Chart"></canvas>
#       </div>
#       <div class="card">
#         <h3>🔶 L2 Cache</h3>
#         <canvas id="l2Chart"></canvas>
#       </div>
#     </div>
#   </div>

# <script>
#   const socket = io();

#   let paused = false;
#   let lastPayload = null;

#   const ctx1 = document.getElementById('l1Chart').getContext('2d');
#   const ctx2 = document.getElementById('l2Chart').getContext('2d');

#   function makeConfig(labels, dataA, dataB, labelA, labelB, colorA, colorB) {
#     return {
#       type: 'line',
#       data: {
#         labels: labels,
#         datasets: [
#           { label: labelA, data: dataA, borderColor: colorA, backgroundColor: 'rgba(0,0,0,0)', tension:0.3, pointRadius:0 },
#           { label: labelB, data: dataB, borderColor: colorB, backgroundColor: 'rgba(0,0,0,0)', tension:0.3, pointRadius:0 }
#         ]
#       },
#       options: {
#         animation: { duration: 300 },
#         plugins: {
#           legend: { display: true },
#           zoom: {
#             pan: { enabled: true, mode: 'x', modifierKey: 'shift' },
#             zoom: {
#               wheel: { enabled: true, speed: 0.05 },
#               pinch: { enabled: true },
#               mode: 'x',
#             }
#           },
#           tooltip: { mode: 'index', intersect: false }
#         },
#         scales: {
#           x: { type: 'time', time: { tooltipFormat: 'HH:mm:ss', displayFormats: { second: 'HH:mm:ss' } } },
#           y: { beginAtZero: true }
#         },
#         maintainAspectRatio: false,
#         responsive: true
#       },
#       plugins: [Chart.registry.getPlugin('zoom')]
#     };
#   }

#   // initial empty charts
#   let l1Chart = new Chart(ctx1, makeConfig([], [], [], 'L1 Hits', 'L1 Misses', 'rgb(46,134,222)', 'rgb(255,99,72)'));
#   let l2Chart = new Chart(ctx2, makeConfig([], [], [], 'L2 Hits', 'L2 Misses', 'rgb(16,172,132)', 'rgb(238,90,111)'));

#   function updateStats(payload) {
#     const n = payload.timestamps.length || 0;
#     document.getElementById('statTotal').innerText = n;
#     if (n > 0) {
#       document.getElementById('statRange').innerText = payload.timestamps[0] + " → " + payload.timestamps[payload.timestamps.length-1];
#       const l1avg = payload.l1_hits.reduce((a,b) => a+b,0)/payload.l1_hits.length;
#       const l2avg = payload.l2_hits.reduce((a,b) => a+b,0)/payload.l2_hits.length;
#       document.getElementById('statL1Avg').innerText = Math.round(l1avg);
#       document.getElementById('statL2Avg').innerText = Math.round(l2avg);
#     } else {
#       document.getElementById('statRange').innerText = '-';
#       document.getElementById('statL1Avg').innerText = '-';
#       document.getElementById('statL2Avg').innerText = '-';
#     }
#   }

#   socket.on('connect', () => {
#     document.getElementById('connectionStatus').innerText = 'Connected';
#   });
#   socket.on('disconnect', () => {
#     document.getElementById('connectionStatus').innerText = 'Disconnected';
#   });

#   socket.on('telemetry', (payload) => {
#     // payload: {timestamps: [...], l1_hits: [...], l1_misses: [...], l2_hits: [...], l2_misses: [...]}
#     lastPayload = payload;
#     if (paused) return;

#     const maxPoints = parseInt(document.getElementById('maxPoints').value || "1000");

#     // maybe server already downsampled; but client can slice further
#     let labels = payload.timestamps.map(t => new Date(t));
#     let l1a = payload.l1_hits;
#     let l1b = payload.l1_misses;
#     let l2a = payload.l2_hits;
#     let l2b = payload.l2_misses;

#     if (labels.length > maxPoints) {
#       const step = Math.ceil(labels.length / maxPoints);
#       labels = labels.filter((_,i) => i % step === 0);
#       l1a = l1a.filter((_,i) => i % step === 0);
#       l1b = l1b.filter((_,i) => i % step === 0);
#       l2a = l2a.filter((_,i) => i % step === 0);
#       l2b = l2b.filter((_,i) => i % step === 0);
#     }

#     // update charts
#     l1Chart.data.labels = labels;
#     l1Chart.data.datasets[0].data = l1a;
#     l1Chart.data.datasets[1].data = l1b;
#     l1Chart.update('none');

#     l2Chart.data.labels = labels;
#     l2Chart.data.datasets[0].data = l2a;
#     l2Chart.data.datasets[1].data = l2b;
#     l2Chart.update('none');

#     updateStats(payload);
#   });

#   document.getElementById('btnPause').addEventListener('click', () => { paused = true; document.getElementById('btnPause').innerText = '⏸ Paused'; });
#   document.getElementById('btnPlay').addEventListener('click', () => { paused = false; document.getElementById('btnPause').innerText = '⏸ Pause'; if (lastPayload) socket.emit('request_snapshot'); });

#   document.getElementById('btnZoomIn').addEventListener('click', () => {
#     l1Chart.zoom(1.2);
#     l2Chart.zoom(1.2);
#   });
#   document.getElementById('btnZoomOut').addEventListener('click', () => {
#     l1Chart.zoom(0.8);
#     l2Chart.zoom(0.8);
#   });
#   document.getElementById('btnReset').addEventListener('click', () => {
#     l1Chart.resetZoom();
#     l2Chart.resetZoom();
#   });
#   document.getElementById('btnLeft').addEventListener('click', () => { l1Chart.pan({x: -100}, undefined, 'default'); l2Chart.pan({x: -100}, undefined, 'default'); });
#   document.getElementById('btnRight').addEventListener('click', () => { l1Chart.pan({x: 100}, undefined, 'default'); l2Chart.pan({x: 100}, undefined, 'default'); });

#   document.getElementById('btnDownload').addEventListener('click', () => {
#     // download both charts sequentially
#     const a = document.createElement('a');
#     a.href = l1Chart.toBase64Image();
#     a.download = 'l1_chart.png';
#     a.click();
#     setTimeout(() => {
#       const b = document.createElement('a');
#       b.href = l2Chart.toBase64Image();
#       b.download = 'l2_chart.png';
#       b.click();
#     }, 400);
#   });

#   // ask server for a snapshot on demand
#   socket.on('snapshot', (payload) => {
#     // same format as telemetry
#     socket.emit('telemetry', payload); // not strictly needed—server already emits telemetry; but keep for potential future use
#   });

#   // request initial snapshot once connected
#   socket.on('connect', () => {
#     socket.emit('request_snapshot');
#   });

# </script>
# </body>
# </html>
# """

# # Flask routes
# @app.route('/')
# def index():
#     return render_template_string(INDEX_HTML)

# @socketio.on('connect')
# def on_connect():
#     app.logger.info(f"Client connected: {request.sid}")
#     emit('connected', {'msg': 'connected'})
#     # send immediate snapshot
#     try:
#         df = fetch_from_influx()
#         payload = build_payload(df)
#         emit('telemetry', payload)
#     except Exception as e:
#         app.logger.exception("Error sending snapshot: %s", e)

# @socketio.on('disconnect')
# def on_disconnect():
#     app.logger.info(f"Client disconnected: {request.sid}")

# @socketio.on('request_snapshot')
# def on_request_snapshot():
#     try:
#         df = fetch_from_influx()
#         payload = build_payload(df)
#         emit('telemetry', payload)
#     except Exception as e:
#         app.logger.exception("Error on request_snapshot: %s", e)

# # Start background pusher on first connection
# @socketio.on('connect')
# def start_background():
#     global _thread
#     if _thread is None:
#         _thread = socketio.start_background_task(background_pusher)

# # Graceful shutdown
# def stop_background():
#     _thread_stop.set()

# # Run
# if __name__ == '__main__':
#     try:
#         app.logger.info("Starting GPU Cache SocketIO server on http://127.0.0.1:5000")
#         socketio.run(app, host='127.0.0.1', port=5000)
#     except KeyboardInterrupt:
#         stop_background()
#         app.logger.info("Shutting down...")

import os
import sys
import time
import threading
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from flask import Flask, render_template_string
from flask_socketio import SocketIO

# Try optional Influx
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)
try:
    from src.io.influx_writer import InfluxWriterLP
    INFLUX_AVAILABLE = True
except Exception:
    INFLUX_AVAILABLE = False
    InfluxWriterLP = None

# --------------------------
# Flask app setup
# --------------------------
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# --------------------------
# HTML Template
# --------------------------
HTML_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>GPU Cache Dashboard</title>
  <script src="https://cdn.socket.io/4.6.1/socket.io.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-zoom@2.0.0"></script>
  <style>
    body { font-family: Arial, sans-serif; background: #f5f5f5; padding: 20px; }
    h1 { text-align: center; }
    canvas { background: white; border-radius: 10px; box-shadow: 0 0 6px #ccc; margin: 20px 0; }
  </style>
</head>
<body>
  <h1>GPU Cache Telemetry Dashboard</h1>
  <canvas id="chartL1"></canvas>
  <canvas id="chartL2"></canvas>

  <script>
    const socket = io();

    const configTemplate = (title, color1, color2) => ({
        type: 'line',
        data: { labels: [], datasets: [
            { label: title + ' Hits', borderColor: color1, data: [], tension: 0.25 },
            { label: title + ' Misses', borderColor: color2, data: [], tension: 0.25 }
        ]},
        options: {
            responsive: true,
            interaction: { mode: 'index', intersect: false },
            stacked: false,
            plugins: {
                legend: { position: 'top' },
                title: { display: true, text: title + ' Cache' },
                zoom: {
                    zoom: { wheel: { enabled: true }, mode: 'x' },
                    pan: { enabled: true, mode: 'x' }
                }
            },
            scales: {
                x: { title: { display: true, text: 'Time' }, ticks: { maxTicksLimit: 12 } },
                y: { title: { display: true, text: 'Value' }, beginAtZero: true }
            }
        }
    });

    const chartL1 = new Chart(document.getElementById('chartL1'), configTemplate('L1', 'green', 'red'));
    const chartL2 = new Chart(document.getElementById('chartL2'), configTemplate('L2', 'blue', 'orange'));

    socket.on('telemetry', (data) => {
        const ts = data.timestamps.map(t => new Date(t));
        chartL1.data.labels = ts;
        chartL1.data.datasets[0].data = data.l1_hits;
        chartL1.data.datasets[1].data = data.l1_misses;
        chartL2.data.labels = ts;
        chartL2.data.datasets[0].data = data.l2_hits;
        chartL2.data.datasets[1].data = data.l2_misses;
        chartL1.update('none');
        chartL2.update('none');
    });
  </script>
</body>
</html>
"""

# --------------------------
# Telemetry data
# --------------------------
def get_data():
    try:
        if INFLUX_AVAILABLE:
            db = InfluxWriterLP()
            query = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time DESC LIMIT 1000'
            result = db.db.query(query)
            df = result.to_pandas()
        else:
            raise RuntimeError("Influx not available")

    except Exception:
        n = 400
        ts = pd.date_range(end=datetime.now(timezone.utc), periods=n, freq="S")
        rng = np.random.default_rng()
        df = pd.DataFrame({
            "timestamp": ts,
            "l1_hits": rng.poisson(200, size=n) + np.sin(np.linspace(0, 10, n)) * 40,
            "l1_misses": rng.poisson(15, size=n),
            "l2_hits": rng.poisson(100, size=n),
            "l2_misses": rng.poisson(10, size=n)
        })
    return df.sort_values("time").reset_index(drop=True)


def build_payload(df):
    return {
        "timestamps": [t.isoformat() for t in df["time"]],
        "l1_hits": df["l1_hits"].astype(float).tolist(),
        "l1_misses": df["l1_misses"].astype(float).tolist(),
        "l2_hits": df["l2_hits"].astype(float).tolist(),
        "l2_misses": df["l2_misses"].astype(float).tolist()
    }


# --------------------------
# Background thread
# --------------------------
def background_thread():
    while True:
        df = get_data()
        socketio.emit("telemetry", build_payload(df))
        time.sleep(3)


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@socketio.on("connect")
def handle_connect():
    print("✅ Client connected")
    df = get_data()
    socketio.emit("telemetry", build_payload(df))


# --------------------------
# Run app
# --------------------------
if __name__ == "__main__":
    print("🚀 GPU Cache Dashboard running at: http://127.0.0.1:5000")
    thread = threading.Thread(target=background_thread, daemon=True)
    thread.start()
    socketio.run(app, host="127.0.0.1", port=5000)

