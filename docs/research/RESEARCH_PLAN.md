# Research Plan

## S00 and S01 status

S00 did not access GRID match data, inspect a local sample, or make tactical claims. Public GRID
starter documentation and its license were reviewed on 2026-12-29. S00's technical foundation passed
owner review, and S01 public-source research is authorized. No local GRID feed, metadata table, or
supplement was opened, and no data was added to this repository. See the [data policy](../compliance/DATA_POLICY.md)
and [S01 plan](../milestones/S01.md).

## S01 dataset audit questions

The public-source S01 review answered the documented schema, license-period, and initial-methodology
questions. Before any local processing, the owner must verify access/eligibility and handling, then
answer the remaining sample-specific questions:

1. Is the user an eligible participant, is the Hackathon Period active, and what exact source/version
   and access authorization apply?
2. Which VALORANT/Game Changers series, tournaments, and dates are actually available and suitable
   for comparing recurring multi-player tactical sequences across matches?
3. Which team/map/player/agent/patch/side, round, ability, weapon/economy, time/order, position, and
   outcome-context fields are documented and present in the chosen sample? What are their units, IDs,
   event semantics, and missingness? Can multiple players' events be ordered within a round?
4. Does the ability supplement join correctly to cast events, and which positions are interpolated?
   Do not treat caster position as ability landing position.
5. What are the authorized users, machines, storage, encryption, retention/deletion, backup/log, and
   output/publication requirements?
6. Are local analysis, aggregation, charts, judge/demo use, video, public hosting, and redistribution
   allowed separately? Does a derivative contain or allow reconstruction of source data?
7. Does each AI service's policy permit the intended processing, and are all offered training and
   retention exclusions enabled before any data is shared with it?
8. Can one small authorized sample support multi-player sequence discovery and cross-match variation
   comparison without inventing fields, locations, movements, or coordination? Which utility-use or
   Operator fields are useful supporting context? What coaching questions cannot be supported?

## Audit method

- Use the published GRID README and agent/license documents as a reference, then verify the exact
  authorized local inventory and one sample after owner authorization. Start with the index/metadata;
  do not list, glob, or decompress the corpus to discover matches.
- Keep the data clone outside this repository, use `STL_DATA_DIR`, and stream only a small approved
  sample. Do not create persistent decompressed copies or send GRID content to an AI tool until its
  exact terms and required privacy settings are verified.
- Record source owner, license version/date, allowed purpose, eligible users, approved storage,
  retention/deletion, output permissions, and unresolved questions. Keep restricted contract and
  payload content private.
- Label observed, inferred, interpolated, and synthetic material separately; do not infer absent data
  is zero or invent landing locations or movement.
- Request written clarification and stop before ingestion if any right or handling requirement is
  unclear. A human reviewer must approve the local audit before later implementation.

## Other research

Review current VALORANT-specific Riot policies and product-registration guidance before public
release, in addition to the general Riot policy already reviewed. Select deterministic sequence and
graph methods only after S01 establishes field feasibility. Any future result must include a
reproducible procedure, evidence links, sample coverage, limitations, and human review; no causal
claims or guaranteed outcomes.
