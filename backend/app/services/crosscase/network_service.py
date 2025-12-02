# app/services/crosscase/network_service.py

from sqlalchemy.orm import Session
from app.db.models import (
    UFDRFile, ChatMessage, CallLog, BrowserHistory, DownloadHistory,
    LocationHistory, UFDRIntel
)

def build_crosscase_network(db: Session, case_ids: list[int]):
    """
    Build network graph:
    - Nodes: phone numbers, domains, contacts, intel keys
    - Edges: links between entities across UFDR data
    """

    # 1) Fetch UFDRs for given cases
    ufdrs = db.query(UFDRFile).filter(UFDRFile.case_id.in_(case_ids)).all()
    ufdr_ids = [u.id for u in ufdrs]

    if not ufdr_ids:
        return {"nodes": [], "edges": []}

    nodes = set()
    edges = []

    # -----------------------------
    # CHATS
    # -----------------------------
    chats = db.query(ChatMessage).filter(ChatMessage.ufdr_id.in_(ufdr_ids)).all()
    for c in chats:
        if c.sender:
            nodes.add(c.sender)
        if c.receiver:
            nodes.add(c.receiver)
        if c.sender and c.receiver:
            edges.append({"source": c.sender, "target": c.receiver, "type": "chat"})

    # -----------------------------
    # CALLS
    # -----------------------------
    calls = db.query(CallLog).filter(CallLog.ufdr_id.in_(ufdr_ids)).all()
    for c in calls:
        if c.caller:
            nodes.add(c.caller)
        if c.callee:
            nodes.add(c.callee)
        if c.caller and c.callee:
            edges.append({"source": c.caller, "target": c.callee, "type": "call"})

    # -----------------------------
    # BROWSER HISTORY
    # -----------------------------
    bh = db.query(BrowserHistory).filter(BrowserHistory.ufdr_id.in_(ufdr_ids)).all()
    for b in bh:
        if b.domain:
            nodes.add(b.domain)
            edges.append({"source": f"UFDR-{b.ufdr_id}", "target": b.domain, "type": "browser"})

    # -----------------------------
    # DOWNLOAD HISTORY
    # -----------------------------
    dl = db.query(DownloadHistory).filter(DownloadHistory.ufdr_id.in_(ufdr_ids)).all()
    for d in dl:
        if d.url:
            nodes.add(d.url)
            edges.append({"source": f"UFDR-{d.ufdr_id}", "target": d.url, "type": "download"})

    # -----------------------------
    # LOCATIONS
    # -----------------------------
    locs = db.query(LocationHistory).filter(LocationHistory.ufdr_id.in_(ufdr_ids)).all()
    for l in locs:
        loc_key = f"{l.latitude},{l.longitude}"
        nodes.add(loc_key)
        edges.append({"source": f"UFDR-{l.ufdr_id}", "target": loc_key, "type": "location"})

    # -----------------------------
    # INTEL
    # -----------------------------
    intel = db.query(UFDRIntel).filter(UFDRIntel.ufdr_id.in_(ufdr_ids)).all()
    for i in intel:
        if i.intel_key:
            nodes.add(i.intel_key)
            edges.append({
                "source": f"UFDR-{i.ufdr_id}",
                "target": i.intel_key,
                "type": f"intel-{i.intel_type}"
            })

    return {
        "nodes": list(nodes),
        "edges": edges
    }
