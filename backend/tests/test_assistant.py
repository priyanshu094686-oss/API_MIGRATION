"""Unit tests for the AI Chat & Voice Assistant and safe workspace code-fixing."""

import asyncio
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx

from app.database.db import SessionLocal, init_db
from app.database.models import MigrationRecord, RepositoryRecord
from app.main import app


def _api_request(method: str, path: str, **kwargs):
    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(_run())


def test_assistant_chat_deterministic_fallback():
    resp = _api_request(
        "POST",
        "/api/assistant/chat",
        json={"message": "What is the problem?", "provider": "deterministic"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["provider_used"] == "deterministic"
    assert "reply" in data and len(data["reply"]) > 0


def test_assistant_chat_with_mocked_llm_and_apply_fix(tmp_path: Path):
    init_db()
    ws = tmp_path / "mig_ws"
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "app.py").write_text("def run(c):\n    return c.fetch_user('1')\n", encoding="utf-8")

    db = SessionLocal()
    try:
        repo = RepositoryRecord(
            id="asst_repo_1",
            name="asst-demo",
            source_type="zip",
            original_path=str(tmp_path),
            file_count=1,
            python_file_count=1,
        )
        mig = MigrationRecord(
            id="asst_mig_1",
            repository_id="asst_repo_1",
            library="acme_sdk",
            status="completed_with_warnings",
            workspace_path=str(ws),
            plan_json=[
                {
                    "file_path": "app.py",
                    "line_number": 2,
                    "old_api": "c.fetch_user",
                    "proposed_new_api": "c.get_user",
                    "reason": "Renamed in v2.0",
                }
            ],
        )
        db.merge(repo)
        db.merge(mig)
        db.commit()
    finally:
        db.close()

    mock_provider = MagicMock()
    mock_provider.provider_name = "ollama"
    mock_provider.model = "qwen2.5-coder:1.5b"
    mock_provider.generate_structured.return_value = {
        "reply": "The issue is at `app.py:2`. Replace `c.fetch_user` with `c.get_user`.",
        "proposed_fix": {
            "file_path": "app.py",
            "fixed_code": "def run(c):\n    return c.get_user('1')\n",
            "explanation": "Migrated fetch_user to get_user",
        },
    }

    with patch("app.api.routes.assistant.ProviderManager.get_provider", return_value=mock_provider):
        chat_resp = _api_request(
            "POST",
            "/api/assistant/chat",
            json={
                "message": "Where is the problem and fix it",
                "migration_id": "asst_mig_1",
                "provider": "ollama",
            },
        )
    assert chat_resp.status_code == 200
    chat_data = chat_resp.json()
    assert chat_data["proposed_fix"]["file_path"] == "app.py"
    assert "+    return c.get_user('1')" in chat_data["proposed_fix"]["unified_diff"]

    # Apply valid fix
    apply_resp = _api_request(
        "POST",
        "/api/assistant/apply-fix",
        json={
            "migration_id": "asst_mig_1",
            "file_path": "app.py",
            "fixed_code": chat_data["proposed_fix"]["fixed_code"],
            "explanation": "Assistant fix",
        },
    )
    assert apply_resp.status_code == 200
    assert apply_resp.json()["applied"] is True
    assert "c.get_user('1')" in (ws / "app.py").read_text(encoding="utf-8")

    # Reject syntax error fix
    bad_resp = _api_request(
        "POST",
        "/api/assistant/apply-fix",
        json={
            "migration_id": "asst_mig_1",
            "file_path": "app.py",
            "fixed_code": "def run(:\n",
        },
    )
    assert bad_resp.status_code == 400
