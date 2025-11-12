"""
GPU General Telemetry Dashboard Module (Metric ID based)
Renders visualizations using data from backend aggregations for 'gpu_telemetry_v1'
"""

import pandas as pd
from dash import dcc, html, Input, Output, State, callback, callback_context
import plotly.express as px
import plotly.graph_objects as go
import plotly.colors as pc
from dash.exceptions import PreventUpdate
from utils.data_loader import load_data, get_available_options
from datetime import datetime

# --- Helper Functions ---

def render(ctx):
    """
    Main render function called by app.py
    ctx contains: {"table": table_name}
    
    This dashboard is designed for 'gpu_telemetry_v1'
    """
    table_name = ctx.get("table", "gpu_telemetry_v1")
    
    # Fetch available options from backend
    try:
        base_table = table_name.replace("_v1", "").replace("_agg", "")
        options = get_available_options(base_table)
        available_metrics = options.get("metrics", [])
        available_gpus = options.get("gpus", [])
        available_scopes = options.get("scopes", [])
        
        print(f"📋 Dashboard loaded with:")
        print(f"  - Metrics: {available_metrics}")
        print(f"  - GPUs: {available_gpus}")
        print(f"  - Scopes: {available_scopes}")
    except Exception as e:
        print(f"⚠️ Failed to load options: {e}")
        # Provide default metrics based on schema if load fails
        available_metrics = ["TEMPERATURE", "FREQUENCY", "POWER", "UTILIZATION", "MEMORY_USAGE"]
        available_gpus = []
        available_scopes = ["DEVICE", "BLOCK", "THREAD"]
    
    return html.Div([
        html.H3(f"⚡ GPU General Telemetry — Table: {table_name}", 
                style={"textAlign": "center", "color": "#00d4ff"}),
        
        dcc.Tabs(id="gen-tabs", value="tab1", children=[
            dcc.Tab(label="📈 Time Series", value="tab1"),
            dcc.Tab(label="🎯 Top Instances", value="tab2"),
            dcc.Tab(label="🔥 Metric Heatmap", value="tab3"),
            dcc.Tab(label="📊 Distribution", value="tab4"),
            dcc.Tab(label="🎨 Scope Radar", value="tab5"),
        ]),
        
        dcc.Store(id="gen-available-metrics", data=available_metrics),
        dcc.Store(id="gen-available-gpus", data=available_gpus),
        dcc.Store(id="gen-available-scopes", data=available_scopes),
        dcc.Store(id="gen-table-name", data=table_name),
        
        html.Div(id="gen-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("gen-tab-content", "children"),
    Input("gen-tabs", "value"),
    State("gen-available-metrics", "data"),
    State("gen-available-gpus", "data"),
    State("gen-available-scopes", "data"),
)
def render_tab(tab, metrics, gpus, scopes):
    """Render appropriate controls for each tab"""
    
    default_metric = metrics[0] if metrics else None
    default_gpu = gpus[0] if gpus else None

    if tab == "tab1":  # Time Series
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab1-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=default_metric,
                    clearable=False,
                    style={"width": "200px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab1-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=default_gpu,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Label("Scope (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab1-scope-dropdown",
                    options=[{"label": s, "value": s} for s in scopes],
                    value=None, # Default to all scopes
                    placeholder="All scopes",
                    style={"width": "200px"}
                ),
                html.Button("Load", id="gen-tab1-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="gen-tab1-timeseries-graph",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )
            )
        ])
    
    elif tab == "tab2":  # Top Instances
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab2-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=default_metric,
                    clearable=False,
                    style={"width": "200px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab2-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=default_gpu,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Button("Load", id="gen-tab2-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="gen-tab2-graph"))
        ])

    elif tab == "tab3":  # Heatmap
        return html.Div([
            html.Div([
                html.Button("Load Data", id="gen-tab3-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="gen-tab3-graph"))
        ])

    elif tab == "tab4":  # Distribution
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab4-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=default_metric,
                    clearable=False,
                    style={"width": "200px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab4-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=default_gpu,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Button("Load", id="gen-tab4-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="gen-tab4-graph"))
        ])

    elif tab == "tab5":  # Radar
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="gen-tab5-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=default_gpu,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Button("Load", id="gen-tab5-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="gen-tab5-graph"))
        ])

    return html.Div("Select a tab")


def format_plotly_time(time_str):
    """Convert Plotly's zoom time format to ISO format"""
    try:
        dt = datetime.strptime(time_str.split('.')[0], '%Y-%m-%d %H:%M:%S')
    except ValueError:
        try:
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
        except Exception:
            return time_str
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')

# --- Callbacks for each Tab ---

# TAB 1: Time Series (with Live Zoom Support)
@callback(
    Output("gen-tab1-timeseries-graph", "figure"),
    Input("gen-tab1-load", "n_clicks"),
    Input("gen-tab1-timeseries-graph", "relayoutData"), # Listens for zoom events
    State("gen-tab1-metric-dropdown", "value"),
    State("gen-tab1-gpu-dropdown", "value"),
    State("gen-tab1-scope-dropdown", "value"),
    State("gen-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab1(load_clicks, relayout_data, metric, gpu, scope, table_name, 
                s_date, s_time, e_date, e_time):
    
    ctx = callback_context.triggered_id
    if not ctx:
        raise PreventUpdate

    start_iso, end_iso = None, None

    # Handle zoom event
    if ctx == "gen-tab1-timeseries-graph":
        if not relayout_data:
            raise PreventUpdate
        # Check if zoom event happened
        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            # Not a zoom event, likely just a click
            raise PreventUpdate

    # Handle load button click
    elif ctx == "gen-tab1-load":
        if not load_clicks:
            raise PreventUpdate
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        raise PreventUpdate

    if not start_iso or not end_iso or metric is None or gpu is None:
        raise PreventUpdate

    # Prepare selection criteria
    selected = {"metric": metric, "gpu_index": int(gpu)}
    if scope:
        selected["scope"] = scope # Pass scope to backend

    # Load data
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, table_used = load_data("compute_tab1_timeseries", base_table, selected, start_iso, end_iso)
    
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
    
    # Rename time column if needed
    if 't' in df.columns:
        df.rename(columns={'t': 'time'}, inplace=True)
    
    # Create figure
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['time'], 
        y=df['value'],
        mode='lines+markers',
        name=metric,
        line=dict(color='#00d4ff', width=2),
        marker=dict(size=4)
    ))
    
    title_scope = f" | Scope: {scope}" if scope else " (All Scopes)"
    fig.update_layout(
        title=f"{metric} Over Time — GPU {gpu}{title_scope}<br><i>(Data source: {table_used})</i>",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title="Value"
    )
    
    return fig


# TAB 2: Top Instances
@callback(
    Output("gen-tab2-graph", "children"),
    Input("gen-tab2-load", "n_clicks"),
    State("gen-tab2-metric-dropdown", "value"),
    State("gen-tab2-gpu-dropdown", "value"),
    State("gen-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab2(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or metric is None or gpu is None:
        raise PreventUpdate
    
    selected = {"metric": metric, "gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab2_top", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found. Note: This query only shows non-DEVICE scopes.")

    df.columns = df.columns.str.lower()
    
    # Create a unique, readable key for the x-axis
    df['instance_key'] = df.apply(
        lambda row: f"{row['scope']} (B:{row['block_id']}, T:{row['thread_id']})", 
        axis=1
    )
    
    fig = px.bar(
        df, x='instance_key', y='mean_value', color='scope',
        title=f"Top 50 Instances for {metric} — GPU {gpu}",
        template='plotly_dark',
        color_discrete_map={
            "BLOCK": "#f0ad4e",
            "THREAD": "#5bc0de"
        }
    )
    fig.update_layout(
        height=600, 
        yaxis_title=f"Mean {metric}",
        xaxis_title="Instance (Scope, Block, Thread)"
    )
    fig.update_xaxes(tickangle=-45)
    
    return dcc.Graph(figure=fig)


# TAB 3: Heatmap (GPU vs Metric)
@callback(
    Output("gen-tab3-graph", "children"),
    Input("gen-tab3-load", "n_clicks"),
    State("gen-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab3(n, table_name, s_date, s_time, e_date, e_time):
    if not n:
        raise PreventUpdate
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab3_heatmap", base_table, {}, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Pivot data for heatmap
    pivot_df = df.pivot_table(
        index='metric_name', 
        columns='gpu_index', 
        values='value',
        aggfunc='mean'
    )
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot_df.values,
        x=[f"GPU {col}" for col in pivot_df.columns],
        y=pivot_df.index.tolist(),
        colorscale='Viridis',
        text=pivot_df.values,
        texttemplate='%{text:.2f}',
        textfont={"size": 10},
        colorbar=dict(title="Mean Value")
    ))
    
    fig.update_layout(
        title="Mean Metric Value per GPU",
        xaxis_title="GPU Index",
        yaxis_title="Metric",
        template='plotly_dark',
        height=600
    )
    
    return dcc.Graph(figure=fig)


# TAB 4: Distribution (Box Plot)
@callback(
    Output("gen-tab4-graph", "children"),
    Input("gen-tab4-load", "n_clicks"),
    State("gen-tab4-metric-dropdown", "value"),
    State("gen-tab4-gpu-dropdown", "value"),
    State("gen-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab4(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or metric is None or gpu is None:
        raise PreventUpdate
    
    selected = {"metric": metric, "gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    # Note: This query could be slow if there's too much data
    df, _ = load_data("compute_tab4_distribution", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found for the selected combination.")
    
    df.columns = df.columns.str.lower()
    
    fig = px.box(
        df, x='scope', y='value', points='outliers',
        title=f"{metric} Distribution by Scope — GPU {gpu}",
        template='plotly_dark',
        color='scope',
        color_discrete_sequence=px.colors.qualitative.Set2
    )
    fig.update_layout(
        height=600, 
        yaxis_title="Value",
        xaxis_title="Scope",
        showlegend=False
    )
    
    return dcc.Graph(figure=fig)


# TAB 5: Radar Chart
@callback(
    Output("gen-tab5-graph", "children"),
    Input("gen-tab5-load", "n_clicks"),
    State("gen-tab5-gpu-dropdown", "value"),
    State("gen-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab5(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab5_radar", base_table, selected, start_iso, end_iso)
    
    if df.empty or df.index.name != 'scope':
        return html.Div("⚠️ No data found or data is not in correct pivot format.")
    
    # Normalize column names (just in case)
    df.columns = df.columns.str.upper()
    
    # Columns are the metrics, index are the scopes
    all_metrics = list(df.columns)
    scopes = df.index.tolist()
    
    colors = pc.qualitative.Plotly
    if len(scopes) > len(colors):
        colors = colors * ((len(scopes) // len(colors)) + 1)
    
    fig = go.Figure()
    for i, scope in enumerate(scopes):
        values = df.loc[scope, all_metrics].tolist()
        values_closed = values + values[:1]  # Close the radar shape
        thetas_closed = all_metrics + [all_metrics[0]] # Close the labels
        
        fig.add_trace(go.Scatterpolar(
            r=values_closed, 
            theta=thetas_closed, 
            name=str(scope),
            fill='toself',
            fillcolor=f'rgba{tuple(pc.hex_to_rgb(colors[i]) + (0.1,))}', # Transparent fill
            line=dict(color=colors[i], width=2)
        ))
    
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, df.max().max()])), # Set range
        title=f"Mean Metric Summary by Scope — GPU {gpu}",
        showlegend=True,
        template='plotly_dark',
        height=600
    )
    
    return dcc.Graph(figure=fig)