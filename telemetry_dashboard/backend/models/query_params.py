"""
Pydantic models for API request/response validation
"""
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List


class TelemetryQuery(BaseModel):
    """
    Request model for /api/telemetry endpoint
    
    Attributes:
        table_name: Base table name (e.g., "gpu_mig_telemetry")
        func_name: Aggregation function to call (e.g., "compute_tab1_agg")
        selected: Dict of filter parameters specific to each function
        start_time: ISO timestamp string for query start
        end_time: ISO timestamp string for query end
        additional_tables: Optional list of additional tables for JOIN operations
    """

    table_name: tuple[str] = Field(..., description="Base table name without _v1 suffix")
    func_name: str = Field(..., description="Name of aggregation function to call")
    selected: Dict[str, Any] = Field(..., description="Filter parameters for the function")
    start_time: str = Field(..., description="Start time in ISO format")
    end_time: str = Field(..., description="End time in ISO format")
    additional_tables: Optional[List[str]] = Field(
        default=None, 
        description="Additional table names for JOIN operations"
    )
    
    class Config:
        schema_extra = {
            "example": {
                "table_name": "gpu_cache_telemetry",
                "func_name": "compute_cache_efficiency_join",
                "selected": {
                    "gpu_index": 0
                },
                "start_time": "2024-01-01T00:00:00Z",
                "end_time": "2024-01-01T01:00:00Z",
                "additional_tables": ["gpu_compute_efficiency"]
            }
        }