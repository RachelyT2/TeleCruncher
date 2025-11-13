from datetime import datetime
import dash
from dash import dcc, html, Input, Output, State, callback
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash.exceptions import PreventUpdate
from telemetry_dashboard.frontend_dash.app import LOGGER
from utils.data_loader import load_data, get_available_options

FNAME = "gpu_error_load_analysis_clean.py"

def render(ctx):
    # Use the combined table for EDC + Compute Efficiency
    table_name = "edc_compute_efficiency"
    
    try:
        options = get_available_options(table_name)
        available_gpus = options.get("gpus", [])
    except Exception as e:
        LOGGER.warning(f"[{FNAME}] Failed to load options: {e}")
        available_gpus = []

    return html.Div([
        html.H2("GPU EDC Errors ↔ Compute Load Analysis", style={"textAlign": "center"}),
        dcc.Tabs(id="edc-tabs", value="time-overlay", children=[
            dcc.Tab(label="🕒 Time Series Overlay", value="time-overlay"),
            dcc.Tab(label="🔥 Scatter: Util vs Errors", value="scatter"),
            dcc.Tab(label="📊 Box/Violin by Util Range", value="box-violin"),
            dcc.Tab(label="🌡️ Heatmap: Util vs Warp (Errors)", value="heatmap"),
            dcc.Tab(label="📈 Correlation Matrix", value="correlation"),
            dcc.Tab(label="🧭 Event Timeline (windowed)", value="timeline"),
        ]),
        dcc.Store(id="edc-available-gpus", data=available_gpus),
        dcc.Store(id="edc-table-name", data=table_name),
        html.Div(id="edc-efficiency-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("edc-efficiency-tab-content", "children"),
    Input("edc-tabs", "value"),
    State("edc-available-gpus", "data")
)
def render_tab(tab, gpus):
    def controls(tab_id):
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id=f"edc-{tab_id}-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Label("Time Bucket:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Input(id=f"edc-{tab_id}-time-bucket", value="1s", type="text", style={"width": "100px"}),
                html.Button("Load", id=f"edc-{tab_id}-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "12px", "alignItems": "center"}),
            dcc.Loading(
                html.Div([
                    dcc.Graph(
                        id=f"edc-{tab_id}-graph-inner",
                        figure=go.Figure(layout={"template": "plotly_dark", "title": "Please select options and click Load"})
                    )
                ], id=f"edc-{tab_id}-graph")
            )
        ])
    return controls(tab)


def _make_range(s_date, s_time, e_date, e_time):
    if s_date is None or e_date is None:
        return None, None
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    return start_iso, end_iso


def _ensure_cols(df, required_cols):
    """Helper: validate presence of required columns (no transformation)"""
    if df is None:
        return False, f"⚠️ No dataframe returned from load_data."
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        return False, f"⚠️ Missing required columns for this visualization: {missing}"
    return True, None


def format_plotly_time(time_str):
    try:
        dt = datetime.strptime(time_str.split('.')[0], '%Y-%m-%d %H:%M:%S')
    except ValueError:
        try:
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
        except Exception:
            return time_str
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')

# ---------------------------
# 1) Time Series Overlay
# ---------------------------
@callback(
    Output("edc-time-overlay-graph-inner", "figure"),    
    Input("edc-time-overlay-load", "n_clicks"),
    Input("edc-time-overlay-graph-inner", "relayoutData"), 
    State("edc-time-overlay-gpu-dropdown", "value"),
    State("edc-time-overlay-time-bucket", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def time_overlay_cb(n, relayoutData, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    
    ctx = dash.callback_context
    if not ctx.triggered:
        raise PreventUpdate
        
    triggered_id = ctx.triggered[0]["prop_id"].split(".")[0]

    start_iso, end_iso = None, None

    # --- לוגיקת קביעת טווח הזמן ---
    
    # 1. 🔍 טיפול בזום/פן
    if triggered_id == "edc-time-overlay-graph-inner":
        if not relayoutData:
            raise PreventUpdate
        
        # בודק ויוצר טווח ISO באמצעות format_plotly_time
        if 'xaxis.range[0]' in relayoutData and 'xaxis.range[1]' in relayoutData:
            # חייב לוודא ש-format_plotly_time זמינה!
            start_iso = format_plotly_time(relayoutData['xaxis.range[0]'])
            end_iso = format_plotly_time(relayoutData['xaxis.range[1]'])
        else:
            raise PreventUpdate

    # 2. 🖱️ טיפול בלחיצה על כפתור LOAD
    elif triggered_id == "edc-time-overlay-load":
        
        # בדיקה חזקה לקלטים חיוניים
        if not n or gpu is None or s_date is None or e_date is None:
             # ניתן להוסיף כאן לוגיקה להצגת הודעת שגיאה במקום PreventUpdate
             raise PreventUpdate 

        # שימוש בפונקציית העזר הקיימת
        start_iso, end_iso = _make_range(s_date, s_time, e_date, e_time)
        
    else:
        raise PreventUpdate

    # --- טעינת נתונים והצגה (מופעלת בכל זום/Load) ---
    
    if not start_iso or not end_iso or gpu is None:
        raise PreventUpdate

    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "1s"}

    # Use the new backend function
    df, _ = load_data("compute_gpu_edc_time_series", table_name, selected, start_iso, end_iso)

    # Check required columns exist
    time_col = "timestamp_ns" if "timestamp_ns" in (df.columns if df is not None else []) else "time"
    ok, err = _ensure_cols(df, [time_col, "gpu_utilization_pct", "error_count"])
    if not ok:
        return go.Figure(layout={"template": "plotly_dark", "title": err or "No data for Time Series Overlay"})

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(x=df[time_col], y=df["gpu_utilization_pct"], name='GPU Utilization (%)', mode='lines',
                   line=dict(color='#1f77b4', width=2)),
        secondary_y=False
    )
    
    if "WARP_EXECUTION_EFFICIENCY_PCT" in df.columns:
        fig.add_trace(
            go.Scatter(x=df[time_col], y=df["WARP_EXECUTION_EFFICIENCY_PCT"], name='Warp Exec Efficiency (%)',
                       mode='lines', line=dict(dash='dot', width=1)),
            secondary_y=False
        )

    # Plot errors with severity coloring if available
    if "error_count" in df.columns:
        marker_color = df["error_severity"] if "error_severity" in df.columns else None
        fig.add_trace(
            go.Scatter(x=df[time_col], y=df["error_count"], name='Error Count', mode='markers',
                       marker=dict(size=8, color=marker_color, colorscale='Hot', showscale=True if marker_color is not None else False)),
            secondary_y=True
        )

    fig.update_xaxes(title_text="Time")
    fig.update_yaxes(title_text="Util / Warp Eff (%)", secondary_y=False)
    fig.update_yaxes(title_text="Error Count", secondary_y=True)
    fig.update_layout(title=f"Time Series Overlay — GPU {gpu}", template='plotly_dark', height=520, hovermode='x unified')
    
    # אין צורך ב-fig.update_xaxes(range=...) כאן, מכיוון שהנתונים נטענו מחדש לטווח הרלוונטי
    return fig

# ---------------------------
# 2) Scatter: Util vs Errors
# ---------------------------
@callback(
    Output("edc-scatter-graph-inner", "figure"),
    Input("edc-scatter-load", "n_clicks"),
    State("edc-scatter-gpu-dropdown", "value"),
    State("edc-scatter-time-bucket", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def scatter_cb(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    start_iso, end_iso = _make_range(s_date, s_time, e_date, e_time)
    if not start_iso or not end_iso:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "1s"}

    # Use the new backend function
    df, _ = load_data("compute_gpu_edc_scatter", table_name, selected, start_iso, end_iso)
    
    ok, err = _ensure_cols(df, ["gpu_utilization_pct", "error_count"])
    if not ok:
        return go.Figure(layout={"template": "plotly_dark", "title": err or "No data for Scatter"})

    color = "error_severity" if "error_severity" in df.columns else None
    size = "WARP_EXECUTION_EFFICIENCY_PCT" if "WARP_EXECUTION_EFFICIENCY_PCT" in df.columns else None

    hover_cols = [c for c in ["time", "timestamp_ns", "WARP_EXECUTION_EFFICIENCY_PCT"] if c in df.columns]
    
    fig = px.scatter(df, x="gpu_utilization_pct", y="error_count", color=color, size=size,
                     hover_data=hover_cols,
                     labels={"gpu_utilization_pct": "GPU Util (%)", "error_count": "Error Count"},
                     title=f"Utilization vs Error Count — GPU {gpu}", template='plotly_dark')
    fig.update_layout(height=600, hovermode='closest')
    return fig


# ---------------------------
# 3) Box / Violin by Util Range
# ---------------------------
@callback(
    Output("edc-box-violin-graph-inner", "figure"),
    Input("edc-box-violin-load", "n_clicks"),
    State("edc-box-violin-gpu-dropdown", "value"),
    State("edc-box-violin-time-bucket", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def box_violin_cb(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    start_iso, end_iso = _make_range(s_date, s_time, e_date, e_time)
    if not start_iso or not end_iso:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "1s"}

    # Use the new backend function
    df, _ = load_data("compute_gpu_edc_box_violin", table_name, selected, start_iso, end_iso)
    
    if df is None or df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data for Box/Violin"})
    
    # Check for util_bucket column
    util_bucket_col = None
    for c in ['util_bucket', 'UTIL_BUCKET', 'util_bucket_label']:
        if c in df.columns:
            util_bucket_col = c
            break
    
    ok, err = _ensure_cols(df, [util_bucket_col, "error_count"] if util_bucket_col else ["error_count"])
    if not ok:
        msg = "⚠️ This visualization expects a 'util_bucket' column and 'error_count'."
        return go.Figure(layout={"template": "plotly_dark", "title": msg})

    fig = make_subplots(rows=1, cols=2, subplot_titles=("Box Plot of Error Count", "Violin Plot of Error Count"))
    buckets = sorted(df[util_bucket_col].unique())
    
    for b in buckets:
        part = df[df[util_bucket_col] == b]
        fig.add_trace(go.Box(y=part['error_count'], name=str(b), boxmean='sd', showlegend=False), row=1, col=1)
        fig.add_trace(go.Violin(y=part['error_count'], name=str(b), box_visible=True, meanline_visible=True, showlegend=False), row=1, col=2)

    fig.update_layout(title=f"Error Count Distribution by Util Bucket — GPU {gpu}", template='plotly_dark', height=500)
    return fig


# ---------------------------
# 4) Heatmap: Util vs Warp (Errors)
# ---------------------------
@callback(
    Output("edc-heatmap-graph-inner", "figure"),
    Input("edc-heatmap-load", "n_clicks"),
    State("edc-heatmap-gpu-dropdown", "value"),
    State("edc-heatmap-time-bucket", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def heatmap_cb(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    start_iso, end_iso = _make_range(s_date, s_time, e_date, e_time)
    if not start_iso or not end_iso:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "1s"}

    # Use the new backend function
    df, _ = load_data("compute_gpu_edc_heatmap", table_name, selected, start_iso, end_iso)
    
    if df is None or df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data for Heatmap"})

    # Expected precomputed grid columns
    candidates = [
        ("util_bin", "warp_bin", "value"),
        ("x_bin", "y_bin", "value"),
        ("util_bucket", "warp_bucket", "avg_error")
    ]
    found = None
    for xcol, ycol, valcol in candidates:
        if xcol in df.columns and ycol in df.columns and valcol in df.columns:
            found = (xcol, ycol, valcol)
            break

    if not found:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ Heatmap DF must include pre-binned columns (util_bin, warp_bin, value)"})

    xcol, ycol, valcol = found
    pivot = df.pivot(index=ycol, columns=xcol, values=valcol)
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot.values, 
        x=pivot.columns.astype(str), 
        y=pivot.index.astype(str), 
        colorscale='Hot',
        colorbar=dict(title="Avg Errors")
    ))
    fig.update_layout(
        title=f"Heatmap: Util vs Warp Efficiency (Error Rate) — GPU {gpu}", 
        template='plotly_dark', 
        height=600,
        xaxis_title="GPU Utilization Bin",
        yaxis_title="Warp Efficiency Bin"
    )
    return fig


# ---------------------------
# 5) Correlation Matrix
# ---------------------------
@callback(
    Output("edc-correlation-graph-inner", "figure"),
    Input("edc-correlation-load", "n_clicks"),
    State("edc-correlation-gpu-dropdown", "value"),
    State("edc-correlation-time-bucket", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def correlation_cb(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    start_iso, end_iso = _make_range(s_date, s_time, e_date, e_time)
    if not start_iso or not end_iso:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "1s"}

    # Use the new backend function
    df, _ = load_data("compute_gpu_edc_correlation", table_name, selected, start_iso, end_iso)
    
    if df is None or df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data for Correlation"})

    # Pick numeric columns present
    numeric_candidates = ['error_count', 'error_severity', 'gpu_utilization_pct', 'WARP_EXECUTION_EFFICIENCY_PCT']
    present = [c for c in numeric_candidates if c in df.columns]
    
    if len(present) < 2:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ Need at least two numeric columns for correlation"})
    
    corr_df = df[present].corr().round(3)
    
    fig = go.Figure(data=go.Heatmap(
        z=corr_df.values, 
        x=corr_df.columns, 
        y=corr_df.index, 
        colorscale='RdBu', 
        zmid=0,
        text=corr_df.values, 
        texttemplate='%{text}',
        colorbar=dict(title="Correlation")
    ))
    fig.update_layout(title=f"Correlation Matrix — GPU {gpu}", template='plotly_dark', height=500)
    return fig

# ---------------------------
# 6) Event Timeline — windowed
# ---------------------------
@callback(
    Output("edc-timeline-graph-inner", "figure"),
    Input("edc-timeline-load", "n_clicks"),
    Input("edc-timeline-graph-inner", "relayoutData"),
    State("edc-timeline-gpu-dropdown", "value"),
    State("edc-timeline-time-bucket", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def timeline_cb(n, relayoutData, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    
    ctx = dash.callback_context
    if not ctx.triggered:
        raise PreventUpdate
        
    triggered_id = ctx.triggered[0]["prop_id"].split(".")[0]

    start_iso, end_iso = None, None

    # --- לוגיקת קביעת טווח הזמן ---
    
    # 1. 🔍 טיפול בזום/פן
    if triggered_id == "edc-timeline-graph-inner":
        if not relayoutData:
            raise PreventUpdate
        
        # בודק ויוצר טווח ISO באמצעות format_plotly_time
        if 'xaxis.range[0]' in relayoutData and 'xaxis.range[1]' in relayoutData:
            start_iso = format_plotly_time(relayoutData['xaxis.range[0]'])
            end_iso = format_plotly_time(relayoutData['xaxis.range[1]'])
        else:
            raise PreventUpdate

    # 2. 🖱️ טיפול בלחיצה על כפתור LOAD
    elif triggered_id == "edc-timeline-load":
        
        # בדיקה חזקה לקלטים חיוניים
        if not n or gpu is None or s_date is None or e_date is None:
             raise PreventUpdate 

        # שימוש בפונקציית העזר הקיימת
        start_iso, end_iso = _make_range(s_date, s_time, e_date, e_time)
        
    else:
        raise PreventUpdate

    # --- לוגיקת טעינת נתונים והצגה (מופעלת בכל זום/Load) ---
    
    if not start_iso or not end_iso or gpu is None:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "10s"}

    # Use the new backend function
    df, _ = load_data("compute_gpu_edc_timeline", table_name, selected, start_iso, end_iso)
    
    if df is None or df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data for Timeline"})

    # Accept common pre-aggregated names
    time_col = None
    for c in ['time_window_start', 'time', 'window_start', 'timestamp_ns']:
        if c in df.columns:
            time_col = c
            break
    
    error_col = None
    util_col = None
    for c in ['error_count_sum', 'error_count', 'errors_sum']:
        if c in df.columns:
            error_col = c
            break
    for c in ['avg_gpu_util', 'avg_gpu_utilization_pct', 'gpu_utilization_pct', 'avg_utilization']:
        if c in df.columns:
            util_col = c
            break

    if not time_col or not error_col or not util_col:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ Timeline expects: time_window_start, error_count_sum, avg_gpu_util"})

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=df[time_col], y=df[error_col], name='Error Count (per window)', opacity=0.75, marker_color='red'), 
        secondary_y=True
    )
    fig.add_trace(
        go.Scatter(x=df[time_col], y=df[util_col], name='Avg GPU Util (%)', mode='lines+markers', line=dict(color='cyan')), 
        secondary_y=False
    )

    # Highlight windows where errors are high (90th percentile)
    try:
        thr = max(1, int(df[error_col].quantile(0.90)))
    except Exception:
        thr = None

    if thr is not None:
        shapes = []
        for i, row in df.iterrows():
            if row[error_col] > thr:
                start = row[time_col]
                # לוגיקה זו לחישוב 'end' עובדת רק אם ה-DataFrame ממוין ואינו מקובץ מחדש
                end = df[time_col].iloc[i+1] if i+1 < len(df) else row[time_col]
                shapes.append({
                    'type':'rect',
                    'xref':'x',
                    'yref':'paper',
                    'x0':start,
                    'x1':end,
                    'y0':0,
                    'y1':1,
                    'fillcolor':'rgba(255,0,0,0.12)',
                    'line':{'width':0},
                    'layer':'below'
                })
        if shapes:
            fig.update_layout(shapes=shapes)

    fig.update_xaxes(title_text="Time")
    fig.update_yaxes(title_text="Avg GPU Util (%)", secondary_y=False)
    fig.update_yaxes(title_text="Error Count", secondary_y=True)
    fig.update_layout(
        title=f"Event Timeline (Windowed Aggregation) — GPU {gpu}", 
        template='plotly_dark', 
        height=600, 
        hovermode='x unified'
    )
    
    # אין צורך ב-fig.update_xaxes(range=...) כאן, מכיוון שהנתונים נטענו מחדש
    return fig