# Local project persistence UX contract planning

## Purpose and status

This document began as the Phase 4B-C0 docs-only planning slice for future
user-facing local project persistence UX contracts.

It defined how a future separately approved Streamlit or CLI layer could
safely expose local project persistence after Phase 4B-B1 internal storage and
Phase 4B-B2 internal service facade work. Phase 4B-C2 later implemented the
first narrow CLI subset. Phase 4C-C1 later implemented the first narrow
Streamlit subset: Custom upload-only, explicit-root save/list/view/delete
metadata for completed runs. Phase 4C-C2 later hardened Streamlit/CLI wording
and tests around those existing metadata-only surfaces.

C0 itself did not add runtime behavior. C1 now adds only the approved
Streamlit metadata surface, and C2 adds only UX/parity hardening over C1/C2
metadata records. They still do not add project load/rerun, full project
management, backend/API behavior, report changes, Markdown output changes, JSON
export shape changes, JSON schema changes, generated export snapshots, copied
raw inputs, source connectors, crawler behavior, deployment, or tags.

The current runtime remains bounded, offline, manually supplied, mock-default,
and based on the existing Streamlit and CLI paths. The current public JSON
schema remains `3c.3`.

## Relationship to Phase 4B-B1 and Phase 4B-B2

Phase 4B-B1 is the internal reference-only filesystem JSON storage foundation.
It stores explicit-root project manifests and storage-internal run records for
code/tests only. It is not Streamlit or CLI project management.

Phase 4B-B2 is the internal `ProjectPersistenceService` facade over the B1
storage foundation. It gives future layers one internal application boundary for
project manifest and run-record CRUD. It is not project save/load UX, durable
user-facing run history, generated export snapshot management, or public export
behavior.

Phase 4B-C0 plans the future UX contract over that foundation. It answers what
future Streamlit and CLI surfaces should and should not expose. Phase 4B-C2
later implements only the first narrow CLI subset of this contract: explicit
custom-run saving plus `projects` list/show/delete over an explicit storage
root. Phase 4C-C1 later implements only the first narrow Streamlit subset:
explicit-root Custom upload save/list/view/delete metadata for completed runs.
Phase 4C-C2 hardens terminology and tests across those two implemented subsets
without expanding their behavior.

## Relationship to Phase 4B-D0

[Phase 4B-D0 post-C3 persistence/productization decision checkpoint](post_c3_persistence_productization_decision.md)
records the post-C3 state after the C2 CLI persistence UX and C3 contract
hardening. Use D0 before proposing further Streamlit or CLI persistence UX
work so the next step remains a separate planning or implementation decision.

D0 does not change the meaning of this C0 contract. Its recommendation not to
proceed directly to runtime implementation is now superseded only for the
explicitly approved narrow C1 Streamlit metadata slice. D0 still does not
approve Streamlit load/rerun, CLI load/rerun, generated snapshots, copied raw
inputs, backend/API behavior, source connectors, deployment, or schema changes.

## Current baseline

Current user-facing behavior supports:

- Hades and Trails example packs.
- Custom competitor CSV input with optional `source_type` metadata.
- Feedback TXT input and feedback CSV input with optional source metadata.
- Optional project context rendered as user-supplied scoping information, not
  observed market fact.
- Markdown export plus JSON export using public schema `3c.3`.
- Structured `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
  `source_register` export fields.
- Stable `cmp-*` and `fb-*` evidence IDs assigned during ingestion.
- Mock-default provider behavior and optional OpenAI behavior limited to
  competitor-summary generation.

Current user-facing behavior includes two narrow persistence metadata surfaces
added after this C0 planning slice. CLI C2: `custom --save-project
--project-storage-root <path>` stores display-safe project/run metadata for
completed custom runs, and `projects list`, `projects show`, and `projects
delete` inspect or remove those records with the same explicit root. Streamlit
C1: Custom upload mode shows an optional local project records panel that can
save a completed run, list saved records, view display-safe details, and delete
a storage-owned project record under an explicit root. Phase 4C-C2 aligns their
wording around completed custom runs, display-safe metadata, reference-only
input metadata, no raw input copying, no generated Markdown/JSON snapshots, and
no load/rerun behavior. The app does not load or rerun saved projects, maintain
generated export snapshots, copy raw input files, or expose B1/B2 storage
records as report or public JSON fields.

`source_register` remains supplied-source metadata grouping, not scoring.
`evidence_audit` remains citation coverage, not diagnostics or readiness
scoring. `analysis_trace` remains safe reproducibility metadata, not evidence.
Project context remains user-supplied scope, not observed market fact.

## Streamlit UX contract

Phase 4C-C1 implements this narrow Streamlit subset:

- A Custom upload-only optional local project records panel.
- An explicit local project storage root; no hidden default root.
- A save-current-run action that records project metadata, user-supplied
  context, browser-upload display labels, input kinds, and safe run metadata
  through the B2 service boundary.
- A project list showing display-safe project metadata such as ID, title,
  updated timestamp, and safe run count.
- A display-safe detail view for project context, input labels/kinds, and safe
  run metadata.
- A delete-project action that removes storage-owned records and explains that
  original uploaded files are not deleted in the reference-only design.
- Phase 4C-C2 wording that makes the explicit storage root, metadata-only
  retention, no copied uploads, no generated Markdown/JSON snapshots, and no
  load/rerun behavior clear in empty states, success messages, errors, and
  delete confirmation copy.

A future separately approved broader Streamlit persistence slice could consider:

- A load-project action that restores project metadata and input references for
  review before any rerun.
- A run list or delete-run action beyond the minimal C1 latest-run detail if
  run-list or run-deletion behavior is explicitly approved.
- Missing-input-reference messaging that shows display-safe labels and recovery
  actions instead of private absolute paths.

Future Streamlit UX must keep the current analysis path intact. Persistence
should wrap existing service boundaries and must not create a second ingestion,
analysis, citation-validation, report-rendering, or export path.

Future Streamlit UX must not expose the following without later approval:

- Copied raw input retention.
- Generated Markdown or JSON snapshot management.
- Full project editor behavior.
- Review-state or exclusion-state workflow.
- Source connector or crawler output.
- Backend/API behavior.
- Public JSON export fields derived from storage-internal records.
- Credentials, `.env` values, tokens, cookies, private paths, raw provider
  payloads, or full prompts.

## CLI UX contract

Phase 4B-C2 implements this narrow CLI subset:

- `custom --save-project --project-storage-root <path>` for explicit opt-in
  metadata persistence after a completed custom run.
- `projects list` for display-safe project metadata.
- `projects show <id>` for display-safe project details, input-reference labels,
  and safe run metadata.
- `projects delete <id>` for deterministic project deletion under the approved
  local storage root.

C2 preserves existing `examples`, `sample`, and `custom` behavior unless the
user opts in to saving a completed custom run. Phase 4C-C2 aligns CLI wording
with the Streamlit panel by describing saved records as explicit-root,
metadata-only local project records with reference-only input metadata and no
raw input or generated export copying.

A future separately approved CLI persistence slice could consider:

- `projects runs list <id>` if run listing is explicitly approved.
- Project load or rerun commands after missing-input-reference behavior and
  rerun semantics are scoped.
- Generated snapshot management, full project editing, input-copy management,
  or review-state management if each behavior is separately approved.

Those future behaviors carry higher risk because they can blur current runtime
inputs, storage-owned records, public exports, and user-owned raw files.

CLI errors should remain path-safe and actionable. They should name the
affected project or display label and explain the recovery action without
printing private absolute paths in public surfaces.

## Project and run lifecycle contract

A future user-facing project should be a local, single-user container for
display-safe project metadata, user-supplied context, reference-only input
metadata, and storage-internal links to run records. It is not a public JSON
export field by default.

A future run should be one completed invocation of the existing shared analysis
service over accepted runtime inputs and provider configuration, ending in a
validated analysis result. A run record should be storage-internal and should
store only safe metadata unless a future slice explicitly approves generated
snapshot retention.

Editable project metadata candidates:

- Project title.
- User-supplied target market.
- User-supplied platforms.
- User-supplied genre.
- User-supplied audience.
- User-supplied business question.
- Display-safe input labels or references.

Immutable run metadata candidates:

- Run ID.
- Created timestamp.
- Provider mode and safe provider/model metadata.
- Public JSON schema version used by the run.
- Safe `analysis_trace`-style metadata.
- Input reference IDs used by the run.
- Storage-internal generated snapshot references only if snapshots are later
  approved.

Future reruns should create a new run record. They should not mutate historical
run records or reinterpret past generated outputs. If future snapshots are
approved, reruns should create new snapshot references rather than overwrite old
ones.

The storage-internal manifest or run-record version remains separate from the
public JSON export schema. Changing storage records does not automatically
change public schema `3c.3`.

## Retention and privacy boundary

Reference-only input retention remains the safest first user-facing UX
candidate. It lets a project remember which manually supplied files were used
without creating hidden copies of raw input files.

Do not copy raw inputs without separate approval. Do not retain credentials,
`.env` files, API keys, tokens, cookies, private or account-gated material, raw
provider payloads, full prompts, sensitive personal data, or private absolute
paths in public docs, reports, JSON exports, logs, errors, screenshots,
fixtures, or prompts.

Future generated Markdown and JSON snapshots remain deferred unless separately
approved. If approved later, snapshot retention must define immutable snapshot
behavior, naming, collision handling, deletion, schema-version recording, and
secret/path leakage checks.

Imported text remains untrusted data. Stored text must not become instructions,
source authority, accepted evidence, or report output without an approved review
and mapping step.

## Missing input reference and error-message contract

Future UX should treat missing referenced input files as recoverable project
state, not automatic project deletion.

When a referenced file is missing, moved, unreadable, or outside an approved
path policy, future UX should:

- Show the project still exists.
- Show a display-safe input label, input kind, and affected action.
- Explain recovery options, such as relinking the input, choosing a new file,
  deleting the run reference, or deleting the project.
- Avoid printing private absolute paths in public surfaces.
- Avoid deleting the project or historical run records unless the user chooses a
  delete action.

Path-safe error messages should explain what failed, which display-safe object
is affected, and what the user can do next. They must not reveal credentials,
private paths, raw source text, raw provider payloads, full prompts, or private
account-gated material.

## Schema and export boundary

Phase 4B-C0 changes no Markdown report shape and no public JSON export shape.
Phase 4B-C2 also keeps Markdown report shape and public JSON export shape
unchanged. The current public JSON schema remains `3c.3`.

Storage-internal records, project manifests, run records, missing-input status,
UX state, display labels, deletion state, and storage versions are not
automatically public JSON fields.

Any future public export change requires schema-version discussion before
implementation. A storage-internal change should not force a public schema bump
unless the public export shape or field meaning changes.

## Future runtime test readiness

If a future runtime UX slice is approved, it should include offline tests for:

- Hades example-pack behavior.
- Trails example-pack behavior.
- Custom competitor CSV plus feedback TXT behavior.
- Custom competitor CSV plus feedback CSV behavior.
- Service-boundary wrapping through the existing analysis service.
- Missing input reference behavior.
- Delete project behavior.
- Delete run behavior if run deletion is approved.
- Secret leakage checks.
- Private path leakage checks.
- No live network calls.
- Citation validation before render and export.
- `source_register` boundaries as metadata grouping, not scoring.
- `evidence_audit` boundaries as citation coverage, not diagnostics.
- `analysis_trace` boundaries as safe reproducibility metadata, not evidence.

Persistence must wrap existing service boundaries and must not create a second
analysis path. Streamlit and CLI UX tests should prove that current example,
sample, custom, Markdown, JSON, provider, analyzer, and citation contracts remain
unchanged unless a future approved slice explicitly changes them.

## Documentation impact

Future user-facing persistence slices must review and update affected docs in
the same branch. At minimum, review:

- `AGENTS.md`.
- `PROJECT_HANDOFF.md`.
- `README.md`.
- `docs/architecture.md`.
- `docs/productionization_architecture_boundary.md`.
- `docs/local_project_persistence_planning.md`.
- `docs/local_persistence_implementation_readiness_checklist.md`.
- `docs/local_persistence_storage_design_decision.md`.
- `docs/local_project_persistence_ux_contract.md`.
- `docs/phase3_acceptance_framework.md`.
- `docs/project-positioning.md`.
- `docs/demo_walkthrough.md`.
- `docs/sample_report.md` if report output changes.

Documentation must keep current behavior separate from future behavior. It may
describe the Phase 4B-C2 CLI opt-in custom-run save and `projects`
list/show/delete behavior, the Phase 4C-C1 Streamlit Custom upload
save/list/view/delete metadata panel, and the Phase 4C-C2 local-records wording
and test hardening, but must not say Streamlit can load/rerun projects, that CLI
load/rerun exists, that durable generated snapshots are retained, that raw
inputs are copied, or that public JSON schema changed.

## Approval decision

Original C0 decision: `Accept for UX contract planning only`.

Phase 4B-C0 remains planning context for Streamlit or CLI local project
persistence UX. Phase 4B-C2 and Phase 4C-C1 are the separately approved
implemented subsets. Phase 4C-C2 is a separately approved hardening pass over
those subsets. C1 approves only Streamlit Custom upload save/list/view/delete
metadata, and C2 hardening approves only wording/test alignment; neither
approves load/rerun, generated snapshots, copied raw inputs, backend/API
behavior, or schema changes.

Future persistence beyond C1/C2 requires separate explicit approval with:

- Bounded runtime scope.
- Offline tests.
- Documentation updates.
- Retention and privacy review.
- Missing-reference and deletion behavior.
- Public schema/export impact review.
- Explicit non-goals.

## Explicit non-goals

Phase 4B-C0 does not add or approve:

- Runtime behavior changes.
- Python source changes.
- Tests.
- Streamlit project load/rerun.
- Streamlit full project manager UI beyond the C1 metadata panel.
- CLI project load/rerun beyond existing C2 commands.
- Project save/load UX.
- Durable user-facing run history.
- Generated Markdown snapshots.
- Generated JSON snapshots.
- Copied raw inputs.
- Source connectors.
- Crawlers.
- URL fetching.
- URL validation.
- Official Steam API support.
- SteamKit support.
- SteamDB support.
- Network behavior.
- Provider changes.
- Analyzer changes.
- Markdown report output changes.
- Public JSON export shape changes.
- JSON schema changes.
- Backend/API behavior.
- FastAPI.
- Docker.
- Deployment.
- Example-pack changes.
- Screenshots.
- Tags.
