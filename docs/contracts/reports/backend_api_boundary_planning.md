# Backend/API boundary planning

## Purpose and status

This document is the Phase 4C-A3 docs-only backend/API boundary planning slice.
It records a future-only service-wrapper boundary for possible backend/API work.

Phase 4C-A3 changes no runtime behavior. It does not approve FastAPI, Docker,
auth, deployment, routes, source connectors, Streamlit load/rerun, CLI
load/rerun, schema changes, or any runtime implementation.

The goal is to keep future backend/API planning aligned with the existing
shared service concepts instead of creating a second analysis path.

## Phase 6E-E5 current implementation note

E5 preserves the exactly thirteen-operation local FastAPI surface. It adds no
route and no backend aggregator: React explicitly calls the existing IGDB and
Wikidata identity operations independently. The Wikidata route now performs one
fixed `wbsearchentities` request per resolve and returns at most five lightweight
direct-search candidates. Neither route calls the other, and no provider fallback,
cross-provider reconciliation, persistence, evidence, analysis, schema, report,
or deployment behavior is added. The current contract is
[documented separately](provider_neutral_progressive_identity_search_contract.md).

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

## Phase 4C-C10B v2 pushed implementation note

C10B v2 is implemented and pushed as a frontend-only consumer of the unchanged
C10A/C10A.1 custom operations. Review closure is complete, and the
user-performed manual browser smoke was reported passed. It adds fresh-file
form, factual preview, staleness, run, safe messages, shared completed results,
and current-response downloads. It adds no route, backend field, schema, provider,
persistence, retention, history, project-record, deployment, or connector work.

## Phase 4C-C11A implementation note

C11A adds exactly `GET /api/projects`, `GET /api/projects/{project_id}`, and
`DELETE /api/projects/{project_id}` plus the React Project Records mode. The
backend uses only an explicit startup `GMI_PROJECT_STORAGE_ROOT`, reuses
`ProjectPersistenceService`, and maps storage records into display-safe API
views. React can refresh, list, show, and explicitly confirm deletion; it cannot
save/create, restore, re-link/rerun, or receive the root.

The slice does not change storage version 1, public schema `3c.3`, analysis,
providers, accepted evidence, raw-input retention, generated snapshots, auth,
Docker, deployment, or source connectors.

## Phase 4C-C11B implementation note

C11B is frontend-only and keeps the backend at exactly eight operations. React
uses the already loaded guarded `GET /api/projects/{project_id}` detail to build
a typed handoff containing only display-safe title/context and the most recent
saved review summary. It issues no second detail request for handoff and adds no
restore/load/rerun endpoint or multipart field.

Applying the handoff creates a new Custom draft, clears File controls and all
prior preview/run/result/download state, and requires fresh files plus a new
successful current preview before the unchanged `POST /api/custom/run` path.
Saved review metadata remains historical display only and never becomes
validation, preview gating, multipart data, accepted evidence, or analysis input.

## Phase 4C-C11C — React Completed-Run Metadata Save implementation note

Previously recorded as: Post-C11B.

Phase 4C-C11C adds exactly `POST /api/projects` as the ninth local operation. It
accepts one strict JSON capture from a successful React Custom run
and reuses `ProjectPersistenceService` to create one new manifest and one run.
The capture is idempotent by client UUID, rejects mismatched replay, and is
published atomically so a failed write leaves no visible partial record.

The request contains only title/context, display-safe input labels, C5 review
facts, and safe run metadata. The backend constructs fixed internal references.
Neither request, response, nor stored record retains raw inputs, full paths,
generated outputs, public export bodies, evidence, or provider responses.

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
- Phase 4C-C10B v2 adds only the pushed React consumer of those unchanged
  custom operations, with no persistence, history, retention, or backend change.
- Phase 4C-C11A adds three backend-configured project metadata operations and
  the React list/show/delete workspace over the existing persistence service.
- Phase 4C-C11B adds frontend-only guarded context handoff into a reset Custom
  draft with fresh-file and new-preview requirements.
- Phase 4C-C11C adds the strict metadata-only project create operation and
  explicit React completed-run save.

The runtime includes exactly nine local operations. React can save one frozen
completed-run metadata capture, then list/show/delete it or hand off approved
display-safe context. There is no source collection, connector, crawler, URL
fetching/validation, freshness/scoring, arbitrary project editing, saved-file
recovery, automatic rerun, durable run history, generated snapshot,
provider/model/key UI, backend/API behavior beyond the nine current operations,
deployment, or schema change.

## Relationship to existing planning docs

This document is a child extension of
[`docs/productionization_architecture_boundary.md`](../product/productionization_architecture_boundary.md).
It narrows that broader productionization boundary to the future backend/API
wrapper question only.

[`docs/backend_api_react_contract_boundary_planning.md`](backend_api_react_contract_boundary_planning.md)
continues this planning line for Phase 4C-C7 by clarifying future React +
TypeScript frontend and Python backend wrapper concepts. The implemented line
now includes C8/C9 Examples, C10A/C10A.1/C10B Custom, C11A Project Records,
C11B context handoff, and the Phase 4C-C11C completed-run metadata save.
Arbitrary project editing, C6 automatic re-link/rerun, history, generated
clients/snapshots, deployment, source connectors, provider/model/key
configuration, and backend/API behavior beyond the current nine remain
unapproved.

It follows Option D from
[`docs/post_c3_persistence_productization_decision.md`](../product/post_c3_persistence_productization_decision.md)
as a docs-only planning path. Phase 4C-C8 and Phase 4C-C10A are the
narrow local backend runtime exceptions and stay separate from persistence
implementation, source connectors, Docker, auth,
deployment, schema changes, and broader backend/API work.

It does not unpause or expand source-intake planning from
[`docs/source_intake_planning_index.md`](../../source_intake_planning_index.md).
Steam/store planning remains paused at the source connector pre-approval level.

## Service wrapper contract

The C8/C10A/C11A local backend wrapper and C9/C10B/C11A React workspace wrap
existing analysis and persistence service concepts rather than duplicating
logic. Any future broader backend/API must preserve that rule.

The shared service boundary remains responsible for:

- input loading and normalization;
- provider selection;
- `cmp-*` and `fb-*` citation validation;
- deterministic analyzers;
- Markdown report rendering;
- JSON export assembly.

Streamlit, CLI, the nine-operation local FastAPI wrapper, and the React
three-mode workspace are delivery layers. All four project operations reuse the
existing persistence facade; clients must not bypass citation validation,
reinterpret metadata as evidence, or construct alternate storage/analysis paths.

Beyond the nine current operations and strict create/list/show/delete surface,
this section remains conceptual. The document defines no production routes,
deployment contract, arbitrary project editing, C6 automatic re-link/rerun,
generated clients, history/snapshot surface, or broader request/response schema.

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

C8-C10B tests cover the five analysis operations and Examples/Custom React
flows. C11A adds offline tests for root-not-configured, empty/populated list,
safe show mappings, older records, invalid/malformed/future records, confirmed
delete, original-file preservation, leakage prevention, strict TypeScript
guards, network errors, races, abort, and existing flow regressions.

Phase 4C-C11C adds offline create-contract, privacy, idempotency,
no-orphan, strict frontend response, save-state, retry, abort, and regression
coverage. Future backend/API behavior beyond the nine-operation baseline still
requires separately approved offline tests. Live provider/source calls remain
prohibited.

## Approval gate

C11A approved list/show/delete, C11B approved frontend-only context handoff, and
Phase 4C-C11C approves only create-new metadata capture from a successful React
Custom run. Phase 4C-C12 and the current Phase 4C-C13 branch add only frontend-
memory Manual Intake behavior and do not change the nine-operation API. Separate
approval remains required for arbitrary project editing, saved-file recovery,
automatic rerun, durable history, generated snapshots/clients, deployment, source
connectors, provider/model/key controls, broader API contracts, or schema/export
changes.

## Explicit non-goals

Beyond the Phase 4C-C11C nine-operation baseline, the following remain
unimplemented and unapproved:

- Arbitrary React project editing, saved-file recovery, or automatic saved-record
  rerun.
- Backend/API behavior beyond the nine current operations.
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
- Runtime behavior changes beyond the nine-operation backend or bounded React
  Examples, Custom Analysis, Manual Intake, and Project Records workspace.
- Tag creation, movement, deletion, recreation, or push.
