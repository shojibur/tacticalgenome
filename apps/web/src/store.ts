import { create } from 'zustand';
import type { GenomeGraph, GenomeMeta, PatternEvidence } from './api/genome';

interface GenomeState {
  meta: GenomeMeta | null;
  graph: GenomeGraph | null;
  evidence: PatternEvidence | null;
  selectedTeamId: string;
  selectedPatternId: string;
  mapFilter: string;
  sideFilter: string;
  query: string;
  minRounds: number;
  graphLoading: boolean;
  evidenceLoading: boolean;
  error: string | null;
  setMeta: (meta: GenomeMeta) => void;
  setGraph: (graph: GenomeGraph) => void;
  setEvidence: (evidence: PatternEvidence | null) => void;
  selectTeam: (teamId: string) => void;
  selectPattern: (patternId: string) => void;
  setMapFilter: (map: string) => void;
  setSideFilter: (side: string) => void;
  setQuery: (query: string) => void;
  setMinRounds: (minRounds: number) => void;
  setGraphLoading: (loading: boolean) => void;
  setEvidenceLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
}

export const useGenomeStore = create<GenomeState>((set) => ({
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
  setMeta: (meta) => set({ meta }),
  setGraph: (graph) => set({ graph }),
  setEvidence: (evidence) => set({ evidence }),
  selectTeam: (selectedTeamId) =>
    set({
      selectedTeamId,
      selectedPatternId: '',
      mapFilter: '',
      sideFilter: '',
      graph: null,
      evidence: null,
    }),
  selectPattern: (selectedPatternId) =>
    set((state) =>
      state.selectedPatternId === selectedPatternId ? {} : { selectedPatternId, evidence: null },
    ),
  setMapFilter: (mapFilter) =>
    set({ mapFilter, selectedPatternId: '', graph: null, evidence: null }),
  setSideFilter: (sideFilter) =>
    set({ sideFilter, selectedPatternId: '', graph: null, evidence: null }),
  setQuery: (query) => set({ query }),
  setMinRounds: (minRounds) =>
    set({ minRounds, selectedPatternId: '', graph: null, evidence: null }),
  setGraphLoading: (graphLoading) => set({ graphLoading }),
  setEvidenceLoading: (evidenceLoading) => set({ evidenceLoading }),
  setError: (error) => set({ error }),
}));
