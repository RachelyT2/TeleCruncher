"""
Main Dash Application
Multi-table telemetry dashboard with dynamic module loading
"""

import importlib
import datetime
from dash import Dash, dcc, html, Input, Output, State
from utils.data_loader import get_available_tables
from dash.exceptions import PreventUpdate

# Initialize Dash app FIRST
app = Dash(__name__, suppress_callback_exceptions=True)
server = app.server

# Import dashboard modules to register their callbacks
# This MUST happen after app is created but before app.run()
try:
    from dashboards import gpu_mig_telemetry
    print("✅ Imported gpu_mig_telemetry module")
except ImportError as e:
    print(f"⚠️ Could not import gpu_mig_telemetry: {e}")

# Load available tables
try:
    from dashboards import gpu_mig_telemetry
    print("✅ Imported gpu_mig_telemetry module")
except ImportError as e:
    print(f"⚠️ Could not import gpu_mig_telemetry: {e}")

try:
    from dashboards import gpu_cache_telemetry
    print("✅ Imported gpu_cache_telemetry module")
except ImportError as e:
    print(f"⚠️ Could not import gpu_cache_telemetry: {e}")

# Load available tables
try:
    tables_meta = get_available_tables()
    TABLES = {t['name']: t for t in tables_meta}
    print(f"✅ Loaded {len(TABLES)} tables: {list(TABLES.keys())}")
except Exception as e:
    print(f"⚠️ Backend not running or failed to load tables: {e}")
    # Fallback: provide hardcoded table list
    TABLES = {
        "telemetry": {"name": "telemetry", "raw": "gpu_telemetry_flat_v1", "agg": "telemetry_agg"},
        "gpu_cache_telemetry": {"name": "gpu_cache_telemetry", "raw": "gpu_cache_telemetry_v1", "agg": "gpu_cache_telemetry_agg"},
        "gpu_compute_efficiency": {"name": "gpu_compute_efficiency", "raw": "gpu_compute_efficiency_v1", "agg": "gpu_compute_efficiency_agg"},
        "gpu_edc_telemetry": {"name": "gpu_edc_telemetry", "raw": "gpu_edc_telemetry_v1", "agg": "gpu_edc_telemetry_agg"},
        "gpu_mig_telemetry": {"name": "gpu_mig_telemetry", "raw": "gpu_mig_telemetry_v1", "agg": "gpu_mig_telemetry_agg"}
    }

# Main layout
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
    ], style={"marginBottom": "20px"}),

    html.Hr(),

    dcc.Store(id="store-current-table"),
    
    # This is where the dashboard module will be injected
    dcc.Loading(html.Div(id="dashboard-container"), type="default")
])


@app.callback(
    Output("dashboard-container", "children"),
    Output("store-current-table", "data"),
    Input("table-select", "value"),
)
def render_dashboard(table_name):
    """Load and render the appropriate dashboard module"""
    if not table_name:
        raise PreventUpdate

    print(f"\n{'='*60}")
    print(f"🔄 Loading dashboard for: {table_name}")
    print(f"{'='*60}")
    
    # Get the actual table name (raw version by default)
    table_info = TABLES.get(table_name, {})
    actual_table = table_info.get("raw", f"{table_name}_v1")
    
    # Try to load table-specific dashboard module
    try:
        module_name = f"dashboards.{table_name}"
        print(f"📦 Importing module: {module_name}")
        
        # Force reload to pick up any changes
        if module_name in globals():
            importlib.reload(globals()[module_name])
        
        module = importlib.import_module(module_name)
        print(f"✅ Module loaded successfully")
        
        # Pass context to the dashboard
        ctx = {
            "table": actual_table,
            "table_name": table_name
        }
        
        dashboard_content = module.render(ctx)
        print(f"✅ Dashboard rendered")
        
        return dashboard_content, table_name
        
    except ImportError as e:
        print(f"❌ No dashboard module for {table_name}: {e}")
        return html.Div([
            html.H3(f"No dashboard available for {table_name}"),
            html.P("This table does not have a custom dashboard yet."),
            html.Pre(str(e))
        ]), table_name
        
    except Exception as e:
        print(f"❌ Error rendering dashboard for {table_name}: {e}")
        import traceback
        traceback.print_exc()
        return html.Div([
            html.H3("Error loading dashboard", style={"color": "red"}),
            html.Pre(str(e)),
            html.Pre(traceback.format_exc())
        ]), table_name


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🚀 Starting Telemetry Dashboard")
    print("="*60)
    print(f"Available tables: {list(TABLES.keys())}")
    print("="*60 + "\n")
    
    app.run(debug=True, port=8050, use_reloader=True)