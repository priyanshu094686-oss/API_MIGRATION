"""Migration execution, status, diff, approval, rollback, history, and dashboard stats routes."""

import asyncio
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.migration_engine import execute_migration
from app.core.rollback_manager import rollback_workspace
from app.database.db import SessionLocal, get_db
from app.database.models import ChangelogRecord, MigrationRecord, ReportRecord, RepositoryRecord
from app.llm.provider_manager import ProviderManager
from app.models.schemas import ApprovePatchesRequest, MigrationStartRequest

router = APIRouter(tags=["Migration"])

# In-memory WebSocket connection registry keyed by migration_id
ws_connections: Dict[str, List[Any]] = {}


def _broadcast_progress(migration_id: str, stage: str, progress: int, message: str) -> None:
    conns = ws_connections.get(migration_id, [])
    if not conns:
        return
    payload = {"migration_id": migration_id, "stage": stage, "progress": progress, "message": message}
    for ws in list(conns):
        try:
            loop = getattr(ws, "_loop", None)
            if loop and loop.is_running():
                asyncio.run_coroutine_threadsafe(ws.send_json(payload), loop)
        except Exception:
            pass


def _serialize_migration(m: MigrationRecord, db: Session) -> Dict[str, Any]:
    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == m.repository_id).first()
    report = db.query(ReportRecord).filter(ReportRecord.migration_id == m.id).order_by(ReportRecord.created_at.desc()).first()
    return {
        "migration_id": m.id,
        "repository_id": m.repository_id,
        "repository_name": repo.name if repo else "unknown",
        "changelog_id": m.changelog_id,
        "library": m.library,
        "old_version": m.old_version,
        "new_version": m.new_version,
        "provider_used": m.provider_used,
        "model_used": m.model_used,
        "status": m.status,
        "current_stage": m.current_stage,
        "progress_percent": m.progress_percent,
        "files_analysed": m.files_analysed,
        "deprecated_calls_detected": m.deprecated_calls_detected,
        "confidence_score": m.confidence_score,
        "confidence_label": m.confidence_label,
        "confidence_breakdown": m.confidence_breakdown or {},
        "regression_status": m.regression_status,
        "regression_report": m.regression_report_json or {},
        "plan": m.plan_json or [],
        "patches": m.patches_json or [],
        "baseline_tests": m.baseline_tests_json or {},
        "final_tests": m.final_tests_json or {},
        "correction_attempts": m.correction_attempts_json or [],
        "logs": m.logs_json or [],
        "error_message": m.error_message,
        "approved": m.approved,
        "rolled_back": m.rolled_back,
        "report_id": report.id if report else None,
        "created_at": m.created_at,
        "updated_at": m.updated_at,
    }


@router.get("/api/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Return real aggregated statistics from SQLite (never hardcoded)."""
    migrations = db.query(MigrationRecord).order_by(MigrationRecord.created_at.desc()).all()
    total = len(migrations)
    successful = sum(1 for m in migrations if m.status == "completed")
    failed = sum(1 for m in migrations if m.status in ("failed", "completed_with_warnings"))
    deprecated_total = sum(m.deprecated_calls_detected or 0 for m in migrations)
    files_total = sum(m.files_analysed or 0 for m in migrations)
    completed_scores = [m.confidence_score for m in migrations if m.confidence_score and m.confidence_score > 0]
    avg_confidence = round(sum(completed_scores) / len(completed_scores), 1) if completed_scores else 0.0

    recent = [_serialize_migration(m, db) for m in migrations[:10]]
    provider_status = ProviderManager(db).get_public_provider_status()

    return {
        "total_migrations": total,
        "successful_migrations": successful,
        "failed_migrations": failed,
        "deprecated_calls_detected": deprecated_total,
        "files_analysed": files_total,
        "average_confidence": avg_confidence,
        "recent_migrations": recent,
        "providers": provider_status["providers"],
    }


@router.get("/api/migrations")
def list_migrations(search: str = "", db: Session = Depends(get_db)):
    """List migration history with optional search filter."""
    migrations = db.query(MigrationRecord).order_by(MigrationRecord.created_at.desc()).all()
    results = [_serialize_migration(m, db) for m in migrations]
    if search.strip():
        q = search.strip().lower()
        results = [
            r for r in results
            if q in (r["repository_name"] or "").lower()
            or q in (r["library"] or "").lower()
            or q in (r["status"] or "").lower()
        ]
    return results


@router.post("/api/migration/start")
def start_migration(req: MigrationStartRequest, db: Session = Depends(get_db)):
    """Start an isolated self-healing migration in a background worker thread."""
    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == req.repository_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    cl = db.query(ChangelogRecord).filter(ChangelogRecord.id == req.changelog_id).first()
    if not cl:
        raise HTTPException(status_code=404, detail="Changelog not found.")

    migration_id = str(uuid.uuid4())[:12]
    mig = MigrationRecord(
        id=migration_id,
        repository_id=repo.id,
        changelog_id=cl.id,
        library=cl.library,
        old_version=cl.old_version,
        new_version=cl.new_version,
        provider_used=req.provider,
        model_used=req.model,
        status="pending",
        current_stage="queued",
        progress_percent=0,
    )
    db.add(mig)
    db.commit()
    db.refresh(mig)

    def _worker():
        worker_db = SessionLocal()
        try:
            w_mig = worker_db.query(MigrationRecord).filter(MigrationRecord.id == migration_id).first()
            w_repo = worker_db.query(RepositoryRecord).filter(RepositoryRecord.id == req.repository_id).first()
            w_cl = worker_db.query(ChangelogRecord).filter(ChangelogRecord.id == req.changelog_id).first()
            if w_mig and w_repo and w_cl:
                execute_migration(
                    db=worker_db,
                    migration=w_mig,
                    repo=w_repo,
                    changelog=w_cl,
                    provider_name=req.provider,
                    model=req.model,
                    max_retries=req.max_retries,
                    run_tests=req.run_tests,
                    on_progress=lambda st, pct, msg: _broadcast_progress(migration_id, st, pct, msg),
                )
        finally:
            worker_db.close()

    threading.Thread(target=_worker, daemon=True).start()

    return {"migration_id": migration_id, "status": "started"}


@router.get("/api/migration/{migration_id}/status")
def get_migration_status(migration_id: str, db: Session = Depends(get_db)):
    mig = db.query(MigrationRecord).filter(MigrationRecord.id == migration_id).first()
    if not mig:
        raise HTTPException(status_code=404, detail="Migration not found.")
    return _serialize_migration(mig, db)


@router.get("/api/migration/{migration_id}/diff")
def get_migration_diff(migration_id: str, db: Session = Depends(get_db)):
    mig = db.query(MigrationRecord).filter(MigrationRecord.id == migration_id).first()
    if not mig:
        raise HTTPException(status_code=404, detail="Migration not found.")
    return {
        "migration_id": mig.id,
        "patches": mig.patches_json or [],
        "approved": mig.approved,
        "rolled_back": mig.rolled_back,
    }


@router.post("/api/migration/{migration_id}/approve")
def approve_migration_patches(migration_id: str, req: ApprovePatchesRequest, db: Session = Depends(get_db)):
    """Approve or reject individual patches and optionally update the migration workspace."""
    mig = db.query(MigrationRecord).filter(MigrationRecord.id == migration_id).first()
    if not mig:
        raise HTTPException(status_code=404, detail="Migration not found.")

    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == mig.repository_id).first()
    patches = list(mig.patches_json or [])
    approved_set = set(req.approved_patch_ids or [])
    rejected_set = set(req.rejected_patch_ids or [])

    files_to_restore: List[str] = []
    for p in patches:
        if p["id"] in rejected_set:
            p["status"] = "rejected"
            files_to_restore.append(p["file_path"])
        elif not approved_set or p["id"] in approved_set:
            p["status"] = "approved"

    if req.apply_to_workspace and files_to_restore and repo and mig.workspace_path:
        rollback_workspace(Path(repo.original_path), Path(mig.workspace_path), target_files=files_to_restore)

    mig.patches_json = patches
    mig.approved = any(p["status"] == "approved" for p in patches)
    db.commit()

    return {"migration_id": mig.id, "approved": mig.approved, "patches": patches}


@router.post("/api/migration/{migration_id}/rollback")
def rollback_migration(migration_id: str, db: Session = Depends(get_db)):
    """Restore migration workspace to the preserved original repository state."""
    mig = db.query(MigrationRecord).filter(MigrationRecord.id == migration_id).first()
    if not mig:
        raise HTTPException(status_code=404, detail="Migration not found.")

    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == mig.repository_id).first()
    if not repo or not mig.workspace_path:
        raise HTTPException(status_code=400, detail="Workspace cannot be rolled back.")

    rollback_workspace(Path(repo.original_path), Path(mig.workspace_path))
    patches = list(mig.patches_json or [])
    for p in patches:
        p["status"] = "rolled_back"
    mig.patches_json = patches
    mig.rolled_back = True
    mig.approved = False
    mig.status = "rolled_back"
    db.commit()

    return {"migration_id": mig.id, "rolled_back": True, "status": mig.status}
