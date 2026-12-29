"""Owner-run, aggregate-only checks for a locally authorized GRID sample.

Run from the repository root:
``uv run --frozen --extra analytics python -m scripts.s01_grid_audit``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from datetime import datetime
from statistics import median
from typing import cast

from scripts.s01_grid_replay import (
    ROUND_ELIGIBLE,
    EligibilityReport,
    FeedReplay,
    FeedReplayBuilder,
    JsonObject,
    SeriesMetadata,
    as_object,
    as_sequence,
    csv_records,
    eligible_casts,
    feed_path,
    jsonl_zst_records,
    load_series_metadata_from_root,
    parse_timestamp,
    quantiles,
    resolve_data_root,
    round_map,
    supplement_path,
    validate_selection,
)

_QUALITY_VALUES = {"ok", "gap_exceeded", "missing_after", "missing_before", "missing_both"}
_SLOT_VALUES = {"ABILITY_1", "ABILITY_2", "GRENADE", "ULTIMATE"}
_SCHEMA_KEYS = {
    "ability",
    "abilities",
    "action",
    "actor",
    "alive",
    "bomb",
    "bounds",
    "character",
    "charges",
    "clock",
    "correlationId",
    "currentHealth",
    "deaths",
    "draftActions",
    "events",
    "finished",
    "format",
    "game",
    "games",
    "id",
    "includesFullState",
    "inventory",
    "kills",
    "map",
    "money",
    "name",
    "occurredAt",
    "player",
    "players",
    "position",
    "round",
    "rounds",
    "score",
    "segments",
    "sequenceNumber",
    "series",
    "seriesId",
    "seriesState",
    "seriesStateDelta",
    "side",
    "started",
    "state",
    "stateDelta",
    "target",
    "team",
    "teams",
    "type",
    "valid",
    "won",
    "velocity",
    "view",
    "weight",
    "x",
    "y",
    "z",
}
_ROUND_START_EVENT_TYPES = {"game-started-round"}
_ROUND_LIVE_START_EVENT_TYPES = {"round-ended-freezetime"}
_ROUND_END_EVENT_TYPES = {"game-ended-round", "team-won-round"}


_object = as_object
_sequence = as_sequence
_timestamp = parse_timestamp


def _collect_key_paths(value: object, prefix: str = "", depth: int = 0) -> set[str]:
    if depth >= 8:
        return set()
    found: set[str] = set()
    mapping = _object(value)
    if mapping is not None:
        for key, child in mapping.items():
            if not isinstance(key, str) or key not in _SCHEMA_KEYS:
                found.update(_collect_key_paths(child, prefix, depth + 1))
                continue
            path = f"{prefix}.{key}" if prefix else key
            found.add(path)
            found.update(_collect_key_paths(child, path, depth + 1))
        return found
    sequence = _sequence(value)
    if sequence is not None:
        for child in sequence:
            found.update(_collect_key_paths(child, prefix, depth + 1))
    return found


def _event_type(event: JsonObject) -> str | None:
    value = event.get("type")
    return value if isinstance(value, str) else None


def _round_boundary(event_type: str) -> str | None:
    if event_type in _ROUND_START_EVENT_TYPES:
        return "round_start"
    if event_type in _ROUND_LIVE_START_EVENT_TYPES:
        return "live_start"
    if event_type in _ROUND_END_EVENT_TYPES:
        return "end"
    return None


def _validity(series_state: object) -> bool | None:
    state = _object(series_state)
    if state is None:
        return None
    value = state.get("valid")
    if isinstance(value, bool):
        return value
    series = _object(state.get("series"))
    if series is not None and isinstance(series.get("valid"), bool):
        return cast(bool, series["valid"])
    return None


def _audit_feed(
    envelopes: Iterator[object] | Sequence[object],
    builder: FeedReplayBuilder | None = None,
) -> tuple[dict[str, object], dict[str, str]]:
    event_type_counts: Counter[str] = Counter()
    envelope_key_paths: set[str] = set()
    series_state_key_paths: set[str] = set()
    ability_event_key_paths: set[str] = set()
    round_event_key_paths: set[str] = set()
    ability_event_times: dict[str, str] = {}

    envelope_count = 0
    malformed_envelope_count = 0
    malformed_events_field_count = 0
    event_count = 0
    rollback_event_count = 0
    full_state_event_count = 0
    valid_true_count = 0
    valid_false_count = 0
    valid_unknown_count = 0
    missing_sequence_number_count = 0
    sequence_order_regression_count = 0
    missing_occurred_at_count = 0
    invalid_occurred_at_count = 0
    timestamp_order_regression_count = 0
    ability_event_count = 0
    round_event_count = 0
    round_start_marker_event_count = 0
    round_live_start_marker_event_count = 0
    round_end_marker_event_count = 0
    ability_events_after_freeze_end_marker = 0
    session_count = 0
    feed_start_marker_count = 0
    previous_sequence: int | None = None
    previous_timestamp: datetime | None = None
    round_active = False

    for raw_envelope in envelopes:
        envelope_count += 1
        envelope = _object(raw_envelope)
        if envelope is None:
            malformed_envelope_count += 1
            continue
        if builder is not None:
            builder.add_envelope(envelope)
        envelope_key_paths.update(_collect_key_paths(envelope))

        raw_events = _sequence(envelope.get("events"))
        if raw_events is None:
            malformed_events_field_count += 1
            events: Sequence[object] = ()
        else:
            events = raw_events

        normalized_events = [_object(event) for event in events]
        event_types = [
            event_type
            for event in normalized_events
            if event is not None and (event_type := _event_type(event)) is not None
        ]
        if "grid-started-feed" in event_types:
            start_markers = event_types.count("grid-started-feed")
            feed_start_marker_count += start_markers
            session_count += start_markers
            previous_sequence = None
            previous_timestamp = None
            round_active = False
        elif session_count == 0:
            session_count = 1

        sequence_number = envelope.get("sequenceNumber")
        if isinstance(sequence_number, int) and not isinstance(sequence_number, bool):
            if previous_sequence is not None and sequence_number < previous_sequence:
                sequence_order_regression_count += 1
            previous_sequence = sequence_number
        else:
            missing_sequence_number_count += 1

        occurred_at = envelope.get("occurredAt")
        current_timestamp = _timestamp(occurred_at)
        if occurred_at is None:
            missing_occurred_at_count += 1
        elif current_timestamp is None:
            invalid_occurred_at_count += 1
        else:
            if previous_timestamp is not None and current_timestamp < previous_timestamp:
                timestamp_order_regression_count += 1
            previous_timestamp = current_timestamp

        for event in normalized_events:
            if event is None:
                continue
            event_count += 1
            if event.get("includesFullState") is True:
                full_state_event_count += 1
                series_state = event.get("seriesState")
                series_state_key_paths.update(_collect_key_paths(series_state))
                state_validity = _validity(series_state)
                if state_validity is True:
                    valid_true_count += 1
                elif state_validity is False:
                    valid_false_count += 1
                else:
                    valid_unknown_count += 1

            current_type = _event_type(event)
            if current_type is None:
                continue
            event_type_counts[current_type] += 1
            parts = current_type.split("-")
            if any(part.startswith("!") for part in parts):
                rollback_event_count += 1

            if current_type == "player-used-ability":
                ability_event_count += 1
                ability_event_key_paths.update(_collect_key_paths(event))
                event_id = event.get("id")
                if isinstance(event_id, str) and isinstance(occurred_at, str):
                    ability_event_times[event_id] = occurred_at
                if round_active:
                    ability_events_after_freeze_end_marker += 1

            boundary = _round_boundary(current_type)
            if "round" in parts:
                round_event_count += 1
                round_event_key_paths.update(_collect_key_paths(event))
            if boundary == "round_start":
                round_start_marker_event_count += 1
                round_active = False
            elif boundary == "live_start":
                round_live_start_marker_event_count += 1
                round_active = True
            elif boundary == "end":
                round_end_marker_event_count += 1
                round_active = False

    result: dict[str, object] = {
        "envelope_count": envelope_count,
        "malformed_envelope_count": malformed_envelope_count,
        "malformed_events_field_count": malformed_events_field_count,
        "event_count": event_count,
        "event_type_counts": dict(sorted(event_type_counts.items())),
        "envelope_key_paths": sorted(envelope_key_paths),
        "rollback_event_count": rollback_event_count,
        "session_count": feed_start_marker_count or session_count,
        "feed_start_marker_count": feed_start_marker_count,
        "full_state_event_count": full_state_event_count,
        "full_state_validity_counts": {
            "true": valid_true_count,
            "false": valid_false_count,
            "unknown": valid_unknown_count,
        },
        "missing_sequence_number_count": missing_sequence_number_count,
        "sequence_order_regression_count": sequence_order_regression_count,
        "missing_occurred_at_count": missing_occurred_at_count,
        "invalid_occurred_at_count": invalid_occurred_at_count,
        "timestamp_order_regression_count": timestamp_order_regression_count,
        "ability_event_count": ability_event_count,
        "round_event_count": round_event_count,
        "round_start_marker_event_count": round_start_marker_event_count,
        "round_live_start_marker_event_count": round_live_start_marker_event_count,
        "round_end_marker_event_count": round_end_marker_event_count,
        "ability_events_after_freeze_end_marker": ability_events_after_freeze_end_marker,
        "series_state_key_paths": sorted(series_state_key_paths),
        "ability_event_key_paths": sorted(ability_event_key_paths),
        "round_event_key_paths": sorted(round_event_key_paths),
    }
    return result, ability_event_times


def audit_feed(envelopes: Iterator[object] | Sequence[object]) -> dict[str, object]:
    """Return aggregate feed diagnostics without identifiers or payload values."""
    result, _ = _audit_feed(envelopes)
    return result


def audit_supplement(
    rows: Iterator[object] | Sequence[object],
    feed_event_times: Mapping[str, str],
    eligible_event_ids: Iterable[str] | None = None,
    feed_actor_ids: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Summarize supplement joins, unique coverage, timestamps, quality, slots, and frames."""
    in_grid_event_ids: set[str] = set()
    duplicate_in_grid_event_id_rows = 0
    ability_by_event: dict[str, str | None] = {}
    conflicting_ability_event_ids: set[str] = set()
    in_grid_ability_missing_count = 0
    player_id_match_count = 0
    player_id_mismatch_count = 0
    row_count = 0
    in_grid_true_count = 0
    in_grid_false_count = 0
    in_grid_other_count = 0
    grid_event_id_missing_count = 0
    grid_event_id_join_count = 0
    occurred_at_equal_count = 0
    occurred_at_mismatch_count = 0
    grid_event_id_unmatched_count = 0
    grid_event_id_match_in_grid_false_count = 0
    quality_counts: Counter[str] = Counter()
    slot_counts: Counter[str] = Counter()
    frame_intervals: list[float] = []

    for raw_row in rows:
        row = _object(raw_row)
        if row is None:
            in_grid_other_count += 1
            row_count += 1
            continue
        row_count += 1
        in_grid = row.get("in_grid")
        if in_grid is True:
            in_grid_true_count += 1
        elif in_grid is False:
            in_grid_false_count += 1
        else:
            in_grid_other_count += 1

        event_id = row.get("grid_event_id")
        if isinstance(event_id, str) and in_grid is True:
            if event_id in in_grid_event_ids:
                duplicate_in_grid_event_id_rows += 1
            in_grid_event_ids.add(event_id)
            ability = row.get("ability")
            ability_text = ability if isinstance(ability, str) and ability else None
            if ability_text is None:
                in_grid_ability_missing_count += 1
            if event_id in ability_by_event and ability_by_event[event_id] != ability_text:
                conflicting_ability_event_ids.add(event_id)
            ability_by_event.setdefault(event_id, ability_text)
            if feed_actor_ids is not None and event_id in feed_actor_ids:
                if row.get("player_id") == feed_actor_ids[event_id]:
                    player_id_match_count += 1
                else:
                    player_id_mismatch_count += 1
        if not isinstance(event_id, str):
            grid_event_id_missing_count += 1
        elif event_id in feed_event_times:
            if in_grid is True:
                grid_event_id_join_count += 1
                supplement_time = row.get("occurred_at")
                if (
                    isinstance(supplement_time, str)
                    and supplement_time == feed_event_times[event_id]
                ):
                    occurred_at_equal_count += 1
                else:
                    occurred_at_mismatch_count += 1
            else:
                grid_event_id_match_in_grid_false_count += 1
        else:
            grid_event_id_unmatched_count += 1

        quality = row.get("quality")
        quality_label = (
            quality if isinstance(quality, str) and quality in _QUALITY_VALUES else "other"
        )
        quality_counts[quality_label] += 1
        slot = row.get("slot")
        slot_label = slot if isinstance(slot, str) and slot in _SLOT_VALUES else "other"
        slot_counts[slot_label] += 1

        before = _object(row.get("frame_before"))
        after = _object(row.get("frame_after"))
        if before is not None and after is not None:
            before_offset = before.get("offset_ms")
            after_offset = after.get("offset_ms")
            if (
                isinstance(before_offset, (int, float))
                and not isinstance(before_offset, bool)
                and isinstance(after_offset, (int, float))
                and not isinstance(after_offset, bool)
            ):
                interval = float(after_offset) - float(before_offset)
                if interval > 0:
                    frame_intervals.append(interval)

    interval_median = median(frame_intervals) if frame_intervals else None
    unique_joined = in_grid_event_ids.intersection(feed_event_times)
    eligible_ids = set(eligible_event_ids) if eligible_event_ids is not None else None
    eligible_joined = (
        len(eligible_ids.intersection(in_grid_event_ids)) if eligible_ids is not None else None
    )
    eligible_tokenized = (
        sum(
            1
            for event_id in eligible_ids
            if ability_by_event.get(event_id) is not None
            and event_id not in conflicting_ability_event_ids
        )
        if eligible_ids is not None
        else None
    )
    return {
        "unique_join": {
            "feed_unique_ability_event_count": len(feed_event_times),
            "supplement_unique_in_grid_event_id_count": len(in_grid_event_ids),
            "duplicate_in_grid_event_id_row_count": duplicate_in_grid_event_id_rows,
            "unique_joined_event_count": len(unique_joined),
            "feed_event_coverage": _ratio(len(unique_joined), len(feed_event_times)),
            "eligible_cast_count": len(eligible_ids) if eligible_ids is not None else None,
            "eligible_cast_joined_count": eligible_joined,
            "eligible_cast_coverage": (
                _ratio(eligible_joined, len(eligible_ids))
                if eligible_ids is not None and eligible_joined is not None
                else None
            ),
            "eligible_cast_with_ability_id_count": eligible_tokenized,
            "in_grid_ability_missing_row_count": in_grid_ability_missing_count,
            "conflicting_ability_event_id_count": len(conflicting_ability_event_ids),
            "player_id_match_count": player_id_match_count,
            "player_id_mismatch_count": player_id_mismatch_count,
        },
        "row_count": row_count,
        "in_grid_true_count": in_grid_true_count,
        "in_grid_false_count": in_grid_false_count,
        "in_grid_other_count": in_grid_other_count,
        "grid_event_id_missing_count": grid_event_id_missing_count,
        "grid_event_id_join_count": grid_event_id_join_count,
        "grid_event_id_unmatched_count": grid_event_id_unmatched_count,
        "grid_event_id_match_in_grid_false_count": grid_event_id_match_in_grid_false_count,
        "grid_event_id_join_rate": (
            round(grid_event_id_join_count / in_grid_true_count, 4) if in_grid_true_count else None
        ),
        "occurred_at_equal_count": occurred_at_equal_count,
        "occurred_at_mismatch_count": occurred_at_mismatch_count,
        "quality_counts": dict(sorted(quality_counts.items())),
        "slot_counts": dict(sorted(slot_counts.items())),
        "frame_interval_ms_median": (
            round(interval_median, 1) if interval_median is not None else None
        ),
        "frame_interval_sample_count": len(frame_intervals),
    }


def audit_game_metadata(rows: Iterable[object], series_id: str) -> dict[str, object]:
    """Count selected-series metadata without returning any IDs or labels."""
    game_ids: set[str] = set()
    map_names: set[str] = set()
    team_ids: set[str] = set()
    session_validity: dict[str, set[bool | None]] = {}
    matching_row_count = 0
    missing_session_row_count = 0

    for raw_row in rows:
        row = _object(raw_row)
        if row is None or row.get("title") != "val" or row.get("series_id") != series_id:
            continue
        matching_row_count += 1

        game_id = row.get("game_id")
        if isinstance(game_id, str) and game_id:
            game_ids.add(game_id)
        map_name = row.get("map")
        if isinstance(map_name, str) and map_name:
            map_names.add(map_name)
        for field in ("team1_id", "team2_id"):
            team_id = row.get(field)
            if isinstance(team_id, str) and team_id:
                team_ids.add(team_id)

        session = row.get("session")
        if not isinstance(session, str) or not session:
            missing_session_row_count += 1
            continue
        raw_valid = row.get("session_valid")
        if raw_valid is True or (isinstance(raw_valid, str) and raw_valid.lower() == "true"):
            valid: bool | None = True
        elif raw_valid is False or (isinstance(raw_valid, str) and raw_valid.lower() == "false"):
            valid = False
        else:
            valid = None
        session_validity.setdefault(session, set()).add(valid)

    valid_session_count = sum(values == {True} for values in session_validity.values())
    invalid_session_count = sum(values == {False} for values in session_validity.values())
    unknown_session_count = len(session_validity) - valid_session_count - invalid_session_count
    return {
        "status": "rows_found" if matching_row_count else "no_rows_for_selected_series",
        "game_row_count": matching_row_count,
        "game_count": len(game_ids),
        "map_count": len(map_names),
        "team_count": len(team_ids),
        "session_count": len(session_validity),
        "valid_session_count": valid_session_count,
        "invalid_session_count": invalid_session_count,
        "unknown_session_count": unknown_session_count,
        "missing_session_row_count": missing_session_row_count,
    }


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


Context = tuple[str, str | None, str]


def summarize_replay(
    replay: FeedReplay, metadata: SeriesMetadata, report: EligibilityReport
) -> tuple[dict[str, object], list[Context]]:
    """Summarize game/round/actor/side resolution and same-team timing without identifiers."""
    games_by_validity: Counter[str] = Counter()
    for session, game_id in replay.game_ids:
        if (session, game_id) in replay.rolled_back_games:
            games_by_validity["rolled_back"] += 1
            continue
        validity = metadata.game_valid.get((str(session), game_id))
        games_by_validity[{True: "valid", False: "invalid", None: "unknown"}[validity]] += 1

    rounds_by_game: defaultdict[tuple[int, str | None], list[int]] = defaultdict(list)
    for index, record in enumerate(replay.rounds):
        rounds_by_game[(record.session, record.game_id)].append(index)
    side_switch_rounds = 0
    games_with_side_switch = 0
    for indexes in rounds_by_game.values():
        switches = sum(
            1
            for before, after in zip(indexes, indexes[1:], strict=False)
            if replay.rounds[before].sides
            and replay.rounds[after].sides
            and replay.rounds[before].sides != replay.rounds[after].sides
        )
        side_switch_rounds += switches
        games_with_side_switch += 1 if switches else 0

    casts_by_round: defaultdict[int, list[tuple[float, str, str]]] = defaultdict(list)
    for cast_item in report.casts:
        casts_by_round[cast_item.round_index].append(
            (cast_item.offset_seconds, cast_item.team_id, cast_item.player_id)
        )
    same_team_distinct: list[float] = []
    same_team_same_player: list[float] = []
    cross_team: list[float] = []
    for items in casts_by_round.values():
        items.sort()
        for (time_a, team_a, _), (time_b, team_b, _) in zip(items, items[1:], strict=False):
            if team_a != team_b:
                cross_team.append(time_b - time_a)
        by_team: defaultdict[str, list[tuple[float, str]]] = defaultdict(list)
        for offset, team_id, player_id in items:
            by_team[team_id].append((offset, player_id))
        for team_items in by_team.values():
            for (time_a, player_a), (time_b, player_b) in zip(
                team_items, team_items[1:], strict=False
            ):
                target = same_team_distinct if player_a != player_b else same_team_same_player
                target.append(time_b - time_a)

    contexts: list[Context] = []
    eligible_rounds = 0
    for index, status in enumerate(report.round_statuses):
        if status != ROUND_ELIGIBLE:
            continue
        eligible_rounds += 1
        record = replay.rounds[index]
        map_name = round_map(record, replay, metadata)
        for team_id, side in record.sides.items():
            contexts.append((team_id, map_name, side))

    phase_counts = Counter(cast_record.phase for cast_record in replay.casts)
    distinct_within_4s = sum(1 for gap in same_team_distinct if gap <= 4.0)
    summary: dict[str, object] = {
        "games": {
            "started_game_count": len(replay.game_ids),
            "by_status": dict(sorted(games_by_validity.items())),
            "games_with_multiple_state_map_names": sum(
                1 for names in replay.game_map_names.values() if len(names) > 1
            ),
            "metadata_games_csv_present": metadata.games_available,
            "metadata_rosters_csv_present": metadata.rosters_available,
        },
        "rounds": {
            "round_count": len(replay.rounds),
            "eligible_round_count": eligible_rounds,
            "status_counts": dict(sorted(Counter(report.round_statuses).items())),
            "rounds_with_side_change_within_round": sum(
                1 for record in replay.rounds if record.side_changes_within_round
            ),
            "round_transitions_with_side_switch": side_switch_rounds,
            "games_with_side_switch": games_with_side_switch,
            "live_start_without_round_count": replay.live_start_without_round_count,
            "round_marker_without_round_count": replay.round_marker_without_round_count,
        },
        "ability_casts": {
            "total": len(replay.casts),
            "phase_counts": dict(sorted(phase_counts.items())),
            "eligible_active_play_count": len(report.casts),
            "exclusion_counts": dict(sorted(report.exclusions.items())),
        },
        "actor_team_resolution": dict(sorted(report.team_resolution.items())),
        "timing_seconds": {
            "same_team_distinct_player_adjacent": quantiles(same_team_distinct),
            "same_team_distinct_player_adjacent_within_4s_share": _ratio(
                distinct_within_4s, len(same_team_distinct)
            ),
            "same_team_same_player_adjacent": quantiles(same_team_same_player),
            "cross_team_adjacent": quantiles(cross_team),
        },
        "integrity": {
            "session_count": replay.session_count,
            "duplicate_event_id_count": replay.duplicate_event_id_count,
            "duplicate_envelope_id_count": replay.duplicate_envelope_id_count,
            "rolled_back_game_count": len(replay.rolled_back_games),
            "rollback_matched_by_type": dict(sorted(replay.rollback_matched.items())),
            "rollback_unmatched_by_type": dict(sorted(replay.rollback_unmatched.items())),
            "rollback_untracked_by_type": dict(sorted(replay.rollback_untracked.items())),
        },
    }
    return summary, contexts


def summarize_comparability(
    series_contexts: Sequence[Sequence[Context]], series_patches: Sequence[set[str]]
) -> dict[str, object]:
    """Count comparable team/map/side coverage across selected series without labels."""
    team_series: defaultdict[str, set[int]] = defaultdict(set)
    pair_series: defaultdict[tuple[str, str], set[int]] = defaultdict(set)
    triple_series: defaultdict[tuple[str, str, str], set[int]] = defaultdict(set)
    pair_rounds: Counter[tuple[str, str]] = Counter()
    contexts_without_map = 0
    for index, contexts in enumerate(series_contexts):
        for team_id, map_name, side in contexts:
            team_series[team_id].add(index)
            if map_name is None:
                contexts_without_map += 1
                continue
            pair_series[(team_id, map_name)].add(index)
            triple_series[(team_id, map_name, side)].add(index)
            pair_rounds[(team_id, map_name)] += 1
    multi_pairs = [pair for pair, members in pair_series.items() if len(members) >= 2]
    patches = set().union(*series_patches) if series_patches else set()
    return {
        "series_with_eligible_rounds": sum(1 for contexts in series_contexts if contexts),
        "teams_in_multiple_series": sum(1 for members in team_series.values() if len(members) > 1),
        "team_map_pairs_in_multiple_series": len(multi_pairs),
        "team_map_side_triples_in_multiple_series": sum(
            1 for members in triple_series.values() if len(members) > 1
        ),
        "max_series_for_one_team_map_pair": max(
            (len(members) for members in pair_series.values()), default=0
        ),
        "eligible_team_rounds_in_multi_series_team_map_pairs": sum(
            pair_rounds[pair] for pair in multi_pairs
        ),
        "eligible_team_round_contexts_without_map": contexts_without_map,
        "distinct_map_count": len({pair[1] for pair in pair_series}),
        "distinct_patch_count": len(patches),
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Audit selected, locally authorized GRID VALORANT feeds using aggregate output only."
        )
    )
    parser.add_argument(
        "--series",
        action="append",
        required=True,
        metavar="ID",
        help=(
            "series ID selected by the owner from the local VALORANT index; "
            "repeat for up to five series"
        ),
    )
    parser.add_argument(
        "--data-dir",
        default=os.environ.get("STL_DATA_DIR"),
        help=(
            "external GRID starter directory (defaults to STL_DATA_DIR or sibling starter clone)"
        ),
    )
    parser.add_argument(
        "--confirm-authorized",
        action="store_true",
        help=(
            "attest that you are an eligible participant with current authorization to audit data"
        ),
    )
    return parser


def _run(series_ids: Sequence[str], data_dir: str | None, authorized: bool) -> dict[str, object]:
    validate_selection(series_ids, authorized)
    data_root = resolve_data_root(data_dir)

    series_results: list[dict[str, object]] = []
    series_contexts: list[list[Context]] = []
    series_patches: list[set[str]] = []
    for ordinal, series_id in enumerate(series_ids, start=1):
        builder = FeedReplayBuilder()
        feed_result, feed_event_times = _audit_feed(
            jsonl_zst_records(feed_path(data_root, series_id)), builder
        )
        replay = builder.finish()
        metadata = load_series_metadata_from_root(data_root, series_id)
        report = eligible_casts(replay, metadata)
        replay_result, contexts = summarize_replay(replay, metadata, report)
        series_contexts.append(contexts)
        series_patches.append(set(metadata.game_patch.values()))

        feed_actor_ids = {
            cast_record.event_id: cast_record.actor_id
            for cast_record in replay.casts
            if cast_record.event_id is not None and cast_record.actor_id is not None
        }
        supplement_file = supplement_path(data_root, series_id)
        if supplement_file is not None:
            supplement_result = audit_supplement(
                jsonl_zst_records(supplement_file),
                feed_event_times,
                eligible_event_ids=[item.event_id for item in report.casts],
                feed_actor_ids=feed_actor_ids,
            )
        else:
            supplement_result = {"status": "not_present"}
        games_metadata_path = data_root / "meta" / "games.csv"
        if games_metadata_path.is_file():
            metadata_result = audit_game_metadata(csv_records(games_metadata_path), series_id)
        else:
            metadata_result = {"status": "not_present"}
        series_results.append(
            {
                "selection_ordinal": ordinal,
                "feed": feed_result,
                "replay": replay_result,
                "games_metadata": metadata_result,
                "supplement": supplement_result,
            }
        )

    return {
        "audit": "S01B local aggregate GRID audit",
        "authorization": "owner_attested_for_this_local_run",
        "series_count": len(series_results),
        "series": series_results,
        "comparability": summarize_comparability(series_contexts, series_patches),
        "sharing_notice": (
            "No series IDs, names, event IDs, player IDs, or payload values are emitted. "
            "Review aggregate output against current license and AI privacy terms before sharing."
        ),
    }


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = _run(args.series, args.data_dir, args.confirm_authorized)
    except Exception:
        print(
            "Audit stopped. Confirm authorization and external input files; "
            "no paths or input content were printed.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
