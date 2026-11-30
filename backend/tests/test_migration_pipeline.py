"""Milestone 1 unit and integration tests for MigrationIQ backend."""

import asyncio
import hashlib
import io
import zipfile
from pathlib import Path

import httpx
import pytest

from app.core.ast_analyzer import scan_repository
from app.core.changelog_parser import parse_changelog_deterministic
from app.database.db import init_db
from app.main import app
from app.models.schemas import ChangelogChange
from app.security.validator import SecurityValidationError, safe_extract_zip


DEMO_DIR = Path(__file__).resolve().parent.parent / "demo_project"


def _api_request(method: str, path: str, **kwargs):
    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(_run())


def _hash_directory(root: Path) -> dict[str, str]:
    hashes = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts:
            hashes[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def _zip_demo_project() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(DEMO_DIR.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts:
                zf.write(p, arcname=f"demo_project/{p.relative_to(DEMO_DIR).as_posix()}")
        # Include ignored paths to verify upload filters them out
        zf.writestr("demo_project/.git/config", "[core]\n")
        zf.writestr("demo_project/venv/lib/site.py", "# ignored\n")
        zf.writestr("demo_project/__pycache__/mod.cpython-311.pyc", b"\x00\x01")
        zf.writestr("demo_project/node_modules/pkg/index.js", "module.exports = {}\n")
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    init_db()


def test_health_endpoint():
    resp = _api_request("GET", "/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["service"] == "MigrationIQ"


def test_zip_path_traversal_rejected_via_api():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../evil.py", "print('evil')\n")
    resp = _api_request(
        "POST",
        "/api/upload",
        files={"file": ("evil.zip", buf.getvalue(), "application/zip")},
    )
    assert resp.status_code == 400
    assert "traversal" in resp.json()["detail"].lower()


def test_zip_path_traversal_blocked_unit(tmp_path: Path):
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../evil.py", "print('evil')")
    with pytest.raises(SecurityValidationError):
        safe_extract_zip(evil_zip, tmp_path / "out")


def test_non_zip_upload_rejected():
    resp = _api_request(
        "POST",
        "/api/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400


def test_yaml_changelog_parser_and_free_text_unverified():
    yaml_text = (DEMO_DIR / "changelog.yaml").read_text(encoding="utf-8")
    parsed = parse_changelog_deterministic(yaml_text)
    assert parsed["library"] == "acme_sdk"
    assert parsed["old_version"] == "1.0"
    assert parsed["new_version"] == "2.0"
    assert parsed["format"] == "yaml"
    assert len(parsed["changes"]) == 4

    free_text = "- `client.old_fn` -> `client.new_fn`\n"
    ft_parsed = parse_changelog_deterministic(free_text)
    assert ft_parsed["format"] == "free_text_unverified"
    assert ft_parsed["changes"][0]["verified"] is False


def test_ast_scanner_handles_syntax_errors_gracefully(tmp_path: Path):
    (tmp_path / "good.py").write_text(
        "def run(client):\n    return client.fetch_user('u_1')\n",
        encoding="utf-8",
    )
    (tmp_path / "broken.py").write_text("def bad(:\n", encoding="utf-8")
    changes = [
        ChangelogChange(
            old_api="client.fetch_user",
            new_api="client.get_user",
            evidence="Renamed fetch_user to get_user",
        )
    ]
    res = scan_repository(tmp_path, changes)
    assert res["files_analysed"] == 2
    assert len(res["syntax_errors"]) == 1
    assert len(res["detected_calls"]) == 1
    finding = res["detected_calls"][0]
    assert finding["file_path"] == "good.py"
    assert finding["line_number"] == 2
    assert finding["containing_function"] == "run"
    assert finding["old_api"] == "client.fetch_user"
    assert finding["new_api"] == "client.get_user"
    assert finding["evidence"] == "Renamed fetch_user to get_user"


def test_demo_zip_upload_yaml_changelog_and_exact_4_scan_findings():
    before_hashes = _hash_directory(DEMO_DIR)

    # 1. Upload ZIP of demo_project
    zip_bytes = _zip_demo_project()
    upload_resp = _api_request(
        "POST",
        "/api/upload",
        files={"file": ("demo_project.zip", zip_bytes, "application/zip")},
    )
    assert upload_resp.status_code == 200
    up_data = upload_resp.json()
    repo_id = up_data["repository_id"]
    paths = [item["path"] for item in up_data["tree"]]
    assert "user_service.py" in paths
    assert not any(p.startswith((".git/", "venv/", "__pycache__/", "node_modules/")) for p in paths)

    # 2. Analyse YAML changelog
    yaml_text = (DEMO_DIR / "changelog.yaml").read_text(encoding="utf-8")
    cl_resp = _api_request("POST", "/api/changelog/analyse", json={"changelog_text": yaml_text})
    assert cl_resp.status_code == 200
    cl_data = cl_resp.json()
    changelog_id = cl_data["changelog_id"]
    assert cl_data["library"] == "acme_sdk"
    assert len(cl_data["changes"]) == 4

    # 3. Scan repository -> must return exactly 4 findings
    scan_resp = _api_request(
        "POST",
        "/api/analysis/scan",
        json={"repository_id": repo_id, "changelog_id": changelog_id},
    )
    assert scan_resp.status_code == 200
    scan_data = scan_resp.json()
    findings = scan_data["detected_calls"]
    assert len(findings) == 4

    for f in findings:
        assert f["file_path"] == "user_service.py"
        assert isinstance(f["line_number"], int) and f["line_number"] > 0
        assert f["old_api"]
        assert f["new_api"]
        assert f["evidence"]

    # Verify original demo_project files were not modified
    after_hashes = _hash_directory(DEMO_DIR)
    assert before_hashes == after_hashes
