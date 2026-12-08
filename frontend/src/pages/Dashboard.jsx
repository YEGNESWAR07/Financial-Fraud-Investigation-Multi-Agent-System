import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link as RouterLink, useNavigate } from 'react-router-dom';
import {
  Box,
  Button,
  ButtonBase,
  Chip,
  CircularProgress,
  FormControl,
  IconButton,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tooltip,
  Typography,
} from '@mui/material';
import { useTheme } from '@mui/material/styles';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import FolderOpenIcon from '@mui/icons-material/FolderOpen';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import RefreshIcon from '@mui/icons-material/Refresh';
import ScheduleIcon from '@mui/icons-material/Schedule';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import {
  getCaseExecutions,
  getDashboardSeverityMix,
  getDashboardStats,
  getHealth,
  getNodes,
  getWorkflowStatus,
  listCases,
  loadData,
} from '../api/client.js';
import { useNotification } from '../context/NotificationContext.jsx';
import { asArray, formatDateTime, humanize, safeErrorText } from '../utils/format.js';
import { isControlTarget } from '../utils/dom.js';
import { SEVERITY_KEYS, severityPalette } from '../utils/severity.js';
import StatCard from '../components/StatCard.jsx';
import StatusChip from '../components/StatusChip.jsx';
import EmptyState from '../components/EmptyState.jsx';
import NodeTimeline, { WORKFLOW_NODES } from '../components/NodeTimeline.jsx';

const REFRESH_MS = 5000;
const ACTIVE_STATUSES = ['RUNNING', 'AWAITING_REVIEW', 'MANUAL_REVIEW', 'ERROR'];

function identifierFor(caseItem) {
  return caseItem?.id ?? caseItem?.case_number ?? '';
}

export default function Dashboard() {
  const navigate = useNavigate();
  const theme = useTheme();
  const severityColors = severityPalette(theme.palette.mode);
  const { notify } = useNotification();
  const [stats, setStats] = useState(null);
  const [cases, setCases] = useState([]);
  const [nodes, setNodes] = useState([]);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedCaseId, setSelectedCaseId] = useState('');
  const [liveStatus, setLiveStatus] = useState(null);
  const [executions, setExecutions] = useState([]);
  const [workflowLoading, setWorkflowLoading] = useState(false);
  const [severityCounts, setSeverityCounts] = useState({ CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 });
  const [lastSuccessfulRefreshAt, setLastSuccessfulRefreshAt] = useState(null);
  const [silentRefreshFailures, setSilentRefreshFailures] = useState(0);
  const [manualRefreshFailed, setManualRefreshFailed] = useState(false);
  const [loadingData, setLoadingData] = useState(false);
  const [pageVisible, setPageVisible] = useState(() => typeof document === 'undefined' || document.visibilityState !== 'hidden');
  const userPickedCase = useRef(false);

  const recordRefresh = useCallback((succeeded, silent) => {
    if (succeeded) {
      setLastSuccessfulRefreshAt(new Date());
      setSilentRefreshFailures(0);
      setManualRefreshFailed(false);
    } else if (silent) {
      setSilentRefreshFailures((count) => count + 1);
    } else {
      setManualRefreshFailed(true);
    }
  }, []);

  const load = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      const [statsResult, casesResult, nodesResult, healthResult] = await Promise.allSettled([
        getDashboardStats(),
        listCases(),
        getNodes(),
        getHealth(),
      ]);

      if (statsResult.status === 'fulfilled') setStats(statsResult.value);
      else if (!silent) notify(safeErrorText(statsResult.reason?.message) || 'Could not load dashboard statistics.', 'error');

      if (casesResult.status === 'fulfilled') setCases(casesResult.value);
      else if (!silent) notify(safeErrorText(casesResult.reason?.message) || 'Could not load cases.', 'error');

      if (nodesResult.status === 'fulfilled') setNodes(nodesResult.value);
      else if (!silent) notify(safeErrorText(nodesResult.reason?.message) || 'Could not load workflow nodes.', 'error');

      setHealth(healthResult.status === 'fulfilled' ? healthResult.value : null);
      if (!silent) setLoading(false);
      return [statsResult, casesResult, nodesResult, healthResult].every((result) => result.status === 'fulfilled');
    },
    [notify],
  );

  const handleLoadData = useCallback(async () => {
    setLoadingData(true);
    try {
      const result = await loadData();
      notify(result.message ?? 'Synthetic cases are available.', 'success');
      await load(false);
    } catch (error) {
      notify(safeErrorText(error.message) || 'Could not load synthetic cases.', 'error');
    } finally {
      setLoadingData(false);
    }
  }, [load, notify]);

  const loadWorkflow = useCallback(
    async (silent = false) => {
      if (!selectedCaseId) return true;
      if (!silent) setWorkflowLoading(true);
      const [statusResult, executionsResult] = await Promise.allSettled([
        getWorkflowStatus(selectedCaseId),
        getCaseExecutions(selectedCaseId),
      ]);

      if (statusResult.status === 'fulfilled') setLiveStatus(statusResult.value);
      else if (!silent) notify(safeErrorText(statusResult.reason?.message) || 'Could not load live workflow status.', 'error');

      if (executionsResult.status === 'fulfilled') setExecutions(executionsResult.value);
      else if (!silent) notify(safeErrorText(executionsResult.reason?.message) || 'Could not load node history.', 'error');

      if (!silent) setWorkflowLoading(false);
      return statusResult.status === 'fulfilled' && executionsResult.status === 'fulfilled';
    },
    [notify, selectedCaseId],
  );

  const loadSeverity = useCallback(
    async (silent = false) => {
      try {
        setSeverityCounts(await getDashboardSeverityMix());
        return true;
      } catch (error) {
        if (!silent) {
          notify(safeErrorText(error.message) || 'Could not load the alert severity mix.', 'error');
        }
        return false;
      }
    },
    [notify],
  );

  const refreshAll = useCallback(
    async (silent = true) => {
      const [dataOk, workflowOk, severityOk] = await Promise.all([
        load(silent),
        loadWorkflow(silent),
        loadSeverity(silent),
      ]);
      recordRefresh(dataOk && workflowOk && severityOk, silent);
    },
    [load, loadWorkflow, loadSeverity, recordRefresh],
  );

  useEffect(() => {
    let active = true;
    Promise.all([load(false), loadSeverity(false)]).then(([dataOk, severityOk]) => {
      if (active) recordRefresh(dataOk && severityOk, false);
    });
    return () => {
      active = false;
    };
  }, [load, loadSeverity, recordRefresh]);

  useEffect(() => {
    const tick = () => {
      if (document.visibilityState !== 'hidden') refreshAll(true);
    };
    let timer = null;
    const start = () => {
      if (timer === null && document.visibilityState !== 'hidden') {
        timer = window.setInterval(tick, REFRESH_MS);
      }
    };
    const stop = () => {
      if (timer !== null) {
        window.clearInterval(timer);
        timer = null;
      }
    };
    const handleVisibility = () => {
      const visible = document.visibilityState !== 'hidden';
      setPageVisible(visible);
      if (visible) {
        tick();
        start();
      } else {
        stop();
      }
    };

    start();
    document.addEventListener('visibilitychange', handleVisibility);
    return () => {
      stop();
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, [refreshAll]);

  useEffect(() => {
    if (!cases.length || userPickedCase.current) return;
    const preferredCase =
      cases.find((item) => ACTIVE_STATUSES.includes(item.workflow_status)) ?? cases[0];
    const nextId = identifierFor(preferredCase);
    setSelectedCaseId((current) => (current === nextId ? current : nextId));
  }, [cases]);

  useEffect(() => {
    if (!selectedCaseId) {
      setLiveStatus(null);
      setExecutions([]);
      return;
    }
    loadWorkflow();
  }, [loadWorkflow, selectedCaseId]);

  const selectedCase = useMemo(
    () => cases.find((item) => identifierFor(item) === selectedCaseId) ?? null,
    [cases, selectedCaseId],
  );

  const statCards = [
    { title: 'Total cases', value: stats?.total_cases ?? 0, subtitle: 'In the inventory', icon: FolderOpenIcon, color: 'primary' },
    { title: 'Active', value: stats?.pending_cases ?? 0, subtitle: 'Running or awaiting review', icon: ScheduleIcon, color: 'info' },
    { title: 'Completed', value: stats?.completed_cases ?? 0, subtitle: 'Reports generated', icon: CheckCircleOutlineIcon, color: 'success' },
    { title: 'Exceptions', value: stats?.error_cases ?? 0, subtitle: 'Error or manual review', icon: ErrorOutlineIcon, color: 'error' },
    { title: 'Alerts', value: stats?.alert_count ?? 0, subtitle: 'Ingested alerts', icon: WarningAmberIcon, color: 'warning' },
  ];

  const liveWorkflowStatus = liveStatus?.workflow_status ?? selectedCase?.workflow_status ?? 'PENDING';
  const currentNode = liveStatus?.current_node ?? selectedCase?.current_node ?? null;
  const completedNodeNames = new Set([
    ...asArray(liveStatus?.completed_nodes),
    ...executions.filter((item) => item.status === 'COMPLETED').map((item) => item.node_name),
  ]);
  const queueCases = useMemo(() => {
    const rank = (item) => (ACTIVE_STATUSES.includes(item?.workflow_status) ? 0 : 1);
    return [...cases].sort((a, b) => rank(a) - rank(b)).slice(0, 8);
  }, [cases]);

  const severityTotal = SEVERITY_KEYS.reduce((sum, key) => sum + (severityCounts[key] ?? 0), 0);
  const stale = silentRefreshFailures > 0 || manualRefreshFailed;
  const staleDetail = lastSuccessfulRefreshAt
    ? `Last successful refresh: ${formatDateTime(lastSuccessfulRefreshAt)}. Failed silent refreshes: ${silentRefreshFailures}.`
    : `No successful refresh yet. Failed silent refreshes: ${silentRefreshFailures}.`;

  return (
    <Stack spacing={2.5} className="app-fade-in">
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} alignItems={{ sm: 'flex-end' }} justifyContent="space-between">
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="h5">Investigation command</Typography>
          <Typography variant="caption" color="text.secondary">
            Synthetic case data - every decision remains with a human analyst.
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
          <Chip
            size="small"
            color={pageVisible ? 'success' : 'default'}
            variant="outlined"
            label={pageVisible ? 'Live - 5s refresh' : 'Refresh paused - tab hidden'}
          />
          {stale && (
            <Tooltip title={staleDetail}>
              <Chip
                size="small"
                color="warning"
                variant="outlined"
                label="Data may be stale"
                aria-label="Data may be stale"
              />
            </Tooltip>
          )}
          <Chip
            size="small"
            variant="outlined"
            color={health?.status === 'healthy' ? 'success' : 'default'}
            label={`API ${health?.status ?? 'checking'}`}
          />
          <Button
            size="small"
            startIcon={<RefreshIcon />}
            onClick={() => refreshAll(false)}
            disabled={loading || workflowLoading}
          >
            Refresh
          </Button>
        </Stack>
      </Stack>

      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: 'minmax(0, 8fr) minmax(300px, 4fr)' },
          gap: 2,
          alignItems: 'start',
        }}
      >
        <Stack spacing={2} sx={{ minWidth: 0 }}>
          <Paper sx={{ overflow: 'hidden' }}>
            <Stack
              direction={{ xs: 'column', sm: 'row' }}
              spacing={1}
              alignItems={{ sm: 'center' }}
              justifyContent="space-between"
              sx={{ px: 2, py: 1.75, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.recessed' }}
            >
              <Box>
                <Typography variant="subtitle1">Investigation queue</Typography>
                <Typography variant="caption" color="text.secondary">
                  Active cases first - select a case number link or click a row to inspect its pipeline.
                </Typography>
              </Box>
              <Button size="small" endIcon={<ArrowForwardIcon />} onClick={() => navigate('/cases')}>
                All cases
              </Button>
            </Stack>
            <TableContainer>
              <Table size="small" stickyHeader>
                <TableHead>
                  <TableRow>
                    <TableCell>Case</TableCell>
                    <TableCell>Title</TableCell>
                    <TableCell>Priority</TableCell>
                    <TableCell>Workflow</TableCell>
                    <TableCell sx={{ display: { xs: 'none', md: 'table-cell' } }}>Current node</TableCell>
                    <TableCell sx={{ display: { xs: 'none', md: 'table-cell' } }}>Updated</TableCell>
                    <TableCell align="right">Open</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {loading && cases.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={7} align="center">
                        <Stack direction="row" spacing={1.5} alignItems="center" justifyContent="center" sx={{ py: 4 }}>
                          <CircularProgress size={18} />
                          <Typography variant="body2" color="text.secondary">Loading cases...</Typography>
                        </Stack>
                      </TableCell>
                    </TableRow>
                  ) : cases.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={7} sx={{ p: 0 }}>
                        <EmptyState
                          title="No cases in the inventory"
                          description="Load the synthetic case set to populate the queue, or upload your own CSV files from the Cases page."
                          primaryLabel="Load Synthetic Cases"
                          onPrimary={handleLoadData}
                          primaryDisabled={loadingData}
                          secondaryLabel="Upload CSV"
                          secondaryTo="/cases?upload=1"
                        />
                      </TableCell>
                    </TableRow>
                  ) : (
                    queueCases.map((item) => (
                      <TableRow
                        key={identifierFor(item)}
                        hover
                        selected={identifierFor(item) === selectedCaseId}
                        onClick={(event) => {
                          if (isControlTarget(event)) return;
                          userPickedCase.current = true;
                          setSelectedCaseId(identifierFor(item));
                        }}
                        sx={{ cursor: 'pointer' }}
                      >
                        <TableCell>
                          <ButtonBase
                            component={RouterLink}
                            to={`/cases/${encodeURIComponent(identifierFor(item))}`}
                            onClick={(event) => event.stopPropagation()}
                            aria-label={`Open case ${item.case_number}`}
                            sx={{
                              fontFamily: 'monospace',
                              fontWeight: 700,
                              color: 'primary.main',
                              textDecoration: 'underline',
                              textUnderlineOffset: '3px',
                              borderRadius: 1,
                              px: 0.25,
                              mx: -0.25,
                            }}
                          >
                            {item.case_number}
                          </ButtonBase>
                        </TableCell>
                        <TableCell sx={{ maxWidth: 260 }}>
                          <Typography variant="body2" noWrap>{item.title}</Typography>
                        </TableCell>
                        <TableCell><StatusChip value={item.priority} type="priority" /></TableCell>
                        <TableCell><StatusChip value={item.workflow_status} type="workflow" /></TableCell>
                        <TableCell sx={{ display: { xs: 'none', md: 'table-cell' } }}>
                          {item.current_node ? humanize(item.current_node) : 'Not started'}
                        </TableCell>
                        <TableCell sx={{ display: { xs: 'none', md: 'table-cell' } }}>
                          <Typography variant="caption" color="text.secondary">
                            {formatDateTime(item.updated_at)}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Tooltip title={`Open ${item.case_number}`}>
                            <IconButton
                              component={RouterLink}
                              to={`/cases/${encodeURIComponent(identifierFor(item))}`}
                              size="small"
                              aria-label={`Investigate ${item.case_number}`}
                              onClick={(event) => event.stopPropagation()}
                              sx={{ border: '1px solid', borderColor: 'divider', borderRadius: '7px', color: 'primary.main' }}
                            >
                              <ArrowForwardIcon sx={{ fontSize: 16 }} />
                            </IconButton>
                          </Tooltip>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>

          <NodeTimeline
            nodes={nodes.length ? nodes : WORKFLOW_NODES}
            completedNodes={[...completedNodeNames]}
            currentNode={currentNode}
            executions={executions}
            workflowStatus={liveWorkflowStatus}
            subtitle={`Live progress for ${selectedCase?.case_number ?? 'the selected case'}.`}
          />

          {safeErrorText(liveStatus?.error_message) && (
            <Typography variant="body2" color="error">
              {safeErrorText(liveStatus.error_message)}
            </Typography>
          )}
        </Stack>

        <Stack
          spacing={2}
          sx={{
            minWidth: 0,
            position: { lg: 'sticky' },
            top: 'var(--dashboard-sidebar-offset)',
            alignSelf: 'start',
            maxHeight: { lg: 'calc(100vh - var(--dashboard-sidebar-offset) - 16px)' },
            overflowY: { lg: 'auto' },
            pr: { lg: 0.5 },
            zIndex: 1,
          }}
        >
          <Paper sx={{ p: 2 }}>
            <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mb: 1.25 }}>
              Case metrics
            </Typography>
            <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 1 }}>
              {statCards.map((card) => (
                <Box key={card.title} sx={{ gridColumn: card.title === 'Alerts' ? 'span 2' : 'auto' }}>
                  <StatCard {...card} loading={loading} />
                </Box>
              ))}
            </Box>
          </Paper>

          <Paper sx={{ p: 2 }}>
            <Stack direction="row" justifyContent="space-between" alignItems="baseline" sx={{ mb: 1.25 }}>
              <Typography variant="subtitle2">Alert severity mix</Typography>
              <Typography variant="caption" color="text.secondary">
                {severityTotal} alert{severityTotal === 1 ? '' : 's'}
              </Typography>
            </Stack>
            <Box
              role="img"
              aria-label={`Alert severity mix: ${SEVERITY_KEYS.map((key) => `${key} ${severityCounts[key] ?? 0}`).join(', ')}`}
              sx={{
                display: 'flex',
                height: 10,
                borderRadius: 999,
                overflow: 'hidden',
                bgcolor: 'background.recessed',
              }}
            >
              {SEVERITY_KEYS.map((key) => {
                const count = severityCounts[key] ?? 0;
                const width = severityTotal ? (count / severityTotal) * 100 : 0;
                return (
                  <Tooltip key={key} title={`${key}: ${count}`}>
                    <Box
                      role="meter"
                      aria-label={`${key} alerts`}
                      aria-valuenow={count}
                      aria-valuemin={0}
                      aria-valuemax={severityTotal}
                      sx={{
                        width: `${width}%`,
                        bgcolor: severityColors[key].bar,
                        transition: 'width 0.2s ease',
                      }}
                    />
                  </Tooltip>
                );
              })}
            </Box>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', gap: 0.5, mt: 1.25 }}>
              {SEVERITY_KEYS.map((key) => (
                <Stack key={key} spacing={0.25} sx={{ minWidth: 0 }}>
                  <Typography
                    variant="caption"
                    color={severityColors[key].text}
                    sx={{ fontSize: '0.62rem', fontWeight: 700 }}
                  >
                    {key.slice(0, 3)}
                  </Typography>
                  <Typography variant="body2" sx={{ fontFamily: 'monospace' }}>
                    {severityCounts[key] ?? 0}
                  </Typography>
                </Stack>
              ))}
            </Box>
          </Paper>

          <Paper sx={{ p: 2 }}>
            <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mb: 1.25 }}>
              Quick case launcher
            </Typography>
            <FormControl size="small" fullWidth sx={{ mb: 1.5 }}>
              <InputLabel id="quick-case-label">Select case</InputLabel>
              <Select
                labelId="quick-case-label"
                label="Select case"
                value={cases.length ? selectedCaseId : ''}
                disabled={cases.length === 0}
                onChange={(event) => {
                  userPickedCase.current = true;
                  setSelectedCaseId(event.target.value);
                }}
              >
                {cases.length === 0 ? (
                  <MenuItem value="" disabled>No cases available</MenuItem>
                ) : (
                  cases.map((item) => (
                    <MenuItem key={identifierFor(item)} value={identifierFor(item)}>
                      {item.case_number} - {item.title}
                    </MenuItem>
                  ))
                )}
              </Select>
            </FormControl>
            <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1.5 }}>
              <StatusChip value={liveWorkflowStatus} type="workflow" />
              <Chip
                size="small"
                variant="outlined"
                label={currentNode ? humanize(currentNode) : 'Not started'}
              />
            </Stack>
            <Button
              fullWidth
              variant="contained"
              startIcon={<PlayArrowIcon />}
              endIcon={<ArrowForwardIcon />}
              onClick={() => navigate(`/cases/${encodeURIComponent(selectedCaseId)}`)}
              disabled={!selectedCaseId}
            >
              Open workbench
            </Button>
          </Paper>
        </Stack>
      </Box>
    </Stack>
  );
}
