import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import plotly.colors as pc
from dash import html, dcc

# --- Column mapping for each table type ---
COLUMN_MAP = {
    "gpu_cache_telemetry_v1": {
        "composite_tag":"composite_tag",
        "device_id_ascii":"device_id_ascii",
        "time": "time",
        "scope": "scope",
        "gpu_index": "gpu_index",
        "l1_hits": "l1_hits",
        "l1_misses": "l1_misses",
        "l1_evictions": "l1_evictions",
        "l1_bytes": "l1_bytes",
        "l2_hits": "l2_hits",
        "l2_misses": "l2_misses",
        "l2_evictions": "l2_evictions",
        "l2_bytes": "l2_bytes"
    },
    "gpu_cache_telemetry_agg": {
        "composite_tag":"composite_tag",
        "device_id_ascii":"device_id_ascii",
        "time": "time",
        "scope": "scope",
        "gpu_index": "gpu_index",
        "l1_hits": "l1_hits_mean",
        "l1_misses": "l1_misses_mean",
        "l1_evictions": "l1_evictions_mean",
        "l1_bytes": "l1_bytes_mean",
        "l2_hits": "l2_hits_mean",
        "l2_misses": "l2_misses_mean",
        "l2_evictions": "l2_evictions_mean",
        "l2_bytes": "l2_bytes_mean"
    }
}

def render(df, ctx=None):
    """
    Render GPU Cache Telemetry Dashboard (robust for zoom & relayout callbacks)
    with automatic column mapping for AGG or regular tables.
    """
    if df is None or df.empty:
        return html.Div(
            "⚠️ No data available.",
            style={"textAlign": "center", "color": "#ff8800", "fontWeight": "bold"}
        )

    used_table = ctx.get("table", "gpu_cache_telemetry_v1") if ctx else "gpu_cache_telemetry_v1"
    column_map = COLUMN_MAP.get(used_table, {})

    time_col = column_map.get("time", "time")
    if time_col in df.columns:
        df[time_col] = pd.to_datetime(df[time_col], errors="coerce")
    else:
        df[time_col] = pd.NaT
    df = df.rename(columns={time_col: "time"})
    df_time = df.dropna(subset=["time"]).copy()

    numeric_cols = [
        "gpu_index", "seq_no", "l1_hits", "l1_misses", "l1_evictions", "l1_bytes",
        "l2_hits", "l2_misses", "l2_evictions", "l2_bytes"
    ]
    for c in numeric_cols:
        col = column_map.get(c)
        if col and col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    print("=== DEBUG: l1/l2 hits & misses ===")
    print(df[[column_map.get("l1_hits"), column_map.get("l1_misses"), column_map.get("l2_hits"), column_map.get("l2_misses")]].head())

    # --- Derived metrics ---
    l1_hits_col = column_map.get("l1_hits")
    l1_misses_col = column_map.get("l1_misses")
    l2_hits_col = column_map.get("l2_hits")
    l2_misses_col = column_map.get("l2_misses")
    l1_bytes_col = column_map.get("l1_bytes")
    l2_bytes_col = column_map.get("l2_bytes")

    df["l1_hit_rate"] = (df[l1_hits_col].fillna(0) / (df[l1_hits_col].fillna(0) + df[l1_misses_col].fillna(0)).replace(0, pd.NA)) if l1_hits_col in df.columns and l1_misses_col in df.columns else pd.NA
    df["l2_hit_rate"] = (df[l2_hits_col].fillna(0) / (df[l2_hits_col].fillna(0) + df[l2_misses_col].fillna(0)).replace(0, pd.NA)) if l2_hits_col in df.columns and l2_misses_col in df.columns else pd.NA
    df["total_bytes"] = (df.get(l1_bytes_col, pd.Series(0, index=df.index)).fillna(0) + df.get(l2_bytes_col, pd.Series(0, index=df.index)).fillna(0)) if l1_bytes_col in df.columns or l2_bytes_col in df.columns else pd.NA

    # --- Ensure scope ---
    scope_col = column_map.get("scope", "scope")
    if scope_col not in df.columns:
        df[scope_col] = "UNKNOWN"

    # === Overview figure ===
    fig_overview = go.Figure()
    trace_map = [
        (l1_hits_col, "L1 Hits"),
        (l1_misses_col, "L1 Misses"),
        (l2_hits_col, "L2 Hits"),
        (l2_misses_col, "L2 Misses")
    ]
    colors = {"L1 Hits": "#00d4ff", "L1 Misses": "#ff4444", "L2 Hits": "#44ff44", "L2 Misses": "#ffaa00"}
    for col, name in trace_map:
        if col and col in df_time.columns:
            fig_overview.add_trace(go.Scatter(
                x=df_time["time"],
                y=df_time[col],
                mode="lines+markers",
                name=name,
                line=dict(color=colors.get(name), width=2),
                marker=dict(size=6),
                hovertemplate='%{y}<br>%{x}<extra>' + name + '</extra>'
            ))

    fig_overview.update_layout(
        title=f"Cache Events Over Time",
        template="plotly_dark",
        hovermode="x unified",
        height=600,
        legend=dict(orientation="h", y=1.02, x=0.5, xanchor="center"),
        xaxis=dict(title="Time", type="date", autorange=True),
        yaxis=dict(title="Count"),
        margin=dict(t=70, b=60, l=60, r=20)
    )

    # === Efficiency figure ===
    if df[[scope_col, "l1_hit_rate", "l2_hit_rate"]].dropna(how="all").shape[0] > 0:
        grp = df.groupby(scope_col)[["l1_hit_rate", "l2_hit_rate"]].mean().reset_index()
        df_melted = grp.melt(id_vars=scope_col, var_name="Cache Level", value_name="Hit Rate")
        fig_efficiency = px.bar(
            df_melted, x=scope_col, y="Hit Rate", color="Cache Level",
            barmode="group",
            title="Cache Hit Rates by Scope",
            template="plotly_dark",
            color_discrete_map={"l1_hit_rate": "#00d4ff", "l2_hit_rate": "#44ff44"},
            text_auto=".1%"
        )
        fig_efficiency.update_layout(height=500, margin=dict(t=50))
    else:
        fig_efficiency = go.Figure()
        fig_efficiency.update_layout(template="plotly_dark", height=500)
        fig_efficiency.add_annotation(text="No scope / hit-rate data", x=0.5, y=0.5, showarrow=False)

    # === Bytes figure ===
    if df[[scope_col, l1_bytes_col, l2_bytes_col]].dropna(how="all").shape[0] > 0:
        bytes_group = df.groupby(scope_col)[[l1_bytes_col, l2_bytes_col]].mean().reset_index()
        bytes_melted = bytes_group.melt(id_vars=scope_col, var_name="Cache", value_name="Bytes")
        fig_bytes = px.bar(
            bytes_melted, x=scope_col, y="Bytes", color="Cache",
            barmode="group",
            title="Average Cache Bytes by Scope",
            template="plotly_dark",
            color_discrete_map={l1_bytes_col: "#8b5cf6", l2_bytes_col: "#ec4899"}
        )
        fig_bytes.update_layout(height=500, margin=dict(t=50))
    else:
        fig_bytes = go.Figure()
        fig_bytes.update_layout(template="plotly_dark", height=500)
        fig_bytes.add_annotation(text="No bytes data available", x=0.5, y=0.5, showarrow=False)

    # === Heatmap ===
    if l1_hits_col and scope_col in df.columns and "l1_hit_rate" in df.columns and "gpu_index" in df.columns:
        hm = df.groupby([df["gpu_index"].astype(str), df[scope_col]])["l1_hit_rate"].mean().reset_index()
        if not hm.empty:
            fig_heatmap = px.density_heatmap(
                hm, x="gpu_index", y=scope_col, z="l1_hit_rate",
                color_continuous_scale="Viridis",
                title="L1 Hit Rate Heatmap — GPU vs Scope",
                template="plotly_dark"
            )
            fig_heatmap.update_layout(height=500, margin=dict(t=50))
        else:
            fig_heatmap = go.Figure()
            fig_heatmap.update_layout(template="plotly_dark", height=500)
    else:
        fig_heatmap = go.Figure()
        fig_heatmap.update_layout(template="plotly_dark", height=500)
        fig_heatmap.add_annotation(text="Insufficient data for heatmap", x=0.5, y=0.5, showarrow=False)

    # === Radar figure ===
    metrics = [c for c in [l1_hits_col, l1_misses_col, l2_hits_col, l2_misses_col, l1_bytes_col, l2_bytes_col] if c in df.columns]
    if metrics and scope_col in df.columns:
        agg = df.groupby(scope_col)[metrics].mean().reset_index()
        colors = pc.qualitative.Plotly
        fig_radar = go.Figure()
        for i, row in agg.iterrows():
            values = [float(row[m]) if pd.notna(row[m]) else 0.0 for m in metrics]
            values_closed = values + [values[0]]
            theta_closed = [m.replace("_", " ").title() for m in metrics] + [metrics[0].replace("_", " ").title()]
            fig_radar.add_trace(go.Scatterpolar(
                r=values_closed,
                theta=theta_closed,
                fill="toself",
                name=str(row[scope_col]),
                line=dict(color=colors[i % len(colors)], width=2)
            ))
        fig_radar.update_layout(title="Cache Metrics Radar by Scope", template="plotly_dark", height=600)
    else:
        fig_radar = go.Figure()
        fig_radar.update_layout(template="plotly_dark", height=500)
        fig_radar.add_annotation(text="Insufficient metrics for radar", x=0.5, y=0.5, showarrow=False)

    # === Build layout ===
    graph_config = {"responsive": True}

    return html.Div([
        html.H2(f"📊 GPU Cache Telemetry", style={"textAlign": "center", "color": "#00d4ff", "marginBottom": "10px"}),
        dcc.Tabs(id="gpu-tabs", value="overview", children=[
            dcc.Tab(label="📈 Time series", value="overview", children=[dcc.Graph(id="overview-graph", figure=fig_overview, config=graph_config)]),
            dcc.Tab(label="🎯 Efficiency", value="efficiency", children=[dcc.Graph(id="efficiency-graph", figure=fig_efficiency, config=graph_config)]),
            dcc.Tab(label="💾 Bytes", value="bytes", children=[dcc.Graph(id="bytes-graph", figure=fig_bytes, config=graph_config)]),
            dcc.Tab(label="🔥 Heatmap", value="heatmap", children=[dcc.Graph(id="heatmap-graph", figure=fig_heatmap, config=graph_config)]),
            dcc.Tab(label="🎨 Radar", value="radar", children=[dcc.Graph(id="radar-graph", figure=fig_radar, config=graph_config)])
        ])
    ], style={"padding": "10px"})