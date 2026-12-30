import { useEffect, useState } from 'react';
import { getGenomeMeta, getPatternEvidence, getTeamBrief, getTeamGraph } from './api/genome';
import { checkApiHealth, type HealthState } from './api/health';
import { CoachCommandCenter as CommandCenter } from './components/CoachCommandCenter';
import { useGenomeStore } from './store';

function App() {
  const [health, setHealth] = useState<HealthState>('checking');
  const {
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
    error,
    setMeta,
    setGraph,
    setEvidence,
    setBrief,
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
    if (!selectedTeamId) {
      setBrief(null);
      return;
    }
    const controller = new AbortController();
    setBrief(null);
    void getTeamBrief(selectedTeamId, { map: mapFilter, side: sideFilter }, controller.signal)
      .then(setBrief)
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setBrief(null);
          setError(cause instanceof Error ? cause.message : 'Intelligence brief is unavailable.');
        }
      });
    return () => controller.abort();
  }, [mapFilter, selectedTeamId, setBrief, setError, sideFilter]);

  useEffect(() => {
    if (!graph) return;
    const patterns = graph.nodes.filter((node) => node.type === 'pattern');
    if (patterns.some((node) => node.id === selectedPatternId)) return;
    selectPattern(patterns[0]?.id ?? '');
  }, [graph, selectPattern, selectedPatternId]);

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
    <CommandCenter
      health={health}
      meta={meta}
      graph={graph}
      evidence={evidence}
      brief={brief}
      selectedTeamId={selectedTeamId}
      selectedPatternId={selectedPatternId}
      mapFilter={mapFilter}
      sideFilter={sideFilter}
      query={query}
      minRounds={minRounds}
      graphLoading={graphLoading}
      evidenceLoading={evidenceLoading}
      briefLoading={Boolean(selectedTeamId) && brief === null && !error}
      error={error}
      onSelectTeam={selectTeam}
      onSelectPattern={selectPattern}
      onMapChange={setMapFilter}
      onSideChange={setSideFilter}
      onQueryChange={setQuery}
      onMinRoundsChange={setMinRounds}
    />
  );
}

export default App;
