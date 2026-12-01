"""Repository ZIP upload and Demo Project ingestion routes."""

import os
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.db import get_db
from app.database.models import RepositoryRecord
from app.security.validator import SecurityValidationError, safe_extract_zip, should_ignore_relpath

router = APIRouter(tags=["Upload"])


def build_file_tree(root_dir: Path) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for p in sorted(root_dir.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(root_dir).as_posix()
        if should_ignore_relpath(rel):
            continue
        items.append({
            "path": rel,
            "size": p.stat().st_size,
            "is_python": rel.endswith(".py"),
            "is_source": p.suffix.lower() in {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".java"},
        })
    return items


@router.post("/api/upload")
async def upload_repository_zip(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a Python project as a ZIP archive with security validation."""
    settings = get_settings()
    filename = file.filename or "project.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip archives are supported.")

    repo_id = str(uuid.uuid4())[:12]
    zip_path = settings.UPLOADS_DIR / f"{repo_id}.zip"
    extract_dir = settings.WORKSPACES_DIR / f"orig_{repo_id}"

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    content = await file.read()
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"ZIP file exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit.")

    zip_path.write_bytes(content)

    try:
        extracted = safe_extract_zip(
            zip_path,
            extract_dir,
            max_files=settings.MAX_ARCHIVE_FILES,
            max_extracted_bytes=settings.MAX_EXTRACTED_SIZE_MB * 1024 * 1024,
        )
    except SecurityValidationError as exc:
        if extract_dir.exists():
            shutil.rmtree(extract_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        if zip_path.exists():
            zip_path.unlink(missing_ok=True)

    # Unwrap single top-level directory if zip contains one root folder
    top_entries = [p for p in extract_dir.iterdir()]
    if len(top_entries) == 1 and top_entries[0].is_dir():
        inner = top_entries[0]
        for child in inner.iterdir():
            shutil.move(str(child), str(extract_dir / child.name))
        inner.rmdir()

    tree = build_file_tree(extract_dir)
    py_count = sum(1 for item in tree if item["is_python"])

    record = RepositoryRecord(
        id=repo_id,
        name=Path(filename).stem,
        source_type="zip",
        original_path=str(extract_dir),
        file_count=len(tree),
        python_file_count=py_count,
        metadata_json={"extracted_count": len(extracted)},
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "repository_id": record.id,
        "name": record.name,
        "source_type": record.source_type,
        "file_count": record.file_count,
        "python_file_count": record.python_file_count,
        "tree": tree,
        "created_at": record.created_at,
    }


@router.post("/api/repository/demo")
def load_demo_repository(db: Session = Depends(get_db)):
    """Load the built-in PayFlow SDK v1->v2 demonstration repository."""
    settings = get_settings()
    demo_src = settings.DEMO_PROJECT_DIR
    if not demo_src.exists():
        raise HTTPException(status_code=404, detail="Demo project directory not found.")

    repo_id = f"demo_{str(uuid.uuid4())[:8]}"
    dest_dir = settings.WORKSPACES_DIR / f"orig_{repo_id}"
    shutil.copytree(
        demo_src,
        dest_dir,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
    )

    tree = build_file_tree(dest_dir)
    py_count = sum(1 for item in tree if item["is_python"])

    changelog_yaml = dest_dir / "changelog.yaml"
    changelog_md = dest_dir / "CHANGELOG.md"
    if changelog_yaml.exists():
        changelog_text = changelog_yaml.read_text(encoding="utf-8")
    elif changelog_md.exists():
        changelog_text = changelog_md.read_text(encoding="utf-8")
    else:
        changelog_text = ""

    record = RepositoryRecord(
        id=repo_id,
        name="payflow-demo-app",
        source_type="demo",
        original_path=str(dest_dir),
        file_count=len(tree),
        python_file_count=py_count,
        metadata_json={"demo": True},
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "repository_id": record.id,
        "name": record.name,
        "source_type": record.source_type,
        "file_count": record.file_count,
        "python_file_count": record.python_file_count,
        "tree": tree,
        "demo_changelog": changelog_text,
        "created_at": record.created_at,
    }
