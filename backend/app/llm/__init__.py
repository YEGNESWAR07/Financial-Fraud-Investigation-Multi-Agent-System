"""LLM provider package. Importing the package registers the Ollama provider."""

from app.llm.ollama_provider import OllamaProvider  # noqa: F401

__all__ = ["OllamaProvider"]
