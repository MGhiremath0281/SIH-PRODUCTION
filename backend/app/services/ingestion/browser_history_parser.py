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

    # JSON root can be:
    # - list
    # - dict with "data"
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

        # ---------- URL ----------
        url = row.get("url") or row.get("URL")
        if not url or not isinstance(url, str) or url.strip() == "":
            skipped += 1
            continue

        # ---------- DOMAIN (must be ONLY hostname) ----------
        domain_raw = row.get("domain") or row.get("Domain")
        if domain_raw:
            domain = domain_raw[:255]  # enforce limit
        else:
            try:
                parsed = urlparse(url)
                domain = parsed.netloc[:255] if parsed.netloc else None
            except Exception:
                domain = None

        # ---------- TITLE ----------
        title = row.get("title") or row.get("Title")
        if not title or str(title).strip().lower() in ("null", ""):
            title = None

        # ---------- BROWSER ----------
        browser = (
            row.get("browser")
            or row.get("Browser")
            or row.get("source")
            or "Unknown"
        )

        # Clean browser length (avoid varchar overflow)
        if browser:
            browser = str(browser)[:100]

        # ---------- VISIT TIME ----------
        visit_time_raw = row.get("visit_time") or row.get("VisitTime")
        visit_time = normalize_timestamp(visit_time_raw) if visit_time_raw else None

        # ---------- VISIT COUNT ----------
        visit_count_raw = row.get("visit_count") or row.get("VisitCount")
        try:
            visit_count = int(visit_count_raw) if visit_count_raw else None
        except:
            visit_count = None

        # ---------- CASE TAG ----------
        case_tag = row.get("case_tag") or row.get("CaseTag")
        if case_tag:
            case_tag = str(case_tag)[:100]

        # ---------- INSERT ----------
        entry = models.BrowserHistory(
            ufdr_id=ufdr_id,
            url=url,
            domain=domain,
            title=title,
            browser=browser,
            case_tag=case_tag,
            visit_time=visit_time,
            visit_count=visit_count,
        )

        db.add(entry)
        inserted += 1

    db.commit()
    print(f"[BROWSER_HISTORY] inserted: {inserted}, skipped: {skipped}")
