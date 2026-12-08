import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useOutletContext, useParams } from 'react-router-dom';
import {
  Box,
  Button,
  Chip,
  CircularProgress,
  IconButton,
  LinearProgress,
  Paper,
  Skeleton,
  Stack,
  Tab,
  Tabs,
  Tooltip,
  Typography,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import ContentCopyIcon from '@mui/icons-material/ContentCopy';
import DescriptionIcon from '@mui/icons-material/Description';
import DownloadIcon from '@mui/icons-material/Download';
import FindInPageIcon from '@mui/icons-material/FindInPage';
import GavelIcon from '@mui/icons-material/Gavel';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import ReceiptLongIcon from '@mui/icons-material/ReceiptLong';
import RefreshIcon from '@mui/icons-material/Refresh';
import TimelineIcon from '@mui/icons-material/Timeline';
import {
  getCase,
  getCaseNarrative,
  getDecisions,
  getNodes,
  getWorkflowStatus,
  resetWorkflow,
  startInvestigation,
  submitDecision,
} from '../api/client.js';
import { useNotification } from '../context/NotificationContext.jsx';
import {
  asArray,
  citationLabel,
  humanize,
  safeErrorText,
  textOf,
} from '../utils/format.js';
import { MONO_FONT_FAMILY } from '../theme.js';
import StatusChip from '../components/StatusChip.jsx';
import ApiErrorAlert from '../components/ApiErrorAlert.jsx';
import AnalystReviewDialog from '../components/AnalystReviewDialog.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import CaseTransactionsTab from '../components/caseTabs/CaseTransactionsTab.jsx';
import CaseEvidenceTab from '../components/caseTabs/CaseEvidenceTab.jsx';
import CaseAuditTab from '../components/caseTabs/CaseAuditTab.jsx';
import CaseIntelligenceTab from '../components/caseTabs/CaseIntelligenceTab.jsx';
import CaseNarrativeTab from '../components/caseTabs/CaseNarrativeTab.jsx';
import CaseContextRail from '../components/caseTabs/CaseContextRail.jsx';
import { TabPanel } from '../components/caseTabs/CaseParts.jsx';
import {
  buildInvestigationPacket,
  calculateRiskSignal,
  detectEvidenceGaps,
} from '../utils/caseInsights.js';

const POLL_INTERVAL_MS = 3000;
const MAX_STATUS_POLLS = 400;
const TERMINAL_STATUSES = new Set(['AWAITING_REVIEW', 'COMPLETED', 'ERROR', 'MANUAL_REVIEW']);

function statusOf(payload) {
  return textOf(payload?.workflow_status ?? payload?.status).toUpperCase();
}

function buildTabLabels({ transactionCount, evidenceCount, executionCount }) {
  return [
    { label: `Transactions (${transactionCount})`, icon: <ReceiptLongIcon fontSize="small" /> },
    { label: `Evidence (${evidenceCount})`, icon: <FindInPageIcon fontSize="small" /> },
    { label: `Audit trail (${executionCount})`, icon: <TimelineIcon fontSize="small" /> },
    { label: 'Intelligence', icon: <TimelineIcon fontSize="small" /> },
    { label: 'Narrative', icon: <DescriptionIcon fontSize="small" /> },
  ];
}

function LoadingState() {
  return (
    <Stack spacing={2} className="app-fade-in" sx={{ minHeight: '55vh' }} aria-label="Loading case">
      <Paper sx={{ p: 2 }}>
        <Stack spacing={1.25}>
          <Skeleton variant="text" width="38%" height={30} />
          <Skeleton variant="text" width="68%" />
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            <Skeleton variant="rounded" width={132} height={28} />
            <Skeleton variant="rounded" width={108} height={28} />
            <Skeleton variant="rounded" width={96} height={28} />
          </Stack>
        </Stack>
      </Paper>
      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
        <Paper sx={{ flex: 2, minWidth: 0, p: 2 }}>
          <Stack spacing={1}>
            <Skeleton variant="rounded" height={44} />
            <Skeleton variant="rounded" height={92} />
            <Skeleton variant="rounded" height={180} />
          </Stack>
        </Paper>
        <Paper sx={{ flex: 1, minWidth: 0, p: 2 }}>
          <Stack spacing={1.25}>
            <Skeleton variant="text" width="52%" height={24} />
            <Skeleton variant="rounded" height={76} />
            <Skeleton variant="rounded" height={76} />
            <Skeleton variant="rounded" height={104} />
          </Stack>
        </Paper>
      </Stack>
      <Typography variant="body2" color="text.secondary" textAlign="center">
        Loading case...
      </Typography>
    </Stack>
  );
}

function LoadErrorState({ onRetry }) {
  return (
    <ApiErrorAlert
      message="This case could not be loaded. It may not exist or the backend may be unavailable."
      onRetry={onRetry}
      showSystemStatus
    />
  );
}

/** Owns case loading, workflow polling, analyst actions, and the workbench layout. */
export default function CaseDetailPage() {
  const { identifier } = useParams();
  const navigate = useNavigate();
  const { notify } = useNotification();
  const { setCaseContext } = useOutletContext() ?? {};

  const [detail, setDetail] = useState(null);
  const [nodes, setNodes] = useState([]);
  const [workflow, setWorkflow] = useState(null);
  const [decisions, setDecisions] = useState([]);
  const [narrative, setNarrative] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState(0);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [reviewPayload, setReviewPayload] = useState(null);
  const [reviewMessage, setReviewMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [workflowBusy, setWorkflowBusy] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const pollTokenRef = useRef(0);

  useEffect(() => () => { pollTokenRef.current += 1; }, []);

  const load = useCallback(async () => {
    setLoading(true);
    const [detailResult, nodesResult, statusResult, decisionsResult, narrativeResult] =
      await Promise.allSettled([
        getCase(identifier),
        getNodes(),
        getWorkflowStatus(identifier),
        getDecisions(identifier),
        getCaseNarrative(identifier),
      ]);

    if (detailResult.status === 'fulfilled') setDetail(detailResult.value);
    else {
      setDetail(null);
      notify(safeErrorText(detailResult.reason?.message) || 'Could not load this case.', 'error');
    }
    if (nodesResult.status === 'fulfilled') setNodes(nodesResult.value);
    if (statusResult.status === 'fulfilled') setWorkflow(statusResult.value);
    else setWorkflow(null);
    if (decisionsResult.status === 'fulfilled') setDecisions(decisionsResult.value);
    else setDecisions([]);
    if (narrativeResult.status === 'fulfilled') setNarrative(narrativeResult.value);
    else setNarrative(null);
    setLoading(false);
  }, [identifier, notify]);

  useEffect(() => {
    setDetail(null);
    setWorkflow(null);
    setDecisions([]);
    setNarrative(null);
    setTab(0);
    if (setCaseContext) setCaseContext(null);
  }, [identifier, setCaseContext]);

  useEffect(() => {
    if (setCaseContext) setCaseContext(detail);
  }, [detail, setCaseContext]);

  useEffect(() => {
    load();
  }, [load]);

  const refreshLive = useCallback(async () => {
    const [detailResult, statusResult, decisionsResult, narrativeResult] =
      await Promise.allSettled([
        getCase(identifier),
        getWorkflowStatus(identifier),
        getDecisions(identifier),
        getCaseNarrative(identifier),
      ]);
    if (detailResult.status === 'fulfilled') setDetail(detailResult.value);
    if (statusResult.status === 'fulfilled') setWorkflow(statusResult.value);
    if (decisionsResult.status === 'fulfilled') setDecisions(decisionsResult.value);
    if (narrativeResult.status === 'fulfilled') setNarrative(narrativeResult.value);
  }, [identifier]);

  const workflowStatus = workflow?.workflow_status ?? detail?.workflow_status;
  const isRunning = workflowStatus === 'RUNNING';
  const isAwaitingReview = workflowStatus === 'AWAITING_REVIEW' || Boolean(workflow?.review_payload);

  useEffect(() => {
    if (!isRunning || workflowBusy) return undefined;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== 'hidden') refreshLive();
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [isRunning, refreshLive, workflowBusy]);

  const alerts = useMemo(() => asArray(detail && detail.alerts), [detail]);
  const customers = useMemo(() => asArray(detail && detail.customers), [detail]);
  const transactions = useMemo(() => asArray(detail && detail.transactions), [detail]);
  const evidence = useMemo(() => asArray(detail && detail.retrieved_evidences), [detail]);
  const findings = useMemo(() => asArray(detail && detail.agent_findings), [detail]);
  const evidenceSources = useMemo(() => [
    ...asArray(detail && detail.citations),
    ...evidence,
    ...transactions,
  ], [detail, evidence, transactions]);
  const executions = useMemo(() => asArray(detail && detail.node_executions), [detail]);
  const summaries = useMemo(() => asArray(detail && detail.evidence_summaries), [detail]);
  const decisionHistory = useMemo(() => {
    if (decisions.length > 0) return decisions;
    return asArray(detail && detail.analyst_decisions);
  }, [decisions, detail]);
  const finalNarrative = narrative || (detail && detail.case_narrative) || null;

  const completedNodes = useMemo(() => {
    const names = asArray(workflow && workflow.completed_nodes);
    executions.forEach((item) => {
      if (item && item.status === 'COMPLETED') names.push(item.node_name);
    });
    return Array.from(new Set(names.filter(Boolean)));
  }, [workflow, executions]);

  /** Re-read the case after a background run reaches a terminal state. */
  const reconcileRun = useCallback(async (statusPayload) => {
    const status = statusOf(statusPayload);
    await load();

    if (status === 'AWAITING_REVIEW' && statusPayload?.review_payload) {
      setReviewPayload(statusPayload.review_payload);
      setReviewMessage(
        statusPayload.message ?? 'The workflow paused at analyst review. Submit a decision to continue.',
      );
      setReviewOpen(true);
      notify('Investigation paused for analyst review.', 'info');
    } else if (status === 'COMPLETED') {
      setReviewOpen(false);
      setReviewPayload(null);
      setReviewMessage('');
      notify(statusPayload?.message ?? 'Investigation complete. Final report is available.', 'success');
    } else if (status === 'ERROR') {
      setReviewOpen(false);
      notify(safeErrorText(statusPayload?.error_message) || 'The investigation stopped with an error.', 'error');
    } else if (status === 'MANUAL_REVIEW') {
      setReviewOpen(false);
      notify(statusPayload?.message ?? 'Manual review is required to continue this case.', 'warning');
    }
  }, [load, notify]);

  /** The start endpoint now returns 202 immediately; poll status for the result. */
  const waitForTerminalStatus = useCallback(async () => {
    const token = ++pollTokenRef.current;
    for (let attempt = 0; attempt < MAX_STATUS_POLLS; attempt += 1) {
      await new Promise((resolve) => window.setTimeout(resolve, POLL_INTERVAL_MS));
      if (pollTokenRef.current !== token) return null;
      const statusPayload = await getWorkflowStatus(identifier);
      if (pollTokenRef.current !== token) return null;
      if (TERMINAL_STATUSES.has(statusOf(statusPayload))) return statusPayload;
    }
    throw new Error('Investigation is still running. Check the workflow status again shortly.');
  }, [identifier]);

  const handleStart = async () => {
    pollTokenRef.current += 1;
    setWorkflowBusy(true);
    try {
      const result = await startInvestigation(identifier);
      const immediate = statusOf(result);
      if (TERMINAL_STATUSES.has(immediate)) {
        await reconcileRun({ ...result, workflow_status: immediate });
      } else {
        const statusPayload = await waitForTerminalStatus();
        if (statusPayload) await reconcileRun(statusPayload);
      }
    } catch (error) {
      notify(safeErrorText(error.message) || 'Could not start the investigation.', 'error');
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleDecision = async (body) => {
    setSubmitting(true);
    try {
      const result = await submitDecision(identifier, body);
      const status = statusOf(result);
      if (status === 'AWAITING_REVIEW' && result.review_payload) {
        setReviewPayload(result.review_payload);
        setReviewMessage(
          result.message ?? 'More evidence requested. Review the updated evidence and submit another decision.',
        );
        notify('Additional evidence requested - the review dialog remains open.', 'info');
      } else if (status === 'COMPLETED') {
        setReviewOpen(false);
        setReviewPayload(null);
        setReviewMessage('');
        notify(result.message ?? 'Decision recorded. Final narrative generated.', 'success');
      } else {
        setReviewOpen(false);
        setReviewPayload(null);
        setReviewMessage('');
        notify(result?.message ?? 'Workflow stopped with an unexpected status.', 'warning');
      }
      await load();
    } catch (error) {
      notify(safeErrorText(error.message) || 'Could not submit the analyst decision.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async () => {
    pollTokenRef.current += 1;
    setWorkflowBusy(true);
    try {
      const result = await resetWorkflow(identifier);
      notify(result.message ?? 'Workflow reset.', 'success');
      setResetOpen(false);
      setReviewOpen(false);
      setReviewPayload(null);
      setReviewMessage('');
      await load();
    } catch (error) {
      notify(safeErrorText(error.message) || 'Could not reset the workflow.', 'error');
    } finally {
      setWorkflowBusy(false);
    }
  };

  const openStoredReview = () => {
    setReviewPayload(workflow?.review_payload ?? null);
    setReviewMessage('The workflow is paused at analyst review. Submit a decision to continue.');
    setReviewOpen(true);
  };

  const copyCaseNumber = async () => {
    const value = detail?.case_number ?? identifier;
    try {
      if (!navigator.clipboard) throw new Error('Clipboard API unavailable');
      await navigator.clipboard.writeText(String(value));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch (error) {
      notify('Clipboard access is unavailable in this browser.', 'warning');
    }
  };

  const downloadMarkdown = (content, suffix, message) => {
    const url = URL.createObjectURL(new Blob([content], { type: 'text/markdown;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `${detail.case_number ?? identifier}-${suffix}.md`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    notify(message, 'success');
  };

  const downloadPacket = () => {
    const packet = buildInvestigationPacket({
      detail,
      findings,
      evidence,
      transactions,
      executions,
      decisions: decisionHistory,
      narrative: finalNarrative,
      risk: calculateRiskSignal(detail),
      gaps: detectEvidenceGaps({ detail, findings, evidence, transactions }),
    });
    downloadMarkdown(packet, 'investigation-packet', 'Investigation packet downloaded.');
  };

  const downloadNarrative = () => {
    if (!finalNarrative) return;
    const section = (heading, items) => {
      const list = asArray(items);
      return list.length ? [`## ${heading}`, ...list.map((item) => `- ${textOf(item)}`), ''] : [];
    };
    const report = [
      `# Investigation Report - ${detail.case_number ?? identifier}`,
      '',
      `Case title: ${detail.title ?? '-'}`,
      `Generated: ${finalNarrative.generated_at ?? '-'}`,
      '',
      '## Narrative',
      '',
      textOf(finalNarrative.narrative_text ?? '-'),
      '',
      ...section('Analyst decision', finalNarrative.analyst_decision_summary ? [finalNarrative.analyst_decision_summary] : []),
      ...section('Facts', finalNarrative.facts),
      ...section('Indicators', finalNarrative.indicators),
      ...section('Hypotheses', finalNarrative.hypotheses),
      ...section('Citations', asArray(finalNarrative.citations).map((item, index) => citationLabel(item, index))),
    ].join('\n');

    downloadMarkdown(report, 'investigation-report', 'Investigation report downloaded.');
  };

  if (loading && !detail) return <LoadingState />;
  if (!detail) return <LoadErrorState onRetry={load} />;

  const tabLabels = buildTabLabels({
    transactionCount: transactions.length,
    evidenceCount: evidence.length,
    executionCount: executions.length,
  });

  return (
    <Stack spacing={2} className="app-fade-in" sx={{ pb: { xs: isAwaitingReview ? 9 : 0, md: 0 } }}>
      <Paper
        component="header"
        sx={{
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
          borderTopLeftRadius: 0,
          borderTopRightRadius: 0,
          bgcolor: 'background.paper',
        }}
      >
        <Stack direction="row" spacing={1.25} alignItems="center">
          <Tooltip title="Back to cases">
            <IconButton size="small" onClick={() => navigate('/cases')} aria-label="back to cases">
              <ArrowBackIcon fontSize="small" />
            </IconButton>
          </Tooltip>

          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Stack direction="row" spacing={0.75} alignItems="center" sx={{ minWidth: 0 }}>
              <Typography variant="subtitle1" noWrap>{detail.title}</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ fontFamily: MONO_FONT_FAMILY, flexShrink: 0 }}>
                {detail.case_number}
              </Typography>
              <Tooltip title={copied ? 'Copied' : 'Copy case number'}>
                <IconButton size="small" onClick={copyCaseNumber} aria-label="copy case number">
                  <ContentCopyIcon sx={{ fontSize: 15 }} />
                </IconButton>
              </Tooltip>
            </Stack>
            <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap sx={{ mt: 0.35 }}>
              <StatusChip value={workflowStatus ?? detail.workflow_status} type="workflow" />
              <StatusChip value={detail.status} type="case" />
              <StatusChip value={detail.priority} type="priority" />
              {detail.current_node && (
                <Chip size="small" variant="outlined" label={humanize(detail.current_node)} />
              )}
            </Stack>
          </Box>

          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems="stretch">
            <Tooltip title="Download a Markdown handoff packet for this case">
              <span>
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<DownloadIcon />}
                  onClick={downloadPacket}
                >
                  Packet
                </Button>
              </span>
            </Tooltip>
            {isAwaitingReview && !reviewOpen && (
              <Button size="small" variant="outlined" color="warning" startIcon={<GavelIcon />} onClick={openStoredReview}>
                Resume review
              </Button>
            )}
            <Tooltip title="Reset the workflow thread so this case can be run again">
              <span>
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<RefreshIcon />}
                  onClick={() => setResetOpen(true)}
                  disabled={workflowBusy}
                >
                  Reset
                </Button>
              </span>
            </Tooltip>
            <Button
              size="small"
              variant="contained"
              startIcon={workflowBusy ? <CircularProgress size={16} color="inherit" /> : <PlayArrowIcon />}
              onClick={handleStart}
              disabled={workflowBusy}
            >
              {workflowBusy ? 'Working...' : 'Investigate'}
            </Button>
          </Stack>
        </Stack>
        {(isRunning || workflowBusy) && (
          <LinearProgress
            sx={{ mt: 1.25 }}
            aria-label={workflowBusy ? 'Investigation in progress' : 'Investigation running'}
          />
        )}
        {workflowBusy && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
            Investigation started. This view updates automatically when the workflow finishes.
          </Typography>
        )}
      </Paper>

      {safeErrorText(workflow?.error_message) && (
        <ApiErrorAlert
          message={`Workflow error: ${safeErrorText(workflow.error_message)}`}
          onRetry={load}
          showSystemStatus
        />
      )}

      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: 'minmax(0, 8fr) minmax(300px, 4fr)' },
          gap: 2,
          alignItems: 'start',
          isolation: 'isolate',
        }}
      >
        <Stack spacing={2} sx={{ minWidth: 0 }}>
          <Paper sx={{ position: 'sticky', top: 'var(--app-utility-bar-height)', zIndex: 3, overflow: 'hidden' }}>
            <Tabs
              value={tab}
              onChange={(event, next) => setTab(next)}
              variant="scrollable"
              scrollButtons="auto"
              allowScrollButtonsMobile
              aria-label="investigation workbench sections"
            >
              {tabLabels.map((item, index) => (
                <Tab
                  key={item.label}
                  id={`workbench-tab-${index}`}
                  aria-controls={`workbench-tabpanel-${index}`}
                  label={item.label}
                  icon={item.icon}
                  iconPosition="start"
                />
              ))}
            </Tabs>
          </Paper>

          <TabPanel value={tab} index={0}>
            <CaseTransactionsTab transactions={transactions} />
          </TabPanel>
          <TabPanel value={tab} index={1}>
            <CaseEvidenceTab
              findings={findings}
              sources={evidenceSources}
              summaries={summaries}
              evidence={evidence}
            />
          </TabPanel>
          <TabPanel value={tab} index={2}>
            <CaseAuditTab
              nodes={nodes}
              completedNodes={completedNodes}
              currentNode={detail.current_node}
              executions={executions}
              workflowStatus={workflowStatus}
            />
          </TabPanel>
          <TabPanel value={tab} index={3}>
            <CaseIntelligenceTab
              identifier={identifier}
              detail={detail}
              findings={findings}
              evidence={evidence}
              transactions={transactions}
              decisions={decisionHistory}
              summaries={summaries}
              executions={executions}
              currentNode={detail.current_node}
              workflowStatus={workflowStatus}
            />
          </TabPanel>
          <TabPanel value={tab} index={4}>
            <CaseNarrativeTab narrative={finalNarrative} onDownload={downloadNarrative} />
          </TabPanel>
        </Stack>

        <CaseContextRail
          detail={detail}
          customer={customers[0] ?? null}
          alert={alerts[0] ?? null}
          nodes={nodes}
          completedNodes={completedNodes}
          findings={findings}
          evidence={evidence}
          transactions={transactions}
          decisionHistory={decisionHistory}
          workflowStatus={workflowStatus}
          isAwaitingReview={isAwaitingReview}
          onReview={openStoredReview}
        />
      </Box>

      {isAwaitingReview && !reviewOpen && (
        <Box
          sx={{
            position: 'fixed',
            bottom: 0,
            left: 0,
            right: 0,
            zIndex: 12,
            display: { xs: 'block', md: 'none' },
            px: { xs: 1.5, sm: 2.5 },
            pb: { xs: 1.5, sm: 2 },
            bgcolor: 'background.paper',
            borderTop: '1px solid',
            borderColor: 'divider',
            boxShadow: '0 -4px 16px rgba(15, 23, 42, 0.08)',
          }}
        >
          <Stack direction="row" spacing={1} alignItems="center">
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant="caption" color="text.secondary" display="block">
                {detail.case_number}
              </Typography>
              <Typography variant="body2" sx={{ fontWeight: 700 }}>
                Human review required
              </Typography>
            </Box>
            <Button
              variant="contained"
              color="warning"
              startIcon={<GavelIcon />}
              onClick={openStoredReview}
            >
              Review &amp; Decide
            </Button>
          </Stack>
        </Box>
      )}

      <AnalystReviewDialog
        open={reviewOpen}
        onClose={() => { setReviewOpen(false); setReviewMessage(''); }}
        payload={reviewPayload}
        onSubmit={handleDecision}
        submitting={submitting}
        reviewMessage={reviewMessage}
      />

      <ConfirmDialog
        open={resetOpen}
        title="Reset workflow?"
        description={`This forgets the live investigation thread for ${detail.case_number} and clears its persisted state. The case can be started again from alert intake, and recorded analyst decisions remain in the audit trail.`}
        confirmLabel="Reset workflow"
        severity="warning"
        busy={workflowBusy}
        onConfirm={handleReset}
        onClose={() => setResetOpen(false)}
      />
    </Stack>
  );
}
