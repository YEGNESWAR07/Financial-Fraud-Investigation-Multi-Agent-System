import React from 'react';
import { Alert, Button, Stack } from '@mui/material';
import HealthAndSafetyIcon from '@mui/icons-material/HealthAndSafety';
import RefreshIcon from '@mui/icons-material/Refresh';

const SYSTEM_STATUS_EVENT = 'open-system-status';

export function openSystemStatus() {
  window.dispatchEvent(new CustomEvent(SYSTEM_STATUS_EVENT));
}

/** Safe API error banner with inline recovery and optional diagnostics. */
export default function ApiErrorAlert({
  message,
  onRetry,
  showSystemStatus = false,
  severity = 'error',
}) {
  const actions = [
    onRetry && (
      <Button
        key="retry"
        color="inherit"
        size="small"
        startIcon={<RefreshIcon />}
        onClick={onRetry}
      >
        Retry
      </Button>
    ),
    showSystemStatus && (
      <Button
        key="status"
        color="inherit"
        size="small"
        startIcon={<HealthAndSafetyIcon />}
        onClick={openSystemStatus}
      >
        Check System Status
      </Button>
    ),
  ].filter(Boolean);

  return (
    <Alert
      severity={severity}
      action={
        actions.length > 0 ? (
          <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap justifyContent="flex-end">
            {actions}
          </Stack>
        ) : null
      }
      sx={{ alignItems: 'flex-start' }}
    >
      {message}
    </Alert>
  );
}
