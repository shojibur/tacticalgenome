# Design System

## Direction

Build an original, premium tactical command-center interface inspired by professional esports
broadcast systems and scientific network exploration. Preserve legibility and evidence provenance;
do not imitate Riot product screens or use unapproved logos, map art, agent art, or other proprietary
assets.

## Color tokens

| Token      | Value     | Intended use                          |
| ---------- | --------- | ------------------------------------- |
| Background | `#080D16` | Main canvas                           |
| Surface    | `#101C2B` | Panels and controls                   |
| Primary    | `#42E8CE` | Verified/primary intelligence accents |
| Secondary  | `#7196B5` | Neutral context and supporting links  |
| Warning    | `#FFB454` | Uncertainty and tactical change       |
| Critical   | `#FF536A` | Important warnings only               |
| Text       | `#E8F4FF` | High-priority readable text           |

Color must not be the only way to distinguish event types or evidence states. Keep contrast and
labels readable; reserve red for consequential warnings. Avoid excessive glow, continuous motion,
and visual clutter.

## Interaction and accessibility

S00 uses standard DOM headings and status text, a labeled scene, visible orbit/zoom instructions,
responsive layout, keyboard focus styling, reduced-motion handling, and a static 2D scene fallback
when WebGL initialization fails. Three-dimensional controls must be tested on supported browsers;
critical evidence and findings must eventually remain available as a readable 2D view.

## S00 scene labels

The geometric object and nodes are original procedural geometry with no game assets. The scene is
explicitly called a rendering capability check and labeled synthetic geometry. No node encodes a
player, ability, map location, event, or analytical result.
