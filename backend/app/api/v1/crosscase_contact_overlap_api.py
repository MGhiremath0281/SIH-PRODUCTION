from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import TextArtifact

contact_overlap_bp = APIRouter(prefix="/api/v1/crosscase", tags=["Cross-Case"])

@contact_overlap_bp.post("/contacts/overlap")
def contact_overlap(payload: dict, db: Session = Depends(get_db)):
    case_ids = payload.get("case_ids", [])
    ufdr_ids = payload.get("ufdr_ids", [])

    q = db.query(TextArtifact)

    if ufdr_ids:
        q = q.filter(TextArtifact.ufdr_id.in_(ufdr_ids))
    elif case_ids:
        q = q.filter(TextArtifact.case_id.in_(case_ids))
    else:
        return {"error": "case_ids or ufdr_ids required"}

    rows = q.with_entities(
        TextArtifact.ufdr_id,
        TextArtifact.case_id,
        TextArtifact.phone_numbers,
        TextArtifact.names
    ).all()

    phone_map = {}  # phone → {ufdr_set, case_set, names_set}

    for ufdr_id, case_id, phones, names in rows:
        if not phones:
            continue

        for ph in phones:
            ph_norm = ph.strip()
            if ph_norm not in phone_map:
                phone_map[ph_norm] = {
                    "ufdrs": set(),
                    "cases": set(),
                    "names": set()
                }
            phone_map[ph_norm]["ufdrs"].add(ufdr_id)
            phone_map[ph_norm]["cases"].add(case_id)
            if names:
                for n in names:
                    phone_map[ph_norm]["names"].add(n)

    result = []
    for phone, data in phone_map.items():
        if len(data["ufdrs"]) > 1:
            result.append({
                "phone": phone,
                "count_ufdrs": len(data["ufdrs"]),
                "count_cases": len(data["cases"]),
                "ufdr_ids": list(data["ufdrs"]),
                "case_ids": list(data["cases"]),
                "names": list(data["names"])
            })

    return {
        "overlaps": sorted(result, key=lambda x: x["count_ufdrs"], reverse=True)
    }
