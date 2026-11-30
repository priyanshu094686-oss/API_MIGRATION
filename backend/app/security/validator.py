"""Security validation for uploads, paths, and patch boundaries."""

import os
import zipfile
from pathlib import Path, PurePosixPath
from typing import List, Set

IGNORED_DIRS: Set[str] = {
    ".git",
    "venv",
    ".venv",
    "__pycache__",
    "node_modules",
    "build",
    "dist",
    ".pytest_cache",
    ".mypy_cache",
    ".tox",
}

IGNORED_EXTENSIONS: Set[str] = {
    ".pyc",
    ".pyo",
    ".so",
    ".dll",
    ".exe",
    ".bin",
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".whl",
    ".db",
    ".sqlite",
}


class SecurityValidationError(ValueError):
    """Raised when an input fails security validation."""


def validate_safe_path(base_dir: Path, target_path: str | Path) -> Path:
    """Resolve target_path inside base_dir and reject any path traversal."""
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / target_path).resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        raise SecurityValidationError(f"Path traversal detected: {target_path}")
    return candidate


def should_ignore_relpath(rel_path: str) -> bool:
    """Return True if a relative archive/repo path belongs to ignored dirs or binary artifacts."""
    posix = PurePosixPath(rel_path.replace("\\", "/"))
    for part in posix.parts:
        if part in IGNORED_DIRS:
            return True
    suffix = posix.suffix.lower()
    if suffix in IGNORED_EXTENSIONS:
        return True
    return False


def safe_extract_zip(
    zip_path: Path,
    dest_dir: Path,
    max_files: int = 1000,
    max_extracted_bytes: int = 50 * 1024 * 1024,
) -> List[str]:
    """Safely extract a ZIP archive into dest_dir with ZipSlip & ZipBomb protections."""
    if not zipfile.is_zipfile(zip_path):
        raise SecurityValidationError("Uploaded file is not a valid ZIP archive.")

    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted_files: List[str] = []
    total_size = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > max_files * 3:
            raise SecurityValidationError(f"Archive contains too many entries ({len(infos)}).")

        for info in infos:
            if info.is_dir():
                continue

            # Reject symlinks (Unix external_attr mode S_IFLNK = 0o120000)
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                continue

            member_name = info.filename.replace("\\", "/")
            if member_name.startswith("/") or ":" in member_name.split("/")[0]:
                raise SecurityValidationError(f"Unsafe absolute path in archive: {info.filename}")

            if should_ignore_relpath(member_name):
                continue

            total_size += info.file_size
            if total_size > max_extracted_bytes:
                raise SecurityValidationError("Extracted archive exceeds maximum allowed size.")

            if len(extracted_files) >= max_files:
                raise SecurityValidationError(f"Extracted file count exceeds limit ({max_files}).")

            target = validate_safe_path(dest_dir, member_name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, open(target, "wb") as dst:
                dst.write(src.read())
            extracted_files.append(os.path.relpath(target, dest_dir).replace("\\", "/"))

    return extracted_files
