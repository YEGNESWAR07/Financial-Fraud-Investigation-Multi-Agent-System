import React from 'react';
import {
  Alert,
  Box,
  Chip,
  Divider,
  LinearProgress,
  Paper,
  Stack,
  Typography,
} from '@mui/material';
import { alpha, useTheme } from '@mui/material/styles';
import { formatDateTime, humanize } from '../utils/format.js';
import { buildReviewChanges, calculateRiskSignal, detectEvidenceGaps } from '../utils/caseInsights.js';

export function RiskSignalCard({ risk }) {
  const theme = useTheme();
  const color = risk.level === 'ELEVATED' ? 'error' : risk.level === 'MODERATE' ? 'warning' : 'success';
  const tint = alpha(theme.palette[color].main, theme.palette.mode === 'dark' ? 0.16 : 0.09);

  return (
    <Paper sx={{ p: 2, height: '100%' }}>
      <Stack direction="row" alignItems="center" justifyContent="space-between" spacing={1}>
        <Typography variant="subtitle1">Risk signal</Typography>
        <Chip size="small" color={color} variant="outlined" label={humanize(risk.level)} />
      </Stack>

      <Stack direction="row" alignItems="baseline" spacing={1} sx={{ mt: 1.5 }}>
        <Typography variant="h4" component="span" sx={{ fontVariantNumeric: 'tabular-nums' }}>
          {risk.score}
        </Typography>
        <Typography variant="caption" color="text.secondary">/ 100</Typography>
      </Stack>

      <LinearProgress
        variant="determinate"
        value={risk.score}
        color={color}
        sx={{ mt: 1, borderRadius: 999, height: 7, bgcolor: tint }}
        aria-label={`Risk signal ${risk.score} out of 100`}
      />

      <Divider sx={{ my: 1.75 }} />
      <Stack spacing={0.75}>
        {risk.drivers.map((driver) => (
          <Stack key={driver.label} direction="row" justifyContent="space-between" spacing={1}>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{driver.label}</Typography>
              <Typography variant="caption" color="text.secondary">{driver.detail}</Typography>
            </Box>
            <Typography variant="caption" color={`${color}.main`} sx={{ fontWeight: 700, flexShrink: 0 }}>
              +{driver.points}
            </Typography>
          </Stack>
        ))}
      </Stack>
      <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 1.5 }}>
        {risk.note}
      </Typography>
    </Paper>
  );
}

export function EvidenceGapCard({ gaps }) {
  return (
    <Paper sx={{ p: 2, height: '100%' }}>
      <Stack direction="row" alignItems="center" justifyContent="space-between" spacing={1} sx={{ mb: 1.5 }}>
        <Typography variant="subtitle1">Evidence gaps</Typography>
        <Chip
          size="small"
          color={gaps.length === 0 ? 'success' : 'warning'}
          variant="outlined"
          label={`${gaps.length} found`}
        />
      </Stack>

      {gaps.length === 0 ? (
        <Alert severity="success" sx={{ alignItems: 'flex-start' }}>
          No gaps found from the current case data. The file is ready for a decision review.
        </Alert>
      ) : (
        <Alert severity="warning" sx={{ alignItems: 'flex-start' }}>
          <Stack spacing={1}>
            {gaps.map((gap) => (
              <Box key={gap.label}>
                <Typography variant="body2" sx={{ fontWeight: 700 }}>{gap.label}</Typography>
                <Typography variant="caption" color="text.secondary">{gap.detail}</Typography>
              </Box>
            ))}
          </Stack>
        </Alert>
      )}
    </Paper>
  );
}

export function ReviewChangesCard({ changes }) {
  return (
    <Paper sx={{ p: 2 }}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={1}
        alignItems={{ sm: 'center' }}
        justifyContent="space-between"
      >
        <Box>
          <Typography variant="subtitle1">What changed since the last evidence request</Typography>
          <Typography variant="caption" color="text.secondary">
            Requested {formatDateTime(changes.requestedAt)}
          </Typography>
        </Box>
        <Chip size="small" variant="outlined" label={`${changes.evidenceCount + changes.findingCount} new inputs`} />
      </Stack>

      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1.5 }}>
        <Chip size="small" color="info" variant="outlined" label={`${changes.evidenceCount} policy passages`} />
        <Chip size="small" color="info" variant="outlined" label={`${changes.findingCount} findings`} />
        <Chip size="small" variant="outlined" label={`${changes.executionCount} audit steps`} />
        {changes.nodes.length > 0 && (
          <Chip size="small" variant="outlined" label={`Ran: ${changes.nodes.map(humanize).join(', ')}`} />
        )}
      </Stack>
      {changes.rationale && (
        <Typography variant="caption" color="text.secondary" display="block" sx={{ mt: 1.25 }}>
          Analyst asked for: &ldquo;{changes.rationale}&rdquo;
        </Typography>
      )}
    </Paper>
  );
}

/** Decision-support panels: signals can live in the sticky rail instead of the tab. */
export default function CaseInsightsPanel({
  detail,
  findings,
  evidence,
  transactions,
  decisions,
  summaries,
  executions,
  showSignals = true,
}) {
  const risk = React.useMemo(() => calculateRiskSignal(detail), [detail]);
  const gaps = React.useMemo(
    () => detectEvidenceGaps({ detail, findings, evidence, transactions }),
    [detail, findings, evidence, transactions],
  );
  const changes = React.useMemo(
    () => buildReviewChanges({ decisions, findings, evidence, executions, summaries }),
    [decisions, findings, evidence, executions, summaries],
  );

  return (
    <Stack spacing={2}>
      {showSignals && (
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 2 }}>
          <RiskSignalCard risk={risk} />
          <EvidenceGapCard gaps={gaps} />
        </Box>
      )}
      {changes && <ReviewChangesCard changes={changes} />}
    </Stack>
  );
}
