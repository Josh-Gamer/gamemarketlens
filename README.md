# Game Market Intelligence Agent

A portfolio-grade, offline game-market analysis demo that turns bounded,
manually supplied competitor and player-feedback inputs into an evidence-backed
brief. It is built to show AI product judgment, game publishing context,
traceable synthesis, typed provider boundaries, and practical delivery without
presenting planning docs as current product behavior.

This is not a generic chatbot wrapper. The current product path is a structured
game-market intelligence workflow: supplied competitor and feedback records are
normalized into stable evidence IDs, deterministic analyzers derive bounded
signals, citations are validated before rendering/export, and reviewers can
inspect the Markdown/JSON outputs back to the supplied inputs.

The current runtime runs without credentials in deterministic mock mode by
default. The optional OpenAI provider is explicitly configured and limited to the
competitor-summary step. Executive snapshot items and recommendation candidates
are bounded analysis/inference outputs, not GTM strategy, localization advice,
market sizing, launch guidance, revenue forecasting, or guaranteed business
recommendations. No live research, scraping, or external data collection is
performed.

## Current runtime at a glance

- Streamlit runs the Hades bundled sample, the Trails checked-in offline example
  pack, or bounded custom uploads.
- The CLI supports `examples list`, `examples run <id>`, `sample`, `custom`,
  and `custom-preview` over the same analysis service and shared ingestion
  boundary.
- A local-only FastAPI backend wrapper exposes health, examples catalogue,
  checked-in Hades/Trails example-run operations, and backend-only custom
  preview/run operations for fresh multipart custom uploads over the same
  preview, ingestion, and shared analysis boundaries.
- A local React + TypeScript workspace under `frontend/` preserves the C9
  examples experience and, in the local uncommitted C10B v2 branch, integrates
  fresh Custom Analysis preview/run over the existing C10A/C10A.1 endpoints.
  Custom requires a successful current factual preview before run and stores
  no files or history. Independent re-review and findings closure are complete.
  The user performed the manual browser smoke on 2026-07-12 and reported all
  requested scenarios passed; Codex did not perform that browser smoke. The
  slice remains uncommitted, unmerged, and unpushed and is ready for Git
  follow-through.
- Custom runs accept competitor CSV plus player-feedback TXT or CSV, with
  optional source metadata and user-supplied project context fields.
- Streamlit Custom upload mode and CLI `custom-preview` show display-safe input
  preview/review facts, covering recognized input kinds, record counts, required
  competitor columns present/missing, source metadata presence, source-label
  coverage, and user-supplied context.
- Markdown and JSON exports use schema `3c.3` and include structured
  `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
  `source_register`.
- The mock provider is the default; optional OpenAI remains competitor-summary
  only.
- Streamlit Custom upload mode includes optional explicit-root local project
  records for completed runs: save completed run metadata, list saved records,
  view display-safe details including input review metadata when available,
  restore display-safe project context for a re-link / re-upload rerun, and
  delete storage-owned records. Fresh competitor CSV and feedback TXT/CSV
  uploads are still required before rerun.
- CLI persistence remains an advanced opt-in path only for completed `custom`
  runs: `--save-project --project-storage-root <path>` plus `projects`
  list/show/delete using the same metadata-only local records terminology and
  display-safe input review metadata when available.

## Capability baseline

| Area | Current status |
| --- | --- |
| Current runtime | Offline Streamlit, CLI, local-only FastAPI examples/custom wrapper, and a branch-local React workspace for examples plus fresh-file Custom preview/run. |
| Evidence contract | Stable `cmp-*` / `fb-*` IDs, citation validation, evidence audit, source register, and explicit `analysis/inference` labels. |
| Narrow implemented boundary | Internal reference-only project storage/service plus explicit-root metadata persistence for completed custom runs in CLI and Streamlit Custom upload mode, including optional display-safe input review metadata and Streamlit-only saved context restoration for re-link / re-upload reruns. |
| Planning-only context | Manual research packet docs, source-intake docs, source-candidate lifecycle / evidence review planning, assisted manual source intake / review workbench planning, source-family feasibility docs, acceptance framework, post-C3 persistence/productization checkpoint docs, and Phase 4C-A3 backend/API service-wrapper boundary planning. |
| Explicit non-goals | No live scraping, source connectors, production deployment, React project records or C6 re-link/rerun, run history, browser storage, broader backend/API behavior beyond the five current local operations, full project management, generated snapshot retention, copied raw input retention, source scoring, dataset readiness scoring, or schema change. |

## Portfolio snapshot

- **Role fit:** AI product thinking applied to a concrete game publishing and
  market-analysis workflow, not a generic chatbot.
- **Trust model:** every generated claim, recommendation candidate, and
  executive snapshot item is tied to normalized `cmp-*` or `fb-*` evidence IDs
  and rejected if citations do not resolve.
- **Current demo:** Streamlit-selectable Hades bundled sample and Trails
  offline JRPG remake example pack, CLI named example-pack discovery/runs,
  bounded custom competitor CSV with optional source-type metadata plus
  player-feedback TXT or CSV uploads with starter templates, optional project
  context fields, and Markdown plus JSON `3c.3` exports with structured
  `analysis_trace`, structured `executive_snapshot`, structured
  `evidence_audit`, structured `source_register`, recommendation candidates,
  and Markdown/Streamlit/React/JSON citation coverage and source-register maps.
- **Delivery discipline:** mock mode works without credentials; optional OpenAI
  is limited to competitor summaries; automated tests stay offline.
- **Product direction:** the project is not locked permanently as a
  portfolio-only demo, but source collection, broader persistence, broader
  backend/API behavior beyond the Phase 4C-C8 examples wrapper and Phase
  4C-C10A backend custom operations, broader React runtime beyond the Phase
  4C-C9 examples shell, and deployment remain roadmap topics until separately
  approved. Use
  [docs/source_intake_planning_index.md](docs/source_intake_planning_index.md)
  as the compact source-intake entry point,
  [docs/source_candidate_lifecycle_evidence_review_planning.md](docs/source_candidate_lifecycle_evidence_review_planning.md)
  for the docs-only candidate-to-evidence review boundary,
  [docs/assisted_manual_source_intake_review_workbench_planning.md](docs/assisted_manual_source_intake_review_workbench_planning.md)
  for the docs-only assisted manual source intake / review workbench concept,
  [docs/post_c3_persistence_productization_decision.md](docs/post_c3_persistence_productization_decision.md)
  as the compact persistence/productization checkpoint,
  [docs/backend_api_boundary_planning.md](docs/backend_api_boundary_planning.md)
  as the backend/API boundary planning note now narrowly implemented on
  `origin/main` by the Phase 4C-C8 examples wrapper and Phase 4C-C10A/C10A.1
  backend custom operations, and
  [docs/backend_api_react_contract_boundary_planning.md](docs/backend_api_react_contract_boundary_planning.md)
  as the React/backend contract boundary note whose pushed baseline covers the
  C8 examples backend subset, C9 React examples shell, and C10A/C10A.1 backend
  custom operations. The branch-local C10B v2 working tree now adds the
  frontend-only React Custom preview/run consumer over those unchanged backend
  contracts. It remains uncommitted and unstaged, but documentation closure is
  complete and the user-performed manual browser smoke was reported passed; it
  is not merged or pushed. React project
  records, saved-record re-link/rerun, history, persistence, snapshot retention,
  source connectors, and deployment remain future work. Phase 4C-B1
  clarifies that
  source candidates are not accepted evidence, and Phase 4C-B2 keeps assisted
  manual workbench planning outside runtime behavior; neither implements source
  collection, connectors, backend/API behavior, persistence expansion, schema
  changes, or runtime behavior.

## Demo

The default Streamlit example analyzes **Hades** against two adjacent action
roguelikes and four synthetic player-feedback records. The same Streamlit
example selector can also run a second illustrative offline example pack under
`data/examples/trails_first_chapter/` centered on **Trails in the Sky 1st
Chapter**, without using manual upload fields. The same checked-in examples can
also be discovered and run from the CLI with short named example-pack commands.
Custom analysis also accepts a bounded competitor CSV and player-feedback TXT or
CSV through the same validated pipeline. Phase 2Q adds Streamlit-only starter
template downloads for competitor CSV and feedback TXT, Phase 3C-A1 adds a
feedback CSV template for optional source metadata, and Phase 3C-A4 updates the
competitor CSV template with optional `source_type` metadata while keeping the
existing sample/custom commands compatible.
Phase 2E derives opportunities and risks from the normalized competitor records
and deterministic player-feedback themes. Phase 2F adds a minimal CLI that calls
the same service and writes the same Markdown and JSON outputs. Phase 2G adds an
analyst-ready competitor comparison matrix to the report and Streamlit view.
Phase 2H adds an evidence audit / citation coverage map for matrix rows,
summary claims, feedback themes, and opportunity/risk findings. Phase 2I adds
optional custom project context fields to Streamlit and CLI custom runs. Phase
2J adds evidence-backed recommendation candidates after opportunities/risks and
before the evidence audit. Phase 2K exports that already-rendered evidence audit
as structured JSON without adding new analysis claims. Phase 2L adds a bounded
executive snapshot after scope/limitations and before the competitor matrix,
derived only from validated opportunities/risks, recommendation candidates, and
their supporting evidence. Phase 2M exports the already-rendered Analysis trace
as structured JSON without adding analysis claims or evidence rows. Phase 3C-A2
adds a Source register after the evidence audit so reviewers can see which
supplied sources contributed normalized `cmp-*` and `fb-*` evidence records.

![Streamlit demo](docs/assets/streamlit-demo.png)

Core reviewer links:

- [Follow the portfolio demo walkthrough](docs/demo_walkthrough.md)
- [Read the sample Markdown report](docs/sample_report.md)
- [Review the current architecture](docs/architecture.md)
- [Review the interview positioning and FAQ](docs/project-positioning.md)

Optional deep-dive appendix:

- [Source intake planning index](docs/source_intake_planning_index.md): compact
  source-intake entry point. Detailed source-family docs stay in `docs/` for
  future approved source-connector or source-family planning, not the core demo
  path.
- [Assisted manual source intake / review workbench planning](docs/assisted_manual_source_intake_review_workbench_planning.md):
  docs-only future workbench concept for organizing source candidates before
  manual mapping; not implemented runtime behavior.
- [Post-C3 persistence/productization decision checkpoint](docs/post_c3_persistence_productization_decision.md):
  compact persistence/productization checkpoint after the C2/C3 CLI persistence
  work.
- [Backend/API boundary planning](docs/backend_api_boundary_planning.md):
  docs-only service-wrapper planning over existing shared service concepts;
  Phase 4C-C8 implements the local examples wrapper, Phase 4C-C9 the historical
  examples shell, Phase 4C-C10A/C10A.1 the backend custom operations, and the
  branch-local C10B v2 frontend integrates Custom preview/run. Project records
  APIs, generated clients, deployment, and broader backend/API behavior remain
  unapproved.
- [Backend API / React frontend contract boundary planning](docs/backend_api_react_contract_boundary_planning.md):
  future React + TypeScript frontend and Python backend wrapper contract
  planning; Phase 4C-C8 implements the examples catalogue and checked-in runs,
  Phase 4C-C9 the historical React examples shell, Phase 4C-C10A/C10A.1 the
  backend custom operations, and branch-local C10B v2 the React Custom consumer.
  Project records APIs, generated clients, and broader backend/API behavior
  remain unapproved.
- Manual research packet and acceptance docs remain optional planning context:
  [planning memo](docs/phase3_planning.md),
  [packet format](docs/research_packet_format.md),
  [packet workflow](docs/research_packet_workflow.md),
  [manual packet showcase](docs/manual_research_packet_showcase.md), and
  [acceptance framework](docs/phase3_acceptance_framework.md).

## Roadmap / deep-dive appendix

Detailed planning docs remain in the repository, but they are intentionally out
of the main demo path. Start with compact indexes before opening deep dives:

- Source-intake and source-family planning starts at
  [docs/source_intake_planning_index.md](docs/source_intake_planning_index.md).
  It links the data-source strategy, candidate lifecycle, assisted manual
  workbench planning, connector contract, readiness checklist, Steam/store,
  SteamDB/third-party, compliance casebook, and official Steam API / SteamKit
  feasibility docs.
- Persistence and productization planning starts at
  [docs/post_c3_persistence_productization_decision.md](docs/post_c3_persistence_productization_decision.md).
  It summarizes the B1/B2 internal storage/service foundation, the C2/C3 CLI
  opt-in persistence surface, the C1 Streamlit Custom upload metadata surface,
  and what remains unapproved.
- Backend/API boundary planning starts at
  [docs/backend_api_boundary_planning.md](docs/backend_api_boundary_planning.md).
  It documents the service-wrapper boundary implemented on `origin/main` by
  the Phase 4C-C8 examples wrapper and Phase 4C-C10A/C10A.1 backend custom
  operations. The branch-local C10B v2 frontend now consumes those unchanged
  custom preview/run contracts locally. It remains uncommitted and unstaged, but
  documentation closure is complete and the user-performed manual browser smoke
  was reported passed; it is not merged or pushed. Project records APIs, broader
  API operations, deployment, and production behavior remain unapproved.
- Backend API / React contract planning continues at
  [docs/backend_api_react_contract_boundary_planning.md](docs/backend_api_react_contract_boundary_planning.md).
  It clarifies future operation families, payload categories, response envelope
  principles, error taxonomy, and retention boundaries. The pushed baseline on
  `origin/main` contains the C8 examples paths, C9 React examples shell, and
  C10A/C10A.1 backend custom operations. The branch-local C10B v2 working tree
  adds frontend-only React Custom preview/run over those unchanged operations.
  It remains uncommitted and unstaged, but documentation closure is complete and
  the user-performed manual browser smoke was reported passed; it is not merged
  or pushed. React project-record APIs,
  saved-record re-link/rerun, generated clients, deployment, persistence,
  history, snapshot retention, and broader backend/API behavior remain
  unapproved.
- Manual research packet planning remains optional context for human-prepared
  source notes and review discipline. It is not packet import, packet parsing,
  source collection, scoring, diagnostics, or runtime behavior.

### Long-term productization direction

The current runtime remains a bounded, offline, manually supplied input workflow.
The longer-term product direction is to evolve toward a real Game Market
Intelligence / Research Agent without weakening the current evidence contract.
Future source adapters, crawler architecture, source freshness tracking, broader
project persistence, backend/API separation beyond the Phase 4C-C8 examples
wrapper and Phase 4C-C10A/C10A.1 backend custom operations, broader React runtime
beyond the branch-local C10B v2 Custom preview/run consumer, and production
deployment require separate planning, architecture, compliance-boundary review,
and explicit slice approval before they become product behavior.

Phase 4C-A3 and C7 remain historical planning boundaries. C8 implements the local
FastAPI examples subset, C9 the historical examples-only React shell, and
C10A/C10A.1 the backend custom operations. Branch-local C10B v2 now integrates
React Custom preview/run over those unchanged operations. Project records APIs,
generated clients, auth, Docker, deployment, source connectors, schema changes,
generated snapshot retention, raw input retention, and broader backend/API
behavior remain unapproved. Phase 4C-A4 is docs-only
reviewer/demo/portfolio polish after that
A3 boundary; it clarifies the current demo narrative without changing runtime
behavior or approving deferred capabilities.

## Features

- Runs selectable offline example packs in Streamlit and through named CLI
  example-pack commands: the Hades bundled sample or the Trails JRPG remake
  example pack.
- Keeps bounded custom upload as a separate Streamlit mode, with starter
  template downloads for the competitor CSV and feedback TXT/CSV formats, plus
  a display-safe input preview/review before or alongside analysis, and adds CLI
  `custom-preview` input review for explicit competitor CSV and feedback TXT/CSV
  file paths while keeping the existing `custom` CLI analysis path available.
- Accepts a project/game title, optional target market, platforms, genre,
  audience, business question, competitor CSV, and player-feedback TXT or CSV for
  custom analysis.
- Displays project context as user-supplied scoping information, not observed
  market facts.
- Normalizes the records and assigns stable `cmp-*` and `fb-*` evidence IDs.
- Renders a deterministic competitor comparison matrix from normalized
  competitor records.
- Produces a cited competitor summary through a provider interface.
- Uses deterministic keyword rules to derive player-feedback themes.
- Derives deterministic opportunities and risks from supported competitor and
  feedback evidence.
- Produces deterministic recommendation candidates from already validated
  opportunities/risks and their supporting evidence.
- Produces a deterministic executive snapshot from validated opportunities/risks,
  recommendation candidates, and their supporting evidence.
- Renders a deterministic evidence audit / citation coverage map from already
  validated matrix rows, summary claims, themes, opportunity/risk findings,
  recommendation candidates, and executive snapshot items, and includes the same
  map as structured JSON.
- Renders a deterministic source register from supplied source metadata on
  normalized competitor and player-feedback evidence records, and includes the
  same rows as structured JSON without adding evidence-audit rows or scoring.
- Exports the existing Analysis trace as structured JSON reproducibility metadata
  without adding evidence rows or analysis claims.
- Labels themes, sentiment, opportunities, risks, recommendation candidates, and
  executive snapshot items as `analysis/inference`, not observed facts, final
  strategy, or representative measurements.
- Validates citations before rendering or exporting results.
- Displays the result in Streamlit and exports Markdown plus schema-versioned
  JSON (`3c.3`) with structured `analysis_trace`, `executive_snapshot`,
  `evidence_audit`, and `source_register`.
- Provides a thin CLI for named example-pack discovery/runs, existing
  sample/custom runs, and explicit opt-in local project persistence for
  completed custom runs.
- Provides a local-only FastAPI backend wrapper for `GET /api/health`,
  `GET /api/examples`, and `POST /api/examples/{example_id}/run` over the
  existing checked-in examples and shared service path.
- Adds optional explicit-root local project records for completed custom runs,
  storing only display-safe metadata, including compact input review metadata
  when available, and lets Streamlit restore saved title/context fields for a
  re-link / re-upload rerun that still requires fresh competitor and feedback
  uploads.
- Includes a minimal internal storage package for explicit-root project
  manifests and run records with reference-only input retention, plus a thin
  internal project persistence service facade over that package.
- Keeps automated tests offline, including fake-client tests for the optional
  OpenAI adapter.

Streamlit now provides a minimal explicit-root local project records surface for
completed Custom upload runs only: save current run metadata, list saved
records, view display-safe details, and delete a storage-owned project record.
Phase 4C-C5 lets those saved details include the same class of compact custom
input review metadata already shown by Streamlit Custom upload preview and CLI
`custom-preview`: recognized input kinds, record counts, required competitor
columns present/missing, optional source metadata status, source-label coverage
counts, and supplied/missing project context field names. Phase 4C-C2 hardens
the Streamlit and CLI wording around that surface so both paths consistently
describe explicit-root, completed-custom-run, display-safe metadata-only
records. They do not automatically load or rerun saved projects, copy raw
uploaded or CLI input files, retain generated Markdown/JSON snapshots, store raw
feedback text or competitor rows, or provide full project management. Phase
4C-C6 adds only a Streamlit re-link / re-upload rerun aid: a selected saved
record can prefill display-safe title/context fields, but competitor CSV and
feedback TXT/CSV must be supplied again and saved metadata is not analysis
input. The CLI is intentionally
non-interactive: by default it writes Markdown and JSON outputs, and only the
`custom --save-project --project-storage-root <path>` path saves display-safe
project/run metadata. CLI `projects list/show/delete` can inspect or remove
those local storage records with the same explicit storage root. The internal
storage foundation and service facade remain outside public Markdown and JSON
exports.

## Workflow

```text
Bundled Hades sample CSV/TXT through Streamlit, CLI `examples run hades`, CLI `sample`, or local FastAPI `POST /api/examples/hades/run`
        or
Checked-in Trails example CSV/TXT through Streamlit, CLI `examples run trails-first-chapter`, CLI `custom`, or local FastAPI `POST /api/examples/trails-first-chapter/run`
        or
Custom title/context + uploaded competitor CSV and feedback TXT/CSV or CLI file paths
    -> shared load and validation boundary
    -> normalize into stable cmp-* / fb-* evidence IDs
    -> derive competitor comparison matrix from normalized competitors
    -> shared competitor summary provider
         -> deterministic mock (default)
         -> OpenAI (optional, explicitly configured)
    -> validate competitor citations
    -> deterministic player-feedback theme analysis
    -> validate feedback citations
    -> deterministic opportunities/risks analysis
    -> validate opportunity/risk citations against cmp-* and fb-* evidence
    -> deterministic recommendation-candidate analysis
    -> validate recommendation-candidate citations against cmp-* and fb-* evidence
    -> deterministic executive snapshot from validated findings/candidates
    -> validate executive-snapshot citations against cmp-* and fb-* evidence
    -> derive evidence audit / citation coverage map from validated outputs
    -> derive source register from supplied source metadata on normalized evidence records
    -> render cited Markdown with user-supplied context, executive snapshot, recommendation candidates, evidence audit, source register, and validated JSON 3c.3 with structured analysis_trace, executive_snapshot, evidence_audit, source_register, and competitor/feedback source metadata
    -> Streamlit review/download, CLI file output, local FastAPI success/error envelope, or React current-response result view for checked-in examples or fresh-file Custom runs
    -> optional Custom-only explicit-root local project record save/list/view/delete metadata path, including display-safe input review metadata when saved
    -> optional Streamlit saved-record context restore for re-link / re-upload rerun; fresh competitor and feedback uploads still required
```

This structure keeps the delivery layers thin and makes the analysis service,
provider boundary, competitor matrix derivation, evidence validation,
deterministic opportunity/risk analysis, deterministic recommendation-candidate
analysis, deterministic executive-snapshot derivation, citation coverage
rendering, and export contracts testable without Streamlit, CLI subprocesses, or
network access.

## Run locally

Requires Python 3.12 or 3.13.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

For the Phase 4C-C8 local backend wrapper MVP, run the FastAPI app locally with:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

The local MVP paths are:

```text
GET /api/health
GET /api/examples
POST /api/examples/hades/run
POST /api/examples/trails-first-chapter/run
POST /api/custom/preview
POST /api/custom/run
```

The example paths are local development wrapper paths over the existing example
registry and shared analysis service. The custom paths are local-only multipart
operations for fresh custom uploads: `POST /api/custom/preview` returns
display-safe input review facts from the existing preview boundary, and
`POST /api/custom/run` wraps `run_custom_analysis()` for the current request.
Both require `title`, `competitors`, and `feedback`; optional text fields are
`target_market`, `platforms`, `genre`, `audience`, and `business_question`. Only
those declared fields are recognized or used by these endpoints. Undeclared
multipart fields may be ignored by the framework; they do not affect analysis,
persistence, provider configuration, or output and are not passed to the shared
preview/analysis services or returned. The endpoints do not add project records
APIs, run history, generated snapshot retention, copied raw upload retention,
source connectors, auth, Docker, deployment, public Markdown changes, public
JSON changes, or schema changes.

Phase 4C-C10A.1 is complete and pushed on `main` as commit
`8e275ec9af0fbb294c7353d6645a288e4424c6c8` (`Harden backend custom API
contracts`). It gives malformed custom requests the same safe
`data` / `warnings` / `errors` envelope without returning FastAPI raw
`detail[].input`, validates the complete existing `AnalysisExport` and exact
Markdown equality before HTTP 200 assembly, and preserves structured
input/provider/citation/export error categories. Known uploads use bounded reads
and project-controlled close on endpoint-executed paths; pre-endpoint cleanup
remains framework-owned. It adds no endpoint, success-shape, schema, provider,
analyzer, persistence, retention, dependency, or frontend capability. C10B v2 is
implemented locally as a frontend-only slice. Review closure is complete, the
user-performed manual browser smoke was reported passed, and the slice remains
uncommitted.

For the local React workspace, keep the backend running and start Vite
from a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Vite serves the shell at `http://127.0.0.1:5173` and proxies `/api` to
`http://127.0.0.1:8000` by default. Set `VITE_GMI_BACKEND_ORIGIN` for a
non-default backend origin, or `VITE_GMI_API_BASE` when serving a built frontend
against an explicit API base. The branch-local C10B v2 workspace calls the five
current local operations, including `POST /api/custom/preview` and
`POST /api/custom/run`. It reads browser File metadata only; the backend remains
the content authority. Preview is factual recognition, not evidence or analysis
input. The workspace adds no project records, history, generated snapshot
retention, source connectors, generated clients, auth, Docker, or deployment.

Keep **Example pack** selected and use the default **Hades bundled sample**, or
choose **Trails in the Sky 1st Chapter offline example pack** to run the second
checked-in offline example without manual uploads. Select **Custom upload** to
download starter templates or provide a title, optional project context fields,
and two UTF-8 files; the app previews recognized input kinds, record counts,
source metadata presence, source-label coverage, and user-supplied context before
or alongside analysis. After a successful Custom upload run, an optional local
project records panel can save/list/view/delete display-safe metadata,
including input review metadata when available, under an explicit storage root.
A saved Streamlit record can also prefill display-safe title/context fields for
a re-link / re-upload rerun, but the user must provide the competitor CSV and
feedback TXT/CSV again before analysis. Both paths show the executive
snapshot, competitor comparison matrix, cited competitor summary, deterministic
player-feedback themes, evidence-backed opportunities and risks, recommendation
candidates, an evidence audit / citation coverage map, a source register,
normalized evidence, and Markdown and JSON downloads.

### CLI usage

The CLI is a thin delivery layer over the same application service. It adds no
interactive prompts, scraping, or separate analysis logic. Named example-pack
commands provide short, stable access to checked-in examples, while the existing
`sample` and `custom` commands remain available for backward compatibility and
explicit file-path runs. The `custom-preview` command reviews the same custom
competitor CSV and feedback TXT/CSV inputs without requiring `--markdown-out` or
`--json-out`, without writing report files, and without running analysis or a
provider call. Phase 4B-C2 adds explicit opt-in local persistence only for
completed `custom` runs when both `--save-project` and
`--project-storage-root <path>` are supplied, plus minimal `projects`
list/show/delete commands over that explicit root. Phase 4C-C5 lets CLI
`projects show` display saved display-safe input review metadata when available,
while older records remain readable. CLI outputs automatically
include the executive snapshot, recommendation candidates, evidence audit, and
source register in Markdown and JSON and include structured `analysis_trace`,
`executive_snapshot`, `evidence_audit`, and `source_register` in JSON. Storage
records are not added to public Markdown or JSON exports.

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli examples run trails-first-chapter --markdown-out trails-first-chapter-report.md --json-out trails-first-chapter-report.json

# Backward-compatible explicit commands remain supported.
python -m game_market_intel.cli sample --markdown-out sample-report.md --json-out sample-report.json
python -m game_market_intel.cli custom-preview --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt
python -m game_market_intel.cli custom --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --genre "Action roguelike" --audience "Players interested in replayable combat and narrative progression" --business-question "What positioning signals and risks should be considered for a premium roguelike launch?" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json

```

#### Optional reviewer mini-flow: opt-in local project persistence

Use this path only when you want to inspect the shipped local persistence
metadata surfaces. In Streamlit, run **Custom upload**, expand **Optional local
project records**, enter an explicit local storage root, and save/list/view or
delete the completed run record. A CLI completed `custom` run is saved only
when both `--save-project` and `--project-storage-root <path>` are supplied:

```powershell
python -m game_market_intel.cli custom --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json --save-project --project-storage-root .gmi-projects
python -m game_market_intel.cli projects list --project-storage-root .gmi-projects
python -m game_market_intel.cli projects show <project_id> --project-storage-root .gmi-projects
python -m game_market_intel.cli projects delete <project_id> --project-storage-root .gmi-projects
```

`projects list` returns the saved `project_id`; substitute that value in the
`show` and `delete` commands. The Streamlit panel and CLI project persistence
commands store display-safe project/run metadata, user-supplied context,
reference-only input metadata, and compact input review metadata when available
under the explicit local storage root. Delete removes storage-owned metadata
records only; original uploaded or CLI input files are not deleted because raw
inputs are not copied. These surfaces do not store raw feedback text, raw
competitor rows, generated Markdown or JSON snapshots, alter public Markdown or
JSON exports, automatically load/rerun projects from saved inputs, or provide
full project management. Streamlit saved records can only restore display-safe
context for re-link / re-upload reruns; CLI project load/rerun is not
implemented.

### Custom upload format

Each upload is limited to 1 MiB. Optional project context fields are limited to
500 characters each. Use semicolons inside the custom `--platforms` value or the
Streamlit platforms field. Streamlit **Custom upload** mode includes starter
template downloads at
`data/templates/competitors_template.csv`,
`data/templates/player_feedback_template.txt`, and
`data/templates/player_feedback_template.csv`; they are format helpers only.
When both Custom upload files and a title are supplied, Streamlit shows a
factual input preview/review. CLI `custom-preview` prints the same kind of
factual recognition summary for explicit file paths before analysis. These
previews are not analysis, upload diagnostics, validation scoring, source
scoring, dataset readiness scoring, source-candidate review, automatic
load/rerun from saved inputs, raw input copying, generated snapshot retention,
local project persistence, or a public export change.

The competitor CSV keeps the existing required columns:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url
```

It may also include optional `source_type` metadata:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url,source_type
```

`source_type` is optional source metadata. It is preserved on normalized
competitor evidence and in the Source register, but it is not a citation ID,
source scoring, diagnostics, or an observed market fact by itself. Use
semicolons inside `platforms` and `differentiators`. Each non-empty
player-feedback TXT line must use:

```text
<source label><TAB><feedback>
```

Player-feedback CSV may be used when manually collected excerpts have source
metadata:

```text
source_label,source_url,source_type,feedback
```

`source_label` and `feedback` are required. Feedback `source_url` and
`source_type` are optional metadata, not evidence IDs, source scoring,
diagnostics, or observed market facts by themselves.

When optional project context fields are omitted, existing `GameInput` fields
store the explicit value `Not supplied by custom upload`. The Markdown report
shows those fields in a `Project context (user-supplied)` section so they are
read as scoping context, not observed market facts. Valid feedback that does not
match the current fixed English keyword rules returns an actionable no-theme
message. Opportunity/risk, recommendation-candidate, and executive-snapshot
analysis returns only supported findings and may be empty if no deterministic
rule is supported by the supplied evidence.

## Provider modes

| Mode | Default | Credentials | Network | Purpose |
| --- | --- | --- | --- | --- |
| Mock | Yes | None | None | Deterministic, reproducible portfolio demo and offline tests |
| OpenAI | No | API key and model | Provider call only | Optional competitor summary over the same bounded inputs |

No configuration is required for the default mock demo. To manually enable the
OpenAI provider, copy the example configuration:

```powershell
Copy-Item .env.example .env
```

Set local values in `.env`:

```dotenv
GMI_PROVIDER=openai
OPENAI_API_KEY=
OPENAI_MODEL=
```

OpenAI mode must be selected explicitly. Missing configuration produces an
actionable error and never silently falls back to mock. The adapter summarizes
only the supplied competitor records; it does not browse or collect live data.
Player-feedback themes, opportunities/risks, recommendation candidates, and the
executive snapshot remain deterministic in both provider modes. Never commit
`.env` or include credentials in screenshots, reports, or JSON exports.

## Evidence and output contracts

Every generated competitor claim must resolve to a normalized `cmp-*` record.
Every feedback theme must resolve to at least one `fb-*` record. Every
competitor comparison matrix row is derived from a normalized competitor record
and displays that record's `cmp-*` evidence ID. Every opportunity/risk item,
recommendation candidate, and executive snapshot item must resolve to at least
one normalized `cmp-*` or `fb-*` evidence ID. Unknown evidence IDs fail at the
application-service boundary instead of appearing in the report or JSON export.

The JSON export uses schema version `3c.3` and contains normalized inputs,
including the target-game project context fields, optional competitor and
player-feedback source metadata, competitor summary, player-feedback themes,
opportunities and risks, recommendation candidates, structured `analysis_trace`,
structured `executive_snapshot`, structured `evidence_audit`, structured
`source_register`, safe provider metadata, generation timestamp, and rendered
Markdown. The `analysis_trace` field contains safe reproducibility metadata
already shown in the Markdown Analysis trace, including provider/model, prompt
version, deterministic analyzer versions, and generation timestamp; it is not
evidence and is not part of `evidence_audit`. The `executive_snapshot` field is
deterministically derived from already validated analysis outputs and
supporting evidence; it does not use project context as evidence or introduce
new market facts. The `evidence_audit` field is a citation coverage map derived
from already validated matrix rows and analysis outputs; it adds no new claims
and is not input quality scoring, upload diagnostics, validation scoring, or
dataset readiness scoring. The `source_register` field is derived from supplied
source metadata on normalized competitor and feedback evidence records; it
answers which supplied sources contributed `cmp-*` or `fb-*` records and is not
source credibility scoring, source ranking, upload diagnostics, validation
scoring, or dataset readiness assessment. Phase 4C-B1 planning keeps source
candidates outside this export contract until a candidate is manually mapped
into the current approved input path and normalized into accepted `cmp-*` or
`fb-*` evidence. Phase 4C-B2 assisted manual workbench planning is also outside
the export contract and does not add candidate-card fields, review states,
report sections, or JSON fields. The schema remains `3c.3` and has no
credential or secret fields.

## Quality checks

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
```

Tests do not call live model or data-provider APIs. OpenAI behavior is covered
with fake clients and structured-output fixtures.

## Scope and limitations

The bundled Hades sample and Trails JRPG remake example pack are illustrative
offline inputs, and custom uploads remain bounded user-supplied datasets; none
should be treated as live research or statistically representative market
research. Player themes use fixed English keyword rules and should be
read as reproducible analysis signals, not market measurements. Opportunity/risk
findings, recommendation candidates, and the executive snapshot are bounded
deterministic analysis/inference; they are not GTM strategy, localization
advice, market sizing, guaranteed business recommendations, or representative
market claims. The evidence audit is a citation coverage map, not input quality
scoring, upload diagnostics, or dataset readiness scoring. The source register
is supplied-source metadata grouping, not source credibility scoring, source
ranking, upload diagnostics, validation scoring, or dataset readiness
assessment. The custom upload templates and CLI `custom-preview` output are
starter-format and display-safe review helpers only, not validation reports,
analysis output, upload diagnostics, source scoring, or dataset quality
assessment.

The pushed `origin/main` user-facing frontend remains the C9 Examples shell,
while the branch-local C10B v2 working tree adds frontend-only React Custom
preview/run over unchanged C10A/C10A.1 contracts. C10B remains uncommitted and
unstaged, but documentation closure is complete and the user-performed manual
browser smoke was reported passed; it is not merged or pushed. Remaining
exclusions include LangGraph, LangChain, LlamaIndex,
vector databases, Docker, live scraping, crawlers, source adapters/connectors,
Steam support, SteamDB support, official Steam API support, SteamKit support,
SDK dependencies, network collection, URL fetching/validation, freshness/source/
input-quality/readiness scoring, upload diagnostics, full strategy/GTM/
localization/market-sizing behavior, production deployment, React project
records or C6 saved-record re-link/rerun, run history, browser/server
persistence, broader React runtime beyond C10B v2, backend/API behavior beyond
the five current local operations, automatic Streamlit load/rerun from saved
inputs, CLI load/rerun, full project management, generated snapshots, copied raw
inputs, background jobs, and multi-user authentication.

Planning docs in `docs/` describe future questions and approval gates, not
current product behavior. The preferred compact entry points are
[docs/source_intake_planning_index.md](docs/source_intake_planning_index.md) for
source-intake planning,
[docs/source_candidate_lifecycle_evidence_review_planning.md](docs/source_candidate_lifecycle_evidence_review_planning.md)
for source-candidate lifecycle / evidence review planning,
[docs/assisted_manual_source_intake_review_workbench_planning.md](docs/assisted_manual_source_intake_review_workbench_planning.md)
for assisted manual source intake / review workbench planning, and
[docs/post_c3_persistence_productization_decision.md](docs/post_c3_persistence_productization_decision.md)
for persistence/productization planning. Detailed source-family, manual packet,
acceptance, productionization, and local-persistence docs remain deep-dive
references only.

The Phase 4B-B1 storage foundation and Phase 4B-B2 project persistence service
facade remain internal infrastructure behind the Phase 4B-C2 CLI opt-in
persistence commands, the Phase 4C-C1 Streamlit Custom upload metadata panel,
and the Phase 4C-C2 local-records UX/parity hardening. These surfaces do not
add automatic project load/rerun from saved inputs, durable generated snapshot
management, copied raw inputs, broader backend/API behavior beyond the Phase
4C-C8 examples wrapper and Phase 4C-C10A backend custom operations, report
changes, or JSON/schema changes. Phase
4B-D3 consolidates reviewer docs and does not approve source connectors,
backend/API work, load/rerun, or any
runtime implementation beyond separately approved slices.
