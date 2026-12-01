"""AST scanning, dependency impact analysis, and migration planning routes."""

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.ast_analyzer import scan_repository
from app.core.dependency_analyzer import build_dependency_graph
from app.core.migration_planner import generate_migration_plan
from app.database.db import get_db
from app.database.models import ChangelogRecord, RepositoryRecord
from app.models.schemas import ChangelogChange, MigrationPlanRequest, ScanRequest

router = APIRouter(tags=["Analysis"])


@router.post("/api/analysis/scan")
def scan_repository_endpoint(req: ScanRequest, db: Session = Depends(get_db)):
    """Scan repository using Python AST and build static dependency graph."""
    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == req.repository_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    repo_dir = Path(repo.original_path)
    if not repo_dir.exists():
        raise HTTPException(status_code=404, detail="Repository files not found on disk.")

    changes = req.changes or []
    if not changes and req.changelog_id:
        cl = db.query(ChangelogRecord).filter(ChangelogRecord.id == req.changelog_id).first()
        if cl and cl.parsed_json:
            changes = [ChangelogChange(**c) for c in cl.parsed_json.get("changes", [])]

    scan_res = scan_repository(repo_dir, changes)
    dep_graph = build_dependency_graph(scan_res["imports_map"], scan_res["detected_calls"])

    return {
        "repository_id": repo.id,
        "files_analysed": scan_res["files_analysed"],
        "languages_detected": scan_res.get("languages_detected", {}),
        "syntax_errors": scan_res["syntax_errors"],
        "detected_calls": scan_res["detected_calls"],
        "imports_map": scan_res["imports_map"],
        "dependency_graph": dep_graph,
    }


@router.post("/api/migration/plan")
def create_migration_plan_endpoint(req: MigrationPlanRequest, db: Session = Depends(get_db)):
    """Generate a reviewable migration plan before modifying any files."""
    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == req.repository_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    cl = db.query(ChangelogRecord).filter(ChangelogRecord.id == req.changelog_id).first()
    if not cl:
        raise HTTPException(status_code=404, detail="Changelog not found.")

    changes = [ChangelogChange(**c) for c in (cl.parsed_json or {}).get("changes", [])]
    scan_res = scan_repository(Path(repo.original_path), changes)
    dep_graph = build_dependency_graph(scan_res["imports_map"], scan_res["detected_calls"])
    plan_res = generate_migration_plan(scan_res["detected_calls"], dep_graph)

    return {
        "repository_id": repo.id,
        "changelog_id": cl.id,
        "library": cl.library,
        **plan_res,
    }
