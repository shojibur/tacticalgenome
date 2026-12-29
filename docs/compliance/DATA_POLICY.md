# Data Policy

## Status and source basis

No local GRID feed, metadata table, or ability supplement was opened or processed for this review; no
GRID data files are included in this repository. On 2026-12-29, the public GRID hackathon starter
repository's `README.md`, `AGENTS.md`, and `LICENSE.md` were reviewed. Those documents publish a
schema overview and a proprietary, limited hackathon-use license; they do not prove this project's
participant eligibility, local authorization, or compliance with every handling requirement. An
authorized owner-run local audit and human review remain required before S02 data implementation.

Sources: [starter README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/README.md),
[agent instructions](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/AGENTS.md),
and [data license](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md).
The license and applicable event rules control; this summary is not legal advice.

## Verified license boundaries

The reviewed license grants eligible hackathon participants a limited, revocable license to use the
data for building, testing, demonstrating, submitting, and judging their project during the
Hackathon Period only. It prohibits commercial use and redistribution of the data or derivatives
that retain or allow reconstruction of its content. Do not commit the starter repository, raw or
decompressed feeds, metadata copies, or derived data containing/reconstructing licensed content.
The license expressly permits showing project results, statistics, charts, and other outputs to
hackathon judges/organizers and presenting them in hackathon demos/events; only small data excerpts
reasonably necessary to demonstrate the project may be included in a submission. The starter README
also says charts, screenshots, and aggregate results are fine to commit. These allowances do not
permit raw data or derivatives that retain or allow reconstruction of the licensed content. Public
hosting of a data-backed demo and the duration of a public video are not expressly resolved by the
reviewed sources; seek written clarification before publishing detailed or potentially
reconstructable outputs.

The Official Rules publish the Judging Period as January 27, 2027, 3:00 PM Pacific Time through
February 3, 2027, 3:00 PM Pacific Time. The GRID license defines its Hackathon Period to include
judging, so an eligible participant with valid access may use and store the data throughout that
published judging period. Confirm with Cloud9/organizers whether “when the hackathon ends” means a
later date than the published judging end. When the licensed period ends, use must stop. Copies need
not be deleted unless Cloud9 requests it in writing, but that is not permission for continued use,
public access, or redistribution.

AI tools may process the data only for the project and may not redistribute it. Use tools whose
terms do not give providers rights to publish, redistribute, or train on the data. If a tool offers
an input-retention or model-training opt-out, enable it before sending GRID content to that service.

The current [JetBrains AI Terms v2.1 for AI Assistant/Junie](https://www.jetbrains.com/legal/docs/terms/jetbrains-ai-service/2.1/2.1.pdf),
effective September 30, 2025, state that JetBrains and its AI subcontractors will not use inputs,
data, outputs, or suggestions to train language models under the terms. They also allow
subcontractor processing and monitoring/storage for a limited period for security purposes. The
[JetBrains AI Platform Terms v3.0](https://www.jetbrains.com/legal/docs/terms/jetbrains-ai-service/upcoming/upcoming.pdf),
effective July 7, 2026, cover JetBrains AI/Air/other referenced services for specified customer
categories and accepted agreements; the exact terms applicable to a Junie-in-Air session depend on
the owner's customer category and account agreement. Neither source establishes zero retention for
this owner's session.

The [Product Data Collection and Usage Notice v1.6](https://www.jetbrains.com/legal/docs/terms/product_data_collection),
updated July 7, 2026, describes detailed code-related data as including full LLM inputs and responses;
its availability and defaults vary by license category. For individual non-commercial IDE licenses,
detailed-data collection is enabled by default unless the user opts out; commercial, trial/EAP, and
free community license categories generally require explicit consent. Preferences are configured per
IDE and machine and are not linked to the JetBrains Account. The [related FAQ](https://www.jetbrains.com/legal/docs/terms/product_data_collection_faq/),
updated December 16, 2025, says collected detailed data is retained for one year and may be used to
train JetBrains models when the user explicitly opts in. This IDE data-sharing control is distinct
from JetBrains AI Terms; verify both applicable service and product settings. Do not opt in for GRID
inputs without written confirmation that the GRID license permits that collection/training.

The owner's applicable Junie service/account terms, license category, region, account-level setting,
and any session-level retention controls have not been verified. Do not provide GRID data or derived
content to Junie or another AI service until the exact terms and settings are checked and any GRID-
required opt-outs are enabled.

## Evidence labels and analytical limits

- **Observed:** supplied by an authorized source, with source reference and original field semantics
  preserved.
- **Inferred:** a relationship or interpretation derived from observations; document the method,
  uncertainty, and evidence links.
- **Interpolated:** a value estimated between observations; disclose the method and never imply it was
  directly observed. The starter documentation describes the ability supplement's caster position,
  aim, and velocity at cast time as interpolated from movement samples; these are not ability landing
  locations.
- **Synthetic:** generated test/display material; label it clearly and never present it as a real
  match event.

Never invent ability landing locations, missing player movement, or match events. A missing value
must remain missing unless a future, disclosed method estimates it with permission. Observational
associations do not prove causation or guarantee victory.

## Storage, access, and publication

- Keep the starter data repository outside this project and point to it via `STL_DATA_DIR` only after
  owner-confirmed eligibility, current authorization, and handling. The optional example path is
  documented in `.env.example`; do not clone data into the project directory.
- `stl-hackathon-2026-grid-starter/`, `data/raw/`, `data/processed/`, and common analytical file
  formats including SQLite and DuckDB are ignored and checked by repository safety tooling. This is
  defense in depth, not permission to store restricted material in the project.
- Do not commit licensed data, content-bearing derivatives, credentials, personal information,
  private development logs, or unapproved exports.
- Before analysis, document authorized people, approved machine/storage, encryption, retention and
  deletion, backup/log exclusions, and judge/demo publication boundaries.
- Review staged changes and repository history before publishing; never rely on filename patterns
  alone.

## S01 audit gate

S01 desk research does not prove participant eligibility, local data authorization, or account-level
privacy settings. Before reading a local sample, confirm current participant eligibility, the
applicable license/access authorization, storage/retention handling, and a representative series
selected from the local index. A local-only owner-run audit does not send its inputs to an AI service;
do not use Junie or another AI service on GRID content until the exact applicable terms/settings and
required opt-outs are verified. If a permission or publication boundary is unclear, stop and request
written clarification. Store only shareable aggregate audit conclusions in public docs; keep
restricted contracts and payloads private. No production ingestion or S02 work begins before the
local audit and human review are complete.
