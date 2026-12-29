"""Disposable, owner-run S01B probe for recurring same-team multi-player ability sequences.

Run from the repository root:
``uv run --frozen --extra analytics python -m scripts.s01_genome_probe``.

This is a feasibility probe, not the production discovery engine. Temporal proximity is not
evidence of intentional coordination, and the parameters are provisional research settings.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from statistics import median

from scripts.s01_grid_replay import (
    ROUND_ELIGIBLE,
    EligibilityReport,
    FeedReplay,
    eligible_casts,
    ensure_data_root_is_external,
    feed_path,
    jsonl_zst_records,
    load_series_metadata_from_root,
    replay_feed,
    repository_root,
    resolve_data_root,
    supplement_path,
    supplement_tokens,
    validate_selection,
)

Pattern = tuple[tuple[str, ...], ...]
_TIME_EPSILON = 1e-6


@dataclass(frozen=True)
class ProbeParameters:
    min_events: int = 2
    max_events: int = 4
    min_players: int = 2
    window_seconds: float = 8.0
    max_gap_seconds: float = 4.0
    min_rounds: int = 5
    min_series: int = 2


@dataclass(frozen=True)
class StreamEvent:
    offset_seconds: float
    player_id: str
    token: str


@dataclass(frozen=True)
class TeamRoundStream:
    series_key: str
    round_key: tuple[str, int]
    team_key: str
    duration_seconds: float
    events: tuple[StreamEvent, ...]
    context_key: str | None = None


@dataclass
class PatternSupport:
    rounds: set[tuple[str, int]] = field(default_factory=set)
    series: set[str] = field(default_factory=set)
    team_rounds: defaultdict[str, set[tuple[str, int]]] = field(
        default_factory=lambda: defaultdict(set)
    )
    team_series: defaultdict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    context_rounds: defaultdict[str, set[tuple[str, int]]] = field(
        default_factory=lambda: defaultdict(set)
    )
    context_series: defaultdict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    spans: list[float] = field(default_factory=list)


def canonical_pattern(events: Sequence[StreamEvent]) -> Pattern:
    """Group exactly simultaneous events as unordered token sets, preserving group order."""
    groups: list[list[str]] = []
    previous: float | None = None
    for event in events:
        if previous is not None and abs(event.offset_seconds - previous) <= _TIME_EPSILON:
            groups[-1].append(event.token)
        else:
            groups.append([event.token])
            previous = event.offset_seconds
    return tuple(tuple(sorted(group)) for group in groups)


def _gaps_allowed(events: Sequence[StreamEvent], max_gap_seconds: float) -> bool:
    for before, after in zip(events, events[1:], strict=False):
        if after.offset_seconds - before.offset_seconds > max_gap_seconds + _TIME_EPSILON:
            return False
    return True


def round_patterns(
    events: Sequence[StreamEvent], parameters: ProbeParameters
) -> dict[Pattern, float]:
    """Return every eligible pattern in one team-round with its shortest observed span."""
    ordered = sorted(events, key=lambda item: (item.offset_seconds, item.token, item.player_id))
    found: dict[Pattern, float] = {}
    for start_index, start in enumerate(ordered):
        window: list[int] = []
        for index in range(start_index + 1, len(ordered)):
            if (
                ordered[index].offset_seconds - start.offset_seconds
                > parameters.window_seconds + _TIME_EPSILON
            ):
                break
            window.append(index)
        for size in range(parameters.min_events - 1, parameters.max_events):
            for rest in combinations(window, size):
                chosen = (start, *(ordered[index] for index in rest))
                if len({item.player_id for item in chosen}) < parameters.min_players:
                    continue
                if not _gaps_allowed(chosen, parameters.max_gap_seconds):
                    continue
                pattern = canonical_pattern(chosen)
                span = chosen[-1].offset_seconds - start.offset_seconds
                if pattern not in found or span < found[pattern]:
                    found[pattern] = span
    return found


def discover(
    streams: Iterable[TeamRoundStream], parameters: ProbeParameters
) -> dict[Pattern, PatternSupport]:
    """Count each pattern at most once per team-round; support is measured in distinct rounds."""
    support: dict[Pattern, PatternSupport] = {}
    for stream in streams:
        for pattern, span in round_patterns(stream.events, parameters).items():
            entry = support.setdefault(pattern, PatternSupport())
            entry.rounds.add(stream.round_key)
            entry.series.add(stream.series_key)
            entry.team_rounds[stream.team_key].add(stream.round_key)
            entry.team_series[stream.team_key].add(stream.series_key)
            entry.spans.append(span)
    return support


def is_candidate(entry: PatternSupport, parameters: ProbeParameters) -> bool:
    return len(entry.rounds) >= parameters.min_rounds and len(entry.series) >= parameters.min_series


def is_team_specific_candidate(entry: PatternSupport, parameters: ProbeParameters) -> bool:
    return any(
        len(rounds) >= parameters.min_rounds
        and len(entry.team_series[team]) >= parameters.min_series
        for team, rounds in entry.team_rounds.items()
    )


def candidate_patterns(
    support: Mapping[Pattern, PatternSupport], parameters: ProbeParameters
) -> list[Pattern]:
    return sorted(pattern for pattern, entry in support.items() if is_candidate(entry, parameters))


def circular_shift(stream: TeamRoundStream, generator: random.Random) -> TeamRoundStream:
    """Shift each player's timeline independently within the round, breaking cross-player timing."""
    duration = stream.duration_seconds
    if duration <= 0:
        return stream
    shifts: dict[str, float] = {}
    shifted: list[StreamEvent] = []
    for event in stream.events:
        shift = shifts.setdefault(event.player_id, generator.uniform(0, duration))
        shifted.append(
            StreamEvent(
                offset_seconds=round((event.offset_seconds + shift) % duration, 3),
                player_id=event.player_id,
                token=event.token,
            )
        )
    shifted.sort(key=lambda item: item.offset_seconds)
    return TeamRoundStream(
        stream.series_key,
        stream.round_key,
        stream.team_key,
        duration,
        tuple(shifted),
        stream.context_key,
    )


def null_baseline(
    streams: Sequence[TeamRoundStream],
    parameters: ProbeParameters,
    runs: int,
    seed: int,
    observed: int,
) -> dict[str, object]:
    generator = random.Random(seed)
    counts: list[int] = []
    for _ in range(runs):
        shifted = [circular_shift(stream, generator) for stream in streams]
        counts.append(len(candidate_patterns(discover(shifted, parameters), parameters)))
    at_least_observed = sum(1 for count in counts if count >= observed)
    return {
        "method": "per-player circular time shift within each team-round",
        "runs": runs,
        "seed": seed,
        "candidate_count_mean": round(sum(counts) / runs, 2) if runs else None,
        "candidate_count_max": max(counts, default=None),
        "empirical_p_at_least_observed": (
            round((1 + at_least_observed) / (1 + runs), 4) if runs else None
        ),
    }


def held_out_validation(
    streams: Sequence[TeamRoundStream], parameters: ProbeParameters
) -> dict[str, object]:
    """Leave one series out: do candidates found elsewhere reappear in the held-out series?"""
    series_keys = sorted({stream.series_key for stream in streams})
    if len(series_keys) < parameters.min_series + 1:
        return {
            "practical": False,
            "reason": "needs at least min_series + 1 series with eligible team-rounds",
            "series_with_eligible_team_rounds": len(series_keys),
        }
    folds: list[dict[str, object]] = []
    for held_out in series_keys:
        training = [stream for stream in streams if stream.series_key != held_out]
        testing = [stream for stream in streams if stream.series_key == held_out]
        candidates = candidate_patterns(discover(training, parameters), parameters)
        observed: set[Pattern] = set()
        for stream in testing:
            observed.update(round_patterns(stream.events, parameters))
        replicated = sum(1 for pattern in candidates if pattern in observed)
        folds.append(
            {
                "held_out_team_round_count": len(testing),
                "training_candidate_count": len(candidates),
                "replicated_in_held_out_count": replicated,
                "replication_rate": (
                    round(replicated / len(candidates), 4) if candidates else None
                ),
            }
        )
    return {"practical": True, "folds": folds}


def build_streams(
    replay: FeedReplay,
    report: EligibilityReport,
    tokens: Mapping[str, str],
    series_key: str,
) -> tuple[list[TeamRoundStream], dict[str, int]]:
    """Group eligible, tokenized casts into same-team, same-round, active-play streams."""
    grouped: defaultdict[tuple[int, str], list[StreamEvent]] = defaultdict(list)
    untokenized = 0
    for cast_item in report.casts:
        token = tokens.get(cast_item.event_id)
        if token is None:
            untokenized += 1
            continue
        grouped[(cast_item.round_index, cast_item.team_id)].append(
            StreamEvent(cast_item.offset_seconds, cast_item.player_id, token)
        )
    streams: list[TeamRoundStream] = []
    for (round_index, team_id), events in sorted(grouped.items()):
        record = replay.rounds[round_index]
        if record.live_start_at is None or record.won_at is None:
            continue
        streams.append(
            TeamRoundStream(
                series_key=series_key,
                round_key=(series_key, round_index),
                team_key=team_id,
                duration_seconds=(record.won_at - record.live_start_at).total_seconds(),
                events=tuple(sorted(events, key=lambda item: item.offset_seconds)),
            )
        )
    eligible_rounds = sum(1 for status in report.round_statuses if status == ROUND_ELIGIBLE)
    coverage = {
        "eligible_round_count": eligible_rounds,
        "eligible_active_cast_count": len(report.casts),
        "tokenized_cast_count": len(report.casts) - untokenized,
        "untokenized_cast_count": untokenized,
        "team_round_stream_count": len(streams),
        "team_round_streams_with_two_or_more_players": sum(
            1 for stream in streams if len({event.player_id for event in stream.events}) >= 2
        ),
    }
    return streams, coverage


def summarize_probe(
    streams: Sequence[TeamRoundStream],
    parameters: ProbeParameters,
    null_runs: int,
    seed: int,
) -> tuple[dict[str, object], list[dict[str, object]]]:
    """Return a counts-only summary and a local-only detail list containing pattern tokens."""
    support = discover(streams, parameters)
    candidates = candidate_patterns(support, parameters)
    team_specific = [
        pattern
        for pattern, entry in support.items()
        if is_team_specific_candidate(entry, parameters)
    ]
    by_length: Counter[int] = Counter(
        sum(len(group) for group in pattern) for pattern in candidates
    )
    with_simultaneous = sum(1 for pattern in candidates if any(len(g) > 1 for g in pattern))
    summary: dict[str, object] = {
        "parameters": parameters.__dict__,
        "team_round_stream_count": len(streams),
        "distinct_patterns_observed": len(support),
        "candidate_pattern_count": len(candidates),
        "candidate_count_by_event_length": {
            str(length): count for length, count in sorted(by_length.items())
        },
        "candidates_with_simultaneous_group": with_simultaneous,
        "team_specific_candidate_count": len(team_specific),
        "max_round_support": max((len(entry.rounds) for entry in support.values()), default=0),
        "median_candidate_round_support": (
            median(len(support[pattern].rounds) for pattern in candidates) if candidates else None
        ),
        "null_baseline": null_baseline(streams, parameters, null_runs, seed, len(candidates)),
        "held_out_validation": held_out_validation(streams, parameters),
    }
    detail = [
        {
            "pattern": [list(group) for group in pattern],
            "round_support": len(support[pattern].rounds),
            "series_support": len(support[pattern].series),
            "team_count": len(support[pattern].team_rounds),
            "max_single_team_round_support": max(
                len(rounds) for rounds in support[pattern].team_rounds.values()
            ),
            "median_span_seconds": round(median(support[pattern].spans), 3),
        }
        for pattern in sorted(candidates, key=lambda item: (-len(support[item].rounds), item))
    ]
    return summary, detail


def _external_output(path_text: str) -> Path:
    path = Path(path_text).expanduser()
    if not path.is_absolute():
        raise ValueError("detail output must be an absolute path outside the repository")
    parent = ensure_data_root_is_external(path.parent, repository_root())
    return parent / path.name


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Local-only probe for recurring same-team multi-player ability sequences."
    )
    parser.add_argument("--series", action="append", required=True, metavar="ID")
    parser.add_argument("--data-dir", default=os.environ.get("STL_DATA_DIR"))
    parser.add_argument("--confirm-authorized", action="store_true")
    parser.add_argument("--null-runs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20260112)
    parser.add_argument(
        "--detail-out",
        help="absolute path OUTSIDE the repository for local-only pattern tokens (never share)",
    )
    return parser


def _run(
    series_ids: Sequence[str],
    data_dir: str | None,
    authorized: bool,
    null_runs: int,
    seed: int,
    detail_out: str | None,
) -> dict[str, object]:
    validate_selection(series_ids, authorized)
    if null_runs < 0 or null_runs > 200:
        raise ValueError("null runs must be between 0 and 200")
    detail_path = _external_output(detail_out) if detail_out else None
    data_root = resolve_data_root(data_dir)
    parameters = ProbeParameters()

    streams: list[TeamRoundStream] = []
    coverage: list[dict[str, object]] = []
    team_aliases: dict[str, str] = {}
    for ordinal, series_id in enumerate(series_ids, start=1):
        series_key = f"series_{ordinal}"
        replay = replay_feed(jsonl_zst_records(feed_path(data_root, series_id)))
        metadata = load_series_metadata_from_root(data_root, series_id)
        report = eligible_casts(replay, metadata)
        supplement_file = supplement_path(data_root, series_id)
        if supplement_file is None:
            tokens: dict[str, str] = {}
            token_counts: dict[str, int] = {"supplement_present": 0}
        else:
            tokens, counted = supplement_tokens(jsonl_zst_records(supplement_file))
            token_counts = {"supplement_present": 1, **dict(counted)}
        series_streams, series_coverage = build_streams(replay, report, tokens, series_key)
        for stream in series_streams:
            alias = team_aliases.setdefault(stream.team_key, f"team_{len(team_aliases) + 1}")
            streams.append(
                TeamRoundStream(
                    stream.series_key,
                    stream.round_key,
                    alias,
                    stream.duration_seconds,
                    stream.events,
                )
            )
        coverage.append(
            {"selection_ordinal": ordinal, **series_coverage, "supplement_tokens": token_counts}
        )

    summary, detail = summarize_probe(streams, parameters, null_runs, seed)
    if detail_path is not None:
        detail_path.write_text(
            json.dumps(
                {
                    "notice": "LOCAL ONLY: derived GRID content; never commit or share.",
                    "detail": detail,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return {
        "probe": "S01B disposable genome feasibility probe",
        "authorization": "owner_attested_for_this_local_run",
        "series_coverage": coverage,
        "summary": summary,
        "detail_written_locally": detail_path is not None,
        "interpretation_notice": (
            "Counts describe temporal co-occurrence of ability casts only. They do not show "
            "intentional coordination, causal effects, or tactical value."
        ),
        "sharing_notice": (
            "Counts-only output: no series IDs, team or player IDs/names, event IDs, or ability "
            "tokens. Review against the license and AI privacy terms before sharing."
        ),
    }


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = _run(
            args.series,
            args.data_dir,
            args.confirm_authorized,
            args.null_runs,
            args.seed,
            args.detail_out,
        )
    except Exception:
        print(
            "Probe stopped. Confirm authorization, external inputs, and an external detail path; "
            "no paths or input content were printed.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
