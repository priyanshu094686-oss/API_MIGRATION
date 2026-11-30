"""Unit and integration tests for MigrationIQ backend."""

import asyncio
import zipfile
from pathlib import Path

import httpx
import pytest

from app.core.ast_analyzer import scan_repository
from app.core.changelog_parser import parse_changelog_deterministic
from app.core.confidence_engine import calculate_confidence_score
from app.core.migration_engine import execute_migration
from app.core.regression_guardian import evaluate_regression
from app.database.db import SessionLocal, init_db
from app.database.models import ChangelogRecord, MigrationRecord, RepositoryRecord
from app.main import app
from app.models.schemas import ChangelogChange
from app.security.validator import SecurityValidationError, safe_extract_zip


def _api_request(method: str, path: str, **kwargs):
    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(_run())


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    init_db()


def test_health_endpoint():
    resp = _api_request("GET", "/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["service"] == "MigrationIQ"


def test_zip_path_traversal_blocked(tmp_path: Path):
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../outside.py", "print('evil')")
    with pytest.raises(SecurityValidationError):
        safe_extract_zip(evil_zip, tmp_path / "out")


def test_changelog_parser_deterministic():
    md = """
    # DemoSDK v1.0 -> v2.0
    - `client.old_call` -> `client.new_call`
      - Parameter `name` renamed to `user_name`
    - `LegacyHelper` removed in v2.0
    """
    parsed = parse_changelog_deterministic(md)
    assert parsed["old_version"] == "1.0"
    assert parsed["new_version"] == "2.0"
    assert len(parsed["changes"]) >= 2
    first = parsed["changes"][0]
    assert first["old_api"] == "client.old_call"
    assert first["new_api"] == "client.new_call"
    assert first["param_renames"].get("name") == "user_name"


def test_ast_scanner_detects_calls_and_syntax_errors(tmp_path: Path):
    (tmp_path / "good.py").write_text("client.old_call(name='Alice')\n", encoding="utf-8")
    (tmp_path / "broken.py").write_text("def bad(:\n", encoding="utf-8")
    changes = [ChangelogChange(old_api="client.old_call", new_api="client.new_call", param_renames={"name": "user_name"})]
    res = scan_repository(tmp_path, changes)
    assert res["files_analysed"] == 2
    assert len(res["syntax_errors"]) == 1
    assert len(res["detected_calls"]) == 1
    assert res["detected_calls"][0]["suggested_new_api"] == "client.new_call"


def test_regression_and_confidence_missing_tests():
    reg = evaluate_regression({"tests_found": False}, {"tests_found": False})
    assert reg["status"] == "WARNING"
    conf = calculate_confidence_score([], [], [], {"tests_found": False}, reg)
    assert conf["score"] < 85


def test_end_to_end_demo_self_correction():
    # 1. Load demo repository
    demo_resp = _api_request("POST", "/api/repository/demo")
    assert demo_resp.status_code == 200
    demo_data = demo_resp.json()
    repo_id = demo_data["repository_id"]
    changelog_text = demo_data["demo_changelog"]
    assert changelog_text

    # 2. Analyse changelog
    cl_resp = _api_request("POST", "/api/changelog/analyse", json={"changelog_text": changelog_text, "library": "payflow_sdk"})
    assert cl_resp.status_code == 200
    cl_data = cl_resp.json()
    changelog_id = cl_data["changelog_id"]
    assert len(cl_data["changes"]) >= 2

    # 3. Scan repository AST
    scan_resp = _api_request("POST", "/api/analysis/scan", json={"repository_id": repo_id, "changelog_id": changelog_id})
    assert scan_resp.status_code == 200
    scan_data = scan_resp.json()
    assert scan_data["files_analysed"] >= 4
    assert len(scan_data["detected_calls"]) >= 2

    # 4. Run full migration engine synchronously to verify self-correction loop
    db = SessionLocal()
    try:
        repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == repo_id).first()
        cl = db.query(ChangelogRecord).filter(ChangelogRecord.id == changelog_id).first()
        mig = MigrationRecord(
            id=f"test_mig_{repo_id}",
            repository_id=repo.id,
            changelog_id=cl.id,
            library=cl.library,
            old_version=cl.old_version,
            new_version=cl.new_version,
            provider_used="deterministic",
        )
        db.add(mig)
        db.commit()

        result = execute_migration(db, mig, repo, cl, provider_name="deterministic", max_retries=3, run_tests=True)
        assert result.status == "completed"
        assert result.baseline_tests_json["passed"] == 2
        assert result.final_tests_json["passed"] == 2
        assert result.final_tests_json["failed"] == 0
        # Verify the self-correction loop actually ran and fixed KeyError: 'tx_id'
        assert len(result.correction_attempts_json) >= 1
        assert result.correction_attempts_json[0]["status"] == "fixed"
        assert result.regression_status == "SAFE"
        assert result.confidence_score >= 85
    finally:
        db.close()
