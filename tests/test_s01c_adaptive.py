"""Synthetic-only regression tests for the S01C adaptive feasibility probe."""

from __future__ import annotations

from scripts.s01_genome_adaptive import (
    GAPS_SECONDS,
    WINDOWS_SECONDS,
    candidate_funnel,
    choose_exploratory_configuration,
    config_bit,
    enumerate_pattern_masks,
    held_out_evaluation,
    holm_adjust,
    series_funnel,
    split_streams_by_series,
)
from scripts.s01_genome_probe import StreamEvent, TeamRoundStream
from scripts.s01_grid_replay import supplement_token_views


def _event(time: float, player: str, token: str) -> StreamEvent:
    return StreamEvent(time, player, token)


def _stream(
    series: str,
    round_index: int,
    events: list[StreamEvent],
    team: str = "team-a",
    context: str | None = None,
) -> TeamRoundStream:
    return TeamRoundStream(
        series,
        (series, round_index),
        team,
        60.0,
        tuple(events),
        context or f"{team}:map-a:attacker",
    )


def test_non_contiguous_mode_finds_interleaved_sequence_missing_from_contiguous_mode() -> None:
    events = [
        _event(1.0, "p1", "A"),
        _event(2.0, "p1", "NOISE"),
        _event(3.0, "p2", "B"),
    ]

    contiguous, _, _ = enumerate_pattern_masks(events, "exact_ordered")
    non_contiguous, _, _ = enumerate_pattern_masks(events, "non_contiguous")

    pattern = (("A",), ("B",))
    assert pattern not in contiguous
    assert pattern in non_contiguous


def test_timing_tolerant_modes_keep_near_simultaneous_events_unordered() -> None:
    first_order = [_event(1.0, "p1", "A"), _event(1.7, "p2", "B")]
    reversed_order = [_event(1.0, "p2", "B"), _event(1.7, "p1", "A")]

    first, _, _ = enumerate_pattern_masks(first_order, "timing_tolerant")
    second, _, _ = enumerate_pattern_masks(reversed_order, "timing_tolerant")
    partial, _, _ = enumerate_pattern_masks(reversed_order, "partial_order")

    assert (("A", "B"),) in first
    assert first == second
    assert first == partial


def test_window_and_gap_config_mask_only_enables_matching_parameters() -> None:
    events = [_event(1.0, "p1", "A"), _event(2.5, "p2", "B"), _event(7.5, "p1", "C")]

    patterns, _, _ = enumerate_pattern_masks(events, "exact_ordered")
    mask = patterns[(("A",), ("B",), ("C",))]

    assert len(WINDOWS_SECONDS) == 5
    assert len(GAPS_SECONDS) == 3
    assert mask & config_bit(8.0, 8.0)
    assert not mask & config_bit(4.0, 8.0)
    assert not mask & config_bit(8.0, 4.0)


def test_single_player_combinations_are_excluded() -> None:
    patterns, _, cross_player_counts = enumerate_pattern_masks(
        [_event(1.0, "p1", "A"), _event(2.0, "p1", "B"), _event(3.0, "p1", "C")],
        "non_contiguous",
    )

    assert sum(cross_player_counts) == 0
    assert patterns == {}


def test_candidate_funnel_counts_repeated_occurrences_once_per_round() -> None:
    repeated = _stream(
        "series_1",
        1,
        [
            _event(1.0, "p1", "A"),
            _event(2.0, "p2", "B"),
            _event(4.0, "p1", "A"),
            _event(5.0, "p2", "B"),
        ],
    )
    support, _, cross_player_counts = enumerate_pattern_masks(repeated.events, "exact_ordered")

    assert (("A",), ("B",)) in support
    assert sum(cross_player_counts) > 0
    funnel = candidate_funnel([repeated], "exact_ordered", 8.0, 8.0, 2)

    assert funnel["distinct_patterns"] >= 1
    assert funnel["patterns_at_round_support"] == 0


def test_team_recurrence_does_not_merge_different_map_side_contexts() -> None:
    streams = [
        _stream("series_1", 1, [_event(1, "p1", "A"), _event(2, "p2", "B")]),
        _stream("series_1", 2, [_event(1, "p1", "A"), _event(2, "p2", "B")]),
        _stream(
            "series_2",
            3,
            [_event(1, "p1", "A"), _event(2, "p2", "B")],
            context="team-a:map-a:defender",
        ),
    ]

    funnel = candidate_funnel(streams, "exact_ordered", 8.0, 4.0, 3)

    assert funnel["team_specific_candidate_count"] == 1
    assert funnel["team_map_side_candidate_count"] == 0


def test_supplement_token_views_accept_integer_ability_ids_and_report_types() -> None:
    ability_tokens, slot_tokens, counts = supplement_token_views(
        [
            {
                "in_grid": True,
                "grid_event_id": "event-1",
                "ability": 42,
                "slot": "ABILITY_1",
            },
            {
                "in_grid": True,
                "grid_event_id": "event-2",
                "ability": "ability-x",
                "slot": "GRENADE",
            },
        ]
    )

    assert ability_tokens == {"event-1": "42", "event-2": "ability-x"}
    assert slot_tokens == {"event-1": "ABILITY_1", "event-2": "GRENADE"}
    assert counts["ability_value_type_integer"] == 1
    assert counts["ability_value_type_string"] == 1
    assert counts["supplement_in_grid_event_ids"] == 2
    assert counts["distinct_ability_token_count"] == 2
    assert counts["distinct_slot_token_count"] == 2


def test_series_funnel_reports_loss_at_each_stage() -> None:
    stream = _stream("series_1", 1, [_event(1.0, "p1", "A"), _event(2.0, "p2", "B")])

    funnel = series_funnel(
        5,
        {"phase_freeze": 1},
        4,
        3,
        2,
        [stream],
        [stream],
    )

    assert funnel["feed_cast_count"] == 5
    assert funnel["eligible_active_cast_count"] == 4
    assert funnel["ability_tokenized_cast_count"] == 3
    assert funnel["slot_tokenized_cast_count"] == 2
    assert funnel["ability_streams"]["streams_with_two_or_more_players"] == 1


def test_split_holds_out_newest_series_in_selector_order() -> None:
    streams = [
        _stream("series_1", 1, [_event(1, "p1", "A"), _event(2, "p2", "B")]),
        _stream("series_2", 1, [_event(1, "p1", "A"), _event(2, "p2", "B")]),
        _stream("series_3", 1, [_event(1, "p1", "A"), _event(2, "p2", "B")]),
    ]

    training, held_out, split = split_streams_by_series(
        streams, ["series_3", "series_2", "series_1"]
    )

    assert {stream.series_key for stream in training} == {"series_1", "series_2"}
    assert {stream.series_key for stream in held_out} == {"series_3"}
    assert split["held_out_series_count"] == 1


def test_exploratory_selection_uses_only_exploration_scores() -> None:
    rows = [
        {
            "method": "exact_ordered",
            "token_view": "ability",
            "window_seconds": 8.0,
            "max_gap_seconds": 4.0,
            "min_rounds": 5,
            "team_specific_candidate_count": 1,
            "team_map_side_candidate_count": 1,
            "standardized_excess": 2.0,
        },
        {
            "method": "non_contiguous",
            "token_view": "ability",
            "window_seconds": 12.0,
            "max_gap_seconds": 8.0,
            "min_rounds": 5,
            "team_specific_candidate_count": 1,
            "team_map_side_candidate_count": 1,
            "standardized_excess": 4.0,
            "held_out_score": 1000.0,
        },
    ]

    selected = choose_exploratory_configuration(rows)

    assert selected is not None
    assert selected["method"] == "non_contiguous"
    assert "held_out_score" not in selected


def test_planted_pattern_replicates_in_held_out_against_shift_null() -> None:
    training = [
        _stream(
            f"series_{series}",
            round_index,
            [_event(10.0, "p1", "A"), _event(11.0, "p2", "B")],
        )
        for series in (1, 2)
        for round_index in range(5)
    ]
    held_out = [
        _stream(
            "series_3",
            round_index,
            (
                [_event(10.0, "p1", "A"), _event(11.0, "p2", "B")]
                if round_index < 3
                else [_event(10.0, "p1", "A"), _event(30.0, "p2", "B")]
            ),
        )
        for round_index in range(5)
    ]

    result = held_out_evaluation(
        training,
        held_out,
        "exact_ordered",
        "ability",
        8.0,
        4.0,
        3,
        runs=100,
        seed=7,
    )

    assert result["practical"] is True
    assert result["replicated_candidate_count"] == 1
    assert result["held_out_null_empirical_p"] <= 0.05


def test_holm_adjustment_is_monotone_and_preserves_missing_values() -> None:
    adjusted = holm_adjust([0.01, 0.04, 0.03, None])

    assert adjusted == [0.03, 0.06, 0.06, None]
