"""Local genome artifact loading and read-only exploration endpoints."""

from __future__ import annotations

import json
import os
import statistics
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError

router = APIRouter(prefix="/api/genome", tags=["genome"])
_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_ARTIFACT = _REPOSITORY_ROOT.parent / "tacticalgenome-local" / "genome" / "genome.json"


class Position(BaseModel):
    x: float
    y: float
    z: float


class EvidenceEvent(BaseModel):
    event_id: str
    ability: str
    slot: str
    player_id: str
    player_name: str
    agent: str
    offset_seconds: float
    position: Position | None = None
    position_quality: str | None = None
    series_label: str


class Occurrence(BaseModel):
    id: str
    series_id: str
    series_label: str
    map: str
    side: str
    round_number: int
    outcome: Literal["win", "loss", "unknown"]
    span_seconds: float
    events: list[EvidenceEvent]


class Pattern(BaseModel):
    id: str
    label: str
    groups: list[list[str]]
    round_support: int
    series_support: int
    occurrence_count: int
    median_span_seconds: float
    occurrences: list[Occurrence]


class NullBaseline(BaseModel):
    method: str
    runs: int
    candidate_count_mean: float | None = None
    candidate_count_max: int | None = None
    empirical_p_at_least_observed: float | None = None


class GenomeTeam(BaseModel):
    id: str
    name: str
    maps: list[str]
    patterns: list[Pattern]
    null_baseline: NullBaseline


class GenomeArtifact(BaseModel):
    schema_version: Literal[1]
    source: Literal["grid", "synthetic"]
    generated_at: str
    parameters: dict[str, str | int | float]
    interpretation_notice: str
    teams: list[GenomeTeam]


class TeamSummary(BaseModel):
    id: str
    name: str
    maps: list[str]


class GenomeMeta(BaseModel):
    source: Literal["grid", "synthetic"]
    generated_at: str
    parameters: dict[str, str | int | float]
    interpretation_notice: str
    teams: list[TeamSummary]


class GraphNode(BaseModel):
    id: str
    type: Literal["pattern", "ability"]
    label: str
    round_support: int = 0
    series_support: int = 0
    occurrence_count: int = 0
    groups: list[list[str]] = Field(default_factory=list)


class GraphEdge(BaseModel):
    source: str
    target: str
    type: Literal["pattern_ability", "co_occurs", "extends"]
    weight: int


class GenomeGraph(BaseModel):
    source: Literal["grid", "synthetic"]
    team_id: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    null_baseline: NullBaseline


class PatternEvidence(BaseModel):
    source: Literal["grid", "synthetic"]
    team_id: str
    pattern: Pattern
    occurrences: list[Occurrence]
    filtered_round_support: int
    filtered_series_support: int


def artifact_path() -> Path:
    requested = Path(os.environ.get("TG_GENOME_PATH", str(_DEFAULT_ARTIFACT))).expanduser()
    if not requested.is_absolute():
        requested = _REPOSITORY_ROOT / requested
    resolved = requested.resolve()
    if resolved == _REPOSITORY_ROOT or _REPOSITORY_ROOT in resolved.parents:
        raise ValueError("local genome artifact must be outside the repository")
    return resolved


@lru_cache(maxsize=8)
def _read_artifact(path_text: str, modified_ns: int, size: int) -> GenomeArtifact:
    del modified_ns, size
    payload = json.loads(Path(path_text).read_text(encoding="utf-8"))
    return GenomeArtifact.model_validate(payload)


def load_artifact() -> GenomeArtifact:
    try:
        path = artifact_path()
    except (OSError, ValueError) as error:
        raise HTTPException(
            status_code=503, detail="Local genome artifact path is not allowed."
        ) from error
    if not path.is_file():
        raise HTTPException(
            status_code=503,
            detail="Local genome data is not built. Run the owner-authorized genome builder first.",
        )
    try:
        stat = path.stat()
        return _read_artifact(str(path), stat.st_mtime_ns, stat.st_size)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as error:
        raise HTTPException(
            status_code=503, detail="Local genome artifact is unavailable or invalid."
        ) from error


def _filter_occurrences(
    occurrences: list[Occurrence], map_name: str | None, side: str | None
) -> list[Occurrence]:
    selected = occurrences
    if map_name:
        selected = [item for item in selected if item.map.casefold() == map_name.casefold()]
    if side:
        selected = [item for item in selected if item.side.casefold() == side.casefold()]
    return selected


def _round_support(occurrences: list[Occurrence]) -> int:
    return len({(item.series_id, item.round_number) for item in occurrences})


def _series_support(occurrences: list[Occurrence]) -> int:
    return len({item.series_id for item in occurrences})


def _is_group_subsequence(smaller: list[list[str]], larger: list[list[str]]) -> bool:
    cursor = 0
    for candidate in larger:
        if cursor < len(smaller) and set(smaller[cursor]).issubset(candidate):
            cursor += 1
    return cursor == len(smaller)


@router.get("/meta", response_model=GenomeMeta)
def genome_meta() -> GenomeMeta:
    artifact = load_artifact()
    return GenomeMeta(
        source=artifact.source,
        generated_at=artifact.generated_at,
        parameters=artifact.parameters,
        interpretation_notice=artifact.interpretation_notice,
        teams=[TeamSummary(id=team.id, name=team.name, maps=team.maps) for team in artifact.teams],
    )


@router.get("/teams/{team_id}/graph", response_model=GenomeGraph)
def team_graph(
    team_id: str,
    map_name: str | None = Query(default=None, alias="map"),
    side: str | None = None,
    query: str | None = Query(default=None, alias="q"),
    min_rounds: int = Query(default=1, ge=1, le=10000),
) -> GenomeGraph:
    artifact = load_artifact()
    team = next((candidate for candidate in artifact.teams if candidate.id == team_id), None)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found in the local genome artifact.")
    needle = query.casefold().strip() if query else ""
    patterns: list[tuple[Pattern, list[Occurrence]]] = []
    for pattern in team.patterns:
        filtered = _filter_occurrences(pattern.occurrences, map_name, side)
        if _round_support(filtered) < min_rounds:
            continue
        if (
            needle
            and needle not in pattern.label.casefold()
            and not any(needle in token.casefold() for group in pattern.groups for token in group)
        ):
            continue
        patterns.append((pattern, filtered))

    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []
    ability_event_ids: defaultdict[str, set[tuple[str, str]]] = defaultdict(set)
    pattern_abilities: dict[str, set[str]] = {}
    for pattern, occurrences in patterns:
        support = _round_support(occurrences)
        series_count = _series_support(occurrences)
        nodes.append(
            GraphNode(
                id=pattern.id,
                type="pattern",
                label=pattern.label,
                round_support=support,
                series_support=series_count,
                occurrence_count=len(occurrences),
                groups=pattern.groups,
            )
        )
        abilities = {token for group in pattern.groups for token in group}
        pattern_abilities[pattern.id] = abilities
        event_counts = Counter(
            event.ability for occurrence in occurrences for event in occurrence.events
        )
        for occurrence in occurrences:
            for event in occurrence.events:
                ability_event_ids[event.ability].add((occurrence.series_id, event.event_id))
        edges.extend(
            GraphEdge(
                source=pattern.id,
                target=f"ability:{ability}",
                type="pattern_ability",
                weight=event_counts.get(ability, 0),
            )
            for ability in sorted(abilities)
        )

    nodes.extend(
        GraphNode(
            id=f"ability:{name}",
            type="ability",
            label=name,
            occurrence_count=len(event_ids),
        )
        for name, event_ids in sorted(ability_event_ids.items())
    )
    co_occurrence: Counter[tuple[str, str]] = Counter()
    by_id = {pattern.id: pattern for pattern, _ in patterns}
    pattern_ids = list(by_id)
    for pattern_id in pattern_ids:
        for other_id in pattern_ids:
            if pattern_id == other_id:
                continue
            if len(by_id[pattern_id].groups) < len(
                by_id[other_id].groups
            ) and _is_group_subsequence(by_id[pattern_id].groups, by_id[other_id].groups):
                edges.append(
                    GraphEdge(
                        source=pattern_id,
                        target=other_id,
                        type="extends",
                        weight=min(by_id[pattern_id].round_support, by_id[other_id].round_support),
                    )
                )
    for abilities in pattern_abilities.values():
        for left_index, left in enumerate(sorted(abilities)):
            for right in sorted(abilities)[left_index + 1 :]:
                co_occurrence[(left, right)] += 1
    edges.extend(
        GraphEdge(
            source=f"ability:{left}",
            target=f"ability:{right}",
            type="co_occurs",
            weight=weight,
        )
        for (left, right), weight in sorted(co_occurrence.items())
    )
    return GenomeGraph(
        source=artifact.source,
        team_id=team.id,
        nodes=nodes,
        edges=edges,
        null_baseline=team.null_baseline,
    )


@router.get("/teams/{team_id}/patterns/{pattern_id}", response_model=PatternEvidence)
def pattern_evidence(
    team_id: str,
    pattern_id: str,
    map_name: str | None = Query(default=None, alias="map"),
    side: str | None = None,
) -> PatternEvidence:
    artifact = load_artifact()
    team = next((candidate for candidate in artifact.teams if candidate.id == team_id), None)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found in the local genome artifact.")
    pattern = next((candidate for candidate in team.patterns if candidate.id == pattern_id), None)
    if pattern is None:
        raise HTTPException(
            status_code=404, detail="Pattern not found in the local genome artifact."
        )
    occurrences = _filter_occurrences(pattern.occurrences, map_name, side)
    filtered_pattern = pattern.model_copy(
        update={
            "occurrences": occurrences,
            "round_support": _round_support(occurrences),
            "series_support": _series_support(occurrences),
            "occurrence_count": len(occurrences),
            "median_span_seconds": statistics.median([item.span_seconds for item in occurrences])
            if occurrences
            else 0.0,
        }
    )
    return PatternEvidence(
        source=artifact.source,
        team_id=team.id,
        pattern=filtered_pattern,
        occurrences=occurrences,
        filtered_round_support=_round_support(occurrences),
        filtered_series_support=_series_support(occurrences),
    )
