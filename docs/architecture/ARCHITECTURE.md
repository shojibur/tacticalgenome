# Architecture

## S00 system shape

TacticalGenome is a small repository with two local processes: a React/TypeScript Vite client and a
Python/FastAPI API. Vite proxies same-origin `/api/*` requests to the local API in development, so
S00 needs no permissive cross-origin policy or external service. The API exposes only a typed
`GET /api/health` contract.

The React application contains an abstract Three.js scene rendered with React Three Fiber and Drei
orbit controls. It is explicitly labeled synthetic geometry and is not a genome graph or match
reconstruction. If WebGL fails, the screen has a readable static fallback.

## Architectural decisions

- Use a **modular monolith**, not network services, infrastructure, or distributed execution.
- Keep frontend and API as separate deployable entry points inside one repository; development
  communication remains local and typed at the API boundary.
- Keep the analytics core domain-independent in the future, with replaceable data adapters. Do not
  create empty `genome-core`, adapter, or shared-contract packages before a canonical schema and
  actual domain boundaries exist.
- Use deterministic analytical methods and local Parquet/DuckDB only if justified by permitted data
  and query needs. S00 declares the analytics stack as an optional dependency group but does not
  install it, implement an engine, or add a database.
- Lock JavaScript and Python dependency resolutions. No Kubernetes, microservices, Redis, paid cloud
  dependencies, or deployment target is part of S00.
- Keep restricted raw and processed data out of Git; CI checks indexed paths and common secret
  patterns, but this is defense in depth only.

See [`decisions/0001-modular-monolith.md`](decisions/0001-modular-monolith.md) for the initial ADR.

## Boundaries and trust

The API currently reports process health only; a successful health response says nothing about
dataset availability or scouting capability. Public GRID documentation describes a source schema
and license, but data adapters must validate the authorized local input and its terms before
translating records to a future canonical schema. Do not infer undocumented fields or assume feed
completeness. Provenance must travel from a visualization or insight back to permitted source events;
data-use and redistribution rights remain bounded by the applicable license.

## Local commands

The setup, start, and verification commands are maintained in [`../../README.md`](../../README.md).
