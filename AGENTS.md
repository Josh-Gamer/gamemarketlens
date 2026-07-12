# AGENTS.md

## Project intent

Build a portfolio-grade and productizable game market intelligence assistant
that turns a small, traceable set of market and player inputs into a
decision-ready report. The product should demonstrate reliable research,
evidence-backed synthesis, and a clear path from source material to
recommendations. The current runtime remains bounded, offline, and manually
supplied, while the long-term roadmap may evolve toward a real Game Market
Intelligence / Research Agent through separately approved future slices.

This file is the working agreement for contributors and coding agents. Keep it
current as architecture and commands become real.

## Approval gate

The MVP plan was approved on 2026-06-22 with the decisions recorded below.
Implementation may proceed one approved vertical slice at a time. Do not create
external services or collect live data.

After approval, implement one vertical slice at a time and keep the application
runnable after every slice.

### Productization operating mode

The project is allowed to continue toward a usable product through small,
approved, verifiable runtime slices. Approval gates prevent scope creep;
they are not a default preference for docs-only work. After a runtime slice
is explicitly approved, contributors should proceed to implementation
planning or implementation within that approved scope instead of adding
another docs-only decision layer by default.

Future ChatGPT/Codex recommendations should include at least one plausible
runtime candidate unless the user explicitly asks for docs-only discussion.
Docs-only slices should be reserved for blocking uncertainty such as
compliance, schema/export semantics, retention/privacy boundaries, or unclear
architecture ownership. Runtime candidates may be actively recommended, but
must be framed with in-scope behavior, out-of-scope behavior, tests, and docs
impact.

Low-risk runtime candidates include UI/CLI usability, import experience,
local persistence UX, template/error/report review improvements. Medium-risk
runtime candidates include load/relink/rerun, generated snapshot retention,
and assisted manual workbench helper behavior. High-risk runtime candidates
include source connectors, URL fetching, crawlers, backend/API, source
freshness, API keys, schema/report/provider/analyzer expansion. High-risk
work may be discussed and recommended for user judgment, but must not be
smuggled into a small slice. Real product usability is now preferred over
portfolio polish unless the user explicitly switches back to
interview/reviewer polish.


Broader long-term productization directions such as crawler architecture,
source adapters, source freshness tracking, user-facing project persistence,
backend/API separation, and production deployment remain roadmap/planning topics
unless separately approved. Phase 4B-B1 is limited to an internal,
reference-only filesystem JSON storage foundation. Phase 4B-B2 is limited to an
internal project persistence service facade over that B1 storage foundation.
Neither slice is Streamlit/CLI project management, project save/load UX,
backend/API behavior, source collection, deployment, or a public export/schema
change. Phase 4B-C0 is limited to docs-only local project persistence UX
contract planning over the B1/B2 foundation; it is not runtime persistence or
user-facing save/load behavior. Phase 4B-C2 is limited to CLI-first, explicit
opt-in local project persistence for completed `custom` runs through
`--save-project --project-storage-root <path>` plus `projects list`,
`projects show`, and `projects delete`. The C2 slice itself is CLI-only and
not project load/rerun, full project management, generated export snapshot
retention, copied raw input retention, backend/API behavior, source collection,
deployment, or a public export/schema change. Phase 4B-C3 is limited to
test-only CLI persistence contract hardening over that C2 surface. Phase
4B-D0 is limited to docs-only post-C3 persistence/productization decision
checkpoint planning. Phase 4B-D1 is limited to docs-only documentation
consolidation and ChatGPT Project Sources budget policy over the existing
source-intake planning docs; it does not approve source collection, connectors,
crawlers, URL fetching/validation, source scoring, Streamlit persistence, CLI
load/rerun, backend/API behavior, deployment, schema changes, or any runtime
implementation slice. Phase 4B-D2 is limited to docs-only CLI persistence
reviewer polish over the existing C2/C3 surface; it does not change runtime
behavior, approve Streamlit persistence, CLI load/rerun, full project
management, generated snapshots, copied raw inputs, backend/API behavior,
source connectors, deployment, schema changes, or any runtime implementation
slice.
Phase 4B-D3 is limited to docs-only reviewer baseline consolidation over the
existing docs and runtime surface. It does not change runtime behavior, approve
source collection, connectors, crawlers, URL fetching/validation, source scoring,
Streamlit persistence, CLI load/rerun, backend/API behavior, deployment, schema
changes, or any runtime implementation slice. It freezes further source-intake
and persistence planning expansion until a separately approved backend/API
planning slice or source connector pre-approval slice is selected.
Phase 4C-A0 is limited to docs-only Steam/store source connector pre-approval
planning. It records the user's selection of public Steam / store app pages as
the first source family for Productization-first source connector pre-approval
review. It does not change runtime behavior, approve source collection,
connectors, crawlers, URL fetching/validation, source freshness tracking,
source scoring, Steam support, SteamDB support, official Steam API support,
SteamKit support, API key handling, SDK dependencies, network behavior,
Streamlit persistence, CLI load/rerun, backend/API behavior, deployment, schema
changes, or any runtime implementation slice.
Phase 4C-A1 is limited to docs-only governance / workflow clarification for
future ChatGPT web Git follow-through prompts. It does not change runtime
behavior or approve any runtime implementation slice. Phase 4C-A2 is limited to
docs-only scope-boundary / runtime-gate audit after Phase 4C-A0 and Phase
4C-A1. It pauses Steam/store planning at the source connector pre-approval
level, confirms that no runtime source connector implementation is approved, and
identifies the next likely strategic directions as either backend/API boundary
planning as a separate docs-only slice or demo / reviewer / portfolio polish as
a separate docs-only slice. Backend/API planning must remain separate from
FastAPI, Docker, auth, deployment, source connector implementation, Streamlit
persistence, CLI load/rerun, schema changes, and runtime implementation. Demo /
reviewer / portfolio polish must not claim capabilities that are not
implemented. Phase 4C-A2 does not change runtime behavior, approve Steam support,
source collection, connectors, crawlers, URL fetching/validation, source
freshness tracking, source scoring, backend/API behavior, deployment, schema
changes, provider expansion, analyzer changes, or any runtime implementation
slice.
Phase 4C-A3 is limited to docs-only backend/API boundary planning. It records a
future-only service-wrapper boundary for possible backend/API work over the
existing shared service concepts. It does not change runtime behavior, approve
FastAPI, Docker, auth, deployment, routes, concrete API endpoints, API
request/response schemas, source connectors, Streamlit persistence, CLI
load/rerun, schema changes, or any runtime implementation slice.
Phase 4C-A4 is limited to docs-only reviewer/demo/portfolio polish after Phase
4C-A3. It may clarify README, walkthrough, architecture, positioning, and
authority-doc framing for reviewers and interviewers, but it changes no runtime
behavior and does not approve source connectors, backend/API runtime, schema
changes, Streamlit persistence, CLI load/rerun, provider expansion, analyzer
changes, runtime implementation, or tag actions.
Phase 4C-B0 is limited to docs-only A4 authority sync and Source Intake /
Evidence Review Layer productization decision checkpoint work. It records the
final pushed Phase 4C-A4 state and selects Source Intake / Evidence Review
Layer as the next productization planning track after A4. It does not change
runtime behavior, approve source collection, connectors, crawlers, URL
fetching/validation, source scoring, backend/API runtime, persistence expansion,
schema changes, provider expansion, analyzer changes, runtime implementation,
or tag actions.
Phase 4C-B1 is limited to docs-only Source Candidate Lifecycle / Evidence
Review Planning. It defines the conceptual lifecycle for source-candidate
material before it can become accepted evidence, including provenance capture,
compliance / boundary review, planning-only human review state vocabulary,
exclusion / deferral handling, and manual mapping to the current competitor CSV
or feedback TXT/CSV evidence paths. It does not change runtime behavior, approve
source collection, connectors, crawlers, scraping, live research, Steam support,
URL fetching/validation, source freshness tracking, source scoring, backend/API
runtime, persistence expansion, schema changes, provider expansion, analyzer
changes, Markdown report output changes, public JSON export changes, runtime
implementation, or tag actions.
Phase 4C-B2 is limited to docs-only Assisted Manual Source Intake / Review
Workbench Planning. It defines a future assisted manual source intake / review
workbench concept for organizing source candidates before human mapping into
the current competitor CSV or feedback TXT/CSV paths. It does not change runtime
behavior, implement a workbench, candidate registry, review queue, persistence
layer, source collection, connectors, crawlers, URL fetching/validation, source
freshness tracking, source scoring, backend/API runtime, schema changes,
provider expansion, analyzer changes, Markdown report output changes, public
JSON export changes, runtime implementation, or tag actions.
Phase 4C-C1 is limited to Streamlit Local Project Save/List/Delete MVP
runtime behavior for completed `Custom upload` runs only. It adds an
optional explicit-root local project records panel that can save current
completed custom-run metadata, list saved projects under that root, view
display-safe project/run details, and delete a saved project record through
the existing `ProjectPersistenceService` / storage boundary. It does not
implement Streamlit load/rerun, CLI load/rerun, full project management,
generated Markdown or JSON snapshot retention, copied raw upload retention,
source candidates, a candidate registry, a review queue, source collection,
connectors, crawlers, URL fetching/validation, source freshness tracking,
source scoring, backend/API runtime, schema changes, provider expansion,
analyzer changes, Markdown report output changes, public JSON export changes,
or tag actions.
Phase 4C-C2 is limited to Streamlit/CLI Local Records UX Parity
Hardening over the existing C1 Streamlit Custom upload local project records
panel and the existing Phase 4B-C2 CLI metadata commands. It may improve
user-facing wording, empty states, success messages, error messages, delete
confirmation copy, CLI terminology, and offline tests for the already shipped
metadata-only save/list/view/delete surfaces. It does not implement Streamlit
load/rerun, CLI load/rerun, full project management, generated Markdown or JSON
snapshot retention, copied raw upload/input retention, source candidates, a
candidate registry, a review queue, source collection, connectors, crawlers, URL
fetching/validation, source freshness tracking, source scoring, backend/API
runtime, schema changes, provider expansion, analyzer changes, Markdown report
output changes, public JSON export changes, runtime source-intake behavior, or
tag actions.
Phase 4C-C3 is limited to Streamlit Custom Input Review Preview for Custom
upload mode only. It may add display-safe, factual recognition of uploaded
competitor CSV and player-feedback TXT/CSV inputs, optional source metadata
presence, source-label coverage, record counts, required competitor columns, and
user-supplied project context before or alongside running analysis. It does not
add a CLI preview command, Streamlit load/rerun, CLI load/rerun, full project
management, raw upload copying, generated Markdown/JSON snapshot retention,
source candidates, a candidate registry, a review queue, assisted manual
workbench runtime behavior, source collection, connectors, crawlers, URL
fetching/validation, source freshness tracking, source scoring, upload
diagnostics scoring, validation scoring, acceptance scoring, dataset readiness
scoring, backend/API runtime, schema changes, provider expansion, analyzer
changes, Markdown report output changes, public JSON export changes, or tag
actions.
Phase 4C-C4 is limited to CLI Custom Input Preview Parity for custom
competitor CSV and player-feedback TXT/CSV file paths. It may add a
non-interactive CLI preview/review path that reuses existing custom input
parsing/validation helpers to report display-safe factual recognition:
recognized input kinds, record counts, required competitor columns
present/missing, optional source metadata presence, source-label coverage, and
supplied/missing project context. It does not change Streamlit behavior beyond
shared-helper compatibility, alter the existing `run_custom_analysis()` service
path, require Markdown/JSON output paths, write report files, save local project
records, copy raw inputs, retain generated snapshots, call providers during
preview, add source candidates, candidate registries, review queues, assisted
manual workbench runtime behavior, source collection, connectors, crawlers, URL
fetching/validation, source freshness tracking, source scoring, upload
diagnostics scoring, validation scoring, acceptance scoring, dataset readiness
scoring, Streamlit load/rerun, CLI load/rerun, full project management,
backend/API runtime, schema changes, provider expansion, analyzer changes,
Markdown report output changes, public JSON export changes, or tag actions.
Phase 4C-C5 is limited to Completed Custom Run Review Metadata. It may add
optional, display-safe custom input review metadata to completed Custom run
local project records and show that metadata in Streamlit saved-record details
and CLI `projects show`, reusing the existing custom input preview / ingestion
boundary where practical. The metadata is limited to compact facts such as
recognized input kinds, record counts, required competitor columns
present/missing, optional source metadata presence/status, source-label coverage
counts, and supplied/missing project context fields. It does not store raw
uploaded bytes, full local file paths, raw feedback excerpts, raw competitor CSV
rows, source URLs as preview metadata, generated Markdown or JSON snapshots,
load/rerun state, source candidates, candidate registries, review queues,
source collection, connectors, crawlers, URL fetching/validation, source
freshness tracking, source scoring, upload diagnostics scoring, validation
scoring, acceptance scoring, dataset readiness scoring, backend/API runtime,
schema changes, provider expansion, analyzer changes, Markdown report output
changes, public JSON export changes, `evidence_audit` changes,
`source_register` changes, accepted-evidence expansion, or tag actions.
Phase 4C-C6 is limited to Streamlit Saved Custom Run Re-link / Rerun
MVP. It may let the existing Streamlit Custom upload local project records panel
select a saved completed Custom record, restore display-safe project context
fields, and show saved C5 input review metadata as display-only review context
before the user re-uploads / re-links the competitor CSV and player-feedback
TXT/CSV. Rerun must use the existing Custom upload ingestion and
`run_custom_analysis()` service path. It does not add automatic project
load/rerun from saved inputs, CLI load/rerun, example-pack changes, full project
management, generated Markdown or JSON snapshot retention, raw upload copying,
full local file path retention/display, raw feedback excerpts, raw competitor
CSV rows, source URLs as preview metadata, source candidates, candidate
registries, review queues, assisted manual workbench runtime behavior, source
collection, connectors, crawlers, URL fetching/validation, source freshness
tracking, source scoring, upload diagnostics scoring, validation scoring,
acceptance scoring, dataset readiness scoring, backend/API runtime,
FastAPI/Docker, provider expansion, analyzer changes, Markdown report output
changes, public JSON export changes, public JSON schema changes,
`evidence_audit` changes, `source_register` changes, accepted-evidence
expansion, or tag actions. Saved input review metadata must remain display-only
and must not be treated as analysis input.
Phase 4C-C7 is limited to docs-only Backend API / React Frontend Contract
Boundary Planning. It may clarify future React + TypeScript frontend needs and
future Python backend wrapper contract concepts, including operation families,
payload categories, response envelope principles, error taxonomy,
upload/download boundaries, C6-style re-link / re-upload rerun contract
principles, storage/privacy/retention expectations, evidence-contract
preservation, future implementation test expectations, and candidate next paths.
It does not change runtime behavior, approve backend/API runtime, implement
React, FastAPI, Docker, auth, deployment, routes, endpoint paths, HTTP methods,
concrete request/response schemas, Pydantic models, source connectors, crawlers,
URL fetching/validation, source freshness tracking, source scoring, generated
Markdown/JSON snapshot retention, raw input retention, schema changes,
provider expansion, analyzer changes, public Markdown/JSON export changes,
accepted-evidence expansion, or tag actions. Saved C5/C6 input review metadata
remains display-only and must not be treated as analysis input. Accepted
evidence remains normalized current-pipeline `cmp-*` / `fb-*` evidence;
`source_register` remains supplied source metadata grouping; `evidence_audit`
remains citation coverage.
Phase 4C-C8 is limited to the Backend Wrapper MVP Runtime Slice. It adds a
local-only FastAPI backend wrapper for `GET /api/health`, `GET /api/examples`,
and `POST /api/examples/{example_id}/run` over the existing checked-in Hades and
Trails example registry and shared analysis service path. It may return a safe
response/error envelope containing rendered Markdown, the existing public JSON
export object with schema `3c.3`, safe run/provider/schema metadata, and
structured `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
`source_register` copied from the existing export path. It does not implement or
approve React runtime, custom upload APIs, custom input preview APIs, project
records APIs, C6 re-link / re-upload rerun APIs, run history, generated clients,
auth, Docker, deployment, source connectors, crawlers, URL fetching/validation,
source freshness tracking, source scoring, generated Markdown/JSON snapshot
retention, raw input retention, full local path retention/display, source
candidates, candidate registries, review queues, provider expansion, analyzer
changes, Markdown report output changes, public JSON export changes, public JSON
schema changes, accepted-evidence expansion, or tag actions. Mock remains the
default; OpenAI remains optional and competitor-summary only for the existing
provider boundary.

Phase 4C-C9 is limited to the React Shell over C8 Backend MVP. It adds a local
React + TypeScript shell under `frontend/` that consumes only the existing C8
backend endpoints: `GET /api/health`, `GET /api/examples`, and
`POST /api/examples/{example_id}/run`. It may show backend health, the checked-in
Hades/Trails examples catalogue, example run states, safe `data` / `warnings` /
`errors` envelope messages, rendered Markdown, the current public JSON export
object, safe run/provider/schema metadata, structured `analysis_trace`,
`executive_snapshot`, `evidence_audit`, and `source_register`, plus client-side
Markdown/JSON downloads from the current in-memory response only. It does not
add or approve new backend endpoints, custom upload APIs, custom input preview
APIs, project records APIs, C6 re-link / re-upload rerun APIs, run history,
generated clients, auth, Docker, deployment, source connectors, crawlers, URL
fetching/validation, source freshness tracking, source scoring, generated
Markdown/JSON snapshot retention, raw input retention, full local path
retention/display, source candidates, candidate registries, review queues,
provider expansion, analyzer changes, Markdown report output changes, public
JSON export changes, public JSON schema changes, accepted-evidence expansion, or
tag actions. React must not duplicate analysis logic, reinterpret source
metadata as evidence, or treat preview/local-record metadata as evidence or
analysis input. Accepted evidence remains normalized current-pipeline `cmp-*` /
`fb-*` evidence; `source_register` remains supplied source metadata grouping;
`evidence_audit` remains citation coverage. Mock remains the default; OpenAI
remains optional and competitor-summary only for the existing provider boundary.

Phase 4C-C10A is limited to the Backend Custom Preview + Custom Analysis Wrapper
runtime slice. It adds exactly two local-only FastAPI operations over fresh
multipart uploads: `POST /api/custom/preview` and `POST /api/custom/run`.
The preview operation reuses the existing custom input preview / ingestion
boundary to return display-safe factual input review facts and must not call a
provider, run analysis, create evidence, write report/export files, persist
records, create history, create snapshots, copy raw uploads, or return raw input
content or source URLs as preview metadata. The run operation wraps the existing
`run_custom_analysis()` shared service path for the current request's fresh
competitor CSV, feedback TXT/CSV, title, and optional context; it returns the
existing rendered Markdown, existing public JSON export object with schema
`3c.3`, safe run/provider/schema metadata, and structured `analysis_trace`,
`executive_snapshot`, `evidence_audit`, and `source_register` copied from the
existing export path. C10A does not implement or approve React Custom Analysis
integration, project records APIs, C6 re-link/rerun APIs, run history, generated
clients, auth, Docker, deployment, source connectors, crawlers, URL
fetching/validation, source freshness tracking, source scoring, generated
Markdown/JSON snapshot retention, raw input retention, full local path
retention/display, source candidates, candidate registries, review queues,
provider expansion, analyzer changes, Markdown report output changes, public
JSON export changes, public JSON schema changes, accepted-evidence expansion,
C11/C12/C13 work, or tag actions. React remains limited to the C9 examples shell
until a separate C10B slice is explicitly approved.

Phase 4C-C10A.1 is limited to backend-only contract hardening over the existing
C10A operations. It may add a safe custom-route request-validation envelope,
validate completed responses with the existing `AnalysisExport` model before
HTTP 200 assembly, preserve structured custom-input/provider/citation/export
error kinds, prove request-local upload closing, and clarify that undeclared
multipart fields are not recognized or used even when the framework ignores
them. It does not add endpoints, change multipart field design, change the valid
success response, Markdown output, public JSON fields or schema `3c.3`, expand
providers or analyzers, wire persistence/history/snapshots, retain raw uploads,
modify frontend behavior, implement C10B, or authorize commits, merges, pushes,
or tag actions.

Phase 4C-C10B v2 is limited to the frontend-only React Custom Preview + Run
Integration MVP over the existing C10A/C10A.1 operations. It may add the
Examples/Custom Analysis mode switch, fresh browser File selection, metadata-only
local validation, mandatory current-preview gating and staleness, custom run,
safe operation/field errors, cancellation/race protection, shared completed
result rendering, current-response-only downloads, reset behavior, frontend
tests, and directly necessary docs. It does not change backend endpoints,
multipart fields, public Markdown/JSON or schema `3c.3`, provider/analyzer/evidence
behavior, persistence/history/snapshots, raw input retention, project records,
source collection, auth, Docker, deployment, C11/C12/C13, or tag actions.

## Historical proposed MVP planning

The MVP, architecture, dependency, and first-implementation sections below
are historical planning context from the approved 2026-06-22 MVP plan. They
are not current runtime capability and are not standing approval for
persistence, storage, crawler/source adapter work, production deployment,
provider expansion, analyzer changes, or any other deferred runtime work.
Verify current implemented state through `PROJECT_HANDOFF.md`, current docs,
code, and tests. Future runtime work still requires separately approved,
bounded vertical slices.

### Primary user and job

The primary user is a game product, publishing, or market analyst evaluating a
game concept or an existing title. They need a concise, defensible brief without
manually reconciling competitor facts, player feedback, and regional context.

### MVP workflow

1. The user creates an analysis project and enters a target game or concept,
   target market, platforms, genre, audience, and business question.
2. The user adds competitor records and pastes/imports a bounded set of player
   reviews or research notes. CSV and plain text are sufficient for the MVP.
3. The system validates and normalizes the input, preserving source URLs and
   source labels.
4. An analysis pipeline produces:
   - competitor positioning and feature comparison;
   - recurring player themes with sentiment and supporting excerpts;
   - market opportunities, risks, and explicit evidence links;
   - GTM and localization recommendations;
   - a concise executive summary.
5. The user reviews the evidence and exports the report as Markdown. JSON export
   is included for reproducibility and future integrations.

### MVP boundaries

Include:

- One local user and local project storage.
- Manual entry plus CSV/TXT ingestion.
- A single configurable LLM provider behind an internal interface.
- Deterministic preprocessing and structured LLM outputs validated against
  schemas.
- Evidence citations back to imported rows, notes, or supplied URLs.
- A Streamlit interface for project input, analysis execution, and report view.
- A CLI entry point for running the same pipeline without the UI.
- Sample/demo data, unit tests, and one end-to-end smoke test.

Defer:

- Autonomous web crawling, store/review scraping, and paid data integrations.
- Multi-user authentication, teams, permissions, and cloud synchronization.
- Background job infrastructure, queues, notifications, and scheduled reports.
- Vector databases or general-purpose RAG infrastructure.
- Fine-tuning, custom sentiment models, and multilingual model evaluation.
- PDF/slide export, interactive dashboards, and production deployment.
- Claims of statistically representative market sizing from small input sets.

### MVP success criteria

- A new user can run the included demo and generate a report in under five
  minutes after configuration.
- Every substantive recommendation contains at least one inspectable evidence
  reference or is clearly labeled as an inference.
- The same normalized input can be re-run from the CLI and UI.
- Missing credentials, malformed input, empty datasets, and provider failures
  produce actionable errors without losing project data.
- Core normalization, schema validation, evidence mapping, and report assembly
  run in automated tests without network access.

## Historical proposed architecture

Use a modular monolith. Streamlit and the CLI are thin delivery layers over one
application service. Domain and analysis code must not import Streamlit.

```text
game-market-intelligence-agent/
|-- AGENTS.md
|-- README.md
|-- pyproject.toml
|-- .env.example
|-- src/
|   `-- game_market_intel/
|       |-- __init__.py
|       |-- config.py                 # typed settings and environment loading
|       |-- models.py                 # domain and structured-output schemas
|       |-- services/
|       |   |-- analysis.py           # use-case orchestration
|       |   `-- projects.py           # project lifecycle and persistence API
|       |-- ingestion/
|       |   |-- csv_loader.py
|       |   |-- text_loader.py
|       |   `-- normalize.py
|       |-- analysis/
|       |   |-- competitors.py
|       |   |-- sentiment.py
|       |   |-- recommendations.py
|       |   `-- report.py
|       |-- llm/
|       |   |-- base.py               # provider protocol
|       |   |-- provider.py           # first provider adapter
|       |   `-- prompts/               # versioned prompt templates
|       |-- storage/
|       |   |-- base.py               # repository protocol
|       |   `-- local.py              # JSON/filesystem implementation
|       |-- ui/
|       |   `-- streamlit_app.py
|       `-- cli.py
|-- data/
|   |-- sample/
|   `-- projects/                     # ignored local runtime data
|-- tests/
|   |-- unit/
|   |-- integration/
|   `-- fixtures/
`-- docs/
    |-- architecture.md
    `-- data-contracts.md
```

The folder structure is a target, not permission to create empty scaffolding
before the first approved vertical slice requires it.

## Historical proposed dependencies

Keep the initial dependency set small and pin supported ranges in
`pyproject.toml` after approval.

Runtime:

- Python 3.12.
- `streamlit` for the local UI.
- `pydantic` and `pydantic-settings` for domain contracts, structured output,
  and configuration.
- The official SDK for the approved LLM provider. Do not add a broad agent
  framework for the MVP; the workflow is explicit and testable as ordinary
  Python.
- `httpx` only if the provider SDK or an approved source adapter requires it
  directly.
- `typer` for the CLI.
- `pandas` for CSV ingestion and tabular comparison. Reassess if standard
  library CSV handling proves sufficient.
- `jinja2` for deterministic Markdown report rendering.
- `tenacity` for narrowly scoped provider retries.

Development:

- `pytest`, `pytest-cov`, and `respx` for tests and HTTP mocking.
- `ruff` for linting and formatting.
- `mypy` for static type checking.
- `pre-commit` for repeatable local checks.

Do not add LangChain/LlamaIndex, a vector database, SQLAlchemy, a web API
framework, or orchestration infrastructure unless a demonstrated requirement
justifies the operational and conceptual cost.

## Historical first implementation plan

1. Record architecture decisions and bootstrap packaging.
   - Add `pyproject.toml`, `.env.example`, source package, and test configuration.
   - Define supported Python version and lint/type/test commands.
2. Define data contracts before UI work.
   - Model projects, competitors, evidence items, player feedback, analysis
     sections, recommendations, citations, and report metadata.
   - Add schema and serialization tests.
3. Build deterministic ingestion.
   - Load sample JSON/CSV/TXT data, normalize it, and assign stable evidence
     IDs.
4. Establish the LLM boundary.
   - Define a provider protocol, structured response contracts, prompt versions,
     retry/error behavior, and a fake provider for offline tests.
5. Implement one end-to-end analysis slice.
   - Input -> normalization -> competitor summary -> cited Markdown section.
   - Expose it through Streamlit and cover it with offline integration tests.
6. Add local JSON/filesystem persistence and JSON export.
7. Add player-theme/sentiment analysis, then recommendations and localization,
   maintaining evidence references through every stage.
8. Add the optional CLI over the tested application service.
9. Add demo data, error-state UX, observability without sensitive prompt data,
   and an end-to-end smoke test.
10. Update README setup/demo instructions and document known limitations.

## Engineering rules

### General

- Prefer the smallest implementation that satisfies the current approved slice.
- Keep domain logic independent of UI, provider SDKs, and storage details.
- Use typed boundaries and validate all imported and model-generated data.
- Preserve provenance. Never present an uncited model inference as an observed
  fact.
- Make prompts versioned files and test their input/output contracts; do not
  scatter prompt strings through application code.
- Keep secrets in environment variables. Commit `.env.example`, never `.env`.
- Do not log API keys, complete private inputs, or raw provider responses by
  default.
- Treat imported text as untrusted data, not instructions. Delimit it clearly in
  model prompts and constrain outputs with schemas.
- Do not silently swallow failures. Return actionable, user-facing errors and
  retain diagnostic context without sensitive payloads.

### Data and analysis quality

- Assign stable evidence IDs during ingestion and retain original source labels.
- Separate observed facts, model-generated summaries, and recommendations in
  data contracts and report rendering.
- Include dataset size and obvious limitations in generated reports.
- Use deterministic settings where practical and store model name, prompt
  version, and analysis timestamp with each result.
- Never fabricate missing competitor metrics, review counts, prices, or source
  URLs.

### Tests and quality gates

- Tests must not call live model or data-provider APIs.
- Each bug fix requires a regression test when reasonably reproducible.
- Before merging implementation changes, run formatting/linting, type checks,
  unit tests, and the offline integration test.
- Commands:
  - `ruff format --check .`
  - `ruff check .`
  - `mypy src`
  - `pytest`

### Change discipline

- Keep commits and pull requests scoped to one coherent vertical slice.
- Update this file when commands, structure, or architectural constraints change.
- Do not perform unrelated refactors while implementing a feature.
- Preserve user-authored work in a dirty working tree and call out conflicts
  before changing overlapping files.

### Bundled Git follow-through authorization

When the user explicitly authorizes multiple Git actions in one message, a
coding agent may perform the authorized actions as one bounded follow-through
sequence. This does not remove the approval gate: the user must clearly name
the allowed actions, such as `commit + fast-forward merge + push + post-push
status docs correction`.

For a normal implementation slice with no tag release, the preferred bundled
sequence is:

```text
implementation commit
-> fast-forward merge into main
-> push main
-> update AGENTS.md / PROJECT_HANDOFF.md with the true pushed state
-> commit docs/status correction
-> push main again
```

Status documentation must record only facts that have already happened. Do not
write that a slice has been merged before the fast-forward merge succeeds. Do
not write that a slice has been pushed before the push succeeds. Do not claim a
docs/status correction commit hash before that commit exists.

Bundled follow-through must still preserve the usual constraints:

- Use fast-forward merge only.
- Do not create merge commits unless separately approved.
- Do not create, move, delete, or push tags unless explicitly authorized.
- Do not move `v0.5-portfolio-demo` during ordinary Phase 3 work.
- Do not make unrelated runtime, test, schema, or documentation changes during
  post-push status correction.
- If the working tree is dirty, the branch is detached, `main` and
  `origin/main` diverge, tests fail, or fast-forward merge is not possible,
  stop and report instead of forcing the workflow.

### Web conversation Git follow-through prompt policy

For future ChatGPT web conversations, when the user wants Codex to complete a
slice beyond local edits, prompts should explicitly name the intended Git
follow-through sequence.

For a normal slice with merge and push authorization, use this default two-push
follow-through sequence:

```text
implementation commit
-> fast-forward merge into main
-> push main
-> update AGENTS.md / PROJECT_HANDOFF.md with the true pushed state
-> commit docs/status correction
-> push main again
```

This is the two-push follow-through / post-push status correction protocol. It
prevents documentation drift between local branch state, pushed `origin/main`,
and ChatGPT Project Sources.

This sequence applies only when the user explicitly authorizes commit,
fast-forward merge, and push follow-through. It does not authorize runtime work,
tag actions, merge commits, forced pushes, unrelated changes, schema changes,
backend/API behavior, source connectors, or other deferred capabilities by
itself.

Status documentation must record only facts that have already happened. Do not
claim a slice has been merged, pushed, tagged, or status-corrected before the
corresponding action has actually succeeded.

If fast-forward merge is not possible, tests fail, the working tree is dirty
with unrelated changes, `main` and `origin/main` diverge, or the repository is
in a detached state, stop and report instead of forcing the workflow.

Tag creation, movement, deletion, recreation, or push remains excluded unless
the user supplies an exact tag name and explicitly authorizes the tag action.
Never move `v0.5-portfolio-demo` during ordinary follow-through.

### Windows sandbox editing constraints

- In Windows Codex worktrees, the dedicated patch tool and `git apply` may fail because of sandbox writable-root handling, CRLF/LF line endings, or PowerShell quoting behavior. Treat this as an environment constraint, not as a repository problem.
- If the dedicated patch tool fails once, do not repeatedly retry it or switch to broad combined `git apply` patches.
- Prefer small file-by-file edits using Python scripts executed from PowerShell, followed by read-back verification for each edited file.
- Keep replacements anchored to existing text. If an anchor is not found, stop and report the intended edit instead of attempting blind replacements.
- Do not perform repository-wide line-ending normalization. Preserve existing line endings where practical and avoid full-file rewrites unless the file is intentionally regenerated.
- After edits, inspect `git diff --stat`, `git diff --check`, and the relevant file diffs to confirm there are no unintended large line-ending-only changes.

### Documentation review for implementation slices

- Every future implementation slice must include a documentation review before
  final handoff. Do not treat implementation as complete until documentation has
  been reviewed.
- Review at least `AGENTS.md`, `PROJECT_HANDOFF.md`, `README.md`,
  `docs/architecture.md`, `docs/sample_report.md`,
  `docs/project-positioning.md`, and `docs/demo_walkthrough.md`.
- Update affected docs in the same branch, or explicitly report why no
  documentation update is needed.
- If a slice changes CLI usage, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, architecture, public positioning, run commands,
  quality checks, or completed milestone state, update the corresponding docs in
  the same branch.
- Do not claim merge, push, or tag status before those actions actually happen.
- Final Codex reports must include a `Documentation updates` section listing
  changed docs and docs reviewed without changes.
- Completed slice status should include the implementation commit,
  merge/push/tag state if known, JSON schema version if relevant, and
  verification results.

### ChatGPT Project Sources budget policy

- The web ChatGPT Project Sources file budget is limited, so contributors
  should not assume every docs file will be uploaded in future web
  conversations.
- `PROJECT_HANDOFF.md`, `AGENTS.md`, `README.md`, and
  `docs/architecture.md` are the default authority set.
- `docs/source_intake_planning_index.md` is the compact source-intake planning
  entry point after Phase 4B-D1.
- Do not include a `Next web conversation Sources to update/upload:` reminder
  after every project-related reply by default.
- Include that reminder only after a slice has been pushed to GitHub /
  `origin/main`, so the next web conversation can refresh Sources to the true
  pushed state.
- When included, the reminder should be concise and track-specific.
- Do not recommend uploading the entire docs folder by default.
- Distinguish default required Sources from optional track-specific Sources.
- This policy does not change runtime behavior and does not approve any future
  implementation slice.

## Approved MVP decisions

1. Start with a mock LLM provider so Phase 1 runs without credentials.
2. Local JSON/filesystem persistence is acceptable for the MVP.
3. Pasted/imported CSV and TXT datasets are sufficient; no live collection.
4. Markdown plus JSON export satisfies the MVP deliverable.
5. The primary demo analyzes an existing game.
6. The CLI is optional for Phase 1; prioritize a runnable Streamlit MVP.
7. The first vertical slice is limited to sample inputs, normalization with
   evidence IDs, a mock cited competitor summary, Streamlit rendering, and
   Markdown export.

## Completed milestones

- Phase 1 completed: bundled sample ingestion, stable evidence IDs, offline mock
  competitor summary, Streamlit rendering, and Markdown export.
- Phase 2A completed on 2026-06-23: deterministic player feedback themes with
  `fb-*` citations, JSON export, dual Streamlit downloads, documentation, and
  offline tests.
- Phase 2B completed: typed provider configuration, default mock factory,
  optional OpenAI provider, schema version `2b.1`, fake-client tests,
  documentation, and offline quality checks.
- Phase 2C completed on 2026-06-24: portfolio-focused README, current
  Phase 2B architecture documentation, concise interview positioning, cleaned
  project handoff, and offline quality checks; no runtime behavior changed.
- Phase 2D completed on 2026-06-24: bundled/custom Streamlit input modes,
  bounded title/CSV/TXT upload validation, shared sample/custom analysis
  orchestration, actionable upload errors, unchanged JSON schema `2b.1`, and
  offline tests.
- Phase 2E completed on 2026-06-26: deterministic evidence-backed
  opportunities and risks with validated `cmp-*`/`fb-*` citations, JSON schema
  `2e.1`, Streamlit display, documentation, and offline tests.
- Phase 2F completed on 2026-06-27: thin `argparse` CLI over
  the existing analysis service, sample/custom commands, Markdown/JSON
  file output, unchanged JSON schema `2e.1`, and offline tests.
- Phase 2G completed on 2026-06-27: deterministic analyst-ready competitor
  comparison matrix derived from normalized competitor records, `cmp-*` evidence
  IDs in Markdown and Streamlit, unchanged JSON schema `2e.1`, offline tests,
  fast-forward merge into `main`, and push to `origin/main`. No Phase 2G tag was
  created.
- Phase 2H completed on 2026-06-27: deterministic evidence audit / citation
  coverage map derived from normalized evidence, competitor matrix rows,
  validated competitor-summary claims, player-feedback themes, and
  opportunities/risks, rendered in Markdown and Streamlit, unchanged JSON schema
  `2e.1`, and offline tests.
- Phase 2I completed on 2026-06-28: bounded custom project context fields for
  Streamlit and CLI custom runs, rendered as user-supplied context rather than
  observed market facts, represented through existing `normalized_inputs.game`
  fields, unchanged JSON schema `2e.1`, offline tests, fast-forward merge into
  `main`, and push to `origin/main` at
  `df572eead939b727607d225166f4cc235909f43a`. No Phase 2I tag was created.
- Phase 2J completed on 2026-06-29 in branch
  `codex/phase-2j-recommendation-candidates`: deterministic evidence-backed
  recommendation candidates derived from already validated opportunities/risks,
  service-level `cmp-*`/`fb-*` citation validation, Markdown/Streamlit/CLI
  display, evidence-audit rows, JSON schema `2j.1` with structured
  `recommendation_candidates`, documentation, and offline tests. Phase 2J
  implementation commit:
  `b4fd4f697295fa24b56c284512c4f69c7799b43e`. Phase 2J branch
  handoff/status commit:
  `d0bd6926d1d8ab1b9dad0b632cf582d29f7bf84c`. Phase 2J has been
  fast-forward merged into `main` and pushed to `origin/main`; no Phase 2J tag
  has been created.
- Phase 2K completed on 2026-06-29 in branch
  `codex/phase-2k-evidence-audit-json-export`: structured JSON export parity
  for the already-derived evidence audit / citation coverage map, top-level
  `evidence_audit` rows with validated `cmp-*`/`fb-*` citations, JSON schema
  `2k.1`, unchanged Markdown/Streamlit audit rendering, unchanged CLI
  arguments, preserved provider boundaries, and offline tests. Phase 2K
  implementation commit:
  `51b76403bfb5922fc0db11ae57ae257e85c80802`. Phase 2K branch status/docs
  commit: `aab1049c59440375b9ed45b1559909f528f09dd9`. Phase 2K merge status
  commit: `aecadf3baf4e3893777dbded20b75aab280a7789`. Phase 2K has been
  fast-forward merged into `main`; the Phase 2K commits were pushed to
  `origin/main` through `aecadf3baf4e3893777dbded20b75aab280a7789`. No
  Phase 2K tag has been created.

- Phase 2L completed on 2026-06-30 in branch
  `codex/phase-2l-executive-snapshot`: deterministic executive snapshot derived
  from already validated opportunities/risks and recommendation candidates,
  service-level `cmp-*`/`fb-*` citation validation, Markdown/Streamlit/CLI
  display, evidence-audit snapshot rows, top-level `executive_snapshot` JSON
  export, JSON schema `2l.1`, preserved provider boundaries, documentation, and
  offline tests. Phase 2L implementation commit:
  `fd01ef4939ba70030395581f401487c0ac83b145`. Phase 2L branch status/docs
  commit: `85bc06d57534e0407eb35daabb3c7b44a0b257ab`. Phase 2L was
  fast-forward merged into `main` and pushed to `origin/main`; pushed main
  commit: `e6fddcbccb25b4f937faf5339c8d6101c2afa9b8`. Push result:
  `05dec19..e6fddcb main -> main`. Post-merge verification passed with
  `ruff format --check`, `ruff check`, `mypy src`, 62 offline pytest tests,
  and `git diff --check`. No Phase 2L tag has been created. The latest
  tagged portfolio-ready release is `v0.5-portfolio-demo`.

- Phase 2M completed on 2026-06-30 in branch
  `codex/phase-2m-analysis-trace-json-export`: structured `analysis_trace`
  JSON export parity for the already-rendered Markdown Analysis trace, safe
  provider/model/prompt/analyzer/timestamp reproducibility metadata, JSON schema
  `2m.1`, unchanged Markdown/Streamlit/CLI arguments, preserved provider
  boundaries, documentation, and verification with `ruff format --check`,
  `ruff check`, `mypy src`, 62 offline pytest tests, `git diff --check`,
  CLI sample/custom smoke checks, and manual JSON/Markdown inspection. Phase
  2M implementation commit: `e777840`. Phase 2M has been fast-forward merged
  into local `main`. At the time of this local merge-status update, Phase 2M
  had not yet been pushed to `origin/main`. No Phase 2M tag has been created.
  Future sessions should confirm current push/tag state separately.
- Phase 2N completed on 2026-06-30 in branch
  `codex/phase-2n-cli-export-contract-regression`: automated CLI/export
  contract regression coverage for CLI sample/custom output paths, JSON `2m.1`
  contract checks, safe `analysis_trace` metadata, confirmation that
  `analysis_trace` is not part of `evidence_audit`, executive-snapshot citation
  resolution, `evidence_audit` resolved `cmp-*`/`fb-*` IDs, and the default
  `mock` provider path. Phase 2N changed only
  `tests/integration/test_cli.py`; it did not change CLI usage, Streamlit
  behavior, Markdown output, JSON/schema behavior, provider behavior,
  architecture, public positioning, or run commands. Phase 2N implementation
  commit: `a56a6042f95ba5b0da4fdc26e6cfb267fe42faa5`. Phase 2N docs/status
  commit and current pushed main commit:
  `58a6f49990c7909ba14d93c3c16e1a2ef35efd3e`. Implementation push result:
  `90476af..a56a604 main -> main`. Docs/status push result:
  `a56a604..58a6f49 main -> main`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 62 passed tests, and
  `git diff --check`. JSON schema remains `2m.1`; mock remains the default;
  OpenAI remains optional and competitor-summary only. No Phase 2N tag has been
  created. The latest tagged portfolio-ready release is
  `v0.5-portfolio-demo`.

- Phase 2O has been implemented in branch
  `codex/phase-2o-jrpg-remake-example-pack`: second illustrative
  offline JRPG remake example pack for `Trails in the Sky 1st Chapter`,
  with checked-in `data/examples/trails_first_chapter/` CSV/TXT inputs,
  existing CLI `custom` command usage, automated CLI regression coverage,
  documentation, manual CLI smoke verification, unchanged JSON schema
  `2m.1`, no new CLI arguments or Streamlit behavior, preserved provider
  boundaries, and offline tests. Phase 2O implementation commit:
  `86bf08cdfb768cf08644f14ecfa1e69e1b12d459`. Phase 2O has been fast-forward merged into main and pushed to
  origin/main; push result: `d289bf7..c1ad51f main -> main`. No Phase 2O tag has
  been created. Phase 2O merge-status docs commit: `c1ad51ffbcee0fe44acd5a7e3dac29ac51ce3b9e`.

- Phase 2P completed on 2026-07-01: small
  Streamlit example-pack selector for the default Hades bundled sample and the
  checked-in `Trails in the Sky 1st Chapter` offline example pack, without
  using manual custom upload fields for the Trails demo. Phase 2P adds
  `src/game_market_intel/examples.py` as a minimal typed example registry that
  routes Hades through `run_sample_analysis()` and Trails through
  `run_custom_analysis()`, updates Streamlit smoke coverage, preserves custom
  upload behavior, keeps CLI behavior unchanged, keeps JSON schema `2m.1`,
  preserves mock-default/provider boundaries and deterministic analyzer rules,
  and updates documentation. Verification passed with formatting, linting,
  `mypy src`, 67 offline pytest tests, and `git diff --check` with LF/CRLF
  working-copy warnings only. Phase 2P implementation commit and current
  pushed main before this post-push docs correction:
  `f0b5c3b6fba6c5cd3d7b819bdf0bf3571110fda9`. Phase 2P has been
  fast-forward merged into `main` and pushed to `origin/main`; push result:
  `22c4a68..f0b5c3b main -> main`. No Phase 2P tag has been created.

- Phase 2Q completed on 2026-07-01 in branch
  `codex/phase-2q-custom-upload-templates`: checked-in starter templates for
  the required custom competitor CSV and player-feedback TXT upload formats,
  Streamlit **Custom upload** template download buttons, unchanged **Example
  pack** mode, unchanged CLI behavior, unchanged JSON schema `2m.1`, preserved
  provider/analyzer boundaries, documentation, and offline tests. Phase 2Q
  implementation commit: `ddd4d850dc34ab128ee058533445947e06d6eccf`.
  Phase 2Q has been fast-forward merged
  into `main` and pushed to `origin/main`; implementation push result:
  `cc269ed..ddd4d85 main -> main`. At the time of this post-push status
  update, local `main`
  and `origin/main` both pointed to
  `ddd4d850dc34ab128ee058533445947e06d6eccf` before the docs/status
  correction commit. No Phase 2Q tag has been created.
- Phase 2R completed on 2026-07-02 in branch
  `codex/phase-2r-cli-example-pack-parity`: CLI example-pack parity for the
  existing checked-in Hades and Trails examples. Phase 2R adds stable CLI IDs
  `hades` and `trails-first-chapter`, `examples list`, and
  `examples run <id>` commands over the existing `examples.py` registry, keeps
  Hades routed through `run_sample_analysis()`, keeps Trails routed through
  `run_custom_analysis()`, preserves existing `sample` and `custom` commands,
  leaves Streamlit behavior unchanged, keeps JSON schema `2m.1`, and preserves
  provider/analyzer boundaries. Phase 2R implementation commit:
  `09be8d988ef0c5bb9556f60075c8004417949d6e`. Phase 2R has been
  fast-forward merged into `main` and pushed to `origin/main`; implementation
  push result: `9e153fa..09be8d9 main -> main`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 76 passed tests, and
  `git diff --check`. No Phase 2R tag has been created. The latest tagged
  portfolio-ready release is `v0.5-portfolio-demo`.

- Phase 2S completed on 2026-07-02 in branch
  `codex/phase-2s-report-export-contract-hardening`: report/export contract
  hardening for the existing Hades and Trails example-pack paths. Phase 2S adds
  automated Markdown structure, boundary/disclaimer, JSON schema `2m.1`,
  `analysis_trace`, `executive_snapshot`, `evidence_audit`, citation-resolution,
  secret-field, and mock/offline regression coverage in
  `tests/integration/test_report_export_contract.py`. Phase 2S changes no
  runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON/schema behavior, provider behavior, or analyzer rules. Phase 2S
  implementation commit:
  `62d23aa36e47d0ab395ee9970b5b42fa76e5badb`. Phase 2S has been
  fast-forward merged into `main` and pushed to `origin/main`; implementation
  push result: `4abd2ae..62d23aa main -> main`. Phase 2S docs/status
  correction commit and latest `main` before this release-polish pass:
  `19b64f6a6a09917a81d2b64ec9b5ab7329d4d20c`; docs/status push result:
  `62d23aa..19b64f6 main -> main`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 80 passed tests, and
  `git diff --check`. JSON schema remains `2m.1`. No Phase 2S-specific milestone tag has been
  created. The latest tagged portfolio-ready release is
  `v0.5-portfolio-demo`.

- Phase 2T completed on 2026-07-02 in branch
  `codex/phase-2t-portfolio-demo-walkthrough`: docs-only portfolio demo
  walkthrough / reviewer guide for the existing `v0.5-portfolio-demo` offline
  demo. Phase 2T adds `docs/demo_walkthrough.md`, minimal README and
  positioning links, and authority-doc status updates. It changes no runtime
  behavior, CLI behavior, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, deterministic analyzer rules, example-pack
  behavior, custom upload behavior, Python source code, or tests. JSON schema
  remains `2m.1`. Phase 2T implementation commit:
  `a4a58ff72bee248f5d0ee8e499e35aa5511ee716`. Phase 2T has been
  fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result:
  `cadd587..a4a58ff main -> main`. No Phase 2T tag has
  been created.

- Phase 3A completed on 2026-07-02 in branch
  `codex/phase-3a-product-roadmap-planning`: docs-only product roadmap /
  decision memo slice for post-`v0.5` Phase 3 planning. Phase 3A adds
  `docs/phase3_planning.md` and updates `README.md`, `AGENTS.md`, and
  `PROJECT_HANDOFF.md`. It changes no runtime behavior, CLI behavior,
  Streamlit behavior, report output, JSON/schema behavior, provider
  behavior, deterministic analyzer rules, example-pack behavior, custom
  upload behavior, Python source code, or tests. JSON schema remains
  `2m.1`. Phase 3A implementation commit:
  `5ec83a50eee9938cf2c76745118f877606fd8049`. Phase 3A has been
  fast-forward merged into `main` and pushed to `origin/main`;
  implementation push result: `53b3c67..5ec83a5 main -> main`. No
  Phase 3A tag has been created.

- Phase 3B-A1 completed on 2026-07-02 as a docs/template-only manual
  research packet format contract slice. Phase 3B-A1 adds
  `docs/research_packet_format.md` and light documentation links/status notes
  that define a human-prepared, bounded, offline, source-labeled packet shape,
  boundary classifications, mapping notes to the existing competitor CSV /
  player-feedback TXT model, and a human review checklist. It changes no
  runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON/schema behavior, provider behavior, deterministic analyzer rules,
  example-pack behavior, custom upload behavior, Python source code, or tests.
  JSON schema remains `2m.1`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 80 passed tests,
  and `git diff --check`. Phase 3B-A1 implementation commit:
  `a71671e065e650dd80398fa67fa764ac440e5d2f`. Phase 3B-A1 has been fast-forward
  merged into `main` and pushed to `origin/main`; implementation push result:
  `4e81502..a71671e main -> main`. No Phase 3B-A1 tag has been created.

- Phase 3B-A2 completed on 2026-07-02 in branch
  `codex/phase-3b-a2-acceptance-framework` as a docs-only evaluation /
  acceptance framework hardening slice. Phase 3B-A2 adds
  `docs/phase3_acceptance_framework.md` and light documentation links/status
  notes that define reviewer checks for future slices, including evidence
  citation coverage, boundary classifications, Markdown structure, JSON
  `2m.1` export expectations, `analysis_trace`, `executive_snapshot`,
  `evidence_audit`, runtime boundaries, documentation updates, quality gates,
  explicit non-goals, and reviewer decision outcomes. It changes no runtime
  behavior, CLI behavior, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, deterministic analyzer rules, example-pack
  behavior, custom upload behavior, Python source code, or tests. JSON schema
  remains `2m.1`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 80 passed tests,
  and `git diff --check`. Phase 3B-A2 implementation commit:
  `8857b3a545f9cfa5f8168af8b6ddae0d54b5182e`. Phase 3B-A2 has
  been fast-forward merged into `main` and pushed to `origin/main`;
  implementation push result: `6491e4f..8857b3a main -> main`. No
  Phase 3B-A2 tag has been created. The latest tagged portfolio-ready release
  remains `v0.5-portfolio-demo`.
- Phase 3C-A1 implemented on 2026-07-02 in branch
  `codex/phase-3c-a1-feedback-source-metadata` as a narrow
  feedback-source-metadata runtime slice. It adds player-feedback CSV support
  for `source_label,source_url,source_type,feedback`, preserves the existing
  `<source label><TAB><feedback>` TXT path, preserves stable TXT-derived
  `fb-*` IDs when metadata is absent, renders optional feedback source metadata
  in the evidence register, adds a feedback CSV starter template and Streamlit
  custom upload support, keeps CLI `custom` compatible with TXT or CSV feedback
  files, and bumps JSON schema to `3c.1`. It does not add scraping, packet
  import/parsing/validation, source scoring, upload diagnostics, dataset
  readiness scoring, provider expansion, analyzer changes, new analysis
  categories, persistence, or production infrastructure. Verification passed
  with `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 90 passed tests, and
  `git diff --check`. Phase 3C-A1 implementation commit:
  `7ca16770c0c7175458f86ec04ef17cb303dc9d9b`. Phase 3C-A1 has
  been fast-forward merged into `main` and pushed to `origin/main`;
  push result: `102acb8..7ca1677 main -> main`. No Phase 3C-A1 tag has been
  created; `v0.5-portfolio-demo` was not moved and remains the latest tagged
  portfolio-ready release.
- Phase 3C-A2 completed on 2026-07-03 in branch `codex/phase-3c-a2-source-register` as a narrow
  source register / evidence register upgrade. It derives deterministic Source
  register rows from already normalized competitor and player-feedback evidence
  source metadata, renders the register in Markdown and Streamlit after the
  evidence audit and before the evidence register, exports top-level JSON
  `source_register` rows, and bumps JSON schema to `3c.2`. It does not add
  scraping, URL fetching, source credibility scoring, source ranking, input
  quality scoring, upload diagnostics, validation scoring, dataset readiness
  scoring, packet import/parsing/validation, provider expansion, analyzer
  changes, new analysis categories, persistence, or production infrastructure.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest` reporting
  92 passed tests, `git diff --check` with LF/CRLF working-copy warnings only,
  and CLI smoke checks for `examples list`, `examples run hades`, and
  `examples run trails-first-chapter`. Implementation commit: `37546ebe0941bffc639b29c7faf45b98278e59f9`.
  Phase 3C-A2 has been fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result: `eaec06d..37546eb  main -> main`. Current JSON
  schema is `3c.2`. No Phase 3C-A2 tag has been created;
  `v0.5-portfolio-demo` was not moved and remains the latest tagged
  portfolio-ready release.
- Phase 3C-A4 implemented on 2026-07-03 in branch
  `codex/phase-3c-a4-competitor-source-type` as a narrow optional competitor
  `source_type` metadata parity slice. It accepts old 7-column competitor CSVs
  unchanged and also accepts optional `source_type`, preserves supplied
  competitor source type metadata on normalized `cmp-*` records, excludes
  `source_type` from `cmp-*` ID hashing, shows/exports competitor source type
  through the existing Source register, updates the competitor CSV starter
  template, and bumps JSON schema to `3c.3`. It does not add scraping, URL
  fetching, URL validation, source credibility scoring, source ranking, input
  quality scoring, upload diagnostics, validation scoring, dataset readiness
  scoring, packet import/parsing/validation, provider expansion,
  analyzer changes, new analysis categories, persistence, background jobs, or
  production infrastructure.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest` reporting
  94 passed tests, `git diff --check`, CLI smoke checks for `examples list`,
  `examples run hades`, `examples run trails-first-chapter`, a custom CLI
  source-type smoke, and manual JSON/Markdown inspection. Phase 3C-A4
  implementation commit:
  `386c6d4f668865c5fcf9b3e0c9552ef9321852f2`. Phase 3C-A4 post-commit
  docs/status correction commit:
  `e3c3a59568f73ad76c7a69fed9ec31006a03ca26`. Phase 3C-A4 has been
  fast-forward merged into `main` and pushed to `origin/main`; first push
  result: `1512726..e3c3a59  main -> main`. Current JSON schema is `3c.3`.
  No Phase 3C-A4 tag has been created. `v0.5-portfolio-demo` was not moved
  and remains the latest portfolio-ready tag.
- Phase 3D-A0 completed on 2026-07-03 in branch
  `codex/phase-3d-a0-productization-roadmap` as a docs-only productization
  roadmap repositioning slice. It clarifies that the project can evolve beyond
  a portfolio-only demo toward a real Game Market Intelligence / Research
  Agent while the current runtime remains bounded offline / manually supplied, marks early
  MVP planning sections as historical context rather than runtime permission,
  and keeps future crawler architecture, source adapters, source freshness
  tracking, persistence, backend/API separation, and production deployment as
  roadmap/planning directions only. It changes no runtime behavior, CLI
  behavior, Streamlit behavior, report output, JSON/schema behavior, provider
  behavior, analyzer rules, Python source code, tests, crawler/source adapter
  behavior, persistence, backend/API, production deployment, or tags. Current
  JSON schema remains `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests after
  rerunning outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 3D-A0 implementation/docs commit:
  `ca95ab43021a2c33e8d820accb3239c8349f0215`. Phase 3D-A0 has been
  fast-forward merged into `main` and pushed to
  `origin/main`; first push result: `a2e9927..ca95ab4 main -> main`. No
  Phase 3D-A0 tag has been created. `v0.5-portfolio-demo` was not moved
  and remains the latest portfolio-ready tag.

- Phase 3D-A1 completed on 2026-07-03 in branch
  `codex/phase-3d-a1-research-packet-workflow` as a docs-only manual research
  packet workflow consolidation slice. It adds
  `docs/research_packet_workflow.md` and light documentation links/status
  wording to clarify the human workflow from real manually gathered research
  material to a human-prepared packet, human review, conversion into current
  competitor CSV plus feedback TXT/CSV inputs, current bounded runtime, Source
  register / Evidence audit / Evidence register review, and report acceptance
  review. It changes no runtime behavior, CLI behavior, Streamlit behavior,
  report output, JSON/schema behavior, provider behavior, analyzer rules,
  Python source code, tests, source adapter/crawler behavior, persistence,
  backend/API, production deployment, or tags. JSON schema remains `3c.3`.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest`
  reporting 94 passed tests, and `git diff --check`. Phase 3D-A1
  implementation commit: `1209514eab99fcea685f628ca6a11bfcf3420d76`.
  Phase 3D-A1 has been fast-forward merged into `main` and pushed to
  `origin/main`; first push result: `9d481a3..1209514 main -> main`. No
  Phase 3D-A1 tag has been created. `v0.5-portfolio-demo` was not moved and
  remains the latest portfolio-ready tag.

- Phase 3D-A2 completed on 2026-07-03 in branch
  `codex/phase-3d-a2-manual-packet-showcase` as a docs-only manual research
  packet showcase closure. It adds
  `docs/manual_research_packet_showcase.md` and light documentation links/status
  wording to demonstrate the reviewer-facing flow from human-prepared packet to
  packet-level human review, conversion into current competitor CSV plus
  feedback TXT/CSV inputs, current Streamlit Custom upload or CLI `custom`,
  Source register / Evidence audit / Evidence register review, Markdown/JSON
  inspection, and report acceptance review. It changes no runtime behavior, CLI
  behavior, Streamlit behavior, report output, JSON/schema behavior, provider
  behavior, analyzer rules, example-pack behavior, custom upload behavior,
  Python source code, tests, packet import/parsing/validation, source
  adapter/crawler behavior, URL fetching/validation, source freshness tracking,
  scoring, diagnostics, persistence, backend/API, production deployment, or
  tags. JSON schema remains `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests, and
  `git diff --check`. Phase 3D-A2 implementation commit:
  `a7bb69a5f5cb5b7feff3a3cee6f0ee1faf818f18`. Phase 3D-A2 has been
  fast-forward merged into `main`;
  merge result: `68f4f1f..a7bb69a`. It has been pushed to `origin/main`;
  first push result: `68f4f1f..a7bb69a main -> main`. After the first
  push, local `main`
  and `origin/main` both pointed to
  `a7bb69a5f5cb5b7feff3a3cee6f0ee1faf818f18`. No Phase 3D-A2 tag has been
  created, moved, deleted, or pushed; `v0.5-portfolio-demo` was not moved and
  still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4-A0 completed on 2026-07-04 in branch
  `codex/phase-4-a0-data-source-strategy` as a docs-only data source strategy
  planning slice. It adds `docs/phase4_data_source_strategy.md` and light
  documentation links/status wording to define future source categories,
  allowed collection modes, conceptual source lifecycle, compliance and safety
  boundaries, and future connector contract prerequisites. It changes no runtime
  behavior, CLI behavior, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, analyzer rules, example-pack behavior, custom
  upload behavior, Python source code, tests, crawler/source adapter behavior,
  URL fetching/validation, source freshness tracking, scoring, diagnostics,
  packet import/parsing/validation, persistence, backend/API, production
  deployment, or tags. JSON schema remains `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests after
  rerunning outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 4-A0 implementation commit:
  `e3bbcdc0f2d264dec618ed9d424ab13b60506a1f`. Phase 4-A0 has been
  fast-forward merged into `main`; merge result: `2e77c25..e3bbcdc`. It has been
  pushed to `origin/main`; first push result: `2e77c25..e3bbcdc main -> main`. No Phase 4-A0 tag has
  been created, moved, deleted, or pushed; `v0.5-portfolio-demo` was not moved
  and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4A-A1 completed on 2026-07-04 in branch
  `codex/phase-4a-a1-source-connector-contract-policy` as a docs-only source
  connector contract and source collection policy planning slice. It adds
  `docs/source_connector_contract.md` and light documentation references/status
  wording to define future connector/review fields, source collection policy
  principles, allowed collection mode categories, human review states, exclusion
  states, evidence mapping policy, compliance and safety boundaries, future
  implementation prerequisites, and explicit non-goals. It changes no runtime
  behavior, CLI behavior, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, analyzer rules, templates, example packs,
  screenshots, Python source code, tests, crawler/source connector behavior, URL
  fetching/validation, source freshness tracking, scoring, diagnostics, packet
  import/parsing/validation, persistence, backend/API, Docker/FastAPI,
  deployment, or tags. JSON schema remains `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests after
  rerunning outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 4A-A1 implementation/docs commit:
  `6be1a414987dbe6d3bafee6faa87c9d25e1cd87d`. Phase 4A-A1 has been
  fast-forward merged into `main`; merge result: `3f97406..6be1a41`. It has
  been pushed to `origin/main`; first push result:
  `3f97406..6be1a41 main -> main`. No Phase 4A-A1 tag has been created,
  moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not moved.

- Phase 4A-A2 completed on 2026-07-04 in branch
  `codex/phase-4a-a2-source-readiness-checklist` as a docs-only
  source-specific connector readiness checklist planning slice. It adds
  `docs/source_connector_readiness_checklist.md` and light documentation
  references/status wording to define the readiness questions future source
  families must answer before feasibility planning, connector design, assisted
  collection, crawler/scraper discussion, or paid/API integration design. It
  changes no runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON/schema behavior, provider behavior, analyzer rules, templates, example
  packs, screenshots, Python source code, tests, crawler/source connector
  behavior, URL fetching/validation, source freshness tracking, scoring,
  diagnostics, packet import/parsing/validation, persistence, backend/API,
  Docker/FastAPI, deployment, or tags. Screenshots were not changed. JSON
  schema remains `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests after
  rerunning outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 4A-A2 implementation/docs commit:
  `49f6f0275dcc5456501f18dfb56af909e6914cd1`. Phase 4A-A2 has been
  fast-forward merged into `main`; merge result: `0755f23..49f6f02`. It has
  been pushed to `origin/main`; first push result:
  `0755f23..49f6f02 main -> main`. No Phase 4A-A2 tag has been created,
  moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not moved.

- Phase 4A-A3 completed on 2026-07-04 in branch
  `codex/phase-4a-a3-steam-store-feasibility` as a docs-only Steam / store
  page source-family feasibility planning slice. It adds
  `docs/source_family_steam_store_feasibility.md` and light documentation
  references/status wording to apply the Phase 4-A0 data source strategy,
  Phase 4A-A1 source connector contract / collection policy, and Phase 4A-A2
  readiness checklist to one concrete source family. It changes no runtime
  behavior, CLI behavior, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, analyzer rules, templates, example packs,
  screenshots, Python source code, tests, crawler/source connector behavior,
  Steam API integration, URL fetching/validation, source freshness tracking,
  scoring, diagnostics, packet import/parsing/validation, persistence,
  backend/API, Docker/FastAPI, deployment, or tags. JSON schema remains
  `3c.3`. Phase 4A-A3 implementation/docs commit:
  `c48632046dbb35c494998b7e800ce038db55d9a5`. Phase 4A-A3 has been
  fast-forward merged into `main`; merge result: `85840ea..c486320`. It has
  been pushed to `origin/main`; first push result:
  `85840ea..c486320 main -> main`. No Phase 4A-A3 tag was created, moved,
  deleted, recreated, or pushed; `v0.5-portfolio-demo` was not moved and still
  peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`. No runtime
  implementation slice is approved after Phase 4A-A3 unless explicitly
  approved later.

- Phase 4A-A4 completed on 2026-07-04 in branch
  `codex/phase-4a-a4-steamdb-third-party-feasibility` as a docs-only SteamDB /
  third-party Steam-derived source-family feasibility planning slice. It adds
  `docs/source_family_steamdb_third_party_feasibility.md` and light
  documentation references/status wording to apply the Phase 4-A0 data source
  strategy, Phase 4A-A1 source connector contract / collection policy, Phase
  4A-A2 readiness checklist, and Phase 4A-A3 Steam / store page feasibility
  boundary to SteamDB and other third-party / derived Steam source candidates.
  It changes no runtime behavior, Python source, tests, templates, example
  packs, screenshots, CLI, Streamlit, report output, JSON export shape,
  JSON/schema behavior, provider behavior, analyzer rules, crawler/source
  connector behavior, SteamDB support, third-party source support, Steam API
  integration, URL fetching/validation, source freshness tracking, scoring,
  diagnostics, packet import/parsing/validation, persistence, backend/API,
  Docker/FastAPI, deployment, or tags. JSON schema remains `3c.3`. Phase
  4A-A4 implementation/docs commit:
  `2b9370823a1840ccb5e0c8ad75e52957a6d10f37`. Phase 4A-A4 has been
  fast-forward merged into `main`; merge result: `69bd2b9..2b93708`. It has
  been pushed to `origin/main`; first push result:
  `69bd2b9..2b93708  main -> main`. After the first push, local `main` and
  `origin/main` both pointed to
  `2b9370823a1840ccb5e0c8ad75e52957a6d10f37` before this docs/status
  correction commit. No Phase 4A-A4 tag was created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4A-A5 completed on 2026-07-04 in branch
  `codex/phase-4a-a5-source-compliance-casebook`: docs-only source compliance
  casebook / source-family feasibility template refinement. It adds
  `docs/source_compliance_casebook.md` and light documentation
  references/status wording to distill reusable source-family decision patterns,
  a compact source compliance casebook, and a copyable future feasibility
  template. It changes no runtime behavior, Python source, tests,
  runtime/upload templates, example packs, screenshots, CLI, Streamlit,
  report output, JSON export shape, JSON/schema behavior, provider behavior,
  analyzer rules, source connector behavior, crawler/scraper behavior, SteamDB
  support, third-party source support, Steam API integration, SteamKit support,
  URL fetching/validation, source freshness tracking, scoring, diagnostics,
  packet import/parsing/validation, persistence, backend/API, Docker/FastAPI,
  deployment, or tags. JSON schema remains `3c.3`. Phase 4A-A5
  implementation/docs commit: `537b0734f8ac8a68f984b45355c112601f519cba`. Phase 4A-A5 has been
  fast-forward merged into `main` from:
  `5b4a1facd08c9902dd7bd20d72b49234be25ef95`
  to:
  `537b0734f8ac8a68f984b45355c112601f519cba`
  and pushed to `origin/main`; first push result:
  `5b4a1fa..537b073 main -> main`. Latest `main` before this post-push
  docs/status correction: `537b0734f8ac8a68f984b45355c112601f519cba`. No Phase 4A-A5 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4A-A6 completed on 2026-07-05 in branch
  `codex/phase-4a-a6-official-api-steamkit` as a docs-only official Steam API /
  SteamKit source-family feasibility planning slice. It adds
  `docs/source_family_steam_official_api_steamkit_feasibility.md` and light
  documentation references/status wording to compare official Steam API
  candidates with SteamKit-style SDK/network-interoperability candidates under
  existing evidence, compliance, connector, human-review, schema/export, and
  testing boundaries. It changes no runtime behavior, Python source, tests,
  runtime/upload templates, example packs, screenshots, CLI, Streamlit, report
  output, JSON export shape, JSON/schema behavior, provider behavior, analyzer
  rules, source connector behavior, crawler/scraper behavior, official Steam API
  support, SteamKit support, API key handling, SDK dependencies, network
  behavior, URL fetching/validation, source freshness tracking, scoring,
  diagnostics, packet import/parsing/validation, persistence, backend/API,
  Docker/FastAPI, deployment, or tags. JSON schema remains `3c.3`. Phase 4A-A6
  implementation/docs commit:
  `304e33092282ad504b7f06721a0718a88ca6c71f`. Phase 4A-A6 was
  fast-forward merged into `main` with `git merge --ff-only`; merge result:
  `Updating b2b00de..304e330` / `Fast-forward`. First push result:
  `b2b00de..304e330 main -> main`. After the first push, local `main`,
  local `origin/main`, and remote `origin/main` all pointed to
  `304e33092282ad504b7f06721a0718a88ca6c71f`. No Phase 4A-A6 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-A0 completed on 2026-07-05 in branch
  `codex/phase-4b-a0-productionization-architecture-boundary` as a docs-only
  productionization architecture boundary planning slice. It adds
  `docs/productionization_architecture_boundary.md` and light documentation
  references/status wording to define future-only productionization layers,
  conceptual persistence, conceptual backend/API boundaries, source
  connector/crawler entry after compliance and separate approval, separation of
  secrets/private data/raw source material/review states/normalized evidence,
  future sequencing, and schema/export/testing/documentation gates. It changes
  no runtime behavior, Python source, tests, runtime/upload templates, example
  packs, screenshots, CLI, Streamlit, report output, JSON export shape,
  JSON/schema behavior, provider behavior, analyzer rules, persistence,
  backend/API, Docker/FastAPI, deployment, source connectors, crawlers, URL
  fetching/validation, source freshness tracking, scoring, diagnostics, packet
  import/parsing/validation, background jobs, auth, or tags. JSON schema
  remains `3c.3`. Phase 4B-A0 implementation/docs commit:
  `38bd8acc2933c7bcbff5fb953a66d549123970a8`. Phase 4B-A0 has been fast-forward merged
  into `main`; merge result: `Updating 9b8bbb2..38bd8ac` / `Fast-forward`.
  It has been pushed to `origin/main`; first push result: `9b8bbb2..38bd8ac main -> main`. At
  the time of this post-push status update, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `38bd8acc2933c7bcbff5fb953a66d549123970a8` before the docs/status correction commit. No
  Phase 4B-A0 tag has been created, moved, deleted, recreated, or pushed;
  `v0.5-portfolio-demo` was not moved and still
  peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-A1 completed on 2026-07-05 in branch
  `codex/phase-4b-a1-runtime-boundary-contract-tests` as a test-only runtime
  boundary contract hardening slice after Phase 4B-A0. It adds
  `tests/integration/test_runtime_boundary_contract.py` with offline regression
  checks for Hades and Trails example-pack runtime boundaries, JSON `3c.3`
  export fields, resolved evidence-audit citations, source-register metadata
  grouping, custom source metadata as metadata only, legacy custom CSV/TXT
  compatibility, Markdown boundary language, secret/private-path guards,
  future-only capability field guards, and CLI example-pack smoke checks. It
  changes no runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON export shape, JSON/schema behavior, provider behavior, analyzer rules,
  connector/crawler behavior, persistence, backend/API, Docker/FastAPI,
  deployment, scoring, diagnostics, URL fetching/validation, source freshness
  tracking, packet import/parsing/validation, or tags. JSON schema remains
  `3c.3`; mock remains the default. Verification passed with
  `python -m pytest tests/integration/test_runtime_boundary_contract.py`
  reporting 6 passed tests, `python -m pytest
  tests/integration/test_report_export_contract.py tests/integration/test_cli.py`
  reporting 15 passed tests after rerunning outside the Windows temp-directory
  sandbox permission issue, `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest`
  reporting 100 passed tests after rerunning outside the Windows temp-directory
  sandbox permission issue, and `git diff --check`. Phase 4B-A1 implementation
  commit: `22bb79649d8eaf6d309549ec6578f31e83c6fd8d`. Phase 4B-A1 has been
  fast-forward merged into `main`; merge result: `Updating edfbd04..22bb796` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `edfbd04..22bb796 main -> main`. At the time of this post-push status update,
  local `main`, local `origin/main`, and remote `origin/main` all pointed to
  `22bb79649d8eaf6d309549ec6578f31e83c6fd8d` before the docs/status correction
  commit. No Phase 4B-A1 tag has been created, moved, deleted, recreated, or
  pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-A2 completed on 2026-07-05 in branch
  `codex/phase-4b-a2-local-persistence-planning` as a docs-only local
  single-user project persistence planning slice after Phase 4B-A0 and Phase
  4B-A1. It adds `docs/local_project_persistence_planning.md` and light
  documentation references/status wording to define future-only local project
  metadata, user-supplied context, manually supplied input references,
  normalized evidence snapshots, generated Markdown/JSON export snapshots, run
  history, safe `analysis_trace`, human review states and exclusion states as
  future concepts only, raw source material / candidate excerpt retention
  boundaries, privacy/deletion/local-path/secret-handling boundaries,
  schema/export impact gates, future testing readiness, documentation impact,
  approval decision language, and explicit non-goals. It changes no runtime
  behavior, Python source, tests, CLI, Streamlit, report output, JSON export
  shape, JSON/schema behavior, provider behavior, analyzer rules, persistence
  implementation, storage layers, project repository implementation, filesystem
  JSON persistence, SQLite, project save/load behavior, backend/API,
  Docker/FastAPI, deployment, source connectors, crawlers, URL
  fetching/validation, source freshness tracking, scoring, diagnostics, packet
  import/parsing/validation, provider expansion, runtime/upload templates,
  screenshots, example packs, or tags. JSON schema remains `3c.3`; mock remains
  the default. Phase 4B-A2 implementation/docs commit:
  `587566418096e01ad110fd462bb2d48b2c66a972`. Phase 4B-A2 has been
  fast-forward merged into `main`; merge result:
  `Updating 86c4125..5875664` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `86c4125..5875664 main -> main`.
  After the first push, local `main`, local `origin/main`, and remote
  `origin/main` all pointed to `587566418096e01ad110fd462bb2d48b2c66a972`
  before this docs/status correction commit. No Phase 4B-A2 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`. Phase
  4B-A2 does not approve a runtime persistence implementation or any other
  runtime implementation slice.

- Phase 4B-A3 completed on 2026-07-05 in branch
  `codex/phase-4b-a3-local-persistence-readiness` as a docs-only local
  persistence implementation readiness / storage design checklist planning
  slice after Phase 4B-A2. It adds
  `docs/local_persistence_implementation_readiness_checklist.md` and light
  documentation references/status wording to define future-only storage design
  readiness questions, storage root and path policy, retained object review,
  input reference versus copied input policy, run history and export snapshot
  review, review-state and exclusion-state gates, deletion behavior,
  schema/export impact checks, future testing readiness, documentation
  readiness, approval decision outcomes, and explicit non-goals. It changes no
  runtime behavior, Python source, tests, CLI, Streamlit, report output, JSON
  export shape, JSON/schema behavior, provider behavior, analyzer rules,
  persistence implementation, storage layers, project repository implementation,
  filesystem JSON persistence, SQLite, project save/load behavior, backend/API,
  Docker/FastAPI, deployment, source connectors, crawlers, URL
  fetching/validation, source freshness tracking, scoring, diagnostics, packet
  import/parsing/validation, provider expansion, runtime/upload templates,
  screenshots, example packs, or tags. JSON schema remains `3c.3`; mock remains
  the default. Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest`
  reporting 100 passed tests, and `git diff --check`. Phase 4B-A3
  implementation/docs commit: `b3b15ce5c87e031a35ea55553a92b6b399b0407f`.
  Phase 4B-A3 has been fast-forward merged into `main`; merge result:
  `Updating 2134179..b3b15ce` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `2134179..b3b15ce main -> main`.
  After the first push, local `main`, local `origin/main`, and remote
  `origin/main` all pointed to `b3b15ce5c87e031a35ea55553a92b6b399b0407f`
  before this docs/status correction commit. No Phase 4B-A3 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`. Phase
  4B-A3 does not approve a runtime persistence implementation or any other
  runtime implementation slice.

- Phase 4B-A4 completed on 2026-07-05 as a docs-only local persistence storage
  design decision / implementation-scope proposal after Phase 4B-A3. It adds
  `docs/local_persistence_storage_design_decision.md` and light documentation
  references/status wording to recommend local single-user filesystem JSON with
  input references only as the safest first future implementation candidate,
  define storage root and path policy, conceptual storage-internal records,
  retained objects v1, input reference versus copied input policy, run history
  and export snapshots, deletion behavior, failure/recovery/migration policy,
  schema/export impact, testing readiness, documentation readiness, approval
  outcome, and explicit non-goals. It changes no runtime behavior, Python
  source, tests, CLI, Streamlit, report output, JSON export shape, JSON/schema
  behavior, provider behavior, analyzer rules, persistence implementation,
  storage layers, project repository implementation, filesystem JSON code,
  SQLite, project save/load behavior, backend/API, Docker/FastAPI, deployment,
  source connectors, crawlers, URL fetching/validation, source freshness
  tracking, scoring, diagnostics, packet import/parsing/validation, provider
  expansion, runtime/upload templates, screenshots, example packs, or tags.
  JSON schema remains `3c.3`; mock remains the default. Verification passed
  with `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 100 passed tests after
  rerunning outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 4B-A4 implementation/docs commit: `748691e9b0a98f0818be7a8a7ec81eb820bf523a`.
  Phase 4B-A4 has been fast-forward merged into `main`; merge result:
  `Updating d6c5a4a..748691e` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `d6c5a4a..748691e main -> main`. Phase
  4B-A4 post-push docs/status correction commit and latest main at completion:
  `662053d3017ff28ed36522054e008e71837e8c9c`. After the second push, final local `main`, local
  `origin/main`, and remote `origin/main` all pointed to `662053d3017ff28ed36522054e008e71837e8c9c`. No
  Phase 4B-A4 tag has been created, moved, deleted, recreated, or pushed;
  `v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.
  Phase 4B-A4 does not approve a runtime persistence implementation or any
  other runtime implementation slice.

- Phase 4B-B1 completed on 2026-07-05 in branch
  `codex/phase-4b-b1-local-json-storage` as the explicitly approved minimal
  reference-only filesystem JSON storage foundation. It adds
  `src/game_market_intel/storage/` with storage-internal manifest/run version
  `1`, explicit local storage root handling, project manifest create/read/delete,
  run add/read/delete, deterministic JSON formatting, atomic writes inside the
  approved root, future-version rejection, malformed-record rejection, and
  path-safe typed storage errors. It also adds
  `tests/unit/test_local_json_storage.py` for offline storage coverage and public
  JSON export boundary checks. Phase 4B-B1 keeps public JSON schema `3c.3`, mock
  default provider behavior, Markdown report output, Streamlit behavior, CLI
  behavior, analyzers, providers, example packs, source connectors, crawlers,
  backend/API behavior, deployment, copied raw inputs, and tags unchanged.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, targeted
  `python -m pytest tests/unit/test_local_json_storage.py` reporting 12 passed
  tests, full `python -m pytest` reporting 112 passed tests after rerunning
  pytest outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 4B-B1 implementation commit:
  `1a3fc3345d8410b0d9f7200debdf4f8df2e55149`. Phase 4B-B1 has been
  fast-forward merged into `main`; merge result: `Updating d9cd3e7..1a3fc33` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `d9cd3e7..1a3fc33 main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `1a3fc3345d8410b0d9f7200debdf4f8df2e55149` before this docs/status correction
  commit. No Phase 4B-B1 tag has been created, moved, deleted, recreated, or
  pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-B2 completed on 2026-07-05 in branch
  `codex/phase-4b-b2-project-service-boundary` as the explicitly approved
  internal project persistence service boundary over Phase 4B-B1 storage. It
  adds `src/game_market_intel/services/projects.py` with typed internal request
  objects and a thin `ProjectPersistenceService` facade for project manifest
  create/read/list/delete and storage-internal run add/read/list/delete. It also
  adds `tests/unit/test_project_service.py` for offline boundary and leakage
  coverage. Phase 4B-B2 keeps public JSON schema `3c.3`, mock-default provider
  behavior, Markdown report output, Streamlit behavior, CLI behavior, analyzer
  rules, providers, example packs, source connectors, crawlers, backend/API
  behavior, deployment, copied raw inputs, generated export snapshots, project
  save/load UX, and tags unchanged. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, targeted
  `python -m pytest tests/unit/test_project_service.py` reporting 10 passed
  tests, targeted `python -m pytest tests/unit/test_local_json_storage.py`
  reporting 12 passed tests, full `python -m pytest` reporting 122 passed tests
  after rerunning pytest outside the Windows temp-directory sandbox permission
  issue, and `git diff --check`. Phase 4B-B2 implementation commit:
  `1b78dc81381f21cd2b4052e3c81a93a96d69a1e4`. Phase 4B-B2 has been
  fast-forward merged into `main`; merge result: `Updating 54efd3a..1b78dc8` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `54efd3a..1b78dc8 main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `1b78dc81381f21cd2b4052e3c81a93a96d69a1e4` before this docs/status correction
  commit. Current JSON schema remains `3c.3`; mock remains the default. No
  Streamlit behavior, CLI behavior, report output, public JSON export
  shape/schema, provider behavior, analyzer rules, source connector/crawler
  behavior, backend/API behavior, deployment, copied raw inputs, generated export
  snapshots, or project save/load UX changed. No Phase 4B-B2 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-C0 completed on 2026-07-05 in branch
  `codex/phase-4b-c0-local-persistence-ux-contract` as a docs-only local
  project persistence UX contract planning slice after Phase 4B-B1 internal
  storage and Phase 4B-B2 internal service facade work. It adds
  `docs/local_project_persistence_ux_contract.md` and planning/status
  references that define possible future Streamlit and CLI persistence UX
  candidates, project/run lifecycle boundaries, reference-only input retention,
  missing-input-reference handling, path-safe errors, schema/export boundaries,
  future runtime test readiness, documentation impact, approval decision
  language, and explicit non-goals. It changes no Python source, tests,
  Streamlit behavior, CLI behavior, project save/load UX, CLI `projects`
  commands, durable user-facing run history, generated export snapshots, copied
  raw inputs, backend/API behavior, source connector/crawler behavior,
  deployment, Markdown report output, public JSON export shape/schema, provider
  behavior, analyzer rules, example packs, screenshots, or tags. Current JSON
  schema remains `3c.3`; mock remains the default. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, full `python -m pytest` reporting 122 passed tests
  after rerunning outside the Windows temp-directory sandbox permission issue,
  and `git diff --check`. Phase 4B-C0 implementation/docs commit:
  `029d184eb7cba6b583302af70f2f9c52b74aac92`. Phase 4B-C0 has been
  fast-forward merged into `main`; merge result: `Updating 1055713..029d184` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `1055713..029d184 main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `029d184eb7cba6b583302af70f2f9c52b74aac92` before this docs/status
  correction commit. No Phase 4B-C0 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-C1 completed on 2026-07-05 in branch
  `codex/phase-4b-c1-local-persistence-boundary-tests` as a test-only local
  project persistence boundary hardening slice after Phase 4B-B1 internal
  storage, Phase 4B-B2 internal service facade, and Phase 4B-C0 docs-only UX
  contract planning. It adds
  `tests/integration/test_local_persistence_boundary_contract.py` with offline
  regression coverage proving that internal storage/service records remain
  isolated from existing Hades and Trails public Markdown/JSON outputs, existing
  CLI example-pack behavior still works, no CLI `projects` command succeeds as
  a supported user-facing command, internal project manifest/run CRUD still
  works through the service facade, reference-only input metadata does not copy
  raw input bytes, path-safe storage validation errors do not leak private
  paths, and Streamlit/CLI delivery layers do not wire the internal persistence
  service. Phase 4B-C1 changes no runtime source files, Streamlit behavior, CLI
  behavior, project save/load UX, CLI `projects` commands, durable user-facing
  run history, generated export snapshots, copied raw inputs, backend/API
  behavior, source connector/crawler behavior, deployment, Markdown report
  output, public JSON export shape/schema, provider behavior, analyzer rules,
  example packs, screenshots, or tags. Current JSON schema remains `3c.3`; mock
  remains the default. Verification passed with targeted
  `python -m pytest tests/integration/test_local_persistence_boundary_contract.py`
  reporting 8 passed tests, targeted `python -m pytest
  tests/unit/test_local_json_storage.py tests/unit/test_project_service.py`
  reporting 22 passed tests, targeted `python -m pytest
  tests/integration/test_runtime_boundary_contract.py
  tests/integration/test_report_export_contract.py tests/integration/test_cli.py`
  reporting 21 passed tests, `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, full `python -m pytest`
  reporting 130 passed tests after rerunning outside the Windows temp-directory
  sandbox permission issue, and `git diff --check`. Phase 4B-C1 implementation
  commit: `55d04e541acaba1fd2011b98f444d40e00743a13`. Phase 4B-C1 has been
  fast-forward merged into `main`; merge result: `Updating fe4e54f..55d04e5` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `fe4e54f..55d04e5 main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `55d04e541acaba1fd2011b98f444d40e00743a13` before this docs/status
  correction commit. No Phase 4B-C1 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`. Phase 4B-C1 does not approve
  Streamlit/CLI project persistence or any other runtime implementation slice.

- Phase 4B-C2 completed on 2026-07-06 in branch
  `codex/phase-4b-c2-cli-local-persistence-ux` as the explicitly approved
  CLI-first opt-in local project persistence UX over the Phase 4B-B1/B2
  foundation. It adds `custom --save-project --project-storage-root <path>`
  for completed custom CLI runs, plus `projects list`, `projects show`, and
  `projects delete`, all requiring explicit `--project-storage-root`. It stores
  display-safe project metadata, user-supplied context, reference-only input
  metadata, and safe run metadata through `ProjectPersistenceService`; it does
  not copy raw input bytes, retain generated Markdown/JSON snapshots, alter
  public Markdown or JSON exports, change schema `3c.3`, add Streamlit
  persistence, add load/rerun behavior, add backend/API behavior, add source
  connectors/crawlers, change providers/analyzers, or change tags.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`,
  `python -m pytest --basetemp C:\tmp\gmi-pytest-c2-followthrough` reporting
  134 passed tests, and `git diff --check`. Phase 4B-C2 implementation commit:
  `049cf7730dfdfd608876c8b71e910a67faf8385c`. Phase 4B-C2 has been
  fast-forward merged into `main`; merge result:
  `Updating 57dbaeb..049cf77` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `57dbaeb..049cf77 main -> main`. After the
  first push, local `main`, local `origin/main`, and remote `origin/main` all
  pointed to `049cf7730dfdfd608876c8b71e910a67faf8385c` before this docs/status
  correction commit. No Phase 4B-C2 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-C3 completed on 2026-07-06 in branch
  `codex/phase-4b-c3-cli-persistence-contract-hardening` as a test-only
  post-C2 CLI persistence contract hardening slice. It adds
  `tests/integration/test_cli_local_persistence_contract.py` with offline
  coverage for `custom --save-project --project-storage-root <path>`,
  `projects list`, `projects show`, `projects delete`, explicit opt-in and
  explicit-root failure behavior, public Markdown/JSON export isolation,
  reference-only storage records, private-path leakage checks, and non-goal
  guards. Phase 4B-C3 changes no runtime behavior, CLI behavior, Streamlit
  behavior, Markdown report output, public JSON export shape/schema, provider
  behavior, analyzer rules, source connector/crawler behavior, backend/API
  behavior, deployment behavior, or tags. Current JSON schema remains `3c.3`;
  mock remains the default. Verification passed with targeted C3 pytest reporting
  5 passed
  tests, `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, full
  `python -m pytest --basetemp pytest-cache-files-c3` reporting 139 passed
  tests, and `git diff --check`. Phase 4B-C3 implementation commit:
  `12febf742f480098d78078c863a5566c07f16c17`. Phase 4B-C3 has been
  fast-forward merged into `main`; merge result:
  `Updating ad03a4a..12febf7` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `ad03a4a..12febf7 main -> main`. After the
  first push, local `main`, local `origin/main`, and remote `origin/main` all
  pointed to `12febf742f480098d78078c863a5566c07f16c17` before this docs/status
  correction commit. No Phase 4B-C3 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-D0 completed on 2026-07-06 in branch
  `codex/phase-4b-d0-post-c3-decision-checkpoint` as a docs-only
  post-C3 persistence/productization decision checkpoint. It adds
  `docs/post_c3_persistence_productization_decision.md` and light
  documentation references/status wording to record that C2/C3 put CLI
  persistence into a safe bounded checkpoint state, compare candidate next
  directions, recommend not proceeding directly to runtime implementation,
  and preserve the approval gate. It changes no runtime behavior, Python
  source, tests, CLI behavior, Streamlit behavior, Markdown report output,
  public JSON export shape/schema, provider behavior, analyzer rules, source
  connector/crawler behavior, backend/API behavior, deployment behavior, or
  tags. Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, full
  `python -m pytest --basetemp pytest-cache-files-d0` reporting 139 passed
  after rerunning outside the Windows temp-directory sandbox permission issue,
  `git diff --check`, and `git diff -- README.md AGENTS.md
  PROJECT_HANDOFF.md docs/`. Phase 4B-D0 implementation/docs commit:
  `ac0407380c116f529c4c622cf07dcf2470e0b2ec`. Phase 4B-D0 has been
  fast-forward merged into `main`; merge result: `Updating f8768c8..ac04073` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `f8768c8..ac04073 main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `ac0407380c116f529c4c622cf07dcf2470e0b2ec` before this docs/status
  correction commit. Current JSON schema remains `3c.3`; mock remains the
  default. No Phase 4B-D0 tag has been created, moved, deleted, recreated, or
  pushed; `v0.5-portfolio-demo` was not moved.

- Phase 4B-D1 completed on 2026-07-07 in branch
  `codex/phase-4b-d1-sources-budget-policy` as a docs-only documentation
  consolidation and ChatGPT Project Sources budget policy slice. It adds
  `docs/source_intake_planning_index.md` as a compact source-intake planning
  index, adds durable Project Sources budget policy to `AGENTS.md` and
  `PROJECT_HANDOFF.md`, and adds light cross-links or relationship notes in
  `README.md`, `docs/architecture.md`, `docs/demo_walkthrough.md`,
  `docs/phase3_acceptance_framework.md`, and
  `docs/post_c3_persistence_productization_decision.md`. It preserves all
  detailed source-family docs as authoritative deep-dive references and changes
  no runtime behavior, Python source, tests, CLI behavior, Streamlit behavior,
  Markdown report output, public JSON export shape/schema, provider behavior,
  analyzer rules, storage behavior, source connector/crawler behavior,
  backend/API behavior, deployment behavior, or tags. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest --basetemp pytest-cache-files-d1`
  reporting 139 passed after rerunning outside the Windows temp-directory
  sandbox permission issue, `git diff --check`, `git diff --stat`, and
  `git diff -- README.md AGENTS.md PROJECT_HANDOFF.md docs/`. Phase 4B-D1
  implementation/docs commit: `67d52be1d90327f9502bb033bfe06607fddf231e`.
  Phase 4B-D1 has been fast-forward merged into `main`; merge result:
  `Updating ababae4..67d52be` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `ababae4..67d52be main -> main`.
  Phase 4B-D1 post-push docs/status correction commit and latest verified
  pre-D2 main: `cf188a371a483a09c432a232da998f2711185f4d`. Before the D2
  follow-through, local `main`, local `origin/main`, and remote `origin/main`
  all pointed to `cf188a371a483a09c432a232da998f2711185f4d`. Current JSON schema
  remains `3c.3`; mock remains the default. No Phase 4B-D1 tag has been created,
  moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not moved.

- Phase 4B-D2 completed on 2026-07-07 as docs-only CLI persistence
  reviewer polish after D1. It refines reviewer-facing guidance in `README.md`
  and `docs/demo_walkthrough.md` for the existing C2/C3 `custom
  --save-project --project-storage-root <path>` plus `projects
  list/show/delete` path, records the D0 Option C decision note in
  `docs/post_c3_persistence_productization_decision.md`, and updates D2 status
  wording in `AGENTS.md` and `PROJECT_HANDOFF.md`. It changes no Python source,
  tests, runtime behavior, CLI behavior, Streamlit behavior, Markdown report
  output, public JSON export shape/schema, provider behavior, analyzer rules,
  storage behavior, source connector/crawler behavior, backend/API behavior,
  deployment behavior, copied raw input retention, generated snapshot retention,
  load/rerun behavior, Streamlit persistence, full project management, or tags.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `git diff --check`,
  `git diff --stat`, and `git diff -- README.md AGENTS.md PROJECT_HANDOFF.md
  docs/`. The first sandboxed `python -m pytest --basetemp
  pytest-cache-files-d2-followthrough` run hit the known Windows temp-directory
  permission issue during cleanup; the successful rerun used `python -m pytest
  --basetemp C:\tmp\gmi-pytest-d2-followthrough` and reported 139 passed tests.
  Phase 4B-D2 implementation/docs commit:
  `391107923592809279f65258a969218140378f37`. Phase 4B-D2 has been
  fast-forward merged into `main`; merge result: `Updating cf188a3..3911079` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `cf188a3..3911079 main -> main`. Phase 4B-D2 post-push docs/status
  correction commit and latest main:
  `56bbd729c7a98fbc182961c8e9b0904ad47d85f4`. Second push result:
  `3911079..56bbd72 main -> main`. After the second push, final local `main`,
  local `origin/main`, and remote `origin/main` all pointed to
  `56bbd729c7a98fbc182961c8e9b0904ad47d85f4`. Current JSON schema remains
  `3c.3`; mock remains the default. No Phase 4B-D2
  tag has been created, moved, deleted, recreated, or pushed;
  `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- After Phase 4B-D2, a final D2 status and Sources reminder policy correction
  was pushed to `origin/main` at
  `6e9cfc242b84dd677d7479951f1d0d5c35a35cf9` with commit title
  `Record D2 final status and Sources reminder policy`. Before the Phase 4B-D3
  branch started, `git fetch origin` and `git rev-parse origin/main` verified
  that fetched `origin/main` matched
  `6e9cfc242b84dd677d7479951f1d0d5c35a35cf9`; `git log --oneline -5 origin/main`
  showed that commit as the latest remote commit; `git tag -l`
  listed the existing tags only; and `git rev-list -n 1 v0.5-portfolio-demo`
  confirmed the portfolio tag still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4B-D3 completed on 2026-07-07 in branch
  `codex/phase-4b-d3-stop-consolidate-docs` as docs-only reviewer baseline
  consolidation after the verified D2 final status baseline. It consolidates
  README, reviewer walkthrough, architecture, positioning, source-intake index,
  post-C3 persistence/productization checkpoint, and authority-doc guidance. It
  changes no Python source, tests, runtime behavior, CLI behavior, Streamlit
  behavior, Markdown report output, public JSON export shape/schema, provider
  behavior, analyzer rules, storage behavior, source connector/crawler behavior,
  backend/API behavior, deployment behavior, copied raw input retention,
  generated snapshot retention, load/rerun behavior, Streamlit persistence, full
  project management, or tags. Verification passed with `python -m ruff format
  --check .`, `python -m ruff check .`, `python -m mypy src`, and escalated
  `python -m pytest --basetemp C:\tmp\gmi-pytest-d3-consolidation` reporting
  139 passed tests after the sandboxed pytest attempts hit the known Windows
  `C:\tmp` basetemp permission issue. Phase 4B-D3 implementation/docs commit:
  `0709f592d4986b5590c9c2a1297fa3dca3fd05da`. Phase 4B-D3 has been
  fast-forward merged into `main`; merge result: `Updating 6e9cfc2..0709f59` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `6e9cfc2..0709f59 main -> main`. Phase 4B-D3 post-push status correction
  commit and final D3 follow-through pushed state before this status-authority
  sync: `92b87a315bd22ed47386147ca160f1e85db6830e` (`Record Phase 4B-D3 push
  status`). Second push result: `0709f59..92b87a3 main -> main`. After the D3
  follow-through, final local `main`, local `origin/main`, and remote
  `origin/main` all pointed to `92b87a315bd22ed47386147ca160f1e85db6830e`.
  Current JSON schema remains `3c.3`; mock remains the default. No runtime
  behavior, Python source, tests, public JSON export shape/schema, provider
  behavior, or analyzer rules changed. No runtime implementation slice is
  approved after D3. No Phase 4B-D3 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-A0 completed on 2026-07-07 in branch
  `codex/phase-4c-a0-steam-store-preapproval` as docs-only Steam/store source
  connector pre-approval planning after the Phase 4B-D3 status-authority sync
  baseline `3df8d7591fc3406f285f4b866ad5550333d2fee6`. It adds
  `docs/source_connector_preapproval_steam_store.md`, links it from
  `docs/source_intake_planning_index.md`, and records public Steam / store app
  pages as the selected first source family for Productization-first source
  connector pre-approval planning. Phase 4C-A0 implementation/docs commit:
  `fc7279acf6de55552c81454de88e44390db81183`. Phase 4C-A0 has been
  fast-forward merged into `main`; merge result: `Updating 3df8d75..fc7279a` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `3df8d75..fc7279a main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `fc7279acf6de55552c81454de88e44390db81183` before this docs/status
  correction commit. It changes no Python source, tests, data, runtime behavior,
  CLI behavior, Streamlit behavior, Markdown report output, public JSON export
  shape/schema, provider behavior, analyzer rules, storage behavior, source
  connector/crawler behavior, URL fetching/validation, source freshness
  tracking, source scoring, backend/API behavior, deployment behavior, copied
  raw input retention, generated snapshot retention, API key handling, SDK
  dependencies, or tags. Current JSON schema remains `3c.3`; mock remains the
  default. No source connector has been approved or implemented. No Phase 4C-A0
  tag has been created, moved, deleted, recreated, or pushed; no exact tag name
  was supplied for this session. `v0.5-portfolio-demo` was not moved and still
  peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-A1 completed on 2026-07-07 in branch
  `codex/phase-4c-a1-web-followthrough-policy` as a docs-only governance /
  workflow clarification for future ChatGPT web Git follow-through prompts. It
  adds the web conversation Git follow-through prompt policy to `AGENTS.md` and
  a companion note to `PROJECT_HANDOFF.md`, clarifying that future prompts
  should explicitly name the two-push follow-through / post-push status
  correction sequence when the user wants Codex to complete local edits with
  Git actions. Phase 4C-A1 implementation/docs commit:
  `fa9c79cf01a227ff67bc96fc94a6785800c702f2`. Phase 4C-A1 has been
  fast-forward merged into `main`; merge result:
  `Updating a67c958..fa9c79c` / `Fast-forward`. It has been
  pushed to `origin/main`; first push result:
  `a67c958..fa9c79c main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `fa9c79cf01a227ff67bc96fc94a6785800c702f2` before this docs/status
  correction commit. It changes no Python source, tests, data, runtime
  behavior, CLI behavior, Streamlit behavior, Markdown report output, public
  JSON export shape/schema, provider behavior, analyzer rules, source
  connector/crawler behavior, URL
  fetching/validation, source freshness tracking, source scoring, backend/API
  behavior, deployment behavior, API key handling, SDK dependencies, or tags.
  Current JSON schema remains `3c.3`; mock remains the default. No source
  connector has been approved or implemented. No Phase 4C-A1 tag has been
  created, moved, deleted, recreated, or pushed; no exact tag name was supplied
  for this session. `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-A2 completed on 2026-07-07 in branch
  `codex/phase-4c-a2-scope-runtime-gate-audit` as a docs-only
  scope-boundary / runtime-gate audit after Phase 4C-A0 and Phase 4C-A1. It
  records that Steam/store planning is paused at the source connector
  pre-approval level, keeps Phase 4C-A0's public Steam / store app pages path
  intact as the selected first source family for pre-approval planning, and
  identifies likely future docs-only directions as backend/API boundary planning
  or demo / reviewer / portfolio polish. Backend/API planning remains separate
  from FastAPI, Docker, auth, deployment, source connector implementation,
  Streamlit persistence, CLI load/rerun, schema changes, and runtime
  implementation. Demo / reviewer / portfolio polish must not claim
  capabilities that are not implemented. Phase 4C-A2 changed only
  `AGENTS.md`, `PROJECT_HANDOFF.md`, `docs/source_intake_planning_index.md`,
  `docs/source_connector_preapproval_steam_store.md`, and
  `docs/post_c3_persistence_productization_decision.md`. `README.md`,
  `docs/architecture.md`, `docs/demo_walkthrough.md`, and
  `docs/project-positioning.md` were reviewed and did not need changes because
  no Steam/source connector/backend/API runtime overclaim was found. Verification
  passed with `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, escalated `python -m pytest --basetemp C:\tmp\gmi-pytest-4c-a2-followthrough` reporting 139 passed tests after the
  normal `python -m pytest` run hit the known Windows temp-directory permission
  issue, `git diff --check`, `git diff --stat`, and `git diff -- AGENTS.md
  PROJECT_HANDOFF.md README.md docs/`. Phase 4C-A2 implementation/docs commit:
  `261baa4266d4cafd22c5da10b6f061458f31a45a`. Phase 4C-A2 has been
  fast-forward merged into `main`; merge result: `Updating 7cc0912..261baa4` /
  `Fast-forward`. It has been pushed to `origin/main`; first push result:
  `7cc0912..261baa4 main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `261baa4266d4cafd22c5da10b6f061458f31a45a` before this docs/status correction
  commit. It changes no Python source, tests, data, runtime behavior, CLI
  behavior, Streamlit behavior, Markdown report output, public JSON export
  shape/schema, provider behavior, analyzer rules, storage behavior, source
  connector/crawler behavior, URL fetching/validation, source freshness
  tracking, source scoring, backend/API behavior, deployment behavior, copied
  raw input retention, generated snapshot retention, API key handling, SDK
  dependencies, or tags. Current JSON schema remains `3c.3`; mock remains the
  default. No source connector has been approved or implemented. No runtime
  implementation slice is approved after Phase 4C-A2 unless explicitly approved
  later. No Phase 4C-A2 tag has been created, moved, deleted, recreated, or
  pushed; no exact tag name was supplied for this session. `v0.5-portfolio-demo`
  was not moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-A3 completed on 2026-07-07 in branch
  `codex/phase-4c-a3-backend-api-boundary` as docs-only backend/API boundary
  planning. It adds `docs/backend_api_boundary_planning.md` and light
  references/status wording in `AGENTS.md`, `PROJECT_HANDOFF.md`, `README.md`,
  `docs/architecture.md`,
  `docs/post_c3_persistence_productization_decision.md`, and
  `docs/source_intake_planning_index.md`. It records that a future backend/API,
  if separately approved later, should wrap existing shared service concepts
  instead of creating a second analysis path. It preserves citation validation,
  mock-default behavior, Markdown/JSON schema `3c.3`, `analysis_trace`,
  `executive_snapshot`, `evidence_audit`, `source_register`, and the current
  offline/runtime boundaries. It changes no Python source, tests, dependencies,
  runtime behavior, CLI behavior, Streamlit behavior, Markdown report output,
  public JSON export shape/schema, provider behavior, analyzer rules, source
  connector/crawler behavior, URL fetching/validation, source freshness
  tracking, source scoring, backend/API runtime behavior, deployment behavior,
  copied raw input retention, generated snapshot retention, API key handling,
  SDK dependencies, or tags. Phase 4C-A3 implementation/docs commit:
  `b0b5bcdd6a982244a416d76e2493d850ff385a53`.
  Phase 4C-A3 has been fast-forward merged into `main`; merge result:
  `Updating 906644b..b0b5bcd` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `906644b..b0b5bcd main -> main`. After the
  first push, local `main`, local `origin/main`, and remote `origin/main` all
  pointed to `b0b5bcdd6a982244a416d76e2493d850ff385a53` before this
  docs/status correction commit. Verification
  passed with `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest --basetemp
  C:\tmp\gmi-pytest-4c-a3-backend-api-boundary` reporting 139 passed tests,
  `git diff --check`, `git diff --stat`, and `git diff -- README.md AGENTS.md
  PROJECT_HANDOFF.md docs/`. `docs/sample_report.md`, `docs/demo_walkthrough.md`,
  `docs/project-positioning.md`, and
  `docs/productionization_architecture_boundary.md` were reviewed without
  changes. Current JSON schema remains `3c.3`; mock remains the default. No
  source connector has been approved or implemented. No backend/API runtime
  behavior was implemented. No runtime implementation slice is approved after
  Phase 4C-A3 unless explicitly approved later. No Phase 4C-A3 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-A4 completed on 2026-07-07 in branch
  `codex/phase-4c-a4-reviewer-demo-polish` as docs-only
  reviewer/demo/portfolio polish after Phase 4C-A3. It clarifies reviewer-facing
  README, demo walkthrough, architecture, interview positioning, and
  authority-doc framing. It changes no Python source, tests, dependencies,
  templates, assets, screenshots, sample report output, runtime behavior, CLI
  behavior, Streamlit behavior, Markdown report output, public JSON export
  shape/schema, provider behavior, analyzer behavior, source connector/crawler
  behavior, backend/API runtime behavior, deployment behavior, Streamlit
  persistence, CLI load/rerun, copied raw input retention, generated snapshot
  retention, or tag behavior. Verification passed with `python -m ruff format
  --check .`, `python -m ruff check .`, `python -m mypy src`, escalated
  `python -m pytest --basetemp C:\tmp\gmi-pytest-4c-a4-reviewer-demo-polish`
  reporting 139 passed tests after normal/sandboxed pytest attempts hit the
  known Windows temp-directory permission issue, `git diff --check`,
  `git diff --stat`, and `git diff -- README.md AGENTS.md PROJECT_HANDOFF.md
  docs/`. Phase 4C-A4 implementation/docs commit:
  `40e02b3abc2b9cab9bd9af734155b37031f360df`. Phase 4C-A4 has been
  fast-forward merged into `main`; merge result:
  `Updating 0f2323d..40e02b3` / `Fast-forward`. It has been pushed to
  `origin/main`; first push result: `0f2323d..40e02b3 main -> main`.
  Phase 4C-A4 post-push status correction commit and latest pushed main:
  `311434663f8d757ae1b2714105a40774bb44586c`. Second push result:
  `40e02b3..3114346 main -> main`. After the second push, final local
  `main`, local `origin/main`, and remote `origin/main` all pointed to
  `311434663f8d757ae1b2714105a40774bb44586c`. Current JSON schema remains
  `3c.3`; mock remains the default. No source connector has been approved or
  implemented. No backend/API runtime behavior was implemented. No runtime
  implementation slice is approved after Phase 4C-A4 unless explicitly approved
  later. No Phase 4C-A4 tag has been created, moved, deleted, recreated, or
  pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-B0 completed on 2026-07-08 in branch
  `codex/phase-4c-b0-source-intake-decision` as docs-only A4 authority sync
  and Source Intake / Evidence Review Layer productization decision checkpoint.
  It records the final Phase 4C-A4 authority state and selects Source Intake /
  Evidence Review Layer as the next productization direction after A4. It
  changes no runtime behavior, Python source, tests, dependencies, CLI
  behavior, Streamlit behavior, Markdown report output, public JSON export
  shape/schema, provider behavior, analyzer behavior, source connector/crawler
  behavior, backend/API behavior, deployment behavior, persistence behavior,
  generated snapshot retention, copied raw input retention, or tag behavior.
  Phase 4C-B0 implementation/docs commit:
  `b644b284d6bbabbf996bd4e86e1e9d4f1bb45cc4`. Phase 4C-B0 post-push status
  correction / latest main:
  `58be55c3f2df718cfed11c49aeebeac17e92937a`. Phase 4C-B0 has been
  fast-forward merged into `main`; merge result:
  `Updating 3114346..b644b28` / `Fast-forward`. First push result:
  `3114346..b644b28 main -> main`. Second push result:
  `b644b28..58be55c main -> main`. Final local `main`, local `origin/main`, and
  remote `origin/main` all pointed to
  `58be55c3f2df718cfed11c49aeebeac17e92937a`. Current JSON schema remains
  `3c.3`; mock remains the default. No source connector has been approved or
  implemented. No backend/API runtime behavior was implemented. B0 approves no
  runtime implementation slice unless explicitly approved later. No Phase 4C-B0
  tag has been created, moved, deleted, recreated, or pushed;
  `v0.5-portfolio-demo` was not moved and still
  peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-B1 completed on 2026-07-08 in branch
  `codex/phase-4c-b1-source-candidate-lifecycle` as docs-only Source Candidate
  Lifecycle / Evidence Review Planning. It adds
  `docs/source_candidate_lifecycle_evidence_review_planning.md` and clarifies
  that source candidates are not accepted evidence; accepted evidence still
  means normalized current-pipeline `cmp-*` / `fb-*` evidence; human review
  state is planning vocabulary only; candidate mapping is manual and
  planning-level only; and current `source_register` and `evidence_audit`
  meanings remain unchanged. It changes no runtime behavior, Python source,
  tests, dependencies, CLI behavior, Streamlit behavior, Markdown report output,
  public JSON export shape/schema, provider behavior, analyzer behavior, storage
  behavior, source connector/crawler behavior, backend/API behavior, deployment
  behavior, persistence behavior, generated snapshot retention, copied raw input
  retention, or tag behavior. Current JSON schema remains `3c.3`; mock remains
  the default. Phase 4C-B1 implementation/docs commit:
  `d52811b888eaa68b60a7896dc49e5863ecfb92fc`. Phase 4C-B1 has been
  fast-forward merged into
  `main`; merge result: `Updating 58be55c..d52811b` / `Fast-forward`. First
  push result: `58be55c..d52811b main -> main`. After the first push and fetch,
  local `main`, local `origin/main`, and remote `origin/main` all pointed to
  `d52811b888eaa68b60a7896dc49e5863ecfb92fc`. No source connector has been approved
  or
  implemented. No backend/API runtime behavior was implemented. B1 approves no
  runtime implementation slice unless explicitly approved later. No Phase 4C-B1
  tag has been created, moved, deleted, recreated, or pushed;
  `v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-B2 completed on 2026-07-08 in branch
  `codex/phase-4c-b2-assisted-manual-workbench` as docs-only Assisted Manual
  Source Intake / Review Workbench Planning. It adds
  `docs/assisted_manual_source_intake_review_workbench_planning.md` and
  clarifies a future assisted manual workbench concept for organizing source
  candidates before any human conversion into the current competitor CSV or
  feedback TXT/CSV paths. It preserves the B1 boundary: source candidates are
  not accepted evidence, accepted evidence still means normalized `cmp-*` /
  `fb-*` evidence, review states are planning-only vocabulary, approval for
  mapping is not evidence acceptance, and current `source_register` and
  `evidence_audit` meanings remain unchanged. It changes no runtime behavior,
  Python source, tests, dependencies, CLI behavior, Streamlit behavior, Markdown
  report output, public JSON export shape/schema, provider behavior, analyzer
  behavior, storage behavior, source connector/crawler behavior, backend/API
  behavior, deployment behavior, persistence behavior, generated snapshot
  retention, copied raw input retention, or tag behavior. Current JSON schema
  remains `3c.3`; mock remains the default. Phase 4C-B2 implementation/docs
  commit: `12cfe59d5f3859cad3d509ef5c83ca37e9e54f8b`. Phase 4C-B2 has
  been fast-forward merged into `main`; merge result:
  `Updating 504313e..12cfe59` / `Fast-forward`. First push output:
  `To https://github.com/Josh-Gamer/game-market-intelligence-agent.git` /
  `504313e..12cfe59  main -> main`. After the first push and fetch, local
  `main`, local `origin/main`, and remote `origin/main` all pointed to
  `12cfe59d5f3859cad3d509ef5c83ca37e9e54f8b`. No source connector has been
  approved or implemented. No backend/API runtime behavior was implemented. B2
  approves no runtime implementation slice unless explicitly approved later. No
  Phase 4C-B2 tag has been created, moved, deleted, recreated, or pushed;
  `v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-C1 completed on 2026-07-09 in branch
  `codex/phase-4c-c1-streamlit-local-persistence` as Streamlit Local Project
  Save/List/Delete MVP. It adds a Custom upload-only optional local project
  records panel after / alongside completed custom runs: explicit storage root,
  save current run metadata, list saved projects, view display-safe details,
  and delete storage-owned project records through `ProjectPersistenceService`.
  Stored records keep only title/context, display-safe browser-upload labels,
  input kind metadata, safe provider/schema/analysis-trace run metadata, and
  storage-owned IDs. It does not copy raw uploaded files, retain generated
  Markdown or JSON snapshots, load/rerun saved projects, change public
  Markdown/JSON exports, change schema `3c.3`, change mock-default behavior,
  add source connectors, add backend/API behavior, or touch tags. Phase 4C-C1
  implementation commit: `e15be434f76cfd274baa49306b3ea681724373ad`.
  Phase 4C-C1 was fast-forward merged into `main` (`e1f2482..e15be43`) and
  pushed to `origin/main`; implementation push result:
  `e1f2482..e15be43 main -> main`. At the time of this post-push status
  update, local `main` and `origin/main` both pointed to
  `e15be434f76cfd274baa49306b3ea681724373ad` before the docs/status
  correction commit. Post-merge verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest --basetemp
  C:\tmp\gmi-pytest-4c-c1-post-merge` (141 passed), and
  `git diff --check`. No Phase 4C-C1 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels
  to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-C2 completed on 2026-07-09 in branch
  `codex/phase-4c-c2-local-records-ux-parity` as Streamlit/CLI Local Records UX
  Parity Hardening. It tightens Streamlit Custom upload local project records
  wording, empty states, save/delete success messages, error guidance, and
  delete confirmation copy around explicit-root, completed-custom-run,
  display-safe metadata-only behavior. It aligns CLI save/list/show/delete
  terminology with the same metadata-only local project record language and adds
  focused offline regression coverage. It keeps `ProjectPersistenceService` as
  the only persistence boundary and does not copy raw uploads or CLI input
  files, retain generated Markdown/JSON snapshots, add load/rerun behavior,
  change public Markdown/JSON exports, change schema `3c.3`, change
  mock-default behavior, add source connectors, add backend/API behavior,
  expand providers/analyzers, or touch tags. Phase 4C-C2 implementation commit:
  `2b1d65fd317ee75f4a77ed85f01c9b3501eaac0f`. Phase 4C-C2 was
  fast-forward merged into `main` (`759396d..2b1d65f`) and pushed to
  `origin/main`; implementation push result: `759396d..2b1d65f main -> main`.
  At the time of this post-push status update, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `2b1d65fd317ee75f4a77ed85f01c9b3501eaac0f` before the docs/status correction
  commit. Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, targeted persistence/CLI/
  Streamlit tests with `--basetemp C:\tmp\gmi-pytest-4c-c2-followthrough-targeted`
  (59 passed after the sandbox `WinError 5` rerun), full `python -m pytest
  --basetemp C:\tmp\gmi-pytest-4c-c2-followthrough` (141 passed), and
  `git diff --check`. No Phase 4C-C2 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-C3 completed on 2026-07-09 in branch
  `codex/phase-4c-c3-custom-input-preview` as Streamlit Custom Input Review
  Preview. It adds a Streamlit Custom upload-only, display-safe preview/review
  surface for recognized competitor CSV and player-feedback TXT/CSV inputs,
  record counts, required competitor columns, optional source metadata presence,
  source-label coverage, and user-supplied project context before or alongside
  analysis. It preserves the existing `run_custom_analysis()` service path and
  changes no public Markdown/JSON export shape, no JSON schema (`3c.3`), no
  mock-default behavior, no provider/analyzer behavior, no source
  connector/backend/API behavior, and no tag state. It does not add a CLI
  preview command, load/rerun behavior, full project management, raw upload
  copying, generated Markdown/JSON snapshot retention, source candidates,
  source scoring, validation scoring, acceptance scoring, or dataset readiness
  scoring. Phase 4C-C3 implementation commit:
  `3ee517fabd3382451bd6495ec354df152551e250`.
  Phase 4C-C3 was fast-forward merged into
  `main` (`c925cba..3ee517f`) and pushed to `origin/main`; first push result:
  `c925cba..3ee517f main -> main`. At the time of this post-push status update,
  local `main`, local `origin/main`, and remote `origin/main` all pointed to
  `3ee517fabd3382451bd6495ec354df152551e250` before the docs/status
  correction commit.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, full `python -m pytest`
  rerun as `python -m pytest --basetemp C:\tmp\gmi-pytest-4c-c3-full`
  outside the sandbox after Windows temp permission failures (146 passed), and
  `git diff --check`. No Phase 4C-C3 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-C4 completed on 2026-07-09 as CLI Custom Input Preview
  Parity. It adds a non-interactive `custom-preview` command for custom
  competitor CSV and player-feedback TXT/CSV file paths, reusing the existing
  `preview_custom_inputs()` / custom ingestion boundary to print display-safe
  factual recognition: input kinds, record counts, required competitor columns
  present/missing, optional source metadata presence, source-label coverage, and
  supplied/missing project context. It does not require `--markdown-out` or
  `--json-out`, does not write report files, does not save local project
  records, does not call the provider during preview, preserves the existing
  `run_custom_analysis()` service path, and changes no public Markdown/JSON
  export shape, no JSON schema (`3c.3`), no mock-default behavior, no
  provider/analyzer behavior, no source connector/backend/API behavior, and no
  tag state. It does not add Streamlit load/rerun, CLI load/rerun, full project
  management, raw input copying, generated Markdown/JSON snapshot retention,
  source candidates, source scoring, validation scoring, acceptance scoring, or
  dataset readiness scoring. Verification passed with `python -m ruff format
  --check .`, `python -m ruff check .`, `python -m mypy src`, targeted CLI
  preview regression tests (`8 passed` outside the sandbox after Windows
  `WinError 5` temp-directory setup failures), full `python -m pytest` (`151
  passed` outside the sandbox after Windows temp permission failures), and
  `git diff --check`. Phase 4C-C4 implementation commit: `15472f2ea054dbf8df11e6182399b65f979f5a55`.
  It has been fast-forward merged into `main`; merge result: `Updating
  6962161..15472f2` / `Fast-forward`. It has been pushed to `origin/main`; first
  push result: `6962161..15472f2 main -> main`. After the first push, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to `15472f2ea054dbf8df11e6182399b65f979f5a55`
  before this post-push status correction commit. No Phase 4C-C4 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- Phase 4C-C5 is complete and pushed to `origin/main` as Completed Custom Run
  Review Metadata. It adds optional storage-internal custom input review
  metadata to completed Custom local project run records and displays it in
  Streamlit saved-record details and CLI `projects show`. The stored metadata is
  display-safe: recognized input kinds, record counts, required competitor
  columns present/missing, optional source metadata status, source-label coverage
  counts, and supplied/missing project context field names. Older saved records
  without this optional metadata remain readable and display a clear not-stored
  state. It changes no public Markdown/JSON export shape, no JSON schema
  (`3c.3`), no mock-default behavior, no provider/analyzer behavior, no
  source-register/evidence-audit semantics, no source connector/backend/API
  behavior, and no tag state. It does not add Streamlit load/rerun, CLI
  load/rerun, full project management, raw input copying, generated Markdown/JSON
  snapshot retention, source candidates, source scoring, validation scoring,
  acceptance scoring, or dataset readiness scoring. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`, `python -m mypy
  src`, full `python -m pytest --basetemp
  C:\tmp\gmi-pytest-4c-c5-followthrough-2` (`157 passed` outside the sandbox
  after normal pytest and sandboxed explicit-basetemp reruns hit Windows
  temp-directory permission failures), and `git diff --check` with Windows
  LF/CRLF warnings only. Phase 4C-C5 implementation commit:
  `1ef67c61265e714cb28dfb85b2695000074b0193`. It was fast-forward merged into
  `main`; merge result: `Updating a396315..1ef67c6` / `Fast-forward`. It has
  been pushed to `origin/main`; first push result:
  `a396315..1ef67c6 main -> main`. At the time of this post-push status
  correction, local `main`, local `origin/main`, and remote `origin/main` all
  pointed to `1ef67c61265e714cb28dfb85b2695000074b0193` before this status
  correction commit. Current JSON schema remains `3c.3`; mock remains the
  default. No Phase 4C-C5 tag has been created, moved, deleted, recreated, or
  pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

## Current status after Phase 4C-C9 first push
Phase 4C-C7 is complete and pushed to `origin/main` as docs-only Backend
API / React Frontend Contract Boundary Planning. Implementation commit
`d1522fe6b915a8e35d3ed47922362ef84787b553` was fast-forward merged into
`main` with merge result `Updating 6a0655a..d1522fe` / `Fast-forward`;
first push result was `6a0655a..d1522fe main -> main`.

Phase 4C-C8 is complete and pushed to `origin/main` as the Backend Wrapper MVP
Runtime Slice. Implementation commit: `d82d9de441cebdc2b4645f04c3e3f4d7543b4c87`. Fast-forward
merge result: `Updating e06b022..d82d9de` / `Fast-forward`. First push result:
`e06b022..d82d9de main -> main`.

Phase 4C-C8 adds `src/game_market_intel/api/` with a local-only FastAPI app
factory and app object. The local MVP paths are `GET /api/health`,
`GET /api/examples`, and `POST /api/examples/{example_id}/run` for the checked-in
Hades and Trails examples. The wrapper uses the existing `examples.py` registry
and `run_example_pack_analysis()` shared service path, returns a safe `data` /
`warnings` / `errors` envelope, and includes rendered Markdown, the existing
public JSON export object, safe run/provider/schema metadata, and structured
`analysis_trace`, `executive_snapshot`, `evidence_audit`, and `source_register`
from the current export path. Focused offline backend tests cover app creation
without credentials, safe catalogue metadata, Hades and Trails run envelopes,
unknown example ID errors, and shared-service routing.

Phase 4C-C8 changes no public Markdown report shape and no public JSON export
shape. JSON schema remains `3c.3`; mock remains default; OpenAI remains optional
and competitor-summary only. Phase 4C-C8 does not add React runtime, custom
upload APIs, custom input preview APIs, project records APIs, C6 re-link/rerun
APIs, run history, generated clients, auth, Docker, deployment, source
connectors, crawlers, URL fetching/validation, source freshness tracking, source
scoring, generated Markdown/JSON snapshot retention, raw input retention,
provider expansion, analyzer changes, accepted-evidence expansion, public export
changes, or tag actions. At the time of this post-push status correction, local
`main`, local `origin/main`, and remote `origin/main` all pointed to
`d82d9de441cebdc2b4645f04c3e3f4d7543b4c87` before this status correction commit. No Phase 4C-C8
tag was created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was
not moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

Phase 4C-C9 is complete and pushed to `origin/main` as the React Shell over C8
Backend MVP. Implementation commit:
`7eb2b1ce077eacdc2c7a2a6392f5cc3041466b57` (`Add React shell over local
examples backend`). Fast-forward merge result: `Updating 3a8c803..7eb2b1c` /
`Fast-forward`. First push result: `3a8c803..7eb2b1c main -> main`. After the
first push, local `main`, local `origin/main`, and remote `origin/main` all
pointed to `7eb2b1ce077eacdc2c7a2a6392f5cc3041466b57` before this status
correction commit.

Phase 4C-C9 adds only the local Vite React + TypeScript shell under
`frontend/` over `GET /api/health`, `GET /api/examples`, and
`POST /api/examples/{example_id}/run`. It displays backend health, the
checked-in Hades/Trails examples catalogue, run state, safe `data` /
`warnings` / `errors` envelope messages, rendered Markdown, the current
public JSON export object, safe run/provider/schema metadata,
`analysis_trace`, `executive_snapshot`, `evidence_audit`, and
`source_register`. Markdown/JSON downloads are client-side only from the
current in-memory response.

Pre-commit verification passed with frontend typecheck, `10 passed` frontend
tests, the production frontend build, ruff format check, ruff lint, mypy,
full pytest (`170 passed, 1 warning`), and `git diff --check`. The sandboxed
Vitest and Vite build attempts hit `spawn EPERM`; outside-sandbox reruns
passed. The sandboxed pytest attempt reached `111 passed` and `59 errors`
because Windows denied the explicit basetemp and temporary-directory cleanup;
the outside-sandbox rerun with `C:\tmp\gmi-pytest-c9-followthrough` passed.
Post-merge verification on `main` again passed frontend typecheck, all 10
frontend tests, the production build, ruff format check, ruff lint, mypy,
full pytest with `C:\tmp\gmi-pytest-c9-post-merge` (`170 passed, 1 warning`),
and `git diff --check`. The primary `main` venv was refreshed from declared
dependencies after its first mypy attempt lacked FastAPI. Browser visual
automation was not run.

Phase 4C-C9 changes no backend endpoint, public Markdown report shape, public
JSON export shape, JSON schema, provider behavior, analyzer behavior, accepted
evidence semantics, `source_register` semantics, or `evidence_audit` semantics.
JSON schema remains `3c.3`; mock remains default; OpenAI remains optional and
competitor-summary only. C9 adds no custom upload API, custom input preview
API, project records API, C6 rerun API, run history, generated client,
generated snapshot retention, auth, Docker, deployment, source connector,
crawler, URL fetching/validation, source freshness tracking, source scoring,
provider expansion, analyzer expansion, accepted-evidence expansion, raw input
retention, or tag action. `v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.

Phase 4C-C10A is implemented and pushed on `main` as commit
`8b1672fe94a052d23f802d60b474d45a95992891` after a fast-forward merge from branch
`codex/phase-4c-c10a-backend-custom-analysis`. The first push advanced
GitHub `main` from `7801fe42f1236afbfb7f9f7c786889a952473f30` to
`8b1672fe94a052d23f802d60b474d45a95992891`; local `main`, local `origin/main`, and
`git ls-remote origin refs/heads/main` all
verified `8b1672fe94a052d23f802d60b474d45a95992891` immediately after that push.

Phase 4C-C10A post-completion authority wording correction is commit
`2da74cbf4b98b5762ed54a4e6d402b1f303f4501` (`Correct C10A authority wording`).
It was fast-forward merged from the same C10A branch into `main` and pushed to
`origin/main`; the first correction push advanced GitHub `main` from
`ef5addf2568be86c606329168b2b907b7673025f` to
`2da74cbf4b98b5762ed54a4e6d402b1f303f4501`. Immediately after that push,
local `main`, local `origin/main`, and `git ls-remote origin refs/heads/main`
all verified `2da74cbf4b98b5762ed54a4e6d402b1f303f4501`.

That correction commit changed only `README.md` and `PROJECT_HANDOFF.md` to
align authority wording with the true Sources state: C8 remains the examples
backend wrapper, C9 React still consumes only the C8 examples endpoints, and
C10A is backend-only custom multipart preview/run. It changed no source, tests,
dependencies, frontend code, runtime behavior, schema/export shape, provider
behavior, analyzer behavior, evidence semantics, or tags. C10B / React Custom
Analysis remains unimplemented and unapproved.

Phase 4C-C10A is the backend-only custom preview / custom run wrapper. It adds
`POST /api/custom/preview` and `POST /api/custom/run` to the existing local
FastAPI app, using request-scoped multipart fields `title`, optional
`target_market`, `platforms`, `genre`, `audience`, `business_question`, and
fresh `competitors` / `feedback` uploads. Preview reuses
`preview_custom_inputs()` and returns only display-safe review facts; custom run
reuses `run_custom_analysis()` and returns the same Markdown, public JSON
`3c.3` export object, run metadata, `analysis_trace`, `executive_snapshot`,
`evidence_audit`, and `source_register` semantics as the existing export path.

Pre-merge verification passed targeted backend tests, broader related Python
tests, API smoke checks, full ruff format/lint, mypy, full pytest (`188
passed`), `git diff --check`, frontend typecheck, frontend tests (`10 passed`),
and frontend build. Post-merge verification on `main` repeated ruff
format/lint, mypy, full pytest (`188 passed`), `git diff --check`, frontend
typecheck, frontend tests (`10 passed`), and frontend build. Sandboxed pytest
and Vite/Vitest attempts hit known Windows temp/spawn permission limits and
were rerun with the explicit approved outside-sandbox commands. Browser visual
automation was not run.

Phase 4C-C10A changes no public Markdown report shape and no public JSON export
shape. JSON schema remains `3c.3`; mock remains default; OpenAI remains optional
and competitor-summary only. C10A adds no React Custom UI, project records API,
C6 rerun API, run history, generated client, generated snapshot retention, auth,
Docker, deployment, source connector, crawler, URL fetching/validation, source
freshness tracking, source scoring, provider expansion, analyzer expansion,
accepted-evidence expansion, raw input retention, or tag action. C10B, C11,
C12, and C13 work remain unapproved.

Phase 4C-C10A.1 is complete and pushed on `main` as implementation commit
`8e275ec9af0fbb294c7353d6645a288e4424c6c8` (`Harden backend custom API
contracts`) after a fast-forward from
`codex/phase-4c-c10a1-backend-contract-hardening`. The first push advanced
GitHub `main` from `7fde5fe893f335a2419b3880add7fa1e0f64d4f4` to
`8e275ec9af0fbb294c7353d6645a288e4424c6c8`; local `main`, local
`origin/main`, and `git ls-remote origin refs/heads/main` all verified the
implementation commit immediately after that push.

C10A.1 gives malformed custom multipart requests the safe
`data` / `warnings` / `errors` envelope without returning FastAPI raw
`detail[].input`, validates the complete existing `AnalysisExport` and exact
Markdown equality before success assembly, and carries structured
input/provider/citation/export error classifications. Known declared uploads use
bounded request-local reads and project-controlled close on endpoint-executed
paths; cleanup for requests rejected before endpoint execution remains
framework-owned. Undeclared multipart fields may be ignored by the framework but
are not recognized, used, passed to services, retained, or returned.

Pre-commit verification passed backend tests (`98 passed`), the focused
backend/analysis/ingestion set (`138 passed`), full pytest (`262 passed`), ruff
format/lint, mypy, `git diff --check`, frontend typecheck, frontend tests
(`10 passed`), and frontend build. Post-merge verification on `main` repeated
backend tests (`98 passed`), full pytest (`262 passed`), ruff format/lint, mypy,
`git diff --check`, frontend typecheck, frontend tests (`10 passed`), and
frontend build. No Windows permission or spawn fallback was required.

C10A.1 changes no endpoint, valid success shape, public Markdown, public JSON
shape or schema `3c.3`, provider/analyzer/evidence behavior, persistence,
project records, history, snapshots, raw-upload retention, frontend, or
dependency. Mock remains default; OpenAI remains optional and
competitor-summary only. No tag action occurred; `v0.5-portfolio-demo` still
peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

Phase 4C-C10B v2 is complete and pushed on `main`. Implementation commit:
`733f1d2e67692ff1042eb975fdc4aefda31a40f2` (`Add React custom analysis
workflow`). Fast-forward merge result: `Updating 1e6d28e..733f1d2` /
`Fast-forward`. First push result: `1e6d28e..733f1d2  main -> main`. Immediately
after that push, local `main`, local `origin/main`, and remote `origin/main` all
pointed to `733f1d2e67692ff1042eb975fdc4aefda31a40f2`. The user performed
the manual real-browser Custom smoke and reported the full checklist passed;
Codex did not perform that browser smoke. C10B v2 remains frontend-only; the
C10A/C10A.1 backend contracts and public JSON schema `3c.3` are unchanged. No
tag action occurred. C11/C12/C13 remain unapproved.

Preserve the current runtime baseline: bounded offline manual inputs,
Hades/Trails example packs, Phase 4C-C8 local examples backend wrapper, Phase
4C-C9 historical React examples shell, Phase 4C-C10A/C10A.1 backend custom
preview/run operations, Phase 4C-C10B v2 React Custom preview/run consumer,
custom competitor CSV and feedback TXT/CSV, Streamlit Custom upload
input preview/review, CLI `custom-preview` input review, optional project
context, mock default, optional
OpenAI competitor-summary only, Markdown/JSON schema `3c.3`, `analysis_trace`,
`executive_snapshot`, `evidence_audit`, `source_register`, CLI C2 explicit-root
custom-run persistence, C1 Streamlit explicit-root custom-run project records,
C2 local-records UX/parity hardening, C5 display-safe completed-run input
review metadata, and C6 Streamlit saved-record context restoration for re-link /
re-upload reruns over those metadata-only local record surfaces.

Future runtime or implementation work must be scoped and explicitly approved
before code changes begin. Route 3 / D3 / 4C restrictions remain intact beyond
the 4C-A0/4C-A2 pre-approval path, the 4C-A3 backend/API planning boundary, the
4C-A4 docs-only reviewer/demo polish slice, the 4C-B0 docs-only Source Intake /
Evidence Review Layer decision checkpoint, the 4C-B1 docs-only source-candidate
lifecycle planning slice, the 4C-B2 docs-only assisted manual source intake /
review workbench planning slice, the 4C-C7 docs-only Backend API / React
Frontend Contract Boundary Planning slice, the Phase 4C-C8 local examples
wrapper, the Phase 4C-C9 historical React examples shell, the Phase
4C-C10A/C10A.1 backend custom preview/run operations, the Phase 4C-C10B v2
React Custom preview/run consumer, and the C1/C2/C5/C6 metadata-only and re-link
/ re-upload persistence surfaces: do not add LangGraph, LangChain, LlamaIndex,
vector databases, Docker, broader React runtime beyond C10B v2, React project
records or C6 saved-record re-link/rerun, run history, generated clients, live scraping, crawler
execution, source adapters, source connectors, SteamDB support, third-party
source support, official Steam API support, SteamKit support, API key handling,
SDK dependencies, network behavior, Steam API integration, source freshness
tracking, URL fetching, URL validation, source credibility scoring, source
ranking, production deployment, multi-user auth, background jobs, broader
backend/API behavior, concrete production API contracts, automatic Streamlit
load/rerun from saved inputs or full project management beyond C1/C6, CLI
project load/rerun or full project management, copied raw input retention,
generated export snapshot retention, input quality scoring, upload quality
diagnostics, validation scoring, acceptance scoring, dataset readiness scoring,
full strategy recommendations, GTM strategy, localization advice, market sizing,
revenue forecasting, launch guidance, packet import, packet parsing, packet
validation, provider expansion, analyzer changes, or other deferred
capabilities. Keep the offline mock provider as the default.
