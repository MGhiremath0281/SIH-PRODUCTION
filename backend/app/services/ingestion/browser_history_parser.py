import json
from urllib.parse import urlparse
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

    # JSON may be a dict with "data" OR a raw list
    if isinstance(payload, dict):
        rows = payload.get("data", [])
    elif isinstance(payload, list):
        rows = payload
    else:
        print("[BROWSER] Unsupported JSON format")
        return

    inserted = 0
    skipped = 0

    for row in rows:
        print(f"[DEBUG BROWSER ROW] {row}")

        if not isinstance(row, dict):
            skipped += 1
            continue

        url = row.get("url") or row.get("URL")
        if not url:
            skipped += 1
            continue

        # Extract domain if not provided
        domain = row.get("domain") or row.get("Domain")
        if not domain:
            try:
                domain = urlparse(url).netloc
            except Exception:
                domain = None

        title = row.get("title") or row.get("Title")
        browser = row.get("browser") or row.get("Browser") or row.get("source")
        case_tag = row.get("case_tag") or row.get("CaseTag")

        # Optional fields
        visit_time = (
            normalize_timestamp(row.get("visit_time"))
            if row.get("visit_time")
            else None
        )

        visit_count = row.get("visit_count") or row.get("VisitCount")

        entry = models.BrowserHistory(
            ufdr_id=ufdr_id,
            url=url,
            domain=domain,
            title=title,
            browser=browser,
            case_tag=case_tag,
            visit_time=visit_time,
            visit_count=visit_count
        )

        db.add(entry)
        inserted += 1

    db.commit()
    print(f"[BROWSER_HISTORY] inserted: {inserted}, skipped: {skipped}")
