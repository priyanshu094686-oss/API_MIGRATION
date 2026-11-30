"""AI provider settings and connection testing routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import SettingsRecord
from app.llm.provider_manager import ProviderManager
from app.models.schemas import ProviderTestRequest, SettingsUpdateRequest

router = APIRouter(tags=["Settings"])


@router.get("/api/settings/providers")
def get_providers(db: Session = Depends(get_db)):
    """Return provider statuses and configuration (keys are never exposed)."""
    return ProviderManager(db).get_public_provider_status()


@router.post("/api/settings/test-provider")
def test_provider(req: ProviderTestRequest, db: Session = Depends(get_db)):
    """Actively test connectivity to an AI provider."""
    return ProviderManager(db).test_provider(
        provider_name=req.provider,
        model=req.model,
        api_key=req.api_key,
        base_url=req.base_url,
    )


@router.post("/api/settings/update")
def update_settings(req: SettingsUpdateRequest, db: Session = Depends(get_db)):
    """Update runtime AI provider configuration in SQLite."""
    rec = db.query(SettingsRecord).filter(SettingsRecord.key == "ai_config").first()
    current = dict(rec.value_json) if rec and isinstance(rec.value_json, dict) else {}

    updates = req.model_dump(exclude_none=True)
    for k, v in updates.items():
        if k in ("gemini_api_key", "groq_api_key") and v == "":
            continue
        current[k] = v

    if rec:
        rec.value_json = current
    else:
        rec = SettingsRecord(key="ai_config", value_json=current)
        db.add(rec)
    db.commit()

    return ProviderManager(db).get_public_provider_status()
