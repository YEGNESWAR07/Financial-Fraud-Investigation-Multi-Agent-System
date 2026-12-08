"""
LLM Provider abstraction layer.

Design decisions:
- BaseProvider defines the interface that every provider must implement.
- get_provider() is the single factory function agents call.
- Agents never import Ollama (or any future provider) directly.
- Future providers (GroqProvider, GeminiProvider, RouterProvider) inherit BaseProvider.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from app.utils.config import LLM_PROVIDER


class BaseProvider(ABC):
    """Abstract base class for all LLM providers."""

    @abstractmethod
    def invoke(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """Send a prompt to the model and return the text response."""
        ...

    def invoke_json(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> dict:
        """Default JSON invocation: call invoke() and parse a JSON object."""
        import json

        raw = self.invoke(prompt, system_prompt=system_prompt, **kwargs)
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```json")[-1].split("```")[0].strip()
        return json.loads(cleaned)

    @abstractmethod
    def get_model_name(self) -> str:
        """Return the name of the active model."""
        ...


# Provider registry - maps provider name -> class
_PROVIDERS: dict[str, type[BaseProvider]] = {}


def register_provider(name: str):
    """Decorator to register a provider class."""
    def decorator(cls: type[BaseProvider]):
        _PROVIDERS[name] = cls
        return cls
    return decorator


def get_provider(provider_name: str | None = None, **kwargs) -> BaseProvider:
    """
    Factory that returns a configured provider instance.

    Callers omit the name and rely on LLM_PROVIDER; Ollama remains the default.
    Currently only "ollama" is implemented. Future options:
      - "groq"
      - "gemini"
      - "router"  (multi-model routing)
    """
    name = provider_name or LLM_PROVIDER
    if name not in _PROVIDERS:
        raise ValueError(
            f"Unknown provider '{name}'. "
            f"Available: {list(_PROVIDERS.keys())}"
        )
    return _PROVIDERS[name](**kwargs)
