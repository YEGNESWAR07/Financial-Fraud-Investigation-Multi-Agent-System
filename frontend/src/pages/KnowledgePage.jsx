import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  CircularProgress,
  FormControlLabel,
  InputAdornment,
  LinearProgress,
  MenuItem,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
  useTheme,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import DataObjectIcon from '@mui/icons-material/DataObject';
import DescriptionIcon from '@mui/icons-material/Description';
import PublishIcon from '@mui/icons-material/Publish';
import RefreshIcon from '@mui/icons-material/Refresh';
import SearchIcon from '@mui/icons-material/Search';
import StorageIcon from '@mui/icons-material/Storage';
import {
  getHealth,
  getKnowledgeStatus,
  ingestKnowledge,
  searchKnowledge,
  uploadKnowledgeFiles,
} from '../api/client.js';
import { useNotification } from '../context/NotificationContext.jsx';
import {
  asArray,
  citationLabel,
  formatScore,
  safeErrorText,
  textOf,
} from '../utils/format.js';
import { MONO_FONT_FAMILY } from '../theme.js';
import StatCard from '../components/StatCard.jsx';
import StatusChip from '../components/StatusChip.jsx';
import ApiErrorAlert from '../components/ApiErrorAlert.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';

const QUERY_EXAMPLES = [
  'What evidence is required to verify a suspicious wire transfer?',
  'Which red flags indicate structuring or smurfing?',
  'How should a high-risk customer alert be escalated?',
];

function formatPages(pages) {
  if (pages === undefined || pages === null || pages === '') return '-';
  if (typeof pages === 'string') return pages;
  if (!Array.isArray(pages) || pages.length === 0) return '-';
  const values = pages.filter((page) => typeof page === 'number').sort((a, b) => a - b);
  if (values.length === 0) return '-';
  const consecutive = values.every((value, index) => index === 0 || value === values[index - 1] + 1);
  if (consecutive) {
    return values.length === 1 ? String(values[0]) : `${values[0]}-${values[values.length - 1]}`;
  }
  const shown = values.slice(0, 12).join(', ');
  return values.length > 12 ? `${shown}, ...` : shown;
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function HighlightedText({ text, query }) {
  const theme = useTheme();
  const dark = theme.palette.mode === 'dark';
  const highlightBg = dark
    ? alpha(theme.palette.warning.main, 0.3)
    : alpha(theme.palette.warning.light, 0.75);
  const highlightColor = dark ? theme.palette.warning.light : theme.palette.text.primary;
  const raw = textOf(text);
  const terms = textOf(query)
    .trim()
    .split(/\s+/)
    .filter((term) => term.length >= 3)
    .map(escapeRegExp);
  if (terms.length === 0) return raw;

  const matcher = new RegExp(`(${terms.join('|')})`, 'gi');
  return raw.split(matcher).map((part, index) => (
    index % 2 === 1 ? (
      <Box
        component="mark"
        key={`${part}-${index}`}
        sx={{ bgcolor: highlightBg, color: highlightColor, fontWeight: 700, px: 0.15, borderRadius: '3px' }}
      >
        {part}
      </Box>
    ) : (
      <React.Fragment key={`${part}-${index}`}>{part}</React.Fragment>
    )
  ));
}

function scorePercent(value) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return 0;
  return numeric >= 0 && numeric <= 1 ? numeric * 100 : Math.min(100, Math.max(0, numeric));
}

export default function KnowledgePage() {
  const { notify } = useNotification();
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [ingesting, setIngesting] = useState(false);
  const [confirmIngestOpen, setConfirmIngestOpen] = useState(false);
  const [uploadingFiles, setUploadingFiles] = useState(false);
  const [replaceUploads, setReplaceUploads] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const pdfInputRef = useRef(null);
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(3);
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState([]);
  const [searchedQuery, setSearchedQuery] = useState('');
  const [pageError, setPageError] = useState('');
  const [errorAction, setErrorAction] = useState('status');
  const loadedOnce = useRef(false);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getKnowledgeStatus();
      setStatus(data);
      setPageError('');
    } catch (error) {
      const message = safeErrorText(error.message) || 'Could not load the knowledge index status.';
      setPageError(message);
      setErrorAction('status');
      notify(message, 'error');
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    if (loadedOnce.current) return;
    loadedOnce.current = true;
    loadStatus();
  }, [loadStatus]);

  const confirmRebuild = async () => {
    setConfirmIngestOpen(false);
    setIngesting(true);
    try {
      await getHealth(5000);
      const result = await ingestKnowledge(true);
      notify(result.message ?? 'Knowledge pack ingested successfully.', 'success');
      setPageError('');
      await loadStatus();
    } catch (error) {
      const message = safeErrorText(error.message) || 'Could not ingest the knowledge pack.';
      setPageError(message);
      setErrorAction('ingest');
      notify(message, 'error');
    } finally {
      setIngesting(false);
    }
  };

  const handlePdfUpload = async (event) => {
    const selected = Array.from(event.target.files || []);
    event.target.value = '';
    if (selected.length === 0) return;

    if (selected.some((file) => !/\.pdf$/i.test(file.name))) {
      notify('Only .pdf files are accepted on the Knowledge page.', 'error');
      return;
    }

    setUploadingFiles(true);
    try {
      await getHealth(5000);
      const result = await uploadKnowledgeFiles(selected, replaceUploads);
      setUploadedFiles(Array.isArray(result?.files) ? result.files : []);
      notify(result.message ?? 'Knowledge PDFs uploaded and indexed.', 'success');
      setPageError('');
      await loadStatus();
    } catch (error) {
      const message = safeErrorText(error.message) || 'Could not upload knowledge PDFs.';
      setPageError(message);
      setErrorAction('upload');
      notify(message, 'error');
    } finally {
      setUploadingFiles(false);
    }
  };

  const handleSearch = async (event) => {
    if (event) event.preventDefault();
    const term = query.trim();
    if (term.length < 3) {
      notify('Enter at least 3 characters to search the knowledge base.', 'warning');
      return;
    }
    setSearching(true);
    try {
      const result = await searchKnowledge(term, topK);
      setResults(Array.isArray(result?.results) ? result.results : []);
      setSearchedQuery(result?.query ?? term);
      setPageError('');
      if (!result || !Array.isArray(result.results) || result.results.length === 0) {
        notify('The knowledge search returned no results.', 'info');
      }
    } catch (error) {
      const message = safeErrorText(error.message) || 'Knowledge search failed.';
      setResults([]);
      setPageError(message);
      setErrorAction('search');
      notify(message, 'error');
    } finally {
      setSearching(false);
    }
  };

  const retryFailedAction = () => {
    setPageError('');
    if (errorAction === 'search') handleSearch();
    else if (errorAction === 'ingest') confirmRebuild();
    else if (errorAction === 'upload') pdfInputRef.current?.click();
    else loadStatus();
  };

  const documents = asArray(status && status.documents);
  const mappedResults = results.map((item) => ({
    chunk_id: item.chunk_id,
    source_document: item.source_document,
    page_number: item.page_number,
    content: item.content,
    similarity_score: item.score ?? item.similarity_score,
    query_text: item.query_text ?? searchedQuery,
  }));

  return (
    <Stack spacing={2} className="app-fade-in">
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} alignItems={{ sm: 'flex-end' }} justifyContent="space-between">
        <Box>
          <Typography variant="h5">Knowledge base</Typography>
          <Typography variant="caption" color="text.secondary">
            Policy index and semantic retrieval lab - all embeddings are local.
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
          <Button size="small" startIcon={<RefreshIcon />} onClick={loadStatus} disabled={loading}>
            Refresh status
          </Button>
          <Button
            size="small"
            variant="contained"
            startIcon={ingesting ? <CircularProgress size={15} color="inherit" /> : <PublishIcon />}
            onClick={() => setConfirmIngestOpen(true)}
            disabled={ingesting}
          >
            {ingesting ? 'Rebuilding...' : status?.vector_count ? 'Rebuild index' : 'Ingest index'}
          </Button>
        </Stack>
      </Stack>

      {pageError && (
        <ApiErrorAlert
          message={pageError}
          onRetry={retryFailedAction}
          showSystemStatus
        />
      )}

      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: 'minmax(0, 5fr) minmax(0, 7fr)' },
          gap: 2,
          alignItems: 'start',
        }}
      >
        <Stack spacing={2} sx={{ minWidth: 0 }}>
          <Paper sx={{ overflow: 'hidden' }}>
            <Stack
              direction="row"
              alignItems="center"
              justifyContent="space-between"
              spacing={1}
              sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.recessed' }}
            >
              <Stack direction="row" spacing={1} alignItems="center">
                <StorageIcon color="primary" fontSize="small" />
                <Typography variant="subtitle2">Policy index & upload</Typography>
              </Stack>
              <Chip
                size="small"
                variant="outlined"
                label={status?.status ?? 'unknown'}
                color={status?.status === 'ready' ? 'success' : 'default'}
              />
            </Stack>

            <Box sx={{ p: 2 }}>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} alignItems={{ sm: 'center' }}>
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    Add policy PDFs
                  </Typography>
                  <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 0.35 }}>
                    PDF only, extractable ASCII text, 20 MB maximum. Files are indexed immediately.
                  </Typography>
                </Box>
                <Button
                  size="small"
                  variant="outlined"
                  startIcon={uploadingFiles ? <CircularProgress size={15} color="inherit" /> : <PublishIcon />}
                  onClick={() => pdfInputRef.current?.click()}
                  disabled={uploadingFiles}
                  sx={{ whiteSpace: 'nowrap' }}
                >
                  {uploadingFiles ? 'Indexing...' : 'Upload PDFs'}
                </Button>
              </Stack>
              <FormControlLabel
                sx={{ mt: 1 }}
                control={
                  <Checkbox
                    size="small"
                    checked={replaceUploads}
                    onChange={(event) => setReplaceUploads(event.target.checked)}
                  />
                }
                label={<Typography variant="caption" color="text.secondary">Replace files with the same name</Typography>}
              />
              {uploadedFiles.length > 0 && (
                <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap sx={{ mt: 1 }}>
                  {uploadedFiles.map((item, index) => (
                    <Chip
                      key={`${textOf(item.filename)}-${index}`}
                      size="small"
                      variant="outlined"
                      label={`${textOf(item.filename)} (${item.pages ?? '-'} pages)`}
                    />
                  ))}
                </Stack>
              )}
              <input
                ref={pdfInputRef}
                type="file"
                accept=".pdf,application/pdf"
                multiple
                hidden
                onChange={handlePdfUpload}
              />
            </Box>

            <Box sx={{ px: 2, pb: 2 }}>
              <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 1 }}>
                <StatCard
                  title="Vectors"
                  value={status?.vector_count ?? 0}
                  subtitle="Embeddings"
                  icon={DataObjectIcon}
                  color="primary"
                  loading={loading}
                />
                <StatCard
                  title="Documents"
                  value={documents.length}
                  subtitle="Sources"
                  icon={DescriptionIcon}
                  color="success"
                  loading={loading}
                />
                <StatCard
                  title="Collection"
                  value={<StatusChip value={status?.status ?? 'unknown'} type="auto" size="small" showIcon={false} />}
                  subtitle={status?.collection_name || 'Not reported'}
                  icon={StorageIcon}
                  color="info"
                  loading={loading}
                />
              </Box>
            </Box>

            {status && status.vector_count === 0 && (
              <Box sx={{ px: 2, pb: 2 }}>
                <Alert severity="warning">
                  The index is empty. Ingest the knowledge pack before running semantic searches.
                </Alert>
              </Box>
            )}
          </Paper>

          <Paper sx={{ overflow: 'hidden' }}>
            <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider' }}>
              <Typography variant="subtitle2">Indexed documents</Typography>
              <Typography variant="caption" color="text.secondary">{documents.length} sources</Typography>
            </Stack>
            <TableContainer>
              <Table size="small" stickyHeader>
                <TableHead>
                  <TableRow>
                    <TableCell>Source document</TableCell>
                    <TableCell align="right">Pages</TableCell>
                    <TableCell align="right">Chunks</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {documents.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={3} align="center">
                        <Typography variant="body2" color="text.secondary" sx={{ py: 3 }}>
                          No documents are registered in the index yet.
                        </Typography>
                      </TableCell>
                    </TableRow>
                  ) : (
                    documents.map((document, index) => (
                      <TableRow key={`${textOf(document.source_document)}-${index}`} hover>
                        <TableCell>
                          <Typography variant="body2" sx={{ fontFamily: MONO_FONT_FAMILY, fontSize: '0.74rem' }}>
                            {textOf(document.source_document ?? document.source ?? '-')}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">{formatPages(document.pages)}</TableCell>
                        <TableCell align="right">{document.chunks ?? '-'}</TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>
        </Stack>

        <Paper component="form" onSubmit={handleSearch} sx={{ minWidth: 0 }}>
          <Stack
            direction="row"
            alignItems="center"
            justifyContent="space-between"
            spacing={1}
            sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.recessed' }}
          >
            <Stack direction="row" spacing={1} alignItems="center">
              <SearchIcon color="primary" fontSize="small" />
              <Typography variant="subtitle2">Semantic search lab</Typography>
            </Stack>
            <Chip size="small" variant="outlined" label={`Top ${topK}`} />
          </Stack>

          <Box sx={{ p: 2 }}>
            <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap alignItems="center" sx={{ mb: 1.5 }}>
              <Typography variant="caption" color="text.secondary">Try:</Typography>
              {QUERY_EXAMPLES.map((example) => (
                <Chip
                  key={example}
                  size="small"
                  variant="outlined"
                  label={example}
                  onClick={() => setQuery(example)}
                  sx={{ maxWidth: '100%' }}
                />
              ))}
            </Stack>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
              <TextField
                size="small"
                fullWidth
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search policy passages..."
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment>
                  ),
                }}
              />
              <TextField
                select
                size="small"
                label="Top K"
                value={topK}
                onChange={(event) => setTopK(Number(event.target.value))}
                sx={{ minWidth: { xs: '100%', sm: 110 } }}
              >
                {[1, 3, 5, 10].map((value) => (
                  <MenuItem key={value} value={value}>{value}</MenuItem>
                ))}
              </TextField>
              <Button
                type="submit"
                variant="contained"
                startIcon={searching ? <CircularProgress size={15} color="inherit" /> : <SearchIcon />}
                disabled={searching || status?.vector_count === 0}
                sx={{ whiteSpace: 'nowrap' }}
              >
                {searching ? 'Searching...' : 'Search'}
              </Button>
            </Stack>
            {searching && (
              <Alert severity="info" sx={{ mt: 1.5 }}>
                Loading the local embedding model and retrieving cited passages. Cold starts can take about 30 seconds.
              </Alert>
            )}
          </Box>

          {searchedQuery && (
            <Box sx={{ borderTop: '1px solid', borderColor: 'divider' }}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1}
                alignItems={{ sm: 'center' }}
                justifyContent="space-between"
                sx={{ px: 2, py: 1.5, bgcolor: 'background.recessed', borderBottom: '1px solid', borderColor: 'divider' }}
              >
                <Box sx={{ minWidth: 0 }}>
                  <Typography variant="subtitle2" noWrap>Results for &ldquo;{searchedQuery}&rdquo;</Typography>
                  <Typography variant="caption" color="text.secondary">
                    {mappedResults.length} cited passage{mappedResults.length === 1 ? '' : 's'}
                  </Typography>
                </Box>
              </Stack>

              {mappedResults.length === 0 ? (
                <Box sx={{ p: 3, textAlign: 'center' }}>
                  <Typography variant="body2" color="text.secondary">No citations were returned for this query.</Typography>
                </Box>
              ) : (
                <Stack spacing={1.5} sx={{ p: 2 }}>
                  <Box>
                    <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mb: 0.75 }}>
                      Citations
                    </Typography>
                    <Stack spacing={0.25}>
                      {mappedResults.map((item, index) => (
                        <Typography key={item.chunk_id ?? index} variant="caption" color="text.secondary" sx={{ fontFamily: MONO_FONT_FAMILY }}>
                          [{index + 1}] {citationLabel(item, index)} - {formatScore(item.similarity_score)}
                        </Typography>
                      ))}
                    </Stack>
                  </Box>
                  {mappedResults.map((item, index) => {
                    const source = textOf(item.source_document) || 'Unknown source';
                    const page = item.page_number ?? item.page;
                    const sourceLabel = page !== undefined && page !== null && page !== ''
                      ? `${source} - p.${page}`
                      : source;
                    const tone = scorePercent(item.similarity_score) >= 70 ? 'success' : scorePercent(item.similarity_score) >= 40 ? 'warning' : 'default';
                    return (
                      <Paper key={item.chunk_id ?? index} aria-label={`Search result ${index + 1}`}>
                        <Box sx={{ px: 2, py: 1.25, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.recessed' }}>
                          <Stack direction="row" alignItems="center" justifyContent="space-between" spacing={1} flexWrap="wrap" useFlexGap>
                            <Stack direction="row" spacing={0.75} alignItems="center" flexWrap="wrap" useFlexGap>
                              <Chip size="small" variant="outlined" color="primary" label={sourceLabel} />
                              <Typography variant="caption" color="text.secondary" sx={{ fontFamily: MONO_FONT_FAMILY }}>
                                [{index + 1}]
                              </Typography>
                            </Stack>
                            <Typography variant="caption" color={`${tone}.main`} sx={{ fontFamily: MONO_FONT_FAMILY, fontWeight: 700 }}>
                              {formatScore(item.similarity_score)}
                            </Typography>
                          </Stack>
                          <LinearProgress
                            variant="determinate"
                            value={scorePercent(item.similarity_score)}
                            color={tone === 'default' ? 'primary' : tone}
                            sx={{ mt: 1 }}
                            aria-label={`Similarity ${formatScore(item.similarity_score)}`}
                          />
                        </Box>
                        <Box sx={{ p: 2 }}>
                          <Typography variant="body2" sx={{ lineHeight: 1.78, wordBreak: 'break-word' }}>
                            <HighlightedText text={item.content} query={searchedQuery} />
                          </Typography>
                          {item.chunk_id && (
                            <Tooltip title={textOf(item.chunk_id)}>
                              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.25, fontFamily: MONO_FONT_FAMILY, fontSize: '0.68rem' }} noWrap>
                                {textOf(item.chunk_id)}
                              </Typography>
                            </Tooltip>
                          )}
                        </Box>
                      </Paper>
                    );
                  })}
                </Stack>
              )}
            </Box>
          )}
        </Paper>
      </Box>

      <ConfirmDialog
        open={confirmIngestOpen}
        title="Rebuild the vector index?"
        description="Existing embeddings will be replaced from the PDFs currently in the knowledge pack."
        confirmLabel="Rebuild index"
        severity="warning"
        busy={ingesting}
        onConfirm={confirmRebuild}
        onClose={() => setConfirmIngestOpen(false)}
      />
    </Stack>
  );
}
