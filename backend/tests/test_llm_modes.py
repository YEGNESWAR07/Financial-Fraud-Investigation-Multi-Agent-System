"""Tests for explicit LLM execution modes and grounded pattern analysis."""

from __future__ import annotations

from app.agents import pattern_analysis
from app.llm.ollama_provider import OllamaProvider
from app.utils import config
from app.utils.config import LLM_MODEL

CHUNK_ID = "chunk-policy-001"


def _state() -> dict:
    return {
        "case_number": "CASE-MODE-TEST",
        "alert_data": {"alert_type": "Structuring"},
        "transaction_analysis": {
            "summary": "Recorded deposits were reviewed from supplied case data."
        },
        "retrieved_evidence": [{
            "chunk_id": CHUNK_ID,
            "source_document": "policy.pdf",
            "page_number": 2,
            "score": 0.9,
            "content": "Repeated deposits below reporting thresholds may be a red flag.",
        }],
        "findings": [],
    }


def _payload() -> dict:
    return {
        "summary": "The recorded deposit pattern is compared with policy guidance.",
        "findings": [{
            "finding_type": "INDICATOR",
            "statement": (
                "Repeated deposits may be consistent with the supplied policy indicator."
            ),
            "evidence_refs": [CHUNK_ID],
            "confidence": "MEDIUM",
            "notes": "Intent is not established.",
        }],
    }


def test_full_mode_uses_grounded_model_pattern(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "full")

    def invoke_json(self, prompt, system_prompt=None, **kwargs):
        assert f"Allowed evidence ids: {CHUNK_ID}" in prompt
        return _payload()

    monkeypatch.setattr(OllamaProvider, "invoke_json", invoke_json)
    result = pattern_analysis.pattern_analysis_node(_state())
    execution = result["node_executions"][-1]

    assert execution["validation_result"] == "SCHEMA_VALID"
    assert execution["model_used"] == LLM_MODEL
    assert result["findings"][0]["evidence_refs"] == [CHUNK_ID]
    assert result["pattern_analysis"]["summary"] == _payload()["summary"]


def test_deterministic_mode_never_calls_the_provider(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "deterministic")

    def forbidden(*args, **kwargs):
        raise AssertionError("deterministic mode must not call the provider")

    monkeypatch.setattr(OllamaProvider, "invoke_json", forbidden)
    result = pattern_analysis.pattern_analysis_node(_state())
    execution = result["node_executions"][-1]

    assert execution["validation_result"] == "DETERMINISTIC"
    assert execution["model_used"] == "deterministic"
    assert result["findings"][0]["evidence_refs"] == [CHUNK_ID]


def test_ungrounded_pattern_output_falls_back(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "full")
    payload = _payload()
    payload["findings"][0]["evidence_refs"] = ["chunk-invented"]
    monkeypatch.setattr(
        OllamaProvider, "invoke_json", lambda self, *args, **kwargs: payload
    )

    result = pattern_analysis.pattern_analysis_node(_state())
    execution = result["node_executions"][-1]

    assert execution["validation_result"] == "DETERMINISTIC"
    assert execution["model_used"] == "deterministic"
    assert result["pattern_analysis"]["summary"] != payload["summary"]
