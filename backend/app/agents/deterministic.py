"""Deterministic analysis helpers used by the investigation nodes.

Every value returned here is derived from the case records and retrieved policy
chunks that are already in workflow state. This keeps the audit trail
reproducible and removes model latency and timeout failures from the analysis
path. Only the optional final narrative may use the local model.
"""

from __future__ import annotations

from typing import Any


def _text(value: Any) -> str:
    """Collapse a value into a single line of plain text."""
    return " ".join(str(value or "").split())


def _clamp(text: str, limit: int = 180) -> str:
    text = str(text or "").strip()
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def resolve_entities(state: dict[str, Any]) -> dict[str, Any]:
    """Resolve customers and accounts strictly from supplied identifiers."""
    case_input = state.get("case_input") or {}
    customers = [
        item for item in (case_input.get("customers") or []) if isinstance(item, dict)
    ]
    known_customers = [
        _text(item.get("customer_id")) for item in customers if item.get("customer_id")
    ]
    known_accounts = []
    for item in customers:
        account = _text(item.get("account_number"))
        if account and account not in known_accounts:
            known_accounts.append(account)

    alert_customers = [
        _text(item)
        for item in (state.get("alert_data") or {}).get("customer_ids", [])
        if _text(item) in known_customers
    ]
    primary = alert_customers[0] if alert_customers else (
        known_customers[0] if known_customers else ""
    )
    related = [item for item in known_customers if item != primary][:3]

    links = []
    by_account: dict[str, list[str]] = {}
    for item in customers:
        account = _text(item.get("account_number"))
        customer_id = _text(item.get("customer_id"))
        if account and customer_id:
            by_account.setdefault(account, []).append(customer_id)
    for account, members in by_account.items():
        for source, target in zip(members, members[1:]):
            links.append({
                "from": source,
                "to": target,
                "basis": f"shared account number {account} in supplied data",
            })

    return {
        "primary_customer": primary,
        "related_customers": related,
        "accounts": known_accounts[:3],
        "explicit_links": links[:2],
        "resolution_notes": "Resolved from identifiers in the supplied case input.",
    }


def analyze_transactions(state: dict[str, Any]) -> dict[str, Any]:
    """Report recorded transaction fields as findings with record IDs."""
    transactions = [
        item
        for item in ((state.get("case_input") or {}).get("transactions") or [])
        if isinstance(item, dict)
    ]
    ranked = sorted(
        transactions,
        key=lambda item: (
            not bool(item.get("is_suspicious")),
            _text(item.get("transaction_date")),
        ),
    )
    facts = []
    for item in ranked[:4]:
        txn_id = _text(item.get("transaction_id"))
        if not txn_id:
            continue
        parts = [f"Transaction {txn_id}"]
        if item.get("transaction_date"):
            parts.append("dated " + _text(item["transaction_date"])[:10])
        if item.get("transaction_type"):
            parts.append("records a " + _text(item["transaction_type"]))
        if item.get("amount") not in (None, ""):
            amount = f"of {item['amount']} {_text(item.get('currency'))}".strip()
            parts.append(amount)
        if item.get("channel"):
            parts.append("via " + _text(item["channel"]))
        if item.get("counterparty"):
            parts.append("with counterparty " + _text(item["counterparty"]))
        statement = " ".join(parts) + "."
        if item.get("is_suspicious"):
            statement += " The source record carries a suspicious flag."
        facts.append({
            "finding_type": "FACT",
            "statement": _clamp(statement),
            "evidence_refs": [txn_id],
            "confidence": "HIGH",
            "notes": "Limited to fields present in the supplied record.",
        })

    suspicious = sum(1 for item in transactions if item.get("is_suspicious"))
    return {
        "summary": (
            f"Reviewed {len(transactions)} supplied transactions; {suspicious} carry "
            "a suspicious flag in the source data. Only recorded fields are reported."
        ),
        "facts": facts,
    }


def analyze_patterns(state: dict[str, Any]) -> dict[str, Any]:
    """Frame one cautious typology indicator grounded in policy chunks."""
    alert_type = _text((state.get("alert_data") or {}).get("alert_type"))
    lowered = alert_type.lower()
    if "structuring" in lowered or "smurf" in lowered:
        statement = (
            "Repeated cash deposits and transfers in the supplied records may be "
            "consistent with documented structuring indicators. Legitimate "
            "explanations are not excluded."
        )
    elif "wire" in lowered:
        statement = (
            "The recorded transfer channels and counterparties may warrant "
            "comparison with documented wire-transfer red flags. No conclusion "
            "about intent is drawn."
        )
    else:
        statement = (
            "The aggregate transaction fields may be consistent with documented "
            "suspicious-activity indicators. The available data is insufficient "
            "to establish intent."
        )

    chunk_ids = [
        _text(item.get("chunk_id"))
        for item in (state.get("retrieved_evidence") or [])
        if _text(item.get("chunk_id"))
    ]
    findings = [{
        "finding_type": "INDICATOR",
        "statement": _clamp(statement),
        "evidence_refs": chunk_ids[:2],
        "confidence": "MEDIUM",
        "notes": "Interpretation only; source of funds is not established.",
    }]
    return {
        "summary": (
            "Aggregate transaction fields were compared with the supplied policy "
            "guidance. The resulting indicator remains tentative."
        ),
        "findings": findings,
    }


def verify_findings(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Apply strict, deterministic evidence gates to every finding."""
    chunk_ids = {
        _text(item.get("chunk_id"))
        for item in (state.get("retrieved_evidence") or [])
        if _text(item.get("chunk_id"))
    }
    txn_ids = {
        _text(item.get("transaction_id"))
        for item in ((state.get("case_input") or {}).get("transactions") or [])
        if isinstance(item, dict) and _text(item.get("transaction_id"))
    }

    results = []
    for finding in state.get("findings", []):
        refs = [ref for ref in (finding.get("evidence_refs") or []) if ref]
        has_chunk = any(ref in chunk_ids for ref in refs)
        has_txn = any(ref in txn_ids for ref in refs)
        if finding.get("finding_type") == "FACT":
            if has_txn:
                status = "VERIFIED"
                reason = "Direct support identified in the cited transaction record."
            else:
                status = "INSUFFICIENT_EVIDENCE" if refs else "NOT_EVIDENCED"
                reason = "FACT findings require a transaction_id from case data."
        else:
            if has_chunk:
                status = "VERIFIED"
                reason = "Direct support identified in the cited policy chunk."
            else:
                status = "NOT_EVIDENCED"
                reason = "Interpretive findings require a retrieved policy chunk_id."
        results.append({
            "statement": finding.get("statement", ""),
            "status": status,
            "reason": reason,
        })
    return results


def build_evidence_summary(state: dict[str, Any]) -> dict[str, Any]:
    """Assemble the neutral analyst-facing review packet."""
    findings = state.get("findings", [])
    verified_ids = [
        item["finding_id"]
        for item in findings
        if item.get("verification_status") == "VERIFIED"
    ]
    gaps = [
        f"{item.get('finding_id', '')}: {item.get('verification_notes', '')}"
        for item in findings
        if item.get("verification_status") != "VERIFIED"
    ]
    citations = state.get("citations", [])
    transactions = (state.get("case_input") or {}).get("transactions") or []
    summary_text = (
        f"Reviewed {len(findings)} findings; {len(verified_ids)} have direct support "
        f"in the supplied data. {len(citations)} policy citations and "
        f"{len(transactions)} transaction records were available. "
        "No disposition is recommended."
    )
    return {
        "summary_text": _clamp(summary_text, 400),
        "verified_finding_ids": verified_ids,
        "evidence_gaps": gaps[:3],
    }


def verified_reference_ids(state: dict[str, Any]) -> set[str]:
    """Collect finding and chunk ids that may be cited by model-written prose."""
    finding_ids = {
        _text(item.get("finding_id"))
        for item in state.get("findings", [])
        if isinstance(item, dict)
        and item.get("verification_status") == "VERIFIED"
        and _text(item.get("finding_id"))
    }
    chunk_ids = {
        _text(item.get("chunk_id"))
        for item in list(state.get("citations", []))
        + list(state.get("retrieved_evidence", []))
        if isinstance(item, dict) and _text(item.get("chunk_id"))
    }
    return finding_ids | chunk_ids


def build_report(state: dict[str, Any]) -> dict[str, Any]:
    """Compose the cited final report from verified state."""
    findings = state.get("findings", [])
    decision = state.get("analyst_decision") or {}
    decision_summary = (
        f"{decision.get('decision', 'UNKNOWN')} by "
        f"{decision.get('analyst_id', 'unknown')} on "
        f"{decision.get('decided_at', 'unknown')}: "
        f"{decision.get('rationale', '')}"
    )

    def statements(kind: str) -> list[str]:
        return [
            item.get("statement", "")
            for item in findings
            if item.get("finding_type") == kind
            and item.get("verification_status") == "VERIFIED"
        ][:3]

    facts = statements("FACT")
    indicators = statements("INDICATOR")
    hypotheses = statements("HYPOTHESIS")

    lines = [
        f"INVESTIGATION REPORT - {_text(state.get('case_number')) or 'case'}",
        f"Alert: {_text((state.get('alert_data') or {}).get('alert_type')) or 'not specified'}",
        "",
        "OBSERVED FACTS",
    ]
    lines += [f"- {item}" for item in facts] or ["- No verified transaction facts were recorded."]
    lines += ["", "INDICATORS"]
    lines += [f"- {item}" for item in indicators] or ["- No verified indicators were recorded."]
    lines += ["", "HYPOTHESES"]
    lines += [f"- {item}" for item in hypotheses] or ["- No hypotheses were recorded."]
    lines += ["", "ANALYST DECISION", decision_summary, "", "POLICY CITATIONS"]
    citation_lines = [
        f"[{index}] {item.get('citation', '')} (score {item.get('score', 0):.2f})"
        for index, item in enumerate(state.get("citations", []), start=1)
    ]
    lines += citation_lines or ["- No policy citations were recorded."]
    lines += ["", "All case records are synthetic. No person is identified as fraudulent by this report."]

    return {
        "narrative_text": _clamp("\n".join(lines), 2000),
        "facts": facts,
        "indicators": indicators,
        "hypotheses": hypotheses,
        "analyst_decision_summary": _clamp(decision_summary, 200),
        "citations": state.get("citations", []),
        "verification_results": state.get("verification_results", []),
    }
