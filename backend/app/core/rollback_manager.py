"""Rollback manager: preserves original repository and manages isolated migration workspaces."""

import shutil
from pathlib import Path
from typing import List

from app.config import get_settings


def create_isolated_workspace(original_repo_dir: Path, migration_id: str) -> Path:
    """Copy original repository to an isolated migration workspace without touching the original."""
    settings = get_settings()
    workspace_dir = (settings.WORKSPACES_DIR / f"mig_{migration_id}").resolve()
    if workspace_dir.exists():
        shutil.rmtree(workspace_dir)
    shutil.copytree(original_repo_dir, workspace_dir)
    return workspace_dir


def rollback_workspace(original_repo_dir: Path, workspace_dir: Path, target_files: List[str] | None = None) -> None:
    """Restore workspace files from the preserved original repository."""
    if not original_repo_dir.exists():
        raise FileNotFoundError("Original repository snapshot not found.")

    if target_files:
        for rel_path in target_files:
            src = (original_repo_dir / rel_path).resolve()
            dst = (workspace_dir / rel_path).resolve()
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    else:
        if workspace_dir.exists():
            shutil.rmtree(workspace_dir)
        shutil.copytree(original_repo_dir, workspace_dir)
