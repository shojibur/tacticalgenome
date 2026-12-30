"""Create a clearly labelled, fictional GRID-shaped sample for local UI development."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts.s01_grid_replay import ensure_data_root_is_external, repository_root

_START = datetime(2026, 1, 1, tzinfo=UTC)
_TEAM_A = "synthetic-team-a"
_TEAM_B = "synthetic-team-b"
_PLAYERS = {
    **{f"synthetic-a{index}": _TEAM_A for index in range(1, 6)},
    **{f"synthetic-b{index}": _TEAM_B for index in range(1, 6)},
}


class SyntheticFeed:
    def __init__(self) -> None:
        self.envelopes: list[dict[str, object]] = []
        self.supplement: list[dict[str, object]] = []
        self._counter = 0

    def _id(self, prefix: str) -> str:
        self._counter += 1
        return f"synthetic-{prefix}-{self._counter}"

    def emit(self, seconds: float, *events: dict[str, object]) -> None:
        occurred = (_START + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")
        self.envelopes.append(
            {
                "id": self._id("envelope"),
                "sequenceNumber": len(self.envelopes) + 1,
                "occurredAt": occurred,
                "events": list(events),
            }
        )

    def event(
        self,
        kind: str,
        actor: tuple[str, str] | None = None,
        target: tuple[str, str] | None = None,
        full_state: bool = False,
        team_a_side: str = "attacker",
        map_name: str = "Synthetic Split",
    ) -> dict[str, object]:
        event: dict[str, object] = {"id": self._id("event"), "type": kind}
        if actor is not None:
            event["actor"] = {"type": actor[0], "id": actor[1]}
        if target is not None:
            event["target"] = {"type": target[0], "id": target[1]}
        if full_state:
            event["includesFullState"] = True
            event["seriesState"] = {
                "games": [
                    {
                        "id": "synthetic-game",
                        "map": {"name": map_name},
                        "teams": [
                            {
                                "id": _TEAM_A,
                                "side": team_a_side,
                                "players": [{"id": f"synthetic-a{index}"} for index in range(1, 6)],
                            },
                            {
                                "id": _TEAM_B,
                                "side": "defender" if team_a_side == "attacker" else "attacker",
                                "players": [{"id": f"synthetic-b{index}"} for index in range(1, 6)],
                            },
                        ],
                    }
                ]
            }
        return event

    def cast(self, seconds: float, player: str, ability: str, slot: str) -> dict[str, object]:
        event = self.event("player-used-ability", ("player", player), ("ability", ability))
        occurred = (_START + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")
        self.supplement.append(
            {
                "series_id": "synthetic-series",
                "game_id": "synthetic-game",
                "grid_event_id": event["id"],
                "in_grid": True,
                "occurred_at": occurred,
                "player_id": player,
                "ability": ability,
                "slot": slot,
                "interpolated": {
                    "position": {"x": 1250.0 + seconds, "y": 840.0 + seconds * 0.5, "z": 0.0},
                    "view": {"x": 1.0, "y": 0.0, "z": 0.0},
                    "velocity": {"x": 0.0, "y": 0.0, "z": 0.0},
                    "weight": 1.0,
                },
                "quality": "ok",
                "charges_consumed": 1,
            }
        )
        return event


def _write_zstd_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    try:
        import zstandard
    except ImportError as error:
        raise RuntimeError(
            "install the analytics extra to write synthetic zstd fixtures"
        ) from error
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as raw:
        with zstandard.ZstdCompressor(level=1).stream_writer(raw) as compressed:
            for row in rows:
                compressed.write((json.dumps(row, separators=(",", ":")) + "\n").encode())


def _write_csv(path: Path, rows: list[dict[str, str]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer: csv.DictWriter[str] = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _synthetic_series(series_id: str, map_name: str, side_offset: int) -> SyntheticFeed:
    feed = SyntheticFeed()
    feed.emit(0, feed.event("grid-started-feed"))
    feed.emit(
        1, feed.event("series-started-game", ("series", series_id), ("game", "synthetic-game"))
    )
    for round_index in range(6):
        start = 2 + round_index * 80
        round_id = f"synthetic-round-{round_index + 1}"
        team_a_side = "attacker" if (round_index + side_offset) % 2 == 0 else "defender"
        feed.emit(
            start,
            feed.event("game-started-round", ("game", "synthetic-game"), ("round", round_id)),
            feed.event(
                "grid-sampled-state",
                full_state=True,
                team_a_side=team_a_side,
                map_name=map_name,
            ),
        )
        feed.emit(
            start + 0.5, feed.cast(start + 0.5, "synthetic-a1", "synthetic-smoke", "ABILITY_1")
        )
        feed.emit(start + 30, feed.event("round-ended-freezetime", ("round", round_id)))
        if round_index % 3 != 0:
            jitter = (round_index % 3) * 0.11 + side_offset * 0.04
            smoke_time = start + 31 + jitter
            signal_time = smoke_time + 0.66 + (round_index % 2) * 0.08
            feed.emit(
                smoke_time,
                feed.cast(smoke_time, "synthetic-a1", "synthetic-smoke", "ABILITY_1"),
            )
            feed.emit(
                signal_time,
                feed.cast(signal_time, "synthetic-a2", "synthetic-signal", "GRENADE"),
            )
        feed.emit(
            start + 32,
            feed.cast(start + 32, "synthetic-b1", "synthetic-recon", "ABILITY_2"),
        )
        if round_index % 2 == 0:
            flash_time = start + 33.4
            feed.emit(
                flash_time,
                feed.cast(flash_time, "synthetic-a3", "synthetic-flash", "ABILITY_2"),
            )
        feed.emit(
            start + 34,
            feed.cast(start + 34, "synthetic-b2", "synthetic-wall", "GRENADE"),
        )
        team_a_wins = (round_index + side_offset) % 3 != 0
        winner = _TEAM_A if team_a_wins else _TEAM_B
        feed.emit(start + 70, feed.event("team-won-round", ("team", winner), ("round", round_id)))
        feed.emit(
            start + 71,
            feed.event("game-ended-round", ("game", "synthetic-game"), ("round", round_id)),
        )
    return feed


def create_synthetic_grid(root: str | Path) -> Path:
    """Write four fictional, comparable series to an external directory."""
    destination = Path(root).expanduser().resolve()
    ensure_data_root_is_external(destination, repository_root())
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("synthetic output directory must be empty")
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    (destination / "SYNTHETIC").write_text(
        "Fictional data for UI smoke testing only; not GRID observations.\n", encoding="utf-8"
    )
    game_rows: list[dict[str, str]] = []
    roster_rows: list[dict[str, str]] = []
    series_rows: list[dict[str, str]] = []
    for ordinal in range(1, 5):
        series_id = f"990{ordinal}"
        map_name = "Synthetic Split" if ordinal <= 2 else "Synthetic Haven"
        team_a_side = "attacker" if ordinal % 2 == 1 else "defender"
        feed = _synthetic_series(
            series_id,
            map_name,
            side_offset=0 if team_a_side == "attacker" else 1,
        )
        for row in feed.supplement:
            row["series_id"] = series_id
        _write_zstd_jsonl(
            destination / "val" / f"events_{series_id}_grid.jsonl.zst", feed.envelopes
        )
        _write_zstd_jsonl(
            destination / "val-ability-supplements" / f"{series_id}.jsonl.zst", feed.supplement
        )
        game_rows.append(
            {
                "title": "val",
                "series_id": series_id,
                "game_id": "synthetic-game",
                "session": "1",
                "session_valid": "true",
                "map": map_name,
                "patch": "Synthetic Patch",
                "started_at": f"2026-01-{ordinal:02d}",
                "team1_id": _TEAM_A,
                "team1_name": "Synthetic Vanguard",
                "team1_side": team_a_side,
                "team2_id": _TEAM_B,
                "team2_name": "Synthetic Echo",
                "team2_side": "defender" if team_a_side == "attacker" else "attacker",
            }
        )
        for player_id, team_id in _PLAYERS.items():
            roster_rows.append(
                {
                    "title": "val",
                    "series_id": series_id,
                    "game_id": "synthetic-game",
                    "session": "1",
                    "team_id": team_id,
                    "player_id": player_id,
                    "player_name": player_id.replace("synthetic-", "").upper(),
                    "character_name": "Synthetic Agent",
                }
            )
        series_rows.append(
            {
                "series_id": series_id,
                "event": "Synthetic Invitational",
                "ability_supplement": f"{series_id}.jsonl.zst",
            }
        )
    _write_csv(
        destination / "meta" / "games.csv",
        game_rows,
        [
            "title",
            "series_id",
            "game_id",
            "session",
            "session_valid",
            "map",
            "patch",
            "started_at",
            "team1_id",
            "team1_name",
            "team1_side",
            "team2_id",
            "team2_name",
            "team2_side",
        ],
    )
    _write_csv(
        destination / "meta" / "rosters.csv",
        roster_rows,
        [
            "title",
            "series_id",
            "game_id",
            "session",
            "team_id",
            "player_id",
            "player_name",
            "character_name",
        ],
    )
    _write_csv(
        destination / "val" / "series.csv",
        series_rows,
        ["series_id", "event", "ability_supplement"],
    )
    return destination


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Create a fictional GRID-shaped UI test dataset.")
    parser.add_argument(
        "--out",
        default=str(repository_root().parent / "tacticalgenome-local" / "synthetic-grid"),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        path = create_synthetic_grid(args.out)
    except Exception as error:
        print(f"Synthetic setup stopped ({type(error).__name__}).", file=sys.stderr)
        return 2
    print(f"Synthetic fixtures written outside the repository: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
