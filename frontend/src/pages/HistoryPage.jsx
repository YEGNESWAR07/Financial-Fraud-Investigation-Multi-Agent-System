import React, { useCallback, useEffect, useState } from 'react';
import {
  Box,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import DeleteForeverIcon from '@mui/icons-material/DeleteForever';
import HistoryIcon from '@mui/icons-material/History';
import RefreshIcon from '@mui/icons-material/Refresh';
import {
  deleteUploadedFile,
  getUploadHistory,
} from '../api/client.js';
import { useNotification } from '../context/NotificationContext.jsx';
import { formatDateTime, safeErrorText, textOf } from '../utils/format.js';
import { MONO_FONT_FAMILY } from '../theme.js';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import ApiErrorAlert from '../components/ApiErrorAlert.jsx';

function formatSize(bytes) {
  const value = Number(bytes ?? 0);
  if (!Number.isFinite(value) || value <= 0) return '0 B';
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function detailsOf(item) {
  if (item.category === 'KNOWLEDGE') {
    return `${item.pages_count ?? '-'} pages, ${item.text_chars ?? '-'} chars`;
  }
  return `${item.rows_count ?? '-'} rows`;
}

export default function HistoryPage() {
  const { notify } = useNotification();
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [pageError, setPageError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRecords(await getUploadHistory());
      setPageError('');
    } catch (error) {
      const message = safeErrorText(error.message) || 'Could not load upload history.';
      setPageError(message);
      notify(message, 'error');
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    load();
  }, [load]);

  const confirmDelete = async () => {
    const item = deleteTarget;
    if (!item) return;
    setBusyId(item.id);
    try {
      const result = await deleteUploadedFile(item.id);
      notify(result.message ?? 'Uploaded file deleted.', 'success');
      setDeleteTarget(null);
      setPageError('');
      await load();
    } catch (error) {
      const message = safeErrorText(error.message) || 'Could not delete the uploaded file.';
      setPageError(message);
      notify(message, 'error');
    } finally {
      setBusyId(null);
    }
  };

  const deleteDescription = deleteTarget
    ? `Permanently delete ${textOf(deleteTarget.filename)} from the backend?${
        deleteTarget.category === 'KNOWLEDGE'
          ? ' The vector index will be rebuilt from the remaining PDFs.'
          : ' Imported case records will remain unchanged.'
      }`
    : '';

  return (
    <Stack spacing={2} className="app-fade-in">
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} alignItems={{ sm: 'flex-end' }} justifyContent="space-between">
        <Box>
          <Typography variant="h5">Upload history</Typography>
          <Typography variant="caption" color="text.secondary">
            Accepted CSV and PDF uploads - delete a stored file when it is no longer needed.
          </Typography>
        </Box>
        <Button size="small" startIcon={<RefreshIcon />} onClick={load} disabled={loading || Boolean(busyId)}>
          Refresh history
        </Button>
      </Stack>

      {pageError && <ApiErrorAlert message={pageError} onRetry={load} />}

      <Paper sx={{ overflow: 'hidden' }}>
        <Stack
          direction="row"
          alignItems="center"
          justifyContent="space-between"
          spacing={1}
          sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.recessed' }}
        >
          <Stack direction="row" spacing={1} alignItems="center">
            <HistoryIcon color="primary" fontSize="small" />
            <Typography variant="subtitle2">File ledger</Typography>
          </Stack>
          <Typography variant="caption" color="text.secondary">
            {records.length} entrance{records.length === 1 ? 'y' : 'ies'}
          </Typography>
        </Stack>
        <TableContainer>
          <Table size="small" stickyHeader>
            <TableHead>
              <TableRow>
                <TableCell>Category</TableCell>
                <TableCell>File name</TableCell>
                <TableCell>Uploaded</TableCell>
                <TableCell align="right">Size</TableCell>
                <TableCell>Details</TableCell>
                <TableCell>Stored file</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {loading ? (
                <TableRow>
                  <TableCell colSpan={7} align="center">
                    <Stack direction="row" spacing={1.5} alignItems="center" justifyContent="center" sx={{ py: 4 }}>
                      <CircularProgress size={18} />
                      <Typography variant="body2" color="text.secondary">Loading upload history...</Typography>
                    </Stack>
                  </TableCell>
                </TableRow>
              ) : records.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={7} align="center">
                    <Typography variant="body2" color="text.secondary" sx={{ py: 4 }}>
                      No file uploads are recorded yet.
                    </Typography>
                  </TableCell>
                </TableRow>
              ) : (
                records.map((item) => (
                  <TableRow key={item.id} hover>
                    <TableCell>
                      <Chip size="small" variant="outlined" label={textOf(item.category)} />
                    </TableCell>
                    <TableCell sx={{ maxWidth: 260 }}>
                      <Typography variant="body2" noWrap sx={{ fontFamily: MONO_FONT_FAMILY }}>
                        {textOf(item.filename)}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography variant="caption" color="text.secondary">
                        {formatDateTime(item.uploaded_at)}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Typography variant="body2" sx={{ fontFamily: MONO_FONT_FAMILY }}>
                        {formatSize(item.size_bytes)}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography variant="caption" color="text.secondary">{detailsOf(item)}</Typography>
                    </TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        color={item.file_exists ? 'success' : 'default'}
                        variant={item.file_exists ? 'filled' : 'outlined'}
                        label={item.file_exists ? 'Present' : 'Missing'}
                      />
                    </TableCell>
                    <TableCell align="right">
                      <Button
                        size="small"
                        color="error"
                        variant="outlined"
                        startIcon={<DeleteForeverIcon />}
                        onClick={() => setDeleteTarget(item)}
                        disabled={busyId === item.id}
                      >
                        Delete file
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </TableContainer>
      </Paper>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete stored file?"
        description={deleteDescription}
        confirmLabel="Delete file"
        severity="error"
        busy={busyId === deleteTarget?.id}
        onConfirm={confirmDelete}
        onClose={() => setDeleteTarget(null)}
      />
    </Stack>
  );
}
