"""Google Gemini provider using google-genai SDK."""

import json
import re
from typing import Any, Dict, Optional

from app.llm.base_provider import BaseProvider


def _extract_json_block(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    return json.loads(cleaned)


class GeminiProvider(BaseProvider):
    provider_name = "gemini"

    def __init__(self, api_key: str, model: Optional[str] = None, timeout: int = 30):
        super().__init__(model=model or "gemini-3.8-flash", timeout=timeout)
        self.api_key = api_key.strip() if api_key else ""

    def _client(self):
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not configured.")
        from google import genai
        return genai.Client(api_key=self.api_key)

    def generate_text(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        client = self._client()
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        response = client.models.generate_content(
            model=self.model,
            contents=full_prompt,
        )
        return response.text or ""

    def generate_structured(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        schema_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        sys_msg = (system_prompt or "") + "\nReturn ONLY valid JSON."
        if schema_hint:
            sys_msg += f"\nExpected JSON schema:\n{schema_hint}"
        text = self.generate_text(prompt, system_prompt=sys_msg.strip())
        return _extract_json_block(text)

    def test_connection(self) -> Dict[str, Any]:
        if not self.api_key:
            return {
                "provider": self.provider_name,
                "connected": False,
                "model": self.model,
                "message": "GEMINI_API_KEY is not set.",
            }
        try:
            client = self._client()
            response = client.models.generate_content(
                model=self.model,
                contents="Reply with OK",
            )
            ok = bool(getattr(response, "text", None))
            return {
                "provider": self.provider_name,
                "connected": ok,
                "model": self.model,
                "message": "Connected to Gemini API." if ok else "Empty response from Gemini.",
            }
        except Exception as exc:
            return {
                "provider": self.provider_name,
                "connected": False,
                "model": self.model,
                "message": f"Gemini connection failed: {exc}",
            }
