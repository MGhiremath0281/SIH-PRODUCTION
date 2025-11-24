import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes


def parse_contacts_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)
    raw = json.loads(decrypted.decode("utf-8"))

    for row in raw:
        if row.get("source") != "contacts.xml":
            continue

        data = row.get("data", {})

        contact = models.Contact(
            ufdr_id=ufdr_id,
            name=data.get("Name"),
            phone=data.get("Phone"),
            email=data.get("Email"),
        )
        db.add(contact)

    db.commit()
