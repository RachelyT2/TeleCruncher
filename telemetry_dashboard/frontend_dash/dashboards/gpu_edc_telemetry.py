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
        available_categories = options.get("error_categories", [])
        available_severities = options.get("severities", [])
        available_gpus = options.get("gpus", [])
        available_memory_locations = options.get("memory_locations", [])
        
        print(f"📋 EDC Dashboard loaded with:")
        print(f"  - Error Categories: {available_categories}")
        print(f"  - Severities: {available_severities}")
        print(f"  - GPUs: {available_gpus}")
        print(f"  - Memory Locations: {available_memory_locations}")
    except Exception as e:
        print(f"⚠️ Failed to load options: {e}")
        available_categories = []
        available_severities = []
        available_gpus = []
        available_memory_locations = []
    
    return html.Div([
        html.H3(f"⚠️ GPU EDC Telemetry — Table: {table_name}", 
                style={"textAlign": "center", "color": "#ff4444"}),
        
        dcc.Tabs(id="edc-tabs", value="tab1", children=[
            dcc.Tab(label="📈 Time Series", value="tab1"),
            dcc.Tab(label="📂 By Category", value="tab2"),
            dcc.Tab(label="🎯 By Severity", value="tab3"),
            dcc.Tab(label="🔥 Heatmap", value="tab4"),
            dcc.Tab(label="💾 Memory Location", value="tab5"),
            dcc.Tab(label="🎨 Error Radar", value="tab6"),
            dcc.Tab(label="📊 Distribution", value="tab7"),
        ]),
        
        dcc.Store(id="edc-available-categories", data=available_categories),
        dcc.Store(id="edc-available-severities", data=available_severities),
        dcc.Store(id="edc-available-gpus", data=available_gpus),
        dcc.Store(id="edc-available-memory-locations", data=available_memory_locations),
        dcc.Store(id="edc-table-name", data=table_name),
        
        html.Div(id="edc-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("edc-tab-content", "children"),
    Input("edc-tabs", "value"),
    State("edc-available-categories", "data"),
    State("edc-available-severities", "data"),
    State("edc-available-gpus", "data"),
    State("edc-available-memory-locations", "data"),
)
def render_tab(tab, categories, severities, gpus, memory_locations):
    """Render appropriate controls for each tab"""
    
    if tab == "tab1":  # Time Series
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab1-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    style={"width": "120px"}
                ),
                html.Label("Error Category (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab1-category-dropdown",
                    options=[{"label": c, "value": c} for c in categories],
                    value=None,
                    placeholder="All categories",
                    style={"width": "200px"}
                ),
                html.Label("Severity (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab1-severity-dropdown",
                    options=[{"label": s, "value": s} for s in severities],
                    value=None,
                    placeholder="All severities",
                    style={"width": "200px"}
                ),
                html.Button("Load", id="edc-tab1-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="edc-tab1-timeseries-graph",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )
            )
        ])
    
    elif tab == "tab2":  # By Category
        return html.Div([
            html.Div([
                html.Label("GPU Index (Optional):", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab2-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=None,
                    placeholder="All GPUs",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="edc-tab2-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="edc-tab2-graph"))
        ])
    
    elif tab == "tab3":  # By Severity
        return html.Div([
            html.Div([
                html.Label("GPU Index (Optional):", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab3-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=None,
                    placeholder="All GPUs",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="edc-tab3-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="edc-tab3-graph"))
        ])
    
    elif tab == "tab4":  # Heatmap
        return html.Div([
            html.Div([
                html.Button("Load", id="edc-tab4-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="edc-tab4-graph"))
        ])
    
    elif tab == "tab5":  # Memory Location
        return html.Div([
            html.Div([
                html.Label("GPU Index (Optional):", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab5-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=None,
                    placeholder="All GPUs",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="edc-tab5-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="edc-tab5-graph"))
        ])
    
    elif tab == "tab6":  # Radar
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab6-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="edc-tab6-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="edc-tab6-graph"))
        ])
    
    elif tab == "tab7":  # Box plot
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="edc-tab7-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="edc-tab7-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="edc-tab7-graph"))
        ])
    
    return html.Div("Select a tab")


# Helper function for time formatting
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
    Output("edc-tab1-timeseries-graph", "figure"),
    Input("edc-tab1-load", "n_clicks"),
    Input("edc-tab1-timeseries-graph", "relayoutData"),
    State("edc-tab1-gpu-dropdown", "value"),
    State("edc-tab1-category-dropdown", "value"),
    State("edc-tab1-severity-dropdown", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab1(load_clicks, relayout_data, gpu, category, severity, table_name, s_date, s_time, e_date, e_time):
    ctx = callback_context.triggered_id
    if not ctx:
        raise PreventUpdate

    start_iso, end_iso = None, None

    if ctx == "edc-tab1-timeseries-graph":
        if not relayout_data:
            raise PreventUpdate
        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            raise PreventUpdate

    elif ctx == "edc-tab1-load":
        if not load_clicks or gpu is None:
            raise PreventUpdate
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        raise PreventUpdate

    if not start_iso or not end_iso or gpu is None:
        raise PreventUpdate

    selected = {"gpu_index": int(gpu)}
    if category:
        selected["error_category"] = category
    if severity:
        selected["error_severity"] = severity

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
    fig.add_trace(go.Scatter(
        x=df['time'], 
        y=df['error_count'],
        mode='lines+markers',
        name='Error Count',
        line=dict(color='#ff4444', width=2),
        marker=dict(size=5),
        fill='tozeroy'
    ))

    title_parts = [f"GPU {gpu}"]
    if category:
        title_parts.append(f"Category: {category}")
    if severity:
        title_parts.append(f"Severity: {severity}")
    
    fig.update_layout(
        title=f"EDC Errors Over Time — {' | '.join(title_parts)}<br><i>(Data source: {table_used})</i>",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title="Error Count"
    )
    return fig


# TAB 2: By Category
@callback(
    Output("edc-tab2-graph", "children"),
    Input("edc-tab2-load", "n_clicks"),
    State("edc-tab2-gpu-dropdown", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab2(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n:
        raise PreventUpdate
    
    selected = {}
    if gpu is not None:
        selected["gpu_index"] = int(gpu)
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab2_error_by_category", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    fig = px.bar(
        df, 
        x='error_category', 
        y='total_errors',
        title=f"Total Errors by Category" + (f" — GPU {gpu}" if gpu is not None else ""),
        template='plotly_dark',
        color='total_errors',
        color_continuous_scale='Reds'
    )
    fig.update_layout(height=600, xaxis_title="Error Category", yaxis_title="Total Errors")
    return dcc.Graph(figure=fig)


# TAB 3: By Severity
@callback(
    Output("edc-tab3-graph", "children"),
    Input("edc-tab3-load", "n_clicks"),
    State("edc-tab3-gpu-dropdown", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab3(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n:
        raise PreventUpdate
    
    selected = {}
    if gpu is not None:
        selected["gpu_index"] = int(gpu)
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab3_error_by_severity", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    fig = px.bar(
        df, 
        x='error_severity', 
        y='total_errors', 
        color='error_category',
        barmode='stack',
        title=f"Errors by Severity" + (f" — GPU {gpu}" if gpu is not None else ""),
        template='plotly_dark'
    )
    fig.update_layout(height=600, xaxis_title="Severity", yaxis_title="Total Errors")
    return dcc.Graph(figure=fig)


# TAB 4: Heatmap
@callback(
    Output("edc-tab4-graph", "children"),
    Input("edc-tab4-load", "n_clicks"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab4(n, table_name, s_date, s_time, e_date, e_time):
    if not n:
        raise PreventUpdate
    
    selected = {}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab4_heatmap", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Pivot for heatmap
    pivot_df = df.pivot_table(
        index='error_category', 
        columns='gpu_index', 
        values='total_errors',
        aggfunc='sum'
    )
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot_df.values,
        x=[f"GPU {col}" for col in pivot_df.columns],
        y=pivot_df.index.tolist(),
        colorscale='Reds',
        text=[[f"{val:.0f}" if pd.notna(val) else "" for val in row] for row in pivot_df.values],
        texttemplate='%{text}',
        textfont={"size": 10},
        colorbar=dict(title="Total Errors")
    ))
    
    fig.update_layout(
        title="Error Heatmap — GPU vs Category",
        template='plotly_dark',
        height=600,
        xaxis_title="GPU Index",
        yaxis_title="Error Category"
    )
    return dcc.Graph(figure=fig)


# TAB 5: Memory Location
@callback(
    Output("edc-tab5-graph", "children"),
    Input("edc-tab5-load", "n_clicks"),
    State("edc-tab5-gpu-dropdown", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab5(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n:
        raise PreventUpdate
    
    selected = {}
    if gpu is not None:
        selected["gpu_index"] = int(gpu)
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab5_memory_location", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    fig = px.bar(
        df, 
        x='memory_location', 
        y='total_errors', 
        color='error_category',
        barmode='stack',
        title=f"Errors by Memory Location" + (f" — GPU {gpu}" if gpu is not None else ""),
        template='plotly_dark'
    )
    fig.update_layout(height=600, xaxis_title="Memory Location", yaxis_title="Total Errors")
    return dcc.Graph(figure=fig)


# TAB 6: Radar Chart
@callback(
    Output("edc-tab6-graph", "children"),
    Input("edc-tab6-load", "n_clicks"),
    State("edc-tab6-gpu-dropdown", "value"),
    State("edc-table-name", "data"),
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

    df, _ = load_data("compute_tab6_radar", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    # df should have error_category as index
    if 'error_category' in df.columns:
        df = df.set_index('error_category')
    
    categories = df.index.tolist()
    values = df['TOTAL_ERRORS'].tolist()
    values += values[:1]  # Close shape
    thetas = categories + [categories[0]]
    
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values, 
        theta=thetas, 
        fill='toself',
        name='Total Errors',
        line=dict(color='#ff4444', width=2)
    ))
    
    fig.update_layout(
        title=f"Error Distribution Radar — GPU {gpu}",
        polar=dict(radialaxis=dict(visible=True)),
        template='plotly_dark',
        height=600,
        showlegend=True
    )
    return dcc.Graph(figure=fig)


# TAB 7: Box Plot
@callback(
    Output("edc-tab7-graph", "children"),
    Input("edc-tab7-load", "n_clicks"),
    State("edc-tab7-gpu-dropdown", "value"),
    State("edc-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab7(n, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {"gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    df, _ = load_data("compute_tab7_distribution", table_name, selected, start_iso, end_iso)

    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    fig = px.box(
        df, 
        x='error_category', 
        y='error_count_value', 
        points='outliers',
        title=f"Error Count Distribution by Category — GPU {gpu}",
        template='plotly_dark'
    )
    fig.update_layout(height=600, yaxis_title="Error Count", xaxis_title="Error Category")
    return dcc.Graph(figure=fig)