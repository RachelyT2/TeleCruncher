"""
GPU Cache Efficiency Dashboard Module
Renders cache telemetry and compute efficiency visualizations
Place this file in: telemetry_dashboard/frontend_dash/dashboards/gpu_cache_efficiency.py
"""

import pandas as pd
import dash
from dash import dcc, html, Input, Output, State, callback
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash.exceptions import PreventUpdate
from datetime import datetime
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
            dcc.Loading(
                html.Div([
                    dcc.Graph(
                    id="efficiency-dual-graph-inner",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )   
                ], id="efficiency-dual-graph")         
            )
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
            dcc.Loading(
                html.Div([
                    dcc.Graph(
                    id="efficiency-anomalies-graph-inner",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )   
                ], id="efficiency-anomalies-graph")
            )
        ])
    
    return html.Div("Select a tab")

def format_plotly_time(time_str):
    try:
        dt = datetime.strptime(time_str.split('.')[0], '%Y-%m-%d %H:%M:%S')
    except ValueError:
        try:
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
        except Exception:
            return time_str

    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')


# TAB 1: Dual Axis + Zoom support
@callback(
    Output("efficiency-dual-graph", "children"),
    Input("efficiency-dual-load", "n_clicks"),
    Input("efficiency-dual-graph-inner", "relayoutData"),
    State("efficiency-dual-gpu-dropdown", "value"),
    State("efficiency-dual-time-bucket", "value"),
    State("efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_dual(load_clicks, relayoutData, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    ctx = dash.callback_context
    if not ctx.triggered:
        raise PreventUpdate
        
    triggered_id = ctx.triggered[0]["prop_id"].split(".")[0]

    start_iso, end_iso = None, None
    
    # 1. zoom /pan handling
    if triggered_id == "efficiency-dual-graph-inner":
        if not relayoutData:
            raise PreventUpdate
        
        # check for xaxis range
        if 'xaxis.range[0]' in relayoutData and 'xaxis.range[1]' in relayoutData:
            start_iso = format_plotly_time(relayoutData['xaxis.range[0]'])
            end_iso = format_plotly_time(relayoutData['xaxis.range[1]'])
        else:
            raise PreventUpdate 

    # 2.fire on LOAD button
    elif triggered_id == "efficiency-dual-load":
        if not load_clicks:
             raise PreventUpdate

        if gpu is None or s_date is None or e_date is None:
             error_message = []
             if gpu is None: error_message.append("GPU Index")
             if s_date is None or e_date is None: error_message.append("Start/End Date")
             
             return html.Div(
                 f"🛑 Missing required parameters: {', '.join(error_message)}. Please select values.", 
                 style={'color': '#ff4444', 'padding': '20px'}
             )
            
        # create normal time range
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        # If triggered by another Input (not defined as Input here), or if something is missing
        raise PreventUpdate

    # --- Data loading and display logic (triggered on any zoom/Load) ---

    if start_iso is None or end_iso is None or gpu is None:
        raise PreventUpdate 

    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "1s"}
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    
    df, table_used = load_data("compute_cache_timebucketed", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for dual-axis chart.", style={'padding': '20px'})
            
    df.columns = df.columns.str.lower()
    
    y1 = df.get("l1_hit_ratio", df.get("l1_hit_rate", []))
    y2 = df.get("gpu_utilization_pct", df.get("gpu_utilization", []))

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=df["time_bucket"], y=y1, name="L1 Hit Ratio",
                             mode="lines+markers", line=dict(color="#00d4ff", width=2)),
                  secondary_y=False)
    fig.add_trace(go.Scatter(x=df["time_bucket"], y=y2, name="GPU Utilization (%)",
                             mode="lines", line=dict(color="#ff6b6b", width=2)),
                  secondary_y=True)

    fig.update_layout(title_text=f"L1 Hit Ratio ↔ GPU Utilization — GPU {gpu}<br><i>(Data source: {table_used})</i>",
                      hovermode="x unified", template="plotly_dark", height=600)

    # Return the graph with ID allowing future zoom/pan capture
    return dcc.Graph(id="efficiency-dual-graph-inner", figure=fig, config={"scrollZoom": True})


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


# TAB 3: Anomalies + Zoom support
@callback(
    Output("efficiency-anomalies-graph", "children"),
    Input("efficiency-anomalies-load", "n_clicks"),
    Input("efficiency-anomalies-graph-inner", "relayoutData"), # capture zoom/pan
    State("efficiency-anomalies-gpu-dropdown", "value"),
    State("efficiency-anomalies-time-bucket", "value"),
    State("efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_anomalies(load_clicks, relayoutData, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    ctx = dash.callback_context
    if not ctx.triggered:
        raise PreventUpdate
        
    triggered_id = ctx.triggered[0]["prop_id"].split(".")[0]

    start_iso, end_iso = None, None
    
    # 1. zoom /pan handling
    if triggered_id == "efficiency-anomalies-graph-inner":
        if not relayoutData:
            raise PreventUpdate
        
        if 'xaxis.range[0]' in relayoutData and 'xaxis.range[1]' in relayoutData:
            # Use format_plotly_time to create new ISO range
            start_iso = format_plotly_time(relayoutData['xaxis.range[0]'])
            end_iso = format_plotly_time(relayoutData['xaxis.range[1]'])
        else:
            raise PreventUpdate

    # 2.fire on LOAD button
    elif triggered_id == "efficiency-anomalies-load":
        if not load_clicks:
             raise PreventUpdate
        
        if gpu is None or s_date is None or e_date is None:
             error_message = []
             if gpu is None: error_message.append("GPU Index")
             if s_date is None or e_date is None: error_message.append("Start/End Date")
             
             return html.Div(
                 f"🛑 Missing required parameters: {', '.join(error_message)}. Please select values.", 
                 style={'color': '#ff4444', 'padding': '20px'}
             )
            
        # create normal time range
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        # If an irrelevant input was triggered
        raise PreventUpdate

    # --- Data Loading Logic (Triggered on every zoom/load) ---

    if start_iso is None or end_iso is None or gpu is None:
        raise PreventUpdate 

    selected = {"gpu_index": int(gpu), "time_bucket": time_bucket or "1s"}
    base_table = table_name.replace("_v1", "").replace("_agg", "")

    # Load data for the exact time range
    df, _ = load_data("compute_anomalies", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for anomalies chart.", style={'padding': '20px'})
        
    df.columns = df.columns.str.lower()
    df["time_bucket"] = pd.to_datetime(df["time_bucket"], errors="coerce")

    # --- Create the graph ---

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=df["time_bucket"], y=df["l1_miss_ratio"],
                             name="L1 Miss Ratio", mode="lines", line=dict(color="#ffa500", width=2)),
                  secondary_y=False)
    fig.add_trace(go.Scatter(x=df["time_bucket"], y=df["gpu_utilization_pct"],
                             name="GPU Utilization (%)", mode="lines", line=dict(color="#00d4ff", width=2)),
                  secondary_y=True)

    if "anomaly" in df.columns:
        anomalies = df[df["anomaly"] == True]
        if not anomalies.empty:
            fig.add_trace(go.Scatter(x=anomalies["time_bucket"], y=anomalies["l1_miss_ratio"],
                                     mode="markers", marker=dict(size=12, symbol="x", color="red",
                                                                 line=dict(width=2)), name="L1 Miss Spike"),
                          secondary_y=False)
            fig.add_trace(go.Scatter(x=anomalies["time_bucket"], y=anomalies["gpu_utilization_pct"],
                                     mode="markers", marker=dict(size=12, symbol="diamond", color="yellow",
                                                                 line=dict(width=2, color="orange")),
                                     name="Util Drop"), secondary_y=True)

    fig.update_layout(title_text=f"Anomalies Detection — GPU {gpu}",
                      template="plotly_dark", height=600, hovermode="x unified")
    fig.update_xaxes(title_text="Time")
    fig.update_yaxes(title_text="L1 Miss Ratio", secondary_y=False)
    fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)

    # Return the graph with an ID that allows future zooming
    return dcc.Graph(id="efficiency-anomalies-graph-inner", figure=fig, config={"scrollZoom": True})