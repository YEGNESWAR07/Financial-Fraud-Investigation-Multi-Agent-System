import axios from 'axios';
import { safeErrorText, textOf } from '../utils/format.js';

/** Configurable backend URL: set VITE_API_URL in .env to override the default. */
export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
});

function toFriendlyError(error, fallback) {
  if (axios.isAxiosError(error)) {
    if (error.response) {
      const data = error.response.data;
      let detail = data && (data.detail ?? data.message ?? data.error);

      if (Array.isArray(detail)) {
        detail = detail.map((item) => item && item.msg ? item.msg : textOf(item)).join('; ');
      } else if (detail && typeof detail === 'object') {
        detail = textOf(detail);
      }

      const safeDetail = safeErrorText(detail);
      return new Error(
        safeDetail || `${fallback} (HTTP ${error.response.status})`,
      );
    }
    if (axios.isCancel?.(error) || error.code === 'ERR_CANCELED' || error.name === 'CanceledError') {
      return new Error(`${fallback}: the request was cancelled.`);
    }
    if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
      return new Error(`${fallback}: the backend did not respond in time. Please try again.`);
    }
    return new Error(
      `${fallback}: the backend at ${API_BASE_URL} is not reachable. Check the configured VITE_API_URL, start the backend, then retry.`,
    );
  }
  return error instanceof Error ? error : new Error(fallback);
}

async function call(config, fallback) {
  try {
    const response = await http.request(config);
    return response.data;
  } catch (error) {
    throw toFriendlyError(error, fallback);
  }
}

function fileFormData(files, fieldName) {
  const form = new FormData();
  files.forEach((file) => form.append(fieldName, file, file.name));
  return form;
}

async function callUpload(config, fallback) {
  try {
    // Let the browser add the multipart boundary instead of sending the JSON
    // content type configured for the rest of this client.
    const response = await http.request({
      ...config,
      headers: { ...(config.headers || {}), 'Content-Type': undefined },
    });
    return response.data;
  } catch (error) {
    throw toFriendlyError(error, fallback);
  }
}

/* -------------------------------------------------------------------------- */
/* System                                                                      */
/* -------------------------------------------------------------------------- */

export function getHealth(timeout = 60000) {
  return call({ method: 'get', url: '/health', timeout }, 'Health check failed');
}

export async function getNodes() {
  const data = await call({ method: 'get', url: '/api/nodes' }, 'Could not load workflow nodes');
  return Array.isArray(data && data.nodes) ? data.nodes : [];
}

/** Diagnose the local Ollama/Qwen setup; probe=true sends a tiny real generation request. */
export function getLlmStatus(probe = false) {
  return call(
    {
      method: 'get',
      url: `/api/system/llm-status?probe=${probe ? 'true' : 'false'}`,
      timeout: probe ? 120000 : 15000,
    },
    'Could not check the local LLM status',
  );
}

/* -------------------------------------------------------------------------- */
/* Dashboard + cases                                                            */
/* -------------------------------------------------------------------------- */

export function getDashboardStats() {
  return call({ method: 'get', url: '/api/dashboard/stats' }, 'Could not load dashboard statistics');
}

const SEVERITY_KEYS = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];

/** Normalize the aggregate endpoint into the shape used by the severity meter. */
export async function getDashboardSeverityMix() {
  const data = await call(
    { method: 'get', url: '/api/dashboard/severity-mix' },
    'Could not load alert severity mix',
  );
  const counts = Object.fromEntries(SEVERITY_KEYS.map((key) => [key, 0]));
  const source = data?.counts ?? data?.severity_counts ?? data?.severities ?? data ?? {};
  const entries = Array.isArray(source)
    ? source.map((item) => [item?.severity ?? item?.key, item?.count ?? item?.value])
    : Object.entries(source);

  entries.forEach(([key, value]) => {
    const normalized = textOf(key).toUpperCase();
    if (!Object.prototype.hasOwnProperty.call(counts, normalized)) return;
    const numeric = Number(value);
    counts[normalized] = Number.isFinite(numeric) && numeric > 0 ? Math.round(numeric) : 0;
  });
  return counts;
}

export async function listCases() {
  const data = await call({ method: 'get', url: '/api/cases' }, 'Could not load cases');
  return Array.isArray(data) ? data : [];
}

export function getCase(identifier) {
  return call(
    { method: 'get', url: `/api/cases/${encodeURIComponent(identifier)}` },
    'Could not load case details',
  );
}

export async function getCaseExecutions(identifier) {
  const data = await call(
    { method: 'get', url: `/api/cases/${encodeURIComponent(identifier)}/executions` },
    'Could not load the audit trail',
  );
  return Array.isArray(data) ? data : [];
}

export function getCaseNarrative(identifier) {
  return call(
    { method: 'get', url: `/api/cases/${encodeURIComponent(identifier)}/narrative` },
    'Could not load the final narrative',
  );
}

export async function getSimilarCases(identifier) {
  const data = await call(
    { method: 'get', url: `/api/cases/${encodeURIComponent(identifier)}/similar` },
    'Could not load similar cases',
  );
  return Array.isArray(data) ? data : [];
}

/* -------------------------------------------------------------------------- */
/* Workflow control                                                             */
/* -------------------------------------------------------------------------- */

/** Starts the background investigation. HTTP 202 with RUNNING is a success. */
export function startInvestigation(identifier) {
  return call(
    {
      method: 'post',
      url: `/api/workflow/cases/${encodeURIComponent(identifier)}/start`,
      timeout: 60000,
      validateStatus: (status) => status >= 200 && status < 300,
    },
    'Could not start the investigation',
  );
}

/** Kept for callers that used the previous function name. */
export const startWorkflow = startInvestigation;

export function getWorkflowStatus(identifier) {
  return call(
    { method: 'get', url: `/api/workflow/cases/${encodeURIComponent(identifier)}/status` },
    'Could not load workflow status',
  );
}

export function submitDecision(identifier, payload) {
  const body = {
    decision: payload.decision,
    rationale: payload.rationale,
    analyst_id: payload.analyst_id || 'analyst_01',
    additional_notes: payload.additional_notes || '',
  };
  return call(
    {
      method: 'post',
      url: `/api/workflow/cases/${encodeURIComponent(identifier)}/decision`,
      data: body,
      timeout: 900000,
    },
    'Could not submit the analyst decision',
  );
}

export function resetWorkflow(identifier) {
  return call(
    { method: 'post', url: `/api/workflow/cases/${encodeURIComponent(identifier)}/reset` },
    'Could not reset the workflow',
  );
}

export async function getDecisions(identifier) {
  const data = await call(
    { method: 'get', url: `/api/workflow/cases/${encodeURIComponent(identifier)}/decisions` },
    'Could not load decision history',
  );
  return Array.isArray(data) ? data : [];
}

/* -------------------------------------------------------------------------- */
/* Synthetic data                                                               */
/* -------------------------------------------------------------------------- */

export function getDataStats() {
  return call({ method: 'get', url: '/api/data/stats' }, 'Could not load data statistics');
}

export function loadData() {
  return call({ method: 'post', url: '/api/data/load' }, 'Could not load synthetic data');
}

export function uploadCaseData(files) {
  return callUpload(
    {
      method: 'post',
      url: '/api/data/upload',
      data: fileFormData(files, 'files'),
      timeout: 600000,
    },
    'Could not upload CSV case data',
  );
}

export async function getUploadHistory() {
  const data = await call({ method: 'get', url: '/api/uploads/history' }, 'Could not load upload history');
  return Array.isArray(data) ? data : [];
}

export function deleteUploadedFile(recordId) {
  return call(
    {
      method: 'delete',
      url: `/api/uploads/history/${encodeURIComponent(recordId)}/file`,
      timeout: 600000,
    },
    'Could not delete the uploaded file',
  );
}

/* -------------------------------------------------------------------------- */
/* Knowledge base / RAG                                                         */
/* -------------------------------------------------------------------------- */

export function getKnowledgeStatus() {
  return call(
    { method: 'get', url: '/api/knowledge/status', timeout: 30000 },
    'Could not load the knowledge index status',
  );
}

export function ingestKnowledge(force = false) {
  return call(
    {
      method: 'post',
      url: `/api/knowledge/ingest?force=${force ? 'true' : 'false'}`,
      timeout: 600000,
    },
    'Could not ingest the knowledge pack',
  );
}

export function searchKnowledge(query, topK = 3) {
  return call(
    {
      method: 'post',
      url: '/api/knowledge/search',
      data: { query, top_k: topK },
      timeout: 180000,
    },
    'Knowledge search failed',
  );
}

export function uploadKnowledgeFiles(files, replace = false) {
  const form = fileFormData(files, 'files');
  form.append('replace', replace ? 'true' : 'false');
  return callUpload(
    {
      method: 'post',
      url: '/api/knowledge/upload',
      data: form,
      timeout: 600000,
    },
    'Could not upload knowledge PDFs',
  );
}

export default {
  API_BASE_URL,
  getHealth,
  getNodes,
  getLlmStatus,
  getDashboardStats,
  getDashboardSeverityMix,
  listCases,
  getCase,
  getCaseExecutions,
  getCaseNarrative,
  getSimilarCases,
  startInvestigation,
  startWorkflow,
  getWorkflowStatus,
  submitDecision,
  resetWorkflow,
  getDecisions,
  getDataStats,
  loadData,
  uploadCaseData,
  getUploadHistory,
  deleteUploadedFile,
  getKnowledgeStatus,
  ingestKnowledge,
  searchKnowledge,
  uploadKnowledgeFiles,
};
