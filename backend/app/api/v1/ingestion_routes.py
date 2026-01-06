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

# ✅ EXISTING PARSERS
from app.services.ingestion.chat_parser import parse_chats_json
from app.services.ingestion.call_parser import parse_calls_json
from app.services.ingestion.contact_parser import parse_contacts_json
from app.services.ingestion.media_parser import parse_media_json

# ✅ NEW INTEL PARSERS
from app.services.ingestion.browser_history_parser import parse_browser_history_json
from app.services.ingestion.downloads_parser import parse_downloads_json
from app.services.ingestion.locations_parser import parse_locations_json

# ✅ NEW INSTALLED APPS PARSER
from app.services.ingestion.application_parser import parse_installed_applications_json

router = APIRouter(tags=["Ingestion"])


@router.post("/upload", response_model=UFDRUploadResponse)
async def upload_ufdr_files(
    files: List[UploadFile] = File(...),
    case_id: Optional[int] = Query(None),
    case_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    require_role(current_user, ["Admin", "IO"])

    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    # =============================================
    # CASE HANDLING
    # =============================================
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

        case_code = generate_case_code(db)

        case = models.Case(
            case_name=case_name.strip(),
            case_code=case_code,
            created_by=current_user.id
        )
        db.add(case)
        db.commit()
        db.refresh(case)

    # =============================================
    # CREATE UFDR SESSION
    # =============================================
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

    # =============================================
    # PROCESS EACH FILE
    # =============================================
    for file in files:
        content = b""
        try:
            content = await file.read()
            print(f"[DEBUG] Uploaded {file.filename} size: {len(content)} bytes")

            name = (file.filename or "").lower()

            # ---------------------------------------
            # CORE PARSERS
            # ---------------------------------------
            if "call" in name:
                parse_calls_json(db, content, file.filename, current_user.id, ufdr.id)

            elif "chat" in name and "browser" not in name:
                parse_chats_json(db, content, file.filename, current_user.id, ufdr.id)

            elif "contact" in name:
                parse_contacts_json(db, content, file.filename, current_user.id, ufdr.id)

            # ---------------------------------------
            # NEW INTEL PARSERS
            # ---------------------------------------
            elif "browser_history" in name:
                parse_browser_history_json(db, content, file.filename, current_user.id, ufdr.id)

            elif "downloads" in name:
                parse_downloads_json(db, content, file.filename, current_user.id, ufdr.id)

            elif "locations" in name:
                parse_locations_json(db, content, file.filename, current_user.id, ufdr.id)

            # ---------------------------------------
            # NEW: INSTALLED APPLICATIONS PARSER
            # ---------------------------------------
            elif "installed" in name and "app" in name:
                parse_installed_applications_json(db, content, file.filename, current_user.id, ufdr.id)

            # ---------------------------------------
            # MEDIA FILES
            # ---------------------------------------
            elif "media" in name or "gallery" in name or "image" in name:
                parse_media_json(db, content, file.filename, current_user.id, ufdr.id)

            else:
                failed.append(f"{file.filename}: Unsupported file type")
                continue

            processed.append(file.filename)

        except Exception as e:
            print(f"[ERROR] {file.filename} failed: {str(e)}")
            db.rollback()
            failed.append(f"{file.filename}: {str(e)}")

    # =============================================
    # FAIL SAFE: DELETE UFDR IF NOTHING PROCESSED
    # =============================================
    if len(processed) == 0:
        try:
            db.delete(ufdr)
            db.commit()
        except:
            db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"No files processed: {failed}"
        )

    # =============================================
    # AUDIT LOGGING
    # =============================================
    try:
        log_action(
            db=db,
            user_id=current_user.id,
            endpoint="/api/v1/ingestion/upload",
            action="UFDR_UPLOAD",
            details=f"CASE={case.id},UFDR={ufdr.id},FILES={processed},FAILED={failed}"
        )
    except Exception as e:
        print(f"[WARN] Audit log failed: {e}")

    return {
        "ufdr_id": ufdr.id,
        "filename": ufdr.filename,
        "message": f"{len(processed)} files uploaded, {len(failed)} failed",
        "processed_files": processed,
        "failed_files": failed,
    }
