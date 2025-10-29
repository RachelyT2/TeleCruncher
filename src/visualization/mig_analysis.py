import pandas as pd
from dash import Dash, dcc, html, Input, Output
import plotly.express as px
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(BASE_DIR)
from src.io.influx_reader import InfluxReader

# --- Step 1: read data from InfluxDB ---
reader = InfluxReader()
query = """
SELECT *
FROM gpu_mig_telemetry_v1
ORDER BY time ASC
LIMIT 5000
"""
df = reader.query(query)

# Convert time
df['time'] = pd.to_datetime(df['time'], unit='ns')

# Convert value_bits to numeric
def convert_value_bits(val):
    if val == 'True' or val is True:
        return 1
    elif val == 'False' or val is False:
        return 0
    else:
        try:
            return float(val)
        except:
            return None

df['value_numeric'] = df['value_bits'].apply(convert_value_bits)
df = df.dropna(subset=['value_numeric'])

# Create combined key for unique Instance per Profile
df['instance_key'] = df['gpu_i_profile'].astype(str) + "_id_" + df['gpu_i_id'].astype(str)

available_metrics = sorted(df['metric_id'].unique())
available_gpus = sorted(df['gpu_index'].unique())
available_profiles = sorted(df['gpu_i_profile'].unique())
available_instances = sorted(df['gpu_i_id'].unique())

# --- Step 2: create Dash application ---
app = Dash(__name__)

app.layout = html.Div([
    html.H1("GPU Telemetry Dashboard"),

    html.Div([
        html.Label("Select Metric:"),
        dcc.Dropdown(
            id='metric-dropdown',
            options=[{'label': m, 'value': m} for m in available_metrics],
            value=available_metrics[0] if available_metrics else None
        ),
    ], style={'width': '32%', 'display': 'inline-block'}),

    html.Div([
        html.Label("Select GPU Index:"),
        dcc.Dropdown(
            id='gpu-dropdown',
            options=[{'label': str(g), 'value': g} for g in available_gpus],
            value=available_gpus[0] if available_gpus else None
        ),
    ], style={'width': '32%', 'display': 'inline-block'}),

    html.Div([
        html.Label("Select Profile (optional):"),
        dcc.Dropdown(
            id='profile-dropdown',
            options=[{'label': p, 'value': p} for p in available_profiles],
            value=None,
            placeholder="All profiles"
        ),
    ], style={'width': '32%', 'display': 'inline-block'}),

    html.Div(id='data-info', style={
        'margin': '20px',
        'padding': '10px',
        'background': '#f0f0f0',
        'border-radius': '5px',
        'font-family': 'monospace'
    }),

    dcc.Graph(id='gpu-graph', style={'height': '600px'})
])

# --- Callback to update graph ---
@app.callback(
    [Output('gpu-graph', 'figure'),
     Output('data-info', 'children')],
    [Input('metric-dropdown', 'value'),
     Input('gpu-dropdown', 'value'),
     Input('profile-dropdown', 'value')]
)
def update_graph(selected_metric, selected_gpu, selected_profile):
    if selected_metric is None or selected_gpu is None:
        return px.line(title="Please select both metric and GPU"), "⚠️ No selection made"

    filtered_df = df[(df['metric_id'] == selected_metric) & (df['gpu_index'] == selected_gpu)]
    
    if selected_profile:
        filtered_df = filtered_df[filtered_df['gpu_i_profile'] == selected_profile]

    info_lines = [
        f"📊 Data Points: {len(filtered_df)}",
        f"🎯 Metric: {selected_metric}",
        f"🖥️ GPU Index: {selected_gpu}",
        f"💻 Profiles: {selected_profile if selected_profile else 'All'}",
        f"Instances: {filtered_df['gpu_i_id'].nunique()}"
    ]

    if filtered_df.empty:
        info_lines.append("⚠️ No data available for this combination")
        empty_fig = px.line(title=f"No data for {selected_metric} on GPU {selected_gpu}")
        empty_fig.update_layout(xaxis_title="Time", yaxis_title=selected_metric, showlegend=False)
        return empty_fig, html.Div([html.P(line) for line in info_lines])

    # Stats
    info_lines.extend([
        f"📈 Min: {filtered_df['value_numeric'].min():.2f}",
        f"📈 Max: {filtered_df['value_numeric'].max():.2f}",
        f"📈 Mean: {filtered_df['value_numeric'].mean():.2f}",
        f"⏱️ Time Range: {filtered_df['time'].min().strftime('%H:%M:%S')} - {filtered_df['time'].max().strftime('%H:%M:%S')}"
    ])

    fig = px.line(
        filtered_df,
        x='time',
        y='value_numeric',
        color='instance_key',  # each instance per profile is a separate line
        title=f"{selected_metric} for GPU {selected_gpu}",
        labels={'time':'Time','value_numeric':selected_metric,'instance_key':'Instance'},
        markers=True
    )

    fig.update_traces(line=dict(width=2), marker=dict(size=6))
    fig.update_layout(
        xaxis=dict(showgrid=True, gridcolor='lightgray', showline=True, linewidth=2, linecolor='black'),
        yaxis=dict(showgrid=True, gridcolor='lightgray', showline=True, linewidth=2, linecolor='black'),
        hovermode='x unified',
        plot_bgcolor='white'
    )

    return fig, html.Div([html.P(line) for line in info_lines])

if __name__ == '__main__':
    app.run(debug=True)
