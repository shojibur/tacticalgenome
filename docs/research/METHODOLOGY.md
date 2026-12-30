# Methodology

## Current status

The initial TacticalGenome product path is implemented: a local builder creates an evidence-linked
pattern artifact, FastAPI serves filtered graph/evidence/brief data, and the web app presents a 3D
explorer with a readable 2D alternative, evidence timeline, variation comparison, and Intelligence
Brief. The product and browser journey have been checked with clearly labelled synthetic data. This
does not validate the method on real GRID data or establish a real tactical finding; no real GRID
feed, supplement, or result was inspected by Junie for this work.

## Product pattern method

The initial product implementation is in `scripts/genome_build.py` and reuses replay and eligibility
logic from `scripts/s01_grid_replay.py` and pattern enumeration from
`scripts/s01_genome_adaptive.py`.

1. **Eligibility and grouping.** The replay layer classifies rounds and excludes rolled-back rounds
   or games, invalid or unknown-validity sessions, rounds without required live/winner/side context,
   and casts outside active play. A cast must have a usable event ID and timestamp, and its player
   must resolve to a team without roster/full-state ambiguity or conflict. Events are grouped by
   team and round, keeping opponents and separate rounds apart. Cast offsets are measured from the
   round's live-play start; freeze-time casts are not included.
2. **Tokens and evidence.** The product builder uses ability tokens joined from the ability
   supplement for pattern discovery. Supporting event records retain the event, player, agent,
   ability/slot labels when available, timing, series/round/map/side context, and outcome context.
   Position fields are included only when present in the supplement and retain their quality label;
   these are interpolated caster positions, not ability landing positions or reconstructed movement.
3. **Candidate patterns.** Within each same-team, same-round stream, the selected method enumerates
   partial-order patterns of 2–4 ability events involving at least two distinct players. Events
   within one second of the first event in a timing group are represented as an unordered group;
   groups remain ordered relative to one another. The default total window is 8 seconds and the
   default maximum gap between adjacent events is 4 seconds. The builder can instead reuse a
   selected partial-order configuration from an external S01C summary or accept explicit supported
   parameters. S01C explored windows of 4, 8, 12, 15, and 20 seconds; adjacent-gap caps of 2, 4,
   and 8 seconds; and support cutoffs of 3, 5, and 10 rounds. That sweep is exploratory and is not
   equivalent to independent validation.
4. **Support and representative evidence.** A pattern must meet the configured minimum number of
   distinct supporting rounds (default 3) and supporting series (default 2). Support is counted
   once per series-round, not once per matching combination. When a pattern occurs more than once
   in one round, the builder keeps the matching occurrence with the shortest span as its displayed
   evidence for that round. This is a representative occurrence rule, not a claim that it is the
   most tactically important execution.
5. **Null comparison.** The artifact's team-level null baseline circularly shifts player event
   times within each team-round and recounts qualifying candidates; the default is 20 runs with
   seed `20260112`. The artifact reports the null mean, maximum, and empirical tail probability
   using the observed candidate count. This is a simple temporal null, not a model of every factor
   that could explain event co-occurrence.
6. **Presentation and outcome context.** The API filters graph, occurrences, and brief findings by
   team, map, and side. The brief ranks findings by round support, then series support, and compares
   supported-round outcomes with the selected team's eligible-round baseline. Rates include Wilson
   95% intervals. The UI links findings to supporting event timelines and summarizes timing/context
   variation across series, maps, and sides.

## Interpretation and limitations

- Temporal co-occurrence does not establish intentional coordination, tactical value, or causation.
  Outcome differences are descriptive associations, not evidence that a pattern caused a win.
- The builder's sample is selected from local metadata (up to three teams and up to five series per
  team by default); this is not a representative census of all teams, maps, patches, or play.
- Pattern support and the brief's outcome intervals do not account for all selection effects or
  multiple comparisons. In particular, map/side filters do not recompute the artifact-wide null
  baseline. The brief's interval-separation flag is descriptive, not a significance test.
- Small samples, incomplete/ambiguous event fields, missing supplements, and uneven team/map/side
  coverage can change what is discoverable. S01C's exploratory Holm adjustment and held-out-series
  check are separate feasibility analyses; they do not turn an exploratory selected configuration
  into a validated tactical claim.
- Synthetic fixtures and the local demo are labelled `SYNTHETIC`; their planted patterns are test
  material, not observations or evidence about VALORANT teams.
- Real GRID processing remains owner-run and must use authorized data outside the repository. Any
  real-data results, local feasibility outcome, and permitted public outputs require the applicable
  human review; no such real-data product finding is reported here.

Every future insight must show evidence and sample context, selection criteria, uncertainty,
missingness, temporal scope, and limitations. Observed events, inferred relationships, interpolated
positions, and synthetic examples must remain distinguishable. Do not invent missing events,
movements, or ability landing points.
