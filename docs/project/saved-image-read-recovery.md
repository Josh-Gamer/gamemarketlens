# Saved-image read states and safe recovery

Role: implementation and bounded verification record. Observation: October8,2026.
Base:46191de6ec7c7e2d8075d1ec58068b1579544d24.
[Handoff](../../PROJECT_HANDOFF.md) owns delivery/adoption status. This is one
repair slice with a compatible backend-first rollout; frontend activation follows
explicit production SQL authorization. It does not complete the persistent Goal.

## Defect and bounded correction

The author's Sekiro Library cover returned404 once; a later saved read returned200
and264x352 with the October7 cache and zero supplier requests. The first404 cause
remains UNKNOWN. Code inspection separately identified that generic404 was retained
as unavailable in the session acquisition ledger, suppressing remount recovery.
Neither the later200 nor this correction proves a proxy or server root cause.

The protected presentation POST accepts exact saved-only queries:
`?read=saved` and `?read=saved&view=thumbnail`. The C reader extension adds
`?read=saved&view=positioning` and `?read=saved&view=experience` for distinct saved
screenshots; those views reject initial-acquisition queries. The [chapter-image
checkpoint](report-content-and-source-capabilities.md#distributed-saved-artwork-reading--november2)
owns its acceptance/adoption limits. Authentication, CSRF, current
owner, active immutable original, digest, verified game, use and final release
checks remain mandatory. Foreign reports retain existence-safe404. Finite
image-local outcomes distinguish not saved, expired, denied, changed, invalid,
cancelled and transient read failures. Image denial does not invalidate an otherwise
valid session; actual401/403 retains the hard account boundary.

Saved-only delivery has no acquisition/credential capability and cannot fall back
to the original acquisition method. Its additive SQL function reads only existing
configuration, claims and cache; it creates no grants, consumes no claim, resets
no allowance, extends no license and takes no row write lock. Cache checks return
no image bytes. Release receipts state consumed=false, cache_reused=true,
requests={} and cleanup=not_requested. No report, model or supplier work is started.

The accompanying frontend implementation reads saved bytes once per visible entry.
An explicit Retry or successful user-requested Library refresh can reread a failed
image once; render updates do not loop. The original new-report acquisition remains
a distinct single attempt, while image recovery/remount uses saved-only delivery.
The [October12 recovered-new-report correction](recovered-report-artwork.md)
supersedes only the omission at the completed research request's first saved-result
link: it may hand off the original, still-authorized Web attempt once. Ordinary
saved readers, image retries and remounts retain saved-only delivery.
Saved reads do not fill the128-entry acquisition ledger. Identity, original version
and thumbnail/hero purpose isolate browser state.

Loading/failure/absence stays in the affected image region. Retry appears only for
recoverable failures and disappears on success, returning keyboard focus to the
image group. Decode failure revokes the object URL. Ordinary same-account checking
can preserve valid bytes; hard account boundaries, version replacement, unmount
and display expiry clear them. Body, Evidence and PDF controls remain independent.
Existing PDF selection, first-use permission, immutable-original and full-content
contracts remain unchanged.

This supersedes only the old session-long generic404 suppression and ordinary
saved-image acquisition/retry behavior in the dated
[thumbnail](library-cover-thumbnails.md) and
[scheduling](library-artwork-scheduling.md) records. Their independent source,
privacy, backpressure, permission and custody constraints remain.

## Verification and retained failures

Environment: the existing worktree's previously authorized **manual Setup** and
exact editable interpreter were used; no install/repair, dependency or toolchain
change. Provider/model isolation remains enabled.

- Backend focused feedback:57 initial reader/cache/configuration cases, then165
  related reader/cache/HTTP cases passed. After three additional isolation cases,
  the40-case reader/HTTP selection passed. These overlapping counts are not added.
  Final14 changed-source/test files pass strict mypy;15 changed Python files pass
  Ruff and formatting.
- Frontend: final48 cases/four files and TypeScript pass. Coverage includes transient
  generic404, finite terminal states, first-acquisition separation, saved-only
  Retry/remount/refresh, duplicate-click bounds, no acquisition-ledger pollution,
  soft checking, hard invalidation, version/decode recovery and focus return.
- Restricted task PostgreSQL18.6: installation rollback, repeat admission, exact
  ACL/fingerprint rejection and existing-row preservation pass at **SC18**.
  Application/password/operator/catalog consumers pass. Two synthetic owners pass
  original acquisition, saved-only hero/thumbnail recovery, foreign404, missing,
  corrupt, expired, changed and closed faults, restoration, and a saved read while
  the admission row has a held write lock. Claims/configuration/cache snapshots
  stay identical during recovery. Independent PDF first-use and cache reuse,
  Steam namespace/image-free PDF, original JSON/Markdown preservation pass.
  Zero real providers/models and zero production SQL. SC19/SC20 are accepted by
  the installer predicate but their native adoption is **NOT RUN** in this slice.
- Synthetic actual-component browser: EN/CN/TW;320/390/640 CSS widths; light/dark;
  failure-only Retry, successful refresh/remount, keyboard/focus, retained body/
  Evidence, separate PDF failure, same-account checking, account switch, decode
  failure and display expiry pass. No horizontal overflow; warning/error logs
  empty. Network is fixture-injected, not production.
- The user confirmed real Chrome200% on the image acceptance tab; subsequent
  in-page reflow/focus/recovery and account-boundary checks passed at that state
  (measured inner768/client760/scroll760, supporting evidence only).
  After the final ledger-only correction, the same tab's measured inner width was
 1536/client1521/scroll1521; the last keyboard recovery/screenshot is recorded as
  a desktop regression, **not** a new independently verified200% observation.
  Earlier200% layout evidence remains applicable; no layout change followed it.
- Seven native JPEG screenshots have inspected FF D8 FF signatures and a local
  SHA-256 manifest. JPEG uses the author's permitted fallback; no current PNG
  capture or converted-PNG acceptance is claimed. All artwork is labelled synthetic.
- Formal EN/CN/TW PDF layout artifacts are NOT RERUN: the renderer/layout did not
  change; existing strategic/PDF evidence is reused. The independent native cache
  and original-preservation checks above are new, not a new PDF-layout claim.
- Complete offline backend, Linux/win32 typing, canonical CLI, applicable frontend/
  extension suites and production builds are **CI-owned**, not repeated locally.
  Backend compatibility CI37746921272/job113210492978 passed all required backend
  steps, including full pytest, dual typing and guarded CLI; frontend/extension
  steps were intentionally excluded for that backend-only push. Render Auto-Deploy
  dep-db3ktrvf3r2c738299n0 showed50a40f3e Live (startup08:07:43Z, live08:07:48Z).
  Frontend implementation9aab63c7 has the local acceptance above. Its current
  delivery, complete applicable CI and hosted-read status are owned by the handoff.

Failures retained: the first mypy locator failed before useful verification, then
three fixture imports failed typing; corrected imports pass. Initial frontend old
query/control assertions failed12/46; correction passed46. A new continuity case
then exposed one real soft-check clearing race (1 failed/18); the transition guard
fixed it and later47/48 selections pass. Native attempts stopped successively on
role-order, expiry-constraint and timestamp-microsecond fixture errors; each was
corrected before the final successful fresh cluster. Initial verifier Ruff found
13 long lines; literal SQL splitting/comment wrapping corrected them. No retries,
worker changes or weakened assertions were used to obtain a pass.

A local exact-edit helper reported postcondition errors after deletion because
it incorrectly counted an empty replacement string; the intended deletions had
already been written. The file was read back and its complete diff reviewed before
further edits. Blank-line cleanup used nonempty exact contextual replacements;
final tests/typecheck above use those verified bytes. Browser reload once reported
a request-header-policy timeout; a fresh state and subsequent reload succeeded.
Fixture overlays and immediate React snapshots caused observation no-ops, not
silently accepted product interactions. Missing documentation paths were resolved
through maintained compatibility entries; no history was rewritten.

The task-local operator wrapper additionally passed four fake-connection control
checks (success, transaction failure, failed independent readback after commit and
expired authorization). Its first check incorrectly included the fixture's mock
configuration call in the no-SQL count; resetting fixture call history fixed that
setup error without changing assertions. No production connection was made.
Five exact labelled task-PG containers and the loopback acceptance server were
stopped; evidence and synthetic volumes remain. Temporary responsive overrides
were reset; the user's Chrome zoom was not changed by the agent.

## Complete frontend CI correction

Material92daf765 reached CI37750207168/job113221302974. Complete backend
verification passed11993 cases/two existing skips, dual typing and guarded CLI.
The frontend full run failed7/1312 cases across App.libraryManagement, App.routes
and pdfDownload (1305 passed); build and extension steps were skipped, and the
required-step gate failed. Render therefore retained compatible50a40f3e.

Two expectations still used the old thumbnail path; five PDF cases shared an old
presentation fixture and absence message. Exact saved-only paths and finite
image_not_saved fixtures now replace those stale contracts; request-count,
no-acquisition, PDF bytes/download/cancellation/busy and route assertions remain.
An additional explicit route assertion rejects any image path lacking read=saved.

The first corrected local selection failed three5s waits at5414/5713/5204ms
(15 cases passed). Cost review scoped Library/PDF role queries to their mounted
regions and used the existing labelled navigation selector. The next canonical
three-file selection passed18/18 in11.33s; no timeout, worker, isolation or retry
change. The original failures remain retained. Current corrected material CI and
hosted readback status belong to the handoff; previous layout evidence still
applies because these corrections change tests and documentation only.

## October8 bounded production adoption

After the author's explicit20-minute approval, the existing signed-in Neon console
provided the exact migration role's direct connection through a current-user-only
local memory pipe. The earlier credential process was absent; no repeated manual
input, secret output or credential file was needed. The dialog was concealed and
clipboard cleared afterward; all task Python credential processes exited.

The reviewed wrapper85a2da48 (full SHA retained with the local receipt) atomically
installed only the additive function. A separate NullPool connection independently
verified its complete fingerprint/ACL and unchanged gml-security-v18-finite-risk
at08:27:04.328340Z. committed=true and independent_readback=true; zero production
report-body reads and zero provider requests. No cache, claims, fees, execution
limits or production configuration were mutated. Receipt SHA256:
`147972a68ec26f336121c18f03c8239cc335cbd88f40870babd632b688038cde`.
The authorized SQL window is closed after this successful readback.

A redundant interpreter preflight initially used the wrong distribution name;
the actual pyproject name passed without environment changes. Browser copy first
returned an empty clipboard and an immediate reveal observation still had masked
text; fresh visible state resolved both before any database connection. The local
transport rejects a synthetic wrong principal without connecting. No failed
production SQL was retried. Frontend delivery/current CI/hosted evidence are
recorded in the handoff; this adoption alone is not full product acceptance.

## Compatible adoption and rollback

The function is `gmi.read_saved_report_image(uuid,text,text,integer,text,boolean)`;
reviewed catalog SHA256:
`1825ad6918267ceb8c819fe905ed850e7d21a8095cee344f3cca749ce0b00e0e`.
It is never installed by application startup or CI. No Alembic/security-profile
advance, cost/concurrency policy, retention extension or supplier permission is
part of this change.

Safe order:
1. Deliver the backward-compatible backend and exact optional-catalog admission
   first. Existing frontend queries keep their original behavior without the new
   function. Await actual required CI and verify the existing Render deployment.
2. Under a separately authorized bounded production window, verify currentSC18,
   exact migration role and catalog; install only this function atomically with
   10s statement/3s lock bounds; independently read back its exact fingerprint,
   ACL and unchanged existing profile. Existing image cache/claims and reports are
   not altered. Failure rolls back and stops; no automatic SQL retry.
3. After successful adoption, deliver the already-tested frontend with its guide
   update, full applicable CI, deployed saved-only reads and normal status correction.

Do not activate the new frontend before the function is adopted. Do not install
the function while only old startup admission is deployed: old code rejects its
unknown catalog entry. This ordering avoids a known compatibility gap without
changing Auto-Deploy settings. Do not roll application code back across that
catalog boundary. If installation fails, the compatible backend/old frontend
continue; later failure keeps the compatible backend and requires diagnosis.
No automatic function drop, production downgrade or data restore is authorized.

Current public source rights, report ownership, cache custody, ordinary-account
admission, exit/recovery duties and Release gates remain. No tag/Release contract
belongs to this slice; the initial404 and broader A–D/E obligations remain open.
