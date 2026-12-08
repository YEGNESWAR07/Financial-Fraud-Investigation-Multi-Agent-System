import { describe, expect, it } from 'vitest';
import { SEVERITY_KEYS, severityPalette } from '../utils/severity.js';

describe('severityPalette', () => {
  it('defines bar, text, and soft colors for every severity in both modes', () => {
    for (const mode of ['light', 'dark']) {
      const palette = severityPalette(mode);
      for (const key of SEVERITY_KEYS) {
        expect(palette[key].bar).toMatch(/^(#|rgba?\()/);
        expect(palette[key].text).toMatch(/^(#|rgba?\()/);
        expect(palette[key].soft).toMatch(/^(#|rgba?\()/);
      }
    }
  });

  it('uses distinct colors for light and dark modes', () => {
    const light = severityPalette('light');
    const dark = severityPalette('dark');
    for (const key of SEVERITY_KEYS) {
      expect(light[key].bar).not.toBe(dark[key].bar);
      expect(light[key].text).not.toBe(dark[key].text);
    }
  });

  it('falls back to the light palette for an unknown mode', () => {
    expect(severityPalette('unknown')).toEqual(severityPalette('light'));
  });
});
