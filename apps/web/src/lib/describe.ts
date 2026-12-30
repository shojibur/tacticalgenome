import type { GraphNode } from '../api/genome';

export type ConfidenceLevel = 'Strong' | 'Moderate' | 'Early signal';

export function sequenceLabel(groups: string[][]): string {
  return groups
    .map((group) => (group.length > 1 ? group.join(' + ') : (group[0] ?? 'Event')))
    .join(' → ');
}

export function formatSeconds(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds))
    return 'timing unavailable';
  return `${seconds < 10 ? seconds.toFixed(1) : seconds.toFixed(0)}s`;
}

export function sideLabel(side: string): string {
  if (side === 'attacker') return 'on attack';
  if (side === 'defender') return 'on defense';
  return 'across both sides';
}

export function playSentence(node: GraphNode, analyzedRounds: number, side: string): string {
  const players = node.players?.length ? node.players.length : 2;
  const abilities = sequenceLabel(node.groups);
  const span = formatSeconds(node.median_span_seconds);
  const share =
    analyzedRounds > 0 ? `${node.round_support} of ${analyzedRounds}` : `${node.round_support}`;
  return `${players} distinct players appear in supporting ${abilities} events within ${span}, across ${share} analysed rounds ${sideLabel(side)}.`;
}

export function confidenceLevel(
  roundSupport: number,
  seriesSupport: number,
  analyzedRounds: number,
): ConfidenceLevel {
  if (roundSupport >= 10 && seriesSupport >= 3 && analyzedRounds >= 10) return 'Strong';
  if (roundSupport >= 5 && seriesSupport >= 2 && analyzedRounds >= 5) return 'Moderate';
  return 'Early signal';
}

export function confidenceWidth(level: ConfidenceLevel): string {
  if (level === 'Strong') return '100%';
  if (level === 'Moderate') return '66%';
  return '33%';
}
