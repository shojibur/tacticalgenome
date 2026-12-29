"""Local-only, multi-resolution S01C feasibility analysis over eligible GRID casts.

This exploratory probe is not a production discovery engine. It reports temporal recurrence only;
recurrence does not establish intentional coordination, causation, or tactical value.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from itertools import combinations
from statistics import mean, pstdev

from scripts.s01_genome_probe import (
    PatternSupport,
    StreamEvent,
    TeamRoundStream,
    build_streams,
    circular_shift,
)
from scripts.s01_grid_replay import (
    FeedReplay,
    SeriesMetadata,
    eligible_casts,
    feed_path,
    jsonl_zst_records,
    load_series_metadata_from_root,
    replay_feed,
    resolve_data_root,
    round_map,
    supplement_path,
    supplement_token_views,
    validate_selection,
)

Pattern = tuple[tuple[str, ...], ...]
SupportMatrix = list[dict[Pattern, PatternSupport]]

WINDOWS_SECONDS = (4.0, 8.0, 12.0, 15.0, 20.0)
GAPS_SECONDS = (2.0, 4.0, 8.0)
SUPPORT_ROUNDS = (3, 5, 10)
METHODS = ("exact_ordered", "timing_tolerant", "non_contiguous", "partial_order")
TOKEN_VIEWS = ("ability", "slot")
_METHOD_RANK = {method: index for index, method in enumerate(METHODS)}
_TOKEN_VIEW_RANK = {view: index for index, view in enumerate(TOKEN_VIEWS)}
_MAX_EVENTS = 4
_MAX_WINDOW = max(WINDOWS_SECONDS)
_MAX_GAP = max(GAPS_SECONDS)
_TIME_EPSILON = 1e-6
_ORDER_TOLERANCE_SECONDS = 1.0


def _int_value(value: object, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _float_value(value: object, default: float = 0.0) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return default


def config_bit(window_seconds: float, max_gap_seconds: float) -> int:
    """Return the bit assigned to one tested temporal configuration."""
    try:
        window_index = WINDOWS_SECONDS.index(window_seconds)
        gap_index = GAPS_SECONDS.index(max_gap_seconds)
    except ValueError as error:
        raise ValueError("unsupported window or adjacent-gap configuration") from error
    return 1 << (window_index * len(GAPS_SECONDS) + gap_index)


def _config_index(window_seconds: float, max_gap_seconds: float) -> int:
    return config_bit(window_seconds, max_gap_seconds).bit_length() - 1


def _canonical_pattern(events: Sequence[StreamEvent], tolerance_seconds: float) -> Pattern:
    groups: list[list[str]] = []
    group_start: float | None = None
    for event in events:
        if (
            group_start is None
            or event.offset_seconds - group_start > tolerance_seconds + _TIME_EPSILON
        ):
            groups.append([event.token])
            group_start = event.offset_seconds
        else:
            groups[-1].append(event.token)
    return tuple(tuple(sorted(group)) for group in groups)


def _index_combinations(
    ordered: Sequence[StreamEvent], start: int, stop: int, size: int, contiguous: bool
) -> Sequence[tuple[int, ...]]:
    if contiguous:
        end = start + size
        return [tuple(range(start, end))] if end <= stop else []
    return [(start, *rest) for rest in combinations(range(start + 1, stop), size - 1)]


def enumerate_pattern_masks(
    events: Sequence[StreamEvent], method: str
) -> tuple[dict[Pattern, int], list[int], list[int]]:
    """Enumerate 2–4-player event combinations once and retain each matching config as a bit.

    ``exact_ordered`` and ``timing_tolerant`` use contiguous observations. The latter treats
    events within one second of each other as an unordered timing group. ``non_contiguous`` and
    ``partial_order`` enumerate ordered subsequences, with the latter using those same unordered
    timing groups. Simultaneous events are unordered in all four methods.
    """
    if method not in METHODS:
        raise ValueError("unsupported sequence method")
    ordered = sorted(events, key=lambda event: (event.offset_seconds, event.token, event.player_id))
    contiguous = method in {"exact_ordered", "timing_tolerant"}
    tolerance = _ORDER_TOLERANCE_SECONDS if method in {"timing_tolerant", "partial_order"} else 0.0
    masks: dict[Pattern, int] = {}
    temporally_eligible_counts = [0] * (len(WINDOWS_SECONDS) * len(GAPS_SECONDS))
    cross_player_counts = [0] * (len(WINDOWS_SECONDS) * len(GAPS_SECONDS))

    for start in range(len(ordered)):
        stop = start + 1
        while (
            stop < len(ordered)
            and ordered[stop].offset_seconds - ordered[start].offset_seconds
            <= _MAX_WINDOW + _TIME_EPSILON
        ):
            stop += 1
        available = stop - start
        for size in range(2, min(_MAX_EVENTS, available) + 1):
            for indexes in _index_combinations(ordered, start, stop, size, contiguous):
                chosen = tuple(ordered[index] for index in indexes)
                span = chosen[-1].offset_seconds - chosen[0].offset_seconds
                if span > _MAX_WINDOW + _TIME_EPSILON:
                    continue
                gaps = [
                    after.offset_seconds - before.offset_seconds
                    for before, after in zip(chosen, chosen[1:], strict=False)
                ]
                if any(gap > _MAX_GAP + _TIME_EPSILON for gap in gaps):
                    continue

                mask = 0
                for window_index, window in enumerate(WINDOWS_SECONDS):
                    if span > window + _TIME_EPSILON:
                        continue
                    for gap_index, gap_limit in enumerate(GAPS_SECONDS):
                        if all(gap <= gap_limit + _TIME_EPSILON for gap in gaps):
                            mask |= 1 << (window_index * len(GAPS_SECONDS) + gap_index)
                if not mask:
                    continue
                for config_index in range(len(temporally_eligible_counts)):
                    if mask & (1 << config_index):
                        temporally_eligible_counts[config_index] += 1
                if len({event.player_id for event in chosen}) < 2:
                    continue
                for config_index in range(len(cross_player_counts)):
                    if mask & (1 << config_index):
                        cross_player_counts[config_index] += 1
                pattern = _canonical_pattern(chosen, tolerance)
                masks[pattern] = masks.get(pattern, 0) | mask

    return masks, temporally_eligible_counts, cross_player_counts


def discover_matrix(
    streams: Sequence[TeamRoundStream], method: str
) -> tuple[SupportMatrix, list[int], list[int]]:
    """Build support maps for all 15 window/gap configurations in one enumeration pass."""
    matrix: SupportMatrix = [{} for _ in range(len(WINDOWS_SECONDS) * len(GAPS_SECONDS))]
    temporal_counts = [0] * len(matrix)
    cross_player_counts = [0] * len(matrix)
    for stream in streams:
        pattern_masks, stream_temporal_counts, stream_cross_player_counts = enumerate_pattern_masks(
            stream.events, method
        )
        temporal_counts = [
            total + current
            for total, current in zip(temporal_counts, stream_temporal_counts, strict=True)
        ]
        cross_player_counts = [
            total + current
            for total, current in zip(cross_player_counts, stream_cross_player_counts, strict=True)
        ]
        for pattern, mask in pattern_masks.items():
            for config_index in range(len(matrix)):
                if not mask & (1 << config_index):
                    continue
                entry = matrix[config_index].setdefault(pattern, PatternSupport())
                entry.rounds.add(stream.round_key)
                entry.series.add(stream.series_key)
                entry.team_rounds[stream.team_key].add(stream.round_key)
                entry.team_series[stream.team_key].add(stream.series_key)
                if stream.context_key is not None:
                    entry.context_rounds[stream.context_key].add(stream.round_key)
                    entry.context_series[stream.context_key].add(stream.series_key)
    return matrix, temporal_counts, cross_player_counts


def _team_specific_candidate_count(
    support: Mapping[Pattern, PatternSupport], min_rounds: int
) -> int:
    return sum(
        1
        for entry in support.values()
        if any(
            len(entry.team_rounds[team]) >= min_rounds and len(entry.team_series[team]) >= 2
            for team in entry.team_rounds
        )
    )


def _context_specific_candidate_count(
    support: Mapping[Pattern, PatternSupport], min_rounds: int
) -> int:
    return sum(
        1
        for entry in support.values()
        if any(
            len(entry.context_rounds[context]) >= min_rounds
            and len(entry.context_series[context]) >= 2
            for context in entry.context_rounds
        )
    )


def _funnel_from_support(
    support: Mapping[Pattern, PatternSupport],
    temporal_combinations: int,
    cross_player_combinations: int,
    min_rounds: int,
) -> dict[str, int]:
    at_round_support = sum(1 for entry in support.values() if len(entry.rounds) >= min_rounds)
    at_round_and_series = sum(
        1
        for entry in support.values()
        if len(entry.rounds) >= min_rounds and len(entry.series) >= 2
    )
    return {
        "temporally_eligible_combinations": temporal_combinations,
        "distinct_player_combinations": cross_player_combinations,
        "distinct_patterns": len(support),
        "patterns_at_round_support": at_round_support,
        "patterns_at_round_support_and_two_series": at_round_and_series,
        "team_specific_candidate_count": _team_specific_candidate_count(support, min_rounds),
        "team_map_side_candidate_count": _context_specific_candidate_count(support, min_rounds),
    }


def candidate_funnel(
    streams: Sequence[TeamRoundStream],
    method: str,
    window_seconds: float,
    max_gap_seconds: float,
    min_rounds: int,
) -> dict[str, int]:
    matrix, temporal_counts, cross_player_counts = discover_matrix(streams, method)
    config_index = _config_index(window_seconds, max_gap_seconds)
    return _funnel_from_support(
        matrix[config_index],
        temporal_counts[config_index],
        cross_player_counts[config_index],
        min_rounds,
    )


def series_funnel(
    feed_cast_count: int,
    exclusions: Mapping[str, int],
    eligible_cast_count: int,
    ability_tokenized_cast_count: int,
    slot_tokenized_cast_count: int,
    ability_streams: Sequence[TeamRoundStream],
    slot_streams: Sequence[TeamRoundStream],
    stream_sides: Sequence[str] = (),
) -> dict[str, object]:
    """Return per-series stage counts with no event, player, team, or ability identifiers."""

    def stream_counts(streams: Sequence[TeamRoundStream]) -> dict[str, int]:
        return {
            "team_round_stream_count": len(streams),
            "stream_event_count": sum(len(stream.events) for stream in streams),
            "streams_with_two_or_more_players": sum(
                1 for stream in streams if len({event.player_id for event in stream.events}) >= 2
            ),
            "streams_with_two_or_more_events": sum(
                1 for stream in streams if len(stream.events) >= 2
            ),
            "distinct_team_count": len({stream.team_key for stream in streams}),
            "distinct_team_map_side_context_count": len(
                {stream.context_key for stream in streams if stream.context_key is not None}
            ),
        }

    return {
        "feed_cast_count": feed_cast_count,
        "excluded_by_reason": dict(sorted(exclusions.items())),
        "eligible_active_cast_count": eligible_cast_count,
        "ability_tokenized_cast_count": ability_tokenized_cast_count,
        "ability_untokenized_cast_count": max(
            0, eligible_cast_count - ability_tokenized_cast_count
        ),
        "slot_tokenized_cast_count": slot_tokenized_cast_count,
        "slot_untokenized_cast_count": max(0, eligible_cast_count - slot_tokenized_cast_count),
        "ability_streams": stream_counts(ability_streams),
        "slot_streams": stream_counts(slot_streams),
        "stream_count_by_side": dict(sorted(Counter(stream_sides).items())),
        "distinct_team_side_group_count": len(
            {
                (stream.team_key, side)
                for stream, side in zip(ability_streams, stream_sides, strict=False)
            }
        ),
    }


def split_streams_by_series(
    streams: Sequence[TeamRoundStream], series_order: Sequence[str]
) -> tuple[list[TeamRoundStream], list[TeamRoundStream], dict[str, object]]:
    """Hold out the newest selected series (two when five were selected)."""
    count = len(series_order)
    held_out_count = 2 if count >= 5 else 1 if count >= 3 else 0
    held_out_series = set(series_order[:held_out_count])
    training = [stream for stream in streams if stream.series_key not in held_out_series]
    held_out = [stream for stream in streams if stream.series_key in held_out_series]
    summary: dict[str, object] = {
        "selected_series_count": count,
        "training_series_count": count - held_out_count,
        "held_out_series_count": held_out_count,
        "series_with_training_streams": len({stream.series_key for stream in training}),
        "series_with_held_out_streams": len({stream.series_key for stream in held_out}),
        "training_stream_count": len(training),
        "held_out_stream_count": len(held_out),
        "practical_split": held_out_count > 0 and bool(training) and bool(held_out),
    }
    return training, held_out, summary


def holm_adjust(p_values: Sequence[float | None]) -> list[float | None]:
    """Apply Holm step-down correction across all finite exploratory tests."""
    valid = [
        (index, min(1.0, max(0.0, value)))
        for index, value in enumerate(p_values)
        if value is not None
    ]
    valid.sort(key=lambda item: item[1])
    adjusted: list[float | None] = [None] * len(p_values)
    running_max = 0.0
    count = len(valid)
    for rank, (original_index, value) in enumerate(valid):
        running_max = max(running_max, value * (count - rank))
        adjusted[original_index] = round(min(1.0, running_max), 8)
    return adjusted


def choose_exploratory_configuration(
    rows: Sequence[Mapping[str, object]],
) -> dict[str, object] | None:
    """Select by exploration-only excess, preferring support 5 and then support 3."""
    for support_target in (5, 3):
        eligible = [
            row
            for row in rows
            if row.get("min_rounds") == support_target
            and _int_value(row.get("team_map_side_candidate_count")) > 0
            and isinstance(row.get("standardized_excess"), (int, float))
        ]
        if not eligible:
            continue

        def rank(row: Mapping[str, object]) -> tuple[float, int, int, float, float]:
            method = str(row.get("method", ""))
            view = str(row.get("token_view", ""))
            return (
                -_float_value(row.get("standardized_excess")),
                _METHOD_RANK.get(method, len(METHODS)),
                _TOKEN_VIEW_RANK.get(view, len(TOKEN_VIEWS)),
                _float_value(row.get("window_seconds"), _MAX_WINDOW),
                _float_value(row.get("max_gap_seconds"), _MAX_GAP),
            )

        selected = min(eligible, key=rank)
        return {
            "method": selected.get("method"),
            "token_view": selected.get("token_view"),
            "window_seconds": selected.get("window_seconds"),
            "max_gap_seconds": selected.get("max_gap_seconds"),
            "min_rounds": selected.get("min_rounds"),
            "team_specific_candidate_count": selected.get("team_specific_candidate_count"),
            "team_map_side_candidate_count": selected.get("team_map_side_candidate_count"),
            "standardized_excess": selected.get("standardized_excess"),
            "holm_adjusted_p": selected.get("holm_adjusted_p"),
            "selection_support_rounds": support_target,
            "selection_source": "exploration_split_only",
        }
    return None


def _context_candidate_keys(
    support: Mapping[Pattern, PatternSupport], min_rounds: int, min_series: int = 2
) -> set[tuple[Pattern, str]]:
    return {
        (pattern, context)
        for pattern, entry in support.items()
        for context in entry.context_rounds
        if len(entry.context_rounds[context]) >= min_rounds
        and len(entry.context_series[context]) >= min_series
    }


def held_out_evaluation(
    training_streams: Sequence[TeamRoundStream],
    held_out_streams: Sequence[TeamRoundStream],
    method: str,
    token_view: str,
    window_seconds: float,
    max_gap_seconds: float,
    min_rounds: int,
    runs: int,
    seed: int,
) -> dict[str, object]:
    """Test one exploration-selected configuration against shifted held-out rounds."""
    if runs < 0 or runs > 200:
        raise ValueError("held-out null runs must be between 0 and 200")
    config_index = _config_index(window_seconds, max_gap_seconds)
    training_matrix, _, _ = discover_matrix(training_streams, method)
    candidates = _context_candidate_keys(training_matrix[config_index], min_rounds)
    if not candidates:
        reason = "no team/map/side-specific candidate met training support and series requirements"
    elif not held_out_streams:
        reason = "no eligible held-out team-round streams"
    elif runs == 0:
        reason = "held-out null simulations were disabled"
    else:
        reason = ""
    if reason:
        return {
            "practical": False,
            "reason": reason,
            "token_view": token_view,
            "training_candidate_count": len(candidates),
            "held_out_stream_count": len(held_out_streams),
            "null_runs": runs,
        }

    held_matrix, _, _ = discover_matrix(held_out_streams, method)
    observed_support = held_matrix[config_index]
    observed_keys = _context_candidate_keys(observed_support, 1, min_series=1)
    replicated = len(candidates & observed_keys)
    observed_round_support = sum(
        len(observed_support[pattern].context_rounds[context])
        for pattern, context in candidates & observed_keys
    )
    generator = random.Random(seed)
    null_counts: list[int] = []
    for _ in range(runs):
        shifted = [circular_shift(stream, generator) for stream in held_out_streams]
        shifted_matrix, _, _ = discover_matrix(shifted, method)
        shifted_support = shifted_matrix[config_index]
        shifted_keys = _context_candidate_keys(shifted_support, 1, min_series=1)
        null_counts.append(
            sum(
                len(shifted_support[pattern].context_rounds[context])
                for pattern, context in candidates & shifted_keys
            )
        )
    p_value = (1 + sum(value >= observed_round_support for value in null_counts)) / (1 + runs)
    return {
        "practical": True,
        "token_view": token_view,
        "method": method,
        "window_seconds": window_seconds,
        "max_gap_seconds": max_gap_seconds,
        "min_rounds": min_rounds,
        "training_candidate_count": len(candidates),
        "held_out_stream_count": len(held_out_streams),
        "replicated_candidate_count": replicated,
        "replicated_candidate_round_count": observed_round_support,
        "replication_rate": round(replicated / len(candidates), 4),
        "null_runs": runs,
        "held_out_null_candidate_round_count_mean": round(mean(null_counts), 4),
        "held_out_null_candidate_round_count_max": max(null_counts, default=0),
        "held_out_null_empirical_p": round(p_value, 4),
        "minimum_attainable_empirical_p": round(1 / (runs + 1), 4),
    }


def _funnel_matrix_rows(
    matrix: SupportMatrix,
    temporal_counts: Sequence[int],
    cross_player_counts: Sequence[int],
    token_view: str,
    method: str,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for window_index, window in enumerate(WINDOWS_SECONDS):
        for gap_index, gap in enumerate(GAPS_SECONDS):
            config_index = window_index * len(GAPS_SECONDS) + gap_index
            for min_rounds in SUPPORT_ROUNDS:
                funnel = _funnel_from_support(
                    matrix[config_index],
                    temporal_counts[config_index],
                    cross_player_counts[config_index],
                    min_rounds,
                )
                rows.append(
                    {
                        "token_view": token_view,
                        "method": method,
                        "window_seconds": window,
                        "max_gap_seconds": gap,
                        "min_rounds": min_rounds,
                        **funnel,
                    }
                )
    return rows


def run_adaptive(
    streams_by_view: Mapping[str, Sequence[TeamRoundStream]],
    series_order: Sequence[str],
    diagnostics: Mapping[str, object],
    null_runs: int = 20,
    held_out_null_runs: int = 100,
    seed: int = 20260112,
) -> tuple[dict[str, object], list[dict[str, object]]]:
    """Compare all exploratory configurations, adjust multiplicity, then test one holdout choice."""
    if null_runs < 0 or null_runs > 200:
        raise ValueError("adaptive null runs must be between 0 and 200")
    if held_out_null_runs < 0 or held_out_null_runs > 200:
        raise ValueError("held-out null runs must be between 0 and 200")

    split_by_view = {
        view: split_streams_by_series(streams_by_view.get(view, ()), series_order)
        for view in TOKEN_VIEWS
    }
    rows: list[dict[str, object]] = []
    exploration_matrices: dict[tuple[str, str], SupportMatrix] = {}
    null_distributions: dict[tuple[str, str, int, int], list[int]] = defaultdict(list)

    for view in TOKEN_VIEWS:
        training = split_by_view[view][0]
        for method in METHODS:
            matrix, temporal_counts, cross_player_counts = discover_matrix(training, method)
            key = (view, method)
            exploration_matrices[key] = matrix
            for row in _funnel_matrix_rows(
                matrix, temporal_counts, cross_player_counts, view, method
            ):
                rows.append(row)

    generator = random.Random(seed)
    for _ in range(null_runs):
        shifted_by_view = {
            view: [circular_shift(stream, generator) for stream in split_by_view[view][0]]
            for view in TOKEN_VIEWS
        }
        for view in TOKEN_VIEWS:
            for method in METHODS:
                matrix, _, _ = discover_matrix(shifted_by_view[view], method)
                for config_index, support in enumerate(matrix):
                    for min_rounds in SUPPORT_ROUNDS:
                        test_key = (view, method, config_index, min_rounds)
                        null_distributions[test_key].append(
                            _context_specific_candidate_count(support, min_rounds)
                        )

    p_values: list[float | None] = []
    for row in rows:
        view = str(row["token_view"])
        method = str(row["method"])
        config_index = _config_index(
            _float_value(row.get("window_seconds")),
            _float_value(row.get("max_gap_seconds")),
        )
        min_rounds = _int_value(row.get("min_rounds"))
        test_key = (view, method, config_index, min_rounds)
        null_counts = null_distributions.get(test_key, [])
        observed = _int_value(row.get("team_map_side_candidate_count"))
        degenerate = bool(null_runs and observed == 0 and null_counts and max(null_counts) == 0)
        null_mean = round(mean(null_counts), 4) if null_counts else None
        null_max = max(null_counts) if null_counts else None
        p_value = (
            None
            if not null_counts or degenerate
            else round(
                (1 + sum(count >= observed for count in null_counts)) / (1 + len(null_counts)),
                8,
            )
        )
        standard_deviation = pstdev(null_counts) if len(null_counts) > 1 else 0.0
        excess = (
            float(observed)
            if null_mean is None
            else (observed - null_mean) / (standard_deviation if standard_deviation > 0 else 1.0)
        )
        row["null_candidate_count_mean"] = null_mean
        row["null_candidate_count_max"] = null_max
        row["empirical_p"] = p_value
        row["null_degenerate"] = degenerate
        row["standardized_excess"] = round(excess, 4)
        p_values.append(p_value)

    adjusted = holm_adjust(p_values)
    for row, adjusted_p in zip(rows, adjusted, strict=True):
        row["holm_adjusted_p"] = adjusted_p

    selected = choose_exploratory_configuration(rows)
    held_out_result: dict[str, object]
    selected_patterns: list[dict[str, object]] = []
    if selected is None:
        held_out_result = {
            "practical": False,
            "reason": (
                "no exploration configuration met the 5-round or fallback 3-round "
                "candidate threshold"
            ),
        }
    else:
        view = str(selected["token_view"])
        method = str(selected["method"])
        training, held_out, _ = split_by_view[view]
        held_out_result = held_out_evaluation(
            training,
            held_out,
            method,
            view,
            _float_value(selected.get("window_seconds")),
            _float_value(selected.get("max_gap_seconds")),
            _int_value(selected.get("min_rounds")),
            held_out_null_runs,
            seed + 1,
        )
        matrix = exploration_matrices[(view, method)]
        config_index = _config_index(
            _float_value(selected.get("window_seconds")),
            _float_value(selected.get("max_gap_seconds")),
        )
        support = matrix[config_index]
        for pattern, context in sorted(
            _context_candidate_keys(support, _int_value(selected.get("min_rounds"))),
            key=lambda item: (item[1], item[0]),
        ):
            entry = support[pattern]
            selected_patterns.append(
                {
                    "pattern": [list(group) for group in pattern],
                    "context_key": context,
                    "round_support": len(entry.context_rounds[context]),
                    "series_support": len(entry.context_series[context]),
                }
            )

    null_degenerate_count = sum(1 for row in rows if row["null_degenerate"] is True)
    held_out_p = held_out_result.get("held_out_null_empirical_p")
    contextual_stream_series = diagnostics.get("series_with_contextual_streams", 0)
    if (
        not isinstance(contextual_stream_series, int)
        or contextual_stream_series == 0
        or null_runs == 0
    ):
        recommendation = "NOT EVALUABLE"
    elif selected is None:
        recommendation = "NO SIGNAL"
    elif (
        held_out_result.get("practical") is True
        and _int_value(held_out_result.get("replicated_candidate_count")) > 0
        and isinstance(held_out_p, (int, float))
        and held_out_p <= 0.05
    ):
        recommendation = "SIGNAL"
    elif held_out_result.get("practical") is False:
        recommendation = "NOT EVALUABLE"
    else:
        recommendation = "NO SIGNAL"

    summary: dict[str, object] = {
        "probe": "S01C adaptive local feasibility analysis",
        "diagnostic_funnel": dict(diagnostics),
        "parameters": {
            "methods": list(METHODS),
            "token_views": list(TOKEN_VIEWS),
            "windows_seconds": list(WINDOWS_SECONDS),
            "adjacent_gaps_seconds": list(GAPS_SECONDS),
            "support_rounds": list(SUPPORT_ROUNDS),
            "events_per_pattern": [2, _MAX_EVENTS],
            "minimum_distinct_players": 2,
            "timing_group_tolerance_seconds": _ORDER_TOLERANCE_SECONDS,
            "same_team_same_round_active_play_valid_session": True,
            "null_runs": null_runs,
            "held_out_null_runs": held_out_null_runs,
            "random_seed": seed,
            "multiple_testing": (
                "Holm step-down across non-degenerate exploration tests; held-out validation "
                "tests only the single exploration-selected configuration"
            ),
        },
        "configuration_test_count": len(rows),
        "non_degenerate_test_count": sum(1 for value in p_values if value is not None),
        "null_degenerate_test_count": null_degenerate_count,
        "minimum_attainable_empirical_p": round(1 / (null_runs + 1), 4) if null_runs else None,
        "exploration_results": rows,
        "selected_configuration": selected,
        "held_out_validation": held_out_result,
        "recommendation": recommendation,
        "interpretation_notice": (
            "This is exploratory temporal co-occurrence, not evidence of intentional coordination, "
            "causation, or tactical value. A single exploration-selected configuration is "
            "evaluated "
            "on held-out series to separate selection from validation."
        ),
    }
    detail: list[dict[str, object]] = [
        {
            "notice": "LOCAL ONLY: derived GRID tokens and team keys; never commit or share.",
            "selected_configuration": selected,
            "exploration_candidate_patterns": selected_patterns,
        }
    ]
    return summary, detail


def run_adaptive_from_grid(
    series_ids: Sequence[str],
    data_dir: str | None,
    authorized: bool,
    null_runs: int = 20,
    held_out_null_runs: int = 100,
    seed: int = 20260112,
) -> tuple[dict[str, object], list[dict[str, object]]]:
    """Load only selected external series and prepare separate ability/slot token streams."""
    validate_selection(series_ids, authorized)
    data_root = resolve_data_root(data_dir)
    streams_by_view: dict[str, list[TeamRoundStream]] = {view: [] for view in TOKEN_VIEWS}
    series_diagnostics: list[dict[str, object]] = []
    team_aliases: dict[str, str] = {}
    map_aliases: dict[str, str] = {}
    ability_stream_series_count = 0
    slot_stream_series_count = 0
    tokenized_stream_series_count = 0
    aggregate_casts: Counter[str] = Counter()
    ability_value_types: Counter[str] = Counter()
    series_order: list[str] = []

    for ordinal, series_id in enumerate(series_ids, start=1):
        series_key = f"series_{ordinal}"
        series_order.append(series_key)
        replay = replay_feed(jsonl_zst_records(feed_path(data_root, series_id)))
        metadata = load_series_metadata_from_root(data_root, series_id)
        report = eligible_casts(replay, metadata)
        supplement_file = supplement_path(data_root, series_id)
        if supplement_file is None:
            ability_tokens: dict[str, str] = {}
            slot_tokens: dict[str, str] = {}
            supplement_counts: Counter[str] = Counter()
            supplement_counts["supplement_present"] = 0
        else:
            ability_tokens, slot_tokens, supplement_counts = supplement_token_views(
                jsonl_zst_records(supplement_file)
            )
            supplement_counts["supplement_present"] = 1

        raw_ability_streams, ability_coverage = build_streams(
            replay, report, ability_tokens, series_key
        )
        raw_slot_streams, slot_coverage = build_streams(replay, report, slot_tokens, series_key)

        def alias_team(
            stream: TeamRoundStream,
            current_replay: FeedReplay = replay,
            current_metadata: SeriesMetadata = metadata,
        ) -> TeamRoundStream:
            team_alias = team_aliases.setdefault(stream.team_key, f"team_{len(team_aliases) + 1}")
            round_record = current_replay.rounds[stream.round_key[1]]
            map_name = round_map(round_record, current_replay, current_metadata)
            side = round_record.sides.get(stream.team_key)
            map_alias = (
                map_aliases.setdefault(map_name, f"map_{len(map_aliases) + 1}")
                if map_name is not None
                else None
            )
            context_key = (
                f"{team_alias}:{map_alias}:{side}"
                if map_alias is not None and side is not None
                else None
            )
            return TeamRoundStream(
                stream.series_key,
                stream.round_key,
                team_alias,
                stream.duration_seconds,
                stream.events,
                context_key,
            )

        ability_streams = [alias_team(stream) for stream in raw_ability_streams]
        slot_streams = [alias_team(stream) for stream in raw_slot_streams]
        streams_by_view["ability"].extend(ability_streams)
        streams_by_view["slot"].extend(slot_streams)
        stream_sides = [
            replay.rounds[stream.round_key[1]].sides.get(stream.team_key, "unknown")
            for stream in raw_ability_streams
        ]
        series_diagnostics.append(
            {
                "selection_ordinal": ordinal,
                **series_funnel(
                    len(replay.casts),
                    report.exclusions,
                    len(report.casts),
                    int(ability_coverage["tokenized_cast_count"]),
                    int(slot_coverage["tokenized_cast_count"]),
                    ability_streams,
                    slot_streams,
                    stream_sides,
                ),
                "supplement_value_type_counts": {
                    key: value
                    for key, value in sorted(supplement_counts.items())
                    if key.startswith("ability_value_type_")
                },
                "supplement_join_counts": {
                    key: int(supplement_counts.get(key, 0))
                    for key in (
                        "supplement_in_grid_event_ids",
                        "tokenized_event_ids",
                        "slot_tokenized_event_ids",
                        "distinct_ability_token_count",
                        "distinct_slot_token_count",
                        "conflicting_ability_event_ids",
                        "conflicting_slot_event_ids",
                        "ability_missing",
                    )
                },
            }
        )
        ability_stream_series_count += int(bool(ability_streams))
        slot_stream_series_count += int(bool(slot_streams))
        tokenized_stream_series_count += int(bool(ability_streams or slot_streams))
        aggregate_casts["feed_cast_count"] += len(replay.casts)
        aggregate_casts["eligible_active_cast_count"] += len(report.casts)
        aggregate_casts["ability_tokenized_cast_count"] += int(
            ability_coverage["tokenized_cast_count"]
        )
        aggregate_casts["slot_tokenized_cast_count"] += int(slot_coverage["tokenized_cast_count"])
        ability_value_types.update(
            {
                key: value
                for key, value in supplement_counts.items()
                if key.startswith("ability_value_type_")
            }
        )

    diagnostics: dict[str, object] = {
        "series": series_diagnostics,
        "series_with_tokenized_ability_streams": ability_stream_series_count,
        "series_with_tokenized_slot_streams": slot_stream_series_count,
        "series_with_tokenized_streams": tokenized_stream_series_count,
        "series_with_contextual_streams": len(
            {
                stream.series_key
                for streams in streams_by_view.values()
                for stream in streams
                if stream.context_key is not None
            }
        ),
        "aggregate_cast_stage_counts": dict(sorted(aggregate_casts.items())),
        "ability_value_type_counts": dict(sorted(ability_value_types.items())),
    }
    return run_adaptive(
        streams_by_view,
        series_order,
        diagnostics,
        null_runs,
        held_out_null_runs,
        seed,
    )
