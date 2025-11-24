import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_calls_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)
    raw = json.loads(decrypted.decode("utf-8"))

    for row in raw:
        if row.get("source") != "call_logs.xml":
            continue

        data = row.get("data", {})

        call = models.CallLog(
            ufdr_id=ufdr_id,
            caller=data.get("Caller"),
            callee=data.get("Callee"),
            timestamp=normalize_timestamp(data.get("Timestamp")),
            duration_seconds=int(data.get("Duration") or 0),
            call_type=data.get("Type"),
        )
        db.add(call)

    db.commit()
