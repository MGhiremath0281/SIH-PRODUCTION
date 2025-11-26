# app/schemas/dashboard.py
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

# --- Sub-models ---

class StatsSummary(BaseModel):
    """Basic performance statistics for the officer."""
    total_cases: int
    notes_written: int
    unread_alerts: int
    total_ufdr_files: int
    average_notes_per_case: Optional[float] = 0.0

class EventCountData(BaseModel):
    """Counts for main event types (Chats, Calls, Media)."""
    labels: List[str]
    values: List[int]

class TimelineData(BaseModel):
    """Daily activity counts over a period (e.g., last 30 days)."""
    labels: List[str] # Date strings (e.g., "YYYY-MM-DD")
    values: List[int] # Count of events

class RecentNoteSummary(BaseModel):
    """Summary of notes written in the last 7 days, grouped by case."""
    case_id: int
    notes_count: int

class TopMediaType(BaseModel):
    """Top file media types analyzed."""
    type: str # e.g., "jpg", "mp4"
    count: int

# --- Main Response Model ---

class OfficerDashboardSummary(BaseModel):
    """The complete response model for the officer dashboard summary."""
    stats: StatsSummary
    event_counts: EventCountData
    timeline: TimelineData
    recent_notes: List[RecentNoteSummary]
    top_media_types: List[TopMediaType]

    class Config:
        # Configuration for Pydantic V2
        from_attributes = True

# --- Recent Cases Response Model ---

class RecentCase(BaseModel):
    """Model for a single recent case item."""
    id: int
    case_code: str
    case_name: str
    created_at: datetime
    ufdr_file_count: int
    notes_count: int

    class Config:
        from_attributes = True