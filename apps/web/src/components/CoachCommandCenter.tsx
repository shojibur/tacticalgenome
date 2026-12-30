import { lazy, Suspense, useState } from 'react';
import type {
  EvidenceEvent,
  GenomeGraph,
  GenomeMeta,
  GraphNode,
  PatternEvidence,
  TeamBrief,
} from '../api/genome';
import type { HealthState } from '../api/health';
import { confidenceLevel, confidenceWidth, playSentence, sequenceLabel } from '../lib/describe';
import { GuideOverlay } from './GuideOverlay';
import { ReplayDrawer } from './ReplayDrawer';

const GenomeScene = lazy(() =>
  import('./GenomeScene').then((module) => ({ default: module.GenomeScene })),
);

interface CoachCommandCenterProps {
  health: HealthState;
  meta: GenomeMeta | null;
  graph: GenomeGraph | null;
  evidence: PatternEvidence | null;
  brief: TeamBrief | null;
  selectedTeamId: string;
  selectedPatternId: string;
  mapFilter: string;
  sideFilter: string;
  query: string;
  minRounds: number;
  graphLoading: boolean;
  evidenceLoading: boolean;
  briefLoading: boolean;
  error: string | null;
  onSelectTeam: (teamId: string) => void;
  onSelectPattern: (patternId: string) => void;
  onMapChange: (map: string) => void;
  onSideChange: (side: string) => void;
  onQueryChange: (query: string) => void;
  onMinRoundsChange: (minRounds: number) => void;
}

const healthText: Record<HealthState, string> = {
  checking: 'Connecting',
  available: 'Local data ready',
  unavailable: 'API unavailable',
};

function PlayCard({
  node,
  index,
  selected,
  analyzedRounds,
  side,
  onSelect,
}: {
  node: GraphNode;
  index: number;
  selected: boolean;
  analyzedRounds: number;
  side: string;
  onSelect: () => void;
}) {
  const share = analyzedRounds ? Math.min(1, node.round_support / analyzedRounds) : 0;
  return (
    <button
      aria-pressed={selected}
      className={selected ? 'coach-play-card selected' : 'coach-play-card'}
      onClick={onSelect}
      type="button"
    >
      <span className="coach-play-number">{String(index + 1).padStart(2, '0')}</span>
      <span className="coach-play-copy">
        <strong>{sequenceLabel(node.groups)}</strong>
        <span>{playSentence(node, analyzedRounds, side)}</span>
        <i className="coach-support-bar">
          <b style={{ width: `${share * 100}%` }} />
        </i>
        <small>
          {node.players?.join(' · ') || 'Player identities unavailable'} · {node.series_support}{' '}
          series
        </small>
      </span>
      <span className="coach-play-support">
        {node.round_support}
        <small>rounds</small>
      </span>
    </button>
  );
}

function PatternInspector({
  node,
  evidence,
  brief,
  loading,
  side,
}: {
  node: GraphNode | undefined;
  evidence: PatternEvidence | null;
  brief: TeamBrief | null;
  loading: boolean;
  side: string;
}) {
  const finding = brief?.findings.find((item) => item.pattern_id === node?.id);
  if (!node) {
    return (
      <aside className="coach-inspector empty">
        <span className="coach-kicker">PLAY CARD</span>
        <h2>Select a recurring play</h2>
        <p>Choose a play from the index or a rung in the genome to inspect its evidence.</p>
      </aside>
    );
  }
  const analyzedRounds = evidence?.context?.analyzed_rounds ?? brief?.analyzed_rounds ?? 0;
  const level = confidenceLevel(node.round_support, node.series_support, analyzedRounds);
  const rounds = evidence?.filtered_round_support ?? node.round_support;
  const series = evidence?.filtered_series_support ?? node.series_support;
  const players = node.players?.length ?? finding?.distinct_players ?? 0;
  const nullBaseline = brief?.null_baseline;
  const sentence = playSentence(node, analyzedRounds, side);

  return (
    <aside className="coach-inspector" aria-label="Selected play scouting card">
      <div className="coach-inspector-heading">
        <span className="coach-kicker">PLAY CARD / SELECTED</span>
        <span className="coach-confidence-tag">{level}</span>
      </div>
      <h2>{sequenceLabel(node.groups)}</h2>
      <p className="coach-play-sentence">{sentence}</p>
      <div className="coach-stat-grid">
        <div>
          <strong>
            {rounds}
            <small>/{analyzedRounds || '—'}</small>
          </strong>
          <span>rounds</span>
        </div>
        <div>
          <strong>{series}</strong>
          <span>series</span>
        </div>
        <div>
          <strong>{players}</strong>
          <span>players</span>
        </div>
      </div>
      <div className="coach-confidence" aria-label={`${level} evidence support`}>
        <div className="coach-confidence-label">
          <strong>Evidence coverage</strong>
          <span>{level}</span>
        </div>
        <div className="coach-confidence-track">
          <i style={{ width: confidenceWidth(level) }} />
        </div>
        <small>
          Based on repeat support and number of series; this is not a statistical guarantee.
        </small>
      </div>
      <details className="coach-evidence-details">
        <summary>How sure are we?</summary>
        <ul>
          <li>
            {rounds} distinct supporting rounds across {series} series.
          </li>
          {finding && <li>{finding.evidence_summary}</li>}
          {nullBaseline && (
            <li>
              Randomized comparison:{' '}
              {nullBaseline.candidate_count_mean?.toFixed(1) ?? 'not available'} mean candidate
              patterns across {nullBaseline.runs} runs; {brief?.null_scope}
            </li>
          )}
          <li>
            Close timing shows co-occurrence, not intent or cause; outcomes are descriptive only.
          </li>
        </ul>
      </details>
      {loading && (
        <span className="coach-inspector-loading" aria-live="polite">
          Refreshing evidence…
        </span>
      )}
    </aside>
  );
}

export function CoachCommandCenter(props: CoachCommandCenterProps) {
  const {
    health,
    meta,
    graph,
    evidence,
    brief,
    selectedTeamId,
    selectedPatternId,
    mapFilter,
    sideFilter,
    query,
    minRounds,
    graphLoading,
    evidenceLoading,
    briefLoading,
    error,
    onSelectTeam,
    onSelectPattern,
    onMapChange,
    onSideChange,
    onQueryChange,
    onMinRoundsChange,
  } = props;
  const [guideOpen, setGuideOpen] = useState(false);
  const selectedTeam = meta?.teams.find((team) => team.id === selectedTeamId);
  const patterns = graph?.nodes.filter((node) => node.type === 'pattern') ?? [];
  const selectedPattern = patterns.find((node) => node.id === selectedPatternId);
  const pulseEvents: EvidenceEvent[] = evidence?.occurrences[0]?.events ?? [];
  const analyzedRounds = brief?.analyzed_rounds ?? 0;

  return (
    <main className="coach-shell">
      <header className="coach-topbar">
        <a className="coach-brand" href="#workspace" aria-label="TacticalGenome home">
          <span className="coach-brand-mark" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
          <span>
            Tactical<span>Genome</span>
          </span>
        </a>
        <div className="coach-topbar-status">
          <span className={`coach-status status-${health}`} role="status" aria-live="polite">
            <i />
            {healthText[health]}
          </span>
          {meta && (
            <span className={`coach-source source-${meta.source}`}>
              {meta.source === 'synthetic' ? 'SYNTHETIC SCENARIO' : 'LOCAL GRID DATA'}
            </span>
          )}
        </div>
        <div className="coach-topbar-actions">
          <button onClick={() => setGuideOpen(true)} type="button">
            How to use
          </button>
          <button className="coach-print-button" onClick={() => window.print()} type="button">
            Print scouting card
          </button>
        </div>
      </header>

      {!meta ? (
        <section className="coach-empty-state" aria-live="polite">
          <span className="coach-kicker">LOCAL ANALYSIS REQUIRED</span>
          <h1>No genome artifact is loaded</h1>
          <p>{error ?? 'Waiting for the local genome API.'}</p>
          <p>
            Build a permitted local artifact outside the repository, then set{' '}
            <code>TG_GENOME_PATH</code> for the API.
          </p>
        </section>
      ) : (
        <>
          <section className="coach-filterbar" aria-label="Scouting filters">
            <label className="coach-team-select">
              <span>OPPONENT</span>
              <select value={selectedTeamId} onChange={(event) => onSelectTeam(event.target.value)}>
                {meta.teams.map((team) => (
                  <option key={team.id} value={team.id}>
                    {team.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>MAP</span>
              <select value={mapFilter} onChange={(event) => onMapChange(event.target.value)}>
                <option value="">All maps</option>
                {selectedTeam?.maps.map((map) => (
                  <option key={map} value={map}>
                    {map}
                  </option>
                ))}
              </select>
            </label>
            <div className="coach-side-picker" role="group" aria-label="Side filter">
              <span>SIDE</span>
              <div className="coach-side-options">
                {[
                  ['', 'Both'],
                  ['attacker', 'Attack'],
                  ['defender', 'Defense'],
                ].map(([value, label]) => (
                  <button
                    aria-pressed={sideFilter === value}
                    className={sideFilter === value ? 'active' : ''}
                    key={value || 'both'}
                    onClick={() => onSideChange(value)}
                    type="button"
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <label className="coach-search">
              <span>SEARCH PLAYS</span>
              <input
                onChange={(event) => onQueryChange(event.target.value)}
                placeholder="Ability or sequence"
                value={query}
              />
            </label>
            <label className="coach-min-support">
              <span>MIN SUPPORT</span>
              <select
                onChange={(event) => onMinRoundsChange(Number(event.target.value))}
                value={minRounds}
              >
                {[1, 3, 5, 10].map((value) => (
                  <option key={value} value={value}>
                    {value}+ rounds
                  </option>
                ))}
              </select>
            </label>
            <span className="coach-round-context">
              {briefLoading ? 'Updating sample…' : `${analyzedRounds} rounds in view`}
            </span>
          </section>
          {error && (
            <div className="coach-error" role="alert">
              {error}
            </div>
          )}

          <section
            className="coach-workspace"
            id="workspace"
            aria-label="TacticalGenome scouting workspace"
          >
            <aside className="coach-play-index" aria-label="Recurring plays">
              <header className="coach-section-head">
                <div>
                  <span className="coach-kicker">SCOUTING INDEX</span>
                  <h1>Recurring plays</h1>
                </div>
                <strong>{String(patterns.length).padStart(2, '0')}</strong>
              </header>
              <p className="coach-index-summary">
                {selectedTeam?.name ?? 'Selected team'} · {analyzedRounds || '—'} analysed rounds
              </p>
              <div className="coach-play-list">
                {graphLoading && <p className="coach-list-message">Updating this view…</p>}
                {!graphLoading && !patterns.length && (
                  <p className="coach-list-message">
                    No recurring plays meet this filter. Try another map, side, or support level.
                  </p>
                )}
                {patterns.map((node, index) => (
                  <PlayCard
                    key={node.id}
                    analyzedRounds={analyzedRounds}
                    index={index}
                    node={node}
                    onSelect={() => onSelectPattern(node.id)}
                    selected={node.id === selectedPatternId}
                    side={sideFilter}
                  />
                ))}
              </div>
              <p className="coach-index-caveat">
                A repeated timing pattern is evidence of co-occurrence, not proof of a planned call.
              </p>
            </aside>

            <section className="coach-genome-panel" aria-labelledby="coach-genome-title">
              <header className="coach-section-head coach-genome-head">
                <div>
                  <span className="coach-kicker">COLLECTIVE BEHAVIOR / 3D EXPLORER</span>
                  <h2 id="coach-genome-title">Tactical genome</h2>
                </div>
                <p>
                  <i className="legend-strand" /> Players <i className="legend-rung" /> Recurring
                  play
                </p>
              </header>
              <div className="coach-genome-stage">
                {graph ? (
                  <Suspense
                    fallback={
                      <div className="coach-stage-message">Loading the tactical genome…</div>
                    }
                  >
                    <GenomeScene
                      graph={graph}
                      selectedId={selectedPatternId}
                      onSelect={onSelectPattern}
                      pulseEvents={pulseEvents}
                    />
                  </Suspense>
                ) : (
                  <div className="coach-stage-message">Loading local tactical graph…</div>
                )}
                <div className="coach-stage-caption">
                  <span>ROUND CLOCK / LIVE PLAY</span>
                  <span>Select a play to inspect its supporting rounds below</span>
                </div>
              </div>
              <div className="coach-genome-foot">
                <span>
                  Strands = players · rung height = typical start time · rung brightness = support
                </span>
                <strong>
                  {selectedPattern
                    ? `${selectedPattern.round_support} rounds / ${selectedPattern.series_support} series`
                    : 'Select a play to inspect'}
                </strong>
              </div>
            </section>

            <PatternInspector
              brief={brief}
              evidence={evidence}
              loading={evidenceLoading}
              node={selectedPattern}
              side={sideFilter}
            />
          </section>

          <ReplayDrawer evidence={evidence} loading={evidenceLoading} />
        </>
      )}
      <GuideOverlay onClose={() => setGuideOpen(false)} open={guideOpen} />
    </main>
  );
}
