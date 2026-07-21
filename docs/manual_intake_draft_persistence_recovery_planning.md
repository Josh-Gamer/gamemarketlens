# Manual Intake draft persistence and recovery contract

## 1. Purpose and status

This document is the historical C0/C0.1 planning record and implemented C1
contract reference. Phase 5C-C0 — Manual Intake Draft Persistence and Recovery
Planning was the `docs-only`, `planning-only`, no-runtime slice. Phase 5C-C0.1 —
Manual Intake Draft Conflict and Consent Contract Correction was the bounded
docs-only contract correction that resolved the cross-tab conflict / Replace
algorithm, page-session privacy-consent lifetime, and saved-versus-unsaved
lifecycle before runtime approval. Neither historical planning slice added
runtime behavior.

Phase 5C-C1 — Manual Intake Saved Browser Draft MVP is complete, fast-forward
merged, and pushed. Its material implementation is
`98a815a7aa07ee0136932ac3b5a75386c2960013`, and its pushed-status baseline is
`c0c6c33b91e81c435415c13bea9863c9bac5a81f`. Current-memory candidate authority
remains in `ManualIntakeWorkspace`; exactly one explicitly saved, versioned
browser-local draft may retain candidate fields, review states, analyst notes, ID
sequences, and draft metadata after page-session consent. Filter, density,
selection, target, dialog, batch-entry, blocker/status/focus, and handoff state
remain process-memory-only. There is no autosave or automatic restore.

Public schema `3c.3`, exactly nine local FastAPI operations, deterministic mock
default, competitor-summary-only OpenAI scope, deterministic analyzers, accepted
current-run `cmp-*` / `fb-*` evidence, citation-coverage Audit, supplied-metadata
Sources, explicit-root metadata-only Project Records, and no-raw-upload/no-
generated-snapshot retention boundaries remain unchanged. This document records
the implemented C1 browser-draft contract; it grants no adjacent capability.

## 2. Authority and current code facts

The original C0 plan was prepared against GitHub pushed `main` at
`f4c59407fe3ff1fb0849d905304c85eeb5d6df26` (`docs: record Phase 5B-B3 push
status`). This C0.1 correction was prepared against verified GitHub pushed
`main` at `54cb016644c0dd3bc760074bd276247443d39ff6` (`docs: record Phase
5C-C0 push status`), whose sole-parent chain is
`f4c59407fe3ff1fb0849d905304c85eeb5d6df26` ->
`146b087e563903b1524876389e41f57074a8bebc` ->
`54cb016644c0dd3bc760074bd276247443d39ff6`. The middle commit is the C0
material implementation and the last commit is its two-file status correction.
The Phase 5C-C1 implementation began from verified GitHub pushed `main`,
`origin/main`, and local detached `HEAD` at the sole-parent baseline
`b25c4b8d3da86952f348fcc9bb5597207d9414f9` (`docs: record Phase 5C-C0.1 push
status`) on local branch
`codex/phase-5c-c1-manual-intake-saved-browser-draft`. The completed runtime work
was committed as `98a815a7aa07ee0136932ac3b5a75386c2960013`, fast-forward merged, and
pushed; its pushed-status baseline is
`c0c6c33b91e81c435415c13bea9863c9bac5a81f`.

### Lifecycle

`App.tsx` always renders the Manual Intake panel and hides it when another mode
is active, so ordinary Examples, Custom Analysis, Manual Intake, or Project
Records mode switching keeps `ManualIntakeWorkspace` mounted and preserves its
candidate state. Project Records itself is conditionally mounted, but Manual
Intake is not. Reload, App remount, tab/browser close, or crash still discard
unsaved process-memory changes. On load or remount, C1 discovers only the one
validated browser draft and requires explicit Restore; it never auto-restores.
The current Reset action discards the in-memory workspace and ID counters but
never changes or clears the saved browser-draft key.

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
Component refs own the next allocation sequence and successful Add/batch actions
advance it. C1 saves and restores those allocation sequences with candidates,
while Reset returns in-memory counters to zero, so a later Add after Restore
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
`1`, and public schema is `3c.3`; browser draft version `1` is independent
of all three.

No observed frequency, typical draft size, or user-loss scale is established by
these code facts.

## 3. User problem assessment

### Proven current behavior

- Current-memory candidates and notes remain authoritative while the workspace is
  active.
- C1 adds one explicit browser-local saved draft; it never autosaves or
  auto-restores.
- Reload, App remount, tab/browser close, or crash still loses changes made after
  the most recent successful explicit Save.
- Explicit Restore recovers the validated saved candidate fields, review states,
  all analyst notes, array order, and allocation sequences.
- Reset discards current memory and resets ID counters without changing the saved
  key.
- The 25/50 limits are per batch submission; there is no global 75-candidate
  cap, while the complete serialized draft has one 524,288-byte cap.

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
| 1 | Browser-local versioned draft | Implemented and pushed in Phase 5C-C1 | It directly addresses React refresh/remount loss with no backend request and keeps unfinished candidate ownership separate from completed records. |
| 2 | Backend explicit-root draft storage | Deferred | It would require a new storage model and backend operations/endpoints, changing the exact-nine-operation boundary and expanding privacy, deletion, and root-ownership work. |
| 3 | Existing Project Records / `ProjectPersistenceService` | Rejected for the first slice | Project Records represents completed metadata-only project/run captures, not unfinished raw candidate workspace ownership. Reuse would conflate lifecycle, retention, and evidence-adjacent concepts. |
| 4 | Remain process-memory-only | Fallback when browser storage is unavailable | The current behavior remains usable and must remain intact after a storage failure; it does not solve reload recovery. |

The selected and implemented C1 owner is browser `localStorage`. There is no
hybrid browser and backend owner, no Project Records mirror, and no draft
network path.

## 5. Decision summary

The implemented C1 contract is:

```text
owner: browser localStorage
cardinality: one draft per browser origin/profile
storage key: gmi.manual-intake-draft
contract discriminator: gmi.manual_intake_draft
draft version: 1
one key: yes
save model: explicit user-triggered Save
privacy consent: page-session-only and never persisted
restore: explicit user-triggered Restore
clear: explicit user-triggered Clear
autosave: none
automatic restore: none
backend requests: none
Project Records reuse: prohibited
serialized UTF-8 cap: 524,288 bytes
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

The C1 draft excludes at least:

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

The C1 internal browser-draft shape is:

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

This is the current internal C1 browser draft contract. It is not a public runtime
schema, a storage manifest/run model, or public JSON schema `3c.3`.

Draft v1 rules:

- create every new `draft_id` with `crypto.randomUUID()` and accept only a string
  already written as canonical lowercase UUID text; do not trim, coerce,
  uppercase-normalize, accept a free-form ID, or derive it from candidate IDs;
- keep `draft_id` and `created_at` stable for later Save or Replace of the same
  stored identity;
- create both timestamps with `new Date().toISOString()` and require all parsed
  timestamp values to satisfy `typeof value === "string"`,
  `Number.isFinite(Date.parse(value))`, and
  `new Date(value).toISOString() === value`, with `updated_at >= created_at`;
  timezone-less, locale, numeric, invalid-calendar, coerced, and non-canonical
  alternate timestamps are rejected;
- require `revision`, every numeric candidate-ID suffix, and both allocation
  sequences to satisfy `Number.isSafeInteger(value)`, their required minimum,
  and `value <= Number.MAX_SAFE_INTEGER`; an unsafe parse, revision increment,
  or sequence computation fails closed without truncation, coercion, or wrap and
  reports a safe actionable error;
- accept only the exact top-level keys and exact candidate fields; reject every
  unknown or missing key and apply strict string/integer/array/object types
  without coercion;
- require competitor IDs to match `^competitor-[1-9][0-9]*$` and feedback IDs to
  match `^feedback-[1-9][0-9]*$`, parse their suffixes as safe integers, require
  cross-array uniqueness, and reject wrong-kind IDs;
- require each next sequence to be a safe positive integer greater than the
  maximum retained suffix for that kind, or at least `1` when its array is
  empty;
- retain exact array order and every allowlisted field, including all four note
  fields, while excluding every denylisted field; and
- validate the entire document and its complete serialized UTF-8 byte size
  before exposing Restore or attempting a write. Malformed JSON, unsupported
  contract/version, wrong types, invalid or duplicate IDs, invalid sequences or
  timestamps, unsafe integers, and oversized stored values reject the entire
  draft; v1 has no partial recovery or best-effort row salvage.

The storage key is exactly `gmi.manual-intake-draft`; the contract discriminator
is exactly `gmi.manual_intake_draft`; the draft version is exactly `1`.

## 8. Browser-draft state, authority, and explicit lifecycle

### Browser-draft state model

The C1 runtime exposes one derived transient state from the exact key,
validated stored value, loaded authority descriptor, and current allowlisted
workspace content. The minimum states are:

#### `storage_unavailable`

A `localStorage` read, write, or remove failed because of `SecurityError`, an
unavailable environment, or another unknown access failure. Manual Intake's
process-memory workflow remains usable, Save/Restore/Clear must not report false
success, and the state may be retried safely. There is no automatic fallback to
IndexedDB, backend storage, or Project Records, and status/errors must not expose
raw draft content or browser exception detail.

#### `absent`

The exact key does not exist. Restore is unavailable. A non-empty current
workspace may explicitly **Save as new draft**; a successful first Save creates
a new UUID and revision `1`. Cleared or stale loaded metadata must never be
reused as the new identity.

#### `invalid_unavailable`

The exact key exists but is malformed JSON, uses an unsupported
`draft_contract` or `draft_version`, has unknown/missing keys or wrong types,
contains invalid/duplicate/wrong-kind IDs, invalid sequences or timestamps,
unsafe integers, or exceeds the stored UTF-8 cap. The whole value is unavailable
for Restore, with no partial salvage and no automatic deletion. Ordinary Save
and Replace cannot overwrite it. Only a safe error summary and explicit Clear
are available; a normal first-save path is allowed only after Clear makes the
key absent.

#### `valid_unloaded`

A valid saved draft was discovered, but this page session has neither restored
it nor successfully become its authority owner through Save or Replace.
Discovery shows only a safe summary, does not mutate candidate arrays or take
focus, and ordinary Save cannot overwrite the value. The explicit choices are:

```text
Restore saved draft
Replace saved draft with current workspace
Clear saved draft
Continue without restoring
```

#### `valid_loaded_current`

Current memory corresponds to the authoritative revision established by a
successful Restore, first Save, later Save, or Replace, and no persisted
allowlist field has changed since. The UI shows the saved revision and safe
updated time. Transient UI state does not affect this state. Ordinary later Save
may create the next revision only after its conflict re-read passes.

#### `valid_loaded_dirty`

Current memory is based on a loaded authoritative revision, but persisted
allowlist content changed. Competitor or feedback add/remove, either successful
batch append, candidate order change if a future approved slice exposes one,
candidate-field edits, candidate review-state edits including selected review
actions, edits to any analyst-note field, Reset, and allocation-sequence changes
mark dirty. Filter, find query, collapse/expand, density, selection, selected
action target, confirmation open/cancel, blocker/status/focus, batch textarea/
error state, and mode switching are transient and do not mark dirty.

#### `stale_conflict`

The state becomes stale when an exact-key `storage` event reports another
document changed or cleared the draft; an ordinary Save re-read finds a
different `draft_id`, `revision`, or `created_at`; another tab cleared the loaded
draft; or the stored value moves while a Replace/Clear confirmation is open. Do
not automatically Restore, Clear, or Save. Ordinary Save is blocked, current
memory is preserved, and wording describes best-effort conflict detection without
claiming a transaction, lock, or collaboration feature.

### Loaded authority descriptor

React process memory maintains one transient authority descriptor containing at
least:

```text
draft_id
revision
created_at
updated_at
```

It is not persisted to a second key, sent to Project Records or the API, placed
in generated Files, or exported. Its sole purpose is to decide whether this page
session may attempt ordinary later Save. For an invalid stored value, runtime
may retain only a safe transient identity of the exact raw string for Clear's
confirm-time equality check; the raw value is never displayed, logged, or
exported. No hash, database transaction, lock service, or second storage key is
introduced.

### First Save

First Save is allowed only while the exact key is `absent`. After the
page-session consent rule in section 9 is satisfied, construct:

```text
draft_id = crypto.randomUUID()
draft_version = 1
revision = 1
created_at = now canonical UTC
updated_at = the same canonical UTC
candidate content = current memory allowlist
```

Serialize the exact allowlist, strictly self-validate it, check the full UTF-8
byte size, and only then call `setItem()` once. Announce success only after the
call returns without error; then load the new authority, set `dirty = false`,
and enter `valid_loaded_current`. A failed first Save preserves the complete
memory workspace and does not claim that a saved draft exists.

### Ordinary later Save

Ordinary later Save is allowed only in `valid_loaded_current` or
`valid_loaded_dirty`. Immediately before writing, re-read and fully validate the
exact key. A write is permitted only when:

```text
stored draft_id == loaded draft_id
stored revision == loaded revision
stored created_at == loaded created_at
```

The successful update preserves stored `draft_id` and `created_at`, sets
`revision = loaded revision + 1`, creates a new canonical-UTC `updated_at`, and
uses the current memory allowlist. Revision increment must remain a safe integer.
After `setItem()` returns without error, update loaded authority, set
`dirty = false`, show the saved revision, and leave filter, find query, density,
selection, and batch state unchanged. A mismatch, missing key, invalid value,
overflow, or storage failure performs zero write, preserves memory, enters the
corresponding conflict/unavailable state and never silently converts to first
Save or Replace.

### Replace

Replace is an explicit overwrite action for `valid_unloaded` or
`stale_conflict` when the current stored draft is valid; it is not ordinary
Save. Opening the confirmation records this transient target:

```text
target draft_id
target revision
target created_at
```

The dialog states that current memory will replace saved content, the stored
identity will be retained, prior content has no retained history, current memory
remains non-evidence, and Replace does not Preview, Run, or hand off. On Confirm,
immediately re-read and fully validate the exact key. Write only when current
stored `draft_id`, `revision`, and `created_at` still match the dialog target.
The exact successful metadata algorithm is:

```text
draft_id = current stored draft_id
created_at = current stored created_at
revision = current stored revision + 1
updated_at = new canonical UTC
candidate content = current memory allowlist
```

After a successful one-call write, current memory becomes the loaded authority,
`dirty = false`, conflict clears, and status shows the new revision. If the
revision or ID moved, the key was cleared, the value became invalid, storage is
unavailable, or safe-integer increment would overflow, abort with zero write,
preserve memory, refresh the safe conflict state, and require a new user choice.
Never overwrite a newer unseen revision.

If another tab cleared the key, do not turn the pending Replace into first Save.
Show `Saved draft was cleared in another tab` and offer explicit **Save as new
draft**, which creates a fresh UUID and revision `1` under the page-session
consent rule. A malformed, unsupported, or oversized value cannot be Replaced;
the only path is:

```text
explicit Clear
-> storage becomes absent
-> explicit Save as new
```

### Discovery

On Manual Intake mount or App remount, read and validate only the exact key and
derive one of the states above. A valid draft produces a safe summary such as
counts, revision, and update time. Discovery does not restore candidates, open a
dialog, take focus, or expose raw candidate text. Remount is discovery only;
ordinary mode switching preserves the mounted workspace state.

### Restore

An empty workspace offers explicit **Restore saved draft**. A non-empty workspace
uses a replacement `alertdialog`; Cancel preserves every current value and
returns focus to the trigger. Confirm re-reads and validates the exact key before
atomically replacing candidates and allocation sequences. Successful Restore
sets:

```text
filter = All
find query = empty
all cards expanded
selection empty
selected action empty
dialogs closed
batch state empty
derived readiness recalculated
dirty = false
loaded authority = restored revision
```

Focus moves to a programmatically focusable “Draft restored” summary. Restore
never requires privacy consent because it is read-only and never automatically
Previews, Runs, saves metadata, or hands off.

### Continue without restoring

The user may continue working without Restore. Discovery and this choice do not
alter current memory. A discovered `valid_unloaded` draft remains protected from
ordinary Save until the user explicitly Restores, Replaces, or Clears it.

### Saved-versus-unsaved status and dirty rules

Status itself is transient and must express at least:

```text
No saved draft
Saved revision N
Saved revision N — unsaved changes
Saved draft available — not restored
Saved draft changed in another tab
Saved draft cleared in another tab
Saved draft unavailable
Browser draft storage unavailable
```

Successful first Save, later Save, Replace, or Restore sets `dirty = false`.
Every allowlisted mutation sets `dirty = true`; transient presentation/UI-only
mutation leaves dirty unchanged. When no saved draft exists, a non-empty current
workspace is explicitly unsaved rather than assigned a deleted or invented
revision.

### Handoff

Approved-only handoff never Saves, increments revision, Clears, changes dirty,
or changes loaded authority, and it does not block handoff. When current memory
has unsaved changes, the handoff area or workflow status states:

```text
Handoff does not save current Manual Intake edits. Saved revision N remains unchanged.
```

If no saved revision exists, equivalent wording must say that current Manual
Intake edits remain unsaved; no handoff message may claim the transferred Files
are durable.

### Reset

Reset keeps its current process-memory behavior: current candidate arrays, notes,
batch state, filter, find query, density, selection/action state, and allocation
sequences reset under the existing runtime contract. Reset never deletes the
saved key, automatically Saves an empty draft, or automatically Clears. After
Reset, if a saved draft exists, status states:

```text
Current workspace reset. Saved revision N remains unchanged and can be restored or cleared.
```

The saved revision remains available for explicit Restore or Clear. The emptied
current workspace does not claim to be the saved authoritative content unless a
later explicit Save or Replace succeeds.

### Clear

Clear removes only `gmi.manual-intake-draft` and requires explicit confirmation.
Opening the dialog records the target's safe identity: `draft_id`, `revision`,
and `created_at` for a valid value, or the exact raw string only in transient
memory for an invalid value. Confirm immediately re-reads the key. If the value
no longer matches the target, abort without `removeItem()`, refresh the safe
conflict/error summary, and require confirmation again. If it matches, call
`removeItem()` and announce success only when no error is thrown.

Successful Clear discards loaded saved authority but preserves current candidate
arrays, fields, notes, review states, filter, find query, density, selection,
batch, handoff, Custom, and Project Records state. It does not Save, create a
UUID, Preview, or Run. A non-empty current workspace becomes:

```text
No saved draft. Current workspace is unsaved.
```

An empty current workspace becomes `No saved draft.` Focus moves to a stable
draft-section heading or status target. Failed Clear preserves both memory and
the stored value and reports no false success or raw content.

## 9. Privacy consent and retention

Phase 5C-C0 and C0.1 changed no retention behavior. The separately approved C1
slice adds only the browser-local saved-draft boundary described here. Its exact
rule is:

```text
Privacy consent is page-session-only and is never persisted.
```

After every page load or App remount, the first attempted candidate-draft write
must obtain explicit consent. This applies to first Save, the first later Save
after Restore in that page session, valid-unloaded Replace, stale-conflict
Replace, and Save as new after Clear. It does not apply to discovery reads,
Restore reads, Clear/remove, mode switching, handoff, Preview, or Run.

Cancel performs zero write and returns focus to the trigger. Confirm sets only a
transient consent-granted flag for the current page session; it never writes a
second key. If the following write fails because of quota, security, or another
safe storage error, later retries in that same page session may reuse consent.
Reload or remount clears it and requires consent again. There is no permanent
“remember consent” option.

The first page-session write confirmation must say that the saved draft may
contain raw feedback text, competitor descriptions, source labels, source URLs,
provenance notes, boundary/reuse notes, review notes, and decision reasons. It
must also disclose:

- data remains in the current browser origin/profile until explicit Clear or
  browser/profile storage removal;
- other users of a shared browser profile may be able to access it;
- there is no application-level encryption or cross-device sync;
- secrets, credentials, tokens, private-token URLs, and material the user is not
  authorized to retain must not be saved; and
- `localStorage` is not a secure vault.

When Replace needs both consent and overwrite confirmation, prefer one accessible
`alertdialog` that clearly states both the retention/privacy disclosure and the
overwrite consequence; do not stack dialogs.

Source URLs remain inert strings and are never fetched, opened, verified, or
validated by draft behavior. Errors, logs, analytics, test screenshots, and
browser acceptance evidence must not include raw draft content. The draft has no
automatic expiry, sync, or cross-device recovery.

## 10. Capacity and failure

The C1 application-level cap is exactly `524,288` bytes for the complete
serialized JSON encoded as UTF-8. Compute the full byte length before
`localStorage.setItem()`. If the value exceeds the cap, reject it without
truncation, partial save, candidate deletion, or a write attempt. A safe error
may include only the computed byte count and cap, not candidate content. The
oversized current workspace remains intact in memory, and any prior saved draft
remains unchanged; do not suggest automatic splitting because multiple drafts
are out of scope.

The current `25` competitor and `50` feedback limits remain per batch submission,
not workspace-total or saved-draft limits. Repeated batches and individual Add
operations may exceed 25 competitors, 50 feedback candidates, or 75 combined
candidates. C0.1 creates no global candidate-count cap; the complete serialized
`524,288`-byte limit is the only overall persistence capacity gate.

A failed new Save, later Save, Replace, or Clear preserves current memory and
must not report success. Failed writes preserve the prior stored draft. The
implementation distinguishes safe user-facing outcomes for:

```text
QuotaExceededError
SecurityError
storage unavailable
unknown read/write/remove error
malformed JSON
unsupported contract or version
oversized stored payload
unsafe integer or overflow
```

Malformed, unsupported, invalid, unsafe, or oversized stored values make the
whole draft unavailable for Restore and Replace. Do not partially restore,
coerce, truncate, or auto-delete them. Keep explicit Clear available and leave
current memory unchanged. Draft v1 has no migration; unsupported versions use
reject-and-clear behavior only.

## 11. Storage event and concurrency contract

The C1 contract assumes one local user and offers best-effort cross-tab
conflict detection, not transactional collaboration. Listen only when:

```text
event.key === "gmi.manual-intake-draft"
event.storageArea is the current localStorage area
```

Do not trust or display `event.newValue`, mutate candidates, Restore, or Clear
from the event. Mark loaded authority stale, perform a safe exact-key re-read to
derive a summary, block ordinary Save, and expose only applicable explicit
Restore, Replace, Save-as-new, or Clear actions.

Ordinary Save, Replace, and Clear use the exact confirm-time/re-read checks in
section 8. They never claim compare-and-swap, locking, collaboration, multi-user
editing, or guaranteed conflict prevention. A same-tab read/check/write race is
still possible because `localStorage` provides no transaction over that
sequence. If product evidence later requires strong concurrency, stop and plan a
separate owner/transaction decision; do not quietly add IndexedDB, a lock
service, or backend storage to C1.

## 12. Evidence and API boundary

A persisted C1 draft remains:

```text
planning material
non-evidence
not analysis input
```

Candidate review states remain planning metadata, not evidence.
Save, Replace, discovery, Restore, Clear, storage-event handling, and conflict
handling do not:

- create `cmp-*` or `fb-*` evidence;
- change citation-coverage Audit or supplied-metadata Sources;
- change public schema `3c.3` or report/export behavior;
- change provider selection or invoke a provider;
- add an API operation, perform a network request, or satisfy Preview/trigger Run;
- create or update a Project Record; or
- log, export, or expose raw draft content.

The only path from restored candidates to evidence remains:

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

## 13. Implemented C1 contract

The approved runtime slice is **Phase 5C-C1 — Manual Intake Saved Browser Draft
MVP**. It is implemented, committed as
`98a815a7aa07ee0136932ac3b5a75386c2960013`, fast-forward merged, and pushed; the
C1 pushed-status baseline is `c0c6c33b91e81c435415c13bea9863c9bac5a81f`.

### C1 in scope

- One versioned browser-local draft at the exact key.
- Strict hand-built serializer/parser for draft v1.
- Explicit first/later Save, discovery, Restore/replacement, Clear, and safe
  error/conflict states.
- Persisted candidates, notes, array order, stable draft metadata, and allocation
  sequences only.
- Accessible external-CSS presentation and focused frontend tests/browser
  acceptance.

### C1 out of scope

- Autosave, automatic restore, multiple/named drafts, expiry, migration, history,
  export/import, sync, backend ownership, Project Records reuse, `File`/`Blob`,
  Custom/Preview/result/download persistence, API/schema/report/evidence/provider/
  analyzer changes, or new dependencies.

### Changed implementation files

```text
frontend/src/manualIntakeDraft.ts
frontend/src/manualIntakeDraft.test.ts
frontend/src/ManualIntakeWorkspace.tsx
frontend/src/ManualIntakeWorkspace.test.tsx
frontend/src/styles/manual-intake-workspace.module.css
```

Mount/remount lifecycle coverage stays in
`frontend/src/ManualIntakeWorkspace.test.tsx`; `frontend/src/App.test.tsx` is
unchanged. C1 leaves `frontend/src/api.ts`, backend/API code,
`services/projects.py`, storage models, Python tests, package/lock files, public
schema, and report/export code unchanged.

### C1 acceptance and stop boundary

The completed C1 acceptance covered focused strict-contract tests, the full
canonical offline frontend gates, docs/static checks, and browser acceptance for
save/reload/restore/replacement/reset/handoff/clear/conflict at 320/390/640 CSS
pixels with keyboard/focus, a clean console, zero draft network requests, and
synthetic-data storage inspection. Section 17 remains the stop boundary for any
future expansion beyond the implemented C1 contract.

## 14. Accessibility contract

The C1 implementation provides:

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

C1 browser acceptance exercised `320 CSS px`, the retained `390 CSS px` mobile
regression viewport, and the project-defined `640 CSS px` desktop zoom-pressure
proxy with long candidate labels, source URLs, multiline notes, the recovery
panel, action wrapping, confirmation/replacement dialogs, and status/error text.
The completed acceptance found no root horizontal overflow, clipped content,
overlap, or loss of controls/information.

Real Chrome 200% page zoom was user-performed manual verification and passed. The
640 px proxy remains distinct and is not proof of that browser zoom state.

## 16. C1 test and browser acceptance plan

The checks below record the approved and completed C1 acceptance. The pushed
implementation passed the focused and full offline gates, static boundary review,
real-Chrome two-tab lifecycle, keyboard/focus, console/network, and 320/390/640
CSS-pixel deterministic reflow checks. Real Chrome 200% page zoom was subsequently
user-performed manual verification and passed; the deterministic width gates
remain separate and are not zoom proof.

### Pure serializer/parser tests

- exact top-level and candidate keys, unknown/missing-key rejection, strict types,
  no coercion, array order, every candidate field, and all four note fields;
- canonical lowercase UUID validation, canonical timestamps, the requirement
  `updated_at >= created_at`, safe integers, revision overflow, safe candidate-ID
  suffixes, cross-array duplicate IDs, wrong-kind IDs, and allocation sequences
  above retained suffixes;
- denylist exclusion, exact `524,288`-byte acceptance boundary, oversized read
  and write rejection, and no partial recovery.

### Consent tests

- first page-session Save opens privacy confirmation; Cancel writes nothing and
  returns focus; Confirm grants only transient page-session consent;
- a failed write retains consent for that session, while reload/remount requires
  it again;
- Restore itself requires no consent, but the first later Save after Restore in a
  new session does; and
- valid/stale Replace can use one combined privacy/overwrite dialog, with no
  second consent key.

### State-machine tests

- `storage_unavailable`, `absent`, `invalid_unavailable`, `valid_unloaded`,
  `valid_loaded_current`, `valid_loaded_dirty`, and `stale_conflict`;
- exact safe summaries, changed-versus-cleared wording, and no raw candidate or
  stored-value text in errors/status.

### Save tests

- first-Save metadata, later Save preserving ID/created time, revision increment,
  updated time, and dirty reset;
- failed updates preserving the prior stored draft; re-read mismatch producing
  zero write; and a missing key never silently becoming first Save.

### Replace tests

- valid-unloaded and stale-valid Replace, preserving the current stored ID and
  created time while writing stored revision plus one;
- confirm-time target movement abort, key-cleared explicit Save-as-new behavior,
  safe-integer overflow, and zero partial write; and
- invalid stored values cannot be overwritten before explicit Clear.

### Clear tests

- valid and invalid-value Clear, confirm-time target movement abort, failed remove
  preservation, current-memory preservation, stable focus, and no new draft/UUID.

### Dirty and lifecycle tests

- competitor/feedback Add, remove, edit, both batch appends, review-state actions,
  all notes, Reset, and allocation-sequence mutations mark dirty when applicable;
- filter, find query, density/collapse, selection/action target, dialogs, focus/
  status, batch edits/errors, and mode switching do not mark dirty;
- Restore clears find and resets dirty; Save leaves find unchanged and resets
  dirty; Handoff does not Save/increment/Clear or change authority; unsaved
  handoff warning is accurate; Clear leaves non-empty memory and find unchanged;
  Reset clears find; mode switching preserves state; and App remount performs
  discovery only.

### Batch and global-limit tests

- repeated competitor batches can exceed 25 total, repeated feedback batches can
  exceed 50 total, and individual Add plus batches can exceed 75 combined;
- no new global count cap exists, and serialized byte size is the only overall
  persistence gate.

### Network, API, and storage regression tests

- draft actions generate zero fetch calls; FastAPI remains exactly nine
  operations; and `frontend/src/api.ts`, Project Records list summaries/behavior,
  Python manifest version `1`, run version `1`, and public schema `3c.3` remain
  unchanged.

### Accessibility and responsive acceptance

- a semantic draft panel; labelled/described controls; privacy, Replace, and
  Clear `alertdialog`s; full keyboard operation; Cancel focus return; restored
  summary focus; stable Clear focus; polite statuses; assertive safe errors; and
  no discovery focus;
- 320, 390, and 640 CSS-pixel viewports with long URLs, notes, status/error/dialog
  text, no page overflow, clipping, overlap, or control loss; and
- clean console, zero draft network requests, synthetic non-sensitive storage
  inspection, and exact real-Chrome-200% reporting under `AGENTS.md`.

## 17. Stop conditions

Stop and request a new planning/approval decision if any future expansion beyond
the implemented C1 contract would require:

- changing the browser `localStorage` owner, adding IndexedDB, or adding a second
  storage key;
- multiple drafts, draft naming, or a named draft registry;
- autosave, automatic restore, expiry, history, or export/import;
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
- persistence of filter, find query, density/collapse, selection, selected action,
  dialog, focus, blocker, or batch state;
- a new global candidate cap; or
- migration beyond reject-and-clear for unsupported versions.

The completed C1 slice ended after implementation, verification, commit,
fast-forward merge, and push. Any future work must stop for separate explicit
approval before widening into backend/API, Project Records, storage-model,
dependency, public-schema, report/export, provider, analyzer, evidence, PR, tag,
or Release changes.

## 18. Decision

Phase 5C-C0 selected the narrow browser-local implementation contract, and
Phase 5C-C0.1 corrected its conflict state machine, loaded authority,
Save/Replace/Clear algorithms, page-session consent, saved-versus-unsaved
lifecycle, strict UUID/timestamp/safe-integer rules, storage-event behavior,
capacity semantics, and acceptance plan.

The separately approved Phase 5C-C1 implemented that contract and was committed
as `98a815a7aa07ee0136932ac3b5a75386c2960013`, fast-forward merged, and pushed;
its pushed-status baseline is `c0c6c33b91e81c435415c13bea9863c9bac5a81f`.
It adds exactly one explicit browser-local saved draft while leaving current
memory authoritative and leaving API, public schema, provider, analyzer,
evidence, Audit, Sources, Project Records, report/export, dependencies, and
configuration unchanged. No broader persistence or adjacent runtime capability
is approved by this implemented contract.
