import pandas as pd
from dash import dcc, html, Input, Output, State, callback, callback_context
import plotly.express as px
import plotly.graph_objects as go
import plotly.colors as pc
from dash.exceptions import PreventUpdate
from utils.data_loader import load_data, get_available_options
from datetime import datetime


def render(ctx):
    """
    Main render function called by app.py
    ctx contains: {"table": table_name}
    """
    table_name = ctx.get("table")
    
    # Fetch available options from backend
    try:
        options = get_available_options(table_name)
        available_metrics = options.get("metrics", [])
        available_gpus = options.get("gpus", [])
        available_devices = options.get("devices", [])
        
        print(f"📊 Compute Efficiency Dashboard loaded with:")
        print(f"  - Metrics: {available_metrics}")
        print(f"  - GPUs: {available_gpus}")
        print(f"  - Devices: {available_devices}")
    except Exception as e:
        print(f"⚠️ Failed to load options: {e}")
        available_metrics = ["GPU_UTILIZATION_PCT", "SM_OCCUPANCY_PCT", "WARP_EXECUTION_EFFICIENCY_PCT", "SM_CLOCK_MHZ"]
        available_gpus = []
        available_devices = []
    
    return html.Div([
        html.H3(f"⚡ GPU Compute Efficiency Dashboard — Table: {table_name}", 
                style={"textAlign": "center", "color": "#00d4ff"}),
        
        dcc.Tabs(id="compute-tabs", value="tab1", children=[
            dcc.Tab(label="📈 Time Series", value="tab1"),
            dcc.Tab(label="🎯 Efficiency Overview", value="tab2"),
            dcc.Tab(label="🔥 Utilization Heatmap", value="tab3"),
            dcc.Tab(label="📊 Multi-Metric Comparison", value="tab4"),
            dcc.Tab(label="⚡ Clock & Performance", value="tab5"),
            dcc.Tab(label="🎨 Efficiency Radar", value="tab6"),
            dcc.Tab(label="📦 Distribution Analysis", value="tab7"),
        ]),
        
        dcc.Store(id="compute-available-metrics", data=available_metrics),
        dcc.Store(id="compute-available-gpus", data=available_gpus),
        dcc.Store(id="compute-available-devices", data=available_devices),
        dcc.Store(id="compute-table-name", data=table_name),
        
        html.Div(id="compute-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("compute-tab-content", "children"),
    Input("compute-tabs", "value"),
    State("compute-available-metrics", "data"),
    State("compute-available-gpus", "data"),
    State("compute-available-devices", "data"),
)
def render_tab(tab, metrics, gpus, devices):
    """Render appropriate controls for each tab"""
    
    if tab == "tab1":  # Time Series
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab1-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    style={"width": "120px"}
                ),
                html.Label("Metric:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab1-metric-dropdown",
                    options=[{"label": m.replace("_", " "), "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    style={"width": "250px"}
                ),
                html.Label("Device (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab1-device-dropdown",
                    options=[{"label": d, "value": d} for d in devices],
                    value=None,
                    placeholder="All devices",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="compute-tab1-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="compute-tab1-timeseries-graph",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )
            )
        ])
    
    elif tab == "tab2":  # Efficiency Overview
        return html.Div([
            html.Div([
                html.Label("GPU Index (Optional):", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab2-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=None,
                    placeholder="All GPUs",
                    style={"width": "150px"}
                ),
                html.Label("Device (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab2-device-dropdown",
                    options=[{"label": d, "value": d} for d in devices],
                    value=None,
                    placeholder="All devices",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="compute-tab2-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="compute-tab2-graph"))
        ])
    
    elif tab == "tab3":  # Heatmap
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab3-metric-dropdown",
                    options=[{"label": m.replace("_", " "), "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "250px"}
                ),
                html.Button("Load", id="compute-tab3-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="compute-tab3-graph"))
        ])
    
    elif tab == "tab4":  # Multi-Metric Comparison
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab4-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Label("Device (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab4-device-dropdown",
                    options=[{"label": d, "value": d} for d in devices],
                    value=None,
                    placeholder="All devices",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="compute-tab4-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="compute-tab4-graph"))
        ])
    
    elif tab == "tab5":  # Clock & Performance
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab5-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Label("Device (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab5-device-dropdown",
                    options=[{"label": d, "value": d} for d in devices],
                    value=None,
                    placeholder="All devices",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="compute-tab5-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="compute-tab5-timeseries-graph",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )
            )
        ])
    
    elif tab == "tab6":  # Radar
        return html.Div([
            html.Div([
                html.Label("Device (Optional):", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab6-device-dropdown",
                    options=[{"label": d, "value": d} for d in devices],
                    value=None,
                    placeholder="All devices",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="compute-tab6-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="compute-tab6-graph"))
        ])
    
    elif tab == "tab7":  # Distribution
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab7-metric-dropdown",
                    options=[{"label": m.replace("_", " "), "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "250px"}
                ),
                html.Label("GPU Index (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="compute-tab7-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=None,
                    placeholder="All GPUs",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="compute-tab7-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="compute-tab7-graph"))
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


# TAB 1: Time Series
@callback(
    Output("compute-tab1-timeseries-graph", "figure"),
    Input("compute-tab1-load", "n_clicks"),
    Input("compute-tab1-timeseries-graph", "relayoutData"),
    State("compute-tab1-gpu-dropdown", "value"),
    State("compute-tab1-metric-dropdown", "value"),
    State("compute-tab1-device-dropdown", "value"),
    State("compute-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab1(load_clicks, relayout_data, gpu, metric, device, table_name, 
                s_date, s_time, e_date, e_time):
    ctx = callback_context.triggered_id
    if not ctx:
        raise PreventUpdate

    start_iso, end_iso = None, None

    if ctx == "compute-tab1-timeseries-graph":
        if not relayout_data:
            raise PreventUpdate
        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            raise PreventUpdate

    elif ctx == "compute-tab1-load":
        if not load_clicks or gpu is None or metric is None:
            raise PreventUpdate
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    else:
        raise PreventUpdate

    if not start_iso or not end_iso or gpu is None or metric is None:
        raise PreventUpdate

    selected = {"gpu_index": int(gpu), "metric_id": metric}
    if device:
        selected["device_id"] = device

    df, table_used = load_data("compute_tab1_timeseries", table_name, selected, start_iso, end_iso)

    if df.empty:
        fig = go.Figure()
        fig.update_layout(
            template='plotly_dark',
            title="⚠️ No data found for the selected combination.",
            xaxis={"visible": False}, yaxis={"visible": False}
        )
        return fig

    df.columns = df.columns.str.lower()
    
    fig = go.Figure()
    
    # Add trace with gradient fill
    fig.add_trace(go.Scatter(
        x=df['time'], 
        y=df['value_float'],
        mode='lines+markers',
        name=metric.replace('_', ' '),
        line=dict(color='#00d4ff', width=2),
        marker=dict(size=4, color='#00d4ff'),
        fill='tozeroy',
        fillcolor='rgba(0, 212, 255, 0.2)'
    ))

    # Add trend line
    from scipy import stats
    if len(df) > 2:
        x_numeric = pd.to_datetime(df['time']).astype(int) / 10**9
        slope, intercept, r_value, p_value, std_err = stats.linregress(x_numeric, df['value_float'])
        trend_line = slope * x_numeric + intercept
        
        fig.add_trace(go.Scatter(
            x=df['time'],
            y=trend_line,
            mode='lines',
            name='Trend',
            line=dict(color='#ff6b6b', width=2, dash='dash'),
            opacity=0.6
        ))

    title_device = f" | Device: {device}" if device else ""
    unit = "%" if "PCT" in metric else "MHz" if "CLOCK" in metric else ""
    
    fig.update_layout(
        title=f"{metric.replace('_', ' ')} Over Time — GPU {gpu}{title_device}<br><i>(Data source: {table_used})</i>",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title=f"{metric.replace('_', ' ')} ({unit})",
        yaxis=dict(rangemode='tozero')
    )
    
    return fig


# TAB 2: Efficiency Overview
@callback(
    Output("compute-tab2-graph", "children"),
    Input("compute-tab2-load", "n_clicks"),
    State("compute-tab2-gpu-dropdown", "value"),
    State("compute-tab2-device-dropdown", "value"),
    State("compute-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab2(n, gpu, device, table_name, s_date, s_time, e_date, e_time):
    if not n:
        raise PreventUpdate
    
    selected = {}
    if gpu is not None:
        selected["gpu_index"] = int(gpu)
    if device:
        selected["device_id"] = device
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab2_efficiency_overview", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Create grouped bar chart
    metrics_to_plot = ['gpu_utilization_pct', 'sm_occupancy_pct', 'warp_execution_efficiency_pct']
    df_melted = df.melt(
        id_vars=['gpu_index'], 
        value_vars=[m for m in metrics_to_plot if m in df.columns],
        var_name='Metric', 
        value_name='Value'
    )
    
    fig = px.bar(
        df_melted, 
        x='gpu_index', 
        y='Value', 
        color='Metric',
        barmode='group',
        title=f"GPU Efficiency Metrics Overview" + (f" — Device: {device}" if device else ""),
        template='plotly_dark',
        color_discrete_map={
            'gpu_utilization_pct': '#00d4ff',
            'sm_occupancy_pct': '#44ff44',
            'warp_execution_efficiency_pct': '#ff6b6b'
        }
    )
    fig.update_layout(
        height=600, 
        yaxis_title="Percentage (%)",
        xaxis_title="GPU Index",
        yaxis=dict(range=[0, 100])
    )
    return dcc.Graph(figure=fig)


# TAB 3: Utilization Heatmap
@callback(
    Output("compute-tab3-graph", "children"),
    Input("compute-tab3-load", "n_clicks"),
    State("compute-tab3-metric-dropdown", "value"),
    State("compute-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab3(n, metric, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric:
        raise PreventUpdate
    
    selected = {"metric_id": metric}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab3_heatmap", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Pivot for heatmap
    pivot_df = df.pivot_table(
        index='device_id', 
        columns='gpu_index', 
        values='avg_value',
        aggfunc='mean'
    )
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot_df.values,
        x=[f"GPU {col}" for col in pivot_df.columns],
        y=pivot_df.index.tolist(),
        colorscale='Turbo',
        text=[[f"{val:.2f}" if pd.notna(val) else "" for val in row] for row in pivot_df.values],
        texttemplate='%{text}',
        textfont={"size": 10},
        colorbar=dict(title=metric.replace('_', ' '))
    ))
    
    fig.update_layout(
        title=f"{metric.replace('_', ' ')} Heatmap — Device vs GPU",
        template='plotly_dark',
        height=600,
        xaxis_title="GPU Index",
        yaxis_title="Device ID"
    )
    return dcc.Graph(figure=fig)


# TAB 4: Multi-Metric Comparison
@callback(
    Output("compute-tab4-graph", "children"),
    Input("compute-tab4-load", "n_clicks"),
    State("compute-tab4-gpu-dropdown", "value"),
    State("compute-tab4-device-dropdown", "value"),
    State("compute-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab4(n, gpu, device, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu)}
    if device:
        selected["device_id"] = device
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab4_multi_metric", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Create subplots with secondary y-axis
    from plotly.subplots import make_subplots
    
    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=('Efficiency Metrics (%)', 'Clock Speed (MHz)'),
        vertical_spacing=0.15,
        specs=[[{"secondary_y": False}], [{"secondary_y": False}]]
    )
    
    # Top plot: efficiency metrics
    if 'gpu_utilization_pct' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['time'], y=df['gpu_utilization_pct'],
            name='GPU Utilization',
            line=dict(color='#00d4ff', width=2)
        ), row=1, col=1)
    
    if 'sm_occupancy_pct' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['time'], y=df['sm_occupancy_pct'],
            name='SM Occupancy',
            line=dict(color='#44ff44', width=2)
        ), row=1, col=1)
    
    if 'warp_execution_efficiency_pct' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['time'], y=df['warp_execution_efficiency_pct'],
            name='Warp Efficiency',
            line=dict(color='#ff6b6b', width=2)
        ), row=1, col=1)
    
    # Bottom plot: clock speed
    if 'sm_clock_mhz' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['time'], y=df['sm_clock_mhz'],
            name='SM Clock',
            line=dict(color='#ffa500', width=2),
            fill='tozeroy'
        ), row=2, col=1)
    
    title_device = f" | Device: {device}" if device else ""
    fig.update_layout(
        title=f"Multi-Metric Analysis — GPU {gpu}{title_device}",
        template='plotly_dark',
        height=800,
        hovermode='x unified'
    )
    
    fig.update_yaxes(title_text="Percentage (%)", row=1, col=1, range=[0, 100])
    fig.update_yaxes(title_text="MHz", row=2, col=1)
    
    return dcc.Graph(figure=fig)


# TAB 5: Clock & Performance
@callback(
    Output("compute-tab5-timeseries-graph", "figure"),
    Input("compute-tab5-load", "n_clicks"),
    Input("compute-tab5-timeseries-graph", "relayoutData"),
    State("compute-tab5-gpu-dropdown", "value"),
    State("compute-tab5-device-dropdown", "value"),
    State("compute-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab5(load_clicks, relayout_data, gpu, device, table_name,
                s_date, s_time, e_date, e_time):
    ctx = callback_context.triggered_id
    if not ctx:
        raise PreventUpdate

    start_iso, end_iso = None, None

    if ctx == "compute-tab5-timeseries-graph":
        if not relayout_data:
            raise PreventUpdate
        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            raise PreventUpdate

    elif ctx == "compute-tab5-load":
        if not load_clicks or gpu is None:
            raise PreventUpdate
        start_iso = f"{s_date}T{(s_time or '00:00')}:00Z"
        end_iso = f"{e_date}T{(e_time or '23:59')}:00Z"
    else:
        raise PreventUpdate

    if not start_iso or not end_iso or gpu is None:
        raise PreventUpdate

    selected = {"gpu_index": int(gpu)}
    if device:
        selected["device_id"] = device

    df, table_used = load_data("compute_tab5_clock_performance", table_name, selected, start_iso, end_iso)

    if df.empty:
        fig = go.Figure()
        fig.update_layout(
            template='plotly_dark',
            title="⚠️ No data found for the selected combination.",
            xaxis={"visible": False},
            yaxis={"visible": False}
        )
        return fig

    df.columns = df.columns.str.lower()

    fig = go.Figure()

    # Clock speed with area fill
    if 'sm_clock_mhz' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['time'], y=df['sm_clock_mhz'],
            mode='lines',
            name='SM Clock (MHz)',
            line=dict(color='#ffa500', width=2),
            fill='tozeroy',
            fillcolor='rgba(255, 165, 0, 0.3)'
        ))

    title_device = f" | Device: {device}" if device else ""
    fig.update_layout(
        title=f"Clock Speed Over Time — GPU {gpu}{title_device}<br><i>(Data source: {table_used})</i>",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title="Clock Speed (MHz)"
    )

    return fig


# TAB 6: Efficiency Radar
@callback(
    Output("compute-tab6-graph", "children"),
    Input("compute-tab6-load", "n_clicks"),
    State("compute-tab6-device-dropdown", "value"),
    State("compute-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab6(n, device, table_name, s_date, s_time, e_date, e_time):
    if not n:
        raise PreventUpdate
    
    selected = {}
    if device:
        selected["device_id"] = device
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab6_radar", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    if 'gpu_index' in df.columns:
        df = df.set_index('gpu_index')
    
    df.columns = df.columns.str.upper()
    
    all_metrics = list(df.columns)
    gpu_indices = df.index.tolist()
    
    colors = pc.qualitative.Plotly
    
    fig = go.Figure()
    for i, gpu_idx in enumerate(gpu_indices):
        values = df.loc[gpu_idx, all_metrics].tolist()
        values += values[:1]  # Close shape
        thetas = all_metrics + [all_metrics[0]]
        
        fig.add_trace(go.Scatterpolar(
            r=values, theta=thetas, name=f"GPU {gpu_idx}",
            fill='toself',
            line=dict(color=colors[i % len(colors)], width=2)
        ))
    
    title_device = f" — Device: {device}" if device else ""
    fig.update_layout(
        title=f"GPU Efficiency Radar{title_device}",
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        template='plotly_dark',
        height=600,
        showlegend=True
    )
    return dcc.Graph(figure=fig)


# TAB 7: Distribution Analysis
@callback(
    Output("compute-tab7-graph", "children"),
    Input("compute-tab7-load", "n_clicks"),
    State("compute-tab7-metric-dropdown", "value"),
    State("compute-tab7-gpu-dropdown", "value"),
    State("compute-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab7(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric:
        raise PreventUpdate
    
    selected = {"metric_id": metric}
    if gpu is not None:
        selected["gpu_index"] = int(gpu)
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab7_distribution", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Create violin plot with box plot overlay
    fig = go.Figure()
    
    for gpu_idx in df['gpu_index'].unique():
        gpu_data = df[df['gpu_index'] == gpu_idx]
        fig.add_trace(go.Violin(
            y=gpu_data['value_float'],
            x=[f"GPU {gpu_idx}"] * len(gpu_data),
            name=f"GPU {gpu_idx}",
            box_visible=True,
            meanline_visible=True
        ))
    
    unit = "%" if "PCT" in metric else "MHz" if "CLOCK" in metric else ""
    title_gpu = f" — GPU {gpu}" if gpu is not None else ""
    
    fig.update_layout(
        title=f"{metric.replace('_', ' ')} Distribution{title_gpu}",
        template='plotly_dark',
        height=600,
        yaxis_title=f"{metric.replace('_', ' ')} ({unit})",
        xaxis_title="GPU Index",
        showlegend=False
    )
    
    return dcc.Graph(figure=fig)