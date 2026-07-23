# Structured Review decision workflow planning

## 1. Purpose and status

**Phase 5B-B5 — Structured Review Decision Workflow Planning** was the
`docs-only`, `planning-only`, no-runtime slice that selected the decision
semantics following the implemented Phase 5B-B4 analyst shortlist.

At B5 completion, no controls, notes, persistence, exports, Project Records, API
operations, or decision log had been implemented. B6 was proposed only,
unapproved, and not implemented at that time. **Phase 5B-B6 — Structured Review
Current-Response Decision Triage MVP** was later separately approved and is now
**implemented, committed, fast-forward merged, pushed, and status-corrected**.
Its material implementation is
`1fbe03b60379356a3540f224f84352d4f8e142e0`; current pushed `main` at this B6
closure review is `4d8de6817182497fc95bf9de8e48c89884c63ef4`.

This document distinguishes four states of authority:

- B4 shortlist facts inherited by the current B6 runtime;
- historical planning decisions approved and pushed in B5;
- the current pushed, current-response-only B6 runtime; and
- future Phase 5D durable continuity work.

## 2. Current B4 facts

The current implemented shortlist contract is:

- `CompletedResultPanel` is the authoritative shortlist owner;
- only opportunities, risks, and recommendation candidates are eligible;
- identity is a current-response `family:index` key;
- duplicate titles remain independent because position, not title, identifies an
  item;
- Example and Custom presenters own isolated state;
- selection survives Review/raw-tab switching, ordinary app-mode switching, an
  evidence inspector, Review index/Back navigation, pending or failed reruns,
  metadata-save activity, and cancelled context handoffs while the same completed
  response and presenter remain authoritative;
- selection clears on completed-response replacement, unavailable Structured
  Review, Start New / Reset, confirmed Manual Intake or Project Records handoff,
  and presenter destruction; and
- persistence is none.

The shortlist never enters analysis, evidence, preview/run requests, Markdown,
public JSON, downloads, Project Records, browser storage, backend storage, or an
API payload. B4 is volatile analyst-owned attention selection, not durable
workflow or decision state.

## 3. User problem

B4 answers which items deserve analyst attention. It does not answer what
follow-up treatment the analyst chooses, or why.

The next bounded capability is therefore **current-response decision triage**.
It is not persistence-first. The first useful runtime should help an analyst
record a present treatment and optional rationale while the completed response
is still mounted, without turning the result into a durable project workflow.

## 4. Selected terminology

### Shortlist

A current-response analysis item selected for explicit analyst decision review.

### Decision disposition

The analyst's current treatment of a shortlisted analysis item for follow-up
purposes.

### Analyst note

Optional current-response context explaining the analyst's assessment or
disposition.

### Decision log

A durable ordered history of decision records, including prior outcomes and any
future timestamp, author, revision, or audit context. The first decision-triage
runtime does not implement a decision log.

Do not use `Accept` or `Reject` as user-facing disposition labels. Those terms
can be mistaken for evidence acceptance, source acceptance, analyzer-output
approval, or final strategy approval.

## 5. Exact disposition model

Only these four values and labels are allowed:

| Value | Label | Exact meaning |
| --- | --- | --- |
| `not_assessed` | Not assessed | Shortlisted but no follow-up disposition has been recorded. |
| `advance` | Advance for follow-up | Continue additional validation, investigation, or action planning; not final strategy approval. |
| `hold` | Hold for later review | Retain for possible later consideration, with no current follow-up action. |
| `no_current_follow_up` | No current follow-up | Reviewed with no intended further work from this response; does not invalidate analysis or evidence. |

Disposition rules:

- every newly shortlisted item starts at `not_assessed`;
- no item advances automatically;
- the product does not infer a disposition;
- disposition does not rank or score items;
- disposition is analyst-owned state, not analyzer output; and
- only `advance`, `hold`, and `no_current_follow_up` count as assessed.

## 6. Eligible entities

Decision state is allowed only for a currently shortlisted:

- opportunity;
- risk; or
- recommendation candidate.

The following are not eligible for decision state:

- executive snapshot items;
- competitor-summary claims;
- player-feedback themes;
- evidence records;
- source-register entries;
- Audit rows;
- project context;
- Manual Intake candidates; or
- raw result views.

Shortlist membership is a prerequisite. An unshortlisted item cannot bypass the
shortlist and receive a disposition or analyst note.

## 7. Shipped B6 runtime contract

The shipped runtime is named:

**Phase 5B-B6 — Structured Review Current-Response Decision Triage MVP**

Its status is **implemented, committed, fast-forward merged, pushed, and
status-corrected**. It remains a frontend-only, current-response-only,
no-persistence slice.

Primary user story:

> As an analyst reviewing a completed result, I can shortlist an opportunity,
> risk, or recommendation candidate, record whether it should advance, be held,
> or receive no current follow-up, and optionally record a brief rationale,
> without changing the analysis, evidence, exports, saved records, or backend
> state.

## 8. Exact conceptual state model

The implemented B6 presenter state is:

```text
shortlistSelection:
  ReadonlySet<ResultShortlistKey>

decisionByKey:
  ReadonlyMap<ResultShortlistKey, ResultDecisionDraft>
```

Each draft is:

```text
ResultDecisionDraft:
  disposition:
    not_assessed
    advance
    hold
    no_current_follow_up

  note:
    string
```

The state invariants are:

1. `decisionByKey` keys are always a subset of `shortlistSelection`.
2. A new selection gets `not_assessed` and an empty note.
3. Removing an item removes its decision and note in the same state transition.
4. Clear all removes every shortlist item, disposition, and note together.
5. Re-selecting a removed item starts from the fresh default.
6. Duplicate titles remain distinct through `family:index`.
7. State is never restored by title, evidence, analysis text, or content hash.
8. Malformed, stale, and out-of-range keys never render decision state.
9. State updates are immutable.
10. State transitions and counts are implemented through testable pure helpers.

## 9. State ownership

`CompletedResultPanel` remains the single authoritative owner of both shortlist
selection and current-response decision drafts. `StructuredResultReview` remains
controlled presentation.

Do not move this state to:

- `App`;
- global context;
- Manual Intake;
- the C1 browser draft;
- Project Records;
- FastAPI;
- Python services; or
- a new decision store.

Example and Custom completed-result presenters remain isolated from one another.

## 10. Interaction contract

### Location

Disposition and note controls appear only inside the existing **Analyst
shortlist** summary. The original opportunity, risk, and recommendation cards
retain only their shortlist checkbox; they do not duplicate decision controls.

### Ordering

The summary preserves:

1. Opportunities;
2. Risks; and
3. Recommendation candidates.

Items retain authoritative array order within each family. Disposition never
changes order.

### Per-item controls

Each shortlisted item includes:

- title;
- family context;
- disposition control;
- optional analyst note;
- note guidance; and
- Remove.

Use native semantics or an appropriate MUI form control. Do not create an
unnecessary custom keyboard model.

### Analyst note contract

The note contract is exact:

```text
optional
maximum 500 characters
current-response-only
not saved
not part of the analysis
```

Whitespace-only text is treated as empty in status and destructive-action
wording. Meaningful note text is not silently rewritten. Notes enter React
memory directly, have no separate Save action, and carry no autosave claim.
Refresh, remount, or presenter destruction loses them. Notes never enter a
request.

### Status summary

The summary displays:

```text
<selected count> selected
<assessed count> assessed
<not-assessed count> not assessed
```

`assessed` means only that disposition is not `not_assessed`. Do not describe
this count as accepted, approved, validated, prioritized, or completed.

### Remove

Remove clears shortlist membership, disposition, and note together. If the item
is assessed or has a meaningful note, visible wording and the accessible name
must state that the current-response decision will be discarded. Do not add a
confirmation modal.

After Remove, focus returns to the originating shortlist checkbox. If that target
is unavailable, focus returns to the Analyst shortlist heading.

### Clear all

Clear all removes all selections, dispositions, and notes. If any item is
assessed or has a meaningful note, visible wording and the accessible name must
state that decisions will also be discarded. Focus returns to the Analyst
shortlist heading. Do not add a confirmation modal.

### Outcome updates

Only the latest current state is retained. B6 does not retain a previous
outcome, timestamp, author, revision, or audit history.

## 11. Lifecycle

Preserve decision state through:

- Review/raw-tab switching;
- ordinary app-mode switching while the presenter remains mounted;
- evidence inspector interaction;
- Review index / Back navigation;
- a pending rerun;
- a cancelled rerun;
- a failed rerun;
- edits that retain the previous completed result;
- metadata-save pending, success, or failure;
- cancelled Manual Intake handoff; and
- cancelled Project Records handoff.

Clear decision state on:

- a new successful completed response;
- unavailable Structured Review;
- Start New / Reset;
- confirmed Manual Intake handoff;
- confirmed Project Records handoff;
- presenter destruction;
- App remount;
- refresh; and
- browser-tab close.

A stale or aborted response must never restore decision state that has already
been cleared.

## 12. Identity

B6 continues to use `family:index`. The identity is valid only within one
completed response.

Do not match decision state across responses by:

- title;
- analysis text;
- rationale;
- evidence IDs;
- `derived_from`;
- source labels;
- content similarity; or
- content hash.

Content hashing is not selected. Any requirement to restore after a successful
rerun, refresh, Project Record handoff, or historical-result load immediately
moves the problem to Phase 5D planning.

## 13. Persistence and privacy

The B6 contract is:

```text
persistence: none
```

Decision state and analyst notes do not enter:

- `localStorage`;
- `sessionStorage`;
- IndexedDB;
- the C1 Manual Intake draft;
- Project Records;
- `LocalJsonStorage`;
- `ProjectPersistenceService`;
- FastAPI;
- analytics;
- URL/history state; or
- exports.

Analyst notes may contain sensitive commercial judgment. The first runtime keeps
them in process memory only and clearly discloses **not saved**. It must not reuse
the C1 storage key, draft contract, or serializer.

## 14. API and storage

The local FastAPI wrapper remains at exactly nine operations. B6 adds no:

- decision create, update, delete, or list operation;
- Project Record append behavior;
- manifest or run field;
- decision store;
- idempotency contract;
- atomic write contract;
- multi-tab conflict behavior; or
- browser/backend synchronization.

Project Records remains metadata-only and contains neither shortlist selection
nor decision state.

## 15. Analysis, evidence, and output boundary

Decision state does not change:

- analyzer outputs;
- competitor summary;
- player-feedback themes;
- opportunities or risks;
- recommendation candidates;
- executive snapshot;
- normalized evidence;
- citation validation;
- Audit;
- Sources; or
- Trace.

A disposition is not evidence acceptance, source validation, credibility,
ranking, freshness, mapping approval, final strategy, or a generated
recommendation.

The following remain unaffected:

- Markdown;
- public JSON schema `3c.3`;
- raw JSON;
- Trace;
- Audit;
- Sources;
- Markdown download;
- JSON download; and
- metadata-save payload.

Do not add any public or export field resembling `shortlist`, `decision`,
`disposition`, or `analyst_note`. Analyst-only export is deferred.

## 16. Accessibility

The B6 implementation provides:

- explicit item, disposition, note, helper, and error relationships;
- accessible names containing family and title, with duplicate-title controls
  still programmatically distinguishable;
- native keyboard behavior;
- a visible and programmatic note label;
- polite selected/assessed count announcements;
- no focus movement during ordinary typing or disposition changes;
- preserved B4 checkbox focus behavior;
- deterministic Remove and Clear all focus return;
- fallback focus when the original target is unavailable;
- unique IDs when Example and Custom presenters coexist;
- disposition meaning that is not communicated by color alone; and
- safe text rendering without untrusted HTML.

Repository-authored visuals remain in external CSS or CSS Modules. Do not add
inline style, MUI `sx`, MUI/Emotion `styled`, Emotion `css`, `GlobalStyles`, or
component-local CSS-in-JS.

## 17. Responsive expectations

B6 deterministic acceptance exercises:

```text
320 CSS px
390 CSS px
640 CSS px
```

At every width there must be no page-level horizontal overflow, clipped titles,
controls, notes, counts, or actions, overlap, off-screen Remove or Clear all, or
loss of information or functionality. Notes may become full-width when needed.
Long duplicate titles wrap safely and focus indicators remain visible.

B6 should not introduce sticky/fixed UI, global typography changes, major
breakpoint changes, or a complex modal. Real Chrome 200% remains governed by the
stable conditional rule in `AGENTS.md`; the 640 px proxy is not proof of real
browser zoom.

## 18. B6 implementation verification matrix

At B5 completion, this matrix defined the future B6 acceptance contract without
executing it. B6 later completed verification, commit, fast-forward merge, push,
and status correction. `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` are authoritative for the completed
verification record.

### Pure helper tests

- exact four-value enum and labels;
- immutable updates and fresh defaults;
- 500-character note bound and meaningful-note detection;
- shortlist-subset invariant;
- malformed, stale, and out-of-range key rejection;
- duplicate-title identity;
- authoritative family/item ordering;
- Remove/Clear cleanup; and
- selected, assessed, and not-assessed counts.

### Component tests

- eligible families only;
- no decision controls for unshortlisted items;
- default Not assessed and all four disposition values;
- optional note and accessible relationships;
- destructive wording for meaningful decision state;
- Remove/Clear focus behavior;
- evidence inspector unchanged;
- unavailable Review behavior; and
- raw views exclude decision state.

### Lifecycle tests

- raw tabs and ordinary mode switching;
- Example/Custom isolation;
- pending, cancelled, failed, and successful reruns;
- Start New / Reset;
- metadata-save pending/success/failure;
- cancelled and confirmed handoffs;
- presenter unmount; and
- stale-response safety.

### Boundary tests

- zero new requests;
- zero storage writes;
- no C1 dirty-state change;
- no Project Records, preview, or run fields;
- no export/download changes;
- no Trace/Audit/Sources changes;
- no File reads; and
- exactly nine API operations.

### Full implementation gates

At B5 completion, the acceptance contract required the future B6 slice to run:

```text
frontend typecheck
focused tests
adjacent tests
canonical full Vitest 4 default-parallel suite
production build
Ruff format check
Ruff lint
mypy
pytest
git diff --check
encoding/EOL checks
Connected Chrome
320/390/640 acceptance
```

## 19. Explicit out-of-scope

B5 and the implemented, pushed B6 do not include:

- persistence or refresh recovery;
- cross-session or cross-run matching;
- durable IDs;
- a decision log or history;
- timestamps or revisions;
- priority, ranking, or scoring;
- owner, assignee, team, due date, or reminders;
- task creation;
- comments, threads, or attachments;
- multiple decisions per item;
- bulk disposition;
- Project Records linkage;
- snapshots, run history, comparison, or replay;
- analyst export;
- public output or schema changes;
- backend or API changes;
- provider, analyzer, or evidence changes;
- connectors; or
- Streamlit/CLI parity.

## 20. Stop conditions

Stop and return to planning if a later expansion requires any of:

1. surviving refresh;
2. surviving a successful rerun;
3. Project Records restoration;
4. cross-run comparison;
5. durable identity;
6. content hashing;
7. snapshot linkage;
8. note persistence;
9. browser or backend storage;
10. a tenth API operation;
11. multi-tab conflict behavior;
12. owner or due-date fields;
13. decision history;
14. analyst export;
15. a public report or schema change;
16. bulk decisions; or
17. collaborative or multi-user behavior.

## 21. Phase 5D boundary

The durable track is:

**Phase 5D — Analysis History / Decision Continuity**

The separately approved, docs-only planning authority is
[Phase 5D-D0 — Decision Continuity Planning](decision_continuity_planning.md).
D0 closes the planning contract for snapshot-scoped identity, shortlisted-only
decision-context projection, referenced evidence, backend-owned sidecars, atomic
capture, private versions, API proposals, privacy, retention/deletion,
idempotency/conflict, and old-record compatibility.

D0 does not change the B6 runtime. B6 remains current-response-only volatile
triage owned by the mounted `CompletedResultPanel`; `family:index` remains valid
only within that response, and successful result replacement still clears the
triage. Project Records remains metadata-only, the API remains exactly nine
operations, schema `3c.3` remains unchanged, and no decision context is retained.

The unique future runtime proposal is **Phase 5D-D1 — Snapshot-Scoped Decision
Continuity Capture and Read-Only Restore MVP**. D1 is proposed only, not approved,
and not implemented; the proposed read-only tenth operation is likewise not
approved.

The boundary is:

```text
Phase 5B:
current-response review and ephemeral decision triage

Phase 5D-D0:
approved planning contract only

Phase 5D-D1:
proposed durable capture and read-only restore; no runtime approval
```

## 22. Exit criteria

At its pushed completion, B5 had locked all of the following without leaving a
future implementation to choose them independently:

- selected terminology;
- the exact four disposition values and meanings;
- shortlist as prerequisite and the three eligible families;
- the optional 500-character current-response note;
- `CompletedResultPanel` ownership;
- `family:index` identity;
- preserve/clear lifecycle;
- Remove and Clear all cleanup and focus semantics;
- no persistence and explicit note privacy;
- exactly nine API operations and no Project Records change;
- no analysis, evidence, report, export, download, or schema change;
- accessibility and responsive expectations;
- future verification matrix;
- explicit out-of-scope items and stop conditions;
- the Phase 5D handoff; and
- B6 as proposed only, unapproved, and not implemented at that time.

Those remain the historical B5 exit criteria. B6 later received separate explicit
approval and is now implemented, committed, fast-forward merged, pushed, and
status-corrected, as recorded in Sections 1, 7, and 18. The Phase 5D boundary
remains unchanged.
