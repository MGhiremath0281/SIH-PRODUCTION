# backend/app/schemas/ingestion_schemas.py

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class UFDRUploadResponse(BaseModel):
    ufdr_id: int
    filename: str
    message: str


class UFDRItem(BaseModel):
    id: int
    original_name: str
    filename: str
    uploaded_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class UFDRListResponse(BaseModel):
    items: list[UFDRItem]


class ChatCreate(BaseModel):
    sender: str
    receiver: str
    text: str
    platform: str = "Unknown"
    timestamp: datetime | None = None
