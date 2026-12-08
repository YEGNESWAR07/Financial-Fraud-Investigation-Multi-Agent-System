import React from 'react';
import {
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import NodeTimeline from '../NodeTimeline.jsx';
import StatusChip from '../StatusChip.jsx';
import { formatDateTime, formatDuration, humanize } from '../../utils/format.js';

function ExecutionTable({ executions }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell>Node</TableCell>
            <TableCell>Status</TableCell>
            <TableCell>Started</TableCell>
            <TableCell>Duration</TableCell>
            <TableCell>Validation</TableCell>
            <TableCell>Routing</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {executions.length === 0 ? (
            <TableRow>
              <TableCell colSpan={6} align="center">
                <Typography variant="body2" color="text.secondary" sx={{ py: 3 }}>
                  No node executions have been recorded yet. Start the investigation to populate the audit trail.
                </Typography>
              </TableCell>
            </TableRow>
          ) : (
            executions.map((item, index) => (
              <TableRow key={`${item.node_name}-${index}`} hover>
                <TableCell>{humanize(item.node_name)}</TableCell>
                <TableCell><StatusChip value={item.status ?? 'STARTED'} type="node" /></TableCell>
                <TableCell>
                  <Typography variant="caption" color="text.secondary">
                    {formatDateTime(item.started_at)}
                  </Typography>
                </TableCell>
                <TableCell>{formatDuration(item.started_at, item.completed_at)}</TableCell>
                <TableCell>{item.validation_result ?? '-'}</TableCell>
                <TableCell>{item.routing_decision ?? '-'}</TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

/** Pipeline visualization plus the underlying node execution log. */
export default function CaseAuditTab({
  nodes = [],
  completedNodes = [],
  currentNode,
  executions = [],
  workflowStatus,
}) {
  return (
    <Stack spacing={2}>
      <NodeTimeline
        nodes={nodes}
        completedNodes={completedNodes}
        currentNode={currentNode}
        executions={executions}
        workflowStatus={workflowStatus}
        title="Workflow execution timeline"
        subtitle="Node order, validation, routing, and exception branches recorded for this case."
      />
      <ExecutionTable executions={executions} />
    </Stack>
  );
}
