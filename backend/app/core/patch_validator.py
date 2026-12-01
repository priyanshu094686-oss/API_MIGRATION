"""Validates generated patches for path safety, syntax correctness, and scope boundaries."""

import ast
from pathlib import Path
from typing import Set, Tuple

from app.models.schemas import PatchItem
from app.security.validator import SecurityValidationError, validate_safe_path


def validate_patch(
    workspace_dir: Path,
    patch: PatchItem,
    allowed_files: Set[str] | None = None,
) -> Tuple[bool, str]:
    """
    Validate a patch before writing it to the migration workspace:
    - Prevent directory traversal
    - Verify target file is within allowed scope
    - Parse modified Python code with ast.parse()
    """
    try:
        target = validate_safe_path(workspace_dir, patch.file_path)
    except SecurityValidationError as exc:
        return False, str(exc)

    if allowed_files is not None and patch.file_path not in allowed_files:
        return False, f"Patch targets file outside migration plan: {patch.file_path}"

    if not target.exists():
        return False, f"Target file does not exist in workspace: {patch.file_path}"

    if patch.file_path.endswith(".py"):
        try:
            ast.parse(patch.modified_code, filename=patch.file_path)
        except SyntaxError as exc:
            return False, f"Syntax error in patched code at line {exc.lineno}: {exc.msg}"

    return True, "Path and syntax validation passed."
