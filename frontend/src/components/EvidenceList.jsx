import React, { useState } from 'react';
import {
  Box,
  Button,
  Chip,
  LinearProgress,
  Link,
  Paper,
  Stack,
  Typography,
} from '@mui/material';
import FindInPageIcon from '@mui/icons-material/FindInPage';
import { MONO_FONT_FAMILY } from '../theme.js';
import { formatScore, safeExternalUrl, textOf } from '../utils/format.js';

function scoreInfo(raw) {
  const numeric = Number(raw);
  if (!Number.isFinite(numeric)) return { percent: 0, tone: 'default', label: '-' };
  const percent = numeric >= 0 && numeric <= 1 ? numeric * 100 : Math.min(100, Math.max(0, numeric));
  const tone = percent >= 70 ? 'success' : percent >= 40 ? 'warning' : 'default';
  return { percent, tone, label: formatScore(raw) };
}

function EvidenceCard({ item, index }) {
  const [expanded, setExpanded] = useState(false);
  const score = scoreInfo(item.similarity_score ?? item.score);
  const source = textOf(item.source_document) || 'Unknown source';
  const page = item.page_number ?? item.page;
  const sourceLabel = page !== undefined && page !== null && page !== '' && Number(page) > 0
    ? `${source} - p.${page}`
    : source;
  const sourceUrl = safeExternalUrl(item.source_url);
  const isExternal = item.source_type === 'EXTERNAL';
  const content = textOf(item.content);

  return (
    <Paper sx={{ overflow: 'hidden' }} aria-label={`Evidence passage ${index + 1}`}>
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 2,
          px: 2,
          py: 1.5,
          borderBottom: '1px solid',
          borderColor: 'divider',
          bgcolor: 'background.recessed',
        }}
      >
        <Stack direction="row" spacing={0.75} alignItems="center" sx={{ minWidth: 0 }} flexWrap="wrap" useFlexGap>
          <Chip
            size="small"
            variant="outlined"
            color="primary"
            label={sourceLabel}
            sx={{ maxWidth: '100%' }}
          />
          <Typography variant="caption" color="text.secondary" sx={{ fontFamily: MONO_FONT_FAMILY }}>
            {isExternal ? 'EXTERNAL SOURCE' : `CHUNK ${String(index + 1).padStart(2, '0')}`}
          </Typography>
        </Stack>
        <Box sx={{ width: { xs: 96, sm: 132 }, flexShrink: 0 }}>
          <Stack direction="row" justifyContent="space-between" sx={{ mb: 0.5 }}>
            <Typography variant="caption" color="text.secondary" sx={{ fontSize: '0.65rem' }}>
              {isExternal ? 'SEARCH SCORE' : 'MATCH'}
            </Typography>
            <Typography
              variant="caption"
              color={`${score.tone}.main`}
              sx={{ fontSize: '0.68rem', fontWeight: 700, fontFamily: MONO_FONT_FAMILY }}
            >
              {score.label}
            </Typography>
          </Stack>
          <LinearProgress
            variant="determinate"
            value={score.percent}
            color={score.tone === 'default' ? 'primary' : score.tone}
            aria-label={`Similarity ${score.label}`}
          />
        </Box>
      </Box>

      <Box component="blockquote" sx={{ position: 'relative', m: 0, p: 2, pl: 3.25 }}>
        <Typography
          component="span"
          aria-hidden="true"
          sx={{
            position: 'absolute',
            left: 10,
            top: 8,
            fontFamily: 'Georgia, serif',
            fontSize: 30,
            lineHeight: 1,
            color: 'primary.main',
            opacity: 0.35,
          }}
        >
          &ldquo;
        </Typography>
        <Box
          sx={{
            borderLeft: '2px solid',
            borderColor: 'primary.main',
            pl: 1.5,
            ml: 0.5,
          }}
        >
          <Typography
            variant="body2"
            sx={{
              lineHeight: 1.78,
              color: 'text.primary',
              display: '-webkit-box',
              WebkitLineClamp: expanded ? 'unset' : 7,
              WebkitBoxOrient: 'vertical',
              overflow: 'hidden',
              wordBreak: 'break-word',
            }}
          >
            {content || 'No content available for this passage.'}
          </Typography>
        </Box>

        {item.query_text && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>
            Retrieved for: {textOf(item.query_text)}
          </Typography>
        )}

        {sourceUrl && (
          <Link
            href={sourceUrl}
            target="_blank"
            rel="noopener noreferrer"
            variant="caption"
            sx={{ display: 'block', mt: 1.25, overflowWrap: 'anywhere' }}
          >
            View official source
          </Link>
        )}

        {content.length > 320 && (
          <Button size="small" onClick={() => setExpanded((value) => !value)} sx={{ mt: 0.5 }}>
            {expanded ? 'Show less' : 'Read full passage'}
          </Button>
        )}

        {item.chunk_id && (
          <Typography
            variant="caption"
            color="text.secondary"
            sx={{ display: 'block', mt: 1, fontFamily: MONO_FONT_FAMILY, fontSize: '0.68rem' }}
          >
            {textOf(item.chunk_id)}
          </Typography>
        )}
      </Box>
    </Paper>
  );
}

/** Retrieved policy passages rendered as readable editorial citations. */
export default function EvidenceList({
  evidence = [],
  emptyMessage = 'No evidence has been retrieved for this case yet.',
}) {
  const items = Array.isArray(evidence) ? evidence : [];

  if (items.length === 0) {
    return (
      <Paper sx={{ p: 4, textAlign: 'center' }}>
        <FindInPageIcon color="disabled" sx={{ fontSize: 40 }} />
        <Typography color="text.secondary" sx={{ mt: 1 }}>
          {emptyMessage}
        </Typography>
      </Paper>
    );
  }

  return (
    <Stack spacing={1.5}>
      {items.map((item, index) => (
        <EvidenceCard key={item.chunk_id ?? index} item={item} index={index} />
      ))}
    </Stack>
  );
}
