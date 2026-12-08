import { createTheme } from '@mui/material/styles';

const SANS = '"Inter", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';
const MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';

const DARK_CANVAS = '#090D16';
const DARK_SURFACE = '#111827';
const DARK_RECESSED = '#182235';
const DARK_LINE = 'rgba(148, 163, 184, 0.16)';
const DARK_HOVER = 'rgba(94, 234, 212, 0.04)';
const DARK_ACCENT = '#5EEAD4';

const LIGHT_CANVAS = '#F3F6FA';
const LIGHT_SURFACE = '#FFFFFF';
const LIGHT_RECESSED = '#EAEFF5';
const LIGHT_LINE = 'rgba(15, 23, 42, 0.08)';
const LIGHT_HOVER = 'rgba(15, 118, 110, 0.03)';
const LIGHT_HOVER_BORDER = 'rgba(15, 118, 110, 0.28)';
const LIGHT_ACCENT = '#0F766E';
const LIGHT_SHADOW = '0 1px 2px rgba(15, 23, 42, 0.05), 0 4px 12px rgba(15, 23, 42, 0.03)';

const EASE = 'cubic-bezier(0.2, 0.8, 0.2, 1)';

/**
 * Layered financial console theme: flat in dark mode, quietly dimensional in
 * light mode. Surfaces stay crisp; no ambient gradients, glass blur, or lifts.
 */
export function createAppTheme(mode = 'light') {
  const dark = mode === 'dark';
  const canvas = dark ? DARK_CANVAS : LIGHT_CANVAS;
  const surface = dark ? DARK_SURFACE : LIGHT_SURFACE;
  const recessed = dark ? DARK_RECESSED : LIGHT_RECESSED;
  const line = dark ? DARK_LINE : LIGHT_LINE;
  const accent = dark ? DARK_ACCENT : LIGHT_ACCENT;
  const hover = dark ? DARK_HOVER : LIGHT_HOVER;
  const hoverBorder = dark ? DARK_ACCENT : LIGHT_HOVER_BORDER;
  const elevatedShadow = dark ? 'none' : LIGHT_SHADOW;
  const scrollbarTrack = dark ? DARK_RECESSED : '#E4EAF2';
  const scrollbarThumb = dark ? '#3B4B63' : '#B8C6D6';
  const scrollbarThumbHover = dark ? '#556A86' : '#8FA2B8';

  return createTheme({
    palette: {
      mode,
      primary: dark
        ? { main: '#5EEAD4', dark: '#2DD4BF', light: '#99F6E4', contrastText: '#042F2E' }
        : { main: '#0F766E', dark: '#115E59', light: '#14B8A6', contrastText: '#FFFFFF' },
      secondary: dark
        ? { main: '#A5B4FC', dark: '#818CF8', light: '#C7D2FE', contrastText: '#1E1B4B' }
        : { main: '#4338CA', dark: '#3730A3', light: '#6366F1', contrastText: '#FFFFFF' },
      background: {
        default: canvas,
        paper: surface,
        recessed,
      },
      text: {
        primary: dark ? '#EAF1FB' : '#0F172A',
        secondary: dark ? '#9FB0C9' : '#516279',
      },
      divider: line,
      success: { main: dark ? '#34D399' : '#15803D' },
      warning: { main: dark ? '#FBBF24' : '#B45309' },
      error: { main: dark ? '#F87171' : '#B91C1C' },
      info: { main: dark ? '#60A5FA' : '#1D4ED8' },
    },
    typography: {
      fontFamily: SANS,
      h4: { fontSize: '1.5rem', fontWeight: 700, letterSpacing: '-0.025em', lineHeight: 1.25 },
      h5: { fontSize: '1.25rem', fontWeight: 700, letterSpacing: '-0.02em', lineHeight: 1.3 },
      h6: { fontSize: '1.0625rem', fontWeight: 600, letterSpacing: '-0.015em', lineHeight: 1.4 },
      subtitle1: { fontSize: '0.9375rem', fontWeight: 600, lineHeight: 1.45 },
      subtitle2: { fontSize: '0.8125rem', fontWeight: 600, lineHeight: 1.45 },
      body1: { fontSize: '0.9375rem', lineHeight: 1.6 },
      body2: { fontSize: '0.84375rem', lineHeight: 1.55 },
      button: { fontSize: '0.8125rem', fontWeight: 600, textTransform: 'none', letterSpacing: 0 },
      caption: { fontSize: '0.75rem', lineHeight: 1.45 },
      overline: {
        fontSize: '0.6875rem',
        fontWeight: 700,
        letterSpacing: '0.12em',
        lineHeight: 1.4,
      },
    },
    shape: { borderRadius: 10 },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          html: {
            scrollbarGutter: 'stable',
          },
          body: {
            fontVariantNumeric: 'tabular-nums',
            fontFeatureSettings: "'tnum' 1, 'cv11' 1",
            backgroundColor: canvas,
          },
          '*': {
            scrollbarWidth: 'thin',
            scrollbarColor: `${scrollbarThumb} ${scrollbarTrack}`,
            '&::-webkit-scrollbar': {
              width: 9,
              height: 9,
            },
            '&::-webkit-scrollbar-track': {
              backgroundColor: scrollbarTrack,
              borderRadius: 999,
            },
            '&::-webkit-scrollbar-thumb': {
              backgroundColor: scrollbarThumb,
              borderRadius: 999,
              border: `2px solid ${scrollbarTrack}`,
            },
            '&::-webkit-scrollbar-thumb:hover': {
              backgroundColor: scrollbarThumbHover,
            },
            '&::-webkit-scrollbar-button': {
              display: 'none',
            },
            '&::-webkit-scrollbar-corner': {
              backgroundColor: scrollbarTrack,
            },
          },
          '@keyframes appFadeIn': {
            from: { opacity: 0, transform: 'translateY(4px)' },
            to: { opacity: 1, transform: 'none' },
          },
          '@keyframes appFadeInOnly': {
            from: { opacity: 0 },
            to: { opacity: 1 },
          },
          '@keyframes nodePulseRing': {
            '0%': { opacity: 0.7, transform: 'scale(0.98)' },
            '70%': { opacity: 0, transform: 'scale(1.07)' },
            '100%': { opacity: 0, transform: 'scale(1.07)' },
          },
          '@keyframes appSkeletonShimmer': {
            from: { backgroundPosition: '200% 0' },
            to: { backgroundPosition: '-200% 0' },
          },
          '.app-fade-in': {
            animation: `appFadeIn 180ms ${EASE} both`,
          },
          '.MuiDialog-paper, .MuiDrawer-paper': {
            animation: `appFadeInOnly 180ms ${EASE} both`,
          },
          '.app-interactive-card': {
            transition: `border-color 180ms ${EASE}, background-color 180ms ${EASE}, box-shadow 180ms ${EASE}`,
            '&:hover': {
              borderColor: hoverBorder,
              backgroundColor: hover,
              boxShadow: dark ? 'none' : LIGHT_SHADOW,
            },
          },
        },
      },
      MuiPaper: {
        styleOverrides: {
          root: {
            backgroundImage: 'none',
            backgroundColor: surface,
            border: `1px solid ${line}`,
            borderRadius: 10,
          },
        },
        variants: [
          {
            props: { variant: 'elevation' },
            style: { boxShadow: elevatedShadow },
          },
        ],
      },
      MuiCard: {
        defaultProps: { elevation: 0 },
        styleOverrides: {
          root: {
            backgroundImage: 'none',
            backgroundColor: surface,
            border: `1px solid ${line}`,
            borderRadius: 10,
            boxShadow: elevatedShadow,
            transition: `border-color 180ms ${EASE}, background-color 180ms ${EASE}`,
            '&:hover': {
              borderColor: hoverBorder,
              backgroundColor: hover,
            },
          },
        },
      },
      MuiAppBar: {
        defaultProps: { elevation: 0, color: 'default' },
        styleOverrides: {
          root: {
            backgroundImage: 'none',
            backgroundColor: surface,
            borderBottom: `1px solid ${line}`,
            boxShadow: 'none',
          },
        },
      },
      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: {
          root: {
            borderRadius: 8,
            paddingInline: 14,
            transition: `background-color 140ms ${EASE}, border-color 140ms ${EASE}, color 140ms ${EASE}, transform 140ms ${EASE}`,
            '&:hover': { transform: 'none' },
            '&:active': { transform: 'scale(0.985)' },
          },
          contained: {
            boxShadow: 'none',
            backgroundImage: 'none',
            '&:hover': { boxShadow: 'none', backgroundImage: 'none' },
          },
          containedPrimary: {
            backgroundColor: dark ? '#2DD4BF' : '#0F766E',
            '&:hover': { backgroundColor: dark ? '#5EEAD4' : '#115E59' },
          },
          outlined: {
            borderColor: line,
            '&:hover': { borderColor: accent },
          },
        },
      },
      MuiIconButton: {
        styleOverrides: {
          root: {
            borderRadius: 8,
            '&:active': { transform: 'scale(0.94)' },
          },
        },
      },
      MuiChip: {
        styleOverrides: {
          root: {
            borderRadius: 6,
            fontWeight: 600,
            fontSize: '0.74rem',
            borderColor: line,
          },
          outlined: { borderColor: line },
        },
      },
      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            borderRadius: 8,
            backgroundColor: recessed,
            fontSize: '0.875rem',
            '& fieldset': { borderColor: line },
          },
        },
      },
      MuiTableCell: {
        styleOverrides: {
          root: {
            borderBottom: `1px solid ${line}`,
            padding: '10px 14px',
          },
          head: {
            fontWeight: 700,
            fontSize: '0.68rem',
            letterSpacing: '0.075em',
            textTransform: 'uppercase',
            color: dark ? '#9FB0C9' : '#516279',
            backgroundColor: recessed,
          },
          body: { fontSize: '0.8125rem' },
          sizeSmall: { padding: '8px 12px' },
        },
      },
      MuiTableRow: {
        styleOverrides: {
          root: {
            transition: `background-color 180ms ${EASE}`,
            '&.MuiTableRow-hover:hover': {
              backgroundColor: hover,
              '& > td:first-of-type': { borderLeftColor: hoverBorder },
            },
            '&.Mui-selected': {
              backgroundColor: hover,
              '& > td:first-of-type': {
                borderLeft: '3px solid',
                borderLeftColor: accent,
              },
            },
          },
        },
      },
      MuiTableContainer: {
        styleOverrides: {
          root: {
            maxHeight: 560,
            overflow: 'auto',
            overscrollBehavior: 'contain',
            WebkitOverflowScrolling: 'touch',
            '@media (max-width:600px)': {
              maxHeight: 420,
            },
          },
        },
      },
      MuiTooltip: {
        defaultProps: { arrow: true },
        styleOverrides: {
          tooltip: {
            fontSize: '0.75rem',
            backgroundColor: dark ? '#182235' : '#0F172A',
            color: dark ? '#EAF1FB' : '#FFFFFF',
            border: `1px solid ${line}`,
          },
          arrow: { color: dark ? '#182235' : '#0F172A' },
        },
      },
      MuiTab: {
        styleOverrides: {
          root: {
            textTransform: 'none',
            fontWeight: 600,
            minHeight: 46,
            minWidth: 0,
            fontSize: '0.875rem',
            color: dark ? '#9FB0C9' : '#516279',
            '&.Mui-selected': { color: accent },
          },
        },
      },
      MuiTabs: {
        styleOverrides: {
          indicator: { height: 2, backgroundColor: accent },
        },
      },
      MuiDialog: {
        styleOverrides: {
          paper: {
            borderRadius: 12,
            backgroundImage: 'none',
            backgroundColor: surface,
            border: `1px solid ${line}`,
            boxShadow: dark ? 'none' : LIGHT_SHADOW,
          },
        },
      },
      MuiAlert: {
        styleOverrides: {
          root: { borderRadius: 8, alignItems: 'center' },
        },
      },
      MuiLinearProgress: {
        styleOverrides: {
          root: { borderRadius: 999, height: 6, backgroundColor: recessed },
          bar: { borderRadius: 999 },
        },
      },
      MuiDivider: {
        styleOverrides: {
          root: { borderColor: line },
        },
      },
      MuiDrawer: {
        styleOverrides: {
          paper: {
            backgroundImage: 'none',
            backgroundColor: surface,
            borderRight: `1px solid ${line}`,
          },
        },
      },
      MuiSkeleton: {
        styleOverrides: {
          root: {
            backgroundColor: dark ? '#182235' : '#E4EAF2',
            '&::after': {
              background: dark
                ? 'linear-gradient(90deg, transparent, rgba(148, 163, 184, 0.16), transparent)'
                : 'linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.85), transparent)',
              backgroundSize: '200% 100%',
              animation: `appSkeletonShimmer 1.6s ${EASE} infinite`,
            },
          },
        },
      },
    },
  });
}

export const MONO_FONT_FAMILY = MONO;
export default createAppTheme;
