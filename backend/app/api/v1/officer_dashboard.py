# app/api/v1/dashboard.py (Fixed and Updated)
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, literal_column
from datetime import datetime, timedelta
from typing import List

from app.db.session import get_db
from app.db import models
from app.services.security.auth_service import get_current_user

# Import the new Pydantic schemas (FIXED: changed RecentCaseNoteSummary to RecentNoteSummary)
from app.schemas.dashboard import (
    OfficerDashboardSummary,
    RecentCase,
    RecentNoteSummary,  # <-- CORRECTED IMPORT NAME
    StatsSummary,
    EventCountData,
    TimelineData,
    TopMediaType
)

router = APIRouter(prefix="/dashboard", tags=["Officer Dashboard"])


@router.get(
    "/summary",
    response_model=OfficerDashboardSummary,
    summary="Get Officer Dashboard Summary and Key Metrics",
    description="Returns a comprehensive summary of an officer's activity, including basic stats, event distribution, daily timeline, recent notes, and top media types. All data is scoped to cases created by the current user.",
)
def officer_dashboard(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Return officer-level dashboard summary:
      - stats (total_cases, notes_written, unread_alerts, total_ufdr_files, average_notes_per_case)
      - event_counts (Chats, Calls, Media)
      - timeline (daily chat counts over last 30 days)
      - recent_notes (notes in last 7 days grouped by case)
      - top_media_types (top 5 by count)
    All queries are filtered to Cases created_by == current_user.id
    """
    user_id = current_user.id

    # ----- 1. Basic Stats -----
    total_cases = (
        db.query(func.count(models.Case.id))
        .filter(models.Case.created_by == user_id)
        .scalar()
        or 0
    )

    total_notes = (
        db.query(func.count(models.CaseNote.id))
        .filter(models.CaseNote.user_id == user_id)
        .scalar()
        or 0
    )

    unread_alerts = (
        db.query(func.count(models.Notification.id))
        .filter(models.Notification.user_id == user_id, models.Notification.is_read == 0)
        .scalar()
        or 0
    )

    total_ufdr_files = (
        db.query(func.count(models.UFDRFile.id))
        .join(models.Case, models.UFDRFile.case_id == models.Case.id)
        .filter(models.Case.created_by == user_id)
        .scalar()
        or 0
    )

    # Calculate average notes per case
    average_notes_per_case = (
        total_notes / total_cases
        if total_cases > 0
        else 0.0
    )

    stats_summary = StatsSummary(
        total_cases=total_cases,
        notes_written=total_notes,
        unread_alerts=unread_alerts,
        total_ufdr_files=total_ufdr_files,
        average_notes_per_case=round(average_notes_per_case, 2)
    )

    # ----- 2. Event Counts (Chats / Calls / Media) -----
    chats = (
        db.query(func.count(models.ChatMessage.id))
        .join(models.UFDRFile, models.ChatMessage.ufdr_id == models.UFDRFile.id)
        .join(models.Case, models.UFDRFile.case_id == models.Case.id)
        .filter(models.Case.created_by == user_id)
        .scalar()
        or 0
    )

    calls = (
        db.query(func.count(models.CallLog.id))
        .join(models.UFDRFile, models.CallLog.ufdr_id == models.UFDRFile.id)
        .join(models.Case, models.UFDRFile.case_id == models.Case.id)
        .filter(models.Case.created_by == user_id)
        .scalar()
        or 0
    )

    media = (
        db.query(func.count(models.MediaFile.id))
        .join(models.UFDRFile, models.MediaFile.ufdr_id == models.UFDRFile.id)
        .join(models.Case, models.UFDRFile.case_id == models.Case.id)
        .filter(models.Case.created_by == user_id)
        .scalar()
        or 0
    )
    event_counts = EventCountData(
        labels=["Chats", "Calls", "Media"],
        values=[chats, calls, media]
    )

    # ----- 3. Timeline: daily chat counts (last 30 days) -----
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)

    timeline_q = (
        db.query(func.date(models.ChatMessage.timestamp).label("day"), func.count(models.ChatMessage.id).label("count"))
        .join(models.UFDRFile, models.ChatMessage.ufdr_id == models.UFDRFile.id)
        .join(models.Case, models.UFDRFile.case_id == models.Case.id)
        .filter(models.Case.created_by == user_id)
        .filter(models.ChatMessage.timestamp >= thirty_days_ago)
        .group_by(literal_column("day"))
        .order_by(literal_column("day"))
        .all()
    )
    timeline_labels = [str(r.day) for r in timeline_q if r.day is not None]
    timeline_values = [r.count for r in timeline_q if r.day is not None]
    timeline_data = TimelineData(
        labels=timeline_labels,
        values=timeline_values
    )

    # ----- 4. Recent 7-day Notes per case -----
    last_7_days = datetime.utcnow() - timedelta(days=7)
    recent_notes_q = (
        db.query(models.CaseNote.case_id, func.count(models.CaseNote.id).label("notes_count"))
        .filter(models.CaseNote.user_id == user_id)
        .filter(models.CaseNote.created_at >= last_7_days)
        .group_by(models.CaseNote.case_id)
        .order_by(desc(literal_column("notes_count")))
        .all()
    )
    recent_notes = [RecentNoteSummary(case_id=r.case_id, notes_count=r.notes_count) for r in recent_notes_q]

    # ----- 5. Top 5 Media Types -----
    top_media_q = (
        db.query(models.MediaFile.file_type.label("type"), func.count(models.MediaFile.id).label("count"))
        .join(models.UFDRFile, models.MediaFile.ufdr_id == models.UFDRFile.id)
        .join(models.Case, models.UFDRFile.case_id == models.Case.id)
        .filter(models.Case.created_by == user_id)
        .group_by(models.MediaFile.file_type)
        .order_by(desc(literal_column("count")))
        .limit(5)
        .all()
    )
    top_media_types = [TopMediaType(type=r.type, count=r.count) for r in top_media_q]

    # ----- Final Response -----
    return OfficerDashboardSummary(
        stats=stats_summary,
        event_counts=event_counts,
        timeline=timeline_data,
        recent_notes=recent_notes,
        top_media_types=top_media_types,
    )


@router.get(
    "/recent-cases",
    response_model=List[RecentCase],
    summary="Get Recent Cases created by the officer",
    description="Returns a list of the most recently created cases by the current officer, including aggregated counts of UFDR files and notes for each case.",
)
def recent_cases(
    limit: int = 5,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Return recent cases for the officer (cases created by this officer).
    Returns a list of RecentCase objects.
    """
    user_id = current_user.id

    subq_ufdr_count = (
        db.query(models.UFDRFile.case_id.label("case_id"), func.count(models.UFDRFile.id).label("ufdr_count"))
        .group_by(models.UFDRFile.case_id)
        .subquery()
    )

    subq_notes_count = (
        db.query(models.CaseNote.case_id.label("case_id"), func.count(models.CaseNote.id).label("notes_count"))
        .filter(models.CaseNote.user_id == user_id)
        .group_by(models.CaseNote.case_id)
        .subquery()
    )

    q = (
        db.query(
            models.Case.id,
            models.Case.case_code,
            models.Case.case_name,
            models.Case.created_at,
            func.coalesce(subq_ufdr_count.c.ufdr_count, 0).label("ufdr_file_count"),
            func.coalesce(subq_notes_count.c.notes_count, 0).label("notes_count"),
        )
        .outerjoin(subq_ufdr_count, models.Case.id == subq_ufdr_count.c.case_id)
        .outerjoin(subq_notes_count, models.Case.id == subq_notes_count.c.case_id)
        .filter(models.Case.created_by == user_id)
        .order_by(desc(models.Case.created_at))
        .limit(limit)
        .all()
    )

    # Use the Pydantic model constructor for the final output
    cases = [
        RecentCase(
            id=c.id,
            case_code=c.case_code,
            case_name=c.case_name,
            created_at=c.created_at,
            ufdr_file_count=c.ufdr_file_count,
            notes_count=c.notes_count,
        )
        for c in q
    ]

    return cases