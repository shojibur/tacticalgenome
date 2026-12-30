import { lazy, Suspense } from 'react';
import type { GenomeGraph, GenomeMeta, GraphNode, PatternEvidence, TeamBrief } from '../api/genome';
import type { HealthState } from '../api/health';
import { BriefPanel } from './BriefPanel';
import { EvidenceInspector } from './EvidenceInspector';
import { InsightCard } from './InsightCard';
import { VariationPanel } from './VariationPanel';

const GenomeScene = lazy(() =>
  import('./GenomeScene').then((module) => ({ default: module.GenomeScene })),
);

interface CommandCenterProps {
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
  checking: 'Checking local API',
  available: 'API online',
  unavailable: 'API unavailable',
};

function PatternGlyphs({ node }: { node: GraphNode }) {
  return (
    <span className="tg-pattern-glyphs" aria-hidden="true">
      {node.groups
        .flat()
        .slice(0, 3)
        .map((ability, index) => (
          <i key={`${ability}:${index}`}>{ability.slice(0, 1).toUpperCase()}</i>
        ))}
    </span>
  );
}

export function CommandCenter(props: CommandCenterProps) {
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
  const selectedTeam = meta?.teams.find((team) => team.id === selectedTeamId);
  const patterns = graph?.nodes.filter((node) => node.type === 'pattern') ?? [];
  const selectedPattern = patterns.find((node) => node.id === selectedPatternId);
  const abilityCount = graph?.nodes.filter((node) => node.type === 'ability').length ?? 0;

  return (
    <main className="tg-shell">
      <header className="tg-topbar">
        <a className="tg-brand" href="#overview" aria-label="TacticalGenome home">
          <span className="tg-brand-mark" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
          <span>
            Tactical<span>Genome</span>
          </span>
        </a>
        <div className="tg-topbar-meta">
          <span className={`tg-api-state state-${health}`} role="status" aria-live="polite">
            <i />
            {healthText[health]}
          </span>
          {meta && (
            <span className={`tg-source-pill source-${meta.source}`}>
              <i />
              {meta.source === 'synthetic' ? 'SYNTHETIC DATA' : 'LOCAL GRID DATA'}
            </span>
          )}
          <span className="tg-build-mark">FIELD SYSTEM / 01</span>
        </div>
      </header>

      <section className="tg-hero" id="overview">
        <div>
          <p className="tg-kicker">
            <i /> VALORANT / COLLECTIVE BEHAVIOR INTELLIGENCE
          </p>
          <h1>
            Decode the <em>DNA</em> of team strategy.
          </h1>
          <p className="tg-hero-copy">
            Trace recurring multi-player sequences, compare their variants, and inspect the rounds
            behind each finding.
          </p>
        </div>
        <div className="tg-hero-readout" aria-label="Current discovery parameters">
          <div>
            <span>METHOD</span>
            <strong>PARTIAL ORDER</strong>
          </div>
          <div>
            <span>WINDOW</span>
            <strong>{String(meta?.parameters.window_seconds ?? '—')}s</strong>
          </div>
          <div>
            <span>SUPPORT FLOOR</span>
            <strong>{String(meta?.parameters.min_rounds ?? '—')} ROUNDS</strong>
          </div>
        </div>
      </section>

      {!meta ? (
        <section className="tg-empty-state" aria-live="polite">
          <span className="tg-empty-orbit" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
          <div>
            <span className="tg-kicker">LOCAL ANALYSIS REQUIRED</span>
            <h2>No genome artifact is loaded</h2>
            <p>{error ?? 'Waiting for the local genome API.'}</p>
            <p>
              Build an artifact locally outside the repository, then set <code>TG_GENOME_PATH</code>{' '}
              for the API.
            </p>
          </div>
        </section>
      ) : (
        <>
          <section className="tg-filter-bar" aria-label="Genome filters">
            <label>
              <span>TEAM DOSSIER</span>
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
                <option value="">All indexed maps</option>
                {selectedTeam?.maps.map((map) => (
                  <option key={map} value={map}>
                    {map}
                  </option>
                ))}
              </select>
            </label>
            <div className="tg-side-filter" role="group" aria-label="Filter by side">
              <span>SIDE</span>
              <div>
                {[
                  ['', 'ALL'],
                  ['attacker', 'ATTACK'],
                  ['defender', 'DEFENSE'],
                ].map(([value, label]) => (
                  <button
                    aria-pressed={sideFilter === value}
                    className={sideFilter === value ? 'active' : ''}
                    key={value || 'all'}
                    onClick={() => onSideChange(value)}
                    type="button"
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <label className="tg-search-control">
              <span>FIND A SEQUENCE</span>
              <input
                value={query}
                onChange={(event) => onQueryChange(event.target.value)}
                placeholder="Ability or pattern"
              />
            </label>
            <label className="tg-support-filter">
              <span>MIN ROUNDS</span>
              <select
                value={minRounds}
                onChange={(event) => onMinRoundsChange(Number(event.target.value))}
              >
                {[1, 3, 5, 10].map((value) => (
                  <option key={value} value={value}>
                    {value}+
                  </option>
                ))}
              </select>
            </label>
          </section>

          {error && (
            <div className="tg-inline-error" role="alert">
              {error}
            </div>
          )}

          <BriefPanel brief={brief} loading={briefLoading} onSelectPattern={onSelectPattern} />

          <section className="tg-workspace" aria-label="Tactical genome explorer">
            <aside className="tg-pattern-rail">
              <header className="tg-panel-title">
                <div>
                  <span className="tg-kicker">01 / SEQUENCE INDEX</span>
                  <h2>Patterns</h2>
                </div>
                <strong>{String(patterns.length).padStart(2, '0')}</strong>
              </header>
              <div className="tg-pattern-list" aria-label="Discovered tactical patterns">
                {graphLoading && <p className="tg-list-message">Updating the filtered genome…</p>}
                {!graphLoading && !patterns.length && (
                  <p className="tg-list-message">
                    No patterns meet this support threshold in the current view.
                  </p>
                )}
                {patterns.map((node, index) => (
                  <button
                    aria-pressed={selectedPatternId === node.id}
                    className={
                      selectedPatternId === node.id ? 'tg-pattern-item active' : 'tg-pattern-item'
                    }
                    key={node.id}
                    onClick={() => onSelectPattern(node.id)}
                    type="button"
                  >
                    <span className="tg-pattern-rank">{String(index + 1).padStart(2, '0')}</span>
                    <span className="tg-pattern-main">
                      <strong>{node.label}</strong>
                      <small>
                        <PatternGlyphs node={node} /> {node.series_support} series
                      </small>
                      <i className="tg-pattern-bar">
                        <b style={{ width: `${Math.min(100, (node.round_share ?? 0) * 100)}%` }} />
                      </i>
                    </span>
                    <span className="tg-pattern-rounds">
                      {node.round_support}
                      <small>RDS</small>
                    </span>
                  </button>
                ))}
              </div>
              <p className="tg-rail-footnote">
                Support is counted once per distinct round. Temporal proximity does not prove
                intent.
              </p>
            </aside>

            <section className="tg-stage" aria-labelledby="tg-stage-title">
              <header className="tg-stage-header">
                <div>
                  <span className="tg-kicker">02 / PATTERN SPACE</span>
                  <h2 id="tg-stage-title">Genome explorer</h2>
                </div>
                <div className="tg-stage-counts">
                  <span>{abilityCount} abilities</span>
                  <i />
                  <span>{graph?.edges.length ?? 0} links</span>
                </div>
              </header>
              <div className="tg-stage-canvas">
                {graph ? (
                  <Suspense fallback={<div className="tg-stage-loading">Loading 3D graph…</div>}>
                    <GenomeScene
                      graph={graph}
                      selectedId={selectedPatternId}
                      onSelect={onSelectPattern}
                    />
                  </Suspense>
                ) : (
                  <div className="tg-stage-loading">Loading local tactical graph…</div>
                )}
                <div className="tg-stage-hud">
                  <span>
                    <i /> GRAPH SPACE / NOT MAP COORDINATES
                  </span>
                  <span>DRAG ORBIT · SCROLL ZOOM · RIGHT-DRAG PAN</span>
                </div>
              </div>
              <div className="tg-selected-sequence">
                <span>ACTIVE SEQUENCE</span>
                <strong>{selectedPattern?.label ?? 'Select a pattern node or sequence'}</strong>
                {selectedPattern && (
                  <small>
                    {selectedPattern.round_support} rounds / {selectedPattern.series_support} series
                  </small>
                )}
              </div>
            </section>

            <aside className="tg-intel-column" aria-label="Pattern intelligence and evidence">
              <InsightCard evidence={evidence} />
              <EvidenceInspector evidence={evidence} loading={evidenceLoading} />
            </aside>
          </section>

          <VariationPanel evidence={evidence} />
        </>
      )}

      <footer className="tg-footer">
        <span>TACTICALGENOME / LOCAL SCOUTING INTELLIGENCE</span>
        <span>
          Observed co-occurrence is descriptive; it does not prove coordination or causation.
        </span>
      </footer>
    </main>
  );
}
