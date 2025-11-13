import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import importlib
import datetime
from dash import Dash, dcc, html, Input, Output, State
from utils.data_loader import get_available_tables
from dash.exceptions import PreventUpdate
import logging
LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.INFO)
app = Dash(__name__, suppress_callback_exceptions=True)
server = app.server

try:
    from dashboards import gpu_mig_telemetry
except ImportError as e:
    LOGGER.warning(f"Could not import gpu_mig_telemetry: {e}")

try:
    from dashboards import gpu_cache_telemetry
except ImportError as e:
    LOGGER.warning(f"Could not import gpu_cache_telemetry: {e}")

try:
    from dashboards import gpu_telemetry
except ImportError as e:
    LOGGER.warning(f"Could not import gpu_telemetry: {e}")

try:
    from dashboards import gpu_edc_telemetry
except ImportError as e:
    LOGGER.warning(f" Could not import gpu_edg_telemetry: {e}")

try:
    from dashboards import gpu_compute_efficiency
except ImportError as e:
    LOGGER.warning(f"Could not import gpu_compute_efficiency: {e}")

try:
    from dashboards import cache_efficiency
except ImportError as e:
    LOGGER.warning(f"Could not import gpu_compute_efficiency: {e}")

try:
    from dashboards import mig_cache_efficiency
except ImportError as e:
    LOGGER.warning(f"Could not import gpu_compute_efficiency: {e}")

try:
    from telemetry_dashboard.frontend_dash.dashboards import edc_compute_efficiency
except ImportError as e:
    LOGGER.warning(f"Could not import gpu_edc_error_analysis: {e}")

try:
    tables = get_available_tables()
except Exception as e:
    LOGGER.warning(f"Backend not running or failed to load tables: {e}")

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
        
    try:
        module_name = f"dashboards.{table_name}"
        
        if module_name in globals():
            importlib.reload(globals()[module_name])
        
        module = importlib.import_module(module_name)
        
        ctx = {
            "table": table_name,
        }
        
        dashboard_content = module.render(ctx)
        
        return dashboard_content, table_name
        
    except ImportError as e:
        return html.Div([
            html.H3(f"No dashboard available for {table_name}"),
            html.P("This table does not have a custom dashboard yet."),
            html.Pre(str(e))
        ]), table_name
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return html.Div([
            html.H3("Error loading dashboard", style={"color": "red"}),
            html.Pre(str(e)),
            html.Pre(traceback.format_exc())
        ]), table_name


if __name__ == "__main__":
    
    app.run(debug=True, port=8050, use_reloader=True)