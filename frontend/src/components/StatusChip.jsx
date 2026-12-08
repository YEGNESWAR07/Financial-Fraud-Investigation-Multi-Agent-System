import React from 'react';
import { Chip } from '@mui/material';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked';
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutline';
import ScheduleIcon from '@mui/icons-material/Schedule';
import FlagIcon from '@mui/icons-material/Flag';
import GavelIcon from '@mui/icons-material/Gavel';
import VerifiedUserIcon from '@mui/icons-material/VerifiedUser';
import { humanize } from '../utils/format.js';

const MAPS = {
  decision: {
    APPROVE: ['success', CheckCircleOutlineIcon],
    REJECT: ['error', ErrorOutlineIcon],
    REQUEST_MORE_EVIDENCE: ['warning', WarningAmberIcon],
  },
  verification: {
    VERIFIED: ['success', VerifiedUserIcon],
    NOT_EVIDENCED: ['error', ErrorOutlineIcon],
    INSUFFICIENT_EVIDENCE: ['warning', WarningAmberIcon],
    PENDING: ['default', ScheduleIcon],
  },
  node: {
    STARTED: ['info', PlayCircleOutlineIcon],
    COMPLETED: ['success', CheckCircleOutlineIcon],
    FAILED: ['error', ErrorOutlineIcon],
    SKIPPED: ['default', RadioButtonUncheckedIcon],
  },
  finding: {
    FACT: ['info', InfoOutlinedIcon],
    INDICATOR: ['warning', FlagIcon],
    HYPOTHESIS: ['secondary', GavelIcon],
  },
  confidence: {
    HIGH: ['success', CheckCircleOutlineIcon],
    MEDIUM: ['warning', InfoOutlinedIcon],
    LOW: ['default', InfoOutlinedIcon],
  },
  priority: {
    LOW: ['default', InfoOutlinedIcon],
    MEDIUM: ['info', InfoOutlinedIcon],
    HIGH: ['warning', FlagIcon],
    CRITICAL: ['error', ErrorOutlineIcon],
  },
  severity: {
    LOW: ['default', InfoOutlinedIcon],
    MEDIUM: ['info', InfoOutlinedIcon],
    HIGH: ['warning', FlagIcon],
    CRITICAL: ['error', ErrorOutlineIcon],
  },
  case: {
    INITIATED: ['info', InfoOutlinedIcon],
    IN_PROGRESS: ['info', PlayCircleOutlineIcon],
    PENDING_REVIEW: ['warning', ScheduleIcon],
    COMPLETED: ['success', CheckCircleOutlineIcon],
    ERROR: ['error', ErrorOutlineIcon],
  },
  workflow: {
    PENDING: ['default', RadioButtonUncheckedIcon],
    RUNNING: ['info', PlayCircleOutlineIcon],
    AWAITING_REVIEW: ['warning', ScheduleIcon],
    COMPLETED: ['success', CheckCircleOutlineIcon],
    ERROR: ['error', ErrorOutlineIcon],
    MANUAL_REVIEW: ['error', WarningAmberIcon],
  },
};

const DETECTION_ORDER = [
  'decision',
  'verification',
  'node',
  'finding',
  'confidence',
  'priority',
  'severity',
  'case',
  'workflow',
];

function detectType(key) {
  for (const type of DETECTION_ORDER) {
    if (Object.prototype.hasOwnProperty.call(MAPS[type], key)) return type;
  }
  return null;
}

/** Consistent colored chip for every status-ish value in the application. */
export default function StatusChip({
  value,
  type = 'auto',
  label,
  size = 'small',
  variant = 'outlined',
  showIcon = true,
  sx,
}) {
  const key = String(value ?? '').toUpperCase();
  const resolvedType = type === 'auto' ? detectType(key) : type;
  const entry = resolvedType && MAPS[resolvedType]
    ? MAPS[resolvedType][key]
    : null;
  const color = entry ? entry[0] : 'default';
  const Icon = entry ? entry[1] : InfoOutlinedIcon;

  return (
    <Chip
      size={size}
      variant={variant}
      color={color}
      label={label ?? humanize(value)}
      icon={showIcon ? <Icon fontSize="small" /> : undefined}
      sx={sx}
    />
  );
}
