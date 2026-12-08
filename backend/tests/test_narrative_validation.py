"""Tests for optional, evidence-grounded model narratives."""

from __future__ import annotations

import pytest

from app.agents import narrative
from app.agents.deterministic import verified_reference_ids
from app.llm.ollama_provider import OllamaProvider
from app.utils.config import LLM_MODEL

VERIFIED_STATEMENT = "Transaction TXN-1 records a cash deposit of 500 USD."


def _state() -> dict:
    return {
        "case_number": "CASE-TEST",
        "alert_data": {"alert_type": "Structuring"},
        "findings": [
            {
                "finding_id": "FND-11111111",
                "finding_type": "FACT",
                "statement": VERIFIED_STATEMENT,
                "evidence_refs": ["TXN-1"],
                "verification_status": "VERIFIED",
                "verification_notes": "Direct support identified.",
            },
            {
                "finding_id": "FND-22222222",
                "finding_type": "HYPOTHESIS",
                "statement": "The source of funds remains unknown.",
                "evidence_refs": [],
                "verification_status": "NOT_EVIDENCED",
                "verification_notes": "No support.",
            },
        ],
        "citations": [{
            "chunk_id": "chunk-policy-001",
            "source_document": "policy.pdf",
            "page_number": 2,
            "score": 0.9,
            "citation": "policy.pdf (p. 2, chunk chunk-policy-001)",
            "content": "Approved policy passage.",
        }],
        "retrieved_evidence": [{
            "chunk_id": "chunk-policy-001",
            "source_document": "policy.pdf",
            "page_number": 2,
            "score": 0.9,
            "content": "Approved policy passage.",
        }],
        "analyst_decision": {
            "decision": "REJECT",
            "analyst_id": "analyst_01",
            "decided_at": "2026-11-26T10:00:00+00:00",
            "rationale": "Evidence remains incomplete.",
        },
        "verification_results": [],
    }


def _model_payload(facts: list[str], indicators: list[str] | None = None) -> dict:
    return {
        "narrative_text": (
            "This model-written report restates only the verified transaction "
            "fact and the approved policy guidance supplied to the workflow."
        ),
        "facts": facts,
        "indicators": indicators or [],
        "hypotheses": [],
        "analyst_decision_summary": "REJECT by analyst_01: evidence remains incomplete.",
    }


def _fake_provider(monkeypatch, payload: dict) -> None:
    def invoke_json(self, prompt, system_prompt=None, **kwargs):
        assert "Allowed ids:" in prompt
        return payload

    monkeypatch.setattr(OllamaProvider, "invoke_json", invoke_json)


def _execution(result: dict) -> dict:
    return result["node_executions"][-1]


def test_verified_reference_ids_exclude_unverified_findings():
    allowed = verified_reference_ids(_state())

    assert "FND-11111111" in allowed
    assert "chunk-policy-001" in allowed
    assert "FND-22222222" not in allowed


def test_grounded_model_narrative_is_accepted(monkeypatch):
    state = _state()
    payload = _model_payload(
        ["FND-11111111 records a cash deposit of 500 USD."],
        ["chunk-policy-001 describes cash deposit red flags."],
    )
    monkeypatch.setattr(narrative, "llm_enabled_for", lambda task: True)
    _fake_provider(monkeypatch, payload)

    result = narrative.narrative_node(state)

    assert _execution(result)["validation_result"] == "SCHEMA_VALID"
    assert _execution(result)["model_used"] == LLM_MODEL
    assert result["final_report"]["narrative_text"] == payload["narrative_text"]
    assert result["final_report"]["facts"] == payload["facts"]
    assert result["final_report"]["indicators"] == payload["indicators"]
    assert result["final_report"]["citations"] == state["citations"]


def test_ungrounded_model_claims_fall_back_to_deterministic_report(monkeypatch):
    state = _state()
    payload = _model_payload(["The model invented an unsupported transaction fact."])
    monkeypatch.setattr(narrative, "llm_enabled_for", lambda task: True)
    _fake_provider(monkeypatch, payload)

    result = narrative.narrative_node(state)

    assert _execution(result)["validation_result"] == "DETERMINISTIC"
    assert _execution(result)["model_used"] == "deterministic"
    assert result["final_report"]["narrative_text"] != payload["narrative_text"]
    assert VERIFIED_STATEMENT in result["final_report"]["facts"]


def test_unknown_identifier_is_rejected(monkeypatch):
    state = _state()
    payload = _model_payload(["FND-99999999 cites a finding that does not exist."])
    monkeypatch.setattr(narrative, "llm_enabled_for", lambda task: True)
    _fake_provider(monkeypatch, payload)

    result = narrative.narrative_node(state)

    assert _execution(result)["validation_result"] == "DETERMINISTIC"
    assert "FND-99999999" not in result["final_report"]["narrative_text"]
    assert result["final_report"]["facts"] == [VERIFIED_STATEMENT]


def test_narrative_model_disabled_by_default(monkeypatch):
    state = _state()
    payload = _model_payload(["FND-11111111 records a cash deposit of 500 USD."])
    monkeypatch.setattr(narrative, "llm_enabled_for", lambda task: False)
    _fake_provider(monkeypatch, payload)

    result = narrative.narrative_node(state)

    assert _execution(result)["validation_result"] == "DETERMINISTIC"
    assert result["final_report"]["narrative_text"] != payload["narrative_text"]


def test_partial_ungrounded_claims_reject_whole_model_report(monkeypatch):
    state = _state()
    payload = _model_payload([
        "FND-11111111 records a cash deposit of 500 USD.",
        "A second claim has no verified identifier.",
    ])
    monkeypatch.setattr(narrative, "llm_enabled_for", lambda task: True)
    _fake_provider(monkeypatch, payload)

    result = narrative.narrative_node(state)

    assert _execution(result)["validation_result"] == "DETERMINISTIC"
    assert result["final_report"]["facts"] == [VERIFIED_STATEMENT]
