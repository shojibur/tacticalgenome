# TacticalGenome

**Decode the DNA of team strategy.**

TacticalGenome is a local-first, evidence-linked tactical scouting workspace for professional
VALORANT. Its genome-first product explores recurring multi-player ability sequences, their
cross-match support, and the historical events behind them. Restricted GRID inputs and generated
artifacts stay outside this repository; no tactical discovery is committed here.

## Current status

- Milestone: **S02 — working product implementation**. The owner approved proceeding after reporting
  a promising S01C held-out partial-order signal.
- GRID data: no real feed, metadata table, or supplement was opened or processed by Junie in this
  session. The owner-run builder is ready; real local product results still need to be generated and
  reviewed outside the AI session.
- Tactical analysis: a local partial-order pattern pipeline and evidence API are implemented. No real
  tactical finding or coaching insight is claimed in this repository.
- Hackathon product direction (project design choice): genome-first discovery of recurring
  multi-player tactical sequences, evidence-linked pattern graphs, 3D exploration with a readable 2D
  fallback, and cross-match variation comparison. Utility and Operator views are supporting context
  only; this project direction is a design choice, not an official hackathon requirement.
- Source repository: public on GitHub; web demo runs locally and is not deployed.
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
uv sync --frozen --extra analytics --group dev
```

### Build actual local results (owner-run)

Only run this outside the AI session after confirming current GRID authorization and keeping the data
outside the repository. The command selects comparable team/map series, reuses the latest external
S01C partial-order configuration when present, and writes a mode-restricted artifact to
`../tacticalgenome-local/genome/genome.json` by default.

```bash
STL_DATA_DIR=../stl-hackathon-2026-grid-starter \
  uv run --frozen --extra analytics python -m scripts.genome_build --confirm-authorized
```

### Start the product

Start the API in one terminal, pointing it at the private artifact:

```bash
TG_GENOME_PATH=../tacticalgenome-local/genome/genome.json \
  uv run --frozen uvicorn app.main:app --app-dir apps/api --reload --host 127.0.0.1 --port 8000
```

Start the web app in another terminal:

```bash
npm run dev:web
```

Open the local URL printed by Vite (by default `http://127.0.0.1:5173`). The web app reaches the API
through Vite's same-origin `/api` proxy. The explorer supports team/map/side filters, pattern search,
interactive 3D orbit/zoom/pan, reset/fullscreen, a 2D fallback, and a supporting event timeline.
Interpolated caster positions are labelled as samples, not ability landing positions or movement.

### Run the synthetic demo

Build the web app, create fictional GRID-shaped test data and a local artifact outside the
repository, then serve the app and API together on `http://127.0.0.1:8000`. Synthetic results are
for product demonstration only and are not real GRID analysis or scouting evidence.

```bash
npm run demo
```

### Host the synthetic demo on Fly.io

The container build excludes local datasets and creates only the clearly labelled synthetic demo
artifact. Hosting is not configured or deployed by this repository. Before publishing, obtain owner
approval and review the data/hosting permissions. If the configured name is taken, change both
`app` in `fly.toml` and the matching `fly apps create` argument. With the Fly CLI installed and
authenticated, create the app and deploy it:

```bash
fly apps create tacticalgenome-shojibur
fly deploy --config fly.toml
```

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
