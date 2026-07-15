# Portfolio Demo Walkthrough

## Audience and goal

Use this guide when a reviewer or interviewer has five to eight minutes to
understand the current product. The goal is to demonstrate a bounded,
evidence-backed game-market workflow, not to recount implementation phases.

The current runtime includes Streamlit, CLI, a local-only FastAPI delivery
wrapper with nine current backend operations, and the four-mode React Examples,
Custom Analysis, Manual Intake, and Project Records workspace. Project Records
is metadata-only and requires a backend-configured explicit root; the browser
never selects or sees that root. Mock remains the offline default; optional
OpenAI is competitor-summary only; public schema remains `3c.3`.

## 5-8 minute core path

Keep the core path Streamlit-first:

1. Start with the README and screenshot for the product promise.
2. Run the Hades bundled sample in Streamlit.
3. Switch to the Trails in the Sky 1st Chapter checked-in example pack.
4. Briefly open Custom upload and show starter templates plus display-safe
   preview facts.
5. Inspect evidence, analysis/inference labels, source metadata grouping,
   citation coverage, and current-response Markdown/JSON downloads.
6. Close with the current boundaries: bounded supplied inputs, no live research,
   and no claim of production infrastructure or representative market sizing.

This short path proves that more than one checked-in dataset uses the same
pipeline and that Custom input recognition is visible without being confused
with analysis, accepted evidence, diagnostics, or scoring.

Keep the narration centered on decisions a reviewer can verify. For each example,
name the supplied scope, point to one matrix row and its `cmp-*` ID, then trace
one analysis item through its citation into the evidence register. Open the
limitations before discussing recommendation candidates so the output is framed
as bounded support for further evaluation rather than an automated business
decision. The goal is to show the path from input to evidence to analysis to
export, not to read every result section aloud.

When switching between Hades and Trails, emphasize that the visible differences
come from different checked-in records while ingestion, models, provider
selection, deterministic analyzers, citation validation, and exports stay the
same. Mock mode should remain selected for the core demo. This makes the run
credential-free and reproducible and avoids implying that a live model is
responsible for deterministic themes, opportunities/risks, recommendation
candidates, or the executive snapshot.

If Custom upload is shown, stop after preview unless the audience asks for a
full custom run. Preview should be narrated as factual recognition and coverage:
which input kinds were recognized, how many records were parsed, whether optional
metadata was supplied, and which source labels appear. It is not a quality
score, readiness judgment, accepted-evidence preview, or promise that analysis
will be representative.

### Streamlit steps

Run from the repository root:

```powershell
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Keep **Example pack** selected and run **Hades bundled sample**. Point out the
supplied project context, scope/limitations, executive snapshot, competitor
matrix, cited summary, deterministic player themes, opportunities/risks,
recommendation candidates, evidence audit, source register, normalized evidence,
analysis trace, and Markdown/JSON downloads.

Switch to **Trails in the Sky 1st Chapter offline example pack**. Explain that it
is a second illustrative checked-in dataset using the same ingestion, evidence,
analysis, citation-validation, report, and export boundaries. Neither pack is
live or statistically representative research.

Briefly switch to **Custom upload**. Show title/context, competitor CSV,
feedback TXT/CSV, and starter templates. Once title and both files are present,
show the display-safe preview facts: recognized kinds, counts, required columns,
metadata presence, source-label coverage, and supplied context.

Do not run the optional persistence flow during the core path. Preview facts are
display-only and are not analysis, accepted evidence, diagnostics, validation
scoring, source scoring, dataset readiness scoring, persistence, or retention.

## Optional React flow

[React workspace screenshot](assets/react-workspace.png)

Start the local-only FastAPI delivery wrapper:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

The nine current backend operations are:

```text
GET /api/health
GET /api/examples
POST /api/examples/{example_id}/run
POST /api/custom/preview
POST /api/custom/run
POST /api/projects
GET /api/projects
GET /api/projects/{project_id}
DELETE /api/projects/{project_id}
```

Set `GMI_PROJECT_STORAGE_ROOT` to an explicit local directory in the backend
process before startup when demonstrating Project Records. Do not enter or show
the root in the browser.

In a second terminal, start the React four-mode workspace:

```powershell
cd frontend
npm install
npm run dev
```

Open Manual Intake and create four competitor candidates, then paste 12 feedback
rows into the batch textarea using `<source label><TAB><feedback>`. Show the one
shared All/Candidate/Approved for mapping/Approved with blockers/Deferred/
Excluded button group, combined per-option counts, stable `Showing visible of
total` summary, and `visible of total` section pills. Create a mixed set of review
states and switch filters to prove that both columns use the same view and card
numbers remain their original full-list numbers. Collapse one competitor card and
show its original number, identifying label, review state, and C14 readiness in
the compact summary; confirm focus stays on the toggle, then expand it and show
that field values and analyst notes are unchanged. Under All, collapse visible
competitor cards and confirm feedback cards are unaffected. Switch to Deferred,
collapse visible feedback cards, return to All, and confirm hidden cards kept
their prior density state and original numbering.

Approve an incomplete competitor and feedback row, open Approved with blockers,
then complete the last missing field on one row. Confirm the row leaves that
focused view, the filter stays selected, counts update, and focus moves to the
summary. Under Deferred, create one Candidate row and another feedback batch;
confirm the rows are created but hidden, the filter stays selected, and the
summary explains where they went. Return to Candidate and show the new rows in
preserved order and expanded by default. Separately submit multiple malformed
missing-tab, empty-label, and empty-feedback rows to show unchanged atomic C13
validation with line-numbered errors and no partial append.

Explain that C15 filtering and C16 density controls are presentation-only, and
Approved with blockers is not a fifth review state. Field requirements and C13
batch behavior did not change; candidate/filter/density state and analyst notes
remain volatile. The panel makes no backend request, URLs are not fetched or
validated, and approval for mapping controls CSV inclusion rather than evidence
acceptance. Leave complete approved rows hidden under a different filter, then
choose **Use approved mappings in Custom Analysis** to prove handoff uses the
full underlying workbench. Show `competitors.csv` and `player_feedback.csv`,
empty title/context, Preview idle, Run disabled, and no old result/download/save
state. Enter a title and run the existing **Review Inputs**. After the fresh
preview succeeds, run deterministic mock analysis.

Also show backend health, an Example run, and the ordinary external-file Custom
preview/run flow. Build a non-empty Custom draft with a current preview and
completed result. Choose **Save metadata record**. Confirm the success notice
names the new project ID, states that uploaded files and generated outputs were
not retained, and leaves current-response downloads available.

Open Project Records, refresh, select that record, inspect context, reference
labels, completed-run metadata, and C5 review metadata, and choose **Use context
in Custom Analysis**. Cancel the overwrite dialog once to prove the existing
draft, files, preview, and result remain intact. Confirm it the second time and
show automatic navigation, copied editable title/context, empty File controls,
the compact historical-only notice, absent old preview/result/downloads, and
disabled Run. Select fresh files, complete a new current preview, and rerun.

Explain that save is one strict metadata-only capture, while the handoff is
display-safe context continuity—not project load, saved-file recovery, automatic
rerun, or output restoration. React cannot edit arbitrary records or download
saved reports. The browser never receives the configured root, full paths,
internal references, raw inputs, or generated outputs.

Codex performed the requested real-browser smoke on 2026-07-12, covering
Hades/Trails, Custom TXT/CSV preview and run, staleness, result tabs,
download controls, reset, and Project Records list/show/confirmed delete.
Frontend tests separately verify the current-response Blob, filename, and
URL-revoke download contract.

On 2026-07-14, Codex completed the Phase 4C-C11C React save smoke
(previously recorded as Post-C11B) with a real
Chrome-extension local-file upload via `filechooser.setFiles(...)`, current
Custom preview/run, actual Markdown/JSON downloads, metadata save, Project
Records refresh/detail, saved-context handoff, result preservation, privacy,
and direct metadata-only storage inspection. That Chrome route proves real
browser upload, not native Windows picker interaction. Native picker coverage
was not an acceptance requirement and was not tested; it is neither passed
nor blocked.
Download claims cover the files actually produced, not a native Save As dialog.

## Optional CLI flow

Named example-pack commands mirror Streamlit Examples:

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli examples run trails-first-chapter --markdown-out trails-report.md --json-out trails-report.json
```

For the explicit Custom path:

```powershell
python -m game_market_intel.cli custom-preview --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt
python -m game_market_intel.cli custom --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json
```

`custom-preview` prints display-safe recognition facts without provider
execution, analysis, report files, or persistence. `custom` uses the same
ingestion, analysis, citation-validation, and export boundaries as Streamlit.

## Optional persistence flow

Keep persistence outside the core demo. Use it only after the ordinary
report/export path is clear.

In Streamlit Custom mode, complete a run, open **Optional local project
records**, provide an explicit storage root, and show save/list/view/delete.
The selected saved record may restore display-safe title/context fields, but a
rerun requires fresh competitor and feedback uploads.

The CLI equivalent is opt-in:

```powershell
python -m game_market_intel.cli custom --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json --save-project --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects list --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects show <project_id> --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects delete <project_id> --project-storage-root .gmi-projects-demo
```

Records are metadata-only and explicit-root. The React action can add one record
from a successful completed run, but no surface copies inputs, retains raw
rows/excerpts or full paths, stores generated Markdown/JSON snapshots, makes
saved metadata analysis input, or provides CLI load/rerun, saved-file recovery,
automatic rerun, durable history, or full project management.

## What to inspect

The human-readable Markdown and schema `3c.3` JSON should tell the same
evidence-backed story.

Check that:

- user-supplied project context is separate from observed evidence;
- dataset size and limitations are visible;
- accepted competitor and feedback evidence has stable `cmp-*` / `fb-*`
  IDs;
- provider claims and deterministic outputs cite resolved evidence;
- player themes, opportunities/risks, recommendation candidates, and snapshot
  items are labeled analysis/inference;
- `analysis_trace` contains safe reproducibility metadata, not evidence;
- `evidence_audit` is citation coverage, not scoring;
- `source_register` is supplied source-metadata grouping, not credibility
  ranking, URL validation, or freshness assessment;
- current downloads do not imply generated snapshot retention;
- mock is default and optional OpenAI remains competitor-summary only.

The executive snapshot and recommendation candidates surface bounded supported
signals for further evaluation. They are not GTM strategy, localization advice,
market sizing, launch guidance, revenue forecasting, or guaranteed business
recommendations.

## What not to claim

Do not present the project as a live research agent, crawler, Steam integration,
source connector, production backend/API platform, deployed multi-user product,
source scoring system, input quality/readiness scoring system, market-sizing
model, GTM generator, localization advisor, or representative research study.

Do not imply a durable candidate registry, candidate persistence, automatic
mapping approval, arbitrary React project editing, saved-file recovery, automatic
rerun, durable run history, browser storage, generated snapshot retention,
copied raw inputs, or backend/API behavior beyond the nine current operations.
The context handoff remains display-safe; Custom retains fresh-file preview/run
and unchanged C10A/C10A.1 multipart contracts.

Do not imply automatic analysis from saved metadata. Streamlit and React
saved-context flows require fresh competitor and feedback uploads; CLI has no
load/rerun. Preview and saved review facts remain display-only.

`v0.5-portfolio-demo` is the historical Phase 2 portfolio release. It does
not contain Phase 4C, the local-only FastAPI delivery wrapper, React, or C10B.

## Further reading

- [README](../README.md)
- [Current architecture](architecture.md)
- [Canonical sample report](sample_report.md)
- [Interview positioning](project-positioning.md)
- [Milestone history](history/milestone_history.md)
- [Backend/API boundary planning](backend_api_boundary_planning.md)
