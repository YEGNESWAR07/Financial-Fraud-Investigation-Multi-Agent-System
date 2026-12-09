import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Box, ButtonBase, Paper, Popper, Typography } from '@mui/material';
import { textOf } from '../utils/format.js';

const HOVER_CLOSE_DELAY_MS = 120;

/**
 * Discloses the full evidence passage only while the specific reference is
 * hovered, focused, or pressed. Uses Popper (not Modal/Popover) so hovering
 * never locks body scroll or renders a backdrop that steals pointer events.
 */
export default function EvidenceHover({
  children,
  fullText,
  label = '',
  ariaLabel = '',
}) {
  const anchorRef = useRef(null);
  const paperRef = useRef(null);
  const closeTimerRef = useRef(null);
  const [open, setOpen] = useState(false);
  const detail = textOf(fullText);
  const accessibleName = ariaLabel || `Show evidence details${label ? ` for ${label}` : ''}`;

  const clearCloseTimer = useCallback(() => {
    if (closeTimerRef.current !== null) {
      clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
  }, []);

  const show = useCallback(() => {
    clearCloseTimer();
    if (detail) setOpen(true);
  }, [clearCloseTimer, detail]);

  const hideNow = useCallback(() => {
    clearCloseTimer();
    setOpen(false);
  }, [clearCloseTimer]);

  const scheduleHide = useCallback(() => {
    clearCloseTimer();
    closeTimerRef.current = setTimeout(() => {
      closeTimerRef.current = null;
      setOpen(false);
    }, HOVER_CLOSE_DELAY_MS);
  }, [clearCloseTimer]);

  const closeAndRestoreFocus = useCallback(() => {
    hideNow();
    const anchor = anchorRef.current;
    if (anchor && typeof window !== 'undefined' && window.requestAnimationFrame) {
      window.requestAnimationFrame(() => anchor.focus());
    } else if (anchor) {
      anchor.focus();
    }
  }, [hideNow]);

  useEffect(() => () => clearCloseTimer(), [clearCloseTimer]);

  useEffect(() => {
    if (!open) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeAndRestoreFocus();
      }
    };
    const handlePointerDown = (event) => {
      const target = event.target;
      if (
        anchorRef.current?.contains(target) ||
        paperRef.current?.contains(target)
      ) {
        return;
      }
      hideNow();
    };
    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('touchstart', handlePointerDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('touchstart', handlePointerDown);
    };
  }, [open, closeAndRestoreFocus, hideNow]);

  const handleBlur = useCallback(
    (event) => {
      const next = event.relatedTarget;
      if (next && paperRef.current?.contains(next)) {
        return;
      }
      hideNow();
    },
    [hideNow],
  );

  return (
    <>
      <ButtonBase
        ref={anchorRef}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={accessibleName}
        onMouseEnter={show}
        onMouseLeave={scheduleHide}
        onFocus={show}
        onBlur={handleBlur}
        onTouchStart={show}
        onClick={show}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            event.preventDefault();
            closeAndRestoreFocus();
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
      <Popper
        open={open && Boolean(detail)}
        anchorEl={anchorRef.current}
        placement="bottom-start"
        modifiers={[{ name: 'offset', options: { offset: [0, 4] } }]}
        sx={{ zIndex: (theme) => theme.zIndex.tooltip }}
      >
        <Paper
          ref={paperRef}
          role="dialog"
          aria-label={`${accessibleName} details`}
          onMouseEnter={show}
          onMouseLeave={scheduleHide}
          sx={{
            maxWidth: 'min(520px, calc(100vw - 32px))',
            maxHeight: 'min(360px, 60vh)',
            overflowY: 'auto',
            bgcolor: 'background.paper',
            color: 'text.primary',
            border: '1px solid',
            borderColor: 'divider',
            boxShadow: 3,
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
        </Paper>
      </Popper>
    </>
  );
}
