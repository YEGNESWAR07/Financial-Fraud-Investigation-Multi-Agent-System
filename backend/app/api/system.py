"""System diagnostic routes: configuration and local LLM (Ollama/Qwen) health."""

from __future__ import annotations

import time

import requests
from fastapi import APIRouter

from app.llm.provider import get_provider
from app.utils import config
from app.utils.config import OLLAMA_BASE_URL
from app.utils.helpers import get_logger

router = APIRouter(prefix="/system", tags=["System"])
logger = get_logger(__name__)


def _provider_name() -> str:
    """Return the configured provider name for diagnostics and calls."""
    return config.LLM_PROVIDER


def _provider_label(provider_name: str) -> str:
    return "Ollama" if provider_name == "ollama" else provider_name


def _model_matches(name: str, configured: str) -> bool:
    """True only for the configured model, not for other installed models."""
    if name == configured:
        return True
    # A tag-less configuration may match any tag of that model; an explicit
    # tag (e.g. qwen2.5:7b) must match exactly.
    return ":" not in configured and name.split(":")[0] == configured


@router.get("/llm-status")
def llm_status(probe: bool = False):
    """
    Report whether the configured Ollama model is reachable and installed.

    With ``?probe=true`` a tiny generation request is also sent to the model so
    callers can distinguish "installed" from "actually able to answer".
    This endpoint never changes investigation state.
    """
    provider_name = _provider_name()
    provider_label = _provider_label(provider_name)
    provider = get_provider(provider_name)
    base_url = getattr(provider, "base_url", OLLAMA_BASE_URL)
    model = provider.get_model_name()

    available_models: list[str] = []
    reachable = False
    error = None

    try:
        response = requests.get(f"{base_url}/api/tags", timeout=5)
        response.raise_for_status()
        reachable = True
        installed_models = [
            entry.get("name", "")
            for entry in response.json().get("models", [])
            if isinstance(entry, dict) and entry.get("name")
        ]
    except requests.exceptions.RequestException as exc:
        logger.warning("%s status request failed: %s", provider_label, exc)
        installed_models = []
        error = f"{provider_label} could not be reached. Check that the local service is running."

    model_installed = any(_model_matches(name, model) for name in installed_models)
    # Only the model this system actually uses is reported to the UI. Other
    # models present on the machine are deliberately hidden.
    available_models = [name for name in installed_models if _model_matches(name, model)]

    probe_response = None
    probe_latency_ms = None
    probe_ok = None
    if probe and reachable and model_installed:
        # A short-lived provider keeps the diagnostic bounded; normal agents keep
        # the configured (longer) LLM_TIMEOUT for real investigations.
        probe_provider = get_provider(provider_name, timeout=90)
        started = time.perf_counter()
        try:
            probe_response = probe_provider.invoke("Reply with exactly OK.", num_predict=4)
            probe_ok = bool(probe_response and probe_response.strip())
            if not probe_ok:
                error = "The model answered with an empty response."
        except Exception as exc:  # provider raises plain RuntimeError/ConnectionError/TimeoutError
            logger.warning("Local model probe failed: %s", exc)
            probe_ok = False
            error = "The local model did not complete the diagnostic request."
        finally:
            probe_latency_ms = round((time.perf_counter() - started) * 1000)

    if not reachable:
        status = "offline"
        hint = "'ollama serve'" if provider_name == "ollama" else "the provider service"
        message = f"{provider_label} is not reachable at {base_url}. Start it with {hint}."
    elif not model_installed:
        status = "model_missing"
        if provider_name == "ollama":
            message = f"Ollama is running but '{model}' is not installed. Run 'ollama pull {model}'."
        else:
            message = f"{provider_label} is running but '{model}' is not installed."
    elif probe_ok is False:
        status = "probe_failed"
        message = f"'{model}' is installed but the live generation test failed."
    else:
        status = "ready"
        message = (
            f"'{model}' is installed and responded to a live generation test."
            if probe_ok
            else f"'{model}' is installed and {provider_label} is reachable."
        )

    return {
        "status": status,
        "message": message,
        "provider": provider_name,
        "model": model,
        "base_url": base_url,
        "ollama_reachable": reachable,
        "model_installed": model_installed,
        "available_models": available_models,
        "probe_requested": probe,
        "probe_ok": probe_ok,
        "probe_response": probe_response,
        "probe_latency_ms": probe_latency_ms,
        "error": error,
    }
