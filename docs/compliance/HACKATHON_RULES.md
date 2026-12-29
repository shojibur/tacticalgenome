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

| Requirement                           | Source statement recorded                                                                                                                   | Status                                                                                                                                                                                                   |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Eligible JetBrains tool               | At least one JetBrains IDE, JetBrains Air, or Junie must be used.                                                                           | Junie has been used; actual activity is recorded in [`../jetbrains/AI_SHOWCASE.md`](../jetbrains/AI_SHOWCASE.md). A final tooling explanation remains due.                                               |
| Working project and source repository | Provide a functional access link or judge-accessible build and a code repository.                                                           | Public GitHub repository contains only the S00 scaffold; no judge-accessible scouting product exists.                                                                                                    |
| Demo video                            | Public YouTube demo, up to three minutes, showing the project's functioning/features.                                                       | Not produced. S00 is not a scouting demo.                                                                                                                                                                |
| Methodology and tooling explanations  | Submit a short approach/methodology and a brief explanation of JetBrains tool use.                                                          | Draft methodology and workflow record exist; final review/write-up remains due.                                                                                                                          |
| Category 1 useful insight             | Demonstrate at least one useful data-backed tactical insight and supporting evidence such as sample size or rounds analyzed.                | Not met: no match data or scouting analysis is in S00. Hard pre-submission blocker.                                                                                                                      |
| GRID availability and terms           | GRID official data is available but not mandatory. The starter license governs permitted use.                                               | Public documentation and license reviewed; local participant authorization and sample audit remain unverified.                                                                                           |
| Judging period and licensed use       | Official Rules: judging is January 27–February 3, 2027, ending 3:00 PM Pacific Time. GRID license includes judging in the Hackathon Period. | Eligible participants may use licensed data through the published judging period; stop use when the license period ends. Organizer clarification is needed if “hackathon ends” means later than judging. |
| Riot developer policy                 | General policy covers product registration/review, permitted assets, game integrity, developer safety, and product disclaimer requirements. | General policy reviewed; no Riot API key or assets used. VALORANT-specific review and launch registration remain open.                                                                                   |
| Repository, license, and assets       | Official: a code repository link is required. Project choice: public open source, with MIT proposed subject to owner approval.              | `shojibur/tacticalgenome` is public on GitHub. The root `LICENSE` is a draft, not an effective grant; GitHub's API reports `NOASSERTION`. Blocker.                                                       |

The official competition deadline is January 12, 2027 at 11:00 AM Pacific Time. The Official Rules
publish the Judging Period as January 27, 2027 at 3:00 PM through February 3, 2027 at 3:00 PM Pacific
Time. Reconfirm dates and submission requirements on the live rules page.

## Category 1: official statements versus project choices

**Official statements (submission page, rechecked 2026-12-29):** Category 1 asks for an automated
VALORANT / Game Changers tactical scouting tool. Entrants may follow the Utility Placement & Ability
Analysis blueprint, the Operator Tendency & Sniper Profiler blueprint, combine them, or "build their
own pro-tier scouting innovation." The listed core capabilities (utility analysis, Operator profiling,
filters, heatmaps/hard numbers, evidence) are phrased as things a tool _could_ include. The judging
section says a submission must demonstrate at least one useful, data-backed tactical insight for
Cloud9 with supporting evidence such as sample size or rounds analyzed, and that coaches should
derive insights visually rather than through a chatbot prompt format.

**TacticalGenome design choice (not an official requirement):** the MVP is genome-first: recurring
multi-player tactical sequences, evidence-linked pattern graphs, 3D exploration with readable
2D/accessible alternatives, and cross-match variation comparison. Utility-use and Operator views are
supporting context only. Because the blueprints are examples, the project must still show that its
patterns produce a useful, visual, evidence-backed insight that judges can verify. Feasibility depends
on the S01 audit.

The page explicitly notes that GRID does not provide an ability's final landing location and exact
landing reconstruction is not required. The GRID supplement documentation describes interpolated
caster position/aim/velocity at cast time. Do not label those as landing locations or invent missing
positions. The S01 plan records additional schema and coverage caveats.

## GRID license notes

The reviewed starter license is proprietary, not open data. It grants eligible participants limited
use solely for the project during the Hackathon Period, including judging; the Rules' published
judging period ends February 3, 2027 at 3:00 PM Pacific Time. It prohibits commercial use and
redistribution of data or content-bearing/reconstructable derivatives, and requires any available AI
input training/retention opt-outs to be enabled. It permits showing results, statistics, charts, and
outputs to judges/organizers and in hackathon demos/events; this does not establish a general public
or post-event publication right. See [`DATA_POLICY.md`](DATA_POLICY.md) and
[`../research/GRID_DATA_AUDIT.md`](../research/GRID_DATA_AUDIT.md). Junie's applicable privacy setting
remains unverified.

## Riot policy notes

The reviewed general-policy page discusses registering/reviewing Riot products, using permitted
assets/services, avoiding unfair game advantages and player de-anonymization, protecting API keys,
and displaying a non-endorsement disclaimer. This summary does not authorize use of Riot IP, match
data, footage, or branding. Review current VALORANT-specific policy and applicable registration
requirements before public release; add a visible disclaimer if required.

## Open items and gates

- Confirm participant eligibility, current data license applicability, and intended data handling
  before reading the local sample; desk research does not prove access authorization.
- Confirm Junie's exact AI terms and account/session settings before any GRID content is given to an
  AI tool; do not process GRID data with Junie until required opt-outs are verified.
- Public-source S01 analysis is in progress; no local dataset was inspected. Human review of the S01
  field results is required before S02 implementation.
- The repository is already public while the root `LICENSE` is an unapproved draft. The owner must
  approve the copyright holder and license terms, or decide how to present the repository until then.
- Working accessible scouting demo, useful evidence-backed insight, final methodology/tooling
  explanation, and YouTube video remain outstanding.
- Read the full live rules and applicable terms before entry; this document does not reproduce every
  contest requirement.
