import React from 'react';
import { Box, Stack } from '@mui/material';
import CaseInsightsPanel from '../CaseInsightsPanel.jsx';
import SimilarCasesPanel from '../SimilarCasesPanel.jsx';
import LiveActivityPanel from '../LiveActivityPanel.jsx';

/** Comparison, live status, and decision-support detail for the analyst. */
export default function CaseIntelligenceTab({
  identifier,
  detail,
  findings,
  evidence,
  transactions,
  decisions,
  summaries,
  executions,
  currentNode,
  workflowStatus,
}) {
  return (
    <Stack spacing={2}>
      <CaseInsightsPanel
        detail={detail}
        findings={findings}
        evidence={evidence}
        transactions={transactions}
        decisions={decisions}
        summaries={summaries}
        executions={executions}
        showSignals={false}
      />
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: 2 }}>
        <SimilarCasesPanel identifier={identifier} />
        <LiveActivityPanel
          executions={executions}
          currentNode={currentNode}
          workflowStatus={workflowStatus}
        />
      </Box>
    </Stack>
  );
}
