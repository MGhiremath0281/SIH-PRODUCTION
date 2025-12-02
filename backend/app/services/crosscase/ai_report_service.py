from sqlalchemy.orm import Session
from app.services.crosscase.timeline_service import get_crosscase_timeline
from app.services.crosscase.chat_similarity_service import compute_chat_similarity_score
from app.services.crosscase.case_similarity_service import compute_case_similarity
from app.services.crosscase.network_service import build_crosscase_network
from app.db.models import CrossCaseReport
import json
from datetime import datetime

def generate_ai_report(db: Session, case_ids: list[int]):

    timeline = get_crosscase_timeline(db, case_ids)
    chat_score = compute_chat_similarity_score(db, case_ids)
    case_similarity = compute_case_similarity(db, case_ids)
    network = build_crosscase_network(db, case_ids)

    summary = f"""
CROSS-CASE INTELLIGENCE REPORT
Generated: {datetime.utcnow()} UTC

Cases analyzed: {case_ids}

CHAT SIMILARITY SCORE: {chat_score}

CASE SIMILARITY:
Embedding Similarity: {case_similarity.get("embedding_similarity")}
Entity Similarity: {case_similarity.get("entity_similarity")}
Chat Similarity: {case_similarity.get("chat_similarity")}
Final Score: {case_similarity.get("final_similarity_score")}

NETWORK GRAPH:
Nodes: {len(network.get("nodes", []))}
Edges: {len(network.get("edges", []))}

TIMELINE EVENTS: {timeline.get("total_events")}
"""

    report = CrossCaseReport(
        case_ids=json.dumps(case_ids),
        summary=summary,
        raw_json=json.dumps({
            "timeline": timeline,
            "chat_similarity": chat_score,
            "case_similarity": case_similarity,
            "network": network
        })
    )

    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "report_id": report.id,
        "summary": summary,
        "timeline_count": timeline.get("total_events"),
        "case_similarity": case_similarity,
        "chat_similarity": chat_score,
        "network_nodes": len(network.get("nodes", [])),
        "network_edges": len(network.get("edges", [])),
    }
