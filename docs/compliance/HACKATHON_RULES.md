# Hackathon Requirements and Status

**Sources checked:** 2026-12-29. The official rules, submission specifics, Riot general policy, and
public GRID starter README, agent instructions, and data license were reviewed. This is a working
checklist, not legal advice or a guarantee of eligibility; re-check current sources before submitting.

## Official sources

- [Cloud9 x JetBrains: Sky's The Limit Hackathon 2026 — Official Rules](https://cloud9.devpost.com/rules)
- [Submission specifics](https://cloud9.devpost.com/details/submission-specifics)
- [Riot Games Developer Portal — General Policies](https://developer.riotgames.com/policies/general)
- [GRID starter README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/README.md)
- [GRID starter agent instructions](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/AGENTS.md)
- [GRID starter data license](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md)

## Requirements recorded from the accessible pages

| Requirement                           | Source statement recorded                                                                                                                   | Status                                                                                                                                                     |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Eligible JetBrains tool               | At least one JetBrains IDE, JetBrains Air, or Junie must be used.                                                                           | Junie has been used; actual activity is recorded in [`../jetbrains/AI_SHOWCASE.md`](../jetbrains/AI_SHOWCASE.md). A final tooling explanation remains due. |
| Working project and source repository | Provide a functional access link or judge-accessible build and a code repository.                                                           | Local S00 scaffold only; no public repository or judge-accessible scouting product.                                                                        |
| Demo video                            | Public YouTube demo, up to three minutes, showing the project's functioning/features.                                                       | Not produced. S00 is not a scouting demo.                                                                                                                  |
| Methodology and tooling explanations  | Submit a short approach/methodology and a brief explanation of JetBrains tool use.                                                          | Draft methodology and workflow record exist; final review/write-up remains due.                                                                            |
| Category 1 useful insight             | Demonstrate at least one useful data-backed tactical insight and supporting evidence such as sample size or rounds analyzed.                | Not met: no match data or scouting analysis is in S00. Hard pre-submission blocker.                                                                        |
| GRID availability and terms           | GRID official data is available but not mandatory. The starter license governs permitted use.                                               | Public documentation and license reviewed; no data cloned or processed, and no local authorization/sample audit completed.                                 |
| Riot developer policy                 | General policy covers product registration/review, permitted assets, game integrity, developer safety, and product disclaimer requirements. | General policy reviewed; no Riot API key or assets used. VALORANT-specific review and launch registration remain open.                                     |
| Repository, license, and assets       | Project brief calls for a public open-source repository; MIT is proposed subject to owner approval.                                         | Repository is local and unpublished. MIT remains pending owner approval; no GRID data or Riot art is included.                                             |

The official competition deadline is January 12, 2027 at 11:00 AM Pacific Time. Reconfirm dates and
submission requirements on the live rules page.

## Category 1 product direction

The submission page frames Category 1 as VALORANT tactical scouting, utility placement, and Operator
profiling. It features utility/ability analysis and Operator tendency profiling as blueprints, allows
combining them or another pro-tier scouting innovation, and emphasizes visual coach-facing answers
rather than a chatbot. Useful filters may include team, map, player, agent, composition, patch, side,
weapon, and ability; views should expose event frequency and sample context. The stated utility
priority starts with placeable utility, then recon, smokes, reactive stall, and flashes. This project
will prioritize map-based utility-use and Operator views; implementation depends on S01 evidence.

The page explicitly notes that GRID does not provide an ability's final landing location and exact
landing reconstruction is not required. The GRID supplement documentation describes interpolated
caster position/aim/velocity at cast time. Do not label those as landing locations or invent missing
positions. The S01 plan records additional schema and coverage caveats.

## GRID license notes

The reviewed starter license is proprietary, not open data. It grants eligible participants limited
use solely for the project during the Hackathon Period, prohibits commercial use and redistribution
of data or content-bearing/reconstructable derivatives, and requires any available AI input
training/retention opt-outs to be enabled. It permits showing results, statistics, charts, and outputs
to judges/organizers and in hackathon demos/events; this does not establish a general public or
post-event publication right. See [`DATA_POLICY.md`](DATA_POLICY.md) and complete the S01 audit before
using data. Junie's applicable privacy setting remains unverified.

## Riot policy notes

The reviewed general-policy page discusses registering/reviewing Riot products, using permitted
assets/services, avoiding unfair game advantages and player de-anonymization, protecting API keys,
and displaying a non-endorsement disclaimer. This summary does not authorize use of Riot IP, match
data, footage, or branding. Review current VALORANT-specific policy and applicable registration
requirements before public release; add a visible disclaimer if required.

## Open items and gates

- Confirm participant eligibility, current data license applicability, intended data handling, and
  allowed judge/demo/public outputs before S01 access.
- Confirm Junie's AI training/retention setting before any GRID content is given to an AI tool; do not
  process GRID data with Junie until verified.
- S00 human review is still required. S01 is not started; no local dataset was inspected.
- Public repository, working accessible scouting demo, useful evidence-backed insight, owner-approved
  license, final methodology/tooling explanation, and YouTube video remain outstanding.
- Read the full live rules and applicable terms before entry; this document does not reproduce every
  contest requirement.
