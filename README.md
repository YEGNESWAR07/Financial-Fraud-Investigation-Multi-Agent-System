# Financial Fraud Investigation Multi-Agent System

An evidence-grounded, human-controlled investigation prototype. The system ingests synthetic
alerts, retrieves cited policy evidence from a local RAG index (with an official-source Tavily
fallback when local evidence is insufficient), runs a nine-node LangGraph investigation, and
requires an analyst decision before any narrative report is produced.

> **All people, accounts, transactions, and alerts in this repository are synthetic. No real
> individual is implicated. No automated component labels a person as fraudulent; that decision
> belongs exclusively to the human analyst gate.**

---

## 1. Technology Stack Used

| Layer | Technology |
| --- | --- |
| Frontend | React 18 + Vite + Material UI |
| API | FastAPI |
| Database | SQLite + SQLAlchemy |
| Agent orchestration | LangGraph |
| RAG orchestration | LangChain text splitters |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (local) |
| Vector store | ChromaDB (local, persistent) |
| PDF parsing | PyMuPDF |
| LLM | Ollama + `qwen2.5:7b` (local, optional at runtime) |
| Testing | Pytest |

Investigation nodes are deterministic by default. `LLM_MODE` selects the opt-in model path:
`deterministic` (default) makes no model calls, `hybrid` lets only the final narrative use the
model, and `full` also lets pattern analysis reframe typology indicators. Those two nodes call
`call_llm_json()` in `app/agents/llm_agent.py`, which resolves the configured provider through
`get_provider()` and invokes `provider.invoke_json()`. Model output is schema-validated and must
cite supplied evidence; any failure falls back to deterministic output. The diagnostics probe
uses `invoke()`. Investigation nodes do not call the Ollama HTTP API directly.

---

## 2. Execution Order

The build followed the required order, and each stage was verified before the next began:

1. **Database** — 13 SQLAlchemy tables, indexes, deterministic legacy duplicate cleanup, seeded users.
2. **Synthetic data** — 50 customers, 406 transactions, 5 alerted cases; strict validator passes.
3. **Knowledge pack** — 3 original 18-page educational PDFs with extractable text.
4. **RAG** — PyMuPDF load → 600/100 chunking → local embeddings → ChromaDB retrieval with
   source/page/chunk citations, generation-based atomic publication, serialized rebuilds with
   compare-and-swap, and linked policy sources. If no local result meets the configured relevance
   threshold, Tavily searches a fixed allowlist of official regulators and government sources.
   Result URLs are validated against that allowlist and retained in evidence and report citations.
5. **LangGraph state** — explicit `TypedDict` preserving case input, alerts, entities, evidence,
   agent outputs, verification, analyst decision, workflow status, citations, final report, and
   audit history.
6. **Agents** — deterministic, evidence-referenced outputs; optional model-assisted pattern analysis and narrative rewrites are schema-validated and must cite verified references.
7. **Workflow** — fixed nine-node sequence with controlled error / manual-review / re-review routes and SQLite-backed checkpoint resume.
8. **API layer** — 29 application routes: 27 `/api` route entries across 26 unique paths, plus
   `/health` and `/v1/models`, covering cases, workflow control, data, knowledge, dashboard,
   upload history and system diagnostics.
9. **Frontend** — React + MUI dashboard, case investigation workspace, and knowledge console with
   self-hosted fonts, lazy-loaded routes, keyboard-accessible evidence disclosure, ESLint, and Vitest.
10. **Testing** — 104 backend tests (33 in the fast default unit suite) and 7 frontend tests pass, covering durable checkpoints, multi-pass audit trails, async workflow start, LLM mode gating, case-scoped uploads, atomic RAG publication, legacy migration, structured API errors, live progress tracking, and stored-file deletion. `npm audit` reports zero vulnerabilities.
11. **Submission assets** — this README, architecture/API/submission docs, demo and verification
    scripts, and launch/setup scripts.

---

## 3. Mandatory Workflow

```
Alert Intake
    -> Entity Resolution
    -> Policy Retrieval
    -> Transaction Analysis
    -> Pattern Analysis
    -> Verifier
    -> Evidence Summary
    -> Analyst Review   (human gate)
    -> Narrative Generation
```

Controlled routes:
- Invalid input -> controlled error path (status `ERROR`).
- Retrieval failure -> manual-review path (status `MANUAL_REVIEW`). An optional model failure in pattern analysis or the narrative falls back to the deterministic report.
- Analyst chooses `REQUEST_MORE_EVIDENCE` -> return to Policy Retrieval and repeat verification,
  summary, and review.

On any path that can reach a final narrative, `Verifier`, `Evidence Summary`, and
`Analyst Review` are mandatory. Controlled `ERROR` and `MANUAL_REVIEW` paths stop before them; no
narrative is produced on those paths.

---

## 4. Quick Start

### Prerequisites

- Python 3.12 (3.10+ should also work)
- Node.js 22.12+ and npm 11+ (Vitest 5 requirement)
- Optional: Ollama with `qwen2.5:7b` pulled and running. It is needed only for `LLM_MODE=hybrid`
  or `full` and the live model probe; the default `deterministic` mode needs no model service.

  ```bash
  ollama pull qwen2.5:7b
  ollama serve
  ```

### 4.1 Backend

From the repository root:

```bash
cd backend
python -m pip install -r requirements.txt
python -m app.database.init_db
python -m app.services.data_loader
python -m app.rag.ingest
python -m uvicorn app.main:app --reload --port 8000
```

The API is then available at `http://localhost:8000` and interactive docs at
`http://localhost:8000/docs`.

To enable external official-source fallback, copy `backend/.env.example` to `backend/.env` and
set `TAVILY_API_KEY` to your Tavily key. External queries contain only a generic mapped alert
category; customer, transaction, and trigger-reason details are not sent. Local evidence remains
preferred when its best similarity score is at least `EXTERNAL_SEARCH_MIN_LOCAL_SCORE` (default
`0.45`). Without a key, existing local results remain usable; when no local evidence exists, the
investigation stops for manual review rather than silently proceeding without citations.

On Windows you can instead run `run_backend.bat` from the repository root. It starts the app
without `--reload` and hardcodes port 8000, so change the script if you need a different port.

### 4.2 Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (the normal Vite default; it may select the next free port if 5173
is busy). On Windows you can run `run_frontend.bat`.

The frontend uses `VITE_API_URL` (default `http://127.0.0.1:8000`, matching the backend's IPv4
loopback bind). Copy `frontend/.env.example`
to `frontend/.env` to override it.

### 4.3 One-command live demonstration

```bash
cd backend
python run_demo.py CASE-001
```

This verifies the synthetic data and knowledge index, resets the selected case's prior workflow
audit rows, runs the graph deterministically, prints the analyst packet, submits an `APPROVE`
decision, and prints the final cited narrative in seconds. Do not use it on a case whose existing
evidence, findings, decisions, or audit history you need to preserve. Set `LLM_MODE=hybrid`
(fast model) or `full` (fast model plus pattern reframing) only when a fast local model is
available; in `hybrid` mode the model rewrites the final narrative after the analyst decision and
the audit trail records `qwen2.5:7b` for that node alone. `LLM_NARRATIVE_ENABLED=true` remains a
backward-compatible alias for `hybrid`.

---

### 4.4 Checking that the local Qwen LLM is working

There are four levels of checks, from cheapest to most conclusive:

**1. Ollama has the model installed** (terminal):

```bash
ollama list
# qwen2.5:7b should appear in the list
curl http://localhost:11434/api/tags
```

**2. Backend sees the model** (with the backend running):

```bash
curl http://localhost:8000/api/system/llm-status
```

A healthy response contains `"status": "ready"`, `"ollama_reachable": true` and
`"model_installed": true`. `offline` means start Ollama with `ollama serve`;
`model_missing` means run `ollama pull qwen2.5:7b`.

**3. The model actually generates text** (live probe, a few seconds):

```bash
curl "http://localhost:8000/api/system/llm-status?probe=true"
```

Look for `"probe_ok": true`, a non-empty `probe_response` and `probe_latency_ms`.
The same check is available in the UI: click the **system status chip** in the top
navigation bar and press **Run live model test**.

**4. An investigation completes without model latency**:

```bash
cd backend
python run_demo.py CASE-001
```

The audit trail records `deterministic` for the analysis nodes and completes in seconds.
With `LLM_MODE=hybrid`, the narrative node alone may use `qwen2.5:7b`.
Through the HTTP API:

```bash
curl -X POST http://localhost:8000/api/workflow/cases/CASE-001/reset
curl -X POST http://localhost:8000/api/workflow/cases/CASE-001/start
curl http://localhost:8000/api/workflow/cases/CASE-001/status
curl -X POST http://localhost:8000/api/workflow/cases/CASE-001/decision \
  -H 'Content-Type: application/json' \
  -d '{"decision":"APPROVE","rationale":"The reviewed evidence supports this disposition."}'
curl http://localhost:8000/api/cases/CASE-001
```

`start` returns `202 Accepted` immediately; poll `status` until it reaches `AWAITING_REVIEW`,
then submit a decision before checking the final report. The `reset` call clears that case's
prior workflow audit rows; use a disposable case if you need to keep them. The last response
includes `node_executions[].model_used`; analysis nodes show `deterministic`, and the narrative
node shows `qwen2.5:7b` only when the optional rewrite succeeds.

---

## 5. Using the Application

1. Open the dashboard. It shows case statistics, all five cases, and a nine-node workflow timeline
   for the selected case. The dashboard polls every 5 seconds, so node progress, workflow status,
   and the current case update live while an investigation is running.
2. On the Cases page, **Load synthetic data** refreshes the CSV-backed inventory and shows current
   counts; **Refresh** reloads both the case list and data statistics.
3. On the Cases page, **Upload CSV files** accepts `cases.csv`, `customers.csv`, `alerts.csv`, and
   `transactions.csv` with ASCII text only. Matching IDs are updated, new IDs are inserted, and the
   case table plus inventory counters refresh immediately after the upload completes.
4. Open a case from the Cases page, then click **Investigate** in the case workbench. The workflow
   starts and runs to the analyst gate.
5. The **Analyst Review** dialog opens with the evidence summary, findings, verification results,
   and policy citations. Hover an evidence reference or citation to reveal its full stored content.
6. Choose `APPROVE`, `REJECT`, or `REQUEST_MORE_EVIDENCE`, provide a rationale of at least 10
   characters, and submit.
7. On completion, the **Narrative** tab shows the final report with the recorded analyst decision.
8. The **Audit trail** tab lists all recorded node executions, including failures, with status,
   validation result, and routing decision.
9. While a workflow is running, the case page refreshes its timeline automatically every few
   seconds. The final narrative can be downloaded as Markdown from the **Narrative** tab.
10. The status chip in the top bar opens API/LLM diagnostics, including a one-click live Qwen test.

### Analyst decision-support features

The case workspace includes eight analyst-focused capabilities:

1. **Case risk signal** — an explainable 0–100 triage score on the **Intelligence** tab, with each
   driver and point contribution shown. It is derived from case fields and is explicitly not a
   model prediction or a decision.
2. **Evidence gap detector** — available on the **Intelligence** tab; it flags missing policy
   passages, unverified findings, unsupported hypotheses, high-value flagged transactions without
   linked findings, and uncovered PEP or sanctions flags.
3. **Decision rationale templates** — the Analyst Review dialog offers standard rationales for
   each allowed decision and lets the analyst save, reuse, and delete custom rationales in the
   browser.
4. **“What changed?” diff** — after `REQUEST_MORE_EVIDENCE`, the **Intelligence** tab compares audit
   timestamps with the request time and summarizes the evidence, findings, and workflow steps
   produced by the additional-evidence loop.
5. **Saved case views/filters** — the Cases page can save the current search, status, and priority
   filters as named views in browser storage, then reapply or delete them.
6. **One-click investigation packet export** — **Packet** downloads a Markdown handoff with
   the alert, customers, transactions, approved evidence, findings, gaps, decision trail, audit
   trail, and final narrative.
7. **Similar past cases using local embeddings** — the **Intelligence** tab ranks other cases with
   the same local `all-MiniLM-L6-v2` embedding model used by the knowledge index, shows shared
   signals and match scores, and opens the matched case. No second vector store or external service
   is used.
8. **Live activity feed with announcements** — the **Intelligence** tab announces recent workflow
   steps in an `aria-live` region while the case page polls for progress, so long-running
   investigations expose current-node and audit activity without a full-page refresh.

The **Knowledge** page lets you inspect the index, rebuild it from the bundled PDFs, upload new
PDFs, and run semantic searches with citations. The UI defaults to top 3 and offers top 1, 3, 5,
or 10; the API accepts 1–10 results. Only `.pdf` files with extractable ASCII text up to 20 MB
each are accepted. Uploaded files are saved, indexed immediately, and shown in **Indexed
Documents** as soon as the request completes. Enable **Replace files with the same name** when
overwriting an existing document is intended.

The **History** page lists every accepted upload with its category, file name, time, size, and
stored-file status. **Delete file** permanently removes the stored file and its history row; for a
knowledge PDF the vector index is rebuilt immediately. Imported case records are left intact. The
table refreshes as soon as the delete request finishes.

---

## 6. API Summary

Full details are in `docs/API_REFERENCE.md`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `GET` | `/api/nodes` | Mandatory node order |
| `GET` | `/api/system/llm-status?probe=false` | Local Qwen/Ollama diagnostics (`probe=true` runs a live test) |
| `GET` | `/api/dashboard/stats` | Dashboard counters |
| `GET` | `/api/dashboard/severity-mix` | Aggregated alert severity counts for dashboard charts |
| `GET` | `/api/cases` | List cases |
| `GET` | `/api/cases/{id}` | Full case detail |
| `GET` | `/api/cases/{id}/state` | LangGraph state snapshot |
| `GET` | `/api/cases/{id}/similar?limit=3` | Locally embedded similar-case matches |
| `GET` | `/api/cases/{id}/findings` | Agent findings |
| `GET` | `/api/cases/{id}/evidence` | Retrieved policy chunks |
| `GET` | `/api/cases/{id}/executions` | Node audit trail |
| `GET` | `/api/cases/{id}/narrative` | Final report |
| `DELETE` | `/api/cases/{id}` | Delete a case |
| `POST` | `/api/workflow/cases/{id}/start` | Start a workflow asynchronously (`202`); poll `/status`, then use `/decision` |
| `GET` | `/api/workflow/cases/{id}/status` | Workflow status |
| `POST` | `/api/workflow/cases/{id}/decision` | Submit analyst decision |
| `POST` | `/api/workflow/cases/{id}/reset` | Reset workflow thread |
| `GET` | `/api/workflow/cases/{id}/decisions` | Decision history |
| `GET` | `/api/data/stats` | Synthetic data inventory |
| `POST` | `/api/data/load` | Load synthetic CSVs |
| `POST` | `/api/data/upload` | Upload validated case CSVs |
| `GET` | `/api/knowledge/status` | Vector index status |
| `POST` | `/api/knowledge/ingest` | Ensure vector index exists; `?force=true` rebuilds it |
| `POST` | `/api/knowledge/upload` | Upload validated PDFs and rebuild the index |
| `POST` | `/api/knowledge/search` | Top-K cited retrieval |
| `GET` | `/api/uploads/history` | Upload history with stored-file status |
| `DELETE` | `/api/uploads/history/{id}/file` | Permanently delete an uploaded file and its history row |
| `GET` | `/v1/models` | Configured-model list for IDE/tooling probes |

FastAPI registers 33 routes in total: 29 application routes (the 27 `/api` entries above,
`/health`, and `/v1/models`) plus four built-in docs routes (`/openapi.json`, `/docs`,
`/docs/oauth2-redirect`, and `/redoc`). `/openapi.json` reports 27 paths: 26 unique `/api`
paths plus `/health`; `/v1/models` and the docs routes are intentionally omitted from that schema.

---

## 7. Testing

```bash
cd backend
python -m pytest tests -q
```

Expected result: the fast unit suite passes in under five seconds with deterministic stubs for the
embedding model, text splitter, and ChromaDB client.

Run the complete stubbed suite, including API, RAG, upload, and workflow integration tests:

```bash
python -m pytest tests -q -m "integration or not integration"
```

Expected result: 104 passed, 2 skipped. Real-model and real-ChromaDB checks are opt-in with
`RUN_SLOW_TESTS=1` or `-m slow`.

Every run uses an isolated SQLite database and a stubbed Chroma index via `tests/conftest.py`;
the suite never touches live application data and needs no Ollama service.
The live `run_demo.py` script follows the same deterministic path and exercises the optional narrative
rewrite only when `LLM_MODE=hybrid` or `full` is configured.

Frontend quality checks:

```bash
cd frontend
npm run lint
npm test
npm run build
```

Expected results: ESLint exits with zero warnings, Vitest passes, and Vite builds successfully
with route-level chunks and self-hosted font assets. `npm audit` reports **0 vulnerabilities**
with React Router 7, Vite 6, and Vitest 5.

An optional submission verifier checks the generated database, RAG index, graph, and API:

```bash
cd backend
python verify_final.py
```

Run it only after at least one case has completed (it asserts that a narrative exists). It is a
read-only check that never writes to the database or the vector index. Use the Pytest command above
for the isolated test suite.

---

## 8. Repository Layout

```
Prototype/
├── backend/
│   ├── app/
│   │   ├── agents/          # Nine node implementations + shared LLM helper
│   │   ├── api/             # FastAPI routers
│   │   ├── database/        # Engine, session, schema init, user seeding
│   │   ├── graph/           # TypedDict state + LangGraph workflow
│   │   ├── llm/             # Provider abstraction + Ollama implementation
│   │   ├── models/          # SQLAlchemy ORM entities
│   │   ├── prompts/         # Evidence-grounded prompt templates
│   │   ├── rag/             # Loader, chunker, embedder, store, retriever, service
│   │   ├── schemas/         # Pydantic validation schemas
│   │   ├── services/        # Case/workflow/data/knowledge uploads, similarity, progress, history
│   │   ├── utils/           # Config, safe error handling, logging helpers
│   │   └── main.py          # FastAPI application
│   ├── tests/               # Pytest suite
│   ├── chroma_db/           # Generated persistent local vector index
│   ├── *.db*                # Generated SQLite database/WAL files
│   ├── .env.example         # Backend configuration template
│   ├── requirements.txt
│   ├── run_demo.py
│   └── verify_final.py      # Optional read-only submission verifier
├── frontend/
│   ├── src/                 # React pages, components, API client, theme, utilities
│   ├── .env.example         # VITE_API_URL template
│   └── ...                  # Vite project files
├── knowledge_pack/          # 3 educational PDFs + generator + manifest
├── synthetic_data/          # 3 CSVs + generator + strict validator
├── docs/                    # Architecture, API reference, submission checklist
├── .gitignore
├── README.md
├── run_backend.bat
├── run_frontend.bat
└── setup.bat                # First-time install/init/load/ingest helper
```

---

## 9. Design Safeguards

- **Evidence before claims.** Transaction facts cite `transaction_id`s; interpretive findings cite
  retrieved `chunk_id`s. The verifier downgrades or rejects unsupported findings.
- **No fabricated policy.** Retrieval returns only approved chunks from the vector store; empty
  results route to manual review.
- **Human control.** The workflow physically interrupts at analyst review. Narrative generation is
  impossible without a recorded decision and rationale.
- **Full audit trail.** Node executions, findings, verification outcomes, citations, decisions, and
  the final report are persisted to SQLite and exposed through the API.
- **Deterministic evidence path.** Analysis nodes derive findings from case records and cited
  chunks; the verifier applies deterministic gates without model latency.
- **Client-safe errors.** Raw exceptions, JSON decoder text, connection errors, and tracebacks are
  logged server-side only. Normal API errors and UI notifications use generic, actionable messages;
  deliberately authored upload-validation messages and the system-status diagnostics (configured
  Ollama URL and live probe response) are shown as intended.

See `docs/ARCHITECTURE.md` for diagrams and detailed component responsibilities.
