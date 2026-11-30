"""Abstract base class for all LLM providers."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class BaseProvider(ABC):
    """Unified interface for Gemini, Groq, and Ollama providers."""

    provider_name: str = "base"

    def __init__(self, model: Optional[str] = None, timeout: int = 30):
        self.model = model
        self.timeout = timeout

    @abstractmethod
    def generate_text(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Generate a plain text completion."""

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        schema_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a JSON-structured response."""

    @abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        """Verify real connectivity to the provider without fabricating success."""
