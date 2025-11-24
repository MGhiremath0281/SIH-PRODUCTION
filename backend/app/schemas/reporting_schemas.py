# backend/app/schemas/reporting_schemas.py

from pydantic import BaseModel


class ReportRequest(BaseModel):
    ufdr_id: int
    query: str | None = None  # filter query
