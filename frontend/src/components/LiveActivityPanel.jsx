import React from 'react';
import {
  Box,
  Chip,
  Paper,
  Stack,
  Typography,
} from '@mui/material';
import BoltIcon from '@mui/icons-material/Bolt';
import { formatDateTime, humanize, textOf } from '../utils/format.js';

function timeOf(item) {
  return Date.parse(item?.completed_at ?? item?.started_at ?? '') || 0;
}

function toneFor(status) {
  const value = String(status ?? '').toUpperCase();
  if (value === 'COMPLETED') return 'success';
  if (value === 'FAILED') return 'error';
  if (value === 'STARTED') return 'info';
  return 'default';
}

/** Small announced activity strip for long-running investigations. */
export default function LiveActivityPanel({ executions = [], currentNode, workflowStatus }) {
  const recent = React.useMemo(
    () => [...executions].sort((left, right) => timeOf(right) - timeOf(left)).slice(0, 4),
    [executions],
  );
  const status = String(workflowStatus ?? 'PENDING').toUpperCase();

  return (
    <Paper sx={{ p: 2 }} aria-live="polite" aria-atomic="false">
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={1}
        alignItems={{ sm: 'center' }}
        justifyContent="space-between"
      >
        <Stack direction="row" spacing={1.25} alignItems="center">
          <BoltIcon color="primary" fontSize="small" />
          <Box>
            <Typography variant="subtitle1">Live activity</Typography>
            <Typography variant="caption" color="text.secondary">
              {currentNode ? `Current node: ${humanize(currentNode)}` : 'No active node'}
            </Typography>
          </Box>
        </Stack>
        <Chip size="small" variant="outlined" color={status === 'RUNNING' ? 'info' : 'default'} label={humanize(status)} />
      </Stack>

      {recent.length === 0 ? (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
          The workflow has not recorded any node activity yet.
        </Typography>
      ) : (
        <Stack spacing={0.75} sx={{ mt: 1.5 }}>
          {recent.map((item, index) => {
            const tone = toneFor(item.status);
            return (
            <Stack
              key={`${textOf(item.node_name)}-${textOf(item.started_at)}-${index}`}
              direction="row"
              spacing={1.25}
              alignItems="center"
              sx={{
                py: 0.75,
                px: 1,
                borderRadius: 1.5,
                bgcolor: 'action.hover',
                borderLeft: 3,
                borderColor: tone === 'default' ? 'divider' : `${tone}.main`,
              }}
            >
              <Box sx={{ minWidth: 0, flex: 1 }}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  {humanize(item.node_name)}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {textOf(item.validation_result ?? item.routing_decision ?? textOf(item.status))}
                </Typography>
              </Box>
              <Typography variant="caption" color="text.secondary" sx={{ flexShrink: 0 }}>
                {formatDateTime(item.completed_at ?? item.started_at)}
              </Typography>
            </Stack>
            );
          })}
        </Stack>
      )}
    </Paper>
  );
}
