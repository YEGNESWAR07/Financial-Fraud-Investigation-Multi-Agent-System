import React, { useCallback, useRef, useState } from 'react';
import { Box, ButtonBase, Popover, Typography } from '@mui/material';
import { textOf } from '../utils/format.js';

/**
 * Discloses the full evidence passage only while the specific reference is
 * hovered, focused, or pressed. The popover content is not part of the card
 * body, so no evidence text is permanently rendered in a review card.
 */
export default function EvidenceHover({
  children,
  fullText,
  label = '',
  ariaLabel = '',
}) {
  const anchorRef = useRef(null);
  const [open, setOpen] = useState(false);
  const detail = textOf(fullText);
  const accessibleName = ariaLabel || `Show evidence details${label ? ` for ${label}` : ''}`;

  const show = useCallback(() => {
    if (detail) setOpen(true);
  }, [detail]);

  const hide = useCallback(() => setOpen(false), []);

  const handleClose = useCallback((event, reason) => {
    setOpen(false);
    if (reason === 'escapeKeyDown' || reason === 'backdropClick') {
      const anchor = anchorRef.current;
      if (anchor && typeof window !== 'undefined' && window.requestAnimationFrame) {
        window.requestAnimationFrame(() => anchor.focus());
      } else if (anchor) {
        anchor.focus();
      }
    }
  }, []);

  return (
    <>
      <ButtonBase
        ref={anchorRef}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={accessibleName}
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={hide}
        onTouchStart={show}
        onTouchEnd={hide}
        onClick={show}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            event.preventDefault();
            handleClose(event, 'escapeKeyDown');
            return;
          }
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            show();
          }
        }}
        sx={{
          display: 'inline-flex',
          minWidth: 0,
          p: 0,
          font: 'inherit',
          color: 'inherit',
          textAlign: 'left',
          cursor: 'help',
          textDecoration: 'underline dotted',
          textUnderlineOffset: '2px',
          '&:hover': { bgcolor: 'transparent' },
        }}
      >
        {children}
      </ButtonBase>
      <Popover
        open={open && Boolean(detail)}
        anchorEl={anchorRef.current}
        onClose={handleClose}
        disableAutoFocus
        disableEnforceFocus
        disableRestoreFocus
        anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
        transformOrigin={{ vertical: 'top', horizontal: 'left' }}
        TransitionProps={{ timeout: 0 }}
        PaperProps={{
          role: 'dialog',
          'aria-label': `${accessibleName} details`,
          sx: {
            maxWidth: 'min(520px, calc(100vw - 32px))',
            bgcolor: 'background.paper',
            color: 'text.primary',
            border: '1px solid',
            borderColor: 'divider',
            boxShadow: 3,
          },
        }}
      >
        <Box sx={{ p: 1.5 }}>
          <Typography
            variant="body2"
            sx={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word', lineHeight: 1.6 }}
          >
            {detail}
          </Typography>
        </Box>
      </Popover>
    </>
  );
}
