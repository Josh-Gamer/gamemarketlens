# Portfolio Demo Walkthrough

## Audience and goal

Use this guide when a reviewer or interviewer has five to eight minutes to
understand the current product. The goal is to demonstrate a bounded,
evidence-backed game-market workflow, not to recount implementation phases.

The current runtime includes Streamlit, CLI, a local-only FastAPI delivery
wrapper with five current backend operations, and the React Examples and Custom
Analysis workspace. React supports checked-in Examples plus fresh-file Custom
preview/run with current successful preview gating. Mock remains the offline
default; optional OpenAI is competitor-summary only; public schema remains
`3c.3`.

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

Start the local-only FastAPI delivery wrapper:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

The five current backend operations are:

```text
GET /api/health
GET /api/examples
POST /api/examples/{example_id}/run
POST /api/custom/preview
POST /api/custom/run
```

In a second terminal, start the React Examples and Custom Analysis workspace:

```powershell
cd frontend
npm install
npm run dev
```

Show backend health, the examples catalogue, a Hades or Trails run, and the
shared completed-result tabs. Then select Custom files and explain that React
reads File metadata only. Preview sends fresh multipart uploads to the backend
and returns display-safe facts. Run requires current successful preview gating;
editing title, context, or either file makes preview stale.

C10B v2 is frontend-only over unchanged C10A/C10A.1 routes, multipart fields,
envelopes, error categories, and valid success contract. Downloads are generated
from the current response only. React adds no project records, C6 saved-record
re-link/rerun, run history, persistence, copied raw inputs, or retained
snapshots.

The user performed the requested real-browser Custom smoke and reported it
passed. Codex did not perform that browser smoke.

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

Records are metadata-only and explicit-root. They do not copy inputs, retain raw
rows/excerpts or full paths, store generated Markdown/JSON snapshots, become
analysis input, or provide CLI load/rerun, React project records, durable
history, or full project management.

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

Do not imply React project records, React C6 saved-record re-link/rerun, durable
run history, browser/server persistence, generated snapshot retention, copied
raw inputs, or backend/API behavior beyond the five current operations. React
Custom is a frontend-only fresh-file preview/run consumer with current successful
preview gating over unchanged C10A/C10A.1 contracts.

Do not imply automatic analysis from saved metadata. Streamlit-only saved
context restoration requires fresh competitor and feedback uploads; CLI has no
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
