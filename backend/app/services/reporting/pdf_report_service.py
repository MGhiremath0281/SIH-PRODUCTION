import os
from io import BytesIO
from datetime import datetime
from typing import List, Any, Dict, Optional, Tuple

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Flowable
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.pdfgen.canvas import Canvas

# Assuming 'app.db.models' is a valid SQLAlchemy setup
from app.db import models 

# --- CONFIGURATION CONSTANTS ---
LOGO_PATH = os.environ.get("REPORT_LOGO_PATH", "logo.png")
WATERMARK_TEXT = os.environ.get("REPORT_WATERMARK_TEXT", "CONFIDENTIAL - DO NOT DISTRIBUTE")
REPORT_TITLE = "Digital Forensics Analysis Report"
AGENCY_NAME = "National Investigation Authority"
DEFAULT_FONT = "Helvetica"
BORDER_INSET = 0.25 * inch # Distance of the border from the page edge

class ReportGenerationError(Exception):
    """Custom exception for reporting issues during PDF generation."""
    pass

# --- LOW-LEVEL CANVAS OPERATIONS ---

def draw_page_border(canvas: Canvas, doc: SimpleDocTemplate):
    """Draws a professional border around the content area of the page."""
    
    # Page dimensions
    width, height = A4 
    
    # Calculate the border coordinates based on fixed inset
    x1 = BORDER_INSET
    y1 = BORDER_INSET
    x2 = width - BORDER_INSET
    y2 = height - BORDER_INSET
    
    # Define border style
    canvas.setStrokeColor(colors.HexColor('#003366')) # Deep Blue color
    canvas.setLineWidth(1.5) # Medium line thickness
    
    # Draw the rectangle
    canvas.rect(x1, y1, x2 - x1, y2 - y1)
    
    # Add subtle inner line for a professional double-border look
    canvas.setStrokeColor(colors.HexColor('#CCCCCC')) # Light Grey
    canvas.setLineWidth(0.5)
    
    # Draw a second, inner rectangle
    INNER_INSET = BORDER_INSET + 3 # 3 points inside the main border
    canvas.rect(INNER_INSET, INNER_INSET, width - 2*INNER_INSET, height - 2*INNER_INSET)


# ================================
# STYLESHEET MANAGER
# ================================
def setup_report_styles() -> Dict[str, ParagraphStyle]:
    """Initializes and returns a professional ReportLab stylesheet."""
    styles = getSampleStyleSheet()
    
    # Custom base styles
    styles.add(ParagraphStyle(
        name="TitleStyle",
        parent=styles["Heading1"],
        alignment=TA_CENTER,
        fontSize=20,
        fontName=f"{DEFAULT_FONT}-Bold",
        spaceAfter=24,
        textColor=colors.HexColor('#003366') # Deep Blue
    ))
    
    styles.add(ParagraphStyle(
        name="Heading2Style",
        parent=styles["Heading2"],
        fontSize=14,
        fontName=f"{DEFAULT_FONT}-Bold",
        spaceBefore=16,
        spaceAfter=8,
        textColor=colors.HexColor('#333333'),
        borderColor=colors.HexColor('#CCCCCC'),
        borderWidth=0.5,
        borderPadding=(0, 2, 0, 2), 
        underline=1
    ))

    styles.add(ParagraphStyle(
        name="BodyTextEmphasis",
        parent=styles["BodyText"],
        fontName=DEFAULT_FONT,
        fontSize=10
    ))
    
    styles.add(ParagraphStyle(
        name="FooterStyle",
        parent=styles["Italic"],
        fontSize=8,
        alignment=TA_CENTER,
        spaceBefore=30,
        textColor=colors.HexColor('#666666')
    ))

    return styles

# ================================
# BACKGROUND WATERMARK AND HEADER/FOOTER (Now includes the Border call)
# ================================
def add_page_template(canvas: Canvas, doc: SimpleDocTemplate):
    """
    Function to draw a professional background watermark, header, footer,
    and the page border on every page.
    """
    canvas.saveState()
    width, height = A4
    
    # 1. DRAW PAGE BORDER
    draw_page_border(canvas, doc)
    
    # 2. Watermark (Semi-Transparent)
    canvas.setFont(f"{DEFAULT_FONT}-Bold", 60)
    canvas.setFillColor(colors.lightgrey)
    canvas.setFillAlpha(0.15)
    canvas.drawCentredString(width / 2, height / 2, WATERMARK_TEXT)
    canvas.setFillAlpha(1.0) # Reset transparency

    # 3. Header (Logo and Agency)
    header_y = height - 50
    try:
        if os.path.exists(LOGO_PATH):
            logo = ImageReader(LOGO_PATH)
            logo_width = 0.75 * inch
            logo_height = 0.75 * inch
            canvas.drawImage(
                logo, 
                doc.leftMargin, 
                header_y - logo_height / 2, 
                width=logo_width, 
                height=logo_height, 
                mask='auto'
            )
        else:
             canvas.setFont(f"{DEFAULT_FONT}-Bold", 10)
             canvas.drawString(doc.leftMargin, header_y, "Agency Logo Placeholder")

    except Exception:
         pass 

    # Agency/Report Info on top right
    canvas.setFont(DEFAULT_FONT, 9)
    canvas.drawRightString(width - doc.rightMargin, header_y, f"{AGENCY_NAME}")
    canvas.setFont(f"{DEFAULT_FONT}-Bold", 11)
    canvas.drawRightString(width - doc.rightMargin, header_y - 12, REPORT_TITLE)
    
    # 4. Footer (Page Number)
    page_number_y = doc.bottomMargin / 2
    canvas.setFont(DEFAULT_FONT, 8)
    canvas.drawCentredString(width / 2, page_number_y, 
                            f"Page {canvas.getPageNumber()}")
    
    canvas.restoreState()

# ================================
# TABLE STYLE HELPER
# ================================
def get_professional_table_style(header_color: colors.Color, data_rows: List[List[Any]]) -> TableStyle:
    """Returns a modern, professional TableStyle with alternating row colors."""
    row_count = len(data_rows)
    styles = [
        ('BACKGROUND', (0, 0), (-1, 0), header_color), 
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#AAAAAA')), 
        ('FONTNAME', (0, 0), (-1, 0), f'{DEFAULT_FONT}-Bold'),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('PADDING', (0, 0), (-1, -1), 4, 4),
    ]

    # Alternating row colors
    for i in range(1, row_count):
        if i % 2 == 0:
            styles.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor('#F5F5F5')))
    
    return TableStyle(styles)

# ================================
# MAIN PDF GENERATOR
# ================================
def generate_case_pdf(db, case_id: int) -> BytesIO:
    """
    Generates a professional Digital Forensics Analysis Report PDF 
    for a given case ID.
    """
    buffer = BytesIO()
    styles = setup_report_styles()
    normal_style = styles["BodyTextEmphasis"]

    # Margins are set to accommodate the header/footer and the page border
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=inch * 0.75,
        leftMargin=inch * 0.75,
        topMargin=inch * 1.2, 
        bottomMargin=inch * 0.7
    )

    elements: List[Flowable] = []

    # ===========================
    # 1. FETCH DATA AND VALIDATE
    # ===========================
    try:
        case = db.query(models.Case).filter(models.Case.id == case_id).first()
        if not case:
            raise ReportGenerationError(f"Case with ID {case_id} not found.")

        ufdrs = db.query(models.UFDRFile).filter(models.UFDRFile.case_id == case_id).all()
        evidence = db.query(models.Evidence).filter(models.Evidence.case_id == case_id).all()
        
        # Fetching all users with the role "IO"
        officers = db.query(models.User).filter(models.User.role == "IO").all() 

    except Exception as e:
        # Wrap database errors in custom exception
        raise ReportGenerationError(f"Database query failed: {e}") from e


    # ===========================
    # 2. COVER HEADER & REPORT METADATA
    # ===========================
    elements.append(Paragraph(REPORT_TITLE, styles["TitleStyle"]))
    
    metadata_data = [
        [Paragraph("<b>Agency:</b>", normal_style), Paragraph(AGENCY_NAME, normal_style)],
        [Paragraph("<b>Report Version:</b>", normal_style), Paragraph("1.0 (Digital)", normal_style)],
        [Paragraph("<b>Generated On:</b>", normal_style), 
         Paragraph(f"{datetime.utcnow().strftime('%d %B %Y %H:%M UTC')}", normal_style)]
    ]
    metadata_table = Table(metadata_data, colWidths=[1.5 * inch, 3.5 * inch])
    metadata_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(metadata_table)
    elements.append(Spacer(1, 24))


    # ===========================
    # 3. CASE DETAILS
    # ===========================
    elements.append(Paragraph("I. Case Information", styles["Heading2Style"]))
    
    case_table_data = [
        ["Field", "Value"],
        ["Case Name", case.case_name],
        ["Case Code", case.case_code],
        ["Lead Investigator ID", str(case.created_by)],
        ["Date Created", str(case.created_at)],
        ["Description", Paragraph(getattr(case, 'description', 'N/A'), normal_style)], 
    ]

    case_table = Table(case_table_data, colWidths=[160, None])
    case_table.setStyle(get_professional_table_style(colors.HexColor('#DDEEFF'), case_table_data))
    elements.append(case_table)
    elements.append(Spacer(1, 24))

    # ===========================
    # 4. OFFICER WORKLOAD SUMMARY
    # ===========================
    elements.append(Paragraph("II. Officer Workload Summary", styles["Heading2Style"]))

    officer_rows = [["Officer ID", "Name / Username", "Cases Assigned"]]
    
    for officer in officers:
        cases_count = db.query(models.Case).filter(models.Case.created_by == officer.id).count()
        officer_rows.append([
            str(officer.id),
            officer.username,
            str(cases_count)
        ])

    officer_table = Table(officer_rows, colWidths=[80, 200, 100])
    officer_table.setStyle(get_professional_table_style(colors.HexColor('#D8F0D8'), officer_rows))
    elements.append(officer_table)
    elements.append(Spacer(1, 24))

    # ===========================
    # 5. UFDR SESSIONS
    # ===========================
    elements.append(Paragraph("III. UFDR Extraction Sessions", styles["Heading2Style"]))

    ufdr_table_data = [["ID", "Filename", "Uploaded By", "Uploaded Timestamp"]]
    for u in ufdrs:
        ufdr_table_data.append([
            str(u.id),
            u.filename,
            str(u.uploaded_by_id),
            str(u.uploaded_at)
        ])

    ufdr_table = Table(ufdr_table_data, colWidths=[60, None, 100, 140])
    ufdr_table.setStyle(get_professional_table_style(colors.HexColor('#FFEDDD'), ufdr_table_data))
    elements.append(ufdr_table)
    elements.append(Spacer(1, 24))

    # ===========================
    # 6. EVIDENCE SECTION
    # ===========================
    elements.append(Paragraph("V. Detected Evidence & Threat Indicators", styles["Heading2Style"]))

    if not evidence:
        elements.append(Paragraph("No critical evidence detected in the records.", normal_style))
    else:
        for i, ev in enumerate(evidence):
            elements.append(Paragraph(f"<b>Evidence Indicator {i+1}:</b>", normal_style))
            
            # Use another table for evidence details for robust alignment
            evidence_data = [
                ["Type:", ev.evidence_type],
                ["Severity:", f"<b>{ev.severity.upper()}</b>"],
                ["Timestamp:", str(ev.created_at)],
            ]

            evidence_detail_table = Table(evidence_data, colWidths=[80, None])
            evidence_detail_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('LEFTPADDING', (0, 0), (-1, -1), 10), 
                ('GRID', (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ('TEXTCOLOR', (1, 1), (1, 1), 
                 colors.red if ev.severity.lower() == 'high' else colors.orange if ev.severity.lower() == 'medium' else colors.black),
            ]))
            elements.append(evidence_detail_table)
            
            # Content as a separate paragraph
            elements.append(Paragraph(f"<b>Content:</b> {ev.content}", normal_style))
            elements.append(Spacer(1, 12))


    # ===========================
    # 7. DOCUMENT FOOTER AND SIGN-OFF
    # ===========================
    elements.append(Spacer(1, 30))
    elements.append(Paragraph(
        "--- End of Report ---",
        styles["TitleStyle"]
    ))
    elements.append(Paragraph(
        "This report is system generated and digitally verified for forensic and legal use. Any unauthorized modification is strictly prohibited.",
        styles["FooterStyle"]
    ))

    # ===========================
    # 8. BUILD PDF
    # ===========================
    try:
        doc.build(
            elements, 
            onFirstPage=add_page_template, 
            onLaterPages=add_page_template
        )
    except Exception as e:
        raise ReportGenerationError(f"PDF build failed: {e}") from e

    buffer.seek(0)
    return buffer