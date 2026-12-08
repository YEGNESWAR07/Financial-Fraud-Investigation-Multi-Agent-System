import React from 'react';
import { Box, Chip, Paper, Stack, Typography } from '@mui/material';
import FindingsTable from '../FindingsTable.jsx';
import EvidenceList from '../EvidenceList.jsx';
import { asArray, textOf } from '../../utils/format.js';
import { BulletList } from './CaseParts.jsx';

function EvidenceSummaries({ summaries }) {
  if (summaries.length === 0) return null;
  return (
    <Paper sx={{ p: 2 }}>
      <Typography variant="subtitle1" gutterBottom>Evidence summaries</Typography>
      <Stack spacing={1.75}>
        {summaries.map((summary, index) => (
          <Box key={summary.id ?? index}>
            <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>
              {summary.summary_text ?? '-'}
            </Typography>
            <Stack direction="row" spacing={0.5} sx={{ mt: 1 }} flexWrap="wrap" useFlexGap>
              {asArray(summary.verified_finding_ids).map((id, idIndex) => (
                <Chip
                  key={`${textOf(id)}-${idIndex}`}
                  size="small"
                  color="success"
                  variant="outlined"
                  label={textOf(id)}
                />
              ))}
            </Stack>
            {asArray(summary.evidence_gaps).length > 0 && (
              <Box sx={{ mt: 1 }}>
                <Typography variant="caption" color="warning.main" sx={{ fontWeight: 700 }}>
                  Evidence gaps
                </Typography>
                <BulletList items={summary.evidence_gaps} />
              </Box>
            )}
          </Box>
        ))}
      </Stack>
    </Paper>
  );
}

/** Findings, verifier summaries, and retrieved policy passages. */
export default function CaseEvidenceTab({ findings = [], sources = [], summaries = [], evidence = [] }) {
  return (
    <Stack spacing={2}>
      <FindingsTable findings={findings} sources={sources} title="Agent findings" />
      <EvidenceSummaries summaries={summaries} />
      <Box>
        <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
          Retrieved policy passages
        </Typography>
        <EvidenceList evidence={evidence} />
      </Box>
    </Stack>
  );
}
