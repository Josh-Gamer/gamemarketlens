# Post-v0.7 product checkpoint and next Release decision

## 1. Purpose and authority

**Decision:** complete one bounded release-readiness correction before preparing
the next Release. Do not add another runtime slice first.

The product now completes the bounded analyst job from explicit human intake
through current-response decision triage and optional immutable historical
continuity. The remaining blocking issue is the reviewer story: the nominal
5–8 minute walkthrough is too long, and the fixed v0.7 React screenshot is used
with current-product captions even though it predates the material post-v0.7
workflow. The unique next direction is therefore Candidate D — release-readiness
and reviewer assets.

This document is the decision record for **Phase 5E-E0 — Post-v0.7 Product
Checkpoint and Next Release Decision**, a `docs-only / review-only /
decision-only` slice. It does not implement the selected follow-up.

Authority was resolved in this order: GitHub pushed `main`; `AGENTS.md`;
`PROJECT_HANDOFF.md`; current public, architecture, planning, source, test, and
asset files; then milestone history. Historical planning does not override
current pushed code or stable governance.

## 2. Verified repository and Release baseline

| Authority item | Verified fact |
| --- | --- |
| Repository | `Josh-Gamer/game-market-intelligence-agent` |
| GitHub default branch | `main` |
| Pushed `main` | `e2c28d30848bb791a65de04d90c7a00ef51a5b14` |
| Pushed title | `docs: record Phase 5B-B7 push status` |
| Sole parent | `a8f0a73b3b7a80a56a66d653269db1329dc1a167` |
| Parent title | `feat: add Structured Review shortlist source navigation` |
| v0.7 annotated tag | `v0.7-intake-continuity` |
| Annotated tag object | `3f3cd510e66b5e23a8dc4311a8b10eee55d319d9` |
| Peeled target | `708caad3a40cf64ba0ba70d930e79aa153af55f2` |
| GitHub Release | `v0.7 — Analyst Intake and Continuity`, ID `354836133` |
| Release state | non-draft, non-prerelease, published `2026-07-16T02:41:14Z` |
| v0.7 to current `main` | 92 commits ahead, 0 behind; merge base is the peeled target |

The GitHub connector independently resolved `main`, the expected commit, and the
v0.7-to-`main` comparison. It did not expose the annotated tag object or complete
Release metadata. Read-only `gh api` calls independently verified those objects,
the exact parent, and the Release state. No tag or Release write occurred.

The isolated E0 branch is
`codex/phase-5e-e0-post-v07-product-checkpoint`, created from the exact verified
pushed baseline after fetch, clean-tree, divergence, branch-conflict, worktree,
and writability checks. At implementation-review time, E0 remained local and
uncommitted. Current delivery status is recorded in `PROJECT_HANDOFF.md`.

## 3. Product evolution since v0.7

The post-v0.7 delta is a coherent analyst-workflow expansion, not merely a list
of controls. Material implementation commits are included to distinguish current
runtime from fixed Release history.

### Manual Intake

| Capability group | Current capability | Material implementation evidence |
| --- | --- | --- |
| Presentation foundation | Shared MUI theme and primitives, external CSS Modules, migrated workspace chrome and candidate cards | A1 `98c8f2f`, A3A `6892199`, A3B `ded0d7e` |
| Bounded entry | Atomic competitor and feedback batch entry plus explicit competitor CSV and feedback TXT/CSV candidate import | A2 `b6261ad`, A7 `1ee3de4` |
| Human review | Candidate, Approved for mapping, Deferred, and Excluded states; exact readiness; selected confirmed atomic actions | A4 `bfb423b` |
| Local preparation aids | Review-state filter, card density, bounded find, independent section sorting, and aggregate blocker-to-field navigation | A5 `27b1dc6`, A8 `b481774`, A9 `d22e36f` |
| Recovery | Exactly one explicit same-origin browser draft with Save, Restore, Replace, and Clear; no autosave or automatic Restore | C1 `98a815a` |
| Handoff | Complete Approved rows only become fresh in-memory CSV Files; Custom still requires a new successful Preview | Current `ManualIntakeWorkspace` and shared handoff tests |

**Checkpoint finding:** Manual Intake is a complete bounded analyst-preparation
workflow. It supports entry, explicit classification, correction, recovery, and
handoff without turning Candidates into evidence. The remaining friction is
feature density during demonstration, not a missing primary-job action. Adding
more find, sort, filter, bulk, or persistence behavior would duplicate existing
capability and make the product story harder to explain.

Current boundaries remain explicit: React reads selected File content only after
a Manual Intake Import action; selection alone does not read; Custom does not
read File contents; imports create non-evidence Candidates; no URL is fetched or
validated; only backend normalization creates `cmp-*` / `fb-*` evidence.

### Structured Review

| Capability group | Current capability | Material implementation evidence |
| --- | --- | --- |
| Strict Review | Schema `3c.3` consumed-subset parser and fixed decision-relevant Review sections | B1 `ee79f88` |
| Evidence inspection | Semantic evidence controls resolve exact current-run normalized competitor or feedback records inline and fail closed per ID | B2 `bf3a012`, B2.1 `f87dff9` |
| Local navigation | Six-section index and matching Back focus with no URL/history/request state | B3 `319bb7e` |
| Analyst shortlist | Current-response selection over opportunities, risks, and recommendation candidates | B4 `f6eccca` |
| Decision triage | Four analyst-owned dispositions, optional 500-code-unit note, assessed counts, and atomic removal/clear | B6 `1fbe03b` |
| Source continuity | Exact shortlist-to-origin and origin-to-shortlist focus using `family:index` identity | B7 `a8f0a73` |

`CompletedResultPanel` remains the authoritative live shortlist and triage owner.
`StructuredResultReview` owns presentation, evidence detail, and local focus only.
A successful result replacement, reset, confirmed handoff, unavailable Review,
or presenter destruction clears live triage; raw-tab and ordinary mode round
trips for the same mounted result preserve it.

**Checkpoint finding:** Structured Review is a complete current-response analyst
decision workflow. A next-item shortcut or disposition-completeness control could
be bounded, but current evidence does not show that either blocks the primary job.
They would add another control before the product has a concise reviewer story.

### Decision continuity and Project Records

| Capability group | Current capability | Material implementation evidence |
| --- | --- | --- |
| Compatible default | Successful Custom save remains metadata-only unless the analyst explicitly opts in | D1 `1e3b6bd` |
| Immutable continuity | One initial save may atomically publish manifest, run, private snapshot projection, and decision sidecars | D1 `1e3b6bd` |
| Explicit sensitive read | Ordinary list/show exposes availability only; `Open saved decision` performs the sole run-scoped `no-store` read | D1 `1e3b6bd` |
| Historical inspection | Separate read-only view shows saved generated context, decisions, notes, trace, timestamps, and referenced evidence | D1 `1e3b6bd` |
| Historical scanability | Bounded local find, independent decision/evidence card counts, four-section index, and matching Back focus | D2 `2cd1f84` |
| Privacy boundary | Plaintext JSON, no app encryption, no TTL, no secure-erase guarantee; raw uploads and full reports excluded | D0/D1 contract and current storage/service tests |

**Checkpoint finding:** the historical workflow is clear, useful, and bounded.
It preserves analyst work without pretending to offer general history. Edit,
resave, rerun, comparison, cross-run matching, replay, and general Project
Records search remain absent. A meaningful next expansion in this area would
likely cross the approved API/storage/history boundary and require planning.

### Trust, privacy, and architecture

Current code and contract tests confirm:

- exactly ten FastAPI method/path operations; D1's explicit run-scoped read is
  the sole tenth operation;
- public Markdown/JSON schema `3c.3`;
- deterministic mock as the credential-free default;
- optional OpenAI limited to competitor-summary generation;
- deterministic player themes, opportunities/risks, recommendation candidates,
  and executive snapshot;
- accepted current-run evidence limited to normalized `cmp-*` / `fb-*` records;
- metadata-only project save by default;
- one optional immutable private decision-context projection;
- one explicit run-scoped sensitive read;
- one explicit C1 browser draft, separate from Project Records;
- no raw-upload, copied-input, full-path, or full-report-snapshot retention;
- no general run history, edit/resave, comparison, replay, connectors, auth, or
  deployment expansion.

The post-v0.7 contract changes within that list are deliberate and bounded:
C1 `98a815a` introduced the one explicit browser draft, and D1 `1e3b6bd`
introduced the optional private projection and sole tenth operation. Schema,
provider scope, deterministic analyzers, accepted-evidence semantics, public
reports, raw-input retention, and full-report retention did not change.

## 4. Current primary analyst workflow

The current product supports one end-to-end job:

```text
bounded analyst intake
→ explicit human mapping
→ fresh backend-owned normalization and evidence
→ structured evidence-backed review
→ live shortlist and decision triage
→ opt-in immutable continuity
→ explicit read-only historical inspection
```

This path is complete under the product's stated bounds. The analyst can prepare
small traceable inputs, decide which rows may enter the ordinary Custom path,
inspect cited output, record current follow-up treatment, and preserve only the
selected decision context for later read-only review. Every transition discloses
its authority: Candidate is not evidence, Preview is display-only, live triage is
analyst state, saved context is historical plaintext, and a new analysis still
requires fresh files and Preview.

## 5. Product completeness assessment

| Criterion | Finding | Release implication |
| --- | --- | --- |
| Primary analyst job completeness | Complete for the bounded job from intake through historical inspection | No blocking runtime slice |
| Narrative coherence | Coherent in architecture, but obscured by phase/control detail in reviewer docs | Compress the story |
| Demo burden | Not credible as written for 5–8 minutes | Blocking release-readiness correction |
| Boundary clarity | Strong in current code and authority docs | Preserve; explain once, not repeatedly |
| Runtime completeness | No observed primary-job blocker after A9, B7, and D2 | Freeze runtime for the next correction |
| Portfolio value | High: current `main` is 92 commits beyond v0.7 and adds Review, triage, draft recovery, and historical decisions | Sufficient next-Release delta |
| Release risk | No known correctness blocker; reviewer images and demo claims are stale | Correct assets/narrative before Release preparation |
| Scope discipline | More runtime would increase control density and demonstration cost | Prefer release-readiness work |

The product's strongest qualities are traceable evidence, explicit human
ownership, bounded persistence, and one shared analysis path across thin delivery
surfaces. Its remaining real frictions are presentation-level: too many valid
controls compete for time in the core demo, and current screenshots do not show
the strongest post-v0.7 capabilities.

## 6. Demo and narrative assessment

The section labeled **5–8 minute core path** contains 19 numbered steps. Counting
one distinct show, explain, invoke, confirm, or inspect obligation as one unit,
the path contains at least 80 action/claim units:

| Step | Minimum units | Core disposition |
| --- | ---: | --- |
| 1 | 2 | Keep: promise and trust boundary |
| 2 | 3 | Keep, but make it a single evidence trace |
| 3 | 5 | Keep only one short intake/import proof |
| 4 | 1 | Combine with intake mapping |
| 5 | 5 | Move draft cancel/revision proof to technical review |
| 6 | 5 | Move reload/discovery/revision proof to technical review |
| 7 | 5 | Move selection-cleanup proof to technical review |
| 8 | 5 | Move atomic selected-action proof to technical review |
| 9 | 4 | Move blocker failure case to technical review |
| 10 | 5 | Move filter/find/sort/density catalogue to technical review |
| 11 | 2 | Keep only the approved-only handoff result |
| 12 | 4 | Keep as a short transition to fresh Preview |
| 13 | 5 | Keep Review and one evidence record; do not exercise all index controls |
| 14 | 8 | Keep one representative shortlist/source round trip, not all families |
| 15 | 2 | Move metadata-only compatibility proof to technical review |
| 16 | 4 | Keep opt-in capture and one concise privacy statement |
| 17 | 3 | Keep explicit no-prefetch Open action |
| 18 | 8 | Keep one historical item/evidence trace; move exhaustive find/index cases out |
| 19 | 4 | Keep a concise privacy/non-goal close |

The current path cannot be performed reliably in 5–8 minutes without skipping
stated obligations. It repeatedly proves the same boundary through cancellation,
zero-request, focus, filter, and lifecycle cases. Those are valuable engineering
acceptance proofs, but they are not all core product proof.

### Recommended compressed narrative

Do not modify the walkthrough during E0. The next reviewer-story slice should
replace the core path with seven timed beats:

1. **Bounded intake — 45 seconds.** Open a small synthetic Manual Intake set and
   state that Candidates are planning data, not evidence.
2. **Explicit mapping — 60 seconds.** Approve one complete competitor and one
   feedback row, show one blocker correction, and hand off fresh Files.
3. **Backend authority — 60 seconds.** Complete a fresh Preview and deterministic
   mock Run; show that backend normalization creates `cmp-*` / `fb-*` evidence.
4. **Evidence-backed Review — 75 seconds.** Inspect the structured Review and one
   exact evidence record.
5. **Live decision triage — 75 seconds.** Shortlist representative items, set one
   disposition/note, and perform one source/Back focus round trip.
6. **Immutable continuity — 60 seconds.** Opt into one save, state the plaintext
   and bounded-retention contract once, and open Project Records.
7. **Historical inspection — 60 seconds.** Explicitly open the saved decision,
   inspect one item and referenced evidence, then close on read-only/no-rerun and
   no-raw/full-report retention.

This is approximately 7 minutes including transitions. Browser draft conflict,
all filters/sorts/density modes, selected bulk actions, every failure case, every
index control, race handling, zero-request instrumentation, CLI, and storage
internals belong in optional deeper technical review.

The current screenshots do not support this compressed narrative: none shows the
post-v0.7 structured Review, shortlist/triage, or historical decision context.

## 7. Screenshot and reviewer-asset freshness audit

Repository-wide Markdown search found five references to three image assets: all
three are embedded by `README.md`, while `docs/demo_walkthrough.md` also links the
two React assets.

### `docs/assets/releases/v0.8/streamlit-demo.png`

- **Dimensions:** 1280 × 720, 24-bit RGB.
- **Introduction/latest asset commits:** introduced at `dd349a2` on 2026-06-22;
  last replaced at `1512726` on 2026-07-03.
- **Intended meaning and caption:** the README calls it the Streamlit
  credential-free reference demo.
- **Observable state:** a deterministic evidence-backed result with citation
  audit/source-register content and supplied metadata boundaries.
- **Current-main comparison:** Streamlit's evidence/report/export role and schema
  boundary remain stable. The image does not represent the broader React product,
  but its caption does not claim that it does.
- **Classification:** **current and representative** for the stable Streamlit
  reference surface.
- **Action:** retain unchanged; do not use it as the sole current-product asset.

### `docs/assets/react-workspace.png`

- **Dimensions:** 1920 × 1467, 24-bit RGB.
- **Introduction/latest asset commit:** `30117e9` on 2026-07-13.
- **Intended meaning and caption:** historical v0.6-era Local Analysis Workspace.
- **Observable state:** three top-level modes without Manual Intake; Custom
  Analysis, display-safe Preview, raw Markdown/JSON/Trace/Audit/Sources result
  tabs, and the earlier backend capability set.
- **Current-main comparison:** it predates the four-mode intake workspace,
  structured Review, shortlist/triage, C1 draft, D1 continuity, and D2 historical
  scanability.
- **Classification:** **historical but correctly labeled**.
- **Action:** retain as comparison evidence.

### `docs/assets/releases/v0.7/react-manual-intake-workspace.png`

- **Dimensions:** 2560 × 3675, 24-bit RGB.
- **Introduction/latest asset commit:** `49bd123` on 2026-07-16, the v0.7 Release
  preparation checkpoint.
- **Intended meaning:** fixed v0.7 Manual Intake Release evidence.
- **Observable state:** four modes; legacy Manual Intake presentation; shared
  review-state filter; competitor/feedback candidate cards; feedback batch entry;
  mapping readiness and aggregate handoff blockers. It does not show the later
  MUI foundation, selected review actions, local find, saved browser draft, file
  import, independent sorting, blocker-to-field navigation, structured Review,
  evidence inspector, shortlist/decision triage, decision continuity, or
  historical read-only view.
- **Caption state:** `README.md` line 398 and `docs/demo_walkthrough.md` line 147
  call it current, while the walkthrough later correctly states that it remains
  historical v0.7 Release evidence. The current captions are therefore
  internally inconsistent.
- **Classification:** **historical and useful for comparison**, but **stale or
  misleading when captioned as current**.
- **Action:** preserve the fixed v0.7 asset; relabel its current references as
  historical and add a separate current-main React asset.

**Do current screenshots adequately represent current `main`? No.** They
accurately preserve Streamlit and historical checkpoints, but no current asset
shows the material post-v0.7 analyst-decision workflow.

**Screenshot decision:** `Screenshot refresh should be the next release-readiness
slice`.

## 8. Streamlit checkpoint decision

**Retain unchanged through the next Release.**

Streamlit still provides a unique single-process, credential-free proof of the
shared evidence/report/export core. React now covers Examples, Custom Preview and
Run, evidence inspection, and current-response downloads, but the complete React
product story requires FastAPI plus Vite and an explicit backend storage root for
Project Records. Streamlit therefore remains useful for setup resilience,
modular-monolith proof, and comparison with the React product surface.

Streamlit also carries test and documentation cost, and React is clearly the
primary product-evolution surface. That cost does not justify deprecation before
the next Release. At least one Release overlap period should precede any future
removal. A future deprecation-planning slice may be considered after the next
Release; E0 does not approve or begin it.

## 9. Candidate comparison

| Criterion | A — Continue Structured Review | B — Continue Manual Intake | C — Continue Project Records | D — Release-readiness and reviewer assets |
| --- | --- | --- | --- | --- |
| Real user friction | No blocking friction observed | No blocking friction after A9 | No blocking read-only friction after D2 | Clear: stale current imagery and non-credible demo length |
| Product value | Incremental convenience | Incremental convenience | Incremental historical convenience | High reviewer comprehension and release confidence |
| Boundedness | A shortcut could be bounded | A small control could be bounded | Meaningful work trends toward history/API scope | High; docs and reviewed assets only |
| Boundary risk | Low-medium; could imply workflow completion/scoring | Medium; control density and persistence pressure | High; edit/history/comparison pressure | Low-medium; privacy-safe capture and authority accuracy |
| Portfolio value | Modest | Modest | Modest without broader history | High; makes the 92-commit delta legible |
| Duplication risk | High after B3/B4/B6/B7 | High after A4/A5/A7/A8/A9/C1 | High after D1/D2 | Low |
| Planning prerequisite | User-friction evidence needed | User-friction evidence needed | Dedicated planning likely needed | Exact capture/story acceptance only |
| Verification feasibility | Full frontend/browser suite | Full frontend/browser/file interaction | Full frontend/backend/storage/browser suite | Static checks plus bounded browser/asset acceptance |
| Effect on demo complexity | Adds another control | Adds another control | Adds another historical control | Reduces the core path |
| Effect on release readiness | Delays without closing a known blocker | Delays without closing a known blocker | Delays and may expand risk | Directly closes the known blocker |

**Selected direction:** Candidate D only.

## 10. Selected checkpoint outcome

**Complete one bounded release-readiness correction first.**

This is Outcome 2, not Outcome 1, because the current README/walkthrough image
captions and the 19-step “5–8 minute” claim are concrete, independently fixable
reviewer-readiness defects. It is not Outcome 3 because current evidence does not
show a missing runtime action that prevents the primary analyst job.

Runtime should remain frozen through the correction. After that slice is
implemented, verified, reviewed, and separately integrated, the repository can
make the next Release identity and packaging decision. E0 itself does not select
a version number, create a tag, or create a Release.

## 11. Recommended next bounded slice

### Phase 5E-E1 — Current React Reviewer Story and Asset Refresh

**Class:** `docs-and-assets-only / release-readiness`; proposed only, not approved
or implemented by E0.

**User story:**

> As a reviewer, I can understand the post-v0.7 analyst workflow in 5–8 minutes
> from one current, privacy-safe React image and one compressed product narrative,
> without confusing fixed Release history with current `main`.

**Proposed scope:**

1. Add one current-main PNG at
   `docs/assets/current/react-structured-review-decision-workflow.png`.
2. Use a 1920 × 1440 viewport target for the current React Custom Analysis
   Review state with deterministic mock and exact synthetic/privacy-safe input.
3. Use the single image as a primary visual proof that clearly shows the current
   four-mode shell; a successful Custom Analysis Review; the Analyst shortlist
   summary; one selected opportunity, risk, and recommendation candidate;
   representative mixed dispositions; one bounded synthetic analyst note; and at
   least one `Review source item` action. Keep private paths, real URLs, secrets,
   and sensitive notes out of the image.
4. Do not require the same image to show an open evidence inspector, a source
   card, or `Back to shortlist decision`; verify those interactions separately in
   E1 browser acceptance and the compressed walkthrough.
5. Preserve the v0.7 image at its fixed path and relabel it as historical Release
   evidence in `README.md` and `docs/demo_walkthrough.md`.
6. Replace the walkthrough's 19-step core with the seven-beat narrative in
   Section 6; move exhaustive filters, sort, density, draft conflict, failure,
   focus, request, and lifecycle proofs to optional technical review.
7. Compress the reviewer-facing 60-second positioning so it leads with the
   end-to-end analyst job rather than phase chronology.
8. Add an explicit historical qualifier to the D0 non-approval statement for
   clarity while preserving the factual D0 approval boundary and the separately
   delivered D1 status.
9. Align links, captions, and current/fixed-Release wording without changing
   runtime contracts. Limit the new image caption to current Structured Review
   and analyst decision workflow evidence rather than claiming complete React
   workspace coverage.

**Likely repository scope:** the new PNG, `README.md`,
`docs/demo_walkthrough.md`, `docs/project-positioning.md`, and
`docs/decision_continuity_planning.md`, plus later compact status files only if
separately authorized by the normal Git follow-through.

**Explicit non-goals:** no React, Streamlit, CLI, backend, test, dependency,
configuration, schema, provider, analyzer, evidence, storage, privacy, retention,
API, download, report, tag, or Release change; no overwrite, move, or deletion of
fixed v0.7/v0.6 assets; no new runtime control.

**API/storage/schema impact:** none. Ten operations, public schema `3c.3`, private
version-1 sidecars, metadata-only default, and all retention boundaries remain
unchanged.

**Verification:** exact GitHub baseline and isolated-worktree preflight; synthetic
fixture and screenshot privacy review; documented 1920 × 1440 viewport target;
PNG metadata and link resolution; README/walkthrough/positioning authority
review; Markdown heading/fence/table/link checks;
UTF-8/LF/final-LF/trailing-whitespace and file-mode checks; complete diff; no
source/test/config changes; `git diff --check`. E1 browser acceptance and the
compressed walkthrough must separately verify and explain one exact normalized
evidence inspector, one shortlist-to-source jump, matching Back-to-shortlist
focus continuity, preserved triage, expected network, a clean console,
keyboard/focus continuity, and 320/390/640 CSS-pixel reflow. Real Chrome 200%
remains required under the Release-readiness rule and must be reported separately
from deterministic reflow. Native picker and Save As are not required unless E1
acceptance explicitly adds them.

**Screenshot assets included:** yes, exactly one new current-main React PNG;
existing fixed v0.6/v0.7 binary assets remain unchanged.

## 12. Explicit non-goals

E0 does not:

- implement E1 or any runtime slice;
- modify README, architecture, positioning, walkthrough, planning, source, tests,
  configuration, dependencies, or image assets;
- choose a next Release version or identity;
- create or change a tag or GitHub Release;
- approve connectors, crawling, live search, broader APIs, auth, deployment,
  provider/analyzer/evidence expansion, schema change, general history, decision
  editing, rerun, comparison, replay, or full report retention;
- approve Streamlit deprecation; or
- authorize commit, merge, push, pull request, or Git follow-through.

## 13. Verification and evidence limitations

### Public-authority stale audit

| Target | Classification | Finding |
| --- | --- | --- |
| `AGENTS.md` | correct operational wording | Current stable boundary and lifecycle-wording rules are accurate. |
| `PROJECT_HANDOFF.md` | correct operational wording plus valid history | Current pushed status is accurate; older branch-local language is milestone-scoped. |
| `README.md` | current contradiction | The v0.7 asset is captioned as current despite describing later workflow it cannot show. |
| `docs/architecture.md` | current and correct | Ten operations, D1 read, current ownership, and privacy boundaries match code/tests. |
| `docs/project-positioning.md` | current but overlong | Capability facts are current; the “60-second” narrative is implementation-heavy. |
| `docs/demo_walkthrough.md` | current contradiction | “5–8 minute” conflicts with 19 steps/at least 80 obligations; v0.7 link is called current and historical in the same section. |
| `docs/structured_review_decision_workflow_planning.md` | valid historical / explicitly time-scoped | B5/B6 nine-operation and no-persistence statements are historical B6 facts; current D1 boundary is separately stated. |
| `docs/decision_continuity_planning.md` | valid historical wording with insufficient time qualification | At D0 completion, D0 did not approve D1; D1 was later independently approved, implemented, and delivered. E1 may add `At D0 completion` or an equivalent qualifier for clarity, but should preserve rather than delete or describe as erroneous the factual D0 approval boundary. |
| `docs/history/milestone_history.md` | valid historical wording | The ledger intentionally records completed pushed slices and omits temporary branch-local states. |

The current README/walkthrough contradictions do not block E0's conclusion
because current GitHub code, `AGENTS.md`, `PROJECT_HANDOFF.md`, architecture, and
tests resolve the current runtime unambiguously. They do require the bounded E1
authority/story alignment before Release preparation.

The decision-continuity item is not a current runtime authority contradiction.
At D0 completion, D0 did not approve D1; D1 was later independently approved,
implemented, and delivered. E1 may add `At D0 completion` or an equivalent
historical qualifier for clarity while preserving the factual D0 approval
boundary and the separately delivered D1 status. It should not describe the
historical statement as erroneous or delete it.

E0 performed repository-file image inspection and metadata review, not a live
current-UI comparison. No server was started, no temporary screenshot was added
to Git, and no browser acceptance was attempted or passed.

Runtime gates were intentionally omitted — not passed:

```text
Ruff format
Ruff lint
mypy
pytest
frontend typecheck
Vitest
frontend build
browser acceptance
real Chrome 200%
native picker
downloads
Save As
```

The historical milestone ledger is not modified by E0 because its declared
purpose is completed project slices and it explicitly omits temporary
branch-local states. E0's uncommitted local status belongs in
`PROJECT_HANDOFF.md`; a ledger row would incorrectly imply delivery.

## 14. Exit criteria

E0 is ready for review when the local diff contains only this decision document
and the compact handoff pointer; both remain uncommitted, unmerged, and unpushed.
Static verification must confirm Markdown structure, relative and image links,
UTF-8 without BOM, LF/final LF, no trailing whitespace, unchanged file modes, no
binary/source/test/config changes, and a clean approved scope.

The next action requires separate user approval for E0 review, local commit,
fast-forward merge, push, compact status correction, and second push. No E1,
tag, or Release action is approved by this document.
