from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import TextArtifact
from urllib.parse import urlparse

router = APIRouter(prefix="/api/v1/crosscase", tags=["Cross-Case Summary"])

@router.post("/summary")
def crosscase_summary(payload: dict, db: Session = Depends(get_db)):
    case_ids = payload.get("case_ids", [])
    ufdr_ids = payload.get("ufdr_ids", [])

    q = db.query(TextArtifact)

    if ufdr_ids:
        q = q.filter(TextArtifact.ufdr_id.in_(ufdr_ids))
    elif case_ids:
        q = q.filter(TextArtifact.case_id.in_(case_ids))
    else:
        return {"error": "case_ids or ufdr_ids required"}

    rows = q.all()

    all_phones = set()
    all_emails = set()
    all_domains = set()
    all_names = set()

    for r in rows:
        if r.phone_numbers:
            all_phones.update(r.phone_numbers)
        if r.emails:
            all_emails.update(r.emails)
        if r.urls:
            for u in r.urls:
                try:
                    d = urlparse(u).netloc
                    if d:
                        all_domains.add(d)
                except:
                    pass
        if r.names:
            all_names.update(r.names)

    return {
        "total_text_artifacts": len(rows),
        "unique_phones": len(all_phones),
        "unique_emails": len(all_emails),
        "unique_domains": len(all_domains),
        "unique_names": len(all_names),

        "phones_sample": list(all_phones)[:20],
        "emails_sample": list(all_emails)[:20],
        "domains_sample": list(all_domains)[:20],
    }
