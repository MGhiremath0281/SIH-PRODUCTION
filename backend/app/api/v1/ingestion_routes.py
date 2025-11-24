from datetime import datetime
from typing import List, Optional

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Depends,
    HTTPException,
    status,
    Query,
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.schemas.ingestion_schemas import (
    UFDRUploadResponse,
    UFDRItem,
    UFDRListResponse,
    ChatCreate,
)
from app.services.security.auth_service import get_current_user
from app.services.security.audit_logger import log_action
from app.services.security.rbac import require_role, ensure_can_access_ufdr

from app.services.ingestion.chat_parser import parse_chats_json
from app.services.ingestion.call_parser import parse_calls_json
from app.services.ingestion.contact_parser import parse_contacts_json
from app.services.ingestion.media_parser import parse_media_json

router = APIRouter()


# =========================
# CREATE OR ATTACH TO CASE + UPLOAD (SAFE VERSION)
# =========================
@router.post("/upload", response_model=UFDRUploadResponse)
async def upload_ufdr_files(
    files: List[UploadFile] = File(...),

    # Existing case option
    case_id: Optional[int] = Query(None, description="Attach to existing case"),

    # New case option
    case_name: Optional[str] = Query(None, description="New case name"),
    case_code: Optional[str] = Query(None, description="New case code"),

    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    require_role(current_user, ["Admin", "IO"])

    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    # =========================
    # CASE HANDLING (SAFE)
    # =========================
    case = None

    if case_id:
        case = db.query(models.Case).filter(models.Case.id == case_id).first()
        if not case:
            raise HTTPException(status_code=404, detail="Case not found")

    else:
        if not case_name or not case_code:
            raise HTTPException(
                status_code=400,
                detail="Provide case_id OR (case_name + case_code)"
            )

        existing = db.query(models.Case).filter(
            models.Case.case_code == case_code
        ).first()

        if existing:
            raise HTTPException(status_code=400, detail="case_code already exists")

        case = models.Case(
            case_name=case_name,
            case_code=case_code,
            created_by=current_user.id,
        )
        db.add(case)
        db.commit()
        db.refresh(case)

    # =========================
    # CREATE UFDR SESSION SAFELY
    # =========================
    try:
        ufdr = models.UFDRFile(
            filename=f"UFDR_CASE_{case.case_code}",
            original_name="MULTI_JSON_SESSION",
            uploaded_by_id=current_user.id,
            case_id=case.id,
            uploaded_at=datetime.utcnow()
        )

        db.add(ufdr)
        db.commit()
        db.refresh(ufdr)

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed creating UFDR session: {str(e)}"
        )

    processed = []
    failed = []

    # =========================
    # PROCESS FILES (SAFE)
    # =========================
    for file in files:
        try:
            content = await file.read()
            name = (file.filename or "").lower()

            if "call" in name:
                parse_calls_json(db, content, file.filename, current_user.id, ufdr.id)

            elif "chat" in name:
                parse_chats_json(db, content, file.filename, current_user.id, ufdr.id)

            elif "contact" in name:
                parse_contacts_json(db, content, file.filename, current_user.id, ufdr.id)

            elif "media" in name:
                parse_media_json(db, content, file.filename, current_user.id, ufdr.id)

            else:
                failed.append(f"{file.filename}: Unsupported file type")
                continue

            processed.append(file.filename)

        except Exception as e:
            db.rollback()
            failed.append(f"{file.filename}: {str(e)}")

    # =========================
    # SAFETY CHECK
    # =========================
    if not processed:
        try:
            db.delete(ufdr)
            db.commit()
        except:
            db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"No files processed successfully: {failed}"
        )

    # =========================
    # AUDIT LOG
    # =========================
    try:
        log_action(
            db=db,
            user_id=current_user.id,
            endpoint="/api/v1/ingestion/upload",
            action="UPLOAD_CASE_FILES",
            details=f"CASE_ID={case.id}, UFDR_ID={ufdr.id}, OK={processed}, FAIL={failed}",
        )
    except:
        pass  # never crash for audit logging

    return {
        "ufdr_id": ufdr.id,
        "filename": ufdr.filename,
        "message": f"Uploaded {len(processed)} files, {len(failed)} failed"
    }


# =========================
# LIST UFDRs
# =========================
@router.get("/list", response_model=UFDRListResponse)
def list_ufdrs(
    case_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role in ("Admin", "Analyst"):
        q = db.query(models.UFDRFile)
    elif current_user.role == "IO":
        q = db.query(models.UFDRFile).filter(
            models.UFDRFile.uploaded_by_id == current_user.id
        )
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed")

    if case_id:
        q = q.filter(models.UFDRFile.case_id == case_id)

    ufdrs = q.order_by(models.UFDRFile.uploaded_at.desc()).all()
    return UFDRListResponse(items=ufdrs)


# =========================
# GET SINGLE UFDR
# =========================
@router.get("/{ufdr_id}", response_model=UFDRItem)
def get_ufdr_details(
    ufdr_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    if not ufdr:
        raise HTTPException(status_code=404, detail="UFDR not found")

    ensure_can_access_ufdr(current_user, ufdr)
    return ufdr


# =========================
# MANUAL CHAT ADD
# =========================
@router.post("/{ufdr_id}/add-chat")
def add_chat_message(
    ufdr_id: int,
    chat: ChatCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    if not ufdr:
        raise HTTPException(status_code=404, detail="UFDR not found")

    require_role(current_user, ["Admin", "IO"])
    ensure_can_access_ufdr(current_user, ufdr)

    ts = chat.timestamp or datetime.utcnow()

    msg = models.ChatMessage(
        ufdr_id=ufdr_id,
        sender=chat.sender,
        receiver=chat.receiver,
        timestamp=ts,
        text=chat.text,
        platform=chat.platform,
    )

    db.add(msg)
    db.commit()
    db.refresh(msg)

    return {"status": "ok", "chat_id": msg.id}
