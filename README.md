# TacticalGenome

**Decode the DNA of team strategy.**

TacticalGenome is an early-stage, evidence-first tactical scouting project for professional
VALORANT. The long-term goal is to help coaches explore recurring, coordinated team patterns and
the evidence behind them. This repository contains the S00 foundation and S01 public-source research
artifacts, including a synthetic-tested owner-run audit helper. **It does not contain GRID data,
local match analysis, tactical discoveries, or predictions.**

## Current status

- Milestone: **S01 — GRID authorization and feasibility**. S00's technical foundation passed owner
  review; the public-source audit is documented, while owner authorization and local sample audit
  remain unverified. Human review is required before S02.
- GRID data: no local feed, metadata table, or ability supplement was opened or processed; no GRID
  files are included in this repository. Public starter documentation and license were reviewed on
  2026-12-29; local authorization and sample quality remain unverified.
- Tactical analysis: not implemented.
- Hackathon product direction (project design choice): genome-first discovery of recurring
  multi-player tactical sequences, evidence-linked pattern graphs, 3D exploration with a readable 2D
  path, and cross-match variation comparison. Utility and Operator views are supporting context only.
  The local feasibility decision and any later implementation remain subject to S01 evidence and
  human review.
- Source repository: public on GitHub; deployment or public demo: not configured.
- MIT license: **draft only, not an effective grant**, pending explicit project owner approval of the
  copyright holder and terms; see [`LICENSE`](LICENSE).
- Hackathon policy review and open questions: [`docs/compliance/HACKATHON_RULES.md`](docs/compliance/HACKATHON_RULES.md).

## Documentation

Use the [documentation index](docs/README.md) to find product, architecture, design, research,
compliance, milestone, and JetBrains workflow documents.

## Local development

Requirements: Node.js 26 (see `.nvmrc`), npm 11, Python 3.12, and [uv](https://docs.astral.sh/uv/).
The checked-in lockfiles are the source of exact dependency versions.

```bash
npm ci
uv sync --frozen --group dev
```

Start the API in one terminal:

```bash
uv run --frozen uvicorn app.main:app --app-dir apps/api --reload --host 127.0.0.1 --port 8000
```

Start the web app in another terminal:

```bash
npm run dev:web
```

Open the local URL printed by Vite (by default `http://127.0.0.1:5173`). The browser requests
`/api/health` through Vite's same-origin development proxy. The API endpoint is
`http://127.0.0.1:8000/api/health`. Only the geometric scene is synthetic; it represents no
players, events, map locations, or tactical findings. Drag to orbit and scroll to zoom; a readable
static fallback is shown if the browser cannot initialize WebGL.

## Checks

```bash
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
uv run --frozen ruff check apps/api scripts tests
uv run --frozen mypy
uv run --frozen pytest
uv run --frozen python scripts/check_repository_safety.py
```

The repository-safety check examines tracked and non-ignored worktree files for restricted data
paths, common analytical data formats outside the synthetic-data allowlist, private-key files, and
common credential patterns, including inside binary and UTF-16 content. It also flags Zstandard,
Parquet, SQLite, Arrow, and DuckDB file signatures regardless of extension. CI runs it against
tracked files and additionally runs a pinned, checksum-verified Gitleaks CLI over the full Git
history. Both are defense in depth, not a guarantee or substitute for human review.

## Data and evidence safeguards

- Do not read licensed GRID material without confirming participant eligibility, current
  authorization, and local handling. Keep any approved GRID clone outside this repository and use
  `STL_DATA_DIR`; S01's public-source review does not itself authorize local data access.
- The starter-repository folder name, `data/raw/`, `data/processed/`, common dataset formats
  (including SQLite/DuckDB), local environment files, and credential files are ignored by Git. CI
  also checks indexed paths and credential patterns.
- Before any AI tool receives GRID data, verify its exact applicable terms and settings, and enable
  any offered model-training or input-retention opt-outs. Junie's account/session setting is not
  verified; do not send it GRID content.
- Keep observed events, inferred relationships, interpolated positions, and synthetic visuals
  distinguishable. Never invent missing events, ability landing positions, or player movement.
- Describe observational findings as associations, not causal effects. State the supporting sample
  size and limitations when analysis is eventually implemented.
- Never commit credentials, private development logs, personal information, or restricted data.

See [`data/README.md`](data/README.md), [`docs/compliance/DATA_POLICY.md`](docs/compliance/DATA_POLICY.md),
and [`docs/research/METHODOLOGY.md`](docs/research/METHODOLOGY.md).

## Repository map

```text
apps/
  api/                 FastAPI application and health-contract test
  web/                 React, TypeScript, Vite, Three.js rendering check
data/                  Dataset handling policy; no dataset is included
docs/
  product/             Product intent and scope
  architecture/        System design and architecture decisions
  design/              Visual and interaction design system
  research/            Research plan and analytical methodology
  compliance/          Hackathon, data, and third-party review
  milestones/          Roadmap and S00/S01 scope/acceptance criteria
  jetbrains/           Actual JetBrains/Junie workflow record
scripts/               Repository safety check and owner-run S01 audit helper
tests/                 Safety-check tests
.run/                  Shareable JetBrains run configurations
```

The planned milestones and deferred boundaries are in
[`docs/milestones/ROADMAP.md`](docs/milestones/ROADMAP.md) and
[`docs/architecture/ARCHITECTURE.md`](docs/architecture/ARCHITECTURE.md). S00 intentionally does not create speculative
analytics packages before canonical event contracts are defined.

## Project and third-party notices

Original code is intended to be released under MIT after owner approval. No Riot logos, copied
game art, match assets, or datasets are included. Dependencies and their licenses should be audited
before any public release; see
[`docs/compliance/THIRD_PARTY_NOTICES.md`](docs/compliance/THIRD_PARTY_NOTICES.md). TacticalGenome
is not affiliated with or endorsed by Riot Games or Cloud9.

## Hackathon readiness

This project is not a submission-ready scouting product. The authorized local data audit, real
evidence-backed scouting insight, accessible working demo, owner license approval, methodology review,
and short public demonstration video remain outstanding.
See [`docs/compliance/HACKATHON_RULES.md`](docs/compliance/HACKATHON_RULES.md) for verified source
requirements and status.
