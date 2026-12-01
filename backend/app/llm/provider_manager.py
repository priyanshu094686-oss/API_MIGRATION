"""Provider manager for selecting, testing, and falling back across AI providers."""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import SettingsRecord
from app.llm.base_provider import BaseProvider
from app.llm.gemini_provider import GeminiProvider
from app.llm.groq_provider import GroqProvider
from app.llm.ollama_provider import OllamaProvider


class ProviderManager:
    """Manages provider configuration without ever exposing API keys to the frontend."""

    def __init__(self, db: Optional[Session] = None):
        self.settings = get_settings()
        self.db = db

    def _get_runtime_config(self) -> Dict[str, Any]:
        cfg: Dict[str, Any] = {
            "default_provider": self.settings.DEFAULT_AI_PROVIDER,
            "gemini_model": "gemini-2.0-flash",
            "groq_model": "llama-3.3-70b-versatile",
            "ollama_model": self.settings.OLLAMA_MODEL,
            "ollama_base_url": self.settings.OLLAMA_BASE_URL,
            "gemini_api_key": self.settings.GEMINI_API_KEY,
            "groq_api_key": self.settings.GROQ_API_KEY,
            "max_migration_retries": self.settings.MAX_MIGRATION_RETRIES,
        }
        if self.db is not None:
            record = self.db.query(SettingsRecord).filter(SettingsRecord.key == "ai_config").first()
            if record and isinstance(record.value_json, dict):
                for k, v in record.value_json.items():
                    if v not in (None, ""):
                        cfg[k] = v
        return cfg

    def get_provider(
        self,
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Optional[BaseProvider]:
        cfg = self._get_runtime_config()
        name = (provider_name or cfg.get("default_provider") or "deterministic").lower()

        if name == "deterministic":
            return None
        if name == "gemini":
            key = cfg.get("gemini_api_key", "")
            if not key:
                return None
            return GeminiProvider(api_key=key, model=model or cfg.get("gemini_model"))
        if name == "groq":
            key = cfg.get("groq_api_key", "")
            if not key:
                return None
            return GroqProvider(api_key=key, model=model or cfg.get("groq_model"))
        if name == "ollama":
            return OllamaProvider(
                base_url=cfg.get("ollama_base_url", "http://localhost:11434"),
                model=model or cfg.get("ollama_model"),
            )
        return None

    def get_public_provider_status(self) -> Dict[str, Any]:
        """Return provider statuses without leaking any API keys."""
        cfg = self._get_runtime_config()
        ollama_probe = OllamaProvider(
            base_url=cfg["ollama_base_url"],
            model=cfg["ollama_model"],
        ).test_connection()

        providers: List[Dict[str, Any]] = [
            {
                "id": "deterministic",
                "name": "Deterministic Rule Engine (Offline)",
                "configured": True,
                "connected": True,
                "model": "libcst-ast-v1",
                "requires_key": False,
                "message": "Built-in AST & LibCST rule engine (always available).",
            },
            {
                "id": "gemini",
                "name": "Google Gemini",
                "configured": bool(cfg["gemini_api_key"]),
                "connected": False,
                "model": cfg["gemini_model"],
                "requires_key": True,
                "message": "API key configured (click Test to verify)" if cfg["gemini_api_key"] else "GEMINI_API_KEY not set",
            },
            {
                "id": "groq",
                "name": "Groq Cloud",
                "configured": bool(cfg["groq_api_key"]),
                "connected": False,
                "model": cfg["groq_model"],
                "requires_key": True,
                "message": "API key configured (click Test to verify)" if cfg["groq_api_key"] else "GROQ_API_KEY not set",
            },
            {
                "id": "ollama",
                "name": "Ollama (Local)",
                "configured": True,
                "connected": ollama_probe["connected"],
                "model": cfg["ollama_model"],
                "base_url": cfg["ollama_base_url"],
                "available_models": ollama_probe.get("available_models", []),
                "requires_key": False,
                "message": ollama_probe["message"],
            },
        ]
        return {
            "default_provider": cfg["default_provider"],
            "max_migration_retries": cfg["max_migration_retries"],
            "providers": providers,
        }

    def test_provider(
        self,
        provider_name: str,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        cfg = self._get_runtime_config()
        name = provider_name.lower()
        if name == "deterministic":
            return {
                "provider": "deterministic",
                "connected": True,
                "model": "libcst-ast-v1",
                "message": "Deterministic AST/LibCST engine is ready.",
            }
        if name == "gemini":
            return GeminiProvider(
                api_key=api_key or cfg["gemini_api_key"],
                model=model or cfg["gemini_model"],
            ).test_connection()
        if name == "groq":
            return GroqProvider(
                api_key=api_key or cfg["groq_api_key"],
                model=model or cfg["groq_model"],
            ).test_connection()
        if name == "ollama":
            return OllamaProvider(
                base_url=base_url or cfg["ollama_base_url"],
                model=model or cfg["ollama_model"],
            ).test_connection()
        return {
            "provider": name,
            "connected": False,
            "message": f"Unknown provider: {provider_name}",
        }
