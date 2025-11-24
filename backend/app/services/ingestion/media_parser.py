import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes


def parse_media_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)
    raw = json.loads(decrypted.decode("utf-8"))

    for row in raw:
        media = models.MediaFile(
            ufdr_id=ufdr_id,
            source_file=row.get("source_file"),
            file_type=row.get("type"),
            file_path=row.get("path"),
            size=row.get("size"),
        )
        db.add(media)

    db.commit()
