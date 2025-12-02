import json, base64
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_chats_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

    try:
        decrypted = decrypt_bytes(file_bytes)
        raw = json.loads(decrypted.decode())
        is_binary = False
    except:
        decrypted = file_bytes
        raw = None
        is_binary = True

    if is_binary:
        db.add(models.UFDRIntel(
            ufdr_id=ufdr_id,
            intel_type="RAW_BINARY",
            intel_key=filename,
            intel_value=base64.b64encode(decrypted).decode()
        ))
        db.commit()
        return

    # --- FIX 1: handle single-object JSON ---
    if isinstance(raw, dict):
        raw = [raw]

    for row in raw:

        # row is { "data": {...}, ... }
        data = row.get("data", {})

        # --- FIX 2: WhatsApp text is in "content" ---
        text = (
            data.get("body")
            or data.get("content")
            or data.get("text")
            or None
        )

        db.add(models.ChatMessage(
            ufdr_id=ufdr_id,
            sender=data.get("sender"),
            receiver=data.get("receiver"),
            timestamp=normalize_timestamp(data.get("timestamp")),
            text=text,
            platform=data.get("app") or "Unknown"
        ))

    db.commit()
