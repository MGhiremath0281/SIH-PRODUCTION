# backend/app/api/v1/ai_text_routes.py

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.schemas.ai_text_schemas import QueryRequest, QueryResponse, QueryResultItem
from app.services.security.auth_service import get_current_user
from app.services.security.audit_logger import log_action
from app.services.ai_text.query_engine import run_query
from app.services.security.rbac import ensure_can_access_ufdr

router = APIRouter()


@router.post("/query", response_model=QueryResponse)
def query_ufdr(
    request: QueryRequest,
    ufdr_id: int | None = Query(default=None),
    sender: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    RBAC:
    - Admin & Analyst:
        - can query any UFDR (or all UFDRs if ufdr_id is None)
    - IO:
        - if ufdr_id is provided: must own that UFDR
        - if ufdr_id is omitted: query across all UFDRs uploaded by this IO
    - others: forbidden
    """

    allowed_ufdr_ids: list[int] | None = None

    if current_user.role in ("Admin", "Analyst"):
        # full access; if ufdr_id is provided, still verify it exists for better errors
        if ufdr_id is not None:
            ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
            if not ufdr:
                raise HTTPException(status_code=404, detail="UFDR not found")
        # allowed_ufdr_ids remains None (no RBAC restriction)
    elif current_user.role == "IO":
        if ufdr_id is not None:
            ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
            if not ufdr:
                raise HTTPException(status_code=404, detail="UFDR not found")
            ensure_can_access_ufdr(current_user, ufdr)
            allowed_ufdr_ids = [ufdr_id]
        else:
            ufdrs = (
                db.query(models.UFDRFile)
                .filter(models.UFDRFile.uploaded_by_id == current_user.id)
                .all()
            )
            allowed_ufdr_ids = [u.id for u in ufdrs]
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to run queries.",
        )

    results_raw = run_query(
        db=db,
        query=request.query,
        ufdr_id=ufdr_id,
        sender=sender,
        limit=limit,
        allowed_ufdr_ids=allowed_ufdr_ids,
    )

    results = [
        QueryResultItem(
            id=item["id"],
            type=item["type"],
            text=item["text"],
            timestamp=item.get("timestamp"),
            entities=item.get("entities"),
            risk_tags=item.get("risk_tags"),
        )
        for item in results_raw
    ]

    log_action(
        db=db,
        user_id=current_user.id,
        endpoint="/api/v1/ai-text/query",
        action="QUERY",
        details=f"query={request.query}, ufdr_id={ufdr_id}, sender={sender}, limit={limit}",
    )

    return QueryResponse(query=request.query, results=results)
