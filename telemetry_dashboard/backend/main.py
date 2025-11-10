from fastapi import FastAPI

from telemetry_dashboard.backend.routes import tables, telemetry

app = FastAPI(title="Telemetry API Server", version="1.0")

app.include_router(tables.router)
app.include_router(telemetry.router)

@app.get("/")
def root():
    return {"message": "Telemetry API is running!"}
