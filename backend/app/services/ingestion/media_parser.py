import json
from sqlalchemy.orm import Session

from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.evidence.evidence_engine import save_evidence


def parse_media_json(
    db: Session,
    file_bytes: bytes,
    filename: str,
    user_id: int,
    ufdr_id: int
):
    decrypted = decrypt_bytes(file_bytes)
    raw = json.loads(decrypted.decode("utf-8"))

    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    case_id = ufdr.case_id if ufdr else None

    for row in raw:
        media = models.MediaFile(
            ufdr_id=ufdr_id,
            source_file=row.get("source_file"),
            file_type=row.get("type"),
            file_path=row.get("path"),
            size=row.get("size"),
        )

        db.add(media)
        db.flush()

        # ✅ Detect threats in filename
        if case_id and media.source_file:
            save_evidence(
                db=db,
                ufdr_id=ufdr_id,
                case_id=case_id,
                message_id=None,
                text=media.source_file
            )

    db.commit()
