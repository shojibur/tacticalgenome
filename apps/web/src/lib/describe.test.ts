import { describe, expect, it } from 'vitest';
import type { GraphNode } from '../api/genome';
import { confidenceLevel, playSentence, sequenceLabel } from './describe';

const pattern: GraphNode = {
  id: 'pattern-smoke-signal',
  type: 'pattern',
  label: 'Smoke wall + Signal pulse',
  round_support: 12,
  series_support: 3,
  occurrence_count: 12,
  groups: [['Smoke wall'], ['Signal pulse']],
  players: ['Aster 1', 'Aster 2'],
  median_span_seconds: 1.2,
};

describe('coach-facing pattern language', () => {
  it('uses grouped order and evidence counts without causal phrasing', () => {
    expect(sequenceLabel([['Smoke wall', 'Recon sweep'], ['Signal pulse']])).toBe(
      'Smoke wall + Recon sweep → Signal pulse',
    );
    expect(playSentence(pattern, 24, 'attacker')).toBe(
      '2 distinct players appear in supporting Smoke wall → Signal pulse events within 1.2s, across 12 of 24 analysed rounds on attack.',
    );
  });

  it('keeps confidence tiers tied to support and independent series', () => {
    expect(confidenceLevel(12, 3, 24)).toBe('Strong');
    expect(confidenceLevel(6, 2, 24)).toBe('Moderate');
    expect(confidenceLevel(4, 1, 24)).toBe('Early signal');
  });
});
