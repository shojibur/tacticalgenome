# GRID Field Inventory

**Source review date:** 2026-12-29  
**Status:** Public schema documentation reviewed; local data has **not** been inspected.

This inventory reports only published schema and documented caveats. “Documented” does not mean the
field is present, complete, or valid in a particular local series. No local team, player, map, match,
round, event, or supplement values are included.

## Published files and selection metadata

| Source                 | Published contents/fields                                                                                                   | Data-quality notes from source                                                                    | Local status    |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | --------------- |
| `val/series.csv`       | `series_id`, event, stage, scheduled start, teams, feed path, supplement path                                               | Starter README lists 857 VALORANT series; one row per series; local file completeness not checked | Documented only |
| `meta/tournaments.csv` | `title`, tournament/stage IDs, event/stage names, series count, scheduled date range                                        | Used for tournament context; local rows and joins not checked                                     | Documented only |
| `meta/teams.csv`       | `title`, team ID, current/other names, series/event counts, first/last seen                                                 | Names can change; stable IDs are preferred for joins                                              | Documented only |
| `meta/players.csv`     | `title`, player ID, current/other in-game names, latest team, all team IDs, series count, first/last seen                   | Latest team/name is not necessarily match-time context                                            | Documented only |
| `meta/characters.csv`  | `title`, character ID/name, games played                                                                                    | Exact historical mapping and patch context must be checked                                        | Documented only |
| `meta/games.csv`       | `title`, series/game IDs and number, map, patch, timing, winner, team IDs/names/sides/scores, `session` and `session_valid` | Source notes invalid sessions; validity must be applied before counting outcomes                  | Documented only |
| `meta/rosters.csv`     | `title`, series/game IDs and number, team/side, player ID/name, character ID/name, participation status, session            | Per-game roster rows; event-time mapping and participation status require sample verification     | Documented only |

Every metadata CSV has a `title` column (`val` or `lol`); IDs are unique only within a title, so
metadata joins must include `(title, id)`. The audit helper scopes `meta/games.csv` rows to `title=val`
and the selected `series_id`, then emits only counts of games, maps, teams, and session-validity
categories. It never prints metadata IDs or labels.

The README reports 58 invalid series across both games, series `2855902` without match data, and
three feeds containing two sessions. These are source-reported caveats, not a local audit result.
Series `2855902` is also documented as having no ability supplement because no maps could be matched
to a GRID game.

## Event feed

Documented path and format: `val/events_{seriesId}_grid.jsonl.zst`, one zstd-compressed UTF-8 JSONL
file per series. Each line is an envelope; envelopes are ordered by `sequenceNumber` within a feed
session, and each envelope's `events` share one `occurredAt` moment.

| Field/concept                                                                     | Published meaning                                                                                                                                                                                | Feasibility relevance                                       | Limitation / local check                                                                                                                                           |
| --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `id`, `correlationId`, `seriesId`, `sequenceNumber`                               | Envelope identifiers and series/session ordering; sequence restarts at 1 for a new session                                                                                                       | Series scope and deterministic envelope order               | Keep IDs internal; detect sequence resets/regressions per session, not across the whole file                                                                       |
| `occurredAt`                                                                      | UTC timestamp for envelope events with millisecond text precision                                                                                                                                | Relative timing between envelopes                           | Events in one envelope are tied in time; local anomalies and actual clock accuracy unverified                                                                      |
| `events[].includesFullState`, `events[].seriesState`, `events[].seriesStateDelta` | Event state after that event; complete only when `includesFullState` is true; delta is what changed                                                                                              | Game, team, player and round context; validity              | Missing fields in partial state are not deletions; state reconstruction needs `!` rollback handling                                                                |
| `events[].id`, `events[].type`, `events[].action`                                 | Event ID, action label, type always `{actor.type}-{action}-{target.type}`                                                                                                                        | Evidence references, ability and round event categorization | Event type counts do not validate semantic completeness                                                                                                            |
| `events[].actor`, `events[].target`                                               | Each has entity `type`, `id`, `state`, and `stateDelta`                                                                                                                                          | Player identity and action participants                     | Exact useful ID/state paths on selected ability/round events must be inventoried locally                                                                           |
| `player-used-ability`                                                             | GRID reports an ability-use event                                                                                                                                                                | Candidate action token and timing                           | Exact ability identifier on GRID event is not assumed; inspect documented supplement join and actual event state                                                   |
| Round-related state/events                                                        | Full states include game segments such as VALORANT rounds; examples include `game-started-round`, `round-started-freezetime`, `round-ended-freezetime`, `team-won-round`, and `game-ended-round` | Round boundaries, active-play timing, and outcome context   | Stable round identifier, side at that round, and event-to-round association require local verification; the helper's after-freezetime action window is provisional |
| `!` event types                                                                   | Reversals of earlier events                                                                                                                                                                      | Prevent double-counting rolled-back events                  | Mining must replay/cancel reversals rather than treating all raw events as final actions                                                                           |
| IDs                                                                               | Player/team/game IDs are strings and stable across a series; metadata IDs are only unique within `title`                                                                                         | Join events and context without name matching               | Metadata joins require `(title,id)`; renamed entities and match-time roster joins require validation                                                               |

The starter README says a feed can contain multiple sessions; the feed session is bounded by
`grid-started-feed` and `grid-ended-feed`. Each event has its own `includesFullState` flag and
`seriesState`; the last full state holds a session's final state. The audit must not treat a partial
state as a complete snapshot. Envelope `occurredAt` is UTC with millisecond text precision, and all
events in that envelope share it. The audit helper treats `round-ended-freezetime` as the start of
its provisional active-ability interval and `team-won-round` / `game-ended-round` as its end markers.
This source-name-based rule must be confirmed against an authorized local sample before counts are
used as round-phase evidence.

## Ability supplement

Documented path: `val-ability-supplements/{seriesId}.jsonl.zst`; one row per cast, sorted by
`occurred_at`. The starter README reports 856 supplements.

| Field                                 | Published meaning                                                                              | Feasibility relevance                               | Limitation / local check                                                                                                        |
| ------------------------------------- | ---------------------------------------------------------------------------------------------- | --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `series_id`, `game_id`, `player_id`   | GRID string IDs                                                                                | Join cast to series/game/player context             | Verify event-time player/team/agent mapping; do not output IDs in public audit artifacts                                        |
| `grid_event_id`                       | `events[].id` of matching `player-used-ability` event                                          | Ability supplement join                             | Some rows are `in_grid: false` with null event ID; calculate join and timestamp checks locally                                  |
| `in_grid`                             | Whether GRID reports the cast                                                                  | Distinguish supplement-only casts from GRID events  | Signature casts may occur between rounds or during buy phase; do not mix into in-round events without a clear method            |
| `occurred_at`                         | UTC cast time, millisecond text precision; identical to envelope `occurredAt` by documentation | Join timestamp and relative action timing           | Verify exact equality for local selected rows; text precision is not a guarantee of clock accuracy                              |
| `ability`, `slot`, `charges_consumed` | Ability ID, slot, and charges consumed                                                         | Candidate action identity and coarse fallback token | Ability names/slots are contextual; do not infer tactical intent from them alone                                                |
| `frame_before`, `frame_after`         | Nearest movement samples with `offset_ms`, position, view and velocity                         | Assess sampling interval and interpolation quality  | Documented samples are usually 5 Hz; some VCT Americas 2025 series are 1 Hz                                                     |
| `interpolated`                        | Caster position, aim and velocity estimated at cast time                                       | Optional evidence context for a cast                | It is interpolated caster state, **not** ability landing position; never claim an inferred landing as observed                  |
| `quality`                             | Quality category describing sample availability/gaps                                           | Filter or down-weight unreliable positional context | Published categories include `ok`, `gap_exceeded`, `missing_after`, `missing_before`, `missing_both`; verify local distribution |

Supplement positions use game units with 1 unit = 1 cm, x/y in the same frame as GRID positions, z
up; aim is a unit `view` vector and velocity is in cm/s. GRID's own ability-event position is 2D and
the source warns it can lag the true cast position by several metres. The supplement's interpolated
caster position is more precise context, but still not the ability landing position. Its README
documents excluded maps that cannot be matched and cases where two maps' events can be merged into
one GRID game; verify game/map alignment before cross-match or spatial comparison. The audit estimates
movement-sample interval from `frame_after.offset_ms - frame_before.offset_ms`, not cast-to-cast
gaps. `map.bounds` is documented in full game state, but map-specific scene transforms and spatial
calibration are not established here.

## Fields required for the proposed MVP

| Requirement                             | Publicly documented source                                                 | Local question still open                                                                                     |
| --------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Series/game identity and match grouping | `series.csv`, feed series/game IDs, metadata                               | Are IDs consistent across selected feed, supplement, and metadata?                                            |
| Team and side at round time             | Team/game state and roster metadata expose team/side context               | Can team membership and attack/defense side be resolved per round across halftime swaps?                      |
| Player identity and distinct actors     | Event actor and supplement `player_id`                                     | Are IDs present on every relevant ability event and stable within the selected session?                       |
| Agent/role context                      | Full player state includes character; metadata includes characters/rosters | Is historical character/team context available at each event, not only latest roster?                         |
| Ability token                           | `player-used-ability`; supplement ability and slot                         | What fraction of in-round actions have valid GRID joins and usable ability IDs?                               |
| Relative timing                         | Envelope `occurredAt`, `sequenceNumber`, supplement `occurred_at`          | Are there invalid timestamps, ties, discontinuities, or session resets?                                       |
| Round boundaries and outcome            | Round state segments, round event examples, per-game result metadata       | Are ability events reliably bracketed and outcomes valid at round granularity?                                |
| Evidence links                          | Event IDs and supplement `grid_event_id`                                   | Are event references retained through aggregation and safe for permitted judge-facing output?                 |
| 3D context                              | Interpolated caster position/aim in supplement                             | Is coverage/quality adequate, and can coordinates be transformed per map without inventing landing locations? |

## Safe audit output

The owner-run helper reports counts, event-type labels, whitelisted quality/slot categories, and
filtered schema key paths only. It never outputs raw IDs, names, or payload values; it does not write
decompressed feeds or derived files. Its synthetic regression tests do not represent GRID data. Any
output from a real run remains locally derived and must be checked against the current license and
privacy rules before being shared.

## Sources

- [GRID starter README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/README.md)
  — repository layout, metadata schemas, event envelope, session/state behavior, and data caveats.
- [Ability supplement README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/val-ability-supplements/README.md)
  — exact cast fields, quality flags, sampling rates, coordinate meanings, and map caveats.
- [GRID license](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md)
  — authorized use and sharing boundaries.
