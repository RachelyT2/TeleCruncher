# # gpu_cache_dash.py
# # דשבורד מתקדם להצגת טלמטריות Cache (L1/L2) — מבוסס Dash + Plotly
# # תכונות:
# # - משיכה מה־InfluxDB באמצעות InfluxWriterLP (המחלקה שלך)
# # - auto-refresh עם interval שנבחר
# # - סנכרון זום/pan בין הגרפים
# # - playback (אנימציה) להרצת "timeline"
# # - smoothing / rolling / aggregation
# # - threshold lines + annotations
# # - הורדת CSV וייצוא תמונה
# # - הרבה פקדי UI לשיפור חוויית המשתמש
# # הערה: ייתכן שתצטרך להתאים קריאת DB ל־API המדויק שלך (db.db.query(...).to_pandas()).

# import os
# import sys
# import json
# from datetime import datetime, timedelta

# import pandas as pd
# import numpy as np

# import dash
# from dash import dcc, html, callback_context
# from dash.dependencies import Input, Output, State
# import dash_bootstrap_components as dbc
# import plotly.graph_objs as go

# # אם InfluxWriterLP נמצא בפרויקט שלך לפי המבנה שהצגת, הוסף את BASE_DIR לשביל
# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# sys.path.append(BASE_DIR)

# # ה־logger שלך והשירות ל־Influx
# try:
#     from src.utils.logging_config import setup_logging
#     logger = setup_logging()
# except Exception:
#     import logging
#     logging.basicConfig(level=logging.INFO)
#     logger = logging.getLogger("gpu_cache_dash")

# try:
#     from src.io.influx_writer import InfluxWriterLP
# except Exception:
#     InfluxWriterLP = None
#     logger.warning("InfluxWriterLP לא נמצא — הקוד יריץ סימולציה אם צריך")


# # ---------- פונקציות לטיפול בנתונים ----------
# def fetch_from_influx(query: str = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time'):
#     """
#     משיכה מה־InfluxDB באמצעות InfluxWriterLP (חזור DataFrame)
#     אם אין גישה ל־DB — מחזיר DataFrame סימולציה קטן (לבדיקה).
#     """
#     try:
#         if InfluxWriterLP is None:
#             raise RuntimeError("No InfluxWriterLP available - running simulation")

#         db = InfluxWriterLP()
#         # הנח שה־db.db.query(query).to_pandas() מחזיר DataFrame — זה מופיע בקוד שלך
#         df = db.db.query(query).to_pandas()
#         if not isinstance(df, pd.DataFrame):
#             raise ValueError("Query returned non-DataFrame")
#         return df
#     except Exception as e:
#         logger.warning(f"[fetch_from_influx] Using simulated data due to: {e}")
#         # סימולציה: מחזיר נתונים לדמו של 10 דקות ברזולוציה של שניה
#         now = datetime.utcnow()
#         ts = pd.date_range(end=now, periods=600, freq='S')  # 600 שניות = 10 דקות
#         rng = np.random.default_rng(12345)
#         df = pd.DataFrame({
#             'time': (ts.view('int64')),  # nanoseconds int-like to be compatible if needed
#             'l1_hits': rng.poisson(200, size=len(ts)) + (np.sin(np.linspace(0, 20, len(ts))) * 40).astype(int),
#             'l1_misses': rng.poisson(5, size=len(ts)),
#             'l2_hits': rng.poisson(80, size=len(ts)),
#             'l2_misses': rng.poisson(2, size=len(ts)),
#             'seq_no': np.arange(len(ts))
#         })
#         return df


# def prepare_df(raw_df: pd.DataFrame):
#     """
#     המרת time ל־datetime, טיפולים בערכים חסרים, והחזרת df ממויין.
#     מצפה ששדה time הוא nanoseconds או טיפוס שניתן להמיר.
#     """
#     df = raw_df.copy()
#     # אם יש עמודת 'time' מסוג int (ns) — המרה
#     if 'time' in df.columns:
#         try:
#             # אם הערכים גדולים (ns), ננסה להמיר כ־int64 ns
#             if pd.api.types.is_integer_dtype(df['time']) or pd.api.types.is_object_dtype(df['time']):
#                 df['timestamp'] = pd.to_datetime(df['time'].astype('int64'), unit='ns', utc=True)
#             else:
#                 df['timestamp'] = pd.to_datetime(df['time'], utc=True)
#         except Exception:
#             # fallback: אם יש עמודת index בשם time או שם אחר:
#             try:
#                 df['timestamp'] = pd.to_datetime(df.index)
#             except Exception:
#                 df['timestamp'] = pd.to_datetime(df.get('time', pd.Series(pd.date_range(datetime.utcnow(), periods=len(df)))))
#     else:
#         # אם אין time, נסו להשתמש ב־index
#         try:
#             df['timestamp'] = pd.to_datetime(df.index)
#         except Exception:
#             df['timestamp'] = pd.date_range(end=datetime.utcnow(), periods=len(df))

#     df = df.sort_values('timestamp').reset_index(drop=True)
#     # המרת עמודות מספריות
#     for c in ['l1_hits', 'l1_misses', 'l2_hits', 'l2_misses', 'seq_no']:
#         if c in df.columns:
#             df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)
#         else:
#             df[c] = 0

#     return df


# def aggregate_df(df: pd.DataFrame, method: str = 'raw', resample_rule: str = None, window: int = 1):
#     """
#     אפשר לערוך aggregation:
#     - method: 'raw' | 'sum' | 'mean' | 'rolling'
#     - resample_rule: e.g. '1S', '1T', '500ms' (אם ברצונך לדגום מחדש)
#     - window: חלון רולינג (במספר נקודות)
#     """
#     df = df.copy().set_index('timestamp')
#     if resample_rule:
#         try:
#             agg = df.resample(resample_rule).agg({
#                 'l1_hits': 'sum',
#                 'l1_misses': 'sum',
#                 'l2_hits': 'sum',
#                 'l2_misses': 'sum',
#                 'seq_no': 'last'
#             }).fillna(0)
#         except Exception as e:
#             logger.warning(f"Resample failed: {e}")
#             agg = df
#     else:
#         agg = df

#     if method == 'raw':
#         result = agg
#     elif method == 'sum':
#         result = agg.rolling(window=window).sum().fillna(0)
#     elif method == 'mean':
#         result = agg.rolling(window=window).mean().fillna(0)
#     elif method == 'rolling':
#         result = agg.rolling(window=window).mean().fillna(0)
#     else:
#         result = agg

#     result = result.reset_index()
#     return result


# # ---------- יצירת Dash app ----------
# external_stylesheets = [dbc.themes.BOOTSTRAP]
# app = dash.Dash(__name__, external_stylesheets=external_stylesheets)
# server = app.server

# # ---------- Layout ----------
# app.layout = dbc.Container([
#     html.H2("📊 GPU Cache Telemetry — Advanced Live Dashboard", style={'marginTop': 12, 'marginBottom': 6}),
#     dbc.Row([
#         dbc.Col([
#             dbc.Card([
#                 dbc.CardBody([
#                     html.H5("Data source & controls", className="card-title"),
#                     html.Div([
#                         dbc.Label("Query (InfluxQL/Flux)", html_for='query-input'),
#                         dcc.Textarea(id='query-input',
#                                      value='SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time',
#                                      style={'width': '100%', 'height': '70px'}),
#                     ]),
#                     html.Br(),
#                     dbc.Label("Auto-refresh every (seconds)"),
#                     dcc.Slider(id='refresh-interval', min=0, max=60, step=1, value=5,
#                                marks={0: 'Off', 1: '1s', 5: '5s', 10: '10s', 30: '30s', 60: '60s'}),
#                     html.Br(),
#                     dbc.Row([
#                         dbc.Col(dbc.Button("Refresh now", id='refresh-button', color='primary', className='me-1')),
#                         dbc.Col(dbc.Button("Pause Auto", id='pause-button', color='secondary', className='me-1')),
#                         dbc.Col(dbc.Button("Download CSV", id='download-csv', color='info')),
#                     ], className='g-1'),
#                     html.Hr(),
#                     dbc.Label("Aggregation"),
#                     dcc.Dropdown(id='agg-method',
#                                  options=[
#                                      {'label': 'Raw (no aggreg.)', 'value': 'raw'},
#                                      {'label': 'Rolling mean', 'value': 'rolling'},
#                                      {'label': 'Rolling sum', 'value': 'sum'},
#                                      {'label': 'Rolling mean (fast)', 'value': 'mean'},
#                                  ],
#                                  value='raw'),
#                     html.Br(),
#                     dbc.Label("Rolling window (points)"),
#                     dcc.Input(id='rolling-window', type='number', min=1, max=10000, step=1, value=1),
#                     html.Br(), html.Br(),
#                     dbc.Label("Resample rule (pandas resample, e.g. '1S', '1T')"),
#                     dcc.Input(id='resample-rule', type='text', placeholder="eg. 1S", value=''),
#                     html.Hr(),
#                     dbc.Label("Playback / Animation"),
#                     dbc.Row([
#                         dbc.Col(dbc.Button("Play ▶", id='play-button', color='success')),
#                         dbc.Col(dbc.Button("Stop ■", id='stop-button', color='danger')),
#                         dbc.Col(dbc.Button("Step ▶︎", id='step-button', color='primary')),
#                     ], className='g-1'),
#                     html.Div(id='play-status', style={'marginTop': 8}),
#                     html.Hr(),
#                     dbc.Label("Thresholds (add line)"),
#                     dbc.InputGroup([
#                         dbc.Input(id='threshold-value', placeholder='value (e.g. 100)'),
#                         dbc.Button("Add", id='threshold-add', color='warning')
#                     ], className='mb-2'),
#                     html.Ul(id='threshold-list'),
#                 ])
#             ], style={'marginBottom': 12})
#         ], width=4),

#         dbc.Col([
#             dbc.Card([
#                 dbc.CardBody([
#                     html.H5("Metrics overview", className="card-title"),
#                     dbc.Row([
#                         dbc.Col(html.Div(id='stat-total', style={'fontSize': '14px'})),
#                         dbc.Col(html.Div(id='stat-range', style={'fontSize': '14px'}))
#                     ], className='g-1'),
#                     html.Hr(),
#                     dcc.Graph(id='l1-l2-graph', config={'modeBarButtonsToAdd': ['drawline', 'drawopenpath', 'drawrect', 'eraseshape'], 'displaylogo': False}),
#                     dcc.Graph(id='l2-only-graph', config={'modeBarButtonsToAdd': ['drawline', 'drawopenpath', 'drawrect', 'eraseshape'], 'displaylogo': False}),
#                     dcc.Store(id='stored-data'),       # אחסון DF JSON
#                     dcc.Store(id='threshold-store', data=[]),
#                     dcc.Store(id='play-index', data=0),
#                 ])
#             ])
#         ], width=8)
#     ], className='g-3'),

#     # Interval component למצב של auto refresh
#     dcc.Interval(id='auto-interval', interval=5*1000, n_intervals=0, disabled=False),

#     # קישורים / גרסה
#     html.Br(),
#     html.Div("Built with Dash + Plotly — advanced controls for live telemetry", style={'fontSize': 12, 'color': '#888'})
# ], fluid=True)


# # ---------- Callbacks ----------

# # עדכון מצב ה־Interval לפי ה־Slider
# @app.callback(
#     Output('auto-interval', 'interval'),
#     Output('auto-interval', 'disabled'),
#     Input('refresh-interval', 'value'),
#     Input('pause-button', 'n_clicks'),
#     State('auto-interval', 'disabled'),
#     prevent_initial_call=False
# )
# def update_interval(seconds, pause_clicks, currently_disabled):
#     # אם slider=0 => כבוי
#     if seconds is None or seconds == 0:
#         return dash.no_update, True
#     # toggle pause button (כל לחיצה מפעילה)
#     ctx = callback_context
#     if ctx.triggered and ctx.triggered[0]['prop_id'].startswith('pause-button'):
#         return seconds * 1000, not currently_disabled
#     return seconds * 1000, False


# # Fetch data (manual refresh / auto)
# @app.callback(
#     Output('stored-data', 'data'),
#     Output('stat-total', 'children'),
#     Output('stat-range', 'children'),
#     Input('auto-interval', 'n_intervals'),
#     Input('refresh-button', 'n_clicks'),
#     Input('query-input', 'value'),
#     Input('agg-method', 'value'),
#     Input('rolling-window', 'value'),
#     Input('resample-rule', 'value'),
#     State('stored-data', 'data'),
#     prevent_initial_call=False
# )
# def refresh_data(n_intervals, refresh_clicks, query, agg_method, rolling_window, resample_rule, stored):
#     """
#     מושך נתונים מה־DB ומאגד לפי בחירות המשתמש.
#     מחזיר JSON של DataFrame לשמירה ב־dcc.Store.
#     """
#     ctx = callback_context
#     triggered = ctx.triggered[0]['prop_id'] if ctx.triggered else None
#     logger.info(f"[refresh_data] triggered by {triggered}")

#     raw = fetch_from_influx(query)
#     df = prepare_df(raw)

#     # השתמש ב־resample_rule ו־agg_method
#     rr = resample_rule.strip() if isinstance(resample_rule, str) else ''
#     rr = rr if rr != '' else None
#     df2 = aggregate_df(df, method=agg_method, resample_rule=rr, window=max(1, int(rolling_window or 1)))

#     # בנה JSON
#     json_df = df2.to_json(date_format='iso', orient='split')

#     total_points = f"Total points: {len(df2):,}"
#     time_range = f"Range: {df2['timestamp'].min()} → {df2['timestamp'].max()}"

#     return json_df, total_points, time_range


# # Threshold management
# @app.callback(
#     Output('threshold-store', 'data'),
#     Output('threshold-list', 'children'),
#     Input('threshold-add', 'n_clicks'),
#     State('threshold-value', 'value'),
#     State('threshold-store', 'data'),
#     prevent_initial_call=True
# )
# def add_threshold(n_clicks, value, current):
#     try:
#         v = float(value)
#     except Exception:
#         return dash.no_update, dash.no_update
#     current = current or []
#     current.append({'value': v, 'label': f'{v:.2f}'})
#     items = [html.Li(f"Threshold: {t['label']}") for t in current]
#     return current, items


# # Build graphs from stored data + thresholds + playback index
# @app.callback(
#     Output('l1-l2-graph', 'figure'),
#     Output('l2-only-graph', 'figure'),
#     Input('stored-data', 'data'),
#     Input('threshold-store', 'data'),
#     Input('play-index', 'data'),
#     Input('agg-method', 'value'),
#     Input('rolling-window', 'value'),
#     prevent_initial_call=False
# )
# def update_graphs(json_df, thresholds, play_index, agg_method, rolling_window):
#     if not json_df:
#         # ריק — חזור דמות ריקה
#         empty_fig = go.Figure()
#         empty_fig.update_layout(template='plotly_white')
#         return empty_fig, empty_fig

#     df = pd.read_json(json_df, orient='split')
#     # אם יש play_index — נחתוך את הטווח ל־window סביב האינדקס
#     fig1 = go.Figure()
#     fig2 = go.Figure()

#     # נתוני L1
#     fig1.add_trace(go.Scatter(x=df['timestamp'], y=df['l1_hits'], name='L1 Hits', mode='lines', line={'width': 2}))
#     fig1.add_trace(go.Scatter(x=df['timestamp'], y=df['l1_misses'], name='L1 Misses', mode='lines', line={'width': 2, 'dash': 'dash'}))

#     # נתוני L2
#     fig2.add_trace(go.Scatter(x=df['timestamp'], y=df['l2_hits'], name='L2 Hits', mode='lines', line={'width': 2}))
#     fig2.add_trace(go.Scatter(x=df['timestamp'], y=df['l2_misses'], name='L2 Misses', mode='lines', line={'width': 2, 'dash': 'dash'}))

#     # אם יש thresholds — הוסף קווים אופקיים
#     thresholds = thresholds or []
#     for t in thresholds:
#         try:
#             v = float(t['value'])
#             fig1.add_hline(y=v, line_dash="dot", annotation_text=f"Threshold {v}", annotation_position="top left")
#             fig2.add_hline(y=v, line_dash="dot", annotation_text=f"Threshold {v}", annotation_position="top left")
#         except Exception:
#             continue

#     # עיצוב כללי וסנכרון צירים
#     for fig in (fig1, fig2):
#         fig.update_layout(template='plotly_white', hovermode='x unified',
#                           margin={'l': 40, 'r': 20, 't': 40, 'b': 30},
#                           legend={'orientation': 'h', 'yanchor': 'bottom', 'y': 1.02, 'xanchor': 'right', 'x': 1})
#         fig.update_xaxes(rangeslider_visible=True, rangeselector=dict(
#             buttons=list([
#                 dict(count=1, label="1m", step="minute", stepmode="backward"),
#                 dict(count=5, label="5m", step="minute", stepmode="backward"),
#                 dict(count=15, label="15m", step="minute", stepmode="backward"),
#                 dict(step="all")
#             ])
#         ))

#     # אפשר להוסיף shading/annotations לאירועים חריגים (פשוט דוגמה)
#     # מצא ערכים חריגים ב-L1 (יותר מ־mean+3*std)
#     try:
#         l1_mean = df['l1_hits'].mean()
#         l1_std = df['l1_hits'].std()
#         cutoff = l1_mean + 3 * (l1_std if not np.isnan(l1_std) else 0)
#         spikes = df[df['l1_hits'] > cutoff]
#         for idx, row in spikes.iterrows():
#             fig1.add_vrect(x0=row['timestamp'] - pd.Timedelta(seconds=0.5),
#                            x1=row['timestamp'] + pd.Timedelta(seconds=0.5),
#                            fillcolor="red", opacity=0.2, layer="below", line_width=0)
#     except Exception:
#         pass

#     # החזרת שתי הדמויות
#     return fig1, fig2


# # Sync zoom/pan between the two graphs (clientside via relayoutData mapping)
# # נקודת כניסה: משתמש עושה zoom על אחד הגרפים -> נעדכן את ה-xaxis של השני
# @app.callback(
#     Output('l2-only-graph', 'relayoutData'),
#     Input('l1-l2-graph', 'relayoutData'),
#     State('l2-only-graph', 'relayoutData'),
#     prevent_initial_call=True
# )
# def sync_l1_to_l2(r1, r2):
#     # כאשר משתמש משנה טווח ב־l1Chart, נעדכן את relayout ב־l2Chart
#     if not r1:
#         raise dash.exceptions.PreventUpdate
#     # רק נעקוב אחרי שינויי xaxis.range
#     keys = ['xaxis.range[0]', 'xaxis.range[1]', 'xaxis.range']
#     for k in keys:
#         if k in r1:
#             # העבר את אותו dict ל־l2
#             return r1
#     raise dash.exceptions.PreventUpdate


# # וכן להיפך: סינכרון משני לראשון
# @app.callback(
#     Output('l1-l2-graph', 'relayoutData'),
#     Input('l2-only-graph', 'relayoutData'),
#     State('l1-l2-graph', 'relayoutData'),
#     prevent_initial_call=True
# )
# def sync_l2_to_l1(r1, r2):
#     if not r1:
#         raise dash.exceptions.PreventUpdate
#     return r1


# # Playback controls: Play / Stop / Step
# @app.callback(
#     Output('play-index', 'data'),
#     Output('play-status', 'children'),
#     Input('play-button', 'n_clicks'),
#     Input('stop-button', 'n_clicks'),
#     Input('step-button', 'n_clicks'),
#     State('play-index', 'data'),
#     State('stored-data', 'data'),
#     prevent_initial_call=True
# )
# def playback(play_clicks, stop_clicks, step_clicks, current_index, json_df):
#     ctx = callback_context
#     trigger = ctx.triggered[0]['prop_id'] if ctx.triggered else None
#     df = pd.read_json(json_df, orient='split') if json_df else pd.DataFrame()
#     n = len(df)
#     if n == 0:
#         return 0, "No data"

#     if trigger and trigger.startswith('play-button'):
#         # התחלת play — נדלג קדימה במספר נקודות בכל קריאה (ניתן להרחיב עם Interval לניגון אוטומטי)
#         idx = (current_index or 0) + 1
#         if idx >= n:
#             idx = 0
#         status = f"Playing — index {idx}/{n}"
#         return idx, status
#     elif trigger and trigger.startswith('stop-button'):
#         return current_index or 0, "Stopped"
#     elif trigger and trigger.startswith('step-button'):
#         idx = (current_index or 0) + 1
#         if idx >= n:
#             idx = 0
#         return idx, f"Step -> {idx}/{n}"
#     else:
#         raise dash.exceptions.PreventUpdate


# # Download CSV (הורדה מבוססת server-side)
# @app.server.route('/download_csv')
# def download_csv_route():
#     from flask import Response
#     # שים לב: route פשוט — אם תרצה להשתמש בזה, הURL יהיה http://127.0.0.1:8050/download_csv
#     try:
#         query = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time'
#         raw = fetch_from_influx(query)
#         df = prepare_df(raw)
#         csv = df.to_csv(index=False)
#         return Response(
#             csv,
#             mimetype="text/csv",
#             headers={"Content-disposition": f"attachment; filename=gpu_cache_{datetime.utcnow().isoformat()}.csv"})
#     except Exception as e:
#         return Response(f"Error generating CSV: {e}", status=500)


# # ---------- Run server ----------
# if __name__ == "__main__":
#     logger.info("Starting GPU Cache Dash app on http://127.0.0.1:8050")
#     app.run(debug=True, port=8050)
# # gpu_cache_dash.py
# # דשבורד מתקדם להצגת טלמטריות Cache (L1/L2) — מבוסס Dash + Plotly
# # תכונות:
# # - משיכה מה־InfluxDB באמצעות InfluxWriterLP (המחלקה שלך)
# # - auto-refresh עם interval שנבחר
# # - סנכרון זום/pan בין הגרפים
# # - playback (אנימציה) להרצת "timeline"
# # - smoothing / rolling / aggregation
# # - threshold lines + annotations
# # - הורדת CSV וייצוא תמונה
# # - הרבה פקדי UI לשיפור חוויית המשתמש
# # הערה: ייתכן שתצטרך להתאים קריאת DB ל־API המדויק שלך (db.db.query(...).to_pandas()).

# import os
# import sys
# import json
# from datetime import datetime, timedelta

# import pandas as pd
# import numpy as np

# import dash
# from dash import dcc, html, callback_context
# from dash.dependencies import Input, Output, State
# import dash_bootstrap_components as dbc
# import plotly.graph_objs as go

# # אם InfluxWriterLP נמצא בפרויקט שלך לפי המבנה שהצגת, הוסף את BASE_DIR לשביל
# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# sys.path.append(BASE_DIR)

# # ה־logger שלך והשירות ל־Influx
# try:
#     from src.utils.logging_config import setup_logging
#     logger = setup_logging()
# except Exception:
#     import logging
#     logging.basicConfig(level=logging.INFO)
#     logger = logging.getLogger("gpu_cache_dash")

# try:
#     from src.io.influx_writer import InfluxWriterLP
# except Exception:
#     InfluxWriterLP = None
#     logger.warning("InfluxWriterLP לא נמצא — הקוד יריץ סימולציה אם צריך")


# # ---------- פונקציות לטיפול בנתונים ----------
# def fetch_from_influx(query: str = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time'):
#     """
#     משיכה מה־InfluxDB באמצעות InfluxWriterLP (חזור DataFrame)
#     אם אין גישה ל־DB — מחזיר DataFrame סימולציה קטן (לבדיקה).
#     """
#     try:
#         if InfluxWriterLP is None:
#             raise RuntimeError("No InfluxWriterLP available - running simulation")

#         db = InfluxWriterLP()
#         # הנח שה־db.db.query(query).to_pandas() מחזיר DataFrame — זה מופיע בקוד שלך
#         df = db.db.query(query).to_pandas()
#         if not isinstance(df, pd.DataFrame):
#             raise ValueError("Query returned non-DataFrame")
#         return df
#     except Exception as e:
#         logger.warning(f"[fetch_from_influx] Using simulated data due to: {e}")
#         # סימולציה: מחזיר נתונים לדמו של 10 דקות ברזולוציה של שניה
#         now = datetime.utcnow()
#         ts = pd.date_range(end=now, periods=600, freq='S')  # 600 שניות = 10 דקות
#         rng = np.random.default_rng(12345)
#         df = pd.DataFrame({
#             'time': (ts.view('int64')),  # nanoseconds int-like to be compatible if needed
#             'l1_hits': rng.poisson(200, size=len(ts)) + (np.sin(np.linspace(0, 20, len(ts))) * 40).astype(int),
#             'l1_misses': rng.poisson(5, size=len(ts)),
#             'l2_hits': rng.poisson(80, size=len(ts)),
#             'l2_misses': rng.poisson(2, size=len(ts)),
#             'seq_no': np.arange(len(ts))
#         })
#         return df


# def prepare_df(raw_df: pd.DataFrame):
#     """
#     המרת time ל־datetime, טיפולים בערכים חסרים, והחזרת df ממויין.
#     מצפה ששדה time הוא nanoseconds או טיפוס שניתן להמיר.
#     """
#     df = raw_df.copy()
#     # אם יש עמודת 'time' מסוג int (ns) — המרה
#     if 'time' in df.columns:
#         try:
#             # אם הערכים גדולים (ns), ננסה להמיר כ־int64 ns
#             if pd.api.types.is_integer_dtype(df['time']) or pd.api.types.is_object_dtype(df['time']):
#                 df['timestamp'] = pd.to_datetime(df['time'].astype('int64'), unit='ns', utc=True)
#             else:
#                 df['timestamp'] = pd.to_datetime(df['time'], utc=True)
#         except Exception:
#             # fallback: אם יש עמודת index בשם time או שם אחר:
#             try:
#                 df['timestamp'] = pd.to_datetime(df.index)
#             except Exception:
#                 df['timestamp'] = pd.to_datetime(df.get('time', pd.Series(pd.date_range(datetime.utcnow(), periods=len(df)))))
#     else:
#         # אם אין time, נסו להשתמש ב־index
#         try:
#             df['timestamp'] = pd.to_datetime(df.index)
#         except Exception:
#             df['timestamp'] = pd.date_range(end=datetime.utcnow(), periods=len(df))

#     df = df.sort_values('timestamp').reset_index(drop=True)
#     # המרת עמודות מספריות
#     for c in ['l1_hits', 'l1_misses', 'l2_hits', 'l2_misses', 'seq_no']:
#         if c in df.columns:
#             df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)
#         else:
#             df[c] = 0

#     return df


# def aggregate_df(df: pd.DataFrame, method: str = 'raw', resample_rule: str = None, window: int = 1):
#     """
#     אפשר לערוך aggregation:
#     - method: 'raw' | 'sum' | 'mean' | 'rolling'
#     - resample_rule: e.g. '1S', '1T', '500ms' (אם ברצונך לדגום מחדש)
#     - window: חלון רולינג (במספר נקודות)
#     """
#     df = df.copy().set_index('timestamp')
#     if resample_rule:
#         try:
#             agg = df.resample(resample_rule).agg({
#                 'l1_hits': 'sum',
#                 'l1_misses': 'sum',
#                 'l2_hits': 'sum',
#                 'l2_misses': 'sum',
#                 'seq_no': 'last'
#             }).fillna(0)
#         except Exception as e:
#             logger.warning(f"Resample failed: {e}")
#             agg = df
#     else:
#         agg = df

#     if method == 'raw':
#         result = agg
#     elif method == 'sum':
#         result = agg.rolling(window=window).sum().fillna(0)
#     elif method == 'mean':
#         result = agg.rolling(window=window).mean().fillna(0)
#     elif method == 'rolling':
#         result = agg.rolling(window=window).mean().fillna(0)
#     else:
#         result = agg

#     result = result.reset_index()
#     return result


# # ---------- יצירת Dash app ----------
# external_stylesheets = [dbc.themes.BOOTSTRAP]
# app = dash.Dash(__name__, external_stylesheets=external_stylesheets)
# server = app.server

# # ---------- Layout ----------
# app.layout = dbc.Container([
#     html.H2("📊 GPU Cache Telemetry — Advanced Live Dashboard", style={'marginTop': 12, 'marginBottom': 6}),
#     dbc.Row([
#         dbc.Col([
#             dbc.Card([
#                 dbc.CardBody([
#                     html.H5("Data source & controls", className="card-title"),
#                     html.Div([
#                         dbc.Label("Query (InfluxQL/Flux)", html_for='query-input'),
#                         dcc.Textarea(id='query-input',
#                                      value='SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time',
#                                      style={'width': '100%', 'height': '70px'}),
#                     ]),
#                     html.Br(),
#                     dbc.Label("Auto-refresh every (seconds)"),
#                     dcc.Slider(id='refresh-interval', min=0, max=60, step=1, value=5,
#                                marks={0: 'Off', 1: '1s', 5: '5s', 10: '10s', 30: '30s', 60: '60s'}),
#                     html.Br(),
#                     dbc.Row([
#                         dbc.Col(dbc.Button("Refresh now", id='refresh-button', color='primary', className='me-1')),
#                         dbc.Col(dbc.Button("Pause Auto", id='pause-button', color='secondary', className='me-1')),
#                         dbc.Col(dbc.Button("Download CSV", id='download-csv', color='info')),
#                     ], className='g-1'),
#                     html.Hr(),
#                     dbc.Label("Aggregation"),
#                     dcc.Dropdown(id='agg-method',
#                                  options=[
#                                      {'label': 'Raw (no aggreg.)', 'value': 'raw'},
#                                      {'label': 'Rolling mean', 'value': 'rolling'},
#                                      {'label': 'Rolling sum', 'value': 'sum'},
#                                      {'label': 'Rolling mean (fast)', 'value': 'mean'},
#                                  ],
#                                  value='raw'),
#                     html.Br(),
#                     dbc.Label("Rolling window (points)"),
#                     dcc.Input(id='rolling-window', type='number', min=1, max=10000, step=1, value=1),
#                     html.Br(), html.Br(),
#                     dbc.Label("Resample rule (pandas resample, e.g. '1S', '1T')"),
#                     dcc.Input(id='resample-rule', type='text', placeholder="eg. 1S", value=''),
#                     html.Hr(),
#                     dbc.Label("Playback / Animation"),
#                     dbc.Row([
#                         dbc.Col(dbc.Button("Play ▶", id='play-button', color='success')),
#                         dbc.Col(dbc.Button("Stop ■", id='stop-button', color='danger')),
#                         dbc.Col(dbc.Button("Step ▶︎", id='step-button', color='primary')),
#                     ], className='g-1'),
#                     html.Div(id='play-status', style={'marginTop': 8}),
#                     html.Hr(),
#                     dbc.Label("Thresholds (add line)"),
#                     dbc.InputGroup([
#                         dbc.Input(id='threshold-value', placeholder='value (e.g. 100)'),
#                         dbc.Button("Add", id='threshold-add', color='warning')
#                     ], className='mb-2'),
#                     html.Ul(id='threshold-list'),
#                 ])
#             ], style={'marginBottom': 12})
#         ], width=4),

#         dbc.Col([
#             dbc.Card([
#                 dbc.CardBody([
#                     html.H5("Metrics overview", className="card-title"),
#                     dbc.Row([
#                         dbc.Col(html.Div(id='stat-total', style={'fontSize': '14px'})),
#                         dbc.Col(html.Div(id='stat-range', style={'fontSize': '14px'}))
#                     ], className='g-1'),
#                     html.Hr(),
#                     dcc.Graph(id='l1-l2-graph', config={'modeBarButtonsToAdd': ['drawline', 'drawopenpath', 'drawrect', 'eraseshape'], 'displaylogo': False}),
#                     dcc.Graph(id='l2-only-graph', config={'modeBarButtonsToAdd': ['drawline', 'drawopenpath', 'drawrect', 'eraseshape'], 'displaylogo': False}),
#                     dcc.Store(id='stored-data'),       # אחסון DF JSON
#                     dcc.Store(id='threshold-store', data=[]),
#                     dcc.Store(id='play-index', data=0),
#                 ])
#             ])
#         ], width=8)
#     ], className='g-3'),

#     # Interval component למצב של auto refresh
#     dcc.Interval(id='auto-interval', interval=5*1000, n_intervals=0, disabled=False),

#     # קישורים / גרסה
#     html.Br(),
#     html.Div("Built with Dash + Plotly — advanced controls for live telemetry", style={'fontSize': 12, 'color': '#888'})
# ], fluid=True)


# # ---------- Callbacks ----------

# # עדכון מצב ה־Interval לפי ה־Slider
# @app.callback(
#     Output('auto-interval', 'interval'),
#     Output('auto-interval', 'disabled'),
#     Input('refresh-interval', 'value'),
#     Input('pause-button', 'n_clicks'),
#     State('auto-interval', 'disabled'),
#     prevent_initial_call=False
# )
# def update_interval(seconds, pause_clicks, currently_disabled):
#     # אם slider=0 => כבוי
#     if seconds is None or seconds == 0:
#         return dash.no_update, True
#     # toggle pause button (כל לחיצה מפעילה)
#     ctx = callback_context
#     if ctx.triggered and ctx.triggered[0]['prop_id'].startswith('pause-button'):
#         return seconds * 1000, not currently_disabled
#     return seconds * 1000, False


# # Fetch data (manual refresh / auto)
# @app.callback(
#     Output('stored-data', 'data'),
#     Output('stat-total', 'children'),
#     Output('stat-range', 'children'),
#     Input('auto-interval', 'n_intervals'),
#     Input('refresh-button', 'n_clicks'),
#     Input('query-input', 'value'),
#     Input('agg-method', 'value'),
#     Input('rolling-window', 'value'),
#     Input('resample-rule', 'value'),
#     State('stored-data', 'data'),
#     prevent_initial_call=False
# )
# def refresh_data(n_intervals, refresh_clicks, query, agg_method, rolling_window, resample_rule, stored):
#     """
#     מושך נתונים מה־DB ומאגד לפי בחירות המשתמש.
#     מחזיר JSON של DataFrame לשמירה ב־dcc.Store.
#     """
#     ctx = callback_context
#     triggered = ctx.triggered[0]['prop_id'] if ctx.triggered else None
#     logger.info(f"[refresh_data] triggered by {triggered}")

#     raw = fetch_from_influx(query)
#     df = prepare_df(raw)

#     # השתמש ב־resample_rule ו־agg_method
#     rr = resample_rule.strip() if isinstance(resample_rule, str) else ''
#     rr = rr if rr != '' else None
#     df2 = aggregate_df(df, method=agg_method, resample_rule=rr, window=max(1, int(rolling_window or 1)))

#     # בנה JSON
#     json_df = df2.to_json(date_format='iso', orient='split')

#     total_points = f"Total points: {len(df2):,}"
#     time_range = f"Range: {df2['timestamp'].min()} → {df2['timestamp'].max()}"

#     return json_df, total_points, time_range


# # Threshold management
# @app.callback(
#     Output('threshold-store', 'data'),
#     Output('threshold-list', 'children'),
#     Input('threshold-add', 'n_clicks'),
#     State('threshold-value', 'value'),
#     State('threshold-store', 'data'),
#     prevent_initial_call=True
# )
# def add_threshold(n_clicks, value, current):
#     try:
#         v = float(value)
#     except Exception:
#         return dash.no_update, dash.no_update
#     current = current or []
#     current.append({'value': v, 'label': f'{v:.2f}'})
#     items = [html.Li(f"Threshold: {t['label']}") for t in current]
#     return current, items


# # Build graphs from stored data + thresholds + playback index
# @app.callback(
#     Output('l1-l2-graph', 'figure'),
#     Output('l2-only-graph', 'figure'),
#     Input('stored-data', 'data'),
#     Input('threshold-store', 'data'),
#     Input('play-index', 'data'),
#     Input('agg-method', 'value'),
#     Input('rolling-window', 'value'),
#     prevent_initial_call=False
# )
# def update_graphs(json_df, thresholds, play_index, agg_method, rolling_window):
#     if not json_df:
#         # ריק — חזור דמות ריקה
#         empty_fig = go.Figure()
#         empty_fig.update_layout(template='plotly_white')
#         return empty_fig, empty_fig

#     df = pd.read_json(json_df, orient='split')
#     # אם יש play_index — נחתוך את הטווח ל־window סביב האינדקס
#     fig1 = go.Figure()
#     fig2 = go.Figure()

#     # נתוני L1
#     fig1.add_trace(go.Scatter(x=df['timestamp'], y=df['l1_hits'], name='L1 Hits', mode='lines', line={'width': 2}))
#     fig1.add_trace(go.Scatter(x=df['timestamp'], y=df['l1_misses'], name='L1 Misses', mode='lines', line={'width': 2, 'dash': 'dash'}))

#     # נתוני L2
#     fig2.add_trace(go.Scatter(x=df['timestamp'], y=df['l2_hits'], name='L2 Hits', mode='lines', line={'width': 2}))
#     fig2.add_trace(go.Scatter(x=df['timestamp'], y=df['l2_misses'], name='L2 Misses', mode='lines', line={'width': 2, 'dash': 'dash'}))

#     # אם יש thresholds — הוסף קווים אופקיים
#     thresholds = thresholds or []
#     for t in thresholds:
#         try:
#             v = float(t['value'])
#             fig1.add_hline(y=v, line_dash="dot", annotation_text=f"Threshold {v}", annotation_position="top left")
#             fig2.add_hline(y=v, line_dash="dot", annotation_text=f"Threshold {v}", annotation_position="top left")
#         except Exception:
#             continue

#     # עיצוב כללי וסנכרון צירים
#     for fig in (fig1, fig2):
#         fig.update_layout(template='plotly_white', hovermode='x unified',
#                           margin={'l': 40, 'r': 20, 't': 40, 'b': 30},
#                           legend={'orientation': 'h', 'yanchor': 'bottom', 'y': 1.02, 'xanchor': 'right', 'x': 1})
#         fig.update_xaxes(rangeslider_visible=True, rangeselector=dict(
#             buttons=list([
#                 dict(count=1, label="1m", step="minute", stepmode="backward"),
#                 dict(count=5, label="5m", step="minute", stepmode="backward"),
#                 dict(count=15, label="15m", step="minute", stepmode="backward"),
#                 dict(step="all")
#             ])
#         ))

#     # אפשר להוסיף shading/annotations לאירועים חריגים (פשוט דוגמה)
#     # מצא ערכים חריגים ב-L1 (יותר מ־mean+3*std)
#     try:
#         l1_mean = df['l1_hits'].mean()
#         l1_std = df['l1_hits'].std()
#         cutoff = l1_mean + 3 * (l1_std if not np.isnan(l1_std) else 0)
#         spikes = df[df['l1_hits'] > cutoff]
#         for idx, row in spikes.iterrows():
#             fig1.add_vrect(x0=row['timestamp'] - pd.Timedelta(seconds=0.5),
#                            x1=row['timestamp'] + pd.Timedelta(seconds=0.5),
#                            fillcolor="red", opacity=0.2, layer="below", line_width=0)
#     except Exception:
#         pass

#     # החזרת שתי הדמויות
#     return fig1, fig2


# # Sync zoom/pan between the two graphs (clientside via relayoutData mapping)
# # נקודת כניסה: משתמש עושה zoom על אחד הגרפים -> נעדכן את ה-xaxis של השני
# @app.callback(
#     Output('l2-only-graph', 'relayoutData'),
#     Input('l1-l2-graph', 'relayoutData'),
#     State('l2-only-graph', 'relayoutData'),
#     prevent_initial_call=True
# )
# def sync_l1_to_l2(r1, r2):
#     # כאשר משתמש משנה טווח ב־l1Chart, נעדכן את relayout ב־l2Chart
#     if not r1:
#         raise dash.exceptions.PreventUpdate
#     # רק נעקוב אחרי שינויי xaxis.range
#     keys = ['xaxis.range[0]', 'xaxis.range[1]', 'xaxis.range']
#     for k in keys:
#         if k in r1:
#             # העבר את אותו dict ל־l2
#             return r1
#     raise dash.exceptions.PreventUpdate


# # וכן להיפך: סינכרון משני לראשון
# @app.callback(
#     Output('l1-l2-graph', 'relayoutData'),
#     Input('l2-only-graph', 'relayoutData'),
#     State('l1-l2-graph', 'relayoutData'),
#     prevent_initial_call=True
# )
# def sync_l2_to_l1(r1, r2):
#     if not r1:
#         raise dash.exceptions.PreventUpdate
#     return r1


# # Playback controls: Play / Stop / Step
# @app.callback(
#     Output('play-index', 'data'),
#     Output('play-status', 'children'),
#     Input('play-button', 'n_clicks'),
#     Input('stop-button', 'n_clicks'),
#     Input('step-button', 'n_clicks'),
#     State('play-index', 'data'),
#     State('stored-data', 'data'),
#     prevent_initial_call=True
# )
# def playback(play_clicks, stop_clicks, step_clicks, current_index, json_df):
#     ctx = callback_context
#     trigger = ctx.triggered[0]['prop_id'] if ctx.triggered else None
#     df = pd.read_json(json_df, orient='split') if json_df else pd.DataFrame()
#     n = len(df)
#     if n == 0:
#         return 0, "No data"

#     if trigger and trigger.startswith('play-button'):
#         # התחלת play — נדלג קדימה במספר נקודות בכל קריאה (ניתן להרחיב עם Interval לניגון אוטומטי)
#         idx = (current_index or 0) + 1
#         if idx >= n:
#             idx = 0
#         status = f"Playing — index {idx}/{n}"
#         return idx, status
#     elif trigger and trigger.startswith('stop-button'):
#         return current_index or 0, "Stopped"
#     elif trigger and trigger.startswith('step-button'):
#         idx = (current_index or 0) + 1
#         if idx >= n:
#             idx = 0
#         return idx, f"Step -> {idx}/{n}"
#     else:
#         raise dash.exceptions.PreventUpdate


# # Download CSV (הורדה מבוססת server-side)
# @app.server.route('/download_csv')
# def download_csv_route():
#     from flask import Response
#     # שים לב: route פשוט — אם תרצה להשתמש בזה, הURL יהיה http://127.0.0.1:8050/download_csv
#     try:
#         query = 'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time'
#         raw = fetch_from_influx(query)
#         df = prepare_df(raw)
#         csv = df.to_csv(index=False)
#         return Response(
#             csv,
#             mimetype="text/csv",
#             headers={"Content-disposition": f"attachment; filename=gpu_cache_{datetime.utcnow().isoformat()}.csv"})
#     except Exception as e:
#         return Response(f"Error generating CSV: {e}", status=500)


# # ---------- Run server ----------
# if __name__ == "__main__":
#     logger.info("Starting GPU Cache Dash app on http://127.0.0.1:8050")
#     app.run_server(debug=True, port=8050)


import os
import sys
import time
import threading
import pandas as pd
from datetime import datetime
from influxdb_client_3 import InfluxDBClient3
from dash import Dash, dcc, html
from dash.dependencies import Input, Output
import plotly.graph_objs as go
import logging

# ------------------------------------------------------
# 🧩 SETUP
# ------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("GPU-CACHE-DASH")

# ------------------------------------------------------
# ⚙️ CONFIGURATION
# ------------------------------------------------------
INFLUX_URL = os.getenv("INFLUX_URL", "http://localhost:8086")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "my-token")
INFLUX_ORG = os.getenv("INFLUX_ORG", "my-org")
INFLUX_DB = os.getenv("INFLUX_DB", "gpu_cache_telemetry_v1")

REFRESH_INTERVAL = 5  # seconds

# ------------------------------------------------------
# 🧠 FUNCTIONS
# ------------------------------------------------------
def query_influx() -> pd.DataFrame:
    """Fetch latest telemetry from InfluxDB."""
    try:
        with InfluxDBClient3(host=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG, database=INFLUX_DB) as client:
            query = f'SELECT * FROM "{INFLUX_DB}" ORDER BY time DESC LIMIT 2000'
            table = client.query(query)
            df = table.to_pandas()
            if not df.empty:
                df["timestamp"] = pd.to_datetime(df["time"], unit="ns")
                df = df.sort_values("timestamp")
            return df
    except Exception as e:
        logger.error(f"❌ Failed to query InfluxDB: {e}")
        return pd.DataFrame()

# ------------------------------------------------------
# 📊 DASHBOARD APP
# ------------------------------------------------------
app = Dash(__name__)
app.title = "GPU Cache Telemetry Dashboard"

app.layout = html.Div([
    html.Div([
        html.H1("📊 GPU Cache Telemetry Dashboard", style={"textAlign": "center"}),
        html.P("מעקב אחר ביצועי GPU Cache בזמן אמת", style={"textAlign": "center"}),
    ], style={"padding": "20px", "backgroundColor": "#f4f4f4"}),

    html.Div(id="stats-box", style={"padding": "10px", "textAlign": "center"}),

    dcc.Graph(id="l1_chart"),
    dcc.Graph(id="l2_chart"),

    dcc.Interval(id="interval-component", interval=REFRESH_INTERVAL * 1000, n_intervals=0)
])

# ------------------------------------------------------
# 🔁 CALLBACKS
# ------------------------------------------------------
@app.callback(
    [Output("l1_chart", "figure"),
     Output("l2_chart", "figure"),
     Output("stats-box", "children")],
    Input("interval-component", "n_intervals")
)
def update_dashboard(_):
    df = query_influx()
    if df.empty:
        return go.Figure(), go.Figure(), html.P("⚠️ אין נתונים זמינים מה־DB")

    # L1 Chart
    l1_fig = go.Figure()
    if "l1_hits" in df.columns:
        l1_fig.add_trace(go.Scatter(
            x=df["timestamp"], y=df["l1_hits"], mode="lines", name="L1 Hits",
            line=dict(color="blue", width=2)))
    if "l1_misses" in df.columns:
        l1_fig.add_trace(go.Scatter(
            x=df["timestamp"], y=df["l1_misses"], mode="lines", name="L1 Misses",
            line=dict(color="red", width=2)))

    l1_fig.update_layout(
        title="🔷 L1 Cache Performance",
        xaxis_title="Time", yaxis_title="Events",
        template="plotly_white", hovermode="x unified"
    )

    # L2 Chart
    l2_fig = go.Figure()
    if "l2_hits" in df.columns:
        l2_fig.add_trace(go.Scatter(
            x=df["timestamp"], y=df["l2_hits"], mode="lines", name="L2 Hits",
            line=dict(color="green", width=2)))
    if "l2_misses" in df.columns:
        l2_fig.add_trace(go.Scatter(
            x=df["timestamp"], y=df["l2_misses"], mode="lines", name="L2 Misses",
            line=dict(color="orange", width=2)))

    l2_fig.update_layout(
        title="🔶 L2 Cache Performance",
        xaxis_title="Time", yaxis_title="Events",
        template="plotly_white", hovermode="x unified"
    )

    # Stats summary
    stats_html = html.Div([
        html.P(f"סך נתונים: {len(df):,}"),
        html.P(f"טווח זמן: {df['timestamp'].min()} → {df['timestamp'].max()}"),
        html.P(f"L1 Hits ממוצע: {df['l1_hits'].mean():.2f}"),
        html.P(f"L2 Hits ממוצע: {df['l2_hits'].mean():.2f}")
    ], style={"fontSize": "18px"})

    return l1_fig, l2_fig, stats_html

# ------------------------------------------------------
# 🚀 MAIN
# ------------------------------------------------------
if __name__ == "__main__":
    logger.info("🚀 Starting GPU Cache Dashboard...")
    app.run(debug=True, port=8050)
