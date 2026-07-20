# Manual Intake draft persistence and recovery planning

## 1. Purpose and status

Phase 5C-C0 — Manual Intake Draft Persistence and Recovery Planning is a
`docs-only`, `planning-only`, no-runtime slice. It records a bounded candidate
contract for future implementation; it does not add browser storage, backend
storage, API behavior, tests, dependencies, configuration, or any other runtime
behavior.

Current Manual Intake candidates, review states, analyst notes, ID counters, and
presentation state remain React-process-memory-only. Phase 5C-C1 — Manual Intake
Saved Browser Draft MVP is only a future candidate and still requires separate
runtime implementation approval. Public schema `3c.3`, exactly nine local
FastAPI operations, deterministic mock default, competitor-summary-only OpenAI
scope, deterministic analyzers, accepted current-run `cmp-*` / `fb-*` evidence,
citation-coverage Audit, supplied-metadata Sources, explicit-root metadata-only
Project Records, and the current no-raw-upload/no-generated-snapshot retention
boundaries remain unchanged.

This planning document does not authorize runtime implementation.

## 2. Authority and current code facts

This plan was prepared against GitHub pushed `main` at
`f4c59407fe3ff1fb0849d905304c85eeb5d6df26` (`docs: record Phase 5B-B3 push
status`) and the code present at that exact baseline.

### Lifecycle

`App.tsx` always renders the Manual Intake panel and hides it when another mode
is active, so ordinary Examples, Custom Analysis, Manual Intake, or Project
Records mode switching keeps `ManualIntakeWorkspace` mounted and preserves its
candidate state. Project Records itself is conditionally mounted, but Manual
Intake is not. Reload, App remount, tab/browser close, or crash remain the main
refresh-loss boundaries. The current Reset action explicitly discards volatile
candidate arrays, notes, selection/action state, filter/density state, batch
state, statuses, and ID counters.

### Candidate contract in current code

Current competitor candidate fields are exactly:

```text
id
review_state
name
genre
platforms
positioning
differentiators
source_label
source_url
source_type
provenance_note
boundary_reuse_note
review_note
decision_reason
```

Current feedback candidate fields are exactly:

```text
id
review_state
source_label
source_url
source_type
feedback
provenance_note
boundary_reuse_note
review_note
decision_reason
```

The four current review states are exactly `candidate`,
`approved_for_mapping`, `deferred`, and `excluded`. Provenance, boundary reuse,
review, and decision-reason notes are analyst-only fields; they remain
non-evidence and are excluded from the generated handoff Files.

IDs use `competitor-<positive integer>` and `feedback-<positive integer>`.
Component refs own the next allocation sequence, successful Add/batch actions
advance it, and Reset returns both counters to zero. A future restore must
therefore restore allocation sequences as well as candidates so a later Add
cannot reuse or collide with a retained ID.

The 25-competitor limit is per competitor batch submission. The 50-feedback
limit is per feedback batch submission. They are parser/input limits for one
atomic batch, not workspace-global caps. Multiple successful batches and
individual Add actions append rows, so current workspace totals may exceed 25
competitors, 50 feedback rows, or 75 combined candidates. There is no global
75-candidate cap.

Current Project Records list summaries contain exactly `project_id`, `title`,
`created_at`, `updated_at`, and `run_count`. The completed-result persistence
path owns strict completed project/run metadata, not an unfinished Manual Intake
candidate workspace. Current storage manifest version is `1`, run version is
`1`, and public schema is `3c.3`; the future browser draft version is independent
of all three.

No observed frequency, typical draft size, or user-loss scale is established by
these code facts.

## 3. User problem assessment

### Proven

- Manual Intake candidate and note state is process-memory-only.
- There is no durable browser draft and no current browser-storage write.
- Reload or App remount loses candidate arrays; tab/browser close or crash can
  produce the same lifecycle loss.
- Candidate fields, review states, provenance/boundary/review notes, and decision
  reasons are affected by that loss.
- Reset explicitly discards the volatile workspace and resets ID counters.
- The 25/50 limits are per batch submission; there is no global 75-candidate
  cap.

### Strong inference

For a workspace containing multiple edited candidates and review decisions, a
refresh-loss event is likely to create avoidable re-entry and re-review work.
The risk plausibly increases with draft length and the number of populated
notes, but neither the frequency nor magnitude of real user loss is yet measured.
A single explicit-save browser draft is therefore a proportionate first
candidate contract, not proof that broader persistence is required.

### Unknown / needs later product evidence

- Manual Intake usage frequency and refresh-loss frequency.
- Typical serialized draft size and representative upper percentiles.
- Whether users need multiple named drafts.
- Whether users prefer autosave after seeing explicit-save behavior.
- Whether cross-device, cross-profile, or shared-team recovery is needed.
- Whether a draft should ever be linked to a Project Record.
- Whether expiry, export/import, revision history, or stronger concurrency would
  solve a demonstrated problem.

## 4. Ownership comparison

| Rank | Ownership option | Decision | Reason |
| --- | --- | --- | --- |
| 1 | Browser-local versioned draft | Selected for a future narrow slice | It directly addresses React refresh/remount loss with no backend request and keeps unfinished candidate ownership separate from completed records. |
| 2 | Backend explicit-root draft storage | Deferred | It would require a new storage model and backend operations/endpoints, changing the exact-nine-operation boundary and expanding privacy, deletion, and root-ownership work. |
| 3 | Existing Project Records / `ProjectPersistenceService` | Rejected for the first slice | Project Records represents completed metadata-only project/run captures, not unfinished raw candidate workspace ownership. Reuse would conflate lifecycle, retention, and evidence-adjacent concepts. |
| 4 | Remain process-memory-only | Fallback when browser storage is unavailable | The current behavior remains usable and must remain intact after a storage failure; it does not solve reload recovery. |

The selected future owner is browser `localStorage`. There is no hybrid browser
and backend owner, no Project Records mirror, and no draft network path.

## 5. Decision summary

The future candidate contract is:

```text
owner: browser localStorage
cardinality: one draft per browser origin/profile
storage key: gmi.manual-intake-draft
one key: yes
save: explicit user-triggered Save
first save: explicit privacy/retention confirmation
restore: explicit user-triggered Restore
clear: explicit user-triggered Clear
autosave: none
automatic restore: none
backend requests: none
Project Records reuse: prohibited
```

`localStorage` is proportionate for a first single-record, explicit-save,
524,288-byte application-capped contract. It is broadly available, synchronous,
and sufficient for one bounded UTF-8 JSON value without a new dependency or
network/storage service. This selection is not a claim that `localStorage` is a
secure vault or a general persistence platform.

Reconsider IndexedDB or a separately planned backend owner before implementing
multiple drafts, materially larger representative data, `File`/`Blob` content,
autosave, indexed queries, stronger concurrency, or a project-linked registry.

## 6. Data classification

### Persisted allowlist

The serializer must manually construct one object containing only:

- draft metadata: `draft_contract`, `draft_version`, `draft_id`, `revision`,
  `created_at`, `updated_at`, `next_competitor_sequence`, and
  `next_feedback_sequence`;
- ordered `competitors` and `feedback` arrays; and
- every exact current candidate field listed in section 2, including all four
  analyst-note fields and `decision_reason`.

Array order is retained. A serializer must not spread the whole component state
or copy an opaque workspace object; it must build the allowlisted object field by
field.

### Non-persisted denylist

The future draft must exclude at least:

- active filter;
- collapse/expand or density state;
- selection and selected action target;
- pending confirmations or dialogs;
- blockers, derived status, focus, and focus-return refs;
- competitor/feedback batch textarea, errors, status, and focus state;
- `File` or `Blob` objects;
- generated in-memory CSV Files;
- Custom Analysis form values or selected files;
- Preview data, preview staleness, or readiness snapshots;
- analysis result or structured Review/inspector state;
- Markdown/JSON outputs or downloads;
- completed-result metadata-save state;
- Project Records list/detail/selection state;
- provider responses or raw provider payloads;
- secrets, tokens, credentials, or private-token URLs; and
- full local paths.

Derived readiness, filter counts, blockers, and safe discovery summaries are
recomputed from validated restored candidates; they are not serialized facts.

## 7. Draft v1 contract

The future internal browser-draft shape is conceptually:

```json
{
  "draft_contract": "gmi.manual_intake_draft",
  "draft_version": 1,
  "draft_id": "canonical-lowercase-uuid",
  "revision": 1,
  "created_at": "2026-07-20T12:00:00.000Z",
  "updated_at": "2026-07-20T12:00:00.000Z",
  "next_competitor_sequence": 1,
  "next_feedback_sequence": 1,
  "competitors": [],
  "feedback": []
}
```

This is a future internal browser draft contract. It is not current runtime
schema, not a storage manifest/run model, and not public JSON schema `3c.3`.

Draft v1 rules:

- create `draft_id` with `crypto.randomUUID()` and require canonical lowercase
  UUID text;
- keep `draft_id` stable for later explicit saves of the same draft;
- require integer `revision >= 1`, incremented exactly once after each successful
  later save;
- require valid UTC ISO timestamps, preserve `created_at`, and replace
  `updated_at` after each successful later save;
- accept only the exact top-level keys and exact candidate fields; reject unknown
  or missing keys;
- apply strict string/integer/array/object types without coercion;
- require competitor IDs to match `^competitor-[1-9][0-9]*$` and feedback IDs to
  match `^feedback-[1-9][0-9]*$`;
- require IDs to be unique across both arrays and correct for their array kind;
- require each next sequence to be a positive integer greater than the maximum
  retained suffix for that kind, or at least `1` when its array is empty; and
- validate the entire document before exposing Restore. There is no partial
  recovery or best-effort row salvage in v1.

The storage key is exactly `gmi.manual-intake-draft`; the contract discriminator
is exactly `gmi.manual_intake_draft`; the draft version is exactly `1`.

## 8. Save and restore UX

### First Save

An explicit **Save draft** button opens a privacy/retention confirmation before
any write. Cancel performs no write and returns focus to the Save trigger.
Confirmation serializes, validates, size-checks, writes once, and reports success
only after `setItem()` returns without error.

### Later Save

A later explicit Save retains the same `draft_id` and `created_at`, increments
`revision`, and updates `updated_at`. The first-save privacy dialog need not
repeat while the same loaded session and authoritative revision remain known.
Before writing, the implementation must still perform the conflict checks in
section 11.

### Discovery

On Manual Intake mount, read and validate only the exact key. A valid draft
produces an inline recovery panel with a safe summary such as candidate counts,
revision, and update time. Discovery does not restore state, open a dialog, steal
focus, or expose raw candidate text. An invalid or unsupported value produces a
safe unavailable/error state with Clear available.

### Restore

An empty workspace offers an explicit **Restore draft** action. A non-empty
workspace requires a replacement `alertdialog`; Cancel preserves every current
in-memory value and returns focus to the Restore trigger. Confirm re-reads and
validates the stored value, then atomically replaces candidate arrays and both
allocation sequences.

After restore:

```text
filter = All
all cards expanded
selection empty
selected action empty
dialogs closed
batch state empty
derived readiness recalculated
```

Focus moves to a programmatically focusable “Draft restored” summary after the
state is committed. Restore never previews, runs, saves metadata, or performs a
network request.

### Ignore

The user may continue working without Restore. Discovery alone does not alter
current memory state.

### Handoff

Approved-only handoff does not automatically save, increment the draft revision,
or clear storage. The saved value remains the last explicit revision.

### Reset

Reset remains memory-only and does not silently delete the durable draft.
Restore and Clear remain available after Reset.

### Clear

**Clear saved draft** requires explicit confirmation. Confirmation deletes only
`gmi.manual-intake-draft` and preserves the current in-memory workspace. After
the recovery-panel trigger disappears, focus moves to a stable Manual Intake
draft-section heading or status target. A failed removal is reported safely and
must not claim success.

## 9. Privacy and retention

Phase 5C-C0 changes no retention behavior. Only a separately approved future C1
would change the current “no candidate persistence” runtime boundary.

The future saved draft may contain raw feedback text, source URLs, competitor
descriptions, analyst notes, and decision reasons. First Save must therefore
obtain explicit consent and warn that data remains accessible to the same browser
origin/profile on the local machine, including other people using a shared
browser profile. There is no application-level encryption. Users must not save
secrets, credentials, tokens, private-token URLs, or material they are not
permitted to retain.

Source URLs remain inert strings and are never fetched, opened, verified, or
validated by draft behavior. Errors, logs, analytics, test screenshots, and
browser acceptance evidence must not include raw draft content. The draft stays
within one browser origin/profile, has no application sync or cross-device
recovery, and has no automatic expiry. It remains until explicit Clear or
browser/profile storage removal. `localStorage` must never be described as a
secure vault.

## 10. Capacity and failure

The future application-level cap is exactly `524,288` bytes for the complete
serialized JSON encoded as UTF-8. Compute the full byte length before
`localStorage.setItem()`. If the value exceeds the cap, reject it without
truncation, partial save, or a write attempt. A safe error may include only the
computed byte count and cap, not candidate content.

A failed new save or update preserves the prior saved draft and the full
in-memory workspace. The implementation must handle and distinguish safe
user-facing outcomes for:

```text
QuotaExceededError
SecurityError
storage unavailable
unknown write error
malformed JSON
unsupported version
oversized stored payload
```

A malformed, unsupported, or oversized stored value makes the whole draft
unavailable for Restore. Do not partially restore or auto-delete it. Keep Clear
available and leave current memory state unchanged. Draft v1 has no migration;
unsupported versions use reject-and-clear behavior only.

## 11. Conflict and concurrency

The future contract assumes one local user and one primary active tab. It offers
best-effort cross-tab conflict detection, not transactional collaboration.

Track the loaded `draft_id` and `revision`, and listen for the `storage` event on
the exact key. If another tab changes or clears the key, do not auto-restore or
auto-clear. Mark local saved metadata stale, show a conflict state, and require
an explicit reload/restore/replace decision.

Ordinary Save must re-read the key and block when the stored `draft_id` or
`revision` differs from the loaded authoritative metadata. An explicit Replace
requires confirmation and an immediate re-read before writing. The same-tab
read/check/write sequence is best effort: `localStorage` does not provide strong
compare-and-swap. If product evidence later requires strong concurrent editing,
replan with IndexedDB transactions or a separately owned backend contract.

## 12. Evidence and API boundary

A future persisted draft remains planning material, non-evidence, and not
analysis input. Save, discovery, Restore, Clear, and conflict handling do not:

- create `cmp-*` or `fb-*` evidence;
- change citation-coverage Audit;
- change supplied-metadata Sources;
- change public schema `3c.3` or report/export behavior;
- satisfy Preview or trigger Run; or
- create or update a Project Record.

The only future path from restored candidates to evidence remains:

```text
restore candidate draft
-> explicit approved-only handoff
-> fresh in-memory Files
-> fresh successful Preview
-> explicit Run
-> backend normalization
-> accepted cmp-* / fb-* evidence
```

The local FastAPI wrapper remains exactly nine operations, and draft behavior
performs zero network requests.

## 13. Future implementation contract

The candidate runtime slice is **Phase 5C-C1 — Manual Intake Saved Browser Draft
MVP**. It remains unapproved and requires a separate explicit runtime decision.

### Candidate in scope

- One versioned browser-local draft at the exact key.
- Strict hand-built serializer/parser for draft v1.
- Explicit first/later Save, discovery, Restore/replacement, Clear, and safe
  error/conflict states.
- Persisted candidates, notes, array order, stable draft metadata, and allocation
  sequences only.
- Accessible external-CSS presentation and focused frontend tests/browser
  acceptance.

### Candidate out of scope

- Autosave, automatic restore, multiple/named drafts, expiry, migration, history,
  export/import, sync, backend ownership, Project Records reuse, `File`/`Blob`,
  Custom/Preview/result/download persistence, API/schema/report/evidence/provider/
  analyzer changes, or new dependencies.

### Likely files

```text
frontend/src/manualIntakeDraft.ts
frontend/src/manualIntakeDraft.test.ts
frontend/src/ManualIntakeWorkspace.tsx
frontend/src/ManualIntakeWorkspace.test.tsx
frontend/src/styles/manual-intake-workspace.module.css
```

`frontend/src/App.test.tsx` is only a possibility if mount/lifecycle regression
coverage cannot stay in existing focused tests. Unless separately re-approved,
C1 must leave `frontend/src/api.ts`, backend/API code, `services/projects.py`,
storage models, Python tests, package/lock files, public schema, and report/export
code unchanged.

### Future acceptance and stop boundary

A separately approved C1 would require focused strict-contract tests, the full
canonical offline frontend gates, docs/static checks, and browser acceptance for
save/reload/restore/replacement/reset/handoff/clear/conflict at 320/390/640 CSS
pixels with keyboard/focus, a clean console, zero draft network requests, and
synthetic-data storage inspection. Stop instead of widening C1 if any condition
in section 17 appears.

## 14. Accessibility contract

A future implementation must provide:

- a semantic labelled Manual Intake draft section;
- clearly labelled Save, Restore, Clear, reload, and conflict/replace controls;
- accessible MUI confirmation and replacement dialogs;
- Cancel focus return and a non-destructive default focus target;
- polite success status and assertive actionable error alerts;
- programmatic focus on the restore summary after successful Restore;
- stable focus after Clear removes the recovery trigger;
- no discovery-time automatic focus or dialog;
- full keyboard operation without pointer-only behavior; and
- repository-authored visuals in external CSS/CSS Modules only, with no `sx`,
  inline style, Emotion `styled`/`css`, `GlobalStyles`, or component-local CSS-in-JS.

## 15. Responsive contract

Future browser acceptance must exercise `320 CSS px`, the retained `390 CSS px`
mobile regression viewport, and the project-defined `640 CSS px` desktop
zoom-pressure proxy. Test long candidate labels, source URLs, multiline notes,
the recovery panel, action wrapping, confirmation/replacement dialogs, and
status/error text. There must be no root horizontal overflow, clipped content,
overlap, or loss of controls/information.

Real Chrome 200% verification remains conditional under `AGENTS.md`. The 640 px
proxy is not proof that browser page zoom was set to 200%.

## 16. Future test and browser plan

A separately approved C1 test plan must cover at least:

- exact serializer/parser keys, strict types, unknown/missing keys, and denylist
  exclusion;
- every competitor/feedback field and all analyst notes;
- UUID, stable draft ID, revisions, UTC timestamps, ID regexes, uniqueness, and
  allocation sequences above retained suffixes;
- malformed JSON, unsupported version, duplicate/wrong-kind IDs, invalid
  timestamps, size-cap boundaries, oversized stored values, quota/security/
  unavailable/unknown storage failures, and no partial recovery;
- first Save consent/cancel/confirm, later Save update, failed-update preservation,
  reload discovery, empty Restore, non-empty replacement cancel/confirm, and safe
  summaries without raw content;
- exclusion of filter, density/collapse, selection/action, dialog/focus/status,
  batch, File/Blob, generated File, Custom, Preview/staleness, result/Review,
  output/download, metadata-save, Project Records, and provider state;
- Reset preserving the saved draft, handoff preserving the last explicit
  revision, Clear preserving memory state, and stable focus behavior;
- storage-event stale/conflict behavior, ordinary-save mismatch blocking, and
  explicit Replace re-read;
- multiple successful competitor and feedback batch submissions plus individual
  Add actions that prove workspace totals may exceed the 25/50 per-batch totals;
- no automatic Preview/Run, no new API operation/request, and unchanged Project
  Records behavior;
- keyboard/dialog/focus behavior and responsive 320/390/640 layouts;
- clean browser console and zero draft network requests; and
- synthetic, non-sensitive data inspection proving one exact key, strict v1
  shape, expected byte cap, and absence of denylisted state.

## 17. Stop conditions

Stop and request a new planning/approval decision if implementation would require:

- multiple drafts or a named draft registry;
- autosave or automatic restore;
- representative valid drafts above 512 KiB (`524,288` bytes);
- `File`/`Blob` or generated File persistence;
- cross-origin, cross-profile, cross-device, sync, or shared-team recovery;
- backend ownership, a tenth API operation, or any draft network request;
- Project Records or `ProjectPersistenceService` reuse;
- manifest/run version changes or a public schema change;
- strong concurrent editing or transactional compare-and-swap;
- accepted-evidence, Audit, Sources, Preview, Run, report/export, provider, or
  analyzer semantic changes;
- a Preview/Run bypass or automatic handoff;
- persistence of filter, density/collapse, selection, selected action, dialog,
  focus, blocker, or batch state;
- a new global candidate cap; or
- migration beyond reject-and-clear for unsupported versions.

## 18. Decision

Phase 5C-C0 decision:
Approve a narrow browser-local implementation contract.

This planning decision changes no current runtime behavior or retention.
Phase 5C-C1 remains unapproved runtime work.
