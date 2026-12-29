# GRID Data Audit

**Review date:** 2026-12-29  
**Scope:** Public-source and compliance review plus a synthetic-only local audit helper.  
**Decision:** **CONDITIONAL GO** for the genome-first MVP concept; **not** approval to process the
local dataset or to implement production analytics.

## Decision and evidence boundary

The public GRID documentation describes event feeds with per-event ability-use events, event IDs,
timestamps, series/game/round context, and an ability supplement joined to GRID ability events. This
is enough to justify a controlled feasibility test. It does not demonstrate that any selected local
series contains complete, correctly joined data or enough repeated multi-player sequences to support
the proposed product.

No local GRID feed, metadata table, or ability supplement was opened or processed for this audit. No
teams, maps, matches, rounds, invalid sessions, join rates, tactical patterns, or insights have been
locally observed. The conclusions below distinguish published documentation from unverified local
facts.

## Compliance review

### Participant authorization and dataset license

- The GRID starter license applies to a registered, eligible hackathon participant. Public dataset
  availability is not proof that this project owner or every intended collaborator is authorized.
  Individual registration, eligibility, the applicable license acceptance, and the authorization for
  the local clone remain **unverified**.
- The license is proprietary and limited to building, testing, demonstrating, submitting, and judging
  the hackathon project during the defined Hackathon Period. It bars commercial use and redistribution
  of the data or derivatives that retain or permit reconstruction of it.
- The license defines the Hackathon Period as beginning when access is granted and ending when the
  hackathon ends, including judging. The Official Rules give the Judging Period as **January 27,
  2027, 3:00 PM Pacific Time through February 3, 2027, 3:00 PM Pacific Time**. Therefore, for an
  eligible participant with valid access, the reviewed terms allow the licensed data to be used and
  stored during the judging period, through its stated end. Confirm with the organizer if the license's
  phrase “when the hackathon ends” is intended to extend beyond the published judging end.
- When the license ends, use must stop. The reviewed license says copies need not be deleted unless
  Cloud9 requests deletion in writing; that retention clause is not permission for continued use,
  public access, or redistribution after the period.

### Permitted outputs and public availability

The license expressly allows showing the project and results, statistics, charts, and other outputs
to hackathon judges/organizers and presenting them at hackathon demos/events. It allows only small
data excerpts reasonably necessary for a submission. The starter README separately says charts,
screenshots, and aggregate results are fine to commit. This does not allow raw data or derivatives
that retain or permit reconstruction of licensed content.

The official submission requires a public YouTube demo. The interaction between that public,
potentially post-period video, public hosting, the license's judge/demo output permission, and the
README's aggregate-output allowance is not explicit enough to treat as permission to publish raw or
reconstructable detail or to keep a data-backed service running after the licensed period. Obtain
written organizer/Cloud9 guidance before publishing detailed outputs or leaving a data-backed demo
available after judging. Non-reconstructable charts/screenshots/aggregates are expressly described as
safe to commit in the starter README; do not extend that to raw records or reconstructable derivatives.

### AI privacy and Junie

- The GRID license permits project-only AI processing only under compliant service terms, prohibits
  redistribution, and requires any offered input-retention or training opt-outs to be enabled.
- The current [JetBrains AI Terms v2.1 for AI Assistant/Junie](https://www.jetbrains.com/legal/docs/terms/jetbrains-ai-service/2.1/2.1.pdf),
  effective September 30, 2025, state that JetBrains and its AI subcontractors will not use inputs,
  data, outputs, or suggestions to train language models under the terms. The terms also permit
  subcontractor processing and limited-period monitoring/storage for security purposes.
- The [JetBrains AI Platform Terms v3.0](https://www.jetbrains.com/legal/docs/terms/jetbrains-ai-service/upcoming/upcoming.pdf),
  effective July 7, 2026, apply to specified customer categories/agreements for JetBrains AI, Air, and
  related referenced services. The owner's accepted agreement and exact Junie execution context are
  unknown; neither terms set establishes zero retention for this session.
- The [JetBrains Product Data Collection and Usage Notice, version 1.6](https://www.jetbrains.com/legal/docs/terms/product_data_collection)
  (updated 2026-07-07) describes “detailed code-related data” as including the full text of LLM inputs
  and responses. For individual non-commercial IDE licenses this collection is enabled by default
  unless the user opts out; commercial/trial/EAP and free community license categories generally
  require consent. The related [FAQ](https://www.jetbrains.com/legal/docs/terms/product_data_collection_faq/)
  (updated 2025-12-16) says collected detailed data is retained for one year and may be used to train
  JetBrains models after explicit opt-in. Preferences are per IDE/machine and are separate from AI
  service terms; verify both applicable settings. A no-training service term alone does not establish
  that detailed-data retention is disabled.
- The exact Junie service/account terms, license category, region, account-level settings, and any
  session-level retention controls available to this owner have **not** been checked. No GRID data or
  derivatives may be sent to Junie or another AI service until those exact terms and settings are
  verified and the GRID-required opt-outs are enabled.

### Other compliance blockers

- On 2026-12-29 the owner stated hackathon registration/eligibility, GRID license acceptance, and
  authorized local access, and approved the sibling external clone for storage. This is an owner
  attestation recorded in [S01B Local Validation](S01B_LOCAL_VALIDATION.md); Junie did not verify it.
- Written permission for a public demo or continued public availability of derived outputs has not
  been established.
- Riot's general developer policy was reviewed previously; this S01 desk audit does not resolve the
  separate VALORANT-specific policy, registration, trademark, or public-hosting review.
- The repository's MIT license remains a draft pending owner approval of its holder and terms.

## Publicly documented inventory and audit procedure

The starter README documents `val/series.csv`, one `val/events_{seriesId}_grid.jsonl.zst` feed per
VALORANT series, `val-ability-supplements/`, and six metadata tables in `meta/`. It reports 857
VALORANT series feeds and 856 ability supplements. These are public README inventory counts, not
verified counts from the local clone. See [Field Inventory](FIELD_INVENTORY.md) for field-level
status and caveats.

After the owner confirms participant eligibility, current license acceptance, and approved handling,
the helper can inspect up to five series selected from the local index. It streams the selected feed
and matching supplement, streams `meta/games.csv` while aggregating only matching `title=val` rows,
does not write decompressed copies, makes no network requests, and emits aggregate counts, documented
event-type labels, known quality/slot categories, selected-series
game/map/team/session-validity counts, and filtered schema key paths. It does not emit series IDs,
names, event IDs, player IDs, map names, team names, or payload values. It cannot establish
authorization; `--confirm-authorized` is only the owner's explicit local attestation.

S01B extended the helper with same-team timing, round/side/phase replay, rollback and duplicate-ID
handling, unique supplement joins, actor/team resolution, and cross-series comparability, and added
a metadata-only sample selector and an exploratory genome probe. The owner-run procedure and exact
commands are in [S01B Local Validation](S01B_LOCAL_VALIDATION.md); run scripts as modules from the
repository root (for example `python -m scripts.s01_grid_audit`).

The data root must resolve outside the project repository. Review the aggregate output locally and
keep it out of Junie/other AI services until their exact privacy settings are verified. The helper is
not a production ingestion pipeline; sample selection is a separate metadata-only helper whose output
stays local. Neither infers that close timestamps mean intentional coordination.

## Local audit status and next gate

| Check                                                                                    | Status                                                                      |
| ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Current public rules, GRID starter README, agent instructions, and GRID license reviewed | Source-reviewed 2026-12-29                                                  |
| Judging end compared with GRID license period                                            | Source-reviewed; use through judging is permitted for eligible participants |
| Owner eligibility and local authorization                                                | Owner-attested 2026-12-29 (not independently verified)                      |
| Junie/AI account settings and retention opt-outs                                         | **Unverified; no GRID input permitted**                                     |
| Local series/team/map/round inventory                                                    | **Not inspected**; owner-run S01B procedure prepared                        |
| Event ordering, invalid sessions, field availability                                     | **Not locally verified**                                                    |
| Ability supplement join and frame quality                                                | **Not locally verified**                                                    |
| Real recurring sequence or coaching insight                                              | **None observed or claimed**                                                |

Proceed to an owner-run, minimal local audit only after participant authorization and local handling
are confirmed. AI account settings are a separate gate: no GRID content may be sent to an AI service
until its exact terms/settings and required opt-outs are verified. S01 is **not complete for
implementation approval** until local evidence and a human review confirm feasibility. Do not start
production ingestion, pattern discovery, or the product UI from this document alone.

## Sources

- [Official Rules](https://cloud9.devpost.com/rules) — judging dates and event terms.
- [Submission specifics](https://cloud9.devpost.com/details/submission-specifics) — Category 1 and
  submission requirements.
- [GRID starter README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) — public
  inventory/schema notes.
- [GRID agent instructions](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/AGENTS.md)
  — safe handling and audit guidance.
- [GRID license](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md)
  — permitted use and outputs.
- [JetBrains AI Terms v2.1 for AI Assistant/Junie](https://www.jetbrains.com/legal/docs/terms/jetbrains-ai-service/2.1/2.1.pdf),
  [JetBrains AI Platform Terms v3.0](https://www.jetbrains.com/legal/docs/terms/jetbrains-ai-service/upcoming/upcoming.pdf),
  [Product Data Collection and Usage Notice v1.6](https://www.jetbrains.com/legal/docs/terms/product_data_collection),
  and [detailed-data FAQ](https://www.jetbrains.com/legal/docs/terms/product_data_collection_faq/).

This is a technical compliance summary, not legal advice. Recheck live sources and obtain written
clarification where terms do not clearly cover the intended use.
