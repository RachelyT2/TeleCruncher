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

    try:
        options = get_available_options(table_name)
        available_metrics = options.get("metrics", [])
        available_gpus = options.get("gpus", [])
        available_scopes = options.get("scopes", [])

    except Exception as e:
        available_metrics = ["TEMPERATURE", "POWER", "UTILIZATION"]
        available_gpus = []
        available_scopes = ["DEVICE", "BLOCK", "THREAD"]

    return html.Div([
        html.H3(f"📡 GPU General Telemetry — Table: {table_name}",
                style={"textAlign": "center", "color": "#00d4ff"}),

        dcc.Tabs(id="telemetry-tabs", value="tab1", children=[
            dcc.Tab(label="📈 Time Series", value="tab1"),
            dcc.Tab(label="🔄 Compare GPUs", value="tab2"),
            dcc.Tab(label="📊 Statistics", value="tab3"),
            dcc.Tab(label="🔥 Heatmap", value="tab4"),
            dcc.Tab(label="📦 Distribution", value="tab5"),
            dcc.Tab(label="🎯 Multi-Metric", value="tab6"),
            dcc.Tab(label="🔬 Scope Breakdown", value="tab7"),
        ]),

        dcc.Store(id="telemetry-available-metrics", data=available_metrics),
        dcc.Store(id="telemetry-available-gpus", data=available_gpus),
        dcc.Store(id="telemetry-available-scopes", data=available_scopes),
        dcc.Store(id="telemetry-table-name", data=table_name),

        html.Div(id="telemetry-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("telemetry-tab-content", "children"),
    Input("telemetry-tabs", "value"),
    State("telemetry-available-metrics", "data"),
    State("telemetry-available-gpus", "data"),
    State("telemetry-available-scopes", "data"),
)
def render_tab(tab, metrics, gpus, scopes):
    """Render appropriate controls for each tab"""

    if tab == "tab1":
        # Tab 1: metric_filter + gpu_filter + scope_filter
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab1-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "180px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab1-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Label("Scope (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab1-scope-dropdown",
                    options=[{"label": s, "value": s} for s in scopes],
                    value=None,
                    placeholder="All scopes",
                    clearable=True,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="telemetry-tab1-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="telemetry-tab1-graph",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Select options and click Load"
                    })
                )
            )
        ])

    elif tab == "tab2":
        # Tab 2: metric_filter + scope_filter
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab2-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "180px"}
                ),
                html.Label("Scope:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab2-scope-dropdown",
                    options=[{"label": s, "value": s} for s in scopes],
                    value="THREAD" if "THREAD" in scopes else (scopes[0] if scopes else None),
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="telemetry-tab2-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(dcc.Graph(id="telemetry-tab2-graph"))
        ])

    elif tab == "tab3":
        # Tab 3: metric_filter + gpu_filter
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab3-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "180px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab3-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="telemetry-tab3-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="telemetry-tab3-content"))
        ])

    elif tab == "tab4":
        # Tab 4: metric_filter only
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab4-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "180px"}
                ),
                html.Button("Load", id="telemetry-tab4-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(dcc.Graph(id="telemetry-tab4-graph"))
        ])

    elif tab == "tab5":
        # Tab 5: metric_filter + gpu_filter
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab5-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "180px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab5-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="telemetry-tab5-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(dcc.Graph(id="telemetry-tab5-graph"))
        ])

    elif tab == "tab6":
        # Tab 6: metric_filter + gpu_filter
        return html.Div([
            html.Div([
                html.Label("Scope:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab6-scope-dropdown",
                    options=[{"label": s, "value": s} for s in scopes],
                    value=scopes[0] if scopes else None,
                    clearable=False,
                    style={"width": "180px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab6-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="telemetry-tab6-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(dcc.Graph(id="telemetry-tab6-graph"))
        ])

    elif tab == "tab7":
        # Tab 7: metric_filter + gpu_filter
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab7-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    clearable=False,
                    style={"width": "180px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="telemetry-tab7-gpu-dropdown",
                    options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="telemetry-tab7-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(dcc.Graph(id="telemetry-tab7-graph"))
        ])

    return html.Div("Select a tab")

def format_plotly_time(time_str):
    """Convert various time formats to ISO format"""
    try:
        dt = datetime.strptime(time_str.split('.')[0], '%Y-%m-%d %H:%M:%S')
    except ValueError:
        try:
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
        except Exception:
            return time_str
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')


@callback(
    Output("telemetry-tab1-graph", "figure"),
    Input("telemetry-tab1-load", "n_clicks"),
    Input("telemetry-tab1-graph", "relayoutData"),
    State("telemetry-tab1-metric-dropdown", "value"),
    State("telemetry-tab1-gpu-dropdown", "value"),
    State("telemetry-tab1-scope-dropdown", "value"),
    State("telemetry-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab1(load_clicks, relayout_data, metric, gpu, scope, table_name, s_date, s_time, e_date, e_time):
    ctx = callback_context.triggered_id
    if not ctx:
        raise PreventUpdate

    start_iso, end_iso = None, None

    if ctx == "telemetry-tab1-graph":
        if not relayout_data:
            raise PreventUpdate
        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            raise PreventUpdate

    elif ctx == "telemetry-tab1-load":
        if not load_clicks or not metric:
            raise PreventUpdate
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        raise PreventUpdate

    if not start_iso or not end_iso or not metric:
        raise PreventUpdate

    selected = {"metric_id": metric}
    if gpu is not None:
        selected["gpu_index"] = int(gpu)
    if scope:
        selected["scope"] = scope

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

    if 'gpu_index' in df.columns and gpu is None:
        for gpu_idx in sorted(df['gpu_index'].unique()):
            gpu_df = df[df['gpu_index'] == gpu_idx]
            fig.add_trace(go.Scatter(
                x=gpu_df['time'], y=gpu_df['value'],
                mode='lines+markers',
                name=f"GPU {int(gpu_idx)}",
                line=dict(width=2),
                marker=dict(size=4)
            ))
    else:
        fig.add_trace(go.Scatter(
            x=df['time'], y=df['value'],
            mode='lines+markers',
            name=metric,
            line=dict(color='#00d4ff', width=2),
            marker=dict(size=4)
        ))

    gpu_label = f"GPU {gpu}" if gpu is not None else "All GPUs"
    scope_label = f" | Scope: {scope}" if scope else ""

    fig.update_layout(
        title=f"{metric} Over Time — {gpu_label}{scope_label}<br><i>(Data source: {table_used})</i>",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title="Value"
    )

    return fig


@callback(
    Output("telemetry-tab2-graph", "figure"),
    Input("telemetry-tab2-load", "n_clicks"),
    State("telemetry-tab2-metric-dropdown", "value"),
    State("telemetry-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab2(n, metric, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric:
        raise PreventUpdate

    selected = {"metric_id": metric}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab2_compare_gpus", table_name, selected, start_iso, end_iso)

    if df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data found."})

    df.columns = df.columns.str.lower()

    fig = go.Figure()
    colors = pc.qualitative.Plotly

    for i, gpu_idx in enumerate(sorted(df['gpu_index'].unique())):
        gpu_df = df[df['gpu_index'] == gpu_idx]
        fig.add_trace(go.Scatter(
            x=gpu_df['time'], y=gpu_df['value'],
            mode='lines',
            name=f"GPU {int(gpu_idx)}",
            line=dict(color=colors[i % len(colors)], width=2)
        ))

    fig.update_layout(
        title=f"Compare {metric} Across All GPUs",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title="Value"
    )
    return fig


@callback(
    Output("telemetry-tab3-content", "children"),
    Input("telemetry-tab3-load", "n_clicks"),
    State("telemetry-tab3-metric-dropdown", "value"),
    State("telemetry-tab3-gpu-dropdown", "value"),
    State("telemetry-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab3(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric:
        raise PreventUpdate

    selected = {"metric_id": metric}
    if gpu is not None:
        selected["gpu_index"] = int(gpu)

    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab3_statistics", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")

    df.columns = df.columns.str.lower()

    fig = go.Figure(data=[go.Table(
        header=dict(
            values=['GPU', 'Metric', 'Avg', 'Min', 'Max', 'StdDev', 'Samples'],
            fill_color='#1e3a5f',
            align='left',
            font=dict(color='white', size=12)
        ),
        cells=dict(
            values=[
                df['gpu_index'],
                df['metric_id'],
                df['avg_value'].round(2),
                df['min_value'].round(2),
                df['max_value'].round(2),
                df['stddev_value'].round(2),
                df['sample_count']
            ],
            fill_color='#0a1929',
            align='left',
            font=dict(color='white', size=11)
        )
    )])

    fig.update_layout(
        title=f"Statistical Summary — {metric}",
        template='plotly_dark',
        height=400
    )

    return dcc.Graph(figure=fig)


@callback(
    Output("telemetry-tab4-graph", "figure"),
    Input("telemetry-tab4-load", "n_clicks"),
    State("telemetry-tab4-metric-dropdown", "value"),
    State("telemetry-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab4(n, metric, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric:
        raise PreventUpdate

    selected = {"metric_id": metric}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab4_heatmap", table_name, selected, start_iso, end_iso)

    if df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data found."})

    df.columns = df.columns.str.lower()

    pivot_df = df.pivot_table(
        index='gpu_index',
        columns='time',
        values='value',
        aggfunc='mean'
    )

    fig = go.Figure(data=go.Heatmap(
        z=pivot_df.values,
        x=[str(col) for col in pivot_df.columns],
        y=[f"GPU {int(idx)}" for idx in pivot_df.index],
        colorscale='Viridis',
        colorbar=dict(title="Value")
    ))

    fig.update_layout(
        title=f"{metric} Heatmap — GPU vs Time",
        template='plotly_dark',
        height=600,
        xaxis_title="Time",
        yaxis_title="GPU"
    )
    return fig


@callback(
    Output("telemetry-tab5-graph", "figure"),
    Input("telemetry-tab5-load", "n_clicks"),
    State("telemetry-tab5-metric-dropdown", "value"),
    State("telemetry-tab5-gpu-dropdown", "value"),
    State("telemetry-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab5(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric or gpu is None:
        raise PreventUpdate

    selected = {"metric_id": metric, "gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab5_distribution", table_name, selected, start_iso, end_iso)

    if df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data found."})

    df.columns = df.columns.str.lower()

    fig = px.box(
        df, y='metric_value', points='outliers',
        title=f"{metric} Distribution — GPU {gpu}",
        template='plotly_dark'
    )
    fig.update_layout(height=600, yaxis_title=metric)
    return fig


@callback(
    Output("telemetry-tab6-graph", "figure"),
    Input("telemetry-tab6-load", "n_clicks"),
    State("telemetry-tab6-gpu-dropdown", "value"),
    State("telemetry-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab6(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate

    selected = {"gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab6_multimetric", table_name, selected, start_iso, end_iso)

    if df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data found."})

    df.columns = df.columns.str.lower()

    fig = go.Figure()
    colors = pc.qualitative.Plotly

    for i, metric_id in enumerate(sorted(df['metric_id'].unique())):
        metric_df = df[df['metric_id'] == metric_id]
        fig.add_trace(go.Scatter(
            x=metric_df['time'], y=metric_df['value'],
            mode='lines',
            name=f"{metric_id}",
            line=dict(color=colors[i % len(colors)], width=2),
            yaxis=f'y{i+1}' if i > 0 else 'y'
        ))

    fig.update_layout(
        title=f"Multiple Metrics — GPU {gpu}",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time"
    )
    return fig


@callback(
    Output("telemetry-tab7-graph", "figure"),
    Input("telemetry-tab7-load", "n_clicks"),
    State("telemetry-tab7-metric-dropdown", "value"),
    State("telemetry-tab7-gpu-dropdown", "value"),
    State("telemetry-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab7(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric or gpu is None:
        raise PreventUpdate

    selected = {"metric_id": metric, "gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab7_scope_breakdown", table_name, selected, start_iso, end_iso)

    if df.empty:
        return go.Figure(layout={"template": "plotly_dark", "title": "⚠️ No data found."})

    df.columns = df.columns.str.lower()

    fig = go.Figure()
    colors = {'device': '#00d4ff', 'block': '#44ff44', 'thread': '#ff4444'}

    for scope in sorted(df['scope'].unique()):
        scope_df = df[df['scope'] == scope]
        fig.add_trace(go.Scatter(
            x=scope_df['time'], y=scope_df['value'],
            mode='lines+markers',
            name=scope.upper(),
            line=dict(color=colors.get(scope.lower(), '#ffffff'), width=2),
            marker=dict(size=4)
        ))

    fig.update_layout(
        title=f"{metric} by Scope — GPU {gpu}",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title="Value"
    )
    return fig
