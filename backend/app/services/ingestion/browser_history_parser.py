import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp


def parse_browser_history_json(
    db: Session,
    file_bytes: bytes,
    filename: str,
    user_id: int,
    ufdr_id: int
):
    decrypted = decrypt_bytes(file_bytes)

    try:
        payload = json.loads(decrypted.decode("utf-8"))
    except Exception as e:
        print(f"[BROWSER] JSON decode failed: {e}")
        return

    # ✅ Handle both formats
    if isinstance(payload, dict):
        rows = payload.get("data", [])
    elif isinstance(payload, list):
        rows = payload
    else:
        rows = []

    inserted = 0
    skipped = 0

    for row in rows:
        print(f"[DEBUG ROW] {row}")

        if not isinstance(row, dict):
            skipped += 1
            continue

        latitude = row.get("Latitude") or row.get("latitude")
        longitude = row.get("Longitude") or row.get("longitude")
        source = row.get("Source") or row.get("source")
        timestamp = row.get("Timestamp") or row.get("timestamp")

        if not latitude or not longitude:
            skipped += 1
            continue

        entry = models.BrowserHistory(
            ufdr_id=ufdr_id,
            url=f"LOCATION:{latitude},{longitude}",
            title=f"SOURCE:{source}" if source else None,
            visit_time=normalize_timestamp(timestamp) if timestamp else None
        )

        db.add(entry)
        inserted += 1

    db.commit()
    print(f"[BROWSER] inserted: {inserted}, skipped: {skipped}")
    