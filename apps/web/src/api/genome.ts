export type GenomeSource = 'grid' | 'synthetic';

export interface TeamSummary {
  id: string;
  name: string;
  maps: string[];
}

export interface GenomeMeta {
  source: GenomeSource;
  generated_at: string;
  parameters: Record<string, string | number>;
  interpretation_notice: string;
  teams: TeamSummary[];
}

export interface GraphNode {
  id: string;
  type: 'pattern' | 'ability';
  label: string;
  round_support: number;
  series_support: number;
  occurrence_count: number;
  groups: string[][];
  round_share?: number | null;
  win_rate?: number | null;
  players?: string[];
  agents?: string[];
  median_start_seconds?: number | null;
  median_span_seconds?: number | null;
}

export interface GraphEdge {
  source: string;
  target: string;
  type: 'pattern_ability' | 'co_occurs' | 'extends';
  weight: number;
}

export interface NullBaseline {
  method: string;
  runs: number;
  candidate_count_mean: number | null;
  candidate_count_max: number | null;
  empirical_p_at_least_observed: number | null;
}

export interface GenomeGraph {
  source: GenomeSource;
  team_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  null_baseline: NullBaseline;
}

export interface BriefFinding {
  pattern_id: string;
  label: string;
  round_support: number;
  analyzed_rounds: number;
  round_share: number | null;
  series_support: number;
  dominant_map: string | null;
  dominant_map_share: number | null;
  dominant_side: string | null;
  dominant_side_share: number | null;
  distinct_players: number;
  median_span_seconds: number;
  outcomes: RateEstimate;
  small_sample: boolean;
  outcome_separated: boolean;
  evidence_summary: string;
}

export interface TeamBrief {
  source: GenomeSource;
  team_id: string;
  analyzed_rounds: number;
  team_baseline: RateEstimate;
  pattern_count: number;
  artifact_pattern_count: number;
  null_baseline: NullBaseline;
  null_scope: string;
  findings: BriefFinding[];
}

export interface Position {
  x: number;
  y: number;
  z: number;
}

export interface EvidenceEvent {
  event_id: string;
  ability: string;
  slot: string;
  player_id: string;
  player_name: string;
  agent: string;
  offset_seconds: number;
  position: Position | null;
  position_quality: string | null;
  series_label: string;
}

export interface Occurrence {
  id: string;
  series_id: string;
  series_label: string;
  map: string;
  side: string;
  round_number: number;
  outcome: 'win' | 'loss' | 'unknown';
  span_seconds: number;
  events: EvidenceEvent[];
}

export interface Pattern extends GraphNode {
  type: 'pattern';
  median_span_seconds: number;
  occurrences: Occurrence[];
}

export interface PatternEvidence {
  source: GenomeSource;
  team_id: string;
  pattern: Pattern;
  occurrences: Occurrence[];
  filtered_round_support: number;
  filtered_series_support: number;
  context: EvidenceContext | null;
  variations: VariationSlice[];
}

export interface RateEstimate {
  wins: number;
  rounds: number;
  rate: number | null;
  interval_low: number | null;
  interval_high: number | null;
}

export interface EvidenceContext {
  analyzed_rounds: number;
  pattern_rounds: number;
  pattern_share: number | null;
  pattern_outcomes: RateEstimate;
  team_baseline: RateEstimate;
}

export interface AbilityTiming {
  ability: string;
  median_offset_seconds: number;
  min_offset_seconds: number;
  max_offset_seconds: number;
}

export interface VariationSlice {
  series_id: string;
  series_label: string;
  map: string;
  side: string;
  round_support: number;
  occurrence_count: number;
  median_span_seconds: number;
  timing: AbilityTiming[];
}

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal });
  if (!response.ok) {
    throw new Error(`Local genome request failed (${response.status}).`);
  }
  return (await response.json()) as T;
}

export function getGenomeMeta(signal?: AbortSignal): Promise<GenomeMeta> {
  return getJson('/api/genome/meta', signal);
}

export function getTeamGraph(
  teamId: string,
  filters: { map: string; side: string; query: string; minRounds: number },
  signal?: AbortSignal,
): Promise<GenomeGraph> {
  const params = new URLSearchParams();
  if (filters.map) params.set('map', filters.map);
  if (filters.side) params.set('side', filters.side);
  if (filters.query) params.set('q', filters.query);
  params.set('min_rounds', String(filters.minRounds));
  return getJson(`/api/genome/teams/${encodeURIComponent(teamId)}/graph?${params}`, signal);
}

export function getTeamBrief(
  teamId: string,
  filters: { map: string; side: string },
  signal?: AbortSignal,
): Promise<TeamBrief> {
  const params = new URLSearchParams();
  if (filters.map) params.set('map', filters.map);
  if (filters.side) params.set('side', filters.side);
  return getJson(`/api/genome/teams/${encodeURIComponent(teamId)}/brief?${params}`, signal);
}

export function getPatternEvidence(
  teamId: string,
  patternId: string,
  filters: { map: string; side: string },
  signal?: AbortSignal,
): Promise<PatternEvidence> {
  const params = new URLSearchParams();
  if (filters.map) params.set('map', filters.map);
  if (filters.side) params.set('side', filters.side);
  return getJson(
    `/api/genome/teams/${encodeURIComponent(teamId)}/patterns/${encodeURIComponent(patternId)}?${params}`,
    signal,
  );
}
