# ADR 0001: Start with a Modular Monolith

- **Status:** Accepted for S00; revisit only with evidence of a concrete scaling or ownership need.
- **Date:** 2026-12-29
- **Decision owners:** Project owner / human review required.

## Context

The first release is a single scouting product with one frontend and one API. Public GRID
documentation and a limited hackathon-use license are available, but the canonical event contract,
authorized local input, data volume, and analytical boundaries are not yet established. Distributed
services or separately versioned analytics packages would add operational and contract overhead
before there are stable boundaries.

## Decision

Keep the web application and API in one repository with explicit application/domain boundaries.
Treat the API as a local service in development and preserve replaceable future data adapters. Keep
the future analytics core independent of VALORANT-specific ingestion. Defer a `genome-core`, adapter,
and shared-contract package until a real canonical contract and independently useful boundary exist.
Use local storage and deterministic execution; do not add a database or deployment infrastructure
without an accepted need.

## Consequences

- S00 is easy to run and validate locally, with no cross-origin or infrastructure setup.
- A modular monolith can preserve clear boundaries while avoiding microservice operations.
- Frontend and API still need typed and tested contracts; this scaffold only defines a health
  response.
- Later extraction is possible only after dependency direction, data rights, scaling, and ownership
  justify it.
- Published GRID schema/license documents have been reviewed; S01 must verify the authorized local
  sample, user-specific access, handling, and output permissions before implementation.

## Revisit when

Multiple independent teams or release cycles, distinct scaling/security requirements, or measured
operational constraints establish a reason to split a module. Do not split based on roadmap labels
alone.
