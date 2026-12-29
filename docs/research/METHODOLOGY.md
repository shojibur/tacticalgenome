# Methodology

## Current status

There is no tactical methodology implemented yet. S00 verifies local frontend-to-backend
communication, strict build tooling, and a minimal original Three.js scene with orbit controls. The
scene is synthetic geometry only. Public-source S01 research has documented the GRID schema and a
proposed sequence-discovery method, but no local match data or analysis is present.

## Proposed analytical approach (not implemented)

The [pattern discovery design](PATTERN_DISCOVERY_DESIGN.md) proposes deterministic 2–4-event
multi-player sequences, round/team/side separation, round-level support, sensitivity checks, and
held-out validation by complete series. Its provisional 8-second window, 4-second adjacent-gap cap,
and five-round/two-series screening threshold are research starting points, not validated findings or
implemented defaults. S01's public schema review is not a substitute for an authorized local sample
audit; participant authorization and local fields remain unverified. Any future canonical,
domain-independent event representation must preserve provenance to permitted source records.

Future findings must link to their underlying observed events and disclose match/round counts,
selection criteria, missingness, uncertainty, temporal scope, and known limitations. Observed events,
inferred coordination links, interpolated positions, and synthetic examples must be visually and
textually distinguishable. Missing ability landing points, player movements, or match events must
not be fabricated. Historical response/outcome comparisons are observational associations, not
causal effects or guarantees of victory.

No pattern thresholds have been tested, and no frequencies, confidence scores, discoveries, or
outcomes are reported. The methodology may be revised only after the owner-run S01 sample audit and
human review; production analytics remain out of scope until then.
