"""Build a local TacticalGenome artifact from an authorized external GRID clone.

Licensed inputs and derived results stay outside this repository. This command is intentionally
owner-run; never run it on a real GRID root from an AI session whose data settings are unverified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import statistics
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from typing import cast

from scripts.s01_genome_adaptive import (
    _canonical_pattern,
    config_bit,
    enumerate_pattern_masks,
)
from scripts.s01_genome_probe import StreamEvent, TeamRoundStream, build_streams, circular_shift
from scripts.s01_grid_replay import (
    ROUND_ELIGIBLE,
    EligibleCast,
    FeedReplay,
    as_object,
    as_text,
    csv_records,
    eligible_casts,
    ensure_data_root_is_external,
    feed_path,
    jsonl_zst_records,
    load_series_metadata_from_root,
    replay_feed,
    repository_root,
    round_map,
    supplement_path,
    supplement_token_views,
)
from scripts.s01_select_sample import rank_candidates

_DEFAULT_OUTPUT = repository_root().parent / "tacticalgenome-local" / "genome" / "genome.json"
_METHOD = "partial_order"


@dataclass
class TeamBuild:
    name: str
    maps: set[str] = field(default_factory=set)
    rounds: list[dict[str, object]] = field(default_factory=list)


@dataclass
class PatternSupport:
    occurrences: dict[tuple[str, int], dict[str, object]] = field(default_factory=dict)


def _text(value: object, fallback: str = "") -> str:
    return value if isinstance(value, str) and value else fallback


def _number(value: object) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _pattern_id(pattern: tuple[tuple[str, ...], ...]) -> str:
    encoded = json.dumps(pattern, ensure_ascii=True, separators=(",", ":")).encode()
    return "pattern_" + hashlib.sha256(encoded).hexdigest()[:14]


def _external_path(path_text: str | Path) -> Path:
    path = Path(path_text).expanduser()
    if not path.is_absolute():
        path = repository_root() / path
    resolved = path.resolve()
    ensure_data_root_is_external(resolved, repository_root())
    return resolved


def _write_private(path: Path, payload: Mapping[str, object]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.chmod(0o600)
    temporary.replace(path)
    path.chmod(0o600)


def _selected_s01c_configuration(summary_path: str | Path | None = None) -> dict[str, object]:
    if summary_path is not None:
        candidate_paths = [_external_path(summary_path)]
    else:
        summary_root = repository_root().parent / "tacticalgenome-local" / "s01b"
        candidate_paths = sorted(
            summary_root.glob("*/summary.json"),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )
    for path in candidate_paths:
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        adaptive = payload.get("exploratory_s01c")
        configuration = (
            adaptive.get("selected_configuration") if isinstance(adaptive, dict) else None
        )
        if isinstance(configuration, dict) and configuration.get("method") == _METHOD:
            return configuration
    return {}


def _select_groups(
    series_rows: Sequence[object],
    game_rows: Sequence[object],
    team_query: str | None,
    map_query: str | None,
    max_teams: int,
    series_per_team: int,
) -> list[dict[str, object]]:
    ranked = rank_candidates(
        series_rows,
        game_rows,
        team_query=team_query,
        map_query=map_query,
        max_series=series_per_team,
        top=500,
    )
    selected_ids: list[str] = []
    for candidate in ranked:
        team_id = candidate.get("team_id")
        if isinstance(team_id, str) and team_id not in selected_ids:
            selected_ids.append(team_id)
            if len(selected_ids) == max_teams:
                break
    groups = [
        candidate
        for candidate in ranked
        if candidate.get("team_id") in selected_ids and candidate.get("selected_series")
    ]
    if not groups:
        raise ValueError("no eligible team/map groups were found in the local metadata index")
    return groups


def _roster_details(
    roster_rows: Sequence[object], series_id: str
) -> dict[tuple[str, str, str], dict[str, str]]:
    roster_details: dict[tuple[str, str, str], dict[str, str]] = {}
    for raw_row in roster_rows:
        row = as_object(raw_row)
        if row is None or row.get("title") != "val" or row.get("series_id") != series_id:
            continue
        game_id = as_text(row.get("game_id"))
        player_id = as_text(row.get("player_id"))
        session = as_text(row.get("session")) or "1"
        if game_id is None or player_id is None:
            continue
        roster_details[(session, game_id, player_id)] = {
            "player_name": _text(row.get("player_name"), player_id),
            "agent": _text(row.get("character_name"), "Unknown agent"),
        }
    return roster_details


def _supplement_data(
    data_root: Path, series_id: str
) -> tuple[dict[str, str], dict[str, str], dict[str, Mapping[str, object]]]:
    path = supplement_path(data_root, series_id)
    if path is None:
        return {}, {}, {}
    rows = list(jsonl_zst_records(path))
    abilities, slots, _ = supplement_token_views(rows)
    details: dict[str, Mapping[str, object]] = {}
    for raw_row in rows:
        row = as_object(raw_row)
        if row is None or row.get("in_grid") is not True:
            continue
        event_id = as_text(row.get("grid_event_id"))
        if event_id is not None and event_id in abilities:
            details[event_id] = row
    return abilities, slots, details


def _position(row: Mapping[str, object] | None) -> tuple[dict[str, float] | None, str | None]:
    if row is None:
        return None, None
    interpolated = as_object(row.get("interpolated"))
    position = as_object(interpolated.get("position")) if interpolated is not None else None
    if position is None:
        return None, _text(row.get("quality"), "unknown")
    coordinates = {axis: _number(position.get(axis)) for axis in ("x", "y", "z")}
    if any(value is None for value in coordinates.values()):
        return None, _text(row.get("quality"), "unknown")
    return cast(dict[str, float], coordinates), _text(row.get("quality"), "unknown")


def _action_details(
    cast_item: EligibleCast,
    replay: FeedReplay,
    roster_details: Mapping[tuple[str, str, str], Mapping[str, str]],
    supplement_rows: Mapping[str, Mapping[str, object]],
    ability_tokens: Mapping[str, str],
    slot_tokens: Mapping[str, str],
    series_label: str,
) -> dict[str, object]:
    round_record = replay.rounds[cast_item.round_index]
    roster_key = (str(round_record.session), round_record.game_id or "", cast_item.player_id)
    roster = roster_details.get(roster_key, {})
    supplement = supplement_rows.get(cast_item.event_id)
    position, quality = _position(supplement)
    ability = ability_tokens.get(cast_item.event_id, "")
    return {
        "event_id": cast_item.event_id,
        "ability": ability or "Unknown ability",
        "slot": slot_tokens.get(cast_item.event_id, "Unknown slot"),
        "player_id": cast_item.player_id,
        "player_name": _text(roster.get("player_name"), cast_item.player_id),
        "agent": _text(roster.get("agent"), "Unknown agent"),
        "offset_seconds": round(cast_item.offset_seconds, 3),
        "position": position,
        "position_quality": quality,
        "series_label": series_label,
    }


def _best_occurrence(
    stream: TeamRoundStream,
    details: Sequence[Mapping[str, object]],
    expected_pattern: tuple[tuple[str, ...], ...],
    window_seconds: float,
    max_gap_seconds: float,
) -> tuple[float, list[Mapping[str, object]]] | None:
    ordered = sorted(
        enumerate(stream.events),
        key=lambda item: (item[1].offset_seconds, item[1].token, item[1].player_id),
    )
    ordered_events = [event for _, event in ordered]
    ordered_details = [details[index] for index, _ in ordered]
    best: tuple[float, list[Mapping[str, object]]] | None = None
    for start in range(len(ordered_events)):
        stop = start + 1
        while (
            stop < len(ordered_events)
            and ordered_events[stop].offset_seconds - ordered_events[start].offset_seconds
            <= window_seconds + 1e-6
        ):
            stop += 1
        for size in range(2, min(4, stop - start) + 1):
            for remaining in combinations(range(start + 1, stop), size - 1):
                indexes = (start, *remaining)
                events = [ordered_events[index] for index in indexes]
                span = events[-1].offset_seconds - events[0].offset_seconds
                if span > window_seconds + 1e-6:
                    continue
                if any(
                    after.offset_seconds - before.offset_seconds > max_gap_seconds + 1e-6
                    for before, after in zip(events, events[1:], strict=False)
                ):
                    continue
                if len({event.player_id for event in events}) < 2:
                    continue
                if _canonical_pattern(events, 1.0) != expected_pattern:
                    continue
                selected = [ordered_details[index] for index in indexes]
                if best is None or span < best[0]:
                    best = (span, selected)
    return best


def _candidate_count(
    streams: Sequence[TeamRoundStream], bit: int, min_rounds: int, min_series: int
) -> int:
    support: dict[tuple[tuple[str, ...], ...], tuple[set[tuple[str, int]], set[str]]] = {}
    for stream in streams:
        patterns, _, _ = enumerate_pattern_masks(stream.events, _METHOD)
        for pattern, mask in patterns.items():
            if not mask & bit:
                continue
            rounds, series = support.setdefault(pattern, (set(), set()))
            rounds.add(stream.round_key)
            series.add(stream.series_key)
    return sum(
        len(rounds) >= min_rounds and len(series) >= min_series
        for rounds, series in support.values()
    )


def _null_summary(
    streams: Sequence[TeamRoundStream],
    observed: int,
    bit: int,
    min_rounds: int,
    min_series: int,
    runs: int,
    seed: int,
) -> dict[str, object]:
    generator = random.Random(seed)
    counts = [
        _candidate_count(
            [circular_shift(stream, generator) for stream in streams], bit, min_rounds, min_series
        )
        for _ in range(runs)
    ]
    exceed = sum(value >= observed for value in counts)
    return {
        "method": "per-player circular time shift within each team-round",
        "runs": runs,
        "candidate_count_mean": round(statistics.mean(counts), 3) if counts else None,
        "candidate_count_max": max(counts, default=None),
        "empirical_p_at_least_observed": round((1 + exceed) / (1 + runs), 4) if runs else None,
    }


def build_genome(
    data_dir: str | Path,
    *,
    authorized: bool = False,
    output_path: str | Path = _DEFAULT_OUTPUT,
    team_query: str | None = None,
    map_query: str | None = None,
    max_teams: int = 3,
    series_per_team: int = 5,
    window_seconds: float | None = None,
    max_gap_seconds: float | None = None,
    min_rounds: int | None = None,
    min_series: int = 2,
    null_runs: int = 20,
    seed: int = 20260112,
    s01c_summary: str | Path | None = None,
) -> dict[str, object]:
    """Select comparable metadata groups and write a private graph/evidence artifact."""
    data_root = Path(data_dir).expanduser().resolve()
    ensure_data_root_is_external(data_root, repository_root())
    synthetic = (data_root / "SYNTHETIC").is_file()
    if not data_root.is_dir():
        raise ValueError("the selected external dataset directory is unavailable")
    if not synthetic and not authorized:
        raise PermissionError("real GRID processing requires --confirm-authorized")
    if max_teams < 1 or max_teams > 20 or series_per_team < 3 or series_per_team > 5:
        raise ValueError("team and series limits are outside the supported range")
    if null_runs < 0 or null_runs > 200:
        raise ValueError("null runs must be between 0 and 200")
    selected_configuration = _selected_s01c_configuration(s01c_summary)
    configured_window = _number(selected_configuration.get("window_seconds"))
    configured_gap = _number(selected_configuration.get("max_gap_seconds"))
    configured_rounds = _number(selected_configuration.get("min_rounds"))
    if window_seconds is None:
        window_seconds = configured_window if configured_window in (4, 8, 12, 15, 20) else 8.0
    if max_gap_seconds is None:
        max_gap_seconds = configured_gap if configured_gap in (2, 4, 8) else 4.0
    if min_rounds is None:
        min_rounds = (
            int(configured_rounds)
            if configured_rounds is not None
            and configured_rounds.is_integer()
            and configured_rounds >= 1
            else 3
        )
    if window_seconds not in (4.0, 8.0, 12.0, 15.0, 20.0) or max_gap_seconds not in (
        2.0,
        4.0,
        8.0,
    ):
        raise ValueError("window or gap is not one of the tested S01C configurations")
    if min_rounds < 1 or min_series < 1 or min_series > series_per_team:
        raise ValueError("support thresholds must be positive and fit the selected series sample")

    series_rows = list(csv_records(data_root / "val" / "series.csv"))
    game_rows = list(csv_records(data_root / "meta" / "games.csv"))
    roster_rows = list(csv_records(data_root / "meta" / "rosters.csv"))
    groups = _select_groups(
        series_rows, game_rows, team_query, map_query, max_teams, series_per_team
    )
    selected_team_ids = {str(group["team_id"]) for group in groups}
    team_groups: dict[str, TeamBuild] = {}
    selected_maps: defaultdict[str, defaultdict[str, set[str]]] = defaultdict(
        lambda: defaultdict(set)
    )
    series_labels = {
        _text(row.get("series_id")): _text(row.get("event"), "Unlabelled series")
        for raw in series_rows
        if (row := as_object(raw)) is not None
    }
    for group in groups:
        team_id = str(group["team_id"])
        team_groups.setdefault(team_id, TeamBuild(str(group["team_name"])))
        map_name = str(group.get("map") or "Unknown map")
        team_groups[team_id].maps.add(map_name)
        selected_ids = group.get("selected_series", [])
        for raw_series_id in selected_ids if isinstance(selected_ids, list) else []:
            series_id = str(raw_series_id)
            selected_maps[team_id][series_id].add(map_name)

    all_series_ids = sorted(
        {series_id for by_series in selected_maps.values() for series_id in by_series}
    )
    supports: defaultdict[str, dict[tuple[tuple[str, ...], ...], PatternSupport]] = defaultdict(
        dict
    )
    streams_by_team: defaultdict[str, list[TeamRoundStream]] = defaultdict(list)
    bit = config_bit(window_seconds, max_gap_seconds)

    for series_id in all_series_ids:
        replay = replay_feed(jsonl_zst_records(feed_path(data_root, series_id)))
        metadata = load_series_metadata_from_root(data_root, series_id)
        report = eligible_casts(replay, metadata)
        ability_tokens, slot_tokens, supplement_rows = _supplement_data(data_root, series_id)
        roster_details = _roster_details(roster_rows, series_id)
        base_streams, _ = build_streams(replay, report, ability_tokens, series_id)
        details_by_round_team: defaultdict[tuple[int, str], list[dict[str, object]]] = defaultdict(
            list
        )
        eligible_by_id = {cast_item.event_id: cast_item for cast_item in report.casts}
        for cast_item in report.casts:
            event_detail = _action_details(
                cast_item,
                replay,
                roster_details,
                supplement_rows,
                ability_tokens,
                slot_tokens,
                series_labels.get(series_id, "Unlabelled series"),
            )
            details_by_round_team[(cast_item.round_index, cast_item.team_id)].append(event_detail)

        for team_id in selected_team_ids:
            if series_id not in selected_maps[team_id]:
                continue
            allowed_maps = selected_maps[team_id][series_id]
            for round_index, round_record in enumerate(replay.rounds):
                if report.round_statuses[round_index] != ROUND_ELIGIBLE:
                    continue
                map_name = round_map(round_record, replay, metadata) or "Unknown map"
                side = round_record.sides.get(team_id)
                if map_name not in allowed_maps or side is None:
                    continue
                team_groups[team_id].rounds.append(
                    {
                        "series_id": series_id,
                        "series_label": series_labels.get(series_id, "Unlabelled series"),
                        "round_number": round_record.ordinal,
                        "map": map_name,
                        "side": side,
                        "outcome": (
                            "win"
                            if round_record.winner_team_id == team_id
                            else "loss"
                            if round_record.winner_team_id is not None
                            else "unknown"
                        ),
                    }
                )
            for base_stream in base_streams:
                if base_stream.team_key != team_id:
                    continue
                round_index = base_stream.round_key[1]
                round_record = replay.rounds[round_index]
                map_name = round_map(round_record, replay, metadata) or "Unknown map"
                if map_name not in allowed_maps:
                    continue
                action_details = details_by_round_team[(round_index, team_id)]
                action_details = [
                    item
                    for item in action_details
                    if str(item["event_id"]) in eligible_by_id
                    and str(item["event_id"]) in ability_tokens
                ]
                action_details.sort(
                    key=lambda item: (
                        cast(float, item["offset_seconds"]),
                        ability_tokens[str(item["event_id"])],
                        str(item["player_id"]),
                    )
                )
                events = tuple(
                    StreamEvent(
                        cast(float, item["offset_seconds"]),
                        str(item["player_id"]),
                        ability_tokens[str(item["event_id"])],
                    )
                    for item in action_details
                )
                if len(events) < 2:
                    continue
                stream = TeamRoundStream(
                    series_key=series_id,
                    round_key=(series_id, round_index),
                    team_key=team_id,
                    duration_seconds=base_stream.duration_seconds,
                    events=events,
                    context_key=f"{map_name}:{base_stream.context_key or ''}",
                )
                streams_by_team[team_id].append(stream)
                pattern_masks, _, _ = enumerate_pattern_masks(stream.events, _METHOD)
                side = round_record.sides.get(team_id, "unknown")
                for pattern, mask in pattern_masks.items():
                    if not mask & bit:
                        continue
                    occurrence = _best_occurrence(
                        stream,
                        action_details,
                        pattern,
                        window_seconds,
                        max_gap_seconds,
                    )
                    if occurrence is None:
                        continue
                    span, selected_events = occurrence
                    team_support = supports[team_id].setdefault(pattern, PatternSupport())
                    occurrences = team_support.occurrences
                    round_key = (series_id, round_index)
                    if (
                        round_key in occurrences
                        and cast(float, occurrences[round_key]["span_seconds"]) <= span
                    ):
                        continue
                    outcome = (
                        "win"
                        if round_record.winner_team_id == team_id
                        else "loss"
                        if round_record.winner_team_id is not None
                        else "unknown"
                    )
                    occurrence_digest = hashlib.sha256(
                        f"{series_id}:{round_index}".encode()
                    ).hexdigest()[:12]
                    occurrences[round_key] = {
                        "id": f"occ_{occurrence_digest}",
                        "series_id": series_id,
                        "series_label": series_labels.get(series_id, "Unlabelled series"),
                        "map": map_name,
                        "side": side,
                        "round_number": round_record.ordinal,
                        "outcome": outcome,
                        "span_seconds": round(span, 3),
                        "events": [dict(item) for item in selected_events],
                    }

    teams_payload: list[dict[str, object]] = []
    total_patterns = 0
    total_occurrences = 0
    for team_id, team_data in team_groups.items():
        patterns_payload: list[dict[str, object]] = []
        for pattern, support in supports.get(team_id, {}).items():
            occurrence_records = sorted(
                support.occurrences.values(),
                key=lambda item: (
                    cast(str, item["series_id"]),
                    cast(int, item["round_number"]),
                ),
            )
            supported_series = {cast(str, item["series_id"]) for item in occurrence_records}
            if len(occurrence_records) < min_rounds or len(supported_series) < min_series:
                continue
            spans = [cast(float, item["span_seconds"]) for item in occurrence_records]
            patterns_payload.append(
                {
                    "id": _pattern_id(pattern),
                    "label": " → ".join(" + ".join(group) for group in pattern),
                    "groups": [list(group) for group in pattern],
                    "round_support": len(occurrence_records),
                    "series_support": len(supported_series),
                    "occurrence_count": len(occurrence_records),
                    "median_span_seconds": round(statistics.median(spans), 3),
                    "occurrences": occurrence_records,
                }
            )
        patterns_payload.sort(
            key=lambda item: (-cast(int, item["round_support"]), cast(str, item["label"]))
        )
        team_streams = streams_by_team.get(team_id, [])
        team_null = _null_summary(
            team_streams,
            len(patterns_payload),
            bit,
            min_rounds,
            min_series,
            null_runs,
            seed + len(teams_payload),
        )
        total_patterns += len(patterns_payload)
        total_occurrences += sum(cast(int, item["occurrence_count"]) for item in patterns_payload)
        teams_payload.append(
            {
                "id": team_id,
                "name": team_data.name,
                "maps": sorted(team_data.maps),
                "rounds": sorted(
                    team_data.rounds,
                    key=lambda item: (
                        cast(str, item["series_id"]),
                        cast(int, item["round_number"]),
                    ),
                ),
                "patterns": patterns_payload,
                "null_baseline": team_null,
            }
        )

    artifact: dict[str, object] = {
        "schema_version": 1,
        "source": "synthetic" if synthetic else "grid",
        "generated_at": datetime.now(UTC).isoformat(),
        "parameters": {
            "method": _METHOD,
            "window_seconds": window_seconds,
            "max_gap_seconds": max_gap_seconds,
            "min_rounds": min_rounds,
            "min_series": min_series,
            "token_view": "ability",
            "configuration_source": (
                "latest local S01C partial-order selection"
                if selected_configuration
                else "product defaults or explicit command-line parameters"
            ),
            "minimum_distinct_players": 2,
            "maximum_events": 4,
            "partial_order_tolerance_seconds": 1.0,
            "null_runs": null_runs,
        },
        "interpretation_notice": (
            "Patterns describe recurring temporal co-occurrence in observed ability events; "
            "they do not establish intentional coordination or causation."
        ),
        "teams": teams_payload,
    }
    destination = _external_path(output_path)
    if destination == data_root or data_root in destination.parents:
        raise ValueError("genome output must be separate from the GRID input directory")
    _write_private(destination, artifact)
    return {
        "source": artifact["source"],
        "team_count": len(teams_payload),
        "pattern_count": total_patterns,
        "occurrence_count": total_occurrences,
        "result_written": True,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build private TacticalGenome results from authorized external GRID data."
    )
    parser.add_argument("--data-dir", default=os.environ.get("STL_DATA_DIR"))
    parser.add_argument("--out", default=os.environ.get("TG_GENOME_PATH", str(_DEFAULT_OUTPUT)))
    parser.add_argument("--team", help="case-insensitive substring of a team name")
    parser.add_argument("--map", dest="map_name", help="exact map name")
    parser.add_argument("--teams", type=int, default=3)
    parser.add_argument("--series-per-team", type=int, default=5, choices=range(3, 6))
    parser.add_argument("--window", type=float, choices=(4, 8, 12, 15, 20))
    parser.add_argument("--max-gap", type=float, choices=(2, 4, 8))
    parser.add_argument("--min-rounds", type=int)
    parser.add_argument("--min-series", type=int, default=2)
    parser.add_argument("--null-runs", type=int, default=20, choices=range(0, 201))
    parser.add_argument(
        "--s01c-summary", help="external S01C summary.json to reuse its selected config"
    )
    parser.add_argument("--confirm-authorized", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if not args.data_dir:
        print(
            "Build stopped: set STL_DATA_DIR to an authorized external dataset location.",
            file=sys.stderr,
        )
        return 2
    try:
        result = build_genome(
            args.data_dir,
            authorized=args.confirm_authorized,
            output_path=args.out,
            team_query=args.team,
            map_query=args.map_name,
            max_teams=args.teams,
            series_per_team=args.series_per_team,
            window_seconds=float(args.window) if args.window is not None else None,
            max_gap_seconds=float(args.max_gap) if args.max_gap is not None else None,
            min_rounds=args.min_rounds,
            min_series=args.min_series,
            null_runs=args.null_runs,
            s01c_summary=args.s01c_summary,
        )
    except Exception as error:
        print(
            f"Build stopped ({type(error).__name__}); no data paths or payloads were printed.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
