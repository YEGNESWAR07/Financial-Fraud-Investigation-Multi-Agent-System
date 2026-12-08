import React, { useMemo, useState } from 'react';
import {
  Box,
  ButtonBase,
  Chip,
  Divider,
  Drawer,
  IconButton,
  InputAdornment,
  MenuItem,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import SearchIcon from '@mui/icons-material/Search';
import StatusChip from '../StatusChip.jsx';
import { MONO_FONT_FAMILY } from '../../theme.js';
import { formatAmount, formatDate, formatDateTime } from '../../utils/format.js';
import { isControlTarget } from '../../utils/dom.js';
import { isSuspicious, KeyValue, rawDataText } from './CaseParts.jsx';

function FlagChip({ suspicious }) {
  return suspicious
    ? <StatusChip value="HIGH" type="severity" label="Suspicious" />
    : <Chip size="small" variant="outlined" label="Normal" />;
}

function TransactionDetailDrawer({ transaction, onClose }) {
  return (
    <Drawer
      anchor="right"
      open={Boolean(transaction)}
      onClose={onClose}
      PaperProps={{ sx: { width: { xs: '100%', sm: 460 } } }}
      aria-label="Transaction detail"
    >
      {transaction && (
        <Stack sx={{ height: '100%' }}>
          <Stack
            direction="row"
            alignItems="center"
            justifyContent="space-between"
            sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.recessed' }}
          >
            <Box>
              <Typography variant="subtitle2">Transaction detail</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ fontFamily: MONO_FONT_FAMILY }}>
                {transaction.transaction_id}
              </Typography>
            </Box>
            <IconButton size="small" onClick={onClose} aria-label="close transaction detail">
              <CloseIcon fontSize="small" />
            </IconButton>
          </Stack>
          <Box sx={{ p: 2, overflowY: 'auto', overscrollBehavior: 'contain' }}>
            <Stack direction="row" spacing={1} sx={{ mb: 2 }}>
              <FlagChip suspicious={isSuspicious(transaction)} />
              <Chip size="small" variant="outlined" label={transaction.transaction_type ?? 'Unknown type'} />
            </Stack>
            <KeyValue label="Amount" value={formatAmount(transaction.amount, transaction.currency)} mono />
            <KeyValue label="Date" value={formatDateTime(transaction.transaction_date)} mono />
            <KeyValue label="Customer ID" value={transaction.customer_id} mono />
            <KeyValue label="Channel" value={transaction.channel ?? '-'} />
            <KeyValue label="Counterparty" value={transaction.counterparty ?? '-'} />
            <KeyValue label="Counterparty country" value={transaction.counterparty_country ?? '-'} />
            <Divider sx={{ my: 1.5 }} />
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
              Description
            </Typography>
            <Typography variant="body2" sx={{ lineHeight: 1.7, mb: 2 }}>
              {transaction.description || 'No description was provided.'}
            </Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
              Raw data
            </Typography>
            <Box
              component="pre"
              sx={{
                m: 0,
                p: 1.5,
                borderRadius: '8px',
                bgcolor: 'background.recessed',
                fontFamily: MONO_FONT_FAMILY,
                fontSize: '0.74rem',
                lineHeight: 1.6,
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
              }}
            >
              {rawDataText(transaction)}
            </Box>
          </Box>
        </Stack>
      )}
    </Drawer>
  );
}

function TransactionFilters({ search, onSearch, filter, onFilter, shown, total, flagged }) {
  return (
    <Paper sx={{ p: 2 }}>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} alignItems={{ sm: 'center' }} useFlexGap sx={{ minWidth: 0, flexWrap: 'wrap' }}>
        <TextField
          size="small"
          fullWidth
          placeholder="Search by transaction ID, counterparty, type..."
          value={search}
          onChange={(event) => onSearch(event.target.value)}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment>
            ),
          }}
        />
        <TextField
          select
          size="small"
          label="Flag filter"
          value={filter}
          onChange={(event) => onFilter(event.target.value)}
          sx={{ minWidth: { xs: '100%', sm: 190 } }}
        >
          <MenuItem value="ALL">All transactions</MenuItem>
          <MenuItem value="SUSPICIOUS">Suspicious only</MenuItem>
          <MenuItem value="NORMAL">Normal only</MenuItem>
        </TextField>
      </Stack>
      <Stack direction="row" spacing={1} sx={{ mt: 1.5 }} flexWrap="wrap" useFlexGap>
        <Chip size="small" variant="outlined" label={`${shown} of ${total}`} />
        <Chip size="small" color="warning" variant="outlined" label={`${flagged} flagged`} />
      </Stack>
    </Paper>
  );
}

function TransactionTable({ transactions, onSelect }) {
  return (
    <TableContainer component={Paper}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell>Transaction ID</TableCell>
            <TableCell>Date</TableCell>
            <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>Type</TableCell>
            <TableCell>Counterparty</TableCell>
            <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>Country</TableCell>
            <TableCell align="right">Amount</TableCell>
            <TableCell>Flag</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {transactions.length === 0 ? (
            <TableRow>
              <TableCell colSpan={7} align="center">
                <Typography variant="body2" color="text.secondary" sx={{ py: 3 }}>
                  No transactions match the current filters.
                </Typography>
              </TableCell>
            </TableRow>
          ) : (
            transactions.map((item) => (
              <TableRow
                key={item.id ?? item.transaction_id}
                hover
                onClick={(event) => {
                  if (isControlTarget(event)) return;
                  onSelect(item);
                }}
                sx={{
                  cursor: 'pointer',
                  '& > td:first-of-type': {
                    borderLeft: isSuspicious(item) ? '3px solid' : '3px solid transparent',
                    borderLeftColor: isSuspicious(item) ? 'warning.main' : 'transparent',
                  },
                }}
              >
                <TableCell>
                  <ButtonBase
                    type="button"
                    onClick={(event) => {
                      event.stopPropagation();
                      onSelect(item);
                    }}
                    aria-label={`Inspect transaction ${item.transaction_id}`}
                    sx={{
                      fontFamily: MONO_FONT_FAMILY,
                      fontSize: '0.74rem',
                      color: 'primary.main',
                      textDecoration: 'underline',
                      textUnderlineOffset: '3px',
                      borderRadius: 1,
                      px: 0.25,
                      mx: -0.25,
                    }}
                  >
                    {item.transaction_id}
                  </ButtonBase>
                </TableCell>
                <TableCell>
                  <Typography variant="caption" color="text.secondary">
                    {formatDate(item.transaction_date)}
                  </Typography>
                </TableCell>
                <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>
                  {item.transaction_type ?? '-'}
                </TableCell>
                <TableCell sx={{ maxWidth: 180 }}>
                  <Typography variant="body2" noWrap>{item.counterparty ?? '-'}</Typography>
                </TableCell>
                <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>
                  {item.counterparty_country ?? '-'}
                </TableCell>
                <TableCell align="right">
                  <Typography
                    variant="body2"
                    sx={{ fontFamily: MONO_FONT_FAMILY, fontWeight: 700, whiteSpace: 'nowrap' }}
                  >
                    {formatAmount(item.amount, item.currency)}
                  </Typography>
                </TableCell>
                <TableCell><FlagChip suspicious={isSuspicious(item)} /></TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

/** Transaction triage table, filters, and the per-transaction detail drawer. */
export default function CaseTransactionsTab({ transactions = [] }) {
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('ALL');
  const [selected, setSelected] = useState(null);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return transactions.filter((item) => {
      if (filter === 'SUSPICIOUS' && !isSuspicious(item)) return false;
      if (filter === 'NORMAL' && isSuspicious(item)) return false;
      if (!term) return true;
      return [item.transaction_id, item.customer_id, item.counterparty, item.transaction_type, item.description]
        .some((value) => String(value ?? '').toLowerCase().includes(term));
    });
  }, [filter, search, transactions]);

  const flagged = useMemo(() => transactions.filter(isSuspicious).length, [transactions]);

  return (
    <Stack spacing={2}>
      <TransactionFilters
        search={search}
        onSearch={setSearch}
        filter={filter}
        onFilter={setFilter}
        shown={filtered.length}
        total={transactions.length}
        flagged={flagged}
      />
      <TransactionTable transactions={filtered} onSelect={setSelected} />
      <TransactionDetailDrawer transaction={selected} onClose={() => setSelected(null)} />
    </Stack>
  );
}
