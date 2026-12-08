"""Tests for provider-output normalization before schema validation."""

import pytest

from app.agents.llm_agent import ModelFailure, call_llm_json, llm_enabled_for
from app.llm import provider as provider_module
from app.llm.ollama_provider import OllamaProvider, parse_json_response
from app.schemas.agent_schemas import NarrativeOutput
from app.utils import config


def test_narrative_object_lists_are_coerced_to_strings(monkeypatch):
    """Models sometimes return finding objects where plain strings are requested."""
    raw = {
        "narrative_text": (
            "The supplied evidence records cash deposits and policy citations. "
            "The analyst decision is recorded separately."
        ),
        "facts": [
            {
                "finding_id": "FND-1",
                "statement": "Fourteen cash deposits were recorded in the case data.",
            }
        ],
        "indicators": [{"statement": "The deposit pattern is consistent with a red flag."}],
        "hypotheses": [{"statement": "The source of funds may require additional review."}],
        "analyst_decision_summary": {
            "decision": "APPROVE",
            "analyst_id": "analyst_01",
            "rationale": "The evidence packet was reviewed.",
        },
    }

    monkeypatch.setattr(OllamaProvider, "invoke_json", lambda self, *args, **kwargs: raw)

    result = call_llm_json("narrative", "prompt", NarrativeOutput)

    assert result["facts"] == ["Fourteen cash deposits were recorded in the case data."]
    assert result["indicators"] == ["The deposit pattern is consistent with a red flag."]
    assert result["hypotheses"] == ["The source of funds may require additional review."]
    assert isinstance(result["analyst_decision_summary"], str)


def test_configured_provider_is_used_by_call_llm_json(monkeypatch):
    """Call sites follow LLM_PROVIDER instead of hardcoding ollama."""
    calls = []

    class FakeProvider:
        def invoke_json(self, prompt, system_prompt=None, **kwargs):
            calls.append((prompt, kwargs))
            return {
                "narrative_text": (
                    "This evidence-grounded summary records the alert facts, "
                    "the reviewed case data, and the analyst disposition."
                ),
                "facts": [],
                "indicators": [],
                "hypotheses": [],
                "analyst_decision_summary": "",
            }

        def get_model_name(self):
            return "fake-model"

    monkeypatch.setitem(provider_module._PROVIDERS, "fake-test", FakeProvider)
    monkeypatch.setattr(config, "LLM_PROVIDER", "fake-test")

    result = call_llm_json("narrative", "prompt", NarrativeOutput)

    assert result["narrative_text"].startswith("This evidence-grounded summary")
    assert len(calls) == 1
    assert calls[0][0] == "prompt"


def test_truncated_json_is_repaired():
    raw = (
        '{"primary_customer": "CUST-001", "related_customers": ["CUST-002"], '
        '"explicit_links": [{"from": "CUST-001", "to": "CUST-002", '
        '"basis": "shared acc'
    )
    parsed = parse_json_response(raw)
    assert parsed["primary_customer"] == "CUST-001"
    assert parsed["explicit_links"][0]["to"] == "CUST-002"


def test_raw_validation_error_is_not_exposed(monkeypatch):
    def fail(self, *args, **kwargs):
        raise ValueError("Unterminated string starting at: line 11 column 23 (char 506)")

    monkeypatch.setattr(OllamaProvider, "invoke_json", fail)
    with pytest.raises(ModelFailure) as excinfo:
        call_llm_json("narrative", "prompt", NarrativeOutput)
    assert "Unterminated string" not in str(excinfo.value)
    assert "char 506" not in str(excinfo.value)


def test_llm_mode_controls_which_nodes_may_call_the_model(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "deterministic")
    assert llm_enabled_for("pattern_analysis") is False
    assert llm_enabled_for("narrative") is False

    monkeypatch.setattr(config, "LLM_MODE", "hybrid")
    assert llm_enabled_for("pattern_analysis") is False
    assert llm_enabled_for("narrative") is True

    monkeypatch.setattr(config, "LLM_MODE", "full")
    assert llm_enabled_for("pattern_analysis") is True
    assert llm_enabled_for("narrative") is True
