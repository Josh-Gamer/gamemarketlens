# Productionization architecture boundary

## Purpose and status

This document is the Phase 4B-A0 docs-only productionization architecture
boundary planning slice.

It defines how the project could move from the current bounded offline
Streamlit/CLI demo toward a real productized Game Market Intelligence /
Research Agent without implementing persistence, backend/API behavior,
deployment, source connectors, crawlers, URL fetching, or any runtime behavior
in this Phase 4B-A0 slice.

The current user-facing runtime remains bounded, offline, manually supplied, and
based on the existing Streamlit and CLI paths. Phase 4B-B1 later adds only a
minimal internal reference-only storage foundation, and Phase 4B-B2 later adds
only an internal project persistence service facade over that foundation. Phase
4B-C0 later adds docs-only UX contract planning for possible future Streamlit or
CLI exposure over that foundation. Phase 4B-C2 later implements only the first
narrow CLI exposure: opt-in custom-run saving plus `projects` list/show/delete
with an explicit storage root. This document remains planning context for
broader productionization.

It does not add Python source behavior, tests, Streamlit behavior, CLI
behavior, report output, JSON export shape, JSON schema changes, provider
behavior, analyzer rules, example packs, upload templates, screenshots,
persistence, storage, FastAPI, Docker, backend/API routes, deployment config,
source connectors, source adapters, crawlers, scrapers, URL fetching, URL
validation, source freshness tracking, source scoring, source ranking, packet
import, packet parsing, packet validation, upload diagnostics, validation
scoring, dataset readiness scoring, background jobs, auth, or tags.

The current JSON schema remains `3c.3`.

## Why this boundary exists

Phase 4-A0 through Phase 4A-A6 broadened the planning surface for future source
families, source connector contracts, readiness checks, source-family
feasibility, compliance patterns, official API candidates, and SteamKit-style
SDK/network-interoperability candidates.

That planning is now broad enough that the next risk is not "write a crawler
now". The next risk is blurring current demo behavior, future source intake,
future persistence, future backend/API surfaces, and future deployment
responsibilities. This boundary exists to keep those layers explicit before any
future runtime implementation slice is proposed.

[Phase 4B-A2 local project persistence planning](../data/local_project_persistence_planning.md)
uses this boundary as its parent architecture context and narrows only the
future local single-user persistence layer. It is still planning only and does
not add storage behavior.

[Phase 4B-A3 local persistence implementation readiness checklist](../data/local_persistence_implementation_readiness_checklist.md)
uses Phase 4B-A2 as its source planning context and turns it into a
storage-design readiness gate for a possible future local single-user
persistence implementation. It is still planning only and does not approve
storage behavior.

[Phase 4B-A4 local persistence storage design decision](../data/local_persistence_storage_design_decision.md)
answers that readiness gate at design-decision level by recommending
reference-only filesystem JSON as the first future implementation candidate. It
is still planning only and did not approve storage behavior. Phase 4B-B1 later
implements only that minimal internal storage foundation, and Phase 4B-B2 later
implements only a thin internal service facade over it, without Streamlit/CLI
project management or public export changes.

[Phase 4B-C0 local project persistence UX contract](../data/local_project_persistence_ux_contract.md)
plans how future separately approved Streamlit or CLI layers could expose that
foundation safely. It is docs-only planning and does not add user-facing
persistence behavior.

## Current runtime baseline

The current implementation is a modular monolith. Streamlit and the CLI are
thin delivery layers over the shared analysis service and example registry.
Domain, ingestion, provider, analysis, report rendering, and JSON export logic
remain separate typed modules.

Current runtime behavior is:

- bounded offline demo execution;
- Hades and Trails example packs;
- custom competitor CSV input with optional `source_type`;
- feedback TXT or CSV input with optional source metadata;
- optional project context rendered as user-supplied scope, not market fact;
- mock-default provider behavior;
- optional OpenAI provider behavior limited to competitor-summary generation;
- Markdown export plus JSON export using schema `3c.3`;
- structured `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
  `source_register` export fields;
- stable `cmp-*` and `fb-*` evidence IDs assigned during ingestion;
- a minimal internal reference-only filesystem JSON storage foundation for
  explicit-root project manifests and storage-internal run records;
- a thin internal project persistence service facade over that storage
  foundation;
- CLI-only opt-in local project persistence for completed custom runs through
  `--save-project --project-storage-root <path>` plus `projects`
  list/show/delete;
- Streamlit Custom upload-only, explicit-root local project record
  save/list/view/delete metadata for completed runs;
- no live research, scraping, source connectors, Streamlit project load/rerun,
  CLI project load/rerun, backend/API, or deployment.

The current runtime accepts manually supplied inputs and produces cited outputs.
It does not own a user-facing durable project model, source-candidate store,
backend service contract, source connector runner, crawler queue, production
secret store, or deployment topology.

## Future productionization layers

These layers are conceptual boundaries. Except for the current Streamlit and
CLI delivery layer, they are future-only and require separate approval before
implementation.

| Layer | Current status | Future-only role | Required gate before implementation |
| --- | --- | --- | --- |
| Streamlit and CLI delivery | Implemented local delivery surfaces over the shared service. | Keep as thin user-facing entry points or become clients of a future service boundary. | Any behavior change must preserve current offline regressions and be separately approved. |
| Project/persistence layer | Minimal internal Phase 4B-B1 filesystem JSON foundation implemented for explicit-root project manifests and run records, Phase 4B-B2 internal service facade over that foundation, Phase 4B-C2 CLI-only opt-in custom-run save plus `projects` list/show/delete, and Phase 4C-C1 Streamlit Custom upload-only save/list/view/delete metadata; no load/rerun UX, generated snapshots, or copied inputs. | Store approved project metadata, input references, generated outputs, and run history under an explicit retention policy. | Any broader user-facing persistence, generated export snapshots, copied inputs, or broader project repository behavior needs separate UX approval, privacy review, export/schema impact review, and offline tests. |
| Backend/API boundary | Not implemented. | Wrap existing service concepts without duplicating analysis logic or bypassing citation validation. | Separate API contract planning, auth/privacy boundary, error model, offline tests, and docs update. |
| Source intake/connectors/crawlers | Not implemented. | Produce candidate source material before evidence normalization and human review. | Source-family feasibility, compliance review, connector contract, fake-client/fixture plan, schema/export review, and explicit runtime approval. |
| Deployment/operations | Not implemented. | Package, configure, monitor, and operate a future productized service safely. | Secrets/privacy/ops review, environment model, logging policy, incident/error handling, and deployment-specific tests. |

No future-only layer above should be described as current capability until a
bounded implementation slice has been separately approved, implemented,
verified, documented, and status-corrected.

## Boundary principles

- Evidence remains the central contract. Report claims and generated analysis
  must resolve to accepted `cmp-*` or `fb-*` citations unless explicitly labeled
  as inference.
- Source metadata is not evidence by itself. Source labels, URLs, source types,
  collection notes, and review states can help route or group material, but they
  do not become observed market facts without accepted evidence mapping.
- `source_register` remains supplied-source metadata grouping over normalized
  evidence IDs. It is not source credibility scoring, source ranking, upload
  diagnostics, validation scoring, or dataset readiness assessment.
- `evidence_audit` remains citation coverage over generated outputs. It is not
  input quality diagnostics, validation scoring, acceptance scoring, or source
  readiness scoring.
- `analysis_trace` remains reproducibility metadata for provider/model/prompt,
  analyzer, timestamp, and related safe run metadata. It is not evidence.
- Project context remains user-supplied scope. It is not observed market fact
  and should not be promoted into evidence or source-register rows.
- Raw source material, candidate source records, human review state, normalized
  evidence, generated analysis, rendered reports, and exports must stay
  separable so private, excluded, or unreviewed material cannot leak into
  accepted evidence or final outputs.
- Implementation layers should wrap the shared service boundary instead of
  duplicating analyzer logic in UI, API, connector, or persistence code.

## Future sequencing recommendation

This document recommends the safest-to-riskiest order for future work. It does
not approve any implementation step.

1. Runtime boundary hardening tests and contract checks.
   Add or refine offline tests only when a separately approved slice needs
   stronger protection for current CLI, Streamlit, Markdown, JSON, citation,
   `analysis_trace`, `evidence_audit`, and `source_register` contracts.
2. Local single-user project persistence planning, then implementation only
   after separate approval. Phase 4B-B1 is the first minimal internal approved
   implementation subset, and Phase 4B-B2 is the internal service-boundary
   follow-up over that subset.
   Use [Phase 4B-A2 local project persistence planning](../data/local_project_persistence_planning.md)
   to define retained objects, retention policy, deletion behavior, privacy
   limits, fixture strategy, and export/schema impact, then use
   [Phase 4B-A3 local persistence implementation readiness checklist](../data/local_persistence_implementation_readiness_checklist.md)
   to review storage design, storage root policy, copied-input policy,
   deletion behavior, schema/export impact, and testing readiness before any
   storage code exists. Use
   [Phase 4B-A4 local persistence storage design decision](../data/local_persistence_storage_design_decision.md)
   for the recommended first storage shape. Phase 4B-B1 implements only the
   reference-only storage foundation, and Phase 4B-B2 implements only the
   internal service facade over it. Use
   [Phase 4B-C0 local project persistence UX contract](../data/local_project_persistence_ux_contract.md)
   for future Streamlit/CLI persistence UX planning; future user-facing
   persistence still needs separate approval.
3. Backend/API boundary planning before implementation.
   Define API responsibilities around existing service concepts, citation
   validation, errors, auth/privacy, and client behavior before adding routes or
   deployment surfaces.
4. Source connector architecture only after compliance review and a fake-client
   or fixture plan.
   Treat connector output as candidate material before human review and evidence
   normalization. Do not introduce live calls in automated tests.
5. Deployment only after secrets, privacy, and operations review.
   Define environment configuration, secret handling, logs, monitoring, support
   boundaries, and rollback expectations before Docker, hosting, or production
   deployment work.

## Persistence boundary planning

[Phase 4B-A2 local project persistence planning](../data/local_project_persistence_planning.md)
expands this section for local single-user project persistence. It remains a
future-only planning document and does not approve storage implementation.
[Phase 4B-A3 local persistence implementation readiness checklist](../data/local_persistence_implementation_readiness_checklist.md)
is the readiness follow-on for storage design review. It remains future-only
planning and does not approve storage implementation.
[Phase 4B-A4 local persistence storage design decision](../data/local_persistence_storage_design_decision.md)
records the planning recommendation: local single-user filesystem JSON with
input references only as the safest first future implementation candidate. It
remains the design rationale for Phase 4B-B1, which implements only the minimal
internal reference-only storage foundation. Phase 4B-B2 adds only the internal
service facade over that foundation.
[Phase 4B-C0 local project persistence UX contract](../data/local_project_persistence_ux_contract.md)
defines the future user-facing UX contract over B1/B2 as planning only.

A future user-facing project/persistence layer could eventually store:

- project metadata and user-supplied project context;
- references to manually supplied input files or approved source material;
- normalized evidence snapshots;
- generated Markdown and JSON exports;
- run history and safe `analysis_trace` metadata;
- human review states for candidate material if an approved review workflow
  exists.

Those are future concepts beyond the current Phase 4B-B1 foundation and Phase
4B-B2 service facade. The B1 foundation stores only internal project manifests,
input references, safe run metadata, and safe `analysis_trace`-style metadata;
the B2 service delegates to that foundation without adding public exports or
user-facing persistence.

Future persistence planning must distinguish:

- project context supplied by the user;
- observed source facts accepted into evidence;
- analyst notes and mapping notes;
- raw source material and candidate excerpts;
- human review state and exclusion state;
- normalized `cmp-*` and `fb-*` evidence;
- generated analysis and rendered reports;
- reproducibility metadata and exports.

Do not store credentials, raw secrets, `.env` files, private local paths,
private/account-gated material, sensitive material, or unreviewed source
material without an approved retention policy and privacy boundary. Rejected or
excluded material should retain only the minimum review note required by a
future approved process.

## Backend/API boundary planning

A future backend/API should wrap existing service concepts instead of creating a
second analysis path. The shared service should remain responsible for
normalization, provider selection, citation validation, deterministic analysis,
report rendering, and JSON export assembly.

A future API boundary must preserve citation validation before render or export.
It must not let API clients, source connector output, or persisted records turn
candidate material into accepted evidence without human review or an approved
mapping step.

Future backend/API planning should define:

- which existing service operations become API operations;
- how custom inputs, example-pack runs, and future project records are addressed;
- where validation errors and provider errors are represented;
- how secrets and private data are excluded from responses, logs, reports, and
  exported JSON;
- how schema versions, export compatibility, and documentation are updated;
- how offline API tests cover behavior without live providers or source calls.

No FastAPI, route, auth, background job, queue, persistence, or deployment
implementation is approved by this document.

## Source connector / crawler entry boundary

Future source connectors or crawlers, if ever approved, enter before evidence
normalization. They must produce candidate source material, not accepted report
claims.

Candidate material should move through source-specific compliance checks, human
review states, exclusion states, mapping notes, and only then conversion into
current runtime inputs or a separately approved future equivalent. Runtime
`cmp-*` and `fb-*` evidence IDs should be assigned only after reviewed material
enters the accepted evidence path.

Future connector or crawler planning must define:

- source-family scope and allowed collection mode;
- terms, robots, rate-limit, privacy, retention, attribution, and reuse
  boundaries;
- allowed fields and excluded fields;
- human review states and exclusion reasons;
- evidence mapping policy;
- fake-client or fixture-based offline tests;
- error behavior without leaking private source material;
- schema/export impact and documentation changes.

Automated tests must not call live source APIs, crawlers, scrapers, paid data
providers, or model providers. Network behavior, source connector execution,
crawler execution, URL fetching, URL validation, source freshness tracking,
source scoring, and source ranking all remain unimplemented.

## Secrets, privacy, and operational boundary

Credentials and private data must remain outside reports, JSON exports, logs,
prompts, fixtures, screenshots, and documentation.

Imported source text remains untrusted data. It should be delimited as data in
prompts, excluded from instruction handling, and reviewed before it can become
accepted evidence. Private, account-gated, sensitive, source-unclear, or
unlicensed material should be excluded before runtime input or future connector
mapping.

Future operations planning should define environment configuration, secret
storage, safe logging, data retention, deletion behavior, error reporting, and
access boundaries before any deployment implementation exists.

## Schema and export impact

This planning slice changes no Markdown report shape and no JSON export shape.
The current JSON schema remains `3c.3`.

Future export fields, renamed fields, reinterpreted fields, new accepted
evidence concepts, persistent run records, source-candidate records, review
states, connector metadata, API response contracts, or report sections require
explicit schema-version discussion before implementation.

Planning-only metadata should not be added to current runtime JSON merely
because a future productionization layer has been described.

## Testing readiness for future runtime slices

Future persistence, backend/API, source connector, or deployment slices need a
test plan before implementation approval. Depending on scope, that plan should
include:

- existing Hades and Trails example-pack regressions;
- existing custom CSV/TXT/CSV CLI and Streamlit path regressions;
- Markdown structure and boundary-language checks;
- JSON schema and export contract checks;
- citation resolution checks for `cmp-*` and `fb-*`;
- `source_register` grouping boundary checks;
- `evidence_audit` citation-coverage boundary checks;
- `analysis_trace` safe metadata checks;
- secret-leakage checks across reports, JSON, logs, fixtures, and screenshots;
- fake-client or fixture coverage for provider, API, connector, or source
  behavior;
- confirmation that automated tests do not make live network calls.

No future runtime slice should pass review by only adding docs. Runtime behavior
changes need runtime tests.

## Documentation impact and approval gate

Future implementation slices must update affected documentation in the same
branch. At minimum, review:

- `AGENTS.md`;
- `PROJECT_HANDOFF.md`;
- `README.md`;
- `docs/architecture.md`;
- `docs/sample_report.md`;
- `docs/project-positioning.md`;
- `docs/demo_walkthrough.md`;
- `docs/local_project_persistence_planning.md` for persistence-related slices;
- `docs/local_persistence_implementation_readiness_checklist.md` for
  persistence implementation readiness slices;
- `docs/local_persistence_storage_design_decision.md` for local persistence
  storage design or implementation-scope slices;
- `docs/local_project_persistence_ux_contract.md` for future Streamlit or CLI
  persistence UX slices;
- any source-family, connector, readiness, or compliance doc affected by the
  change.

Documentation must keep current runtime behavior separate from roadmap,
planning, feasibility, and future-only architecture language. Do not claim
merge, push, tag, or deployment status before those actions happen.

Future runtime work still requires separate explicit approval. This document is
not approval for persistence, backend/API behavior, deployment, source
connectors, crawlers, URL fetching, URL validation, source freshness tracking,
source scoring, packet import, upload diagnostics, validation scoring, dataset
readiness scoring, provider expansion, analyzer changes, or any other deferred
runtime capability.

## Explicit non-goals

Phase 4B-A0 does not implement or approve:

- Python source behavior changes.
- Tests.
- Streamlit behavior changes.
- CLI behavior changes.
- Markdown report output changes.
- JSON export shape changes.
- JSON schema changes.
- Provider behavior changes.
- Analyzer rule changes.
- Example-pack changes.
- Upload-template changes.
- Screenshot changes.
- Streamlit/CLI project persistence or full project management.
- Streamlit or CLI project save/load UX beyond Phase 4B-C0 planning.
- Storage layers beyond the minimal internal Phase 4B-B1 foundation and Phase 4B-B2 service facade.
- Backend/API routes.
- FastAPI.
- Docker.
- Deployment configuration.
- Production deployment.
- Background jobs.
- Auth or multi-user behavior.
- Source adapters/connectors.
- Crawlers or scrapers.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source credibility scoring.
- Source ranking.
- Packet import.
- Packet parsing.
- Packet validation.
- Upload diagnostics.
- Validation scoring.
- Dataset readiness scoring.
- Full strategy recommendations.
- GTM strategy.
- Localization advice.
- Market sizing.
- Revenue forecasting.
- Launch guidance.
- Tags.
