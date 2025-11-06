from pydantic import BaseModel
from typing import Optional

class TelemetryQuery(BaseModel):
    table_name: Optional[str] = None
    start_time: str
    end_time: str
    limit: Optional[int] = 10000
