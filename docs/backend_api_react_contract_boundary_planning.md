# Backend API / React Frontend Contract Boundary Planning

## C7 purpose and authority

Phase 4C-C7 is a docs-only high-risk-boundary planning slice. It clarifies how a
future React + TypeScript frontend and a future Python backend wrapper could
meet at a contract boundary without approving or implementing that runtime.

C7 changes no runtime behavior. It does not approve FastAPI, Docker, auth,
deployment, concrete routes, endpoint paths, HTTP methods, concrete
request/response schemas, Pydantic models, source connectors, crawlers, URL
fetching, source scoring, schema changes, provider expansion, analyzer changes,
generated snapshot retention, raw input retention, or tag actions.

The authority of this document is conceptual. Future implementation must still
come through a separately approved bounded slice.

## Phase 6E-E5 current implementation note

E5 keeps orchestration at the React boundary: one explicit name Search starts
the existing Wikidata and configured IGDB routes independently, separate source
states settle progressively, and nonempty groups append in completion order. The
backend remains two strict source-specific operations with no aggregation or
cross-call. Wikidata initial discovery is one fixed lightweight
`wbsearchentities` request. Confirmed identity and research objective are separate
typed UI state and only the confirmed title plus current objective may enter the
existing approved-only handoff. E5 adds no route, persistence, evidence, analysis,
schema, report/export, provider, auth, deployment, or generated-client behavior.

## Phase 4C-C8 implementation note

Phase 4C-C8 is the separately approved local backend wrapper MVP after C7. It
implements only health, examples catalogue, and checked-in Hades/Trails example
run paths over the existing example registry and shared service. The Phase 4C-C8 envelope
separates `data`, `warnings`, and `errors`; example runs return rendered
Markdown, the current public JSON export object, safe run/provider/schema
metadata, and structured `analysis_trace`, `executive_snapshot`,
`evidence_audit`, and `source_register` copied from the existing export path.

Phase 4C-C8 does not implement React, custom upload APIs, custom input preview APIs,
project records APIs, C6 re-link/rerun APIs, run history, generated clients,
generated Markdown/JSON snapshot retention, raw input retention, auth, Docker,
deployment, source connectors, crawlers, URL fetching, source scoring, provider
expansion, analyzer changes, public export changes, or schema changes.

## Phase 4C-C9 implementation note

Phase 4C-C9 is the separately approved local React shell over the C8 backend
subset. It implements a minimal Vite React + TypeScript app under `frontend/`
that calls only the C8 health, examples catalogue, and checked-in example-run
paths. It renders backend health, the returned Hades/Trails examples, run state,
safe warnings/errors, rendered Markdown, the current public JSON export object,
safe run/provider/schema metadata, structured `analysis_trace`,
`executive_snapshot`, `evidence_audit`, and `source_register`, and optional
client-side Markdown/JSON downloads from the current in-memory response.

Phase 4C-C9 does not implement custom upload APIs, custom input preview APIs,
project records APIs, C6 re-link/rerun APIs, run history, generated clients,
auth, Docker, deployment, source connectors, crawlers, URL fetching, source
scoring, provider expansion, analyzer changes, public export changes, schema
changes, or generated Markdown/JSON snapshot retention.


## Phase 4C-C10A implementation note

Phase 4C-C10A is the separately approved backend-only custom preview and custom
analysis wrapper after C8/C9. It implements `POST /api/custom/preview` and
`POST /api/custom/run` for fresh multipart uploads over the existing custom
input preview helpers and `run_custom_analysis()` service path. Preview returns
display-safe input review facts without analysis, provider calls, persistence,
or report/export output. Custom run returns the same Markdown and public JSON
export schema `3c.3` already produced by the service, plus safe run metadata
and structured `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
`source_register`.

Phase 4C-C10A does not implement React Custom Analysis integration, project
records APIs, C6 re-link/rerun APIs, run history, generated clients, auth,
Docker, deployment, source connectors, crawlers, URL fetching, source scoring,
provider expansion, analyzer changes, public export changes, schema changes,
raw upload retention, generated Markdown/JSON snapshot retention, or frontend
behavior.

## Phase 4C-C10A.1 completed hardening note

Phase 4C-C10A.1 is complete and pushed on `main` as commit
`8e275ec9af0fbb294c7353d6645a288e4424c6c8`. It keeps the C10A success
contract unchanged while providing stable safe error categories for malformed
requests, custom-input validation, provider configuration/execution, citation
validation, invalid exports, and unexpected internal failures. It validates the
complete existing `AnalysisExport` plus exact Markdown equality before success
assembly. Known uploads use bounded reads and project-controlled close only on
endpoint-executed paths; pre-endpoint cleanup remains framework-owned. These
categories were suitable for a future React client to display, but C10A.1 did
not implement that client or approve C10B; at C10A.1 completion no frontend,
endpoint, schema, persistence, retention, dependency, provider, or analyzer
behavior was added.

## Phase 4C-C10B v2 pushed implementation note

C10B v2 is implemented and pushed. React preserves the C9 examples flow while
consuming the unchanged custom preview/run contracts with metadata-only
validation, mandatory current-preview gating, request snapshots, abort/race
guards, shared result presentation, and no browser storage, raw upload reading,
persistence, history, or snapshot retention. The narrow fix pass restores C9
Examples semantics and five-tab result views, guards body-consumption aborts and
late async state writes, and passes 54 frontend tests across five files. Review
closure is complete, and the user-performed manual browser smoke was reported
passed. The slice is part of pushed `main`.

## Phase 4C-C11A implementation note

C11A adds a third top-level React Project Records mode over exactly three new
local operations: project list, show, and delete. `GMI_PROJECT_STORAGE_ROOT` is
backend startup configuration only; blank/unset returns a safe root error and no
request or response carries the root. Explicit API view models exclude internal
storage references, raw inputs, paths, and generated outputs.

React uses strict response guards plus abort/sequence protection and requires
explicit deletion confirmation. C11A itself did not create/save, restore,
re-link/rerun, select files, retain browser state, or download saved outputs.
Storage version 1, public JSON `3c.3`, analysis/provider/evidence contracts, and
earlier Example/Custom operations stay unchanged.

## Phase 4C-C11B implementation note

C11B implements the previously planned React continuity flow without a new
backend operation. `ProjectRecordsWorkspace` emits only the currently rendered,
selected, non-stale `ProjectDetail`; `App` coordinates a monotonic one-time
handoff and accessible overwrite confirmation; `CustomAnalysisWorkspace` keeps
ownership of values, Files, preview/run state, results, and the compact saved
reference notice.

The handoff includes only project ID/title, approved title/context values, and
the most recent run's display-safe review summary. Applying it aborts and
invalidates old preview/run requests, clears both File controls and all prior
preview/result/download state, and requires fresh files plus a new current
preview. It neither restores saved inputs/output nor adds a field to the existing
eight-field multipart request.

## Phase 4C-C11C — React Completed-Run Metadata Save implementation note

Previously recorded as: Post-C11B.

Phase 4C-C11C adds exactly `POST /api/projects` and keeps the two Custom
multipart contracts unchanged. React freezes one capture per successful Custom
run from the reviewed request, leaf display labels, input-review facts, and safe
run trace, then submits only that strict JSON metadata. The backend derives
stable project/run IDs from the capture UUID and constructs the internal
references.

Exact replay is idempotent; mismatched replay conflicts safely. Atomic
create-with-run publication leaves no visible empty project, orphan run, or
manifest pointing at a missing run. Save pending blocks Custom mutation and C11B
handoff replacement; failure retains the immutable capture, result, and current
downloads for retry.

## Current runtime baseline to preserve

The current implemented baseline remains:

- Bounded offline manual inputs.
- Streamlit Hades and Trails example packs.
- Streamlit Custom upload with competitor CSV plus feedback TXT/CSV.
- Streamlit Custom upload display-safe input preview/review.
- CLI `custom-preview` display-safe input review.
- Optional user-supplied project context.
- CLI `examples list`, `examples run <id>`, `sample`, `custom`, and
  `custom-preview`.
- Phase 4C-C8 local FastAPI wrapper paths for health, examples catalogue, and checked-in
  Hades/Trails example runs over the existing shared service path.
- Phase 4C-C9 local React shell over only those C8 paths.
- Phase 4C-C10A backend-only custom preview/run paths over fresh multipart
  uploads and the existing custom preview/analysis boundaries.
- Pushed Phase 4C-C10B v2 React Custom preview/run integration over those
  unchanged operations, with review closure complete and user-performed manual
  browser smoke reported passed; no storage/history/retention is added.
- Phase 4C-C11A adds three backend-configured project metadata operations and
  the React Project Records list/show/delete mode with strict safe views.
- Phase 4C-C11B adds the frontend-only guarded saved-context handoff, complete
  Custom reset, and mandatory fresh-file/current-preview rerun gate.
- Phase 4C-C11C adds the ninth local operation and one explicit React completed-
  run metadata save with idempotent, no-orphan create semantics.
- Phase 4C-C12 adds the volatile React Manual Intake mapping workbench; Phase
  4C-C13 adds frontend-only feedback batch entry. Neither changes the API.
- Mock default; optional OpenAI competitor-summary only.
- Markdown/JSON export schema `3c.3`.
- Structured `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
  `source_register`.
- CLI explicit-root custom-run metadata persistence through
  `custom --save-project --project-storage-root <path>` plus `projects list`,
  `projects show`, and `projects delete`.
- Streamlit Custom upload-only explicit-root local project records for completed
  runs: save/list/view/delete display-safe metadata through
  `ProjectPersistenceService`.
- Phase 4C-C5 completed-run review metadata: completed Custom local project
  records can store/display compact display-safe input review facts in
  Streamlit saved-record details and CLI `projects show`, with older-record
  fallback.
- Phase 4C-C6 Streamlit saved Custom run re-link / re-upload rerun MVP:
  selected saved Streamlit records can restore display-safe title/context fields
  and show saved C5 input review metadata, but fresh competitor CSV and
  player-feedback TXT/CSV uploads are required before rerun; saved metadata is
  not analysis input.

## Product goal and user-facing purpose

C9/C10B make Examples and fresh-file Custom Analysis focused React workspaces.
C11A adds bounded metadata continuity through list/show/delete, and C11B adds
display-safe context handoff. Phase 4C-C11C closes the loop with one
create-new metadata capture from a successful completed run, without exposing a
root, saved files, or generated outputs.

The nine-operation Python wrapper keeps delivery concerns separate from domain
and storage behavior by reusing shared analysis services and
`ProjectPersistenceService`. React remains a thin typed consumer. Citation
validation, mock-default behavior, public JSON `3c.3`, accepted evidence, and
analysis output stay unchanged.

## Explicit non-goals and approval boundary

Phase 4C-C11C is the only approved backend/API widening after C11A/C11B. Phase
4C-C12 and the current Phase 4C-C13 branch add only bounded frontend-memory
Manual Intake behavior; the broader items below remain out of scope:

- Backend/API runtime behavior beyond the nine current operations.
- Arbitrary React project editing, saved-file restore, or automatic saved-record
  re-link/rerun.
- Competitor batch entry, file import, automatic approval, or candidate
  persistence.
- Docker, auth, deployment, background jobs, or queues.
- Production routes, broader status-code mapping, or framework-specific request
  handling beyond the local wrapper.
- Concrete production request/response schemas, Pydantic models, TypeScript
  interfaces, or generated clients.
- Source collection, source connectors, crawlers, scraping, URL
  fetching/validation, source freshness tracking, or source scoring.
- Provider expansion, analyzer changes, report-output changes, public JSON
  export changes, or JSON schema changes.
- Generated Markdown/JSON snapshot retention.
- Raw upload copying, raw input retention, full local file path retention, raw
  feedback excerpt retention, or raw competitor row retention.
- Source candidates, candidate registries, review queues, assisted manual
  workbench runtime behavior, or accepted-evidence expansion.

Source candidates are not accepted evidence. Accepted evidence still means
normalized current-pipeline `cmp-*` and `fb-*` records. `source_register`
remains supplied source metadata grouping. `evidence_audit` remains citation
coverage.

## Implemented and future React + TypeScript user flows

C9 through Phase 4C-C11C implement Examples, Custom, Project Records, bounded
saved-context handoff, and completed-run metadata save subsets below. Phase
4C-C12 adds volatile Manual Intake mapping, and the current Phase 4C-C13 branch
adds bounded feedback batch entry. Future React work, if separately approved,
should keep UI state separated by purpose:

- Example pack selector: lists checked-in examples and lets the user select a
  fixture-backed run path.
- Custom upload form: collects title, optional project context, competitor CSV,
  and feedback TXT/CSV.
- Input review panel: displays factual recognition of uploaded files and
  supplied/missing context before analysis.
- Analysis run state: tracks idle, review-ready, running, completed, and
  failed states without duplicating analysis logic.
- Report/result view: renders the returned analysis result and preserves the
  distinction between observed inputs and analysis/inference outputs.
- Evidence audit/source register display: shows citation coverage and supplied
  source metadata grouping without source scoring.
- Project records panel: lists, opens, and deletes display-safe local metadata
  records through the backend wrapper.
- C11B saved-context handoff: copies approved title/context from the guarded
  current detail, shows compact historical review facts, clears current Files and
  analysis state, and requires fresh uploads plus a new preview before rerun.
- Completed-run metadata save: freezes safe metadata at successful-run time,
  blocks duplicate/pending mutation, and retains result/downloads across safe
  failure or success without storing the outputs.
- Export/download actions: downloads the current Markdown/JSON outputs without
  implying generated snapshot retention.
- Error banner / field error display: presents safe user-facing errors without
  raw uploads, full local paths, secrets, stack traces, or raw provider payloads.

React must not duplicate analysis logic. React must not treat input preview
metadata as evidence. React must not treat saved local project metadata as
analysis input. React should keep input review state, analysis result state,
project record state, and export state separate.

## Future Python backend operation families

These operation families are conceptual only. They are not endpoints, routes, or
HTTP methods.

| Operation family | User-facing purpose | Existing service concept to wrap | Payload category | Response envelope principle | Boundary and test expectations |
| --- | --- | --- | --- | --- | --- |
| Examples catalogue | Show available checked-in example packs. | Example registry. | Catalogue/filter controls only. | Return display-ready example summaries with safe metadata and no analysis result. | Implemented in Phase 4C-C8 as local MVP `GET /api/examples` and consumed by the C9 React shell; remains offline and fixture-backed; no source collection. |
| Example run | Run a selected checked-in example pack. | Existing sample/custom analysis service path through example registry routing. | Example selection plus export preference signals. | Return completed analysis data, rendered outputs, safe run metadata, and safe warnings/errors. | Implemented in Phase 4C-C8 as local MVP `POST /api/examples/{example_id}/run` and consumed by the C9 React shell; uses mock-default behavior and the shared service; no second analysis path. |
| Custom input preview | Recognize custom competitor CSV and feedback TXT/CSV before analysis. | Existing custom input preview and ingestion helpers. | Fresh uploaded file data plus optional project context. | Return factual display-safe input review facts and field-level errors. | Implemented in Phase 4C-C10A as local backend-only `POST /api/custom/preview`; must not call a provider, write report files, save records, retain uploads, or treat preview facts as evidence. |
| Custom analysis with file upload | Run a completed Custom analysis from fresh files. | Existing `run_custom_analysis()` service path. | Fresh competitor and feedback files plus title/context. | Return validated analysis result, Markdown/JSON output strings, safe trace metadata, and safe diagnostics. | Implemented in Phase 4C-C10A as local backend-only `POST /api/custom/run`; preserves citation validation, mock default, JSON schema `3c.3`, and public export shape. |
| Completed-run metadata create | Save one new metadata-only record after a successful React Custom run. | `ProjectPersistenceService`. | Frozen title/context, display-safe labels, review facts, safe run metadata, and capture UUID only. | Return a display-safe project summary with created/replay flags. | Implemented in Phase 4C-C11C as strict JSON `POST /api/projects`; idempotent and atomic; no raw inputs, outputs, paths, root, or internal references in the public contract. |
| Project records list/show/delete | Manage local display-safe metadata records. | `ProjectPersistenceService`. | Explicit storage-root selection and record identifiers managed by storage. | Return display-safe record summaries/details or deletion confirmation with safe errors. | Must not expose raw inputs, full paths, raw excerpts, generated snapshots, or analysis input from saved metadata. |
| Frontend saved-context handoff | Let users start a fresh-file run from saved display-safe context. | Already loaded guarded `ProjectDetail` plus existing Custom state. | No new backend payload; handoff is a typed local event. | No new response; Custom resets locally before ordinary preview/run requests. | Implemented in C11B without a backend operation; fresh competitor CSV and feedback TXT/CSV plus a new preview remain mandatory, and saved metadata remains display-only. |
| Markdown/JSON export/download | Let users download the current generated outputs. | Existing report renderer and JSON export assembly returned by analysis service. | Current completed analysis result reference in active interaction state. | Return downloadable Markdown/JSON output generated from the current result. | Must not imply durable generated snapshot retention unless separately approved. |
| Error handling and safe diagnostics | Give users actionable recovery guidance. | Existing application, ingestion, provider, storage, and validation error boundaries. | Safe context about the attempted operation family. | Return stable error category, user-facing message, optional field pointers, and sanitized diagnostic hints. | Must not leak raw uploads, full paths, secrets, stack traces, complete prompts, or raw provider responses. |

## Conceptual payload categories and response envelope principles

Future contracts should describe payload categories before schemas:

- Catalogue payloads for example discovery.
- Fresh-upload payloads for preview and custom analysis.
- Context payloads for user-supplied title, target market, platform, genre,
  audience, and business question values.
- Frozen metadata-capture payloads for one completed-run project create.
- Record-reference payloads for display-safe local project metadata operations.
- Export payloads for the current completed result.
- Safe-diagnostic payloads for user-facing errors and recovery guidance.

Response envelope principles should be stable even if the implementation
framework changes:

- Separate data, warnings, and errors.
- Include only display-safe metadata by default.
- Keep input review facts separate from accepted evidence.
- Keep analysis result state separate from project record state.
- Keep export/download state separate from generated snapshot retention.
- Include safe traceability metadata without exposing raw provider payloads,
  prompts, secrets, or full local paths.
- Preserve deterministic offline behavior for mock-default examples and tests.

## Error taxonomy

Future backend/frontend contracts should use an error taxonomy that is stable
enough for React to render consistently without exposing implementation details:

| Error category | Meaning | Safe UI behavior |
| --- | --- | --- |
| Input recognition | The uploaded file type or structure cannot be recognized. | Show field-level guidance and accepted format expectations. |
| Input validation | Recognized input is missing required fields or contains invalid values. | Show display-safe missing/present facts and recovery steps. |
| Project context | User-supplied title or optional context fields are missing or too long. | Highlight affected fields without treating context as evidence. |
| Provider configuration | Optional provider mode is misconfigured. | Explain required configuration without leaking secrets. |
| Provider execution | Optional provider call failed. | Show actionable failure guidance without raw provider responses. |
| Citation validation | Generated or derived output references unresolved evidence IDs. | Stop render/export and report that citation validation failed. |
| Persistence root | Explicit storage root is missing, inaccessible, or invalid. | Ask the user to choose a valid local root without showing full paths when unsafe. |
| Project record | A saved metadata record is missing, malformed, or unsupported. | Show safe not-found/unsupported guidance and avoid using it as analysis input. |
| Export availability | Markdown/JSON output is not available because analysis has not completed. | Ask the user to complete analysis first. |
| Privacy boundary | A diagnostic would include unsafe data. | Return a generic safe diagnostic and retain the privacy boundary. |
| Unexpected internal | The operation failed outside known categories. | Show a generic recovery message without stack traces. |

## File upload and export/download contract principles

Future file upload behavior should preserve the current bounded manual-input
contract:

- Fresh uploads are required for custom analysis and C6-style re-link / re-upload
  reruns.
- Uploaded bytes may be used during the active preview or analysis operation but
  must not be retained as saved project metadata.
- Full local file paths must not be stored or exposed as display metadata.
- Preview facts are factual recognition of current inputs, not analysis,
  accepted evidence, source scoring, upload diagnostics scoring, validation
  scoring, acceptance scoring, or dataset readiness scoring.
- Analysis must still pass through the existing custom ingestion and
  `run_custom_analysis()` path.

Future export/download behavior should preserve the current public export
contract:

- Markdown and JSON outputs remain products of the completed analysis result.
- JSON schema remains `3c.3` unless a separately approved schema slice changes
  it.
- Download actions should not imply generated Markdown/JSON snapshot retention.
- Durable generated snapshot retention requires separate approval because it
  changes storage, privacy, and lifecycle expectations.

## Project records and C6 re-link / re-upload rerun contract

Future React/backend planning should carry forward the C6 rule:

- A saved completed Custom record may restore display-safe title/context fields.
- A saved completed Custom record may show compact C5 input review metadata.
- Saved input review metadata is display-only context.
- Saved input review metadata is not evidence.
- Saved input review metadata is not analysis input.
- Saved local project metadata is not analysis input.
- Fresh competitor CSV and feedback TXT/CSV uploads are required before rerun.
- Rerun must use the existing Custom upload ingestion and
  `run_custom_analysis()` service path.

The user-facing contract should make this distinction obvious: restored context
helps the user re-enter a workflow; fresh uploads supply the only data used for
the next analysis.

## Storage, privacy, and retention matrix

| Item | Retained? | Can retained data be analysis input? | Contract note |
| --- | --- | --- | --- |
| Display-safe project context | Yes, in local metadata records when explicitly saved. | No. | May prefill user-editable fields for re-link / re-upload, but fresh analysis uses current submitted context and files. |
| Local metadata records | Yes, under an explicit local storage root. | No. | Records support strict completed-run metadata create, list/show/delete, and display-safe continuity only. |
| Compact C5 input review metadata | Yes, when saved with a completed Custom record. | No. | Display-only facts; not evidence, scoring, or analysis input. |
| Raw uploaded bytes beyond active operation | No. | No. | Fresh uploads can be used for the active preview/analysis operation only. |
| Raw competitor rows | No. | No. | Normalized current-run records become accepted evidence only through the existing ingestion path. |
| Raw feedback excerpts | No. | No. | Normalized current-run feedback becomes accepted evidence only through the existing ingestion path. |
| Full local file paths | No. | No. | Avoid privacy leakage and machine-specific state. |
| Generated Markdown/JSON snapshots | No. | No. | Downloads are generated from current completed results; retention requires separate approval. |
| Credentials/secrets | No. | No. | Provider configuration must not leak into records, exports, logs, or diagnostics. |
| Source candidates/review queue states | No. | No. | Candidate registries and runtime review queues are not approved. |

## Evidence contract preservation

The future contract boundary must preserve the current evidence model:

- Accepted evidence is only normalized current-pipeline `cmp-*` and `fb-*`
  evidence.
- Source candidates are not accepted evidence.
- Input preview metadata is not accepted evidence.
- Saved local project metadata is not accepted evidence.
- Saved C5/C6 review metadata is not accepted evidence and must not become
  analysis input.
- `source_register` remains supplied source metadata grouping over normalized
  evidence records; it is not source scoring, source credibility assessment,
  source ranking, upload diagnostics, validation scoring, or dataset readiness
  assessment.
- `evidence_audit` remains citation coverage over generated outputs; it is not
  source scoring, diagnostics, validation scoring, acceptance scoring, or source
  readiness scoring.
- Citation validation must happen before report rendering and JSON export.

## Future implementation test checklist

A future implementation slice should include tests proving the relevant
boundaries. Phase 4C-C8/C9/C10A now cover the examples wrapper, React examples
shell, and backend custom preview/run subset; future slices should preserve and
extend that coverage as needed:

- The backend wrapper calls the existing shared service and does not create a
  second analysis path.
- Example run remains offline and mock-default.
- Custom preview does not call a provider, write report files, or save project
  records.
- Custom analysis preserves citation validation and JSON schema `3c.3`.
- Project records APIs return display-safe metadata only.
- Re-link / re-upload rerun requires fresh competitor CSV and feedback TXT/CSV.
- Saved metadata is display-only and not analysis input.
- Error responses do not leak raw uploads, full local paths, secrets, stack
  traces, complete prompts, or raw provider responses.
- No source connector, crawler, URL fetching, source scoring, provider
  expansion, analyzer expansion, schema change, or generated snapshot retention
  appears in the future implementation by accident.

## Candidate next implementation paths after C7

These are candidates only and approve nothing by themselves:

| Candidate path | Risk | Why it may be useful | Boundary |
| --- | --- | --- | --- |
| Contract fixtures / view-model fixtures only | Low | Lets React/backend concepts be reviewed without runtime behavior. | No backend runtime, no React runtime, no source collection, no schema change. |
| Backend wrapper spike over existing service | High-risk runtime | Phase 4C-C8 now proves this narrowly for examples catalogue and checked-in example runs. | Further backend wrapper scope still requires separate approval; no source connectors, no provider expansion, no schema change. |
| React mock-client prototype using static fixtures | Low-to-medium, depending on scope | Lets UI state separation be evaluated before backend runtime. | Static fixtures only; no live backend, no analysis duplication. |
| Backend runtime contract tests | Medium-to-high, depending on whether runtime exists | Proves wrapper behavior and privacy/error boundaries. | Requires approved backend runtime scope or fixture-only contract harness. |
| Later broader FastAPI/API implementation | High-risk runtime | Could extend beyond the current nine-operation local wrapper. | Requires separate approval for new routes, contracts, retention, deployment implications, and tests. |
| Later generated snapshot retention | Medium-risk runtime | Could support durable downloads/history. | Requires separate retention, privacy, storage, and export lifecycle approval. |
| Later source connector/source intake runtime | High-risk runtime | Could move toward real research-agent behavior. | Requires separate compliance, source mapping, evidence, storage, and testing approval. |

C7 itself was docs-only high-risk-boundary planning. C8-C10B implement Examples
and Custom Analysis; C11A adds project metadata list/show/delete; C11B adds
saved-context handoff; and Phase 4C-C11C adds strict completed-run metadata
create. Backend/API runtime beyond the nine current operations remains high-risk.
Deeper React continuity ranges from medium risk to high risk when it requires new
retention or backend contracts. Generated snapshots remain medium-risk;
connectors, URL fetching, and crawlers remain high-risk runtime.

## C7 acceptance checklist

- The new planning boundary is documented without routes, endpoint paths, HTTP
  methods, concrete schemas, Pydantic examples, or implementation-style code.
- The document uses conceptual operation families, payload categories, response
  envelope principles, and error taxonomy language.
- The current C6 runtime baseline remains intact.
- The React boundary keeps input review state, analysis result state, project
  record state, and export state separate.
- Saved C5/C6 input review metadata remains display-only and is not analysis
  input.
- Accepted evidence remains limited to normalized current-pipeline `cmp-*` and
  `fb-*` evidence.
- `source_register` remains supplied source metadata grouping, not source
  scoring.
- `evidence_audit` remains citation coverage, not validation scoring or dataset
  readiness scoring.
- Storage/privacy/retention expectations distinguish retained display-safe
  metadata from unretained raw inputs, full paths, generated snapshots, secrets,
  and source-candidate state.
- Candidate next paths are framed as options requiring separate approval.
- Authority docs distinguish the implemented Phase 4C-C11C nine-operation API
  and bounded Phase 4C-C12/C13 frontend behavior from broader unapproved work.
