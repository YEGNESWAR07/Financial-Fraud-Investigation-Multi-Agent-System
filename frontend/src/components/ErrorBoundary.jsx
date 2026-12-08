import React from 'react';
import { Alert, AlertTitle, Box, Button, Paper, Typography } from '@mui/material';

/**
 * Prevents a single render error from leaving the user with a blank white page.
 * A full reload is offered as the recovery action because it clears all local UI state.
 */
export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // Keep a console record for debugging without exposing internals in the UI.
    console.error('Unhandled UI error', error, info);
  }

  handleReload = () => {
    if (typeof window !== 'undefined') window.location.reload();
  };

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '70vh', p: 2 }}>
        <Paper sx={{ p: 3, maxWidth: 620, width: '100%' }}>
          <Alert severity="error">
            <AlertTitle>The console hit an unexpected error</AlertTitle>
            <Typography variant="body2" color="text.secondary">
              Your data is safe - this is only a display problem. Reload the page to continue.
            </Typography>
          </Alert>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>
            Technical details are intentionally hidden. Check the browser console if you need
            diagnostics.
          </Typography>
          <Button variant="contained" onClick={this.handleReload} sx={{ mt: 2 }}>
            Reload console
          </Button>
        </Paper>
      </Box>
    );
  }
}
