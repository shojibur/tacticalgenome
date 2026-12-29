"""Synthetic-only regression tests for the S01B replay, audit, sample selector, and probe."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from scripts.s01_feasibility import (
    check_schema,
    choose_sample,
    evaluate_gates,
)
from scripts.s01_feasibility import main as run_feasibility_cli
from scripts.s01_genome_probe import (
    ProbeParameters,
    StreamEvent,
    TeamRoundStream,
    build_streams,
    candidate_patterns,
    canonical_pattern,
    discover,
    held_out_validation,
    round_patterns,
    summarize_probe,
)
from scripts.s01_genome_probe import _run as run_probe
from scripts.s01_grid_audit import _run as run_audit
from scripts.s01_grid_audit import audit_supplement, summarize_comparability, summarize_replay
from scripts.s01_grid_replay import (
    PHASE_ACTIVE,
    PHASE_FREEZE,
    PHASE_POST_ROUND,
    ROUND_ELIGIBLE,
    eligible_casts,
    load_series_metadata,
    replay_feed,
    supplement_tokens,
)
from scripts.s01_select_sample import rank_candidates

_BASE = datetime(2026, 1, 1, tzinfo=UTC)


class FeedBuilder:
    """Builds synthetic envelopes using only publicly documented GRID event structure."""

    def __init__(self, series: str = "s1") -> None:
        self.series = series
        self.envelopes: list[dict[str, object]] = []
        self.supplement: list[dict[str, object]] = []
        self._sequence = 0
        self._counter = 0

    def _id(self, prefix: str) -> str:
        self._counter += 1
        return f"{self.series}-{prefix}-{self._counter}"

    def emit(self, seconds: float, *events: dict[str, object]) -> None:
        self._sequence += 1
        occurred = (_BASE + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")
        self.envelopes.append(
            {
                "id": self._id("env"),
                "sequenceNumber": self._sequence,
                "occurredAt": occurred,
                "events": list(events),
            }
        )

    def event(
        self,
        event_type: str,
        actor: tuple[str, str] | None = None,
        target: tuple[str, str] | None = None,
        event_id: str | None = None,
    ) -> dict[str, object]:
        event: dict[str, object] = {"id": event_id or self._id("evt"), "type": event_type}
        if actor is not None:
            event["actor"] = {"type": actor[0], "id": actor[1]}
        if target is not None:
            event["target"] = {"type": target[0], "id": target[1]}
        return event

    def state(
        self, game: str, sides: dict[str, str], roster: dict[str, list[str]]
    ) -> dict[str, object]:
        return {
            "id": self._id("state"),
            "type": "grid-sampled-state",
            "includesFullState": True,
            "seriesState": {
                "games": [
                    {
                        "id": game,
                        "map": {"name": "Synthetic Map"},
                        "teams": [
                            {
                                "id": team,
                                "side": side,
                                "players": [{"id": player} for player in roster[team]],
                            }
                            for team, side in sides.items()
                        ],
                    }
                ]
            },
        }

    def cast(
        self, seconds: float, player: str, ability: str, in_grid: bool = True
    ) -> dict[str, object]:
        event = self.event("player-used-ability", ("player", player), ("ability", ability))
        occurred = (_BASE + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")
        self.supplement.append(
            {
                "grid_event_id": event["id"],
                "in_grid": in_grid,
                "ability": ability,
                "player_id": player,
                "occurred_at": occurred,
                "quality": "ok",
                "slot": "ABILITY_1",
            }
        )
        return event


ROSTER = {"team-a": ["a1", "a2"], "team-b": ["b1"]}


def _series(
    series: str,
    rounds: int,
    team_a_side: str = "attacker",
    game: str = "g1",
    start: float = 0.0,
) -> FeedBuilder:
    """Each round: a1 casts X at +1s, a2 casts Y at +2s, b1 casts Z at +1.5s (opponent)."""
    builder = FeedBuilder(series)
    team_b_side = "defender" if team_a_side == "attacker" else "attacker"
    builder.emit(start, builder.event("grid-started-feed"))
    builder.emit(start, builder.event("series-started-game", ("series", series), ("game", game)))
    clock = start + 1
    for index in range(rounds):
        round_id = f"{series}-r{index}"
        builder.emit(
            clock,
            builder.event("game-started-round", ("game", game), ("round", round_id)),
            builder.state(game, {"team-a": team_a_side, "team-b": team_b_side}, ROSTER),
        )
        builder.emit(clock + 0.5, builder.cast(clock + 0.5, "a1", "FREEZE_ONLY"))
        builder.emit(clock + 30, builder.event("round-ended-freezetime", ("round", round_id)))
        live = clock + 30
        builder.emit(live + 1, builder.cast(live + 1, "a1", "X"))
        builder.emit(live + 1.5, builder.cast(live + 1.5, "b1", "Z"))
        builder.emit(live + 2, builder.cast(live + 2, "a2", "Y"))
        builder.emit(
            live + 40, builder.event("team-won-round", ("team", "team-a"), ("round", round_id))
        )
        builder.emit(live + 41, builder.cast(live + 41, "a2", "POST_ROUND"))
        builder.emit(
            live + 45, builder.event("game-ended-round", ("game", game), ("round", round_id))
        )
        clock = live + 50
    builder.emit(clock, builder.event("series-ended-game", ("series", series), ("game", game)))
    return builder


def _games(series: str, game: str = "g1", valid: str = "true") -> list[dict[str, str]]:
    return [
        {
            "title": "val",
            "series_id": series,
            "game_id": game,
            "session": "1",
            "session_valid": valid,
            "map": "Synthetic Map",
            "patch": "1.0",
        }
    ]


def _rosters(series: str, game: str = "g1") -> list[dict[str, str]]:
    return [
        {
            "title": "val",
            "series_id": series,
            "game_id": game,
            "player_id": p,
            "team_id": t,
            "session": "1",
        }
        for t, players in ROSTER.items()
        for p in players
    ]


def test_replay_assigns_phases_rounds_and_sides() -> None:
    builder = _series("s1", 2)
    replay = replay_feed(builder.envelopes)

    assert replay.session_count == 1
    assert len(replay.rounds) == 2
    assert [record.sides for record in replay.rounds] == [
        {"team-a": "attacker", "team-b": "defender"}
    ] * 2
    phases = [cast.phase for cast in replay.casts]
    assert phases.count(PHASE_FREEZE) == 2
    assert phases.count(PHASE_ACTIVE) == 6
    assert phases.count(PHASE_POST_ROUND) == 2
    assert all(record.winner_team_id == "team-a" for record in replay.rounds)


def test_eligibility_separates_teams_and_excludes_freeze_and_post_round() -> None:
    builder = _series("s1", 2)
    replay = replay_feed(builder.envelopes)
    metadata = load_series_metadata(_games("s1"), _rosters("s1"), "s1")
    report = eligible_casts(replay, metadata)

    assert report.round_statuses == [ROUND_ELIGIBLE, ROUND_ELIGIBLE]
    assert len(report.casts) == 6
    assert {cast.team_id for cast in report.casts if cast.player_id == "b1"} == {"team-b"}
    assert report.exclusions["phase_freeze"] == 2
    assert report.exclusions["phase_post_round"] == 2
    assert report.team_resolution["agree"] == 6
    assert all(cast.side == "attacker" for cast in report.casts if cast.team_id == "team-a")
    assert [cast.offset_seconds for cast in report.casts[:3]] == [1.0, 1.5, 2.0]


def test_same_team_timing_ignores_opponent_interleaving() -> None:
    builder = _series("s1", 3)
    replay = replay_feed(builder.envelopes)
    metadata = load_series_metadata(_games("s1"), _rosters("s1"), "s1")
    report = eligible_casts(replay, metadata)
    summary, contexts = summarize_replay(replay, metadata, report)

    timing = summary["timing_seconds"]
    assert isinstance(timing, dict)
    assert timing["same_team_distinct_player_adjacent"] == {
        "count": 3,
        "p10": 1.0,
        "p50": 1.0,
        "p90": 1.0,
    }
    assert timing["cross_team_adjacent"]["count"] == 6
    assert timing["same_team_distinct_player_adjacent_within_4s_share"] == 1.0
    assert len(contexts) == 6
    text = json.dumps(summary)
    for private in ("team-a", "team-b", "a1", "a2", "b1", "s1-", "Synthetic Map"):
        assert private not in text


def test_invalid_session_and_missing_validity_make_rounds_ineligible() -> None:
    replay = replay_feed(_series("s1", 1).envelopes)

    invalid = eligible_casts(replay, load_series_metadata(_games("s1", valid="false"), None, "s1"))
    unknown = eligible_casts(replay, load_series_metadata(None, None, "s1"))

    assert invalid.round_statuses == ["invalid_session"]
    assert unknown.round_statuses == ["session_validity_unknown"]
    assert not invalid.casts and not unknown.casts


def test_team_resolution_reports_conflicts_and_state_only_mapping() -> None:
    replay = replay_feed(_series("s1", 1).envelopes)
    conflicting = [dict(row) for row in _rosters("s1")]
    conflicting[0]["team_id"] = "team-b"

    conflict_report = eligible_casts(replay, load_series_metadata(_games("s1"), conflicting, "s1"))
    state_report = eligible_casts(replay, load_series_metadata(_games("s1"), None, "s1"))

    assert conflict_report.team_resolution["conflict"] == 1
    assert conflict_report.exclusions["team_conflict"] == 1
    assert state_report.team_resolution["state_only"] == 3


def test_rollbacks_and_duplicate_event_ids_are_excluded() -> None:
    builder = _series("s1", 1)
    cast_event = next(
        event
        for envelope in builder.envelopes
        for event in envelope["events"]  # type: ignore[union-attr]
        if isinstance(event, dict)
        and event.get("type") == "player-used-ability"
        and event["target"] == {"type": "ability", "id": "X"}
    )
    builder.envelopes.insert(
        -1,
        {
            "id": "rollback-env",
            "sequenceNumber": 999,
            "occurredAt": "2026-01-01T00:00:40.000Z",
            "events": [
                {**cast_event, "id": "rollback-evt", "type": "player-!used-ability"},
                {**cast_event},
            ],
        },
    )
    replay = replay_feed(builder.envelopes)
    report = eligible_casts(replay, load_series_metadata(_games("s1"), _rosters("s1"), "s1"))

    assert replay.rollback_matched["player-used-ability"] == 1
    assert replay.duplicate_event_id_count == 1
    assert report.exclusions["rolled_back"] == 1
    assert report.exclusions["duplicate_or_missing_event_id"] == 1


def test_rolled_back_round_is_ineligible() -> None:
    builder = _series("s1", 1)
    builder.emit(
        999,
        builder.event("game-!started-round", ("game", "g1"), ("round", "s1-r0")),
    )
    replay = replay_feed(builder.envelopes)
    report = eligible_casts(replay, load_series_metadata(_games("s1"), _rosters("s1"), "s1"))

    assert report.round_statuses == ["rolled_back_round"]


def test_unique_supplement_join_coverage_counts_distinct_event_ids() -> None:
    builder = _series("s1", 1)
    replay = replay_feed(builder.envelopes)
    report = eligible_casts(replay, load_series_metadata(_games("s1"), _rosters("s1"), "s1"))
    rows = [*builder.supplement, dict(builder.supplement[1])]
    rows[2] = {**rows[2], "in_grid": False}
    feed_times = {cast.event_id: cast.occurred_at_text for cast in replay.casts if cast.event_id}
    actors = {
        cast.event_id: cast.actor_id for cast in replay.casts if cast.event_id and cast.actor_id
    }

    result = audit_supplement(
        rows,
        {key: value for key, value in feed_times.items() if value is not None},
        eligible_event_ids=[cast.event_id for cast in report.casts],
        feed_actor_ids=actors,
    )

    unique = result["unique_join"]
    assert isinstance(unique, dict)
    assert unique["feed_unique_ability_event_count"] == 5
    assert unique["supplement_unique_in_grid_event_id_count"] == 4
    assert unique["duplicate_in_grid_event_id_row_count"] == 1
    assert unique["eligible_cast_count"] == 3
    assert unique["eligible_cast_joined_count"] == 2
    assert unique["player_id_mismatch_count"] == 0
    text = json.dumps(result)
    assert "s1-evt" not in text and '"a1"' not in text


def test_supplement_tokens_drop_conflicting_abilities() -> None:
    tokens, counts = supplement_tokens(
        [
            {"grid_event_id": "e1", "in_grid": True, "ability": "X"},
            {"grid_event_id": "e1", "in_grid": True, "ability": "Y"},
            {"grid_event_id": "e2", "in_grid": True, "ability": "Z"},
            {"grid_event_id": "e3", "in_grid": False, "ability": "Z"},
        ]
    )

    assert tokens == {"e2": "Z"}
    assert counts["conflicting_ability_event_ids"] == 1


def test_comparability_counts_shared_team_map_side_without_labels() -> None:
    contexts = [
        [("t1", "Map", "attacker"), ("t2", "Map", "defender")],
        [("t1", "Map", "attacker"), ("t3", "Map", "defender")],
        [("t4", None, "attacker")],
    ]

    result = summarize_comparability(contexts, [{"1.0"}, {"1.0"}, {"1.1"}])

    assert result["teams_in_multiple_series"] == 1
    assert result["team_map_pairs_in_multiple_series"] == 1
    assert result["team_map_side_triples_in_multiple_series"] == 1
    assert result["eligible_team_round_contexts_without_map"] == 1
    assert result["distinct_patch_count"] == 2
    assert "t1" not in json.dumps(result)


def _stream(series: str, index: int, *events: tuple[float, str, str]) -> TeamRoundStream:
    return TeamRoundStream(
        series_key=series,
        round_key=(series, index),
        team_key="team",
        duration_seconds=60.0,
        events=tuple(StreamEvent(offset, player, token) for offset, player, token in events),
    )


def test_simultaneous_events_form_unordered_groups() -> None:
    first = canonical_pattern([StreamEvent(1.0, "p1", "B"), StreamEvent(1.0, "p2", "A")])
    second = canonical_pattern([StreamEvent(1.0, "p2", "A"), StreamEvent(1.0, "p1", "B")])
    ordered = canonical_pattern([StreamEvent(1.0, "p1", "B"), StreamEvent(2.0, "p2", "A")])

    assert first == second == (("A", "B"),)
    assert ordered == (("B",), ("A",))


def test_round_patterns_enforce_players_window_and_gap() -> None:
    parameters = ProbeParameters()
    same_player = round_patterns([StreamEvent(1, "p1", "A"), StreamEvent(2, "p1", "B")], parameters)
    gap_too_large = round_patterns(
        [StreamEvent(1, "p1", "A"), StreamEvent(5.5, "p2", "B")], parameters
    )
    window_too_long = round_patterns(
        [StreamEvent(0, "p1", "A"), StreamEvent(4, "p2", "B"), StreamEvent(8.5, "p3", "C")],
        parameters,
    )
    allowed = round_patterns([StreamEvent(1, "p1", "A"), StreamEvent(5, "p2", "B")], parameters)

    assert same_player == {}
    assert gap_too_large == {}
    assert (("A",), ("B",), ("C",)) not in window_too_long
    assert allowed == {(("A",), ("B",)): 4}


def test_support_counts_distinct_rounds_and_requires_two_series() -> None:
    parameters = ProbeParameters()
    duplicate_in_round = _stream(
        "s1", 0, (1, "p1", "A"), (2, "p2", "B"), (10, "p1", "A"), (11, "p2", "B")
    )
    one_series = [duplicate_in_round] + [
        _stream("s1", index, (1, "p1", "A"), (2, "p2", "B")) for index in range(1, 5)
    ]
    support = discover(one_series, parameters)

    assert len(support[(("A",), ("B",))].rounds) == 5
    assert candidate_patterns(support, parameters) == []

    two_series = one_series[:4] + [_stream("s2", 0, (1, "p1", "A"), (2, "p2", "B"))]
    assert candidate_patterns(discover(two_series, parameters), parameters) == [(("A",), ("B",))]


def test_held_out_validation_requires_three_series_and_replicates() -> None:
    parameters = ProbeParameters(min_rounds=2)
    two = [_stream(f"s{i}", 0, (1, "p1", "A"), (2, "p2", "B")) for i in range(2)]
    three = [
        _stream(f"s{i}", r, (1, "p1", "A"), (2, "p2", "B")) for i in range(3) for r in range(2)
    ]

    assert held_out_validation(two, parameters)["practical"] is False
    result = held_out_validation(three, parameters)
    assert result["practical"] is True
    folds = result["folds"]
    assert isinstance(folds, list)
    assert all(fold["replication_rate"] == 1.0 for fold in folds)


def test_probe_summary_is_counts_only_and_reproducible() -> None:
    streams = [
        _stream(f"s{i}", r, (1, "p1", "SECRET_A"), (2, "p2", "SECRET_B"))
        for i in range(3)
        for r in range(2)
    ]
    first, detail = summarize_probe(streams, ProbeParameters(min_rounds=2), 5, 7)
    second, _ = summarize_probe(streams, ProbeParameters(min_rounds=2), 5, 7)

    assert first == second
    assert first["candidate_pattern_count"] == 1
    assert "SECRET" not in json.dumps(first)
    assert detail[0]["pattern"] == [["SECRET_A"], ["SECRET_B"]]


def test_build_streams_uses_only_tokenized_same_team_active_casts() -> None:
    builder = _series("s1", 2)
    replay = replay_feed(builder.envelopes)
    report = eligible_casts(replay, load_series_metadata(_games("s1"), _rosters("s1"), "s1"))
    tokens, _ = supplement_tokens(builder.supplement[:-1])

    streams, coverage = build_streams(replay, report, tokens, "series_1")

    assert coverage["eligible_active_cast_count"] == 6
    assert coverage["team_round_streams_with_two_or_more_players"] == 2
    team_a = [stream for stream in streams if stream.team_key == "team-a"]
    assert [[event.token for event in stream.events] for stream in team_a] == [["X", "Y"]] * 2


def test_rank_candidates_prefers_comparable_patch_series() -> None:
    series_rows = [
        {"series_id": str(n), "event": "Synthetic Cup", "ability_supplement": f"{n}.jsonl.zst"}
        for n in range(1, 6)
    ]
    game_rows = [
        {
            "title": "val",
            "series_id": str(n),
            "game_id": f"g{n}",
            "session": "1",
            "session_valid": "true" if n != 5 else "false",
            "map": "Map A",
            "patch": "1.0" if n < 4 else "2.0",
            "started_at": f"2025-01-0{n}",
            "team1_id": "t1",
            "team1_name": "Team One",
            "team1_side": "attacker",
            "team2_id": f"o{n}",
            "team2_name": f"Opponent {n}",
            "team2_side": "defender",
        }
        for n in range(1, 6)
    ]

    candidates = rank_candidates(series_rows, game_rows, team_query="team one", max_series=3)

    assert candidates[0]["available_series"] == 4
    assert candidates[0]["selected_series"] == ["3", "2", "1"]
    assert candidates[0]["selected_patch_count"] == 1


def test_choose_sample_prefers_series_without_low_rate_movement() -> None:
    candidates = [
        {
            "team_name": "Low Rate Team",
            "selected_series": ["1", "2", "3"],
            "selected_low_rate_movement_series": 1,
            "selected_patch_count": 1,
            "available_series": 5,
            "meets_minimum_comparable_series": True,
        },
        {
            "team_name": "Regular Rate Team",
            "selected_series": ["4", "5", "6"],
            "selected_low_rate_movement_series": 0,
            "selected_patch_count": 2,
            "available_series": 3,
            "meets_minimum_comparable_series": True,
        },
    ]

    assert choose_sample(candidates)["team_name"] == "Regular Rate Team"


def test_check_schema_reports_only_missing_public_index_columns(tmp_path: Path) -> None:
    for folder in ("val", "meta"):
        (tmp_path / folder).mkdir()
    _write_csv(
        tmp_path / "val" / "series.csv",
        [{"series_id": "schema-fixture", "event": "Synthetic", "ability_supplement": "fixture"}],
    )
    _write_csv(tmp_path / "meta" / "games.csv", [{"title": "val", "series_id": "schema-fixture"}])
    _write_csv(
        tmp_path / "meta" / "rosters.csv",
        [{"title": "val", "series_id": "schema-fixture"}],
    )

    missing = check_schema(tmp_path)

    assert missing["val/series.csv"] == []
    assert "game_id" in missing["meta/games.csv"]
    assert "player_id" in missing["meta/rosters.csv"]
    assert "schema-fixture" not in json.dumps(missing)


def test_evaluate_gates_returns_go_conditional_and_no_go() -> None:
    audit = {
        "series": [
            {
                "replay": {
                    "rounds": {"round_count": 100, "eligible_round_count": 80},
                    "actor_team_resolution": {"agree": 98, "roster_only": 2},
                },
                "supplement": {
                    "unique_join": {"eligible_cast_count": 100, "eligible_cast_joined_count": 90}
                },
            }
        ]
    }
    probe = {
        "probe": {
            "summary": {
                "candidate_pattern_count": 2,
                "team_specific_candidate_count": 1,
                "null_baseline": {"candidate_count_max": 1},
                "held_out_validation": {
                    "practical": True,
                    "folds": [{"replicated_in_held_out_count": 1}],
                },
            }
        }
    }

    assert evaluate_gates(audit, probe)["verdict"] == "GO"
    assert (
        evaluate_gates(audit, probe, {"val/series.csv": ["event"]})["verdict"] == "CONDITIONAL GO"
    )

    poor_quality = {
        "series": [
            {
                "replay": {
                    "rounds": {"round_count": 100, "eligible_round_count": 20},
                    "actor_team_resolution": {"agree": 90, "missing": 10},
                },
                "supplement": {
                    "unique_join": {"eligible_cast_count": 100, "eligible_cast_joined_count": 40}
                },
            }
        ]
    }
    assert evaluate_gates(poor_quality, probe)["verdict"] == "NO-GO"


def _write_synthetic_grid(root: Path) -> None:
    for folder in ("val", "val-ability-supplements", "meta"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    (root / ".git").mkdir()
    games: list[dict[str, str]] = []
    rosters: list[dict[str, str]] = []
    series_rows: list[dict[str, str]] = []
    for number in ("101", "102", "103"):
        builder = _series(number, 3)
        _write_zst(root / "val" / f"events_{number}_grid.jsonl.zst", builder.envelopes)
        _write_zst(root / "val-ability-supplements" / f"{number}.jsonl.zst", builder.supplement)
        game = _games(number)[0]
        game.update(
            {
                "team1_id": "team-a",
                "team1_name": "Private Synthetic Team",
                "team1_side": "attacker",
                "team2_id": "team-b",
                "team2_name": "Synthetic Opponent",
                "team2_side": "defender",
                "started_at": f"2026-01-0{number[-1]}",
            }
        )
        games.append(game)
        rosters.extend(_rosters(number))
        series_rows.append(
            {
                "series_id": number,
                "event": "Synthetic Cup",
                "ability_supplement": f"{number}.jsonl.zst",
            }
        )
    _write_csv(root / "meta" / "games.csv", games)
    _write_csv(root / "meta" / "rosters.csv", rosters)
    _write_csv(root / "val" / "series.csv", series_rows)


def test_one_command_runs_only_on_synthetic_external_files_and_keeps_stdout_aggregate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("zstandard")
    root = tmp_path / "synthetic-grid"
    output = tmp_path / "private-local-results"
    _write_synthetic_grid(root)

    result = run_feasibility_cli(
        [
            "--data-dir",
            str(root),
            "--out",
            str(output),
            "--team",
            "Private Synthetic Team",
            "--confirm-authorized",
            "--null-runs",
            "0",
            "--adaptive-null-runs",
            "0",
            "--held-out-null-runs",
            "0",
        ]
    )
    captured = capsys.readouterr()
    stdout = captured.out + captured.err

    assert result == 0
    assert "CONDITIONAL GO" in stdout
    for private in ("101", "team-a", "Private Synthetic Team", '"X"', str(root), str(output)):
        assert private not in stdout
    assert {path.name for path in output.iterdir()} == {
        "selection.local.json",
        "audit.json",
        "probe.json",
        "adaptive.json",
        "adaptive-detail.local.json",
        "probe-detail.local.json",
        "summary.json",
    }
    assert "Private Synthetic Team" in (output / "selection.local.json").read_text()
    adaptive_report = (output / "adaptive.json").read_text()
    for private in ("101", "team-a", "Private Synthetic Team", '"X"'):
        assert private not in adaptive_report
    assert (output / "probe-detail.local.json").stat().st_mode & 0o777 == 0o600
    assert (output / "adaptive-detail.local.json").stat().st_mode & 0o777 == 0o600
    assert (output / "adaptive.json").stat().st_mode & 0o777 == 0o600
    assert output.stat().st_mode & 0o777 == 0o700


def test_one_command_refuses_repository_output_directory(tmp_path: Path) -> None:
    from scripts.s01_feasibility import _output_directory

    root = tmp_path / "grid"
    root.mkdir()
    repository_output = Path(__file__).resolve().parents[1] / "local-grid-results"

    with pytest.raises(ValueError, match="outside"):
        _output_directory(str(repository_output), root)


def _write_zst(path: Path, rows: list[dict[str, object]]) -> None:
    zstandard = pytest.importorskip("zstandard")
    payload = "".join(json.dumps(row) + "\n" for row in rows).encode()
    path.write_bytes(zstandard.ZstdCompressor().compress(payload))


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    import csv

    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_end_to_end_audit_and_probe_on_synthetic_files_emit_no_identifiers(tmp_path: Path) -> None:
    pytest.importorskip("zstandard")
    root = tmp_path / "synthetic-grid"
    for folder in ("val", "val-ability-supplements", "meta"):
        (root / folder).mkdir(parents=True)
    games: list[dict[str, str]] = []
    rosters: list[dict[str, str]] = []
    for number in ("101", "102", "103"):
        builder = _series(number, 3)
        _write_zst(root / "val" / f"events_{number}_grid.jsonl.zst", builder.envelopes)
        _write_zst(root / "val-ability-supplements" / f"{number}.jsonl.zst", builder.supplement)
        games.extend(_games(number))
        rosters.extend(_rosters(number))
    _write_csv(root / "meta" / "games.csv", games)
    _write_csv(root / "meta" / "rosters.csv", rosters)
    detail = tmp_path / "local-only-detail.json"

    audit = run_audit(["101", "102", "103"], str(root), True)
    probe = run_probe(["101", "102", "103"], str(root), True, 3, 1, str(detail))

    comparability = audit["comparability"]
    assert isinstance(comparability, dict)
    assert comparability["team_map_side_triples_in_multiple_series"] == 2
    summary = probe["summary"]
    assert isinstance(summary, dict)
    assert summary["candidate_pattern_count"] == 1
    assert summary["held_out_validation"]["practical"] is True
    assert json.loads(detail.read_text())["detail"][0]["pattern"] == [["X"], ["Y"]]
    shared = json.dumps(audit) + json.dumps(probe)
    for private in ("101", "team-a", 'a1"', "Synthetic Map", '"X"', "evt-"):
        assert private not in shared


def test_probe_refuses_detail_output_inside_repository() -> None:
    repo_path = Path(__file__).resolve().parents[1] / "probe-detail.json"
    with pytest.raises(ValueError, match="outside the project repository"):
        run_probe(["1"], None, True, 0, 1, str(repo_path))
