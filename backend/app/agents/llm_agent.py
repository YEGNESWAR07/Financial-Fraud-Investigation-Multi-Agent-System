"""
Shared LLM invocation helper for agent nodes.

Every model call goes through the provider abstraction. Outputs are normalized
and validated against Pydantic schemas before any node stores or displays them.
"""

from __future__ import annotations

import json
import types
from typing import Any, Literal, Type, Union, get_args, get_origin

from pydantic import BaseModel

from app.llm import OllamaProvider  # noqa: F401 - registers provider
from app.llm.provider import get_provider
from app.prompts.agent_prompts import SYSTEM_PROMPTS
from app.utils import config
from app.utils.config import LLM_MAX_ATTEMPTS
from app.utils.helpers import get_logger

logger = get_logger(__name__)

# Only the two genuinely model-capable nodes have token budgets. Factual
# extraction, verification, and summarization stay deterministic.
MODEL_TOKEN_BUDGETS = {
    "pattern_analysis": 110,
    "narrative": 200,
}


def llm_enabled_for(task: str) -> bool:
    """Return whether the configured execution mode permits a model call."""
    mode = config.LLM_MODE
    if mode == "full":
        return task in MODEL_TOKEN_BUDGETS
    if mode == "hybrid":
        return task == "narrative"
    return False


class ModelFailure(RuntimeError):
    """Raised when an LLM call or schema validation fails."""


def _as_text(value: Any) -> str:
    """Coerce a model value into the plain string expected by a schema field."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("statement", "text", "value", "summary", "narrative_text"):
            if isinstance(value.get(key), str):
                return value[key]
    if value is None:
        return ""
    try:
        return json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(value)


def _coerce_value(value: Any, annotation: Any) -> Any:
    """Adapt common model output drift (dict-for-string, str-for-list, case)."""
    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin in (Union, types.UnionType):
        choices = [item for item in args if item is not type(None)]
        return _coerce_value(value, choices[0]) if choices else value

    if origin is list:
        item_type = args[0] if args else Any
        if isinstance(value, list):
            return [_coerce_value(item, item_type) for item in value]
        if isinstance(value, str):
            return [value]
        return []

    if annotation is str:
        return _as_text(value)

    if origin is Literal:
        text = _as_text(value)
        if args and text.upper() in args:
            return text.upper()
        return text

    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        if not isinstance(value, dict):
            return {}
        result: dict[str, Any] = {}
        for name, field in annotation.model_fields.items():
            if name in value:
                result[name] = _coerce_value(value[name], field.annotation)
            elif field.alias and field.alias in value:
                result[field.alias] = _coerce_value(value[field.alias], field.annotation)
        return result

    return value


def _normalize_payload(raw: Any, schema: Type[BaseModel]) -> Any:
    """Coerce the model payload to the shape the schema expects."""
    if not isinstance(raw, dict):
        return raw
    payload: dict[str, Any] = {}
    for name, field in schema.model_fields.items():
        if name in raw:
            payload[name] = _coerce_value(raw[name], field.annotation)
        elif field.alias and field.alias in raw:
            payload[field.alias] = _coerce_value(raw[field.alias], field.annotation)
    return payload


def call_llm_json(task: str, prompt: str, schema: Type[BaseModel]) -> dict:
    """Invoke the configured provider and validate a JSON response.

    A single bounded retry with temperature 0 is used for the rare case where
    the first response is unusable; ordinary truncation is repaired by the
    provider's JSON parser, so retries do not add latency in the common path.
    """
    if task not in MODEL_TOKEN_BUDGETS or task not in SYSTEM_PROMPTS:
        raise ValueError(f"Unsupported prompt task: {task}")

    last_error: Exception | None = None
    for attempt in range(1, max(1, LLM_MAX_ATTEMPTS) + 1):
        options: dict[str, Any] = {"num_predict": MODEL_TOKEN_BUDGETS[task]}
        if attempt > 1:
            options.update(
                {"temperature": 0, "num_predict": MODEL_TOKEN_BUDGETS[task] + 120}
            )
        try:
            provider = get_provider(config.LLM_PROVIDER)
            raw = provider.invoke_json(
                prompt,
                system_prompt=SYSTEM_PROMPTS[task],
                **options,
            )
            validated = schema.model_validate(_normalize_payload(raw, schema))
            return validated.model_dump()
        except Exception as exc:
            last_error = exc
            logger.warning(
                "LLM %s attempt %d/%d failed: %s", task, attempt, LLM_MAX_ATTEMPTS, exc
            )

    logger.error("Model call/validation failed for %s", task, exc_info=last_error)
    # Deliberately terse: raw JSON decoder messages must never reach the UI.
    raise ModelFailure(f"{task}: model output could not be validated") from last_error
