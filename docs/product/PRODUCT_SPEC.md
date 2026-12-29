# Product Specification

## Product intent

TacticalGenome is an evidence-first, 3D collective behavioral intelligence platform for professional
VALORANT scouting. It aims to help coaches identify recurring multi-player tactical sequences,
understand how those patterns vary across matches, and inspect the evidence behind every finding.

The product is not a generic chatbot, a conventional analytics dashboard, a playable VALORANT clone,
or a fabricated match-prediction system. The hackathon scope is VALORANT / Game Changers scouting;
other analytical domains remain out of scope.

## Hackathon MVP direction

The intended MVP should, subject to S01 evidence and feasibility:

1. Discover recurring tactical sequences involving multiple players from authorized, observed match
   events; do not assume fields, event semantics, or coordination that the data does not support.
2. Represent patterns and their relationships as an evidence-linked tactical graph with support,
   sample context, uncertainty, and links back to the permitted source evidence.
3. Let coaches explore those patterns in a game-inspired 3D interface, with readable 2D and accessible
   alternatives where 3D is unavailable or less useful.
4. Compare observed pattern variations across matches and supported contexts without implying that
   observational associations prove causation.
5. Deliver at least one real, useful, evidence-backed coaching insight before submission, with its
   sample size, scope, uncertainty, and limitations visible.

Utility placement and Operator tendencies may provide supporting event context, filters, and evidence
views. They must not replace recurring multi-player patterns, evidence-linked graphs, 3D exploration,
and cross-match variation as the product's core innovation. This genome-first direction is a
TacticalGenome design choice within the Category 1 submission page's allowance for an entrant-defined
pro-tier scouting innovation; it is not itself an official hackathon requirement.

## Evidence and safety requirements

Every future finding must expose its scope, source, match/round sample, frequency or support,
uncertainty, and relevant missing data. Keep observed events, inferred relationships, interpolated
positions, and synthetic material distinct. Do not invent ability landing locations, player movements,
match events, tactical discoveries, or causal effects. Treat observed outcome comparisons as
associations, not proof of cause or guaranteed victory.

Do not treat an ability's cast location as its landing location. Public GRID documentation describes
the ability supplement's caster position, aim, and velocity at cast time as interpolated; validate
field semantics and quality before any future use.

## Future modules

Tactical Replay, the broader Evolution Chamber, Counter Lab, and Intelligence Brief remain possible
follow-on modules. They are roadmap directions, not current functionality and not prerequisites to
claiming that the MVP exists.

## Current limitations

S00 contains only a local API health check and an abstract geometric WebGL capability scene. No GRID
dataset has been accessed, and no tactical algorithms, pattern graphs, player profiles, team metrics,
or discoveries have been implemented. Public GRID documentation and license terms were reviewed,
but local authorization, the chosen sample, and its field quality remain unaudited. S01 is a
human-approved prerequisite to data access or analysis.
