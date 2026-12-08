export const SEVERITY_KEYS = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];

/**
 * Severity uses its own palette instead of generic semantic tones so the
 * ranking stays readable against both light and dark surfaces.
 * bar: chart segment, text: legend label, soft: legend chip background.
 */
const PALETTES = {
  light: {
    CRITICAL: { bar: '#DC2626', text: '#B91C1C', soft: '#FEF2F2' },
    HIGH: { bar: '#EA580C', text: '#C2410C', soft: '#FFF7ED' },
    MEDIUM: { bar: '#D97706', text: '#92400E', soft: '#FFFBEB' },
    LOW: { bar: '#0D9488', text: '#0F766E', soft: '#F0FDFA' },
  },
  dark: {
    CRITICAL: { bar: '#F87171', text: '#FCA5A5', soft: 'rgba(248, 113, 113, 0.14)' },
    HIGH: { bar: '#FB923C', text: '#FDBA74', soft: 'rgba(251, 146, 60, 0.14)' },
    MEDIUM: { bar: '#FBBF24', text: '#FCD34D', soft: 'rgba(251, 191, 36, 0.14)' },
    LOW: { bar: '#2DD4BF', text: '#5EEAD4', soft: 'rgba(45, 212, 191, 0.14)' },
  },
};

/** Return the severity colors for the active theme mode. */
export function severityPalette(mode = 'light') {
  return PALETTES[mode] ?? PALETTES.light;
}
