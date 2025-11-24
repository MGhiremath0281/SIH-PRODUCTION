# backend/app/api/v1/reporting_routes.py

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.schemas.reporting_schemas import ReportRequest
from app.services.security.auth_service import get_current_user
from app.services.security.audit_logger import log_action
from app.services.reporting.report_generator import generate_report
from app.services.security.rbac import ensure_can_access_ufdr

router = APIRouter()


@router.post("/generate")
def generate_case_report(
    request: ReportRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # RBAC: check access to UFDR first
    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == request.ufdr_id).first()
    if not ufdr:
        raise HTTPException(status_code=404, detail="UFDR not found")

    ensure_can_access_ufdr(current_user, ufdr)

    paths = generate_report(db=db, ufdr_id=request.ufdr_id, query=request.query)

    log_action(
        db=db,
        user_id=current_user.id,
        endpoint="/api/v1/reporting/generate",
        action="GENERATE_REPORT",
        details=f"ufdr_id={request.ufdr_id}, query={request.query}, txt={paths['txt']}, pdf={paths['pdf']}",
    )

    return {
        "status": "ok",
        "report_txt": paths["txt"],
        "report_pdf": paths["pdf"],
    }
