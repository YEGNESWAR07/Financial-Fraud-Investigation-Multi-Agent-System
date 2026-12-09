"""Official-source web search used when local policy evidence is insufficient."""

from __future__ import annotations

import hashlib
import math
from urllib.parse import urlsplit
from typing import Any

import requests

from app.utils.config import (
    TAVILY_API_KEY,
    EXTERNAL_SEARCH_TIMEOUT_SECONDS,
)
from app.utils.helpers import get_logger

logger = get_logger(__name__)

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
OFFICIAL_SOURCE_DOMAINS = (
    "fincen.gov",
    "fatf-gafi.org",
    "ofac.treasury.gov",
    "home.treasury.gov",
    "sec.gov",
    "justice.gov",
    "federalreserve.gov",
    "occ.treas.gov",
    "fdic.gov",
    "fca.org.uk",
    "eba.europa.eu",
    "europa.eu",
    "un.org",
    "gov.uk",
    "nca.gov.uk",
)

_TOPICS = (
    (("account takeover", "account-takeover"), "account takeover and payment fraud"),
    (("sanction", "watchlist"), "sanctions screening and asset-freezing guidance"),
    (("structuring", "smurf"), "cash transaction structuring and suspicious activity"),
    (("wire", "swift", "transfer"), "wire transfer fraud and suspicious activity"),
    (("identity", "impersonation"), "identity fraud and suspicious activity"),
    (("money laundering", "aml", "suspicious activity"), "AML suspicious activity reporting"),
    (("fraud", "scam"), "financial fraud and suspicious activity reporting"),
)


class ExternalSearchError(RuntimeError):
    """Raised when official-source search cannot be safely completed."""


def official_search_query(alert_type: str) -> str:
    """Map alert labels to generic topics; never send case observations externally."""
    normalized = " ".join(str(alert_type or "").casefold().split())
    topic = next(
        (topic for words, topic in _TOPICS if any(word in normalized for word in words)),
        "financial crime and suspicious activity reporting",
    )
    return f"Official regulatory guidance on {topic}"


def _is_allowed_official_url(value: Any) -> bool:
    if not isinstance(value, str) or len(value) > 2048:
        return False
    try:
        parsed = urlsplit(value)
        hostname = (parsed.hostname or "").rstrip(".").lower()
        return (
            parsed.scheme == "https"
            and bool(hostname)
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
            and any(
                hostname == domain or hostname.endswith(f".{domain}")
                for domain in OFFICIAL_SOURCE_DOMAINS
            )
        )
    except ValueError:
        return False


def search_official_sources(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Search Tavily, retaining only HTTPS results on the official-domain allowlist."""
    if not TAVILY_API_KEY:
        raise ExternalSearchError(
            "Official-source search is not configured. Set TAVILY_API_KEY."
        )
    if not query or not query.strip():
        raise ValueError("External search query must not be empty")

    try:
        response = requests.post(
            TAVILY_SEARCH_URL,
            json={
                "api_key": TAVILY_API_KEY,
                "query": query,
                "search_depth": "advanced",
                "topic": "general",
                "max_results": min(max(1, top_k), 10),
                "include_domains": list(OFFICIAL_SOURCE_DOMAINS),
                "include_answer": False,
                "include_raw_content": False,
            },
            timeout=EXTERNAL_SEARCH_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Official-source search request failed: %s", exc)
        raise ExternalSearchError(
            "Official-source search is unavailable. Check TAVILY_API_KEY and try again."
        ) from exc

    raw_results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(raw_results, list):
        raise ExternalSearchError("Official-source search returned an invalid response.")

    results = []
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        title = item.get("title")
        content = item.get("content")
        if (
            not _is_allowed_official_url(url)
            or not isinstance(title, str)
            or not title.strip()
            or not isinstance(content, str)
            or not content.strip()
        ):
            continue

        try:
            score = float(item.get("score", 0.0))
            if not math.isfinite(score):
                score = 0.0
        except (TypeError, ValueError):
            score = 0.0

        chunk_id = "web-" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
        results.append({
            "chunk_id": chunk_id,
            "content": content.strip()[:4000],
            "source_document": title.strip()[:300],
            "source": title.strip()[:300],
            "source_type": "EXTERNAL",
            "source_url": url,
            "page_number": 0,
            "score": round(max(0.0, min(1.0, score)), 4),
            "query_text": query,
            "published_date": item.get("published_date"),
        })
        if len(results) >= min(max(1, top_k), 10):
            break
    return results
