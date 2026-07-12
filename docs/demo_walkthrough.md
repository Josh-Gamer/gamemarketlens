# Portfolio demo walkthrough

## Who this walkthrough is for

Use this guide when a GitHub reviewer or interviewer has 5-8 minutes to
understand the current offline portfolio demo after the Phase 4C-A4
reviewer/demo/portfolio polish slice, the Phase 4C-C2 local-records UX parity
hardening, the Phase 4C-C3 Custom upload input preview, the Phase 4C-C4 CLI
custom input preview, the local Phase 4C-C5 completed-run input review
metadata surface, the Phase 4C-C6 Streamlit re-link / re-upload rerun aid, and
the Phase 4C-C8 local backend examples wrapper, the Phase 4C-C9 local React
examples shell, and the Phase 4C-C10A backend-only custom preview/run wrapper.
Later Phase 4C-B0/B1
source-intake and source-candidate lifecycle planning remains docs-only;
`v0.5-portfolio-demo` remains the latest tagged portfolio-ready release, not a
new runtime capability.

## What the reviewer should notice first

- The README positions the project as an evidence-backed game-market analysis
  MVP, not a generic chatbot.
- The Streamlit screenshot shows the default offline demo surface and the
  generated analysis sections.
- The app runs in deterministic `mock` mode by default, without credentials,
  live scraping, or external data collection.
- Report claims, recommendation candidates, and executive snapshot items trace
  back to normalized `cmp-*` and `fb-*` evidence IDs.
- Markdown and JSON exports are designed for inspection and reproducibility.

## Recommended 5-8 minute GitHub review path

1. Start with the [README](../README.md) to understand the product positioning,
   current demo paths, provider modes, output contract, and explicit
   limitations.
2. Run Streamlit and keep **Example pack** on the default **Hades bundled
   sample**. This is the fastest live path to the current evidence-backed
   workflow.
3. Switch the example selector to **Trails in the Sky 1st Chapter offline
   example pack** to show the same pipeline over a second checked-in dataset.
4. Inspect the executive snapshot, recommendation candidates, evidence audit,
   source register, Analysis trace, and Markdown/JSON export framing. The
   [sample Markdown report](sample_report.md) is the quickest static reference
   for those sections.
5. Briefly switch to **Custom upload** mode to show title/context fields,
   competitor CSV upload, feedback TXT/CSV upload, starter template downloads,
   and the display-safe input preview/review. Do not present templates or the
   preview as diagnostics, validation scoring, source scoring, or dataset
   readiness scoring.
6. Optionally run `examples list`, then `examples run hades` or
   `examples run trails-first-chapter`, to prove the CLI uses the same service
   path as Streamlit. Run `custom-preview` with sample custom file paths to show
   display-safe input review without analysis, report output, provider calls, or
   persistence.
7. Optionally show the local persistence metadata mini-flow for completed
   custom runs. In Streamlit Custom upload mode, expand **Optional local
   project records** and use an explicit storage root to save/list/view/delete
   display-safe metadata. A selected Streamlit saved record can prefill
   display-safe title/context fields for a re-link / re-upload rerun, but the
   user must supply the competitor CSV and feedback TXT/CSV again before
   analysis. In CLI, use `custom --save-project --project-storage-root <path>`
   plus `projects list/show/delete`; CLI load/rerun is not implemented. Keep
   both outside the core demo path.
8. For the pushed `origin/main` baseline, optionally run the Phase 4C-C8/C10A
   local backend wrapper and the Phase 4C-C9 React shell to show backend health,
   the examples catalogue, Hades/Trails results, and backend-only custom
   preview/run operations; do not present that pushed baseline as containing
   merged C10B behavior. In the branch-local C10B v2 worktree, review the
   frontend-only React Custom preview/run consumer over the unchanged C10A/C10A.1
   endpoints. The user-performed manual browser smoke covered TXT/CSV selection,
   preview, re-preview after staleness, run, result tabs, downloads, and reset;
   all requested scenarios were reported passed. Codex did not perform that
   browser smoke. C10B v2 remains uncommitted and unstaged, is not merged or
   pushed, and must not be presented as a production API, project records API,
   run history, persistence, snapshot retention, source connector, auth, Docker,
   or deployment work.
9. Optional appendix context: use the
   [source intake planning index](source_intake_planning_index.md), the
   [post-C3 persistence/productization decision checkpoint](post_c3_persistence_productization_decision.md),
   and the [backend/API boundary planning note](backend_api_boundary_planning.md)
   only after the current runtime demo is understood. These are planning
   references, not current demo behavior.

## Streamlit demo path

From the repository root, after installing the project dependencies, run:

```powershell
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Keep **Example pack** selected and run the default **Hades bundled sample**.
This is the fastest path to the portfolio demo: it shows the executive
snapshot, competitor comparison matrix, cited competitor summary, deterministic
feedback themes, opportunities/risks, recommendation candidates, evidence
audit, source register, normalized evidence, and Markdown/JSON downloads.

Then switch the example selector to **Trails in the Sky 1st Chapter offline
example pack**. This demonstrates that the same offline pipeline can run a
second checked-in example without manual upload fields. Treat the Trails pack
as illustrative supplied data, not live research or representative market data.

Finally, switch to **Custom upload** mode. Notice the title/context fields,
competitor CSV upload, player-feedback TXT/CSV upload, starter template
downloads for all supported custom formats, and the factual input
preview/review once a title and both files are supplied. The preview recognizes
input kinds, record counts, source metadata presence, source-label coverage,
required competitor columns, and user-supplied scope; it is not diagnostics,
scoring, source-candidate review, automatic load/rerun from saved inputs, or
retention behavior. After a
completed custom run, the **Optional local project records** panel can
save/list/view/delete display-safe metadata under an explicit local storage
root, including compact input review metadata when available. Phase 4C-C6 lets a
selected saved Streamlit record prefill display-safe title/context fields for a
re-link / re-upload rerun, but the user must supply the competitor CSV and
feedback TXT/CSV again before analysis and saved metadata is not analysis input.
Phase 4C-C2 aligns that panel and the CLI project commands around the same
metadata-only language: reference-only input metadata, no copied raw inputs, no
generated Markdown/JSON snapshots, and no automatic load/rerun from saved
inputs. The templates are starter-format helpers only;
they are not upload diagnostics, validation scoring, or dataset readiness
reports. CLI `custom-preview` provides the same style of display-safe input
review for explicit file paths; it is also not diagnostics, scoring,
source-candidate review, automatic load/rerun from saved inputs, raw input
copying, generated snapshot retention, local project persistence, or analysis.

## CLI demo path

Named example-pack commands mirror the Streamlit examples:

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli examples run trails-first-chapter --markdown-out trails-first-chapter-report.md --json-out trails-first-chapter-report.json
```

Backward-compatible explicit commands remain available for reviewers who want
to see the older sample/custom paths. Use `custom-preview` first when the goal is
only to inspect whether custom files are recognized before running analysis:

```powershell
python -m game_market_intel.cli sample --markdown-out sample-report.md --json-out sample-report.json
python -m game_market_intel.cli custom-preview --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt
python -m game_market_intel.cli custom --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --genre "Action roguelike" --audience "Players interested in replayable combat and narrative progression" --business-question "What positioning signals and risks should be considered for a premium roguelike launch?" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json
```

`custom-preview` prints recognized competitor/feedback input kinds, record
counts, required competitor column presence/missing status, source metadata
presence, source-label coverage, and supplied/missing project context. It does
not require `--markdown-out` or `--json-out`, does not write report files, does
not save local project records, and does not call the provider.

## Local backend and React Examples / Custom Analysis path

The Phase 4C-C8 local backend wrapper and Phase 4C-C9 React shell are optional
for reviewers who want to see a backend/frontend delivery layer over the existing
checked-in examples. Run the backend locally with:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

Then call:

```text
GET /api/health
GET /api/examples
POST /api/examples/hades/run
POST /api/examples/trails-first-chapter/run
POST /api/custom/preview
POST /api/custom/run
```

The reviewer should notice that the catalogue returns safe example metadata only
and example runs return a safe envelope with rendered Markdown, the existing JSON
export object, and structured `analysis_trace`, `executive_snapshot`,
`evidence_audit`, and `source_register` from the same export path. The custom
preview/run operations are backend-only multipart paths for fresh title/context,
competitor CSV, and feedback TXT/CSV uploads; preview returns display-safe input
review facts without analysis or provider calls, while custom run reuses
`run_custom_analysis()` and the existing export contract.

With the backend still running, the React shell can be started from another
terminal:

```powershell
cd frontend
npm install
npm run dev
```

The branch-local React workspace preserves Hades/Trails examples and adds fresh
Custom Analysis files/context, factual preview, mandatory re-preview after edits,
custom run, shared result views, and current-response downloads over C10A/C10A.1.
The browser validates metadata only and never reads file contents. Review closure
is complete, and the user-performed manual browser smoke was reported passed.
This is not a project records API, run history, snapshot retention, source
connector, auth, Docker, deployment, generated client, or production API.

## Optional advanced local persistence path

This path is outside the core 5-8 minute demo. Use it only when a reviewer wants
to inspect the local metadata persistence surfaces after seeing the normal
report/export path. In Streamlit, run a Custom upload analysis, expand
**Optional local project records**, enter an explicit storage root, and use
save/list/view/delete there. The CLI equivalent is:

```powershell
python -m game_market_intel.cli custom --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json --save-project --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects list --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects show <project_id> --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects delete <project_id> --project-storage-root .gmi-projects-demo
```

The reviewer should notice that persistence is explicit opt-in and local to the
supplied storage root. Records retain display-safe metadata, user-supplied
context, reference-only input metadata, and compact input review metadata when
available; older records without that optional C5 field display a not-stored
state. In Streamlit, the selected saved record can restore display-safe
title/context fields for a re-link / re-upload rerun, but fresh competitor CSV
and feedback TXT/CSV uploads are still required. They do not copy raw input
files, store raw feedback text or competitor rows, retain generated Markdown/JSON
snapshots, treat saved input metadata as analysis input, or add
source-candidate review. Delete removes storage-owned metadata records only, not
original uploaded or CLI input files. Public Markdown and JSON exports remain
isolated. This path does not add automatic Streamlit load/rerun from saved
inputs, CLI load/rerun, full project management, broader backend/API behavior
beyond the Phase 4C-C8 examples wrapper and Phase 4C-C10A backend custom
operations, source connectors, deployment, or JSON/schema changes.

## What the Markdown report demonstrates

The Markdown report is the human-readable brief. It shows supplied project
context separately from analysis, records dataset size and limitations, labels
themes and findings as `analysis/inference`, and keeps evidence visible through
citations, a source register, and an evidence register.

The executive snapshot and recommendation candidates are bounded
analysis/inference outputs derived from already validated findings and evidence.
They are not GTM strategy, localization advice, market sizing, launch guidance,
revenue forecasting, or guaranteed business recommendations.

## What the JSON export demonstrates

The JSON export uses schema version `3c.3`. It includes normalized inputs,
safe provider metadata, rendered Markdown, recommendation candidates,
structured `analysis_trace`, structured `executive_snapshot`, structured
`evidence_audit`, structured `source_register`, and optional
competitor/feedback source metadata in normalized inputs.

`analysis_trace` is safe reproducibility metadata, not evidence.
`executive_snapshot` is deterministic analysis/inference from already validated
outputs. `evidence_audit` is a citation coverage map; it is not input quality
scoring, upload diagnostics, validation scoring, or dataset readiness scoring.
`source_register` groups supplied source metadata for normalized evidence rows;
it is not source credibility scoring, source ranking, upload diagnostics,
validation scoring, or dataset readiness assessment. The export contract does
not include credential or secret fields.

## How to explain the trust model

The project uses small, supplied datasets and assigns stable evidence IDs during
normalization. The service validates citations before rendering Markdown or
exporting JSON, so unresolved `cmp-*` or `fb-*` references fail instead of
appearing in the report.

Mock mode is deterministic and offline by default. The optional OpenAI provider
is explicitly configured and limited to the competitor-summary boundary; it does
not browse, scrape, or generate player themes, opportunities/risks,
recommendation candidates, or the executive snapshot.

## What not to claim

Do not describe the current project as a crawler, Steam integration, live
research agent, source connector, production backend/API service, full API
platform, project records API, broader React product beyond the branch-local
C10B v2 preview/run consumer, source scoring system, input diagnostics/scoring
system, automatic Streamlit load/rerun tool, CLI load/rerun workflow, market
sizing model, GTM strategy generator, localization advisor, launch guidance
system, or revenue forecaster. Those broader capabilities are not implemented
or approved. The C10B v2 React Custom Analysis UI is implemented locally as an
uncommitted, unstaged frontend-only consumer of unchanged C10A/C10A.1 contracts.
It is not on `origin/main`, merged, or pushed; the user-performed manual browser
smoke was reported passed.

## What this project intentionally does not do

The pushed `origin/main` demo does not yet contain C10B v2 React Custom
integration; it remains the C9 Examples-focused frontend over the C8/C10A/C10A.1
backend baseline. The branch-local C10B v2 worktree does include frontend-only
React Custom preview/run, but it remains uncommitted and unstaged and is not
merged or pushed. The user-performed manual browser smoke was reported passed.
Neither state includes
LangGraph, LangChain, LlamaIndex, a vector database, Docker, React project
records or C6 saved-record re-link/rerun, run history, browser/server
persistence, broader backend/API runtime beyond the current five local
operations, live scraping, source connectors, Steam support, source scoring,
production deployment, multi-user auth, background jobs, automatic Streamlit
load/rerun from saved inputs, CLI project load/rerun, full project management,
copied raw inputs, generated snapshots, input quality scoring, upload
diagnostics, dataset readiness scoring, GTM strategy, localization advice,
market sizing, full strategy recommendations, launch guidance, or revenue
forecasting.

Planning docs remain optional appendix context. The
[source intake planning index](source_intake_planning_index.md) is the compact
entry point for source-intake and source-family feasibility planning; the
[post-C3 persistence/productization decision checkpoint](post_c3_persistence_productization_decision.md)
is the compact entry point for persistence/productization decisions after C2/C3.
Detailed source-family, manual packet, acceptance, productionization, and
local-persistence docs are deep-dive references only. They do not add packet
import, source connectors, crawler execution, URL fetching/validation, source
freshness tracking, source scoring, automatic Streamlit load/rerun from saved
inputs, CLI load/rerun, broader backend/API behavior beyond the Phase 4C-C8
examples wrapper and Phase 4C-C10A backend custom operations, deployment,
report output changes, or JSON/schema changes.

Phase 4B-D3 is a docs-only Route 3 stop/consolidate slice. It reduces reviewer
doc sprawl and freezes further source-intake and persistence planning expansion
until a separately approved backend/API planning slice or source connector
pre-approval slice is selected.

## Interview talking points

- The product value is the scoped workflow: bounded game-market inputs become
  an inspectable brief with evidence, limitations, and exports.
- The engineering value is the explicit pipeline: typed contracts, provider
  boundary, citation validation, deterministic analyzers, and offline tests.
- The demo is intentionally reproducible: reviewers can run Hades or Trails
  from Streamlit, CLI, the local backend wrapper, or the React examples shell
  without credentials.
- The main trade-off is deliberate simplicity. The project validates the
  portfolio workflow before adding heavier frameworks, scraping, persistence,
  or production infrastructure.
- Describe the work as AI-assisted development: Codex accelerated iteration,
  while product direction, scope, acceptance criteria, review, testing, and
  delivery decisions were developer-owned.

## Verification commands

Use the standard project quality gate before release follow-through:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
git diff --check
```

Manual review checks:

- README links to this walkthrough with `docs/demo_walkthrough.md`.
- Walkthrough CLI commands match the README CLI usage, including
  `custom-preview` as input review only.
- The walkthrough does not imply live scraping, market sizing, GTM strategy,
  localization advice, production deployment, automatic Streamlit load/rerun
  from saved inputs, CLI project load/rerun, generated snapshot retention,
  copied raw input
  retention, upload diagnostics, source scoring, validation scoring,
  source-candidate review, or dataset readiness scoring.
- The optional local persistence path requires an explicit storage root. The
  Streamlit C1 panel is Custom-only save/list/view/delete metadata, while the
  CLI path requires both `--save-project` and `--project-storage-root <path>`
  and uses `projects list/show/delete`. Phase 4C-C2 aligns wording between the
  two surfaces. Streamlit saved context restore is re-link / re-upload only;
  neither persistence surface implies automatic project load/rerun, copied raw
  inputs, generated snapshots, broader backend/API behavior beyond the Phase
  4C-C8/C10A/C10A.1 local operations, React project records or C6 re-link/rerun,
  broader React runtime beyond the branch-local C10B v2 preview/run consumer, or
  schema changes.
- The research packet format contract is described as planning/template-only,
  not as current packet import or runtime behavior.
- `PROJECT_HANDOFF.md` and `AGENTS.md` keep planning slices separate from
  current demo behavior and do not claim completion, commit, merge, push, or tag
  status before those actions happen.
