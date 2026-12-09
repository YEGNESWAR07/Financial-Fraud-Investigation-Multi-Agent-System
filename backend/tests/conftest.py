"""Shared pytest configuration for isolated test resources and fast doubles.

The default run selects unit tests only and uses deterministic stubs for the
embedder, text splitter, and ChromaDB client; it never writes to the checked-in
database or index. Integration tests remain in the suite and can be run with
``-m "integration or not integration"``. Set ``RUN_SLOW_TESTS=1`` (or select
``-m slow``) to exercise the real embedding model and real ChromaDB client.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
import types
from typing import Any

import pytest

# Must be set before any app module imports app.database.connection or the
# Chroma/embedding configuration. A fresh directory per pytest invocation keeps
# one run's mutations from leaking into the next.
# Chroma telemetry otherwise starts a network reporter at import time and delays
# short-lived test processes; production UX telemetry is unaffected.
os.environ["ANONYMIZED_TELEMETRY"] = "False"

_TEST_ROOT = tempfile.mkdtemp(prefix="fraud-pytest-")
_TEST_DB_PATH = os.path.join(_TEST_ROOT, "test_fraud_investigation.db").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"
os.environ["CHECKPOINT_DB_PATH"] = os.path.join(
    _TEST_ROOT, "test_workflow_checkpoints.db"
).replace("\\", "/")
os.environ["CHROMA_PERSIST_DIR"] = os.path.join(_TEST_ROOT, "chroma_db").replace(
    "\\", "/"
)
# Prevent live Tavily network calls in tests when .env defines TAVILY_API_KEY.
os.environ["TAVILY_API_KEY"] = ""

# all-MiniLM-L6-v2 produces 384-dimensional vectors. Test embeddings keep that
# contract while staying deterministic and effectively free to compute.
STUB_EMBEDDING_DIM = 384

_SLOW_TESTS_ENABLED = False


class _StubVector:
    """Minimal stand-in for the numpy row returned by SentenceTransformer."""

    def __init__(self, values: list[float]):
        self._values = values

    def tolist(self) -> list[float]:
        return list(self._values)

    def __iter__(self):
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __getitem__(self, index):
        return self._values[index]


def _stub_embedding(text: str) -> list[float]:
    digest = hashlib.sha256(str(text).encode("utf-8")).digest()
    values = [
        (digest[index % len(digest)] / 255.0) * 2.0 - 1.0
        for index in range(STUB_EMBEDDING_DIM)
    ]
    magnitude = sum(value * value for value in values) ** 0.5 or 1.0
    return [value / magnitude for value in values]


class _StubSentenceTransformer:
    """Deterministic, local-only stand-in for the real embedding model."""

    def __init__(self, model_name: str | None = None, **kwargs):
        self.model_name = model_name

    def encode(self, texts, **kwargs):
        if isinstance(texts, str):
            return _StubVector(_stub_embedding(texts))
        return [_StubVector(_stub_embedding(text)) for text in texts]


class _FakeNotFoundError(RuntimeError):
    """Minimal stand-in for chromadb.errors.NotFoundError."""


class _FakeCollection:
    """Small in-memory collection implementing the API used by vector_store."""

    def __init__(self, name: str, metadata: dict[str, Any] | None = None):
        self.name = name
        self.metadata = dict(metadata or {})
        self._rows: dict[str, dict[str, Any]] = {}

    def count(self) -> int:
        return len(self._rows)

    def upsert(
        self,
        ids,
        documents=None,
        metadatas=None,
        embeddings=None,
        **kwargs,
    ) -> None:
        identifiers = [str(item) for item in ids]
        documents = list(documents or [])
        metadatas = list(metadatas or [])
        embeddings = list(embeddings or [])
        for index, identifier in enumerate(identifiers):
            self._rows[identifier] = {
                "document": documents[index] if index < len(documents) else None,
                "metadata": metadatas[index] if index < len(metadatas) else None,
                "embedding": (
                    [float(value) for value in embeddings[index]]
                    if index < len(embeddings) and embeddings[index] is not None
                    else None
                ),
            }

    def get(self, ids=None, include=None) -> dict[str, Any]:
        identifiers = [str(item) for item in ids] if ids is not None else list(self._rows)
        selected = [
            (identifier, self._rows[identifier])
            for identifier in identifiers
            if identifier in self._rows
        ]
        return {
            "ids": [identifier for identifier, _ in selected],
            "documents": [row["document"] for _, row in selected],
            "metadatas": [row["metadata"] for _, row in selected],
            "embeddings": [row["embedding"] for _, row in selected],
        }

    def query(self, query_embeddings, n_results: int, include=None) -> dict[str, Any]:
        queries = [list(vector) for vector in query_embeddings]
        results = []
        for query in queries:
            ranked = []
            for identifier, row in self._rows.items():
                vector = row["embedding"]
                if not query or not vector:
                    distance = 1.0
                else:
                    numerator = sum(a * b for a, b in zip(query, vector))
                    left = sum(a * a for a in query) ** 0.5
                    right = sum(b * b for b in vector) ** 0.5
                    similarity = numerator / (left * right) if left and right else 0.0
                    distance = 1.0 - max(-1.0, min(1.0, similarity))
                ranked.append((distance, identifier, row))
            ranked.sort(key=lambda item: (item[0], item[1]))
            top = ranked[: max(1, n_results)]
            results.append({
                "ids": [identifier for _, identifier, _ in top],
                "documents": [row["document"] for _, _, row in top],
                "metadatas": [row["metadata"] for _, _, row in top],
                "distances": [distance for distance, _, _ in top],
            })

        return {
            "ids": [result["ids"] for result in results],
            "documents": [result["documents"] for result in results],
            "metadatas": [result["metadatas"] for result in results],
            "distances": [result["distances"] for result in results],
        }


_CHROMA_STORES: dict[str, dict[str, _FakeCollection]] = {}


class _FakeChromaClient:
    """Persistent-looking Chroma client backed by a path-keyed memory store."""

    def __init__(self, path: str | None = None, **kwargs):
        self._key = os.path.normcase(os.path.abspath(path or ":memory:"))

    @property
    def _store(self) -> dict[str, _FakeCollection]:
        return _CHROMA_STORES.setdefault(self._key, {})

    def get_or_create_collection(
        self, name: str, metadata: dict[str, Any] | None = None, **kwargs
    ) -> _FakeCollection:
        existing = self._store.get(name)
        if existing is None:
            existing = _FakeCollection(name, metadata)
            self._store[name] = existing
        return existing

    def get_collection(self, name: str, **kwargs) -> _FakeCollection:
        try:
            return self._store[name]
        except KeyError as exc:
            raise _FakeNotFoundError(f"Collection {name} does not exist") from exc

    def delete_collection(self, name: str) -> None:
        try:
            del self._store[name]
        except KeyError as exc:
            raise _FakeNotFoundError(f"Collection {name} does not exist") from exc

    def list_collections(self) -> list[_FakeCollection]:
        return list(self._store.values())


class _StubRecursiveCharacterTextSplitter:
    """Deterministic 600/100 window splitter matching the bundled PDF corpus."""

    def __init__(self, chunk_size: int = 600, chunk_overlap: int = 100, **kwargs):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str) -> list[str]:
        step = max(1, self.chunk_size - self.chunk_overlap)
        chunks: list[str] = []
        start = 0
        while start < len(text):
            chunks.append(text[start : start + self.chunk_size])
            next_start = start + step
            if next_start >= len(text) or len(text) - next_start <= self.chunk_overlap:
                break
            start = next_start
        return chunks


def _install_stub_embeddings() -> None:
    """Replace sentence-transformers before app.rag.embedder imports it."""
    module = types.ModuleType("sentence_transformers")
    setattr(module, "SentenceTransformer", _StubSentenceTransformer)
    sys.modules["sentence_transformers"] = module


def _install_stub_splitter() -> None:
    """Avoid importing langchain's splitter stack in the default fast suite."""
    module = types.ModuleType("langchain_text_splitters")
    setattr(module, "RecursiveCharacterTextSplitter", _StubRecursiveCharacterTextSplitter)
    sys.modules["langchain_text_splitters"] = module


def _install_chroma_stub() -> None:
    """Replace ChromaDB with the fast in-memory double used by default tests."""
    module = types.ModuleType("chromadb")
    setattr(module, "__version__", "test-double")
    setattr(module, "PersistentClient", _FakeChromaClient)
    setattr(module, "EphemeralClient", _FakeChromaClient)
    errors = types.ModuleType("chromadb.errors")
    setattr(errors, "NotFoundError", _FakeNotFoundError)
    setattr(module, "errors", errors)
    sys.modules["chromadb"] = module
    sys.modules["chromadb.errors"] = errors


def pytest_configure(config):
    global _SLOW_TESTS_ENABLED
    config.addinivalue_line(
        "markers",
        "integration: API/RAG/upload/workflow integration test",
    )
    config.addinivalue_line(
        "markers",
        "slow: real-model integration test (requires RUN_SLOW_TESTS=1 or -m slow)",
    )
    markexpr = str(getattr(config.option, "markexpr", "") or "")
    positive_markexpr = re.sub(r"not\s+slow\b", "", markexpr, flags=re.IGNORECASE)
    _SLOW_TESTS_ENABLED = (
        os.getenv("RUN_SLOW_TESTS", "").strip().lower() in {"1", "true", "yes"}
        or re.search(r"\bslow\b", positive_markexpr) is not None
    )
    if not _SLOW_TESTS_ENABLED:
        _install_stub_embeddings()
        _install_stub_splitter()
        _install_chroma_stub()


def pytest_collection_modifyitems(config, items):
    if _SLOW_TESTS_ENABLED:
        return
    skip_slow = pytest.mark.skip(
        reason="Real-model test is disabled; set RUN_SLOW_TESTS=1 or use -m slow"
    )
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip_slow)


from app.llm.ollama_provider import OllamaProvider  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def isolated_database():
    """Rebuild the test database so prior runs cannot leak into this one."""
    from app.database.connection import Base, engine
    import app.models.models  # noqa: F401 - register ORM tables
    from app.services.similarity_service import clear_embedding_cache

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    clear_embedding_cache()
    yield


@pytest.fixture(scope="session")
def isolated_knowledge_index(isolated_database):
    """Seed the temporary Chroma index so status/search tests never ingest live."""
    from app.rag.ingest import ingest_knowledge_pack

    ingest_knowledge_pack(force=True)
    yield


class _SyncASGIClient:
    """Small synchronous ASGI client that avoids per-request thread handoffs."""

    def __init__(self, app):
        import asyncio

        import httpx

        self._loop = asyncio.new_event_loop()
        self._client = self._loop.run_until_complete(self._create(app, httpx))
        self._asyncio = asyncio

    @staticmethod
    async def _create(app, httpx):
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        )

    def __getattr__(self, name):
        attribute = getattr(self._client, name)
        if not callable(attribute):
            return attribute

        def call(*args, **kwargs):
            return self._loop.run_until_complete(attribute(*args, **kwargs))

        return call

    def close(self):
        self._loop.run_until_complete(self._client.aclose())
        self._loop.close()


@pytest.fixture(scope="session")
def shared_client(isolated_knowledge_index):
    """Reuse one in-process ASGI client for the whole suite.

    TestClient crosses a thread boundary on every request, which dominates
    runtime on Windows. Requests are independent and per-test database fixtures
    still provide isolation.
    """
    from app.database.init_db import init_database
    from app.main import app

    init_database()
    client = _SyncASGIClient(app)
    try:
        yield client
    finally:
        client.close()


@pytest.fixture(autouse=True)
def reset_embedding_cache():
    """Keep case-similarity vectors isolated between tests."""
    from app.services.similarity_service import clear_embedding_cache

    clear_embedding_cache()
    yield
    clear_embedding_cache()


@pytest.fixture
def mock_llm(monkeypatch):
    """Replace the Ollama provider with fast, deterministic JSON responses."""

    def fake_invoke_json(self, prompt, system_prompt=None, **kwargs):
        system = (system_prompt or "").lower()
        txn_ids = re.findall(r'"transaction_id":\s*"([^"]+)"', prompt)
        chunk_ids = re.findall(r"chunk_id=([^\s|]+)", prompt)
        txn_ref = txn_ids[0] if txn_ids else "TXN-UNKNOWN"
        chunk_refs = [c for c in chunk_ids[:2]] or ["chunk-unknown"]

        if "entity resolution" in system:
            return {
                "primary_customer": "CUST-001",
                "related_customers": ["CUST-002"],
                "accounts": ["ACC-10001"],
                "explicit_links": [
                    {
                        "from": "CUST-001",
                        "to": "CUST-002",
                        "basis": "shared case linkage in supplied data",
                    }
                ],
                "resolution_notes": "Resolved strictly from supplied identifiers.",
            }

        if "transaction analysis" in system:
            return {
                "summary": (
                    "The supplied case contains cash deposits and transfers "
                    "recorded with dates, amounts, channels, and counterparties."
                ),
                "facts": [
                    {
                        "finding_type": "FACT",
                        "statement": (
                            f"Transaction {txn_ref} records an amount and date "
                            "as supplied in the case data."
                        ),
                        "evidence_refs": [txn_ref],
                        "confidence": "HIGH",
                        "notes": "",
                    }
                ],
            }

        if "pattern analysis" in system:
            return {
                "summary": "The aggregate pattern may fit documented red flags.",
                "findings": [
                    {
                        "finding_type": "INDICATOR",
                        "statement": (
                            "The observed deposit pattern is consistent with "
                            "documented structuring indicators."
                        ),
                        "evidence_refs": chunk_refs,
                        "confidence": "MEDIUM",
                        "notes": "Source of funds is not documented.",
                    }
                ],
            }

        if "verification" in system:
            statements = re.findall(r'"statement":\s*"([^"]+)"', prompt)
            return {
                "results": [
                    {
                        "statement": statement,
                        "status": "VERIFIED",
                        "reason": "Direct support identified in the cited evidence.",
                    }
                    for statement in statements
                ]
            }

        if "evidence summary" in system:
            return {
                "summary_text": (
                    "Verified facts and tentative indicators are presented "
                    "for analyst review with citations. No disposition is recommended."
                ),
                "verified_finding_ids": [],
                "evidence_gaps": [],
            }

        if "final narrative" in system:
            return {
                "narrative_text": (
                    "This evidence-grounded report summarizes the alert, the "
                    "verified transaction facts, the tentative indicators, and "
                    "the recorded analyst decision. All citations reference "
                    "approved knowledge chunks supplied to the workflow."
                ),
                "facts": [],
                "indicators": [],
                "hypotheses": [],
                "analyst_decision_summary": "",
            }

        raise AssertionError(f"Unexpected prompt task: {system[:100]}")

    monkeypatch.setattr(OllamaProvider, "invoke_json", fake_invoke_json)
    return fake_invoke_json


@pytest.fixture
def loaded_db():
    """Create tables and load synthetic data into the isolated test DB."""
    from app.database.connection import SessionLocal, create_all_tables
    from app.services.data_loader import load_synthetic_data

    create_all_tables()
    load_synthetic_data()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
