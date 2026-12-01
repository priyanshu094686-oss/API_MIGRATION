"""HTTPX-based Ollama client targeting /api/chat with structured error handling."""

import json
import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class OllamaClientError(Exception):
    """Safe, user-facing exception for Ollama client errors."""

    def __init__(self, message: str, code: str = "ollama_error"):
        super().__init__(message)
        self.message = message
        self.code = code


def _extract_json(text: str) -> Dict[str, Any]:
    cleaned = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    # Fallback: locate first {...} object
    brace_match = re.search(r"\{[\s\S]*\}", cleaned)
    if brace_match:
        try:
            parsed = json.loads(brace_match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    raise OllamaClientError("Model returned an invalid or non-JSON response.", code="invalid_response")


class OllamaClient:
    """Client for local Ollama REST API (/api/tags and /api/chat)."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
    ):
        settings = get_settings()
        self.base_url = (base_url or settings.OLLAMA_BASE_URL or "http://localhost:11434").rstrip("/")
        self.model = model or settings.OLLAMA_MODEL or "qwen2.5-coder:1.5b"
        self.timeout = timeout if timeout is not None else settings.OLLAMA_TIMEOUT_SECONDS

    def list_models(self) -> List[str]:
        """Return installed model names from Ollama /api/tags."""
        try:
            with httpx.Client(timeout=min(self.timeout, 10)) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = data.get("models", [])
                return [m.get("name", "") for m in models if isinstance(m, dict) and m.get("name")]
        except httpx.ConnectError as exc:
            logger.warning("Ollama connection error: %s", exc)
            raise OllamaClientError(f"Cannot connect to Ollama at {self.base_url}.", code="connection_error")
        except httpx.TimeoutException:
            raise OllamaClientError("Timed out while connecting to Ollama.", code="timeout")
        except httpx.HTTPStatusError as exc:
            raise OllamaClientError(f"Ollama returned HTTP {exc.response.status_code}.", code="http_error")
        except Exception as exc:
            logger.warning("Unexpected Ollama error: %s", exc)
            raise OllamaClientError("Failed to query Ollama models.", code="invalid_response")

    def check_health(self) -> Dict[str, Any]:
        """Check Ollama server connectivity and whether the configured model is installed."""
        try:
            models = self.list_models()
            model_available = any(
                m == self.model or m.split(":")[0] == self.model.split(":")[0] and m == self.model
                for m in models
            )
            return {
                "provider": "ollama",
                "provider_status": "ready" if model_available else "model_missing",
                "connected": True,
                "model": self.model,
                "model_available": model_available,
                "available_models": models,
                "message": (
                    f"Ollama connected and model '{self.model}' is available."
                    if model_available
                    else f"Ollama connected, but model '{self.model}' was not found."
                ),
            }
        except OllamaClientError as exc:
            return {
                "provider": "ollama",
                "provider_status": "unavailable",
                "connected": False,
                "model": self.model,
                "model_available": False,
                "available_models": [],
                "message": exc.message,
            }

    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = False,
    ) -> str:
        """Send a chat completion request to Ollama /api/chat."""
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.1},
        }
        if json_mode:
            payload["format"] = "json"

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(f"{self.base_url}/api/chat", json=payload)
                if resp.status_code == 404:
                    raise OllamaClientError(
                        f"Model '{self.model}' is not available in Ollama.",
                        code="model_not_found",
                    )
                resp.raise_for_status()
                data = resp.json()
        except OllamaClientError:
            raise
        except httpx.ConnectError:
            raise OllamaClientError(f"Cannot connect to Ollama at {self.base_url}.", code="connection_error")
        except httpx.TimeoutException:
            raise OllamaClientError(f"Ollama request timed out after {self.timeout}s.", code="timeout")
        except httpx.HTTPStatusError as exc:
            raise OllamaClientError(f"Ollama returned HTTP {exc.response.status_code}.", code="http_error")
        except Exception:
            raise OllamaClientError("Received an invalid response from Ollama.", code="invalid_response")

        if not isinstance(data, dict) or not isinstance(data.get("message"), dict):
            raise OllamaClientError("Invalid chat response structure from Ollama.", code="invalid_response")

        content = data["message"].get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise OllamaClientError("Ollama returned an empty response.", code="empty_response")
        return content

    def chat_json(self, prompt: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Send a chat request expecting a JSON object back."""
        raw = self.chat(prompt=prompt, system_prompt=system_prompt, json_mode=True)
        return _extract_json(raw)
