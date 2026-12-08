import React from 'react';
import {
  Box,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tooltip,
  Typography,
} from '@mui/material';
import StatusChip from './StatusChip.jsx';
import EvidenceHover from './EvidenceHover.jsx';
import { asArray, textOf } from '../utils/format.js';
import { evidenceFullText, findEvidence } from '../utils/evidence.js';

/** Agent findings with schema-validated statement, evidence refs and verification state. */
export default function FindingsTable({ findings = [], sources = [], title }) {
  const rows = Array.isArray(findings) ? findings : [];
  const evidenceSources = Array.isArray(sources) ? sources : [];

  return (
    <Paper>
      {title && (
        <Box sx={{ px: 2, pt: 2 }}>
          <Typography variant="h6">{title}</Typography>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
            Hover or focus an evidence reference or verification note to read its full content.
          </Typography>
        </Box>
      )}
      <TableContainer>
        <Table size="small" stickyHeader>
          <TableHead>
            <TableRow>
              <TableCell>Finding ID</TableCell>
              <TableCell>Agent</TableCell>
              <TableCell>Type</TableCell>
              <TableCell>Statement</TableCell>
              <TableCell>Evidence Refs</TableCell>
              <TableCell>Confidence</TableCell>
              <TableCell>Verification</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.length === 0 ? (
              <TableRow>
                <TableCell colSpan={7} align="center">
                  <Typography variant="body2" color="text.secondary" sx={{ py: 3 }}>
                    No agent findings have been recorded for this case yet.
                  </Typography>
                </TableCell>
              </TableRow>
            ) : (
              rows.map((finding, index) => {
                const statement = finding.statement ?? finding.finding_text ?? '';
                const refs = asArray(finding.evidence_refs ?? finding.evidence_references);
                const confidence = finding.confidence ?? finding.confidence_level ?? 'MEDIUM';
                const verification = finding.verification_status ?? 'PENDING';
                const notes = textOf(finding.verification_notes);

                return (
                  <TableRow key={finding.finding_id ?? finding.id ?? index} hover>
                    <TableCell>
                      <Typography variant="body2" sx={{ fontFamily: 'monospace', fontSize: '0.75rem' }} noWrap>
                        {finding.finding_id ?? finding.id ?? '-'}
                      </Typography>
                    </TableCell>
                    <TableCell>{finding.agent_name ?? '-'}</TableCell>
                    <TableCell>
                      <StatusChip value={finding.finding_type ?? 'FACT'} type="finding" />
                    </TableCell>
                    <TableCell sx={{ minWidth: 260, maxWidth: 440 }}>
                      <Tooltip title={textOf(statement)}>
                        <Typography variant="body2" sx={{ lineHeight: 1.5 }}>
                          {textOf(statement) || '-'}
                        </Typography>
                      </Tooltip>
                    </TableCell>
                    <TableCell sx={{ maxWidth: 260 }}>
                      {refs.length === 0 ? (
                        <Typography variant="body2" color="text.secondary">-</Typography>
                      ) : (
                        refs.map((ref, refIndex) => {
                          const reference = textOf(ref);
                          const fullText =
                            evidenceFullText(findEvidence(ref, evidenceSources)) || reference;
                          return (
                            <EvidenceHover
                              key={`${reference}-${refIndex}`}
                              label={reference}
                              fullText={fullText}
                            >
                              <Box
                                component="span"
                                sx={{
                                  mr: 0.5,
                                  mb: 0.25,
                                  px: 0.75,
                                  py: 0.15,
                                  borderRadius: 1,
                                  bgcolor: 'action.hover',
                                  fontFamily: 'monospace',
                                  fontSize: '0.68rem',
                                  wordBreak: 'break-word',
                                }}
                              >
                                {reference || '-'}
                              </Box>
                            </EvidenceHover>
                          );
                        })
                      )}
                    </TableCell>
                    <TableCell>
                      <StatusChip value={confidence} type="confidence" />
                    </TableCell>
                    <TableCell>
                      <StatusChip value={verification} type="verification" />
                      {notes && (
                        <EvidenceHover label="verification note" fullText={notes}>
                          <Typography
                            component="span"
                            variant="caption"
                            color="text.secondary"
                            sx={{ display: 'block', mt: 0.5 }}
                          >
                            Verification note
                          </Typography>
                        </EvidenceHover>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </TableContainer>
    </Paper>
  );
}
