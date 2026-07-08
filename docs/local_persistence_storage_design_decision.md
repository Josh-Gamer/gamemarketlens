# Local persistence storage design decision

## Purpose and status

This document is the Phase 4B-A4 docs-only planning slice for the local
persistence storage design decision and implementation-scope proposal.

It answers the Phase 4B-A3 implementation readiness checklist at design-decision
level. At Phase 4B-A4 completion, it did not approve or implement runtime
persistence, storage code, project save/load behavior, Streamlit project
management, CLI project commands, backend/API behavior, source connectors,
crawlers, URL fetching, diagnostics, provider expansion, analyzer changes,
report output changes, JSON export shape changes, JSON schema changes, Python
source changes, tests, screenshots, example packs, deployment, or tags.

Phase 4B-B1 later implemented the separately approved subset of this decision:
a minimal internal reference-only filesystem JSON storage foundation. Phase
4B-B2 later added only an internal project persistence service facade over that
foundation. Phase 4B-C0 later plans only the future user-facing UX contract over
that foundation. Phase 4B-C2 later adds the first narrow CLI opt-in project
persistence UX over that foundation, and Phase 4C-C1 later adds the first narrow
Streamlit Custom upload metadata panel over the same service. The current
user-facing runtime remains bounded, offline, manually supplied, and
mock-default. It still runs through the existing Streamlit and CLI analysis
paths over the shared analysis service; CLI `custom --save-project
--project-storage-root <path>` plus `projects` list/show/delete and the
Streamlit Custom upload explicit-root save/list/view/delete metadata panel
expose local storage records. There is no project load/rerun behavior, no full
project management, no copied raw inputs, and no generated export snapshots. The
current public JSON schema remains `3c.3`.

## Decision summary

Phase 4B-A4 recommends local single-user filesystem JSON with input references
only as the safest first future implementation candidate.

At Phase 4B-A4 completion this was a planning recommendation, not
implementation approval. Phase 4B-B1 later provided that explicit approval only
for the minimal internal `storage/` foundation. Phase 4B-B2 later provided
explicit approval only for a thin internal `services/projects.py` facade over
that foundation. Phase 4B-C0 provides only docs-only UX contract planning over
that foundation. Those early slices did not approve save/load behavior,
Streamlit controls, CLI commands, copied raw inputs, generated export snapshots,
or export/schema changes. Phase 4B-C2 and Phase 4C-C1 later approved only the
narrow CLI and Streamlit metadata surfaces described above.

| Option | Fit for first future slice | Main benefit | Main risk | Decision |
| --- | --- | --- | --- | --- |
| Filesystem JSON | Strongest fit for a minimal local single-user slice. | Human-inspectable records, small dependency surface, easy offline fixture coverage, and simple deletion semantics under one approved root. | Needs careful path policy, atomic writes, malformed-record handling, and no private-path leakage. | Recommended first candidate. |
| SQLite | Plausible later if query needs, concurrent writes, or larger run history justify it. | Better transactional behavior and query structure. | Adds schema/migration complexity before the product has proven a minimal persisted workflow. | Defer. |
| Defer | Safest if no local resume/review workflow is ready to implement. | Avoids premature storage and privacy commitments. | Leaves current manual rerun workflow unchanged. | Do not defer scoping if the first slice stays reference-only and internal. |

The recommended first storage shape is a local single-user project directory
with storage-internal JSON manifests and run records. Phase 4B-B1 implements
that first shape as internal infrastructure retaining project metadata,
user-supplied project context, input references, safe run metadata, and safe
`analysis_trace`-style metadata. Phase 4B-B2 adds the internal service facade
that constructs and delegates those records. Neither slice copies raw inputs.

## Why this decision fits the current product

The current product is local, single-user, offline by default, and oriented
toward traceable review rather than cloud product management. Filesystem JSON
matches that shape better than a database for the first implementation because
the initial goal would be resume/review convenience, not shared collaboration,
background jobs, source collection, or cross-project analytics.

The future storage layer should wrap the existing analysis service. It should
not duplicate ingestion, normalization, citation validation, deterministic
analyzers, provider selection, report rendering, or JSON export assembly.

The decision keeps current demo and export contracts unchanged. Hades, Trails,
custom CSV plus TXT, custom CSV plus CSV, Streamlit downloads, CLI output files,
Markdown report shape, and JSON export schema `3c.3` remain the current runtime
baseline.

## Phase 4B-B1 implementation follow-up

Phase 4B-B1 implements the first approved subset of this decision as:

`Minimal reference-only filesystem JSON storage foundation`.

That slice stays extremely small. It includes:

- an approved local storage root;
- a storage-internal project manifest version;
- a project ID, project title, created timestamp, and updated timestamp;
- user-supplied project context fields;
- references to manually supplied competitor and feedback input files;
- storage-internal run records with safe run metadata;
- no generated Markdown or JSON export snapshots;
- offline tests for create/read/delete/failure behavior.

Phase 4B-B1 does not include a full project editor, source connectors,
backend/API behavior, Streamlit project manager, CLI `projects` commands,
schema/export changes, copied raw inputs, review states, exclusion states,
scoring, diagnostics, source ranking, packet import/parsing/validation, or
deployment. Phase 4B-B2 adds only an internal service facade over the B1 storage
records and keeps those same non-goals. Those items still require separate
approval.

## Phase 4B-B2 service-boundary follow-up

Phase 4B-B2 implements the next approved subset as:

`Internal project persistence service boundary over B1 storage`.

That slice stays internal. It includes a thin `services/projects.py` facade for
creating, reading, listing, and deleting project manifests and run records
through `LocalJsonStorage`; typed request objects for optional project context,
reference-only input metadata, and safe run metadata; path-safe request
validation wrapping; and offline boundary/leakage tests.

Phase 4B-B2 does not add Streamlit project management, CLI `projects` commands,
project save/load UX, durable user-facing run history, generated export
snapshots, copied raw inputs, backend/API behavior, report changes, JSON export
shape changes, schema changes, provider changes, analyzer changes, source
connectors, crawlers, diagnostics, scoring, or tags. Phase 4B-C0 should be used
as the future UX contract planning layer before any Streamlit or CLI persistence
surface is proposed.

## Storage root and path policy

A future implementation must define one approved storage root before writing any
files. No hidden persistence should be created outside that root.

The preferred future root policy is:

- use an explicit user-configured or clearly documented local storage root;
- store project directories below that root with stable local project IDs;
- keep generated storage records, run records, and approved export snapshots
  below the project directory;
- avoid caches, logs, copied inputs, temporary persistence, or manifests outside
  the approved root unless separately approved.

Private local paths must not appear in public docs, reports, JSON exports, logs,
screenshots, fixtures, prompts, or user-facing errors. If storage records need
to remember input file references, they should store either a display-safe file
label or a storage-internal path reference that is never copied into public
exports.

Windows path portability needs explicit handling. A future implementation should
document how it treats drive letters, backslashes, spaces, long paths, relative
paths, and case sensitivity. Relative input references should be resolved
against the project manifest or storage root, not against an implicit current
working directory that changes by UI, CLI, or test environment.

When an input reference has been moved or deleted, the UI or CLI should explain
that the project still exists but the referenced input file is unavailable. The
message should identify the stored display label and the recovery action
without printing a private absolute path.

## Storage-internal record model

The storage model is conceptual in this document. It is not a public export
contract.

Possible storage-internal records:

- Project manifest: local project ID, manifest version, title, timestamps,
  storage-relative paths, and list of run record IDs.
- Project metadata: user-supplied context fields such as target market,
  platforms, genre, audience, and business question.
- Input reference record: display label, input kind, storage-internal reference,
  last-known safe metadata, and missing-file status if checked.
- Run record: run ID, created timestamp, input reference IDs, provider mode,
  safe `analysis_trace` metadata, public JSON schema version used by the run,
  and optional export snapshot references if approved.
- Generated export snapshot metadata: storage-relative path, snapshot kind,
  created timestamp, schema version for JSON snapshots, immutable content hash
  if approved, and deletion state.

A storage-internal manifest version is required for the first implementation
because even small filesystem records need future-version rejection and
migration policy. That version is not the same as the public JSON export schema.

Storage manifests, project records, run records, and snapshot metadata are not
automatically public JSON export fields.

## Retained objects v1

A minimal future first implementation may retain only these objects after
separate approval:

- project metadata;
- user-supplied project context;
- input file references;
- generated Markdown and JSON snapshot references, or copies only if explicitly
  approved;
- safe `analysis_trace` metadata;
- normalized evidence snapshots only if explicitly included in that future
  slice.

The following remain deferred:

- copied raw inputs;
- raw source material;
- candidate excerpts;
- review states;
- exclusion states;
- source connector outputs;
- backend/API records;
- cloud sync or auth.

Retention must stay explicit. A future implementation should not retain an
object merely because it is convenient to serialize the current in-memory
analysis result.

## Input reference vs copied input policy

Reference-only input retention is recommended for the first future
implementation. It lets a project remember which manually supplied files were
used while avoiding hidden copies of private, raw, or account-gated material.

Sanitized copied inputs require separate policy approval. That approval should
define what is copied, where it is stored, how it is sanitized, how the user can
inspect it, how it is deleted, and which tests prove the behavior.

Raw unreviewed source material, private or account-gated material, credentials,
`.env` files, API keys, tokens, cookies, private local paths, raw provider
payloads, and full private prompts must not be retained by default.

Imported text remains untrusted data. Stored text must not become instructions,
source authority, accepted evidence, or report output without an approved review
and mapping step.

## Run history and export snapshots

A run is one completed invocation of the existing shared analysis service over a
specific set of accepted runtime inputs and provider configuration, ending in a
validated analysis result.

Run history should record safe reproducibility metadata and storage-internal
links. It should not become evidence, diagnostics, scoring, source ranking, or
an alternate analysis path.

If generated Markdown or JSON snapshots are retained, they should be immutable
content snapshots. A rerun should create a new run record and new snapshot
references rather than mutating the old run output.

Future snapshot policy should define:

- deterministic default names, such as timestamp plus run ID plus export kind;
- collision behavior, such as adding a suffix or rejecting the write with an
  actionable error;
- deletion behavior for each snapshot type;
- whether snapshot files are copied into the project directory or only
  referenced;
- whether renamed snapshots keep stable storage IDs;
- whether a deleted snapshot leaves a tombstone, and if so, what safe metadata
  remains.

Generated JSON snapshots use the public JSON schema version of the run, but the
storage manifest version remains separate and internal.

## Deletion behavior

A future implementation must define deletion before storage code is approved.

Delete project should remove the project manifest, project metadata, input
references, run records, storage-owned export snapshots, normalized evidence
snapshots if approved, and any copied inputs if copied-input retention was
separately approved. Nothing storage-owned should remain hidden outside the
approved root.

Delete run should remove the run record and storage-owned export snapshots tied
only to that run. It should not delete user original input files when the first
implementation is reference-only.

Delete Markdown export snapshot should remove the storage-owned Markdown
snapshot or remove its storage reference, depending on the approved snapshot
policy. It should not alter the public report format.

Delete JSON export snapshot should remove the storage-owned JSON snapshot or
remove its storage reference, depending on the approved snapshot policy. It
should not alter JSON schema `3c.3` or any future schema version.

Copied-input deletion is future-only and applies only if copied inputs are
separately approved. If copied inputs are never approved, deletion should not
pretend to delete files the app never owned.

Deletion errors should be deterministic and user-visible without leaking private
absolute paths.

## Failure, recovery, and migration policy

A future implementation should reject or clearly explain:

- missing storage root;
- missing project manifest;
- malformed JSON;
- unreadable records;
- partially written records;
- records with unsupported future manifest versions;
- records that reference missing runs or snapshots;
- input references that no longer resolve;
- write permission failures.

Writes should use an atomic-write pattern at the planning level: write a
temporary file under the approved storage root, flush it, then replace the
target record. If interruption leaves a temporary file, recovery should either
ignore it safely or report a clear recovery action.

User-facing storage errors should explain what failed, what object is affected,
and what the user can do next. They should not include credentials, raw source
material, raw provider payloads, full prompts, or private absolute paths.

The first manifest version can reject future versions rather than migrate them.
Any later migration should be a separately approved slice with fixtures,
backward/forward behavior, and documentation.

## Schema/export impact

Phase 4B-A4 changes no Markdown report shape and no JSON export shape. The JSON
schema remains `3c.3`.

Storage manifests, project records, run records, snapshot metadata, storage
versions, and missing-input status are storage-internal unless a separate future
slice explicitly changes public export contracts.

Any future public Markdown section, JSON export field, field meaning change,
storage metadata export, or API response contract requires schema-version
discussion before implementation.

## Testing readiness for future implementation

A future runtime persistence implementation should be covered by offline tests
before approval. Depending on scope, test coverage should include:

- Hades example-pack save/read regression;
- Trails example-pack save/read regression;
- custom competitor CSV plus feedback TXT save/read regression;
- custom competitor CSV plus feedback CSV save/read regression;
- save/load behavior if approved;
- delete project behavior;
- delete run behavior;
- delete Markdown export snapshot behavior;
- delete JSON export snapshot behavior;
- secret leakage checks;
- private path leakage checks;
- malformed record handling;
- future-version record rejection;
- partially written record handling;
- citation validation still enforced before render and export;
- `source_register` remains metadata grouping, not scoring;
- `evidence_audit` remains citation coverage, not diagnostics;
- `analysis_trace` remains safe reproducibility metadata, not evidence;
- no live network calls.

Persistence must wrap the existing service boundary and must not create a
second analysis path.

## Documentation readiness

Future persistence implementation should update or explicitly review affected
docs in the same branch. At minimum, review:

- `AGENTS.md`;
- `PROJECT_HANDOFF.md`;
- `README.md`;
- `docs/architecture.md`;
- `docs/project-positioning.md`;
- `docs/demo_walkthrough.md`;
- `docs/phase3_planning.md`;
- `docs/phase3_acceptance_framework.md`;
- `docs/productionization_architecture_boundary.md`;
- `docs/local_project_persistence_planning.md`;
- `docs/local_persistence_implementation_readiness_checklist.md`;
- `docs/local_persistence_storage_design_decision.md`;
- `docs/local_project_persistence_ux_contract.md` for future user-facing
  persistence UX slices;
- `docs/sample_report.md` only if report output changes.

Documentation may describe the approved C2 CLI and C1 Streamlit metadata
surfaces, but it must not claim project load/rerun behavior, full project
management UI, copied raw input retention, generated snapshot retention,
backend/API behavior, deployment, or schema/export changes until those
capabilities actually ship.

## Approval outcome

Suggested outcome: `Ready to scope a future minimal implementation slice only
after explicit approval`.

This outcome meant the storage direction was bounded enough to discuss a future
Phase 4B-B1 runtime slice. It did not approve that slice and did not approve any
storage implementation in Phase 4B-A4; Phase 4B-B1 was separately approved later
for the minimal internal foundation only, and Phase 4B-B2 was separately
approved later for the internal service facade only.

The implemented foundation and metadata surfaces stay reference-only,
filesystem JSON, storage-internal, local single-user, and wrapped around the
existing analysis service. Broader project management, copied input retention,
review workflow, source connector, backend/API behavior, Streamlit load/rerun,
CLI load/rerun, or public export changes need their own approval gates.

## Explicit non-goals

Phase 4B-A4 does not add or approve:

- runtime behavior changes;
- Python source changes;
- tests for runtime persistence behavior;
- `storage/`;
- `services/projects.py`;
- filesystem JSON implementation;
- SQLite implementation;
- project save/load behavior;
- Streamlit project picker/save/load;
- CLI `projects` commands;
- Phase 4B-C0 UX contract behavior as runtime behavior;
- backend/API;
- FastAPI;
- Docker;
- deployment;
- source connectors;
- crawlers;
- URL fetching/validation;
- source freshness tracking;
- scoring/diagnostics;
- packet import/parsing/validation;
- provider expansion;
- analyzer changes;
- report output changes;
- JSON export shape/schema changes;
- screenshots;
- example packs;
- tags.

No runtime implementation slice is approved by this decision record. Future
runtime work still requires separately approved, bounded implementation scope.
