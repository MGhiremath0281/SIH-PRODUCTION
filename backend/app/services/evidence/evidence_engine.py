import json
import logging
from app.core.config import settings

logger = logging.getLogger("evidence_engine")
logger.setLevel(logging.INFO)


class EvidenceEngine:

    @staticmethod
    def save_analysis(
        db,
        case_id: str,
        ufdr_id: str,
        query_text: str,
        sql_raw: str,
        sql_final: str,
        result_rows: list,
        selected_rows: list,
        notes: str
    ):
        """
        Save AI query analysis into analysis_reports table.
        """
        from app.db import models

        new_item = models.AnalysisReport(
            case_id=case_id,
            ufdr_id=ufdr_id,
            query_text=query_text,
            sql_raw=sql_raw,
            sql_final=sql_final,
            result_rows=json.dumps(result_rows),
            selected_rows=json.dumps(selected_rows),
            notes=notes,
        )

        db.add(new_item)
        db.flush()

        return {"analysis_id": new_item.id}


def save_evidence(db, ufdr_id, case_id, message_id, text):
    """
    Legacy evidence saving used during ingestion.
    """
    from app.db import models

    ev = models.Evidence(
        case_id=case_id,
        ufdr_id=ufdr_id,
        message_id=message_id,
        evidence_text=text,
    )

    db.add(ev)
    db.flush()
    return ev
