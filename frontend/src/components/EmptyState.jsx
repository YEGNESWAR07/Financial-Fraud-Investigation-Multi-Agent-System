import React from 'react';
import { Link as RouterLink } from 'react-router-dom';
import { Box, Button, Paper, Stack, Typography } from '@mui/material';
import FolderOpenIcon from '@mui/icons-material/FolderOpen';

/** Structured, actionable empty state used when the case inventory is absent. */
export default function EmptyState({
  icon: Icon = FolderOpenIcon,
  title,
  description,
  primaryLabel,
  onPrimary,
  primaryDisabled = false,
  secondaryLabel,
  secondaryTo,
}) {
  return (
    <Paper
      variant="outlined"
      sx={{
        m: 2,
        p: { xs: 3, sm: 4 },
        textAlign: 'center',
        bgcolor: 'background.recessed',
      }}
    >
      <Stack spacing={1.5} alignItems="center" sx={{ maxWidth: 480, mx: 'auto' }}>
        <Box
          aria-hidden="true"
          sx={{
            width: 44,
            height: 44,
            display: 'grid',
            placeItems: 'center',
            borderRadius: 2,
            border: '1px solid',
            borderColor: 'divider',
            bgcolor: 'background.paper',
            color: 'primary.main',
          }}
        >
          <Icon fontSize="small" />
        </Box>
        <Box>
          <Typography variant="subtitle1">{title}</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            {description}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap justifyContent="center">
          {primaryLabel && (
            <Button variant="contained" onClick={onPrimary} disabled={primaryDisabled}>
              {primaryLabel}
            </Button>
          )}
          {secondaryLabel && secondaryTo && (
            <Button variant="text" component={RouterLink} to={secondaryTo}>
              {secondaryLabel}
            </Button>
          )}
        </Stack>
      </Stack>
    </Paper>
  );
}
