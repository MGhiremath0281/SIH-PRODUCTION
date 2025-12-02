from app.db.models import (
    ChatMessage, CallLog, BrowserHistory, DownloadHistory,
    LocationHistory, UFDRIntel, UFDRFile
)
from datetime import datetime

def get_crosscase_timeline(db, case_ids):
    # Get UFDRs for these cases
    ufdrs = db.query(UFDRFile).filter(UFDRFile.case_id.in_(case_ids)).all()

    ufdr_ids = [u.id for u in ufdrs]
    if not ufdr_ids:
        return {"events": []}

    events = []

    # CHATS
    chats = db.query(ChatMessage).filter(ChatMessage.ufdr_id.in_(ufdr_ids)).all()
    for c in chats:
        events.append({
            "timestamp": c.timestamp.isoformat() if c.timestamp else None,
            "type": "chat",
            "text": c.text,
            "sender": c.sender,
            "receiver": c.receiver,
            "ufdr_id": c.ufdr_id
        })

    # CALLS
    calls = db.query(CallLog).filter(CallLog.ufdr_id.in_(ufdr_ids)).all()
    for c in calls:
        events.append({
            "timestamp": c.timestamp.isoformat() if c.timestamp else None,
            "type": "call",
            "caller": c.caller,
            "callee": c.callee,
            "duration": c.duration_seconds,
            "ufdr_id": c.ufdr_id
        })

    # BROWSER HISTORY
    bh = db.query(BrowserHistory).filter(BrowserHistory.ufdr_id.in_(ufdr_ids)).all()
    for b in bh:
        events.append({
            "timestamp": b.visit_time.isoformat() if b.visit_time else None,
            "type": "browser",
            "url": b.url,
            "domain": b.domain,
            "title": b.title,
            "ufdr_id": b.ufdr_id
        })

    # DOWNLOAD HISTORY
    dh = db.query(DownloadHistory).filter(DownloadHistory.ufdr_id.in_(ufdr_ids)).all()
    for d in dh:
        events.append({
            "timestamp": d.download_time.isoformat() if d.download_time else None,
            "type": "download",
            "url": d.url,
            "file": d.file_name,
            "ufdr_id": d.ufdr_id
        })

    # LOCATIONS
    locs = db.query(LocationHistory).filter(LocationHistory.ufdr_id.in_(ufdr_ids)).all()
    for l in locs:
        events.append({
            "timestamp": l.timestamp.isoformat() if l.timestamp else None,
            "type": "location",
            "lat": l.latitude,
            "lon": l.longitude,
            "source": l.source,
            "ufdr_id": l.ufdr_id
        })

    # INTEL
    intel = db.query(UFDRIntel).filter(UFDRIntel.ufdr_id.in_(ufdr_ids)).all()
    for i in intel:
        events.append({
            "timestamp": i.created_at.isoformat() if i.created_at else None,
            "type": "intel",
            "intel_type": i.intel_type,
            "intel_key": i.intel_key,
            "intel_value": i.intel_value,
            "ufdr_id": i.ufdr_id
        })

    # SORT TIMELINE
    events = [e for e in events if e["timestamp"]]
    events.sort(key=lambda x: x["timestamp"])

    return {"total_events": len(events), "events": events}
