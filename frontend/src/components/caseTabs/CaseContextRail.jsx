import React, { useMemo, useState } from 'react';
import {
  Box,
  Button,
  Chip,
  Collapse,
  Divider,
  Paper,
  Stack,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import DescriptionIcon from '@mui/icons-material/Description';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import GavelIcon from '@mui/icons-material/Gavel';
import PersonIcon from '@mui/icons-material/Person';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import StatusChip from '../StatusChip.jsx';
import { EvidenceGapCard, RiskSignalCard } from '../CaseInsightsPanel.jsx';
import { calculateRiskSignal, detectEvidenceGaps } from '../../utils/caseInsights.js';
import { formatDate, formatDateTime, humanize, textOf } from '../../utils/format.js';
import { MONO_FONT_FAMILY } from '../../theme.js';
import { KeyValue, RailCard } from './CaseParts.jsx';

function CaseContext({ detail, completedCount, nodeCount }) {
  return (
    <RailCard title="Case context" icon={DescriptionIcon}>
      <Typography variant="body2" color="text.secondary" sx={{ lineHeight: 1.7, mb: 1.25 }}>
        {detail.description || 'No description was provided for this case.'}
      </Typography>
      <KeyValue label="Case number" value={detail.case_number} mono />
      <KeyValue label="Created" value={formatDate(detail.created_at)} mono />
      <KeyValue label="Updated" value={formatDateTime(detail.updated_at)} mono />
      <KeyValue label="Current node" value={detail.current_node ? humanize(detail.current_node) : '-'} />
      <KeyValue label="Nodes complete" value={`${completedCount}/${nodeCount || 9}`} mono />
    </RailCard>
  );
}

function CustomerFlags({ customer }) {
  if (!customer) {
    return (
      <RailCard title="Customer risk flags" icon={PersonIcon}>
        <Typography variant="body2" color="text.secondary">No customer profile is linked to this case.</Typography>
      </RailCard>
    );
  }
  return (
    <RailCard title="Customer risk flags" icon={PersonIcon}>
      <Typography variant="body2" sx={{ fontWeight: 700, mb: 0.75 }}>
        {customer.name || 'Customer'}
      </Typography>
      <KeyValue label="Customer ID" value={customer.customer_id} mono />
      <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ py: 0.4 }}>
        <Typography variant="caption" color="text.secondary">Risk rating</Typography>
        <StatusChip value={customer.risk_rating ?? 'MEDIUM'} type="priority" />
      </Stack>
      <KeyValue label="Country" value={customer.country ?? '-'} />
      <KeyValue label="Customer type" value={customer.customer_type ?? '-'} />
      <KeyValue label="Account opened" value={formatDate(customer.account_open_date)} mono />
      <Divider sx={{ my: 1 }} />
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Chip
          size="small"
          variant="outlined"
          color={Number(customer.pep_status) === 1 ? 'warning' : 'default'}
          label={`PEP ${Number(customer.pep_status) === 1 ? 'yes' : 'no'}`}
        />
        <Chip
          size="small"
          variant="outlined"
          color={Number(customer.sanctions_flag) === 1 ? 'error' : 'default'}
          label={`Sanctions ${Number(customer.sanctions_flag) === 1 ? 'yes' : 'no'}`}
        />
      </Stack>
    </RailCard>
  );
}

function AlertTrigger({ alert }) {
  if (!alert) {
    return (
      <RailCard title="Alert trigger" icon={WarningAmberIcon}>
        <Typography variant="body2" color="text.secondary">No alert is linked to this case.</Typography>
      </RailCard>
    );
  }
  return (
    <RailCard title="Alert trigger" icon={WarningAmberIcon}>
      <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ mb: 0.75 }}>
        <Typography variant="body2" sx={{ fontWeight: 700 }}>{alert.alert_type ?? 'Alert'}</Typography>
        <StatusChip value={alert.severity ?? 'MEDIUM'} type="severity" />
      </Stack>
      <KeyValue label="Alert ID" value={alert.alert_id} mono />
      <KeyValue label="Source" value={alert.source_system ?? '-'} />
      <KeyValue label="Timestamp" value={formatDateTime(alert.alert_timestamp)} mono />
      <Divider sx={{ my: 1 }} />
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.35 }}>
        Trigger reason
      </Typography>
      <Typography variant="body2" sx={{ lineHeight: 1.65 }}>
        {alert.trigger_reason || '-'}
      </Typography>
    </RailCard>
  );
}

function DecisionActivity({
  isAwaitingReview,
  onReview,
  latestDecision,
  workflowStatus,
  findingCount,
  decisionHistory,
}) {
  return (
    <>
      <Paper sx={{ p: 2, borderColor: isAwaitingReview ? 'warning.main' : 'divider' }}>
        <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1 }}>
          <GavelIcon color={isAwaitingReview ? 'warning' : 'disabled'} fontSize="small" />
          <Typography variant="subtitle2">Decision rationale &amp; activity</Typography>
        </Stack>
        {isAwaitingReview ? (
          <>
            <Typography variant="body2" sx={{ lineHeight: 1.65, mb: 1.25 }}>
              The mandatory human gate is active. Review the findings and citations before deciding.
            </Typography>
            <Button fullWidth variant="contained" color="warning" startIcon={<GavelIcon />} onClick={onReview}>
              Review &amp; Decide
            </Button>
          </>
        ) : (
          <>
            <Typography variant="body2" color="text.secondary" sx={{ lineHeight: 1.65, mb: 1 }}>
              {latestDecision
                ? `Last decision: ${humanize(latestDecision.decision)} by ${latestDecision.analyst_id ?? 'analyst'}.`
                : 'No analyst decision has been recorded for this case yet.'}
            </Typography>
            <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap>
              <StatusChip value={workflowStatus} type="workflow" />
              <Chip size="small" variant="outlined" label={`${findingCount} findings`} />
            </Stack>
          </>
        )}
      </Paper>

      {decisionHistory.length > 0 && (
        <Paper sx={{ p: 2 }}>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>Decision log</Typography>
          <Stack spacing={1}>
            {decisionHistory.slice(0, 3).map((item, index) => (
              <Box key={item.id ?? index} sx={{ borderLeft: '2px solid', borderColor: 'divider', pl: 1.25 }}>
                <Stack direction="row" justifyContent="space-between" spacing={1} alignItems="center">
                  <StatusChip value={item.decision} type="decision" size="small" />
                  <Typography variant="caption" color="text.secondary" sx={{ fontFamily: MONO_FONT_FAMILY }}>
                    {formatDate(item.decided_at)}
                  </Typography>
                </Stack>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
                  {textOf(item.rationale)}
                </Typography>
              </Box>
            ))}
          </Stack>
        </Paper>
      )}
    </>
  );
}

/** Sticky case workbench rail: context, signals, and the human decision trail. */
export default function CaseContextRail({
  detail,
  customer,
  alert,
  nodes = [],
  completedNodes = [],
  findings = [],
  evidence = [],
  transactions = [],
  decisionHistory = [],
  workflowStatus,
  isAwaitingReview,
  onReview,
}) {
  const theme = useTheme();
  const isDesktop = useMediaQuery(theme.breakpoints.up('lg'));
  const [mobileOpen, setMobileOpen] = useState(false);
  const risk = useMemo(() => calculateRiskSignal(detail ?? {}), [detail]);
  const gaps = useMemo(
    () => detectEvidenceGaps({ detail: detail ?? {}, findings, evidence, transactions }),
    [detail, evidence, findings, transactions],
  );

  const railContent = (
    <Stack spacing={2}>
      <CaseContext
        detail={detail}
        completedCount={completedNodes.length}
        nodeCount={nodes.length}
      />
      <CustomerFlags customer={customer} />
      <AlertTrigger alert={alert} />
      <RiskSignalCard risk={risk} />
      <EvidenceGapCard gaps={gaps} />
      <DecisionActivity
        isAwaitingReview={isAwaitingReview}
        onReview={onReview}
        latestDecision={decisionHistory[0] ?? null}
        workflowStatus={workflowStatus}
        findingCount={findings.length}
        decisionHistory={decisionHistory}
      />
    </Stack>
  );

  if (!isDesktop) {
    return (
      <Stack component="aside" aria-label="Case context summary" spacing={1.5} sx={{ minWidth: 0 }}>
        <Paper sx={{ overflow: 'hidden' }}>
          <Button
            fullWidth
            onClick={() => setMobileOpen((open) => !open)}
            aria-expanded={mobileOpen}
            endIcon={
              <ExpandMoreIcon
                sx={{ transform: mobileOpen ? 'rotate(180deg)' : 'none', transition: 'transform 180ms cubic-bezier(0.2, 0.8, 0.2, 1)' }}
              />
            }
            sx={{ justifyContent: 'space-between', px: 2, py: 1.25, borderRadius: 0 }}
          >
            <Box sx={{ minWidth: 0, textAlign: 'left' }}>
              <Typography variant="subtitle2">Case summary</Typography>
              <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap sx={{ mt: 0.35 }}>
                <StatusChip value={workflowStatus} type="workflow" size="small" />
                <Chip size="small" variant="outlined" label={`${completedNodes.length}/${nodes.length || 9} nodes`} />
                <Chip size="small" variant="outlined" label={`${findings.length} findings`} />
              </Stack>
            </Box>
          </Button>
          <Collapse in={mobileOpen} unmountOnExit>
            <Box className="app-fade-in" sx={{ p: 1.5, pt: 0 }}>
              {railContent}
            </Box>
          </Collapse>
        </Paper>
      </Stack>
    );
  }

  return (
    <Stack
      component="aside"
      aria-label="Case context and decision rail"
      spacing={2}
      sx={{
        minWidth: 0,
        position: 'sticky',
        top: 'var(--app-utility-bar-height)',
        maxHeight: 'calc(100vh - var(--app-utility-bar-height) - 16px)',
        overflowY: 'auto',
        overscrollBehavior: 'contain',
        pr: 0.5,
        isolation: 'isolate',
      }}
    >
      {railContent}
    </Stack>
  );
}
