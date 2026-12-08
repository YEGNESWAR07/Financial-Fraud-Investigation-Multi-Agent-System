# Submission Checklist and Verification Evidence

This file maps each project requirement to its implementation and the verification performed.

---

## Requirement Coverage

| # | Requirement | Implementation | Verified |
| --- | --- | --- | --- |
| 1 | SQLite + SQLAlchemy database with required entities and indexes | `backend/app/models/models.py`, `database/connection.py`, `database/init_db.py` | `test_database.py` and `test_migration.py` - 13 tables, relationships, audit rows, deterministic legacy deduplication, idempotent composite indexes |
| 2 | Synthetic data: 50 customers, 5 typologies, alerts | `synthetic_data/generate_data.py`, `validate_data.py` | 50 customers / 406 transactions / 5 alerts; validator prints `ALL VALIDATIONS PASSED` |
| 3 | Knowledge pack: 3 original 18-20 page PDFs | `knowledge_pack/generate_knowledge_pack.py` + 3 PDFs | 3 x 18 pages; PyMuPDF extracted 16,451 / 14,284 / 14,407 characters |
| 4 | RAG: 600/100 chunking, local embeddings, ChromaDB, top-3, citations | `backend/app/rag/*` | 108 chunks indexed; `test_rag.py` passes with an isolated stubbed index by default; immutable generations published through `active_index.json` with `os.replace`; serialized rebuild lock, compare-and-swap, and pointer rollback; policy-source linking; citation includes source, page, chunk id, score |
| 5 | TypedDict state preserving all required categories | `backend/app/graph/state.py` | Full snapshot persisted and exposed at `GET /api/cases/{id}/state` |
| 6 | Agents: Alert Intake ... Narrative with evidence gates | `backend/app/agents/*`, `deterministic.py`, `schemas/agent_schemas.py`, `prompts/agent_prompts.py` | Analysis derives from case data; optional `LLM_MODE=hybrid/full` rewrites are schema-validated and evidence-gated; retrieval failures route to manual review |
| 7 | Fixed LangGraph sequence with controlled routes | `backend/app/graph/workflow.py` | `test_workflow.py` asserts exact node order, SQLite checkpoint resume after restart, error path, manual review, and re-review loop |
| 8 | FastAPI API layer | `backend/app/api/*`, `main.py` | 27 `/api` route entries across 26 unique paths, plus `/health` and `/v1/models`; `/openapi.json` reports 27 paths |
| 9 | React + Material UI frontend | `frontend/` | `npm install` succeeded; `npm audit` found 0 vulnerabilities; production build passes; `npm run lint` exits 0; frontend tests pass; React Router 7, Vite 6, Vitest 5 keep all routes and contracts; self-hosted fonts, lazy routes, 404 page, keyboard-accessible evidence disclosure, stale-data chip; responsive split workbench polls async workflow status |
| 10 | Pytest testing | `backend/tests/` | Fast default unit suite passes in under five seconds; full stubbed suite passes all API/RAG/upload/workflow tests; real-model and real-Chroma integration are opt-in |
| 11 | Page-specific file upload | `backend/app/api/data.py`, `backend/app/api/knowledge.py`, `backend/app/services/*upload.py`, `frontend/src/pages/*Page.jsx` | CSV and PDF format validation; case-scoped upserts with idempotent skipped counts; severity/customer validation; immediate index refresh; invalid-format rejection covered by `test_uploads.py` and a live API check |
| 12 | Upload history and stored-file deletion | `backend/app/api/uploads.py`, `backend/app/services/upload_history.py`, `frontend/src/pages/HistoryPage.jsx` | History records each accepted upload; Delete file removes stored bytes, removes its row, and rebuilds the PDF index; covered by `test_uploads.py` and a live API check |
| 13 | Submission assets | README, `docs/`, demo script, launch scripts, `verify_final.py` | Present and complete |

---

## Verification Transcript (key results)

### Synthetic data
```
[OK] alerts.csv - 5 alerts written
[OK] customers.csv - 50 customers written
[OK] transactions.csv - 406 transactions written
[COUNTS] Alerts: 5 | Customers: 50 | Transactions: 406
ALL VALIDATIONS PASSED
```

### RAG
```
Fast unit tests pass with an in-memory index and stubbed embedder/splitter.
Full RAG integration passes with the same deterministic doubles.
Real-model and real-ChromaDB integration are opt-in via RUN_SLOW_TESTS=1 or -m slow.
```

### Backend suites
```
python -m pytest tests -q                              -> fast unit suite, under five seconds
python -m pytest tests -q -m "integration or not integration" -> 104 passed, 2 skipped
```

### Frontend quality checks
```
npm audit    -> found 0 vulnerabilities
npm run lint -> exit 0
npm test     -> all tests pass
npm run build -> production build succeeds with route-level chunks and local fonts
```

### Live file upload check
```
CSV upload: 4 inserted; uploaded case and transaction displayed; inventory restored after cleanup
Invalid CSV extension: HTTP 400 with actionable format message
PDF upload: index rebuilt with 109 vectors; document list refreshed
Invalid PDF extension: HTTP 400 with actionable format message
Post-cleanup vector count restored to 108
LIVE UPLOAD TEST OK
```

### Live upload history check
```
CSV upload: one history row recorded with stored file present
Delete file: stored CSV copy removed, history row removed, imported case remains
PDF upload: one history row recorded, vector count 108 -> 109
PDF file delete: stored PDF removed, index rebuilt back to 108 vectors
Original three-document index and empty history restored after cleanup
LIVE HISTORY TEST OK
```

### Live deterministic run
`backend/run_demo.py CASE-001` completes the analysis path without model calls, pauses at the
analyst gate, applies the recorded decision, and produces a cited final narrative. The observed
`CASE-003` API start time after this change was 2.93s with no raw model errors in the audit trail.
Set `LLM_MODE=hybrid` to let `qwen2.5:7b` rewrite only the final narrative; `full` also permits
evidence-grounded pattern reframing.

---

## Project Constraints Confirmed

- **All model calls via provider abstraction.** `app/agents/llm_agent.py` calls `get_provider()`
  and `provider.invoke_json(...)`; no agent imports Ollama directly.
- **RAG gate respected.** Agent development began only after PDFs loaded, chunks were created,
  embeddings were generated, ChromaDB was populated, and top-3 retrieval with citations passed.
- **No pseudocode / placeholders / TODOs.** All source files are complete and runnable.
- **No person labelled fraudulent without analyst approval.** Automated outputs are limited to facts,
  indicators, hypotheses, and summaries; only the human decision node writes a disposition.

---

## Known Operational Notes

- The default investigation path makes no model calls and finishes in seconds. `LLM_TIMEOUT`,
  `LLM_MAX_ATTEMPTS`, and task-specific token budgets apply only in `LLM_MODE=hybrid` or `full`;
  those modes need Ollama and a local `qwen2.5:7b` model.
- The vector index and SQLite database are generated artifacts and are gitignored. Run
  `setup.bat` (or the equivalent commands in the README) to recreate them.
- Workflow threads are checkpointed in SQLite by `SqliteSaver`, so a case awaiting review can be
  resumed after a backend restart with `/decision`. The HTTP `/start` call returns `202 Accepted`
  immediately and the client polls `/status`.
- Legacy SQLite databases with duplicate `(case_id, alert_id)` or `(case_id, transaction_id)` rows
  are deduplicated at startup: the oldest row wins, dependent SQL and JSON references are repointed,
  and the composite unique indexes are created in the same transaction.
- Chroma generations are immutable collections. Readers resolve `chroma_db/active_index.json` on
  each call; rebuilds hold a cross-process lock and publish with one atomic replace plus a pointer
  compare-and-swap, so an interrupted or stale rebuild cannot remove a queryable index.
