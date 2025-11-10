<<<<<<< HEAD
import pandas as pd
from dash import Dash, dcc, html, Input, Output, State, callback_context
from dash.exceptions import PreventUpdate
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)

from telemetry_dashboard.backend.aggregations.cache_efficiency_queries import CacheEfficiencyQueries

TIME_BUCKET = '1s'

aggregations = CacheEfficiencyQueries()
available_gpus = aggregations.get_available_gpus()

def unwrap_streaming_result(result):
    """if the tuple (stats, df) is returned, we return df"""
    if isinstance(result, tuple):
        # assume last element or first element is df depending on decorator implementation
        # try to find first pd.DataFrame inside tuple
        for r in result:
            if isinstance(r, pd.DataFrame):
                return r
        # fallback
        return result[0]
    return result

def compute_timebucketed_global(gpu_index):
    res = aggregations.compute_cache_timebucketed(gpu_index, time_bucket=TIME_BUCKET)
    return unwrap_streaming_result(res)

def compute_scatter_global(gpu_index):
    res = aggregations.compute_cache_scatter(gpu_index, time_bucket=TIME_BUCKET)
    return unwrap_streaming_result(res)

def compute_anomalies_global(gpu_index):
    res = aggregations.compute_anomalies(gpu_index, time_bucket=TIME_BUCKET)
    return unwrap_streaming_result(res)


app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "Cache ↔ Compute Efficiency"

app.layout = html.Div([
    html.H2("Cache Hits / Misses ↔ Compute Efficiency", style={"textAlign": "center"}),
    html.Div([
        html.Label("GPU Index:"),
        dcc.Dropdown(
            id="gpu-dropdown",
            options=[{"label": g, "value": g} for g in available_gpus],
            value=available_gpus[0] if available_gpus else None,
            clearable=False,
            style={"width":"180px"}
        ),
        html.Label("Time bucket:"),
        dcc.Input(id="time-bucket-input", value=TIME_BUCKET, type="text", style={"marginLeft":"8px"})
    ], style={"display":"flex", "gap":"12px", "alignItems":"center", "justifyContent":"center", "marginBottom":"12px"}),

    dcc.Tabs(id="tabs", value="dual", children=[
        dcc.Tab(label="Dual-axis: Hit Ratio vs Utilization", value="dual"),
        dcc.Tab(label="Scatter: Hit Ratio vs Warp Efficiency", value="scatter"),
        dcc.Tab(label="Anomalies (L1 miss spikes / Util drop)", value="anomalies"),
    ]),
    html.Div(id="tab-content", style={"marginTop":"12px"})
])

@app.callback(Output("tab-content", "children"),
              [Input("tabs", "value"),
               Input("gpu-dropdown", "value"),
               Input("time-bucket-input", "value")])
def render_tab(tab, gpu_index, time_bucket):
    if gpu_index is None:
        raise PreventUpdate

    global TIME_BUCKET
    if time_bucket:
        TIME_BUCKET = time_bucket

    if tab == "dual":
        df = compute_timebucketed_global(gpu_index)

        if df is None or df.empty:
            return html.Div("no suitable data to display in dual-axis chart.")

        # ensure time column
        if 'time_bucket' in df.columns:
            df['time_bucket'] = pd.to_datetime(df['time_bucket'], errors='coerce')

        # use L1 hit Rate and GPU utilization
        y1 = df['l1_hit_ratio']
        y2 = df['gpu_utilization_pct']

        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=y1, name='L1 Hit Ratio', mode='lines+markers'), secondary_y=False)
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=y2, name='GPU Utilization (%)', mode='lines'), secondary_y=True)

        fig.update_xaxes(title_text="Time")
        fig.update_yaxes(title_text="L1 Hit Ratio (0-1)", secondary_y=False)
        fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)
        fig.update_layout(title_text=f"L1 Hit Ratio ↔ GPU Utilization — GPU {gpu_index}", hovermode='x unified')

        return dcc.Graph(figure=fig)

    elif tab == "scatter":
        df = compute_scatter_global(gpu_index)
        if df is None or df.empty:
            return html.Div("no suitable data to display in scatter plot.")

        # color by timestamp numeric
        df['ts_numeric'] = pd.to_datetime(df['time_bucket']).view('int64') // 10**9
        fig = px.scatter(
            df,
            x='l1_hit_ratio',
            y='warp_execution_efficiency_pct',
            color='ts_numeric',
            labels={'l1_hit_ratio':'L1 Hit Ratio', 'warp_execution_efficiency_pct':'Warp Execution Efficiency (%)', 'ts_numeric':'time'},
            title=f"Hit Ratio vs Warp Efficiency — GPU {gpu_index}",
            hover_data=['time_bucket']
        )
        return dcc.Graph(figure=fig)

    elif tab == "anomalies":
        df = compute_anomalies_global(gpu_index)
        if df is None or df.empty:
            return html.Div("no suitable data to display in anomalies chart.")

        # plot l1_miss_ratio and utilization with anomaly markers
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=df['l1_miss_ratio'], name='L1 Miss Ratio', mode='lines'), secondary_y=False)
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=df['gpu_utilization_pct'], name='GPU Utilization (%)', mode='lines'), secondary_y=True)

        # highlight anomalies
        anomalies = df[df['anomaly']]
        if not anomalies.empty:
            fig.add_trace(go.Scatter(
                x=anomalies['time_bucket'],
                y=anomalies['l1_miss_ratio'],
                mode='markers',
                marker=dict(size=10, symbol='x'),
                name='L1 miss spike'
            ), secondary_y=False)
            fig.add_trace(go.Scatter(
                x=anomalies['time_bucket'],
                y=anomalies['gpu_utilization_pct'],
                mode='markers',
                marker=dict(size=10, symbol='diamond'),
                name='Util drop'
            ), secondary_y=True)

        fig.update_layout(title_text=f"Anomalies — GPU {gpu_index}")
        fig.update_xaxes(title_text="Time")
        fig.update_yaxes(title_text="L1 Miss Ratio", secondary_y=False)
        fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)

        return dcc.Graph(figure=fig)

@app.callback(
    Output("time-bucket-input", "value"),
    Input("time-bucket-input", "value")
)
def normalize_timebucket_input(val):
    # optional: sanitize into something like '1s' or '500ms'
    if not val:
        raise PreventUpdate
    return val

if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
=======
import pandas as pd
from dash import Dash, dcc, html, Input, Output, State, callback_context
from dash.exceptions import PreventUpdate
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.append(BASE_DIR)

from telemetry_dashboard.backend.aggregations.cache_efficiency_queries import CacheEfficiencyQueries

TIME_BUCKET = '1s'

aggregations = CacheEfficiencyQueries()
available_gpus = aggregations.get_available_gpus()

def unwrap_streaming_result(result):
    """if the tuple (stats, df) is returned, we return df"""
    if isinstance(result, tuple):
        # assume last element or first element is df depending on decorator implementation
        # try to find first pd.DataFrame inside tuple
        for r in result:
            if isinstance(r, pd.DataFrame):
                return r
        # fallback
        return result[0]
    return result

def compute_timebucketed_global(gpu_index):
    res = aggregations.compute_cache_timebucketed(gpu_index, time_bucket=TIME_BUCKET)
    return unwrap_streaming_result(res)

def compute_scatter_global(gpu_index):
    res = aggregations.compute_cache_scatter(gpu_index, time_bucket=TIME_BUCKET)
    return unwrap_streaming_result(res)

def compute_anomalies_global(gpu_index):
    res = aggregations.compute_anomalies(gpu_index, time_bucket=TIME_BUCKET)
    return unwrap_streaming_result(res)


app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "Cache ↔ Compute Efficiency"

app.layout = html.Div([
    html.H2("Cache Hits / Misses ↔ Compute Efficiency", style={"textAlign": "center"}),
    html.Div([
        html.Label("GPU Index:"),
        dcc.Dropdown(
            id="gpu-dropdown",
            options=[{"label": g, "value": g} for g in available_gpus],
            value=available_gpus[0] if available_gpus else None,
            clearable=False,
            style={"width":"180px"}
        ),
        html.Label("Time bucket:"),
        dcc.Input(id="time-bucket-input", value=TIME_BUCKET, type="text", style={"marginLeft":"8px"})
    ], style={"display":"flex", "gap":"12px", "alignItems":"center", "justifyContent":"center", "marginBottom":"12px"}),

    dcc.Tabs(id="tabs", value="dual", children=[
        dcc.Tab(label="Dual-axis: Hit Ratio vs Utilization", value="dual"),
        dcc.Tab(label="Scatter: Hit Ratio vs Warp Efficiency", value="scatter"),
        dcc.Tab(label="Anomalies (L1 miss spikes / Util drop)", value="anomalies"),
    ]),
    html.Div(id="tab-content", style={"marginTop":"12px"})
])

@app.callback(Output("tab-content", "children"),
              [Input("tabs", "value"),
               Input("gpu-dropdown", "value"),
               Input("time-bucket-input", "value")])
def render_tab(tab, gpu_index, time_bucket):
    if gpu_index is None:
        raise PreventUpdate

    global TIME_BUCKET
    if time_bucket:
        TIME_BUCKET = time_bucket

    if tab == "dual":
        df = compute_timebucketed_global(gpu_index)

        if df is None or df.empty:
            return html.Div("no suitable data to display in dual-axis chart.")

        # ensure time column
        if 'time_bucket' in df.columns:
            df['time_bucket'] = pd.to_datetime(df['time_bucket'], errors='coerce')

        # use L1 hit Rate and GPU utilization
        y1 = df['l1_hit_ratio']
        y2 = df['gpu_utilization_pct']

        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=y1, name='L1 Hit Ratio', mode='lines+markers'), secondary_y=False)
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=y2, name='GPU Utilization (%)', mode='lines'), secondary_y=True)

        fig.update_xaxes(title_text="Time")
        fig.update_yaxes(title_text="L1 Hit Ratio (0-1)", secondary_y=False)
        fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)
        fig.update_layout(title_text=f"L1 Hit Ratio ↔ GPU Utilization — GPU {gpu_index}", hovermode='x unified')

        return dcc.Graph(figure=fig)

    elif tab == "scatter":
        df = compute_scatter_global(gpu_index)
        if df is None or df.empty:
            return html.Div("no suitable data to display in scatter plot.")

        # color by timestamp numeric
        df['ts_numeric'] = pd.to_datetime(df['time_bucket']).view('int64') // 10**9
        fig = px.scatter(
            df,
            x='l1_hit_ratio',
            y='warp_execution_efficiency_pct',
            color='ts_numeric',
            labels={'l1_hit_ratio':'L1 Hit Ratio', 'warp_execution_efficiency_pct':'Warp Execution Efficiency (%)', 'ts_numeric':'time'},
            title=f"Hit Ratio vs Warp Efficiency — GPU {gpu_index}",
            hover_data=['time_bucket']
        )
        return dcc.Graph(figure=fig)

    elif tab == "anomalies":
        df = compute_anomalies_global(gpu_index)
        if df is None or df.empty:
            return html.Div("no suitable data to display in anomalies chart.")

        # plot l1_miss_ratio and utilization with anomaly markers
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=df['l1_miss_ratio'], name='L1 Miss Ratio', mode='lines'), secondary_y=False)
        fig.add_trace(go.Scatter(x=df['time_bucket'], y=df['gpu_utilization_pct'], name='GPU Utilization (%)', mode='lines'), secondary_y=True)

        # highlight anomalies
        anomalies = df[df['anomaly']]
        if not anomalies.empty:
            fig.add_trace(go.Scatter(
                x=anomalies['time_bucket'],
                y=anomalies['l1_miss_ratio'],
                mode='markers',
                marker=dict(size=10, symbol='x'),
                name='L1 miss spike'
            ), secondary_y=False)
            fig.add_trace(go.Scatter(
                x=anomalies['time_bucket'],
                y=anomalies['gpu_utilization_pct'],
                mode='markers',
                marker=dict(size=10, symbol='diamond'),
                name='Util drop'
            ), secondary_y=True)

        fig.update_layout(title_text=f"Anomalies — GPU {gpu_index}")
        fig.update_xaxes(title_text="Time")
        fig.update_yaxes(title_text="L1 Miss Ratio", secondary_y=False)
        fig.update_yaxes(title_text="GPU Utilization (%)", secondary_y=True)

        return dcc.Graph(figure=fig)

@app.callback(
    Output("time-bucket-input", "value"),
    Input("time-bucket-input", "value")
)
def normalize_timebucket_input(val):
    # optional: sanitize into something like '1s' or '500ms'
    if not val:
        raise PreventUpdate
    return val

if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
>>>>>>> d12479d6a5ee7deab3deb0d69e7deb20ab0f711b
