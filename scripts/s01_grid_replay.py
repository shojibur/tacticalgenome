"""Disposable S01 feed replay shared by the owner-run GRID feasibility scripts.

Only fields documented in the public GRID starter README, AGENTS.md, and ability-supplement README
are used. This is a feasibility aid, not the production ingestion pipeline.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from typing import IO, cast

JsonObject = Mapping[str, object]

FEED_START = "grid-started-feed"
GAME_START = "series-started-game"
GAME_END = "series-ended-game"
ROUND_START = "game-started-round"
FREEZE_START = "round-started-freezetime"
FREEZE_END = "round-ended-freezetime"
ROUND_WON = "team-won-round"
ROUND_END = "game-ended-round"
ABILITY = "player-used-ability"

PHASE_ACTIVE = "active"
PHASE_FREEZE = "freeze"
PHASE_POST_ROUND = "post_round"
PHASE_OUTSIDE = "outside_round"

ROUND_ELIGIBLE = "eligible"
TEAM_RESOLVED_STATUSES = frozenset({"agree", "roster_only", "state_only"})

MAX_SERIES_PER_RUN = 5
_SERIES_ID = re.compile(r"[0-9]+\Z")
_TRACKED_ROLLBACK_TYPES = frozenset({GAME_START, ROUND_START, ABILITY})


def as_object(value: object) -> JsonObject | None:
    if isinstance(value, Mapping):
        return cast(JsonObject, value)
    return None


def as_sequence(value: object) -> Sequence[object] | None:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return value
    return None


def as_text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def parse_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_flag(value: object) -> bool | None:
    if value is True or (isinstance(value, str) and value.strip().lower() == "true"):
        return True
    if value is False or (isinstance(value, str) and value.strip().lower() == "false"):
        return False
    return None


def entity(event: JsonObject, role: str) -> tuple[str | None, str | None]:
    """Return the documented ``type`` and ``id`` of an event actor or target."""
    value = as_object(event.get(role))
    if value is None:
        return None, None
    return as_text(value.get("type")), as_text(value.get("id"))


def split_event_type(event: JsonObject) -> tuple[str | None, bool]:
    """Return the event type without a rollback ``!`` marker and whether it is a rollback."""
    event_type = as_text(event.get("type"))
    if event_type is None:
        return None, False
    action = as_text(event.get("action"))
    rollback = "-!" in event_type or (action is not None and action.startswith("!"))
    return (event_type.replace("-!", "-", 1) if rollback else event_type), rollback


@dataclass
class RoundRecord:
    session: int
    game_id: str | None
    ordinal: int
    started_at: datetime | None
    live_start_at: datetime | None = None
    won_at: datetime | None = None
    winner_team_id: str | None = None
    ended: bool = False
    rolled_back: bool = False
    sides: dict[str, str] = field(default_factory=dict)
    side_changes_within_round: int = 0


@dataclass
class CastRecord:
    event_id: str | None
    session: int
    game_id: str | None
    round_index: int | None
    phase: str
    occurred_at: datetime | None
    occurred_at_text: str | None
    actor_type: str | None
    actor_id: str | None
    duplicate_id: bool = False
    rolled_back: bool = False


@dataclass
class FeedReplay:
    rounds: list[RoundRecord]
    casts: list[CastRecord]
    session_count: int
    game_ids: set[tuple[int, str]]
    rolled_back_games: set[tuple[int, str]]
    state_player_teams: dict[tuple[int, str, str], set[str]]
    game_map_names: dict[tuple[int, str], set[str]]
    duplicate_event_id_count: int
    duplicate_envelope_id_count: int
    rollback_matched: Counter[str]
    rollback_unmatched: Counter[str]
    rollback_untracked: Counter[str]
    live_start_without_round_count: int
    round_marker_without_round_count: int


class FeedReplayBuilder:
    """Incrementally replay documented game, round, phase, rollback, and roster-state markers."""

    def __init__(self) -> None:
        self._rounds: list[RoundRecord] = []
        self._casts: list[CastRecord] = []
        self._session = 0
        self._game: str | None = None
        self._round: int | None = None
        self._phase = PHASE_OUTSIDE
        self._round_counters: Counter[tuple[int, str | None]] = Counter()
        self._seen_event_ids: set[str] = set()
        self._seen_envelope_ids: set[str] = set()
        self._open: dict[tuple[str, str | None, str | None], list[tuple[str, int, str | None]]] = {}
        self._game_ids: set[tuple[int, str]] = set()
        self._rolled_back_games: set[tuple[int, str]] = set()
        self._state_player_teams: dict[tuple[int, str, str], set[str]] = {}
        self._game_map_names: dict[tuple[int, str], set[str]] = {}
        self._duplicate_event_ids = 0
        self._duplicate_envelope_ids = 0
        self._rollback_matched: Counter[str] = Counter()
        self._rollback_unmatched: Counter[str] = Counter()
        self._rollback_untracked: Counter[str] = Counter()
        self._live_start_without_round = 0
        self._round_marker_without_round = 0

    def add_envelope(self, envelope: JsonObject) -> None:
        envelope_id = as_text(envelope.get("id"))
        if envelope_id is not None:
            if envelope_id in self._seen_envelope_ids:
                self._duplicate_envelope_ids += 1
            else:
                self._seen_envelope_ids.add(envelope_id)
        occurred_text = as_text(envelope.get("occurredAt"))
        occurred_at = parse_timestamp(occurred_text)
        for raw_event in as_sequence(envelope.get("events")) or ():
            event = as_object(raw_event)
            if event is not None:
                self._add_event(event, occurred_text, occurred_at)

    def _add_event(
        self, event: JsonObject, occurred_text: str | None, occurred_at: datetime | None
    ) -> None:
        base_type, rollback = split_event_type(event)
        event_id = as_text(event.get("id"))
        duplicate = False
        if event_id is not None:
            if event_id in self._seen_event_ids:
                self._duplicate_event_ids += 1
                duplicate = True
            else:
                self._seen_event_ids.add(event_id)

        if base_type == FEED_START and not rollback:
            self._session += 1
            self._game = None
            self._round = None
            self._phase = PHASE_OUTSIDE
        elif self._session == 0:
            self._session = 1

        actor_type, actor_id = entity(event, "actor")
        _, target_id = entity(event, "target")
        if base_type is not None:
            key = (base_type, actor_id, target_id)
            if rollback:
                self._rollback(base_type, key, target_id)
            else:
                self._apply(
                    base_type,
                    key,
                    event_id,
                    duplicate,
                    actor_type,
                    actor_id,
                    target_id,
                    occurred_text,
                    occurred_at,
                )
        if event.get("includesFullState") is True:
            self._absorb_full_state(as_object(event.get("seriesState")))

    def _push(self, key: tuple[str, str | None, str | None], kind: str, index: int) -> None:
        self._open.setdefault(key, []).append((kind, index, key[2]))

    def _rollback(
        self, base_type: str, key: tuple[str, str | None, str | None], target_id: str | None
    ) -> None:
        if base_type == GAME_START and target_id is not None:
            self._rolled_back_games.add((self._session, target_id))
        stack = self._open.get(key)
        if stack:
            kind, index, _ = stack.pop()
            self._rollback_matched[base_type] += 1
            if kind == "round":
                self._rounds[index].rolled_back = True
            elif kind == "cast":
                self._casts[index].rolled_back = True
        elif base_type in _TRACKED_ROLLBACK_TYPES:
            self._rollback_unmatched[base_type] += 1
        else:
            self._rollback_untracked[base_type] += 1

    def _apply(
        self,
        base_type: str,
        key: tuple[str, str | None, str | None],
        event_id: str | None,
        duplicate: bool,
        actor_type: str | None,
        actor_id: str | None,
        target_id: str | None,
        occurred_text: str | None,
        occurred_at: datetime | None,
    ) -> None:
        current = self._rounds[self._round] if self._round is not None else None
        if base_type == GAME_START:
            self._game = target_id
            self._round = None
            self._phase = PHASE_OUTSIDE
            if target_id is not None:
                self._game_ids.add((self._session, target_id))
            self._push(key, "game", 0)
        elif base_type == GAME_END:
            self._game = None
            self._round = None
            self._phase = PHASE_OUTSIDE
        elif base_type == ROUND_START:
            counter_key = (self._session, self._game)
            self._round_counters[counter_key] += 1
            self._rounds.append(
                RoundRecord(
                    session=self._session,
                    game_id=self._game,
                    ordinal=self._round_counters[counter_key],
                    started_at=occurred_at,
                )
            )
            self._round = len(self._rounds) - 1
            self._phase = PHASE_FREEZE
            self._push(key, "round", self._round)
        elif base_type == FREEZE_START:
            self._phase = PHASE_FREEZE
        elif base_type == FREEZE_END:
            self._phase = PHASE_ACTIVE
            if current is None:
                self._live_start_without_round += 1
            elif current.live_start_at is None:
                current.live_start_at = occurred_at
        elif base_type == ROUND_WON:
            self._phase = PHASE_POST_ROUND
            if current is None:
                self._round_marker_without_round += 1
            else:
                current.won_at = occurred_at
                current.winner_team_id = actor_id if actor_type == "team" else None
        elif base_type == ROUND_END:
            if current is None:
                self._round_marker_without_round += 1
            else:
                current.ended = True
            self._round = None
            self._phase = PHASE_OUTSIDE
        elif base_type == ABILITY:
            self._casts.append(
                CastRecord(
                    event_id=event_id,
                    session=self._session,
                    game_id=self._game,
                    round_index=self._round,
                    phase=self._phase,
                    occurred_at=occurred_at,
                    occurred_at_text=occurred_text,
                    actor_type=actor_type,
                    actor_id=actor_id,
                    duplicate_id=duplicate,
                )
            )
            self._push(key, "cast", len(self._casts) - 1)

    def _absorb_full_state(self, state: JsonObject | None) -> None:
        if state is None or self._game is None:
            return
        for raw_game in as_sequence(state.get("games")) or ():
            game = as_object(raw_game)
            if game is None or as_text(game.get("id")) != self._game:
                continue
            game_key = (self._session, self._game)
            map_state = as_object(game.get("map"))
            map_name = as_text(map_state.get("name")) if map_state is not None else None
            if map_name is not None:
                self._game_map_names.setdefault(game_key, set()).add(map_name)
            sides: dict[str, str] = {}
            for raw_team in as_sequence(game.get("teams")) or ():
                team = as_object(raw_team)
                team_id = as_text(team.get("id")) if team is not None else None
                if team is None or team_id is None:
                    continue
                side = as_text(team.get("side"))
                if side is not None:
                    sides[team_id] = side
                for raw_player in as_sequence(team.get("players")) or ():
                    player = as_object(raw_player)
                    player_id = as_text(player.get("id")) if player is not None else None
                    if player_id is not None:
                        self._state_player_teams.setdefault(
                            (self._session, self._game, player_id), set()
                        ).add(team_id)
            if self._round is not None and sides:
                current = self._rounds[self._round]
                if not current.sides:
                    current.sides = sides
                elif current.sides != sides:
                    current.side_changes_within_round += 1

    def finish(self) -> FeedReplay:
        return FeedReplay(
            rounds=self._rounds,
            casts=self._casts,
            session_count=self._session,
            game_ids=self._game_ids,
            rolled_back_games=self._rolled_back_games,
            state_player_teams=self._state_player_teams,
            game_map_names=self._game_map_names,
            duplicate_event_id_count=self._duplicate_event_ids,
            duplicate_envelope_id_count=self._duplicate_envelope_ids,
            rollback_matched=self._rollback_matched,
            rollback_unmatched=self._rollback_unmatched,
            rollback_untracked=self._rollback_untracked,
            live_start_without_round_count=self._live_start_without_round,
            round_marker_without_round_count=self._round_marker_without_round,
        )


def replay_feed(envelopes: Iterable[object]) -> FeedReplay:
    builder = FeedReplayBuilder()
    for raw_envelope in envelopes:
        envelope = as_object(raw_envelope)
        if envelope is not None:
            builder.add_envelope(envelope)
    return builder.finish()


@dataclass
class SeriesMetadata:
    """Selected-series rows from the documented ``meta/games.csv`` and ``meta/rosters.csv``."""

    games_available: bool = False
    rosters_available: bool = False
    game_valid: dict[tuple[str, str], bool | None] = field(default_factory=dict)
    game_map: dict[tuple[str, str], str] = field(default_factory=dict)
    game_patch: dict[tuple[str, str], str] = field(default_factory=dict)
    roster_teams: dict[tuple[str, str, str], set[str]] = field(default_factory=dict)


def load_series_metadata(
    game_rows: Iterable[object] | None, roster_rows: Iterable[object] | None, series_id: str
) -> SeriesMetadata:
    metadata = SeriesMetadata(
        games_available=game_rows is not None, rosters_available=roster_rows is not None
    )
    for raw_row in game_rows or ():
        row = as_object(raw_row)
        if row is None or row.get("title") != "val" or row.get("series_id") != series_id:
            continue
        game_id = as_text(row.get("game_id"))
        session = as_text(row.get("session")) or "1"
        if game_id is None:
            continue
        game_key = (session, game_id)
        metadata.game_valid[game_key] = parse_flag(row.get("session_valid"))
        map_name = as_text(row.get("map"))
        if map_name is not None:
            metadata.game_map[game_key] = map_name
        patch = as_text(row.get("patch"))
        if patch is not None:
            metadata.game_patch[game_key] = patch
    for raw_row in roster_rows or ():
        row = as_object(raw_row)
        if row is None or row.get("title") != "val" or row.get("series_id") != series_id:
            continue
        game_id = as_text(row.get("game_id"))
        player_id = as_text(row.get("player_id"))
        team_id = as_text(row.get("team_id"))
        session = as_text(row.get("session")) or "1"
        if game_id is not None and player_id is not None and team_id is not None:
            metadata.roster_teams.setdefault((session, game_id, player_id), set()).add(team_id)
    return metadata


def round_status(round_record: RoundRecord, replay: FeedReplay, metadata: SeriesMetadata) -> str:
    """Classify whether a round is usable for same-team active-play analysis."""
    if round_record.rolled_back:
        return "rolled_back_round"
    if round_record.game_id is None:
        return "no_game"
    if (round_record.session, round_record.game_id) in replay.rolled_back_games:
        return "rolled_back_game"
    validity = metadata.game_valid.get((str(round_record.session), round_record.game_id))
    if validity is None:
        return "session_validity_unknown"
    if validity is False:
        return "invalid_session"
    if round_record.live_start_at is None:
        return "no_freeze_end_marker"
    if round_record.winner_team_id is None or round_record.won_at is None:
        return "no_round_winner"
    if len(round_record.sides) != 2:
        return "round_sides_unresolved"
    return ROUND_ELIGIBLE


def resolve_cast_team(
    cast_record: CastRecord, replay: FeedReplay, metadata: SeriesMetadata
) -> tuple[str | None, str]:
    """Resolve the caster's team from rosters and full states, reporting disagreement."""
    if cast_record.actor_type != "player" or cast_record.actor_id is None:
        return None, "not_player_actor"
    if cast_record.game_id is None:
        return None, "no_game"
    roster = metadata.roster_teams.get(
        (str(cast_record.session), cast_record.game_id, cast_record.actor_id), set()
    )
    state = replay.state_player_teams.get(
        (cast_record.session, cast_record.game_id, cast_record.actor_id), set()
    )
    if len(roster) > 1 or len(state) > 1:
        return None, "ambiguous"
    if roster and state:
        return (next(iter(roster)), "agree") if roster == state else (None, "conflict")
    if roster:
        return next(iter(roster)), "roster_only"
    if state:
        return next(iter(state)), "state_only"
    return None, "missing"


@dataclass(frozen=True)
class EligibleCast:
    event_id: str
    round_index: int
    team_id: str
    side: str
    player_id: str
    offset_seconds: float


@dataclass
class EligibilityReport:
    casts: list[EligibleCast]
    round_statuses: list[str]
    exclusions: Counter[str]
    team_resolution: Counter[str]


def eligible_casts(replay: FeedReplay, metadata: SeriesMetadata) -> EligibilityReport:
    """Return active-play casts in eligible rounds with a resolved same-round team and side."""
    statuses = [round_status(record, replay, metadata) for record in replay.rounds]
    exclusions: Counter[str] = Counter()
    team_resolution: Counter[str] = Counter()
    selected: list[EligibleCast] = []
    for cast_record in replay.casts:
        if cast_record.rolled_back:
            exclusions["rolled_back"] += 1
            continue
        if cast_record.duplicate_id or cast_record.event_id is None:
            exclusions["duplicate_or_missing_event_id"] += 1
            continue
        if cast_record.phase != PHASE_ACTIVE:
            exclusions[f"phase_{cast_record.phase}"] += 1
            continue
        if cast_record.round_index is None:
            exclusions["no_round"] += 1
            continue
        status = statuses[cast_record.round_index]
        if status != ROUND_ELIGIBLE:
            exclusions[f"round_{status}"] += 1
            continue
        team_id, resolution = resolve_cast_team(cast_record, replay, metadata)
        team_resolution[resolution] += 1
        if team_id is None:
            exclusions[f"team_{resolution}"] += 1
            continue
        round_record = replay.rounds[cast_record.round_index]
        side = round_record.sides.get(team_id)
        if side is None:
            exclusions["team_not_in_round_sides"] += 1
            continue
        live_start = round_record.live_start_at
        if cast_record.occurred_at is None or live_start is None or cast_record.actor_id is None:
            exclusions["missing_timestamp"] += 1
            continue
        selected.append(
            EligibleCast(
                event_id=cast_record.event_id,
                round_index=cast_record.round_index,
                team_id=team_id,
                side=side,
                player_id=cast_record.actor_id,
                offset_seconds=(cast_record.occurred_at - live_start).total_seconds(),
            )
        )
    return EligibilityReport(selected, statuses, exclusions, team_resolution)


def round_map(
    round_record: RoundRecord, replay: FeedReplay, metadata: SeriesMetadata
) -> str | None:
    if round_record.game_id is None:
        return None
    from_metadata = metadata.game_map.get((str(round_record.session), round_record.game_id))
    if from_metadata is not None:
        return from_metadata
    names = replay.game_map_names.get((round_record.session, round_record.game_id), set())
    return next(iter(names)) if len(names) == 1 else None


_SLOT_TOKENS = frozenset({"ABILITY_1", "ABILITY_2", "GRENADE", "ULTIMATE"})


def supplement_token_views(
    rows: Iterable[object],
) -> tuple[dict[str, str], dict[str, str], Counter[str]]:
    """Map in-GRID supplement event IDs to ability and documented slot tokens."""
    abilities: dict[str, str] = {}
    slots: dict[str, str] = {}
    in_grid_event_ids: set[str] = set()
    ability_conflicts: set[str] = set()
    slot_conflicts: set[str] = set()
    counts: Counter[str] = Counter()
    for raw_row in rows:
        row = as_object(raw_row)
        if row is None or row.get("in_grid") is not True:
            continue
        event_id = as_text(row.get("grid_event_id"))
        if event_id is None:
            counts["in_grid_without_event_id"] += 1
            continue
        in_grid_event_ids.add(event_id)

        raw_ability = row.get("ability")
        if isinstance(raw_ability, str):
            counts["ability_value_type_string"] += 1
            ability = raw_ability or None
        elif isinstance(raw_ability, int) and not isinstance(raw_ability, bool):
            counts["ability_value_type_integer"] += 1
            ability = str(raw_ability)
        else:
            counts["ability_value_type_other"] += 1
            ability = None
        if ability is None:
            counts["ability_missing"] += 1
        else:
            existing_ability = abilities.get(event_id)
            if existing_ability is not None and existing_ability != ability:
                ability_conflicts.add(event_id)
            abilities.setdefault(event_id, ability)

        raw_slot = row.get("slot")
        slot = raw_slot if isinstance(raw_slot, str) and raw_slot in _SLOT_TOKENS else None
        if slot is not None:
            existing_slot = slots.get(event_id)
            if existing_slot is not None and existing_slot != slot:
                slot_conflicts.add(event_id)
            slots.setdefault(event_id, slot)

    for event_id in ability_conflicts:
        del abilities[event_id]
    for event_id in slot_conflicts:
        del slots[event_id]
    counts["conflicting_ability_event_ids"] = len(ability_conflicts)
    counts["tokenized_event_ids"] = len(abilities)
    counts["conflicting_slot_event_ids"] = len(slot_conflicts)
    counts["slot_tokenized_event_ids"] = len(slots)
    counts["distinct_ability_token_count"] = len(set(abilities.values()))
    counts["distinct_slot_token_count"] = len(set(slots.values()))
    counts["supplement_in_grid_event_ids"] = len(in_grid_event_ids)
    return abilities, slots, counts


def supplement_tokens(rows: Iterable[object]) -> tuple[dict[str, str], Counter[str]]:
    """Map in-GRID supplement event IDs to documented GRID ability IDs; drop conflicts."""
    abilities, _, counts = supplement_token_views(rows)
    return abilities, counts


def quantiles(values: Sequence[float]) -> dict[str, float | int | None]:
    ordered = sorted(values)

    def pick(probability: float) -> float | None:
        if not ordered:
            return None
        index = min(len(ordered) - 1, max(0, round(probability * (len(ordered) - 1))))
        return round(ordered[index], 3)

    return {"count": len(ordered), "p10": pick(0.1), "p50": pick(0.5), "p90": pick(0.9)}


def ensure_data_root_is_external(data_root: Path, repository_root: Path) -> Path:
    """Resolve the data root and reject any location inside the project repository."""
    resolved_root = data_root.expanduser().resolve()
    resolved_repository = repository_root.expanduser().resolve()
    if resolved_root == resolved_repository or resolved_repository in resolved_root.parents:
        raise ValueError("GRID data must be outside the project repository")
    return resolved_root


def repository_root() -> Path:
    return Path(__file__).resolve().parents[1]


def resolve_data_root(data_dir: str | None) -> Path:
    root = repository_root()
    requested = Path(data_dir) if data_dir else root.parent / "stl-hackathon-2026-grid-starter"
    if not requested.is_absolute():
        requested = root / requested
    data_root = ensure_data_root_is_external(requested, root)
    if not data_root.is_dir():
        raise ValueError("the selected external GRID data directory is unavailable")
    return data_root


def validate_selection(series_ids: Sequence[str], authorized: bool) -> None:
    if not authorized:
        raise ValueError("explicit authorization confirmation is required")
    if not series_ids or len(series_ids) > MAX_SERIES_PER_RUN:
        raise ValueError("select between one and five VALORANT series for a small local audit")
    if len(set(series_ids)) != len(series_ids) or any(
        _SERIES_ID.fullmatch(value) is None for value in series_ids
    ):
        raise ValueError("series selections must be unique numeric IDs")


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


def jsonl_zst_records(path: Path) -> Iterator[object]:
    with open_jsonl_zst(path) as stream:
        for line in stream:
            yield json.loads(line)


def csv_records(path: Path) -> Iterator[object]:
    with path.open(newline="", encoding="utf-8") as stream:
        yield from csv.DictReader(stream)


def load_series_metadata_from_root(data_root: Path, series_id: str) -> SeriesMetadata:
    games_path = data_root / "meta" / "games.csv"
    rosters_path = data_root / "meta" / "rosters.csv"
    return load_series_metadata(
        csv_records(games_path) if games_path.is_file() else None,
        csv_records(rosters_path) if rosters_path.is_file() else None,
        series_id,
    )


def feed_path(data_root: Path, series_id: str) -> Path:
    path = data_root / "val" / f"events_{series_id}_grid.jsonl.zst"
    if not path.is_file():
        raise ValueError("a selected VALORANT feed is unavailable")
    return path


def supplement_path(data_root: Path, series_id: str) -> Path | None:
    path = data_root / "val-ability-supplements" / f"{series_id}.jsonl.zst"
    return path if path.is_file() else None
