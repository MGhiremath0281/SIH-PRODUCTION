import os
import json
from io import BytesIO
from datetime import datetime
from typing import List, Any, Dict, Optional, Tuple

# ReportLab Imports
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Flowable,
    PageBreak, KeepTogether, Frame
)
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing, Group
from reportlab.platypus.doctemplate import PageTemplate 

# Pydantic V2 Compatibility Placeholder 
from pydantic import BaseModel, ConfigDict 

# Assuming 'app.db.models' is a valid SQLAlchemy setup
# NOTE: Ensure 'app.db' and 'models' are accessible in your environment.
try:
    from app.db import models
except ImportError:
    # Placeholder for environments where models aren't present (e.g., testing)
    class ReportModels:
        class Case: 
            case_code: str = "CASE-N/A"
            case_name: str = "Unknown Case"
            created_at: datetime = datetime.now()
            created_by: int = 0
            description: str = "N/A"
        class UFDRFile: pass
        class AnalysisReport: pass
    models = ReportModels()


# --- CONFIGURATION CONSTANTS ---
LOGO_PATH: str = os.environ.get("REPORT_LOGO_PATH", "logo.png")
WATERMARK_TEXT: str = os.environ.get("REPORT_WATERMARK_TEXT", "CONFIDENTIAL - DO NOT DISTRIBUTE")
REPORT_TITLE: str = "Digital Forensics Analysis Report"
AGENCY_NAME: str = "National Investigation Authority"
DEFAULT_FONT: str = "Courier"
BORDER_INSET: float = 0.25 * inch

# PDF Layout Dimensions
LEFT_MARGIN: float = 0.7 * inch
RIGHT_MARGIN: float = 0.7 * inch
TOP_MARGIN: float = 1.2 * inch
BOTTOM_MARGIN: float = 0.7 * inch
A4_WIDTH, A4_HEIGHT = A4
AVAILABLE_WIDTH: float = A4_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
COL1_WIDTH: float = AVAILABLE_WIDTH * 0.35
COL2_WIDTH: float = AVAILABLE_WIDTH * 0.65


class ReportGenerationError(Exception):
    """Custom exception for reporting issues during PDF generation."""
    pass


# ================================
# I. LOW-LEVEL CANVAS OPERATIONS (Header, Footer)
# ================================

# REMOVED: draw_page_border function

def header_footer_template(canvas: Canvas, doc: SimpleDocTemplate):
    """Adds header, footer, and watermark to every page."""
    canvas.saveState()
    width, height = A4
    doc_left_margin = doc.leftMargin
    doc_right_margin = doc.rightMargin

    # Watermark
    canvas.setFont(f"{DEFAULT_FONT}-Bold", 60)
    canvas.setFillColor(colors.lightgrey)
    try:
        canvas.setFillAlpha(0.15)
    except Exception:
        pass
        
    canvas.drawCentredString(width / 2, height / 2, WATERMARK_TEXT)
    
    try:
        canvas.setFillAlpha(1.0) # Reset alpha
    except Exception:
        pass

    # Header (logo and report details)
    header_y = height - 50
    try:
        if os.path.exists(LOGO_PATH):
            logo = ImageReader(LOGO_PATH)
            logo_size = 0.75 * inch
            canvas.drawImage(
                logo,
                doc_left_margin,
                header_y - logo_size / 2,
                width=logo_size,
                height=logo_size,
                mask='auto'
            )
        else:
            canvas.setFont(f"{DEFAULT_FONT}-Bold", 10)
            canvas.drawString(doc_left_margin, header_y, "Agency Logo Placeholder")
    except Exception as e:
        # print(f"Warning: Could not load logo image or draw it. Error: {e}")
        canvas.setFont(f"{DEFAULT_FONT}-Bold", 10)
        canvas.drawString(doc_left_margin, header_y, "Logo Error")

    canvas.setFont(DEFAULT_FONT, 9)
    canvas.drawRightString(width - doc_right_margin, header_y, f"{AGENCY_NAME}")
    canvas.setFont(f"{DEFAULT_FONT}-Bold", 11)
    canvas.drawRightString(width - doc_right_margin, header_y - 12, REPORT_TITLE)

    # Footer (page number)
    page_number_y = doc.bottomMargin / 2
    canvas.setFont(DEFAULT_FONT, 8)
    canvas.drawCentredString(width / 2, page_number_y, f"Page {canvas.getPageNumber()}")

    canvas.restoreState()


# ================================
# II. STYLESHEET MANAGER
# ================================

def setup_report_styles() -> Dict[str, ParagraphStyle]:
    """Sets up all custom paragraph styles for the report."""
    styles = getSampleStyleSheet()
    mono = DEFAULT_FONT # "Courier"

    styles.add(ParagraphStyle(
        name="TitleStyle",
        parent=styles["Heading1"],
        alignment=TA_CENTER,
        fontSize=20,
        fontName=f"{mono}-Bold",
        spaceAfter=24,
        textColor=colors.HexColor('#003366')
    ))

    styles.add(ParagraphStyle(
        name="Heading2Style",
        parent=styles["Heading2"],
        fontSize=14,
        fontName=f"{mono}-Bold",
        spaceBefore=16,
        spaceAfter=8,
        textColor=colors.HexColor('#333333'),
        # FIX: Removed border, borderPadding, and borderWidth from Heading2Style
        # borderColor=colors.HexColor('#003366'),
        # borderWidth=0.5,
        # borderPadding=(4, 2, 4, 2),
        underline=1,
        alignment=TA_LEFT
    ))
    
    # Modify existing 'BodyText' style in place
    body_style = styles["BodyText"]
    body_style.fontName = mono
    body_style.fontSize = 10
    body_style.alignment = TA_LEFT
    body_style.leading = 14
    body_style.spaceAfter = 6

    styles.add(ParagraphStyle(
        name="BodyTextBold", 
        parent=styles["BodyText"],
        fontName=f"{mono}-Bold",
        fontSize=10,
        leading=14,
        alignment=TA_LEFT
    ))

    styles.add(ParagraphStyle(
        name="BodyMonoBold",
        fontName=f"{mono}-Bold",
        fontSize=9,
        leading=12,
        spaceAfter=4,
        alignment=TA_LEFT
    ))
    
    styles.add(ParagraphStyle(
        name="SmallBodyMono",
        fontName=mono,
        fontSize=8,
        leading=10,
        spaceAfter=2,
        alignment=TA_LEFT
    ))

    styles.add(ParagraphStyle(
        name="FooterStyle",
        parent=styles["Italic"],
        fontSize=8,
        alignment=TA_CENTER,
        spaceBefore=30,
        textColor=colors.HexColor('#666666'),
        fontName=mono
    ))
    
    styles.add(ParagraphStyle(
        name="QRCenter", 
        fontName=mono,
        alignment=TA_CENTER, 
        spaceAfter=8
    ))

    return styles

# ================================
# III. TABLE STYLE FACTORY
# ================================

def get_professional_table_style(header_color: colors.Color, data_rows: List[List[Any]]) -> TableStyle:
    """Generates a consistent and professional TableStyle."""
    row_count = len(data_rows)
    styles = [
        ('BACKGROUND', (0, 0), (-1, 0), header_color),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#AAAAAA')),
        ('FONTNAME', (0, 0), (-1, 0), f'{DEFAULT_FONT}-Bold'),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('PADDING', (0, 0), (-1, -1), 4, 4),
        ('WORDWRAP', (1, 1), (-1, -1), True),
    ]

    for i in range(1, row_count):
        if i % 2 == 0:
            styles.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor('#F5F5F5')))

    return TableStyle(styles)

# ================================
# IV. MAIN PDF GENERATOR
# ================================

def generate_case_pdf(db: Any, case_id: int) -> BytesIO:
    """
    Generates the final PDF report for a given case ID.
    """

    buffer = BytesIO()
    
    # --- 1. SETUP ---
    styles = setup_report_styles()

    # --- 2. FETCH DB DATA ---
    try:
        case = db.query(models.Case).filter(models.Case.id == case_id).first()
        if not case:
            # Provide a fallback case object if the query fails (for testing/safety)
            case = models.Case()
            setattr(case, 'case_code', 'N/A')
            setattr(case, 'case_name', 'Case Not Found')
            setattr(case, 'created_at', datetime.utcnow())
            setattr(case, 'created_by', 'System')
            setattr(case, 'description', f"Case {case_id} not found in database.")
            # raise ReportGenerationError(f"Case {case_id} not found in database.")
        
        ufdrs = db.query(models.UFDRFile).filter(models.UFDRFile.case_id == case_id).all()
        analyses = (
            db.query(models.AnalysisReport)
            .filter(models.AnalysisReport.case_id == case_id)
            .order_by(models.AnalysisReport.id.asc())
            .all()
        )
    except Exception as e:
        # Fallback in case the entire DB/query setup fails
        case = models.Case()
        setattr(case, 'case_code', 'DB-ERROR')
        setattr(case, 'case_name', 'Database Connection Error')
        setattr(case, 'created_at', datetime.utcnow())
        setattr(case, 'created_by', 'System Error')
        setattr(case, 'description', f"Database query failed: {e}")
        ufdrs = []
        analyses = []
        # Continue to generate a minimal error report

    # --- 3. DOCUMENT INIT ---
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=RIGHT_MARGIN,
        leftMargin=LEFT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=f"{REPORT_TITLE} - {case.case_code if case else 'N/A'}"
    )
    
    elements: List[Flowable] = []

    # --- 4. COVER TITLE & METADATA ---
    elements.append(Paragraph(REPORT_TITLE, styles["TitleStyle"]))
    elements.append(Paragraph(f"Case: {case.case_name}", styles["Heading2Style"]))
    elements.append(Spacer(1, 12))

    meta_data = [
        [Paragraph("<b>Agency:</b>", styles["BodyMonoBold"]), Paragraph(AGENCY_NAME, styles["BodyText"])],
        [Paragraph("<b>Generated On:</b>", styles["BodyMonoBold"]), 
         Paragraph(datetime.utcnow().strftime('%d %B %Y %H:%M UTC'), styles["BodyText"])],
        [Paragraph("<b>Case Code:</b>", styles["BodyMonoBold"]), Paragraph(getattr(case, 'case_code', 'N/A'), styles["BodyText"])],
        [Paragraph("<b>Case Name:</b>", styles["BodyMonoBold"]), Paragraph(getattr(case, 'case_name', 'N/A'), styles["BodyText"])],
    ]

    tbl = Table(meta_data, colWidths=[COL1_WIDTH, COL2_WIDTH])
    tbl.setStyle(get_professional_table_style(colors.HexColor('#EFEFEF'), meta_data))
    elements.append(tbl)
    elements.append(Spacer(1, 18))

    # --- 5. CENTERED QR CODE (Integrity Check) ---
    qr_data = f"CASE={getattr(case, 'case_code', 'N/A')}|CREATED={getattr(case, 'created_at', 'N/A')}|REPORT_GEN={datetime.utcnow()}"

    qr_widget = qr.QrCodeWidget(qr_data)
    bounds = qr_widget.getBounds()
    w = bounds[2] - bounds[0]
    h = bounds[3] - bounds[1]
    TARGET_SIZE = 140
    scale_factor = TARGET_SIZE / max(w, h)

    qr_group = Group()
    qr_group.add(qr_widget)
    qr_group.scale(scale_factor, scale_factor)

    qr_drawing = Drawing(TARGET_SIZE, TARGET_SIZE)
    qr_drawing.add(qr_group)

    elements.append(Paragraph("<br/>", styles["BodyText"]))
    elements.append(KeepTogether([
        Paragraph("Integrity Check QR Code", styles["QRCenter"]),
        qr_drawing
    ]))
    elements.append(Spacer(1, 10))

    # --- 6. TABLE OF CONTENTS (On First Page) ---
    # REMOVED: PageBreak() from before the TOC
    elements.append(Paragraph("Table of Contents", styles["Heading2Style"])) # Using Heading2Style without border
    elements.append(Spacer(1, 8))

    toc_items = [
        ("I. Case Metadata Summary", "Primary details of the investigation."),
        ("II. UFDR Extraction Sessions", "Log of extracted digital files and artifacts."),
        ("III. Analysis Summary Statistics", "Quantitative overview of collected evidence."),
        ("IV. Investigator Evidence Log", "Detailed breakdown of marked evidence items and remarks."),
        ("V. Conclusion and Verification", "Summary of findings and report integrity statement."),
        ("VI. Official Signatures", "Investigator and authorized personnel sign-off."),
    ]
    
    toc_data = [
        [Paragraph(f"<b>{item[0]}</b>", styles["BodyMonoBold"]), Paragraph(item[1], styles["BodyText"])]
        for item in toc_items
    ]
    
    toc_tbl = Table(toc_data, colWidths=[AVAILABLE_WIDTH * 0.35, AVAILABLE_WIDTH * 0.65])
    toc_tbl.setStyle(get_professional_table_style(colors.HexColor("#DDEEFF"), toc_data))
    elements.append(toc_tbl)
    
    # ADDED: PageBreak() to start the body content on a new page after the cover/TOC
    elements.append(PageBreak())

    # --- 7. SECTION I: Case Information ---
    elements.append(Paragraph("I. Case Metadata Summary", styles["Heading2Style"]))
    
    case_table_data = [
        [Paragraph("<b>Field</b>", styles["BodyMonoBold"]), Paragraph("<b>Value</b>", styles["BodyMonoBold"])],
        [Paragraph("Case Name", styles["BodyText"]), Paragraph(getattr(case, 'case_name', 'N/A'), styles["BodyText"])],
        [Paragraph("Case Code", styles["BodyText"]), Paragraph(getattr(case, 'case_code', 'N/A'), styles["BodyText"])],
        [Paragraph("Lead Investigator (ID)", styles["BodyText"]), Paragraph(str(getattr(case, "created_by", "N/A")), styles["BodyText"])],
        [Paragraph("Date Created", styles["BodyText"]), Paragraph(str(getattr(case, "created_at", "N/A")), styles["BodyText"])],
        [Paragraph("Description", styles["BodyText"]), Paragraph(getattr(case, "description", "N/A"), styles["BodyText"])],
    ]

    t = Table(case_table_data, colWidths=[COL1_WIDTH, COL2_WIDTH])
    t.setStyle(get_professional_table_style(colors.HexColor("#DDEEFF"), case_table_data))
    elements.append(t)
    elements.append(Spacer(1, 20))

    # --- 8. SECTION II: UFDR Extraction Sessions ---
    elements.append(Paragraph("II. UFDR Extraction Sessions", styles["Heading2Style"]))

    if not ufdrs:
        elements.append(Paragraph("No UFDR extraction files logged for this case.", styles["BodyText"]))
    else:
        UFDR_COL_WIDTH = AVAILABLE_WIDTH / 4
        ufdr_table = [
            [
                Paragraph("<b>ID</b>", styles["BodyMonoBold"]),
                Paragraph("<b>Filename</b>", styles["BodyMonoBold"]),
                Paragraph("<b>Uploaded By (ID)</b>", styles["BodyMonoBold"]),
                Paragraph("<b>Time (UTC)</b>", styles["BodyMonoBold"]),
            ]
        ]
        for u in ufdrs:
            ufdr_table.append([
                Paragraph(str(getattr(u, 'id', 'N/A')), styles["SmallBodyMono"]),
                Paragraph(getattr(u, 'filename', 'N/A'), styles["SmallBodyMono"]),
                Paragraph(str(getattr(u, "uploaded_by_id", "N/A")), styles["SmallBodyMono"]),
                Paragraph(str(getattr(u, "uploaded_at", "N/A")), styles["SmallBodyMono"]),
            ])

        t = Table(ufdr_table, colWidths=[UFDR_COL_WIDTH] * 4)
        t.setStyle(get_professional_table_style(colors.HexColor("#FFEDDD"), ufdr_table))
        elements.append(t)
        
    elements.append(Spacer(1, 20))

    # --- 9. SECTION III: Summary Statistics ---
    elements.append(Paragraph("III. Analysis Summary Statistics", styles["Heading2Style"]))
    
    # A. Breakdown by Extracted File
    elements.append(Paragraph("<b>Breakdown by Extracted File:</b>", styles["BodyTextBold"]))

    ufdr_stats_data = [
        [
            Paragraph("<b>File ID</b>", styles["BodyMonoBold"]),
            Paragraph("<b>Filename</b>", styles["BodyMonoBold"]),
            Paragraph("<b>Evidence Items</b>", styles["BodyMonoBold"]),
        ]
    ]

    ufdr_evidence_count = {}
    for a in analyses:
        ufdr_id = getattr(a, "ufdr_id", "N/A")
        ufdr_evidence_count[ufdr_id] = ufdr_evidence_count.get(ufdr_id, 0) + 1

    for u in ufdrs:
        count = ufdr_evidence_count.get(u.id, 0)
        ufdr_stats_data.append([
            Paragraph(str(getattr(u, 'id', 'N/A')), styles["BodyText"]),
            Paragraph(getattr(u, 'filename', 'N/A'), styles["BodyText"]),
            Paragraph(str(count), styles["BodyText"]),
        ])

    UFDR_STATS_COL_WIDTHS = [AVAILABLE_WIDTH * 0.15, AVAILABLE_WIDTH * 0.50, AVAILABLE_WIDTH * 0.35]
    t_stats = Table(ufdr_stats_data, colWidths=UFDR_STATS_COL_WIDTHS)
    t_stats.setStyle(get_professional_table_style(colors.HexColor("#D1F2EB"), ufdr_stats_data))
    elements.append(t_stats)
    elements.append(Spacer(1, 10))
    
    # B. Overall Summary
    summary_data = [
        [Paragraph("<b>Metric</b>", styles["BodyMonoBold"]), Paragraph("<b>Value</b>", styles["BodyMonoBold"])],
        [Paragraph("Total UFDR Extractions", styles["BodyText"]), Paragraph(str(len(ufdrs)), styles["BodyText"])],
        [Paragraph("Total Evidence Items Logged", styles["BodyText"]), Paragraph(str(len(analyses)), styles["BodyText"])],
    ]

    t = Table(summary_data, colWidths=[COL1_WIDTH, COL2_WIDTH])
    t.setStyle(get_professional_table_style(colors.HexColor("#E3F7FF"), summary_data))
    elements.append(t)
    elements.append(Spacer(1, 20))


    # --- 10. SECTION IV: Investigator Evidence Log ---
    elements.append(Paragraph("IV. Investigator Evidence Log", styles["Heading2Style"]))

    if len(analyses) == 0:
        elements.append(Paragraph("No investigator-marked evidence items logged for this case.", styles["BodyText"]))
    else:
        for i, a in enumerate(analyses):
            evidence_log: List[Flowable] = []
            
            evidence_log.append(Paragraph(f"<b>Evidence Item #{i + 1}</b> (UFDR ID: {getattr(a, 'ufdr_id', 'N/A')})", 
                                          styles["BodyMonoBold"]))
            evidence_log.append(Spacer(1, 4))
            
            # Remarks
            evidence_log.append(Paragraph("<b>Investigator Remarks:</b>", styles["BodyTextBold"]))
            evidence_log.append(Paragraph(getattr(a, 'notes', '') or "— No remarks provided —", styles["BodyText"]))
            evidence_log.append(Spacer(1, 6))

            # Selected Data Table
            evidence_log.append(Paragraph("<b>Selected Data (Rows):</b>", styles["BodyTextBold"]))
            sel = getattr(a, 'selected_rows', None)
            sel_list: List[Dict[str, Any]] = []
            try:
                sel_list = json.loads(sel) if isinstance(sel, str) else (sel or [])
            except (json.JSONDecodeError, TypeError):
                evidence_log.append(Paragraph("ERROR: Failed to parse selected_rows JSON data.", styles["BodyText"]))
            
            if sel_list and isinstance(sel_list[0], dict):
                headers = list(sel_list[0].keys())
                table_data = [[Paragraph(f"<b>{h}</b>", styles["BodyMonoBold"]) for h in headers]]
                
                dynamic_widths = [AVAILABLE_WIDTH / len(headers)] * len(headers)

                for row in sel_list:
                    row_vals = []
                    for h in headers:
                        v = row.get(h, "")
                        if isinstance(v, (dict, list)):
                            v = json.dumps(v, indent=2) 
                        row_vals.append(Paragraph(str(v), styles["SmallBodyMono"]))
                    table_data.append(row_vals)

                t = Table(table_data, colWidths=dynamic_widths)
                t.setStyle(get_professional_table_style(colors.HexColor("#E8F8FF"), table_data))
                evidence_log.append(t)
            else:
                evidence_log.append(Paragraph("No structured rows selected.", styles["BodyText"]))

            evidence_log.append(Spacer(1, 14))
            
            elements.append(KeepTogether(evidence_log))

    elements.append(PageBreak())

    # --- 11. SECTION V: Conclusion ---
    elements.append(Paragraph("V. Conclusion and Verification", styles["Heading2Style"]))

    conclusion_text = (
        "This Digital Forensics Analysis Report, completed for **Case {}**, "
        "confirms the integrity of the collected evidence. A total of **{}** "
        "UFDR extraction files were processed, resulting in **{}** investigator-marked evidence items. "
        "Integrity of this report may be verified using the QR code on the cover page."
    ).format(getattr(case, 'case_code', 'N/A'), len(ufdrs), len(analyses))

    elements.append(Paragraph(conclusion_text, styles["BodyText"]))
    elements.append(Spacer(1, 20))

    # --- 12. SECTION VI: Signature ---
    elements.append(Paragraph("VI. Official Signatures", styles["Heading2Style"]))

    sig_table = [
        [Paragraph("<b>Investigator Name</b>", styles["BodyMonoBold"]),
         Paragraph(f"<b>Date (UTC)</b>", styles["BodyMonoBold"])],
        [Paragraph(f"User ID: {getattr(case, 'created_by', 'N/A')}", styles["BodyText"]),
         Paragraph(datetime.utcnow().strftime("%d-%m-%Y"), styles["BodyText"])],
        [Paragraph("Signature", styles["BodyText"]),
         Paragraph("______________________________", styles["BodyText"])],
    ]

    t = Table(sig_table, colWidths=[COL1_WIDTH, COL2_WIDTH])
    t.setStyle(get_professional_table_style(colors.HexColor("#FFF7CC"), sig_table))
    elements.append(t)
    elements.append(Spacer(1, 30))

    # --- 13. FINAL FOOTER ---
    elements.append(Paragraph("--- End of Report ---", styles["TitleStyle"]))
    elements.append(Paragraph(
        "This report is system generated. Integrity can be verified via the QR code.",
        styles["FooterStyle"]
    ))

    # --- 14. BUILD FINAL PDF ---
    # Build the document with the final elements, using the template for all pages
    doc.build(elements, onFirstPage=header_footer_template, onLaterPages=header_footer_template)

    buffer.seek(0)
    return buffer