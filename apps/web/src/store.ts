import { create } from 'zustand';
import type { GenomeGraph, GenomeMeta, PatternEvidence, TeamBrief } from './api/genome';

interface GenomeState {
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
  error: string | null;
  setMeta: (meta: GenomeMeta) => void;
  setGraph: (graph: GenomeGraph) => void;
  setEvidence: (evidence: PatternEvidence | null) => void;
  setBrief: (brief: TeamBrief | null) => void;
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
  setMeta: (meta) => set({ meta }),
  setGraph: (graph) => set({ graph }),
  setEvidence: (evidence) => set({ evidence }),
  setBrief: (brief) => set({ brief }),
  selectTeam: (selectedTeamId) =>
    set({
      selectedTeamId,
      selectedPatternId: '',
      mapFilter: '',
      sideFilter: '',
      graph: null,
      evidence: null,
      brief: null,
    }),
  selectPattern: (selectedPatternId) =>
    set((state) =>
      state.selectedPatternId === selectedPatternId ? {} : { selectedPatternId, evidence: null },
    ),
  setMapFilter: (mapFilter) =>
    set({ mapFilter, selectedPatternId: '', graph: null, evidence: null, brief: null }),
  setSideFilter: (sideFilter) =>
    set({ sideFilter, selectedPatternId: '', graph: null, evidence: null, brief: null }),
  setQuery: (query) => set({ query }),
  setMinRounds: (minRounds) =>
    set({ minRounds, selectedPatternId: '', graph: null, evidence: null }),
  setGraphLoading: (graphLoading) => set({ graphLoading }),
  setEvidenceLoading: (evidenceLoading) => set({ evidenceLoading }),
  setError: (error) => set({ error }),
}));
