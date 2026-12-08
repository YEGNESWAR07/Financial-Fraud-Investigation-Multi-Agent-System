import { describe, expect, it } from 'vitest';
import { buildInvestigationPacket } from '../utils/caseInsights.js';

describe('buildInvestigationPacket', () => {
  it('escapes backslashes and pipes in Markdown table cells', () => {
    const packet = buildInvestigationPacket({
      detail: {
        customers: [{
          name: 'East\\West | Branch',
        }],
      },
    });

    expect(packet).toContain('East\\\\West \\| Branch');
  });
});
