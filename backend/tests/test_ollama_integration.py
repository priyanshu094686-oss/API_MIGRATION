"""Mocked unit tests for Ollama Qwen2.5-Coder integration and AST/evidence validation."""

import asyncio
import json
from unittest.mock import MagicMock, patch

import httpx

from app.main import app
from app.services.llm.ollama_client import OllamaClient, OllamaClientError


def _api_request(method: str, path: str, **kwargs):
    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(_run())


SAMPLE_SOURCE = """from acme_sdk.utils import parse

def run(client, uid):
    return client.fetch_user(uid)
"""

SAMPLE_YAML = """library: acme_sdk
old_version: "1.0"
new_version: "2.0"
changes:
  - old_api: client.fetch_user
    new_api: client.get_user
    change_type: renamed
    breaking: true
    description: "Renamed fetch_user to get_user."
    evidence: "client.fetch_user(...) -> client.get_user(...)"
"""


def test_ollama_health_connected_and_model_available():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"models": [{"name": "qwen2.5-coder:1.5b"}]}

    with patch("app.services.llm.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_resp
        resp = _api_request("GET", "/api/llm/health")

    assert resp.status_code == 200
    data = resp.json()
    assert data["connected"] is True
    assert data["model"] == "qwen2.5-coder:1.5b"
    assert data["model_available"] is True
    assert data["provider_status"] == "ready"


def test_ollama_health_missing_model():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"models": [{"name": "llama3:8b"}]}

    with patch("app.services.llm.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_resp
        resp = _api_request("GET", "/api/llm/health")

    assert resp.status_code == 200
    data = resp.json()
    assert data["connected"] is True
    assert data["model_available"] is False
    assert data["provider_status"] == "model_missing"


def test_ollama_unavailable_handled_gracefully():
    with patch("app.services.llm.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.side_effect = httpx.ConnectError("Connection refused")
        resp = _api_request("GET", "/api/llm/health")

    assert resp.status_code == 200
    data = resp.json()
    assert data["connected"] is False
    assert data["provider_status"] == "unavailable"


def test_llm_analyze_verified_against_ast_and_changelog():
    ai_payload = {
        "detected_deprecated_apis": ["client.fetch_user"],
        "explanation": "fetch_user was renamed to get_user in v2.0.",
        "suggested_replacement": "client.get_user(uid)",
        "migration_reasoning": "Matches changelog rename rule.",
        "confidence_estimate": 92,
        "changelog_evidence": ["client.fetch_user(...) -> client.get_user(...)"],
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"message": {"content": json.dumps(ai_payload)}}

    with patch("app.services.llm.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        resp = _api_request(
            "POST",
            "/api/llm/analyze",
            json={
                "source_code": SAMPLE_SOURCE,
                "changelog_content": SAMPLE_YAML,
                "language": "python",
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert "client.fetch_user" in data["detected_deprecated_apis"]
    assert data["evidence_verified"] is True
    assert data["confidence_estimate"] >= 80
    assert len(data["ast_findings"]) == 1
    assert data["ast_findings"][0]["containing_function"] == "run"


def test_llm_analyze_flags_unverified_ai_suggestion():
    ai_payload = {
        "detected_deprecated_apis": ["client.fetch_user"],
        "explanation": "Use invented_method instead.",
        "suggested_replacement": "client.invented_method(uid)",
        "migration_reasoning": "Guessed replacement.",
        "confidence_estimate": 99,
        "changelog_evidence": [],
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"message": {"content": json.dumps(ai_payload)}}

    with patch("app.services.llm.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        resp = _api_request(
            "POST",
            "/api/llm/analyze",
            json={
                "source_code": SAMPLE_SOURCE,
                "changelog_content": SAMPLE_YAML,
                "language": "python",
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["evidence_verified"] is False
    assert data["confidence_estimate"] <= 50.0
    assert "unverified AI suggestion" in data["migration_reasoning"]


def test_llm_explain_failure_and_invalid_model():
    explain_payload = {
        "failure_explanation": "get_user returns a dict instead of a tuple.",
        "likely_cause": "Tuple unpacking on dict response.",
        "suggested_correction": "data = client.get_user(uid); return data['id'], data['email']",
        "recommended_next_action": "Apply patch and rerun pytest.",
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"message": {"content": json.dumps(explain_payload)}}

    with patch("app.services.llm.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        resp = _api_request(
            "POST",
            "/api/llm/explain-failure",
            json={
                "failed_test_output": "ValueError: not enough values to unpack",
                "relevant_source_code": "uid, email = client.get_user(user_id)",
            },
        )
    assert resp.status_code == 200
    assert "dict" in resp.json()["failure_explanation"]

    # Invalid model 404 returns 503 cleanly
    mock_404 = MagicMock()
    mock_404.status_code = 404
    with patch("app.services.llm.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_404
        err_resp = _api_request(
            "POST",
            "/api/llm/explain-failure",
            json={
                "failed_test_output": "AssertionError",
                "relevant_source_code": "x = 1",
            },
        )
    assert err_resp.status_code == 503
