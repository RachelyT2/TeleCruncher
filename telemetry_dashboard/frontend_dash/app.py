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
    html.Div([
        html.Div([
            html.H1("GPU Telemetry Dashboard", 
                   style={
                       "margin": "0",
                       "fontSize": "20px",
                       "fontWeight": "700",
                       "background": "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
                       "WebkitBackgroundClip": "text",
                       "WebkitTextFillColor": "transparent",
                       "letterSpacing": "-0.5px"
                   }),
            html.P("Real-time monitoring and analytics platform",
                  style={
                      "margin": "2px 0 0 0",
                      "fontSize": "11px",
                      "color": "#64748b",
                      "fontWeight": "500"
                  })
        ])
    ], style={
        "background": "linear-gradient(180deg, #ffffff 0%, #f8fafc 100%)",
        "padding": "12px 28px 10px 28px",
        "borderBottom": "1px solid #e2e8f0",
        "boxShadow": "0 1px 3px rgba(0,0,0,0.02)"
    }),

    html.Div([
        html.Div([
            # Table selector card
            html.Div([
                html.Label("Data Source", 
                          style={
                              "fontSize": "10px",
                              "fontWeight": "600",
                              "color": "#475569",
                              "textTransform": "uppercase",
                              "letterSpacing": "0.5px",
                              "marginBottom": "4px",
                              "display": "block"
                          }),
                dcc.Dropdown(
                    id="table-select",
                    options=[{"label": k, "value": k} for k in tables],
                    value=tables[0] if tables else None,
                    clearable=False,
                    style={
                        "fontSize": "13px",
                        "fontWeight": "500"
                    }
                )
            ], style={
                "background": "white",
                "padding": "10px",
                "borderRadius": "6px",
                "border": "1px solid #e2e8f0",
                "boxShadow": "0 1px 2px rgba(0,0,0,0.03)",
                "flex": "1",
                "minWidth": "240px"
            }),

            html.Div([
                html.Label("Time Range", 
                          style={
                              "fontSize": "10px",
                              "fontWeight": "600",
                              "color": "#475569",
                              "textTransform": "uppercase",
                              "letterSpacing": "0.5px",
                              "marginBottom": "6px",
                              "display": "block"
                          }),
                
                html.Div([
                    html.Div([
                        html.Label("Start", 
                                  style={
                                      "fontSize": "9px",
                                      "color": "#64748b",
                                      "fontWeight": "600",
                                      "marginBottom": "2px",
                                      "display": "block"
                                  }),
                        html.Div([
                            dcc.DatePickerSingle(
                                id="start-date",
                                date=(datetime.date.today() - datetime.timedelta(days=1)),
                                style={"marginRight": "4px"}
                            ),
                            dcc.Input(
                                id="start-time",
                                placeholder="HH:MM",
                                value="00:00",
                                style={
                                    "width": "70px",
                                    "padding": "4px 8px",
                                    "border": "1px solid #e2e8f0",
                                    "borderRadius": "4px",
                                    "fontSize": "12px",
                                    "fontFamily": "monospace"
                                }
                            )
                        ], style={"display": "flex", "alignItems": "center"})
                    ], style={"flex": "1"}),
                    
                    html.Div([
                        html.Label("End", 
                                  style={
                                      "fontSize": "9px",
                                      "color": "#64748b",
                                      "fontWeight": "600",
                                      "marginBottom": "2px",
                                      "display": "block"
                                  }),
                        html.Div([
                            dcc.DatePickerSingle(
                                id="end-date",
                                date=datetime.date.today(),
                                style={"marginRight": "4px"}
                            ),
                            dcc.Input(
                                id="end-time",
                                placeholder="HH:MM",
                                value="23:59",
                                style={
                                    "width": "70px",
                                    "padding": "4px 8px",
                                    "border": "1px solid #e2e8f0",
                                    "borderRadius": "4px",
                                    "fontSize": "12px",
                                    "fontFamily": "monospace"
                                }
                            )
                        ], style={"display": "flex", "alignItems": "center"})
                    ], style={"flex": "1"})
                ], style={"display": "flex", "gap": "12px"})
                
            ], style={
                "background": "white",
                "padding": "10px",
                "borderRadius": "6px",
                "border": "1px solid #e2e8f0",
                "boxShadow": "0 1px 2px rgba(0,0,0,0.03)",
                "flex": "2",
                "minWidth": "420px"
            })
            
        ], style={
            "display": "flex",
            "gap": "12px",
            "flexWrap": "wrap"
        })
    ], style={
        "padding": "12px 28px",
        "background": "#f8fafc"
    }),

    dcc.Store(id="store-current-table"),
    
    # Dashboard content area
    html.Div([
        dcc.Loading(
            html.Div(id="dashboard-container"),
            type="circle",
            color="#667eea",
            style={
                "minHeight": "400px"
            }
        )
    ], style={
        "padding": "16px 28px 28px 28px",
        "background": "#f8fafc",
        "minHeight": "calc(100vh - 200px)"
    })
    
], style={
    "fontFamily": "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen', 'Ubuntu', 'Cantarell', sans-serif",
    "background": "#f8fafc",
    "minHeight": "100vh",
    "margin": "0",
    "WebkitFontSmoothing": "antialiased"
})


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
        
        wrapped_content = html.Div([
            dashboard_content
        ], style={
            "background": "white",
            "borderRadius": "12px",
            "padding": "24px",
            "border": "1px solid #e2e8f0",
            "boxShadow": "0 1px 3px rgba(0,0,0,0.04)"
        })
        
        return wrapped_content, table_name
        
    except ImportError as e:
        return html.Div([
            html.Div([
                html.Div("📊", style={"fontSize": "48px", "marginBottom": "16px"}),
                html.H3(f"Dashboard not available", 
                       style={
                           "color": "#334155",
                           "fontSize": "20px",
                           "fontWeight": "600",
                           "marginBottom": "8px"
                       }),
                html.P(f"No custom dashboard found for '{table_name}'",
                      style={
                          "color": "#64748b",
                          "fontSize": "15px",
                          "marginBottom": "16px"
                      }),
                html.Details([
                    html.Summary("View error details", 
                                style={
                                    "cursor": "pointer",
                                    "color": "#667eea",
                                    "fontSize": "14px",
                                    "fontWeight": "500"
                                }),
                    html.Pre(str(e), 
                            style={
                                "marginTop": "12px",
                                "padding": "12px",
                                "background": "#f1f5f9",
                                "borderRadius": "6px",
                                "fontSize": "12px",
                                "color": "#475569",
                                "overflow": "auto"
                            })
                ])
            ], style={
                "textAlign": "center",
                "padding": "48px",
                "background": "white",
                "borderRadius": "12px",
                "border": "1px solid #e2e8f0",
                "boxShadow": "0 1px 3px rgba(0,0,0,0.04)"
            })
        ], style={"padding": "0"}), table_name
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return html.Div([
            html.Div([
                html.Div("⚠️", style={"fontSize": "48px", "marginBottom": "16px"}),
                html.H3("Error loading dashboard", 
                       style={
                           "color": "#dc2626",
                           "fontSize": "20px",
                           "fontWeight": "600",
                           "marginBottom": "16px"
                       }),
                html.Details([
                    html.Summary("View error details", 
                                style={
                                    "cursor": "pointer",
                                    "color": "#dc2626",
                                    "fontSize": "14px",
                                    "fontWeight": "500",
                                    "marginBottom": "12px"
                                }),
                    html.Pre(str(e), 
                            style={
                                "marginTop": "8px",
                                "padding": "12px",
                                "background": "#fef2f2",
                                "borderRadius": "6px",
                                "fontSize": "12px",
                                "color": "#991b1b",
                                "overflow": "auto",
                                "marginBottom": "12px"
                            }),
                    html.Pre(traceback.format_exc(), 
                            style={
                                "padding": "12px",
                                "background": "#f1f5f9",
                                "borderRadius": "6px",
                                "fontSize": "11px",
                                "color": "#475569",
                                "overflow": "auto"
                            })
                ])
            ], style={
                "textAlign": "center",
                "padding": "48px",
                "background": "white",
                "borderRadius": "12px",
                "border": "1px solid #fee2e2",
                "boxShadow": "0 1px 3px rgba(220,38,38,0.1)"
            })
        ], style={"padding": "0"}), table_name


if __name__ == "__main__":
    app.run(debug=True, port=8050, use_reloader=True)