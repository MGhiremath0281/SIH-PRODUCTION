import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_locations_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)
    payload = json.loads(decrypted.decode("utf-8"))

    rows = payload.get("data", []) if isinstance(payload, dict) else payload

    inserted = 0
    skipped = 0

    for row in rows:
        if not isinstance(row, dict):
            skipped += 1
            continue

        lat = row.get("Latitude") or "0"
        lon = row.get("Longitude") or "0"
        ts = row.get("Timestamp") or row.get("FirstSeen")

        db.add(models.LocationHistory(
            ufdr_id=ufdr_id,
            latitude=str(lat),
            longitude=str(lon),
            timestamp=normalize_timestamp(ts) if ts else None
        ))

        inserted += 1

    db.commit()
    print(f"[LOCATIONS] inserted: {inserted}, skipped: {skipped}")


