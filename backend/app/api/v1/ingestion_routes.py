from datetime import datetime
from typing import List, Optional

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.schemas.ingestion_schemas import UFDRUploadResponse
from app.services.security.auth_service import get_current_user
from app.services.security.rbac import require_role
from app.services.security.audit_logger import log_action
from app.services.case_code_generator import generate_case_code

from app.services.ingestion.chat_parser import parse_chats_json
from app.services.ingestion.call_parser import parse_calls_json
from app.services.ingestion.contact_parser import parse_contacts_json
from app.services.ingestion.media_parser import parse_media_json


# ✅ IMPORTANT: NO PREFIX HERE
router = APIRouter(tags=["Ingestion"])


@router.post("/upload", response_model=UFDRUploadResponse)
async def upload_ufdr_files(
    files: List[UploadFile] = File(...),

    # Existing case
    case_id: Optional[int] = Query(None),

    # New case option
    case_name: Optional[str] = Query(None),

    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    require_role(current_user, ["Admin", "IO"])

    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    # =========================
    # CASE HANDLING
    # =========================
    if case_id:
        case = db.query(models.Case).filter(models.Case.id == case_id).first()
        if not case:
            raise HTTPException(status_code=404, detail="Case not found")
    else:
        if not case_name:
            raise HTTPException(
                status_code=400,
                detail="Provide case_id OR case_name for new case"
            )

        # ✅ Auto generate case_code
        case_code = generate_case_code(db)

        case = models.Case(
            case_name=case_name.strip(),
            case_code=case_code,
            created_by=current_user.id
        )
        db.add(case)
        db.commit()
        db.refresh(case)

    # =========================
    # CREATE UFDR SESSION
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
        raise HTTPException(status_code=500, detail=f"UFDR creation failed: {str(e)}")

    processed = []
    failed = []

    # =========================
    # PROCESS FILES
    # =========================
    for file in files:
        try:
            content = await file.read()
            print(f"[DEBUG] Uploaded {file.filename} size: {len(content)} bytes")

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
    # IF NOTHING PROCESSED → CLEANUP
    # =========================
    if not processed:
        try:
            db.delete(ufdr)
            db.commit()
        except:
            db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"No files processed: {failed}"
        )

    # =========================
    # AUDIT LOG
    # =========================
    try:
        log_action(
            db=db,
            user_id=current_user.id,
            endpoint="/api/v1/ingestion/upload",
            action="UFDR_UPLOAD",
            details=f"CASE={case.id},UFDR={ufdr.id},FILES={processed},FAILED={failed}"
        )
    except:
        pass

    # ✅ MATCHES UFDRUploadResponse SCHEMA
    return {
        "ufdr_id": ufdr.id,
        "filename": ufdr.filename,
        "message": f"{len(processed)} files uploaded, {len(failed)} failed"
    }
