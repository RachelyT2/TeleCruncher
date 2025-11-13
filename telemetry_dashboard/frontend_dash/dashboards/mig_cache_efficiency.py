"""
MIG Cache Efficiency Dashboard Module
Analyzes relationship between MIG profiles and GPU cache efficiency
Place this file in: telemetry_dashboard/frontend_dash/dashboards/mig_cache_efficiency.py
"""

import pandas as pd
import numpy as np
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
        
        print(f"📋 MIG Cache Efficiency Dashboard loaded with:")
        print(f"  - GPUs: {available_gpus}")
    except Exception as e:
        print(f"⚠️ Failed to load options: {e}")
        available_gpus = []
    
    return html.Div([
        html.H2("MIG Profiles ↔ Cache Efficiency Analysis", style={"textAlign": "center"}),
        
        dcc.Tabs(id="mig-efficiency-tabs", value="hit-util", children=[
            dcc.Tab(label="🧩 Hit Ratio vs Utilization", value="hit-util"),
            dcc.Tab(label="📊 Profile Comparison (Boxplot)", value="profile-comp"),
            dcc.Tab(label="🔄 L1 vs L2 Dependency", value="l1-l2"),
            dcc.Tab(label="🔥 Correlation Heatmap", value="correlation"),
            dcc.Tab(label="⏱️ Temporal Stability", value="temporal"),
            dcc.Tab(label="⚙️ Efficiency Index", value="efficiency-idx"),
            dcc.Tab(label="🧠 Misses per Memory Util", value="misses-memory"),
        ]),
        
        dcc.Store(id="mig-efficiency-available-gpus", data=available_gpus),
        dcc.Store(id="mig-efficiency-table-name", data=table_name),
        html.Div(id="mig-efficiency-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("mig-efficiency-tab-content", "children"),
    Input("mig-efficiency-tabs", "value"),
    State("mig-efficiency-available-gpus", "data")
)
def render_tab(tab, gpus):
    """Render appropriate controls for each tab"""
    
    print(f"🔧 render_tab called with tab={tab}, gpus={gpus}")
    
    common_controls = lambda tab_id: html.Div([
        html.Div([
            html.Label("GPU Index:", style={"marginRight": "5px"}),
            dcc.Dropdown(
                id=f"mig-{tab_id}-gpu-dropdown",
                options=[{"label": f"GPU {g}", "value": g} for g in gpus],
                value=gpus[0] if gpus else None,
                clearable=False,
                style={"width": "150px"}
            ),
            html.Label("Time Bucket:", style={"marginLeft": "15px", "marginRight": "5px"}),
            dcc.Input(
                id=f"mig-{tab_id}-time-bucket",
                value="1s",
                type="text",
                style={"width": "100px"}
            ),
            html.Button("Load", id=f"mig-{tab_id}-load", style={"marginLeft": "15px"})
        ], style={"display": "flex", "gap": "10px", "marginBottom": "15px", "alignItems": "center"}),
        dcc.Loading(
            html.Div([
                dcc.Graph(
                f"mig-{tab_id}-graph-inner",
                figure=go.Figure(layout={
                    "template": "plotly_dark",
                    "title": "Please select options and click Load"
                })
            )   
            ], id=f"mig-{tab_id}-graph")         
        )
    ])
    
    tab_map = {
        "hit-util": "hit-util",
        "profile-comp": "profile-comp",
        "l1-l2": "l1-l2",
        "correlation": "correlation",
        "temporal": "temporal",
        "efficiency-idx": "efficiency-idx",
        "misses-memory": "misses-memory"
    }
    
    return common_controls(tab_map.get(tab, "hit-util"))


# 🧩 TAB 1: Hit Ratio vs Utilization Scatter
@callback(
    Output("mig-hit-util-graph", "children"),
    Input("mig-hit-util-load", "n_clicks"),
    State("mig-hit-util-gpu-dropdown", "value"),
    State("mig-hit-util-time-bucket", "value"),
    State("mig-efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_hit_util(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_hit_util called: n={n}, gpu={gpu}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_hit_ratio_vs_utilization", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for Hit Ratio vs Utilization analysis.")
    
    df.columns = df.columns.str.lower()
    
    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=("L1 Hit Ratio vs Utilization", "L2 Hit Ratio vs Utilization")
    )
    
    profiles = df['gpu_i_profile'].unique()
    colors = px.colors.qualitative.Set2
    
    for idx, profile in enumerate(profiles):
        profile_data = df[df['gpu_i_profile'] == profile]
        color = colors[idx % len(colors)]
        
        # L1 scatter
        fig.add_trace(
            go.Scatter(
                x=profile_data['mig_utilization_pct'],
                y=profile_data['l1_hit_ratio'],
                mode='markers',
                name=f"{profile} (L1)",
                marker=dict(size=8, color=color, opacity=0.6),
                legendgroup=profile,
                showlegend=True
            ),
            row=1, col=1
        )
        
        # L2 scatter
        fig.add_trace(
            go.Scatter(
                x=profile_data['mig_utilization_pct'],
                y=profile_data['l2_hit_ratio'],
                mode='markers',
                name=f"{profile} (L2)",
                marker=dict(size=8, color=color, opacity=0.6),
                legendgroup=profile,
                showlegend=False
            ),
            row=1, col=2
        )
    
    fig.update_xaxes(title_text="MIG Utilization (%)", row=1, col=1)
    fig.update_xaxes(title_text="MIG Utilization (%)", row=1, col=2)
    fig.update_yaxes(title_text="L1 Hit Ratio", row=1, col=1)
    fig.update_yaxes(title_text="L2 Hit Ratio", row=1, col=2)
    
    fig.update_layout(
        title_text=f"Cache Hit Ratio vs MIG Utilization — GPU {gpu}",
        template='plotly_dark',
        height=600,
        hovermode='closest'
    )
    
    return dcc.Graph(figure=fig)


# 📊 TAB 2: Profile Comparison Boxplot
@callback(
    Output("mig-profile-comp-graph", "children"),
    Input("mig-profile-comp-load", "n_clicks"),
    State("mig-profile-comp-gpu-dropdown", "value"),
    State("mig-profile-comp-time-bucket", "value"),
    State("mig-efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_profile_comp(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_profile_comp called: n={n}, gpu={gpu}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_profile_comparison_stats", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for Profile Comparison.")
    
    df.columns = df.columns.str.lower()
    
    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=("L1 Hit Ratio Distribution", "L2 Hit Ratio Distribution")
    )
    
    profiles = sorted(df['gpu_i_profile'].unique())
    
    for profile in profiles:
        profile_data = df[df['gpu_i_profile'] == profile]
        
        # L1 boxplot
        fig.add_trace(
            go.Box(
                y=profile_data['l1_hit_ratio'],
                name=profile,
                boxmean='sd',
                legendgroup=profile,
                showlegend=True
            ),
            row=1, col=1
        )
        
        # L2 boxplot
        fig.add_trace(
            go.Box(
                y=profile_data['l2_hit_ratio'],
                name=profile,
                boxmean='sd',
                legendgroup=profile,
                showlegend=False
            ),
            row=1, col=2
        )
    
    fig.update_xaxes(title_text="MIG Profile", row=1, col=1)
    fig.update_xaxes(title_text="MIG Profile", row=1, col=2)
    fig.update_yaxes(title_text="L1 Hit Ratio", row=1, col=1)
    fig.update_yaxes(title_text="L2 Hit Ratio", row=1, col=2)
    
    fig.update_layout(
        title_text=f"Cache Hit Ratio Distribution by MIG Profile — GPU {gpu}",
        template='plotly_dark',
        height=600
    )
    
    return dcc.Graph(figure=fig)


# 🔄 TAB 3: L1 vs L2 Dependency
@callback(
    Output("mig-l1-l2-graph", "children"),
    Input("mig-l1-l2-load", "n_clicks"),
    State("mig-l1-l2-gpu-dropdown", "value"),
    State("mig-l1-l2-time-bucket", "value"),
    State("mig-efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_l1_l2(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_l1_l2 called: n={n}, gpu={gpu}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_l1_vs_l2_dependency", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for L1 vs L2 dependency analysis.")
    
    df.columns = df.columns.str.lower()
    
    # Create scatter plot with L2 dependency ratio as size
    fig = px.scatter(
        df,
        x='l1_hit_ratio',
        y='l2_hit_ratio',
        color='gpu_i_profile',
        size='l2_dependency_ratio',
        hover_data=['time_bucket', 'l1_miss_count', 'l2_miss_count'],
        labels={
            'l1_hit_ratio': 'L1 Hit Ratio',
            'l2_hit_ratio': 'L2 Hit Ratio',
            'gpu_i_profile': 'MIG Profile',
            'l2_dependency_ratio': 'L2 Dependency'
        },
        title=f"L1 vs L2 Cache Dependency by MIG Profile — GPU {gpu}",
        template='plotly_dark'
    )
    
    # Add diagonal reference line
    fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode='lines',
            line=dict(color='gray', dash='dash', width=1),
            showlegend=False,
            name='Equal Hit Ratio'
        )
    )
    
    fig.update_layout(height=600)
    fig.update_traces(marker=dict(line=dict(width=0.5, color='white')))
    
    return dcc.Graph(figure=fig)


# 🔥 TAB 4: Correlation Heatmap
@callback(
    Output("mig-correlation-graph", "children"),
    Input("mig-correlation-load", "n_clicks"),
    State("mig-correlation-gpu-dropdown", "value"),
    State("mig-correlation-time-bucket", "value"),
    State("mig-efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_correlation(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_correlation called: n={n}, gpu={gpu}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_correlation_matrix_data", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for correlation analysis.")
    
    df.columns = df.columns.str.lower()
    
    # Select numeric columns for correlation
    numeric_cols = [
        'mig_utilization_pct', 'mig_memory_util_pct', 'power_usage_w',
        'temperature_c', 'l1_hit_ratio', 'l2_hit_ratio',
        'total_cache_misses', 'total_cache_accesses', 'overall_hit_ratio'
    ]
    
    # Filter existing columns
    available_cols = [col for col in numeric_cols if col in df.columns]
    corr_df = df[available_cols].corr()
    
    fig = go.Figure(data=go.Heatmap(
        z=corr_df.values,
        x=corr_df.columns,
        y=corr_df.columns,
        colorscale='RdBu',
        zmid=0,
        text=np.round(corr_df.values, 2),
        texttemplate='%{text}',
        textfont={"size": 10},
        colorbar=dict(title="Correlation")
    ))
    
    fig.update_layout(
        title=f"Correlation Matrix: MIG Performance Metrics — GPU {gpu}",
        template='plotly_dark',
        # height=700,
        # width=800,
        xaxis={'side': 'bottom'},
        yaxis={'autorange': 'reversed'}
    )
    
    return dcc.Graph(figure=fig)


def format_plotly_time(time_str):
    try:
        dt = datetime.strptime(time_str.split('.')[0], '%Y-%m-%d %H:%M:%S')
    except ValueError:
        try:
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
        except Exception:
            return time_str
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')

# ⏱️ TAB 5: Temporal Stability
@callback(
    Output("mig-temporal-graph", "children"),
    Input("mig-temporal-load", "n_clicks"),
    Input("mig-temporal-graph-inner", "relayoutData"), 
    State("mig-temporal-gpu-dropdown", "value"),
    State("mig-temporal-time-bucket", "value"),
    State("mig-efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_temporal(load_clicks, relayoutData, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    
    ctx = dash.callback_context
    if not ctx.triggered:
        raise PreventUpdate
        
    triggered_id = ctx.triggered[0]["prop_id"].split(".")[0]

    start_iso, end_iso = None, None
    
    # 1. zoom event handling
    if triggered_id == "mig-temporal-graph-inner":
        if not relayoutData:
            raise PreventUpdate
        
        if 'xaxis.range[0]' in relayoutData and 'xaxis.range[1]' in relayoutData:
            start_iso = format_plotly_time(relayoutData['xaxis.range[0]'])
            end_iso = format_plotly_time(relayoutData['xaxis.range[1]'])
        else:
            raise PreventUpdate

    # 2. fire load button event
    elif triggered_id == "mig-temporal-load":
        
        # important parameters check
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

        # create regular time range
        start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
        end_iso = f"{e_date}T{e_time or '23:59'}:00Z"

    else:
        raise PreventUpdate

    # --- Data loading and rendering logic (triggered on any zoom/load) ---

    if start_iso is None or end_iso is None or gpu is None:
        raise PreventUpdate 

    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_temporal_stability", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for temporal stability analysis.", style={'padding': '20px'})
    
    df.columns = df.columns.str.lower()
    df['time_bucket'] = pd.to_datetime(df['time_bucket'], errors='coerce')

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=(f"L1 Hit Ratio: Rolling Mean & StdDev (GPU {gpu})", f"L2 Hit Ratio: Rolling Mean & StdDev (GPU {gpu})"),
        vertical_spacing=0.12
    )
    
    profiles = sorted(df['gpu_i_profile'].unique())
    colors = px.colors.qualitative.Set2
    
    for idx, profile in enumerate(profiles):
        profile_data = df[df['gpu_i_profile'] == profile].sort_values('time_bucket')
        color = colors[idx % len(colors)]
        
        # L1 rolling mean & band
        fig.add_trace(
            go.Scatter(x=profile_data['time_bucket'], y=profile_data['rolling_l1_mean'], name=f"{profile}",
                       mode='lines', line=dict(color=color, width=2), legendgroup=profile, showlegend=True),
            row=1, col=1
        )
        fig.add_trace(go.Scatter(x=profile_data['time_bucket'], y=profile_data['rolling_l1_mean'] + profile_data['rolling_l1_stddev'], 
                                 mode='lines', line=dict(width=0), showlegend=False, legendgroup=profile),
                      row=1, col=1)
        fig.add_trace(go.Scatter(x=profile_data['time_bucket'], y=profile_data['rolling_l1_mean'] - profile_data['rolling_l1_stddev'], 
                                 mode='lines', line=dict(width=0), fill='tonexty', fillcolor=color.replace('rgb', 'rgba').replace(')', ', 0.2)'),
                                 showlegend=False, legendgroup=profile),
                      row=1, col=1)
        
        # L2 rolling mean & band
        fig.add_trace(
            go.Scatter(x=profile_data['time_bucket'], y=profile_data['rolling_l2_mean'], name=f"{profile}",
                       mode='lines', line=dict(color=color, width=2), legendgroup=profile, showlegend=False),
            row=2, col=1
        )
        fig.add_trace(go.Scatter(x=profile_data['time_bucket'], y=profile_data['rolling_l2_mean'] + profile_data['rolling_l2_stddev'], 
                                 mode='lines', line=dict(width=0), showlegend=False, legendgroup=profile),
                      row=2, col=1)
        fig.add_trace(go.Scatter(x=profile_data['time_bucket'], y=profile_data['rolling_l2_mean'] - profile_data['rolling_l2_stddev'], 
                                 mode='lines', line=dict(width=0), fill='tonexty', fillcolor=color.replace('rgb', 'rgba').replace(')', ', 0.2)'),
                                 showlegend=False, legendgroup=profile),
                      row=2, col=1)
    
    fig.update_xaxes(title_text="Time", row=2, col=1)
    fig.update_yaxes(title_text="L1 Hit Ratio", row=1, col=1)
    fig.update_yaxes(title_text="L2 Hit Ratio", row=2, col=1)
    
    fig.update_layout(
        title_text=f"Temporal Stability Analysis",
        template='plotly_dark',
        height=800,
        hovermode='x unified'
    )

    # --- returning the graph ---
    return dcc.Graph(id="mig-temporal-graph-inner", figure=fig, config={"scrollZoom": True})



# ⚙️ TAB 6: Efficiency Index
@callback(
    Output("mig-efficiency-idx-graph", "children"),
    Input("mig-efficiency-idx-load", "n_clicks"),
    State("mig-efficiency-idx-gpu-dropdown", "value"),
    State("mig-efficiency-idx-time-bucket", "value"),
    State("mig-efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_efficiency_idx(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_efficiency_idx called: n={n}, gpu={gpu}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_efficiency_index", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for efficiency index analysis.")
    
    df.columns = df.columns.str.lower()
    df = df.sort_values('avg_efficiency_index', ascending=False)
    
    fig = go.Figure()
    
    # Main efficiency bar
    fig.add_trace(go.Bar(
        x=df['gpu_i_profile'],
        y=df['avg_efficiency_index'],
        name='Avg Efficiency Index',
        marker_color='#00d4ff',
        error_y=dict(
            type='data',
            symmetric=False,
            array=df['max_efficiency'] - df['avg_efficiency_index'],
            arrayminus=df['avg_efficiency_index'] - df['min_efficiency']
        ),
        text=np.round(df['avg_efficiency_index'], 3),
        textposition='outside'
    ))
    
    # Add hit ratio trace on secondary y-axis
    fig.add_trace(go.Scatter(
        x=df['gpu_i_profile'],
        y=df['avg_hit_ratio'],
        name='Avg Hit Ratio',
        mode='lines+markers',
        marker=dict(size=10, color='#ff6b6b'),
        line=dict(width=3),
        yaxis='y2'
    ))
    
    fig.update_layout(
        title=f"Combined Efficiency Index by MIG Profile — GPU {gpu}",
        xaxis_title="MIG Profile",
        yaxis=dict(title="Efficiency Index (Hit Ratio × Utilization)", side='left'),
        yaxis2=dict(title="Avg Hit Ratio", overlaying='y', side='right'),
        template='plotly_dark',
        height=600,
        showlegend=True,
        hovermode='x unified'
    )
    
    return dcc.Graph(figure=fig)


# 🧠 TAB 7: Misses per Memory Utilization
@callback(
    Output("mig-misses-memory-graph", "children"),
    Input("mig-misses-memory-load", "n_clicks"),
    State("mig-misses-memory-gpu-dropdown", "value"),
    State("mig-misses-memory-time-bucket", "value"),
    State("mig-efficiency-table-name", "data"),
    State("start-date", "date"),
    State("start-time", "value"),
    State("end-date", "date"),
    State("end-time", "value"),
    prevent_initial_call=True
)
def update_misses_memory(n, gpu, time_bucket, table_name, s_date, s_time, e_date, e_time):
    print(f"🔧 update_misses_memory called: n={n}, gpu={gpu}")
    
    if not n or gpu is None:
        raise PreventUpdate
    
    selected = {
        "gpu_index": int(gpu),
        "time_bucket": time_bucket or "1s"
    }
    
    start_iso = f"{s_date}T{s_time or '00:00'}:00Z"
    end_iso = f"{e_date}T{e_time or '23:59'}:00Z"
    
    base_table = table_name.replace("_v1", "").replace("_agg", "")
    df, _ = load_data("compute_misses_per_memory_utilization", base_table, selected, start_iso, end_iso)
    
    if df.empty:
        return html.Div("⚠️ No data available for misses per memory utilization analysis.")
    
    df.columns = df.columns.str.lower()
    
    
    profiles = sorted(df['gpu_i_profile'].unique())
    colors = px.colors.qualitative.Set2
    
    for idx, profile in enumerate(profiles):
        profile_data = df[df['gpu_i_profile'] == profile]
        color = colors[idx % len(colors)]
        
        fig = go.Figure()

        # Total misses scatter
        fig.add_trace(
            go.Scatter(
                x=profile_data['mig_memory_util_pct'],
                y=profile_data['total_cache_misses'],
                mode='markers',
                name=profile,
                marker=dict(size=8, color=color, opacity=0.6),
                legendgroup=profile,
                showlegend=True
            )
        )
        
    fig.update_xaxes(title_text="Memory Utilization (%)")
    fig.update_yaxes(title_text="Total Cache Misses")
    
    fig.update_layout(
        title_text=f"Cache Misses vs Memory Utilization — GPU {gpu}",
        template='plotly_dark',
        height=600,
        hovermode='closest'
    )
    
    return dcc.Graph(figure=fig)