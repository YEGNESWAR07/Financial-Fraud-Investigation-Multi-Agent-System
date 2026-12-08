import { textOf } from './format.js';

/** Prefer an explicit passage, then fall back to the transaction fields supplied by the backend. */
export function evidenceFullText(item) {
  if (!item) return '';
  if (typeof item !== 'object') return textOf(item);
  const direct = textOf(item.content ?? item.text ?? item.statement ?? item.citation ?? '');
  if (direct) return direct;
  if (!textOf(item.transaction_id)) return '';
  return [
    `Transaction ${textOf(item.transaction_id)}`,
    item.transaction_date ? `Date: ${textOf(item.transaction_date)}` : '',
    item.transaction_type ? `Type: ${textOf(item.transaction_type)}` : '',
    item.amount !== undefined && item.amount !== null && item.amount !== ''
      ? `Amount: ${textOf(item.amount)} ${textOf(item.currency)}`.trim()
      : '',
    item.channel ? `Channel: ${textOf(item.channel)}` : '',
    item.counterparty ? `Counterparty: ${textOf(item.counterparty)}` : '',
    item.description ? `Description: ${textOf(item.description)}` : '',
  ].filter(Boolean).join('\n');
}

/** Match a finding reference against the sources supplied with a review payload or case detail. */
export function findEvidence(reference, sources = []) {
  const key = textOf(reference);
  if (!key) return null;
  const list = Array.isArray(sources) ? sources : [];
  return list.find((item) => (
    item && typeof item === 'object' && [
      item.chunk_id,
      item.citation,
      item.transaction_id,
      item.finding_id,
    ].map(textOf).includes(key)
  )) ?? null;
}
