"""Case-to-case similarity over already loaded case records.

This uses the same local embedding model as the policy index, but it does not
write a second vector store. The prototype has a small case inventory, so a
fresh comparison over SQLite rows is simpler and always reflects the latest
case data.
"""

from __future__ import annotations

import threading
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.models.models import FraudCase
from app.rag.embedder import embed_texts
from app.utils.config import EMBEDDING_MODEL
from app.utils.helpers import get_logger

logger = get_logger(__name__)

# Embedding a case is the expensive part of similarity search. Cache one
# normalized vector per case revision so repeated investigations and UI polls
# reuse it until the case's updated_at changes.
_embedding_cache: dict[tuple[str, str, str], list[float]] = {}
_cache_lock = threading.RLock()
_MAX_CACHE_ENTRIES = 256


def _values(items, attribute: str) -> set[str]:
    return {
        str(getattr(item, attribute)).strip().lower()
        for item in items
        if getattr(item, attribute, None)
    }


def _normalize(vector: list[float]) -> list[float]:
    magnitude = sum(value * value for value in vector) ** 0.5
    return [value / magnitude for value in vector] if magnitude else list(vector)


def _embedder_name(embed_fn: Callable[[list[str]], list[list[float]]]) -> str:
    """Identify the active embedder so tests and config changes get fresh vectors."""
    module = getattr(embed_fn, "__module__", "")
    name = getattr(embed_fn, "__qualname__", repr(embed_fn))
    return f"{module}.{name}"


def _cache_key(
    case: FraudCase, embed_fn: Callable[[list[str]], list[list[float]]]
) -> tuple[str, str, str]:
    return (
        case.id,
        str(case.updated_at or ""),
        f"{EMBEDDING_MODEL}|{_embedder_name(embed_fn)}",
    )


def _cached_vectors(
    cases: list[FraudCase], embed_fn: Callable[[list[str]], list[list[float]]]
) -> list[list[float]]:
    """Return normalized vectors, embedding only cache misses in one batch."""
    results: list[list[float] | None] = [None] * len(cases)
    missing: list[tuple[int, tuple[str, str, str], FraudCase]] = []

    with _cache_lock:
        for index, case in enumerate(cases):
            key = _cache_key(case, embed_fn)
            cached = _embedding_cache.get(key)
            if cached is not None:
                results[index] = list(cached)
            else:
                missing.append((index, key, case))

    if missing:
        vectors = embed_fn([case_profile_text(case) for _, _, case in missing])
        with _cache_lock:
            for (index, key, _), vector in zip(missing, vectors, strict=True):
                normalized = _normalize(vector)
                results[index] = normalized
                if len(_embedding_cache) >= _MAX_CACHE_ENTRIES:
                    _embedding_cache.clear()
                _embedding_cache[key] = list(normalized)

    return [vector for vector in results if vector is not None]


def case_profile_text(case: FraudCase) -> str:
    """Build the text used to compare one case with the rest of the inventory."""
    parts: list[str] = [case.case_number, case.title, case.description or "", case.priority]

    for alert in case.alerts:
        parts.extend([alert.alert_type, alert.trigger_reason, alert.severity])

    for customer in case.customers:
        parts.extend([
            customer.name,
            customer.risk_rating,
            customer.country or "",
            "PEP" if customer.pep_status else "",
            "SANCTIONS" if customer.sanctions_flag else "",
        ])

    for transaction in case.transactions:
        parts.extend([
            transaction.transaction_type,
            transaction.channel or "",
            transaction.counterparty or "",
            transaction.counterparty_country or "",
            transaction.description or "",
        ])

    for finding in case.agent_findings:
        parts.append(finding.finding_text)

    return " ".join(part for part in parts if part).strip()


def _shared_signals(current: FraudCase, other: FraudCase) -> list[str]:
    signals: list[str] = []
    if current.priority == other.priority:
        signals.append(f"Same priority ({current.priority})")

    shared_alerts = _values(current.alerts, "alert_type") & _values(other.alerts, "alert_type")
    if shared_alerts:
        signals.append(f"Alert type: {', '.join(sorted(shared_alerts))}")

    shared_types = _values(current.transactions, "transaction_type") & _values(
        other.transactions, "transaction_type"
    )
    if shared_types:
        signals.append(f"Transaction type: {', '.join(sorted(shared_types))}")

    shared_countries = _values(current.transactions, "counterparty_country") & _values(
        other.transactions, "counterparty_country"
    )
    if shared_countries:
        signals.append(f"Counterparty country: {', '.join(sorted(shared_countries))}")

    return signals[:4]


def clear_embedding_cache() -> None:
    """Drop cached case vectors, primarily for isolated tests."""
    with _cache_lock:
        _embedding_cache.clear()


def find_similar_cases(db: Session, case: FraudCase, limit: int = 3) -> list[dict[str, Any]]:
    """Return the closest other cases using normalized cosine similarity."""
    candidates = db.query(FraudCase).filter(FraudCase.id != case.id).all()
    if not candidates:
        return []

    vectors = _cached_vectors([case, *candidates], embed_texts)
    query_vector = vectors[0]

    ranked: list[tuple[float, FraudCase]] = []
    for candidate, normalized in zip(candidates, vectors[1:], strict=True):
        cosine = sum(left * right for left, right in zip(query_vector, normalized))
        score = max(0.0, min(1.0, float(cosine)))
        ranked.append((round(score, 4), candidate))

    ranked.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, candidate in ranked[:limit]:
        results.append({
            "id": candidate.id,
            "case_number": candidate.case_number,
            "title": candidate.title,
            "priority": candidate.priority,
            "workflow_status": candidate.workflow_status,
            "score": score,
            "shared_signals": _shared_signals(case, candidate),
        })
    logger.info("Compared case %s with %d other cases", case.case_number, len(candidates))
    return results
