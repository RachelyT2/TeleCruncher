# --- Global Time Bucket Parameter ---
TIME_BUCKET = '0.5s'  

# --- Dash / pandas imports ---
import pandas as pd
from dash import Dash, dcc, html, Input, Output
import plotly.express as px
import plotly.graph_objects as go
from dash.exceptions import PreventUpdate
import os, sys
import plotly.colors as pc

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.io.influx_reader import InfluxReader
from src.visualization.aggregations.simple_aggregation import *

aggregations = SimpleAggregations()

# --- Read data ---
reader = InfluxReader()
query = """
SELECT *
FROM gpu_mig_telemetry_v1
ORDER BY time ASC
LIMIT 20000
"""
df = reader.query(query)

if 'time' not in df.columns:
    raise RuntimeError("No 'time' column returned from InfluxReader")
df['time'] = pd.to_datetime(df['time'], unit='ns', errors='coerce')

def convert_value_bits(val):
    if pd.isna(val): return None
    if val is True or str(val).lower() == 'true': return 1.0
    if val is False or str(val).lower() == 'false': return 0.0
    try:
        if isinstance(val, (bytes, bytearray)):
            return float(int.from_bytes(val, byteorder='little', signed=False))
    except: pass
    try:
        s = str(val)
        if s.startswith(('0x','0X')): return float(int(s,16))
    except: pass
    try: return float(val)
    except: return None

def unwrap_streaming_result(result):
    """Unwrap tuple (stats, dataframe) returned by streaming decorators."""
    if isinstance(result, tuple):
        # Return the last element (usually the dataframe)
        return result[0]
    return result

df['value_numeric'] = df['value_bits'].apply(convert_value_bits)
df['gpu_index'] = pd.to_numeric(df.get('gpu_index'), errors='coerce')
df['gpu_i_profile'] = df.get('gpu_i_profile').astype(str)
df['gpu_i_id'] = df.get('gpu_i_id').astype(str)
df['instance_key'] = df['gpu_i_profile'] + "_id_" + df['gpu_i_id']

available_metrics = sorted(df['metric_id'].dropna().unique())
available_gpus = sorted(df['gpu_index'].dropna().unique())
available_profiles = sorted(df['gpu_i_profile'].dropna().unique())

# --- Apply global time bucket ---
df['time_bucket'] = df['time'].dt.floor(TIME_BUCKET)

# --- Pass TIME_BUCKET to compute functions ---
def compute_tab1_agg_global(df_local, metric, gpu, profile=None):
    agg = aggregations.compute_tab1_agg(df_local, metric, gpu, profile)
    agg = unwrap_streaming_result(agg)
    return agg

def compute_tab2_efficiency_global(df_local, selected_gpu):
    agg = aggregations.compute_tab2_efficiency(df_local, selected_gpu)
    agg = unwrap_streaming_result(agg)
    return agg

def compute_tab3_wide_global(df_local, selected_gpu):
    agg = aggregations.compute_tab3_wide(df_local, selected_gpu, time_bucket=TIME_BUCKET)
    agg = unwrap_streaming_result(agg)
    return agg

def compute_tab5_wide_global(df_local, gpu_index):
    agg = aggregations.compute_tab5_wide(df_local, gpu_index, time_bucket=TIME_BUCKET)
    agg = unwrap_streaming_result(agg)
    return agg

def compute_tab6_heatmap_global(df_local, metric):
    agg = aggregations.compute_tab6_heatmap(df_local, metric)
    agg = unwrap_streaming_result(agg)
    return agg

def compute_tab7_radar_global(df_local, selected_gpu):
    agg = aggregations.compute_tab7_radar(df_local, selected_gpu)
    agg = unwrap_streaming_result(agg)
    return agg

def compute_tab8_box_global(df_local, selected_metric, selected_gpu):
    agg = aggregations.compute_tab8_box(df_local, selected_metric, selected_gpu)
    agg = unwrap_streaming_result(agg)
    return agg

# --- Dash app ---
app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "GPU MIG Telemetry"

# --- Layout ---
app.layout = html.Div([
    html.H2("GPU MIG Telemetry — Dashboard", style={"textAlign": "center"}),

    dcc.Tabs(id="tabs", value="tab1", children=[
        dcc.Tab(label="Time Series", value="tab1"),
        dcc.Tab(label="Performance per Watt", value="tab2"),
        dcc.Tab(label="Thermal Stress Curve", value="tab3"),
        dcc.Tab(label="Memory vs Power", value="tab5"),
        dcc.Tab(label="Utilization Heatmap", value="tab6"),
        dcc.Tab(label="Radar Chart", value="tab7"),
        dcc.Tab(label="Power Usage Variance", value="tab8"),
    ]),
    html.Div(id="tab-content", style={"marginTop": "16px"})
])

# --- Render tabs ---
@app.callback(Output("tab-content", "children"), Input("tabs", "value"))
def render_tab(tab):
    # tab 1 - time series
    if tab == "tab1":
        return html.Div([
            html.Div([
                html.Label("Metric:"),
                dcc.Dropdown(
                    id="metric-dropdown",
                    options=[{"label": m, "value": m} for m in available_metrics],
                    value=available_metrics[0] if available_metrics else None,
                    style={"width": "200px", "marginRight": "10px"}
                ),
                html.Label("GPU Index:"),
                dcc.Dropdown(
                    id="gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in available_gpus],
                    value=available_gpus[0] if available_gpus else None,
                    style={"width": "120px", "marginRight": "10px"}
                ),
                html.Label("Profile:"),
                dcc.Dropdown(
                    id="profile-dropdown",
                    options=[{"label": p, "value": p} for p in available_profiles],
                    value=None,
                    style={"width": "200px"}
                ),
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px"}),

            html.Div(id="tab1-graph")
        ])

    # tab 2 - performance per watt
    elif tab == "tab2":
        return html.Div([
            # Dropdown to select GPU Index
            html.Div([
                html.Label("GPU Index:"),
                dcc.Dropdown(
                    id="tab2-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in available_gpus],
                    value=available_gpus[0] if available_gpus else None,
                    clearable=False,
                    style={"width": "150px", "marginBottom": "15px"}
                )
            ]),

            # Div for the graph
            html.Div(id="tab2-graph-container")
        ])


    # tab 3 - thermal stress curve with dropdown for GPU index
    elif tab == "tab3":
        return html.Div([
            html.Div([
                html.Label("GPU Index:"),
                dcc.Dropdown(
                    id="tab3-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in available_gpus],
                    value=available_gpus[0] if available_gpus else None,
                    clearable=False,
                    style={"width": "150px", "marginBottom": "15px"}
                )
            ]),
            html.Div(id="tab3-graph")
        ])

    # tab 5 - memory vs power
    elif tab == "tab5":
        return html.Div([
            # Dropdown to select GPU Index
            html.Div([
                html.Label("GPU Index:"),
                dcc.Dropdown(
                    id="tab5-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in available_gpus],
                    value=available_gpus[0] if available_gpus else None,
                    clearable=False,
                    style={"width": "150px", "marginBottom": "15px"}
                )
            ]),

            # Div for the graph
            html.Div(id="tab5-graph-container")
        ])

    # tab 6 - Utilization Heatmap with Dropdown
    elif tab == "tab6":
        return html.Div([
            # Dropdown to select Metric
            html.Div([
                html.Label("Metric:"),
                dcc.Dropdown(
                    id="tab6-metric-dropdown",
                    options=[{"label": m, "value": m} for m in available_metrics],
                    value="GPU_UTILIZATION",
                    clearable=False,
                    style={"width": "250px", "marginBottom": "15px"}
                )
            ]),

            # Div for the graph
            html.Div(id="tab6-heatmap-container")
        ])

    # tab 7 - Radar Chart with dropdown for GPU
    elif tab == "tab7":
        return html.Div([
            # Dropdown to select GPU
            html.Div([
                html.Label("GPU Index:"),
                dcc.Dropdown(
                    id="tab7-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in available_gpus],
                    value=available_gpus[0] if available_gpus else None,
                    clearable=False,
                    style={"width": "150px", "marginBottom": "15px"}
                )
            ]),
            # Div for the radar graph
            html.Div(id="tab7-graph-container")
        ])


    elif tab == "tab8":
        return html.Div([
            html.Div([
                html.Label("Metric:"),
                dcc.Dropdown(
                    id="tab8-metric-dropdown",
                    options=[{"label": m, "value": m} for m in available_metrics],
                    value="POWER_USAGE",
                    clearable=False,
                    style={"width": "200px", "marginRight": "20px"}
                ),
                html.Label("Device ID:"),
                dcc.Dropdown(
                    id="tab8-gpu-dropdown",
                    options=[{"label": str(g), "value": g} for g in available_gpus],
                    value=available_gpus[0] if available_gpus else None,
                    clearable=False,
                    style={"width": "150px"}
                ),
            ], style={"display": "flex", "gap": "10px", "marginBottom": "15px"}),

            html.Div(id="tab8-graph-container")
        ])


# --- Update Tab 1 graph dynamically ---
@app.callback(
    Output("tab1-graph", "children"),
    [Input("metric-dropdown", "value"),
     Input("gpu-dropdown", "value"),
     Input("profile-dropdown", "value")]
)
def update_tab1_graph(metric, gpu, profile):
    if metric is None or gpu is None:
        raise PreventUpdate
    
    df_local = df.copy()
    agg = compute_tab1_agg_global(df_local, metric, gpu, profile)
    
    if agg is None or agg.empty:
        return html.Div("no data found for the selected combination.")

    fig = px.line(agg, x='time', y='value_numeric', color='instance_key',
                  title=f"{metric} over time — GPU {gpu} {'| profile='+profile if profile else ''}")
    fig.update_layout(hovermode='x unified')
    return dcc.Graph(figure=fig)

# --- Update Tab 3 graph dynamically ---
@app.callback(
    Output("tab3-graph", "children"),
    Input("tab3-gpu-dropdown", "value")
)
def update_tab3_graph(selected_gpu):
    if selected_gpu is None:
        raise PreventUpdate

    df_local = df.copy()
    df_wide = compute_tab3_wide_global(df_local, selected_gpu)

    if df_wide is None or df_wide.empty:
        return html.Div("Indicators for calculating efficiency are lacking. (GPU_UTILIZATION, TEMPERATURE).")

    fig = px.scatter(
        df_wide,
        x='GPU_UTILIZATION',
        y='TEMPERATURE',
        color='gpu_i_profile',
        size_max=10,
        title=f"Temperature vs GPU Utilization — GPU {selected_gpu}"
    )
    return dcc.Graph(figure=fig)

# --- Update Tab 5 graph dynamically ---
@app.callback(
    Output("tab5-graph-container", "children"),
    Input("tab5-gpu-dropdown", "value")
)
def update_tab5_graph(gpu_index):
    if gpu_index is None:
        raise PreventUpdate

    df_local = df.copy()
    df_wide = compute_tab5_wide_global(df_local, gpu_index)

    if df_wide is None or df_wide.empty:
        return html.Div("Indicators for calculating efficiency are lacking. (MEMORY_UTILIZATION, POWER_USAGE).")

    fig = px.scatter(
        df_wide,
        x='MEMORY_UTILIZATION',
        y='POWER_USAGE',
        color='gpu_i_profile',
        title=f"Memory vs Power Usage by Profile — GPU {gpu_index}"
    )
    return dcc.Graph(figure=fig)

@app.callback(
    Output("tab2-graph-container", "children"),
    Input("tab2-gpu-dropdown", "value")
)
def update_tab2_graph(selected_gpu):
    if selected_gpu is None:
        raise PreventUpdate

    df_eff = compute_tab2_efficiency_global(df.copy(), selected_gpu)

    if df_eff is None or df_eff.empty:
        return html.Div("Indicators for calculating efficiency are lacking")

    fig = px.bar(
        df_eff,
        x='gpu_i_profile',
        y='efficiency',
        color='gpu_i_id',
        barmode='group',
        title=f"Performance per Watt by Profile — GPU {selected_gpu}"
    )
    return dcc.Graph(figure=fig)


@app.callback(
    Output("tab6-heatmap-container", "children"),
    Input("tab6-metric-dropdown", "value")
)
def update_tab6_heatmap(metric):
    if metric is None:
        raise PreventUpdate

    heatmap_df = compute_tab6_heatmap_global(df.copy(), metric)

    fig = px.density_heatmap(
        heatmap_df,
        x=heatmap_df['gpu_index'].astype(str),
        y='gpu_i_profile',
        z='value_numeric',
        color_continuous_scale='Viridis',
        labels={'x': 'Device ID', 'y': 'Profile', 'value_numeric': f'Average {metric}'},
        title=f"Average {metric} per GPU and Profile"
    )

    return dcc.Graph(figure=fig)


@app.callback(
    Output("tab7-graph-container", "children"),
    Input("tab7-gpu-dropdown", "value")
)
def update_tab7_radar(selected_gpu):
    if selected_gpu is None:
        raise PreventUpdate

    radar_wide = compute_tab7_radar_global(df.copy(), selected_gpu)

    if radar_wide.empty:
        return html.Div("Indicators for calculating efficiency are lacking.")

    all_metrics = list(radar_wide.columns)
    profiles = radar_wide.index.tolist()

    # Automatic color palette based on the number of profiles
    colors = pc.qualitative.Plotly
    if len(profiles) > len(colors):
        colors = colors * ((len(profiles) // len(colors)) + 1)

    fig = go.Figure()
    for i, profile in enumerate(profiles):
        values = radar_wide.loc[profile, all_metrics].tolist()
        values += values[:1]  # Close the shape
        thetas = all_metrics + [all_metrics[0]]
        fig.add_trace(go.Scatterpolar(
            r=values,
            theta=thetas,
            name=str(profile),
            fill='toself',
            fillcolor=f'rgba{tuple(pc.hex_to_rgb(colors[i]) + (0.1,))}',  # Almost transparent fill
            line=dict(color=colors[i], width=2)
        ))

    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True)),
        title=f"Resource Efficiency Radar per Profile — GPU {selected_gpu}",
        showlegend=True
    )
    return dcc.Graph(figure=fig)

@app.callback(
    Output("tab8-graph-container", "children"),
    [Input("tab8-metric-dropdown", "value"),
     Input("tab8-gpu-dropdown", "value")]
)
def update_tab8_graph(selected_metric, selected_gpu):
    if selected_metric is None or selected_gpu is None:
        raise PreventUpdate

    df_local = df.copy()
    filt = compute_tab8_box_global(df_local, selected_metric, selected_gpu)

    if filt.empty:
        return html.Div("no data found for the selected combination.")

    fig = px.box(
        filt,
        x='gpu_i_profile',
        y='value_numeric',
        points='outliers',
        title=f"{selected_metric} Variability per Profile — GPU {selected_gpu}"
    )
    return dcc.Graph(figure=fig)



if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
