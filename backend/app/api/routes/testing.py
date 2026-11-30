"""Automated Pytest execution route."""

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.test_runner import run_tests_in_workspace
from app.database.db import get_db
from app.database.models import MigrationRecord, RepositoryRecord
from app.models.schemas import TestRunRequest

router = APIRouter(tags=["Testing"])


@router.post("/api/testing/run")
def run_tests_endpoint(req: TestRunRequest, db: Session = Depends(get_db)):
    """Run Pytest in an isolated migration workspace or repository."""
    target_dir: Path | None = None
    if req.migration_id:
        mig = db.query(MigrationRecord).filter(MigrationRecord.id == req.migration_id).first()
        if not mig or not mig.workspace_path:
            raise HTTPException(status_code=404, detail="Migration workspace not found.")
        target_dir = Path(mig.workspace_path)
    elif req.repository_id:
        repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == req.repository_id).first()
        if not repo:
            raise HTTPException(status_code=404, detail="Repository not found.")
        target_dir = Path(repo.original_path)
    else:
        raise HTTPException(status_code=400, detail="Provide migration_id or repository_id.")

    if not target_dir.exists():
        raise HTTPException(status_code=404, detail="Target directory does not exist.")

    return run_tests_in_workspace(target_dir)
