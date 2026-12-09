import React, { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControl,
  FormControlLabel,
  FormHelperText,
  Link,
  MenuItem,
  Paper,
  Radio,
  RadioGroup,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import GavelIcon from '@mui/icons-material/Gavel';
import SendIcon from '@mui/icons-material/Send';
import StatusChip from './StatusChip.jsx';
import EvidenceHover from './EvidenceHover.jsx';
import { asArray, citationLabel, safeExternalUrl, textOf } from '../utils/format.js';
import { evidenceFullText, findEvidence } from '../utils/evidence.js';

const DECISIONS = ['APPROVE', 'REJECT', 'REQUEST_MORE_EVIDENCE'];
const DECISION_HELP = {
  APPROVE: 'I have reviewed the evidence and approve the investigation findings.',
  REJECT: 'I have reviewed the evidence and reject the current findings.',
  REQUEST_MORE_EVIDENCE: 'Return to policy retrieval and gather additional evidence before deciding.',
};

const TEMPLATE_STORAGE_KEY = 'fraud-console-rationale-templates';

function loadTemplates() {
  try {
    const raw = window.localStorage.getItem(TEMPLATE_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item) =>
      item &&
      typeof item === 'object' &&
      typeof item.id === 'string' &&
      typeof item.name === 'string' &&
      typeof item.text === 'string' &&
      DECISIONS.includes(item.decision),
    );
  } catch (error) {
    return [];
  }
}

function persistTemplates(templates) {
  try {
    window.localStorage.setItem(TEMPLATE_STORAGE_KEY, JSON.stringify(templates));
  } catch (error) {
    // The dialog still works for this session when browser storage is blocked.
  }
}

function Section({ title, children }) {
  return (
    <Box sx={{ mb: 2.5 }}>
      <Typography variant="subtitle2" color="text.secondary" sx={{ mb: 1, letterSpacing: '0.04em' }}>
        {title}
      </Typography>
      {children}
    </Box>
  );
}

/** Mandatory human-in-the-loop review gate. Opens on any AWAITING_REVIEW response. */
export default function AnalystReviewDialog({
  open,
  onClose,
  payload,
  onSubmit,
  submitting = false,
  reviewMessage = '',
}) {
  const [decision, setDecision] = useState('APPROVE');
  const [rationale, setRationale] = useState('');
  const [analystId, setAnalystId] = useState('analyst_01');
  const [notes, setNotes] = useState('');
  const [templates, setTemplates] = useState(loadTemplates);
  const [templateSelection, setTemplateSelection] = useState('');

  const availableDecisions = React.useMemo(() => {
    const allowed = asArray(payload && payload.allowed_decisions)
      .map((value) => textOf(value).toUpperCase())
      .filter((value) => DECISIONS.includes(value));
    return allowed.length > 0 ? allowed : DECISIONS;
  }, [payload]);

  useEffect(() => {
    if (!open) return;
    setDecision(availableDecisions[0]);
    setRationale('');
    setAnalystId('analyst_01');
    setNotes('');
    setTemplateSelection('');
  }, [open, payload, availableDecisions]);

  const summary = payload && payload.evidence_summary;
  const summaryText =
    typeof summary === 'string'
      ? summary
      : textOf((summary && (summary.summary_text ?? summary.summary)) || '');
  const verifiedIds = asArray(summary && summary.verified_finding_ids);
  const gaps = asArray(summary && summary.evidence_gaps);
  const findings = asArray(payload && payload.findings);
  const verifications = asArray(payload && payload.verification_results);
  const citations = asArray(payload && payload.citations);
  const retrievedEvidence = asArray(payload && payload.retrieved_evidence);
  const transactions = asArray(payload && payload.transactions);
  const evidenceSources = [...citations, ...retrievedEvidence, ...transactions];

  const trimmedRationale = rationale.trim();
  const rationaleInvalid = trimmedRationale.length > 0 && trimmedRationale.length < 10;
  const canSubmit =
    availableDecisions.includes(decision) && trimmedRationale.length >= 10 && !submitting;

  const applyTemplate = (value) => {
    setTemplateSelection(value);
    if (!value) return;
    if (value.startsWith('builtin:')) {
      const key = value.slice('builtin:'.length);
      setDecision(key);
      setRationale(DECISION_HELP[key] ?? '');
      return;
    }
    const template = templates.find((item) => item.id === value.slice('custom:'.length));
    if (template) {
      setDecision(template.decision);
      setRationale(template.text);
    }
  };

  const saveTemplate = () => {
    if (trimmedRationale.length < 10) return;
    const id = `${Date.now()}`;
    const next = [
      ...templates,
      {
        id,
        name: `${textOf(decision).replace(/_/g, ' ')} rationale ${templates.length + 1}`,
        decision,
        text: trimmedRationale,
      },
    ].slice(-12);
    setTemplates(next);
    persistTemplates(next);
    setTemplateSelection(`custom:${id}`);
  };

  const deleteTemplate = () => {
    const id = templateSelection.startsWith('custom:') ? templateSelection.slice('custom:'.length) : '';
    if (!id) return;
    const next = templates.filter((item) => item.id !== id);
    setTemplates(next);
    persistTemplates(next);
    setTemplateSelection('');
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!canSubmit) return;
    onSubmit({
      decision,
      rationale: trimmedRationale,
      analyst_id: analystId.trim() || 'analyst_01',
      additional_notes: notes.trim(),
    });
  };

  return (
    <Dialog
      open={Boolean(open)}
      onClose={submitting ? undefined : onClose}
      fullWidth
      maxWidth="md"
      scroll="paper"
      aria-labelledby="analyst-review-title"
    >
      <Box component="form" onSubmit={handleSubmit}>
        <DialogTitle id="analyst-review-title" sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
          <Box
            sx={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: 38,
              height: 38,
              borderRadius: 2,
              bgcolor: 'warning.main',
              color: 'warning.contrastText',
            }}
          >
            <GavelIcon fontSize="small" />
          </Box>
          <Box>
            <Typography variant="h6" component="span">Analyst Review Required</Typography>
            <Typography variant="caption" color="text.secondary" display="block">
              {payload?.case_number ? `Case ${payload.case_number}` : 'Workflow paused for human decision'}
              {payload?.node ? ` - ${payload.node}` : ''}
            </Typography>
          </Box>
        </DialogTitle>

        <DialogContent dividers>
          {reviewMessage && (
            <Alert severity="info" sx={{ mb: 2.5 }}>
              {reviewMessage}
            </Alert>
          )}

          <Section title="EVIDENCE SUMMARY">
            <Paper variant="outlined" sx={{ p: 1.75, bgcolor: 'action.hover' }}>
              <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', lineHeight: 1.65 }}>
                {summaryText || 'No evidence summary was provided by the investigation.'}
              </Typography>
            </Paper>
            {verifiedIds.length > 0 && (
              <Box sx={{ mt: 1.25 }}>
                {verifiedIds.map((id, index) => (
                  <Chip
                    key={`${textOf(id)}-${index}`}
                    size="small"
                    color="success"
                    variant="outlined"
                    label={textOf(id)}
                    sx={{ mr: 0.5, mb: 0.5, fontFamily: 'monospace' }}
                  />
                ))}
              </Box>
            )}
            {gaps.length > 0 && (
              <Box sx={{ mt: 1.25 }}>
                <Typography variant="caption" color="warning.main" sx={{ fontWeight: 700 }}>
                  Evidence gaps
                </Typography>
                {gaps.map((gap, index) => (
                  <Typography key={`${textOf(gap)}-${index}`} variant="caption" color="text.secondary" display="block">
                    - {textOf(gap)}
                  </Typography>
                ))}
              </Box>
            )}
          </Section>

          <Section title={`AGENT FINDINGS (${findings.length})`}>
            {evidenceSources.length > 0 && (
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.75 }}>
                Hover or focus an evidence reference to view its source content.
              </Typography>
            )}
            <Stack spacing={1}>
              {findings.length === 0 && (
                <Typography variant="body2" color="text.secondary">No findings to review.</Typography>
              )}
              {findings.map((finding, index) => (
                <Paper key={finding.finding_id ?? index} variant="outlined" sx={{ p: 1.5 }}>
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mb: 0.5 }}>
                    <StatusChip value={finding.finding_type ?? 'FACT'} type="finding" size="small" />
                    <StatusChip value={finding.confidence ?? 'MEDIUM'} type="confidence" size="small" />
                    <StatusChip value={finding.verification_status ?? 'PENDING'} type="verification" size="small" />
                    <Typography variant="caption" color="text.secondary" sx={{ ml: 'auto' }}>
                      {textOf(finding.finding_id ?? finding.agent_name ?? '')}
                    </Typography>
                  </Stack>
                  <Typography variant="body2">
                    {textOf(finding.statement ?? finding.finding_text ?? '')}
                  </Typography>
                  {asArray(finding.evidence_refs ?? finding.evidence_references).length > 0 && (
                    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.75 }}>
                      Refs:{' '}
                      {asArray(finding.evidence_refs ?? finding.evidence_references).map((reference, refIndex) => (
                        <React.Fragment key={`${textOf(reference)}-${refIndex}`}>
                          {refIndex > 0 && ', '}
                          <EvidenceHover
                            label={textOf(reference)}
                            fullText={evidenceFullText(findEvidence(reference, evidenceSources))}
                          >
                            {textOf(reference)}
                          </EvidenceHover>
                        </React.Fragment>
                      ))}
                    </Typography>
                  )}
                </Paper>
              ))}
            </Stack>
          </Section>

          <Section title={`VERIFICATION RESULTS (${verifications.length})`}>
            <Stack spacing={1}>
              {verifications.length === 0 && (
                <Typography variant="body2" color="text.secondary">No verification results were supplied.</Typography>
              )}
              {verifications.map((item, index) => (
                <Box key={index} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
                  <StatusChip value={item.status ?? 'PENDING'} type="verification" size="small" />
                  <Box>
                    <Typography variant="body2">{textOf(item.statement ?? '')}</Typography>
                    <Typography variant="caption" color="text.secondary">
                      {textOf(item.reason ?? item.notes ?? '')}
                    </Typography>
                  </Box>
                </Box>
              ))}
            </Stack>
          </Section>

          <Section title={`CITATIONS (${citations.length})`}>
            {citations.length > 0 && (
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
                Hover or focus a citation to read the full approved passage.
              </Typography>
            )}
            {citations.length === 0 ? (
              <Typography variant="body2" color="text.secondary">No citations supplied.</Typography>
            ) : (
              <Stack spacing={0.5}>
                {citations.map((citation, index) => {
                  const fullText =
                    evidenceFullText(citation) ||
                    evidenceFullText(findEvidence(citation?.chunk_id, retrievedEvidence));
                  return (
                    <React.Fragment key={index}>
                      <EvidenceHover
                        label={citationLabel(citation, index)}
                        fullText={fullText}
                      >
                        <Typography component="span" variant="caption" color="text.secondary">
                          [{index + 1}] {citationLabel(citation, index)}
                        </Typography>
                      </EvidenceHover>
                      {safeExternalUrl(citation?.source_url) && (
                        <Link
                          href={safeExternalUrl(citation.source_url)}
                          target="_blank"
                          rel="noopener noreferrer"
                          variant="caption"
                          sx={{ ml: 1 }}
                        >
                          Open source
                        </Link>
                      )}
                    </React.Fragment>
                  );
                })}
              </Stack>
            )}
          </Section>

          <Divider sx={{ my: 2 }} />

          <Typography variant="subtitle1" gutterBottom>
            Record your decision
          </Typography>
          <Typography variant="caption" color="text.secondary" display="block" sx={{ mb: 2 }}>
            All decisions are made by a human analyst and stored in the audit trail.
          </Typography>

          <FormControl component="fieldset" error={!decision} disabled={submitting} sx={{ width: '100%', mb: 2 }}>
            <RadioGroup
              value={decision}
              onChange={(event) => {
                setDecision(event.target.value);
                setTemplateSelection('');
              }}
            >
              {availableDecisions.map((option) => (
                <FormControlLabel
                  key={option}
                  value={option}
                  control={<Radio />}
                  label={
                    <Box>
                      <Typography variant="body2" sx={{ fontWeight: 600 }}>
                        {textOf(option).replace(/_/g, ' ')}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {DECISION_HELP[option]}
                      </Typography>
                    </Box>
                  }
                />
              ))}
            </RadioGroup>
            {!decision && <FormHelperText>Select a decision.</FormHelperText>}
          </FormControl>

          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ sm: 'center' }} sx={{ mb: 1.5 }}>
            <TextField
              select
              size="small"
              label="Rationale template"
              value={templateSelection}
              onChange={(event) => applyTemplate(event.target.value)}
              disabled={submitting}
              sx={{ minWidth: { xs: '100%', sm: 260 }, flex: 1 }}
              helperText="Start from a standard or saved rationale."
            >
              <MenuItem value="">Write my own</MenuItem>
              {availableDecisions.map((option) => (
                <MenuItem key={`builtin-${option}`} value={`builtin:${option}`}>
                  {textOf(option).replace(/_/g, ' ')} - standard
                </MenuItem>
              ))}
              {templates.map((template) => (
                <MenuItem key={template.id} value={`custom:${template.id}`}>
                  Saved - {template.name}
                </MenuItem>
              ))}
            </TextField>
            <Button
              size="small"
              variant="outlined"
              disabled={submitting || trimmedRationale.length < 10}
              onClick={saveTemplate}
              sx={{ whiteSpace: 'nowrap' }}
            >
              Save as template
            </Button>
            {templateSelection.startsWith('custom:') && (
              <Button
                size="small"
                color="inherit"
                disabled={submitting}
                onClick={deleteTemplate}
                sx={{ whiteSpace: 'nowrap' }}
              >
                Delete
              </Button>
            )}
          </Stack>

          <TextField
            label="Rationale"
            value={rationale}
            onChange={(event) => {
              setRationale(event.target.value);
              setTemplateSelection('');
            }}
            disabled={submitting}
            required
            multiline
            minRows={3}
            fullWidth
            error={rationaleInvalid}
            FormHelperTextProps={{ sx: { width: '100%' } }}
            helperText={
              <Stack direction="row" justifyContent="space-between" spacing={1} sx={{ width: '100%' }}>
                <Box component="span">
                  {rationaleInvalid
                    ? 'Add a little more detail before submitting.'
                    : 'Mandatory - minimum 10 characters.'}
                </Box>
                <Box
                  component="span"
                  sx={{
                    fontFamily: 'monospace',
                    fontWeight: 700,
                    color: rationaleInvalid ? 'error.main' : trimmedRationale.length >= 10 ? 'success.main' : 'text.secondary',
                    flexShrink: 0,
                  }}
                >
                  {trimmedRationale.length}/10 min
                </Box>
              </Stack>
            }
            sx={{ mb: 2 }}
          />

          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mb: 2 }}>
            <TextField
              label="Analyst ID"
              value={analystId}
              onChange={(event) => setAnalystId(event.target.value)}
              disabled={submitting}
              fullWidth
              helperText="Defaults to analyst_01"
            />
            <TextField
              label="Additional notes (optional)"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              disabled={submitting}
              fullWidth
              multiline
              minRows={1}
            />
          </Stack>
        </DialogContent>

        <DialogActions sx={{ px: 3, py: 2, gap: 1 }}>
          <Button onClick={onClose} color="inherit" disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            variant="contained"
            startIcon={submitting ? <CircularProgress size={18} color="inherit" /> : <SendIcon />}
            disabled={!canSubmit}
          >
            {submitting ? 'Submitting...' : 'Submit Decision'}
          </Button>
        </DialogActions>
      </Box>
    </Dialog>
  );
}
