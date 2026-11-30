"""GitHub repository ingestion and repository explorer routes."""

import re
import shutil
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.upload import build_file_tree
from app.config import get_settings
from app.database.db import get_db
from app.database.models import RepositoryRecord
from app.models.schemas import GitHubRepoRequest
from app.security.validator import SecurityValidationError, validate_safe_path

router = APIRouter(tags=["Repository"])


@router.post("/api/repository/github")
def ingest_github_repository(req: GitHubRepoRequest, db: Session = Depends(get_db)):
    """Clone a public (or token-authenticated private) GitHub repository into an isolated folder."""
    url = req.repo_url.strip()
    if not re.match(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?/?$", url):
        raise HTTPException(status_code=400, detail="Invalid GitHub repository URL. Expected https://github.com/owner/repo")

    settings = get_settings()
    repo_id = str(uuid.uuid4())[:12]
    dest_dir = settings.WORKSPACES_DIR / f"orig_{repo_id}"

    clone_url = url
    if req.token:
        # Never persist or return the token
        clone_url = url.replace("https://", f"https://x-access-token:{req.token}@", 1)

    try:
        from git import Repo

        kwargs = {"depth": 1}
        if req.branch:
            kwargs["branch"] = req.branch
        Repo.clone_from(clone_url, str(dest_dir), **kwargs)
    except Exception as exc:
        if dest_dir.exists():
            shutil.rmtree(dest_dir, ignore_errors=True)
        # Scrub token if present in exception message
        err_msg = str(exc)
        if req.token:
            err_msg = err_msg.replace(req.token, "***")
        raise HTTPException(status_code=400, detail=f"Failed to clone repository: {err_msg}")

    # Remove .git metadata so untrusted hooks/objects aren't kept
    git_dir = dest_dir / ".git"
    if git_dir.exists():
        shutil.rmtree(git_dir, ignore_errors=True)

    tree = build_file_tree(dest_dir)
    py_count = sum(1 for item in tree if item["is_python"])
    repo_name = url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")

    record = RepositoryRecord(
        id=repo_id,
        name=repo_name,
        source_type="github",
        source_url=url,
        original_path=str(dest_dir),
        file_count=len(tree),
        python_file_count=py_count,
        metadata_json={"branch": req.branch or "default"},
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "repository_id": record.id,
        "name": record.name,
        "source_type": record.source_type,
        "source_url": record.source_url,
        "file_count": record.file_count,
        "python_file_count": record.python_file_count,
        "tree": tree,
        "created_at": record.created_at,
    }


@router.get("/api/repository/{repository_id}")
def get_repository_details(repository_id: str, db: Session = Depends(get_db)):
    """Get repository metadata and file tree."""
    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == repository_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    root = Path(repo.original_path)
    tree = build_file_tree(root) if root.exists() else []
    return {
        "repository_id": repo.id,
        "name": repo.name,
        "source_type": repo.source_type,
        "source_url": repo.source_url,
        "file_count": repo.file_count,
        "python_file_count": repo.python_file_count,
        "tree": tree,
        "metadata": repo.metadata_json or {},
        "created_at": repo.created_at,
    }


@router.get("/api/repository/{repository_id}/file")
def read_repository_file(repository_id: str, path: str, db: Session = Depends(get_db)):
    """Safely read a single file from an ingested repository."""
    repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == repository_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    root = Path(repo.original_path)
    try:
        target = validate_safe_path(root, path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found in repository.")

    content = target.read_text(encoding="utf-8", errors="replace")
    return {"path": path, "content": content[:200_000]}


@router.get("/api/repositories")
def list_repositories(db: Session = Depends(get_db)):
    repos = db.query(RepositoryRecord).order_by(RepositoryRecord.created_at.desc()).limit(50).all()
    return [
        {
            "repository_id": r.id,
            "name": r.name,
            "source_type": r.source_type,
            "file_count": r.file_count,
            "python_file_count": r.python_file_count,
            "created_at": r.created_at,
        }
        for r in repos
    ]
