# backend/app/schemas/ai_text_schemas.py

from typing import List, Dict, Any
from pydantic import BaseModel


class QueryRequest(BaseModel):
    query: str


class QueryResultItem(BaseModel):
    id: int
    type: str  # "chat" or "call" later if needed
    text: str
    timestamp: str | None = None
    entities: Dict[str, List[str]] | None = None
    risk_tags: List[str] | None = None  # e.g. ["financial_risk", "arms_risk"]


class QueryResponse(BaseModel):
    query: str
    results: List[QueryResultItem]
