import json
from sqlalchemy.orm import Session
from app.db import models
from app.services.crypto.aes_decryptor import decrypt_bytes
from app.services.ingestion.metadata_extractor import normalize_timestamp

# This function handles the ingestion of Download History data
def parse_downloads_json(db: Session, file_bytes: bytes, filename: str, user_id: int, ufdr_id: int):
    # 1. Decrypt the file bytes
    decrypted = decrypt_bytes(file_bytes)
    
    # 2. Load the JSON payload
    payload = json.loads(decrypted.decode("utf-8"))

    # Determine if 'payload' is an object containing a 'data' array, or is the array itself
    rows = payload.get("data", []) if isinstance(payload, dict) else payload

    inserted = 0
    skipped = 0

    for row in rows:
        if not isinstance(row, dict):
            skipped += 1
            continue

        # Safely get key data, checking for common variations (e.g., 'file_name' or 'filename')
        fname = row.get("file_name") or row.get("filename")
        url = row.get("url")
        ts = row.get("download_time") or row.get("timestamp")
        ftype = row.get("file_type")

        # Basic validation
        if not fname or not url:
            skipped += 1
            continue

        # Create the database model instance
        entry = models.DownloadHistory(
            ufdr_id=ufdr_id,
            file_name=fname,
            url=url,
            # Normalize timestamp before saving
            download_time=normalize_timestamp(ts) if ts else None,
            file_type=ftype
        )

        db.add(entry)
        inserted += 1

    db.commit()
    print(f"[DOWNLOADS] inserted: {inserted}, skipped: {skipped}")