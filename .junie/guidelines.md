# TacticalGenome Development Guidelines

## Where project documents live

- Product specification: `docs/product/PRODUCT_SPEC.md`.
- Architecture and ADRs: `docs/architecture/ARCHITECTURE.md` and `docs/architecture/decisions/`.
- Design system: `docs/design/DESIGN_SYSTEM.md`.
- Research plan and methodology: `docs/research/`.
- Compliance and third-party notices: `docs/compliance/`.
- Roadmap and milestone gates: `docs/milestones/`; stop at S01 until its local audit is human-reviewed
  and S02 is approved.
- Actual JetBrains/Junie workflow record: `docs/jetbrains/AI_SHOWCASE.md`.
- Start at `docs/README.md` for the complete documentation index.
- Keep temporary test profiles and generated artifacts outside the repository; do not add them at
  the project root.

## Product direction

- TacticalGenome's hackathon MVP is genome-first: recurring multi-player tactical sequences,
  evidence-linked pattern graphs, game-inspired 3D exploration with readable 2D/accessible
  alternatives, cross-match variation comparison, and at least one real evidence-backed insight.
- Utility-placement and Operator views may support that core as context, filters, or evidence views;
  do not let them replace it.
- Label official hackathon, GRID, and Riot requirements separately from TacticalGenome design
  choices. Do not present the genome-first direction as an official rule.
- The root `LICENSE` remains a draft until the project owner explicitly approves the copyright holder
  and terms.

## Working rules

- Inspect the relevant project context before changing it; keep work inside the explicitly approved
  milestone.
- Explain consequential architecture choices and prefer the smallest maintainable solution.
- Use strict typing, tests for non-trivial behavior, and the repository's configured format/lint/
  type/test/build checks. Never hide a failed check or claim a result that was not run.
- Do not download, expose, commit, log, or redistribute restricted data, secrets, credentials,
  personal information, or private development logs. Ask before destructive operations.
- Do not invent GRID schemas, ability landing locations, player movements, match events, tactical
  discoveries, evidence, causal effects, or time-saved metrics.
- Keep observed, inferred, interpolated, and synthetic material separately labeled. Every future
  tactical insight needs evidence, sample context, uncertainty, and limitations.
- Follow Riot and GRID terms only after verifying the applicable current source/contract; mark
  inaccessible or unverified requirements honestly.
- Do not read GRID data unless participant eligibility, current license authorization, and local
  handling are confirmed; keep licensed data outside the repository. Do not send it to an AI service
  until that service's terms/settings and any required privacy opt-outs are verified.
- Record only actual JetBrains/Junie use. Do not claim IDE use, benchmark gains, or fabricated AI
  workflow evidence.
- No network publishing, deployment, or milestone transition without human approval. S01 stops for
  human review before S02; source-based feasibility is not a substitute for an authorized local audit.
