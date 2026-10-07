# Library reads and saved-image contention

Role: implementation and bounded offline evidence, observed October7,2026.
Baseline f4a79f860cbc14dc2eab48c456639eaa16fd638f; branch
codex/report-list-read-snapshots. The [handoff](../../PROJECT_HANDOFF.md) owns
delivery, actual CI and deployment status. No live-call window is granted here.

## Reproduced mechanism

Attempt09 retained two image failures classified as database lock_unavailable.
The exact production lock holders remain unknown. The preceding
[single-report correction](visual-read-contention.md) did not move Library page
validation out of its owner-locked transaction.

In a fresh, restricted PostgreSQL18.6/SC18 database, the protected Library GET
was paused during canonical original validation. A concurrent cached image
request for the same owner returned503; releasing the paused validator let the
Library return200. The pause is injected coordination, not measured production
CPU time. This establishes a concrete contention mechanism, not TLS causation.

## Correction and retained guarantees

The history service now captures request-local Library, legacy list and capacity
snapshots inside its authenticated transaction, rolls back and closes cleanly,
then validates originals. Failed capture, rollback or close releases no result.
Unexpected detached-validation exceptions remain sanitized persistence failures.

Page count, policy and page bytes are still captured under the same owner lock,
consistent with owner-locked publication/deletion. Ordinary capacity still
validates all active originals and enforces five shared slots; designated or
previously enrolled account counting retains its existing policy. Publication
independently locks and rechecks capacity and originals before writing. No read
snapshot grants publication authority.

Every returned original and the sixth pagination sentinel receives complete
canonical validation. Owner, count, ordering, uniqueness, artifact integrity and
cursor guards remain. JSON/Markdown, saved report schemas, frontend response
shapes, report language and PDF content do not change. No process-global cache,
deferred query, retained Session or new model/source/image call is introduced.
Existing image command reauthorization and exact-snapshot comparison remain.

No database migration, permission, configuration, dependency, timeout, concurrent
slot or proxy/certificate change. SC18, max2, Render USD7, old unknown liabilities,
private membership and closed public signup remain.

## Verification

Local interpreter, editable install, schema2 Setup marker and both sibling
dependency directories were checked. This reuses the previously user-authorized
manual exact Setup, not a new automatic Setup acceptance.

- Focused history/capacity/repository/protected API regressions:247 passed.
- Related protected presentation/PDF/translation/continuation/capacity/cache,
  closed choices and snapshot regressions:147 passed.
- Added native model-fixture schema regressions:2 passed.
- Ten focused strict typing targets passed;13 Python files passed Ruff/format.
- The corrected task-PG probe returned Library200 and overlapping cached image200
  while the Library validator was still deliberately paused.
- Six independent exclusive account/session lock acquisitions passed during
  single-report validation. Four parallel cached images returned200; another four
  returned200 with350ms injected validation delay. The unmodified250ms visual
  lock timeout remains.
- Foreign-owner/revoked membership denial, regrant cache reuse, unchanged image
  grants/claims/cache, immutable JSON/Markdown and the existing synthetic protected
  Web/PDF image routes passed. No new image requests occurred during probes.
- Deliberately retained account/image-admission share locks still returned503
  within bounded handling, then recovered200 after release. Genuine competing
  writes are not eliminated by moving parsing outside a read transaction.

The four parallel cached responses took2332ms in this one local run. This is not
a Render throughput benchmark or proof of a speedup. Complete backend, dual
Linux/win32 typing and guarded offline CLI are actual-material-CI owned.
Unchanged frontend/extension/layout, native browser200%, downloads and multilingual
visual PDF checks are NOT RERUN by this backend read-lifetime correction.
ASGI/synthetic PDF checks are not fresh browser or production acceptance.

## Preserved failures and artifacts

The first native attempt failed before the targeted contention probe: an older
MockTransport model fixture still returned arrays after the v3 closed-choice
wire schema was adopted. Its completed synthetic response could not validate.
The fixture now emits complete boolean objects, including unselected false keys;
two offline schema regressions prevent this drift from hiding behind mock-only
service tests. Runtime model semantics and budgets were not relaxed.

The corrected baseline and candidate each ran once in a fresh labelled database.
All three exact task containers were stopped after label/name verification;
their data and logs are retained. No unrelated container was changed.

Preparation also retained ambiguous exact-edit guards rejected before
write, one pre-execution JavaScript syntax error, Windows rg wildcard/missing-path
read errors, and a format-check command that mixed repository-relative and
worktree-relative paths. Corrected explicit paths and literal edits passed.
Initial formatting failures were corrected without changing assertions.

Stable task attachments: report-list-read-snapshots under this conversation's
attachment root. They contain synthetic diagnostics and test results only.

| Evidence | Bytes | SHA256 |
| --- | ---: | --- |
| baseline2/contention.json |1053|d59c769ca211469e0f01aa66cf56af8380cba195005dc2ea1cff8587251f9d2b|
| candidate/contention.json |1427|8b91a2567a3865fe9c7fe0ae7318eb6cf0ee280dae829e3977546656ad32fa26|
| failed baseline.log |13339|314701b1043db35c6d5449f049d3fdcd7c6604afc2ff2cfc9cae792b588a10ea|
| candidate.log |8056|c10b4598b9029f635d35f33b254a835b6644c6553651f64ce5f90665bc7bdc2a|

Reproduce through backend/tools/verification/visual_read_contention_pg.py with
a fresh labelled container and external output directory; --candidate asserts
the repaired Library/image overlap as well as the prior short-read guards.
The parent enforces a300-second guarded offline child budget.

## Remaining acceptance

This does not establish the production TLS failure cause, the historical image
lock holder, successful three-account hosted acceptance or restart recovery.
Attempt09 and previous paid windows remain closed. A new paid attempt requires
its own finite account/count/budget authority. The user permits browser NetLog
diagnosis; Chrome integration cannot claim its internal net-export page, so a
future short capture needs user-operated start/stop with default privacy
filtering. No NetLog was recorded or uploaded in this slice.

The approved Goal remains incomplete: original third-account acceptance, finite
automatic risk disposition, cost calibration, loading/footer, protected admin
and unified-report A-D remain. B integration is still deferred; E is separate.
