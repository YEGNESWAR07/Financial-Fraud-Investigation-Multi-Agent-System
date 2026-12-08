import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link as RouterLink, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Box,
  Button,
  ButtonBase,
  Chip,
  CircularProgress,
  Collapse,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  InputAdornment,
  MenuItem,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import BookmarkAddIcon from '@mui/icons-material/BookmarkAdd';
import DeleteIcon from '@mui/icons-material/Delete';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import FolderOpenIcon from '@mui/icons-material/FolderOpen';
import PublishIcon from '@mui/icons-material/Publish';
import RefreshIcon from '@mui/icons-material/Refresh';
import SearchIcon from '@mui/icons-material/Search';
import { getDataStats, listCases, loadData, uploadCaseData } from '../api/client.js';
import { useNotification } from '../context/NotificationContext.jsx';
import { formatDateTime, safeErrorText } from '../utils/format.js';
import { isControlTarget } from '../utils/dom.js';
import { loadSavedViews, persistSavedViews } from '../utils/savedViews.js';
import StatusChip from '../components/StatusChip.jsx';
import EmptyState from '../components/EmptyState.jsx';

const STATUS_OPTIONS = [
  'ALL',
  'PENDING',
  'RUNNING',
  'AWAITING_REVIEW',
  'COMPLETED',
  'ERROR',
  'MANUAL_REVIEW',
];

const PRIORITY_OPTIONS = ['ALL', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'];

export default function CasesPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { notify } = useNotification();
  const [cases, setCases] = useState([]);
  const [dataStats, setDataStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadingData, setLoadingData] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [lastUpload, setLastUpload] = useState(null);
  const [dataToolsOpen, setDataToolsOpen] = useState(() => searchParams.get('upload') === '1');
  const fileInputRef = useRef(null);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [priorityFilter, setPriorityFilter] = useState('ALL');
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);
  const [savedViews, setSavedViews] = useState(loadSavedViews);
  const [selectedView, setSelectedView] = useState('');
  const [saveDialogOpen, setSaveDialogOpen] = useState(false);
  const [viewName, setViewName] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    const [caseResult, statsResult] = await Promise.allSettled([listCases(), getDataStats()]);
    if (caseResult.status === 'fulfilled') {
      setCases(caseResult.value);
    } else {
      setCases([]);
      notify(safeErrorText(caseResult.reason?.message) || 'Could not load cases.', 'error');
    }
    if (statsResult.status === 'fulfilled') {
      setDataStats(statsResult.value);
    } else {
      setDataStats(null);
      notify(safeErrorText(statsResult.reason?.message) || 'Could not load data statistics.', 'error');
    }
    setLoading(false);
  }, [notify]);

  useEffect(() => {
    load();
  }, [load]);

  const handleLoadData = async () => {
    setLoadingData(true);
    try {
      const result = await loadData();
      notify(result.message ?? 'Synthetic data is available.', 'success');
      await load();
    } catch (error) {
      notify(safeErrorText(error.message) || 'Could not load synthetic data.', 'error');
    } finally {
      setLoadingData(false);
    }
  };

  const handleUploadFiles = async (event) => {
    const selected = Array.from(event.target.files || []);
    event.target.value = '';
    if (selected.length === 0) return;

    if (selected.some((file) => !/\.csv$/i.test(file.name))) {
      notify('Only .csv files are accepted on the Cases page.', 'error');
      return;
    }

    setUploading(true);
    try {
      const result = await uploadCaseData(selected);
      setLastUpload(result);
      notify(result.message ?? 'CSV data uploaded.', 'success');
      await load();
    } catch (error) {
      setLastUpload(null);
      notify(safeErrorText(error.message) || 'Could not upload CSV files.', 'error');
    } finally {
      setUploading(false);
    }
  };

  const filteredCases = useMemo(() => {
    const term = search.trim().toLowerCase();
    return cases.filter((item) => {
      if (statusFilter !== 'ALL' && item.workflow_status !== statusFilter) return false;
      if (priorityFilter !== 'ALL' && item.priority !== priorityFilter) return false;
      if (!term) return true;
      return [item.case_number, item.title, item.current_node, item.status, item.priority]
        .some((value) => String(value ?? '').toLowerCase().includes(term));
    });
  }, [cases, search, statusFilter, priorityFilter]);

  const visibleCases = filteredCases.slice(page * rowsPerPage, page * rowsPerPage + rowsPerPage);

  useEffect(() => {
    const lastPage = Math.max(0, Math.ceil(filteredCases.length / rowsPerPage) - 1);
    if (page > lastPage) setPage(lastPage);
  }, [filteredCases.length, rowsPerPage, page]);

  const applySavedView = (viewId) => {
    setSelectedView(viewId);
    const view = savedViews.find((item) => item.id === viewId);
    setSearch(view ? view.search : '');
    setStatusFilter(view ? view.status : 'ALL');
    setPriorityFilter(view ? view.priority : 'ALL');
    setPage(0);
  };

  const saveCurrentView = () => {
    const name = viewName.trim();
    if (!name) {
      notify('Give the saved view a short name.', 'warning');
      return;
    }
    const view = {
      id: `${Date.now()}`,
      name: name.slice(0, 60),
      search,
      status: statusFilter,
      priority: priorityFilter,
    };
    const next = [
      ...savedViews.filter((item) => item.name.toLowerCase() !== view.name.toLowerCase()),
      view,
    ];
    const stored = persistSavedViews(next);
    setSavedViews(next);
    setSelectedView(view.id);
    setSaveDialogOpen(false);
    setViewName('');
    notify(
      stored
        ? `Saved view "${view.name}".`
        : 'View saved for this session, but browser storage is unavailable.',
      stored ? 'success' : 'warning',
    );
  };

  const deleteSavedView = () => {
    const view = savedViews.find((item) => item.id === selectedView);
    if (!view) return;
    const next = savedViews.filter((item) => item.id !== view.id);
    setSavedViews(next);
    setSelectedView('');
    persistSavedViews(next);
    notify(`Removed saved view "${view.name}".`, 'info');
  };

  const openCase = (item) => navigate(`/cases/${encodeURIComponent(item.id ?? item.case_number)}`);

  return (
    <Stack spacing={2} className="app-fade-in">
      <Paper sx={{ position: { md: 'sticky' }, top: { md: 'var(--app-utility-bar-height)' }, zIndex: 3, overflow: 'hidden' }}>
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={1.5}
          alignItems={{ sm: 'center' }}
          justifyContent="space-between"
          sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.recessed' }}
        >
          <Stack direction="row" spacing={1.25} alignItems="center" sx={{ minWidth: 0 }}>
            <FolderOpenIcon color="primary" fontSize="small" />
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="subtitle1">Case triage</Typography>
              <Typography variant="caption" color="text.secondary">
                {filteredCases.length} of {cases.length} cases - use a case number link or click a row to open the workbench
              </Typography>
            </Box>
          </Stack>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
            <Button
              size="small"
              startIcon={loadingData ? <CircularProgress size={15} color="inherit" /> : <PublishIcon />}
              onClick={handleLoadData}
              disabled={loadingData}
            >
              Load synthetic data
            </Button>
            <Button
              size="small"
              variant="outlined"
              startIcon={<RefreshIcon />}
              onClick={load}
              disabled={loading}
            >
              Refresh
            </Button>
          </Stack>
        </Stack>

        <Box sx={{ p: 2 }}>
          <Stack direction={{ xs: 'column', lg: 'row' }} spacing={1.5} alignItems={{ lg: 'center' }} useFlexGap sx={{ minWidth: 0, flexWrap: 'wrap' }}>
            <TextField
              size="small"
              placeholder="Search by case number, title, status or node..."
              value={search}
              onChange={(event) => { setSearch(event.target.value); setSelectedView(''); setPage(0); }}
              sx={{ flex: { lg: '1 1 240px' }, minWidth: { xs: '100%', lg: 220 } }}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment>
                ),
              }}
            />
            <TextField
              select
              size="small"
              label="Workflow status"
              value={statusFilter}
              onChange={(event) => { setStatusFilter(event.target.value); setSelectedView(''); setPage(0); }}
              sx={{ minWidth: { xs: '100%', sm: 210 } }}
            >
              {STATUS_OPTIONS.map((option) => (
                <MenuItem key={option} value={option}>
                  {option === 'ALL' ? 'All statuses' : option.replace(/_/g, ' ')}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              size="small"
              label="Priority"
              value={priorityFilter}
              onChange={(event) => { setPriorityFilter(event.target.value); setSelectedView(''); setPage(0); }}
              sx={{ minWidth: { xs: '100%', sm: 150 } }}
            >
              {PRIORITY_OPTIONS.map((option) => (
                <MenuItem key={option} value={option}>
                  {option === 'ALL' ? 'All priorities' : option}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              size="small"
              label="Saved view"
              value={selectedView}
              onChange={(event) => applySavedView(event.target.value)}
              sx={{ minWidth: { xs: '100%', sm: 190 } }}
            >
              <MenuItem value="">Default</MenuItem>
              {savedViews.map((view) => (
                <MenuItem key={view.id} value={view.id}>{view.name}</MenuItem>
              ))}
            </TextField>
            <Tooltip title="Save the current filters in this browser">
              <span>
                <IconButton size="small" onClick={() => setSaveDialogOpen(true)} aria-label="save current view">
                  <BookmarkAddIcon fontSize="small" />
                </IconButton>
              </span>
            </Tooltip>
            <Tooltip title="Delete the selected saved view">
              <span>
                <IconButton size="small" color="error" onClick={deleteSavedView} disabled={!selectedView} aria-label="delete saved view">
                  <DeleteIcon fontSize="small" />
                </IconButton>
              </span>
            </Tooltip>
          </Stack>
        </Box>
      </Paper>

      <Paper sx={{ overflow: 'hidden' }}>
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={1.5}
          alignItems={{ sm: 'center' }}
          justifyContent="space-between"
          sx={{ px: 2, py: 1.5 }}
        >
          <Box>
            <Typography variant="subtitle2">Data tools</Typography>
            <Typography variant="caption" color="text.secondary">
              CSV uploads and synthetic inventory stay collapsed until needed.
            </Typography>
            {lastUpload && (
              <Typography variant="caption" color="success.main" display="block" sx={{ mt: 0.5 }}>
                Last upload: {lastUpload.message}
              </Typography>
            )}
          </Box>
          <Button
            size="small"
            variant="outlined"
            endIcon={<ExpandMoreIcon sx={{ transform: dataToolsOpen ? 'rotate(180deg)' : 'none' }} />}
            onClick={() => setDataToolsOpen((value) => !value)}
            aria-expanded={dataToolsOpen}
          >
            {dataToolsOpen ? 'Hide data tools' : 'Show data tools'}
          </Button>
        </Stack>
        <Collapse in={dataToolsOpen} unmountOnExit>
          <Box sx={{ px: 2, pb: 2, pt: 1.5, borderTop: '1px solid', borderColor: 'divider' }}>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }}>
              <Box sx={{ flex: 1 }}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  Upload case CSV files
                </Typography>
                <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 0.5 }}>
                  Accepted: cases.csv, customers.csv, alerts.csv, transactions.csv. ASCII text only.
                  Matching IDs are updated and the list refreshes immediately.
                </Typography>
              </Box>
              <Button
                size="small"
                startIcon={uploading ? <CircularProgress size={16} color="inherit" /> : <PublishIcon />}
                onClick={() => fileInputRef.current?.click()}
                disabled={uploading}
                sx={{ whiteSpace: 'nowrap' }}
              >
                {uploading ? 'Uploading...' : 'Upload CSV files'}
              </Button>
            </Stack>
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1.75 }}>
              {[
                ['Cases', dataStats?.cases],
                ['Customers', dataStats?.customers],
                ['Transactions', dataStats?.transactions],
                ['Alerts', dataStats?.alerts],
              ].map(([label, value]) => (
                <Chip key={label} size="small" variant="outlined" label={`${label}: ${value ?? '-'}`} />
              ))}
            </Stack>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              multiple
              hidden
              onChange={handleUploadFiles}
            />
          </Box>
        </Collapse>
      </Paper>

      <Paper sx={{ overflow: 'hidden' }}>
        <TableContainer>
          <Table size="small" stickyHeader>
            <TableHead>
              <TableRow>
                <TableCell>Case</TableCell>
                <TableCell>Title</TableCell>
                <TableCell>Case status</TableCell>
                <TableCell>Priority</TableCell>
                <TableCell>Workflow</TableCell>
                <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>Current node</TableCell>
                <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>Created</TableCell>
                <TableCell align="right">Action</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {loading ? (
                <TableRow>
                  <TableCell colSpan={8} align="center">
                    <Stack direction="row" spacing={1.5} alignItems="center" justifyContent="center" sx={{ py: 4 }}>
                      <CircularProgress size={18} />
                      <Typography variant="body2" color="text.secondary">Loading cases...</Typography>
                    </Stack>
                  </TableCell>
                </TableRow>
              ) : cases.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={8} sx={{ p: 0 }}>
                    <EmptyState
                      title="No cases in the inventory"
                      description="Load the synthetic case set or upload a CSV to begin triage and investigation."
                      primaryLabel="Load Synthetic Cases"
                      onPrimary={handleLoadData}
                      primaryDisabled={loadingData}
                      secondaryLabel="Upload CSV"
                      secondaryTo="/cases?upload=1"
                    />
                  </TableCell>
                </TableRow>
              ) : visibleCases.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={8} align="center">
                    <Typography variant="body2" color="text.secondary" sx={{ py: 4 }}>
                      No cases match the current filters.
                    </Typography>
                  </TableCell>
                </TableRow>
              ) : (
                visibleCases.map((item) => (
                  <TableRow
                    key={item.id ?? item.case_number}
                    hover
                    onClick={(event) => {
                      if (isControlTarget(event)) return;
                      openCase(item);
                    }}
                    sx={{ cursor: 'pointer' }}
                  >
                    <TableCell>
                      <ButtonBase
                        component={RouterLink}
                        to={`/cases/${encodeURIComponent(item.id ?? item.case_number)}`}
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
                    <TableCell sx={{ maxWidth: 280 }}>
                      <Typography variant="body2" noWrap>{item.title}</Typography>
                    </TableCell>
                    <TableCell><StatusChip value={item.status} type="case" /></TableCell>
                    <TableCell><StatusChip value={item.priority} type="priority" /></TableCell>
                    <TableCell><StatusChip value={item.workflow_status} type="workflow" /></TableCell>
                    <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>
                      <Typography variant="caption" color="text.secondary">
                        {item.current_node ? item.current_node.replace(/_/g, ' ') : '-'}
                      </Typography>
                    </TableCell>
                    <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>
                      <Typography variant="caption" color="text.secondary">
                        {formatDateTime(item.created_at)}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Button
                        size="small"
                        variant="outlined"
                        endIcon={<ArrowForwardIcon />}
                        onClick={(event) => {
                          event.stopPropagation();
                          openCase(item);
                        }}
                      >
                        Open
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </TableContainer>
        <TablePagination
          component="div"
          count={filteredCases.length}
          page={page}
          onPageChange={(event, nextPage) => setPage(nextPage)}
          rowsPerPage={rowsPerPage}
          onRowsPerPageChange={(event) => { setRowsPerPage(Number(event.target.value)); setPage(0); }}
          rowsPerPageOptions={[5, 10, 25, 50]}
        />
      </Paper>

      <Dialog open={saveDialogOpen} onClose={() => setSaveDialogOpen(false)} fullWidth maxWidth="xs">
        <DialogTitle>Save current view</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            margin="dense"
            fullWidth
            size="small"
            label="View name"
            value={viewName}
            onChange={(event) => setViewName(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') saveCurrentView();
            }}
          />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setSaveDialogOpen(false)} color="inherit">Cancel</Button>
          <Button onClick={saveCurrentView} variant="contained">Save view</Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
