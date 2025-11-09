#dash_plotly.py
import os
import sys
import pandas as pd
from dash import Dash, dcc, html, Input, Output
import plotly.express as px
import plotly.graph_objects as go
from dash.exceptions import PreventUpdate
import plotly.colors as pc

# --- BASE SETUP ---
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(BASE_DIR)
from src.io.influx_writer import InfluxWriterLP

# --- LOAD DATA ---
def get_gpu_cache_data(limit=20000):
    db = InfluxWriterLP()
    query = f'SELECT * FROM "gpu_cache_telemetry_v1" ORDER BY time DESC LIMIT {limit}'
    df = db.db.query(query).to_pandas()

    if df.empty:
        return pd.DataFrame()

    numeric_cols = [
        "gpu_index", "seq_no", "l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
        "l2_hits", "l2_misses", "l2_evictions", "l2_bytes"
    ]
    for c in numeric_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    df["timestamp"] = pd.to_datetime(df["time"], unit="ns", errors="coerce")
    df["scope"] = df.get("scope", "DEVICE").astype(str)
    # keep a numeric column (nullable Int) and also a string repr for robust comparisons/dropdowns
    if "gpu_index" in df.columns:
        df["gpu_index_num"] = pd.to_numeric(df["gpu_index"], errors="coerce")
        # nullable integer type (may keep NaN)
        try:
            df["gpu_index_int"] = df["gpu_index_num"].astype("Int64")
        except Exception:
            df["gpu_index_int"] = df["gpu_index_num"]
    else:
        df["gpu_index_num"] = pd.NA
        df["gpu_index_int"] = pd.NA
    df["gpu_index_str"] = df["gpu_index_num"].astype(str).fillna("None")
    df["device_id_ascii"] = df.get("device_id_ascii", "Unknown").astype(str)
    return df

df = get_gpu_cache_data()
if df.empty:
    raise RuntimeError("No telemetry data found from InfluxDB")

# --- Derivative Metrics ---
df["l1_hit_rate"] = df["l1_hits"] / (df["l1_hits"] + df["l1_misses"]).replace(0, pd.NA)
df["l2_hit_rate"] = df["l2_hits"] / (df["l2_hits"] + df["l2_misses"]).replace(0, pd.NA)
df["total_bytes"] = df["l1_bytes"].fillna(0) + df["l2_bytes"].fillna(0)

# available lists (strings) + include an "ALL" option
available_devices = sorted(df["device_id_ascii"].dropna().unique().tolist())
available_devices = ["ALL"] + available_devices

# gpu options we'll compute dynamically per device; but create full set too
all_gpus = sorted(df["gpu_index_str"].dropna().unique().tolist())
all_gpus = ["ALL"] + all_gpus

all_scopes = sorted(df["scope"].dropna().unique().tolist())
all_scopes = ["ALL"] + all_scopes

# --- Dash App ---
app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "GPU Cache Telemetry Dashboard"

# --- App Layout ---
app.layout = html.Div([
    html.H1("⚙️ GPU Cache Telemetry Dashboard", style={"textAlign": "center", "marginBottom": "10px"}),

    html.Div([
        html.Div([
            html.Label("Device ID:", style={"fontWeight": "bold"}),
            dcc.Dropdown(
                id="device-dropdown",
                options=[{"label": d, "value": d} for d in available_devices],
                value="ALL",
                clearable=False,
                style={"width": "280px"}
            )
        ]),
        html.Div([
            html.Label("GPU Index:", style={"fontWeight": "bold"}),
            dcc.Dropdown(id="gpu-dropdown", options=[{"label": g, "value": g} for g in all_gpus],
                         value="ALL", clearable=False, style={"width": "160px"})
        ]),
        html.Div([
            html.Label("Scope:", style={"fontWeight": "bold"}),
            dcc.Dropdown(id="scope-dropdown", options=[{"label": s, "value": s} for s in all_scopes],
                         value="ALL", clearable=False, style={"width": "160px"})
        ]),
    ], style={"display": "flex", "gap": "20px", "justifyContent": "center", "marginBottom": "20px"}),

    dcc.Tabs(id="tabs", value="overview", children=[
        dcc.Tab(label="Overview", value="overview"),
        dcc.Tab(label="Efficiency", value="efficiency"),
        dcc.Tab(label="Bytes", value="bytes"),
        dcc.Tab(label="Heatmap", value="heatmap"),
        dcc.Tab(label="Radar", value="radar"),
    ]),
    dcc.Loading(html.Div(id="tab-content", style={"marginTop": "20px"}), type="cube")
])

# --- update gpu options when device changes (cascade) ---
@app.callback(
    Output("gpu-dropdown", "options"),
    Output("gpu-dropdown", "value"),
    Input("device-dropdown", "value")
)
def update_gpu_dropdown(device):
    if device == "ALL" or device is None:
        gpus = sorted(df["gpu_index_str"].dropna().unique().tolist())
    else:
        gpus = sorted(df[df["device_id_ascii"] == device]["gpu_index_str"].dropna().unique().tolist())
    options = ["ALL"] + gpus
    opt_objs = [{"label": g, "value": g} for g in options]
    default = "ALL" if "ALL" in options else (options[0] if options else None)
    return opt_objs, default

# --- update scope options when device or gpu changes (cascade) ---
@app.callback(
    Output("scope-dropdown", "options"),
    Output("scope-dropdown", "value"),
    Input("device-dropdown", "value"),
    Input("gpu-dropdown", "value")
)
def update_scope_dropdown(device, gpu):
    mask = pd.Series(True, index=df.index)
    if device and device != "ALL":
        mask &= df["device_id_ascii"] == device
    if gpu and gpu != "ALL":
        # gpu is string repr; convert to numeric for safe compare where possible
        try:
            gpu_num = float(gpu)
            mask &= df["gpu_index_num"] == gpu_num
        except Exception:
            mask &= df["gpu_index_str"] == str(gpu)
    scopes = sorted(df[mask]["scope"].dropna().unique().tolist())
    options = ["ALL"] + scopes
    opt_objs = [{"label": s, "value": s} for s in options]
    default = "ALL" if "ALL" in options else (options[0] if options else None)
    return opt_objs, default

# --- helper to build mask from selections ---
def build_mask(device, gpu, scope):
    mask = pd.Series(True, index=df.index)
    if device and device != "ALL":
        mask &= df["device_id_ascii"] == device
    if gpu and gpu != "ALL":
        try:
            gpu_num = float(gpu)
            mask &= df["gpu_index_num"] == gpu_num
        except Exception:
            mask &= df["gpu_index_str"] == str(gpu)
    if scope and scope != "ALL":
        mask &= df["scope"] == scope
    return mask

# --- TAB RENDERING (now triggered whenever any selector changes) ---
@app.callback(
    Output("tab-content", "children"),
    Input("tabs", "value"),
    Input("device-dropdown", "value"),
    Input("gpu-dropdown", "value"),
    Input("scope-dropdown", "value")
)
def render_tab(tab, device, gpu, scope):
    # build mask according to selections (supports 'ALL')
    mask = build_mask(device, gpu, scope)
    df_local = df[mask].copy()
    if df_local.empty:
        return html.Div("⚠️ No data found for this combination.", style={"textAlign": "center", "marginTop": "20px"})

    # sort by timestamp asc so overview graphs move forward in time left->right
    df_local = df_local.sort_values("timestamp")

    if tab == "overview":
        fig = go.Figure()
        # plot L1/L2 hits/misses if present
        if "l1_hits" in df_local.columns:
            fig.add_trace(go.Scatter(x=df_local["timestamp"], y=df_local["l1_hits"], mode="lines+markers", name="L1 Hits"))
        if "l1_misses" in df_local.columns:
            fig.add_trace(go.Scatter(x=df_local["timestamp"], y=df_local["l1_misses"], mode="lines+markers", name="L1 Misses"))
        if "l2_hits" in df_local.columns:
            fig.add_trace(go.Scatter(x=df_local["timestamp"], y=df_local["l2_hits"], mode="lines+markers", name="L2 Hits"))
        if "l2_misses" in df_local.columns:
            fig.add_trace(go.Scatter(x=df_local["timestamp"], y=df_local["l2_misses"], mode="lines+markers", name="L2 Misses"))

        title_device = device if device else "ALL"
        title_gpu = gpu if gpu else "ALL"
        title_scope = scope if scope else "ALL"
        fig.update_layout(
            title=f"Cache Events — Device: {title_device} | GPU: {title_gpu} | Scope: {title_scope}",
            template="plotly_dark", hovermode="x unified", height=650, legend=dict(orientation="h", y=1.02)
        )
        fig.update_xaxes(title="Time")
        fig.update_yaxes(title="Count")
        return dcc.Graph(figure=fig)

    elif tab == "efficiency":
        # group by scope (or overall) and compute mean hit rates
        group = df_local.groupby("scope")[["l1_hit_rate", "l2_hit_rate"]].mean().reset_index()
        if group.empty:
            return html.Div("No efficiency metrics available for this selection.")
        df_melted = group.melt(id_vars="scope", var_name="level", value_name="hit_rate")
        fig = px.bar(df_melted, x="scope", y="hit_rate", color="level", barmode="group",
                     title="L1/L2 Hit Rate by Scope", template="plotly_dark", text_auto=".1%")
        return dcc.Graph(figure=fig)

    elif tab == "bytes":
        group = df_local.groupby("scope")[["l1_bytes", "l2_bytes"]].mean().reset_index()
        if group.empty:
            return html.Div("No bytes metrics available for this selection.")
        df_melted = group.melt(id_vars="scope", var_name="cache", value_name="bytes")
        fig = px.bar(df_melted, x="scope", y="bytes", color="cache", barmode="group",
                     title="Average Bytes by Cache Level", template="plotly_dark")
        return dcc.Graph(figure=fig)

    elif tab == "heatmap":
        # heatmap across GPUs and scopes, but apply device filter
        hm = df_local.groupby(["gpu_index_str", "scope"])["l1_hit_rate"].mean().reset_index()
        if hm.empty:
            return html.Div("No heatmap data for this selection.")
        fig = px.density_heatmap(hm, x="gpu_index_str", y="scope", z="l1_hit_rate",
                                 color_continuous_scale="Viridis", title="L1 Hit Rate — GPU vs Scope", template="plotly_dark")
        return dcc.Graph(figure=fig)

    elif tab == "radar":
        metrics = [c for c in ["l1_hits", "l1_misses", "l2_hits", "l2_misses", "l1_bytes", "l2_bytes"] if c in df_local.columns]
        if not metrics:
            return html.Div("No radar metrics available for this selection.")
        agg = df_local.groupby("scope")[metrics].mean().reset_index()
        if agg.empty:
            return html.Div("No radar data for this selection.")
        colors = pc.qualitative.Plotly
        fig = go.Figure()
        for i, row in agg.iterrows():
            values = [row[m] if pd.notna(row[m]) else 0 for m in metrics]
            values = values + [values[0]]
            fig.add_trace(go.Scatterpolar(r=values, theta=metrics + [metrics[0]], fill="toself",
                                          name=row["scope"], line=dict(color=colors[i % len(colors)], width=2)))
        fig.update_layout(title="Cache Radar per Scope", polar=dict(radialaxis=dict(visible=True)), template="plotly_dark", height=650)
        return dcc.Graph(figure=fig)

    # fallback
    return html.Div("Unknown tab")

if __name__ == "__main__":
    app.run(debug=True, port=8050)