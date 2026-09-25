# Local persistence implementation readiness checklist

## Purpose and status

This document is the Phase 4B-A3 docs-only planning slice for local persistence implementation readiness and storage design review.

It translates the Phase 4B-A2 local project persistence planning document into a practical pre-implementation gate for a possible future local single-user persistence implementation. It helps future contributors decide whether a storage implementation is ready to be scoped, should be deferred, or should be rescoped before implementation work begins.

This document does not approve implementation. It does not add runtime persistence, storage, a project repository, project save/load behavior, Streamlit project management, CLI project commands, backend or API behavior, Markdown report changes, JSON export shape changes, JSON schema changes, Python source changes, tests, deployment configuration, source connectors, crawlers, URL fetching, URL validation, scoring, diagnostics, packet import, packet parsing, packet validation, provider expansion, analyzer changes, or tags.

The current user-facing runtime remains bounded, offline, manually supplied,
and based on the existing Streamlit and CLI paths. Phase 4B-B1 adds only an
internal storage foundation used by code/tests, Phase 4B-B2 adds only an
internal service facade over that foundation, Phase 4B-C2 adds narrow CLI
metadata persistence for completed custom runs, and Phase 4C-C1 adds narrow
Streamlit Custom upload metadata persistence. The current JSON schema remains
`3c.3`. Mock remains the default provider.

## Relationship to Phase 4B-A0 and Phase 4B-A2

[Phase 4B-A0 productionization architecture boundary](../product/productionization_architecture_boundary.md) defines the broad future productionization boundary: conceptual persistence, conceptual backend/API surfaces, future source intake, deployment, privacy, schema/export gates, testing gates, and documentation gates.

[Phase 4B-A2 local project persistence planning](local_project_persistence_planning.md) narrows only the future persistence part of that boundary into local single-user planning. It defines retained object categories, retention and deletion questions, privacy boundaries, schema/export impact, testing readiness, documentation impact, approval language, and explicit non-goals.

Phase 4B-A3 turns Phase 4B-A2 into an implementation-readiness and storage-design gate. It is a checklist for future review. It is not storage code, a storage contract, a migration format, or approval for a runtime persistence slice.

[Phase 4B-A4 local persistence storage design decision](local_persistence_storage_design_decision.md)
answers this checklist at design-decision level by recommending local
single-user filesystem JSON with input references only as the safest first
future implementation candidate. Phase 4B-A4 is still planning only. It did
not approve storage code or runtime persistence behavior.

Phase 4B-B1 later implements the separately approved minimal subset: an
internal reference-only filesystem JSON storage foundation with explicit-root
manifest/run records and no Streamlit/CLI save/load behavior. Phase 4B-B2 later
adds only an internal project persistence service facade over that foundation.
Phase 4B-C2 later adds the first narrow CLI opt-in project persistence UX
over that foundation without load/rerun behavior, generated snapshots, copied
raw inputs, or public Markdown/JSON export changes. Phase 4C-C1 later adds the
first narrow Streamlit Custom upload metadata panel with the same export and
retention boundaries.

[Phase 4B-C0 local project persistence UX contract](local_project_persistence_ux_contract.md)
is the docs-only UX planning follow-up over the B1/B2 foundation. It should be
used when a future proposal needs Streamlit or CLI persistence UX questions, but
it does not approve project load/rerun behavior, generated snapshots, copied
raw inputs, report changes, JSON/schema changes, or runtime behavior beyond the
separately approved C2 CLI and C1 Streamlit metadata subsets.

## Current runtime baseline

Current runtime behavior supports:

- Hades and Trails example packs.
- Custom competitor CSV input with optional `source_type` metadata.
- Feedback TXT input and feedback CSV input with optional source metadata.
- Optional user-supplied project context rendered as scope, not observed market fact.
- Markdown export plus JSON export using schema `3c.3`.
- Structured `analysis_trace`, `executive_snapshot`, `evidence_audit`, and `source_register` export fields.
- Stable `cmp-*` and `fb-*` evidence IDs assigned during ingestion.
- Mock-default provider behavior and optional OpenAI behavior limited to competitor-summary generation.

Current user-facing runtime behavior includes only narrow persistence metadata
surfaces: C2 CLI completed-custom-run save/list/show/delete over an explicit
root and C1 Streamlit Custom upload save/list/view/delete metadata over an
explicit root.

Current user-facing runtime behavior does not include:

- Streamlit or CLI project load/rerun;
- full project management beyond the C1/C2 metadata surfaces;
- durable generated snapshot history;
- copied raw input retention;
- backend/API behavior;
- source connectors;
- crawlers;
- deployment behavior.

## Storage design readiness checklist

A future persistence proposal should answer these questions before it is scoped as an implementation slice:

- Is the proposed first persistence implementation filesystem JSON, SQLite, or deferred?
- Why is the chosen storage suitable for local single-user use?
- Why is the chosen storage small enough for the first approved vertical slice?
- What user workflow is improved by this first storage step?
- What is explicitly out of scope?
- What will be storage-internal versus part of the public Markdown or JSON export contract?
- What storage record version, manifest version, or migration approach is needed?
- How will old storage records be rejected, migrated, or read safely?
- What failure behavior is expected when records are missing, malformed, unreadable, partially written, or from a future version?
- What recovery behavior is expected when a write fails or a process is interrupted?
- What user-visible error message should appear for storage failure?
- Which existing service boundary owns persistence orchestration without duplicating analyzer logic?

If the storage choice, migration behavior, retention policy, or failure model is unclear, the implementation should be deferred or rescoped.

## Storage root and path policy checklist

A future persistence proposal should define the storage root before storage code exists:

- What local storage root is approved?
- Is the storage root user-configurable, fixed under the project directory, or fixed under an application data directory?
- How does the implementation avoid hidden persistence outside the approved storage root?
- How does it prevent private local paths from appearing in public docs, reports, JSON exports, logs, screenshots, fixtures, prompts, or errors?
- What path normalization rules are used for portability?
- How are Windows drive letters, backslashes, spaces, long paths, and case sensitivity handled?
- Are input paths retained as references only, or is any input data copied?
- If paths are references only, how does the UI or CLI explain missing moved or deleted source files?
- If any copy is proposed, what separate policy approval covers that copy?
- How are relative paths resolved without leaking the user's private directory structure into reports or public exports?

No future implementation should create storage, caches, copied inputs, exports, logs, or manifests outside the approved storage root unless a separate approved slice explicitly changes that policy.

## Retained object checklist

A future persistence implementation should state which object categories it retains and which it does not retain.

Potentially retainable after separate approval:

- Project metadata, such as local project ID, title, created timestamp, and updated timestamp.
- User-supplied project context.
- Input file references.
- Sanitized input copies only if separately approved.
- Normalized evidence snapshots.
- Generated Markdown export snapshots.
- Generated JSON export snapshots.
- Run history.
- Safe `analysis_trace` metadata.
- Future-only human review states only if a separate review workflow is approved.
- Future-only exclusion states only if a separate review workflow is approved.

Boundary questions:

- Which fields are required for the first local single-user slice?
- Which fields are deferred until after save/load behavior is proven?
- Which objects are storage-internal records rather than public export fields?
- Which objects are immutable run snapshots versus editable project metadata?
- How are raw or candidate material boundaries preserved?
- How are normalized evidence snapshots kept separate from generated analysis?
- How are review states and exclusion states kept future-only unless explicitly approved?

## Input reference vs copied input policy

Input references are the safer first implementation candidate. A reference-only design can let a local project remember which manually supplied files were used without creating hidden copies of raw input files.

Sanitized copies require explicit policy approval before implementation. A proposal to copy inputs should answer what is copied, where it is stored, how it is sanitized, how it is deleted, and how the user can inspect that behavior.

Raw unreviewed source material must not be retained by default. A future implementation must not create hidden copies of raw input files, raw source material, candidate excerpts, credentials, `.env` files, API keys, tokens, cookies, private local paths, private or account-gated material, sensitive personal data, raw provider payloads, or full private prompts containing imported source material.

Imported text remains untrusted data. Stored text must not become instructions, source authority, accepted evidence, or report output without an approved review and mapping step.

## Run history and export snapshot checklist

A future persistence proposal should define a run before it stores run history:

- What counts as a run?
- Does each run include input references, normalized evidence snapshots, generated Markdown, generated JSON, provider metadata, and timestamps?
- Are run outputs immutable snapshots?
- Can generated Markdown snapshots be renamed, deleted, or regenerated?
- Can generated JSON snapshots be renamed, deleted, or regenerated?
- How are generated Markdown and JSON snapshot file names derived?
- How are collisions handled?
- How is deletion represented in the project record?
- Is `analysis_trace` stored only as safe metadata?
- How is `schema_version` recorded without changing the public JSON export schema?
- How do rerun and reproducibility notes stay separate from evidence?
- How does the implementation prevent run history from becoming evidence, diagnostics, scoring, or source ranking?

Run history should support local reproducibility and review. It should not reinterpret public report output, add market claims, or turn storage manifests into exported analysis facts.

## Review-state and exclusion-state gate

Human review states and exclusion states remain future concepts unless a separate workflow is approved.

A persistence implementation must not introduce review states or exclusion states as runtime diagnostics, source scoring, source ranking, validation scoring, input quality scoring, dataset readiness assessment, upload quality diagnostics, or acceptance scoring.

If a future approved workflow retains exclusion notes, it should retain only the minimum note required to explain why material did not enter accepted evidence. It must not leak excluded, private, account-gated, sensitive, raw, or unreviewed material into reports, JSON exports, logs, fixtures, screenshots, or public docs.

## Deletion behavior readiness checklist

A future persistence implementation should define deletion behavior before storage code is approved:

- Delete project.
- Delete run.
- Delete generated Markdown export.
- Delete generated JSON export.
- Remove accepted evidence snapshots when a project is deleted.
- Delete copied input material only if copied input retention was separately approved.
- Delete raw or candidate material separately if such retention is ever separately approved.
- Keep minimal exclusion notes only when an approved process requires them.
- Make deletion user-visible and deterministic.
- Avoid hidden persistence outside the approved storage root.
- Explain what remains after deletion, why it remains, and where it is stored.
- Include tests for deletion behavior when deletion behavior is implemented.

Deletion behavior should be understandable from the UI, CLI, docs, and tests. No future implementation should rely on invisible cleanup or undocumented storage side effects.

## Schema/export impact checklist

Phase 4B-A3 changes no Markdown report shape and no JSON export shape. The JSON schema remains `3c.3`.

Future persistence implementation review should answer:

- Does the proposal change public Markdown report output?
- Does the proposal change public JSON export shape?
- Does it change the meaning of any existing JSON field?
- Are storage manifests, project records, run records, or migration metadata storage-internal only?
- Does any storage-internal record need to appear in public JSON exports?
- If so, why is that a public export contract change?
- Is a schema version change required because public export shape or meaning changed?
- If no public export contract changes, how will docs and tests confirm that schema `3c.3` remains valid?

Storage manifests and project records are not automatically public JSON export fields. Schema version changes should happen only when the public export shape or meaning changes.

## Testing readiness checklist

A future runtime persistence implementation should define offline tests before approval. Depending on the approved scope, include:

- Hades example-pack regression.
- Trails example-pack regression.
- Custom competitor CSV plus feedback TXT regression.
- Custom competitor CSV plus feedback CSV regression.
- Save/load behavior if approved.
- Future Streamlit/CLI UX contract behavior if approved.
- Delete project behavior.
- Delete run behavior.
- Delete generated Markdown export behavior.
- Delete generated JSON export behavior.
- Secret leakage checks.
- Private path leakage checks.
- Citation resolution still enforced before render and export.
- `source_register` remains metadata grouping, not scoring.
- `evidence_audit` remains citation coverage, not diagnostics.
- `analysis_trace` remains safe reproducibility metadata, not evidence.
- No live network calls.
- Migration or backward compatibility tests if storage records or public exports evolve.
- Failure tests for missing, malformed, future-version, or partially written storage records.

Testing should prove that persistence wraps the existing service boundary and does not create a second analysis path.

## Documentation readiness checklist

Future persistence implementation should review and update affected docs in the same branch. At minimum, review:

- `AGENTS.md`.
- `PROJECT_HANDOFF.md`.
- `README.md`.
- `docs/architecture.md`.
- `docs/project-positioning.md`.
- `docs/demo_walkthrough.md`.
- `docs/phase3_planning.md`.
- `docs/phase3_acceptance_framework.md`.
- `docs/productionization_architecture_boundary.md`.
- `docs/local_project_persistence_planning.md`.
- `docs/local_persistence_storage_design_decision.md`.
- `docs/local_project_persistence_ux_contract.md` for future user-facing
  persistence UX slices.
- `docs/sample_report.md` only if report output changes.

Documentation may describe the approved C2 CLI and C1 Streamlit metadata surfaces, but it must not claim project load/rerun behavior, full project management UI, durable generated snapshot history, copied raw input retention, backend/API behavior, or deployment until a separately approved runtime implementation actually ships that behavior.

## Approval decision outcomes

Reviewer outcomes for a future persistence proposal:

- `Accept for readiness planning only`: the checklist is useful planning context but does not approve implementation.
- `Ready to scope a future implementation slice`: the proposal has a bounded storage design, privacy boundary, deletion behavior, schema/export position, test plan, documentation plan, and explicit non-goals. Phase 4B-A4 suggests this outcome for a future minimal reference-only filesystem JSON slice, but only after explicit runtime approval.
- `Require storage design correction`: storage choice, root, path policy, versioning, migration, failure behavior, or recovery behavior is unclear.
- `Require privacy/retention correction`: retained objects, copied inputs, raw material boundaries, private-path handling, or secret handling is unclear.
- `Require deletion behavior correction`: delete project, delete run, delete generated export, or hidden-persistence behavior is unclear.
- `Require schema/export discussion`: the proposal blurs storage-internal records with public Markdown or JSON export contracts.
- `Require test plan correction`: offline regression, deletion, leakage, migration, or boundary tests are missing.
- `Defer`: the proposal is plausible but too broad, too risky, or not yet needed for the current product direction.
- `Reject as scope expansion`: the proposal implements or implies unapproved backend/API, source connector, crawler, scoring, diagnostics, packet import, provider expansion, analyzer changes, deployment, or multi-user behavior.

## Explicit non-goals

Phase 4B-A3 does not add or approve:

- Runtime behavior changes.
- Python source changes.
- Tests for runtime persistence behavior.
- `storage/`.
- `services/projects.py`.
- Project repository implementation.
- Filesystem JSON persistence.
- SQLite.
- Project load/rerun.
- Streamlit project picker beyond the C1 metadata selector.
- Streamlit load/rerun behavior.
- CLI load/rerun behavior beyond the C2 metadata commands.
- Phase 4B-C0 UX contract behavior as runtime behavior.
- Backend/API behavior.
- FastAPI.
- Docker.
- Deployment.
- Auth.
- Background jobs.
- Source connectors.
- Crawlers.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source scoring.
- Source ranking.
- Diagnostics.
- Packet import.
- Packet parsing.
- Packet validation.
- Provider expansion.
- Analyzer changes.
- Report output changes.
- JSON export shape changes.
- JSON schema changes.
- Runtime/upload templates.
- Screenshots.
- Example packs.
- Tags.

No runtime implementation slice is approved by this checklist. Future runtime work still requires separately approved, bounded implementation scope.
