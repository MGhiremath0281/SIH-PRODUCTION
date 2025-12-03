# app/services/crosscase/network_service.py

from sqlalchemy.orm import Session
from sqlalchemy import func, distinct
import math 

from app.db.models import (
    UFDRFile, ChatMessage, CallLog, BrowserHistory, DownloadHistory,
    LocationHistory, UFDRIntel
)

# --- ULTRA-AGGRESSIVE CONFIGURATION THRESHOLDS ---
CHAT_MIN_INTERACTIONS = 7   # Min messages between a single pair (Increased from 3)
CALL_MIN_INTERACTIONS = 5   # Min calls between a single pair (Increased from 2)
BROWSER_MIN_HITS = 15       # Min visits to a domain (Increased from 5)
LOCATION_ROUNDING_DECIMALS = 2 # Round latitude/longitude to this many decimals (~1.1 km radius) (Reduced from 3)
DOWNLOAD_MIN_COUNT = 3      # Require at least 3 downloads of the same URL (New aggressive filter)
# --------------------------------

def build_crosscase_network(db: Session, case_ids: list[int]):
    """
    Build network graph with ultra-aggressive filtering to minimize node count
    and focus only on entities with the highest frequency of interaction.
    """

    # 1) Fetch UFDRs and IDs
    ufdrs = db.query(UFDRFile).filter(UFDRFile.case_id.in_(case_ids)).all()
    ufdr_ids = [u.id for u in ufdrs]

    if not ufdr_ids:
        return {"nodes": [], "edges": []}

    nodes = set()
    edges = []

    # Add UFDR files as explicit nodes
    for u in ufdrs:
        nodes.add(f"UFDR-{u.id}")

    # -----------------------------
    # CHATS & CALLS (VERY High-Frequency Pairs)
    # -----------------------------

    # CHATS
    chat_pairs = (
        db.query(
            ChatMessage.sender,
            ChatMessage.receiver,
            func.count().label("interaction_count")
        )
        .filter(ChatMessage.ufdr_id.in_(ufdr_ids))
        .filter(ChatMessage.sender.isnot(None), ChatMessage.receiver.isnot(None))
        .group_by(ChatMessage.sender, ChatMessage.receiver)
        .having(func.count() >= CHAT_MIN_INTERACTIONS)
        .all()
    )
    for sender, receiver, count in chat_pairs:
        nodes.add(sender)
        nodes.add(receiver)
        edges.append({"source": sender, "target": receiver, "type": "chat", "weight": count})

    # CALLS
    call_pairs = (
        db.query(
            CallLog.caller,
            CallLog.callee,
            func.count().label("interaction_count")
        )
        .filter(CallLog.ufdr_id.in_(ufdr_ids))
        .filter(CallLog.caller.isnot(None), CallLog.callee.isnot(None))
        .group_by(CallLog.caller, CallLog.callee)
        .having(func.count() >= CALL_MIN_INTERACTIONS)
        .all()
    )
    for caller, callee, count in call_pairs:
        nodes.add(caller)
        nodes.add(callee)
        edges.append({"source": caller, "target": callee, "type": "call", "weight": count})

    # -----------------------------
    # BROWSER HISTORY (VERY High-Frequency Domains)
    # -----------------------------
    bh_important = (
        db.query(
            BrowserHistory.ufdr_id,
            BrowserHistory.domain,
            func.count().label("hit_count")
        )
        .filter(BrowserHistory.ufdr_id.in_(ufdr_ids))
        .filter(BrowserHistory.domain.isnot(None))
        .group_by(BrowserHistory.ufdr_id, BrowserHistory.domain)
        .having(func.count() >= BROWSER_MIN_HITS)
        .all()
    )
    for ufdr_id, domain, count in bh_important:
        nodes.add(domain)
        edges.append({"source": f"UFDR-{ufdr_id}", "target": domain, "type": "browser", "weight": count})

    # -----------------------------
    # DOWNLOAD HISTORY (Requires Multiple Downloads of the Same URL)
    # -----------------------------
    # Requires at least DOWNLOAD_MIN_COUNT repeated downloads of the exact same URL.
    dl_distinct_urls = (
        db.query(
            DownloadHistory.ufdr_id,
            DownloadHistory.url,
            func.count().label("download_count")
        )
        .filter(DownloadHistory.ufdr_id.in_(ufdr_ids))
        .filter(DownloadHistory.url.isnot(None))
        .group_by(DownloadHistory.ufdr_id, DownloadHistory.url)
        .having(func.count() >= DOWNLOAD_MIN_COUNT)
        .all()
    )
    for d_ufdr_id, url, count in dl_distinct_urls:
        nodes.add(url)
        edges.append({"source": f"UFDR-{d_ufdr_id}", "target": url, "type": "download", "weight": count})

    # -----------------------------
    # LOCATIONS (EXTREMELY Coarse Rounding)
    # -----------------------------
    # Rounding to 2 decimals groups points within approximately 1.1 km. This is a big reduction.
    location_key_expr = func.concat(
        func.round(LocationHistory.latitude, LOCATION_ROUNDING_DECIMALS),
        ',',
        func.round(LocationHistory.longitude, LOCATION_ROUNDING_DECIMALS)
    )

    loc_important = (
        db.query(
            LocationHistory.ufdr_id,
            location_key_expr.label("loc_key"),
            func.count().label("visit_count")
        )
        .filter(LocationHistory.ufdr_id.in_(ufdr_ids))
        .filter(LocationHistory.latitude.isnot(None), LocationHistory.longitude.isnot(None))
        .group_by(LocationHistory.ufdr_id, location_key_expr)
        .having(func.count() >= 1) # Relying on coarse rounding for grouping
        .all()
    )

    for l_ufdr_id, loc_key, count in loc_important:
        nodes.add(f"LOCATION-{loc_key}")
        edges.append({"source": f"UFDR-{l_ufdr_id}", "target": f"LOCATION-{loc_key}", "type": "location", "weight": count})

    # -----------------------------
    # INTEL (No Change - Intel is always critical)
    # -----------------------------
    intel = db.query(UFDRIntel).filter(UFDRIntel.ufdr_id.in_(ufdr_ids)).all()
    for i in intel:
        if i.intel_key:
            nodes.add(i.intel_key)
            edges.append({
                "source": f"UFDR-{i.ufdr_id}",
                "target": i.intel_key,
                "type": f"intel-{i.intel_type}",
                "weight": 1
            })

    return {
        "nodes": list(nodes),
        "edges": edges
    }