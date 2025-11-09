import importlib
import datetime
from dash import Dash, dcc, html, Input, Output, State, ALL
from utils.data_loader import get_available_tables, load_data
import pandas as pd
from dash.exceptions import PreventUpdate
import plotly.graph_objects as go
from config import GRAPH_COLUMNS, KNOWN_TAGS

app = Dash(__name__, suppress_callback_exceptions=True)
server = app.server

try:
    tables_meta = get_available_tables()
    TABLES = {t['name']: t for t in tables_meta}
except Exception as e:
    TABLES = {}

app.layout = html.Div([
    html.H1("Telemetry Multi-Table Dashboard", style={"textAlign": "center", "marginBottom": "30px"}),

    html.Div([
        html.Label("Select Table:"),
        dcc.Dropdown(
            id="table-select",
            options=[{"label": k, "value": k} for k in TABLES.keys()],
            value=list(TABLES.keys())[0] if TABLES else None,
            clearable=False,
            style={"width": "400px"}
        )
    ], style={"marginBottom": "20px"}),

    html.Div([
        html.Label("Start:"),
        dcc.DatePickerSingle(id="start-date", date=(datetime.date.today() - datetime.timedelta(days=1))),
        dcc.Input(id="start-time", placeholder="HH:MM", value="00:00", style={"width": "80px", "marginLeft": "5px"}),

        html.Label("End:", style={"marginLeft": "20px"}),
        dcc.DatePickerSingle(id="end-date", date=datetime.date.today()),
        dcc.Input(id="end-time", placeholder="HH:MM", value="23:59", style={"width": "80px", "marginLeft": "5px"}),

        html.Button("Load Data", id="load-btn", style={"marginLeft": "20px"})
    ], style={"marginBottom": "20px"}),

    html.Hr(),

    html.Div(id="filter-container", style={"marginBottom": "20px"}),

    dcc.Store(id="store-df"),
    dcc.Store(id="store-used-table"),
    dcc.Store(id="store-zoom-refetch"),

    dcc.Loading(html.Div(id="dashboard-container"), type="default")
])


def detect_tag_columns(df, table_name):

    if table_name in KNOWN_TAGS:
        return [col for col in KNOWN_TAGS[table_name] if col in df.columns]

    tag_cols = []
    for col in df.columns:
        if col in ['time', 'timestamp'] or 'time' in col.lower():
            continue
        if df[col].isna().sum() / len(df) > 0.8:
            continue

        unique_count = df[col].nunique()
        if df[col].dtype == 'object' and 2 <= unique_count <= 50:
            tag_cols.append(col)
        elif df[col].dtype in ['int64', 'float64'] and 2 <= unique_count <= 20:
            tag_cols.append(col)

    return tag_cols


def iso_from(date_str, time_str, default_time):
    if date_str is None:
        return None
    t = time_str or default_time
    return f"{date_str}T{t}:00Z"


@app.callback(
    Output("filter-container", "children"),
    Output("store-df", "data"),
    Output("store-used-table", "data"),
    Input("load-btn", "n_clicks"),
    Input("start-date", "date"),
    Input("start-time", "value"),
    Input("end-date", "date"),
    Input("end-time", "value"),
    State("table-select", "value")
)
def load_and_create_filters(n, s_date, s_time, e_date, e_time, table_name):
    if not n:
        raise PreventUpdate

    start_iso = iso_from(s_date, s_time, "00:00")
    end_iso = iso_from(e_date, e_time, "23:59")

    df, used_table = load_data(table_name, start_iso, end_iso, limit=10000)
    if df.empty:
        return html.Div("⚠️ No data for this range."), None, used_table

    tag_cols = detect_tag_columns(df, table_name)
    if not tag_cols:
        filter_ui = html.Div("No filterable tags detected in this table.", style={"fontStyle": "italic", "color": "#666"})
        return filter_ui, df.to_json(date_format='iso', orient='split'), used_table

    filters = []
    for col in tag_cols:
        unique_vals = sorted(df[col].dropna().astype(str).unique().tolist())
        if not unique_vals:
            continue
        options = [{"label": "ALL", "value": "ALL"}] + [{"label": str(v), "value": str(v)} for v in unique_vals]
        filters.append(html.Div([
            # html.Label(f"{col.replace('_', ' ').title()}:"),
            dcc.Dropdown(id={"type": "filter-dropdown", "index": col}, options=options, value="ALL", clearable=False, style={"width": "200px"})
        ], style={"display": "inline-block", "marginRight": "20px"}))

    filter_ui = html.Div(filters, style={"marginBottom": "10px"}) if filters else html.Div()
    df_json = df.to_json(date_format='iso', orient='split')

    return filter_ui, df_json, used_table


@app.callback(
    Output("dashboard-container", "children"),
    Input("store-df", "data"),
    Input("store-used-table", "data"),
    Input({"type": "filter-dropdown", "index": ALL}, "value"),
    State({"type": "filter-dropdown", "index": ALL}, "id"),
    State("table-select", "value")
)
def render_dashboard(df_json, used_table, filter_values, filter_ids, table_name):
    if not df_json:
        raise PreventUpdate

    df = pd.read_json(df_json, orient='split')
    if filter_ids and filter_values:
        for fid, fval in zip(filter_ids, filter_values):
            col = fid['index']
            if fval != "ALL" and col in df.columns:
                df = df[df[col].astype(str) == str(fval)]

    if df.empty:
        return html.Div("⚠️ No data matches the selected filters.")

    try:
        module = importlib.import_module(f"dashboards.{table_name}")
        return module.render(df, ctx={"table": used_table, "filters": filter_values})
    except ImportError:
        return render_generic_dashboard(df, used_table)


def render_generic_dashboard(df, used_table):
    if 'time' in df.columns:
        df = df.sort_values('time')

    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    numeric_cols = [c for c in numeric_cols if c != 'time']

    fig = go.Figure()
    for col in numeric_cols[:6]:
        fig.add_trace(go.Scatter(
            x=df['time'] if 'time' in df.columns else df.index, 
            y=df[col], 
            mode='lines+markers', 
            name=col.replace('_', ' ').title()
        ))

    fig.update_layout(
        title=f"Overview", 
        hovermode="x unified", 
        height=600,
        template="plotly_dark"
    )

    return html.Div([
        html.H3(f"Active Table: {used_table}"), 
        dcc.Graph(id="overview-graph", figure=fig)
    ])


def convert_to_numeric(df):
    for col in df.columns:
        if col in ['time', 'timestamp', 'composite_tag', 'device_id_ascii', 'scope']:
            continue
        
        try:
            if df[col].apply(lambda x: isinstance(x, list) and len(x) == 1).any():
                df[col] = df[col].apply(lambda x: x[0] if isinstance(x, list) and len(x) == 1 else x)
            
            original_dtype = df[col].dtype
            df[col] = pd.to_numeric(df[col], errors='coerce')
            
            if pd.api.types.is_numeric_dtype(df[col]):
                if original_dtype != df[col].dtype:
                    print(f"[CONVERT] ✅ Converted '{col}': {original_dtype} → {df[col].dtype}")
                
        except Exception as e:
            print(f"[CONVERT] ❌ Error converting '{col}': {e}")
    
    return df

@app.callback(
    Output("overview-graph", "figure", allow_duplicate=True),
    Output("store-zoom-refetch", "data"),
    Input("overview-graph", "relayoutData"),
    State("table-select", "value"),
    State("store-used-table", "data"),
    State("store-zoom-refetch", "data"),
    prevent_initial_call=True
)
def handle_zoom(relayout, table_name, used_table, zoom_refetch):
    if not relayout:
        raise PreventUpdate

    
    x0 = relayout.get("xaxis.range[0]")
    x1 = relayout.get("xaxis.range[1]")
    
    if not x0 or not x1:
        raise PreventUpdate

    try:
        s = pd.to_datetime(x0)
        e = pd.to_datetime(x1)
    except Exception as ex:
        raise PreventUpdate

    span_sec = (e - s).total_seconds()
    print(f"[ZOOM] 📏 Zoom range: {s} → {e} (span: {span_sec:.0f}s = {span_sec/3600:.2f}h)")
    
    if span_sec <= 3600 and used_table and used_table.endswith("_agg"):
        zoom_key = f"{s.isoformat()}_{e.isoformat()}"
        
        if zoom_refetch == zoom_key:
            print(f"[ZOOM] ⏭️ Already fetched this range, skipping")
            raise PreventUpdate

        
        df_raw, actual_table = load_data(
            table_name, 
            s.isoformat() + "Z", 
            e.isoformat() + "Z", 
            limit=50000
        )
        
        if df_raw.empty:
            raise PreventUpdate
        
        df_raw = convert_to_numeric(df_raw)
        
        if 'time' in df_raw.columns:
            df_raw = df_raw.sort_values('time')
                
        numeric_cols = GRAPH_COLUMNS.get(table_name, [])
        numeric_cols = [col for col in numeric_cols if col in df_raw.columns]

        if not numeric_cols:
            print(f"[ZOOM] ⚠️ No numeric columns to plot for table '{table_name}'.")
            raise PreventUpdate
        
        if not numeric_cols:
            for col in df_raw.columns:
                print(f"  - {col}: {df_raw[col].dtype}")
            raise PreventUpdate
        
        fig = go.Figure()
        colors = ['#00d4ff', '#ff4444', '#44ff44', '#ffaa00', '#8b5cf6', '#ec4899', '#f59e0b', '#10b981']
        
        for idx, col in enumerate(numeric_cols[:10]):
            fig.add_trace(go.Scatter(
                x=df_raw['time'] if 'time' in df_raw.columns else df_raw.index, 
                y=df_raw[col], 
                mode='lines+markers', 
                name=col.replace('_', ' ').title(),
                marker=dict(size=4),
                line=dict(width=2, color=colors[idx % len(colors)])
            ))
        
        fig.update_layout(
            hovermode="x unified",
            height=600,
            template="plotly_dark",
            xaxis=dict(title="Time", range=[s, e]),
            yaxis=dict(title="Value"),
            showlegend=True,
            legend=dict(orientation="h", y=1.02, x=0.5, xanchor="center")
        )

        return fig, zoom_key
    raise PreventUpdate


if __name__ == "__main__":
    app.run(debug=True, port=8050)