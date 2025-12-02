from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import CrossCaseReport   # <-- correct model

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import tempfile

router = APIRouter(prefix="/api/v1/crosscase", tags=["CrossCase"])


@router.get("/ai-report/pdf/{report_id}")
def download_pdf(report_id: int, db: Session = Depends(get_db)):
    # Fetch the NEW cross-case AI report
    report = db.query(CrossCaseReport).filter(CrossCaseReport.id == report_id).first()
    
    if not report:
        return {"error": "Report not found"}

    # Create temporary PDF
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    c = canvas.Canvas(temp.name, pagesize=letter)

    width, height = letter
    y = height - 50

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"Cross-Case AI Investigation Report #{report_id}")

    y -= 40
    c.setFont("Helvetica", 11)

    # YOUR FIELD IS "summary", not "report.summary" or "report.report_text"
    for line in report.summary.split("\n"):
        c.drawString(50, y, line[:100])
        y -= 18

        if y < 60:  # new page if needed
            c.showPage()
            y = height - 50
            c.setFont("Helvetica", 11)

    c.save()

    return FileResponse(temp.name, filename=f"report_{report_id}.pdf")
