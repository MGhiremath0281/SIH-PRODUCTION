import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_chats_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)
    raw = json.loads(decrypted.decode("utf-8"))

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

    db.commit()
