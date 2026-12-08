import React, { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  List,
  ListItem,
  ListItemText,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import HealthAndSafetyIcon from '@mui/icons-material/HealthAndSafety';
import RefreshIcon from '@mui/icons-material/Refresh';
import BoltIcon from '@mui/icons-material/Bolt';
import { getHealth, getLlmStatus } from '../api/client.js';
import { safeErrorText } from '../utils/format.js';

const colorFor = (status) => {
  if (status === 'ready' || status === 'healthy') return 'success';
  if (status === 'offline') return 'error';
  if (status === 'unknown') return 'default';
  return 'warning';
};

const labelFor = (status) => {
  const labels = {
    ready: 'Qwen ready',
    offline: 'Ollama offline',
    model_missing: 'Model missing',
    probe_failed: 'Model test failed',
    unknown: 'Status unknown',
  };
  return labels[status] ?? status ?? 'Checking...';
};

/**
 * Compact connection indicator in the app bar. Clicking it opens diagnostics
 * for the FastAPI process and the local Ollama/Qwen model, including a live probe.
 */
export default function SystemStatus({ compact = false }) {
  const [open, setOpen] = useState(false);
  const [api, setApi] = useState(null);
  const [llm, setLlm] = useState(null);
  const [loading, setLoading] = useState(false);
  const [probing, setProbing] = useState(false);

  const refresh = useCallback(async (probe = false) => {
    if (probe) setProbing(true);
    else setLoading(true);
    const [apiResult, llmResult] = await Promise.allSettled([
      getHealth(),
      getLlmStatus(probe),
    ]);
    if (apiResult.status === 'fulfilled') setApi(apiResult.value);
    else setApi({ status: 'offline', error: safeErrorText(apiResult.reason?.message) });
    if (llmResult.status === 'fulfilled') setLlm(llmResult.value);
    else setLlm({ status: 'unknown', error: safeErrorText(llmResult.reason?.message) });
    setLoading(false);
    setProbing(false);
  }, []);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(() => refresh(), 30000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    const handleOpenRequest = () => {
      setOpen(true);
      refresh();
    };
    window.addEventListener('open-system-status', handleOpenRequest);
    return () => window.removeEventListener('open-system-status', handleOpenRequest);
  }, [refresh]);

  const overall = api?.status === 'healthy' && llm?.status === 'ready' ? 'ready' : llm?.status ?? 'unknown';

  return (
    <>
      <Tooltip title="System & local LLM diagnostics">
        <Chip
          size="small"
          variant="outlined"
          color={colorFor(overall)}
          icon={<HealthAndSafetyIcon />}
          label={compact ? 'LLM' : loading && !llm ? 'Checking...' : labelFor(overall)}
          onClick={() => setOpen(true)}
          sx={{ cursor: 'pointer', whiteSpace: 'nowrap', flexShrink: 0 }}
        />
      </Tooltip>

      <Dialog open={open} onClose={() => setOpen(false)} fullWidth maxWidth="sm">
        <DialogTitle sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
          <HealthAndSafetyIcon color="primary" />
          System &amp; LLM status
        </DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2.5}>
            <Box>
              <Typography variant="subtitle2" color="text.secondary">Backend API</Typography>
              <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 0.5 }} flexWrap="wrap" useFlexGap>
                <Chip size="small" color={colorFor(api?.status ?? 'unknown')} label={api?.status ?? 'unknown'} />
                <Typography variant="body2" color="text.secondary">
                  {api?.service ?? (safeErrorText(api?.error) || 'No response from the API.')}
                </Typography>
              </Stack>
            </Box>

            <Divider />

            <Box>
              <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
                <Typography variant="subtitle2" color="text.secondary">Local LLM</Typography>
                <Chip size="small" color={colorFor(llm?.status ?? 'unknown')} label={llm?.status ?? 'unknown'} />
              </Stack>
              <Typography variant="body2" sx={{ mt: 1 }}>
                {safeErrorText(llm?.message)
                  || safeErrorText(llm?.error)
                  || 'The LLM status endpoint is unavailable. Restart the backend to load it.'}
              </Typography>
              {llm?.error && llm?.status !== 'unknown' && (
                <Typography variant="caption" color="error" sx={{ display: 'block', mt: 0.5 }}>
                  {safeErrorText(llm.error)}
                </Typography>
              )}
              <Stack spacing={0.5} sx={{ mt: 1.25 }}>
                <Typography variant="caption" color="text.secondary">
                  Model: <strong>{llm?.model ?? '-'}</strong>
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  Ollama: <strong>{llm?.base_url ?? '-'}</strong>
                </Typography>
                {llm?.probe_latency_ms !== undefined && llm?.probe_latency_ms !== null && (
                  <Typography variant="caption" color="text.secondary">
                    Live test latency: <strong>{llm.probe_latency_ms} ms</strong>
                  </Typography>
                )}
              </Stack>
              {llm?.probe_response && (
                <Alert severity="success" sx={{ mt: 1.25 }}>
                  Model replied: &ldquo;{llm.probe_response}&rdquo;
                </Alert>
              )}
              {Array.isArray(llm?.available_models) && llm.available_models.length > 0 && (
                <Box sx={{ mt: 1.5 }}>
                  <Typography variant="caption" color="text.secondary">Installed models</Typography>
                  <List dense sx={{ py: 0 }}>
                    {llm.available_models.map((name) => (
                      <ListItem key={name} disableGutters sx={{ py: 0 }}>
                        <ListItemText
                          primary={name}
                          primaryTypographyProps={{ variant: 'caption', fontFamily: 'monospace' }}
                        />
                      </ListItem>
                    ))}
                  </List>
                </Box>
              )}
            </Box>

            <Alert severity="info">
              If Ollama is offline or the model is missing, run these on the machine hosting the backend:
              <Box component="code" sx={{ display: 'block', mt: 1, fontFamily: 'monospace' }}>
                ollama pull qwen2.5:7b<br />
                ollama serve
              </Box>
            </Alert>
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2, gap: 1 }}>
          <Button onClick={() => setOpen(false)} color="inherit">Close</Button>
          <Button startIcon={<RefreshIcon />} onClick={() => refresh()} disabled={loading || probing}>
            Refresh
          </Button>
          <Button
            variant="contained"
            startIcon={probing ? <CircularProgress size={16} color="inherit" /> : <BoltIcon />}
            onClick={() => refresh(true)}
            disabled={probing || loading}
          >
            {probing ? 'Testing...' : 'Run live model test'}
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
