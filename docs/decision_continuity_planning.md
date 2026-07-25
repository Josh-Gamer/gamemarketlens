# Phase 5D-D0 — Decision Continuity Planning

## 1. Purpose, status, and authority

Phase 5D-D0 is the approved historical planning contract for decision continuity.
It was a `docs-only`, `planning-only` delivery and did not itself change runtime,
persistence, API, public-schema, report, export, provider, analyzer, evidence,
privacy, or retention behavior.

Phase 5D-D1 now implements the bounded contract selected here. The Phase 5B-B6
current-response triage described in
[Structured Review decision workflow planning](structured_review_decision_workflow_planning.md)
remains authoritative while mounted; an explicit opt-in save can additionally
publish a private snapshot-scoped decision projection for later read-only review.
The local FastAPI wrapper exposes exactly ten method/path operations, Project
Records reveals only a non-sensitive availability flag until an explicit read,
public JSON remains schema `3c.3`, and raw inputs and full report exports remain
unretained.

**Phase 5D-D1 — Snapshot-Scoped Decision Continuity Capture and Read-Only
Restore MVP** is the implemented runtime delivery of this contract. This D0
document remains the canonical planning authority; historical planning alone
never grants approval for later expansion beyond D1.

## 2. Primary user problem

> An analyst can explicitly save the current shortlist and decision triage for
> one successfully completed Custom Analysis and later reopen that exact
> historical decision context from Project Records without rerunning analysis or
> retaining the raw uploaded files.

The shortlist, disposition, and analyst notes are high-value analyst work. Before
D1 they existed only in the mounted completed response: refresh, remount,
browser-tab close, successful result replacement, and confirmed context handoff
discarded that work. D1 addresses that workflow-continuity problem through an
explicit private capture while leaving the live B6 owner and lifecycle intact.

## 3. Durable entity model

The selected cardinality is:

```text
Project 1 -> 1..N Run
Run 1 -> 0..1 ResultSnapshot
ResultSnapshot 1 -> 1 DecisionRecord
DecisionRecord 1 -> 1..N DecisionItem
```

### Project

Use the existing `ProjectManifest` contract.

### Run

Use the existing `RunRecord` version `1` contract. D0 does not approve arbitrary
project editing, append-to-existing-project workflow, or a complete run-history
UI.

### ResultSnapshot

`ResultSnapshot` is private and immutable, with:

```text
projection_kind = decision_context_v1
snapshot_version = 1
```

Despite the entity name, it is not a complete generated-result archive. It
contains only shortlisted items plus the referenced evidence and scope/safe
metadata required to restore their decision context. Throughout this contract it
must be described as a **decision context projection**, never as a full result
snapshot, full run archive, or replayable analysis package.

### DecisionRecord

`DecisionRecord` has:

```text
decision_version = 1
revision = 1
```

It stores the latest state captured with the snapshot. The first runtime does
not store prior revisions, an audit trail, author, comments, or a timeline.

### DecisionItem

Each shortlisted item stores exactly:

```text
item_key
disposition
note
```

The existence of a `DecisionItem` means the item was shortlisted; do not also
store a redundant `selected: true`. A shortlisted item must still be saved when
its disposition is `not_assessed` and its note is the empty string.

## 4. Durable identity

The selected identities are:

```text
snapshot identity: snapshot_id
durable item identity: (snapshot_id, item_key)
evidence identity: (snapshot_id, evidence_id)
```

`item_key` keeps the current forms:

```text
opportunity:<original_index>
risk:<original_index>
recommendation:<original_index>
```

`family:index` is stable only within its owning immutable snapshot. Duplicate
titles remain distinct items. Identity must not be derived by matching title,
analysis, rationale, evidence IDs, `derived_from`, semantic similarity, or a
content hash. D0 does not support cross-run identity or decision inheritance. A
successful rerun must create a new run identity and a new snapshot identity.

The backend generates `snapshot_id`; the client cannot specify it. The backend
derives it deterministically from `run_id` with a UUID5 namespace independent
from the existing completed-capture namespace, and the resulting ID must satisfy
the existing `StorageId` contract. `decision_id` is derived deterministically
from `snapshot_id`.

## 5. ResultSnapshot decision context projection

### Snapshot metadata

The projection stores:

- `snapshot_version`;
- `snapshot_id`;
- `project_id`;
- `run_id`;
- `projection_kind`;
- `captured_at`;
- `analysis_generated_at`;
- `source_public_json_schema_version`; and
- `safe_analysis_trace`.

The scope summary stores:

- project/game name;
- target market;
- platforms;
- genre;
- audience;
- business question;
- competitor count;
- feedback count; and
- game source label.

### Shortlisted generated items

Only shortlisted generated items are stored. Opportunity and risk items store:

```text
item_key
family
original_index
title
analysis
evidence_ids
```

Recommendation items store:

```text
item_key
family
original_index
title
recommendation_type
rationale
caveat
supporting_evidence_ids
derived_from
```

The projection preserves original generated values and authoritative source-array
order. It does not summarize, regenerate, sort, deduplicate, or normalize away
meaningful text.

### Referenced normalized evidence

Only normalized evidence actually referenced by shortlisted items is stored.
Competitor evidence stores:

```text
evidence_id
name
genre
platforms
positioning
differentiators
source_label
source_url
source_type
```

Feedback evidence stores:

```text
evidence_id
text
source_label
source_url
source_type
```

Every referenced evidence ID must resolve uniquely. Missing, duplicate, or
invalid evidence makes continuity capture fail closed. The application may still
offer metadata-only project save as a separate explicit choice; it must not
silently publish a partial continuity bundle or automatically fall back to
metadata-only save. `derived_from` is generated text, not evidence identity.

### Explicit exclusions

The projection does not store:

- unshortlisted opportunity, risk, or recommendation items;
- the executive snapshot;
- the competitor summary;
- player-feedback themes;
- the complete normalized input dataset;
- the complete public JSON object;
- rendered Markdown;
- complete Trace, Audit, or Sources objects;
- raw upload bytes;
- raw upload files;
- complete local paths; or
- the provider raw response.

## 6. Decision contract

The disposition enum remains exactly the Phase 5B-B6 enum:

| Value | Meaning |
| --- | --- |
| `not_assessed` | Shortlisted with no follow-up disposition recorded. |
| `advance` | Advance for follow-up. |
| `hold` | Hold for later review. |
| `no_current_follow_up` | No current follow-up. |

D0 adds no priority, score, owner, due date, workflow status, final
recommendation, or approval state.

The analyst-note contract is:

- optional;
- at most 500 JavaScript UTF-16 code units, matching current React
  `string.length` semantics;
- not trimmed by the backend;
- newlines and leading/trailing whitespace preserved;
- rendered as ordinary text;
- never parsed as HTML; and
- excluded from logs, error detail, analytics, and public exports.

Decision invariants are:

1. Every decision item key exists in the snapshot.
2. Keys are unique; no duplicate key is accepted.
3. No item outside the snapshot may enter the decision record.
4. An empty `DecisionRecord` is invalid; at least one shortlisted item is
   required.
5. Item order is canonical family/index order.
6. `DecisionRecord` cannot mutate `ResultSnapshot`.
7. `DecisionRecord` cannot become analysis, evidence, or recommendation input.

## 7. Persistence owner and layout

The selected owner remains:

```text
ProjectPersistenceService
  -> LocalJsonStorage
```

D0 does not select `localStorage`, `sessionStorage`, IndexedDB, the Phase 5C-C1
Manual Intake draft, frontend/backend hybrid persistence, a separate database,
or cloud storage.

The C1 browser draft is unrelated to decision continuity. D0 does not reuse its
key, version, serializer, or storage contract.

The selected private sidecar layout is:

```text
projects/<project_id>/
  manifest.json
  runs/
    <run_id>.json
  snapshots/
    <snapshot_id>.json
  decisions/
    <decision_id>.json
```

`manifest_version = 1` and `run_version = 1` remain unchanged. Snapshot and
decision each use their own private version `1`. Existing projects require no
migration. Sensitive decision content must not be added to manifest or run
metadata.

## 8. Atomic capture

When the user opts into decision continuity, these four objects form one atomic
publication bundle:

```text
ProjectManifest
RunRecord
ResultSnapshot
DecisionRecord
```

All four objects must validate, write under one private staging directory, and
publish by one project-directory publication. D1.3 makes the previously implicit
read-after-save requirement explicit: one canonical completed-Custom context feeds
both manifest metadata and private scope; the staged files must parse, equal the
validated models, and pass the same complete-bundle semantic validator used by the
reader before publication. Legitimately omitted context uses the long-standing
Custom-upload fallback rather than a persistence-only placeholder.

If any pre-publication step fails, the active publication is none. If explicit
success-response validation still rejects after publication, an exact
manifest/run identity guard removes only that newly created bundle before the
non-success response is returned. No manifest-only, snapshot-only,
decision-only, staging, or deletion-tombstone record may remain after a rejected
new create; an existing exact idempotent replay is never rolled back.

The first runtime does not support adding a snapshot to an existing metadata-only
project, appending a decision to an existing run, modifying a saved decision, or
upgrading an old project in place. Decision continuity can be saved only as part
of the initial completed-project capture.

## 9. API planning decision

D0 changes no API. The current runtime remains exactly nine method/path
operations. Everything below is a future D1 proposal only.

### Proposed write contract

Continue to use:

```http
POST /api/projects
```

A future D1 may add an optional `decision_continuity_capture` object to the
existing metadata request. It contains:

```text
json_export
triage_items
```

The proposal semantics are:

- absent object preserves metadata-only save;
- present object must be complete and valid;
- `json_export` must be a validated schema `3c.3` object;
- the client never constructs a private snapshot;
- the backend derives the private projection from the validated export and
  triage;
- rendered Markdown is not sent;
- at least one triage item is required;
- title, context, counts, run metadata, and trace must match the export;
- any mismatch returns `422`;
- the same capture ID with the exact same canonical four-object bundle is an
  idempotent replay; and
- the same capture ID with any metadata, snapshot, or decision difference
  returns `409`.

### Proposed read contract

The only new operation proposed for a future D1 is:

```http
GET /api/projects/{project_id}/runs/{run_id}/decision-context
```

This is the proposed tenth operation. It is **not approved** and **not
implemented**.

The proposed response contains project identity, run identity and safe metadata,
the `ResultSnapshot`, the `DecisionRecord`, and the retention disclosure. The
client requests it only after the user explicitly opens a saved decision.
Responses use `Cache-Control: no-store`. Project list never returns analyst notes
or evidence; project detail adds only a non-sensitive availability indicator.
A run with no continuity returns an explicit no-continuity / `404` response.
Missing sidecars, damaged relationships, and unsupported private versions return
`422`. The endpoint never returns a partial snapshot or partial decision.

The first runtime does not propose decision `POST`, `PUT`, or `PATCH`; independent
decision delete; decision list/history; snapshot list; comparison; replay;
migration endpoint; or analyst export.

## 10. Public/private schema boundary

These current public contracts remain unchanged:

- public JSON schema `3c.3`;
- Markdown export;
- JSON download;
- the analysis pipeline;
- provider behavior;
- analyzer behavior;
- accepted-evidence semantics;
- Trace;
- Audit; and
- Sources.

The proposed new private contracts are `ResultSnapshot` version `1` and
`DecisionRecord` version `1`. They do not enter public JSON or Markdown, do not
change the public schema to `3c.4`, and are not stable third-party integration
contracts. Private models require strict validation with `extra = forbid`.
Unsupported newer versions fail closed.

## 11. Privacy and retention

### Data classification

| Data | Classification | D1 proposal |
| --- | --- | --- |
| Existing project/run safe metadata | Low-sensitivity operational metadata | Save |
| Shortlisted generated item detail | Private generated decision context | Save |
| Referenced normalized competitor/feedback evidence | Potentially sensitive supplied material | Save only when referenced |
| Disposition | Sensitive commercial judgment | Save |
| Analyst note | Sensitive commercial judgment | Save |
| Unshortlisted generated items | Private generated material outside decision scope | Do not save |
| Complete normalized dataset | Supplied private input projection | Do not save |
| Raw uploads and upload bytes | Raw supplied material | Do not save |
| Complete local paths | Private machine information | Do not save |
| Complete Markdown/JSON export | Full generated report snapshot | Do not save |
| Provider raw response | Private provider material | Do not save |
| Secrets and API keys | Secret | Never save |

Analyst notes are sensitive commercial judgment. Referenced normalized feedback
text and source URLs may also be sensitive. The first runtime proposal uses
plaintext local JSON and adds no application-layer encryption.

The future UI disclosure is exactly:

> Saved decision context is stored as plaintext JSON under the configured local
> Project Records storage root. It may contain analyst notes, generated analysis
> text, source URLs, and referenced normalized evidence. Raw upload files and
> full report exports are not stored.

`local-only` must not be described as encrypted, access-controlled storage, or
secure erase. Logging and transport must not record notes or evidence bodies.
Errors use safe generic descriptions. Read responses use `no-store`. Decision
context never enters browser persistence, URL/history state, or analytics.

## 12. Retention and deletion

The selected retention contract is:

```text
retention: until explicit project or run deletion
automatic TTL: none
autosave: none
backup management: outside application control
secure erase guarantee: none
```

Filesystem backup, a cloud-synced folder, OS recovery, or another external
backup may retain copies beyond application deletion.

Future project deletion must cascade through manifest, runs, snapshots, and
decisions. The selected deletion proposal is:

1. atomically rename the complete project directory within the same storage root
   to a private deletion tombstone;
2. make the project immediately invisible from the active namespace;
3. recursively clean the tombstone;
4. return success only after physical cleanup completes; and
5. return an explicit error on cleanup failure without claiming secure deletion.

A future internal run deletion must also remove its decision and snapshot and
must not leave an active orphan. D1 does not add a run-delete React/API user
story. The first runtime does not support independent decision or snapshot
deletion.

## 13. Idempotency, conflict, and integrity

| Case | Contract |
| --- | --- |
| New capture ID | Create the complete four-object bundle. |
| Same capture ID + exact same content | Idempotent replay. |
| Same capture ID + metadata difference | `409`. |
| Same capture ID + snapshot difference | `409`. |
| Same capture ID + decision difference | `409`. |
| Same capture ID already used by a metadata-only project | `409`; no automatic upgrade. |

Multi-tab semantics are equally strict: the same ID plus the same content is
idempotent; the same ID plus a different decision conflicts; different IDs
create independent Projects. There is no content deduplication, merge, or
last-write-wins behavior.

Every read validates:

- project/run/snapshot/decision relationships;
- private versions;
- decision keys against snapshot keys;
- absence of duplicate keys;
- evidence references;
- absence of orphans; and
- absence of extra fields.

Any failure prevents partial decision restoration.

## 14. Compatibility and migration

Existing metadata-only records continue to list, show, and delete. Their
`decision_continuity_available` indicator is `false`; they are not corrupt. They
receive no automatic migration, and a snapshot cannot be reconstructed without
the original completed response. The first runtime does not upgrade them.

The availability indicator is not a filename-existence test. It is true only when
the complete private bundle passes the reader's supported-version, identity,
relationship, and semantic checks. A missing, corrupt, unsupported, mismatched,
or orphaned sidecar therefore fails closed to `false` without adding private
content to list/show.

The first private reader supports snapshot version `1` and decision version `1`.
If either private sidecar has a newer version, project metadata remains
displayable, availability is `false`, and an explicit decision-context load
returns an unsupported-version error. The reader does not best-effort parse,
automatically rewrite, or downgrade the sidecar.

The saved context retains safe provider, model, prompt, and analyzer versions.
Opening it does not rerun or regenerate analysis and does not reinterpret the
historical item with current analyzers. The UI labels it as historical saved
context and does not claim that evidence remains fresh or externally verified.
Any projector for a later public schema requires separate planning.

## 15. First runtime UX proposal

This proposal applies only to React Custom Analysis when a successful completed
result remains authoritative, Structured Review is available, and the shortlist
contains at least one item.

### Save

The opt-in control is:

> Include current shortlist and decision context

It is explicit and unchecked by default. Before capture, the UI discloses
plaintext storage, analyst-note and referenced-evidence content, and retention.
Success does not clear current B6 triage. Cancel, failure, and `409` preserve
current triage. Capture does not rerun or alter analysis and does not use browser
storage.

### Restore

Project Records shows a non-sensitive indicator:

> Saved decision available

Only explicit user action opens a separate read-only historical view. It shows:

- scope;
- shortlisted items;
- dispositions;
- notes;
- analysis, rationale, and caveat;
- referenced evidence;
- analysis and capture timestamps;
- provider and analyzer versions; and
- retention disclosure.

Restored state is not injected into the live `CompletedResultPanel`. The view
does not edit, resave, inherit into a new run, expose raw tabs, offer Markdown or
JSON download, or rerun/replay analysis.

## 16. Implemented D1 runtime slice and acceptance

D0 produced one bounded runtime proposal, now delivered as:

**Phase 5D-D1 — Snapshot-Scoped Decision Continuity Capture and Read-Only
Restore MVP**

Status: **implemented as the bounded runtime contract; no later expansion is
implied**.

Primary user story:

> As an analyst, after explicitly saving a completed Custom Analysis result and
> its current shortlist and decision triage, I can later reopen that exact saved
> decision context from Project Records and inspect its dispositions, analyst
> notes, generated item detail, and referenced evidence without rerunning
> analysis or retaining the raw upload files.

### D1 delivered scope

- private snapshot/decision version `1` models;
- shortlisted-item projection;
- referenced-evidence projection;
- optional continuity capture on the existing project-create operation;
- atomic four-object publication;
- idempotency and conflict handling;
- private sidecar storage;
- a non-sensitive availability indicator;
- one read-only run-scoped `GET`;
- a read-only React historical view;
- cascade deletion;
- privacy disclosure;
- compatibility with old metadata-only records; and
- offline automated and browser verification.

### D1 out of scope

- decision edit or resave;
- decision history beyond revision `1`;
- multiple snapshots per run;
- cross-run matching or inheritance;
- content hashes;
- comparison;
- replay or rerun;
- append to an existing Project;
- general run-history UX;
- autosave;
- browser persistence;
- analyst export;
- a full result snapshot;
- unshortlisted result retention;
- raw-file retention;
- Streamlit/CLI parity;
- collaboration, auth, encryption, or deployment;
- connectors or live data;
- provider, analyzer, or evidence expansion; and
- public-schema change.

At D0 completion, D0 did not approve D1 implementation, promise D1 delivery,
or pre-approve the proposed tenth API operation. D1 was later independently
approved, implemented, and delivered.

### Future backend acceptance requirements

- strict private validation;
- projection from validated public schema `3c.3`;
- metadata/export mismatch rejection;
- missing/duplicate/invalid reference rejection;
- atomic success and failure behavior;
- idempotent replay;
- `409` conflict;
- old-record compatibility;
- unsupported-version behavior;
- missing/corrupt sidecar behavior;
- cascade deletion;
- no sensitive logging; and
- exact operation-count change only after D1 approval.

### Future frontend acceptance requirements

- explicit opt-in and complete disclosure;
- same-response capture;
- preservation of an empty note and `not_assessed` shortlisted item;
- exact 500 UTF-16-code-unit behavior;
- safe save lifecycle;
- zero browser storage;
- availability indicator and explicit read request;
- read-only restore;
- no injection into live triage;
- no extra analysis request;
- accessibility, focus, and keyboard behavior; and
- duplicate-title identity.

### Future complete gate list

```text
Ruff format check
Ruff lint
mypy
pytest
frontend typecheck
focused Vitest
adjacent Vitest
canonical full Vitest
production build
git diff --check
UTF-8 / LF / file-mode checks
Connected Chrome
320 / 390 / 640 CSS px acceptance
clean console
expected-network-only verification
```

These are future D1 acceptance requirements. D0 does not run or pass runtime
gates.

## 17. Risk conclusion

| Area | Decision |
| --- | --- |
| Product value | High |
| D0 planning execution risk | Low |
| D1 implementation risk | Medium |
| Privacy/retention risk | Medium-high |
| Public schema risk | Low because `3c.3` stays unchanged |
| Cross-run semantic risk | Low because inheritance is excluded |
| Scope-creep risk | Medium; history, edit, and replay must remain excluded |

D0 closes the blocking uncertainty for entity, identity, projection, owner, API,
privacy, retention, deletion, conflict, and compatibility contracts. That makes
D1 an eligible proposal only. It does not approve D1.
