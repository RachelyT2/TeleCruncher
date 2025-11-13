import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import importlib
import datetime
from dash import Dash, dcc, html, Input, Output, State
from utils.data_loader import get_available_tables
from dash.exceptions import PreventUpdate
from dashboards import cache_efficiency
from dashboards import mig_cache_efficiency
from telemetry_dashboard.frontend_dash.dashboards import gpu_edc_telemetry

app = Dash(__name__, suppress_callback_exceptions=True)
server = app.server

# Import dashboard modules to register their callbacks
# This MUST happen after app is created but before app.run()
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

try:
    from dashboards import gpu_telemetry
    print("✅ Imported gpu_telemetry module")
except ImportError as e:
    print(f"⚠️ Could not import gpu_telemetry: {e}")
    
try:
    from telemetry_dashboard.frontend_dash.dashboards import gpu_edc_telemetry
    print("✅ Imported gpu_edg_telemetry module")
except ImportError as e:
    print(f"⚠️ Could not import gpu_edg_telemetry: {e}")

try:
    from dashboards import gpu_compute_efficiency
    print("✅ Imported gpu_compute_efficiency module")
except ImportError as e:
    print(f"⚠️ Could not import gpu_compute_efficiency: {e}")

# Load available tables
try:
    tables = get_available_tables()
except Exception as e:
    print(f"⚠️ Backend not running or failed to load tables: {e}")

# Main layout
app.layout = html.Div([
    html.H1("Telemetry Multi-Table Dashboard", style={"textAlign": "center", "marginBottom": "30px"}),

    html.Div([
        html.Label("Select Table:"),
        dcc.Dropdown(
            id="table-select",
            options=[{"label": k, "value": k} for k in tables],
            value=tables[0] if tables else None,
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
            "table": table_name,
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
    print(f"Available tables: {tables}")
    print("="*60 + "\n")
    
    app.run(debug=True, port=8050, use_reloader=True)