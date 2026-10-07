# Short report reads and saved-image lock contention

Role: implementation and bounded offline evidence, observed October7,2026.
Baseline c29b09a48ccd7cda5cbc1c8bad5c06b6d878d9e9; branch
codex/visual-read-contention. The [handoff](../../PROJECT_HANDOFF.md) owns
Git, actual CI and deployment status. This record grants no live-call window.

## Scope and observed defect

[Attempt08](joint-evidence-selection.md) retained two image failures classified
as database lock_unavailable and a third cache-load failure of unknown cause.
The exact production lock holders remain unknown. A local PostgreSQL18.6/SC18
reproduction established a concrete contention mechanism without live IO:
the cached protected image path read the original nine times and performed full
canonical report validation while its transaction retained account/session locks.
Holding an account share lock or the same image-admission share lock returned503;
release of either lock restored200. This does not establish a TLS cause.

## Runtime correction

Owner-bound single-report reads now capture a detached snapshot in the existing
authorized transaction, finish rollback and close, then perform full canonical
and relational validation. Snapshots contain no Session or deferred SQL and are
request-local. Original JSON/Markdown bytes and every validation rule remain.

Visual admission first captures and validates outside row locks. A second short
transaction reauthorizes the current owner/session and compares every captured
metadata/artifact value before configuration, claim or cache commands. Comparison
preserves JSON scalar types, including bool versus int versus float; it is not
just a canonical hash comparison. Changes, deletion, read/close failures or
authorization failures prevent release. Claims still commit before credentials
or external IO, and ambiguous commit/close never authorizes dispatch.

Private membership/configuration and cache/claim checks now share that second
transaction instead of duplicating full validation in separate current() calls.
The independent HTTP release guard, original-byte comparison, image identity,
cancellation, expiry, closed-grant and current-session checks remain.
Mutation callers retain in-transaction validation and publication locking.

No migration, catalog/schema edit, permission grant, dependency, timeout, proxy,
certificate, quota, slot or production-configuration change was made.
SC18, max2, Render USD7 and private admission remain. This correction removes
avoidable validation work from lock lifetimes; genuine competing writes can
still hit the unchanged bounded lock timeout. It is not a claim that every503
or every network failure is eliminated.

## Verification

Local prepared worktree Python/editable install/pip health was verified.
The existing user-authorized manual Setup was reused; this is not new automatic
Setup evidence. Twelve changed Python files passed Ruff/format; eight focused
typing targets passed, including the affected integration double. Two redundant
casts in the native verifier were removed after concrete repository typing.

- Four focused files passed110 cases: snapshot isolation/type-sensitive equality,
  post-close validation, failed rollback/close denial, changed-original rejection,
  existing repository integrity and owned protected-history behavior.
- Ten related files passed143 cases: protected images/PDF, saved translations
  and revisions, pagination, continuation, capacity, durable cache and diagnostics.
- Restricted task PostgreSQL with real protected ASGI routes and synthetic
  providers/models passed. No external source/model/image requests or production
  SQL were made.
- The candidate proved six full validations could each acquire independent
  exclusive account AND session locks: the reading transaction had ended.
- Four same-owner cached image requests completed200. Four more completed200
  with350ms deliberately injected into each validation, exceeding the unchanged
  250ms visual lock timeout.350ms is test delay, not measured production CPU cost.
- Foreign-owner denial, membership revoke404/regrant200, durable reuse and
  unchanged grants/claims/cache passed. The native fixture also checked Steam
  versus IGDB identity, image-free PDF and immutable JSON/Markdown.
- Deliberately retained competing share locks still returned503 and released
  cleanly. Those cases demonstrate bounded failure, not an eliminated write lock.

Single-request local observations were830ms before and792/885ms in two candidate
runs. They do not establish a speedup. The final candidate issued10 original
snapshots versus nine previous reads: the additional short capture buys a fresh
comparison after validation. Four concurrent cached responses completed in2900ms
in the final run, a local observation rather than a Render capacity benchmark.

Complete backend/dual-platform typing and other applicable suites are CI-owned,
not repeated locally. Fresh native browser/download/real200% and new multilingual
PDF visual acceptance were NOT RERUN for this backend transaction correction;
existing layout/original/export content contracts are unchanged. ASGI tests are
not browser acceptance. New hosted three-account acceptance remains open.

## Retained preparation failures

Each failed child stopped and its output was preserved; no unchanged failed
assertion was retried. The first four native preparations failed before the
targeted contention probe:

1. The new SC18 fixture lacked the synthetic cost-control row required by risk
   configuration. It was added through the existing synthetic operator helper.
2. The fixture's risk bound was below the full request reservation. A finite
   synthetic10-billion-unit bound was configured locally; production was untouched.
3. The older model mock expected foreground requests; the current request is
   background. Its existing background=True option corrected the mock only.
4. The old manual-cleanup fixture expected exactly one deleted row, conflicting
   with the adopted automatic cleanup scheduler. The new targeted probe prepares
   images directly and leaves that unrelated manual-deletion count unchanged.

Baseline preparation5 passed. Candidate1 passed; candidate2 added the explicit
slow-validation contention case and passed. The original failures were not
relabeled product passes. Intermediate formatting and obsolete redundant-cast
failures were corrected. A preliminary package-name lookup used the wrong
distribution name; the exact installed project preflight then passed.
An exact-edit helper initially reported an overstrict substring postcondition;
readback established the intended import insertion, with no OS write failure.
Later ambiguous insertions were rejected before writing and corrected with
unique surrounding spans.

The stable task attachment folder visual-read-contention retains all four
failed native logs, successful baseline/candidate logs, local test logs and
manifest.json with byte sizes/SHA256. It contains synthetic/finite diagnostic
evidence, no credentials or private provider/report payloads. All seven task
containers were stopped after exact task/slice-label verification; their data
and logs remain, and unrelated containers were untouched.

| Evidence | Bytes | SHA256 |
| --- | --- | --- |
| baseline.json |799|4659a6c907ef2d2b0022c604f805659c1e443099875592dddf8e4a485f87d610|
| candidate.json |1174|a2c36bb2c711095f2eba3b94f56d0397301d9eb97cc2bddb7a6d06fc1d217041|
| candidate-pg-2.log |7836|877877e60092c717b781bdae0bec35413436669ced82c1182fcef407a8f3e1d4|

The executable reproduction is
backend/tools/verification/visual_read_contention_pg.py --candidate with a fresh,
independently admitted task PostgreSQL container and a fresh external output
directory. Its guarded child owns a300-second budget and no live-provider access.

## Remaining boundaries

The current correction and TLS disconnect diagnosis are separate acceptance
items. Server completion/save after a browser disconnect proves preservation,
not full client delivery or correct TLS operation. Before another paid
three-account attempt, continue bounded cross-layer TLS evidence preparation,
prefer existing read-only paths, and use a fresh applicable live authorization.
No prior window or production-write scope is reopened. The active Goal still
retains original-account recovery, three-account acceptance, budget calibration,
loading/footer UX, protected administration and unified-report A–D; B integration
has not resumed and E remains separately authorized.
