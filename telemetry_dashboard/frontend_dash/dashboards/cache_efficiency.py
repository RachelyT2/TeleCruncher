"""
GPU Cache Efficiency Dashboard Module
Renders cache telemetry and compute efficiency visualizations
Place this file in: telemetry_dashboard/frontend_dash/dashboards/gpu_cache_efficiency.py
"""

import pandas as pd
from dash import dcc, html, Input, Output, State, callback
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash.exceptions import PreventUpdate
from utils.data_loader import load_data, get_available_options


def render(ctx):
    """
    Main render function called by app.py
    ctx contains: {"table": table_name, "table_name": display_name}
    """
    table_name = ctx.get("table")
    
    # Fetch available options from backend
    try:
        options = get_available_options(table_name)
        available_gpus = options.get("gpus", [])
        
        print(f"📋 Cache Efficiency Dashboard loaded with:")
        print(f"  - GPUs: {available_gpus}")
    except Exception as e:
        print(f"⚠️ Failed to load options: {e}")
        available_gpus = []
    
    return html.Div([
        html.H2("Cache Hits/Misses ↔ Compute Efficiency", style={"textAlign": "center"}),
        
        dcc.Tabs(id="efficiency-tabs", value="dual", children=[
            dcc.Tab(label="Dual-axis: Hit Ratio vs Utilization", value="dual"),
            dcc.Tab(label="Scatter: Hit Ratio vs Warp Efficiency", value="scatter"),
            dcc.Tab(label="Anomalies (L1 miss spikes / Util drop)", value="anomalies"),
        ]),
        
        dcc.Store(id="efficiency-available-gpus", data=available_gpus),
        dcc.Store(id="efficiency-table-name", data=table_name),
        html.Div(id="efficiency-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("efficiency-tab-content", "children"),
    Input("efficiency-tabs", "value"),
    State("efficiency-available-gpus", "data")
)
def render_tab(tab, gpus):
    """Render appropriate controls for each tab - THIS MUST RUN ON INITIAL LOAD"""
    
    print(f"🔧 render_tab called with tab={tab}, gpus={gpus}")
    
    if tab == "dual":
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="efficiency-dual-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Label("Time Bucket:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Input(
                    id="efficiency-dual-time-bucket",
                    value="1s",
                    type="text",
                    style={"width": "100px"}
                ),
                html.Button("Load", id="efficiency-dual-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="efficiency-dual-graph"))
        ])
    
    elif tab == "scatter":
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="efficiency-scatter-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Label("Time Bucket:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Input(
                    id="efficiency-scatter-time-bucket",
                    value="1s",
                    type="text",
                    style={"width": "100px"}
                ),
                html.Button("Load", id="efficiency-scatter-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="efficiency-scatter-graph"))
        ])
    
    elif tab == "anomalies":
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="efficiency-anomalies-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Label("Time Bucket:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Input(
                    id="efficiency-anomalies-time-bucket",
                    value="1s",
                    type="text",
                    style={"width": "100px"}
                ),
                html.Button("Load", id="efficiency-anomalies-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="efficiency-anomalies-graph"))
        ])
    
    return html.Div("Select a tab")


# TAB 1: Dual Axis
@callback(
    Output("efficiency-dual-graph", "children"),
    Input("efficiency-dual-load", "n_clicks"),
    State("efficiency-dual-gpu-dropdown", "value"),
    State("efficiency-dual-time-bucket", "value"),
    State("efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_dual(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_dual called: n={n}, gpu={gpu}, time_bucket={time_bucket}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_cache_timebucketed", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for dual-axis chart.")
    
    df.columns = df.columns.str.lower()
    # df['time'] = pd.to_datetime(df['time'], errors='coerce')
    
    y1 = df.get('l1_hit_ratio', df.get('l1_hit_rate', []))
    y2 = df.get('gpu_utilization_pct', df.get('gpu_utilization', []))
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'], y=y1,
            name='L1 Hit Ratio',
            mode='lines+markers',
            line=dict(color='#00d4ff', width=2)
        ),
        secondary_y=False
    )
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'], y=y2,
            name='GPU Utilization (%)',
            mode='lines',
            line=dict(color='#ff6b6b', width=2)
        ),
        secondary_y=True
    )
    
    fig.update_xaxes(title_text="Time")
    fig.update_yaxes(title_text="L1 Hit Ratio (0-1)", secondary_y=False)
    fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)
    fig.update_layout(
        title_text=f"L1 Hit Ratio ↔ GPU Utilization — GPU {gpu}",
        hovermode='x unified',
        template='plotly_dark',
        height=600
    )
    
    return dcc.Graph(figure=fig)


# TAB 2: Scatter
@callback(
    Output("efficiency-scatter-graph", "children"),
    Input("efficiency-scatter-load", "n_clicks"),
    State("efficiency-scatter-gpu-dropdown", "value"),
    State("efficiency-scatter-time-bucket", "value"),
    State("efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_scatter(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_scatter called: n={n}, gpu={gpu}, time_bucket={time_bucket}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_cache_scatter", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for scatter plot.")
    
    df.columns = df.columns.str.lower()
    
    if 'time_bucket' in df.columns:
        df['ts_numeric'] = pd.to_datetime(df['time_bucket']).astype('int64') // 10**9
    
    fig = px.scatter(
        df,
        x='l1_hit_ratio',
        y='warp_execution_efficiency_pct',
        color='ts_numeric',
        labels={
            'l1_hit_ratio': 'L1 Hit Ratio',
            'warp_execution_efficiency_pct': 'Warp Execution Efficiency (%)',
            'ts_numeric': 'Time'
        },
        title=f"Hit Ratio vs Warp Efficiency — GPU {gpu}",
        hover_data=['time_bucket'],
        template='plotly_dark'
    )
    fig.update_layout(height=600)
    fig.update_traces(marker=dict(size=8, line=dict(width=0.5, color='white')))
    
    return dcc.Graph(figure=fig)


# TAB 3: Anomalies
@callback(
    Output("efficiency-anomalies-graph", "children"),
    Input("efficiency-anomalies-load", "n_clicks"),
    State("efficiency-anomalies-gpu-dropdown", "value"),
    State("efficiency-anomalies-time-bucket", "value"),
    State("efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_anomalies(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_anomalies called: n={n}, gpu={gpu}, time_bucket={time_bucket}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_anomalies", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for anomalies chart.")
    
    df.columns = df.columns.str.lower()
    df['time_bucket'] = pd.to_datetime(df['time_bucket'], errors='coerce')
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'], y=df['l1_miss_ratio'],
            name='L1 Miss Ratio',
            mode='lines',
            line=dict(color='#ffa500', width=2)
        ),
        secondary_y=False
    )
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'], y=df['gpu_utilization_pct'],
            name='GPU Utilization (%)',
            mode='lines',
            line=dict(color='#00d4ff', width=2)
        ),
        secondary_y=True
    )
    
    # Add anomaly markers if detected
    if 'anomaly' in df.columns:
        anomalies = df[df['anomaly'] == True]
        if not anomalies.empty:
            fig.add_trace(
                go.Scatter(
                    x=anomalies['time_bucket'], y=anomalies['l1_miss_ratio'],
                    mode='markers',
                    marker=dict(size=12, symbol='x', color='red', line=dict(width=2)),
                    name='L1 Miss Spike'
                ),
                secondary_y=False
            )
            fig.add_trace(
                go.Scatter(
                    x=anomalies['time_bucket'], y=anomalies['gpu_utilization_pct'],
                    mode='markers',
                    marker=dict(size=12, symbol='diamond', color='yellow', line=dict(width=2, color='orange')),
                    name='Util Drop'
                ),
                secondary_y=True
            )
    
    fig.update_layout(
        title_text=f"Anomalies Detection — GPU {gpu}",
        template='plotly_dark',
        height=600,
        hovermode='x unified'
    )
    fig.update_xaxes(title_text="Time")
    fig.update_yaxes(title_text="L1 Miss Ratio", secondary_y=False)
    fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)
    
    return dcc.Graph(figure=fig)