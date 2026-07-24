# Portfolio Demo Walkthrough

## Audience and goal

Use this guide when a reviewer or interviewer has five to eight minutes to
understand the current product. The goal is to demonstrate a bounded,
evidence-backed game-market workflow, not to recount implementation phases.

Current delivery surfaces are Streamlit, CLI, a local-only FastAPI wrapper with
exactly ten backend operations, and the four-mode React Examples, Custom
Analysis, Manual Intake, and Project Records workspace. Project Records requires
a backend-configured explicit root; list/show remain display-safe and sensitive
D1 context is fetched only after an explicit run-scoped Open action. The browser
never selects or sees the root. Mock remains the offline default, optional OpenAI
is competitor-summary only, and public schema remains `3c.3`.

The current Release is `v0.7 — Analyst Intake and Continuity`, represented by
annotated tag `v0.7-intake-continuity` at fixed peeled target
`708caad3a40cf64ba0ba70d930e79aa153af55f2`. Phase 4 is complete at this
checkpoint. Later D6 governance commits do not move the tag; current pushed
`main` remains the authority for present repository state.

Use Streamlit as the shortest credential-free evidence proof and stable reference
analysis surface. Use React for the current analyst workflow and as the primary
product-evolution surface. Phase 5A-A1 gives React the bounded MUI
theme/shared-primitives foundation; Phase 5A-A2 uses it for symmetric bounded
competitor and feedback batch panels; Phase 5A-A3A migrates candidate cards;
Phase 5A-A3B migrates the Manual Intake workspace chrome and review controls;
Phase 5A-A4 adds visible-only selection with confirmed atomic review actions;
Phase 5A-A5 adds the bounded process-memory candidate find; Phase 5C-C1 adds one
explicit same-origin saved browser draft; and completed, fast-forward-merged, and
pushed Phase 5A-A7 adds bounded explicit candidate file import to the current
React analyst workflow at material implementation
`1ee3de4b5955a085e7612bd130a7d1c282266a02`. Completed, fast-forward-merged, and
pushed `Phase 5A-A8 — Manual Intake Bounded Candidate Sorting` adds independent
bounded process-memory competitor and feedback display sorting to the current
React analyst workflow at material implementation
`b481774eacf3d2456753adbc718b08c97b4e94e3`. Phase 5A-A9 adds stable-ID,
fail-closed local navigation from aggregate handoff blockers to each candidate's
current first missing field without changing candidate, review, sort, storage,
network, URL/history, or handoff authority. Phase 5B-B4 adds the current
Review's analyst-owned, current-response-only shortlist for explicit follow-up
selection over opportunities, risks, and recommendation candidates. These
frontend slices preserve Streamlit and existing backend/workflow contracts. This
division does not require automatic feature parity or approve a full redesign or
any adjacent runtime behavior.

## 5-8 minute core path

Use one short checked-in Example to establish the evidence contract, then make
Manual Intake and display-safe continuity the main product story:

1. State the product promise and trust boundary: bounded supplied inputs become
   cited decision support, not live or representative market research.
2. Run one checked-in Example in deterministic mock mode and trace one result
   through its `cmp-*` or `fb-*` citation.
3. Open Manual Intake, select one canonical competitor CSV and one feedback
   TXT/CSV, and point out that selection alone does not read or mutate. Invoke
   each explicit Import action, show the new unapproved Candidate rows in source
   order, then add representative analyst notes. Import is local, atomic, and
   network-free; it does not retain the File or create evidence.
4. Assign mixed Candidate, Approved for mapping, Deferred, and Excluded states.
5. Choose Save browser draft, inspect the page-session retention disclosure,
   cancel once for focus/zero-write proof, then confirm and inspect revision 1.
6. Reload and show discovery-only behavior: no automatic Restore, no raw candidate
   content in the summary, and no focus move. Restore explicitly, edit, and Save
   revision 2 while the draft UUID and creation time stay stable.
7. Select one competitor and one feedback card, inspect the counts, clear them,
   use Select all visible, then change filter to show selection clearing.
8. Select complete visible cards, target Deferred, cancel the confirmation once,
   then confirm and show the atomic review-state update and stable status focus.
9. Select a set containing an incomplete row and try Approved for mapping. Show
   every exact blocker and zero mutation, complete the fields, then confirm it.
10. Use the shared review-state filter, local find, independent section sort
    controls, and per-card/visible-section density controls. Show a non-original
    sort while preserving original card numbering and generated File order.
11. Leave one complete approved row hidden by the filter and perform the
    approved-only full-array handoff; confirm the saved draft revision is unchanged.
12. Show the reset Custom draft, generated CSV File labels, idle Preview, and
    disabled Run.
13. Complete a fresh successful Preview, run deterministic mock analysis, inspect
    the default structured Review, use its six-section index and matching Back
    focus continuity, and inspect one exact current-run evidence record.
14. Shortlist at least one opportunity, risk, and recommendation; set mixed
    dispositions and preserve an empty, whitespace-only, or bounded analyst note
    as ordinary text. From each selected item, activate **Review source item**,
    confirm focus on its exact source heading, then use **Back to shortlist
    decision** to return to the matching action while the triage and open evidence
    detail remain unchanged. Explain that `CompletedResultPanel` still owns this
    live state and successful result replacement clears it.
15. Leave **Include current shortlist and decision context** unchecked and save
    one metadata-only Project Record to prove compatibility.
16. Save a second record with the continuity option explicitly checked. Read the
    plaintext/no-encryption, sensitive-contents, no-TTL, backup/sync, no-secure-
    erase, and raw-file/full-report exclusions before confirming.
17. Open Project Records. Show **Saved decision available**, confirm ordinary
    detail has not fetched sensitive context, then choose **Open saved decision**.
18. Inspect the separate historical read-only view: scope, family, disposition,
    note, generated analysis/rationale/caveat, referenced evidence, trace and
    timestamps, and the no-freshness/no-verification/no-rerun disclosure. Use
    bounded local find to show decision-only, evidence-only, and zero-match card
    counts; Clear back to full totals; then activate all four index and matching
    Back controls to prove heading/focus continuity. Confirm these interactions
    make zero requests, preserve URL/history, and offer no highlighting, sorting,
    ranking, general Project Records search/history, edit, resave, rerun, compare,
    raw-tab, or download controls.
19. Close on privacy and deliberate exclusions: D1 sidecars are plaintext backend
    JSON retained until explicit deletion; the separate Manual Intake browser
    draft is never reused; raw files, complete datasets, unshortlisted items, and
    full report exports are not stored.

Keep the narration practical. The core proof is the movement from explicit human
review to backend-owned evidence, authoritative live triage, opt-in atomic
continuity, and explicit read-only historical inspection. Do not read every
result section, test case, or milestone aloud.

### Short Example proof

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

## Core React analyst workflow

[Current Manual Intake and continuity screenshot](assets/releases/v0.7/react-manual-intake-workspace.png)

The [historical v0.6-era React workspace screenshot](assets/react-workspace.png)
remains unchanged for comparison.

The live React shell uses the Phase 5A-A1 MUI theme, shared cards/buttons/status/
alert primitives, accessible MUI overwrite dialog, and MUI Title field.
Phase 5A-A2 adds symmetric MUI competitor/feedback batch panels plus aggregate
error alerts. Phase 5A-A3A adds MUI-backed candidate cards, and Phase 5A-A3B
applies the same foundation to Manual Intake workspace sections, filters, density
controls, readiness, handoff, and reset controls. Phase 5A-A4 adds controlled MUI
checkboxes, a selected-action panel, exact fail-closed blocker alert, and an
accessible confirmation dialog. Repository-authored visuals
stay in external CSS Modules. The current v0.7 screenshot remains historical
Release evidence and is not rewritten to claim that the later foundation existed
at the fixed tag.

Start the local-only FastAPI delivery wrapper:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

The ten current backend operations are:

```text
GET /api/health
GET /api/examples
POST /api/examples/{example_id}/run
POST /api/custom/preview
POST /api/custom/run
POST /api/projects
GET /api/projects
GET /api/projects/{project_id}
GET /api/projects/{project_id}/runs/{run_id}/decision-context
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

Open Manual Intake and use **Competitor CSV file** plus **Feedback TXT or CSV
file** with small canonical fixtures. Before importing, explain that selection
alone does not read, dirty, persist, or request. Invoke **Import competitor
candidates** and **Import feedback candidates**, show the atomic 1 MiB and 25/50-
record contracts, source-order/duplicate preservation, fresh Candidate defaults,
and safe errors. The importer never fetches Source URLs, retains the File or
filename, or creates `cmp-*` / `fb-*` evidence. Assign a useful mix of Candidate,
Approved for mapping, Deferred, and Excluded states. Keep one approved row
complete and another incomplete so the exact missing-field blockers and readiness
transition are visible. The existing batch panels remain available as an alternate
manual entry path.

In **Saved browser draft**, choose **Save browser draft**. Read the disclosure:
all candidate fields, raw feedback, source labels/URLs/types, review states, and
analyst notes may remain in the current origin/profile; the app does not encrypt,
sync, or automatically expire the value. Cancel once to prove zero writes and
focus return, then confirm. Inspect only the synthetic value at
`gmi.manual-intake-draft`: contract/version, canonical UUID/timestamps, revision
1, next sequences, exact allowlisted fields, and no transient filter/density/
selection/dialog/handoff state. Reload, show the safe discovery summary without
raw content or automatic focus/Restore, then Restore explicitly. Edit one field
and Save revision 2; the UUID and creation timestamp stay stable. Reset and
approved-only handoff must not change or remove the saved revision. Browser
storage may be unavailable or cleared, and all draft actions are network-free.

Use the per-card checkboxes to select one competitor and one feedback card. Show
the selected counts, Clear selection, and Select all visible. Change the filter
to demonstrate that hidden selections are never retained. Select complete visible
cards, choose Deferred as the explicit target, open the confirmation, and cancel
once; focus returns to Apply with no review-state change. Confirm the next attempt
and show the atomic update plus focused status. Finally include the incomplete row
in an Approved for mapping attempt: no dialog opens, every exact blocker is listed,
and no selected state changes until the fields are completed and the action is
confirmed.

Use **Find candidates** with mixed-case synthetic text to locate competitor name
and source label/URL/type, then feedback source label/URL/type and feedback text.
Combine it with each review-state view and explain the AND summary: matched under
the active view, candidates in that view before find, and all workspace candidates.
Show that filter-button counts, original card numbers, and rendering order stay
unchanged. Select one visible card and change the normalized query to show exact
selection cleanup without a review-state change. Edit a searchable field until
the active card leaves the result and show focus recovering to the stable summary.
Collapse a card, hide/show it with find, and confirm the collapse state survives.
Under a non-empty query, exercise individual Add and a two-row batch: hidden rows
must focus the summary with the correct filter/find reason, while the first
matching batch row receives the existing focus behavior.

State the lifecycle boundary: the query is process-memory presentation state,
does not mark the C1 draft dirty, is not written by Save/Replace, survives mode
switching, Clear saved draft, and handoff, and clears on successful Restore or
Reset. Set competitor sorting to Review state and feedback sorting to Primary
label A–Z to prove that the controls are independent; combine sorting with find
and filter, then use Mapping readiness while completing a missing required field
to show the row move without changing its original card number. Original order
restores authoritative display order. Explain that find, filtering, sorting, and
density change no candidate value, review decision, readiness authority, blocker,
generated CSV order, or full-array handoff input. Sort state shares the query's
process-memory, draft-excluded lifecycle and clears on successful Restore or Reset.

In the handoff panel, contrast the native aggregate blocker actions with the
selected-review blocker's unchanged plain text. First activate a visible
aggregate blocker: filter, find, selection, and both sorts remain intact; only a
collapsed target opens, the page moves with non-animated scrolling, and focus
lands on its current first missing field. Then exercise filter-hidden, find-
hidden, and both-hidden targets. The action changes the filter to **Approved with
blockers** only when needed, clears find only when needed, clears selection once
when the view changes, preserves both sort modes and non-target collapse state,
and reports the exact outcome in the workflow status. Complete a competitor and
a feedback field from those targets and show blockers disappearing to readiness.
Explain that every activation revalidates stable identity, family, Approved
state, current missing fields, current original number, and the exact field
control; stale or unavailable state stops safely at the handoff heading without
a partial view change. Confirm no draft-dirty transition, storage write, request,
or URL/history change.

Hide a complete approved row under a different filter, then choose **Use approved
mappings in Custom Analysis**. The handoff still uses the full underlying arrays
and creates fresh `competitors.csv` and `player_feedback.csv` Files in a reset
Custom draft. Show Preview idle, Run disabled, and no previous result, download,
or save state. Enter a title, complete **Review Inputs**, and run deterministic
mock analysis only after the fresh Preview succeeds.

The completed result opens on **Review**. Confirm the exact tab order: Review,
Markdown, JSON, Trace, Audit, Sources. Use the non-sticky **Review sections**
index in its exact DOM order: Executive snapshot; Scope and dataset; Competitor
summary; Player feedback themes; Opportunities and risks; Recommendation
candidates. Activate each native index control and show focus moving to the
matching heading; use each section's visible **Back to Review index** control and
show focus returning to the corresponding index button. The URL and history stay
unchanged, and index/Back interaction adds no request.

Point out supplied-scope wording, bounded dataset counts, provider/model/prompt
metadata, analysis/inference labels, and caveats. Activate one `cmp-*` evidence
button with Enter, inspect exact competitor and source metadata inline, then jump
to another Review section and Back to prove the inspector stays open in its
original evidence origin. Return there and Close to show focus returning to the
originating trigger. Activate an `fb-*` button with Space to prove the single
inspector moves rather than duplicating. Explain that detail comes only from
normalized current-run evidence: source metadata is supplied metadata, not
validation, credibility scoring, ranking, or freshness assessment. The Review
consumes a strict subset of the existing schema `3c.3` JSON; it does not make a
request, analyze, resolve citations, sort, score, parse Markdown, or change
exports. In **Analyst shortlist**, show the initial `0 selected, 0 assessed, 0 not
assessed`, select one opportunity, risk, and recommendation candidate, and verify
the grouped count and authoritative order. Show each fresh `Not assessed`
default, choose mixed follow-up dispositions, enter an optional note, and verify
the `N / 500` UTF-16-unit counter. Demonstrate keyboard toggle focus,
destructive Remove wording and origin-card focus return, then Clear all decision-
discard wording and summary-focus return. Explain that this analyst-owned live
triage is not analyzer output, new recommendation generation, evidence acceptance,
source or Manual Intake approval, validation, ranking, freshness, or final
strategy. It persists only through explicit D1 capture. For each selected family,
activate its native **Review source item** action and confirm `auto`/`start` scroll
plus focus on the exact family/index source heading. Use the source card's native
**Back to shortlist decision** action to return to that item's exact shortlist
action. Keep one evidence detail open and confirm membership, dispositions, note,
counts, and the selected evidence remain unchanged; the local polite status is
presentation only and creates no request, storage, URL, or history state.
Switch to **Markdown**, **JSON**, **Trace**, **Audit**, and **Sources**, then back
to **Review** to show the same shortlist, dispositions, and notes survive all raw-
tab round trips without changing those views or downloads. Current-response
Markdown/JSON downloads remain available throughout.

First leave the continuity option unchecked and choose **Save metadata record**.
Then create an independent completed result/capture, shortlist the three families,
check **Include current shortlist and decision context**, inspect the full
plaintext retention disclosure, and save. Confirm that cancel/failure leaves live
triage in place and retry remains the same frozen mode and payload. Project
Records detail shows only availability; it must not issue the sensitive read until
**Open saved decision** is activated.

In the historical view, inspect ordinary-text notes, generated context, and the
referenced competitor/feedback evidence. State that it is saved historical
context, not current analysis; no freshness claim, external verification, or
rerun occurred. Use the local find for a decision title, displayed family and
disposition label, analyst note, generated analysis/rationale/caveat/derived-from
value, evidence ID, competitor/source metadata, feedback text, and a source-URL
fragment. Show independent `X of N` decision-card and `Y of M` evidence-card
counts, plus decision-only, evidence-only, and complete zero-match states. Clear
and confirm full totals and input focus. Activate the exact four-section index—
Scope and capture metadata; Saved shortlist and decisions; Referenced normalized
evidence; Retention and privacy—and each matching Back control. Confirm heading
and index-button focus, unchanged URL/history, and zero additional requests. The
query is process-memory-only and clears on close, project/run switch, deletion,
ordinary mode switch, and unmount. There is no highlighting, sorting, ranking,
general Project Records search/history, edit, resave, rerun, compare, download,
raw-tab, or live-triage injection. This presentation capability changes no API,
storage, schema, provider, analyzer, or accepted-evidence contract. Use Back to
project record and confirm focus return.

Close by stating that Manual Intake filter, density, selection, target, blocker,
dialog, batch-entry, and handoff state stays process-memory-only. Candidate
fields, review states, notes, sequences, and draft metadata enter one browser-
local value only through explicit Save/Replace and remain non-evidence. Approved
for mapping controls generated-CSV inclusion only. The browser draft and D1
backend sidecars are separate. Decision sidecars are plaintext JSON, have no app
encryption, automatic TTL, or secure-erase guarantee, and may be copied by backup
or sync outside application control. Neither surface provides project load,
general history, automatic analysis, or full generated-output restoration.

## Optional deeper technical review

Keep implementation-level evidence outside the core 5–8 minute story:

- **Backend reliability:** use automated service/storage tests for pair/four-object
  atomic publish, exact reconciliation, replay/conflict modes, strict projection,
  sidecar version/relationship/orphan checks, and tombstone/cascade deletion. Do
  not manufacture browser replay payloads to prove those contracts.
- **UI state discipline:** inspect focused save-time capture, frozen retry,
  explicit-only read, AbortController/sequence/identity invalidation, focus, and
  no-browser-storage tests rather than replaying every edge case live.
- **Storage and privacy:** inspect private fixtures only when a reviewer asks;
  keep root paths, notes, evidence text, source URLs, and private payloads out of
  list/show responses, logs, errors, screenshots, and URLs.
- **Repository governance:** reserve LF/EOL and Windows worktree protocol details
  plus the full Python/frontend matrix for an engineering deep dive.

Prior real-browser acceptance covered checked-in Examples, Custom TXT/CSV
preview/run, staleness, result tabs, current-response downloads, metadata save,
Project Records refresh/detail/delete, saved-context handoff, and privacy. The
Chrome upload route proved a real browser upload, not native Windows picker
interaction. Download evidence covered the files actually produced, not a native
Save As dialog.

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

CLI records remain metadata-only and explicit-root. React can add one metadata-
only record or explicitly include the bounded private decision projection. No
surface copies raw upload files or full paths, stores full generated Markdown/JSON
reports, makes saved decisions analysis input, or provides CLI load/rerun, saved-
file recovery, automatic rerun, decision editing/history, general durable run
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
- current downloads do not imply full generated report snapshot retention;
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

Do not imply a durable candidate registry, multiple or named drafts, autosave,
arbitrary React project editing, saved-file recovery, automatic rerun, general
run history, decision edit/resave/history, cross-run identity/inheritance,
comparison, replay, analyst decision export, draft history/migration/export, full
generated report retention, copied raw upload files, application-layer
encryption, secure erase, or backend/API behavior beyond the ten current
operations. The context handoff remains display-safe; Custom retains fresh-file
preview/run and unchanged C10A/C10A.1 multipart contracts.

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
