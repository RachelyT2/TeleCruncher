import pandas as pd
from dash import dcc, html, Input, Output, State, callback,callback_context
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
    table_name = ctx.get("table", "gpu_cache_telemetry_v1")
    
    # Fetch available options from backend
    try:
        base_table = table_name.replace("_v1", "").replace("_agg", "")
        options = get_available_options(base_table)
        available_metrics = options.get("metrics", [])
        available_gpus = options.get("gpus", [])
        available_scopes = options.get("scopes", [])
        
        print(f"📋 Cache Dashboard loaded with:")
        print(f"  - Metrics: {available_metrics}")
        print(f"  - GPUs: {available_gpus}")
        print(f"  - Scopes: {available_scopes}")
    except Exception as e:
        print(f"⚠️ Failed to load options: {e}")
        available_metrics = ["l1_hits", "l1_misses", "l2_hits", "l2_misses"]
        available_gpus = []
        available_scopes = []
    
    return html.Div([
        html.H3(f"🗄️ GPU Cache Telemetry — Table: {table_name}", 
                style={"textAlign": "center", "color": "#00d4ff"}),
        
        dcc.Tabs(id="cache-tabs", value="tab1", children=[
            dcc.Tab(label="📈 Time Series", value="tab1"),
            dcc.Tab(label="🎯 Hit Rates", value="tab2"),
            dcc.Tab(label="💾 Cache Bytes", value="tab3"),
            dcc.Tab(label="🔥 Heatmap", value="tab4"),
            dcc.Tab(label="⚠️ Evictions", value="tab5"),
            dcc.Tab(label="🎨 Performance Radar", value="tab6"),
            dcc.Tab(label="📊 Distribution", value="tab7"),
        ]),
        
        dcc.Store(id="cache-available-metrics", data=available_metrics),
        dcc.Store(id="cache-available-gpus", data=available_gpus),
        dcc.Store(id="cache-available-scopes", data=available_scopes),
        dcc.Store(id="cache-table-name", data=table_name),
        
        html.Div(id="cache-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("cache-tab-content", "children"),
    Input("cache-tabs", "value"),
    State("cache-available-metrics", "data"),
    State("cache-available-gpus", "data"),
    State("cache-available-scopes", "data"),
)
def render_tab(tab, metrics, gpus, scopes):
    """Render appropriate controls for each tab"""
    
    if tab == "tab1":  # Time Series
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab1-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    style={"width": "120px"}
                ),
                html.Label("Scope (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab1-scope-dropdown",
                    options=[{"label": s, "value": s} for s in scopes],
                    value=None,
                    placeholder="All scopes",
                    style={"width": "200px"}
                ),
                html.Button("Load", id="cache-tab1-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="cache-tab1-timeseries-graph",
                    figure=go.Figure(layout={
                        "template": "plotly_dark",
                        "title": "Please select options and click Load"
                    })
                )
            )
        ])
    
    elif tab == "tab2":  # Hit Rates
        return html.Div([
            html.Div([
                html.Label("GPU Index (Optional):", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab2-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=None,
                    placeholder="All GPUs",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="cache-tab2-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="cache-tab2-graph"))
        ])
    
    elif tab == "tab3":  # Bytes
        return html.Div([
            html.Div([
                html.Label("GPU Index (Optional):", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab3-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=None,
                    placeholder="All GPUs",
                    style={"width": "150px"}
                ),
                html.Button("Load", id="cache-tab3-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="cache-tab3-graph"))
        ])
    
    elif tab == "tab4":  # Heatmap
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab4-metric-dropdown",
                    options=[
                        {"label": "L1 Hit Rate", "value": "l1_hit_rate"},
                        {"label": "L2 Hit Rate", "value": "l2_hit_rate"}
                    ],
                    value="l1_hit_rate",
                    clearable=False,
                    style={"width": "200px"}
                ),
                html.Button("Load", id="cache-tab4-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="cache-tab4-graph"))
        ])
    
    elif tab == "tab5":  # Evictions
        return html.Div([
            html.Div([
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab5-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "120px"}
                ),
                html.Label("Scope (Optional):", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab5-scope-dropdown",
                    options=[{"label": s, "value": s} for s in scopes],
                    value=None,
                    placeholder="All scopes",
                    style={"width": "200px"}
                ),
                html.Button("Load", id="cache-tab5-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(
                dcc.Graph(
                    id="cache-tab5-timeseries-graph",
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
                html.Label("GPU Index:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab6-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="cache-tab6-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="cache-tab6-graph"))
        ])
    
    elif tab == "tab7":  # Box plot
        return html.Div([
            html.Div([
                html.Label("Metric:", style={"marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab7-metric-dropdown",
                    options=[{"label": m, "value": m} for m in metrics],
                    value=metrics[0] if metrics else "l1_hits",
                    clearable=False,
                    style={"width": "200px"}
                ),
                html.Label("GPU Index:", style={"marginLeft": "15px", "marginRight": "5px"}),
                dcc.Dropdown(
                    id="cache-tab7-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in gpus],
                    value=gpus[0] if gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
                html.Button("Load", id="cache-tab7-load", style={"marginLeft": "15px"})
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
            dcc.Loading(html.Div(id="cache-tab7-graph"))
        ])
    
    return html.Div("Select a tab")


# TAB 1: Time Series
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
    Output("cache-tab1-timeseries-graph", "figure"),
    Input("cache-tab1-load", "n_clicks"),
    Input("cache-tab1-timeseries-graph", "relayoutData"),
    State("cache-tab1-gpu-dropdown", "value"),
    State("cache-tab1-scope-dropdown", "value"),
    State("cache-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
    )
def update_tab1(load_clicks, relayout_data, gpu, scope, table_name, s_date, s_time, e_date, e_time):
    ctx = callback_context.triggered_id
    if not ctx:
        raise PreventUpdate

    start_iso, end_iso = None, None

    if ctx == "cache-tab1-timeseries-graph":
        if not relayout_data:
            raise PreventUpdate
        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            raise PreventUpdate

    elif ctx == "cache-tab1-load":
        if not load_clicks or gpu is None:
            raise PreventUpdate
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        raise PreventUpdate

    if not start_iso or not end_iso or gpu is None:
        raise PreventUpdate

    selected = {"gpu_index": int(gpu)}
    if scope:
        selected["scope"] = scope


    base_table = table_name.replace("_v1", "").replace("_agg", "")
    
    df, table_used = load_data("compute_tab1_timeseries", base_table, selected, start_iso, end_iso)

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
    metrics = ['l1_hits', 'l1_misses', 'l2_hits', 'l2_misses']
    colors =  {'l1_hits': '#00d4ff', 'l1_misses': '#ff4444',
             'l2_hits': '#44ff44', 'l2_misses': '#ffaa00'}
     
    for metric in metrics:
        if metric in df.columns:
            fig.add_trace(go.Scatter(
                x=df['time'], y=df[metric],
                 mode='lines+markers',
                 name=metric.replace('_', ' ').title(),
                 line=dict(color=colors[metric], width=2),
                 marker=dict(size=4)
             ))

    title_scope = (f" | Scope: {scope}" if scope else "")
    fig.update_layout(
        title=f"Cache Events Over Time — GPU {gpu}{title_scope}<br><i>(Data source: {table_used})</i>",
         template='plotly_dark',
         hovermode='x unified',
         height=600,
         xaxis_title="Time",
        yaxis_title="Count"
    )
    return fig
# TAB 2: Hit Rates
@callback(
    Output("cache-tab2-graph", "children"),
    Input("cache-tab2-load", "n_clicks"),
    State("cache-tab2-gpu-dropdown", "value"),
    State("cache-table-name", "data"),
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
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab2_hit_rates", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Melt data for grouped bar chart
    df_melted = df.melt(
        id_vars=['scope'], 
        value_vars=['l1_hit_rate', 'l2_hit_rate'],
        var_name='Cache Level', 
        value_name='Hit Rate'
    )
    
    fig = px.bar(
        df_melted, x='scope', y='Hit Rate', color='Cache Level',
        barmode='group',
        title=f"Cache Hit Rates by Scope" + (f" — GPU {gpu}" if gpu is not None else ""),
        template='plotly_dark',
        color_discrete_map={'l1_hit_rate': '#00d4ff', 'l2_hit_rate': '#44ff44'}
    )
    fig.update_layout(height=600, yaxis_tickformat='.0%')
    return dcc.Graph(figure=fig)


# TAB 3: Cache Bytes
@callback(
    Output("cache-tab3-graph", "children"),
    Input("cache-tab3-load", "n_clicks"),
    State("cache-tab3-gpu-dropdown", "value"),
    State("cache-table-name", "data"),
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
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab3_bytes", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Stacked bar chart
    fig = go.Figure()
    fig.add_trace(go.Bar(name='L1 Bytes', x=df['scope'], y=df['l1_bytes_avg'], marker_color='#8b5cf6'))
    fig.add_trace(go.Bar(name='L2 Bytes', x=df['scope'], y=df['l2_bytes_avg'], marker_color='#ec4899'))
    
    fig.update_layout(
        title=f"Average Cache Bytes by Scope" + (f" — GPU {gpu}" if gpu is not None else ""),
        barmode='stack',
        template='plotly_dark',
        height=600,
        xaxis_title="Scope",
        yaxis_title="Bytes"
    )
    return dcc.Graph(figure=fig)


# TAB 4: Heatmap
@callback(
    Output("cache-tab4-graph", "children"),
    Input("cache-tab4-load", "n_clicks"),
    State("cache-tab4-metric-dropdown", "value"),
    State("cache-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab4(n, metric, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric:
        raise PreventUpdate
    
    selected = {"metric": metric}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab4_heatmap", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    # Pivot for heatmap
    pivot_df = df.pivot_table(
        index='scope', 
        columns='gpu_index', 
        values='hit_rate',
        aggfunc='mean'
    )
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot_df.values,
        x=[f"GPU {col}" for col in pivot_df.columns],
        y=pivot_df.index.tolist(),
        colorscale='Viridis',
        text=[[f"{val:.1%}" if pd.notna(val) else "" for val in row] for row in pivot_df.values],
        texttemplate='%{text}',
        textfont={"size": 10},
        colorbar=dict(title="Hit Rate", tickformat=".0%")
    ))
    
    fig.update_layout(
        title=f"{metric.replace('_', ' ').title()} Heatmap — GPU vs Scope",
        template='plotly_dark',
        height=600,
        xaxis_title="GPU Index",
        yaxis_title="Scope"
    )
    return dcc.Graph(figure=fig)


# TAB 5: Evictions
@callback(
    Output("cache-tab5-timeseries-graph", "figure"),
    Input("cache-tab5-load", "n_clicks"),
    Input("cache-tab5-timeseries-graph", "relayoutData"),
    State("cache-tab5-gpu-dropdown", "value"),
    State("cache-tab5-scope-dropdown", "value"),
    State("cache-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab5(load_clicks, relayout_data, gpu, scope, table_name,
                s_date, s_time, e_date, e_time):

    ctx = callback_context.triggered_id
    if not ctx:
        raise PreventUpdate

    start_iso, end_iso = None, None

    if ctx == "cache-tab5-timeseries-graph":
        if not relayout_data:
            raise PreventUpdate

        if 'xaxis.range[0]' in relayout_data and 'xaxis.range[1]' in relayout_data:
            start_iso = format_plotly_time(relayout_data['xaxis.range[0]'])
            end_iso = format_plotly_time(relayout_data['xaxis.range[1]'])
        else:
            raise PreventUpdate

    elif ctx == "cache-tab5-load":
        if not load_clicks or gpu is None:
            raise PreventUpdate
        start_iso = f"{s_date}T{(s_time or '00:00')}:00Z"
        end_iso = f"{e_date}T{(e_time or '23:59')}:00Z"

    else:
        raise PreventUpdate

    if not start_iso or not end_iso or gpu is None:
        raise PreventUpdate

    selected = {"gpu_index": int(gpu)}
    if scope:
        selected["scope"] = scope

    base_table = table_name.replace("_v1", "").replace("_agg", "")

    df, table_used = load_data("compute_tab5_evictions", base_table, selected, start_iso, end_iso)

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

    fig.add_trace(go.Scatter(
        x=df['time'], y=df['l1_evictions'],
        mode='lines+markers',
        name='L1 Evictions',
        line=dict(color='#ff6b6b', width=2),
        fill='tozeroy'
    ))

    fig.add_trace(go.Scatter(
        x=df['time'], y=df['l2_evictions'],
        mode='lines+markers',
        name='L2 Evictions',
        line=dict(color='#ffa500', width=2),
        fill='tozeroy'
    ))

    title_scope = f" | Scope: {scope}" if scope else ""

    fig.update_layout(
        title=f"Cache Evictions Over Time — GPU {gpu}{title_scope}<br><i>(Data source: {table_used})</i>",
        template='plotly_dark',
        hovermode='x unified',
        height=600,
        xaxis_title="Time",
        yaxis_title="Evictions Count"
    )

    return fig


# TAB 6: Radar Chart
@callback(
    Output("cache-tab6-graph", "children"),
    Input("cache-tab6-load", "n_clicks"),
    State("cache-tab6-gpu-dropdown", "value"),
    State("cache-table-name", "data"),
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
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab6_radar", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    # df should have scope as index
    if 'scope' in df.columns:
        df = df.set_index('scope')
    
    df.columns = df.columns.str.upper()
    
    all_metrics = list(df.columns)
    scopes = df.index.tolist()
    
    colors = pc.qualitative.Plotly
    
    fig = go.Figure()
    for i, scope in enumerate(scopes):
        values = df.loc[scope, all_metrics].tolist()
        values += values[:1]  # Close shape
        thetas = all_metrics + [all_metrics[0]]
        
        fig.add_trace(go.Scatterpolar(
            r=values, theta=thetas, name=str(scope),
            fill='toself',
            line=dict(color=colors[i % len(colors)], width=2)
        ))
    
    fig.update_layout(
        title=f"Cache Performance Radar — GPU {gpu}",
        polar=dict(radialaxis=dict(visible=True)),
        template='plotly_dark',
        height=600,
        showlegend=True
    )
    return dcc.Graph(figure=fig)


# TAB 7: Box Plot
@callback(
    Output("cache-tab7-graph", "children"),
    Input("cache-tab7-load", "n_clicks"),
    State("cache-tab7-metric-dropdown", "value"),
    State("cache-tab7-gpu-dropdown", "value"),
    State("cache-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_tab7(n, metric, gpu, table_name, s_date, s_time, e_date, e_time):
    if not n or not metric or gpu is None:
        raise PreventUpdate
    
    selected = {"metric": metric, "gpu_index": int(gpu)}
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_tab7_distribution", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data found.")
    
    df.columns = df.columns.str.lower()
    
    fig = px.box(
        df, x='scope', y='metric_value', points='outliers',
        title=f"{metric.replace('_', ' ').title()} Distribution by Scope — GPU {gpu}",
        template='plotly_dark'
    )
    fig.update_layout(height=600, yaxis_title=metric.replace('_', ' ').title())
    return dcc.Graph(figure=fig)