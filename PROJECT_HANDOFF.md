# Game Market Intelligence Agent - Project Handoff

Last updated: 2026-07-11

## Purpose and authority

This is the main handoff document for continuing the Game Market Intelligence
Agent in future ChatGPT, Codex, or editor sessions. It records the current
implemented state, product positioning, architecture constraints, verification
workflow, and approval gate.

Use this document for project context. Use `AGENTS.md` for contributor rules and
approval state, and use the code and tests to verify detailed runtime behavior.
Do not treat earlier proposed MVP items as completed features.

## ChatGPT Project Sources budget policy

Future web conversations should not require uploading every planning doc.
After Phase 4B-D1, use a compact default Sources set and add only the relevant
track-specific deep-dive docs.

Default minimum Sources after D1:

- `PROJECT_HANDOFF.md`
- `AGENTS.md`
- `README.md`
- `docs/architecture.md`
- `docs/post_c3_persistence_productization_decision.md`
- `docs/source_intake_planning_index.md`

Track-specific additions:

- Backend/API boundary planning: `docs/backend_api_boundary_planning.md`.
- Backend API / React contract boundary planning:
  `docs/backend_api_react_contract_boundary_planning.md`.
- Steam/store source connector pre-approval:
  `docs/source_connector_preapproval_steam_store.md`,
  `docs/source_connector_readiness_checklist.md`, and
  `docs/source_family_steam_store_feasibility.md`.
- Source-intake / productization decision:
  `docs/source_intake_productization_decision_checkpoint.md`.
- Source-intake / assisted manual review workbench:
  `docs/assisted_manual_source_intake_review_workbench_planning.md`.
- Source-intake / connector planning: `docs/source_connector_readiness_checklist.md`
  plus the relevant detailed source-family doc.
- Steam/store: `docs/source_family_steam_store_feasibility.md`.
- SteamDB / third-party: `docs/source_family_steamdb_third_party_feasibility.md`.
- Official Steam API / SteamKit: `docs/source_family_steam_official_api_steamkit_feasibility.md`.
- Persistence/productization: `docs/local_project_persistence_ux_contract.md`
  and/or `docs/local_persistence_storage_design_decision.md`.
- Report/export/acceptance: `docs/phase3_acceptance_framework.md` and
  optionally `docs/sample_report.md`.
- Demo/reviewer polish: `docs/demo_walkthrough.md` and screenshot if needed.

Do not include a `Next web conversation Sources to update/upload:` reminder
after every project-related reply by default. Include it only after a slice has
been pushed to GitHub / `origin/main`, so the next web conversation can refresh
Sources to the true pushed state.

When included, the note should be short and track-specific. Do not claim all
source-family detailed docs must be uploaded every time. The note should
distinguish default required Sources from optional track-specific Sources. Keep
the D0 approval gate intact: D1 does not approve runtime work, Streamlit
persistence, CLI load/rerun, backend/API behavior, source connectors,
deployment, schema changes, or any other runtime implementation slice. D2 is
docs-only CLI persistence reviewer polish over the existing C2/C3 surface and
does not change that approval gate.
D3 is docs-only reviewer baseline consolidation over the existing docs and
runtime surface. It does not approve source collection, connectors, crawlers,
URL fetching/validation, source scoring, Streamlit persistence, CLI load/rerun,
backend/API behavior, deployment, schema changes, or any runtime implementation
slice, and it freezes further source-intake and persistence planning expansion
until a separately approved backend/API planning slice or source connector
pre-approval slice is selected. Phase 4C-A0 is docs-only Steam/store source
connector pre-approval planning after the D3 freeze. It selects public Steam /
store app pages as the first source family for Productization-first source
connector pre-approval review, but it does not approve runtime connector
implementation, source collection, URL fetching/validation, source scoring,
backend/API behavior, schema changes, or any runtime behavior.
Phase 4C-A1 is docs-only governance / workflow clarification for future
ChatGPT web Git follow-through prompts. Phase 4C-A2 is docs-only
scope-boundary / runtime-gate audit after Phase 4C-A0 and Phase 4C-A1. It
pauses Steam/store planning at the source connector pre-approval level, confirms
that no runtime source connector implementation is approved, and identifies the
next likely strategic directions as either backend/API boundary planning as a
future docs-only slice or demo / reviewer / portfolio polish as a future
docs-only slice. Backend/API planning must remain separate from FastAPI, Docker,
auth, deployment, source connector implementation, Streamlit persistence, CLI
load/rerun, schema changes, and runtime implementation. Demo / reviewer /
portfolio polish must not claim capabilities that are not implemented.
Phase 4C-A3 is docs-only backend/API boundary planning. It records a future-only
service-wrapper boundary for possible backend/API work over the existing shared
service concepts. It does not change runtime behavior or approve FastAPI,
Docker, auth, deployment, routes, concrete API endpoints, API request/response
schemas, source connectors, Streamlit persistence, CLI load/rerun, schema
changes, or any runtime implementation slice. Phase 4C-A4 is docs-only
reviewer/demo/portfolio polish after A3; it may clarify reviewer-facing docs
but does not change runtime behavior, approve deferred capabilities, or
authorize Git/tag actions. Phase 4C-B0 is docs-only A4 authority sync and
Source Intake / Evidence Review Layer productization decision checkpoint work.
It records the final pushed A4 state and selects Source Intake / Evidence
Review Layer as the next productization planning track without changing runtime
behavior or approving source connectors, backend/API runtime, persistence
expansion, schema changes, provider expansion, analyzer changes, or tags. Phase
4C-B1 is docs-only Source Candidate Lifecycle / Evidence Review Planning. It
clarifies the conceptual source-candidate lifecycle before accepted evidence and
does not change runtime behavior or approve source collection, connectors,
crawlers, URL fetching/validation, source scoring, backend/API runtime,
persistence expansion, schema changes, provider expansion, analyzer changes, or
tags.
Phase 4C-B2 is docs-only Assisted Manual Source Intake / Review Workbench
Planning. It defines a future assisted manual workbench concept for organizing
source candidates before human mapping into the current competitor CSV or
feedback TXT/CSV paths. It does not change runtime behavior, implement a
workbench, candidate registry, review queue, persistence layer, source
collection, connectors, backend/API behavior, schema changes, report/export
behavior, provider behavior, analyzer behavior, or tags.
Phase 4C-C1 is complete as the Streamlit Local Project Save/List/Delete MVP
runtime slice for completed Custom upload runs only. It adds an optional
explicit-root local project records panel for save/list/view/delete metadata
through the existing project persistence service. It does not add load/rerun,
full project management, generated snapshot retention, copied raw input
retention, source connectors, backend/API behavior, schema changes, report
changes, provider behavior, analyzer behavior, or tags. Phase 4C-C1 has been
fast-forward merged into `main` and pushed to `origin/main` through
implementation commit `e15be434f76cfd274baa49306b3ea681724373ad`.
Phase 4C-C2 is complete as Streamlit/CLI Local Records UX Parity Hardening over
the existing C1 Streamlit panel and C2 CLI metadata commands. Implementation
commit `2b1d65fd317ee75f4a77ed85f01c9b3501eaac0f` was fast-forward merged into
`main` (`759396d..2b1d65f`) and pushed to `origin/main`; first push result:
`759396d..2b1d65f main -> main`. It improves local-record wording and focused
tests only. It does not add load/rerun, full project management, generated
snapshot retention, copied raw input retention, source connectors, backend/API
behavior, schema changes, report changes, provider behavior, analyzer behavior,
or tags.
Phase 4C-C3 is complete as Streamlit Custom Input Review Preview.
Implementation commit `3ee517fabd3382451bd6495ec354df152551e250` was
fast-forward merged into
`main` (`c925cba..3ee517f`) and pushed to `origin/main`; first push result:
`c925cba..3ee517f main -> main`. It adds a Streamlit Custom upload-only,
display-safe input preview/review surface for recognized competitor CSV and
player-feedback TXT/CSV inputs, source-metadata presence, source-label coverage,
record counts, required competitor columns, and user-supplied project context.
It does not add a CLI preview command, load/rerun, full project management, raw
input copying, generated snapshot retention, source candidates, source scoring
or readiness scoring, backend/API behavior, schema changes, report changes,
provider behavior, analyzer behavior, or tags.

Phase 4C-C4 is complete and pushed to `origin/main` as CLI Custom Input Preview
Parity. Implementation commit: `15472f2ea054dbf8df11e6182399b65f979f5a55`. It adds
`custom-preview` for display-safe review of custom competitor CSV and
player-feedback TXT/CSV file paths before analysis: recognized input kinds,
record counts, required competitor columns present/missing, optional source
metadata presence, source-label coverage, and supplied/missing project context.
It does not require Markdown/JSON output paths, write report files, save local
project records, call providers during preview, change `run_custom_analysis()`,
change schema `3c.3`, change mock-default behavior, change provider/analyzer
behavior, add source connectors/backend/API behavior, add
load/rerun/raw-copy/snapshot/scoring behavior, or touch tags. It was
fast-forward merged into `main` with merge result `Updating 6962161..15472f2` /
`Fast-forward` and pushed to `origin/main` with first push result `6962161..15472f2 main -> main`.
No Phase 4C-C4 tag was created, moved, deleted, recreated, or pushed;
`v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.

Phase 4C-C5 is complete and pushed to `origin/main` as Completed Custom Run
Review Metadata. Implementation commit:
`1ef67c61265e714cb28dfb85b2695000074b0193`; fast-forward merge result:
`Updating a396315..1ef67c6` / `Fast-forward`; first push result:
`a396315..1ef67c6 main -> main`. It stores optional display-safe custom input
review metadata on completed Custom local project run records and displays it in
Streamlit saved-record details and CLI `projects show`. The metadata is limited
to recognized input kinds, record counts, required competitor columns
present/missing, optional source metadata status, source-label coverage counts,
and supplied/missing project context field names. Older saved records without
this metadata remain readable and show a clear not-stored state. Phase 4C-C5
changes no public Markdown/JSON export shape, no JSON schema (`3c.3`), no
mock-default behavior, no provider/analyzer behavior, no source-register or
evidence-audit semantics, no source connector/backend/API behavior, and no tag
state. No Phase 4C-C5 tag has been created, moved, deleted, recreated, or pushed;
`v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.

Phase 4C-C6 is complete and pushed to `origin/main` as Streamlit Saved Custom
Run Re-link / Re-upload Rerun MVP. Implementation commit
`6a99f78a286b013d7aecf722464526e81deade89` was fast-forward merged into
`main` with merge result `Updating 19e0c92..6a99f78` / `Fast-forward`; first
push result was `19e0c92..6a99f78 main -> main`. It adds a Streamlit-only
re-link / re-upload entry point over the existing Custom upload local project
records panel: a saved completed Custom record can restore display-safe
title/context fields and show C5 input review metadata, but the user must
re-upload / re-link the competitor CSV and player-feedback TXT/CSV before
analysis can run again. Rerun still uses the existing Custom upload ingestion
and `run_custom_analysis()` service path. Public Markdown/JSON exports remain
unchanged; JSON schema remains `3c.3`; mock remains default; OpenAI remains
optional and competitor-summary only. It does not add CLI load/rerun, automatic
analysis from saved metadata, raw input copying, generated Markdown/JSON
snapshot retention, full project management, source candidates, source
connectors, backend/API behavior, provider/analyzer changes, Markdown/JSON
export changes, schema changes, or tag actions. No Phase 4C-C6 tag has been
created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

Phase 4C-C7 is complete and pushed to `origin/main` as docs-only Backend
API / React Frontend Contract Boundary Planning. Implementation commit:
`d1522fe6b915a8e35d3ed47922362ef84787b553`; fast-forward merge result:
`Updating 6a0655a..d1522fe` / `Fast-forward`; first push result:
`6a0655a..d1522fe main -> main`. It adds
`docs/backend_api_react_contract_boundary_planning.md` and light references
for future React + TypeScript frontend and Python backend wrapper contract
planning. It changes no runtime behavior; JSON schema remains `3c.3`; mock
remains default; OpenAI remains optional and competitor-summary only. It does
not approve or implement backend/API runtime, FastAPI, React runtime, routes,
endpoint paths, HTTP methods, concrete schemas, source connectors,
provider/analyzer changes, generated snapshot retention, raw input retention,
public Markdown/JSON export changes, or tag actions.

Phase 4C-C8 is complete and pushed to `origin/main` as the Backend Wrapper MVP
Runtime Slice. Implementation commit `d82d9de441cebdc2b4645f04c3e3f4d7543b4c87` was
fast-forward merged into `main` with merge result `Updating e06b022..d82d9de` /
`Fast-forward`; first push result was `e06b022..d82d9de main -> main`. It adds a
local-only FastAPI backend wrapper for health, examples catalogue, and checked-in
Hades/Trails example runs over the existing `examples.py` registry and shared
`run_example_pack_analysis()` service path. It returns a safe `data` / `warnings`
/ `errors` envelope with rendered Markdown, the current public JSON export object,
safe run/provider/schema metadata, and structured `analysis_trace`,
`executive_snapshot`, `evidence_audit`, and `source_register` from the existing
export path. It changes no public Markdown or JSON export shape; JSON schema
remains `3c.3`; mock remains default; OpenAI remains optional and
competitor-summary only. At the time of this post-push status correction, local
`main`, local `origin/main`, and remote `origin/main` all pointed to
`d82d9de441cebdc2b4645f04c3e3f4d7543b4c87` before this status correction commit. No Phase 4C-C8 tag
was created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

Phase 4C-C9 is complete and pushed to `origin/main` as the React Shell over C8
Backend MVP. Implementation commit
`7eb2b1ce077eacdc2c7a2a6392f5cc3041466b57` was fast-forward merged into
`main` with merge result `Updating 3a8c803..7eb2b1c` / `Fast-forward`; first
push result was `3a8c803..7eb2b1c main -> main`. It adds only the local React
examples shell over the three C8 endpoints, with frontend typecheck, 10 tests,
production build, Python static gates, full pytest (`170 passed, 1 warning`),
and `git diff --check` passing before commit and again after merge. Browser
visual automation was not run. Public Markdown/JSON exports remain unchanged;
JSON schema remains `3c.3`; mock remains default; OpenAI remains optional and
competitor-summary only. No backend endpoint beyond C8, custom upload/project records API,
run history, generated snapshot retention/client, source connector,
provider/analyzer expansion, schema change, later-slice approval, or tag action
was added. `v0.5-portfolio-demo` still peels to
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
`origin/main`, and `git ls-remote origin refs/heads/main` all verified
`8e275ec9af0fbb294c7353d6645a288e4424c6c8` immediately after that push.

The hardening gives malformed custom multipart requests the safe
`data` / `warnings` / `errors` envelope without returning FastAPI raw
`detail[].input`, validates the complete existing `AnalysisExport` and exact
Markdown equality before success assembly, and uses structured
input/provider/citation/export error classifications. Known declared uploads use
bounded request-local reads and project-controlled close on endpoint-executed
paths; cleanup before endpoint execution remains framework-owned. Undeclared
multipart fields may be ignored but are not recognized, used, passed to
services, retained, or returned.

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

Phase 4C-C10B v2 is implemented locally on
`codex/phase-4c-c10b-v2-react-custom-analysis` and remains uncommitted at this
pre-follow-through checkpoint. The frontend-only slice adds Examples/Custom
Analysis modes, fresh-file metadata validation, mandatory current preview and
staleness, custom run, safe field/operation errors, abort/race protection,
shared completed-result views, current-response-only downloads, and reset. It
changes no backend contract, public Markdown/JSON, schema `3c.3`,
provider/analyzer/evidence behavior, persistence/history/retention, project
records, or tag state. The narrow review-finding fix pass preserves
body-consumption aborts, guards late preview/run state writes, restores the C9
five-tab Examples presentation, and passes 54 frontend tests across five files.
The user performed the manual browser smoke on 2026-07-12 and reported all
requested scenarios passed; Codex did not perform that browser smoke. The slice
is not merged or pushed and is ready for Git follow-through.

## Project goal
Build a portfolio-grade and productizable game-market intelligence assistant
that turns a small, traceable set of market and player inputs into a
decision-ready brief. The project demonstrates AI product thinking, game
publishing and market-analysis understanding, evidence-backed synthesis, typed
AI boundaries, and disciplined AI-assisted software delivery.

The current runtime remains a bounded, offline, manually supplied input
workflow and is not presented as a production system. The long-term direction
is to evolve toward a real Game Market Intelligence / Research Agent through
separately approved future slices.

Repository: <https://github.com/Josh-Gamer/game-market-intelligence-agent>

## Productization operating mode

The project is allowed to continue toward a usable product through small,
approved, verifiable runtime slices. Approval gates prevent scope creep; they
are not a default preference for docs-only work. After a runtime slice is
explicitly approved, contributors should proceed to implementation planning or
implementation within that approved scope instead of adding another docs-only
decision layer by default.

Future ChatGPT/Codex recommendations should include at least one plausible
runtime candidate unless the user explicitly asks for docs-only discussion.
Docs-only slices should be reserved for blocking uncertainty such as
compliance, schema/export semantics, retention/privacy boundaries, or unclear
architecture ownership. Runtime candidates should be framed with in-scope
behavior, out-of-scope behavior, tests, and documentation impact.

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

## Current status

Completed milestones:

- **Phase 1:** bundled Hades sample ingestion, stable evidence IDs,
  deterministic mock competitor summary, cited Markdown, Streamlit rendering,
  Markdown export, and offline tests.
- **Phase 2A:** deterministic player-feedback themes with `fb-*` citations,
  explicit `analysis/inference` labels, schema-versioned JSON export, and dual
  Streamlit downloads.
- **Phase 2B:** typed provider settings, a mock-default provider factory, an
  optional OpenAI competitor-summary provider, structured output validation,
  JSON schema version `2b.1`, and fake-client tests.
- **Phase 2C:** portfolio documentation hardening for the README, current
  architecture, interview positioning, and project handoff. Phase 2C makes no
  runtime or provider changes.
- **Phase 2D:** Streamlit input-mode selection, bounded custom title/CSV/TXT
  uploads, shared ingestion and analysis orchestration, actionable upload
  errors, unchanged JSON schema `2b.1`, and offline service/UI regression
  coverage.
- **Phase 2E:** deterministic evidence-backed opportunities and risks derived
  from normalized competitor records and player-feedback themes, citation
  validation against `cmp-*` and `fb-*`, JSON schema version `2e.1`, Streamlit
  display, documentation, and offline tests.
- **Phase 2F:** thin non-interactive CLI over the existing analysis service,
  bundled-sample and custom-file commands, Markdown/JSON file output, unchanged
  JSON schema `2e.1`, documentation, and offline tests.
- **Phase 2G:** deterministic analyst-ready competitor comparison matrix derived
  from normalized competitor records, `cmp-*` evidence IDs in Markdown and
  Streamlit, unchanged JSON schema `2e.1`, documentation, and offline tests.
- **Phase 2H:** deterministic evidence audit / citation coverage map derived
  from normalized evidence, competitor matrix rows, validated competitor-summary
  claims, player-feedback themes, and opportunities/risks; rendered in Markdown
  and Streamlit; unchanged JSON schema `2e.1`; offline tests.
- **Phase 2I:** bounded custom project context fields for Streamlit and CLI
  custom runs, rendered as user-supplied context rather than observed market
  facts; represented through existing `normalized_inputs.game` fields;
  unchanged JSON schema `2e.1`; offline tests.
- **Phase 2J:** deterministic evidence-backed recommendation candidates derived
  from already validated opportunities/risks, service-level `cmp-*`/`fb-*`
  citation validation, Markdown/Streamlit/CLI display, evidence-audit rows,
  JSON schema version `2j.1`, documentation, and offline tests.
- **Phase 2K:** structured JSON export parity for the already-derived evidence
  audit / citation coverage map, top-level `evidence_audit` rows with validated
  `cmp-*`/`fb-*` citations, JSON schema version `2k.1`, unchanged
  Markdown/Streamlit audit rendering, unchanged CLI arguments, preserved
  provider boundaries, documentation, and offline tests. Implementation commit:
  `51b76403bfb5922fc0db11ae57ae257e85c80802`. Branch status/docs commit:
  `aab1049c59440375b9ed45b1559909f528f09dd9`. Merge status commit:
  `aecadf3baf4e3893777dbded20b75aab280a7789`. Phase 2K has been
  fast-forward merged into `main`; the Phase 2K commits were pushed to
  `origin/main` through `aecadf3baf4e3893777dbded20b75aab280a7789`. No
  Phase 2K tag has been created.
- **Phase 2L:** deterministic executive snapshot derived from already validated
  opportunities/risks and recommendation candidates, service-level `cmp-*` /
  `fb-*` citation validation, Markdown/Streamlit/CLI display, top-level
  `executive_snapshot` JSON export, evidence-audit snapshot rows, JSON schema
  version `2l.1`, preserved provider boundaries, documentation, and offline
  tests. Phase 2L implementation commit:
  `fd01ef4939ba70030395581f401487c0ac83b145`. Branch status/docs commit:
  `85bc06d57534e0407eb35daabb3c7b44a0b257ab`. Local post-merge status/docs
  commit and current pushed main commit:
  `e6fddcbccb25b4f937faf5339c8d6101c2afa9b8`. Phase 2L has been
  fast-forward merged into `main` and pushed to `origin/main`; push result:
  `05dec19..e6fddcb main -> main`. No Phase 2L tag has been created.
- **Phase 2M:** structured `analysis_trace` JSON export parity for the
  already-rendered Markdown Analysis trace, top-level `analysis_trace` safe
  provider/model/prompt/analyzer/timestamp metadata, JSON schema version
  `2m.1`, unchanged Markdown/Streamlit/CLI arguments, preserved provider
  boundaries, documentation, and verification with `ruff format --check`,
  `ruff check`, `mypy src`, 62 offline pytest tests, `git diff --check`,
  CLI sample/custom smoke checks, and manual JSON/Markdown inspection. Phase
  2M implementation commit: `e777840`. Phase 2M has been fast-forward merged
  into local `main`. At the time of this local merge-status update, Phase 2M
  had not yet been pushed to `origin/main`. No Phase 2M tag has been created.
  Future sessions should confirm current push/tag state separately.
- **Phase 2N:** automated CLI/export contract regression coverage for CLI
  sample/custom output paths, JSON `2m.1` contract checks, safe
  `analysis_trace` metadata, confirmation that `analysis_trace` is not part of
  `evidence_audit`, executive-snapshot citation resolution, `evidence_audit`
  resolved `cmp-*`/`fb-*` IDs, and the default `mock` provider path. Phase 2N
  changed only `tests/integration/test_cli.py`; it does not add user-facing
  capability and does not change CLI usage, Streamlit behavior, Markdown output,
  JSON/schema behavior, provider behavior, architecture, public positioning, or
  run commands. Phase 2N implementation commit:
  `a56a6042f95ba5b0da4fdc26e6cfb267fe42faa5`. Phase 2N docs/status commit
  and current pushed main commit:
  `58a6f49990c7909ba14d93c3c16e1a2ef35efd3e`. Implementation push result:
  `90476af..a56a604 main -> main`; docs/status push result:
  `a56a604..58a6f49 main -> main`; JSON schema remains `2m.1`; no Phase 2N
  tag has been created.
- **Phase 2O:** second illustrative offline JRPG remake example pack centered
  on `Trails in the Sky 1st Chapter`, with checked-in CSV/TXT inputs under
  `data/examples/trails_first_chapter/`, existing CLI `custom` command usage,
  automated CLI regression coverage, README discovery docs, current
  architecture/positioning/handoff/governance documentation, and manual CLI
  smoke verification. Phase 2O keeps JSON schema `2m.1`, adds no CLI
  arguments, adds no Streamlit behavior, changes no provider scope, and changes
  no deterministic analyzer rules. Phase 2O implementation commit:
  `86bf08cdfb768cf08644f14ecfa1e69e1b12d459`. Phase 2O has been fast-forward merged into main and pushed to
  origin/main; push result: `d289bf7..c1ad51f main -> main`. No Phase 2O tag has
  been created.
- **Phase 2P:** Streamlit example-pack selector for the default Hades bundled
  sample and the checked-in `Trails in the Sky 1st Chapter` offline example
  pack, letting reviewers run either example without manual custom upload
  fields. Phase 2P adds a minimal typed `examples.py` registry that routes Hades
  through `run_sample_analysis()` and Trails through `run_custom_analysis()`,
  preserves custom upload behavior, keeps CLI behavior unchanged, keeps JSON
  schema `2m.1`, preserves mock-default/provider boundaries and deterministic
  analyzer rules, updates Streamlit smoke and example-helper tests, and updates
  README/architecture/positioning/handoff/governance documentation. Verification
  passed with formatting, linting, `mypy src`, 67 offline pytest tests, and
  `git diff --check` with LF/CRLF working-copy warnings only. Phase 2P
  implementation commit and current pushed main before this post-push docs
  correction: `f0b5c3b6fba6c5cd3d7b819bdf0bf3571110fda9`. Phase 2P has been fast-forward merged into
  `main` and pushed to `origin/main`; push result:
  `22c4a68..f0b5c3b main -> main`. No Phase 2P tag has been created.
- **Phase 2Q:** Custom upload starter templates and Streamlit template
  downloads for the existing bounded custom upload path. Phase 2Q adds
  checked-in `data/templates/competitors_template.csv` and
  `data/templates/player_feedback_template.txt`, exposes them as download
  buttons only in Streamlit **Custom upload** mode, keeps **Example pack** mode
  clean and unchanged, keeps CLI behavior unchanged, keeps JSON schema `2m.1`,
  preserves provider/analyzer boundaries, and adds offline regression coverage.
  Phase 2Q implementation commit:
  `ddd4d850dc34ab128ee058533445947e06d6eccf`. Phase 2Q has been
  fast-forward merged into `main` and pushed to `origin/main`; implementation
  push result: `cc269ed..ddd4d85 main -> main`. At the time of this
  post-push status update,
  local `main` and `origin/main` both pointed to
  `ddd4d850dc34ab128ee058533445947e06d6eccf` before the
  docs/status correction commit. No Phase 2Q tag has been created.
- **Phase 2R:** CLI example-pack parity for the existing checked-in Hades and
  Trails examples. Phase 2R adds stable CLI IDs `hades` and
  `trails-first-chapter`, non-interactive `examples list` and
  `examples run <id>` commands over the existing `examples.py` registry,
  preserves the existing `sample` and `custom` commands, keeps Hades routed
  through `run_sample_analysis()`, keeps Trails routed through
  `run_custom_analysis()`, leaves Streamlit behavior unchanged, keeps JSON
  schema `2m.1`, and preserves provider/analyzer boundaries. Phase 2R
  implementation commit: `09be8d988ef0c5bb9556f60075c8004417949d6e`.
  Phase 2R has been fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result:
  `9e153fa..09be8d9 main -> main`. No Phase 2R tag has been created.

- **Phase 2S:** Report/export contract hardening for the existing Hades and
  Trails example-pack paths. Phase 2S adds automated Markdown structure,
  boundary/disclaimer, JSON schema `2m.1`, `analysis_trace`,
  `executive_snapshot`, `evidence_audit`, citation-resolution, secret-field,
  and mock/offline regression coverage in
  `tests/integration/test_report_export_contract.py`. Phase 2S changes no
  runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON/schema behavior, provider behavior, or analyzer rules. Phase 2S
  implementation commit: `62d23aa36e47d0ab395ee9970b5b42fa76e5badb`.
  Phase 2S has been fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result:
  `4abd2ae..62d23aa main -> main`. Phase 2S docs/status correction commit
  and latest `main` before this release-polish pass:
  `19b64f6a6a09917a81d2b64ec9b5ab7329d4d20c`; docs/status push result:
  `62d23aa..19b64f6 main -> main`. Verification passed with 80 tests; JSON
  schema remains `2m.1`. Phase 2S has an annotated portfolio release tag,
  `v0.5-portfolio-demo`, pointing to
  `cadd587c563d4c0af7eabece190b13a1dcdec899` after Phase 2S contract
  hardening and docs-only release polish.

- **Phase 2T:** docs-only portfolio demo walkthrough / reviewer guide in branch
  `codex/phase-2t-portfolio-demo-walkthrough`. It adds
  `docs/demo_walkthrough.md` plus minimal reviewer links/status wording in
  README, project-positioning, handoff, and governance docs. It changes no
  runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON/schema behavior, provider behavior, deterministic analyzer rules,
  example-pack behavior, custom upload behavior, Python source code, or tests.
  JSON schema remains `2m.1`. Phase 2T implementation commit:
  `a4a58ff72bee248f5d0ee8e499e35aa5511ee716`. Phase 2T has been
  fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result:
  `cadd587..a4a58ff main -> main`. No Phase 2T tag has
  been created.

- **Phase 3A:** docs-only product roadmap / decision memo planning slice
  in branch `codex/phase-3a-product-roadmap-planning`. It adds
  `docs/phase3_planning.md` and updates `README.md`, `AGENTS.md`, and
  this handoff to record post-`v0.5` Phase 3 planning, candidate tracks,
  explicit non-goals, and the recommended first future Phase 3
  implementation slice. It changes no runtime behavior, CLI behavior,
  Streamlit behavior, report output, JSON/schema behavior, provider
  behavior, deterministic analyzer behavior, example-pack behavior, custom
  upload behavior, Python source code, or tests. JSON schema remains
  `2m.1`. Phase 3A implementation commit:
  `5ec83a50eee9938cf2c76745118f877606fd8049`. Phase 3A has been
  fast-forward merged into `main` and pushed to `origin/main`; push result:
  `53b3c67..5ec83a5 main -> main`. No Phase 3A tag has been created.
- **Phase 3B-A1:** docs/template-only manual research packet format contract
  for future human-prepared, bounded, offline, source-labeled inputs. It adds
  `docs/research_packet_format.md` and light links/status wording in README,
  Phase 3 planning, architecture, positioning, demo walkthrough, governance,
  and handoff docs. It distinguishes observed source facts, user-supplied
  project context, analyst notes, and analysis/inference outputs; maps packet
  notes to the existing competitor CSV and player-feedback TXT workflow; and
  includes a human review checklist that is not input quality scoring, upload
  diagnostics, validation scoring, or dataset readiness scoring. It changes no
  runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON/schema behavior, provider behavior, deterministic analyzer behavior,
  example-pack behavior, custom upload behavior, Python source code, or tests.
  JSON schema remains `2m.1`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 80 passed tests,
  and `git diff --check`. Phase 3B-A1 implementation commit:
  `a71671e065e650dd80398fa67fa764ac440e5d2f`. Phase 3B-A1 has been fast-forward
  merged into `main` and pushed to `origin/main`; implementation push result:
  `4e81502..a71671e main -> main`. No Phase 3B-A1 tag has been created.
- **Phase 3B-A2:** docs-only evaluation / acceptance framework hardening in
  branch `codex/phase-3b-a2-acceptance-framework`. It adds
  `docs/phase3_acceptance_framework.md` and light links/status wording in
  README, Phase 3 planning, research packet format, architecture, positioning,
  demo walkthrough, governance, and handoff docs. It defines reviewer checks
  for future slices covering evidence citation coverage, resolved `cmp-*` /
  `fb-*` references, boundary classifications, Markdown structure, JSON `2m.1`
  export expectations, `analysis_trace`, `executive_snapshot`,
  `evidence_audit`, runtime boundaries, documentation updates, quality gates,
  explicit non-goals, and reviewer decision outcomes. It changes no runtime
  behavior, CLI behavior, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, deterministic analyzer behavior, example-pack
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

- **Phase 3C-A1:** feedback source metadata support in branch
  `codex/phase-3c-a1-feedback-source-metadata`. It adds bounded
  player-feedback CSV support for
  `source_label,source_url,source_type,feedback`, preserves the existing
  `<source label><TAB><feedback>` TXT path, preserves stable TXT-derived `fb-*`
  IDs when metadata is absent, renders optional `source_url` and `source_type`
  metadata in the evidence register, adds a feedback CSV starter template and
  Streamlit **Custom upload** support, keeps the CLI `custom` path compatible
  with feedback TXT or CSV files, and bumps JSON schema to `3c.1`. It changes no
  provider behavior, deterministic analyzer rules, example-pack behavior,
  packet import/parsing/validation behavior, source scoring, upload diagnostics,
  dataset readiness scoring, persistence, live scraping, or production
  infrastructure. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 90 passed tests, and
  `git diff --check`. Phase 3C-A1 implementation commit:
  `7ca16770c0c7175458f86ec04ef17cb303dc9d9b`. Phase 3C-A1 has
  been fast-forward merged into `main` and pushed to `origin/main`;
  push result: `102acb8..7ca1677 main -> main`. No Phase 3C-A1 tag has been
  created; `v0.5-portfolio-demo` was not moved and remains the latest tagged
  portfolio-ready release.
- **Phase 3C-A2:** source register / evidence register upgrade completed on
  2026-07-03 in branch `codex/phase-3c-a2-source-register`. It derives deterministic Source register
  rows from already normalized competitor and player-feedback evidence source
  metadata, renders the register in Markdown and Streamlit after the evidence
  audit and before the evidence register, exports top-level JSON
  `source_register` rows, and bumps JSON schema to `3c.2`. It changes no CLI
  arguments, provider behavior, deterministic analyzer rules, example-pack
  behavior, custom upload fields, packet import/parsing/validation behavior,
  source credibility scoring, source ranking, upload diagnostics, validation
  scoring, dataset readiness scoring, persistence, live scraping, or production
  infrastructure. Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest` reporting
  92 passed tests, `git diff --check` with LF/CRLF working-copy warnings only,
  and CLI smoke checks for `examples list`, `examples run hades`, and
  `examples run trails-first-chapter`. Implementation commit: `37546ebe0941bffc639b29c7faf45b98278e59f9`.
  Phase 3C-A2 has been fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result: `eaec06d..37546eb  main -> main`. Current JSON
  schema is `3c.2`. No Phase 3C-A2 tag has been created;
  `v0.5-portfolio-demo` was not moved and remains the latest tagged
  portfolio-ready release.
- **Phase 3C-A4:** optional competitor source-type metadata parity implemented on
  2026-07-03 in branch `codex/phase-3c-a4-competitor-source-type`. It accepts
  old 7-column competitor CSVs unchanged and also accepts optional `source_type`,
  preserves supplied competitor source type metadata on normalized `cmp-*`
  records, excludes `source_type` from `cmp-*` ID hashing, renders/exports
  competitor source type through the existing Source register, updates the
  competitor CSV starter template, and bumps JSON schema to `3c.3`. It changes
  no CLI arguments, provider behavior, analyzer rules, example-pack behavior,
  packet import/parsing/validation behavior, source credibility scoring, source
  ranking, upload diagnostics, validation scoring, dataset readiness scoring,
  persistence, live scraping, or production infrastructure. Verification passed
  with `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests,
  `git diff --check`, CLI smoke checks for `examples list`,
  `examples run hades`, `examples run trails-first-chapter`, a custom CLI
  source-type smoke,
  and manual JSON/Markdown inspection. Phase 3C-A4 implementation commit:
  `386c6d4f668865c5fcf9b3e0c9552ef9321852f2`. Phase 3C-A4 post-commit
  docs/status correction commit:
  `e3c3a59568f73ad76c7a69fed9ec31006a03ca26`. Phase 3C-A4 has been
  fast-forward merged into `main` and pushed to `origin/main`; first push
  result: `1512726..e3c3a59  main -> main`. Current JSON schema is `3c.3`.
  No Phase 3C-A4 tag has been created; `v0.5-portfolio-demo` was not moved
  and remains the latest portfolio-ready tag.
- **Phase 3D-A0:** docs-only productization roadmap repositioning completed on
  2026-07-03 in branch `codex/phase-3d-a0-productization-roadmap`.
  It clarifies that the project can evolve beyond a portfolio-only demo toward
  a real Game Market Intelligence / Research Agent while preserving the current
  bounded offline / manually supplied runtime, marks early MVP planning sections as
  historical planning context rather than runtime permission, and keeps future
  crawler architecture, source adapters, source freshness tracking, persistence,
  backend/API separation, and production deployment as roadmap/planning
  directions only. It changes no runtime behavior, CLI behavior, Streamlit
  behavior, report output, JSON/schema behavior, provider behavior, analyzer
  rules, Python source code, tests, crawler/source adapter behavior,
  persistence, backend/API, production deployment, or tags. JSON schema remains
  `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests after
  rerunning outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 3D-A0 implementation/docs commit:
  `ca95ab43021a2c33e8d820accb3239c8349f0215`. Phase 3D-A0 has been
  fast-forward merged into `main` and pushed to
  `origin/main`; first push result: `a2e9927..ca95ab4 main -> main`. No
  Phase 3D-A0 tag has been created; `v0.5-portfolio-demo` was not moved
  and remains the latest portfolio-ready tag.

- **Phase 3D-A1:** docs-only manual research packet workflow consolidation
  completed on 2026-07-03 in branch
  `codex/phase-3d-a1-research-packet-workflow`. It adds
  `docs/research_packet_workflow.md` and light links/status wording to clarify
  how real manually gathered research material moves through a human-prepared
  packet, human review, conversion into current competitor CSV plus feedback
  TXT/CSV inputs, current bounded runtime, Source register / Evidence audit /
  Evidence register review, and report acceptance review. It changes no runtime
  behavior, CLI behavior, Streamlit behavior, report output, JSON/schema
  behavior, provider behavior, analyzer rules, Python source code, tests, source
  adapter/crawler behavior, persistence, backend/API, production deployment, or
  tags. JSON schema remains `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests, and
  `git diff --check`. Phase 3D-A1 implementation commit:
  `1209514eab99fcea685f628ca6a11bfcf3420d76`. Phase 3D-A1 has been
  fast-forward merged into `main` and pushed to `origin/main`; first push
  result: `9d481a3..1209514 main -> main`. No Phase 3D-A1 tag has been
  created; `v0.5-portfolio-demo` was not moved and remains the latest
  portfolio-ready tag.

- **Phase 3D-A2:** docs-only manual research packet showcase closure completed
  on 2026-07-03 in branch `codex/phase-3d-a2-manual-packet-showcase`. It adds
  `docs/manual_research_packet_showcase.md` and light links/status wording to
  demonstrate the reviewer-facing bridge from human-prepared packet to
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

- **Phase 4-A0:** docs-only data source strategy planning completed on
  2026-07-04 in branch `codex/phase-4-a0-data-source-strategy`. It adds
  `docs/phase4_data_source_strategy.md` and light links/status wording to define
  future source categories, allowed collection modes, conceptual source
  lifecycle, compliance and safety boundaries, relationship to the manual
  research packet workflow, and future connector contract prerequisites. It
  changes no runtime behavior, CLI behavior, Streamlit behavior, report output,
  JSON/schema behavior, provider behavior, analyzer rules, example-pack
  behavior, custom upload behavior, Python source code, tests, crawler/source
  adapter behavior, URL fetching/validation, source freshness tracking, scoring,
  diagnostics, packet import/parsing/validation, persistence, backend/API,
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

- **Phase 4A-A1:** docs-only source connector contract and source collection
  policy planning completed on 2026-07-04 in branch
  `codex/phase-4a-a1-source-connector-contract-policy`. It adds
  `docs/source_connector_contract.md` and light links/status wording to define
  future connector/review fields, source collection policy principles, allowed
  collection mode categories, human review states, exclusion states, evidence
  mapping policy, compliance and safety boundaries, future implementation
  prerequisites, and explicit non-goals. It changes no runtime behavior, CLI
  behavior, Streamlit behavior, report output, JSON/schema behavior, provider
  behavior, analyzer rules, templates, example packs, screenshots, Python source
  code, tests, crawler/source connector behavior, URL fetching/validation,
  source freshness tracking, scoring, diagnostics, packet import/parsing/
  validation, persistence, backend/API, Docker/FastAPI, deployment, or tags.
  JSON schema remains `3c.3`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests after
  rerunning outside the Windows temp-directory sandbox permission issue, and
  `git diff --check`. Phase 4A-A1 implementation/docs commit:
  `6be1a414987dbe6d3bafee6faa87c9d25e1cd87d`. Phase 4A-A1 has been
  fast-forward merged into `main`; merge result: `3f97406..6be1a41`. It has
  been pushed to `origin/main`; first push result:
  `3f97406..6be1a41 main -> main`. No Phase 4A-A1 tag has been created,
  moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not moved.

- **Phase 4A-A2:** docs-only source-specific connector readiness checklist
  planning completed on 2026-07-04 in branch
  `codex/phase-4a-a2-source-readiness-checklist`. It adds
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

- **Phase 4A-A3:** docs-only Steam / store page source-family feasibility
  planning completed on 2026-07-04 in branch
  `codex/phase-4a-a3-steam-store-feasibility`. It adds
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

- **Phase 4A-A4:** docs-only SteamDB / third-party Steam-derived source-family
  feasibility planning completed on 2026-07-04 in branch
  `codex/phase-4a-a4-steamdb-third-party-feasibility`. It adds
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

- **Phase 4A-A5:** completed on 2026-07-04 in branch
  `codex/phase-4a-a5-source-compliance-casebook` as a docs-only source
  compliance casebook / source-family feasibility template refinement. It adds
  `docs/source_compliance_casebook.md` and light documentation references/status
  wording to distill reusable source-family decision patterns, a compact source
  compliance casebook, and a copyable future source-family feasibility template.
  It changes no runtime behavior, Python source, tests, runtime/upload templates,
  example packs, screenshots, CLI, Streamlit, report output, JSON export shape,
  JSON/schema behavior, provider behavior, analyzer rules, source connector
  behavior, crawler/scraper behavior, SteamDB support, third-party source
  support, Steam API integration, SteamKit support, URL fetching/validation,
  source freshness tracking, scoring, diagnostics, packet import/parsing/
  validation, persistence, backend/API, Docker/FastAPI, deployment, or tags.
  JSON schema remains `3c.3`. Phase 4A-A5 implementation/docs commit:
  `537b0734f8ac8a68f984b45355c112601f519cba`. Phase 4A-A5 has been fast-forward merged into `main`
  from:
  `5b4a1facd08c9902dd7bd20d72b49234be25ef95`
  to:
  `537b0734f8ac8a68f984b45355c112601f519cba`
  and pushed to `origin/main`; first push result:
  `5b4a1fa..537b073 main -> main`. Latest `main` before this post-push
  docs/status correction: `537b0734f8ac8a68f984b45355c112601f519cba`. No Phase 4A-A5 tag has been
  created, moved, deleted, recreated, or pushed; `v0.5-portfolio-demo` was not
  moved and still peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- **Phase 4A-A6:** completed on 2026-07-05 in branch
  `codex/phase-4a-a6-official-api-steamkit` as a docs-only official Steam API
  / SteamKit source-family feasibility planning slice. It adds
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
- **Phase 4B-A0:** completed on 2026-07-05 in branch
  `codex/phase-4b-a0-productionization-architecture-boundary` as a docs-only
  productionization architecture boundary planning slice. It adds
  `docs/productionization_architecture_boundary.md` and light documentation
  references/status wording to define future-only productionization layers,
  conceptual persistence, conceptual backend/API boundaries, source
  connector/crawler entry after compliance and separate approval, separation
  of secrets/private data/raw source material/review states/normalized
  evidence, future sequencing, and schema/export/testing/documentation gates.
  It changes no runtime behavior, Python source, tests, runtime/upload
  templates, example packs, screenshots, CLI, Streamlit, report output, JSON
  export shape, JSON/schema behavior, provider behavior, analyzer rules,
  persistence, backend/API, Docker/FastAPI, deployment, source connectors,
  crawlers, URL fetching/validation, source freshness tracking, scoring,
  diagnostics, packet import/parsing/validation, background jobs, auth, or
  tags. JSON schema remains `3c.3`. Phase 4B-A0 implementation/docs commit:
  `38bd8acc2933c7bcbff5fb953a66d549123970a8`. Phase 4B-A0 has been fast-forward merged
  into `main`; merge result: `Updating 9b8bbb2..38bd8ac` / `Fast-forward`.
  It has been pushed to `origin/main`; first push result: `9b8bbb2..38bd8ac main -> main`. At
  the time of this post-push status update, local `main`, local
  `origin/main`, and remote `origin/main` all pointed to
  `38bd8acc2933c7bcbff5fb953a66d549123970a8` before the docs/status correction commit. No
  Phase 4B-A0 tag has been created, moved, deleted, recreated, or pushed;
  `v0.5-portfolio-demo` was not moved and still
  peels to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- **Phase 4B-A1:** completed on 2026-07-05 in branch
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

- **Phase 4B-A2:** completed on 2026-07-05 in branch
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
- **Phase 4B-A3:** completed on 2026-07-05 in branch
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
- **Phase 4B-A4:** completed on 2026-07-05 as a docs-only local persistence
  storage design decision / implementation-scope proposal after Phase 4B-A3. It
  adds `docs/local_persistence_storage_design_decision.md` and light
  documentation references/status wording to recommend local single-user
  filesystem JSON with input references only as the safest first future
  implementation candidate, define storage root and path policy, conceptual
  storage-internal records, retained objects v1, input reference versus copied
  input policy, run history and export snapshots, deletion behavior,
  failure/recovery/migration policy, schema/export impact, testing readiness,
  documentation readiness, approval outcome, and explicit non-goals. It changes
  no runtime behavior, Python source, tests, CLI, Streamlit, report output, JSON
  export shape, JSON/schema behavior, provider behavior, analyzer rules,
  persistence implementation, storage layers, project repository implementation,
  filesystem JSON code, SQLite, project save/load behavior, backend/API,
  Docker/FastAPI, deployment, source connectors, crawlers, URL
  fetching/validation, source freshness tracking, scoring, diagnostics, packet
  import/parsing/validation, provider expansion, runtime/upload templates,
  screenshots, example packs, or tags. JSON schema remains `3c.3`; mock remains
  the default. Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest` reporting
  100 passed tests after rerunning outside the Windows temp-directory sandbox
  permission issue, and `git diff --check`. Phase 4B-A4 implementation/docs
  commit: `748691e9b0a98f0818be7a8a7ec81eb820bf523a`. Phase 4B-A4 has been fast-forward merged into `main`;
  merge result: `Updating d6c5a4a..748691e` / `Fast-forward`. It has been
  pushed to `origin/main`; first push result: `d6c5a4a..748691e main -> main`.
  Phase 4B-A4 post-push docs/status correction commit and latest main at
  completion: `662053d3017ff28ed36522054e008e71837e8c9c`. After the second push, final local `main`,
  local `origin/main`, and remote `origin/main` all pointed to
  `662053d3017ff28ed36522054e008e71837e8c9c`. No Phase 4B-A4 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`. Phase 4B-A4 does not approve a runtime persistence
  implementation or any other runtime implementation slice.
- **Phase 4B-B1:** completed on 2026-07-05 in branch
  `codex/phase-4b-b1-local-json-storage` as the explicitly approved minimal
  reference-only filesystem JSON storage foundation. It adds
  `src/game_market_intel/storage/__init__.py`,
  `src/game_market_intel/storage/errors.py`,
  `src/game_market_intel/storage/models.py`,
  `src/game_market_intel/storage/local_json.py`, and
  `tests/unit/test_local_json_storage.py`. The storage records are internal
  manifest/run version `1` records, separate from public JSON schema `3c.3`, and
  support explicit-root project manifest create/read/delete plus storage-internal
  run add/read/delete with atomic JSON writes, reference-only input retention,
  safe `analysis_trace`-style metadata, malformed-record rejection, future-version
  rejection, and path-safe storage errors. This slice keeps Markdown report
  output, public JSON export shape/schema `3c.3`, Streamlit behavior, CLI
  behavior, provider behavior, analyzer rules, example packs, source connectors,
  crawlers, backend/API behavior, deployment, copied raw inputs, and tags
  unchanged. Verification passed with `python -m ruff format --check .`,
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

- **Phase 4B-B2:** completed on 2026-07-05 in branch
  `codex/phase-4b-b2-project-service-boundary` as the explicitly approved
  internal project persistence service boundary over Phase 4B-B1 storage. It
  adds `src/game_market_intel/services/projects.py` with typed internal request
  objects and a thin `ProjectPersistenceService` facade for project manifest
  create/read/list/delete and storage-internal run add/read/list/delete. It also
  adds `tests/unit/test_project_service.py` for offline boundary and leakage
  coverage covering facade CRUD, reference-only input metadata, raw-byte
  rejection, public export/report isolation, typed storage error propagation,
  path-safe service-level errors, and Streamlit/CLI independence. This slice
  keeps Markdown report output, public JSON export shape/schema `3c.3`,
  Streamlit behavior, CLI behavior, provider behavior, analyzer rules, example
  packs, source connectors, crawlers, backend/API behavior, deployment, copied
  raw inputs, generated export snapshots, project save/load UX, and tags
  unchanged. Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, targeted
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

- **Phase 4B-C0:** completed on 2026-07-05 in branch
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

- **Phase 4B-C1:** completed on 2026-07-05 in branch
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

- **Phase 4B-C2:** completed on 2026-07-06 in branch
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

- **Phase 4B-C3:** completed on 2026-07-06 in branch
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

- **Phase 4B-D0:** completed on 2026-07-06 in branch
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

- **Phase 4B-D1:** completed on 2026-07-07 in branch
  `codex/phase-4b-d1-sources-budget-policy` as a docs-only documentation
  consolidation and ChatGPT Project Sources budget policy slice. It adds
  `docs/source_intake_planning_index.md` as a compact source-intake planning
  index, adds durable Project Sources budget policy to `AGENTS.md` and this
  handoff, and adds light cross-links or relationship notes in `README.md`,
  `docs/architecture.md`, `docs/demo_walkthrough.md`,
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

- **Phase 4B-D2:** completed on 2026-07-07 as docs-only CLI persistence
  reviewer polish after D1. It refines reviewer-facing guidance in `README.md`
  and `docs/demo_walkthrough.md` for the existing C2/C3 `custom
  --save-project --project-storage-root <path>` plus `projects
  list/show/delete` path, records the D0 Option C decision note in
  `docs/post_c3_persistence_productization_decision.md`, and updates D2 status
  wording in `AGENTS.md` and this handoff. It changes no Python source, tests,
  runtime behavior, CLI behavior, Streamlit behavior, Markdown report output,
  public JSON export shape/schema, provider behavior, analyzer rules, storage
  behavior, source connector/crawler behavior, backend/API behavior, deployment
  behavior, copied raw input retention, generated snapshot retention,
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

- **Post-D2 final status policy correction:** after Phase 4B-D2, a final D2
  status and Sources reminder policy correction was pushed to `origin/main` at
  `6e9cfc242b84dd677d7479951f1d0d5c35a35cf9` with commit title
  `Record D2 final status and Sources reminder policy`. Before the Phase 4B-D3
  branch started, `git fetch origin` and `git rev-parse origin/main` verified
  that fetched `origin/main` matched
  `6e9cfc242b84dd677d7479951f1d0d5c35a35cf9`; `git log --oneline -5 origin/main`
  showed that commit as the latest remote commit; `git tag -l`
  listed the existing tags only; and `git rev-list -n 1 v0.5-portfolio-demo`
  confirmed the portfolio tag still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- **Phase 4B-D3:** completed on 2026-07-07 in branch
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

- **Phase 4C-A0:** completed on 2026-07-07 in branch
  `codex/phase-4c-a0-steam-store-preapproval` as docs-only Steam/store source
  connector pre-approval planning after the Phase 4B-D3 status-authority sync
  baseline `3df8d7591fc3406f285f4b866ad5550333d2fee6`. It adds
  `docs/source_connector_preapproval_steam_store.md`, links it from
  `docs/source_intake_planning_index.md`, and records public Steam / store app
  pages as the selected first source family for Productization-first source
  connector pre-approval planning. It keeps SteamDB / third-party and official
  Steam API / SteamKit paths as comparison-only references. Phase 4C-A0
  implementation/docs commit:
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

- **Phase 4C-A1:** completed on 2026-07-07 in branch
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

- **Phase 4C-A2:** completed on 2026-07-07 in branch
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

- **Phase 4C-A3:** completed on 2026-07-07 in branch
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

- **Phase 4C-A4:** completed on 2026-07-07 in branch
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

- **Phase 4C-B0:** completed on 2026-07-08 in branch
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

- **Phase 4C-B1:** completed on 2026-07-08 in branch
  `codex/phase-4c-b1-source-candidate-lifecycle` as docs-only Source Candidate
  Lifecycle / Evidence Review Planning. It adds
  `docs/source_candidate_lifecycle_evidence_review_planning.md` and clarifies
  that source candidates are not accepted evidence; accepted evidence still
  means normalized current-pipeline `cmp-*` / `fb-*` evidence; human review
  state is conceptual planning vocabulary only; candidate mapping is manual and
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

- **Phase 4C-B2:** completed on 2026-07-08 in branch
  `codex/phase-4c-b2-assisted-manual-workbench` as docs-only Assisted Manual
  Source Intake / Review Workbench Planning. It adds
  `docs/assisted_manual_source_intake_review_workbench_planning.md` and
  describes a future assisted manual workbench concept for organizing source
  candidate notes/cards before any human conversion into the current competitor
  CSV or feedback TXT/CSV paths. It preserves the B1 boundary: source
  candidates are not accepted evidence, accepted evidence still means normalized
  `cmp-*` / `fb-*` evidence, review decisions are planning-only vocabulary,
  approval for mapping is not evidence acceptance, and current
  `source_register` and `evidence_audit` meanings remain unchanged. It changes
  no runtime behavior, Python source, tests, dependencies, CLI behavior,
  Streamlit behavior, Markdown report output, public JSON export shape/schema,
  provider behavior, analyzer behavior, storage behavior, source
  connector/crawler behavior, backend/API behavior, deployment behavior,
  persistence behavior, generated snapshot retention, copied raw input
  retention, or tag behavior. Current JSON schema remains `3c.3`; mock remains
  the default. Phase 4C-B2 implementation/docs commit:
  `12cfe59d5f3859cad3d509ef5c83ca37e9e54f8b`. Phase 4C-B2 has been
  fast-forward merged into `main`; merge result:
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

- **Phase 4C-C1:** completed on 2026-07-09 in branch
  `codex/phase-4c-c1-streamlit-local-persistence` as Streamlit Local Project
  Save/List/Delete MVP. It adds a Custom upload-only optional local project
  records panel after / alongside completed custom runs: explicit storage
  root, save current run metadata, list saved projects, view display-safe
  details, and delete storage-owned project records through
  `ProjectPersistenceService`. Stored records keep only title/context,
  display-safe browser-upload labels, input kind metadata, safe
  provider/schema/analysis-trace run metadata, and storage-owned IDs. It
  does not copy raw uploaded files, retain generated Markdown or JSON
  snapshots, load/rerun saved projects, change public Markdown/JSON exports,
  change schema `3c.3`, change mock-default behavior, add source connectors,
  add backend/API behavior, or touch tags. Phase 4C-C1 implementation commit:
  `e15be434f76cfd274baa49306b3ea681724373ad`. Phase 4C-C1 was fast-forward
  merged into `main` (`e1f2482..e15be43`) and pushed to `origin/main`;
  implementation push result: `e1f2482..e15be43 main -> main`. At the time
  of this post-push status update, local `main` and `origin/main` both
  pointed to `e15be434f76cfd274baa49306b3ea681724373ad` before the
  docs/status correction commit. Post-merge verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest --basetemp
  C:\tmp\gmi-pytest-4c-c1-post-merge` (141 passed), and
  `git diff --check`. No Phase 4C-C1 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels
  to `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- **Phase 4C-C2:** completed on 2026-07-09 in branch
  `codex/phase-4c-c2-local-records-ux-parity` as Streamlit/CLI Local Records UX
  Parity Hardening. It improves Streamlit Custom upload local project records
  wording, empty states, success/error guidance, and delete confirmation copy;
  aligns CLI save/list/show/delete terminology around explicit-root,
  completed-custom-run, display-safe metadata-only records; and adds focused
  offline regression coverage. It keeps `ProjectPersistenceService` as the only
  persistence boundary and changes no public Markdown/JSON export shape, no
  JSON schema (`3c.3`), no mock-default behavior, no provider/analyzer behavior,
  no source connector/backend/API behavior, and no tag state. It does not copy
  raw uploaded or CLI input files, retain generated Markdown/JSON snapshots, or
  add load/rerun behavior. Phase 4C-C2 implementation commit:
  `2b1d65fd317ee75f4a77ed85f01c9b3501eaac0f`. Phase 4C-C2 was fast-forward
  merged into `main` (`759396d..2b1d65f`) and pushed to `origin/main`; first
  push result: `759396d..2b1d65f main -> main`. At the time of this post-push
  status update, local `main`, local `origin/main`, and remote `origin/main` all
  pointed to `2b1d65fd317ee75f4a77ed85f01c9b3501eaac0f` before the docs/status
  correction commit. Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, targeted persistence/CLI/
  Streamlit tests with `--basetemp C:\tmp\gmi-pytest-4c-c2-followthrough-targeted`
  (59 passed after the sandbox `WinError 5` rerun), full `python -m pytest
  --basetemp C:\tmp\gmi-pytest-4c-c2-followthrough` (141 passed), and
  `git diff --check`. No Phase 4C-C2 tag has been created, moved, deleted,
  recreated, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

- **Phase 4C-C3:** completed on 2026-07-09 in branch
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

- **Phase 4C-C4:** completed on 2026-07-09 as CLI Custom Input Preview
  Parity. It adds non-interactive `custom-preview` for custom competitor CSV and
  player-feedback TXT/CSV file paths, reusing the existing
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

- **Phase 4C-C5:** complete and pushed to `origin/main` as Completed Custom Run
  Review Metadata. It adds optional display-safe custom input review metadata to
  completed Custom local project run records and displays it in Streamlit
  saved-record details and CLI `projects show`. Stored facts are limited to
  recognized input kinds, record counts, required competitor columns
  present/missing, optional source metadata status, source-label coverage counts,
  and supplied/missing project context field names. Older saved records without
  the optional field remain readable and display a not-stored state. It changes
  no public Markdown/JSON export shape, no JSON schema (`3c.3`), no mock-default
  behavior, no provider/analyzer behavior, no source-register/evidence-audit
  semantics, no source connector/backend/API behavior, and no tag state. It does
  not add load/rerun, full project management, raw input copying, generated
  Markdown/JSON snapshot retention, source candidates, source scoring,
  validation scoring, acceptance scoring, or dataset readiness scoring.
  Verification passed with `python -m ruff format --check .`, `python -m ruff
  check .`, `python -m mypy src`, full `python -m pytest --basetemp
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
- **Phase 4C-C6:** complete and pushed to `origin/main` as Streamlit Saved
  Custom Run Re-link / Re-upload Rerun MVP. Implementation commit
  `6a99f78a286b013d7aecf722464526e81deade89` was fast-forward merged into
  `main` with merge result `Updating 19e0c92..6a99f78` / `Fast-forward`; first
  push result was `19e0c92..6a99f78 main -> main`. It lets the Streamlit Custom
  upload local records panel restore display-safe title/context fields from a
  saved completed Custom record and show saved C5 input review metadata while
  still requiring fresh competitor CSV and feedback TXT/CSV uploads before rerun
  through the existing `run_custom_analysis()` path. Public Markdown/JSON
  exports remain unchanged; JSON schema remains `3c.3`; mock remains default;
  OpenAI remains optional and competitor-summary only. It does not add CLI
  load/rerun, automatic analysis from saved metadata, raw input copying,
  generated snapshots, public Markdown/JSON export changes, schema changes,
  source connectors, backend/API behavior, provider/analyzer changes, or tag
  actions. No Phase 4C-C6 tag has been created, moved, deleted, recreated, or
  pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.

### Current status after Phase 4C-C9 first push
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

The shell is a minimal Vite React + TypeScript app under `frontend/` with a
handwritten fetch client for only `GET /api/health`, `GET /api/examples`, and
`POST /api/examples/{example_id}/run`. It displays backend health, the checked-in
Hades/Trails examples catalogue, run state, safe envelope warnings/errors,
rendered Markdown, the current public JSON export object, safe
run/provider/schema metadata, and structured `analysis_trace`,
`executive_snapshot`, `evidence_audit`, and `source_register`; optional Markdown
and JSON downloads are client-side only from the current in-memory response.
Frontend tests mock `fetch` and cover health success/failure, catalogue render,
successful run rendering, warning/error envelopes, unknown-example API handling,
out-of-scope UI absence, and envelope separation.

Pre-commit verification passed with frontend typecheck, `10 passed` frontend
tests, the production frontend build, ruff format check, ruff lint, mypy,
full pytest (`170 passed, 1 warning`), and `git diff --check`. The sandboxed
Vitest and Vite build attempts hit `spawn EPERM`; outside-sandbox reruns
passed. The sandboxed pytest attempt reached `111 passed` and `59 errors`
because Windows denied the explicit basetemp and temporary-directory cleanup;
the outside-sandbox rerun with `C:\tmp\gmi-pytest-c9-followthrough` passed.
Post-merge verification on `main` again passed frontend typecheck, all 10
frontend tests, the production build, ruff format check, ruff lint, mypy, full
pytest with `C:\tmp\gmi-pytest-c9-post-merge` (`170 passed, 1 warning`), and
`git diff --check`. The primary `main` venv was refreshed from declared
dependencies after its first mypy attempt lacked FastAPI. Browser visual
automation was not run.

Phase 4C-C9 changes no backend endpoint, public Markdown report shape, public
JSON export shape, JSON schema, provider behavior, analyzer behavior, accepted
evidence semantics, `source_register` semantics, or `evidence_audit` semantics.
JSON schema remains `3c.3`; mock remains default; OpenAI remains optional and
competitor-summary only. C9 adds no custom upload API, custom input preview API,
project records API, C6 rerun API, run history, generated client, generated
snapshot retention, auth, Docker, deployment, source connector, crawler, URL
fetching/validation, source freshness tracking, source scoring, provider
expansion, analyzer expansion, accepted-evidence expansion, raw input retention,
or tag action. `v0.5-portfolio-demo` was not moved and still peels to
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

Preserve the current runtime baseline: bounded offline manual inputs,
Hades/Trails example packs, Phase 4C-C8 local examples backend wrapper, Phase
4C-C9 historical React examples shell, Phase 4C-C10A/C10A.1 backend custom
preview/run operations, Phase 4C-C10B v2 React Custom preview/run consumer,
custom competitor CSV and feedback TXT/CSV, Streamlit Custom upload input preview/review, CLI
`custom-preview` input review, optional project context, mock default, optional
OpenAI competitor-summary only, Markdown/JSON schema `3c.3`, `analysis_trace`,
`executive_snapshot`, `evidence_audit`, `source_register`, CLI C2 explicit-root
custom-run persistence, C1 Streamlit explicit-root custom-run project records,
C2 local-records UX/parity hardening, C5 display-safe completed-run input review
metadata, and C6 Streamlit saved-record context restoration for re-link /
re-upload reruns over those metadata-only local record surfaces.

Future runtime or implementation work must be scoped and explicitly approved
before code changes begin. Route 3 / D3 / 4C restrictions remain intact beyond
4C-A0/4C-A2 pre-approval path, 4C-A3 backend/API planning boundary, 4C-A4
docs-only reviewer/demo polish, 4C-B0 Source Intake / Evidence Review Layer
decision checkpoint, 4C-B1 source-candidate lifecycle planning, 4C-B2 assisted
manual source intake / review workbench planning, 4C-C7 Backend API / React
Frontend Contract Boundary Planning, the Phase 4C-C8 local examples wrapper,
the Phase 4C-C9 historical React examples shell, the Phase 4C-C10A/C10A.1
backend custom preview/run operations, the Phase 4C-C10B v2 React Custom
preview/run consumer, and the C1/C2/C5/C6 metadata-only and re-link / re-upload
persistence surfaces: do not add LangGraph, LangChain, LlamaIndex, vector
databases, Docker, broader React runtime beyond C10B v2, React project records
or C6 saved-record re-link/rerun, run history, generated clients, live scraping, crawler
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

Known tags:

- `v0.1-mvp`
- `v0.2-feedback-json`
- `v0.3-openai-provider`
- `v0.4-opportunities-risks` - Phase 2E portfolio-ready release, targeting
  `886fa413717bf91669f968a94a0e4e5fc0edee5d`
- `v0.5-portfolio-demo` - annotated Phase 2 portfolio-ready offline demo
  release after Phase 2S contract hardening and docs-only release polish,
  targeting `cadd587c563d4c0af7eabece190b13a1dcdec899`

The latest tagged portfolio-ready release is
  `v0.5-portfolio-demo`.
Phase 2F has been
completed, fast-forward merged into `main`, and pushed to `origin/main` at
`fc8d1c9730fcd4eb80f38cddb9355e291e786471`. No Phase 2F tag has been created.
Phase 2G has been completed, fast-forward merged into `main`, and pushed to
`origin/main` at `4a19039739653fcba93c86005519637bd37751f9`. No Phase 2G tag
has been created. Phase 2H added deterministic evidence audit / citation
coverage in implementation commit `155a74c`; JSON schema remains `2e.1`. No
Phase 2H tag has been created. Phase 2I added custom project context fields in
implementation commit `df572eead939b727607d225166f4cc235909f43a`; it has been
fast-forward merged into `main` and pushed to `origin/main`. JSON schema remains
`2e.1`. No Phase 2I tag has been created. Phase 2J has been completed in branch
`codex/phase-2j-recommendation-candidates` with implementation commit
`b4fd4f697295fa24b56c284512c4f69c7799b43e` and branch handoff/status commit
`d0bd6926d1d8ab1b9dad0b632cf582d29f7bf84c`. It has been
fast-forward merged into `main` and pushed to `origin/main`; latest `main`
commit before this post-push docs update was
`d0bd6926d1d8ab1b9dad0b632cf582d29f7bf84c`. The Phase 2J export schema was `2j.1`. No
Phase 2J tag has been created.

Phase 2K has been completed in branch
`codex/phase-2k-evidence-audit-json-export` as an export-contract parity slice:
it adds structured JSON `evidence_audit` rows derived from the already validated
evidence audit / citation coverage map, bumps JSON schema to `2k.1`, preserves
Markdown/Streamlit audit rendering, preserves CLI arguments, and does not change
provider scope. Phase 2K implementation commit:
`51b76403bfb5922fc0db11ae57ae257e85c80802`. Phase 2K branch status/docs
commit: `aab1049c59440375b9ed45b1559909f528f09dd9`. Phase 2K merge status
commit: `aecadf3baf4e3893777dbded20b75aab280a7789`. Phase 2K has been
fast-forward merged into `main`; the Phase 2K commits were pushed to
`origin/main` through `aecadf3baf4e3893777dbded20b75aab280a7789`. No Phase
2K tag has been created.

Phase 2L was implemented in branch `codex/phase-2l-executive-snapshot` as a
deterministic executive-snapshot slice: it adds top-level JSON
`executive_snapshot` export, Markdown/Streamlit/CLI display, and evidence-audit
snapshot rows derived from already validated opportunities/risks and
recommendation candidates; bumps JSON schema to `2l.1`; and preserves provider
scope. Phase 2L implementation commit:
`fd01ef4939ba70030395581f401487c0ac83b145`. Branch status/docs commit:
`85bc06d57534e0407eb35daabb3c7b44a0b257ab`. Local post-merge status/docs
commit and current pushed main commit:
`e6fddcbccb25b4f937faf5339c8d6101c2afa9b8`. Phase 2L has been
fast-forward merged into `main` and pushed to `origin/main`; push result:
`05dec19..e6fddcb main -> main`. No Phase 2L tag has been created. The
latest tagged portfolio-ready release is `v0.5-portfolio-demo`.

Phase 2M is implemented in branch
`codex/phase-2m-analysis-trace-json-export` as a structured export parity slice:
it adds top-level JSON `analysis_trace` metadata for the already-rendered
Markdown Analysis trace, bumps JSON schema to `2m.1`, preserves Markdown
rendering, preserves CLI arguments, keeps `evidence_audit` as citation coverage
only, and does not change provider scope. Phase 2M implementation commit:
`e777840`. Phase 2M has been fast-forward merged into local `main`. At the
time of this local merge-status update, Phase 2M had not yet been pushed to
`origin/main`. No Phase 2M tag has been created. Future sessions should
confirm current push/tag state separately.

Phase 2N is implemented in branch
`codex/phase-2n-cli-export-contract-regression` as a test-only quality slice:
it adds automated CLI/export contract regression coverage for CLI sample/custom
output paths, JSON `2m.1` contract checks, safe `analysis_trace` metadata,
confirmation that `analysis_trace` is not part of `evidence_audit`,
executive-snapshot citation resolution, `evidence_audit` resolved `cmp-*` /
`fb-*` IDs, and the default `mock` provider path. It changes only
`tests/integration/test_cli.py`, adds no user-facing capability, keeps JSON
schema `2m.1`, and preserves CLI usage, Streamlit behavior, Markdown output,
JSON/schema behavior, provider behavior, architecture, public positioning, and
run commands. Phase 2N implementation commit:
`a56a6042f95ba5b0da4fdc26e6cfb267fe42faa5`. Phase 2N docs/status commit
and current pushed main commit:
`58a6f49990c7909ba14d93c3c16e1a2ef35efd3e`. Implementation push result:
`90476af..a56a604 main -> main`. Docs/status push result:
`a56a604..58a6f49 main -> main`. No Phase 2N tag has been created. The latest
tagged portfolio-ready release is `v0.5-portfolio-demo`.

Phase 2O is implemented in branch
`codex/phase-2o-jrpg-remake-example-pack` as an offline example-pack slice:
it adds a checked-in `Trails in the Sky 1st Chapter` JRPG remake CSV/TXT input
pack under `data/examples/trails_first_chapter/`, documents how to run it via
the existing CLI `custom` command, and adds CLI regression coverage for valid
Markdown/JSON output. JSON schema remains `2m.1`; mock remains the default;
OpenAI remains optional and competitor-summary only; recommendation candidates,
executive snapshot, `analysis_trace`, and `evidence_audit` boundaries remain
unchanged. Phase 2O implementation commit:
`86bf08cdfb768cf08644f14ecfa1e69e1b12d459`. Phase 2O has been fast-forward merged into `main` and pushed to
`origin/main`; push result: `d289bf7..c1ad51f main -> main`. No Phase 2O tag has been
created.

Phase 2P is implemented as a Streamlit
discoverability slice: it changes **Bundled sample** into **Example pack** mode,
keeps Hades as the default selection, adds a Trails offline example selection
that reads the checked-in `data/examples/trails_first_chapter/` CSV/TXT files,
and continues to route analysis through the shared service. JSON schema remains
`2m.1`; CLI behavior, provider scope, deterministic analyzer rules, and custom
upload behavior remain unchanged. Phase 2P implementation commit and current
pushed main before this post-push docs correction:
`f0b5c3b6fba6c5cd3d7b819bdf0bf3571110fda9`. Phase 2P has
been fast-forward merged into `main` and pushed to `origin/main`; push
result: `22c4a68..f0b5c3b main -> main`. No Phase 2P tag has been created.

Phase 2Q is complete in branch
`codex/phase-2q-custom-upload-templates` as a small custom-upload helper slice:
it adds checked-in starter templates for the existing required competitor CSV
and player-feedback TXT formats and exposes them as download buttons only in
Streamlit **Custom upload** mode. The templates are format helpers, not upload
quality diagnostics, scoring, validation reports, or dataset readiness checks.
JSON schema remains `2m.1`; CLI behavior, provider scope, deterministic
analyzer rules, recommendation-candidate logic, executive-snapshot logic,
evidence-audit semantics, analysis-trace semantics, and Hades/Trails example
behavior remain unchanged. Phase 2Q implementation commit:
`ddd4d850dc34ab128ee058533445947e06d6eccf`.
Phase 2Q has been fast-forward merged into `main` and pushed to `origin/main`;
implementation push result: `cc269ed..ddd4d85 main -> main`. At the time
of this post-push
status update, local `main` and `origin/main` both pointed to
`ddd4d850dc34ab128ee058533445947e06d6eccf`
before the docs/status correction commit. No Phase 2Q tag has been created.

Phase 2R has been completed as a CLI parity slice for checked-in example packs:
it adds `python -m game_market_intel.cli examples list` and
`python -m game_market_intel.cli examples run <id>` with stable IDs `hades` and
`trails-first-chapter`, reuses the existing `examples.py` registry and service
routing, preserves existing `sample` and `custom` commands, keeps Streamlit
behavior unchanged, keeps JSON schema `2m.1`, and preserves provider/analyzer
boundaries. Phase 2R implementation commit:
`09be8d988ef0c5bb9556f60075c8004417949d6e`. Phase 2R has been fast-forward
merged into `main` and pushed to `origin/main`; implementation push result:
`9e153fa..09be8d9 main -> main`. No Phase 2R tag has been created. The latest
tagged portfolio-ready release is `v0.5-portfolio-demo`.

Phase 2S is complete in branch
`codex/phase-2s-report-export-contract-hardening` as a report/export contract
hardening slice. It adds `tests/integration/test_report_export_contract.py`
with service-level Hades and Trails example-pack regression coverage for
Markdown section order, required boundary/disclaimer language, JSON schema
`2m.1`, top-level `analysis_trace`, `executive_snapshot`, and `evidence_audit`,
resolved `cmp-*` / `fb-*` citations, recommendation-candidate and
executive-snapshot citation resolution, mock/offline metadata, and absence of
obvious secret-bearing export fields. It changes no runtime behavior, CLI
behavior, Streamlit behavior, report output, JSON/schema behavior, provider
behavior, or analyzer rules. Phase 2S implementation commit:
`62d23aa36e47d0ab395ee9970b5b42fa76e5badb`. Phase 2S has been fast-forward
merged into `main` and pushed to `origin/main`; implementation push result:
`4abd2ae..62d23aa main -> main`. Phase 2S docs/status correction commit and
latest `main` before this release-polish pass:
`19b64f6a6a09917a81d2b64ec9b5ab7329d4d20c`; docs/status push result:
`62d23aa..19b64f6 main -> main`. JSON schema remains `2m.1`. No Phase 2S-specific milestone tag
has been created. The latest tagged portfolio-ready release is
`v0.5-portfolio-demo`.

Phase 2S pre-commit and post-merge verification passed on 2026-07-02 with
`python -m ruff format --check .`, `python -m ruff check .`,
`python -m mypy src`, `python -m pytest` reporting 80 passed tests, and
`git diff --check`. Targeted pre-commit verification also passed with
`python -m pytest tests/integration/test_report_export_contract.py` reporting
4 passed tests and `python -m pytest tests/integration/test_cli.py` reporting
9 passed tests. Phase 2S docs/status correction commit:
`19b64f6a6a09917a81d2b64ec9b5ab7329d4d20c`; docs/status push result:
`62d23aa..19b64f6 main -> main`. No Phase 2S-specific milestone tag has been created. The latest
tagged portfolio-ready release is `v0.5-portfolio-demo`.

Confirm current Git branch and tag state separately in each future session.

## Current implemented workflow

```text
Bundled Hades sample CSV/TXT through the Streamlit example selector,
CLI `examples run hades`, CLI `sample`, or local FastAPI
`POST /api/examples/hades/run`
        or
Checked-in Trails JRPG remake example CSV/TXT through the Streamlit example
selector, CLI `examples run trails-first-chapter`, CLI `custom`, or local
FastAPI `POST /api/examples/trails-first-chapter/run`
        or
Custom title/context + bounded competitor CSV and feedback TXT/CSV uploads
or CLI file paths
    -> optional display-safe input preview/review in Streamlit or CLI `custom-preview`
    -> shared load and validation
    -> normalize into stable cmp-* and fb-* evidence IDs
    -> shared analysis service
    -> derive competitor comparison matrix from normalized competitor records
    -> select competitor-summary provider
         -> deterministic mock by default
         -> OpenAI only when explicitly configured
    -> validate competitor citations
    -> deterministic player-feedback theme analysis
    -> validate feedback citations
    -> deterministic opportunities/risks analysis
    -> validate opportunity/risk citations against cmp-* and fb-* evidence
    -> deterministic recommendation-candidate analysis
    -> validate recommendation-candidate citations against cmp-* and fb-* evidence
    -> deterministic executive snapshot derivation from validated outputs
    -> validate executive-snapshot citations against cmp-* and fb-* evidence
    -> derive evidence audit / citation coverage map from validated outputs
    -> derive source register from supplied source metadata on normalized evidence records
    -> render cited Markdown with user-supplied project context, executive snapshot, competitor matrix, recommendation candidates, evidence audit, and source register
    -> serialize validated JSON 3c.3 with structured analysis_trace, executive_snapshot, evidence_audit, source_register, and competitor/feedback source metadata
    -> display/download in Streamlit, write files from the CLI, or return through
       the Phase 4C-C8 local backend safe response/error envelope for checked-in examples
       and Phase 4C-C10A backend custom runs
```

The current Streamlit UI defaults to **Example pack** mode with **Hades bundled
sample** selected, also exposes **Trails in the Sky 1st Chapter offline example
pack**, and still accepts a project/game title, optional target market,
platforms, genre, audience, business question, competitor CSV with optional
`source_type`, and player-feedback TXT or CSV in **Custom upload** mode, with
starter template downloads for competitor CSV and feedback TXT/CSV formats.
The CLI supports named example-pack listing and runs for Hades and Trails, the
existing bundled-sample path, `custom-preview` for display-safe custom input
review before analysis, the existing `custom` command for explicit competitor
CSV and feedback TXT/CSV file paths, and equivalent optional context flags for
bounded custom runs. The Phase 4C-C8/C10A local FastAPI backend wrapper is a
thin delivery layer over the existing example registry, custom preview helper,
and shared service path. It is limited to checked-in example catalogue/run
operations plus backend-only custom preview/run operations for fresh multipart
uploads, and is not React, React Custom Analysis integration, a project records
API, run history, generated snapshot retention, deployment, or broader
backend/API behavior.

## Provider behavior

1. Mock mode is the default and requires no `.env`, API key, or network call.
2. OpenAI mode must be explicitly selected with typed local configuration.
3. Missing OpenAI configuration or provider failure produces an actionable
   error; the application does not silently switch to mock.
4. The OpenAI adapter summarizes only the bounded normalized competitor
   records. It does not browse, scrape, or collect live research.
5. Player-feedback themes, opportunities/risks, recommendation candidates, and
   the executive snapshot remain deterministic in both provider modes.
6. Recommendation candidates and the executive snapshot are not
   provider-generated and do not call OpenAI.
7. Automated tests use fake clients and do not call live APIs.

## Evidence and output contracts

- Competitor evidence IDs use the `cmp-*` prefix.
- Player-feedback evidence IDs use the `fb-*` prefix.
- Provider claims and feedback themes are validated against normalized evidence
  before report rendering or export.
- Opportunity/risk findings are validated against the union of normalized
  `cmp-*` and `fb-*` evidence before report rendering or export.
- Recommendation candidates are validated against the union of normalized
  `cmp-*` and `fb-*` evidence before report rendering or export.
- Executive snapshot items are validated against the union of normalized
  `cmp-*` and `fb-*` evidence before report rendering or export.
- Competitor comparison matrix rows are derived from normalized competitor
  records and display resolvable `cmp-*` evidence IDs.
- Evidence audit rows are derived from matrix rows, competitor-summary claims,
  player-feedback themes, opportunity/risk findings, recommendation candidates,
  and executive snapshot items after citation validation, and each audit
  citation resolves to normalized `cmp-*` or `fb-*` evidence.
- Source register rows are derived from supplied source metadata on normalized
  competitor and player-feedback evidence records, preserve resolved `cmp-*` and
  `fb-*` IDs, and remain separate from `evidence_audit`.
- Player themes, sentiment, opportunities, risks, recommendation candidates, and
  executive snapshot items are labeled as `analysis/inference`, not observed
  facts, GTM strategy, localization advice, market sizing, guaranteed business
  recommendations, or representative measurements.
- Custom project context is rendered as user-supplied scoping information, not
  observed market facts or external research.
- Markdown output includes an executive snapshot near the top of the report, an
  evidence audit and source register near the end, and an evidence register at
  the end.
- JSON output uses schema version `3c.3` and contains normalized inputs,
  including the existing target-game project context fields, optional competitor
  and player-feedback source metadata, analysis results, opportunities and risks,
  recommendation candidates, structured `analysis_trace`, structured
  `executive_snapshot`,
  structured `evidence_audit`, structured `source_register`, safe provider
  metadata, generation time, and rendered Markdown. The `analysis_trace` export
  contains safe reproducibility metadata already rendered in Markdown, including
  provider/model, prompt version, analyzer
  versions, and generation time; it is not evidence and is not included in
  `evidence_audit`. The executive snapshot is derived from already validated
  analysis outputs and supporting evidence; it does not use
  project context as evidence or introduce new market facts. The evidence audit
  export is a citation coverage map derived from already validated matrix rows
  and analysis outputs; it adds no new claims and is not input quality scoring,
  upload diagnostics, or dataset readiness scoring. The source register is
  derived source metadata grouping, not source credibility scoring, source
  ranking, upload diagnostics, validation scoring, or dataset readiness
  assessment. Project context remains represented through existing normalized
  game fields.
- JSON contracts do not contain fields for API keys, tokens, `.env` contents,
  or other credentials.

## Current architecture
The application is a modular monolith. Streamlit, the CLI, and the Phase 4C-C8 local
FastAPI backend wrapper are thin delivery layers over `run_sample_analysis()`,
`run_custom_analysis()`, and the small `examples.py` registry that routes named
examples to those service entry points.
Both delivery layers delegate to one typed orchestration core. Ingestion, custom
context validation, normalization, provider selection, evidence validation,
deterministic recommendation-candidate analysis, deterministic executive-snapshot
derivation, citation coverage rendering, report rendering, and export remain
separate modules with typed boundaries. Phase 4B-B1 storage records and the Phase
4B-B2 project persistence service facade remain storage-internal and are wired
to the Phase 4B-C2 CLI opt-in custom-run save plus `projects` list/show/delete
path and the Phase 4C-C1 Streamlit Custom upload metadata panel, not to project
load/rerun, full project management, generated snapshots, copied raw inputs, or
public exports.

See [docs/architecture.md](docs/architecture.md) for the current runtime flow.

## What is not implemented

The repository does not currently implement:

- a full project editor or unbounded arbitrary input;
- Streamlit project load/rerun behavior, CLI project load/rerun behavior, full
  project management, copied raw inputs, generated snapshots, or durable
  user-facing run history beyond the Phase 4B-C2 CLI metadata records and Phase
  4C-C1 Streamlit metadata panel;
- input quality scoring, upload quality diagnostics, or dataset readiness scoring;
- full strategy recommendations, GTM strategy, localization advice, or market sizing;
- live scraping or paid data integrations;
- LangGraph, LangChain, or LlamaIndex;
- a vector database or general-purpose RAG infrastructure;
- broader React runtime beyond the Phase 4C-C9 local examples shell, React
  Custom Analysis integration over the C10A custom endpoints, project records
  APIs, generated clients, Docker, broader backend/API behavior beyond the
  Phase 4C-C8 examples wrapper and Phase 4C-C10A backend custom operations, or
  production deployment;
- background jobs, scheduling, or notifications;
- multi-user authentication, roles, teams, or cloud synchronization.

Do not describe proposed or deferred items as current capabilities.

## Public documentation map

- `README.md`: public project overview, demo, setup, CLI usage, provider modes,
  and scope.
- `docs/architecture.md`: current runtime workflow, CLI example-pack routing,
  Phase 4C-C8 local backend examples-wrapper routing, Phase 4C-C10A custom
  preview/run backend routing, Phase 4C-C9 React examples-shell boundary,
  custom context handling, recommendation candidates, executive snapshot,
  structured evidence audit export, and module boundaries.
- `docs/sample_report.md`: canonical default-mock Markdown output example with
  the user-supplied project context section, executive snapshot, recommendation
  candidates, and evidence audit.
- `docs/assets/streamlit-demo.png`: default-mock UI screenshot.
- `docs/demo_walkthrough.md`: reviewer-oriented 5-8 minute portfolio demo path.
- `docs/source_intake_planning_index.md`: Phase 4B-D1 docs-only compact
  source-intake planning index and ChatGPT Project Sources entry point; it is
  not source collection, connector support, source scoring, report behavior, or
  runtime behavior.
- `docs/source_candidate_lifecycle_evidence_review_planning.md`: Phase 4C-B1
  docs-only source-candidate lifecycle and evidence review planning; it is not a
  candidate registry, runtime review queue, source connector, source scoring
  system, report/schema change, backend/API behavior, or runtime behavior.
- `docs/assisted_manual_source_intake_review_workbench_planning.md`: Phase
  4C-B2 docs-only assisted manual source intake / review workbench planning; it
  is not a runtime workbench, candidate registry, review queue, persistence
  layer, source connector, scoring system, report/schema change, backend/API
  behavior, or runtime behavior.
- `docs/source_family_steamdb_third_party_feasibility.md`: Phase 4A-A4
  docs-only SteamDB / third-party Steam-derived source-family feasibility
  planning context, not runtime source support.
- `docs/source_compliance_casebook.md`: Phase 4A-A5 docs-only source compliance
  casebook and reusable source-family feasibility template planning context, not
  runtime source collection, source scoring, URL validation, or connector
  support.
- `docs/source_family_steam_official_api_steamkit_feasibility.md`: Phase
  4A-A6 docs-only official Steam API / SteamKit source-family feasibility
  planning context, not official Steam API support, SteamKit support, API key
  handling, SDK dependencies, network behavior, or runtime source collection.
- `docs/productionization_architecture_boundary.md`: Phase 4B-A0 docs-only
  productionization architecture boundary planning context, not persistence,
  backend/API behavior, source connectors, crawler execution, deployment, or
  runtime behavior.
- `docs/backend_api_boundary_planning.md`: Phase 4C-A3 backend/API boundary
  planning context for a possible service wrapper over shared service concepts;
  it is now narrowly implemented by the Phase 4C-C8 examples wrapper and Phase
  4C-C10A/C10A.1 backend custom operations. Branch-local Phase 4C-C10B v2 is an
  uncommitted frontend-only consumer of those unchanged contracts. Independent
  findings-closure review is complete, and the user-performed manual browser
  smoke was reported passed; the slice is not merged or pushed. Project records
  APIs, generated clients, source connectors, deployment, schema changes, and
  broader backend/API behavior remain unapproved.
- `docs/backend_api_react_contract_boundary_planning.md`: Phase 4C-C7 React /
  backend contract planning context; Phase 4C-C8 implements the examples
  backend subset, Phase 4C-C9 implements the React examples shell, and Phase
  4C-C10A/C10A.1 implements backend-only custom operations. Branch-local Phase
  4C-C10B v2 implements the React Custom Analysis consumer locally without
  changing those backend contracts. It remains uncommitted; independent
  findings-closure review is complete, the user-performed manual browser smoke
  was reported passed, and the slice is not merged or pushed.
- `docs/local_project_persistence_planning.md`: Phase 4B-A2 docs-only local
  single-user project persistence planning context, not by itself Streamlit/CLI
  project persistence, project save/load behavior, project management UX,
  backend/API behavior, or public export behavior.
- `docs/local_persistence_implementation_readiness_checklist.md`: Phase 4B-A3
  docs-only local persistence implementation readiness checklist context, not by
  itself Streamlit/CLI project persistence, project save/load behavior, project
  management UX, backend/API behavior, or public export behavior.
- `docs/local_persistence_storage_design_decision.md`: Phase 4B-A4 docs-only
  local persistence storage design decision context that Phase 4B-B1 now
  implements only as a minimal internal storage foundation and Phase 4B-B2 now
  wraps with an internal service facade used by the Phase 4B-C2 CLI opt-in
  persistence path and Phase 4C-C1 Streamlit metadata panel, not project
  load/rerun, backend/API behavior, or public export behavior.
- `docs/local_project_persistence_ux_contract.md`: Phase 4B-C0 docs-only local
  project persistence UX contract planning for Streamlit or CLI exposure over
  the B1/B2 foundation; Phase 4B-C2 implements only the CLI custom-run save plus
  `projects` list/show/delete subset, and Phase 4C-C1 implements only the
  Streamlit Custom upload metadata panel, not load/rerun, generated snapshots,
  copied raw inputs, backend/API behavior, or public export behavior.
- `docs/post_c3_persistence_productization_decision.md`: Phase 4B-D0 docs-only
  post-C3 persistence/productization decision checkpoint after the C2 CLI
  persistence UX and C3 contract hardening; it compares next directions without
  approving runtime implementation. Phase 4B-D2 selects its Option C docs-only
  CLI persistence reviewer-polish path after D1.
- `docs/project-positioning.md`: interview framing, 60-second pitch, FAQ, and
  design trade-off framing.
- `AGENTS.md`: contributor contract, architecture guardrails, and approval gate.
- `PROJECT_HANDOFF.md`: primary continuation context and project status.

## Local setup and run

Requires Python 3.12 or 3.13.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Keep **Example pack** selected for the Streamlit demo, use the default **Hades
bundled sample**, or choose **Trails in the Sky 1st Chapter offline example
pack** to run the checked-in Trails pack without manual uploads. Select
**Custom upload** to download starter templates or provide a title, optional
project context fields, plus bounded CSV/TXT files. These paths display the
executive snapshot,
recommendation candidates, and the evidence audit from the shared service; JSON
downloads include structured `analysis_trace`, `executive_snapshot`, and
`evidence_audit`. Default execution should remain in mock mode. Use
`python -m streamlit` on Windows to avoid resolving an unrelated global
Streamlit installation.

The CLI uses the same application service and provider configuration:

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli examples run trails-first-chapter --markdown-out trails-first-chapter-report.md --json-out trails-first-chapter-report.json

# Backward-compatible explicit commands remain supported.
python -m game_market_intel.cli sample --markdown-out sample-report.md --json-out sample-report.json
python -m game_market_intel.cli custom-preview --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt
python -m game_market_intel.cli custom --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --genre "Action roguelike" --audience "Players interested in replayable combat and narrative progression" --business-question "What positioning signals and risks should be considered for a premium roguelike launch?" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json
```

## Quality gate

Run before merging any slice:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
git diff --check
```

The tests must remain offline. For Phase 2M, also review the
ingestion/service/report/UI/CLI diff and public documentation:

```powershell
git diff -- src/ tests/ README.md AGENTS.md PROJECT_HANDOFF.md docs/
```

Phase 2D verification passed on 2026-06-24: ruff format, ruff check, mypy,
36 offline tests, `git diff --check`, bundled/custom Streamlit checks, both
download controls, and actionable empty or malformed upload errors.

Phase 2E verification passed on 2026-06-26: ruff format, ruff check, mypy,
40 offline tests, `git diff --check`, generated sample-report comparison,
bundled/custom Streamlit testing acceptance with metrics `2/4/4/4`, and JSON
schema `2e.1`. Mock remains the default provider.

Phase 2F verification passed on 2026-06-27: ruff format, ruff check, mypy,
44 offline tests, `git diff --check`, manual CLI sample/custom acceptance,
manual JSON schema checks for `2e.1`, and targeted Streamlit bundled-sample
smoke. Mock remains the default provider. The Windows test environment may
print a non-failing temporary-directory cleanup warning after Streamlit tests;
use the process exit code as authoritative.

Phase 2G verification passed before merge: ruff format, ruff check, mypy,
46 offline tests, `git diff --check`, CLI sample/custom acceptance, Streamlit
bundled-sample startup check, and JSON schema `2e.1`. Phase 2G has been merged
and pushed; no Phase 2G tag has been created.

Phase 2H verification passed for implementation commit `155a74c`: ruff format,
ruff check, mypy, 47 offline tests, `git diff --check`, CLI sample/custom
acceptance, Streamlit startup check, Markdown evidence audit presence, and JSON
schema `2e.1` with no new evidence-audit export field. No Phase 2H tag has been
created.

Phase 2I verification passed on 2026-06-28: ruff format, ruff check, mypy,
50 offline tests, `git diff --check`, CLI sample/custom acceptance with optional
project context flags, manual JSON schema checks for `2e.1`, and confirmation
that custom context is represented through existing `normalized_inputs.game`
fields. Phase 2I implementation commit
`df572eead939b727607d225166f4cc235909f43a` has been fast-forward merged into
`main` and pushed to `origin/main`. Mock remains the default provider. No Phase
2I tag has been created. Future sessions should verify current branch and tag
state separately.

Phase 2J verification passed on 2026-06-29 in branch
`codex/phase-2j-recommendation-candidates`: `ruff format --check`, `ruff check`,
`mypy src`, 55 offline tests, `git diff --check`, CLI sample/custom acceptance
with recommendation candidates, manual JSON schema checks for `2j.1`, evidence
audit candidate-row checks, and confirmation that no OpenAI call is used for
recommendation candidates. A non-failing Windows temporary-directory cleanup
warning may appear after Streamlit tests; use the pytest exit code as
authoritative. Phase 2J implementation commit:
`b4fd4f697295fa24b56c284512c4f69c7799b43e`. Branch handoff/status commit:
`d0bd6926d1d8ab1b9dad0b632cf582d29f7bf84c`. After the fast-forward merge
into `main`, post-merge verification passed with `ruff format --check`,
`ruff check`, `mypy src`, 55 offline tests, `git diff --check`, and CLI
sample/custom smoke checks. The Phase 2J commits have been pushed to
`origin/main`; latest `main` commit before this post-push docs update was
`d0bd6926d1d8ab1b9dad0b632cf582d29f7bf84c`. No Phase 2J tag has been created.
Mock remains the default provider. Future sessions should verify current branch
and tag state separately.
Phase 2K verification passed on 2026-06-29 in branch
`codex/phase-2k-evidence-audit-json-export`: `ruff format --check`,
`ruff check`, `mypy src`, 56 offline tests, `git diff --check`, CLI
sample/custom acceptance, manual JSON schema checks for `2k.1`, non-empty
structured `evidence_audit` rows, Markdown evidence audit presence, and
confirmation that the default mock path remains credential-free. A non-failing
Windows temporary-directory cleanup warning may appear after Streamlit tests; use
the pytest exit code as authoritative. Phase 2K implementation commit:
`51b76403bfb5922fc0db11ae57ae257e85c80802`. Phase 2K branch status/docs
commit: `aab1049c59440375b9ed45b1559909f528f09dd9`.

After the Phase 2K fast-forward merge into local `main` at
`aab1049c59440375b9ed45b1559909f528f09dd9`, post-merge verification passed
with `.\.venv\Scripts\python.exe -m ruff format --check .`,
`.\.venv\Scripts\python.exe -m ruff check .`,
`.\.venv\Scripts\python.exe -m mypy src`,
`.\.venv\Scripts\python.exe -m pytest` reporting 56 passed tests, and
`git diff --check`. The Phase 2K commits were pushed to `origin/main` through
`aecadf3baf4e3893777dbded20b75aab280a7789`. No Phase 2K tag has been
created.

Phase 2L branch verification passed on 2026-06-30 in branch
`codex/phase-2l-executive-snapshot`: `ruff format --check`, `ruff check`,
`mypy src`, 62 offline pytest tests, `git diff --check` with LF/CRLF
working-copy warnings only, CLI sample smoke, CLI custom smoke, and manual
JSON/Markdown inspection confirming schema version `2l.1`, top-level
`executive_snapshot`, top-level `evidence_audit`, the Markdown Executive
snapshot section, resolved `cmp-*` / `fb-*` snapshot citations, and
`evidence_audit` coverage-map behavior. A known non-failing Windows
temporary-directory cleanup warning may appear after pytest; the exit code was
0. Phase 2L implementation commit:
`fd01ef4939ba70030395581f401487c0ac83b145`. Branch status/docs commit:
`85bc06d57534e0407eb35daabb3c7b44a0b257ab`.

After the Phase 2L fast-forward merge into local `main` at
`85bc06d57534e0407eb35daabb3c7b44a0b257ab`, post-merge verification passed
with `.\.venv\Scripts\python.exe -m ruff format --check .`,
`.\.venv\Scripts\python.exe -m ruff check .`,
`.\.venv\Scripts\python.exe -m mypy src`,
`.\.venv\Scripts\python.exe -m pytest` reporting 62 passed tests, and
`git diff --check`. Phase 2L was pushed to `origin/main` with result
`05dec19..e6fddcb main -> main`; current pushed main commit:
`e6fddcbccb25b4f937faf5339c8d6101c2afa9b8`. No Phase 2L tag has been
created.

Phase 2M branch verification passed on 2026-06-30 in branch
`codex/phase-2m-analysis-trace-json-export`: `python -m ruff format --check .`,
`python -m ruff check .`, `python -m mypy src`, `python -m pytest` reporting
62 passed tests, and `git diff --check`. Manual CLI sample/custom smoke checks
passed with the project venv, and manual JSON/Markdown inspection confirmed
schema `2m.1`, top-level `analysis_trace`, top-level `executive_snapshot`,
top-level `evidence_audit`, no `analysis_trace` rows in `evidence_audit`, no
credential/path/raw-provider markers, and unchanged Markdown report sections.
Phase 2M implementation commit: `e777840`. Phase 2M has been fast-forward
merged into local `main`. At the time of this local merge-status update,
Phase 2M had not yet been pushed to `origin/main`. No Phase 2M tag has been
created. Future sessions should confirm current push/tag state separately.

Phase 2N verification passed on 2026-06-30 in branch
`codex/phase-2n-cli-export-contract-regression`: `python -m ruff format --check .`,
`python -m ruff check .`, `python -m mypy src`, `python -m pytest`
reporting 62 passed tests, and `git diff --check`. The automated regression
coverage validates CLI sample/custom output paths, JSON `2m.1` contract checks,
safe `analysis_trace` metadata, `analysis_trace` exclusion from
`evidence_audit`, executive-snapshot citation resolution, `evidence_audit`
resolved `cmp-*` / `fb-*` IDs, and the default `mock` provider path. Phase 2N
implementation commit: `a56a6042f95ba5b0da4fdc26e6cfb267fe42faa5`.
Phase 2N docs/status commit and current pushed main commit:
`58a6f49990c7909ba14d93c3c16e1a2ef35efd3e`. Implementation push result:
`90476af..a56a604 main -> main`. Docs/status push result:
`a56a604..58a6f49 main -> main`. No Phase 2N tag has been created.

Phase 2O verification passed on 2026-06-30 in branch
`codex/phase-2o-jrpg-remake-example-pack`: `python -m ruff format --check .`,
`python -m ruff check .`, `python -m mypy src`, `python -m pytest` reporting
63 passed tests, targeted CLI integration tests, manual Trails CLI smoke, manual
JSON/Markdown inspection, and `git diff --check`. JSON schema remains `2m.1`; no
Phase 2O tag has been created. Phase 2O merge-status docs commit:
`c1ad51ffbcee0fe44acd5a7e3dac29ac51ce3b9e`. Phase 2O push result: `d289bf7..c1ad51f main -> main`.

Phase 2P verification passed on 2026-07-01:
`python -m ruff format --check .`, `python -m ruff check .`, `python -m mypy src`,
`python -m pytest` reporting 67 passed tests after rerunning outside the sandbox
to avoid local temp-directory permission failures, targeted Streamlit
Hades/Trails/custom smoke coverage, example-helper coverage, and `git diff --check`
with LF/CRLF working-copy warnings only. JSON schema remains `2m.1`.
Phase 2P implementation commit and current pushed main before this post-push
docs correction: `f0b5c3b6fba6c5cd3d7b819bdf0bf3571110fda9`. Phase 2P
has been fast-forward merged into
`main` and pushed to `origin/main`; push result: `22c4a68..f0b5c3b main -> main`. No Phase 2P
tag has been created.

Phase 2Q verification passed on 2026-07-01 in branch
`codex/phase-2q-custom-upload-templates`: `python -m ruff format --check .`,
`python -m ruff check .`, `python -m mypy src`, `python -m pytest` reporting
71 passed tests after rerunning outside the sandbox to avoid local
temporary-directory permission failures, targeted template/Streamlit smoke
coverage, and `git diff --check`. JSON schema remains `2m.1`; mock remains the
default provider; OpenAI remains optional and competitor-summary only. Phase 2Q
implementation commit: `ddd4d850dc34ab128ee058533445947e06d6eccf`.
Phase 2Q has been fast-forward merged
into `main` and pushed to `origin/main`; implementation push result:
`cc269ed..ddd4d85 main -> main`. No Phase 2Q tag has been created.

Phase 2R pre-commit and post-merge verification passed on 2026-07-02 with
`python -m ruff format --check .`, `python -m ruff check .`,
`python -m mypy src`, `python -m pytest` reporting 76 passed tests, and
`git diff --check`. Automated CLI/example registry regression coverage confirms
`examples list`, `examples run hades`, `examples run trails-first-chapter`,
unknown example ID handling, JSON schema `2m.1`, structured `analysis_trace`,
structured `executive_snapshot`, structured `evidence_audit`, and existing
`sample`/`custom` CLI compatibility. Phase 2R has been fast-forward merged into
`main` and pushed to `origin/main`; implementation push result:
`9e153fa..09be8d9 main -> main`. No Phase 2R tag has been created. The latest
tagged portfolio-ready release is `v0.5-portfolio-demo`.

## Security and privacy

- Never commit `.env` or credentials.
- Never include API keys, tokens, or private values in screenshots, reports,
  exported JSON, prompts, logs, or project sources.
- Treat imported text as untrusted data rather than instructions.
- Keep provider metadata limited to safe operational fields.
- Do not put private local machine paths in public documentation.

## Development and approval workflow

1. Read `AGENTS.md` and this handoff first.
2. Propose one bounded vertical slice with files, approach, risks, and
   verification commands.
3. Wait for explicit approval when the user requests a planning gate.
4. Preserve unrelated user changes in the worktree.
5. Keep the app runnable and the default mock path credential-free.
6. Review documentation before final handoff. At minimum review `AGENTS.md`,
   `PROJECT_HANDOFF.md`, `README.md`, `docs/architecture.md`,
   `docs/sample_report.md`, `docs/project-positioning.md`, and
   `docs/demo_walkthrough.md`.
7. Update affected docs in the same branch, or explicitly report why no
   documentation update is needed.
8. Review the diff and run ruff, mypy, pytest, `git diff --check`, and relevant
   manual checks.
9. Commit, merge, push, or tag only when separately requested.

A single user message may explicitly authorize a bundled Git follow-through
sequence, such as `commit + fast-forward merge + push + post-push status docs
correction`. When bundled follow-through is authorized, execute the actions in
factual order: implementation commit, fast-forward merge into `main`, push
`main`, then update `AGENTS.md` and `PROJECT_HANDOFF.md` with the true pushed
state, commit that docs/status correction, and push `main` again.
Documentation must never claim merge, push, tag, or docs/status correction
state before the corresponding action has actually happened. Tag actions remain
excluded unless explicitly authorized, and `v0.5-portfolio-demo` must not be
moved during ordinary Phase 3 work.

For future ChatGPT web conversations, prompts that ask Codex to finish a slice
with Git follow-through should name the intended sequence explicitly:
implementation commit, fast-forward merge into `main`, first push, post-push
status docs correction in `AGENTS.md` / `PROJECT_HANDOFF.md`, status correction
commit, and second push. This two-push follow-through is meant to keep local
branch state, pushed `origin/main`, and ChatGPT Project Sources aligned. It
applies only when the user explicitly authorizes commit / merge / push actions;
tag actions still require an exact tag name and separate explicit
authorization.

Documentation must be updated in the same branch when a slice changes CLI usage,
Streamlit behavior, report output, JSON/schema behavior, provider behavior,
architecture, public positioning, run commands, quality checks, or completed
milestone state. Documentation must not claim merge, push, or tag status before
those actions actually happened. Final Codex reports for implementation slices
must include a `Documentation updates` section listing changed docs and docs
reviewed without changes. Completed slice status should include the
implementation commit, merge/push/tag state if known, JSON schema version if
relevant, and verification results.

Phase 3D-A1 has been completed, fast-forward merged into `main`, and pushed to
`origin/main` through implementation commit
`1209514eab99fcea685f628ca6a11bfcf3420d76`. No further Phase 3 runtime
implementation slice is currently approved after Phase 3D-A1; future runtime
work must be scoped and explicitly approved before code changes begin.

## Interview positioning

The strongest positioning is:

**AI product + game-market intelligence + evidence-backed business analysis.**

Describe the project as AI-assisted development. The user controlled product
direction, scope, architecture constraints, acceptance criteria, review,
testing, Git workflow, and final delivery. Codex accelerated implementation but
did not independently define the product or acceptance bar.

Use [docs/project-positioning.md](docs/project-positioning.md) for the concise
60-second pitch, FAQ, and design trade-off framing.

## Future-session checklist

A future session should establish these facts before proposing work:

- Phase 1, Phase 2A, Phase 2B, documentation-only Phase 2C, custom-input
  Phase 2D, deterministic opportunity/risk Phase 2E, thin CLI Phase 2F,
  Phase 2G competitor matrix, Phase 2H evidence audit, Phase 2I custom
  project context fields, and Phase 2J recommendation candidates are complete
  in project history. Phase 2K structured evidence-audit JSON export is
  complete with implementation commit
  `51b76403bfb5922fc0db11ae57ae257e85c80802` and branch status/docs commit
  `aab1049c59440375b9ed45b1559909f528f09dd9` and merge status commit
  `aecadf3baf4e3893777dbded20b75aab280a7789`; it has been fast-forward merged
  into `main`, and the Phase 2K commits were pushed to `origin/main` through
  `aecadf3baf4e3893777dbded20b75aab280a7789`. No Phase 2K tag has been
  created. Phase 2J implementation commit is
  `b4fd4f697295fa24b56c284512c4f69c7799b43e` and branch handoff/status commit
  is `d0bd6926d1d8ab1b9dad0b632cf582d29f7bf84c`. Phase 2J has been
  fast-forward merged into `main` and pushed to `origin/main`; no Phase 2J tag
  has been created.
- Phase 2L executive snapshot implementation commit is
  `fd01ef4939ba70030395581f401487c0ac83b145`; branch status/docs commit is
  `85bc06d57534e0407eb35daabb3c7b44a0b257ab`; local post-merge status/docs
  commit and current pushed main commit is
  `e6fddcbccb25b4f937faf5339c8d6101c2afa9b8`. Phase 2L has been
  fast-forward merged into `main` and pushed to `origin/main`; no Phase 2L
  tag has been created.
- Phase 2M analysis-trace JSON export is implemented in branch
  `codex/phase-2m-analysis-trace-json-export`; it bumps the current JSON schema
  to `2m.1`, adds top-level `analysis_trace`, preserves Markdown/Streamlit/CLI
  behavior, keeps `evidence_audit` as citation coverage only, and has
  implementation commit `e777840`. Phase 2M has been fast-forward merged into
  local `main`. At the time of this local merge-status update, Phase 2M had
  not yet been pushed to `origin/main`. No Phase 2M tag has been created.
  Future sessions should confirm current push/tag state separately.
- Phase 2N CLI/export contract regression coverage is complete and pushed to
  `origin/main`. Phase 2N implementation commit:
  `a56a6042f95ba5b0da4fdc26e6cfb267fe42faa5`; docs/status commit and current
  pushed main commit: `58a6f49990c7909ba14d93c3c16e1a2ef35efd3e`. It is a
  test-only quality slice over `tests/integration/test_cli.py`; it automated
  CLI sample/custom output path checks, JSON `2m.1` contract checks, safe
  `analysis_trace` metadata checks, `analysis_trace`/`evidence_audit` boundary
  checks, executive-snapshot citation resolution, evidence-audit resolved
  `cmp-*` / `fb-*` ID checks, and default `mock` provider path checks. It did
  not change CLI usage, Streamlit behavior, Markdown output, JSON/schema
  behavior, provider behavior, architecture, public positioning, or run
  commands. Implementation push result was `90476af..a56a604 main -> main`;
  docs/status push result was `a56a604..58a6f49 main -> main`; no Phase 2N
  tag has been created.
- Phase 2O JRPG remake example pack is complete in branch
  `codex/phase-2o-jrpg-remake-example-pack` as an implementation. It adds
  `data/examples/trails_first_chapter/competitors.csv`
  and `player_feedback.txt`, documents the existing CLI `custom` command for the
  Trails example, and adds CLI regression coverage. JSON schema remains `2m.1`;
  no CLI arguments, Streamlit behavior, provider behavior, analyzer rules, or
  tags were added. Phase 2O implementation commit:
  `86bf08cdfb768cf08644f14ecfa1e69e1b12d459`; it has been fast-forward
  merged into `main` and pushed to
  `origin/main`; push result: `d289bf7..c1ad51f main -> main`.
- Phase 2P Streamlit example-pack selector is complete, fast-forward merged into
  `main`, and pushed to `origin/main`. Phase 2P implementation commit:
  `f0b5c3b6fba6c5cd3d7b819bdf0bf3571110fda9`; push result:
  `22c4a68..f0b5c3b main -> main`; no Phase 2P tag has been created. It adds
  `examples.py`, exposes Hades and Trails in Streamlit **Example pack** mode,
  preserves custom upload behavior, keeps CLI behavior unchanged, and keeps JSON
  schema `2m.1`.
- Phase 2Q custom upload starter templates are complete in branch
  `codex/phase-2q-custom-upload-templates`. Implementation commit:
  `ddd4d850dc34ab128ee058533445947e06d6eccf`. Phase 2Q has been
  fast-forward merged into `main` and pushed
  to `origin/main`; implementation push result:
  `cc269ed..ddd4d85 main -> main`. It adds
  `data/templates/competitors_template.csv`,
  `data/templates/player_feedback_template.txt`, and Streamlit **Custom upload**
  template downloads; it preserves **Example pack** behavior, CLI behavior,
  provider scope, analyzer rules, and JSON schema `2m.1`. No Phase 2Q tag has
  been created.
- Phase 2R CLI example-pack parity is complete, fast-forward merged into
  `main`, and pushed to `origin/main`. Implementation commit:
  `09be8d988ef0c5bb9556f60075c8004417949d6e`; implementation push result:
  `9e153fa..09be8d9 main -> main`. It adds `examples list`,
  `examples run hades`, and `examples run trails-first-chapter`, reuses
  `examples.py`, preserves `sample`/`custom`, keeps Streamlit behavior
  unchanged, and keeps JSON schema `2m.1`. No Phase 2R tag has been created.
- Phase 2S report/export contract hardening is complete, fast-forward merged
  into `main`, and pushed to `origin/main`. Implementation commit:
  `62d23aa36e47d0ab395ee9970b5b42fa76e5badb`; implementation push result:
  `4abd2ae..62d23aa main -> main`. Phase 2S docs/status correction commit:
  `19b64f6a6a09917a81d2b64ec9b5ab7329d4d20c`; docs/status push result:
  `62d23aa..19b64f6 main -> main`. It adds
  `tests/integration/test_report_export_contract.py` for Hades and Trails
  Markdown/JSON contract regression coverage, keeps runtime behavior
  unchanged, and keeps JSON schema `2m.1`. No Phase 2S-specific milestone tag
  has been created. The latest tagged portfolio-ready release is
  `v0.5-portfolio-demo`.
- Streamlit defaults to **Example pack** mode with **Hades bundled sample**
  selected, also exposes the checked-in Trails offline example pack, and supports
  bounded custom competitor CSV plus feedback TXT/CSV uploads with optional
  project context fields and starter template downloads.
- The CLI supports named example-pack list/run commands, bundled sample,
  checked-in Trails example-pack runs, and bounded custom competitor CSV plus
  feedback TXT/CSV file runs with equivalent optional context flags over the same
  application service.
- Mock mode remains the default.
- OpenAI is optional and limited to competitor-summary generation.
- Recommendation candidates and the executive snapshot are deterministic and
  provider-independent.
- Schema version is `3c.3`.
- Tests must remain offline.
- Phase 2T docs-only portfolio demo walkthrough is complete, fast-forward
  merged into `main`, and pushed to `origin/main`. Implementation commit:
  `a4a58ff72bee248f5d0ee8e499e35aa5511ee716`; implementation push result:
  `cadd587..a4a58ff main -> main`. It adds
  `docs/demo_walkthrough.md` and reviewer links/status docs, keeps runtime
  behavior unchanged, and keeps JSON schema `2m.1`. No Phase 2T tag has been
  created.
- Phase 3A docs-only product roadmap / decision memo planning is complete,
  fast-forward merged into `main`, and pushed to `origin/main` at
  `5ec83a50eee9938cf2c76745118f877606fd8049`; push result:
  `53b3c67..5ec83a5 main -> main`. It adds
  `docs/phase3_planning.md`, updates README/handoff/governance docs, keeps
  runtime behavior unchanged, and keeps JSON schema `2m.1`. No Phase 3A tag
  has been created.
- Phase 3B-A1 manual research packet format contract is complete as
  docs/template-only planning. It adds
  `docs/research_packet_format.md` and light documentation references/status
  notes, maps human-prepared packet notes to the existing competitor CSV and
  player-feedback TXT model, distinguishes observed source facts, user-supplied
  project context, analyst notes, and analysis/inference outputs, and keeps the
  checklist separate from input quality scoring, upload diagnostics, validation
  scoring, and dataset readiness scoring. It changes no runtime behavior, CLI
  behavior, Streamlit behavior, report output, JSON/schema behavior, provider
  behavior, analyzer behavior, Python source code, or tests. JSON schema
  remains `2m.1`. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 80 passed tests,
  and `git diff --check`. Phase 3B-A1 implementation commit:
  `a71671e065e650dd80398fa67fa764ac440e5d2f`. Phase 3B-A1 has been fast-forward
  merged into `main` and pushed to `origin/main`; implementation push result:
  `4e81502..a71671e main -> main`. No Phase 3B-A1 tag has been created.
- Phase 3B-A2 evaluation / acceptance framework hardening is complete as
  docs-only planning in branch `codex/phase-3b-a2-acceptance-framework`. It
  adds `docs/phase3_acceptance_framework.md` and light documentation
  references/status notes, defines reviewer checks for future slices, keeps
  acceptance criteria separate from runtime scoring, diagnostics, packet
  validation, provider expansion, analyzer changes, report output changes, and
  schema changes, and changes no runtime behavior, CLI behavior, Streamlit
  behavior, report output, JSON/schema behavior, provider behavior, analyzer
  behavior, Python source code, or tests. JSON schema remains `2m.1`.
  Verification passed with `python -m ruff format --check .`,
  `python -m ruff check .`, `python -m mypy src`, `python -m pytest`
  reporting 80 passed tests, and `git diff --check`. Phase 3B-A2
  implementation commit: `8857b3a545f9cfa5f8168af8b6ddae0d54b5182e`.
  Phase 3B-A2 has been fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result: `6491e4f..8857b3a main -> main`.
  No Phase 3B-A2 tag has been created. The latest tagged portfolio-ready
  release remains `v0.5-portfolio-demo`.
- Phase 3C-A1 feedback source metadata support is implemented in branch
  `codex/phase-3c-a1-feedback-source-metadata`. It adds player-feedback CSV
  support for optional manually supplied source metadata, preserves feedback TXT
  compatibility, updates Streamlit custom upload and starter templates, keeps CLI
  `custom` compatible with feedback TXT or CSV files, and bumps JSON schema to
  `3c.1`. It changes no provider behavior, analyzer rules, packet import,
  scraping, scoring, diagnostics, or persistence. Verification passed with
  `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 90 passed tests, and
  `git diff --check`. Phase 3C-A1 implementation commit:
  `7ca16770c0c7175458f86ec04ef17cb303dc9d9b`. Phase 3C-A1 has
  been fast-forward merged into `main` and pushed to `origin/main`;
  push result: `102acb8..7ca1677 main -> main`. No Phase 3C-A1 tag has been
  created; `v0.5-portfolio-demo` was not moved and remains the latest tagged
  portfolio-ready release.
- Phase 3C-A2 source register / evidence register upgrade is completed in
  branch `codex/phase-3c-a2-source-register`. It derives Source register rows from normalized
  competitor and player-feedback source metadata, renders them in Markdown and
  Streamlit, exports top-level JSON `source_register`, and bumps JSON schema to
  `3c.2`. It changes no CLI arguments, provider behavior, analyzer rules,
  packet import, scraping, scoring, diagnostics, or persistence. Verification
  passed with `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 92 passed tests,
  `git diff --check` with LF/CRLF working-copy warnings only, and CLI smoke
  checks for `examples list`, `examples run hades`, and
  `examples run trails-first-chapter`. Implementation commit: `37546ebe0941bffc639b29c7faf45b98278e59f9`.
  Phase 3C-A2 has been fast-forward merged into `main` and pushed to
  `origin/main`; implementation push result: `eaec06d..37546eb  main -> main`. Current JSON
  schema is `3c.2`. No Phase 3C-A2 tag has been created;
  `v0.5-portfolio-demo` was not moved and remains the latest tagged portfolio-ready
  release.
- Phase 3C-A4 optional competitor source-type metadata parity is implemented in
  branch `codex/phase-3c-a4-competitor-source-type`. It accepts old 7-column
  competitor CSVs unchanged and optional competitor `source_type`, preserves
  supplied source type metadata on normalized `cmp-*` records without changing
  `cmp-*` ID hashing, renders/exports the metadata through the existing Source
  register, updates the competitor CSV starter template, and bumps JSON schema to
  `3c.3`. It changes no CLI arguments, provider behavior, analyzer rules, packet
  import, scraping, scoring, diagnostics, or persistence. Verification passed
  with `python -m ruff format --check .`, `python -m ruff check .`,
  `python -m mypy src`, `python -m pytest` reporting 94 passed tests,
  `git diff --check`, CLI example-pack smoke checks, a custom CLI source-type
  smoke, and manual JSON/Markdown inspection. Phase 3C-A4 implementation commit:
  `386c6d4f668865c5fcf9b3e0c9552ef9321852f2`. Phase 3C-A4 post-commit
  docs/status correction commit:
  `e3c3a59568f73ad76c7a69fed9ec31006a03ca26`. Phase 3C-A4 has been
  fast-forward merged into `main` and pushed to `origin/main`; first push
  result: `1512726..e3c3a59  main -> main`. Current JSON schema is `3c.3`.
  No Phase 3C-A4 tag has been created; `v0.5-portfolio-demo` was not moved
  and remains the latest portfolio-ready tag.

- Phase 3D-A0 productization roadmap repositioning is complete in branch
  `codex/phase-3d-a0-productization-roadmap`. It updates
  roadmap/governance/handoff/positioning language only, keeps runtime behavior
  unchanged, keeps JSON schema `3c.3`, and was pushed to `origin/main` at
  implementation/docs commit `ca95ab43021a2c33e8d820accb3239c8349f0215` with first push result
  `a2e9927..ca95ab4 main -> main`. No Phase 3D-A0 tag has been created;
  `v0.5-portfolio-demo` was not moved and remains the latest portfolio-ready
  tag.
- Phase 3D-A1 manual research packet workflow consolidation is complete in
  branch `codex/phase-3d-a1-research-packet-workflow`. It adds
  `docs/research_packet_workflow.md` plus light documentation references only,
  keeps runtime behavior and JSON schema `3c.3` unchanged, and was pushed to
  `origin/main` at implementation commit
  `1209514eab99fcea685f628ca6a11bfcf3420d76` with first push result
  `9d481a3..1209514 main -> main`. No Phase 3D-A1 tag has been created;
  `v0.5-portfolio-demo` was not moved and remains the latest portfolio-ready
  tag.
- Phase 3D-A2 manual research packet showcase closure is complete in branch
  `codex/phase-3d-a2-manual-packet-showcase`. It adds
  `docs/manual_research_packet_showcase.md` plus light documentation references
  only, keeps runtime behavior and JSON schema `3c.3` unchanged, and has been
  fast-forward merged into `main` and pushed to `origin/main` through
  implementation commit `a7bb69a5f5cb5b7feff3a3cee6f0ee1faf818f18`. Merge
result: `68f4f1f..a7bb69a`; first push
  result: `68f4f1f..a7bb69a main -> main`. After the first push, local
`main` and `origin/main`
  both pointed to `a7bb69a5f5cb5b7feff3a3cee6f0ee1faf818f18`. No
  Phase 3D-A2 tag has been created, moved,
  deleted, or pushed; `v0.5-portfolio-demo` was not moved and still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.
- Phase 4-A0 data source strategy planning is complete in branch
  `codex/phase-4-a0-data-source-strategy`. It adds
  `docs/phase4_data_source_strategy.md` plus light documentation references
  only, keeps runtime behavior and JSON schema `3c.3` unchanged, and has been
  fast-forward merged into `main` and pushed to `origin/main` through
  implementation commit
  `e3bbcdc0f2d264dec618ed9d424ab13b60506a1f`; merge result: `2e77c25..e3bbcdc`;
  first push result: `2e77c25..e3bbcdc main -> main`. No Phase 4-A0 tag has been created,
  moved, deleted, or pushed; `v0.5-portfolio-demo` still peels to
  `cadd587c563d4c0af7eabece190b13a1dcdec899`.
- Planned or deferred capabilities must not be presented as implemented.
