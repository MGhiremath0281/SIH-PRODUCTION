import json, base64
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes


def parse_contacts_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):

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

    for row in raw:
        data = row.get("data", {})
        db.add(models.Contact(
            ufdr_id=ufdr_id,
            name=data.get("Name"),
            phone=data.get("Phone"),
            email=data.get("Email")
        ))

    db.commit()
