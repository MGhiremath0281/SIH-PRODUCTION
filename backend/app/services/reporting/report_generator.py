# backend/app/services/reporting/report_generator.py

from pathlib import Path
from typing import List, Dict

from datetime import datetime

from sqlalchemy.orm import Session

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm

from app.db import models
from app.services.ai_text.entity_extractor import extract_entities

BASE_REPORT_DIR = Path("reports")
BASE_REPORT_DIR.mkdir(exist_ok=True)

# Path to your logo image for watermark
LOGO_PATH = Path("assets/logo.png")  # change if your file has a different name


# --- Risk tagging logic (same rules as query_engine) ---

ARMS_KEYWORDS = ["gun", "pistol", "rifle", "ak47", "ak-47", "weapon", "revolver"]
TERROR_KEYWORDS = ["bomb", "blast", "attack", "target", "explosive", "ied"]
FINANCIAL_KEYWORDS = ["crypto", "bitcoin", "btc", "wallet", "address", "payment", "hawala"]


def _compute_risk_tags(text: str, entities: Dict[str, List[str]]) -> List[str]:
    risk_tags: List[str] = []
    text_lower = (text or "").lower()

    if entities.get("crypto") or any(w in text_lower for w in FINANCIAL_KEYWORDS):
        risk_tags.append("financial_risk")

    if any(w in text_lower for w in ARMS_KEYWORDS):
        risk_tags.append("arms_risk")

    if any(w in text_lower for w in TERROR_KEYWORDS):
        risk_tags.append("terror_risk")

    return risk_tags


# --- PDF helper -------------------------------------------------------------


def _write_pdf_from_lines(lines: List[str], pdf_path: Path):
    """
    Generate a clean PDF:
    - A4 pages
    - Header, sections, and high-risk lines highlighted with font styles
    - Logo used as a diagonal watermark on each page
    """
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    width, height = A4

    margin_x = 25 * mm
    margin_y = 20 * mm
    line_height = 6 * mm

    def draw_watermark():
        if LOGO_PATH.exists():
            logo_width = 80 * mm
            logo_height = 80 * mm
            c.saveState()
            c.translate(width / 2, height / 2)
            c.rotate(45)  # diagonal watermark
            c.setFillAlpha(0.08)  # make it very light
            c.drawImage(
                str(LOGO_PATH),
                -logo_width / 2,
                -logo_height / 2,
                width=logo_width,
                height=logo_height,
                mask="auto",
            )
            c.restoreState()

    y = height - margin_y

    # first page watermark
    draw_watermark()

    for line in lines:
        # new page if needed
        if y < margin_y:
            c.showPage()
            y = height - margin_y
            draw_watermark()

        # choose font based on line type
        if line.startswith("### "):  # section headers
            text_to_draw = line[4:]
            c.setFont("Helvetica-Bold", 12)
        elif line.startswith("== "):  # subsection
            text_to_draw = line[3:]
            c.setFont("Helvetica-Bold", 11)
        elif line.startswith("!!! HIGH-RISK"):
            text_to_draw = line
            c.setFont("Helvetica-Bold", 10)
        elif line.startswith("NIA UFDR AI Tool"):
            text_to_draw = line
            c.setFont("Helvetica-Bold", 14)
        else:
            text_to_draw = line
            c.setFont("Helvetica", 9)

        c.drawString(margin_x, y, text_to_draw)
        y -= line_height

    c.save()


# --- Main report generator --------------------------------------------------


def generate_report(
    db: Session,
    ufdr_id: int,
    query: str | None = None,
) -> Dict[str, str]:
    """
    Professional officer-friendly report:
    - UFDR metadata (file, path, upload time)
    - Summary (counts, risk statistics, entity overview)
    - High-risk chat messages (on top)
    - Other chat messages
    - Call logs
    - Media files with GPS info if available
    - TXT + PDF (with logo watermark)
    """

    ufdr = db.query(models.UFDRFile).filter(models.UFDRFile.id == ufdr_id).first()
    if not ufdr:
        raise ValueError(f"UFDR with id {ufdr_id} not found")

    # ---- Fetch data --------------------------------------------------------
    # Chats (query filter only applied to chats for now)
    chat_q = db.query(models.ChatMessage).filter(models.ChatMessage.ufdr_id == ufdr_id)
    if query:
        chat_q = chat_q.filter(models.ChatMessage.text.ilike(f"%{query}%"))
    chat_q = chat_q.order_by(models.ChatMessage.timestamp.asc())
    chat_messages = chat_q.all()

    # Calls: all calls for this UFDR
    call_q = db.query(models.CallLog).filter(models.CallLog.ufdr_id == ufdr_id)
    call_q = call_q.order_by(models.CallLog.timestamp.asc())
    call_logs = call_q.all()

    # Media: all media for this UFDR
    media_q = db.query(models.MediaFile).filter(models.MediaFile.ufdr_id == ufdr_id)
    media_q = media_q.order_by(models.MediaFile.timestamp.asc())
    media_files = media_q.all()

    # ---- Analyse chats for risk + entity summary ---------------------------

    total_chats = len(chat_messages)
    total_calls = len(call_logs)
    total_media = len(media_files)

    financial_count = 0
    arms_count = 0
    terror_count = 0

    # entity aggregation (unique values)
    entity_summary = {
        "emails": set(),
        "urls": set(),
        "ips": set(),
        "crypto": set(),
        "phones": set(),
    }

    high_risk_blocks: List[str] = []
    normal_chat_blocks: List[str] = []

    for m in chat_messages:
        text = m.text or ""
        entities = extract_entities(text)
        risk_tags = _compute_risk_tags(text, entities)

        if "financial_risk" in risk_tags:
            financial_count += 1
        if "arms_risk" in risk_tags:
            arms_count += 1
        if "terror_risk" in risk_tags:
            terror_count += 1

        # update entity summary sets
        for key in entity_summary.keys():
            for v in entities.get(key, []):
                entity_summary[key].add(v)

        # build block for this message
        block_lines: List[str] = []
        if risk_tags:
            block_lines.append(f"!!! HIGH-RISK: {', '.join(risk_tags)}")

        block_lines.append(f"Message ID : {m.id}")
        block_lines.append(f"Timestamp  : {m.timestamp}")
        block_lines.append(f"From       : {m.sender}")
        block_lines.append(f"To         : {m.receiver}")
        block_lines.append(f"Platform   : {m.platform}")
        block_lines.append(f"Text       : {text}")

        if any(entities.values()):
            ent_parts = []
            if entities.get("emails"):
                ent_parts.append(f"Emails={', '.join(entities['emails'])}")
            if entities.get("urls"):
                ent_parts.append(f"URLs={', '.join(entities['urls'])}")
            if entities.get("ips"):
                ent_parts.append(f"IPs={', '.join(entities['ips'])}")
            if entities.get("crypto"):
                ent_parts.append(f"Crypto={', '.join(entities['crypto'])}")
            if entities.get("phones"):
                ent_parts.append(f"Phones={', '.join(entities['phones'])}")
            block_lines.append("Entities   : " + "; ".join(ent_parts))
        else:
            block_lines.append("Entities   : None")

        block_lines.append("-" * 60)

        block_text = "\n".join(block_lines)

        if risk_tags:
            high_risk_blocks.append(block_text)
        else:
            normal_chat_blocks.append(block_text)

    # ---- Build summary section --------------------------------------------

    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

    summary_lines: List[str] = []
    summary_lines.append("NIA UFDR AI Tool - Phase 1 Report")
    summary_lines.append(f"Generated At : {now_str}")
    summary_lines.append("=" * 60)
    summary_lines.append(f"UFDR ID       : {ufdr.id}")
    summary_lines.append(f"Original File : {ufdr.original_name}")
    summary_lines.append(f"Stored Path   : {ufdr.filename}")
    summary_lines.append(f"Uploaded At   : {ufdr.uploaded_at}")
    summary_lines.append("-" * 60)
    summary_lines.append(f"Filter Query  : {query if query else '(no filter on text, all chat messages)'}")
    summary_lines.append("")
    summary_lines.append("### SUMMARY")
    summary_lines.append("== Data Volume ==")
    summary_lines.append(f"Total Chats   : {total_chats}")
    summary_lines.append(f"Total Calls   : {total_calls}")
    summary_lines.append(f"Total Media   : {total_media}")
    summary_lines.append("")
    summary_lines.append("== Risk Overview ==")
    summary_lines.append(f"Chats with financial_risk : {financial_count}")
    summary_lines.append(f"Chats with arms_risk      : {arms_count}")
    summary_lines.append(f"Chats with terror_risk    : {terror_count}")
    summary_lines.append("")
    summary_lines.append("== Entity Overview (unique values) ==")
    summary_lines.append(f"Emails   : {len(entity_summary['emails'])}")
    summary_lines.append(f"URLs     : {len(entity_summary['urls'])}")
    summary_lines.append(f"IPs      : {len(entity_summary['ips'])}")
    summary_lines.append(f"Crypto   : {len(entity_summary['crypto'])}")
    summary_lines.append(f"Phones   : {len(entity_summary['phones'])}")
    summary_lines.append("=" * 60)
    summary_lines.append("")

    # If no data at all
    if total_chats == 0 and total_calls == 0 and total_media == 0:
        summary_lines.append("No data available for this UFDR ID.")
        report_lines = summary_lines
    else:
        report_lines: List[str] = []
        report_lines.extend(summary_lines)

        # High-risk chats first
        report_lines.append("### HIGH-RISK CHAT MESSAGES")
        report_lines.append("(Sorted by timestamp, if any)")
        report_lines.append("-" * 60)
        if high_risk_blocks:
            for block in high_risk_blocks:
                report_lines.extend(block.split("\n"))
        else:
            report_lines.append("No high-risk chat messages identified.")
        report_lines.append("")

        # Other chats
        report_lines.append("### OTHER CHAT MESSAGES")
        report_lines.append("-" * 60)
        if normal_chat_blocks:
            for block in normal_chat_blocks:
                report_lines.extend(block.split("\n"))
        else:
            report_lines.append("No additional chat messages to display.")
        report_lines.append("")

        # Call logs section
        report_lines.append("### CALL LOGS")
        report_lines.append("-" * 60)
        if call_logs:
            for c_log in call_logs:
                report_lines.append(f"Call ID    : {c_log.id}")
                report_lines.append(f"Timestamp  : {c_log.timestamp}")
                report_lines.append(f"Caller     : {c_log.caller}")
                report_lines.append(f"Callee     : {c_log.callee}")
                report_lines.append(f"Duration   : {c_log.duration_seconds} seconds")
                report_lines.append(f"Type       : {c_log.call_type}")
                report_lines.append("-" * 60)
        else:
            report_lines.append("No call logs available for this UFDR.")
        report_lines.append("")

        # Media files section
        report_lines.append("### MEDIA FILES")
        report_lines.append("-" * 60)
        if media_files:
            for m_file in media_files:
                report_lines.append(f"Media ID   : {m_file.id}")
                report_lines.append(f"Path       : {m_file.file_path}")
                report_lines.append(f"Type       : {m_file.file_type}")
                report_lines.append(f"Sender     : {m_file.sender}")
                report_lines.append(f"Receiver   : {m_file.receiver}")
                report_lines.append(f"Timestamp  : {m_file.timestamp}")
                if m_file.gps_lat and m_file.gps_lng:
                    report_lines.append(f"GPS        : ({m_file.gps_lat}, {m_file.gps_lng})")
                report_lines.append("-" * 60)
        else:
            report_lines.append("No media files available for this UFDR.")

    # ---- Write TXT report --------------------------------------------------

    txt_path = BASE_REPORT_DIR / f"ufdr_{ufdr_id}_report.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    # ---- Write PDF report with watermark -----------------------------------

    pdf_path = BASE_REPORT_DIR / f"ufdr_{ufdr_id}_report.pdf"
    _write_pdf_from_lines(report_lines, pdf_path)

    return {
        "txt": str(txt_path),
        "pdf": str(pdf_path),
    }
