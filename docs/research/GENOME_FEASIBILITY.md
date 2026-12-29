# Tactical Genome Feasibility

**Review date:** 2026-12-29  
**Basis:** Public GRID schema/license documentation only; no local match data inspected.  
**Overall decision:** **CONDITIONAL GO** for the genome-first MVP research direction. This is not a
claim that a real insight or recurring pattern has been found.

The Category 1 submission page permits entrants to build their own pro-tier scouting innovation;
TacticalGenome's genome-first approach is our design choice, not an official requirement. The
published schema shows enough structural information to justify an authorized sample audit. Actual
data quality, repetition, authorization, and judge-safe output remain unverified.

## Capability assessment

| Capability                                      | Required fields                                                                                 | Published availability                                                                                                                          | Data quality known from docs                                                                                       | Limitations                                                                                                                             | Feasibility |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| **A. Recurring multi-player ability sequences** | `player-used-ability`, event IDs, distinct player IDs, ability identity, series/game/round/team | Ability-use event and actor/target model documented; supplement gives ability, player/game IDs, and a join to event IDs                         | Supplement contains 856 series files; some casts are not in GRID; 58 invalid series are reported across both games | Local actor IDs, in-round coverage, supplement join rate, match-time player/team/agent mapping, and repeated support are unknown        | **Partial** |
| **B. Relative timing between player actions**   | Per-action timestamps, ordering, session boundaries, player IDs                                 | `occurredAt` per envelope, `sequenceNumber` order, and supplement `occurred_at` documented; all events within an envelope share the same moment | Supplement time is documented as identical to the event envelope time; actual precision/clock anomalies unverified | No total order within same-time envelope events; timestamps do not prove coordination or intent                                         | **Partial** |
| **C. Tactical sequence variations**             | Canonical action tokens, offsets, round/team/side context, multiple series                      | Ability identity/slot, timestamps, series/game grouping, and metadata indexes are documented                                                    | 857 VALORANT series reported in README; usable match/round counts and contextual completeness unknown              | Sufficient repeated occurrences, patch comparability, stable IDs, and variation signal not demonstrated                                 | **Partial** |
| **D. Player-role and agent relationships**      | Player IDs, agent/character, team/side at event/round time, roster/patch context                | Player state includes character; player/team/roster/character metadata tables and supplement player IDs documented                              | Latest/other names and rosters exist in metadata; event-time mapping quality unverified                            | Latest roster may not be historical; sides swap at halftime; “role” is not assumed to be a supplied field                               | **Partial** |
| **E. Round outcome associations**               | Round assignment, round winner/outcome, valid game/session status, context                      | Round segments/full states and `team-won-round` event are documented; `games.csv` includes `session_valid`                                      | 58 invalid series are reported; precise event-to-round/outcome linkage not locally checked                         | Observational association only; outcomes may be confounded by map, side, economy, agent composition, and opponent response              | **Partial** |
| **F. Cross-match pattern comparison**           | Stable series/team/game identities, consistent event tokens, multiple comparable matches        | One feed per series, series index, and metadata lookup tables are documented                                                                    | README reports 857 VALORANT feeds, three feeds with two sessions, and 58 invalid series across both games          | Which series are relevant/comparable, valid and sufficiently populated is unknown; cannot count support from README totals              | **Partial** |
| **G. Evidence-linked 3D visualization**         | Event references, sequence graph, optional per-cast spatial fields, map transform               | Event IDs/types/times support evidence references; supplement documents interpolated caster position/aim/velocity                               | Position quality varies; 1 Hz series are documented alongside typical 5 Hz sampling                                | Caster coordinates are not landing locations; exact map transforms, complete positional coverage, and 3D scene semantics are unverified | **Partial** |

No capability is marked “supported” because there is no authorized local sample audit. “Partial” means
the public schema describes relevant fields, but the stated end-to-end capability still depends on
local validation or unavailable context.

## Conditional GO gates

Proceed with a minimal local feasibility audit only when owner authorization and local handling are
confirmed. AI handling and publication have separate gates:

1. Owner confirms participant eligibility, the current GRID license, and authorized access/use for
   the selected local series.
2. No GRID data is sent to any AI service until its exact terms/settings and required
   training/retention opt-outs are verified. This is not a prerequisite for an owner-run local-only
   audit that does not expose inputs or outputs to an AI service.
3. One or more representative, valid series can be selected from the published local index without
   scanning the corpus. Audit session boundaries, IDs, timestamps, ability joins, round linkage,
   side, team, agent, and missingness.
4. The selected data supports a prespecified minimum of repeated 2–4-action sequences across distinct
   players and multiple independent series, with enough context and evidence to explain uncertainty.
5. Cloud9/organizer clarifies whether proposed public demo/video hosting and persistence of outputs
   are permitted.

If owner authorization fails, **NO-GO for local data processing**. If AI privacy settings are
unverified, **NO-GO for AI-assisted processing**, but an authorized owner may perform the isolated
local audit without AI. If the authorized data does not provide round-level grouping,
distinct-player identities, reliable action tokens, or enough cross-series support, **NO-GO for the
proposed evidence-backed genome MVP with that sample**; revise scope only with human review,
preserving the genome-first direction. Obtain organizer guidance before public demo/output publication.
A local sample audit and human review are required before S01 can approve S02 implementation.

## Evidence limitations

- Public starter counts are not sample counts; no team, map, match, round, ability, or outcome values
  were read from the local files.
- No pattern frequencies, sample support, confidence intervals, coaching insight, causal effect, or
  tactical conclusion is reported.
- Inferred sequence association is not evidence of intentional coordination. Supplement positions
  are interpolated caster states, not observed landing locations.
- Refer to [GRID Data Audit](GRID_DATA_AUDIT.md), [Field Inventory](FIELD_INVENTORY.md), and
  [Pattern Discovery Design](PATTERN_DISCOVERY_DESIGN.md) for gates and proposed methodology.
