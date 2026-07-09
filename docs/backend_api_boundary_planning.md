# Backend/API boundary planning

## Purpose and status

This document is the Phase 4C-A3 docs-only backend/API boundary planning slice.
It records a future-only service-wrapper boundary for possible backend/API work.

Phase 4C-A3 changes no runtime behavior. It does not approve FastAPI, Docker,
auth, deployment, routes, source connectors, Streamlit load/rerun, CLI
load/rerun, schema changes, or any runtime implementation.

The goal is to keep future backend/API planning aligned with the existing
shared service concepts instead of creating a second analysis path.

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

The current runtime has no source collection, source connectors, crawlers, URL
fetching/validation, source freshness tracking, source scoring, backend/API
behavior, deployment, or schema change.

## Relationship to existing planning docs

This document is a child extension of
[`docs/productionization_architecture_boundary.md`](productionization_architecture_boundary.md).
It narrows that broader productionization boundary to the future backend/API
wrapper question only.

[`docs/backend_api_react_contract_boundary_planning.md`](backend_api_react_contract_boundary_planning.md)
continues this planning line for Phase 4C-C7 by clarifying future React +
TypeScript frontend and Python backend wrapper contract concepts. It remains
docs-only and does not add React, backend/API runtime, routes, endpoint paths,
HTTP methods, concrete schemas, deployment, generated snapshot retention, raw
input retention, or runtime behavior.

It follows Option D from
[`docs/post_c3_persistence_productization_decision.md`](post_c3_persistence_productization_decision.md)
as a docs-only planning path. It stays separate from persistence
implementation, source connectors, FastAPI, Docker, auth, deployment, schema
changes, and runtime work.

It does not unpause or expand source-intake planning from
[`docs/source_intake_planning_index.md`](source_intake_planning_index.md).
Steam/store planning remains paused at the source connector pre-approval level.

## Service wrapper contract

A future backend/API should wrap existing service concepts, not duplicate
analysis logic.

The shared service boundary remains responsible for:

- input loading and normalization;
- provider selection;
- `cmp-*` and `fb-*` citation validation;
- deterministic analyzers;
- Markdown report rendering;
- JSON export assembly.

Streamlit and the CLI remain the current delivery layers. Future API clients
must not bypass citation validation, reinterpret source metadata as evidence,
or construct alternate report/export behavior outside the shared service
boundary.

This section is conceptual only. It defines no routes, endpoints, HTTP methods,
path names, concrete request/response schemas, or framework choices.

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

Phase 4C-A3 changes no Markdown report shape and no public JSON export shape.
The current JSON schema remains `3c.3`.

Future API contracts, if implemented later, require separate schema/export
review if they affect public exports, evidence concepts, source metadata,
report sections, persistence records, or compatibility expectations.

## Testing readiness for future API implementation

Future backend/API implementation would need offline tests before approval.
Those tests should cover:

- wrapper behavior over the shared service boundary;
- citation validation before render/export;
- error and privacy boundaries;
- fake-client or fixture-only behavior;
- no live provider calls;
- no live source calls;
- documentation review for changed behavior.

Phase 4C-A3 adds no tests because it changes no runtime behavior.

## Approval gate

Future backend/API implementation requires separate explicit approval and a
bounded scope. Approval must happen before adding framework code, routes,
runtime behavior, deployment behavior, source connector behavior, API contracts,
or schema/export changes.

## Explicit non-goals

Phase 4C-A3 does not add or approve:

- Python source changes.
- Tests.
- Dependencies.
- FastAPI.
- Docker.
- Auth.
- Deployment config.
- Backend routes.
- Concrete API endpoints.
- API request/response schemas.
- Background jobs or queues.
- Source connectors, source adapters, crawlers, scraping, URL fetching, URL
  validation, source freshness tracking, source scoring, Steam support, SteamDB
  support, official Steam API support, SteamKit support, API key handling, SDK
  dependencies, or network behavior.
- Streamlit load/rerun or broader persistence beyond the C1 metadata panel.
- CLI load/rerun beyond the C2 metadata commands.
- Generated snapshot retention.
- Copied raw input retention.
- Markdown report output changes.
- Public JSON export shape changes.
- JSON schema changes.
- Provider behavior changes.
- Analyzer behavior changes.
- Runtime behavior changes.
- Tag creation, movement, deletion, recreation, or push.
