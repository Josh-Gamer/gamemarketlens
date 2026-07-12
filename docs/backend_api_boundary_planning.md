# Backend/API boundary planning

## Purpose and status

This document is the Phase 4C-A3 docs-only backend/API boundary planning slice.
It records a future-only service-wrapper boundary for possible backend/API work.

Phase 4C-A3 changes no runtime behavior. It does not approve FastAPI, Docker,
auth, deployment, routes, source connectors, Streamlit load/rerun, CLI
load/rerun, schema changes, or any runtime implementation.

The goal is to keep future backend/API planning aligned with the existing
shared service concepts instead of creating a second analysis path.

## Phase 4C-C8 implementation note

Phase 4C-C8 implements only a minimal local FastAPI wrapper subset after this
A3 planning boundary: `GET /api/health`, `GET /api/examples`, and
`POST /api/examples/{example_id}/run` for the checked-in Hades and Trails
example packs. It wraps the existing example registry and shared analysis
service path, returns a safe response/error envelope, preserves the public JSON
export schema `3c.3`, and remains local-only.

Phase 4C-C8 does not implement React, custom upload APIs, custom input preview APIs,
project records APIs, C6 re-link/rerun APIs, run history, generated snapshot
retention, raw input retention, auth, Docker, deployment, source connectors,
URL fetching, source scoring, provider expansion, analyzer changes, public
export changes, or schema changes.

## Phase 4C-C9 implementation note

Phase 4C-C9 implements only a minimal local React + TypeScript shell over the C8
backend subset. The shell lives under `frontend/`, uses a handwritten fetch
client, and calls only `GET /api/health`, `GET /api/examples`, and
`POST /api/examples/{example_id}/run`. It displays backend health, the checked-in
examples catalogue, run states, safe envelope warnings/errors, rendered
Markdown, the current public JSON export object, safe run/provider/schema
metadata, and structured `analysis_trace`, `executive_snapshot`,
`evidence_audit`, and `source_register`. Client-side Markdown/JSON downloads use
only the current in-memory response and do not imply generated snapshot
retention.

Phase 4C-C9 does not add backend endpoints, custom upload APIs, custom input
preview APIs, project records APIs, C6 re-link/rerun APIs, run history,
generated clients, auth, Docker, deployment, source connectors, URL fetching,
source scoring, provider expansion, analyzer changes, public export changes, or
schema changes.


## Phase 4C-C10A implementation note

Phase 4C-C10A implements only backend-only custom preview and custom run
operations after the C8/C9 examples subset: `POST /api/custom/preview` and
`POST /api/custom/run`. Both paths accept fresh request-scoped multipart
uploads for title/context, competitor CSV, and feedback TXT/CSV. Preview reuses
the existing custom input preview/ingestion boundary and returns display-safe
recognition facts without calling a provider, running analysis, saving records,
or producing report/export output. Custom run reuses `run_custom_analysis()`
and returns the existing Markdown plus public JSON export schema `3c.3` with
safe run metadata and structured `analysis_trace`, `executive_snapshot`,
`evidence_audit`, and `source_register`.

Phase 4C-C10A does not implement React Custom Analysis integration, project
records APIs, C6 re-link/rerun APIs, generated clients, run history, generated
snapshot retention, raw upload retention, full local path retention/display,
auth, Docker, deployment, source connectors, URL fetching, source scoring,
provider expansion, analyzer changes, public export changes, or schema changes.

## Phase 4C-C10A.1 completed hardening note

Phase 4C-C10A.1 is complete and pushed on `main` as commit
`8e275ec9af0fbb294c7353d6645a288e4424c6c8` (`Harden backend custom API
contracts`). The fast-forward and first push advanced `main` from
`7fde5fe893f335a2419b3880add7fa1e0f64d4f4` to that commit, with local
`main`, `origin/main`, and the remote ref verified equal afterward. Malformed
custom requests receive the fixed safe envelope without FastAPI raw
`detail[].input`; ingestion and pipeline errors carry controlled kinds and
fields; and completed runs validate the complete existing `AnalysisExport` plus
exact Markdown equality before success assembly. Known uploads use bounded
request-local reads and project-controlled close on endpoint-executed paths;
pre-endpoint cleanup remains framework-owned. Undeclared multipart fields may
be ignored but are not recognized, used, forwarded, retained, or returned.
C10A.1 adds no route, response field, schema, provider/analyzer capability,
persistence, retention, dependency, frontend behavior, deployment surface, or
connector. At C10A.1 completion, C10B was still paused and unapproved.

## Phase 4C-C10B v2 local implementation note

C10B v2 is implemented locally as a frontend-only consumer of the unchanged
C10A/C10A.1 custom operations. Review closure is complete, and the
user-performed manual browser smoke was reported passed. It adds fresh-file
form, factual preview, staleness, run, safe messages, shared completed results,
and current-response downloads. It adds no route, backend field, schema, provider,
persistence, retention, history, project-record, deployment, or connector work.

## Current runtime baseline

The current runtime remains bounded, offline, and manually supplied:

- Hades and Trails checked-in example packs.
- Custom competitor CSV input with optional `source_type` metadata.
- Player-feedback TXT or CSV input with optional source metadata.
- Optional user-supplied project context fields.
- Mock provider remains the default.
- Optional OpenAI remains limited to the competitor-summary boundary.
- Markdown and JSON exports use public schema `3c.3`.
- Current exports include `analysis_trace`, `executive_snapshot`,
  `evidence_audit`, and `source_register`.
- Phase 4B-C2 adds CLI-only, explicit opt-in local persistence for completed
  `custom` runs plus `projects list`, `projects show`, and `projects delete`.
- Phase 4C-C1 adds Streamlit Custom upload-only, explicit-root local project
  record save/list/view/delete metadata for completed runs.
- Phase 4C-C8 adds only the local FastAPI examples wrapper for health,
  examples catalogue, and checked-in Hades/Trails example runs over the existing
  service path.
- Phase 4C-C9 adds only the local React examples shell over those C8 paths.
- Phase 4C-C10A adds only backend custom preview/run operations for fresh
  multipart uploads over the existing preview and custom-analysis boundaries.
- Branch-local Phase 4C-C10B v2 adds only the React consumer of those unchanged
  custom operations, with no persistence, history, retention, or backend change.

The branch-local C10B v2 runtime includes frontend-only React Custom preview/run
over unchanged C10A/C10A.1 contracts. It remains uncommitted and unstaged, but
documentation closure is complete and the user-performed manual browser smoke
was reported passed; it is not merged or pushed. The runtime still has no source
collection, connectors, crawlers, URL fetching/validation, freshness/scoring,
React project records or C6 saved-record re-link/rerun, run history, persistence, snapshots, provider/model/key UI,
broader React runtime beyond C10B v2, backend/API behavior beyond the five
current local operations, deployment, or schema change.

## Relationship to existing planning docs

This document is a child extension of
[`docs/productionization_architecture_boundary.md`](productionization_architecture_boundary.md).
It narrows that broader productionization boundary to the future backend/API
wrapper question only.

[`docs/backend_api_react_contract_boundary_planning.md`](backend_api_react_contract_boundary_planning.md)
continues this planning line for Phase 4C-C7 by clarifying future React +
TypeScript frontend and Python backend wrapper concepts. The pushed baseline
contains the C8 examples paths, C9 React examples shell, and C10A/C10A.1 backend
custom preview/run. The branch-local C10B v2 working tree integrates those
unchanged custom endpoints in React without changing any backend route,
envelope, multipart field, error category, or success contract. It remains
uncommitted and unstaged; the user-performed manual browser smoke was reported
passed, and the slice is not merged or pushed. React project records, C6
saved-record re-link/rerun, history, persistence, generated clients/snapshots,
deployment, source connectors,
provider/model/key configuration, and broader backend/API behavior remain
unapproved.

It follows Option D from
[`docs/post_c3_persistence_productization_decision.md`](post_c3_persistence_productization_decision.md)
as a docs-only planning path. Phase 4C-C8 and Phase 4C-C10A are the
narrow local backend runtime exceptions and stay separate from persistence
implementation, source connectors, Docker, auth,
deployment, schema changes, and broader backend/API work.

It does not unpause or expand source-intake planning from
[`docs/source_intake_planning_index.md`](source_intake_planning_index.md).
Steam/store planning remains paused at the source connector pre-approval level.

## Service wrapper contract

The Phase 4C-C8/C10A local backend wrapper, the Phase 4C-C9 React shell, and
any future broader backend/API should wrap existing service concepts, not
duplicate analysis logic.

The shared service boundary remains responsible for:

- input loading and normalization;
- provider selection;
- `cmp-*` and `fb-*` citation validation;
- deterministic analyzers;
- Markdown report rendering;
- JSON export assembly.

Streamlit, the CLI, the Phase 4C-C8/C10A/C10A.1 local FastAPI wrapper, the
pushed Phase 4C-C9 React examples shell, and the branch-local C10B v2 React
Custom consumer are delivery layers. Future broader clients must not bypass
citation validation, reinterpret source metadata as evidence, or construct
alternate report/export behavior outside the shared service boundary.

Beyond the five current C8/C10A/C10A.1 local backend operations and the
branch-local C10B v2 frontend consumer, this section remains conceptual only.
C10B changes no backend route, envelope, multipart field, error category, or
success contract. The document defines no production routes, deployment
contract, project-record endpoints, generated clients, persistence/history
surface, or broader request/response schema.

## Evidence and source-candidate boundary

Future API planning must preserve `cmp-*` and `fb-*` evidence validation before
render or export.

Source connector output, source-candidate material, persisted records, or other
unreviewed material must not become accepted evidence without human review or a
separately approved mapping step.

`source_register` remains supplied-source metadata grouping over accepted
normalized evidence. It is not source scoring, source credibility assessment,
source ranking, upload diagnostics, validation scoring, or dataset readiness
assessment.

`evidence_audit` remains citation coverage over generated outputs. It is not
source scoring, diagnostics, validation scoring, acceptance scoring, or source
readiness scoring.

`analysis_trace` remains safe reproducibility metadata for provider/model,
prompt, analyzer, timestamp, and related run context. It is not evidence.

## Error, privacy, and secrets boundary

Future API error behavior should preserve actionable validation, provider, and
project errors while avoiding leakage of:

- private local paths;
- credentials, `.env` values, tokens, API keys, or cookies;
- raw provider payloads;
- complete prompts;
- raw source material;
- unreviewed candidate material.

Future logs, responses, retention rules, and support diagnostics must be
designed separately before implementation.

## Schema and export impact

Phase 4C-A3, Phase 4C-C8, Phase 4C-C9, and Phase 4C-C10A change no Markdown
report shape and no public JSON export shape. The current JSON schema remains `3c.3`.

Future API contracts beyond the Phase 4C-C8 examples wrapper and Phase 4C-C10A
backend custom operations require separate schema/export review if they affect public exports, evidence concepts, source
metadata, report sections, persistence records, or compatibility expectations.

## Testing readiness for future API implementation

Phase 4C-C8 adds offline FastAPI wrapper tests for app creation without credentials,
examples catalogue metadata, Hades and Trails example-run envelopes, safe
unknown-ID errors, and proof that the backend uses the existing example registry
and shared service path. Phase 4C-C9 added frontend tests with mocked `fetch`
for the Examples flow. Branch-local C10B v2 adds direct mocked-fetch coverage
for Custom preview/run, snapshots, staleness and race guards, result tabs,
downloads, safe errors, and the absence of project-records, run-history,
persistence, or snapshot-retention UI. Phase
4C-C10A adds offline backend tests for custom preview/run multipart operations,
bounded upload handling, display-safe preview facts, shared-service reuse, safe
error envelopes, provider/citation failure mapping, unchanged public export
schema, and absence of persistence or frontend behavior.

Future backend/API or React implementation beyond the C8/C9/C10A/C10A.1
pushed baseline and branch-local C10B v2 preview/run consumer would need offline
tests before approval. Those tests should cover wrapper behavior over the shared service
boundary, citation validation before render/export, error and privacy
boundaries, no live provider calls, no live source calls, and documentation
review for changed behavior.

## Approval gate

Future backend/API or React implementation beyond the C8 examples wrapper, C9
pushed React examples shell, C10A/C10A.1 backend custom operations, and
branch-local C10B v2 React Custom preview/run requires separate explicit
approval and a bounded scope. C10B v2 itself is already implemented locally but
remains uncommitted and unstaged. The user-performed manual browser smoke was
reported passed, and the slice is not merged or pushed. Separate approval remains
required for React project records, C6 saved-record re-link/rerun, history,
persistence, snapshots, generated clients,
deployment, source connectors, provider/model/key configuration, broader API
contracts, or schema/export changes.

## Explicit non-goals

Beyond the C8/C9/C10A/C10A.1 pushed baseline and branch-local C10B v2
preview/run consumer, the following remain unimplemented and unapproved:

- Broader React runtime beyond C10B v2.
- React project-record APIs/UI.
- C6 re-link / re-upload rerun APIs.
- Run history.
- Generated clients.
- Docker.
- Auth.
- Deployment config.
- Production backend routes.
- Concrete production API contracts.
- Background jobs or queues.
- Source connectors, source adapters, crawlers, scraping, URL fetching, URL
  validation, source freshness tracking, source scoring, Steam support, SteamDB
  support, official Steam API support, SteamKit support, API key handling, SDK
  dependencies, or network behavior.
- Streamlit load/rerun or broader persistence beyond the C1/C6 metadata and
  re-link surfaces.
- CLI load/rerun beyond the C2 metadata commands.
- Generated snapshot retention.
- Copied raw input retention.
- Markdown report output changes.
- Public JSON export shape changes.
- JSON schema changes.
- Provider behavior changes.
- Analyzer behavior changes.
- Runtime behavior changes beyond the Phase 4C-C8 examples wrapper, Phase
  4C-C9 React examples shell, and Phase 4C-C10A backend custom operations.
- Tag creation, movement, deletion, recreation, or push.
