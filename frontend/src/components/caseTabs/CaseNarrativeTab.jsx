import React from 'react';
import { Box, Button, Divider, Link, Paper, Stack, Typography } from '@mui/material';
import DescriptionIcon from '@mui/icons-material/Description';
import DownloadIcon from '@mui/icons-material/Download';
import {
  asArray,
  citationLabel,
  formatDateTime,
  safeExternalUrl,
  textOf,
} from '../../utils/format.js';
import { BulletList } from './CaseParts.jsx';

function NarrativeCitations({ citations }) {
  return (
    <Paper sx={{ p: 2 }}>
      <Typography variant="subtitle2" gutterBottom>Citations</Typography>
      {citations.length === 0 ? (
        <Typography variant="body2" color="text.secondary">No citations recorded.</Typography>
      ) : (
        <Box component="ol" sx={{ pl: 2.5, m: 0 }}>
          {citations.map((item, index) => (
            <Box component="li" key={index} sx={{ mb: 0.5 }}>
              <Typography variant="body2">{citationLabel(item, index)}</Typography>
              {safeExternalUrl(item?.source_url) && (
                <Link
                  href={safeExternalUrl(item.source_url)}
                  target="_blank"
                  rel="noopener noreferrer"
                  variant="caption"
                >
                  Open official source
                </Link>
              )}
            </Box>
          ))}
        </Box>
      )}
    </Paper>
  );
}

function NarrativeDocument({ narrative, onDownload }) {
  return (
    <Paper sx={{ p: { xs: 2, sm: 2.5 } }}>
      <Stack direction="row" justifyContent="space-between" alignItems="flex-start" spacing={2} flexWrap="wrap" useFlexGap>
        <Box>
          <Typography variant="subtitle1">Final investigation narrative</Typography>
          <Typography variant="caption" color="text.secondary">
            Generated {formatDateTime(narrative.generated_at)}
          </Typography>
        </Box>
        <Button size="small" startIcon={<DownloadIcon />} onClick={onDownload}>
          Download report
        </Button>
      </Stack>
      <Divider sx={{ my: 2 }} />
      <Typography sx={{ whiteSpace: 'pre-wrap', lineHeight: 1.9 }}>
        {narrative.narrative_text ?? '-'}
      </Typography>
      {narrative.analyst_decision_summary && (
        <Box sx={{ mt: 3, p: 2, borderRadius: '8px', bgcolor: 'background.recessed' }}>
          <Typography variant="subtitle2" gutterBottom>Analyst decision summary</Typography>
          <Typography variant="body2">{textOf(narrative.analyst_decision_summary)}</Typography>
        </Box>
      )}
    </Paper>
  );
}

function NarrativeEmpty() {
  return (
    <Paper sx={{ p: 4, textAlign: 'center' }}>
      <DescriptionIcon color="disabled" sx={{ fontSize: 40 }} />
      <Typography variant="h6" sx={{ mt: 1 }}>No final narrative yet</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
        The narrative is generated after the analyst submits a decision in the review step.
      </Typography>
    </Paper>
  );
}

/** Final report, supporting facts, and centralized citation labels. */
export default function CaseNarrativeTab({ narrative, onDownload }) {
  if (!narrative) return <NarrativeEmpty />;

  return (
    <Stack spacing={2}>
      <NarrativeDocument narrative={narrative} onDownload={onDownload} />
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 2 }}>
        <Paper sx={{ p: 2 }}>
          <Typography variant="subtitle2" gutterBottom>Facts</Typography>
          <BulletList items={narrative.facts} empty="No facts recorded." />
        </Paper>
        <Paper sx={{ p: 2 }}>
          <Typography variant="subtitle2" gutterBottom>Indicators</Typography>
          <BulletList items={narrative.indicators} empty="No indicators recorded." />
        </Paper>
        <Paper sx={{ p: 2 }}>
          <Typography variant="subtitle2" gutterBottom>Hypotheses</Typography>
          <BulletList items={narrative.hypotheses} empty="No hypotheses recorded." />
        </Paper>
      </Box>
      <NarrativeCitations citations={asArray(narrative.citations)} />
    </Stack>
  );
}
