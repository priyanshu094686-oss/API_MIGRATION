"""Groq provider using groq SDK."""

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


class GroqProvider(BaseProvider):
    provider_name = "groq"

    def __init__(self, api_key: str, model: Optional[str] = None, timeout: int = 30):
        super().__init__(model=model or "llama-3.3-70b-versatile", timeout=timeout)
        self.api_key = api_key.strip() if api_key else ""

    def _client(self):
        if not self.api_key:
            raise ValueError("GROQ_API_KEY is not configured.")
        from groq import Groq
        return Groq(api_key=self.api_key, timeout=self.timeout)

    def generate_text(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        client = self._client()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        completion = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.1,
        )
        return completion.choices[0].message.content or ""

    def generate_structured(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        schema_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        sys_msg = (system_prompt or "") + "\nRespond with valid JSON only."
        if schema_hint:
            sys_msg += f"\nSchema:\n{schema_hint}"
        text = self.generate_text(prompt, system_prompt=sys_msg.strip())
        return _extract_json_block(text)

    def test_connection(self) -> Dict[str, Any]:
        if not self.api_key:
            return {
                "provider": self.provider_name,
                "connected": False,
                "model": self.model,
                "message": "GROQ_API_KEY is not set.",
            }
        try:
            client = self._client()
            completion = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "Reply with OK"}],
                max_tokens=10,
            )
            ok = bool(completion.choices and completion.choices[0].message.content)
            return {
                "provider": self.provider_name,
                "connected": ok,
                "model": self.model,
                "message": "Connected to Groq API." if ok else "Empty response from Groq.",
            }
        except Exception as exc:
            return {
                "provider": self.provider_name,
                "connected": False,
                "model": self.model,
                "message": f"Groq connection failed: {exc}",
            }
