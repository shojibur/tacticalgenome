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


class RoundContext(BaseModel):
    series_id: str
    series_label: str
    round_number: int
    map: str
    side: str
    outcome: Literal["win", "loss", "unknown"]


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
    rounds: list[RoundContext] = Field(default_factory=list)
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
    round_share: float | None = None
    win_rate: float | None = None
    players: list[str] = Field(default_factory=list)
    agents: list[str] = Field(default_factory=list)
    median_start_seconds: float | None = None
    median_span_seconds: float | None = None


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


class RateEstimate(BaseModel):
    wins: int
    rounds: int
    rate: float | None
    interval_low: float | None
    interval_high: float | None


class EvidenceContext(BaseModel):
    analyzed_rounds: int
    pattern_rounds: int
    pattern_share: float | None
    pattern_outcomes: RateEstimate
    team_baseline: RateEstimate


class AbilityTiming(BaseModel):
    ability: str
    median_offset_seconds: float
    min_offset_seconds: float
    max_offset_seconds: float


class VariationSlice(BaseModel):
    series_id: str
    series_label: str
    map: str
    side: str
    round_support: int
    occurrence_count: int
    median_span_seconds: float
    timing: list[AbilityTiming]


class PatternEvidence(BaseModel):
    source: Literal["grid", "synthetic"]
    team_id: str
    pattern: Pattern
    occurrences: list[Occurrence]
    filtered_round_support: int
    filtered_series_support: int
    context: EvidenceContext | None = None
    variations: list[VariationSlice] = Field(default_factory=list)


class BriefFinding(BaseModel):
    pattern_id: str
    label: str
    round_support: int
    analyzed_rounds: int
    round_share: float | None
    series_support: int
    dominant_map: str | None
    dominant_map_share: float | None
    dominant_side: str | None
    dominant_side_share: float | None
    distinct_players: int
    median_span_seconds: float
    outcomes: RateEstimate
    small_sample: bool
    outcome_separated: bool
    evidence_summary: str


class TeamBrief(BaseModel):
    source: Literal["grid", "synthetic"]
    team_id: str
    analyzed_rounds: int
    team_baseline: RateEstimate
    pattern_count: int
    artifact_pattern_count: int
    null_baseline: NullBaseline
    null_scope: str
    findings: list[BriefFinding]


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


def _filter_rounds(
    rounds: list[RoundContext], map_name: str | None, side: str | None
) -> list[RoundContext]:
    selected = rounds
    if map_name:
        selected = [item for item in selected if item.map.casefold() == map_name.casefold()]
    if side:
        selected = [item for item in selected if item.side.casefold() == side.casefold()]
    return selected


def _round_support(occurrences: list[Occurrence]) -> int:
    return len({(item.series_id, item.round_number) for item in occurrences})


def _series_support(occurrences: list[Occurrence]) -> int:
    return len({item.series_id for item in occurrences})


def _unique_occurrences(occurrences: list[Occurrence]) -> list[Occurrence]:
    by_round: dict[tuple[str, int], Occurrence] = {}
    for occurrence in occurrences:
        by_round.setdefault((occurrence.series_id, occurrence.round_number), occurrence)
    return list(by_round.values())


def _rate_estimate(outcomes: list[str]) -> RateEstimate:
    observed = [outcome for outcome in outcomes if outcome in ("win", "loss")]
    wins = observed.count("win")
    rounds = len(observed)
    if not rounds:
        return RateEstimate(wins=0, rounds=0, rate=None, interval_low=None, interval_high=None)
    rate = wins / rounds
    z = 1.96
    denominator = 1 + z * z / rounds
    center = (rate + z * z / (2 * rounds)) / denominator
    margin = z * ((rate * (1 - rate) / rounds + z * z / (4 * rounds * rounds)) ** 0.5) / denominator
    return RateEstimate(
        wins=wins,
        rounds=rounds,
        rate=rate,
        interval_low=max(0.0, center - margin),
        interval_high=min(1.0, center + margin),
    )


def _variation_slices(occurrences: list[Occurrence]) -> list[VariationSlice]:
    grouped: defaultdict[tuple[str, str, str, str], list[Occurrence]] = defaultdict(list)
    for occurrence in occurrences:
        grouped[
            (
                occurrence.series_id,
                occurrence.series_label,
                occurrence.map,
                occurrence.side,
            )
        ].append(occurrence)

    result: list[VariationSlice] = []
    for (series_id, series_label, map_name, side), items in sorted(grouped.items()):
        offsets: defaultdict[str, list[float]] = defaultdict(list)
        for item in items:
            start = min((event.offset_seconds for event in item.events), default=0.0)
            for event in item.events:
                offsets[event.ability].append(max(0.0, event.offset_seconds - start))
        result.append(
            VariationSlice(
                series_id=series_id,
                series_label=series_label,
                map=map_name,
                side=side,
                round_support=_round_support(items),
                occurrence_count=len(items),
                median_span_seconds=statistics.median(item.span_seconds for item in items),
                timing=[
                    AbilityTiming(
                        ability=ability,
                        median_offset_seconds=statistics.median(values),
                        min_offset_seconds=min(values),
                        max_offset_seconds=max(values),
                    )
                    for ability, values in sorted(offsets.items())
                ],
            )
        )
    return result


def _brief_finding(pattern: Pattern, rounds: list[RoundContext]) -> BriefFinding:
    occurrences = _unique_occurrences(pattern.occurrences)
    outcomes = _rate_estimate([item.outcome for item in occurrences])
    baseline = _rate_estimate([item.outcome for item in rounds])
    support = len(occurrences)
    map_counts = Counter(item.map for item in occurrences if item.map)
    side_counts = Counter(item.side for item in occurrences if item.side)
    dominant_map, map_count = map_counts.most_common(1)[0] if map_counts else (None, 0)
    dominant_side, side_count = side_counts.most_common(1)[0] if side_counts else (None, 0)
    separated = (
        outcomes.interval_low is not None
        and outcomes.interval_high is not None
        and baseline.interval_low is not None
        and baseline.interval_high is not None
        and (
            outcomes.interval_low > baseline.interval_high
            or outcomes.interval_high < baseline.interval_low
        )
    )
    players = {event.player_id for item in occurrences for event in item.events}
    series_count = _series_support(occurrences)
    round_share = support / len(rounds) if rounds else None
    outcome_text = (
        f"{outcomes.wins} of {outcomes.rounds} supported rounds were wins, versus "
        f"{baseline.wins} of {baseline.rounds} rounds in the team baseline."
        if outcomes.rounds and baseline.rounds
        else "Outcome context is unavailable for this filtered sample."
    )
    analyzed_rounds = len(rounds)
    evidence_summary = (
        f"Observed in {support} of {analyzed_rounds} analyzed rounds across {series_count} "
        f"series. {outcome_text} This is descriptive association, not evidence of causation."
    )
    return BriefFinding(
        pattern_id=pattern.id,
        label=pattern.label,
        round_support=support,
        analyzed_rounds=analyzed_rounds,
        round_share=round_share,
        series_support=series_count,
        dominant_map=dominant_map,
        dominant_map_share=map_count / support if support and dominant_map else None,
        dominant_side=dominant_side,
        dominant_side_share=side_count / support if support and dominant_side else None,
        distinct_players=len(players),
        median_span_seconds=statistics.median(item.span_seconds for item in occurrences)
        if occurrences
        else 0.0,
        outcomes=outcomes,
        small_sample=support < 10,
        outcome_separated=separated,
        evidence_summary=evidence_summary,
    )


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
        team_rounds = _filter_rounds(team.rounds, map_name, side)
        wins = sum(item.outcome == "win" for item in occurrences)
        nodes.append(
            GraphNode(
                id=pattern.id,
                type="pattern",
                label=pattern.label,
                round_support=support,
                series_support=series_count,
                occurrence_count=len(occurrences),
                groups=pattern.groups,
                round_share=support / len(team_rounds) if team_rounds else None,
                win_rate=wins / len(occurrences) if occurrences else None,
                players=sorted(
                    {event.player_name for occurrence in occurrences for event in occurrence.events}
                ),
                agents=sorted(
                    {event.agent for occurrence in occurrences for event in occurrence.events}
                ),
                median_start_seconds=statistics.median(
                    min(event.offset_seconds for event in occurrence.events)
                    for occurrence in occurrences
                    if occurrence.events
                )
                if any(occurrence.events for occurrence in occurrences)
                else None,
                median_span_seconds=statistics.median(
                    occurrence.span_seconds for occurrence in occurrences
                )
                if occurrences
                else None,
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
    rounds = _filter_rounds(team.rounds, map_name, side)
    pattern_outcomes = _rate_estimate([item.outcome for item in occurrences])
    team_baseline = _rate_estimate([item.outcome for item in rounds])
    analyzed_rounds = len(rounds)
    pattern_rounds = _round_support(occurrences)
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
        context=EvidenceContext(
            analyzed_rounds=analyzed_rounds,
            pattern_rounds=pattern_rounds,
            pattern_share=pattern_rounds / analyzed_rounds if analyzed_rounds else None,
            pattern_outcomes=pattern_outcomes,
            team_baseline=team_baseline,
        ),
        variations=_variation_slices(occurrences),
    )


@router.get("/teams/{team_id}/brief", response_model=TeamBrief)
def team_brief(
    team_id: str,
    map_name: str | None = Query(default=None, alias="map"),
    side: str | None = None,
) -> TeamBrief:
    artifact = load_artifact()
    team = next((candidate for candidate in artifact.teams if candidate.id == team_id), None)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found in the local genome artifact.")
    rounds = _filter_rounds(team.rounds, map_name, side)
    findings = [
        _brief_finding(pattern.model_copy(update={"occurrences": occurrences}), rounds)
        for pattern in team.patterns
        if (occurrences := _filter_occurrences(pattern.occurrences, map_name, side))
    ]
    findings.sort(key=lambda item: (-item.round_support, -item.series_support, item.pattern_id))
    return TeamBrief(
        source=artifact.source,
        team_id=team.id,
        analyzed_rounds=len(rounds),
        team_baseline=_rate_estimate([item.outcome for item in rounds]),
        pattern_count=len(findings),
        artifact_pattern_count=len(team.patterns),
        null_baseline=team.null_baseline,
        null_scope=(
            "The shuffled null baseline covers the artifact's selected team sample and is not "
            "recomputed after map or side filters."
        ),
        findings=findings[:3],
    )
