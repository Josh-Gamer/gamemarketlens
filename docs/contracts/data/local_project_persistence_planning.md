# Local project persistence planning

## Purpose and status

This document is the Phase 4B-A2 docs-only planning slice for future local
single-user project persistence in the Game Market Intelligence Agent.

It does not add runtime persistence, storage, a project repository, project
save/load behavior, Streamlit project management, CLI project commands, backend
or API behavior, Markdown report changes, JSON export shape changes, JSON schema
changes, Python source changes, tests, deployment configuration, source
connectors, crawlers, URL fetching, URL validation, source scoring,
diagnostics, or tags.

The current runtime remains bounded, offline, manually supplied, and based on
the existing Streamlit and CLI paths. The current JSON schema remains `3c.3`.
Mock remains the default provider.

## Relationship to Phase 4B-A0 productionization architecture boundary

[Phase 4B-A0 productionization architecture boundary](../product/productionization_architecture_boundary.md)
defines the broad future productionization boundary: conceptual persistence,
conceptual backend/API surfaces, future source-intake entry points, deployment
boundaries, privacy, schema/export gates, testing gates, and documentation
gates.

Phase 4B-A2 narrows only the future persistence part of that boundary into a
local single-user planning document. Phase 4B-A0 remains the broader
architecture boundary. Phase 4B-A2 is persistence-specific planning and does not
approve any storage implementation.

## Relationship to Phase 4B-A3 implementation readiness checklist

[Phase 4B-A3 local persistence implementation readiness checklist](local_persistence_implementation_readiness_checklist.md)
turns this planning document into a practical pre-implementation gate for a
future local single-user persistence slice. It asks future reviewers to check
storage choice, storage root and path policy, retained objects, copied-input
policy, run history, review/exclusion state boundaries, deletion behavior,
schema/export impact, tests, and documentation readiness.

Phase 4B-A3 is still planning only. It does not approve storage implementation,
project save/load behavior, Streamlit project management, CLI project commands,
or any runtime persistence behavior.

## Relationship to Phase 4B-A4 storage design decision

[Phase 4B-A4 local persistence storage design decision](local_persistence_storage_design_decision.md)
answers the Phase 4B-A3 checklist at design-decision level. It recommends local
single-user filesystem JSON with input references only as the safest first
future implementation candidate.

Phase 4B-A4 is still planning only. It did not approve storage implementation,
filesystem JSON code, SQLite, project save/load behavior, Streamlit project
management, CLI project commands, or any runtime persistence behavior.

Phase 4B-B1 later implements the separately approved minimal subset of this
planning path: an internal reference-only filesystem JSON storage foundation
with explicit-root manifest/run records and no Streamlit/CLI save/load behavior.
Phase 4B-B2 later adds only an internal project persistence service facade over
that foundation. Phase 4B-C2 later adds the first narrow CLI-only opt-in
project persistence UX over that foundation, and Phase 4C-C1 later adds the
first narrow Streamlit Custom upload metadata panel. Neither surface adds
load/rerun behavior, generated snapshots, copied raw inputs, or public
Markdown/JSON export changes.

## Relationship to Phase 4B-C0 UX contract planning

[Phase 4B-C0 local project persistence UX contract](local_project_persistence_ux_contract.md)
plans how future separately approved Streamlit or CLI surfaces could expose the
Phase 4B-B1/B2 foundation safely. It narrows this planning document into a
future user-facing contract for project lists, save/load candidates, deletion,
missing input references, path-safe errors, and schema/export boundaries.

Phase 4B-C0 is docs-only planning. It does not add Streamlit or CLI project
save/load, CLI `projects` commands, generated snapshots, copied raw inputs,
backend/API behavior, report changes, JSON/schema changes, or runtime behavior.

## Relationship to current runtime

Current runtime behavior still supports:

- Hades and Trails example packs.
- Custom competitor CSV input with optional `source_type` metadata.
- Feedback TXT or CSV input with optional `source_url` and `source_type`
  metadata.
- Optional project context rendered as user-supplied scope, not observed market
  fact.
- Markdown export plus JSON export using schema `3c.3`.
- Structured `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
  `source_register` export fields.
- Stable `cmp-*` and `fb-*` evidence IDs assigned during ingestion.
- Mock-default provider behavior and optional OpenAI behavior limited to
  competitor-summary generation.

The current UI and CLI expose only narrow metadata persistence: C2 CLI
completed-custom-run save/list/show/delete over an explicit root and C1
Streamlit Custom upload save/list/view/delete metadata over an explicit root.
They do not load prior projects, rerun saved projects, expose a full project
editor, maintain generated snapshot history, manage review states, copy raw
inputs, or store source-candidate material. Phase 4B-B1 adds only an internal
storage foundation for code/tests, and Phase 4B-B2 adds only an internal service
facade over that foundation.

## Future local single-user persistence intent

A future user-facing local single-user persistence layer could make the
current offline workflow easier to resume by wiring approved project context,
input references, generated outputs, and run history into a reviewed UI or CLI
workflow. Phase 4B-B1 is not that user-facing layer; it is only the internal
storage foundation. Phase 4B-B2 is also not that user-facing layer; it is only
the internal service boundary over the storage foundation.

That future layer should remain local-first and single-user unless a separate
slice explicitly approves a broader product boundary. It should not introduce
cloud sync, multi-user auth, teams, shared permissions, background jobs, or
deployment assumptions.

Future persistence should support the evidence contract rather than replace it.
Persisted material should keep project context, accepted evidence, raw or
candidate material, generated analysis, rendered reports, exports, review
states, and reproducibility metadata separable.

## Future persistent object boundaries

A future persistence design should distinguish these object categories before
any storage code exists:

| Object category | Future persistence boundary |
| --- | --- |
| Project context supplied by the user | Scoping metadata such as title, market, platforms, genre, audience, and business question. It is not observed market fact. |
| Observed source facts accepted into evidence | Reviewed material mapped into accepted competitor or feedback evidence records with stable citations. |
| Analyst notes and mapping notes | Human-written notes that explain how source material maps to accepted evidence or why it was excluded. |
| Raw source material and candidate excerpts | Unreviewed or pre-review material. It must stay separate from accepted evidence and final outputs. |
| Human review state and exclusion state | Future concepts only. They require an approved review workflow before storage. |
| Normalized `cmp-*` and `fb-*` evidence | Accepted normalized evidence snapshots produced by ingestion. |
| Generated analysis and rendered reports | Output snapshots derived from validated evidence, including Markdown and JSON exports. |
| Reproducibility metadata and exports | Safe provider, model, prompt, analyzer, timestamp, schema, and run metadata such as `analysis_trace`. |

## What could be retained in a future implementation

Subject to separate approval, a future local persistence implementation could
retain:

- Project metadata, such as a local project ID, title, created timestamp, and
  updated timestamp.
- User-supplied project context.
- Input file references, or sanitized copies only after policy approval.
- Normalized evidence snapshots with accepted `cmp-*` and `fb-*` records.
- Generated Markdown export snapshots.
- Generated JSON export snapshots.
- Run history for local comparisons and reproducibility.
- Safe `analysis_trace` metadata.
- Human review states only if a future approved review workflow exists.
- Exclusion states only when they are needed to explain why candidate material
  did not enter accepted evidence.

Retention should be explicit. A future implementation should not create hidden
copies of raw input files, candidate excerpts, private paths, credentials,
provider payloads, or generated exports outside the approved local storage root.

## What must not be retained without separate approval

A future implementation must not retain the following without separate explicit
approval, privacy review, and documentation:

- Credentials.
- `.env` files.
- API keys.
- Tokens.
- Cookies.
- Private local paths.
- Private or account-gated material.
- Sensitive personal data.
- Raw unreviewed source material.
- Excluded material beyond the minimum review note required by an approved
  process.
- Raw provider payloads.
- Full private prompts containing imported source material.
- Secrets in reports, JSON exports, logs, fixtures, docs, screenshots, prompts,
  or error output.

Future persistence should assume imported text is untrusted data. It should not
let stored text become instructions, source authority, accepted evidence, or
report output without an approved review and mapping step.

## Retention and deletion planning

A future implementation should define deletion behavior before storage code is
approved. At minimum, the design should cover:

- Delete project.
- Delete run.
- Delete generated Markdown exports.
- Delete generated JSON exports.
- Remove raw or candidate material separately from accepted evidence.
- Remove accepted evidence snapshots when a project is deleted.
- Keep minimal exclusion notes only when an approved review workflow requires a
  record of why material was excluded.
- Avoid hidden persistence outside the approved local storage root.
- Avoid public docs, reports, screenshots, fixtures, logs, or JSON exports that
  reveal private local paths.

Deletion should be user-visible and deterministic. A future slice should define
what is deleted, what remains, why it remains, and where it is stored.

## Schema and export impact

This Phase 4B-A2 planning slice changes no Markdown report shape and no JSON
export shape. The current JSON schema remains `3c.3`.

Future persistent project records, storage manifests, review-state records,
run-history records, API response contracts, or new export fields require
explicit schema/export discussion if they affect public contracts or exported
analysis artifacts.

Storage-internal records are not automatically report or JSON export fields.
Future work should not add persistence metadata to current runtime JSON merely
because a local storage design exists.

Schema version changes should happen only when the export contract changes.
Local-only implementation details should still be documented and tested, but
they should not force a public export-schema change unless the export shape or
meaning changes.

## Testing readiness for future implementation

Any future runtime persistence implementation would need offline tests before
approval. The test plan should include:

- Hades example-pack regressions.
- Trails example-pack regressions.
- Custom competitor CSV plus feedback TXT regressions.
- Custom competitor CSV plus feedback CSV regressions.
- Save/load or storage behavior if later approved.
- Future Streamlit/CLI UX contract behavior if later approved.
- Delete-project behavior.
- Delete-run behavior.
- Delete-generated-export behavior.
- No secret leakage in reports, JSON, logs, fixtures, screenshots, docs, prompts,
  or errors.
- No private local paths in reports, JSON, public docs, screenshots, fixtures, or
  logs.
- Citation resolution still enforced before render and export.
- `source_register` boundaries remain metadata grouping, not scoring.
- `evidence_audit` boundaries remain citation coverage, not input diagnostics.
- `analysis_trace` remains safe reproducibility metadata, not evidence.
- No live network calls in automated tests.

If persistence touches existing output contracts, tests must also cover Markdown
structure, JSON schema expectations, export compatibility, and migration or
backward-compatibility behavior.

## Documentation impact

Future implementation slices should review and update affected docs in the same
branch. At minimum, review:

- `AGENTS.md`.
- `PROJECT_HANDOFF.md`.
- `README.md`.
- `docs/architecture.md`.
- `docs/project-positioning.md`.
- `docs/demo_walkthrough.md`.
- `docs/phase3_planning.md`.
- `docs/phase3_acceptance_framework.md`.
- `docs/productionization_architecture_boundary.md`.
- `docs/local_persistence_implementation_readiness_checklist.md`.
- `docs/local_persistence_storage_design_decision.md`.
- `docs/local_project_persistence_ux_contract.md` for future user-facing
  persistence UX slices.
- `docs/sample_report.md` if report output changes.

Documentation that references this Phase 4B-A2 planning document must not claim
Streamlit/CLI project persistence, project save/load behavior, project
management UI, project commands, copied raw input retention, or durable
user-facing run history until a separate approved implementation slice actually
ships that behavior.

## Approval decision

Suggested decision: `Accept for planning only`.

Phase 4B-A2 is suitable as planning context for future local single-user
project persistence. It does not approve implementation.

A future runtime persistence implementation requires separate approval with:

- Storage design, using the Phase 4B-A4 decision record as current planning
  context unless a later approved decision supersedes it.
- Retention and privacy policy.
- Deletion behavior.
- Secret-handling boundaries.
- Offline test plan.
- Documentation updates.
- Schema/export impact review.
- Explicit non-goals.

## Explicit non-goals

Phase 4B-A2 does not add or approve:

- Runtime behavior changes.
- Python source code changes.
- Tests for runtime persistence behavior.
- `storage/`.
- `services/projects.py`.
- Project repository implementation.
- Filesystem JSON persistence.
- SQLite.
- Project save/load runtime behavior.
- Streamlit project picker.
- Streamlit save button.
- Streamlit load button.
- CLI `projects` command.
- Phase 4B-C0 UX contract behavior as runtime behavior.
- Backend/API behavior.
- FastAPI.
- Docker.
- Deployment configuration.
- Auth.
- Background jobs.
- Source connectors.
- Crawlers.
- Scrapers.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source scoring.
- Source credibility scoring.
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

No runtime implementation slice is approved by this planning document. Future
runtime work still requires separately approved, bounded implementation scope.
