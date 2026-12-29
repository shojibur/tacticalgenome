# S01B — Local GRID Feasibility Validation

**Prepared:** 2026-12-29  
**Status:** Owner-run scripts prepared and tested on synthetic fixtures only. **No local GRID data has
been run, opened, or seen by Junie.** The decision remains **CONDITIONAL GO** until the owner runs
the procedure below and a human reviews the shareable aggregate results.

## Owner authorization record

| Item                                               | Status (owner statement, 2026-12-29)                                   |
| -------------------------------------------------- | ---------------------------------------------------------------------- |
| Hackathon registration and eligibility             | Confirmed by owner                                                     |
| Acceptance of the GRID starter data license        | Confirmed by owner                                                     |
| Authorized local data access                       | Confirmed by owner                                                     |
| Approved external storage location                 | Sibling clone `../stl-hackathon-2026-grid-starter` (outside this repo) |
| Junie/JetBrains AI training and retention opt-outs | **Unverified** — owner chose owner-run-only processing                 |
| MIT copyright holder and terms                     | **Not provided** — `LICENSE` remains a draft                           |

Because AI privacy settings are unverified, Junie did not read the data clone, metadata, or any script
output. The owner runs every command below in a terminal outside the AI session and shares back only
the counts-only JSON described under [What may be shared](#what-may-be-shared). Keep the data and
all detailed output outside the repository.

## Scripts

All scripts are disposable feasibility aids, not the S02 ingestion pipeline or discovery engine. They
stream `.zst` files without writing decompressed copies, make no network requests, and refuse data
or output paths inside the repository.

| Script                         | Reads                                     | Output                                                                      |
| ------------------------------ | ----------------------------------------- | --------------------------------------------------------------------------- |
| `scripts/s01_select_sample.py` | `val/series.csv`, `meta/games.csv` only   | **LOCAL ONLY** ranked candidates with series IDs, team names, maps, patches |
| `scripts/s01_grid_audit.py`    | Selected feeds, supplements, `meta/` CSVs | Counts-only JSON; no IDs, names, maps, or tokens                            |
| `scripts/s01_genome_probe.py`  | Selected feeds, supplements, `meta/` CSVs | Counts-only JSON; optional **LOCAL ONLY** detail file outside the repo      |
| `scripts/s01_grid_replay.py`   | Shared replay logic (not run directly)    | —                                                                           |

### What the audit now measures

- **Same-team distinct-player timing:** adjacent ability casts within one round, split into same-team
  distinct-player, same-team same-player, and cross-team gaps. The previous metric mixed teammates
  and opponents and has been removed.
- **Game and round boundaries:** `series-started-game`/`series-ended-game` and
  `game-started-round`/`game-ended-round`, per feed session; round markers without an open round are
  counted.
- **Side at round:** team `side` from the first full state inside each round; side changes within a
  round and side switches between rounds (halftime/overtime) are counted.
- **Active play versus freeze time:** casts are tagged `freeze` (after round start), `active` (after
  `round-ended-freezetime`), `post_round` (after `team-won-round`), or `outside_round`.
- **Rollbacks:** `!` events cancel the latest matching earlier event with the same base type, actor
  and target. Matched, unmatched, and untracked rollbacks are counted; rolled-back rounds, games and
  casts are excluded.
- **Duplicate IDs:** duplicate event IDs and envelope IDs; duplicate casts are excluded.
- **Unique supplement join:** distinct in-GRID `grid_event_id`s, duplicate supplement rows, coverage
  of feed ability events and of eligible active-play casts, conflicting ability IDs, and supplement
  `player_id` versus feed actor agreement.
- **Actor/team resolution:** each cast's team from `meta/rosters.csv` and from in-round full states;
  reported as `agree`, `roster_only`, `state_only`, `conflict`, `ambiguous`, `missing`, or
  `not_player_actor`.
- **Round eligibility:** a round is eligible only when it is not rolled back, its game session is
  marked valid in `meta/games.csv`, it has a freeze-end marker and a team round winner, and both teams'
  sides are resolved. Unknown validity is **not** treated as valid.
- **Comparability across series:** counts of teams, team/map pairs, and team/map/side triples that
  appear in two or more selected series, plus distinct maps and patches — without labels.

### Field-name assumptions to confirm

The public README documents these structures but not every exact column or state path. If an
assumption is wrong, the scripts report the affected data as `missing`, `unknown`, or `unresolved`
rather than guessing, and the result must be treated as unverified rather than negative evidence.

- `meta/games.csv`: `title`, `series_id`, `game_id`, `session`, `session_valid`, `map`, `patch`,
  `started_at`, `team1_id`/`team1_name`/`team1_side`, `team2_id`/`team2_name`/`team2_side`.
- `meta/rosters.csv`: `title`, `series_id`, `game_id`, `session`, `player_id`, `team_id`.
- `val/series.csv`: `series_id`, `event`, `ability_supplement`.
- Full state: `seriesState.games[].id`, `.map.name`, `.teams[].id`, `.teams[].side`,
  `.teams[].players[].id`.
- Events: `actor`/`target` `type` and `id`; `team-won-round` actor is the winning team.

Before step 2, the owner may check CSV header **names** only (not rows) with
`head -1 "$STL_DATA_DIR/meta/games.csv"` and the same for `rosters.csv` and `val/series.csv`. Column
names are schema, not licensed match content, and may be shared to correct the scripts.

## Procedure (owner-run, outside the AI session)

```bash
cd /path/to/tacticalgenome
export STL_DATA_DIR="$(cd ../stl-hackathon-2026-grid-starter && pwd)"
uv sync --frozen --extra analytics --group dev
```

### Step 1 — Select 3–5 comparable series from metadata only

```bash
uv run --frozen python -m scripts.s01_select_sample --confirm-authorized --top 10
# optionally focus on a scouting target:
uv run --frozen python -m scripts.s01_select_sample --confirm-authorized --team "TEAM" --map "MAP"
```

The selector reads only the two CSV indexes and never opens a `.zst` file. It keeps series with an
ability supplement whose VALORANT games are all `session_valid=true` and single-session, groups them by
team and map, prefers series sharing the most common patch, and sorts newest first. Choose a candidate
with `meets_minimum_comparable_series: true`, ideally a single patch, a mix of starting sides, and no
low-rate (1 Hz) movement series. At least **3** series are needed for leave-one-series-out validation.
Its output is **LOCAL ONLY**; do not commit, publish, or paste it into an AI tool.

### Step 2 — Data-quality audit

```bash
uv run --frozen --extra analytics python -m scripts.s01_grid_audit \
  --series ID1 --series ID2 --series ID3 --confirm-authorized > ../s01b-audit.json
```

### Step 3 — Exploratory genome probe

```bash
uv run --frozen --extra analytics python -m scripts.s01_genome_probe \
  --series ID1 --series ID2 --series ID3 --confirm-authorized \
  --null-runs 20 --detail-out "$HOME/s01b-probe-detail.local.json" > ../s01b-probe.json
```

Probe parameters (provisional research settings, not tactical thresholds): 2–4 ability events, at
least two distinct players, same team, same round, active play only, 8-second total window, 4-second
maximum adjacent gap, support in at least 5 distinct rounds across at least 2 selected series. Ability
tokens are the supplement's documented `ability` ID for joined in-GRID casts. Events with identical
timestamps are kept as unordered groups. A pattern counts at most once per team-round. The null
baseline shifts each player's casts independently in time within the round (seeded and reproducible),
keeping each player's own rhythm but breaking cross-player alignment. Leave-one-series-out validation
reports whether candidates found in the other series reappear in the held-out series.

The detail file contains ability tokens and per-pattern support and is derived licensed content:
keep it outside the repository and do not share it with any AI service.

## What may be shared

Only `s01b-audit.json` and `s01b-probe.json` are designed for review. They contain counts, ratios,
quantiles, documented event-type labels, whitelisted quality/slot labels, and schema key paths. They
contain no series, game, team, player, or event IDs, names, maps, patches, or ability tokens. The owner
should still read them before sharing. Do not share the selector output or the probe detail file. Do
not paste any output into Junie until its AI privacy settings are verified; until then, record results
in the template below by hand.

## Results template (to be filled from local runs)

| Metric                                                       | Source field                                                           | Result      |
| ------------------------------------------------------------ | ---------------------------------------------------------------------- | ----------- |
| Selected series / valid games                                | `series_count`, `replay.games.by_status`                               | Not yet run |
| Rounds / eligible rounds                                     | `replay.rounds.round_count`, `eligible_round_count`, `status_counts`   | Not yet run |
| Actor and team resolution                                    | `replay.actor_team_resolution`                                         | Not yet run |
| Ability casts by phase / eligible active casts               | `replay.ability_casts`                                                 | Not yet run |
| Duplicate event IDs, rollbacks                               | `replay.integrity`                                                     | Not yet run |
| Unique supplement join coverage (all / eligible)             | `supplement.unique_join.feed_event_coverage`, `eligible_cast_coverage` | Not yet run |
| Same-team distinct-player gap quantiles and share within 4 s | `replay.timing_seconds`                                                | Not yet run |
| Comparable team/map/side coverage                            | `comparability`                                                        | Not yet run |
| Candidate patterns (observed vs. null mean/max, empirical p) | `summary.candidate_pattern_count`, `summary.null_baseline`             | Not yet run |
| Team-specific candidates                                     | `summary.team_specific_candidate_count`                                | Not yet run |
| Held-out validation practical / replication rate per fold    | `summary.held_out_validation`                                          | Not yet run |

## Decision rule (proposed before any results; owner approval pending)

- **GO** for S02 if, in the selected sample: eligible rounds ≥ 50% of rounds; team resolution
  `agree`/`roster_only`/`state_only` ≥ 95% with no unexplained conflicts; eligible-cast unique
  supplement coverage ≥ 80%; at least one team-specific candidate with support in ≥ 5 rounds across
  ≥ 2 series; observed candidate count above the null maximum; and held-out validation practical with
  some replication.
- **CONDITIONAL GO** if the data quality conditions hold but recurrence is weak, the sample is too
  small for held-out validation, or any field-name assumption needs a fix and a re-run.
- **NO-GO** for the evidence-backed genome MVP with this data if eligible rounds, team resolution, or
  supplement coverage are far below these levels after field names are confirmed, or no candidates
  exceed the null baseline in a reasonable comparable sample. Scope changes require human review and
  should preserve the genome-first direction.

These thresholds are proposed judgement calls for a feasibility gate, written before any local
result exists and subject to owner approval; they are not statistical
standards. Even a GO shows only that ability casts co-occur repeatedly in time; it does **not** show
intentional coordination, causal effect, or tactical value.

## Organizer clarifications still needed

1. Whether the public YouTube demo and any public web demo may show derived pattern visuals and
   aggregate statistics, and whether they may remain public after the licensed period ends.
2. Whether a hosted demo may load derived (non-raw) pattern data during judging, and where it may be
   stored.
3. Whether “when the hackathon ends” in the GRID license means the published judging end
   (February 3, 2027, 3:00 PM PT) or a later date such as winner announcement.
4. Whether small evidence excerpts (for example, a round timeline for one pattern) count as permitted
   "small excerpts" for judges.

## Current decision

**CONDITIONAL GO.** The owner has confirmed registration, license acceptance, local access, and
storage. Local validation has not been run, and no recurrence, coverage, or insight result exists.
Junie's AI privacy settings and the MIT copyright holder remain open. Do not start S02 until the owner
runs this procedure and a human reviews the shareable results.
