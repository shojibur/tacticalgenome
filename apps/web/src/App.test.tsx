import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { GenomeGraph, GenomeMeta, Pattern, PatternEvidence } from './api/genome';
import App from './App';
import { useGenomeStore } from './store';

const { getGenomeMeta, getPatternEvidence, getTeamGraph } = vi.hoisted(() => ({
  getGenomeMeta: vi.fn(),
  getPatternEvidence: vi.fn(),
  getTeamGraph: vi.fn(),
}));

vi.mock('./api/genome', () => ({ getGenomeMeta, getPatternEvidence, getTeamGraph }));
vi.mock('./components/GenomeScene', () => ({
  GenomeScene: ({ onSelect }: { onSelect: (id: string) => void }) => (
    <div data-testid="genome-scene">
      <button onClick={() => onSelect('pattern-1')} type="button">
        Select 3D pattern node
      </button>
    </div>
  ),
}));
vi.mock('./components/EvidenceInspector', () => ({
  EvidenceInspector: ({ evidence }: { evidence: PatternEvidence | null }) => (
    <div data-testid="evidence-inspector">{evidence?.pattern.label ?? 'No evidence selected'}</div>
  ),
}));

const meta: GenomeMeta = {
  source: 'synthetic',
  generated_at: '2026-12-30T00:00:00Z',
  parameters: { method: 'partial_order', window_seconds: 8, min_rounds: 3 },
  interpretation_notice: 'Temporal co-occurrence does not establish intent or causation.',
  teams: [
    { id: 'team-one', name: 'Synthetic Vanguard', maps: ['Synthetic Map'] },
    { id: 'team-two', name: 'Synthetic Echo', maps: ['Synthetic Map'] },
  ],
};

const graph: GenomeGraph = {
  source: 'synthetic',
  team_id: 'team-one',
  nodes: [
    {
      id: 'pattern-1',
      type: 'pattern',
      label: 'Smoke + Signal',
      round_support: 18,
      series_support: 3,
      occurrence_count: 18,
      groups: [['Smoke', 'Signal']],
    },
    {
      id: 'ability:Smoke',
      type: 'ability',
      label: 'Smoke',
      round_support: 0,
      series_support: 0,
      occurrence_count: 18,
      groups: [],
    },
  ],
  edges: [{ source: 'pattern-1', target: 'ability:Smoke', type: 'pattern_ability', weight: 18 }],
  null_baseline: {
    method: 'circular shift',
    runs: 20,
    candidate_count_mean: 0,
    candidate_count_max: 0,
    empirical_p_at_least_observed: 0.05,
  },
};

const evidence = {
  source: 'synthetic',
  team_id: 'team-one',
  pattern: {
    ...graph.nodes[0],
    type: 'pattern',
    median_span_seconds: 0.7,
    occurrences: [],
  } as Pattern,
  occurrences: [],
  filtered_round_support: 18,
  filtered_series_support: 3,
  context: {
    analyzed_rounds: 24,
    pattern_rounds: 18,
    pattern_share: 0.75,
    pattern_outcomes: {
      wins: 12,
      rounds: 18,
      rate: 12 / 18,
      interval_low: 0.43,
      interval_high: 0.85,
    },
    team_baseline: {
      wins: 18,
      rounds: 24,
      rate: 0.75,
      interval_low: 0.55,
      interval_high: 0.88,
    },
  },
  variations: [
    {
      series_id: 'series-one',
      series_label: 'Synthetic Invitational',
      map: 'Synthetic Map',
      side: 'attacker',
      round_support: 6,
      occurrence_count: 6,
      median_span_seconds: 0.7,
      timing: [
        {
          ability: 'Smoke',
          median_offset_seconds: 0,
          min_offset_seconds: 0,
          max_offset_seconds: 0,
        },
      ],
    },
  ],
} as PatternEvidence;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  useGenomeStore.setState({
    meta: null,
    graph: null,
    evidence: null,
    selectedTeamId: '',
    selectedPatternId: '',
    mapFilter: '',
    sideFilter: '',
    query: '',
    minRounds: 3,
    graphLoading: false,
    evidenceLoading: false,
    error: null,
  });
});

describe('genome explorer journey', () => {
  it('loads team patterns, selects a 3D node, and shows its evidence', async () => {
    getGenomeMeta.mockResolvedValue(meta);
    getTeamGraph.mockResolvedValue(graph);
    getPatternEvidence.mockResolvedValue(evidence);
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: 'ok' }) }),
    );

    render(<App />);

    expect(screen.getByRole('heading', { name: /decode the dna/i })).toBeInTheDocument();
    expect(await screen.findByText('Synthetic Vanguard')).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: /smoke \+ signal/i })).toBeInTheDocument();
    expect(screen.getByTestId('genome-scene')).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByTestId('evidence-inspector')).toHaveTextContent('Smoke + Signal'),
    );

    fireEvent.click(screen.getByRole('button', { name: 'Select 3D pattern node' }));
    await waitFor(() =>
      expect(getPatternEvidence).toHaveBeenCalledWith(
        'team-one',
        'pattern-1',
        { map: '', side: '' },
        expect.any(AbortSignal),
      ),
    );
    expect(screen.getByRole('status')).toHaveTextContent('API online');
    expect(screen.getByText('SYNTHETIC DATA')).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByRole('region', { name: /evidence-backed insight/i })).toHaveTextContent(
        '18 / 24',
      ),
    );
    expect(
      screen.getByRole('region', { name: /cross-match variation comparison/i }),
    ).toHaveTextContent('Synthetic Invitational');
    expect(
      screen.getByRole('region', { name: /cross-match variation comparison/i }),
    ).toHaveTextContent('series-one');
  });

  it('shows API unavailability rather than a fabricated healthy state', async () => {
    getGenomeMeta.mockRejectedValue(new Error('Local genome request failed (503).'));
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('connection refused')));

    render(<App />);

    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('API unavailable'));
    expect(
      await screen.findByRole('heading', { name: /no genome artifact is loaded/i }),
    ).toBeInTheDocument();
  });
});
