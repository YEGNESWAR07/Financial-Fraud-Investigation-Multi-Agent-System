import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Stack,
  Typography,
} from '@mui/material';
import CompareArrowsIcon from '@mui/icons-material/CompareArrows';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import { getSimilarCases } from '../api/client.js';
import { formatScore, safeErrorText, textOf } from '../utils/format.js';

/** Local-embedding case matches, refreshed whenever the open case changes. */
export default function SimilarCasesPanel({ identifier }) {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');

    getSimilarCases(identifier)
      .then((result) => {
        if (active) setItems(result);
      })
      .catch((requestError) => {
        if (active) {
          setItems([]);
          setError(safeErrorText(requestError?.message) || 'Similar cases could not be loaded.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [identifier]);

  return (
    <Paper sx={{ p: 2 }}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={1}
        alignItems={{ sm: 'center' }}
        justifyContent="space-between"
      >
        <Stack direction="row" spacing={1.25} alignItems="center">
          <CompareArrowsIcon color="primary" fontSize="small" />
          <Box>
            <Typography variant="subtitle1">Similar past cases</Typography>
            <Typography variant="caption" color="text.secondary">
              Ranked locally from alert, customer, transaction, and finding text.
            </Typography>
          </Box>
        </Stack>
        <Chip size="small" variant="outlined" label={`${items.length} matches`} />
      </Stack>

      {loading ? (
        <Stack direction="row" spacing={1.25} alignItems="center" sx={{ py: 3 }}>
          <CircularProgress size={18} />
          <Typography variant="body2" color="text.secondary">Comparing case profiles...</Typography>
        </Stack>
      ) : error ? (
        <Alert severity="info" sx={{ mt: 2 }}>{error}</Alert>
      ) : items.length === 0 ? (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
          No other cases are available for comparison yet.
        </Typography>
      ) : (
        <Stack spacing={1.25} sx={{ mt: 2 }}>
          {items.map((item, index) => (
            <Box
              key={item.id ?? item.case_number ?? index}
              sx={{
                p: 1.5,
                borderRadius: 2,
                border: 1,
                borderColor: 'divider',
                bgcolor: 'action.hover',
              }}
            >
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1}
                alignItems={{ sm: 'center' }}
                justifyContent="space-between"
              >
                <Box sx={{ minWidth: 0 }}>
                  <Typography variant="body2" sx={{ fontWeight: 700 }}>
                    [{index + 1}] {textOf(item.case_number)} - {textOf(item.title)}
                  </Typography>
                  <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap sx={{ mt: 0.75 }}>
                    <Chip size="small" variant="outlined" color="primary" label={`Match ${formatScore(item.score)}`} />
                    <Chip size="small" variant="outlined" label={textOf(item.priority)} />
                    <Chip size="small" variant="outlined" label={textOf(item.workflow_status)} />
                    {(item.shared_signals ?? []).map((signal) => (
                      <Chip key={signal} size="small" variant="outlined" label={signal} />
                    ))}
                  </Stack>
                </Box>
                <Button
                  size="small"
                  endIcon={<ArrowForwardIcon />}
                  onClick={() => navigate(`/cases/${encodeURIComponent(item.id ?? item.case_number)}`)}
                >
                  Open case
                </Button>
              </Stack>
            </Box>
          ))}
        </Stack>
      )}
    </Paper>
  );
}
