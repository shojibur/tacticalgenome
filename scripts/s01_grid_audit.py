"""Owner-run, aggregate-only checks for a locally authorized GRID sample."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from statistics import median
from typing import IO, cast

JsonObject = Mapping[str, object]
_SERIES_ID = re.compile(r"[0-9]+\Z")
_MAX_SERIES_PER_RUN = 5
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


def _object(value: object) -> JsonObject | None:
    if isinstance(value, Mapping):
        return cast(JsonObject, value)
    return None


def _sequence(value: object) -> Sequence[object] | None:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return value
    return None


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


def _timestamp(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _actor_id(event: JsonObject) -> str | None:
    actor = _object(event.get("actor"))
    if actor is None:
        return None
    for candidate in (actor.get("id"), _object(actor.get("state"))):
        if isinstance(candidate, str):
            return candidate
        if isinstance(candidate, Mapping):
            nested_id = candidate.get("id")
            if isinstance(nested_id, str):
                return nested_id
    return None


def _round_boundary(event_type: str) -> str | None:
    if event_type in _ROUND_START_EVENT_TYPES:
        return "round_start"
    if event_type in _ROUND_LIVE_START_EVENT_TYPES:
        return "live_start"
    if event_type in _ROUND_END_EVENT_TYPES:
        return "end"
    return None


def _quantile(values: Sequence[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(probability * len(ordered)) - 1)
    return round(ordered[index], 3)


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
) -> tuple[dict[str, object], dict[str, str]]:
    event_type_counts: Counter[str] = Counter()
    envelope_key_paths: set[str] = set()
    series_state_key_paths: set[str] = set()
    ability_event_key_paths: set[str] = set()
    round_event_key_paths: set[str] = set()
    ability_event_times: dict[str, str] = {}
    inter_actor_gaps: list[float] = []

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
    previous_ability: tuple[str, datetime] | None = None

    for raw_envelope in envelopes:
        envelope_count += 1
        envelope = _object(raw_envelope)
        if envelope is None:
            malformed_envelope_count += 1
            continue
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
            previous_ability = None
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
                actor_id = _actor_id(event)
                if round_active:
                    ability_events_after_freeze_end_marker += 1
                    if (
                        actor_id is not None
                        and current_timestamp is not None
                        and previous_ability is not None
                        and actor_id != previous_ability[0]
                    ):
                        gap = (current_timestamp - previous_ability[1]).total_seconds()
                        if gap >= 0:
                            inter_actor_gaps.append(gap)
                if actor_id is not None and current_timestamp is not None and round_active:
                    previous_ability = (actor_id, current_timestamp)
                elif round_active:
                    previous_ability = None

            boundary = _round_boundary(current_type)
            if "round" in parts:
                round_event_count += 1
                round_event_key_paths.update(_collect_key_paths(event))
            if boundary == "round_start":
                round_start_marker_event_count += 1
                round_active = False
                previous_ability = None
            elif boundary == "live_start":
                round_live_start_marker_event_count += 1
                round_active = True
                previous_ability = None
            elif boundary == "end":
                round_end_marker_event_count += 1
                round_active = False
                previous_ability = None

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
        "inter_actor_gap_seconds": {
            "count": len(inter_actor_gaps),
            "p50": median(inter_actor_gaps) if inter_actor_gaps else None,
            "p90": _quantile(inter_actor_gaps, 0.9),
        },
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
    rows: Iterator[object] | Sequence[object], feed_event_times: Mapping[str, str]
) -> dict[str, object]:
    """Summarize supplement joins, timestamps, quality, slot, and frame intervals."""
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
    return {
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


def ensure_data_root_is_external(data_root: Path, repository_root: Path) -> Path:
    """Resolve the data root and reject any location inside the project repository."""
    resolved_root = data_root.expanduser().resolve()
    resolved_repository = repository_root.expanduser().resolve()
    if resolved_root == resolved_repository or resolved_repository in resolved_root.parents:
        raise ValueError("GRID data must be outside the project repository")
    return resolved_root


@contextmanager
def open_jsonl_zst(path: Path) -> Iterator[IO[str]]:
    """Open a zstd JSONL input; dependency is loaded only for the owner-run command."""
    try:
        zstandard = import_module("zstandard")
    except ImportError as error:
        raise RuntimeError("install the optional analytics extra to read zstd files") from error
    open_compressed = cast(Callable[..., IO[str]], zstandard.open)
    with open_compressed(path, mode="rt", encoding="utf-8") as stream:
        yield stream


def _records(path: Path) -> Iterator[object]:
    with open_jsonl_zst(path) as stream:
        for line in stream:
            yield json.loads(line)


def _csv_records(path: Path) -> Iterator[object]:
    with path.open(newline="", encoding="utf-8") as stream:
        yield from csv.DictReader(stream)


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
    if not authorized:
        raise ValueError("explicit authorization confirmation is required")
    if not series_ids or len(series_ids) > _MAX_SERIES_PER_RUN:
        raise ValueError("select between one and five VALORANT series for a small local audit")
    if len(set(series_ids)) != len(series_ids) or any(
        _SERIES_ID.fullmatch(value) is None for value in series_ids
    ):
        raise ValueError("series selections must be unique numeric IDs")

    repository_root = Path(__file__).resolve().parents[1]
    requested_root = (
        Path(data_dir) if data_dir else repository_root.parent / "stl-hackathon-2026-grid-starter"
    )
    if not requested_root.is_absolute():
        requested_root = repository_root / requested_root
    data_root = ensure_data_root_is_external(requested_root, repository_root)
    if not data_root.is_dir():
        raise ValueError("the selected external GRID data directory is unavailable")

    series_results: list[dict[str, object]] = []
    for ordinal, series_id in enumerate(series_ids, start=1):
        feed_path = data_root / "val" / f"events_{series_id}_grid.jsonl.zst"
        if not feed_path.is_file():
            raise ValueError("a selected VALORANT feed is unavailable")
        feed_result, feed_event_times = _audit_feed(_records(feed_path))

        supplement_path = data_root / "val-ability-supplements" / f"{series_id}.jsonl.zst"
        if supplement_path.is_file():
            supplement_result = audit_supplement(_records(supplement_path), feed_event_times)
        else:
            supplement_result = {"status": "not_present"}
        games_metadata_path = data_root / "meta" / "games.csv"
        if games_metadata_path.is_file():
            metadata_result = audit_game_metadata(_csv_records(games_metadata_path), series_id)
        else:
            metadata_result = {"status": "not_present"}
        series_results.append(
            {
                "selection_ordinal": ordinal,
                "feed": feed_result,
                "games_metadata": metadata_result,
                "supplement": supplement_result,
            }
        )

    return {
        "audit": "S01 local aggregate GRID audit",
        "authorization": "owner_attested_for_this_local_run",
        "series_count": len(series_results),
        "series": series_results,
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
