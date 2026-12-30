import { useEffect, useMemo, useState } from 'react';
import { getGenomeMeta, getPatternEvidence, getTeamGraph } from './api/genome';
import { checkApiHealth, type HealthState } from './api/health';
import { EvidenceInspector } from './components/EvidenceInspector';
import { GenomeScene } from './components/GenomeScene';
import { useGenomeStore } from './store';

const healthText: Record<HealthState, string> = {
  checking: 'Checking local API',
  available: 'API online',
  unavailable: 'API unavailable',
};

function App() {
  const [health, setHealth] = useState<HealthState>('checking');
  const {
    meta,
    graph,
    evidence,
    selectedTeamId,
    selectedPatternId,
    mapFilter,
    sideFilter,
    query,
    minRounds,
    graphLoading,
    evidenceLoading,
    error,
    setMeta,
    setGraph,
    setEvidence,
    selectTeam,
    selectPattern,
    setMapFilter,
    setSideFilter,
    setQuery,
    setMinRounds,
    setGraphLoading,
    setEvidenceLoading,
    setError,
  } = useGenomeStore();

  const selectedTeam = meta?.teams.find((team) => team.id === selectedTeamId);
  const patternNodes = useMemo(
    () => graph?.nodes.filter((node) => node.type === 'pattern') ?? [],
    [graph],
  );
  const selectedPattern = patternNodes.find((node) => node.id === selectedPatternId);

  useEffect(() => {
    let active = true;
    void checkApiHealth().then((result) => {
      if (active) setHealth(result);
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void getGenomeMeta(controller.signal)
      .then((result) => {
        setMeta(result);
        if (result.teams.length && !useGenomeStore.getState().selectedTeamId) {
          selectTeam(result.teams[0].id);
        }
        setError(null);
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : 'Local genome data is unavailable.');
        }
      });
    return () => controller.abort();
  }, [selectTeam, setError, setMeta]);

  useEffect(() => {
    if (!selectedTeamId) return;
    const controller = new AbortController();
    setGraphLoading(true);
    void getTeamGraph(
      selectedTeamId,
      { map: mapFilter, side: sideFilter, query, minRounds },
      controller.signal,
    )
      .then((result) => {
        setGraph(result);
        setError(null);
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : 'Genome graph is unavailable.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setGraphLoading(false);
      });
    return () => controller.abort();
  }, [
    mapFilter,
    minRounds,
    query,
    selectedTeamId,
    setError,
    setGraph,
    setGraphLoading,
    sideFilter,
  ]);

  useEffect(() => {
    if (!graph) return;
    if (patternNodes.some((node) => node.id === selectedPatternId)) return;
    selectPattern(patternNodes[0]?.id ?? '');
  }, [graph, patternNodes, selectPattern, selectedPatternId]);

  useEffect(() => {
    if (!selectedTeamId || !selectedPatternId) {
      setEvidence(null);
      return;
    }
    const controller = new AbortController();
    setEvidenceLoading(true);
    void getPatternEvidence(
      selectedTeamId,
      selectedPatternId,
      { map: mapFilter, side: sideFilter },
      controller.signal,
    )
      .then((result) => setEvidence(result))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setEvidence(null);
          setError(cause instanceof Error ? cause.message : 'Pattern evidence is unavailable.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setEvidenceLoading(false);
      });
    return () => controller.abort();
  }, [
    mapFilter,
    selectedPatternId,
    selectedTeamId,
    setError,
    setEvidence,
    setEvidenceLoading,
    sideFilter,
  ]);

  return (
    <main className="command-center">
      <header className="topbar">
        <a className="brand" href="#overview" aria-label="TacticalGenome home">
          <span className="brand-mark" aria-hidden="true">
            <span />
          </span>
          <span className="brand-wordmark">
            Tactical<span>Genome</span>
          </span>
        </a>
        <div className="topbar-meta">
          <span className={`health-indicator health-${health}`} role="status" aria-live="polite">
            <span className="health-dot" aria-hidden="true" />
            {healthText[health]}
          </span>
          {meta && (
            <span className={`source-badge source-${meta.source}`}>
              <span /> {meta.source === 'synthetic' ? 'SYNTHETIC DATA' : 'LOCAL GRID DATA'}
            </span>
          )}
          <span className="build-tag">GENOME EXPLORER · S02</span>
        </div>
      </header>

      <section className="product-heading" id="overview" aria-labelledby="page-title">
        <div className="product-heading-copy">
          <p className="eyebrow">
            <span /> VALORANT SCOUTING INTELLIGENCE / LIVE WORKSPACE
          </p>
          <h1 id="page-title">
            Decode the <em>DNA</em> of team strategy.
          </h1>
          <p>Explore recurring multi-player ability sequences across historical rounds.</p>
        </div>
        <div className="product-heading-meta">
          <div>
            <span>DISCOVERY MODEL</span>
            <strong>Partial-order sequences</strong>
          </div>
          <div>
            <span>ACTIVE WINDOW</span>
            <strong>{String(meta?.parameters.window_seconds ?? '—')}s</strong>
          </div>
          <div>
            <span>MIN. SUPPORT</span>
            <strong>{String(meta?.parameters.min_rounds ?? '—')} rounds</strong>
          </div>
        </div>
      </section>

      {error && !meta ? (
        <section className="data-empty-state" aria-live="polite">
          <div className="empty-orbit" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
          <div>
            <span className="eyebrow">LOCAL ANALYSIS REQUIRED</span>
            <h2>No genome artifact is loaded</h2>
            <p>{error}</p>
            <p className="data-empty-note">
              Build data locally outside the repository, then set <code>TG_GENOME_PATH</code> for
              the API.
            </p>
          </div>
        </section>
      ) : (
        <section className="workspace" aria-label="Tactical genome explorer">
          <aside className="explorer-rail">
            <div className="rail-heading">
              <div>
                <span className="eyebrow">01 / DATA LENS</span>
                <h2>Explore</h2>
              </div>
              <span className="rail-status">
                <i /> LOCAL
              </span>
            </div>
            <div className="filter-stack">
              <label className="filter-control" htmlFor="team-select">
                <span>TEAM</span>
                <select
                  id="team-select"
                  value={selectedTeamId}
                  onChange={(event) => selectTeam(event.target.value)}
                  disabled={!meta?.teams.length}
                >
                  {meta?.teams.map((team) => (
                    <option key={team.id} value={team.id}>
                      {team.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="filter-control" htmlFor="map-select">
                <span>MAP</span>
                <select
                  id="map-select"
                  value={mapFilter}
                  onChange={(event) => setMapFilter(event.target.value)}
                >
                  <option value="">All indexed maps</option>
                  {selectedTeam?.maps.map((map) => (
                    <option key={map} value={map}>
                      {map}
                    </option>
                  ))}
                </select>
              </label>
              <label className="filter-control" htmlFor="side-select">
                <span>SIDE</span>
                <select
                  id="side-select"
                  value={sideFilter}
                  onChange={(event) => setSideFilter(event.target.value)}
                >
                  <option value="">Both sides</option>
                  <option value="attacker">Attack</option>
                  <option value="defender">Defense</option>
                </select>
              </label>
              <label className="filter-control" htmlFor="support-select">
                <span>MINIMUM SUPPORT</span>
                <select
                  id="support-select"
                  value={minRounds}
                  onChange={(event) => setMinRounds(Number(event.target.value))}
                >
                  {[1, 3, 5, 10].map((value) => (
                    <option key={value} value={value}>
                      {value} rounds
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label className="search-control" htmlFor="pattern-search">
              <span aria-hidden="true">⌕</span>
              <input
                id="pattern-search"
                placeholder="Search abilities or patterns"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
              <kbd>/</kbd>
            </label>
            <div className="pattern-list-heading">
              <span>DISCOVERED PATTERNS</span>
              <strong>{patternNodes.length.toString().padStart(2, '0')}</strong>
            </div>
            <div className="pattern-list" aria-label="Discovered tactical patterns">
              {graphLoading && <div className="list-loading">Rebuilding filtered graph…</div>}
              {!graphLoading && !patternNodes.length && (
                <div className="list-empty">
                  No patterns meet this support threshold in the current view.
                </div>
              )}
              {patternNodes.map((node, index) => (
                <button
                  className={
                    selectedPatternId === node.id
                      ? 'pattern-list-item selected'
                      : 'pattern-list-item'
                  }
                  key={node.id}
                  type="button"
                  onClick={() => selectPattern(node.id)}
                >
                  <span className="pattern-index">{String(index + 1).padStart(2, '0')}</span>
                  <span className="pattern-list-copy">
                    <strong>{node.label}</strong>
                    <small>
                      {node.series_support} series · {node.occurrence_count} occurrences
                    </small>
                  </span>
                  <span className="pattern-support">
                    {node.round_support}
                    <small>RDS</small>
                  </span>
                </button>
              ))}
            </div>
            <div className="rail-note">
              <span>i</span> Support counts distinct rounds, not event combinations.
            </div>
          </aside>

          <section className="genome-panel" aria-labelledby="genome-heading">
            <header className="genome-panel-heading">
              <div>
                <span className="eyebrow">02 / PATTERN SPACE</span>
                <h2 id="genome-heading">Genome Explorer</h2>
              </div>
              <div className="panel-heading-meta">
                <span>
                  {graph?.nodes.filter((node) => node.type === 'ability').length ?? 0} abilities
                </span>
                <span className="divider" />
                <span>{graph?.edges.length ?? 0} relationships</span>
              </div>
            </header>
            {error && meta && (
              <div className="workspace-error" role="alert">
                {error}
              </div>
            )}
            {graph ? (
              <GenomeScene graph={graph} selectedId={selectedPatternId} onSelect={selectPattern} />
            ) : (
              <div className="scene-loading">Loading local tactical graph…</div>
            )}
            <div className="scene-footer">
              <span>
                <i className="coordinate-led" /> GRAPH COORDINATES / NOT MAP POSITIONS
              </span>
              <span>Drag to orbit · scroll to zoom · right-drag to pan</span>
            </div>
            {selectedPattern && (
              <div className="selected-pattern-strip">
                <span className="selected-strip-label">SELECTED SEQUENCE</span>
                <strong>{selectedPattern.label}</strong>
                <span>
                  {selectedPattern.round_support} rounds / {selectedPattern.series_support} series
                </span>
              </div>
            )}
          </section>

          <EvidenceInspector evidence={evidence} loading={evidenceLoading} />
        </section>
      )}

      <footer className="status-footer">
        <span>TACTICALGENOME / LOCAL SCOUTING WORKSPACE</span>
        <span>
          Temporal co-occurrence is descriptive; it does not prove coordination or causation.
        </span>
      </footer>
    </main>
  );
}

export default App;
