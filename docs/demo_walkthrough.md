# Portfolio Demo Walkthrough

## Audience and goal

Use this guide when a reviewer or interviewer has five to eight minutes to
understand the current product. The goal is to demonstrate a bounded,
evidence-backed game-market workflow, not to recount implementation phases.

This walkthrough demonstrates shipped behavior: the primary React path remains
Search games → confirm a title → prepare manual competitor/player-feedback
material → Custom Preview/Run → inspect a cited result. G1 ships an offline CLI
proof over one synthetic checked-in packet, and G2 exposes that foundation as a
React preview. G4 also ships one separate selected-game branch: after explicit
IGDB confirmation and an explicit Generate action, it reacquires one exact-ID IGDB
profile and returns a current-response game-profile report. Confirmation/search
never auto-generates, and the broader multi-source G0 journey remains future work.

Current delivery surfaces are Streamlit, CLI, a local-only FastAPI wrapper with
exactly sixteen backend operations, and the five-destination React Research
Workspace, Automatic Report, Custom Analysis, Project Records, and Examples
workspace. Research Workspace is the default; initial mount requests backend
health only, and each checked-in catalogue loads once on first explicit entry.
Project Records requires a backend-configured explicit root; list/show remain
display-safe and sensitive D1 context is fetched only after an explicit run-scoped
Open action. The browser never selects or sees the root. Current-analysis mock
remains the offline default, optional current-analysis OpenAI is limited to
competitor-summary generation, and its public schema remains `3c.3`. The
independent G1 report defaults to checked-in fixtures and uses its own optional
extraction/synthesis configuration and isolated schema. Both fixture and OpenAI
selection now return only 1–5 eligible primary fact IDs. Shared Python publishes
all bounded publishable ordinary facts exactly once, maps validated fact types to
one lawful section, derives structural status from facts plus coverage, and owns
all public claim/section prose. Explain that `available` is structural—not a
quality, completeness, credibility, freshness, or usefulness score—and that the
selector never repairs extractor omissions. G2 adds current-response preview/
evidence/download over the sole checked-in example; G4 requires the same research-
report extractor/selector pair after one bounded exact-ID IGDB source has been
strictly projected and its token cleaned up.

The current Release is
[`v0.8 — Evidence-to-Decision Workflow`](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.8-evidence-to-decision),
represented by annotated tag `v0.8-evidence-to-decision` at fixed peeled target
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. The post-Release authority sync
does not move that tag; current pushed `main` remains the authority for present
repository state. The fixed v0.7 checkpoint remains historical Release evidence.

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

Phase 6A-A1 adds the experimental provenance-assistance beat: an analyst enters
1–5 known AppIDs, explicitly fetches at most five current official Steam News
Source Candidates per AppID, reviews plain text and provenance, and may create an
unapproved competitor Candidate carrying metadata only. A1.2 hardens only the
existing response boundary: safely overlong excerpts are exact-prefix projected
to the unchanged display limit, and valid foreign-AppID items are omitted without
renumbering matching candidates. One count-only `source_partial` warning may
appear beside usable candidates; all-mismatch or otherwise invalid matching data
still fails closed. The fixed request remains `count=5` / `maxlength=1200`, and
the panel still does not follow candidate URLs, treat content as evidence, persist
results, or change analysis. The first valid six-game product proxy closed as
**Result B — Mixed / Narrow Convenience Only** at moderate-high confidence. A1
completed 2 of 3 tasks, the frozen median search-actions-plus-context-switch
metric fell by exactly 30%, and 2 of 3 matched candidate-creation pairs favored
A1. This is Codex-operated real-data product-proxy evidence, not human-user
validation or a general research-time claim. Source relevance and provenance
strength remained inconsistent, so the demo presents A1 only as an auxiliary
provenance beat; the implementation is retained as-is and expansion is held
pending human validation.

Phase 6E-E5 makes the Manual Intake identity path progressive and provider-neutral.
One game name and one explicit Search start credential-free Wikidata and configured
IGDB independently. Each source reports its own state, and nonempty source groups
append in completion order without cross-provider merge, deduplication, ranking,
fallback, or automatic confirmation. The zero-request manual action remains
available; Advanced contains preferred language, IGDB hints, and exact-ID-only
lookup. The analyst confirms only one title. Research objective is separate, makes
no provider request, and does not invalidate identity. Approved-only handoff
combines confirmed title and current objective with fresh Files; without confirmed
identity both Custom fields stay empty. All identity data remains non-evidence.

Phase 6G-G3 hardens only existing IGDB candidate presentation. Each IGDB card keeps
its current position and confirmation action while showing a fail-closed UTC first-
release year and version/parent context. A uniquely named native disclosure reveals
already returned alternative/localized titles, match reasons, and ambiguity notes
in provider order. Opening it makes zero requests and writes no state; its trust
copy labels the content as IGDB/repository-projected context, not verification,
evidence, or scoring.

Phase 6F-F1 makes that identity workflow the always-visible `Find and confirm
game` entry to the default Research Workspace. Compact health replaces the large
landing status; `Explore example analyses` enters the same lazy Examples path.
Open manual research tools, Review mappings, and Save or recover workspace reveal
the retained workbench only when requested, while Send to analysis stays visible.
These disclosures change presentation only: they do not change candidate state,
search semantics, draft behavior, handoff authority, or evidence creation.

Phase 6F-F3 adds the visible whole-workspace scope checkpoint beside that handoff.
The first candidate commit in an empty workspace associates with the exact current
confirmation; candidate work is preserved when identity changes, but a new
confirmation—including the same title—requires explicit reassociation before the
title/objective may be copied. The analyst may instead choose `Continue file-only`
or Reset. The volatile association is excluded from browser draft v1, is not
verification or evidence, and changes no backend operation or schema.

## Optional 60-second G1 CLI foundation proof

This optional proof supplements rather than replaces the React demo. It requires
no credentials or network access:

```powershell
python -m game_market_intel.cli research-report list
python -m game_market_intel.cli research-report run synthetic-foundation `
  --markdown-out C:\tmp\gmi-g1-report.md `
  --json-out C:\tmp\gmi-g1-report.json
```

Point out the synthetic disclosure, deterministic report trace, ordered Top
findings, twelve fixed sections, claim → fact → source audit, fact register, and
safe Source Register. State explicitly that this is synthetic checked-in G1
foundation output, not live research or representative market evidence. The files
are current-run output only: there is no automatic save, Project Record,
latest-five history, or live acquisition. The canonical fixed-ID, fixed-clock
example is [the synthetic G1 sample](sample_automatic_research_report.md).

## Optional bounded Automatic Report foundation demo

Open **Automatic Report** and read the synthetic checked-in disclosure before
running anything. Select the sole `synthetic-foundation` example and explicitly
choose **Run automatic report**. When the current response appears, point out the
five-state **Section status summary** first and state that its counts are not a
confidence or quality score. Use **Report sections** to move to one exact section,
then **Back to report sections** to demonstrate exact focus return. Point out
ordered Top findings and visible unavailable statuses rather than hidden gaps.

Use **Review in report section** on one Top finding, show focus reaches its
authoritative section claim, then **Back to top finding**. Activate **Inspect
evidence** and confirm the immediate inspector is announced and focused before
tracing its exact claim → fact → source expansion. Show that observation/source-
summary claim text exactly matches its displayed validated fact, then show
classification, importance, safe source excerpt, and locator. In the Evidence tab,
state that this trace resolves relationships but does not independently verify
source truth, credibility, freshness, or provider-wide factual accuracy; inference
remains explicitly labeled and supporting-only. Close the inspector and confirm
exact trigger focus. Reopen
the inspector and change result tabs to show safe closure. Then open the plain-text
**Markdown** and **JSON** tabs and download both current-response files.

Close by stating the boundary: G2 reuses the G1 checked-in packet and report
service through two example-only FastAPI operations. It performs no live research,
game-name orchestration, source URL request, automatic saving, Project Records
write, or report history. The sample is synthetic proof, not representative market
evidence.

## Optional selected IGDB game-profile report demo

Use only injected fake Twitch/IGDB/OpenAI dependencies; do not read `.env` or make
a live request for this walkthrough. In Research Workspace, run the fake identity
search and explicitly confirm an IGDB candidate. Point out that confirmation makes
a volatile automatic-report-only ID/title/revision available, but sends no report
request. `Open Automatic Report` changes destination only.

Before generation, show the selected title/ID and disclosures: one third-party IGDB
game-profile source, current-response-only, configured IGDB plus research-report
OpenAI, and no player reviews, competitors, market data, or recent announcements.
Choose **Generate automatic report** exactly once and show the exact new POST. The
fake backend demonstrates token → validate → one Games request → revoke before one
extractor and one synthesizer invocation; it is contract behavior, not a live-
provider quality claim.

Use the same section summary, twelve-section index, Top findings, evidence
inspector, tabs, and exact downloads. In the Source Record, show third-party IGDB
attribution, canonical upstream game URL, source ID, safe excerpt, validation
outcome, and one-source limitation. Explain unavailable sections as an explicit
insufficient-source outcome, not a confidence score. Demonstrate that a failed
same-selection retry leaves the prior result/tab/inspector valid and that a new
selection invalidates the old selected result without clearing an unrelated
checked-in result. Close with no Project Record/history/browser-storage write and
unchanged URL.

## 5-8 minute core path

Use this seven-beat path. The target timings total 7 minutes 15 seconds and leave
room for one short transition without turning the review into a control audit.

Use injected fake provider responses for the ordinary demo. Search one synthetic
or approved game name and narrate independent provider progress as source groups
arrive in completion order. Use two same-title fake IGDB candidates with distinct
release years or version/parent context. Open each uniquely named `Review more IGDB
context` disclosure and show ordered alternative/localized titles, match reasons,
and ambiguity notes without another request or state write. Show that the same
candidate title can appear in both provider groups without merging, that an
unavailable IGDB does not suppress Wikidata, and that confirming one candidate
cancels pending work while retaining the visible groups. Then edit only the
research objective and show that identity remains confirmed with zero provider
requests. Never expose credentials or make live IGDB/Twitch calls merely for a
demo.

1. **Progressive identity and objective — 0:45.** Start on the default Research
   Workspace and search a synthetic game name. Observe the independent Wikidata
   and IGDB source states. On same-title IGDB cards, compare visible release and
   relation context, then open one request-free disclosure to inspect ordered title,
   match-reason, and ambiguity context. Confirm one candidate or use the zero-
   request manual fallback, then enter an optional research objective. State that
   identity and objective are volatile user-supplied scope, not evidence, and that
   objective edits make no request.
2. **Bounded intake and mapping — 1:15.** Activate **Open manual research tools**.
   Optionally show the retained Steam News provenance helper with one known AppID,
   but do not depend on it. Supply one complete competitor and one synthetic
   feedback Candidate, open **Review mappings**, approve both for mapping, and show
   that approval permits File inclusion only. Read the scope summary: first work in
   an empty workspace associated automatically with the then-current game, but this
   is analyst-controlled page-session scope rather than verification or evidence.
   Change game, confirm a second title, and show that candidate work remains while
   title-bearing handoff is blocked. Open the association alertdialog, Cancel once
   to prove focus/state preservation, then confirm and show candidate/review/
   presentation state unchanged. A same-title new confirmation still requires this
   explicit checkpoint.
3. **Fresh Custom handoff and backend authority — 1:00.** Hand off to Custom,
   verify title and business question were copied while the other context fields
   remain blank. For an Unbound/stale workspace, contrast the explicit `Continue
   file-only` action, which sends both fields empty through the same overwrite path.
   Complete the required fresh Review Inputs action, then run the
   deterministic mock. Only backend ingestion and normalization create current
   `cmp-*` / `fb-*` evidence.
4. **Structured Review — 1:00.** Keep **Review** active, identify the result tabs
   and decision-relevant sections, then open and close one exact normalized
   evidence inspector with keyboard focus returning to its trigger.
5. **Analyst triage — 1:15.** Shortlist one opportunity, one risk, and one
   recommendation candidate; apply mixed dispositions and one bounded synthetic
   note. Use **Review source item**, then **Back to shortlist decision**. Confirm
   the triage, URL, and history remain unchanged.
6. **Opt-in continuity — 1:00.** Explain that save is metadata-only by default.
   Explicitly include current decision context, read the plaintext/no-encryption,
   sensitive-contents, no-TTL, backup/sync, no-secure-erase, and raw-file/full-
   report exclusions, then save and open Project Records.
7. **Historical and product-checkpoint close — 1:00.** Choose **Open saved
   decision**, inspect one decision and referenced evidence record, and close on
   the read-only/no-rerun/no-raw-upload/no-full-report boundary. State that the
   valid checkpoint found mixed, narrow provenance convenience, not human-user
   validation: retain the Steam News beat as-is and hold expansion pending human
   validation. A2, Reviews, crawlers, SteamKit, additional endpoints, and
   persistence remain unapproved.

Keep the narration practical. The proof is the movement from explicitly confirmed
user-supplied setup through human mapping to backend-owned evidence,
authoritative live triage, opt-in immutable continuity, and explicit read-only
historical inspection. The Steam News panel earns follow-on work only if it saves
real analyst effort; an HTTP 200 or attractive panel is not product success. Do
not read every result section, test case, or milestone aloud.

### Optional Short Example proof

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

## Current React evidence and optional technical review

![Current Structured Review and analyst decision workflow evidence](assets/current/react-structured-review-decision-workflow.png)

This direct current-main viewport capture is evidence for the current Structured
Review and analyst decision workflow only. It is not a complete workspace
overview; the shell and active Custom Analysis workflow are verified
separately in the live seven-beat walkthrough.

The fixed v0.7 image remains historical Release evidence for the Manual Intake
workspace captured at that tag.

![Historical v0.7 Manual Intake workspace](assets/releases/v0.7/react-manual-intake-workspace.png)

The v0.6-era image remains historical evidence for the earlier Local Analysis
Workspace checkpoint.

![Historical v0.6 React workspace](assets/react-workspace.png)

Use the material below only when a reviewer requests implementation-level detail;
do not repeat it during the timed seven-beat core path.

The live React shell uses the Phase 5A-A1 MUI theme, shared cards/buttons/status/
alert primitives, accessible MUI overwrite dialog, and MUI Title field.
Phase 5A-A2 adds symmetric MUI competitor/feedback batch panels plus aggregate
error alerts. Phase 5A-A3A adds MUI-backed candidate cards, and Phase 5A-A3B
applies the same foundation to Manual Intake workspace sections, filters, density
controls, readiness, handoff, and reset controls. Phase 5A-A4 adds controlled MUI
checkboxes, a selected-action panel, exact fail-closed blocker alert, and an
accessible confirmation dialog. Repository-authored visuals stay in external CSS
Modules. The v0.7 screenshot remains historical Release evidence and is not
rewritten to claim that the later foundation existed at the fixed tag.

Start the local-only FastAPI delivery wrapper:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

The sixteen current backend operations are:

```text
GET /api/health
GET /api/examples
POST /api/examples/{example_id}/run
GET /api/research-report-examples
POST /api/research-report-examples/{example_id}/run
POST /api/research-reports/igdb-game-profile
POST /api/custom/preview
POST /api/custom/run
POST /api/source-candidates/steam-news/fetch
POST /api/game-identities/resolve
POST /api/game-identities/wikidata/resolve
POST /api/projects
GET /api/projects
GET /api/projects/{project_id}
GET /api/projects/{project_id}/runs/{run_id}/decision-context
DELETE /api/projects/{project_id}
```

Set `GMI_PROJECT_STORAGE_ROOT` to an explicit local directory in the backend
process before startup when demonstrating Project Records. Do not enter or show
the root in the browser. IGDB is independently optional and requires backend-only
`GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET`; blank values make IGDB identity
and the separately guarded G4 source unavailable. The selected-game report also
requires `GMI_RESEARCH_REPORT_PROVIDER=openai`, its explicit report model, and
`OPENAI_API_KEY`; missing report configuration fails before any Twitch/IGDB call.
Never reveal any value in React, recordings, logs, screenshots, reports, or
exports. Wikidata requires no credential and makes one
fixed search call per explicit resolve. Use injected fake responses for ordinary
demos; any separately authorized limited live acceptance is not a reusable demo
permission. All candidates remain volatile non-evidence and require confirmation;
only confirmed title plus current objective may enter the bounded handoff.

In a second terminal, start the React five-destination workspace:

```powershell
cd frontend
npm install
npm run dev
```

In Research Workspace, activate **Open manual research tools**, then use
**Competitor CSV file** plus **Feedback TXT or CSV file** with small canonical
fixtures. Before importing, explain that selection
alone does not read, dirty, persist, or request. Invoke **Import competitor
candidates** and **Import feedback candidates**, show the atomic 1 MiB and 25/50-
record contracts, source-order/duplicate preservation, fresh Candidate defaults,
and safe errors. The importer never fetches Source URLs, retains the File or
filename, or creates `cmp-*` / `fb-*` evidence. Assign a useful mix of Candidate,
Approved for mapping, Deferred, and Excluded states. Keep one approved row
complete and another incomplete so the exact missing-field blockers and readiness
transition are visible. The existing batch panels remain available as an alternate
manual entry path.

Open **Save or recover workspace**, then choose **Save browser draft**. Read the
disclosure:
all candidate fields, raw feedback, source labels/URLs/types, review states, and
analyst notes may remain in the current origin/profile; the app does not encrypt,
sync, or automatically expire the value. Cancel once to prove zero writes and
focus return, then confirm. Inspect only the synthetic value at
`gmi.manual-intake-draft`: contract/version, canonical UUID/timestamps, revision
1, next sequences, exact allowlisted fields, no identity/objective/confirmation
epoch/workspace association, and no transient filter/density/selection/dialog/
handoff state. Reload, show the safe discovery summary without raw content or
automatic focus/Restore, then Restore explicitly and show that restored candidates
are Unbound. Edit one field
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
Markdown and JSON downloads remain available throughout.

Before shortlisting, point out the visible disabled analyst-brief action and its
availability reason. With one valid selection, activate **Download analyst
decision brief** and read the complete trust/privacy disclosure. Cancel once and
confirm focus returns to the action with no file, request, or storage effect. Open
the disclosure again—every attempt requires it—then choose **Download brief**.
Inspect `analyst-decision-brief.md`: its fixed title and eight ordered sections
identify `decision_brief_v1`, preserve authoritative decision order and note
classification, include only unique first-referenced normalized evidence, and
state the bounded current-response/privacy limits. Dynamic content remains plain
text. Confirm that the original report downloads are byte-for-byte separate and
that no API request, browser/app persistence, Project Records write, D1 capture,
or historical export occurred. Pending or failed reruns retain the same-response
action; a new completed response, reset, confirmed handoff, unavailable Review,
or presenter destruction clears it with the live triage.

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

### Engineering evidence for the optional technical review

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

Do not present the project as a general live research agent, crawler, broad Steam
integration, connector platform, production backend/API, deployed multi-user
product, source-scoring system, market-sizing model, GTM generator, localization
advisor, or representative research study. A1 remains the sole current-analysis
Source Candidate acquisition method; G4 is the sole automatic-report live source,
one exact-ID IGDB profile. C1 IGDB and E5 one-call Wikidata remain identity-only.

The demo may show one name Search starting both existing routes independently,
source states and completion-ordered groups, lightweight CC0 Wikidata cards, rich
IGDB cards when configured, their current-response release/relation context and
request-free detail disclosures, Advanced exact-ID-only lookup, manual zero-call
fallback, explicit confirmation, and identity/objective separation. Do not imply
completion order is quality, that either backend calls the other, or that the UI
merges, deduplicates, reconciles, or ranks candidates across providers. G3 does not
add candidate-specific IGDB links, deterministic non-game filtering, response
reconciliation, scoring, automatic selection, enrichment, or provider validation.

Do not claim credentials or tokens exist in the repository, that automated tests
made live provider calls, that bounded Hades acceptance validates broad candidate
quality, or that confirmation starts acquisition, creates evidence, or persists
identity. Do not claim identity export, provider registry, backend aggregation,
automatic fallback, post-selection enrichment, or additional provider support.
Schema `3c.3`, current-analysis mock default and OpenAI competitor-summary-only
scope, deterministic analyzers, and normalized current-run `cmp-*` / `fb-*`
evidence remain unchanged. G1 adds the separate checked-in-packet foundation and
`automatic_research_report_v1`; G2 adds one checked-in example catalogue/run pair
and a current-response React preview. G4 adds one selected exact-ID IGDB game-
profile source through the same report core/presenter. A second source, player
reviews, competitor/market/recent-announcement research, end-to-end multi-source
orchestration, cache, background job, history, and generic connectors remain absent.

Do not imply a durable candidate registry, multiple or named drafts, autosave,
arbitrary React project editing, saved-file recovery, automatic rerun, general
run history, decision edit/resave/history, cross-run identity/inheritance,
comparison, replay, historical or multi-record analyst decision export, draft
history/migration/export, full generated report retention, copied raw upload
files, application-layer encryption, secure erase, or backend/API behavior beyond
the sixteen current operations. The context handoff remains display-safe; Custom
retains fresh-file preview/run and unchanged C10A/C10A.1 multipart contracts.

Do not imply automatic analysis from saved metadata. Streamlit and React
saved-context flows require fresh competitor and feedback uploads; CLI has no
load/rerun. Preview and saved review facts remain display-only.

`v0.5-portfolio-demo` is the historical Phase 2 portfolio release. It does
not contain Phase 4C, the local-only FastAPI delivery wrapper, React, or C10B.

## Further reading

- [README](../README.md)
- [Current architecture](architecture.md)
- [Canonical schema `3c.3` sample report](sample_report.md)
- [Synthetic G1 automatic-report sample](sample_automatic_research_report.md)
- [G1 runtime contract](generalized_evidence_llm_automatic_report_foundation_contract.md)
- [Interview positioning](project-positioning.md)
- [Milestone history](history/milestone_history.md)
- [Phase 6G-G0 future automatic-report north-star planning](game_name_to_automatic_research_report_north_star_rebaseline_planning.md)
- [Historical Phase 6B-B0 guided-autonomy planning](game_name_first_product_north_star_autonomous_research_boundary_planning.md)
- [Backend/API boundary planning](backend_api_boundary_planning.md)
