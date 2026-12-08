"""
Ollama LLM provider - local, CPU-friendly implementation.

Agents call `invoke_json()` for schema-validated structured output. Model text is
parsed defensively: truncated JSON (a common failure with short `num_predict`
caps) is repaired instead of failing the whole investigation node.
"""

from __future__ import annotations

import json
from typing import Any, Optional

import requests

from app.llm.provider import BaseProvider, register_provider
from app.utils.config import (
    OLLAMA_BASE_URL,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_TIMEOUT,
    LLM_NUM_CTX,
    LLM_NUM_THREADS,
    LLM_KEEP_ALIVE,
)
from app.utils.helpers import get_logger

logger = get_logger(__name__)


def _json_text(raw: str) -> str:
    """Extract the JSON object from fences or surrounding model commentary."""
    text = (raw or "").strip()
    if text.startswith("```"):
        for block in text.split("```"):
            candidate = block.strip()
            if candidate.lower().startswith("json"):
                candidate = candidate[4:].strip()
            if candidate.startswith("{"):
                return candidate
    if not text.startswith("{"):
        start = text.find("{")
        if start == -1:
            raise ValueError("Model response did not contain a JSON object")
        text = text[start:]
    return text


def _close_json(candidate: str) -> dict[str, Any] | None:
    """Close a truncated JSON object by terminating strings and containers."""
    stack: list[str] = []
    in_string = False
    escaped = False
    for ch in candidate:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if not stack or stack[-1] != ch:
                return None
            stack.pop()

    fixed = candidate
    if in_string:
        trailing_slashes = len(fixed) - len(fixed.rstrip("\\"))
        if trailing_slashes % 2:
            fixed += "\\"
        fixed += '"'
    fixed = fixed.rstrip()
    while fixed.endswith(":") or fixed.endswith(","):
        fixed = fixed[:-1].rstrip()
    fixed += "".join(reversed(stack))
    try:
        parsed = json.loads(fixed)
        return parsed if isinstance(parsed, dict) else None
    except ValueError:
        return None


def parse_json_response(raw: str) -> dict[str, Any]:
    """Parse model text into a dict, repairing minor truncation/format drift."""
    text = _json_text(raw)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except ValueError:
        pass

    try:
        parsed, _ = json.JSONDecoder().raw_decode(text)
        if isinstance(parsed, dict):
            return parsed
    except ValueError:
        pass

    # Try dropping trailing partial fields, most plausible cut first.
    for cut in range(len(text), max(0, len(text) - 600), -1):
        repaired = _close_json(text[:cut])
        if repaired is not None:
            logger.warning("Repaired truncated JSON from model output (%d chars)", len(text))
            return repaired

    raise ValueError(f"Could not parse JSON from model output: {text[:200]!r}")


@register_provider("ollama")
class OllamaProvider(BaseProvider):
    """LLM provider backed by a local Ollama instance."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        timeout: Optional[int] = None,
        num_ctx: Optional[int] = None,
        num_threads: Optional[int] = None,
        keep_alive: Optional[str] = None,
    ):
        self.base_url = (base_url or OLLAMA_BASE_URL).rstrip("/")
        self.model = model or LLM_MODEL
        self.temperature = temperature if temperature is not None else LLM_TEMPERATURE
        self.timeout = timeout or LLM_TIMEOUT
        self.num_ctx = num_ctx or LLM_NUM_CTX
        self.num_threads = num_threads or LLM_NUM_THREADS
        self.keep_alive = keep_alive or LLM_KEEP_ALIVE

    def _payload(self, prompt: str, system_prompt: Optional[str], options: dict[str, Any],
                 json_mode: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": self.temperature,
                "num_ctx": self.num_ctx,
                "num_threads": self.num_threads,
                **options,
            },
        }
        if system_prompt:
            payload["system"] = system_prompt
        if json_mode:
            payload["format"] = "json"
        return payload

    def _post(self, payload: dict[str, Any]) -> str:
        url = f"{self.base_url}/api/generate"
        logger.info("Ollama request -> model=%s, prompt_len=%d", self.model, len(payload["prompt"]))
        try:
            response = requests.post(url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            result = response.json().get("response", "").strip()
            logger.info("Ollama response received, length=%d", len(result))
            return result
        except requests.exceptions.ConnectionError as exc:
            message = (
                f"Cannot connect to Ollama at {self.base_url}. "
                "Ensure Ollama is running: 'ollama serve'"
            )
            logger.error(message)
            raise ConnectionError(message) from exc
        except requests.exceptions.Timeout as exc:
            raise TimeoutError(
                f"Ollama request timed out after {self.timeout}s. "
                "The first load of a local 7B model can be slow; retry once."
            ) from exc
        except requests.exceptions.HTTPError as exc:
            raise RuntimeError(
                f"Ollama HTTP error: {exc.response.status_code} - {exc.response.text}"
            ) from exc

    def invoke(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """Call Ollama and return the full response text."""
        return self._post(self._payload(prompt, system_prompt, kwargs, json_mode=False))

    def invoke_json(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> dict:
        """Call Ollama in JSON mode and return a parsed object."""
        raw = self._post(self._payload(prompt, system_prompt, kwargs, json_mode=True))
        return parse_json_response(raw)

    def get_model_name(self) -> str:
        return self.model
