# Data Policy

## S00 status and source basis

No GRID dataset has been cloned into this project, opened, or processed. On 2026-12-29, the public
GRID hackathon starter repository's `README.md`, `AGENTS.md`, and `LICENSE.md` were reviewed. Those
documents publish a schema overview and a proprietary, limited hackathon-use license; they do not
prove this project's participant eligibility, local authorization, or compliance with every
handling requirement. The S01 audit and human approval remain required before data access.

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
The license ends with the Hackathon Period; copies need not be deleted unless Cloud9 requests it in
writing, but they must no longer be used.

The license expressly permits showing project results, statistics, charts, and other outputs to
hackathon judges/organizers and presenting them in hackathon demos/events; only small data excerpts
reasonably necessary to demonstrate the project may be included in a submission. This is not a
general redistribution or post-event publication grant. Obtain written permission for uses beyond
the license and applicable official rules.

AI tools may process the data only for the project and may not redistribute it. Use tools whose
terms do not give providers rights to publish, redistribute, or train on the data. If a tool offers
an input-retention or model-training opt-out, enable it before processing any data. Junie's applicable
training/retention setting has not been verified here; do not provide GRID data to Junie or another AI
service until the required setting and service terms are confirmed.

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
  S01 approval. The optional example path is documented in `.env.example`; do not clone data into the
  project directory.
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

After S00 human review and explicit S01 approval, verify participant eligibility and the applicable
terms, confirm the AI privacy setting before any data is shared with an AI tool, and audit the
authorized dataset and sample. If a term or permission is unclear, stop and request written
clarification. Store only shareable audit conclusions in public docs; keep restricted contracts and
payloads private. No ingestion or S02 work begins before the handling plan and human approval are
complete.
