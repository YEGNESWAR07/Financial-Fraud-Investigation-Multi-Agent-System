import React from 'react';
import { Box, Divider, Paper, Stack, Typography } from '@mui/material';
import { asArray, textOf } from '../../utils/format.js';
import { MONO_FONT_FAMILY } from '../../theme.js';

export function TabPanel({ children, value, index }) {
  return (
    <div
      role="tabpanel"
      hidden={value !== index}
      id={`workbench-tabpanel-${index}`}
      aria-labelledby={`workbench-tab-${index}`}
    >
      {value === index && <Box className="app-fade-in" sx={{ pt: 0 }}>{children}</Box>}
    </div>
  );
}

export function RailCard({ title, icon: Icon, children }) {
  return (
    <Paper sx={{ p: 2 }}>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1.25 }}>
        {Icon && <Icon fontSize="small" color="primary" />}
        <Typography variant="subtitle2">{title}</Typography>
      </Stack>
      <Divider sx={{ mb: 1 }} />
      {children}
    </Paper>
  );
}

export function KeyValue({ label, value, mono = false }) {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 2, py: 0.4 }}>
      <Typography variant="caption" color="text.secondary">{label}</Typography>
      <Typography
        variant="body2"
        sx={{ textAlign: 'right', minWidth: 0, fontFamily: mono ? MONO_FONT_FAMILY : 'inherit' }}
      >
        {value ?? '-'}
      </Typography>
    </Box>
  );
}

export function BulletList({ items, empty = 'None recorded.' }) {
  const list = asArray(items);
  if (list.length === 0) {
    return <Typography variant="body2" color="text.secondary">{empty}</Typography>;
  }
  return (
    <Box component="ul" sx={{ pl: 2.5, m: 0 }}>
      {list.map((item, index) => (
        <Typography component="li" variant="body2" key={index} sx={{ mb: 0.5, lineHeight: 1.65 }}>
          {textOf(item)}
        </Typography>
      ))}
    </Box>
  );
}

export function isSuspicious(item) {
  return Number(item?.is_suspicious) === 1 || String(item?.is_suspicious).toLowerCase() === 'true';
}

export function rawDataText(item) {
  const raw = item?.raw_data;
  if (raw === null || raw === undefined || raw === '') return '-';
  if (typeof raw !== 'string') {
    try {
      return JSON.stringify(raw, null, 2);
    } catch (error) {
      return textOf(raw);
    }
  }
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch (error) {
    return raw;
  }
}
