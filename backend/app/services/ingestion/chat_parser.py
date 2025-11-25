import json
from sqlalchemy.orm import Session

from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp
from app.services.evidence.evidence_engine import save_evidence


def parse_chats_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)
    raw = json.loads(decrypted.decode("utf-8"))

    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    case_id = ufdr.case_id if ufdr else None

    for row in raw:
        if row.get("source") != "chats.xml":
            continue

        data = row.get("data", {})

        chat = models.ChatMessage(
            ufdr_id=ufdr_id,
            sender=data.get("sender"),
            receiver=data.get("receiver"),
            timestamp=normalize_timestamp(data.get("timestamp")),
            text=data.get("body"),
            platform=data.get("app") or "Unknown",
        )

        db.add(chat)
        db.flush()

        # Detect threats inside chat text
        if case_id and chat.text:
            save_evidence(
                db=db,
                ufdr_id=ufdr_id,
                case_id=case_id,
                message_id=chat.id,
                text=chat.text
            )

    db.commit()
