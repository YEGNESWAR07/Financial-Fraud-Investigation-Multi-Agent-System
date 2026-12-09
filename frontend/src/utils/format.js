/** Small, dependency-free formatting helpers shared across the UI. */

export function asArray(value) {
  if (Array.isArray(value)) return value;
  if (value === null || value === undefined || value === '') return [];
  return [value];
}

export function textOf(value) {
  if (value === null || value === undefined) return '';
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  try {
    return JSON.stringify(value);
  } catch (error) {
    return String(value);
  }
}

const TECHNICAL_ERROR_PATTERNS = [
  /unterminated string/i,
  /jsondecodeerror/i,
  /failed validation/i,
  /could not be validated/i,
  /could not parse json/i,
  /expecting property/i,
  /extra data/i,
  /validationerror/i,
  /httpconnectionpool/i,
  /max retries/i,
  /winerror/i,
  /errno\s+\d+/i,
  /connectionerror/i,
  /timeouterror/i,
  /traceback/i,
  /sqlalchemy/i,
  /chromadb/i,
  /sqlite/i,
  /pydantic/i,
  /valueerror/i,
  /typeerror/i,
  /runtimeerror/i,
  /oserror/i,
  /requests\.exceptions/i,
  /urllib3/i,
  /file\s+"/i,
  /line\s+\d+/i,
  /char\s+\d+/i,
  /at\s+0x[0-9a-f]+/i,
  /raise\s+\w+error/i,
];

/** Hide raw JSON/model/connection details that can leak into UI errors. */
export function safeErrorText(value) {
  const text = textOf(value).replace(/\s+/g, ' ').trim();
  if (!text || TECHNICAL_ERROR_PATTERNS.some((pattern) => pattern.test(text))) return '';
  return text.slice(0, 240);
}

export function humanize(value) {
  const raw = textOf(value).replace(/_/g, ' ').replace(/\s+/g, ' ').trim();
  if (!raw) return '-';
  return raw.charAt(0).toUpperCase() + raw.slice(1).toLowerCase();
}

/** Consistent human-readable label for policy citations across the console. */
export function citationLabel(citation, index = 0) {
  if (typeof citation === 'string') return citation;
  if (!citation || typeof citation !== 'object') return `Citation ${index + 1}`;
  const source =
    textOf(citation.source_document ?? citation.document ?? citation.source) || 'Policy document';
  const page = citation.page_number ?? citation.page;
  const chunk = textOf(citation.chunk_id ?? citation.citation);
  return [
    source,
    page !== undefined && page !== null && page !== '' && Number(page) > 0 ? `p.${page}` : '',
    chunk,
  ]
    .filter(Boolean)
    .join(' - ') || `Citation ${index + 1}`;
}

export function safeExternalUrl(value) {
  if (typeof value !== 'string' || !value.trim()) return '';
  try {
    const url = new URL(value);
    if (url.protocol !== 'https:' || url.username || url.password) return '';
    return url.href;
  } catch (error) {
    return '';
  }
}

export function formatDate(value) {
  if (!value) return '-';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return textOf(value);
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
  });
}

export function formatDateTime(value) {
  if (!value) return '-';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return textOf(value);
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatDuration(start, end) {
  if (!start || !end) return '-';
  const from = new Date(start).getTime();
  const to = new Date(end).getTime();
  if (Number.isNaN(from) || Number.isNaN(to) || to < from) return '-';
  const seconds = Math.max(0, Math.round((to - from) / 1000));
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return `${minutes}m ${rest}s`;
}

export function formatAmount(amount, currency = 'USD') {
  const numeric = Number(amount);
  if (!Number.isFinite(numeric)) return '-';
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency: currency || 'USD',
      maximumFractionDigits: 2,
    }).format(numeric);
  } catch (error) {
    return numeric.toFixed(2);
  }
}

export function formatScore(score) {
  const numeric = Number(score);
  if (!Number.isFinite(numeric)) return '-';
  if (numeric >= 0 && numeric <= 1) return `${(numeric * 100).toFixed(1)}%`;
  return numeric.toFixed(3);
}
