"""Changelog analysis routes."""

import uuid
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.changelog_parser import analyse_changelog, fetch_doc_url
from app.database.db import get_db
from app.database.models import ChangelogRecord
from app.llm.provider_manager import ProviderManager
from app.models.schemas import ChangelogAnalyseRequest

router = APIRouter(tags=["Changelog"])


@router.post("/api/changelog/analyse")
def analyse_changelog_endpoint(
    req: ChangelogAnalyseRequest,
    db: Session = Depends(get_db),
):
    """Analyse pasted changelog text or fetch from a documentation URL."""
    raw_text = (req.changelog_text or "").strip()
    if not raw_text and req.doc_url:
        try:
            raw_text = fetch_doc_url(req.doc_url)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to fetch documentation URL: {exc}")

    if not raw_text:
        raise HTTPException(status_code=400, detail="Provide either changelog_text or doc_url.")

    pm = ProviderManager(db)
    provider = pm.get_provider(req.provider, req.model)
    parsed = analyse_changelog(
        text=raw_text,
        library=req.library,
        old_version=req.old_version,
        new_version=req.new_version,
        provider=provider,
    )

    changelog_id = str(uuid.uuid4())[:12]
    rec = ChangelogRecord(
        id=changelog_id,
        library=parsed.get("library", "unknown"),
        old_version=parsed.get("old_version"),
        new_version=parsed.get("new_version"),
        raw_text=raw_text,
        parsed_json=parsed,
    )
    db.add(rec)
    db.commit()

    return {
        "changelog_id": changelog_id,
        **parsed,
    }


@router.post("/api/changelog/upload")
async def upload_changelog_file(
    file: UploadFile = File(...),
    library: Optional[str] = Form(None),
    provider: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """Upload a Markdown or text changelog file and analyse it."""
    raw_bytes = await file.read()
    text = raw_bytes.decode("utf-8", errors="replace").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Uploaded changelog file is empty.")

    pm = ProviderManager(db)
    prov = pm.get_provider(provider)
    parsed = analyse_changelog(text=text, library=library, provider=prov)

    changelog_id = str(uuid.uuid4())[:12]
    rec = ChangelogRecord(
        id=changelog_id,
        library=parsed.get("library", "unknown"),
        old_version=parsed.get("old_version"),
        new_version=parsed.get("new_version"),
        raw_text=text,
        parsed_json=parsed,
    )
    db.add(rec)
    db.commit()

    return {"changelog_id": changelog_id, **parsed}
