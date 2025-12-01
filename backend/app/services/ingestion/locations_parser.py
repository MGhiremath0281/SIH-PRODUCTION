import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_locations_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    decrypted = decrypt_bytes(file_bytes)

    try:
        payload = json.loads(decrypted.decode("utf-8"))
    except Exception as e:
        print(f"[LOCATIONS] JSON decode failed: {e}")
        return

    # UFDR may return:
    #   { "data": [ ... ] }
    # OR
    #   [ ... ]
    rows = payload["data"] if isinstance(payload, dict) and "data" in payload else payload

    if not isinstance(rows, list):
        print("[LOCATIONS] ERROR: rows is not a list")
        return

    inserted = 0
    skipped = 0

    for row in rows:

        if not isinstance(row, dict):
            skipped += 1
            continue

        # UFDR KEYS (lowercase from your XML structure)
        lat = row.get("latitude") or row.get("Latitude")
        lon = row.get("longitude") or row.get("Longitude")
        timestamp = row.get("timestamp") or row.get("Timestamp")
        source = row.get("source") or row.get("Source")
        case_tag = row.get("case_tag") or row.get("CaseTag")

        # Mandatory fields
        if not lat or not lon:
            skipped += 1
            continue

        # Store clean lat/lon values
        entry = models.LocationHistory(
            ufdr_id=ufdr_id,
            latitude=str(lat).strip(),
            longitude=str(lon).strip(),
            timestamp=normalize_timestamp(timestamp) if timestamp else None,
            source=source,
            case_tag=case_tag
        )

        db.add(entry)
        inserted += 1

    db.commit()
    print(f"[LOCATIONS] inserted: {inserted}, skipped: {skipped}")
