# Architecture

This document describes the component structure, data flow, and control boundaries of the
Financial Fraud Investigation Multi-Agent System.

---

## 1. System Context

```mermaid
flowchart LR
    Analyst[Analyst / Reviewer] --> UI[React + MUI Frontend]
    UI --> API[FastAPI API Layer]
    API --> WF[Workflow Service]
    WF --> Graph[LangGraph Investigation Graph]
    Graph --> RAG[RAG Service]
    Graph --> LLM[LLM Provider Abstraction]
    LLM --> Ollama[Ollama qwen2.5:7b]
    RAG --> Chroma[(ChromaDB)]
    RAG -->|insufficient local evidence| Tavily[Tavily official-source search]
    WF --> DB[(SQLite)]
    API --> DB
    RAG --> PDFs[Knowledge Pack PDFs]
```

All model traffic passes through `llm_provider.invoke()` / `invoke_json()`. The agents never call
Ollama directly, which keeps the provider replaceable and the architectural constraint enforceable.
On startup, SQLite schema migration deduplicates legacy case-scoped alert and transaction rows,
repoints dependent SQL and JSON references, and then creates the composite unique indexes.

### End-to-End Flow Summary

```text
[Synthetic CSVs / Upload] ──► SQLite (FraudCase, Alert, Customer, Transaction)
[Knowledge PDFs]          ──► PyMuPDF + MiniLM-L6-v2 ──► ChromaDB (Top-3 RAG)
                                                               │
[POST /start (202)] ──► LangGraph (9 Nodes + SqliteSaver) ◄────┘
                              │
                    [interrupt() at Analyst Review]
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
       APPROVE             REJECT       REQUEST_MORE_EVIDENCE
          │                   │                   │
          └─────────┬─────────┘                   └──► Loops to Policy Retrieval
                    ▼
           [Narrative Generation] ──► Final Cited Report (UI + Markdown)
```

---

## 2. Mandatory LangGraph Flow

```mermaid
flowchart TD
    START([Case input]) --> A[alert_intake]
    A -->|valid| B[entity_resolution]
    A -->|invalid| ERR([ERROR end])
    B -->|ok| C[policy_retrieval]
    B -->|model failure| MR([MANUAL_REVIEW end])
    C -->|top-3 chunks| D[transaction_analysis]
    C -->|no chunks / failure| MR
    D -->|ok| E[pattern_analysis]
    D -->|model failure| MR
    E -->|ok| F[verifier]
    E -->|model failure| MR
    F -->|verification results| G[evidence_summary]
    F -->|model failure| MR
    G -->|packet| H{{analyst_review - HUMAN GATE}}
    G -->|model failure| MR
    H -->|APPROVE / REJECT| I[narrative]
    H -->|REQUEST_MORE_EVIDENCE| C
    I --> END([Final report])
```

Node responsibilities:

| Node | Receives | Produces |
| --- | --- | --- |
| `alert_intake` | Raw case input | Validated alert, initialized state |
| `entity_resolution` | Alert + customer profiles | Resolved customers, accounts, explicit links |
| `policy_retrieval` | Alert type + trigger reason | Top-3 cited policy chunks |
| `transaction_analysis` | Transactions + evidence | Observed facts with transaction IDs |
| `pattern_analysis` | Facts + policy evidence | Indicators / hypotheses with chunk IDs |
| `verifier` | All findings + evidence | VERIFIED / NOT_EVIDENCED / INSUFFICIENT_EVIDENCE |
| `evidence_summary` | Verified findings + citations | Neutral analyst packet |
| `analyst_review` | Packet | Human decision + rationale (interrupt) |
| `narrative` | All of the above | Final cited report |

---

## 3. RAG Pipeline

```mermaid
flowchart LR
    P1[Knowledge Pack PDFs] --> L[PyMuPDF page loader]
    L --> C[RecursiveCharacterTextSplitter 600 / 100]
    C --> E[all-MiniLM-L6-v2 embeddings]
    E --> V[(ChromaDB - cosine)]
    Q[Focused query] --> QE[Query embedding]
    QE --> V
    V --> R[Top-3 results + score]
    R --> F[Citation: source, page, chunk id]
    R -->|no result or score below threshold| T[Tavily search with official-domain allowlist]
    T --> U[HTTPS URL and domain validation]
    U --> C[Citation: title, URL, source type]
```

Ingestion is idempotent: `ingest_knowledge_pack()` skips when the active generation is non-empty
unless `force=True`. Every generation is an immutable Chroma collection named with a generation id;
`backend/chroma_db/active_index.json` is the only publication point and is written with
`os.replace`. Readers resolve that pointer on every call, so no cached collection handle can expose
a partially built index. Rebuilds hold a stale-safe cross-process lock, snapshot the pointer,
create and verify a staging generation, write metadata atomically, then publish with one pointer
replace guarded by a compare-and-swap. Upload and delete rollback reverts pointer bytes instead of
renaming collections, and superseded generations are cleaned only at the next rebuild while the
active and previous generations stay protected. Metadata in
`backend/chroma_db/index_metadata.json` records the embedding model, chunk settings, generation id,
document list, and indexed timestamp. Each indexed source is also upserted as a `PolicySource` row,
and retrieved evidence links to it by source filename.

When local results are absent or their best similarity is below
`EXTERNAL_SEARCH_MIN_LOCAL_SCORE` (default `0.45`), the workflow uses Tavily if
`TAVILY_API_KEY` is configured. The outbound query is built from a generic, locally mapped alert
category only; case observations, customer identifiers, and transaction details are never sent.
Only HTTPS results on the built-in official regulator/government domain allowlist are retained.
Their title, URL, source type, content excerpt, and retrieval score are persisted and surfaced as
clickable citations. If no local evidence exists or a configured external search fails, the
workflow routes to manual review. With no Tavily key, available local results retain the prior
behavior.

---

## 4. State Shape

`InvestigationState` is an explicit `TypedDict (total=False)`. Key sections:

- **Input identity:** `case_id`, `case_number`, `case_input`, `alert_data`
- **Resolution / evidence:** `resolved_entities`, `retrieved_evidence`, `retrieval_queries`,
  `retrieval_status`, `citations`
- **Agent outputs:** `transaction_analysis`, `pattern_analysis`, `findings`,
  `verification_results`, `evidence_summary`
- **Human decision / output:** `analyst_decision`, `analyst_decision_history`, `final_report`
- **Control / audit:** `workflow_status`, `current_node`, `routing_history`, `node_executions`,
  `error_message`, `model_config`

Every node uses `finalize_node()` so routing and audit records are appended consistently.

---

## 5. Persistence Boundary

```mermaid
sequenceDiagram
    participant UI
    participant API
    participant WS as Workflow Service
    participant G as LangGraph
    participant DB as SQLite

    UI->>API: POST /workflow/cases/{id}/start
    API->>DB: mark RUNNING, then schedule background task
    API-->>UI: 202 RUNNING + thread_id (no review payload)
    WS->>DB: build_case_input()
    WS->>G: invoke(initial_state, thread_id)
    G-->>WS: state + __interrupt__
    WS->>DB: persist_state() (evidence, findings, executions, summary)
    UI->>API: GET /status (poll every 3s)
    API-->>UI: AWAITING_REVIEW + review payload
    UI->>API: POST decision
    API->>WS: submit_decision()
    WS->>G: invoke(Command(resume=...))
    G-->>WS: final state
    WS->>DB: persist_state() (+ decision, narrative)
    API-->>UI: COMPLETED
```

LangGraph's `SqliteSaver` holds the live thread in a durable checkpoint database. Each node also
invokes a progress callback that mirrors its execution row and status into SQLite immediately, so
the dashboard can display live per-node progress while a case is running. `persist_state()` then
mirrors the full final state after the graph pauses or completes, upserting audit rows by
`(case_id, node_name, started_at)` so every `REQUEST_MORE_EVIDENCE` pass remains visible.
`reset_workflow()` clears the saved thread and derived audit tables for a clean re-run.

---

## 6. Safety Controls

1. **Schema validation** - every optional LLM response is parsed and validated with Pydantic before
   a node stores it. Pattern findings must also cite supplied evidence; failures fall back to the
   deterministic output.
2. **Evidence reference sanitization** - `make_findings()` drops references that do not exist in
   state and records the fact in the finding notes.
3. **Deterministic verifier gates** - a `FACT` without a `transaction_id`, or an interpretation
   without a `chunk_id`, is downgraded regardless of what the model claimed. The model can only
   make a status stricter, never weaker.
4. **No auto-disposition** - automated nodes only produce observations, indicators, hypotheses, and
   summaries. Only the `analyst_review` interrupt writes a decision.
5. **Cited narrative** - the final report is generated from verified findings plus the recorded
   analyst decision; it cannot introduce a claim that was not supplied to it. When an optional model
   rewrite is enabled, every fact, indicator, and hypothesis must reference a verified finding ID or
   chunk ID; unverified prose is discarded and the deterministic report remains canonical.
6. **Controlled API failures** - missing cases return 404, invalid workflow transitions return 409,
   and execution failures return a structured 502 with a correlation id and safe public message.

---

## 7. Configuration

All runtime settings are read once from `app/utils/config.py`, which resolves paths relative to the
project root so the backend works regardless of the current working directory. Defaults can be
overridden with environment variables or `backend/.env` (see `.env.example`).

Notable settings:

- `CHUNK_SIZE=600`, `CHUNK_OVERLAP=100`, `TOP_K_RETRIEVAL=3`
- `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`
- `LLM_PROVIDER=ollama`, `LLM_MODEL=qwen2.5:7b`, `LLM_TIMEOUT=180`, `LLM_NUM_CTX=1024`,
  `LLM_NUM_THREADS=8`, `LLM_KEEP_ALIVE=30m`, `LLM_MAX_ATTEMPTS=1`
- `LLM_MODE=deterministic|hybrid|full`; the default makes no model calls, `hybrid` permits only the
  final narrative rewrite, and `full` also permits evidence-grounded pattern reframing
- `CHECKPOINT_DB_PATH` optionally overrides the SQLite file holding durable graph checkpoints
- `CHROMA_PERSIST_DIR` defaults to `backend/chroma_db`
- `KNOWLEDGE_PACK_DIR` defaults to `<project>/knowledge_pack`
- `TAVILY_API_KEY` enables official-source external fallback; optional
  `EXTERNAL_SEARCH_MIN_LOCAL_SCORE` defaults to `0.45`

---

## 8. Testing Strategy

| Test module | Covers |
| --- | --- |
| `test_database.py` | 13 tables, relationships, JSON columns, audit records, case-scoped composite keys, migration idempotency |
| `test_migration.py` | Legacy duplicate alerts and transactions, dependent SQL and JSON reference repointing, canonical-row choice, index creation, idempotency |
| `test_rag.py` | PDF extraction, chunk metadata, relative vector counts, top-3 retrieval, citation format, controlled retrieval errors, generation publication, restart recovery, cross-process lock, pointer compare-and-swap, stale-rebuild rejection, PolicySource registration/linking |
| `test_api.py`, `test_uploads.py` | 27 `/api` route entries across 26 unique paths, case detail composition, sanitized diagnostics, knowledge search, full workflow through HTTP, case-scoped uploads, severity/customer validation, idempotent skipped counts, and upload history file deletion |
| `test_workflow.py` | Exact node order, SQLite checkpoint resume across a simulated restart, `REQUEST_MORE_EVIDENCE` loop and multi-pass audit rows, decision history, invalid transitions |
| `test_llm_agent.py`, `test_llm_modes.py`, `test_narrative_validation.py` | Mode gating, safe model failures, verified-reference narrative gating, grounded pattern output, deterministic fallback |
| `test_workflow_errors.py` | Structured API errors, 404 missing-case handling, async start contract, safe background failures, stale-thread restart, severity mix, provider config, CORS |
| `test_live_progress.py` | Locked, tokenized progress registration under concurrent runs |

The default backend unit suite passes in under five seconds; the full stubbed suite passes all
integration tests, and the frontend suite passes with zero ESLint warnings and zero npm audit
vulnerabilities.

Tests use deterministic analysis, an isolated SQLite database, and deterministic stubs for the
embedder, text splitter, and ChromaDB client; no Ollama instance or live application data is required.
The fast default excludes `integration` and `slow` tests; run all stubbed tests with
`-m "integration or not integration"`. Real-model and real-ChromaDB integration are opt-in with
`RUN_SLOW_TESTS=1` or `-m slow`. The separate `run_demo.py` exercises the deterministic analysis
path and uses the local model only when `LLM_MODE=hybrid` or `full` is configured.
