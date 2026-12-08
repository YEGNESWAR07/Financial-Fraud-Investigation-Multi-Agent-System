# API Reference

Base URL: `http://localhost:8000`
Interactive Swagger UI: `http://localhost:8000/docs`

All responses are JSON. Identifier paths accept either the internal UUID or the human-readable
case number (for example `CASE-001`). CORS is restricted to configured origins, the `GET`, `POST`,
`DELETE`, and `OPTIONS` methods, and the `Accept` and `Content-Type` request headers.

---

## System

### `GET /health`
```json
{ "status": "healthy", "service": "fraud-investigation-system" }
```

### `GET /v1/models`
Minimal OpenAI-compatible model list for IDE/tooling that probes this path. Returns only the
configured model (`qwen2.5:7b`).

### `GET /api/nodes`
Returns the mandatory node order:
```json
{ "nodes": ["alert_intake", "entity_resolution", "policy_retrieval", "transaction_analysis",
            "pattern_analysis", "verifier", "evidence_summary", "analyst_review", "narrative"] }
```

### `GET /api/system/llm-status?probe=false`
Diagnoses the configured local LLM without changing any investigation state.
Set `probe=true` to send a tiny generation request to the model (`num_predict=4`, up to 90s).
`available_models` contains only the configured model; unrelated models installed on the machine
are not reported.

```json
{
  "status": "ready",
  "message": "'qwen2.5:7b' is installed and responded to a live generation test.",
  "provider": "ollama",
  "model": "qwen2.5:7b",
  "base_url": "http://localhost:11434",
  "ollama_reachable": true,
  "model_installed": true,
  "available_models": ["qwen2.5:7b"],
  "probe_requested": true,
  "probe_ok": true,
  "probe_response": "OK",
  "probe_latency_ms": 412,
  "error": null
}
```

Possible `status` values: `ready`, `offline`, `model_missing`, `probe_failed`.

---

## Dashboard and Data

### `GET /api/dashboard/stats`
```json
{ "total_cases": 5, "pending_cases": 1, "completed_cases": 4,
  "error_cases": 0, "alert_count": 5 }
```

### `GET /api/dashboard/severity-mix`
Returns aggregated alert severity counts in one query so the dashboard does not fetch every case.
```json
{ "total_alerts": 5,
  "severities": [{ "severity": "HIGH", "count": 4 },
                 { "severity": "CRITICAL", "count": 1 }] }
```

### `GET /api/data/stats`
```json
{ "status": "OK", "message": "Current synthetic data inventory.",
  "cases": 5, "customers": 50, "transactions": 406, "alerts": 5 }
```

### `POST /api/data/load`
Loads the synthetic CSVs. Safe to call repeatedly; it is skipped when cases already exist.

### `POST /api/data/upload`
Multipart upload for case data. Send one or more files under the `files` field. Accepted formats are
`cases.csv`, `customers.csv`, `alerts.csv`, and `transactions.csv` with ASCII-only text. Headers must
match the bundled CSV formats. Alerts are keyed by `(case_id, alert_id)` and transactions by
`(case_id, transaction_id)`, so an ID cannot be reassigned across cases; cross-case reuse is
rejected. Alert severity must be `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL`, and transactions must
reference existing customers. New rows are inserted, changed rows updated, and identical re-uploads
are counted as skipped. The response includes per-file results and the refreshed inventory.

```bash
curl -F "files=@cases.csv" -F "files=@transactions.csv" http://localhost:8000/api/data/upload
```

---

## Cases

### `GET /api/cases`
Returns a list of case summaries: `id`, `case_number`, `title`, `status`, `priority`,
`workflow_status`, `current_node`, `created_at`, `updated_at`.

### `GET /api/cases/{identifier}`
Returns full case detail, including `alerts`, `customers`, `transactions`, `retrieved_evidences`,
`agent_findings`, `node_executions`, `evidence_summaries`, `analyst_decisions`, and `case_narrative`.

### `GET /api/cases/{identifier}/state`
Returns the complete LangGraph state snapshot. Useful for debugging and for demonstrating the
auditable state contract.

### `GET /api/cases/{identifier}/similar?limit=3`
Returns up to three comparable cases ranked by cosine similarity over the same local
`sentence-transformers/all-MiniLM-L6-v2` embedding model used by the knowledge index. Each result
contains `id`, `case_number`, `title`, `priority`, `workflow_status`, a normalized `score`, and
`shared_signals`. The requested case is excluded. No external service or second vector store is
used. If the embedding model is unavailable, the API returns a generic actionable message and logs
the technical cause server-side only.

### `GET /api/cases/{identifier}/findings`
```json
[{
  "finding_id": "FND-1A2B3C4D",
  "agent_name": "pattern_analysis",
  "finding_type": "INDICATOR",
  "statement": "The deposit pattern is consistent with documented structuring indicators.",
  "evidence_refs": ["aml_red_flags...:p003:c001"],
  "confidence": "MEDIUM",
  "verification_status": "VERIFIED",
  "verification_notes": "Direct support identified in the cited evidence."
}]
```

### `GET /api/cases/{identifier}/evidence`
Returns retrieved chunks with `chunk_id`, `source_document`, `page_number`, `content`,
`similarity_score`, and `query_text`.

### `GET /api/cases/{identifier}/executions`
Returns the node audit trail with `node_name`, `status`, timestamps, `validation_result`,
`routing_decision`, and `error_message`.

### `GET /api/cases/{identifier}/narrative`
```json
{
  "narrative_text": "...",
  "facts": ["..."],
  "indicators": ["..."],
  "hypotheses": ["..."],
  "analyst_decision_summary": "APPROVE by analyst_01 on ...: rationale",
  "citations": [{"chunk_id": "...", "source_document": "...", "page_number": 3, "score": 0.62}],
  "generated_at": "2026-11-20T..."
}
```

Returns `404` if no narrative has been generated yet.

### `DELETE /api/cases/{identifier}`
Deletes a case and all its derived records.

---

## Workflow Control

### `POST /api/workflow/cases/{identifier}/start`
Schedules the investigation in the background and returns `202 Accepted` immediately. The graph
runs from alert intake until the analyst gate; the response intentionally contains no review data.

```json
{
  "case_id": "...", "case_number": "CASE-001", "thread_id": "thread-CASE-001",
  "status": "RUNNING", "workflow_status": "RUNNING",
  "current_node": "alert_intake",
  "review_payload": null,
  "state": {},
  "resumed": false,
  "message": "Investigation started. Poll the status endpoint for progress."
}
```

Poll `GET /status` until the case reaches `AWAITING_REVIEW`, `COMPLETED`, `ERROR`, or
`MANUAL_REVIEW`. Calling `/start` again while review is paused or the report is complete returns
the same `202 RUNNING` acknowledgement without re-running nodes; the status endpoint then exposes
the cached review packet or completed state.

### `POST /api/workflow/cases/{identifier}/decision`
Request body:
```json
{
  "decision": "APPROVE",
  "rationale": "The evidence packet supports the proposed disposition.",
  "analyst_id": "analyst_01",
  "additional_notes": ""
}
```

`decision` must be one of `APPROVE`, `REJECT`, `REQUEST_MORE_EVIDENCE`. `rationale` must be at
least 10 characters. Returns the full workflow response with `status`, `workflow_status`,
`current_node`, `review_payload`, and the persisted state snapshot.

- `APPROVE` / `REJECT` -> status `COMPLETED`, narrative generated.
- `REQUEST_MORE_EVIDENCE` -> status `AWAITING_REVIEW`, graph loops back to Policy Retrieval.

Errors: `422` for invalid body, `404` if the case does not exist, `409` if no thread is active or
the case is not awaiting review, and `502` for a controlled workflow execution failure with a safe
message and correlation id.

### `GET /api/workflow/cases/{identifier}/status`
```json
{
  "case_id": "...", "case_number": "CASE-001", "thread_id": "thread-CASE-001",
  "status": "AWAITING_REVIEW", "workflow_status": "AWAITING_REVIEW",
  "current_node": "analyst_review", "review_payload": {},
  "completed_nodes": ["alert_intake", "entity_resolution", "..."],
  "error_message": null, "has_final_report": false
}
```

During execution each completed node is written to SQLite immediately. The case workbench polls
this endpoint every 3 seconds while a run is active, so `workflow_status`, `current_node`, and
`completed_nodes` reflect the running case even before the workflow pauses or finishes.

### `GET /api/workflow/cases/{identifier}/decisions`
Returns persisted analyst decisions with analyst, decision, rationale, notes, and timestamp.

### `POST /api/workflow/cases/{identifier}/reset`
Clears the live thread and all derived audit records so the case can be run again from intake.

All workflow routes map unknown cases to `404`, invalid transitions to `409`, and unexpected graph
failures to a structured `502` whose body contains `code`, `correlation_id`, and `public_message`.
Internal exception text is never returned. Graph threads are held in a SQLite checkpointer, so a
case paused at `AWAITING_REVIEW` can be resumed by `/decision` after a backend restart.

---

## Knowledge / RAG

### `GET /api/knowledge/status`
Resolves the active generation pointer on each call and reads persisted index metadata. It is fast
and never starts ingestion or loads a model. `status` is `ready`, `empty`, or `unavailable`.

```json
{
  "status": "ready",
  "collection_name": "fraud_knowledge",
  "persist_directory": ".../backend/chroma_db",
  "vector_count": 108,
  "documents": [
    { "source_document": "AML_Red_Flags_and_Suspicious_Activity_Indicators.pdf",
      "pages": [1, 2, "..."], "chunks": 38 }
  ]
}
```

### `POST /api/knowledge/ingest?force=true`
Rebuilds the index into a new immutable Chroma generation and publishes it with one atomic pointer
replace guarded by a compare-and-swap. Rebuilds are serialized across processes; a concurrent
rebuild produces a safe retry message rather than overlapping writes. Returns
`{ "message": "..." }`.

### `POST /api/knowledge/upload`
Multipart upload for approved policy PDFs. Send one or more files under the `files` field and an
optional `replace=true` form field. Each file must be a readable `.pdf` with extractable ASCII text
and be no larger than 20 MB. Uploads are saved under the rebuild lock, the index is rebuilt
immediately through the same generation publication path, and the response reports the new vector
count and per-file page counts. Failed uploads restore the prior PDF bytes, pointer, metadata, and
queryable generation.

```bash
curl -F "files=@new_policy.pdf" -F "replace=false" http://localhost:8000/api/knowledge/upload
```

### `POST /api/knowledge/search`
Does not auto-ingest. If the index is empty it returns `503` with a message to
run ingestion first. The embedding model is preloaded in the background at
startup, so the first search is fast; subsequent searches take a few milliseconds.

Request:
```json
{ "query": "red flags for cash deposits below reporting threshold", "top_k": 3 }
```

Response:
```json
{
  "query": "...",
  "results": [{
    "chunk_id": "aml_red_flags_and_suspicious_activity_indicators:p003:c001",
    "content": "...",
    "source_document": "AML_Red_Flags_and_Suspicious_Activity_Indicators.pdf",
    "page_number": 3,
    "score": 0.61,
    "query_text": "..."
  }]
}
```

---

## Upload History

### `GET /api/uploads/history`
Returns accepted uploads, newest first. Each row includes `id`, `category`, `filename`,
`stored_path`, `size_bytes`, `rows_count` or `pages_count`, `text_chars`, `uploaded_at`, and
`file_exists`.

### `DELETE /api/uploads/history/{id}/file`
Permanently deletes the stored file and its history row. A knowledge PDF deletion rebuilds the
vector index from the remaining PDFs under the rebuild lock, or clears it when no PDFs remain. A
failed refresh restores the stored file and the prior queryable generation. Imported case records
are not changed. The UI refreshes the history table as soon as this request completes.

```bash
curl -X DELETE http://localhost:8000/api/uploads/history/<history-id>/file
```
