"""Migration reports listing, retrieval, and Markdown/PDF download routes."""

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import ReportRecord

router = APIRouter(tags=["Reports"])


@router.get("/api/reports")
def list_reports(db: Session = Depends(get_db)):
    reports = db.query(ReportRecord).order_by(ReportRecord.created_at.desc()).all()
    return [
        {
            "report_id": r.id,
            "migration_id": r.migration_id,
            "repository_name": r.repository_name,
            "library": r.library,
            "summary": r.summary_json or {},
            "created_at": r.created_at,
        }
        for r in reports
    ]


@router.get("/api/reports/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db)):
    report = db.query(ReportRecord).filter(ReportRecord.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    return {
        "report_id": report.id,
        "migration_id": report.migration_id,
        "repository_name": report.repository_name,
        "library": report.library,
        "markdown_content": report.markdown_content,
        "summary": report.summary_json or {},
        "created_at": report.created_at,
    }


@router.get("/api/reports/{report_id}/download")
def download_report(report_id: str, format: str = "md", db: Session = Depends(get_db)):
    report = db.query(ReportRecord).filter(ReportRecord.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")

    fmt = format.lower()
    if fmt == "pdf":
        if not report.pdf_path or not Path(report.pdf_path).exists():
            raise HTTPException(status_code=404, detail="PDF file not available.")
        return FileResponse(
            path=report.pdf_path,
            media_type="application/pdf",
            filename=f"migrationiq_report_{report.id}.pdf",
        )

    return PlainTextResponse(
        content=report.markdown_content,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="migrationiq_report_{report.id}.md"'},
    )
