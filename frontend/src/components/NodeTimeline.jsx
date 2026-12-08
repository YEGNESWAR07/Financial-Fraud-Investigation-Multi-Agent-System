import React, { useMemo, useState } from 'react';
import {
  Box,
  Button,
  Chip,
  Popover,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import GavelIcon from '@mui/icons-material/Gavel';
import LoopIcon from '@mui/icons-material/Loop';
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutline';
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import StatusChip from './StatusChip.jsx';
import {
  formatDateTime,
  formatDuration,
  humanize,
  safeErrorText,
  textOf,
} from '../utils/format.js';

export const WORKFLOW_NODES = [
  'alert_intake',
  'entity_resolution',
  'policy_retrieval',
  'transaction_analysis',
  'pattern_analysis',
  'verifier',
  'evidence_summary',
  'analyst_review',
  'narrative',
];

function toneFor(node, execution, completed, currentNode) {
  const status = textOf(execution?.status).toUpperCase();
  if (status === 'FAILED') {
    return { label: 'Failed', tone: 'error', Icon: ErrorOutlineIcon };
  }
  if (status === 'MANUAL_REVIEW') {
    return { label: 'Manual', tone: 'warning', Icon: WarningAmberIcon };
  }
  if (completed.has(node)) {
    return { label: 'Complete', tone: 'success', Icon: CheckCircleOutlineIcon };
  }
  if (node === currentNode) {
    return { label: 'Current', tone: 'info', Icon: PlayCircleOutlineIcon };
  }
  return { label: 'Pending', tone: 'default', Icon: RadioButtonUncheckedIcon };
}

function DetailRow({ label, children }) {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between', gap: 2, py: 0.35 }}>
      <Typography variant="caption" color="text.secondary" sx={{ flexShrink: 0 }}>
        {label}
      </Typography>
      <Typography variant="caption" sx={{ textAlign: 'right', minWidth: 0, wordBreak: 'break-word' }}>
        {children ?? '-'}
      </Typography>
    </Box>
  );
}

function ExecutionDetails({ execution }) {
  if (!execution) {
    return (
      <Typography variant="body2" color="text.secondary">
        No execution has been recorded for this node yet.
      </Typography>
    );
  }
  const error = safeErrorText(execution.error_message);
  return (
    <Stack spacing={0.5}>
      <DetailRow label="Status">
        <StatusChip value={execution.status ?? 'STARTED'} size="small" />
      </DetailRow>
      <DetailRow label="Started">{formatDateTime(execution.started_at)}</DetailRow>
      <DetailRow label="Completed">{formatDateTime(execution.completed_at)}</DetailRow>
      <DetailRow label="Duration">
        {formatDuration(execution.started_at, execution.completed_at)}
      </DetailRow>
      <DetailRow label="Validation">{textOf(execution.validation_result) || '-'}</DetailRow>
      <DetailRow label="Routing">{textOf(execution.routing_decision) || '-'}</DetailRow>
      {error && (
        <Box sx={{ mt: 0.5, p: 1, borderRadius: 1, bgcolor: 'background.recessed' }}>
          <Typography variant="caption" color="error">
            {error}
          </Typography>
        </Box>
      )}
    </Stack>
  );
}

/** Compact nine-node pipeline with human gate, review loop, and exception branches. */
export default function NodeTimeline({
  nodes = WORKFLOW_NODES,
  completedNodes = [],
  currentNode,
  executions = [],
  workflowStatus,
  title = 'Investigation Workflow',
  subtitle = 'Mandatory node order - every case follows this pipeline.',
}) {
  const [anchorEl, setAnchorEl] = useState(null);
  const [popover, setPopover] = useState(null);

  const spine = nodes.length ? nodes : WORKFLOW_NODES;
  const safeExecutions = useMemo(() => Array.isArray(executions) ? executions : [], [executions]);
  const executionByNode = useMemo(() => {
    const map = new Map();
    safeExecutions.forEach((item) => {
      if (item && item.node_name) map.set(item.node_name, item);
    });
    return map;
  }, [safeExecutions]);

  const completed = useMemo(() => {
    const set = new Set(Array.isArray(completedNodes) ? completedNodes.filter(Boolean) : []);
    safeExecutions.forEach((item) => {
      if (item && item.status === 'COMPLETED') set.add(item.node_name);
    });
    return set;
  }, [completedNodes, safeExecutions]);

  const completedCount = spine.filter((node) => completed.has(node)).length;
  const isRunning = textOf(workflowStatus).toUpperCase() === 'RUNNING';
  const loopExecutions = safeExecutions.filter((item) => {
    const value = `${textOf(item?.routing_decision)} ${textOf(item?.next_node)}`.toUpperCase();
    return value.includes('REQUEST') || value.includes('POLICY_RETRIEVAL');
  });
  const errorExecutions = safeExecutions.filter((item) => textOf(item?.status).toUpperCase() === 'FAILED');
  const manualExecutions = safeExecutions.filter(
    (item) => textOf(item?.status).toUpperCase() === 'MANUAL_REVIEW',
  );
  const manualFromWorkflow = textOf(workflowStatus).toUpperCase() === 'MANUAL_REVIEW';
  const manualBranches = manualExecutions.length
    ? manualExecutions
    : manualFromWorkflow
      ? [{
          node_name: currentNode ?? 'analyst_review',
          status: 'MANUAL_REVIEW',
          validation_result: 'Manual review required',
          started_at: null,
          completed_at: null,
        }]
      : [];

  const openNode = (event, node) => {
    setAnchorEl(event.currentTarget);
    setPopover({ kind: 'node', node, execution: executionByNode.get(node) ?? null });
  };

  const openExceptions = (event, kind) => {
    setAnchorEl(event.currentTarget);
    setPopover({ kind, items: kind === 'error' ? errorExecutions : manualBranches });
  };

  const closePopover = () => {
    setAnchorEl(null);
    setPopover(null);
  };

  return (
    <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: '10px', bgcolor: 'background.paper' }}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={1}
        alignItems={{ sm: 'center' }}
        justifyContent="space-between"
        sx={{ px: 2, pt: 2, pb: 1 }}
      >
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="subtitle1">{title}</Typography>
          <Typography variant="caption" color="text.secondary">
            {subtitle}
          </Typography>
        </Box>
        <Chip
          size="small"
          variant="outlined"
          color={completedCount === spine.length ? 'success' : 'default'}
          label={`${completedCount}/${spine.length} nodes`}
          sx={{ alignSelf: { xs: 'flex-start', sm: 'center' } }}
        />
      </Stack>

      <Box
        aria-label="Investigation pipeline"
        sx={{
          display: 'flex',
          alignItems: 'stretch',
          flexWrap: 'wrap',
          gap: 0.75,
          px: 2,
          py: 1.5,
        }}
      >
        {spine.map((node, index) => {
          const execution = executionByNode.get(node);
          const state = toneFor(node, execution, completed, currentNode);
          const StateIcon = state.Icon;
          const isHumanGate = node === 'analyst_review';
          return (
            <React.Fragment key={node}>
              <Box
                component="button"
                type="button"
                onClick={(event) => openNode(event, node)}
                aria-label={`${humanize(node)}: ${state.label}. Open execution details.`}
                aria-haspopup="dialog"
                sx={{
                  position: 'relative',
                  flex: '1 1 82px',
                  minWidth: 82,
                  maxWidth: 140,
                  p: 1,
                  textAlign: 'left',
                  font: 'inherit',
                  color: 'inherit',
                  cursor: 'pointer',
                  border: '1px solid',
                  borderColor: state.tone === 'default' ? 'divider' : `${state.tone}.main`,
                  borderRadius: '8px',
                  bgcolor: state.tone === 'default' ? 'background.recessed' : 'background.paper',
                  transition: 'border-color 180ms cubic-bezier(0.2, 0.8, 0.2, 1), background-color 180ms cubic-bezier(0.2, 0.8, 0.2, 1)',
                  '&:hover': { borderColor: 'primary.main', bgcolor: 'background.paper' },
                  '&::after': {
                    content: '""',
                    position: 'absolute',
                    inset: -2,
                    borderRadius: '10px',
                    border: '1px solid',
                    borderColor: 'info.main',
                    pointerEvents: 'none',
                    opacity: 0,
                    animation: isRunning && state.label === 'Current'
                      ? 'nodePulseRing 1.8s cubic-bezier(0.2, 0.8, 0.2, 1) infinite'
                      : 'none',
                  },
                }}
              >
                <Stack direction="row" alignItems="center" spacing={0.5} sx={{ mb: 0.5 }}>
                  <StateIcon sx={{ fontSize: 14, color: `${state.tone}.main` }} />
                  <Typography variant="caption" color="text.secondary" sx={{ fontSize: '0.65rem' }}>
                    {String(index + 1).padStart(2, '0')}
                  </Typography>
                </Stack>
                <Typography
                  variant="caption"
                  sx={{ display: 'block', fontWeight: 700, lineHeight: 1.25, fontSize: '0.72rem' }}
                >
                  {humanize(node)}
                </Typography>
                <Typography variant="caption" color={`${state.tone}.main`} sx={{ fontSize: '0.66rem' }}>
                  {state.label}
                </Typography>
                {isHumanGate && (
                  <Box
                    aria-label="Human gate"
                    sx={{
                      mt: 0.75,
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 0.35,
                      px: 0.5,
                      py: 0.15,
                      borderRadius: '4px',
                      bgcolor: 'warning.main',
                      color: 'warning.contrastText',
                    }}
                  >
                    <GavelIcon sx={{ fontSize: 11 }} />
                    <Typography component="span" sx={{ fontSize: '0.6rem', fontWeight: 700, letterSpacing: '0.04em' }}>
                      HUMAN GATE
                    </Typography>
                  </Box>
                )}
              </Box>
              {index < spine.length - 1 && (
                <Box
                  aria-hidden="true"
                  sx={{ display: { xs: 'none', sm: 'flex' }, alignItems: 'center', color: 'text.disabled' }}
                >
                  <ArrowForwardIcon sx={{ fontSize: 16 }} />
                </Box>
              )}
            </React.Fragment>
          );
        })}
      </Box>

      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 1,
          flexWrap: 'wrap',
          px: 2,
          pb: 2,
        }}
      >
        <Tooltip
          title={`${loopExecutions.length} request${loopExecutions.length === 1 ? '' : 's'} recorded. More evidence returns to Policy Retrieval before the analyst decides again.`}
        >
          <Button
            size="small"
            variant="outlined"
            color="secondary"
            startIcon={<LoopIcon sx={{ transform: 'scaleX(-1)' }} />}
            onClick={(event) => openExceptions(event, 'loop')}
            sx={{ fontSize: '0.72rem' }}
          >
            Request More Evidence
            <ArrowBackIcon sx={{ fontSize: 13, ml: 0.5 }} />
            Policy Retrieval
          </Button>
        </Tooltip>

        <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap>
          <Button
            size="small"
            variant="outlined"
            color="error"
            startIcon={<ErrorOutlineIcon />}
            onClick={(event) => openExceptions(event, 'error')}
            disabled={errorExecutions.length === 0}
            sx={{ fontSize: '0.72rem' }}
          >
            Error branch ({errorExecutions.length})
          </Button>
          <Button
            size="small"
            variant="outlined"
            color="warning"
            startIcon={<WarningAmberIcon />}
            onClick={(event) => openExceptions(event, 'manual')}
            disabled={manualBranches.length === 0}
            sx={{ fontSize: '0.72rem' }}
          >
            Manual review ({manualBranches.length})
          </Button>
        </Stack>
      </Box>

      <Popover
        open={Boolean(anchorEl && popover)}
        anchorEl={anchorEl}
        onClose={closePopover}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
        transformOrigin={{ vertical: 'top', horizontal: 'left' }}
        slotProps={{ paper: { sx: { width: { xs: 300, sm: 380 }, p: 2 } } }}
      >
        {popover?.kind === 'node' && (
          <Stack spacing={1}>
            <Typography variant="subtitle2">{humanize(popover.node)}</Typography>
            <ExecutionDetails execution={popover.execution} />
          </Stack>
        )}
        {popover?.kind === 'loop' && (
          <Stack spacing={1}>
            <Typography variant="subtitle2">More evidence loop</Typography>
            <Typography variant="body2" color="text.secondary">
              Analyst review routes back to Policy Retrieval and the mandatory spine runs from that point.
            </Typography>
            {loopExecutions.length === 0 ? (
              <Typography variant="caption" color="text.secondary">
                No loop has been requested in this execution yet.
              </Typography>
            ) : (
              loopExecutions.map((item, index) => (
                <Box key={`${textOf(item.node_name)}-${index}`} sx={{ borderTop: '1px solid', borderColor: 'divider', pt: 1 }}>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {humanize(item.node_name)}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    Duration {formatDuration(item.started_at, item.completed_at)} - Validation {textOf(item.validation_result) || '-'}
                  </Typography>
                </Box>
              ))
            )}
          </Stack>
        )}
        {(popover?.kind === 'error' || popover?.kind === 'manual') && (
          <Stack spacing={1}>
            <Typography variant="subtitle2">
              {popover.kind === 'error' ? 'Error branch' : 'Manual review branch'}
            </Typography>
            {popover.items.length === 0 ? (
              <Typography variant="body2" color="text.secondary">
                No exceptions of this type were recorded.
              </Typography>
            ) : (
              popover.items.map((item, index) => (
                <Box
                  key={`${textOf(item.node_name)}-${textOf(item.started_at)}-${index}`}
                  sx={{ borderTop: index ? '1px solid' : 'none', borderColor: 'divider', pt: index ? 1 : 0 }}
                >
                  <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: 0.5 }}>
                    <StatusChip value={item.status ?? 'STARTED'} size="small" />
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>
                      {humanize(item.node_name)}
                    </Typography>
                  </Stack>
                  <Typography variant="caption" color="text.secondary" display="block">
                    Duration {formatDuration(item.started_at, item.completed_at)}
                  </Typography>
                  <Typography variant="caption" color="text.secondary" display="block">
                    Validation {textOf(item.validation_result) || '-'}
                  </Typography>
                  {safeErrorText(item.error_message) && (
                    <Typography variant="caption" color="error" display="block" sx={{ mt: 0.5 }}>
                      {safeErrorText(item.error_message)}
                    </Typography>
                  )}
                </Box>
              ))
            )}
          </Stack>
        )}
      </Popover>
    </Box>
  );
}
