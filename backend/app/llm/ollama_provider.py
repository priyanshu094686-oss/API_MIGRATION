"""Local Ollama provider via HTTP REST API (http://localhost:11434)."""

import json
import re
from typing import Any, Dict, List, Optional
import httpx

from app.llm.base_provider import BaseProvider


def _extract_json_block(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    return json.loads(cleaned)


class OllamaProvider(BaseProvider):
    provider_name = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: Optional[str] = None,
        timeout: int = 45,
    ):
        super().__init__(model=model or "qwen2.5-coder:7b", timeout=timeout)
        self.base_url = (base_url or "http://localhost:11434").rstrip("/")

    def generate_text(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        if system_prompt:
            payload["system"] = system_prompt
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "")

    def generate_structured(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        schema_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        sys_msg = (system_prompt or "") + "\nReturn ONLY valid JSON."
        if schema_hint:
            sys_msg += f"\nSchema:\n{schema_hint}"
        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "system": sys_msg.strip(),
            "format": "json",
            "stream": False,
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            raw = resp.json().get("response", "{}")
            return _extract_json_block(raw)

    def list_local_models(self) -> List[str]:
        with httpx.Client(timeout=5) as client:
            resp = client.get(f"{self.base_url}/api/tags")
            resp.raise_for_status()
            models = resp.json().get("models", [])
            return [m.get("name", "") for m in models if m.get("name")]

    def test_connection(self) -> Dict[str, Any]:
        try:
            models = self.list_local_models()
            return {
                "provider": self.provider_name,
                "connected": True,
                "model": self.model,
                "available_models": models,
                "message": f"Connected to Ollama ({len(models)} local models found).",
            }
        except Exception as exc:
            return {
                "provider": self.provider_name,
                "connected": False,
                "model": self.model,
                "available_models": [],
                "message": f"Ollama unreachable at {self.base_url}: {exc}",
            }
