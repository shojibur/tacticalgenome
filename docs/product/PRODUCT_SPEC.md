# Product Specification

## Product intent

TacticalGenome is an evidence-first VALORANT / Game Changers scouting tool for coaches. The hackathon
MVP should help answer concrete pre-match questions visually: where opponents use utility and how
their Operator players buy, carry, and position with the weapon over the round. Utility patterns and
multi-player coordination can become a differentiator after the core profiler is useful.

The product is not a generic chatbot, a conventional stats dashboard, a playable VALORANT clone, or a
fabricated prediction system. Domain-independent analytics are a future architecture goal; other
domains are out of hackathon scope.

## Hackathon MVP: visual utility and Operator scouting

The MVP should provide coach-friendly map and evidence views for one or both Category 1 blueprints,
with utility-use analysis and an Operator tendency/profile as the prioritized product direction.
Useful filters include opponent team, map, player, agent, composition, patch, side, weapon, and
ability, where the authorized data supports them. Visual summaries should show locations/frequency
and let coaches inspect the supporting match/round counts and source context.

Do not equate an ability's cast location with its final landing location. The published GRID
documentation describes the ability supplement's caster position, aim, and velocity at cast time as
interpolated; label those fields accordingly and verify coverage/quality before using them. For the
Operator profiler, verify actual weapon, player, time, and position evidence in S01 before promising
specific outputs. A 2D map view is the practical core; 3D is optional and must not displace readable
evidence.

## Future modules

1. **Genome Explorer:** graph of recurring patterns, relationships, frequency, and linked evidence.
2. **Tactical Replay:** reconstruction and inspection of recorded, permitted match events.
3. **Evolution Chamber:** comparison across matches, time periods, and team compositions.
4. **Counter Lab:** evidence-backed comparison of historical executions and defensive responses.
5. **Intelligence Brief:** concise coaching insights linked to supporting evidence and limitations.

These are roadmap definitions, not current functionality. S00 implements none of the scouting MVP; it
contains only a local health check and an abstract geometric WebGL capability scene.

## Users and evidence needs

Primary users are professional coaches and analysts preparing scouting reports. Every future finding
must expose scope, source, sample size, frequency, uncertainty, and relevant missing data. Keep
observed events, inferred relationships, interpolated positions, and synthetic material distinct.
Never invent events or positions or imply observational associations are causal.

## Current limitations

No GRID dataset has been accessed and no tactical algorithms, player profiles, team metrics, or
discoveries have been implemented. Public GRID documentation describes a schema and license, but
the actual authorized local sample, user-specific authorization, and field quality remain unaudited.
S01 is a human-approved prerequisite to data use.
