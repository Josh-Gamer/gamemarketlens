# Idle visual cleanup and deployment filtering

Status: October6 implementation and dated platform observations. This record
separates repository acceptance from production SQL adoption. B and A–D remain
paused. The user approved cleanup scheduling and deployment filters, requested
Render USD7 retention, and reported successful manual Auth0 email tests.
A later trusted user instruction explicitly approved seven-day Neon history.

## Observed configuration

On October6, Chrome integration saved and independently reloaded the existing
Render service `srv-daj0dkm7bikc73aac6g0` build filters. Included paths are empty;
ignored paths are exactly `AGENTS.md`, `PROJECT_HANDOFF.md`,
`PROJECT_PHASE_CONTEXT.md`, `README.md`, `docs/**`. These match `render.yaml`
and CI; the earlier console had no ignored paths despite the tracked rules.
Auto-Deploy remains **After CI Checks Pass**. Blueprint
`exs-dairu8p5efls73en668g` remains **Auto Sync No / Sync paused**; no sync, manual
deploy, instance change, extra service or dependency installation occurred.
The refreshed initial deployment was c9bc2b5 / dep-db2ik5vf3r2c73b5oh1g.
A later docs-only push still needs a bounded live no-deploy observation.

Neon project `spring-water-72485860`, production branch
`br-square-heart-armkku0s`, was explicitly changed from six-hour to **seven-day**
history. Independent Backup & Restore readback at17:46 UTC showed7 days.
Launch, AWS Oregon,0.25–1 CU and five-minute autosuspend remain unchanged.
This is configuration evidence, not a restore drill or recovery of already
expired history. Auth0 email success is **user-reported manual testing**;
no new agent email test or guaranteed future subscription entitlement is claimed.

The actual JPEG `neon-seven-day.jpg`, captured17:46:40.878Z, has SHA256
`56c0cdb5394b5e7df4b02e18a8525e33c8dd7f7c914b3ce3e40949e7440c7808`.
It is retained in task-external `gmi-idle-cleanup-3b4b14ac-3b39-49a4-8718-5d62342b121e`.
Three Render viewport JPEGs do not each show the entire filter list; full-list
proof is independent rendered DOM/accessibility readback, not a fabricated
full-list screenshot. The settings page briefly timed out during navigation;
fresh readback resolved it without repeating the save.

[Neon pricing](https://neon.com/blog/new-usage-based-pricing) bills retained
history by changed-data GB-month ($0.20), not a fixed seven-day surcharge.
Actual cost needs observed usage; no estimate is represented as a bill.
A six-hour window would prevent recovery to an older point after late discovery,
without changing report retention or execution concurrency. The user's later
seven-day choice supersedes retaining six hours.
[Render filters](https://render.com/docs/monorepo-support) affect automatic deploys;
manual deploys/configuration changes and Blueprint sync have separate behavior.

## Implemented cleanup

The old saved-image worker queried PostgreSQL every60 seconds and terminated
permanently after one failure. It could keep five-minute autosuspend awake even
without users. Preparation-image pruning is memory-only; readiness uses in-memory
state. Neither requires a database heartbeat change.

The new worker clears existing expired/closed private cache batches, then uses
the database's earliest retained expiry to sleep without a checked-out connection.
No retained cache means a six-hour reconciliation interval. Local delivery
completion wakes the worker; a generation counter avoids missed notifications
during queries. Startup scans recover restarts; six-hour reconciliation covers
rolling-deploy overlap and external changes. New private grants retain their
existing thirty-day display term. This is not a promise of zero database wakes.

The existing100-row SKIP LOCKED deletion, one-second statement/250ms lock bounds,
SQL read-time denial of expired bytes, claim preservation and other custody bases
remain. Failures log no exception/secret and retry after60/300/1800/3600 seconds.
Database unavailability can delay physical removal; cache NULLs do not establish
WAL/backup/download erasure. Report contents, deadlines and permissions do not
change. Closing the worker notifies it and uses the existing bounded join.

Additive Alembic `r6vs0048` follows `r4fq0047`. Its sole new restricted function,
`gmi.next_private_visual_expiry()`, returns one timestamp, no owner/report/bytes.
The independent catalog SHA256 is
`c1050b8348ec44b860f0a3a43061470af8f54850a64e8f1a54dcc794debdecc0`.
SC17 remains unchanged. Only authenticated runtime can execute it; overloaded,
expanded-privilege and missing-adopted-function states fail admission. Compatible
code-first installation retains60-second cleanup until this function is adopted.
No production migration or changed execution limits are claimed by code delivery.

## Verification and retained failures

- Exact worktree Python/editable-install, sibling dependencies and Setup marker
  passed. The existing environment came from separately authorized manual Setup.
- 89 focused expiry/visual/migration tests passed after correcting a mock SQL
  representation assertion (initial1 failed/88 passed). No assertion was removed.
- PostgreSQL18.6 restricted migration, transaction rollback, all predecessor data,
  SC17 application/password/operator profiles and independent catalog passed.
  Tests reject public execution and missing adopted function; expired/closed
  private bytes clear, future/other-basis cache and claims/reports remain.
- Initial synthetic fixture failed its acquisition-duration constraint because two
  clock readings differed by35 microseconds. One statement timestamp now defines
  both ends; the production constraint is unchanged. Corrected full acceptance
  and the final missing-function guard both passed in fresh task databases.
- New-file style checks initially failed, then were corrected with literal edits.
  Preparation search/path and exact-edit assertions failed before mutations;
  these are not runtime passes. All18 changed Python files passed Ruff/format.
  Focused typing passed16 files before the final guard; final/current CI results
  belong in the handoff after they actually complete.
- Full backend/dual-platform typing/guarded CLI are CI-owned. Frontend/extension,
  new report generation, three-language PDF visual review, real200%, hosted load,
  actual idle autosuspend and a restore drill are not newly passed by this slice.

## Production adoption checklist and low-cost capacity

Production still uses r4fq0047/SC17 at this record's pre-delivery observation.
After material CI and normal code deployment, a fresh bounded authorization and
new hidden migration connection are required; no earlier credential/window is
reused. The prepared change is the exact tested r6vs0048 migration, one timestamp
function and Alembic version, with no existing business-row DML. Verify current
project/branch/revision/role/catalog first; run transactionally with3s lock/10s
statement bounds; independently verify r6vs0048, unchanged SC17 and the new
catalog. Stop on mismatch or error; no downgrade or blind replay. No owner or
operator credentials, report-content reads, model calls or service upgrade are
needed for this additive operation. A fresh connection is closed after readback.
A bounded idle observation can then check five-minute autosuspend; it is separate
from enabling recurring monitoring and must exclude new app/database activity.

Retain one Render USD7 instance/worker and the current2-active/3-total-exposure/
USD2-held limits. Prior synthetic three-owner queue/saved-read/PDF acceptance is
not actual hosted capacity acceptance. If the small host fails capacity checks,
use the existing fair queue with one heavy active execution, retain independent
saved reads and the single bounded PDF worker, and avoid duplicate work through
existing caches. That reduces throughput without buying a larger instance.
Any production limit change needs its own reviewed adoption; no new queue,
Redis, paid worker or additional service is introduced here.

Entry/public architecture, positioning, samples and workflow were reviewed;
reader workflows/provider scope are unchanged. The runtime baseline records the
observed settings; handoff and the one ledger entry own Git/CI status.

## October6 production adoption

Material319b9b1 was fast-forwarded/pushed from codex/idle-visual-cleanup.
Actual CI37508353212/job112422680002 passed11678 backend tests/two existing skips,
874-file Linux/win32 typing,1134-file format/Ruff and guarded two-path offline CLI
with zero provider calls. Frontend/extension were scope-skipped, not newly passed.
Normal Auto-Deploy dep-db2jjks9v7es738ksscg at319b9b1 became Live; the observed
deployment duration was1m25s. No manual deploy or configuration rewrite was used.

The user separately approved one20-minute SQL/adoption window. The exact
migration adapter passed restricted-role PostgreSQL rehearsal, all106 preceding
function definitions preserved and all SC17 runtime profiles admitted. The first
adapter probe used nonallowlisted synthetic owner numbers and was refused; reuse
of that partly initialized cluster was then refused. Both failures remain; a
fresh task cluster with the canonical fixture passed. Adapter SHA256:
`43f6b4fff985da8d60fd233b583096771a3827426643aade413ddbd8e12403ee`.

The first fresh production connection failed with OperationalError before
migration18:13:36–18:13:41Z, with no SQLSTATE. Its five-second timing alone does
not prove the cause. The process exited; there was no automatic retry, migration
or old-credential reuse. After a new explicit user authorization, a new hidden
input used a15-second connection timeout and sanitized error categories.
Second runner SHA256:
`e2074ace1515b2abe5afaf940d3b3cab715fb29e41d3cf682507a9f71c087e44`.

The fresh window ran18:16:16.887397–18:36:16.887397Z. The migration committed
18:17:10.084370Z; a separate connection verified18:17:35.001219Z:
**r6vs0048 / unchanged gml-security-v17-model-queue**, exact schedule catalog
`c1050b8348ec44b860f0a3a43061470af8f54850a64e8f1a54dcc794debdecc0`, and all106
predecessor function definitions unchanged. Only the new function and Alembic
version were installed. The adapter read no business rows and issued no business
DML; it did not resnapshot concurrent user data or remeasure capacity counters.
No owner/operator credential, source/model call, account operation or application
configuration change occurred. Credential process exited after18:17:35Z.
This dated adoption supersedes the pre-delivery pending SQL status above only.
A one-time idle observation followed without new application/report/database
requests. The compute remained Active in initial observations; a fresh reload
at18:26:13.780Z showed **SUSPENDED**. The five-minute scale-to-zero switch and
0.25–1 CU bounds were independently read without saving changes. This proves
observed suspension, not a measured exact-five-minute SLA or causal isolation of
all possible activity. No matching private-expiry warnings appeared in the
bounded Render log filter; absence of that log is not an independent execution
trace. Startup was18:12:53.159457Z and platform Live18:12:56Z; the old instance
exited18:13:55Z. Render's18:18:02 port-detection message is not a database query.
Neon navigation initially timed out while loading; fresh rendered-state reads
resolved it. The actual49,907-byte JPEG `neon-suspended.jpg`,18:26:24.464Z, was
visually inspected and has SHA256
`c8b5a3c796664cf35e59b848912470fcc86971c4f089d9096965dc5aecc3a928`.
The independent SQL receipt SHA256 is
`460da1ba6892818d6a28e80ac4c5f23f8d7f37648015716a5eaac921302024f4`.
Both receipts remain in the task-external directory above. All task PG containers
were stopped and retained; no user data or unrelated process was removed.
A restore drill, actual hosted multiuser capacity and broader phase acceptance
remain unrun. The one-time observation ended within the new authorized window;
no recurring monitoring was enabled.
