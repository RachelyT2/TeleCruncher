"""
GPU MIG Telemetry Dashboard Module
Renders visualizations using data from backend aggregations
Place this file in: telemetry_dashboard/frontend_dash/dashboards/gpu_mig_telemetry.py
"""

import pandas as pd
from dash import dcc, html, Input, Output, State, callback, ctx, no_update, callback_context
import plotly.express as px
import plotly.graph_objects as go
import plotly.colors as pc
from dash.exceptions import PreventUpdate
from datetime import datetime
from utils.data_loader import load_data, get_available_options


def render(ctx):
    """
    Main render function called by app.py
    ctx contains: {"table": table_name}
    
    Note: This module doesn't use pre-loaded data.
    Each tab loads its own data via backend aggregations.
    """
    table_name = ctx.get("table")
    
    # Fetch available options from backend
    try:
        options = get_available_options(table_name)
        available_metrics = options.get("metrics", [])
        available_gpus = options.get("gpus", [])
        available_profiles = options.get("profiles", [])
        
        print(f"📋 Dashboard loaded with:")
        print(f"  - Metrics: {available_metrics}")
        print(f"  - GPUs: {available_gpus}")
        print(f"  - Profiles: {available_profiles}")
    except Exception as e:
        print(f"⚠️ Failed to load options: {e}")
        available_metrics = []
        available_gpus = []
        available_profiles = []
    
    return html.Div([
        html.H3(f"GPU MIG Telemetry — Table: {table_name}", style={"textAlign": "center"}),
        
        dcc.Tabs(id="mig-tabs", value="tab1", children=[
            dcc.Tab(label="Time Series", value="tab1"),
            dcc.Tab(label="Performance per Watt", value="tab2"),
            dcc.Tab(label="Thermal Stress Curve", value="tab3"),
            dcc.Tab(label="Memory vs Power", value="tab4"),
            dcc.Tab(label="Utilization Heatmap", value="tab5"),
            dcc.Tab(label="Radar Chart", value="tab6"),
            dcc.Tab(label="Power Usage Variance", value="tab7"),
        ]),
        
        dcc.Store(id="mig-available-metrics", data=available_metrics),
        dcc.Store(id="mig-available-gpus", data=available_gpus),
        dcc.Store(id="mig-available-profiles", data=available_profiles),
        dcc.Store(id="mig-table-name", data=table_name),
        
        html.Div(id="mig-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("mig-tab-content", "children"),
    Input("mig-tabs", "value"),
    State("mig-available-metrics", "data"),
    State("mig-available-gpus", "data"),
    State("mig-available-profiles", "data"),
)
def render_tab(tab, metrics, gpus, profiles):
    """Render appropriate controls for each tab"""
    
    if tab == "tab1":  # Time Series
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else None,
                    style={"width": "200px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    style={"width": "120px"}
                ),
                html.Label("Profile (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-profile-dropdown",
                    options=[{"label": p, "value": p} for p in profiles],
                    value=None,
                    placeholder="All profiles",
                    style={"width": "200px"}
                ),
                html.Button("Load", id="mig-tab1-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="mig-tab1-timeseries-graph",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )
            )
        ])

    
    elif tab == "tab2":  # Performance per Watt
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-tab2-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="mig-tab2-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="mig-tab2-graph"))
        ])
    
    elif tab == "tab3":  # Thermal Stress
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-tab3-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="mig-tab3-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="mig-tab3-graph"))
        ])
    
    elif tab == "tab4":  # Memory vs Power
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-tab4-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="mig-tab4-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="mig-tab4-graph"))
        ])
    
    elif tab == "tab5":  # Heatmap
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-tab5-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value="GPU_UTILIZATION" if "GPU_UTILIZATION" in metrics else (metrics[0] if metrics else None),
                    clearable=False,
                    style={"width": "250px"}
                ),
                html.Button("Load", id="mig-tab5-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="mig-tab5-graph"))
        ])
    
    elif tab == "tab6":  # Radar
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-tab6-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="mig-tab6-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="mig-tab6-graph"))
        ])
    
    elif tab == "tab7":  # Box plot
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-tab7-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value="POWER_USAGE" if "POWER_USAGE" in metrics else (metrics[0] if metrics else None),
                    clearable=False,
                    style={"width": "200px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="mig-tab7-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="mig-tab7-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="mig-tab7-graph"))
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


@callback(
    Output("mig-tab1-timeseries-graph", "figure"),
    Input("mig-tab1-load", "n_clicks"),
    Input("mig-tab1-timeseries-graph", "relayoutData"),
    State("mig-metric-dropdown", "value"),
    State("mig-gpu-dropdown", "value"),
    State("mig-profile-dropdown", "value"),
    State("mig-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab1(load_clicks, relayout_data, metric, gpu, profile, table_name, s_date, s_time, e_date, e_time):
    trigger = ctx.triggered_id
    if not trigger:
        raise PreventUpdate

    start_iso, end_iso = None, None

    # Zoom event from the graph
    if trigger == "mig-tab1-timeseries-graph":
        if not relayout_data:
            raise PreventUpdate
        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            raise PreventUpdate

    # Load button event
    elif trigger == "mig-tab1-load":
        if not load_clicks:
            raise PreventUpdate
        if metric is None or gpu is None or s_date is None or e_date is None:
            raise PreventUpdate
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        raise PreventUpdate

    selected = {"metric": metric, "gpu_index": int(gpu)}
    if profile:
        selected["profile"] = profile

    df, table_used = load_data("compute_tab1_agg", table_name, selected, start_iso, end_iso)

    if df.empty:
        # Return a simple figure with a message instead of a Div
        fig = go.Figure()
        fig.update_layout(
            template='plotly_dark',
            title=f"⚠️ No data found for the selected combination (GPU: {gpu}, Metric: {metric}).",
            xaxis={"visible": False}, yaxis={"visible": False}
        )
        return fig

    df.columns = df.columns.str.lower()

    fig = px.line(
        df, x='time', y='value_numeric', color='instance_key',
        title=f"{metric} over Time — GPU {gpu}" + (f" | Profile: {profile}" if profile else "") + f"<br><i>(Data source: {table_used})</i>",
        template='plotly_dark',
        markers=True
    )
    fig.update_layout(
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title=metric
    )
    fig.update_traces(line=dict(width=2), marker=dict(size=6))

    return fig


# TAB 2: Performance per Watt
@callback(
    Output("mig-tab2-graph", "children"),
    Input("mig-tab2-load", "n_clicks"),
    State("mig-tab2-gpu-dropdown", "value"),
    State("mig-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab2(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {"selected_gpu": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab2_efficiency", table_name, selected, start_iso, end_iso)

    print(f"📊 Tab2 received data: {len(df)} rows")
    if not df.empty:
        print(f"   Columns: {df.columns.tolist()}")
    
    if df.empty:
        return html.Div("⚠️ Missing indicators for efficiency calculation (GPU_UTILIZATION, POWER_USAGE).")
    
    df.columns = df.columns.str.lower()
    
    fig = px.bar(
        df, x='gpu_i_profile', y='efficiency', color='gpu_i_id',
        barmode='group',
        title=f"Performance per Watt by Profile — GPU {gpu}",
        template='plotly_dark'
    )
    fig.update_layout(height=600)
    return dcc.Graph(figure=fig)


# TAB 3: Thermal Stress
@callback(
    Output("mig-tab3-graph", "children"),
    Input("mig-tab3-load", "n_clicks"),
    State("mig-tab3-gpu-dropdown", "value"),
    State("mig-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab3(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab3_wide", table_name, selected, start_iso, end_iso)

    print(f"📊 Tab3 received data: {len(df)} rows")
    if not df.empty:
        print(f"   Columns: {df.columns.tolist()}")
    
    if df.empty:
        return html.Div("⚠️ Missing indicators (GPU_UTILIZATION, TEMPERATURE).")
    
    df.columns = df.columns.str.lower()
    
    fig = px.scatter(
        df, x='gpu_utilization', y='temperature', color='gpu_i_profile',
        title=f"Temperature vs GPU Utilization — GPU {gpu}",
        template='plotly_dark'
    )
    fig.update_layout(height=600)
    return dcc.Graph(figure=fig)


# TAB 4: Memory vs Power
@callback(
    Output("mig-tab4-graph", "children"),
    Input("mig-tab4-load", "n_clicks"),
    State("mig-tab4-gpu-dropdown", "value"),
    State("mig-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab4(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab4_wide", table_name, selected, start_iso, end_iso)

    print(f"📊 Tab4 received data: {len(df)} rows")
    if not df.empty:
        print(f"   Columns: {df.columns.tolist()}")
    
    if df.empty:
        return html.Div("⚠️ Missing indicators (MEMORY_UTILIZATION, POWER_USAGE).")
    
    df.columns = df.columns.str.lower()
    
    fig = px.scatter(
        df, x='memory_utilization', y='power_usage', color='gpu_i_profile',
        title=f"Memory vs Power Usage by Profile — GPU {gpu}",
        template='plotly_dark'
    )
    fig.update_layout(height=600)
    return dcc.Graph(figure=fig)


# TAB 5: Heatmap
@callback(
    Output("mig-tab5-graph", "children"),
    Input("mig-tab5-load", "n_clicks"),
    State("mig-tab5-metric-dropdown", "value"),
    State("mig-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab5(n, metric, table_name, s_date, s_time, e_date, e_time):
    if not n or metric is None:
        raise PreventUpdate
    
    selected = {"metric": metric}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab5_heatmap", table_name, selected, start_iso, end_iso)

    print(f"📊 Tab5 received data: {len(df)} rows")
    if not df.empty:
        print(f"   Columns: {df.columns.tolist()}")
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Pivot data for heatmap
    pivot_df = df.pivot_table(
        index='gpu_i_profile', 
        columns='gpu_index', 
        values='value_numeric',
        aggfunc='mean'
    )
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot_df.values,
        x=[f"GPU {col}" for col in pivot_df.columns],
        y=pivot_df.index.tolist(),
        colorscale='Viridis',
        text=pivot_df.values,
        texttemplate='%{text:.1f}',
        textfont={"size": 10},
        colorbar=dict(title=metric)
    ))
    
    fig.update_layout(
        title=f"Average {metric} per GPU and Profile",
        xaxis_title="GPU Index",
        yaxis_title="Profile",
        template='plotly_dark',
        height=600
    )
    return dcc.Graph(figure=fig)


# TAB 6: Radar Chart
@callback(
    Output("mig-tab6-graph", "children"),
    Input("mig-tab6-load", "n_clicks"),
    State("mig-tab6-gpu-dropdown", "value"),
    State("mig-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab6(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {"selected_gpu": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab6_radar", table_name, selected, start_iso, end_iso)

    print(f"📊 Tab6 received data: {len(df)} rows")
    if not df.empty:
        print(f"   Columns: {df.columns.tolist()}")
        print(f"   Index: {df.index.tolist() if hasattr(df, 'index') else 'No index'}")
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    # df should already have index=gpu_i_profile from backend
    # If not, set it
    if 'gpu_i_profile' in df.columns:
        df = df.set_index('gpu_i_profile')
    
    df.columns = df.columns.str.upper()  # Metrics are uppercase
    
    all_metrics = list(df.columns)
    profiles = df.index.tolist()
    
    colors = pc.qualitative.Plotly
    if len(profiles) > len(colors):
        colors = colors * ((len(profiles) // len(colors)) + 1)
    
    fig = go.Figure()
    for i, profile in enumerate(profiles):
        values = df.loc[profile, all_metrics].tolist()
        values += values[:1]  # Close shape
        thetas = all_metrics + [all_metrics[0]]
        
        fig.add_trace(go.Scatterpolar(
            r=values, theta=thetas, name=str(profile),
            fill='toself',
            fillcolor=f'rgba{tuple(pc.hex_to_rgb(colors[i]) + (0.1,))}',
            line=dict(color=colors[i], width=2)
        ))
    
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True)),
        title=f"Resource Efficiency Radar per Profile — GPU {gpu}",
        showlegend=True,
        template='plotly_dark',
        height=600
    )
    return dcc.Graph(figure=fig)


# TAB 7: Box Plot
@callback(
    Output("mig-tab7-graph", "children"),
    Input("mig-tab7-load", "n_clicks"),
    State("mig-tab7-metric-dropdown", "value"),
    State("mig-tab7-gpu-dropdown", "value"),
    State("mig-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab7(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or metric is None or gpu is None:
        raise PreventUpdate
    
    selected = {"metric": metric, "gpu": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab7_box", table_name, selected, start_iso, end_iso)

    print(f"📊 Tab7 received data: {len(df)} rows")
    if not df.empty:
        print(f"   Columns: {df.columns.tolist()}")
    
    if df.empty:
        return html.Div("⚠️ No data found for the selected combination.")
    
    df.columns = df.columns.str.lower()
    
    fig = px.box(
        df, x='gpu_i_profile', y='value_numeric', points='outliers',
        title=f"{metric} Variability per Profile — GPU {gpu}",
        template='plotly_dark'
    )
    fig.update_layout(height=600)
    return dcc.Graph(figure=fig)