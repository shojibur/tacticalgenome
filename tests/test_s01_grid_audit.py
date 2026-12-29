"""Synthetic regression tests for the owner-run S01 GRID audit helper."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from scripts.s01_grid_audit import (
    _run,
    audit_feed,
    audit_game_metadata,
    audit_supplement,
    ensure_data_root_is_external,
    open_jsonl_zst,
)


def _envelope(
    sequence: int,
    occurred_at: str,
    *events: dict[str, object],
    full_state: bool = False,
) -> dict[str, object]:
    envelope_events: list[dict[str, object]] = []
    for event in events:
        envelope_event = dict(event)
        if full_state:
            envelope_event["includesFullState"] = True
            envelope_event["seriesState"] = {"valid": True, "games": []}
        envelope_events.append(envelope_event)
    return {
        "sequenceNumber": sequence,
        "occurredAt": occurred_at,
        "events": envelope_events,
    }


def _event(event_id: str, event_type: str, actor_id: str | None = None) -> dict[str, object]:
    event: dict[str, object] = {"id": event_id, "type": event_type}
    if actor_id is not None:
        event["actor"] = {"id": actor_id, "state": {"name": f"private-{actor_id}"}}
    return event


def test_audit_feed_counts_order_rollbacks_rounds_and_inter_actor_gaps() -> None:
    envelopes = [
        _envelope(1, "2026-01-01T00:00:00.000Z", _event("feed-1", "grid-started-feed")),
        _envelope(
            2,
            "2026-01-01T00:00:01.000Z",
            _event("round-1", "game-started-round"),
            full_state=True,
        ),
        _envelope(3, "2026-01-01T00:00:01.500Z", _event("freeze-end-1", "round-ended-freezetime")),
        _envelope(
            4,
            "2026-01-01T00:00:02.000Z",
            _event("ability-1", "player-used-ability", "player-1"),
        ),
        _envelope(
            3,
            "2026-01-01T00:00:02.500Z",
            _event("ability-2", "player-used-ability", "player-2"),
        ),
        _envelope(5, "2026-01-01T00:00:01.500Z", _event("rollback-1", "player-!used-ability")),
        _envelope(6, "2026-01-01T00:00:05.000Z", _event("round-2", "team-won-round")),
        _envelope(1, "2026-01-01T00:00:00.000Z", _event("feed-2", "grid-started-feed")),
    ]

    result = audit_feed(envelopes)

    assert result["envelope_count"] == 8
    assert result["event_count"] == 8
    assert result["session_count"] == 2
    assert result["full_state_event_count"] == 1
    assert result["feed_start_marker_count"] == 2
    assert result["sequence_order_regression_count"] == 1
    assert result["timestamp_order_regression_count"] == 1
    assert result["rollback_event_count"] == 1
    assert result["ability_event_count"] == 2
    assert result["round_event_count"] == 3
    assert result["round_live_start_marker_event_count"] == 1
    assert result["ability_events_after_freeze_end_marker"] == 2
    assert result["inter_actor_gap_seconds"] == {"count": 1, "p50": 0.5, "p90": 0.5}


def test_freezetime_markers_do_not_define_round_boundaries() -> None:
    envelopes = [
        _envelope(1, "2026-01-01T00:00:00.000Z", _event("feed", "grid-started-feed")),
        _envelope(
            2,
            "2026-01-01T00:00:01.000Z",
            _event("freeze-start", "round-started-freezetime"),
        ),
        _envelope(
            3,
            "2026-01-01T00:00:02.000Z",
            _event("ability-before-round", "player-used-ability", "player-1"),
        ),
        _envelope(4, "2026-01-01T00:00:03.000Z", _event("round-start", "game-started-round")),
        _envelope(5, "2026-01-01T00:00:04.000Z", _event("freeze-end", "round-ended-freezetime")),
        _envelope(
            6,
            "2026-01-01T00:00:05.000Z",
            _event("ability-in-round", "player-used-ability", "player-2"),
        ),
        _envelope(7, "2026-01-01T00:00:06.000Z", _event("round-end", "team-won-round")),
    ]

    result = audit_feed(envelopes)

    assert result["round_start_marker_event_count"] == 1
    assert result["round_live_start_marker_event_count"] == 1
    assert result["round_end_marker_event_count"] == 1
    assert result["ability_events_after_freeze_end_marker"] == 1


def test_audit_output_contains_only_aggregate_data_and_key_paths() -> None:
    envelope = _envelope(
        1,
        "2026-01-01T00:00:00.000Z",
        {
            "id": "secret-event-id",
            "type": "player-used-ability",
            "actor": {"id": "secret-player-id", "state": {"name": "Private Player"}},
            "target": {"state": {"name": "Private Team"}},
        },
        full_state=True,
    )
    first_event = envelope["events"][0]
    assert isinstance(first_event, dict)
    first_event["seriesState"] = {"teams": {"Private Team": {"name": "Private Team"}}}

    result_text = json.dumps(audit_feed([envelope]))

    assert "secret-event-id" not in result_text
    assert "secret-player-id" not in result_text
    assert "Private Player" not in result_text
    assert "Private Team" not in result_text
    assert "actor.id" in result_text
    assert "actor.state.name" in result_text
    assert "seriesState.teams.name" in result_text
    assert "occurredAt" in result_text
    assert "sequenceNumber" in result_text


def test_audit_supplement_checks_join_timestamp_and_safe_distributions() -> None:
    rows = [
        {
            "grid_event_id": "secret-event-1",
            "in_grid": True,
            "occurred_at": "2026-01-01T00:00:01.000Z",
            "quality": "ok",
            "slot": "ABILITY_1",
            "frame_before": {"offset_ms": -100},
            "frame_after": {"offset_ms": 100},
        },
        {
            "grid_event_id": "secret-event-2",
            "in_grid": True,
            "occurred_at": "2026-01-01T00:00:02.000Z",
            "quality": "gap_exceeded",
            "slot": "ULTIMATE",
            "frame_before": {"offset_ms": -500},
            "frame_after": {"offset_ms": 500},
        },
        {
            "grid_event_id": None,
            "in_grid": False,
            "occurred_at": "2026-01-01T00:00:03.000Z",
            "quality": "missing_both",
            "slot": "GRENADE",
        },
        {
            "grid_event_id": "secret-event-1",
            "in_grid": False,
            "occurred_at": "2026-01-01T00:00:01.000Z",
            "quality": "ok",
            "slot": "ABILITY_1",
        },
    ]

    result = audit_supplement(
        rows,
        {"secret-event-1": "2026-01-01T00:00:01.000Z", "secret-event-2": "different-time"},
    )

    assert result["row_count"] == 4
    assert result["in_grid_true_count"] == 2
    assert result["in_grid_false_count"] == 2
    assert result["grid_event_id_missing_count"] == 1
    assert result["grid_event_id_join_count"] == 2
    assert result["grid_event_id_unmatched_count"] == 0
    assert result["grid_event_id_match_in_grid_false_count"] == 1
    assert result["occurred_at_equal_count"] == 1
    assert result["occurred_at_mismatch_count"] == 1
    assert result["frame_interval_ms_median"] == 600
    assert result["frame_interval_sample_count"] == 2
    result_text = json.dumps(result)
    assert "secret-event" not in result_text
    assert "Private" not in result_text


def test_game_metadata_reports_only_aggregate_counts_for_selected_series() -> None:
    rows = [
        {
            "title": "val",
            "series_id": "private-series",
            "game_id": "private-game-1",
            "map": "Private Map A",
            "team1_id": "private-team-1",
            "team2_id": "private-team-2",
            "session": "1",
            "session_valid": "true",
        },
        {
            "title": "val",
            "series_id": "private-series",
            "game_id": "private-game-2",
            "map": "Private Map B",
            "team1_id": "private-team-1",
            "team2_id": "private-team-2",
            "session": "1",
            "session_valid": "true",
        },
        {
            "title": "val",
            "series_id": "private-series",
            "game_id": "private-game-3",
            "map": "Private Map C",
            "team1_id": "private-team-1",
            "team2_id": "private-team-2",
            "session": "2",
            "session_valid": "false",
        },
        {
            "title": "lol",
            "series_id": "private-series",
            "game_id": "other-game",
            "map": "Other title map",
        },
        {"title": "val", "series_id": "not-selected", "game_id": "other-game"},
    ]

    result = audit_game_metadata(rows, "private-series")

    assert result["game_row_count"] == 3
    assert result["game_count"] == 3
    assert result["map_count"] == 3
    assert result["team_count"] == 2
    assert result["session_count"] == 2
    assert result["valid_session_count"] == 1
    assert result["invalid_session_count"] == 1
    assert result["unknown_session_count"] == 0
    result_text = json.dumps(result)
    assert "private-series" not in result_text
    assert "Private Map" not in result_text
    assert "private-team" not in result_text


def test_data_root_must_be_outside_repository(tmp_path: Path) -> None:
    repo = tmp_path / "project"
    repo.mkdir()
    external = tmp_path / "licensed-data"
    external.mkdir()

    assert ensure_data_root_is_external(external, repo) == external.resolve()

    with pytest.raises(ValueError, match="outside the project repository"):
        ensure_data_root_is_external(repo / "data", repo)


def test_owner_confirmation_is_required_before_any_data_path_is_opened() -> None:
    with pytest.raises(ValueError, match="authorization confirmation"):
        _run(["123"], None, False)


def test_zstandard_reader_uses_only_synthetic_fixture(tmp_path: Path) -> None:
    zstandard = pytest.importorskip("zstandard")
    compressed_path = tmp_path / "synthetic.jsonl.zst"
    payload = (json.dumps({"synthetic": True}) + "\n").encode()
    compressed_path.write_bytes(zstandard.ZstdCompressor().compress(payload))

    with open_jsonl_zst(compressed_path) as stream:
        assert list(stream) == ['{"synthetic": true}\n']
