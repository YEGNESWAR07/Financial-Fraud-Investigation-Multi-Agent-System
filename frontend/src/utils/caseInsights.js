import { asArray, citationLabel, formatAmount, formatDateTime, textOf } from './format.js';

const PRIORITY_POINTS = { LOW: 10, MEDIUM: 25, HIGH: 45, CRITICAL: 60 };
const HIGH_VALUE_THRESHOLD = 10000;

function isFlagged(transaction) {
  return Number(transaction?.is_suspicious) === 1 ||
    String(transaction?.is_suspicious).toLowerCase() === 'true';
}

function findingStatement(finding) {
  return textOf(finding?.statement ?? finding?.finding_text);
}

function findingReferences(finding) {
  return asArray(finding?.evidence_refs ?? finding?.evidence_references).map(textOf).filter(Boolean);
}

/** Explainable triage score derived only from fields already in the case file. */
export function calculateRiskSignal(detail = {}) {
  const transactions = asArray(detail.transactions);
  const findings = asArray(detail.agent_findings);
  const customers = asArray(detail.customers);
  const evidence = asArray(detail.retrieved_evidences);

  const priority = String(detail.priority ?? 'MEDIUM').toUpperCase();
  const flagged = transactions.filter(isFlagged);
  const unverified = findings.filter((item) => {
    const status = String(item?.verification_status ?? 'PENDING').toUpperCase();
    return status !== 'VERIFIED';
  });
  const strongIndicators = findings.filter((item) => (
    String(item?.finding_type ?? '').toUpperCase() === 'INDICATOR' &&
    ['HIGH', 'MEDIUM'].includes(String(item?.confidence_level ?? '').toUpperCase())
  ));
  const sensitiveCustomers = customers.filter((item) =>
    Number(item?.pep_status) === 1 || Number(item?.sanctions_flag) === 1,
  );

  const drivers = [];
  let score = PRIORITY_POINTS[priority] ?? PRIORITY_POINTS.MEDIUM;

  drivers.push({
    label: `Case priority: ${priority}`,
    detail: 'Declared priority on the case file',
    points: PRIORITY_POINTS[priority] ?? PRIORITY_POINTS.MEDIUM,
  });

  if (flagged.length > 0) {
    const points = Math.min(flagged.length * 6, 18);
    score += points;
    drivers.push({
      label: `${flagged.length} flagged transaction${flagged.length === 1 ? '' : 's'}`,
      detail: 'Transactions marked suspicious in the supplied data',
      points,
    });
  }

  if (unverified.length > 0) {
    const points = Math.min(unverified.length * 3, 12);
    score += points;
    drivers.push({
      label: `${unverified.length} finding${unverified.length === 1 ? '' : 's'} not verified`,
      detail: 'Findings still pending, insufficient, or not evidenced',
      points,
    });
  }

  if (strongIndicators.length > 0) {
    const points = Math.min(strongIndicators.length * 3, 9);
    score += points;
    drivers.push({
      label: `${strongIndicators.length} supported indicator${strongIndicators.length === 1 ? '' : 's'}`,
      detail: 'Pattern findings with medium or high confidence',
      points,
    });
  }

  if (sensitiveCustomers.length > 0) {
    const points = Math.min(sensitiveCustomers.length * 8, 16);
    score += points;
    drivers.push({
      label: `${sensitiveCustomers.length} sensitive customer flag${sensitiveCustomers.length === 1 ? '' : 's'}`,
      detail: 'PEP or sanctions flags on linked customer profiles',
      points,
    });
  }

  if (evidence.length === 0) {
    score += 10;
    drivers.push({
      label: 'No policy citations yet',
      detail: 'Run the investigation to retrieve approved passages',
      points: 10,
    });
  }

  score = Math.min(score, 100);
  const level = score >= 75 ? 'ELEVATED' : score >= 45 ? 'MODERATE' : 'LOW';

  return {
    score,
    level,
    drivers,
    note: 'Rules-based triage signal from case data. It is not a model prediction or a decision.',
  };
}

/** Check the case file for gaps an analyst should resolve before deciding. */
export function detectEvidenceGaps({ detail = {}, findings = [], evidence = [], transactions = [] }) {
  const gaps = [];
  const sources = asArray(detail.agent_findings).length ? asArray(detail.agent_findings) : findings;
  const passages = asArray(detail.retrieved_evidences).length ? asArray(detail.retrieved_evidences) : evidence;
  const txns = asArray(detail.transactions).length ? asArray(detail.transactions) : transactions;
  const customers = asArray(detail.customers);

  if (passages.length === 0) {
    gaps.push({
      label: 'No approved policy passages are attached',
      detail: 'Check the knowledge index, then rerun policy retrieval.',
    });
  }

  const unverified = sources.filter((item) =>
    String(item?.verification_status ?? 'PENDING').toUpperCase() !== 'VERIFIED',
  );
  if (unverified.length > 0) {
    gaps.push({
      label: `${unverified.length} finding${unverified.length === 1 ? '' : 's'} still need verification`,
      detail: 'Review the verifier output before relying on these statements.',
    });
  }

  const allReferences = sources.flatMap(findingReferences);
  const orphanHypotheses = sources.filter((item) =>
    String(item?.finding_type ?? '').toUpperCase() === 'HYPOTHESIS' &&
    findingReferences(item).length === 0,
  );
  if (orphanHypotheses.length > 0) {
    gaps.push({
      label: `${orphanHypotheses.length} hypothesis has no evidence reference`,
      detail: 'Add a transaction ID or policy citation before treating it as supported.',
    });
  }

  const highValueFlagged = txns.filter((item) =>
    isFlagged(item) && Number(item?.amount) >= HIGH_VALUE_THRESHOLD,
  );
  const unlinkedHighValue = highValueFlagged.filter((item) =>
    !allReferences.includes(textOf(item?.transaction_id)),
  );
  if (unlinkedHighValue.length > 0) {
    gaps.push({
      label: `${unlinkedHighValue.length} high-value flagged transaction${unlinkedHighValue.length === 1 ? '' : 's'} lack a linked finding`,
      detail: 'Confirm the source of funds or add a finding that cites the transaction.',
    });
  }

  const sensitive = customers.filter((item) =>
    Number(item?.pep_status) === 1 || Number(item?.sanctions_flag) === 1,
  );
  if (sensitive.length > 0 && unverified.length === sources.length) {
    gaps.push({
      label: 'Sensitive customer flags are not covered by a verified finding',
      detail: 'Document how the PEP or sanctions flag was assessed.',
    });
  }

  return gaps;
}

/** Reconstruct what the latest evidence-request loop produced from audit timestamps. */
export function buildReviewChanges({ decisions = [], findings = [], evidence = [], executions = [], summaries = [] }) {
  const requests = asArray(decisions).filter((item) =>
    String(item?.decision ?? '').toUpperCase() === 'REQUEST_MORE_EVIDENCE',
  );
  if (requests.length === 0) return null;

  const latest = requests[requests.length - 1];
  const requestedAt = Date.parse(latest?.decided_at);
  if (!Number.isFinite(requestedAt)) return null;

  const producedAfterRequest = (value) => {
    const timestamp = Date.parse(value);
    return Number.isFinite(timestamp) && timestamp >= requestedAt - 2000;
  };

  const freshEvidence = asArray(evidence).filter((item) => producedAfterRequest(item?.retrieved_at));
  const freshFindings = asArray(findings).filter((item) => producedAfterRequest(item?.created_at));
  const freshExecutions = asArray(executions).filter((item) =>
    producedAfterRequest(item?.started_at ?? item?.completed_at),
  );
  const freshSummaries = asArray(summaries).filter((item) => producedAfterRequest(item?.created_at));

  return {
    requestedAt: latest.decided_at,
    evidenceCount: freshEvidence.length,
    findingCount: freshFindings.length,
    executionCount: freshExecutions.length,
    summaryCount: freshSummaries.length,
    nodes: Array.from(new Set(freshExecutions.map((item) => textOf(item?.node_name)).filter(Boolean))),
    rationale: textOf(latest?.rationale),
  };
}

function markdownTable(headers, rows) {
  if (rows.length === 0) return '_No rows recorded._';
  const cell = (value) => textOf(value)
    .replace(/\\/g, '\\\\')
    .replace(/\|/g, '\\|')
    .replace(/\r?\n/g, ' ');
  return [
    `| ${headers.map(cell).join(' | ')} |`,
    `| ${headers.map(() => '---').join(' | ')} |`,
    ...rows.map((row) => `| ${row.map(cell).join(' | ')} |`),
  ].join('\n');
}

/** Build a handoff-ready Markdown packet from data already loaded in the UI. */
export function buildInvestigationPacket({
  detail = {},
  findings = [],
  evidence = [],
  transactions = [],
  executions = [],
  decisions = [],
  narrative = null,
  risk = null,
  gaps = [],
}) {
  const caseNumber = textOf(detail.case_number ?? 'CASE');
  const customers = asArray(detail.customers);
  const alerts = asArray(detail.alerts);
  const safeFindings = asArray(detail.agent_findings).length ? asArray(detail.agent_findings) : findings;
  const safeEvidence = asArray(detail.retrieved_evidences).length ? asArray(detail.retrieved_evidences) : evidence;
  const safeTransactions = asArray(detail.transactions).length ? asArray(detail.transactions) : transactions;

  const lines = [
    `# Investigation Packet - ${caseNumber}`,
    '',
    `- Title: ${textOf(detail.title ?? '-')}`,
    `- Status: ${textOf(detail.status ?? '-')} / ${textOf(detail.workflow_status ?? '-')}`,
    `- Priority: ${textOf(detail.priority ?? '-')}`,
    `- Case updated: ${formatDateTime(detail.updated_at)}`,
    `- Packet generated: ${new Date().toISOString()}`,
    '',
  ];

  if (risk) {
    lines.push(
      '## Triage signal',
      '',
      `${risk.score}/100 - ${risk.level} (rules-based, not a model prediction)`,
      ...risk.drivers.map((item) => `- ${item.label}: +${item.points} (${item.detail})`),
      '',
    );
  }

  lines.push('## Alert and customers', '');
  if (alerts.length === 0) {
    lines.push('_No alert linked._', '');
  } else {
    lines.push(markdownTable(
      ['Alert ID', 'Type', 'Severity', 'Trigger'],
      alerts.map((item) => [
        textOf(item.alert_id),
        textOf(item.alert_type),
        textOf(item.severity),
        textOf(item.trigger_reason),
      ]),
    ), '');
  }
  lines.push(markdownTable(
    ['Customer', 'Risk', 'Country', 'PEP', 'Sanctions'],
    customers.map((item) => [
      textOf(item.name ?? item.customer_id),
      textOf(item.risk_rating),
      textOf(item.country ?? '-'),
      Number(item.pep_status) === 1 ? 'Yes' : 'No',
      Number(item.sanctions_flag) === 1 ? 'Yes' : 'No',
    ]),
  ), '');

  lines.push('## Transactions', '');
  lines.push(markdownTable(
    ['ID', 'Date', 'Type', 'Counterparty', 'Amount', 'Flagged'],
    safeTransactions.map((item) => [
      textOf(item.transaction_id),
      formatDateTime(item.transaction_date),
      textOf(item.transaction_type),
      textOf(item.counterparty ?? '-'),
      formatAmount(item.amount, item.currency),
      isFlagged(item) ? 'Yes' : 'No',
    ]),
  ), '');

  lines.push('## Approved evidence', '');
  if (safeEvidence.length === 0) {
    lines.push('_No policy passages retrieved._', '');
  } else {
    safeEvidence.forEach((item, index) => {
      lines.push(
        `### [${index + 1}] ${citationLabel(item, index)}`,
        '',
        textOf(item.content ?? ''),
        '',
      );
    });
  }

  lines.push('## Findings', '');
  if (safeFindings.length === 0) {
    lines.push('_No findings recorded._', '');
  } else {
    safeFindings.forEach((item, index) => {
      lines.push(
        `${index + 1}. [${textOf(item.finding_type ?? item?.type ?? 'FINDING')} / ${textOf(item.verification_status ?? 'PENDING')}] ${findingStatement(item)}`,
        `   - Confidence: ${textOf(item.confidence_level ?? item.confidence ?? 'MEDIUM')}`,
        `   - References: ${findingReferences(item).join(', ') || 'none'}`,
      );
    });
    lines.push('');
  }

  if (gaps.length > 0) {
    lines.push('## Evidence gaps', '', ...gaps.map((item) => `- ${item.label}: ${item.detail}`), '');
  }

  lines.push('## Decision trail', '');
  lines.push(markdownTable(
    ['Decided at', 'Analyst', 'Decision', 'Rationale'],
    asArray(decisions).map((item) => [
      formatDateTime(item.decided_at),
      textOf(item.analyst_id ?? '-'),
      textOf(item.decision),
      textOf(item.rationale),
    ]),
  ), '');

  lines.push('## Audit trail', '');
  lines.push(markdownTable(
    ['Node', 'Status', 'Validation', 'Routing'],
    asArray(executions).map((item) => [
      textOf(item.node_name),
      textOf(item.status),
      textOf(item.validation_result ?? '-'),
      textOf(item.routing_decision ?? '-'),
    ]),
  ), '');

  lines.push('## Final narrative', '');
  lines.push(textOf(narrative?.narrative_text ?? detail.case_narrative?.narrative_text ?? 'Not generated yet.'), '');
  if (narrative?.analyst_decision_summary || detail.case_narrative?.analyst_decision_summary) {
    lines.push(
      '### Analyst decision summary',
      '',
      textOf(narrative?.analyst_decision_summary ?? detail.case_narrative.analyst_decision_summary),
      '',
    );
  }
  const citations = asArray(narrative?.citations ?? detail.case_narrative?.citations);
  if (citations.length > 0) {
    lines.push('### Citations', '', ...citations.map((item, index) => `- [${index + 1}] ${citationLabel(item, index)}`), '');
  }

  return lines.join('\n');
}
