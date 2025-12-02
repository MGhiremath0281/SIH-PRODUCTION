from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import TextArtifact

graph_router = APIRouter(prefix="/api/v1/crosscase", tags=["Cross-Case"])

@graph_router.post("/network-graph")
def network_graph(payload: dict, db: Session = Depends(get_db)):

    case_ids = payload.get("case_ids", [])
    ufdr_ids = payload.get("ufdr_ids", [])

    q = db.query(TextArtifact)

    if ufdr_ids:
        q = q.filter(TextArtifact.ufdr_id.in_(ufdr_ids))
    elif case_ids:
        q = q.filter(TextArtifact.case_id.in_(case_ids))

    records = q.all()

    nodes = {}
    edges = []

    def add_node(node_id, node_type, label):
        if node_id not in nodes:
            nodes[node_id] = {
                "id": node_id,
                "type": node_type,
                "label": label
            }

    # Build graph
    for r in records:
        ufdr_node = f"ufdr_{r.ufdr_id}"
        add_node(ufdr_node, "ufdr", f"UFDR {r.ufdr_id}")

        for phone in r.phone_numbers or []:
            phone_node = f"phone_{phone}"
            add_node(phone_node, "phone", phone)
            edges.append({"source": ufdr_node, "target": phone_node})

        for email in r.emails or []:
            email_node = f"email_{email}"
            add_node(email_node, "email", email)
            edges.append({"source": ufdr_node, "target": email_node})

        for url in r.urls or []:
            domain = url.split("/")[2] if "://" in url else url
            domain_node = f"domain_{domain}"
            add_node(domain_node, "domain", domain)
            edges.append({"source": ufdr_node, "target": domain_node})

        for name in r.names or []:
            name_node = f"name_{name}"
            add_node(name_node, "name", name)
            edges.append({"source": ufdr_node, "target": name_node})

    return {
        "nodes": list(nodes.values()),
        "edges": edges,
        "counts": {
            "nodes": len(nodes),
            "edges": len(edges),
        }
    }
