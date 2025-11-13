"""
Pydantic models for API request/response validation
"""
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List


class TelemetryQuery(BaseModel):
    table_name: str = Field(..., description="Base table name without _v1 suffix")
    func_name: str = Field(..., description="Name of aggregation function to call")
    selected: Dict[str, Any] = Field(..., description="Filter parameters for the function")
    start_time: str = Field(..., description="Start time in ISO format")
    end_time: str = Field(..., description="End time in ISO format")
    additional_tables: Optional[List[str]] = Field(
        default=None, 
        description="Additional table names for JOIN operations"
    )
    