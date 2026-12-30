import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { GenomeGraph, GenomeMeta, Pattern, PatternEvidence, TeamBrief } from './api/genome';
import App from './App';
import { useGenomeStore } from './store';

const { getGenomeMeta, getPatternEvidence, getTeamBrief, getTeamGraph } = vi.hoisted(() => ({
  getGenomeMeta: vi.fn(),
  getPatternEvidence: vi.fn(),
  getTeamBrief: vi.fn(),
  getTeamGraph: vi.fn(),
}));

vi.mock('./api/genome', () => ({ getGenomeMeta, getPatternEvidence, getTeamBrief, getTeamGraph }));
vi.mock('./components/GenomeScene', () => ({
  GenomeScene: ({ onSelect }: { onSelect: (id: string) => void }) => (
    <div data-testid="genome-scene">
      <button onClick={() => onSelect('pattern-1')} type="button">
        Select 3D pattern node
      </button>
    </div>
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
      players: ['Aster 1', 'Aster 2'],
      median_start_seconds: 31.2,
      median_span_seconds: 0.7,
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
    {
      id: 'pattern-2',
      type: 'pattern',
      label: 'Flash + Wall',
      round_support: 12,
      series_support: 2,
      occurrence_count: 12,
      groups: [['Flash', 'Wall']],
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
  occurrences: [
    {
      id: 'occurrence-one',
      series_id: 'series-one',
      series_label: 'Synthetic Invitational',
      map: 'Synthetic Map',
      side: 'attacker',
      round_number: 7,
      outcome: 'win',
      span_seconds: 0.7,
      events: [
        {
          event_id: 'event-smoke',
          ability: 'Smoke',
          slot: 'UTILITY',
          player_id: 'player-one',
          player_name: 'Aster 1',
          agent: 'Controller (synthetic)',
          offset_seconds: 31.2,
          position: null,
          position_quality: null,
          series_label: 'Synthetic Invitational',
        },
        {
          event_id: 'event-signal',
          ability: 'Signal',
          slot: 'UTILITY',
          player_id: 'player-two',
          player_name: 'Aster 2',
          agent: 'Initiator (synthetic)',
          offset_seconds: 31.9,
          position: null,
          position_quality: null,
          series_label: 'Synthetic Invitational',
        },
      ],
    },
  ],
  pattern: {
    ...graph.nodes[0],
    type: 'pattern',
    median_span_seconds: 0.7,
    occurrences: [],
  } as Pattern,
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

const brief: TeamBrief = {
  source: 'synthetic',
  team_id: 'team-one',
  analyzed_rounds: 24,
  team_baseline: {
    wins: 18,
    rounds: 24,
    rate: 0.75,
    interval_low: 0.55,
    interval_high: 0.88,
  },
  pattern_count: 2,
  artifact_pattern_count: 2,
  null_baseline: {
    method: 'per-player circular time shift within each team-round',
    runs: 20,
    candidate_count_mean: 0.2,
    candidate_count_max: 1,
    empirical_p_at_least_observed: 0.05,
  },
  null_scope: 'The shuffled null baseline covers the artifact selected team sample.',
  findings: [
    {
      pattern_id: 'pattern-1',
      label: 'Smoke + Signal',
      round_support: 18,
      analyzed_rounds: 24,
      round_share: 0.75,
      series_support: 3,
      dominant_map: 'Synthetic Map',
      dominant_map_share: 1,
      dominant_side: 'attacker',
      dominant_side_share: 0.5,
      distinct_players: 2,
      median_span_seconds: 0.7,
      outcomes: {
        wins: 12,
        rounds: 18,
        rate: 12 / 18,
        interval_low: 0.43,
        interval_high: 0.85,
      },
      small_sample: false,
      outcome_separated: false,
      evidence_summary:
        'Observed in 18 of 24 rounds across 3 series. Descriptive association only.',
    },
    {
      pattern_id: 'pattern-2',
      label: 'Flash + Wall',
      round_support: 12,
      analyzed_rounds: 24,
      round_share: 0.5,
      series_support: 2,
      dominant_map: 'Synthetic Map',
      dominant_map_share: 1,
      dominant_side: 'defender',
      dominant_side_share: 0.5,
      distinct_players: 3,
      median_span_seconds: 1.1,
      outcomes: {
        wins: 7,
        rounds: 12,
        rate: 7 / 12,
        interval_low: 0.32,
        interval_high: 0.81,
      },
      small_sample: false,
      outcome_separated: false,
      evidence_summary:
        'Observed in 12 of 24 rounds across 2 series. Descriptive association only.',
    },
  ],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  useGenomeStore.setState({
    meta: null,
    graph: null,
    evidence: null,
    brief: null,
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
    getTeamBrief.mockResolvedValue(brief);
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: 'ok' }) }),
    );

    render(<App />);

    expect(await screen.findByRole('heading', { name: /recurring plays/i })).toBeInTheDocument();
    expect(await screen.findByText('Synthetic Vanguard')).toBeInTheDocument();
    expect(
      await screen.findByRole('button', { name: /smoke \+ signal/i, pressed: true }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole('complementary', { name: /selected play scouting card/i }),
    ).toHaveTextContent('How sure are we?');
    expect(await screen.findByTestId('genome-scene')).toBeInTheDocument();
    expect(
      screen.getByRole('region', { name: /pattern evidence and variation/i }),
    ).toHaveTextContent('Synthetic Invitational');

    fireEvent.click(screen.getByRole('button', { name: 'Select 3D pattern node' }));
    await waitFor(() =>
      expect(getPatternEvidence).toHaveBeenCalledWith(
        'team-one',
        'pattern-1',
        { map: '', side: '' },
        expect.any(AbortSignal),
      ),
    );
    expect(screen.getByRole('status')).toHaveTextContent('Local data ready');
    expect(screen.getByText('SYNTHETIC SCENARIO')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: /match variation/i }));
    expect(
      screen.getByRole('region', { name: /pattern evidence and variation/i }),
    ).toHaveTextContent('Synthetic Invitational');
    fireEvent.click(screen.getByRole('button', { name: /flash \+ wall/i }));
    await waitFor(() =>
      expect(getPatternEvidence).toHaveBeenLastCalledWith(
        'team-one',
        'pattern-2',
        { map: '', side: '' },
        expect.any(AbortSignal),
      ),
    );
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
