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
import sys
import os

# Import backend aggregations
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)

try:
    from telemetry_dashboard.backend.aggregations.cache_efficiency_queries import CacheEfficiencyQueries
    BACKEND_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Could not import CacheEfficiencyQueries: {e}")
    BACKEND_AVAILABLE = False

# Global time bucket
TIME_BUCKET = '1s'


def unwrap_streaming_result(result):
    """If the tuple (stats, df) is returned, we return df"""
    if isinstance(result, tuple):
        for r in result:
            if isinstance(r, pd.DataFrame):
                return r
        return result[0]
    return result


def render(ctx):
    """
    Main render function called by app.py
    ctx contains: {"table": table_name, "table_name": display_name}
    """
    table_name = ctx.get("table", "gpu_cache_telemetry_v1")
    
    if not BACKEND_AVAILABLE:
        return html.Div([
            html.H3("⚠️ Cache Efficiency Backend Not Available", style={"color": "red"}),
            html.P("Could not load CacheEfficiencyQueries module.")
        ])
    
    # Initialize backend
    try:
        aggregations = CacheEfficiencyQueries()
        available_gpus = aggregations.get_available_gpus()
        print(f"📋 Cache Efficiency Dashboard loaded with GPUs: {available_gpus}")
    except Exception as e:
        print(f"⚠️ Failed to initialize backend: {e}")
        available_gpus = []
    
    return html.Div([
        html.H2("Cache Hits/Misses ↔ Compute Efficiency", style={"textAlign": "center"}),
        
        html.Div([
            html.Label("GPU Index:", style={"marginRight": "5px"}),
            dcc.Dropdown(
                id="cache-gpu-dropdown",
                options=[{"label": f"GPU {g}", "value": g} for g in available_gpus],
                value=available_gpus[0] if available_gpus else None,
                clearable=False,
                style={"width": "180px"}
            ),
            html.Label("Time Bucket:", style={"marginLeft": "15px", "marginRight": "5px"}),
            dcc.Input(
                id="cache-time-bucket-input",
                value=TIME_BUCKET,
                type="text",
                style={"width": "100px"}
            ),
        ], style={
            "display": "flex",
            "gap": "12px",
            "alignItems": "center",
            "justifyContent": "center",
            "marginBottom": "20px"
        }),
        
        dcc.Tabs(id="cache-tabs", value="dual", children=[
            dcc.Tab(label="Dual-axis: Hit Ratio vs Utilization", value="dual"),
            dcc.Tab(label="Scatter: Hit Ratio vs Warp Efficiency", value="scatter"),
            dcc.Tab(label="Anomalies (L1 miss spikes / Util drop)", value="anomalies"),
        ]),
        
        dcc.Store(id="cache-available-gpus", data=available_gpus),
        
        html.Div(id="cache-tab-content", style={"marginTop": "20px"})
    ])


@callback(
    Output("cache-tab-content", "children"),
    [Input("cache-tabs", "value"),
     Input("cache-gpu-dropdown", "value"),
     Input("cache-time-bucket-input", "value")]
)
def render_tab(tab, gpu_index, time_bucket):
    """Render appropriate graph for each tab"""
    
    if gpu_index is None:
        raise PreventUpdate
    
    if not BACKEND_AVAILABLE:
        return html.Div("⚠️ Backend not available")
    
    # Update global time bucket
    global TIME_BUCKET
    if time_bucket:
        TIME_BUCKET = time_bucket
    
    try:
        aggregations = CacheEfficiencyQueries()
        
        if tab == "dual":
            return render_dual_axis(aggregations, gpu_index, TIME_BUCKET)
        elif tab == "scatter":
            return render_scatter(aggregations, gpu_index, TIME_BUCKET)
        elif tab == "anomalies":
            return render_anomalies(aggregations, gpu_index, TIME_BUCKET)
        
    except Exception as e:
        print(f"❌ Error rendering tab {tab}: {e}")
        import traceback
        traceback.print_exc()
        return html.Div([
            html.H4("Error loading data", style={"color": "red"}),
            html.Pre(str(e))
        ])
    
    return html.Div("Select a tab")


def render_dual_axis(aggregations, gpu_index, time_bucket):
    """Render dual-axis chart: L1 Hit Ratio vs GPU Utilization"""
    
    result = aggregations.compute_cache_timebucketed(gpu_index, time_bucket=time_bucket)
    df = unwrap_streaming_result(result)
    
    if df is None or df.empty:
        return html.Div("⚠️ No data available for dual-axis chart.")
    
    # Convert columns to lowercase for consistency
    df.columns = df.columns.str.lower()
    
    # Ensure time column
    if 'time_bucket' in df.columns:
        df['time_bucket'] = pd.to_datetime(df['time_bucket'], errors='coerce')
    
    # Use L1 hit ratio and GPU utilization
    y1 = df.get('l1_hit_ratio', df.get('l1_hit_rate', []))
    y2 = df.get('gpu_utilization_pct', df.get('gpu_utilization', []))
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'],
            y=y1,
            name='L1 Hit Ratio',
            mode='lines+markers',
            line=dict(color='#00d4ff', width=2),
            marker=dict(size=6)
        ),
        secondary_y=False
    )
    
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'],
            y=y2,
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
        title_text=f"L1 Hit Ratio ↔ GPU Utilization — GPU {gpu_index}",
        hovermode='x unified',
        template='plotly_dark',
        height=600
    )
    
    return dcc.Graph(figure=fig)


def render_scatter(aggregations, gpu_index, time_bucket):
    """Render scatter plot: Hit Ratio vs Warp Efficiency"""
    
    result = aggregations.compute_cache_scatter(gpu_index, time_bucket=time_bucket)
    df = unwrap_streaming_result(result)
    
    if df is None or df.empty:
        return html.Div("⚠️ No data available for scatter plot.")
    
    # Convert columns to lowercase
    df.columns = df.columns.str.lower()
    
    # Color by timestamp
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
        title=f"Hit Ratio vs Warp Efficiency — GPU {gpu_index}",
        hover_data=['time_bucket'],
        template='plotly_dark'
    )
    
    fig.update_layout(height=600)
    fig.update_traces(marker=dict(size=8, line=dict(width=0.5, color='white')))
    
    return dcc.Graph(figure=fig)


def render_anomalies(aggregations, gpu_index, time_bucket):
    """Render anomalies chart: L1 miss spikes and utilization drops"""
    
    result = aggregations.compute_anomalies(gpu_index, time_bucket=time_bucket)
    df = unwrap_streaming_result(result)
    
    if df is None or df.empty:
        return html.Div("⚠️ No data available for anomalies chart.")
    
    # Convert columns to lowercase
    df.columns = df.columns.str.lower()
    
    # Ensure time column
    if 'time_bucket' in df.columns:
        df['time_bucket'] = pd.to_datetime(df['time_bucket'], errors='coerce')
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    # Base lines
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'],
            y=df['l1_miss_ratio'],
            name='L1 Miss Ratio',
            mode='lines',
            line=dict(color='#ffa500', width=2)
        ),
        secondary_y=False
    )
    
    fig.add_trace(
        go.Scatter(
            x=df['time_bucket'],
            y=df['gpu_utilization_pct'],
            name='GPU Utilization (%)',
            mode='lines',
            line=dict(color='#00d4ff', width=2)
        ),
        secondary_y=True
    )
    
    # Highlight anomalies
    anomalies = df[df['anomaly'] == True]
    
    if not anomalies.empty:
        fig.add_trace(
            go.Scatter(
                x=anomalies['time_bucket'],
                y=anomalies['l1_miss_ratio'],
                mode='markers',
                marker=dict(size=12, symbol='x', color='red', line=dict(width=2)),
                name='L1 Miss Spike',
                showlegend=True
            ),
            secondary_y=False
        )
        
        fig.add_trace(
            go.Scatter(
                x=anomalies['time_bucket'],
                y=anomalies['gpu_utilization_pct'],
                mode='markers',
                marker=dict(size=12, symbol='diamond', color='yellow', line=dict(width=2, color='orange')),
                name='Util Drop',
                showlegend=True
            ),
            secondary_y=True
        )
    
    fig.update_layout(
        title_text=f"Anomalies Detection — GPU {gpu_index}",
        template='plotly_dark',
        height=600,
        hovermode='x unified'
    )
    fig.update_xaxes(title_text="Time")
    fig.update_yaxes(title_text="L1 Miss Ratio", secondary_y=False)
    fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)
    
    return dcc.Graph(figure=fig)