# S01B — Local GRID Feasibility Validation

**Prepared:** 2026-12-29; one-command runner updated 2026-12-30.

**Status:** The owner-approved thresholds and S01C adaptive analysis are implemented in the one-command
runner and tested with synthetic fixtures. **No GRID data or local output has been supplied to or seen
by Junie.** The owner reports an initial exact run passed primary quality gates but found no qualifying
patterns; the adaptive report has not yet been run/reviewed. Feasibility remains **CONDITIONAL GO**.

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

The audit and probe are disposable feasibility aids, not the S02 ingestion pipeline or discovery
engine. They stream `.zst` files without writing decompressed copies. The one-command runner makes a
network request only when `--clone` is explicitly supplied and the external clone is absent; sparse
checkout includes only the metadata indexes and selected series files. Data and output paths inside
the repository are refused.

| Script                           | Reads                                                                      | Output                                                                      |
| -------------------------------- | -------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `scripts/s01_select_sample.py`   | `val/series.csv`, `meta/games.csv` only                                    | **LOCAL ONLY** ranked candidates with series IDs, team names, maps, patches |
| `scripts/s01_grid_audit.py`      | Selected feeds, supplements, `meta/` CSVs                                  | Counts-only JSON; no IDs, names, maps, or tokens                            |
| `scripts/s01_genome_probe.py`    | Selected feeds, supplements, `meta/` CSVs                                  | Counts-only JSON; optional **LOCAL ONLY** detail file outside the repo      |
| `scripts/s01_grid_replay.py`     | Shared replay logic (not run directly)                                     | —                                                                           |
| `scripts/s01_feasibility.py`     | Selects a sample, then runs audit, exact probe, and S01C adaptive analysis | External reports; terminal prints only aggregate counts and verdict         |
| `scripts/s01_genome_adaptive.py` | Compares sequence, token, and context alternatives                         | Aggregate diagnostic matrix plus **LOCAL ONLY** selected-pattern details    |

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

The runner checks documented CSV header names only (not metadata rows) before selection. If names are
missing, it reports those schema names in the local summary and stops before opening any feed.

## One-command procedure (owner-run, outside the AI session)

```bash
cd /path/to/tacticalgenome
uv run --frozen --extra analytics python -m scripts.s01_feasibility --confirm-authorized --clone
```

Install the project's locked dependencies first if they are not already available:
`uv sync --frozen --extra analytics --group dev`. The command checks only index headers before reading
metadata. With `--clone`, it sparsely clones the official starter if absent, starts with the three
metadata/index CSVs, selects 3–5 valid comparable series (favoring no 1 Hz movement series), then
checks out only the selected feeds and supplements. It streams those compressed files; it does not
download or decompress the full corpus. Omit `--clone` for an existing external Git clone. Add
`--team "TEAM" --map "MAP"` to filter, `--max-series 3` to select the minimum sample, or `--null-runs`
to change the default 20 reproducible null simulations.

The default output location is `../tacticalgenome-local/s01b/<UTC timestamp>/`. `--out` or
`TG_LOCAL_OUT` may select another external directory. The command refuses paths inside the repository
or output directories overlapping the dataset clone. Local output files are created with restricted
permissions; the selector result and pattern-token detail are **LOCAL ONLY**. Terminal output contains
only aggregate counts/ratios, gates, and a verdict—review it on your machine, but do not paste it into
Junie until its AI privacy settings are verified.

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

## S01C adaptive feasibility probe

The owner reported that the initial exact probe passed the primary data-quality gates but found no
qualifying candidates. No GRID output was shared with Junie, so the exact counts and root cause remain
unverified here; the initial zero-candidate null and the legacy holdout's `min_series + 1` requirement
are explicitly reported rather than treated as evidence against the concept.

The same one-command runner now writes `adaptive.json` with an anonymous diagnostic funnel and all
exploratory counts. It compares contiguous exact and 1-second timing-tolerant sequences, non-contiguous
ordered subsequences, and partial-order action groups; each is evaluated with ability-ID and whitelisted
slot token views, windows 4/8/12/15/20 seconds, adjacent gaps 2/4/8 seconds, and support in 3/5/10
distinct rounds. The funnel reports eligible casts, tokenization loss, temporally eligible combinations,
cross-player combinations, distinct patterns, round support, two-series support, broad team candidates,
and stricter team/map/round-side candidates. Support is counted once per distinct team-round.

The newest one of 3–4 selected series or two of 5 are reserved for holdout. Parameter selection uses
only the remaining series; exploration tests receive Holm adjustment across non-degenerate tested
configurations. One selected configuration is then tested on held-out series against per-player
circular-shift nulls, using candidate-supporting round counts. The held-out test is the independent
validation of the exploration-selected parameters; no parameter is selected from held-out results.
`adaptive-detail.local.json` contains selected pattern tokens and context aliases and is LOCAL ONLY.
This analysis remains exploratory; temporal co-occurrence does not establish intent, causation, or
tactical value. It does not change the owner-approved S01B GO thresholds or verdict.

## What may be shared

The runner's terminal summary and aggregate `audit.json`, `probe.json`, and `adaptive.json` reports are
designed for review. They contain counts, ratios, quantiles, documented event-type labels, whitelisted
quality/slot labels, and schema key paths, not series, game, team, player, or event IDs, names, maps,
patches, or ability tokens. The owner should still review them against current terms before sharing.
Never share `selection.local.json`, `probe-detail.local.json`, or `adaptive-detail.local.json`. Do not
paste any result into Junie until its AI privacy settings are verified; until then, record only
aggregate figures in the template below by hand.

## Results template (to be filled from local runs)

| Metric                                                       | Source field                                                           | Result                                        |
| ------------------------------------------------------------ | ---------------------------------------------------------------------- | --------------------------------------------- |
| Selected series / valid games                                | `series_count`, `replay.games.by_status`                               | Not yet run                                   |
| Rounds / eligible rounds                                     | `replay.rounds.round_count`, `eligible_round_count`, `status_counts`   | Not yet run                                   |
| Actor and team resolution                                    | `replay.actor_team_resolution`                                         | Not yet run                                   |
| Ability casts by phase / eligible active casts               | `replay.ability_casts`                                                 | Not yet run                                   |
| Duplicate event IDs, rollbacks                               | `replay.integrity`                                                     | Not yet run                                   |
| Unique supplement join coverage (all / eligible)             | `supplement.unique_join.feed_event_coverage`, `eligible_cast_coverage` | Not yet run                                   |
| Same-team distinct-player gap quantiles and share within 4 s | `replay.timing_seconds`                                                | Not yet run                                   |
| Comparable team/map/side coverage                            | `comparability`                                                        | Not yet run                                   |
| Legacy exact candidates (observed vs. null mean/max)         | `probe.json`                                                           | Owner reports 0 candidates; counts not shared |
| Adaptive funnel and tested configurations                    | `adaptive.json`                                                        | Not yet run                                   |
| Adaptive selected method / team-map-side support             | `adaptive.json`, `selected_configuration`                              | Not yet run                                   |
| Held-out replicated candidates / supported rounds / null p   | `adaptive.json`, `held_out_validation`                                 | Not yet run                                   |

## Owner-approved decision rule (2026-12-30)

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

These are owner-approved judgement calls for this feasibility gate, not statistical standards. Missing
index columns prevent feed processing and produce **CONDITIONAL GO** pending schema review. A low
quality share below the NO-GO floor produces **NO-GO**; an absent or inconclusive null baseline remains
conditional rather than being treated as a successful test. Even a GO shows only that ability casts
co-occur repeatedly in time; it does **not** show intentional coordination, causal effect, or tactical
value.

## Organizer clarifications still needed

1. Whether the public YouTube demo and any public web demo may show derived pattern visuals and
   aggregate statistics, and whether they may remain public after the licensed period ends.
2. Whether a hosted demo may load derived (non-raw) pattern data during judging, and where it may be
   stored.
3. Whether “when the hackathon ends” in the GRID license means the published judging end
   (February 3, 2027, 3:00 PM PT) or a later date such as winner announcement.
4. Whether small evidence excerpts (for example, a round timeline for one pattern) count as permitted
   "small excerpts" for judges.

## S01C run command

Use the same one-command invocation above; the adaptive stage defaults to 20 exploration null runs
and 100 held-out null runs. These can be controlled with `--adaptive-null-runs N` and
`--held-out-null-runs N`. `adaptive.json` is aggregate-only but remains licensed local output; review
the current GRID terms before sharing it. Do not share `adaptive-detail.local.json`.

## Current decision

**CONDITIONAL GO.** The owner has confirmed registration, license acceptance, local access, and
storage and approved the feasibility thresholds on 2026-12-30. The owner reports that initial local
quality gates passed but the exact probe had no qualifying candidates; detailed local counts remain
on the owner's machine and have not been independently reviewed here. The adaptive analysis has only
been tested synthetically by Junie. The owner must rerun the one-command runner outside the AI session,
review the aggregate results, and obtain human approval before recommending S02. Junie's AI privacy
settings and the MIT copyright holder remain open.
