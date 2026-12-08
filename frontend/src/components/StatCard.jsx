import React from 'react';
import { Box, Skeleton, Typography, useTheme } from '@mui/material';

/** Flat metric tile with a semantic status dot and strict numeric hierarchy. */
export default function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  color = 'primary',
  loading = false,
}) {
  const theme = useTheme();
  const paletteColor = theme.palette[color] ?? theme.palette.primary;
  const dotColor = paletteColor.main ?? theme.palette.primary.main;

  return (
    <Box
      sx={{
        position: 'relative',
        height: '100%',
        minWidth: 0,
        p: 1.75,
        border: '1px solid',
        borderColor: 'divider',
        borderRadius: '10px',
        bgcolor: 'background.paper',
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mb: 1.25 }}>
        <Box
          aria-hidden="true"
          sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: dotColor, flexShrink: 0 }}
        />
        <Typography
          variant="overline"
          color="text.secondary"
          sx={{ display: 'block', lineHeight: 1.2, minWidth: 0 }}
          noWrap
        >
          {title}
        </Typography>
        {Icon && (
          <Box sx={{ ml: 'auto', color: 'text.disabled', display: 'flex' }}>
            <Icon sx={{ fontSize: 16 }} />
          </Box>
        )}
      </Box>

      {loading ? (
        <Skeleton variant="rounded" width={72} height={34} />
      ) : (
        <Typography
          variant="h5"
          component="div"
          sx={{ lineHeight: 1.1, fontVariantNumeric: 'tabular-nums', letterSpacing: '-0.03em' }}
        >
          {value}
        </Typography>
      )}

      {subtitle && (
        <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 0.75 }}>
          {subtitle}
        </Typography>
      )}
    </Box>
  );
}
