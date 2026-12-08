import React from 'react';
import { Button, Paper, Stack, Typography } from '@mui/material';
import { Link as RouterLink, useLocation } from 'react-router-dom';

export default function NotFoundPage() {
  const location = useLocation();

  return (
    <Stack alignItems="center" justifyContent="center" sx={{ minHeight: '70vh' }}>
      <Paper sx={{ p: 4, maxWidth: 520, width: '100%', textAlign: 'center' }}>
        <Typography variant="overline" color="text.secondary">404</Typography>
        <Typography variant="h5" sx={{ mt: 0.5 }}>Page not found</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1.25 }}>
          The path &quot;{location.pathname}&quot; is not part of this console. It may have been renamed or mistyped.
        </Typography>
        <Button component={RouterLink} to="/" variant="contained" sx={{ mt: 2.5 }}>
          Back to dashboard
        </Button>
      </Paper>
    </Stack>
  );
}
