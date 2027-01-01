# Adopted runtime baseline

Status: current adopted-fact index, including October1 Wikidata response-bound, provider-native identity and account-preserving custom-domain adoptions, September30 sustained private access, and the separately dated earlier observations. This page owns operational facts; [joint acceptance](joint-live-acceptance.md) owns the detailed new receipts and limits, and [source support](../product/source-support.md) owns source-specific evidence. Resolve current pushed main before acting; documentation dates do not refresh production observations.

## Code, deployment and observation are separate

### SC189 production adoption

**January 1, 2027, UTC.** [CI 1468](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/53192322940)
passed on `acdbaf4371a0f458daecd8342f130274a1ea4655`. The first preflight
stopped at a Migration catalog permission denial (27943, 28321).
The approved successor used equivalent catalog checks with unchanged
privileges (28320, 28323, 28354–28355). The [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_replacement_upgrade.py)
advanced `r6ex0219` to `r6rp0220` once. Independent verification at
21:15 UTC confirmed intake sequence 370 → 371 → 372, Web and Worker
recovery, claiming, ten snapshots, three confirmations, six preserved
exposures and no new charges (27980). The [replacement](../../backend/src/game_market_intel/storage/postgresql/standing_replacement.py)
keeps the original grant. Only a separately authorized unused interval
may be replaced. See [business acceptance](../../PROJECT_HANDOFF.md#goal-3-acceptance-index).

### SC188 production adoption

**January 1, 2027, UTC.** CI run 1462 passed on
`ceba9d903890c8ea4a3e9a7d1fbbd8430da37bf4`. After reconciliation of
the changed account snapshot and fresh preflight (21873–21875,
22343–22344), the [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_expired_upgrade.py)
advanced `r6su0218` to `r6ex0219`. Intake moved from 368 to 369 on pause
and 370 on resumption. At 05:50 UTC independent checks confirmed Web,
Worker, intake and claiming, ten snapshots, three confirmations, no
new charges and six preserved exposures (22370, 22380). A stopped,
expired first task requires independent proof of the same intent and
no downstream activity. Each successor requires effective authorization.

### SC187 production adoption

**December 31, 2026, UTC.** [CI 1459](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52962567054)
passed on `a8df05b75a1d0c13cc003e41cf6a404d36308308`. The first attempt
stopped on `42501` before upgrade. Independent reconciliation and
restoration confirmed SC186 (17874, 17960, 17971). Decision 17969 covered
one successor plan. With unchanged Migration privileges, the
[upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_successions_upgrade.py)
installed the empty successor authorization table and advanced
`r6tw0217` to `r6su0218`. Intake moved from 366 to 367 on pause and
368 on resumption. At 12:55 UTC independent readback confirmed Web,
Worker, intake, ten snapshots, three confirmations, no new charges and
six preserved exposures (18074, 18401–18402). Each successor still
requires its own effective authorization.

### SC186 production adoption

**December 31, 2026, UTC.** [CI 1457](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52934348924)
passed on `a95896b9dd646158c25f9cdbb2d5ee74a1a76526`. After independent
reconciliation and fresh preflight (17405, 17505, 17593), decision 17126
covered one [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_twelfth_upgrade.py)
from `r6el0216` to `r6tw0217`. Queue control advanced from 362 to 363
on pause and 364 on resumption. At 09:49 UTC, independent readback
confirmed the restored Web and Worker, intake and claiming, ten snapshots,
three confirmations, no new charges and six preserved exposures (17616).
Position zero remained unused.

### SC185 production adoption

**December 31, 2026, UTC.** [CI 1456](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52918161862)
passed on `bbb0a0f1876a3298df29c7c4fa41954d6a688c7a`. Under decision
16267, intake and claiming paused at 361. The [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_eleventh_upgrade.py)
from `r6tn0215` to `r6el0216` ran once. The next read reached the
rollback margin. A shared session setting then kept the old timeout
(16898, 17060). With the approved 90-second Owner read limit in effect,
conservation passed and the same release resumed. Reading the local
platform receipt failed. After independent reconciliation, the controller
used the original receipt without repeating the restart. At 07:56 UTC,
readback confirmed Web and Worker ready, intake and claiming restored
at 362, three matching confirmations, no new charges and six preserved
exposures (17074, 17081–17085). Position zero remained unused.

### SC184 production adoption

**December 31, 2026, UTC.** [CI 1453](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52900775033)
passed on `c2d0ca099a7807f1186957c639a7076dcbcc2a39`. After independent
checks of all three roles, both snapshots and the prior account activity,
the [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_tenth_upgrade.py)
from `r6pz0214` to `r6tn0215` ran once under decision 15888. Intake and
claiming paused at 359. Render, Web and Worker resumed on the same release.
At 04:59:55 UTC independent Operator and Owner readback confirmed both
controls restored at 360, three matching confirmations, no active work,
holds or new charges and six preserved exposures (15952, 15958–15959).
The tenth interval was unregistered at that check. The position-zero
adapter remained off.

### SC183 production adoption

**December 30, 2026, UTC.** [CI 1450](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52845317863)
passed on `ffd93ec4df57319946bed3b2314d1921570d19c9`. The
[upgrade](../../backend/src/game_market_intel/storage/postgresql/position_zero_upgrade.py)
from `r6rt0213` to `r6pz0214` ran once under decision 10201. The
first controller confirmed the pause at 357, installation and conservation.
Render resumed. Its original resume ticket remains unknown and reconciliation
was denied (15758–15761). Two independent observations confirmed the same
release, Web and Worker ready. After checking the original ledger and
absence of a restore ticket, a separate controller restored intake and
claiming once within the original deadline. At 22:39 UTC independent
readback verified both controls at 358, three confirmations, no active
work or holds, no new charges and six preserved exposures (15768–15770).
Position 0 was empty and the review adapter remained disabled.

### SC182 production adoption

**December 30, 2026, UTC.** [CI 1448](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52816860039)
passed on `f674f0ced8ac16974dd4d8b04f194a670e7a8cff`. The
[upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_return_upgrade.py)
from `r6re0212` to `r6rt0213` ran once. Preserve the rolled-back
preflight and independent activity check (15234, 15244). Fresh checks
passed before maintenance (15272). At 19:43 UTC independent readback
(15276) confirmed ten snapshots, three confirmations, matching Web
and Worker startup and intake restored at 356. The blind review adapter
remained closed. No new charges were recorded. All six prior exposures
remain. See the [ninth round](../product/source-support.md#independent-client-receipts).

### SC181 production adoption

**December 30, 2026, UTC.** [CI 1446](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52792731215)
passed on `3ebe75c683e01069613a8ecb72e781256e265693`. The [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_reentry_upgrade.py)
from `r6sr0211` to `r6re0212` ran once. The Operator connection for
readback failed before SQL after the restore acknowledgment (14971).
Keep the failed ticket. Under 14972 the successor used fresh read-only
tickets and checked the existing state before completing the remaining
reads within the original deadline. Independent verification at 17:42 UTC
(14981) confirmed ten snapshots, three confirmations, matching Web and
Worker startup, restored intake at 354 and active claiming. The paid
balance and six exposures were unchanged. See the [handoff outcome](../product/source-support.md#independent-client-receipts).

### SC180 production adoption

**December 30, 2026, UTC.** [CI 1444](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52768982523)
passed on `925cfbba735bf6bbc0a7d2f234609f5b2fc2a0bd`. The [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_resume_upgrade.py)
from `r6sz0210` to `r6sr0211` ran once. The original controller failed
after the intake restore acknowledgment (13854). The Owner readback
connection closed before SQL. Preserve its unknown result. The authorized
read-only supplement (13858, 13865–13866) independently confirmed the
final state at 15:11 UTC. The combined record covers ten snapshots,
three confirmations, controls 350 → 351 → 352, matching Web and Worker
startup and restored intake and claiming. No new charge was recorded.
All six earlier exposures remain. See [receiver eligibility](../product/source-support.md#independent-client-receipts)
for the separate business outcome.

### SC179 production adoption

**December 30, 2026, UTC.** [CI 1442](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52743051826)
passed on `7fcff97ced793483d0ed8297679e3cd8eee4861d`. Retain the stopped
read-only check and correction (12973). The [migration](../../backend/src/game_market_intel/storage/postgresql/standing_successor_upgrade.py)
from `r6nz0209` to `r6sz0210` ran once (12976). Independent readback
(12977) confirmed ten snapshots, three write confirmations, controls
348 → 349 → 350 and matching Web and Worker startup. Intake and claiming
resumed by 12:31:42 UTC. New charges were zero. All six earlier exposures
remain. See [receiver eligibility](../product/source-support.md#independent-client-receipts)
for the separate business outcome.

### SC178 production adoption

**December 30, 2026, UTC.** The stale test inventory in CI 1439 was
corrected. [CI 1440](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52724906060)
passed on `021a37643cf4128bf83fa9e575eab90bccaa87d4`. Retain the
read-only refusal and rollback (12496, 12900) and the independently
checked correction (12904–12909). The [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_continuation_upgrade.py)
from `r6fz0208` to `r6nz0209` completed once (12499). Independent readback
(12910) confirmed ten snapshots, three write confirmations and controls
346 → 347 → 348. Web and Worker ran the same revision. Intake and claiming
resumed by 10:38:28 UTC. No new charge was recorded and all six historical
exposures remained. For business scope see [receiver eligibility](../product/source-support.md#independent-client-receipts).

### SC177 production adoption

**December 30, 2026, UTC.** [CI 1438](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52702039481)
passed on `0986bc0a797d51a153f0d2e107400e3433f35245`. Preserve the
failed read-only checks (11879, 11885). Their precise rejection rules
and rollback acknowledgments remain unknown. The replacement check
(11893–11896) preceded one [upgrade](../../backend/src/game_market_intel/storage/postgresql/standing_final_upgrade.py)
from `r6ov0207` to `r6fz0208` (12390). Independent readback (12393)
confirmed ten snapshots, three confirmations, controls 344 → 345 → 346
and the same Web and Worker revision. Intake and claiming had resumed
by 08:40:34 UTC. The ledgers and six unresolved exposures were unchanged.
See [receiver eligibility](../product/source-support.md#independent-client-receipts)
for the separate business requirements.

### SC176 production adoption

**December 29, 2026, UTC.** [CI 1429](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52540230407)
passed on `b95537615872820c7e8a46dcbf9b67af282ce9a5` after the import
failure in CI 1428. Keep the unclassified connection closure (10406)
and the local transaction reserve stop (10415) separate. The one
successor authorized in 10430 was consumed by preflight 10433.

After isolated rollback and transaction checks (10424), the approved
[observation validity change](../../backend/src/game_market_intel/storage/postgresql/observation_validity_upgrade.py)
ran once (10447). It aligned probe, claim and confirmation checks without
changing the 600 s validity, 10 s lead or 24 s source reserve. Independent
verification (10458) confirmed `r6rp0206` → `r6ov0207`, controls
342 → 343 → 344, ten snapshots and three confirmations. The same Web
and Worker revision resumed before intake reopened. Final readback at
15:22:18 UTC found no active jobs or ordinary holds. Readiness returned
204 at 15:22:33 UTC. Ledgers and six unresolved exposures were unchanged.
SC175 preparation remained empty and disabled. The separate position-zero
check and unattended IGDB production acceptance remain outstanding.

### SC175 production adoption

**December 29, 2026, UTC.** [CI 1421](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52475945846)
passed on `1d256abf7a15404c849a2068fa9e38af4bddbcc4` after the import
failure in CI 1420. Isolated lifecycle and rollback checks (9992) and
the three-role preflight (9988) preceded the single installation (9925).
Production execution 9996 and independent readback 10000 confirmed
`r6sf0205` → `r6rp0206` and controls 340 → 341 → 342. The same application
revision and Worker restarted with intake closed. By 08:33:21 UTC intake
had resumed. Ten observations included three independent confirmations.

The [preparation functions](../../backend/src/game_market_intel/storage/postgresql/review_preparation_upgrade.py)
remain disabled with no business rows. No live preflight, custody, ballot
or new window was enabled. The three ledgers and six unresolved exposures
(USD 1.530456) were unchanged. The installation authority is spent.

### SC174 production adoption

**December 28, 2026, UTC.** [CI 1404](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52278973393)
passed on `a4f6cd0e416b4448130a2fc7900c8fa0bcd8cc0d`. After the
[interrupted installation](#sc174-interrupted-installation), the single
successor (8897) verified the spent claim, restored intake and unchanged
usage. Isolated checks 8918 and 8939 covered the lifecycle and controller.
Production preflight 8922 checked the three roles before maintenance.

At 11:19:12 UTC the migration recorded the [standing extension](../product/source-support.md#standing-renewal)
on the original chain. Production checks 8940 and 8958 verified
`r6pa0204` → `r6sf0205`, controls 338 → 339 → 340 and the same application
commit on a new Render deployment. The Worker started with intake closed.
By 11:26:37 UTC intake and claims had resumed. Ten observations included
three independent confirmations of the same extension. The last eligible
instant remains subject to earlier limits. The outer cutoff moved from
2026-12-30 to 2027-01-13 at 01:51 UTC. No round started, usage and all
three ledgers were unchanged, and the six assessed risks remain open.
Both installation attempts are spent.

### SC173 production adoption

**December 28, 2026, UTC.** [CI 1401](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52243084103)
passed on `e1d1c3aa2fba0202c5af9ff6e6143b8bf47a0dff` after the fixture
import failure in [CI 1400](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52241498344).
The Operator connection failed before maintenance (8755). Independent
readback 8767 confirmed no write or upgrade claim. Its cause remains
unknown. Under decisions 8451–8452 and 8769–8770, the sole successor
8775 advanced `r6pn0203` to `r6pa0204` and moved the sixth hold to equal
assessed risk in one transaction. The account and site each released
one execution slot. All six external liabilities remain unresolved.

Readback 8790 verified ten snapshots, the account, site and original
UTC day, unchanged spending power and controls 334 → 335 → 336. The
same build resumed with the application and durable Worker running.
Final verification completed at 08:53 UTC. Review intake remains closed.
Do not repeat the migration or transfer.

### SC174 interrupted installation

**December 28, 2026, UTC.** [CI 1403](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52271408209)
passed on `01b9688106c50eab2ff736708791324623abb354`. Render remained
live. After intake closed at revision 337, the Owner connection failed
before the drain callback (8889). The driver reported a closed connection
without a usable cause. No upgrade ticket was issued. Independent readback
8894 verified SC173 and no work in flight. Recovery 8896 restored intake
once. Two fresh Owner reads and one Operator read confirmed revision 338,
the old catalog and unchanged accounts by 10:36:52 UTC. Keep the original
claim and all six assessed risks. The later expiry had not taken effect.

### SC172 production adoption

**December 28, 2026, UTC.** [CI 1395](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52183059414)
passed on `38616acb8b11dbab16de49cd0121bce314097e16`. Isolated PostgreSQL
checks 8210 and 8230 covered both accounting days, including atomic
rollback on a one-unit post-transfer discrepancy (`B1724`). Production
upgrade and independent readback 8266 and 8270 verified `r6pb0202` →
`r6pn0203`, controls 332 → 333 → 334 and isolation of only the SC171
active count. Five internal holds moved to equal assessed risk in one
transaction. Original operations, accounting days, audit and available
capacity were preserved. External charges remain unresolved.

After [withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
8310–8312 confirmed an empty receipt relay and no active work. Check 8313
verified removal of temporary configuration and recovery on the same build
at 01:29 UTC with the study adapter closed and the Worker running.
Do not repeat the migration, disposition or execution.

### SC171 production adoption

**December 27, 2026, UTC.** [CI 1393](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52144191443)
passed on `5f660651395ec5c971611dafaaa24832542b5481`. Attempts 7788
and 7851 stopped before upgrade SQL on different connections. Neither
cause was determined. Independent checks 7795, 7798, 7801, 7853, 7857
and 7859 confirmed the prior catalog and restoration through queue 330.
After three-role checks 7940–7942 and the unused preview transfer 7943,
the sole successor under 7860 upgraded `r6pi0201` to `r6pb0202` at
18:14:16 UTC. Checks 7945–7947 verified the catalog, controls
330 → 331 → 332, protected history, service and Worker. Only SC170 was
newly isolated from active counts. No reservation was released.
After [panel withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
7972–7974 confirmed closure, removal of temporary configuration,
same-build recovery with the adapter closed and readiness HTTP 204 at
18:56:27 UTC. Do not repeat this migration.

### SC170 production adoption

**December 27, 2026, UTC.** CI 1387 passed on `a8521c385a011139ee997790481b28e1c021f449`.
After isolated checks 7586–7587, suspension and drain, 7605 upgraded
`r6pr0200` to `r6pi0201` once. An extra empty argument blocked verifier
7606. Run 7607 verified the same receipts, catalog, controls 324 → 325 → 326,
protected history and balances independently. Only the SC169 active count
was newly isolated. No reservation was released. Check 7610 confirmed
restoration of the service and durable Worker on the same build.
After [panel withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
7630–7633 confirmed removal of temporary settings, closed study execution,
no active tasks and HTTP 204 readiness. Do not repeat the migration.

### SC169 production adoption

All required checks in CI 1384 passed on `3d56a629400638bcdc9f33c67ad39af53e45f690`.
In isolation, 7401 disconnected the client just after commit and before
the first claim. The Worker executed and settled two simulated reviews
without further client requests. Production checks 7413–7415 verified
the upgrade from `r6pe0199` to `r6pr0200`, independent readback and
service recovery. After [panel withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
7435–7438 confirmed ordinary service restored on the same revision,
no active study tasks and all three unresolved blind-review reservations
intact. Simulated settlements provide no evidence of production charges.

### SC168 production adoption

**December 27, 2026, UTC.** [CI 1381](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52047616305)
passed on `22d68f224a692b36efe0ea42612c95ffe958148b`. After isolation 7268,
suspension and drain, 7297 upgraded `r6pc0198` to `r6pe0199` once.
Independent readback 7298 verified the catalog, controls 320–322 and
both historical holds. Only the R6 active count was newly isolated.
After [withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
7316 verified removal of temporary bindings and a ready service with
its durable Worker on the same commit. Keep earlier tasks closed.

### SC167 production adoption

**December 26, 2026, UTC.** [CI 1374](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51999051808)
passed on `e08a1f407439fa6e02a3cfdcd175d2ac0e310a64`. Isolation 6871 covered
the migration, rollback and lifecycle. After suspension and drain, 6897
upgraded `r6rp0197` to `r6pc0198` once. Readback 6898 verified the
catalog and retained history. The maintenance controls advanced from
318 through 319 to 320. After [R6 withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
6926–6927 confirmed closed study execution, the restored service and
durable Worker, readiness and the two unresolved holds. Do not repeat
the migration or reactivate an earlier task.

### SC166 production adoption

**December 26, 2026, UTC.** [CI 1371](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51974515713)
passed on `cf90cdae72b5a91eae7fef86bdb01982d225c771`. Isolated run 6690
verified migration, rollback and service lifecycle. Maintenance 6712 and
independent readback 6716 confirmed `r6ct0196` → `r6rp0197`, controls
316 → 317 → 318, catalog, grants and unchanged history. An extra deployment
of the same revision with empty temporary settings left execution closed.
Checks 6733–6735 after [withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream)
verified the restored settings, closed study adapter, service, durable
Worker and readiness. No repeat migration or reactivation.

### SC165 production adoption

**December 26, 2026, UTC.** [CI 1370](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51959124638)
passed on `abe4a93833f017d33debcb2cd66533af9ccc64be`. Isolation 6536
covered upgrade, rollback and service lifecycle. After drain, suspension
and zero peers, maintenance 6605 upgraded `r6op0195` to `r6ct0196` once.
Readback 6606 verified the catalog, controls 314 → 315 → 316, preserved
history and balances, restored service and durable Worker. After
[R5 withdrawal](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
6652–6653 confirmed no new work or charges, temporary settings removed,
the study adapter closed, three principals checked and readiness restored.
Do not repeat the migration or reuse that window.

### SC164 production adoption

**December 26, 2026, UTC.** [CI 1369](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51943640710)
passed on `f7340caa0968038d52370f023d217f685b4b797f`. Isolated run
6396 covered upgrade, rollback, roles and service lifecycle. After drain
and suspension, maintenance 6435 confirmed zero peers and upgraded
`r6cp0194` to `r6op0195` once. Independent readback 6439 verified the
catalog, protected history, balances and queue transitions 312 → 313 → 314.
After [R4 closed](../../PROJECT_HANDOFF.md#acceptance-by-workstream),
check 6465 verified the same release with the temporary study settings
removed, three principals checked, the study adapter closed and the
durable Worker running. Do not repeat maintenance.

### SC163 production adoption

**December 26, 2026, UTC.** [CI 1365](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51922819742)
passed on `843cf43ae0aa2dee4e56fe5b71aed310adf5be33`. Isolated run
6249 verified lifecycle and rollback. After drain and suspension, 6261
confirmed zero peers and upgraded `r6ip0193` to `r6cp0194` once.
The controller lost confirmation of service recovery. Independent
observations verified that the same release was live. The cause of
the lost confirmation remains unknown. Recovery 6264 restored the
queue and cost settings. Independent checks verified the catalog,
protected history, balances and queue revisions 310 → 311 → 312.
Check 6270 resolved a line-ending mismatch in 6265 against the same
hash-verified evidence. After [R3 closed](../../PROJECT_HANDOFF.md#current-work),
the same release returned to its ordinary configuration. All three
principals and Worker startup were verified, the study adapter was
closed and readiness returned 204.

### SC162 production adoption

**December 26, 2026, UTC.** [CI 1363](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51902492570)
passed on `d0e8d9601db42c88a2892912a7f15e9edce8d8f9` after failed run
1362. Isolated verification 6094 covered upgrade, rollback and startup.
Maintenance 6102 upgraded `r6fs0192` to `r6ip0193` once. Independent
readback 6103 verified the catalog, queue transitions 308 → 309 → 310
and all three balances. The old unresolved contact no longer counts
as active work. Its financial reservation and audit trail remain intact.
After the [R2 attempt](../../PROJECT_HANDOFF.md#current-work), the same
release resumed ordinary operation with all three principals checked,
the study adapter closed and the product queue running.
[CI 1364](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51913887282)
passed on `657dcb65611d72070664a2910dd6bdfcb244668f`. The diagnostic
update went live on SC162 with the study adapter closed, three principals
verified and the ordinary queue started.

### SC161 production adoption

**December 25, 2026, UTC.** [CI 1361](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51847332496)
passed on `6374b05f5038dce93e6c7986966679255444bab6`. Runs 1359 and 1360
remain failed. Isolation 5743 verified lifecycle and rollback. Maintenance
5747 drained the queue, verified suspension and zero peers, upgraded
`r6th0191` to `r6fs0192` once and restored the service and durable Worker.
Independent readback 5748 verified the catalog, protected records,
existing charges and queue control through 306 → 307 → 308.
On December 26 UTC the temporary study configuration was removed after
withdrawal. The same release returned to ordinary operation with the
study adapter closed. See [current work](../../PROJECT_HANDOFF.md#current-work)
for the separate blind contact and its unresolved reservation.

### SC160 production adoption

**December 25, 2026, UTC.** [CI 1357](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51806165265)
passed for `8fd9de2028b742ec02f385c0360d01709130bbed`. Migration 5526
advanced `r6sr0190` to `r6th0191`. Independent readback 5527 confirmed
the upgrade. Service and Worker resumed. Admission and registration
were separate from the upgrade. A later scoped repair restored the
historical report bindings. The second game's common input was signed
and frozen. The eighth answer settled and failed citation validation.
The window closed. See the [current handoff](../../PROJECT_HANDOFF.md#current-work)
for the limits of the proposed continuation.

### SC159 production adoption

**December 25, 2026, UTC.** [CI 1353](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51686385093)
passed on `c1271f94333119c7aaa37a0625ec1be8e44ae6e1`. The service ran
on SC158 before maintenance. After drain, independent suspension checks
and zero peers, 5366 committed `r6or0189` to `r6sr0190` once. Postchecks
and 5370 verified the catalog, grants, ten snapshots, archived drafts
and balances. Queue control moved through 302 → 303 → 304. After the
subsequent study closed, the same release returned to the original
configuration. Three principals were checked, the study adapter closed,
durable submission and Worker started, the previous instance exited,
and the public readiness check returned 204. Reconciliation 5432 verified
the standing renewal and prior use. No new standing round was activated.

Later that day CI 1354 passed on `239e07c02f7151e5af73b77dcd737f3900d7ec65`.
Render reported the three principal checks, a closed study adapter,
durable submission and Worker startup, then Live at 13:59 UTC on SC159.
This deployment included the review countdown change. It did not exercise
a new custodian intake.

### SC158 production adoption

**December 24, 2026, UTC.** [CI 1352](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51665423714)
passed on `053bdd9f51e623b2ef5dcbb6ab21cab55bf78fc3`. The build ran on
SC157 before maintenance and SC158 after restart. After drain, two
suspension observations and a zero-peer check, 5255 committed
`r6sx0188` to `r6or0189` once. Independent checks verified the directory,
grants, standing renewal, historic drafts and unchanged balances.
Readback 5256 matched ten snapshots and 40 events, including queue
revisions 300 → 301 → 302. All three principals, durable queue and
Worker started. The study adapter returned to its closed state after
the subsequent interrupted study. Preserve the withdrawal and its
separate reconciliation. Do not replay either operation.

### SC157 production adoption

**December 24, 2026, UTC.** [CI 1350](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51648737629)
passed on `1788daa874944ed3b6fbbaf90ed9e15d07d18cfe`. The same build ran
on SC156 before maintenance and SC157 after restart. Preserve the stopped
archive comparison in 5178. The revised check verified the previous
projection and all current retry flags separately (5181–5182).

After drain, two platform observations and zero other clients, 5185
committed `r6rg0187` to `r6sx0188` and the [standing renewal](../product/source-support.md#standing-renewal)
once in one transaction. Independent reads confirmed the catalog, grants,
renewal and unchanged charges. The new deployment started with all three
principals, the durable queue and Worker. Study intake stayed closed.
Both queue and cost settings returned to their original values.
Reconciliation 5186 verified ten snapshots and 40 audit events, including
queue revisions 298 → 299 → 300. No new experiment or supplier work ran.

### SC156 production adoption

**December 24, 2026, UTC.** [CI 1349](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51610368187)
passed on `25c63f0de6c1011d5423ce67cab4416621146205`. The upgrade from
`r6dr0186` to `r6rg0187` committed once (restricted receipt 4990). The
recovery handoff lacked a valid acknowledgement. Recovery 4994 restored
only the original settings. Cross-check and independent readback in 4996
confirmed the upgrade and restoration. Do not repeat the migration.

The first game's seal carried forward (5004). The second game's target
materials were linked, signed, independently read back and sealed (5006).
Both checks of the registered comparison passed in 5009. The Operator
handoff then failed before the signing write. The driver supplied no
SQLSTATE. The cause remains unknown, including whether TLS or a lost
connection contributed. In 5012 the comparison proposal had expired
unsigned and no lease was active. Withdrawal and independent readback
(5013–5014) confirmed no work in flight, new dispatches or charges.
The single restricted in-memory check was used. The custodian review
remained unused. The same release was ready again with the original
settings, all three database roles, persistent queue and Worker.

### SC155 production adoption

**December 24, 2026, UTC.** [CI 1347](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51575558201)
failed on a test expecting a later rejection. After correcting the test,
[CI 1348](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51587806411)
passed on `f38859be3f788d01d51dde676c6875dd58691239`. Restricted receipts
4933–4934 confirm one upgrade from `r6cy0185` to `r6dr0186`. Independent
readback of 20 tickets and 40 audit rows confirmed one release of the
proven unsent reservation and its balancing entry. Earlier charges and
the unresolved lookup remained intact.

In 4943–4945 the first game's seal carried forward and the second game's
collection was approved, independently read back and sealed. In 4946 the
local reviewer ran a pre-registration check after registration. The
current ticket itself met the conflicting-link condition. In 4949 the
registered check accepted the same chain. The comparison proposal had
expired unsigned. Withdrawal and independent readback (4950–4951)
confirmed no outstanding work, new dispatches or charges in that window.
Neither restricted material review nor custodian review began. The
original service configuration was restored. The closed study adapter,
three roles, queue and Worker started on the same release, and the
outgoing process shut down.

### SC154 production adoption

**December 24, 2026, UTC.** [CI 1346](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51513753785)
passed on `8bb5974d9b597d7a361032ed4698b2f602b59100`. Restricted receipts
4811–4812 confirm the single migration from `r6cr0184` to `r6cy0185`
and an independent check of the 214-table catalog.

Receipts 4841 and 4867 cover both second-game source approvals. The
comparison checkpoint persisted despite the lost client response.
After withdrawal, receipt 4878 matched the prior primary ledger read.
The third model operation reached local dispatch registration only.
The deployed paths require committed confirmation before sending. That
confirmation was absent and withdrawal fenced the old Worker. The cause
of the interruption remains unknown. The reservation was still held at
that readback. The original service configuration was restored, the
persistent queue and Worker restarted and the previous instance stopped.

### SC153 production adoption

**December 23, 2026, UTC.** [CI 1345](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51432107478)
passed on `198b37513e0bcd85cb664fcf76ab1bcc6ac224bf`. After queue drain,
confirmed suspension and a check for other connections, the migration from
`r6or0183` to `r6cr0184` committed once. Independent readback verified
the version and preserved accounts and ledgers (restricted receipts 4691–4693).

**December 24, 2026, UTC.** The study was withdrawn before the second
game's inherited collection could be signed. The original configuration
was restored and independently checked on the same application release.
The three database roles, persistent queue and Worker started with study
intake disabled (restricted receipts 4736–4740).

### SC152 production adoption

**December 23, 2026, UTC.** [CI 1342](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51301979533)
passed on `eeff99c31fd3b1d7e73ad2aff42bbe7063b4f978`. The upgrade from
`r6sl0182` to `r6or0183` committed and was independently read back.
After the interrupted comparison was reconciled, the temporary experiment
settings were removed. The same deployment resumed with the original
configuration, three database principals, durable queue and Worker.
The study remained closed. See restricted receipts 4516–4517 and 4534–4536.

### SC151 production adoption

**December 23, 2026, UTC.** [CI 1340](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51260053273)
passed on `62a9549fbecf21ee0571aba2675b7664caece04f`. After draining the queue,
verifying suspension and independently confirming no other connections,
the migration from `r6lr0181` to `r6sl0182` committed once. Independent
readback verified the catalog, permissions, retained data and restored
controls. The first ledger comparison failed to account for two queue
revision increments. Receipt 4405 isolated that difference and confirmed
unchanged charges. The same build resumed with three principals, durable
queue and Worker. After the study stopped, the temporary settings were
removed and normal service was verified again. See restricted receipts
4401–4405 and 4411–4415.

### SC150 production adoption

**December 23, 2026, UTC.** [CI 1339](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51250653147)
passed on `2611ce69063c8da3a7ed83c253182095618653e1`. After queue drain,
verified suspension and an independent census with no other connections,
the upgrade from `r6sp0180` to `r6lr0181` committed once. Independent checks
verified the catalog, permissions, retained records and charges. The same
build resumed with all three database roles checked, persistent Worker
and queue running. The final readback confirmed the original fee switches,
queue settings and closed experiments. See restricted receipts 4366–4367.
No experiment or new supplier request was started by the migration.

### SC149 production adoption

**December 23, 2026, UTC.** Preserve CI 1337's failed test double.
[CI 1338](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51211625521)
passed on `4c60d57879f4f60e7675e60be33e39e7c733af7a`. After drain,
suspension and independent confirmation of zero other connections, one
upgrade from `r6cd0179` to `r6sp0180` committed. Independent readback
verified the catalog, privileges, retained records, charges, queue and
original controls. After a failed page read, the operator verified the
service was still suspended before resuming it once. The same build
started with all three principals checked, the persistent queue and Worker
running. After the subsequent study stopped, the same release returned
to its prior configuration with the study adapter closed. See restricted
receipts 4272–4276 and the separate SC149 lookup closure.

### SC148 production adoption

**December 22, 2026, UTC.** [CI 1335](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51173934993)
passed on `a88b5f59aee9f58d736197c859848d2a35fcc89e`. A read-only
preflight stopped on an incomplete reconciliation of prior source usage.
After checking all eight positions and scheduler changes, a fresh preflight
passed. The [upgrade](../../backend/alembic/versions/r6cd0179_client_delivery.py)
committed once from `r6sr0178` to `r6cd0179`. The same build resumed
with all three principals checked, the persistent queue and Worker
running and study execution closed. Independent readback verified the
catalog, grants, original controls, retained records and cumulative
charges. See restricted receipts 4199–4208. No supplier task ran during
this maintenance. [Client confirmation](../product/source-support.md#independent-client-receipts)
requires separate live acceptance.

### SC147 production adoption

**December 22, 2026, UTC.** [CI 1333](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51132718448)
passed on `0df547858576fab8941687f734f39c32f367bb93`. The
[upgrade](../../backend/alembic/versions/r6sr0178_scoped_review.py)
committed once from `r6ko0177` to `r6sr0178`. Independent readback verified
the catalog, grants, accounting and original controls. The same release
resumed with three checked principals, the persistent queue and Worker.
After the [separate study](evidence-grounded-strategic-research.md#english-recheck-and-scoped-review)
closed, the service returned to its original configuration with the
study adapter closed. Restricted migration receipts 4098–4099 and closure
receipts 4122–4123 distinguish deployment from study outcomes.

### SC146 production adoption

**December 22, 2026, UTC.** [CI 1331](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51075742723)
passed on `8b07ee0706b655fb226eec905cc2f3eaeb8c8acb` after correcting
the import check failure in [1330](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51051328052).
The [upgrade](../../backend/alembic/versions/r6ko0177_key_order.py)
committed once at 14:29:33 from `r6rt0176` to `r6ko0177`.
The service and persistent worker resumed on the same build. Independent
readback 3998 verified the catalog, role boundaries, prior settings and
ledger conservation. See restricted Goal-3-SC146-production-8b07ee07 and
[separate study evidence](evidence-grounded-strategic-research.md#recovering-a-paid-review-with-reordered-keys).

CI 1332 passed on [38edc5d8](https://github.com/Josh-Gamer/gamemarketlens/commit/38edc5d8bfe43f5e44688d04498d05065194d9a3).
Render deployed that build on the same schema. The fix releases the first
transaction before the second connection rechecks access. Isolation
reproduced the lock wait. The cause of the production HTTP 503 remains
unconfirmed. See the [subsequent study outcome](evidence-grounded-strategic-research.md#english-recheck-and-scoped-review).

### SC145 production adoption

**December 22, 2026, UTC.** [CI 1329](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51009491561)
passed on `dc3d03bdf617594af44a88aa187273acca09fb0f` after correcting
two fixtures from [1328](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/51005538593).
The [upgrade](../../backend/alembic/versions/r6rt0176_review_transfer.py)
committed at 08:55:00 from `r6it0175` to `r6rt0176`,
`gml-security-v145-review-transfer`. Readback 3919 verified restoration
at queue revision 276 with 151 reports, seven editions and 47 daily records.
After [withdrawal 3946](evidence-grounded-strategic-research.md#recovering-a-paid-review-with-reordered-keys)
the same build resumed with the original configuration, durable worker and
closed study adapter. The predecessor stopped at 10:24:25. See restricted
Goal-3-SC145-production-dc3d03bd and Goal-3-A2-close-3946-dc3d03bd.

### SC144 production adoption

**December 22, 2026, UTC.** [CI 1327](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50970136069)
passed on `804dd3460769e70e42929e3566b13418cf600c48`. After drain,
suspension and independent verification of zero other connections, 3819
applied the [upgrade](../../backend/alembic/versions/r6it0175_inventory_transfer.py)
from `r6rv0174` to `r6it0175`, `gml-security-v144-inventory-transfer`.
Independent readback through 3821 confirmed roles, catalogs, 151 reports,
seven editions and restored controls at queue revision 274. After the
[study interruption](evidence-grounded-strategic-research.md#continuing-after-an-invalid-language-review)
the original configuration was restored on the same build. At 06:19:40
the service was live, the worker started and the study adapter was closed.
Readback 3860 found no active study or unresolved fee. See restricted
Goal-3-SC144-production-804dd346 and Goal-3-A2-close-3859-804dd346.

### SC143 production adoption

**December 21, 2026, UTC.** [CI 1323](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50840110857)
passed on `b2d0dd6d5383f86bfa1d3ee22f4f6a4bfcf1d9a9` after the earlier
type-check failure. Attempt 3724 had no driver code. Its connection failure
remains unexplained. Independent verification found no write. After a new
preflight, drain, suspension and zero other connections, 3730 applied the
[upgrade](../../backend/alembic/versions/r6rv0174_review_revisit.py)
from `r6rr0173` to `r6rv0174`, `gml-security-v143-review-revisit`.
The service and persistent worker restarted. Independent checks through
3731 confirmed catalogs, role boundaries, 151 reports, seven editions,
prior accounting and restored controls at queue revision 272. See the
[separate study evidence](evidence-grounded-strategic-research.md#reconciling-a-withdrawn-reservation).

After the configuration fixture failure in CI 1324, [CI 1325](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50871982750)
passed on `3282b5d1f5fbc784fd8889229eeb8338aa9402e4`. On December 21 UTC
the restricted repair ran once. After withdrawal the original settings were
restored on the same build. The service was live at 19:17:05 with its worker,
and the prior instance finished shutdown at 19:19:05. No schema change.

[CI 1326](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50884884397)
passed on `8227c4c44a95e8425306d318b2189b07b230fa96`. The restricted
reconciliation on December 21 restored the original Render configuration
on that build. The service was live at 20:22:12 UTC. SC143 remained in
effect. See [the subsequent evidence checks](evidence-grounded-strategic-research.md#carrying-a-signed-inventory-forward).

### SC142 production adoption

**December 21, 2026, UTC.** [CI 1321](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50794931141)
passed on `e491ab7cb05f53290d822a1c3bce33bba05db509`. After drain, suspension
and independent confirmation of zero other connections, the [upgrade](../../backend/alembic/versions/r6rr0173_review_resume.py)
advanced `r6rc0172` to `r6rr0173`, `gml-security-v142-review-resume`.
Independent readback confirmed the catalogs, roles, 151 reports, seven
editions and the original controls at queue revision 270. After the
[interrupted review](evidence-grounded-strategic-research.md#interrupted-independent-observation)
the Worker restarted without the temporary settings and the service was
live at 14:56 UTC. See restricted Goal-3-SC142-production-e491ab7c and
Goal-3-A2-SC142-closure-e491ab7c.

### SC141 production adoption

**December 21, 2026, UTC.** [CI 1320](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50761584719)
passed on `cb5392cd0bac959a4f7be430b0b1a8857d1ca308`. After drain,
suspension and independent confirmation of zero other connections, one
[upgrade](../../backend/alembic/versions/r6rc0172_draft_recheck.py) advanced
`r6dr0171` to `r6rc0172`, `gml-security-v141-draft-recheck`. Independent
readback matched the catalogs, roles, 151 reports, seven editions, three
settlements, six entries and the two historical risks. Queue revision
268 restored the original controls. The later review closed without
endorsement or dispatch. At 10:09 UTC the Worker was ready again with
temporary study settings removed. See restricted Goal-3-SC141-production-cb5392cd
and [observation failure](evidence-grounded-strategic-research.md#interrupted-independent-observation).

### SC140 production adoption

**December 21, 2026, UTC.** [CI 1317](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50725095393)
passed for `afeb6d3dd21e59f465ebe16d4a54655413a42b0f`. The compatible build
started on SC139. After drain, suspension and independent confirmation of
zero competing connections, one [upgrade](../../backend/alembic/versions/r6dr0171_retained_draft.py)
advanced `r6ac0170` to `r6dr0171`, `gml-security-v140-retained-draft`.
Independent reads matched [both catalogs](../../backend/src/game_market_intel/storage/postgresql/draft_catalog.py),
roles, grants, 151 reports, seven editions, three paid answers and their
six entries. Both supplier uncertainties remain. The [restored service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dckar4rncjis73ce54q0)
started all three principals, durable submission and the Worker with the
study adapter closed. The 04:43:29 read confirmed the original settings
at queue revision 266 and seven withdrawn windows. See restricted receipt
Goal-3-SC140-production-afeb6d3d. No fourth operation was issued.

### SC139 production adoption

**December 20, 2026, UTC.** [CI 1312](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50671412833)
passed on `ccca9a3aca2c39b6a5dfe0b9019d235fd36141d7`. The compatible build
started on SC138. After drain, suspension and independent verification of
zero competing connections, one [upgrade](../../backend/alembic/versions/r6ac0170_acquisition_lease.py)
advanced `r6st0169` to `r6ac0170`, `gml-security-v139-acquisition-lease`.
Independent reads matched [both catalogs](../../backend/src/game_market_intel/storage/postgresql/acquisition_catalog.py),
roles, grants, protected data, 151 reports, seven editions, original claim,
ledgers and two unresolved authentication events. The [restored deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dck3er6q1p3s738sog7g)
started all three principals, durable submission and the Worker on SC139
with the study adapter closed. Independent reads confirmed the original
controls at queue revision 264 by 20:19:51 UTC. See restricted receipt
Goal-3-SC139-production-ccca9a3a.

The [subsequent study](evidence-grounded-strategic-research.md#replacement-study-on-sc139)
was withdrawn. After removal of its three temporary settings, the
[same build](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dck6d1m1egvs73dlan30)
started with the adapter closed, all three principals checked, durable
submission and the Worker running. Render reported Live at 23:37:05 UTC.
The independent 23:38 read confirmed no open study ticket, active study
job or active study source.

### SC138 production adoption

**December 20, 2026, UTC.** [CI 1311](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50660884716)
passed on `42689caa0c5b8090f1cd7a52e18999d0a2edf58d`. After the SC137
startup, verified drain, suspension and zero competing connections, one
[upgrade](../../backend/alembic/versions/r6st0169_study_transfer.py) advanced
`r6sr0168` to `r6st0169`, `gml-security-v138-study-transfer`. Independent
connections matched [both catalogs](../../backend/src/game_market_intel/storage/postgresql/transfer_catalog.py),
the empty transfer table, grants, row policies, protected data and charges.
The [restored deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dck22q6gekts739ngtk0)
started the three principals, durable queue and worker with the study adapter
closed. The original admission, claim and fee settings were confirmed at
queue revision 262 by 18:45:26. Restricted receipt Goal-3-SC138-production-42689caa
includes the independent readback, 151 reports, seven editions, the original
claim, six closed study windows and both unresolved authentication events.
No successor was activated during migration.

### SC137 production adoption

**December 20, 2026, UTC.** [CI 1303](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50622441490)
passed on `b38326bf712f25cde424a94ccd9858c0e913e69f`. The
[application](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcjse7on74is739ca1o0)
started on SC136 with studies closed. Isolated lifecycle run 2698 covered
both versions. Independent safety and compatibility reviews accepted
the access changes as the new baseline, including one overlapping
revalidation day whose previous pacing fields cannot be reconstructed.
At queue revision 259 the system drained. Two platform views confirmed
suspension. Independent reads verified zero other clients before the
[single upgrade](../../backend/alembic/versions/r6sr0168_source_review.py)
from `r6cc0167` to `r6sr0168`, `gml-security-v137-source-review`.
Fresh reads matched [both catalogs](../../backend/src/game_market_intel/storage/postgresql/reviewed_catalog.py),
role grants and two empty tables with forced row security.

The [new deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcjsm1lbedkc738ok280)
started all three principals, durable submission and the worker on SC137.
By 12:37:20 independent checks confirmed the original controls at 260,
151 reports, seven editions, both unresolved risks, prior charges and
the separate recovery reserve. Restricted receipt
`Goal-3-SC137-production-b38326bf` binds execution 2710 and verification
2711. The study adapter remained closed. No historical payment was
claimed and no study was launched.

### SC136 production adoption

**December 20, 2026, UTC.** The first SC136 plan stopped before the upgrade.
Render showed suspension while ten database connections remained. Preserve
the unclassified transaction, the refusal and restoration at revision 256.
[CI 1291](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50595235247)
passed on `141b08aaa9ddc20d49121007f348ce7daec22e81`. The
[compatible application](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcjoa2on74is7398dkog)
ran on SC135. After isolated lifecycle check 2451, reconciliation check
2452 and separate safety and compatibility reviews, the new plan drained
at 257. Two Render views confirmed suspension after the exit interval.
Fresh database reads confirmed zero other clients before the single
[upgrade](../../backend/alembic/versions/r6cc0167_cited_custody.py)
from `r6sc0166` to `r6cc0167`, `gml-security-v136-cited-custody`.
Independent reads verified [both catalogs](../../backend/src/game_market_intel/storage/postgresql/cited_catalog.py),
restricted grants, history, accounting and the unchanged SC135 allowance.

The [restarted service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcjofrivcj2c73elgqug)
checked three principals, started durable submission and its worker, and
kept the study adapter closed. Final checks through 07:50:42 confirmed
the original controls at 258, 151 reports, seven editions, both historical
unknowns, four prior draws and the separate recovery reserve. Restricted
receipt `Goal-3-SC136-production-141b08aa` binds execution 2456 and
offline verification 2457. The migration issued no study claim or call.

### SC135 production adoption

**December 19, 2026, UTC.** The first two attempts (2030 and 2056)
stopped before upgrade. Independent restoration checks 2034 and 2059
confirmed all four control events and original settings at 250 and 252.
Keep the two unidentified clients in the second refusal unresolved.
CI 1275 and 1276 and their deployments matched 9a09987c and 1eb76e8d.
Attempt 2087 lost its Operator connection before the pause SQL. Preserve
the unknown transport cause. New readback and checks 2101, 2102 and 2108
confirmed unchanged controls at 252, no target SQL and no operation in flight.
The eb281f4d release passed CI 1277 but its superseded plan never ran.

[CI 1278](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50473547257)
passed for `f905895ccc3fd51d7355679f3c9026124cb36157`. After isolated
lifecycle check 2146 and separate safety and compatibility reviews,
the [compatible application](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcj5gs6k1f9s739kbk5g)
ran on SC134. One new plan paused intake at 253, drained the queue and
confirmed suspension. Separate zero-client checks preceded the single
[upgrade](../../backend/alembic/versions/r6sc0166_study_continuation.py)
from `r6it0165` to `r6sc0166`, `gml-security-v135-study-continuation`.
The same transaction bound two additional normal profile draws from
round two. Independent reads verified one rule, both [catalog fingerprints](../../backend/src/game_market_intel/storage/postgresql/continuation_catalog.py),
grants, protected data, fees, four prior draws and the separate recovery
reserve. Neither historical provider uncertainty changed.

The [restarted release](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcj5nlq9lscs739qbatg)
served SC135 with three principals, durable queue, worker and closed
experiment adapter. Two independent reads through 10:30:18 verified
original controls at 254, 151 reports and seven editions. Retain restricted
receipt `Goal-3-SC135-production-f905895c`, execution 2155 and verification
2156. No automatic reconnect occurred in that run. No research reference,
business window or unattended dispatch was activated.

### SC134 production adoption

**December 17, 2026, UTC.** The first attempt stopped at suspension before
upgrade. Independent checks confirmed restoration at queue revision 246.
The [new plan on 2f00a91c](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50016781136)
drained at 247, confirmed suspension from two views and twice observed zero
other database connections. One commit advanced `r6pd0164` to `r6it0165`,
`gml-security-v134-provider-intake`, at 09:33:23. Two independent reads
confirmed [full and compact catalogs](../../backend/src/game_market_intel/storage/postgresql/intake_catalog.py),
grants, protected history, fees and four empty new tables.

The first restart failed. An isolated reproduction found a password
admission fall-through after successful SC134 validation. Production logs
did not identify the inner exception. The [fix](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/50023696245)
at `c6be428c83394a656ec234cd7ba1f9bff2a20d4a` passed CI 1269. The
[deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dchr7mjncjis73evf96g)
went live at 10:07:02 with three principals, queue and worker initialized
and the experiment adapter closed. A restoration-only plan returned intake,
claiming and spending to their previous settings at revision 248. Three
fresh reads through 10:09:49 confirmed controls and conservation, including
151 reports and seven editions. The deployment remained live at 10:10:03.
Preserve restricted receipts `Goal-3-SC134-interrupt-145d2ee0`,
`Goal-3-SC134-commit-2f00a91c` and `Goal-3-SC134-adoption-c6be428c`.
The empty installation neither binds an allowance nor activates a study.
The expanded lifecycle rehearsal followed this upgrade.

### SC133 production adoption

**December 16, 2026, UTC.** [CI 1249](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49742543338)
passed for `de0239c5ce1ebe3c7aace9219ab21b088764e5e5`. The
[compatible service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dch3t0gn74is73avjheg)
started on SC132. After drain at queue revision 243, suspension and
two zero-peer checks, one transaction advanced `r6pi0163` to `r6pd0164`,
`gml-security-v133-provider-disposition`. The transaction took 23.738
seconds through validation with 49 cursor calls. Commit took 0.374 seconds. Two independent
checks verified [both fingerprints](../../backend/src/game_market_intel/storage/postgresql/disposition_catalog.py),
roles, grants, policies and three empty new tables. The
[resumed service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dch44i8u01pc73fv2oag)
reported SC133, three principals, closed experiments, durable submission
and worker startup. Two reads confirmed restored intake, claiming and
spending at revision 244. The comparison preserved 151 reports, seven
editions, 210 study rows across 21 tables, ordinary history and both
settlements. See restricted receipt `Goal-3-SC133-adoption-de0239c5`.
[Internal review](../product/source-support.md#internal-review-in-production)
followed adoption under separate authority. Business activation remains closed.

### SC132 production adoption

**December 16, 2026, UTC.**
[CI 1245](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49719120692)
passed for `a152322ce2cac67f9f1767ca5881e4f0079667bb` after a catalog
translation failure in CI 1244. The [compatible service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dch1en40916s7390hatg)
started on SC131. The first read-only preflight rejected an additional
login revalidation. Independent review confirmed one existing non-admin
identity under the same policy. The corrected census reconciled all nine
requests and 63 historical UTC days before a new plan could proceed.

After drain at revision 241 and service suspension, two checks required
zero other connections. One transaction advanced `r6po0162` to `r6pi0163`,
`gml-security-v132-provider-intervals`. Precommit took 21.649 seconds and
commit 0.320 seconds. Independent reads verified [both fingerprints](../../backend/src/game_market_intel/storage/postgresql/standing_catalog.py),
restricted execution, roles, policies, ten existing provider tables and
four empty additions. The [resumed instance](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dch1r1ou01pc73fnnihg)
reported SC132, three principals, closed experiments, durable submission
and worker startup. Two checks through 05:15:31 verified original intake,
claiming and spending at revision 242. The 158-table comparison preserved
151 reports, seven editions, 21 study tables and both settlements. Only
maintenance events, queue revision and the scan time changed. Restricted
receipt `Goal-3-SC132-adoption-a152322c` includes the prior refusal.
[Standing observations](../product/source-support.md#standing-observations-and-prior-liabilities)
remain inactive. Both historical gaps retain their full exposure.

### SC131 production adoption

**December 15, 2026, UTC.** [CI 1239](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49671691116)
passed on `7bee7826282040b08968e62e374989659247a144`. The [compatible service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcgsqp5bedkc73c2g1fg)
started on SC130. After pause at revision 239, drain and suspension, one
transaction advanced `r6so0161` to `r6po0162`,
`gml-security-v131-product-observation`. Precommit took 21.061 seconds
and commit 0.335 seconds. Independent reads matched the [catalog](../../backend/src/game_market_intel/storage/postgresql/product_observation_catalog.py),
both fingerprints, privileges and forced RLS. The original eight provider
tables reconciled. Both new protected tables were empty. The restricted
[handoff](../product/source-support.md#product-observation-handoff)
conferred no new business grant.

The [resumed service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcgt462fngtc738p1f5g)
reported SC131, three principals, no hold, closed experiments, durable
submission and worker startup. Two reads through 23:53:07 confirmed original
intake, claiming and spending settings at revision 240. Checks covered 158
protected tables, 151 reports, seven editions, 21 study tables and both
settlements. All five windows remain closed. Preserve item 17 and its full
unknown exposure. Restricted receipt `Goal-3-SC131-adoption-7bee7826`
includes the rejected preflights and corrected restoration checks.

### SC130 production adoption

**December 15, 2026, UTC.** [CI 1236](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49506558864)
passed on `46dadd0b49ab17fef647a9c5a4358f7a15468add`. The [compatible service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcggk1lbedkc73ffbimg)
started on SC129 before intake, claims and spending paused at revision 237.
After drain and suspension, one transaction advanced `r6pt0160` to `r6so0161`,
`gml-security-v130-search-observation`. Precommit took 39.658 seconds,
commit 0.408 seconds. Independent reads matched both catalogs, grants,
forced RLS and eight empty protected authority tables. The 158 protected
tables, 21 study tables, three prior lookup tables, 151 reports, seven
editions and both original settlements reconciled. Item 17 remains unknown.

The [resumed service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcggr4ifngtc73eaejkg)
reported SC130, three principals, closed experiments, durable submission
and worker startup. Two reads confirmed original flags at revision 238.
After the [ordered searches](../product/source-support.md#ordinary-name-search-and-identity-ambiguity),
the [ordinary service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcghmhrncjis738ssg8g)
returned at 10:50:11 with the temporary hold removed. The held instance
exited at 10:52:10. A fresh read confirmed withdrawal and no open draws.
Restricted receipts `Goal-3-SC130-adoption-46dadd0b` and
`Goal-3-SC130-name-close-46dadd0b` distinguish migration from later use.
Reconcile populated observation and provider tables before another upgrade.

### SC129 production adoption

**December 15, 2026, 08:01 UTC.** [CI 1234](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49487340648)
passed on `b3789cc4aee9a885f6ae0331d725f9fc67e73187`. The [compatible build](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcget1p42hec738ql4jg)
started on SC128 with three principals, a durable queue, worker and closed
experiment adapter. The preceding attempt on `11dc5a98` stopped during the write
without a recorded SQLSTATE. Independent readback proved no commit and
restored controls at revision 234. [Isolated diagnosis](../contracts/contributing/environment.md#migration-timing-and-interrupted-upgrades)
reproduced transaction expiry under added latency. The first production
trigger remains unknown. A later pre-write baseline stopped on account
revalidation. The next read matched one administrative read and one successful
refresh, verified both prior histories and retained the new records.

Intake, claims and spending paused at revision 235. After drain, suspension
and zero peer connections the new plan committed `r6al0159` → `r6pt0160`,
`gml-security-v129-provider-turns`. Fifty cursor calls took 37.935 seconds
through precommit including identity, then COMMIT took 0.909 seconds. The
70-second transaction limit stayed in effect.

Fresh connections verified [both catalog fingerprints](../../backend/src/game_market_intel/storage/postgresql/provider_catalog.py),
roles, grants, ACLs, RLS and six empty protected tables. The 158 prior tables,
21 study tables and three lookup tables reconciled, including 151 reports,
seven editions, 210 study rows, the original unknown and both settlements.
The [resumed deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcgf5m4ipgvc73fdqm8g)
reported SC129, three principals, a closed adapter, durable submission and
worker startup. Render reported Live at 07:58:44. Two readbacks confirmed
the original three flags at revision 236 and the two expected audit events.
Restricted receipt `Goal-3-SC129-adoption-b3789cc4` binds diagnosis, recovery,
migration and closure. Reassess coverage before reuse with populated provider
tables. [Standing discovery](../product/source-support.md#standing-discovery-authority)
still requires independent approval and runtime evidence.

### SC128 production adoption

**December 15, 2026, 00:58 UTC.** [CI 1227](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49429447501)
passed on `44ddf287d4195a2e1456a736c1e76acff4335cd8` after a Linux type
failure in CI 1226. The [compatible service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcg8pnnlot8c73enc840)
ran on SC127. Intake, claiming and research spending paused at queue
revision 231. After drain and suspension the only upgrade committed at
00:53 UTC, advancing `r6sp0158` to `r6al0159` and
`gml-security-v128-application-lookup`.

Independent connections verified the [catalog fingerprints](../../backend/src/game_market_intel/storage/postgresql/lookup_catalog.py),
three empty forced-RLS tables, seven scoped routines, roles and ACLs.
Direct runtime table access remained denied. Quiescent checks matched 158
prior tables and 210 rows in 21 study tables, including the original unknown
and both settlements. All 151 reports and seven editions were retained.
The earlier recovery receipt covers the common procedure. Reassess its
scope for populated study and lookup data before future migrations.

The [resumed deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcg8vnon74is73dvh8rg)
reported three principals, a closed study adapter, durable submission and
worker startup. Render reported Live with the configured readiness path.
Final readback confirmed restored controls at revision 232, fee scanning
and all five studies closed. Restricted receipt `Goal-3-SC128-adoption`
records the transition. The subsequent held boot declined child admission
before enrollment. [Ordinary startup](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcg988kipgvc73er4ndg)
was restored at 01:13 UTC. No supplier call was made in that attempt.

### Controlled lookup and ordinary service restoration

**December 15, 2026, UTC.** [CI 1228](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49437561743)
passed on `d4bfe147b6ae3072e034cfbd17feab29d0145bcb`. The cleanup child
used the same explicit CA as the service. The [held deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcg9lg4s728c73c9glg0)
admitted the child. Both predecessors exited before the independent drain.
Two reviewers allowed the [single business](../product/source-support.md#controlled-igdb-lookup).
A preflight disconnect preceded SQL. Fresh reads confirmed the same conditions
within the original deadline.

After closure the temporary hold was removed. The [ordinary deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcg9q3vf3r2c73cnh5jg)
reported hold off, SC128, three principals, a closed experiment adapter,
durable submission and worker startup. It went live at 01:51:38.
The dedicated instance exited at 01:53:38. Preserve the order, 15 facts and
empty custody row in future conservation checks.

### SC127 production adoption

**December 14, 2026, 07:07 UTC.** Two obsolete test expectations failed
in CI 1208. [CI 1209](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49227247441)
passed for `7521b332dc35ff16ce17b8da181253df28b662e5`.
The [compatible instance](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcfp1du7bikc73aok61g)
ran on SC126 first. Revision 229 paused intake and claiming. The site
cost switch was disabled. After drain and suspension, a single commit
at 07:01 UTC advanced `r6cp0157` to `r6sp0158`,
`gml-security-v127-source-checkpoints`.

Independent reads verified the [full and compact fingerprints](../../backend/src/game_market_intel/storage/postgresql/source_checkpoint_catalog.py),
functions, grants, roles, ACLs and forced row security on 21 study tables.
The new projection table was empty. Direct application table access
remained denied. All 33 rows across the prior 20 study tables matched.
Across the 158 earlier tables the count rose from 30,310 to 30,312
with two control events. All 151 reports, seven editions, three ledgers,
withdrawals and historical unknowns were preserved.

The [same build](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcfp9e8m7kps73f65a80)
verified three principals and a closed study adapter. Durable submission,
worker startup, fee scanning and readiness (204) were observed. Independent
checks confirmed restored controls at revision 230. Restricted receipt
`Goal-3-SC127-adoption` records ten observations. Reassess recovery
coverage for actual study projections. The earlier historical exercise
did not recover those objects. Ordinary defaults remain five stages and Python.

### SC126 production adoption

**December 14, 2026, 02:06 UTC.** [CI 1203](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/49191397083)
passed for `d4ca3381901d225da1ef633fc9db7565fecec0ac`. The
[compatible deployment](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcfkhuqfngtc73fimaqg)
started on SC125. The [prior exercise](custody.md#sc124-historical-recovery-for-sc125)
covered the existing data classes and recovery method. It does not establish
recovery of the new study tables. Reassess before reuse.

Queue revision 227 paused admission and claiming. The site cost switch
was disabled. The first suspended check found other clients and stopped
before any upgrade ticket. A fresh read confirmed they drained. The operator
retained the original claim, reconciled completed steps and checked quiescence
again within the original window. At 02:00:44 UTC a single transaction advanced
`r6ce0156` to `r6cp0157`, `gml-security-v126-controlled-pairs`.
Independent connections verified both [catalog fingerprints](../../backend/src/game_market_intel/storage/postgresql/evaluation_catalog.py),
function definitions, ACLs, grants, roles and forced row security. All 158
prior table projections matched across the upgrade. The 20 new tables were
empty. No ordinary application role received direct access.

The [resumed instance](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcfkset6e07s73d3tbj0)
ran the same build. It checked three principals and reported a closed
study adapter, durable submission and worker startup. The fee scanner
advanced. Independent reads confirmed revision 228 restored all prior
controls and limits. Only two queue events were added. The 151 reports,
seven reading editions, account and site totals, 43 UTC day rows and
historical unknowns were preserved. No active jobs or holds remained.
Readiness returned 204 at 02:06:32 UTC. Receipt
`GML-SC126-20261214T020044Z` covers this transition only. Five stages
and Python remain the ordinary defaults.

### SC125 production adoption

**December 12, 2026, 18:31 UTC.** [CI1166](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48989990412)
passed all five jobs for `952bcf319765d063d13407bd0af0ab07a042ba14`.
The [compatible build](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcemeh8u01pc73dednag)
ran first on SC124. The [historical recovery receipt](custody.md#sc124-historical-recovery-for-sc125)
covers that predecessor and the pre-migration ledger checks. Queue revision
225 closed admission and claiming and the site cost switch was disabled.
Two retained unfinished recovery observations had expired, lost authority
and matched settled jobs and receipts. The first suspended check found 14
idle clients and stopped before DDL. They drained without termination.
Independent reads confirmed zero other clients and no pending work.

At 18:27:00 UTC a single transaction advanced `r6rr0155` to `r6ce0156`,
`gml-security-v125-coverage-editions`. Fresh connections verified the
[full and compact catalogs](../../backend/src/game_market_intel/storage/postgresql/coverage_editions_catalog.py),
function bodies, grants, roles, ACLs and forced RLS. All 158 relation
projections matched across the upgrade, including 151 reports, 58 artifacts,
seven reviewed editions, fee history and audit. The prior SC41 disposition
continues to preserve unknown usage. Do not downgrade or replay.

The [resumed service](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dcep4geq1p3s73f94g6g)
reported the same commit live, a fresh joint-trial boot, durable submission,
worker startup and HTTP 204. The fee scanner advanced. Independent reads
confirmed queue revision 226 with the prior limits, admission, claiming
and site cost switch restored. Account and site totals matched at
1,616,745,385 spent and 216,000,000 assessed USD nanos, with no active work
or holds. All 43 original UTC day rows were preserved. Readiness again
returned 204 at 18:31:58. No new study or reading window opened. Five stages
and the Python orchestrator remain the production defaults.

### Earlier adoption records

**December 11, 22:25 UTC.** [CI1155](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48883479391)
passed all five jobs for `a7bfc883`. After SC120 (`r6rd0151`), the
restored Render service reported the same commit live and readiness HTTP
204. An independent connection read admission and claiming enabled at
queue revision 216, six product slots, three model permits and zero active
risk. C's three [A Short Hike reading receipts](evidence-grounded-strategic-research.md#first-deliveries-on-the-two-saved-originals)
used a separate delivery window that has since closed. Production still
uses five stages and the Python worker.

**December 11, 16:53 UTC.** [CI1149](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48818859892)
passed all five jobs after CI1148 exposed an outdated rejection case
for the newly assigned operation 223. Render reported `b28fc9ca` live
on `dep-dce24ppksfps73886hr0`. After SC117 (`r6es0148`), readiness
returned HTTP 204. A restoration connection failed before its first
statement without SQLSTATE. The cause remains unknown. Independent
readback confirmed admission and claiming enabled at queue revision 210,
six running slots and three model permits. The [two scoped corrections](evidence-grounded-strategic-research.md#two-outstanding-language-decisions)
closed with four settlements. Production continues on five stages
and the Python worker.

**December 11, 15:24 UTC.** [CI1147](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48809284913)
passed all five jobs. Render deployment `dep-dce19ggae00c73fs55ag` reported
`7bbd16a6` live. Readiness returned HTTP 204. This release distinguishes
a player's views about different updates and preserves evidence limits
in comparisons. SC116 and the five-stage Python default remain in effect
at this observation. No new paid outcome follows from deployment alone.

**December 11, 14:09 UTC.** [CI1145](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48791465359)
passed all five jobs. After SC116 (`r6af0147`), the original Render
service resumed on `7eb39d42` and returned HTTP 204. Independent reads
matched 128 in-scope tables and queue revision 208 with admission and
claiming enabled, six running slots and three model permits. Two earlier
read-only preflight connections closed before their first statement.
Neither reported SQLSTATE. Their cause remains unknown. The
[localized recheck](evidence-grounded-strategic-research.md#localized-recheck-of-held-out-editions)
closed with eight settlements. The five-stage Python default continues.

**December 11, 12:58 UTC.** [CI1144](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48738578706)
passed all five applicable jobs. Render showed `915539e6` live on the
existing service and readiness returned 204. The release contains the
language repair logic. The closed SC115 study has no further dispatches.

**December 11, 05:56 UTC.** After [CI1143](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48720729084),
the original Render service resumed on `13d2d069` with SC115 (`r6be0146`)
and returned HTTP 204. Independent readback confirmed queue revision 206
with admission and claiming enabled, 20 unfinished requests, six running
tasks, a 30-minute queue wait and three model permits. The
[held-out comparison](evidence-grounded-strategic-research.md#held-out-first-editions)
closed after 14 settlements. The production default remains five stages
on the Python worker.

**December 10, 17:23 UTC.** After [CI1137](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48596370990),
the original Render service resumed on `a9ca0705` with SC113 (`r6qf0144`)
and returned HTTP 204. Independent reads matched all 128 protected tables.
Restored queue revision 202 enabled admission and claiming with 20
unfinished requests, six running tasks, a 30-minute queue wait and three
model permits. The [single OpenTTD review](evidence-grounded-strategic-research.md#openttd-and-the-opening-of-a-players-save-file-comment)
closed without a new edition. Production retained the five-stage Python workflow.

**December 10, 16:12 UTC.** The original Render service was live and
ready on `cb802221` after [CI1136](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/48584026388).
SC112 (`r6fc0143`) was committed December 6. Its independent comparison
matched all 128 protected tables. Restored queue revision 200 allowed
admission and claiming, 20 unfinished requests, six running tasks and
a 30-minute queue wait. The three model permits and five-stage Python
default remained in place. The [Chinese Factorio reviews](evidence-grounded-strategic-research.md#factorio-chinese-publication-after-the-two-limited-reviews)
were settled and published separately from the first editions.

**December 5, 22:04 UTC.** The original Render service was ready on
`9500a782` with SC111 (`r6fs0142`). Independent database reads matched
all 128 protected table digests before and after commit. Queue revision 198
restored admission and claiming, up to 20 unfinished tasks, six concurrent
tasks and a 30-minute queue wait. The cost policy allowed three model permits.
New reports continued on the five-stage Python worker. [CI1132](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47568892314)

The first SC111 attempt stopped before commit when the verification
connection failed at its first command. A read-only comparison lost a
connection after 90 seconds idle outside a transaction. A fresh connection
under the same role returned in 0.325 seconds. Neither failure supplied a
SQLSTATE. On the successful attempt the verifier opened its connections
during the last digest checks and used them within seven seconds. The
15-second idle-in-transaction protection remained in force. The historical
SC109 and SC110 traces lack timings that could establish a common cause.

**December 5, 19:15 UTC.** The original Render service returned HTTP 204 on
`2a0120cf` with SC110 (`r6vp0141`). Independent readback found queue
revision 194, admission and claiming enabled, a limit of 20 unfinished tasks,
six running tasks at most and a 30-minute queue wait. PostgreSQL confirmed
the migration commit. The first independent catalog check ended with SQLSTATE
25P03. A fresh connection reconciled all 128 protected tables after admission
was restored. The historical traces for SC109 and SC110 lack the timestamps
needed to measure the interval between consecutive commands on one connection.
In isolation, opening both readback connections before the write transaction
kept successor authentication outside the scanner lock. [CI1130](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47555303443)

**December 5, 15:40 UTC.** The original service returned HTTP 204 on
`b825d2f9` after SC109 (`r6re0140`). Independent readback confirmed queue
revision 192, admission and claiming enabled, 20 unfinished tasks, six
executing tasks, a 30-minute queue wait and three model permits. All 128
retained digests matched before commit. The first postcommit check stopped
with SQLSTATE 25P03. A separate connection verified the catalog and all 128
tables after service restoration. Four digests reflected admission, audit,
cost control and scanner activity, and all four changes reconciled. New
reports use the five-stage Python worker. [Two-game results](evidence-grounded-strategic-research.md#two-game-successor-first-editions) · [CI1128](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47534330709)

**December 4, 10:26 UTC.** The service returned HTTP 204 on
`d9f9b911` after SC108 (`r6sf0139`). Independent readback matched all 128
retained table digests. Queue revision 190 restored admission and claiming
with limits of 20 unfinished tasks, six executing tasks and a 30-minute wait.
The cost policy allowed three active permits. New reports still use the
five-stage Python worker. The [OpenTTD review](evidence-grounded-strategic-research.md#fresh-trilingual-editions-from-three-saved-reports)
records the single Traditional Chinese decision and settlement. [CI1126](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47312223803)

**December 3, 23:35 UTC.** The original Render service returned HTTP 204 on
`7090b0d8` after SC105 (`r6rf0136`). Independent readback at revision 184
confirmed the original queue admission and claiming settings and three model
permits. All 128 retained table digests matched before commit. A scan schedule
advance had stopped the first attempt before commit. On the committed attempt
the first independent read timed out with SQLSTATE 25P03. A separate connection
verified the catalog, counts and 127 identical digests. On the remaining table
only the enabled fee scanner's next scan time had changed. The
[quality record](evidence-grounded-strategic-research.md#targeted-checks-of-media-attribution-and-the-airport-anecdote)
covers the four subsequent settlements and deliveries. New reports use five stages.

**December 3, 21:18 UTC.** The original service previously returned HTTP 204 on
`8bb5f2c8` after SC104 (`r6rd0135`). Independent readback at queue revision
180 confirmed admission and claiming enabled, at most 20 unfinished tasks, six
executing tasks, a 30-minute wait and three model permits. The precommit check
matched all 128 retained tables. The independent read matched 127 digests.
Only the next scan time in the enabled fee scanner changed. The original
difference remains recorded. The [quality record](evidence-grounded-strategic-research.md#targeted-checks-of-media-attribution-and-the-airport-anecdote)
covers the eight time-limited reading and PDF deliveries.

**December 3 UTC.** SC103 (`r6sf0134`) admitted four scoped language reviews.
An independent connection matched all 128 retained table counts and digests.
Queue revision 178 restored admission, claiming and six concurrent product tasks.
The active fee limit was three and the original service returned 204 on
`0e428667`. The first four previews on that revision stopped before reservation or dispatch.
[CI1106](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47135089880)
and the [quality record](evidence-grounded-strategic-research.md#targeted-checks-of-media-attribution-and-the-airport-anecdote)
document delivery and the separate review outcome.

**December 3.** SC102 (`r6vr0133`) enabled the bounded follow-up on
three previously excluded translations. The independent database check matched all
128 retained tables. Queue revision 176 restored admission, claiming and six
concurrent product tasks. The original service returned 204 on `4204bf87`.
The earlier pre-commit retention check stopped the first attempt. The
[quality record](evidence-grounded-strategic-research.md#three-game-first-pass-comparison)
contains the four settled calls and their reading outcomes. [CI1102](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47087016918)

**December 3.** SC101 (`r6vq0132`) enabled a bounded review of three saved Steam
comments for one owner. The migration and its independent readback matched all
128 retained table counts and digests. Queue revision 172 restored admission,
claiming and six concurrent tasks. The original service resumed on `4b2e39ef`
and returned 204. The earlier attempt stopped before commit at its retention
check. The specific discrepancy in that attempt remains unknown. [CI1097](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47050395324)

**December 3, 05:10 UTC.** SC100 (`r6pf0131`) recorded an audit receipt for one
fixed PDF delivery. Independent checks matched the completed download to the
finalized receipt. Queue revision 168 restored admission and claiming with six
concurrent product tasks, three model permits and fee policy 39. The service
resumed on `c9bfeb99` and returned HTTP 204. New reports use the five-stage
Python worker. [CI1093](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47036907608)

**December 3, 03:42 UTC.** The SC99 (`r6rd0130`) catalog and ledger checks
passed independently. Queue revision 166 restored admission and claiming. It allows
six concurrent product tasks and three model permits under fee policy 39. The
original service resumed on `18aa60b0` and returned HTTP 204. Its initial 502 during startup
cleared. Ordinary reports use the five-stage Python worker.
[CI1091](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47023873171)

**December 3, 01:38 UTC.** SC98 (`r6sv0129`) passed independent database
verification. Queue revision 164 restored admission and claiming, with six
concurrent product tasks, three model permits, policy 39 and automatic
terminal fee reconciliation. Readiness returned 204 after a same-commit
deployment of `6ad068a0`. The earlier 502 after resume and restart remains
unexplained. Ordinary reports use the five-stage Python worker.
[CI1090](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/47003760940)

**November 30, 01:48 UTC.** Independent database verification of SC97
(`r6cg0128`) included the three existing Hollow Knight editions. The service
resumed on `c060b683` after [CI1084](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46334280517).
Readiness returned HTTP 204. Queue revision 162 restored admission and claiming
with six executing tasks, three model permits, policy 39 and automatic fee
reconciliation. Ordinary reports use the five-stage Python worker.

**November 29, 16:15 UTC.** SC96 (`r6re0127`) was adopted.
The original service resumed on `b38efece` after
[CI1082](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46280031514).
The independent database read and service restoration confirmed queue
revision 160, six executing tasks, three model permits and policy 39.
C's [three reviewed readings](evidence-grounded-strategic-research.md#three-language-hollow-knight-trial)
reopened through the library and matched all three downloaded PDFs on November
30. Ordinary new reports use the five-stage Python worker.

**Earlier on November 29, at 13:00 UTC,** SC95 (`r6tr0126`) passed independent catalog and
conservation checks on 127 tables. The service resumed on `761bf170` as
`dep-dc621961egvs73dnfcm0` after [CI1080](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46262406628).
Readiness returned HTTP 204. Queue revision 158 restored acceptance and
claiming under policy 39. The [Hollow Knight follow-up](evidence-grounded-strategic-research.md#three-language-hollow-knight-trial)
records the closed study and its settlement. Ordinary reports use the five-stage
Python worker.

**Earlier on November 29, at 10:41 UTC,** the original service resumed on `0dfe209a` as
`dep-dc60084ipgvc73bbdohg` after [CI1078](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46250730356).
SC94 (`r6sf0125`) passed the independent migration check. Readiness returned
HTTP 204. Queue revision 156 restored acceptance and claiming, with six
concurrent tasks and three model permits. Policy 39 and automatic fee
reconciliation were verified. The [Hollow Knight study](evidence-grounded-strategic-research.md#three-language-hollow-knight-trial)
records the language-specific review outcomes.

**November 29, 05:34 UTC.** The original service resumed on `604aff31` as
`dep-dc5rhat6e07s73brrskg` after [CI1070](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46227102430).
SC90 (`r6lf0121`) passed independent catalog and conservation checks covering
127 tables. Readiness returned HTTP 204. Queue revision 148 restored acceptance
and claiming under policy 39. Ordinary reports continue to use five stages.

**November 28, 20:14 UTC.** The original service resumed on `cae55fe4` as
`dep-dc5iun56e07s73auuma0` after [CI1065](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46180432650).
SC88 (`r6fg0119`) passed independent catalog verification and comparison of
127 readable tables. Readiness returned HTTP 204. Queue revision 144 restored
admission and claiming. Policy 39 and automatic fee reconciliation were
verified. The [Factorio trial](evidence-grounded-strategic-research.md#three-language-factorio-trial)
closed with eleven settled calls and zero residual reservation. Production
research continues to use five stages.

**November 28, 18:34 UTC.** The original service resumed on `b397a582` as
`dep-dc5hrpe1egvs73c0j12g` after [CI1063](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46174369017).
SC87 (`r6cg0118`) passed its independent catalog and 127 readable table checks.
Readiness returned HTTP 204. Queue revision 142 restored admission and claiming.
Policy 39 and automatic fee reconciliation were verified. The four-operation
[OpenTTD study](evidence-grounded-strategic-research.md#offline-openttd-editorial-replay)
closed with no remaining reservation. Ordinary research retains five stages.

**November 28, 08:29 UTC.** SC83 (`r6sq0114`) was adopted after [CI1056](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46123754325) passed for `02557ea2`. The original Render service resumed as `dep-dc58va97lnhs73b3sg7g`. Readiness returned HTTP 204. The independent catalog read matched. Migration conservation covered 127 readable predecessor tables. Queue revision 132 restored admission and claiming. Policy 39 and automatic fee follow-up were confirmed after restoration. The [Stardew Valley pilot](evidence-grounded-strategic-research.md#one-saved-report-from-a-second-game) closed with all seven calls settled.

**November 28, 07:02 UTC.** SC82 (`r6pr0113`) was adopted. The original service
resumed on `315eeaa8` as `dep-dc57md49v7es739go8rg` after
[CI1054](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46117410069).
Readiness returned HTTP 204. Queue revision 130 restored the original admission
and claiming settings. Policy 39 and automatic fee follow-up remained enabled.
All 127 readable table digests matched inside the migration. The independent
catalog check passed, but the first post-commit table check failed. A separate
comparison matched 126 tables,
including the ledgers and configuration audit. The sole changing field was
the automatic fee scanner's next scheduled time. Its prior value was retained
only as a digest. The [two-call C study](evidence-grounded-strategic-research.md#hosted-trilingual-revision-after-review)
used the new accounting operations. Production research retains five stages.

**November 27, 22:24 UTC.** SC81 (`r6er0112`) was adopted. After
[CI1051](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46073603317)
passed for `16d49f92`, the original Render service deployed that commit and
resumed after migration as `dep-dc504me1egvs73a35jn0`. Readiness returned
HTTP 204. Independent reads matched the catalog and the contents of all
127 readable predecessor tables. Existing permissions excluded 30 tables.
Queue revision 128 restored admission and claiming, with six product tasks,
three model executions, 20 unfinished requests and a 30-minute initial wait.
The fee controls and balances matched the preflight, with zero active or held
risk. Policy revision 39 and automatic fee reconciliation for closed reports
were both enabled after restoration.

**November 27, 02:07 UTC.** The original service adopted SC80 (`r6cf0111`). All newly
admitted reports use policy revision 39. When a report waits for Tavily usage,
it checks at minutes 0, 15, 25 and 40 while its original deadlines allow.
Closed reports have a separate automatic fee follow-up. The [late usage
record](report-content-and-source-capabilities.md#late-tavily-usage-and-terminal-source-reservations)
covers both checks. [CI1049](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/45923282122)
passed for `8855721e`. The original service resumed on this commit as
`dep-dc4e8jl6e07s73evtuig` and readiness returned HTTP 204. Independent
reads matched the contents of 123 readable predecessor tables. Queue revision
126 restored admission and claiming with six product tasks and three model
executions allowed concurrently. The initial queue wait remains 30 minutes.

**November 26, 09:48 UTC.** The original service adopted SC78 (`r6ob0109`). [CI1046](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/45790885023)
passed for `fd154feb`. After migration the original Render service resumed on
that commit as `dep-dc3vvcuq1p3s73cgo1g0` and readiness returned HTTP 204.
Independent database reads matched 123 table digests. Existing row permissions
excluded 30 other tables. Queue revision 124 restored admission and claiming,
with six product tasks and three model executions allowed concurrently. Shared
fee balances and limits matched the preflight, with no active executions. C
reopened its existing Stardew Valley report. The [contention investigation](evidence-grounded-strategic-research.md#comparing-reviewed-events-in-saved-reports)
records the scope of the isolated lock and fee checks.

**November 25, 21:19 UTC.** SC77 (`r6fp0108`) and continuing library price
updates are active. An independent read confirmed the policy enabled, with one
of three rolling 24-hour places already used by the earlier chart and no pending
updates. An eligible owner can use one place for either a chart or a summary.
The [price update record](evidence-grounded-strategic-research.md#requesting-a-fresh-library-price-observation)
gives the source scope, retention and reader checks.

[CI1044](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/45664322985)
passed for `797cf56d`. After migration the same commit resumed on Render as
`dep-dc3kvgl6e07s73cpem2g` and readiness returned HTTP 204. The migration
check matched digests for 121 readable predecessor tables containing 18,733
rows. Row permissions excluded 30 other tables from that check. Queue revision
122 restored admission and claiming. The shared fee ledger matched the
preflight balances and had zero active executions.

**November 25, 15:23 UTC.** On SC76, CI1042 passed for `9e36ec69` and Render
automatically deployed it as `dep-dc3cf78jo6nc73eiju0g`. Readiness returned
HTTP 204. C used the single-report Stardew Valley chart allowance once. The
saved snapshot expires by December 2 at 15:19 UTC, subject to earlier source
expiry or deletion of the original. The [hosted readback](evidence-grounded-strategic-research.md#requesting-a-fresh-library-price-observation)
records the new version and the budget checks.

**November 25, 10:34 UTC.** SC76 (`r6qf0107`) became active. CI1040 passed for
`b9cccf24` and Render automatically deployed it as `dep-dc3b6fu0tbcc73d3kqpg`.
The maintenance transaction installed the SC75 price-refresh schema and SC76.
An independent connection verified the full catalog, the earlier closed study
records and unchanged digests for 118 readable predecessor tables. Row
permissions excluded 30 tables from that digest check. Resumed deployment
`dep-dc3bd3gu01pc73e5jkk0` returned HTTP 204. Queue revision 120 restored
acceptance and claiming with the original limits. The price pilot had no
allowance or result at adoption. The [targeted quality follow-up](evidence-grounded-strategic-research.md#hosted-targeted-content-review)
subsequently closed with five settled charges. Shared spending was USD
1.038392005, held risk USD 0.072, assessed spending USD 0.080 and active
executions zero. Production continues to use five stages.

**November 25, 07:41 UTC.** SC74 (`r6qp0105`) was adopted. CI1037 passed for
`efd9da41`. Automatic deployment `dep-dc38ol8ae00c738hd730` went live
before maintenance. The resumed service `dep-dc38s3gu01pc73due670` returned
HTTP 204. An independent connection verified the full catalog and unchanged
digests for 117 readable predecessor tables. Row permissions excluded 30.
The 17 earlier settled study records also matched before and after migration.
Queue revision 118 restored acceptance and claiming with the original limits.
The [paired report trial](evidence-grounded-strategic-research.md#paired-full-report-trial)
is closed. After settlement, shared spending was USD 1.031385755, existing held
risk was USD 0.072, conservative spending was USD 0.080 and active executions
were zero.

**November 25, 05:19 UTC.** SC73 (`r6qr0104`) was adopted. CI1035 passed for
`903da88d`. Render restored the original service as `dep-dc36qdgm7kps73dc9u90`
and readiness returned HTTP 204. A separate connection verified the catalog
and unchanged digests for 116 readable tables. Row permissions excluded 30.
Queue revision 116 restored acceptance and claiming with the original limits.
The one-time [reviewer study](evidence-grounded-strategic-research.md#fixed-reviewer-study-and-accounting)
is closed. Shared spending after settlement was USD 1.019581730, previously
held risk was USD 0.072, conservative spending was USD 0.080 and active
executions were zero.

**November 25, 00:55 UTC.** SC72 (`r6md0103`) was adopted. A separate connection
verified the full catalog and unchanged digests for the 116 tables readable
before migration. Row-level permissions excluded 29 others. The initial
resume failed during password database admission. After CI1031 passed, Render
automatically deployed `1757f9be` as `dep-dc3328m8bjmc73bbg640`. The service
went live at 00:53 UTC and public readiness returned HTTP 204. Queue revision
114 restored acceptance and claiming. The independent operator read matched
all prior control values, including capacity for 20 unfinished jobs, six in
progress, a 30-minute wait and three model permits. Active executions were
zero. Recorded spending was USD 1.015230430, held risk USD 0.072 and conservative
spending USD 0.080, matching preflight. Independent confirmation took 33 minutes
36 seconds from the start of the 30-minute window. The [library acceptance](evidence-grounded-strategic-research.md#linked-difference-versions)
covers the two new operations.

**November 24, 18:40 UTC.** Render resumed the original service on
`17d2c3b2` as `dep-dc2tis17lnhs73femh20` and readiness returned HTTP 204.
CI1023 passed after two tests were updated to include SC71 in the existing
news and official-web capability profiles. The SC69 → SC70 → SC71 migration
committed in one transaction. A separate connection verified SC71
(`r6of0102`), the full catalog, matching digests for 115 previously readable
tables, and an empty request-site journal. Row permissions excluded 29 other
tables from the digest comparison. A separate read verified continuing
policy revision 38 for all admitted accounts. For Steam app 413150 it may
check robots once and read the exact licensed HTTPS page once when necessary
to verify the saved game's HTTP website declaration. Queue revision 112
restored acceptance and claiming. Capacity was 20 unfinished jobs, with up
to six progressing at once and a 30-minute maximum wait. Three model permits were available. At
restoration the operator read showed zero active executions and the same
spending (USD 0.997768955), held risk (USD 0.072) and conservative spending
(USD 0.064) as preflight. The [source capability matrix](report-content-and-source-capabilities.md#capability-to-report-matrix)
records the separate hosted acceptance.

**November 24, 15:40 UTC.** SC69 (`r6rr0100`) was active on the original
service. CI1019 passed on `a6aedf49` after the large-input regression test
was corrected to distinguish a settled, truncated event review from unknown
usage. A separate read-only connection verified both catalog fingerprints,
the retained data in all 114 previously readable tables, the new column's
initial value on existing executions and the empty temporary-input table.
Row permissions excluded 29 other tables from the data comparison.
Render resumed as `dep-dc2qsvuc6qcc73fqhhig` and readiness returned HTTP
204. Queue revision 110 restored acceptance and claiming for 20 unfinished
tasks, six progressing at once and a maximum wait of 1,800 seconds. Cost
execution was enabled with three concurrent permits and zero active executions.
The independent operator read matched preflight spending (USD 0.997768955),
held risk (USD 0.072) and assessed spending (USD 0.064). C reopened the saved
OpenTTD report in English from the production library. Its executive summary
and reviewed events loaded and the original PDF download became available.
The [worker restart and language recovery checks](automatic-model-recovery.md#sc69-report-recovery-and-selected-language-in-isolation)
used simulated calls in isolation.

**November 24, 06:21 UTC.** The existing Render service enabled
`GMI_BFF_DEVICE_LOGIN_ENABLED=true` on the existing `6627b6a1` build.
Deployment `dep-dc2ipavlk1mc73a4817g` went live and `/health/ready` returned
204. The signed-out production login page then offered the seven-day choice,
initially unchecked. Before this setting was present, the same page offered
only ordinary sign-in even though SC68 was installed. See the [session acceptance
record](session-idle60-recovery.md#november-24-isolated-seven-day-login-checks).

**November 24, 06:09 UTC.** CI1012 passed on commit `6627b6a1`. The original Render
service resumed as `dep-dc2ihujrjlhs73criofg` and readiness returned HTTP 204.
A separate database connection verified SC68 (`r6hs0099`) after the atomic
SC66 → SC67 → SC68 migration. It verified the full catalog and the digests of
114 readable tables. Row permissions excluded 29 tables. Queue revision 108
restored acceptance and claiming for 20 unfinished tasks, six progressing
at once, with a maximum wait of 1,800 seconds. Cost execution was enabled.
The first window lost its connection while fetching the SC67 catalog in one
response. An independent read verified rollback to SC66 and restoration of
revision 106. The successful retry fetched the catalog in bounded segments and
verified the complete byte length and hash before comparing the same catalog
fingerprint. See [device sessions](session-idle60-recovery.md#november-24-isolated-seven-day-login-checks)
and the [Hollow Knight accounting record](automatic-model-recovery.md#exhausted-checks-and-seven-day-accounting-follow-up).

**November 23, 16:37 UTC.** After CI1008 passed on `88a78b25`, the original
Render service resumed on that commit as `dep-dc26ld3m8hqs73b93lsg`. Public
readiness returned HTTP 204 with `no-store`. A separate connection verified SC66
(`r6ei0097`) and matching row digests for all 114 tables readable by the
migration role. Row-level permissions excluded 29 tables from this comparison.
Queue revision 104 restored acceptance and claiming. The readback showed room
for 20 unfinished jobs, six progressing jobs, three model permits and a
30-minute wait. Recorded spend (USD 0.997768955), outstanding risk (USD 0.080)
and conservative budget consumption (USD 0.056) matched the preflight.
The [source capability record](report-content-and-source-capabilities.md)
covers the saved Hollow Knight report and the isolated execution checks.

**November 23, 09:24 UTC.** CI1005 passed on `e252d006`. Render reported
`dep-dc20blbtqb8s73b2fo1g` live and readiness returned HTTP 204. The saved
OpenTTD original exported on the existing SC65 configuration.

**November 23, earlier.** CI1004 passed on `08abfa5a`. The original service resumed as
`dep-dc1vj8942hec738itq6g` and returned HTTP 204 for readiness. Independent
readback confirmed SC65 (`r6sb0096`), preservation of 114 readable table
digests and restored queue revision 102 with acceptance and claiming enabled.
Row permissions excluded 29 other tables. The preceding SC64 grant survived
the migration. Its single supplemental event review was published, settled
and then closed to further use. The [source capability record](report-content-and-source-capabilities.md)
owns the review counts, cost and reader acceptance.

**November 23, 04:41 UTC.** CI1000 passed for `ac830d08`. The original Render
service resumed on that commit as `dep-dc1s5s9ksfps739pcrv0`. Readiness
returned HTTP 204 with `no-store`. An independent connection verified SC63
(`r6eo0094`) and continuing policy revision 37 for all admitted accounts.
The independent event reviewer may return 16,384 tokens. Strategic review
retains its 8,192-token limit. Queue revision 98 restored admission and
claiming with the prior 20-job capacity, six progressing tasks, three model
permits and 30-minute wait. Outstanding risk (USD 0.072), assessed budget
(USD 0.056) and recorded spend (USD 0.985668180) matched pre-maintenance
values. Row digests matched for 113 tables within the migration role's read
scope. Row-level permissions excluded 29 other tables.

**November 22, 09:16 UTC.** CI991 passed for `a595b825`. The service
was Live on `dep-dc1b47ff3r2c73c76re0`, and readiness returned 204 with
`no-store`. A separate database connection verified SC62 (`r6ef0093`) and
continuing research policy revision 36. For new eligible requests, the two
planned event roles may proceed while verified, finished Tavily operations
retain their full original holds. Queue revision 96 restored acceptance and
claiming with room for 20 unfinished jobs, six progressing and three model
permits. The closing read showed zero active model permits and zero held risk.
The [source and report evidence](report-content-and-source-capabilities.md#event-analysis-while-source-receipts-are-pending)
records the subsequent samples and the remaining citation check.

**November 22, 05:09 UTC.** CI986 passed for `92384f3f`. The original Render
service resumed on that commit as `dep-dc17g7pksfps7383a1o0` and public
readiness returned HTTP 204 with `no-store`. The SC61 migration (`r6oa0092`)
aligns event cost verification with the selected game’s saved official-site
binding. An independent connection checked the installed catalog and the
pre/post digests for 113 tables. Row-level permissions excluded 29 tables.
Queue revision 94 restored admission and claiming, up to 20 unfinished requests,
six progressing at once and a 30-minute wait. The model limit read back as three,
with zero active and zero held risk at restoration. The ledger still reported
USD 0.040 in conservative budget consumption and USD 0.910695730 recorded spend.

**November 22, 00:55 UTC.** The original Render service resumed on commit
`8af955688aa2779ca4850c36b3f490d2ed51650f` after CI980 passed. Deployment
`dep-dc13p38u01pc738m8s6g` was Live and `/health/ready` returned 204.
An independent read verified SC60 (`r6os0091`) and matched the row digests of
113 tables. Row-level permissions excluded 29 other tables from that comparison.
Formal policy revision 35 allows the selected game’s saved Steam, IGDB or
Wikidata metadata to identify an eligible official site. Existing page and
supplier permissions govern collection and use. Queue revision 90 restored
admission and claiming with the previous limits. Cost controls, held risk,
assessments and recorded spending matched the pre-maintenance readback.
The [official-site verification record](report-content-and-source-capabilities.md)
tracks the normal report and its Web/PDF evidence.

**November 21, 10:28 UTC.** Production ran SC58 (`r4mf0089`) on
`deffb392e4f266fd907432e3e4cb809a1eca0d68`. Render reported deployment
`dep-dc0n2pe7bikc73ba1drg` Live and the readiness endpoint returned 204.
A fresh connection verified the full catalog and conservation across 106
readable predecessor tables. Row-level permissions excluded another 29 tables
from that comparison. Queue revision 88 restored admission and claiming with
limits of 20 unfinished tasks, six progressing tasks and a 30-minute wait.
The cost policy and three model permits were restored. Automatic follow-up
remained disabled.

**November 21, 10:44 UTC.** All USD 4.00 of the shared outstanding-risk ceiling
was available after the management review. Held risk was zero. The assessment
total was USD 0.024 and recorded spending remained USD 0.907788505. The
historical Tavily request accounts for USD 0.008 of the assessment. Its actual
dollar cost remains unknown. The [recovery record](automatic-model-recovery.md#exhausted-checks-and-seven-day-accounting-follow-up)
covers both migration windows and the independent financial readback.

**November 19, 22:55 UTC.** On SC57, the audited operator transaction raised the
shared outstanding-risk ceiling from USD 2 to USD 4. An independent read at
22:55:36 UTC matched the configuration receipt and its prior fingerprint.
Outstanding reservations were USD 0.008, leaving USD 3.992 of that ceiling
available. The separate assessed amount was USD 0.016. Model concurrency and
active-plus-recent-unknown limits were both three. The original admission,
account balances and pricing-policy fingerprint were preserved; readiness
returned 204. The application was Live on CI960-tested `231a0047`. Earlier
monetary figures below describe their observation dates.

**Schema adoption observation — November14,22:59 UTC:** complete CI957-tested
`03f37dffd52229f6cf9393007a7c43e64a47a9c2` resumed Live as
`dep-dbsednbbc2fs73bbc8vg` after SC57/r6sr0088 migration. Exact catalog, ACL,
policy and106 readable-table conservation checks passed;29 RLS-restricted tables
remain explicitly outside that digest proof. Readiness204/no-store passed at
22:57:12UTC; boot3643796295584388860a741a32683216 confirms the queue worker.
Independent22:59:53UTC readback restores queue84 accepting/claiming,20 nonterminal,
6 progressing,1800s wait,20 accepted/minute,3 per owner/minute,30s lease and10-item
recovery. Cost policy, existing null global limit, spent878346155, held241572000
and assessed16000000 nanoUSD are unchanged; active0/max3. Continuing C/source
policies, account/session limits, model3/USD2 and PDF16 remain unchanged.
The first local restore attempt rejected a malformed readiness observation before
any database connection; its failed receipt remains. Corrected evidence used the
same unchanged executor and restored the original controls inside the window.

**Reader observation — November14,23:01–23:09 UTC:** normal B reopened the same
November13 Celeste report twice. First-reopen base, strategy, news, commercial,
translation and artwork status reads returned200/no-store; analysis and saved hero/
positioning images displayed, and PDF became available. Browser totals were6.625s
base,9.527s strategy,13.491s commercial and3.708s artwork; these include client/network
cost and do not establish server-only latency. The second reopen passed visible
reading checks, but its CDP buffer was empty: no second transport pass is claimed.
One explicit artwork status read returned200. The optional experience image returned
404/image_not_saved and was omitted under the existing one-screenshot rule; its
historical absence is not resolved by this repair. No model/source/image acquisition
ran, and the bounded reader window is closed. No new paid B retry has started.

The earlier SC56 reader failure is preserved:20:27UTC artwork request
`e17e3efc-ad85-4e47-9945-558b39fcf138` returned503/database/lock_unavailable
(operation451ms/response640ms). Its exact hosted blocking transaction remains
unknown. SC57 repairs independently reproduced contention, not that missing
historical attribution. Scoped proof and failures belong to the
[C recovery owner](report-content-and-source-capabilities.md#source-wait-recovery--november5).

**Configuration observation — November14,15:00 UTC:** complete CI949-tested
`c153c7dcda0a371484fb1651cbf668ec49eb7abe` deployed automatically as
`dep-dbs74k6417fc73f674cg`; after SC55 adoption it resumed Live as
`dep-dbs7cc3bc2fs73apg1o0` at14:56:10UTC. Readiness204/no-store passed at14:57:06UTC;
boot4b3b558f94314cd68d109240dd0d432a confirms the actual durable queue worker.
SC55/r6rw0086 is adopted. Frozen catalog/ACL and106 readable-table conservation
passed;29 RLS-restricted tables remain explicitly outside that digest proof.
The14:47–14:58UTC maintenance window restored original admission as queue80:
20 nonterminal/6 progressing,1800s wait,20 accepted/minute and3 per owner/minute.
Independent15:00UTC readback confirms continuing all-admitted C uniform34/event45,
Gamalytic21 and Tavily21. New requests use root-role-wait-v1: extraction600s and
synthesis300s within a fixed1110s operation/1140s permit/1470s research phase;
product execution budget7712s replaces6872s. Old plan bytes/deadlines and session
limits are unchanged. There is no policy expiry or individual enrollment.
Model/risk3/3/USD2, PDF16 and ordinary5 full successes/8 paid attempts/USD10 remain.
The startup-time502 is retained separately from the later successful readiness.
No new paid request ran in this window; normal B retry awaits fresh login.

The November13 B sample and actual v35/v36 PDF reading receipts remain valid.
Two separate November14 B model observations ended without new reports or full
successes; all active execution counts are zero. At12:34UTC B has2 paid attempts,
0 full successes and2 retained reports. Global spent878346155, held241572000 and
assessed16000000 nanoUSD include the newer settled extraction, the older unknown
extraction233572000 and historical source8000000. Uncalled stages/reservations
were released; unknown fees were not cleared. The failed sample windows are closed.

Independent provider reads at10:41UTC show the earlier response still queued,
while the newer response completed at10:30:07UTC,373 seconds after creation.
Its local observer had ended at239060ms with status in_progress. A subsequent
automatic fee recovery initially failed to commit. After the canonical receipt
repair, its fourth scheduled lookup settled USD0.0018898 at12:27:56UTC and
released only its USD0.233572 hold. Independent12:34UTC readback confirms the
original failed task, reports, success counters and controls are unchanged.
The earlier extraction remains unknown; its historical hold is retained.
The15:00UTC post-adoption readback preserves these counts and fees, with no
active execution. SC55 adoption is not complete C acceptance or proof of a
supplier-internal queue cause. The
[C recovery owner](report-content-and-source-capabilities.md#source-wait-recovery--november5)
owns exact response, fee, repair and PDF receipts. Do not repeat migration or a
model call to reconcile an existing fee.

**Migration evidence — November13:** SC53 catalog and106 readable-table digests
passed;29 restricted tables remain explicitly outside that conservation check.
No persistent grants or retained rows changed during migration. Resume
`dep-dbr8vr6i0phs73f5j0kg` ran CI938-tested00ddb81e; the formal all-admitted
and supplier configuration was independently adopted at14:44:56UTC. Those
migration/configuration receipts are reused, not rerun for PDF presentation.

**Historical code — November12,16:37 UTC:** complete CI935 passed for
`cdc375cdc8275258b4d4d447d760d2b32557e0a6`; automatic deployment
`dep-dbquko5g1s2s739vn07g` was Live and readiness returned204.
SC52/r6sd0083 was then adopted. Its catalog, retained-data checks and subsequent
saved-content diagnostic are recorded at the [C recovery owner](report-content-and-source-capabilities.md#source-wait-recovery--november5).
Do not repeat that migration. Its earlier timeout/connection failures remain
preserved without an asserted network or lock root cause.

A separate bounded C configuration was independently adopted and one ordinary B
request ran. It saved its original, strategic analysis and Chinese translation,
but final completion raised ValidationError and the request closed partial.
Formal C acceptance did not pass. Safe restoration independently read back at
15:34:18.678664UTC: queue revision70 accepts/claims20 nonterminal requests with
6 progressing,1800s waiting,20 accepted/minute and3 per owner/minute; model/risk
3/3/USD2, PDF16 and ordinary5/8/USD10 are unchanged. Continuing all-admitted
A/B revision32/event43 is enabled; Gamalytic/Tavily revision20 is disabled.
All active product/model/source/recovery counts are zero.

Request `27e08a72-c196-46f0-9520-41c0a602c583` saved
`report-a413c1c5c439`. Seven model stages settled USD0.03149135; its held risk
is zero and its stored complete-success count remains zero. Global spent is
846171005 nanoUSD; historical held8000000 and assessed16000000 are unchanged.
The earlier B strategic reconciliation remains USD0.012364050 actual and
USD0.020023125 total. The USD0.008 historical source fee remains unknown/held.

The exact pre-close journal reproduces the completion defect: two never-registered
web reservations were not released on successful closure. Saved originals,
translation coverage and independently captured C custody validate. Local repair
releases only unused reservations under the existing SQL journal guard; it does
not rewrite this historical partial outcome. A separate proven C-reader defect
mapped final authorization503 to401/cookie clearing. Its local repair preserves
the authoritative status; the initiating branch of the two actual401s remains
unproved. CI935 and deployment passed. B's normal saved reopen then passed for
commercial, audience, play modes, images and events, but exposed an incorrectly
attributed event and an unsupported event relation in the stored C artifact.
C renewal has not started; full content and normal C acceptance remain open.
The dated restored controls and fees below are not refreshed by this UI check.

Earlier B saved-report/image/Evidence and the actual47-page Original PDF receipt
remain valid within their original scope. No new PDF was exported in this trial.

**Historical compatible code and SC48 adoption — November2 UTC:** CI908-tested
`69a988166f1ba05990d95b853d59d47a6c70d924` first deployed automatically as
`dep-dbke65hsrm7s73ep92qg`. After SC45-to-SC48 migration and independent catalog/
ACL readback, the same code resumed Live as `dep-dbkessnb9u1s73bsiu6g`.
Readiness is204/no-store at20:12:44 localUTC; server logs confirm durable
submission and worker startup. The database is r6wa0079 /
gml-security-v48-continuing-web. The
[C receipt](report-content-and-source-capabilities.md#continuing-supplier-allowance--adoption-gap-november2)
owns exact scope, first failed window, corrected timing and final recovery.

**Original controls restored — November2,20:13:42 localUTC independent readback:**
queue revision16 is accepting/claiming,20 maximum nonterminal,6 progressing,
20 accepted/minute,3 accepted/owner/minute,1800s waiting,30s lease and10-item recovery.
Cost policy/hash, original nullable global limit and spent706299780 nanoUSD are
unchanged; held/active are zero and max_active remains3. Fresh preflight separately
confirmed model3/USD2 shared risk, daily5/8/USD10 and unchanged A/B all_admitted
revision12. The migration conserves fingerprints for91 permitted predecessor
tables;29 restricted account/report tables are outside this production digest
proof. Isolated all-row conservation retains its own scope. New supplier state
is inactive, C remains off, and no source/model call or budget increase ran.
Saved-report reopen after recovery awaits normal login: the prior session expired
and its password was not autofilled. Prior October30 saved-report, Evidence and
51-page PDF acceptance remains valid within its original
[reader scope](competition-product-integration.md#saved-reader-appendix-and-repeated-gaps--october30).
Local and database/server clocks differ by about one minute; the receipts preserve
separate timestamps. Database adoption does not complete C activation or live
quality/accounting acceptance.

**Historical controls — October28,16:44:18UTC independent readback:** SC45/r6po0076
is adopted with exact catalog/ACL and retained-data conservation. Queue revision12
restores original accepting/claiming; product6/model3, USD2 shared risk, PDF16s,
all_admitted revision12 and account/source/session limits remain unchanged.
All active/held counts are zero. Ten append-only historical outcome corrections
preserve old journal events, notices and read markers; full-success counters and
actual/unknown fees are unchanged. CI896-tested d7774729 resumed Live with both
queue flags, worker startup and readiness204/no-store. C remains inactive.
The [SC45 receipt](queue-fairness-capacity.md#october28-saved-result-and-steam-follow-up--implementation-checkpoint)
owns the exact checks, manual deployment, recovery and normal-page evidence.

**Historical controls — October27,06:03:06UTC independent readback:** SC44/r6af0075
is adopted; queue revision10 restores original accepting/claiming,20 nonterminal/
6 progressing, model/fee permissions3 andUSD2 shared risk. Continuing A/B
all_admitted revision12, daily/source/session limits and explicit PDF16 remain.
All active and held counts are zero; prior reports, images, usage, actual/unknown
fees and security records are conserved. Compatible CI889-tested2fe72c40 resumed
Live with worker startup and readiness204/no-store. C remains inactive. The
[SC44 receipt](queue-fairness-capacity.md#sc44-adoption-and-bounded-recovery--october27-utc)
preserves the outer-wait failure, confirmed commit and separate safe restoration.
Normal A management expiry/focus and read-only refresh/reload passed separately
at13:55-13:59UTC; no sensitive action or paid call was submitted. This UI evidence
does not refresh the earlier database-control observation or model-overlap limits.

**Historical hosted-cohort controls — October26,17:20:49UTC independent readback:** unchanged
SC42/r6da0073, queue revision8 accepting/claiming,20 nonterminal/6 progressing,
model/fee permissions3,USD2 shared risk and continuing all_admitted revision12.
Product/model/source active counts and cost holds are zero. Preflight also read
both application queue flags, worker startup and explicit PDF16 on Live63a1b898
(runtime-identical to CI883/pushed main1c941331). This was a verification cohort,
not a new adoption. The [hosted receipt](queue-fairness-capacity.md#current-checkpoint--october26-hosted-cohort)
owns two complete results, one valid partial, three fresh PDF files, research/PDF
overlap and the remaining actual-model-call timing limitation.

**Historical schema adoption — October23,10:03–10:07UTC observation:**
SC42/r6da0073/gml-security-v42-durable-artwork passed exact catalog/ACL and
conserved-data readback. Original admission and queue controls were restored at
revision8; CI874-tested1cdba323 resumed Live with worker startup and
readiness204/no-store. All runtime limits and A/B revision12 remain unchanged.
The subsequent11:01UTC backfill readback confirmed two new image admissions and
four ready Web/PDF claims, with conserved reports, counts, fees and other images.
Normal saved reopen and actual PDF image verification passed; no model call ran.
The [SC42 receipt](recovered-report-artwork.md#sc42-production-adoption--october23)
owns the exact migration, recovery, backfill and remaining live-test distinctions.

**Historical SC41 adoption snapshot — October22,22:25–22:26UTC:** approved
SC39→SC40→SC41/r6hr0072 / gml-security-v41-historical-risk adoption passed frozen
catalog/ACL and unchanged-data checks. CI869-tested8b5af92b resumed Live with both
queue flags/worker startup verified and readiness204/no-store. Queue revision6
restores20 maximum nonterminal tasks, product6/model-fee3 and1800s waiting.
PDF16s/PDF1/AS192MiB/CPU15s/total24s, USD2 shared risk, daily/account/source limits
and continuing A/B revision12 remain unchanged; SC40's permitted range4 is not an
adopted concurrency increase. Active/nonterminal counts and effective held risk
are zero. The first USD0.265572 hold is closed; its actual cost remains unknown.
The [historical closure receipt](automatic-model-recovery.md#sc41-production-adoption-and-historical-closure--october22)
owns exact disposition/recovery evidence and the passed protected management-page readback.
The historical
[October21 capacity checkpoint](queue-fairness-capacity.md#october21-capacity-adoption-and-reader-outcome-checkpoint)
retains two partial results, fee/count cleanup and its then-open acceptance gaps.
The October26 hosted receipt above supersedes only the completed-result,
new-file and research/PDF-overlap gaps; actual model-call overlap and sustained
capacity remain unproven. Earlier activation failure/restoration remains evidence.

**A/B functional adoption snapshot — October18 UTC:** SC38/r6sv0069 /
gml-security-v38-semantic-validation was adopted. Continuing revision12 /
uniform-research-policy-v6 is enabled for all_admitted, with no per-account/game
list or arbitrary expiry. Its canonical SHA256 is
bfb1a9bd243c43e58d9b9c6121062a8d3e75dcd9aa1b40ab66eaf0ec81eb0928.
Independent migration/operator catalog, privilege and data readback passed;
original service and prior admission were restored. No new role/grant or quota
was adopted. The same six-source A/B scope, finite execution budgets, daily
rules/designated exemptions and shared two-slot/risk protection remain; C is off.
New image custody has a null display deadline, with finite delivery leases and
existing deletion/revocation rules; older finite records are not extended.

The [SC38 adoption and live acceptance](competition-product-integration.md#sc38-adoption-and-live-acceptance--october18)
record owns exact CI/deploy, migration/window, request, account and fee evidence.
Ordinary B's Celeste Chinese normal flow completed, saved/reopened and exported
an inspected52-page PDF. All five model stages settled forUSD0.01839325; one
product attempt/complete success was counted, with no new held risk or occupied
slot. That October18 snapshot retained historical unknown riskUSD0.531144.
The [October21 historical settlement](automatic-model-recovery.md#historical-unknown-risk-disposition--october21-proposal)
later verified USD0.00170705 actual and released the second USD0.265572 hold;
the first actual cost remains unknown after its separately approved October22 risk closure.
Reader-polish and intermittent login unknowns are explicitly retained. This formal A/B checkpoint does not
close hosted capacity, C/D, public access or the entire Goal. Earlier dated
failed/closed-window statements below describe their historical observations.

October15 UTC: [SC35 adoption and qualification follow-up](competition-product-integration.md#october15-sc35-adoption-and-qualification-follow-up)
advanced SC30/r1bc0061 to SC35/r5or0066 / gml-security-v35-ordinary-research.
Independent catalog/ACL and prior-data checks passed. B's separately approved
ordinary research grant committed once; recovery preserved it and restored the
original admission. Render resumed Live on16364cff (runtime-identical to the
CI817-tested2ed41049), with readiness204. The post-recovery read-only follow-up
confirmed B's identity, daily UTC5/8/USD10, no administrator/exemption, normal
research entry and management403. No generation or source collection ran.
Existing account limits, historical risk and retained records remain. The later
[A/B attempts and recovery](competition-product-integration.md#october15-live-acceptance-stop-and-price-time-repair)
failed at price-time validation, history request formatting, the exact history
boundary and strategic result validation. The price/history repairs passed actual
CI and automatic deployment through213484ee. The settled-output repair43b21815
failed CI824 on two stale prompt-hash expectations; no deployment of that SHA
was observed. Corrected34fb28cc passed complete CI825 and automatic deployment.
The later [SC36 adoption](competition-product-integration.md#sc36-scheduled-product-maintenance)
advanced SC35 to r6pe0067 / gml-security-v36-product-expiry, completed16:16:04Z.
Independent exact catalog/ACL and all111-table preservation passed; original
service/admission and readiness204 were restored. The normal worker closed the
expired product once, preserving actual fees and historical unknown holds.
The report library retained six entries; a prior Celeste report and artwork reopened.
The [seventh acceptance attempt](competition-product-integration.md#seventh-live-attempt-and-calendar-month-equivalence)
completed primary Traditional translation of the successful English Celeste;
B failed on equivalent calendar-month wording, and recovery disabled revision7.
The correction288317dd passed complete CI829 and automatic deployment. The
[eighth acceptance window](competition-product-integration.md#eighth-live-acceptance-window)
independently verified temporary revision8/event15 at19:05:53Z and restored
general admission at19:07:16Z. B's ordinary Hollow Knight Simplified Chinese
completed with settled fees, saved reopening, artwork and owner isolation. Its
user-assisted PDF save and post-window reopening are now verified in the linked
record; the requested PDF readability follow-up and formal all_admitted activation
remain pending.
At21:46:40Z, approved recovery independently verified revision8 disabled/event16,
original general admission enabled and all execution/queue counts zero. SC36,
settled fees and historical held risk531144000 remain unchanged. The linked owner retains
precise window limits, migration, CI/deployment, failures and accounting evidence.

October16 UTC: the approved [formal A/B configuration](competition-product-integration.md#formal-ab-activation-handoff--october-16-2026)
advanced to revision9/event17 for all_admitted; independent readback passed08:42:55Z
and original general admission was restored08:45:19Z. Final B Celeste normal-flow
acceptance could not start before the bounded window expired. Approved recovery
independently verified revision9 disabled/event18 at11:46:43Z, preserving all
other snapshot fields, including original admission, reports and fees. Readiness
returned204 at11:47:36Z. SC36, grants and quotas are unchanged; no new model/source
call ran. The subsequently approved revision10/event19 was independently read
back13:52:08Z. B's single Celeste request saved a partial English root, then
failed before strategic review: synthesis used104.358 seconds of the shared
120-second plan, leaving less than the30-second dispatch floor. Exact recovery
independently verified revision10 disabled/event20 at14:01:49.421765Z, original
admission true and SC36 unchanged. Actual fees increased byUSD0.01131615;
historical held risk remained531144000 nanoUSD. Saved records and fees remain.
The linked owner retains the request, trace, failed acceptance and recovery
evidence. Formal acceptance remains incomplete; corrected production adoption
and further paid acceptance require a renewed window.

Later October16 UTC: [SC37 adoption and recovery](competition-product-integration.md#sc37-adoption-outcome-and-observation-window-repair)
committed16:07:04.693766Z as r6st0068/gml-security-v37-strategy-timing;
independent catalog/ACL and111-table preservation passed16:08:42.913635Z.
Original service resumed Live on5e525d8 and original admission was restored.
Revision11/all_admitted passed independent readback, but one B Celeste request
saved a partial report after a numeric word-order false rejection, not a timeout.
Exact recovery at16:21:06.867641Z disabled revision11/event22, kept original
admission true and SC37, and verified all execution/queue counts zero. Actual
fees increased byUSD0.009929775; held risk stayed531144000 nanoUSD. Management
independently confirmed settled calls and released slots. Full formal A/B
acceptance remains incomplete; the closed window grants no further live retry.

October13 UTC: Render's separately approved shutdown allowance is 300 seconds.
The [shutdown receipt](deployment-documentation-maintenance.md#shutdown-adoption-proposal--not-applied)
retains the unexpected build-filter clearing and restoration. The later
[name/sync readback](deployment-documentation-maintenance.md#production-name-adoption-and-remaining-blueprint-discrepancy)
closed the missing post-restoration API read: 300 seconds, checksPass and the five
ignored paths were preserved. Render service and Neon project are now
gamemarketlens on their original resource IDs; GitHub is Josh-Gamer/gamemarketlens.
[Actual CI and automatic deployment](deployment-documentation-maintenance.md#blueprint-resource-repair--one-sync-attempted-unresolved)
passed through the new repository URL. Comparable declared service settings
match the observed configuration. The later approved
[independent configuration adoption](deployment-documentation-maintenance.md#independent-render-configuration--current)
disconnected the old Blueprint while retaining the original service and
CI-gated deployment. Dashboard/API own online configuration; render.yaml is a
rebuilding reference, not an automatic production configuration source.
No active-work shutdown or production resource-capacity acceptance is implied.

October12 UTC: [SC30 bound-completion adoption](bound-product-completion.md#october12-sc30-adoption-receipt)
advanced SC29/r6an0060 to SC30/r1bc0061 /
gml-security-v30-bound-completion in the separately approved10:33:45-10:51:02Z
window. Compatible material90a40ed3 passed full CI38233744863; reconciled
41783d53 differs only in the handoff/ledger. Migration committed10:42:05Z;
independent two-connection catalog/ACL readback passed10:44:58Z and preserved
all96 prior table inventories. One bound-completion function is executable only
by the existing authenticated runtime; no new dispatch/read/publication authority
or password-check lifetime is granted. Original failures and historical risk remain.
Render resume dep-db6bkqvlot8c739jo320 was observed Live on41783d53, readiness204;
original enabled admission was independently restored10:50:52Z. V3, two slots,
daily UTC5/8/USD10, recovery policy, account grants, USD7 and registration closure
remain. The existing owner's one report, saved CN version, strategy status and
artwork reopened with200 responses. No paid generation, quota adjustment,
acknowledgement or manual settlement ran. This supersedes current-schema SC29
and unadopted-SC30 statements only; the later receipt below owns paid validation.

Later October12 UTC: the [bounded live follow-up](bound-product-completion.md#october12-bounded-live-follow-up)
closed11:22:54Z after one CN retry, one TW addition and one Celeste English
research request all completed/saved. Independent fee/daily journals reconciled
USD0.0082665, active_count=0, unchanged historical holds; saved reopens and three
native PDF downloads passed their recorded scope. Matching-language feedback
was shown once in the inspected CN/English output. The subsequent
[short-note and recovered-artwork record](recovered-report-artwork.md) owns the
delivered repair, the authorized replacement Celeste report and old-report
deletion; those UI findings are no longer current blockers. B remains open.
No additional model call, fee recovery, quota adjustment or policy change follows
from this receipt; original failures remain retained.

Earlier October12 UTC: [corrected notification adoption](administration-notifications.md#october12-corrected-sc29-adoption)
advanced SC28/r4ar0059 to SC29/r6an0060 /
gml-security-v29-administration-notifications. Full material CI38194784296
passed for9eb5d61c; compatible code was manually deployed Live02:35Z.
Automatic deployment was not observed; its cause remains unknown and its
settings were unchanged. The initial masked-credential refusal before database
connection remains recorded separately; it performed no production write.

The user's corrected30-minute window started03:01:09Z on reconciled26a83361
(docs-only changes since9eb5d61c; docs CI38198027414 passed). Atomic migration
committed03:08:48Z. Independent two-connection catalog/ACL/readback passed
03:10:57Z, preserving all94 prior table digests and backfilling13 notification
records with zero reference differences. No production acknowledgement ran.
Render resumed dep-db64vu3bc2fs73aquu50 on26a83361 and was observed Live;
original enabled admission was restored/read back03:14:19Z. V3, active0/max2,
controlled policy revision1, spent333353720/held531144000 usd_nano, account
grants/exemptions, USD7 and public-signup closure remain. The database window
closed03:18:37Z. Main login survived; existing October9 report/strategy/translation/
presentation reads and capacity refresh returned200, with saved English,
1920x1080 artwork and PDF readiness. After user-assisted login confirmation,
03:36-03:39Z management reads/refresh passed with one list/summary observation,
six unread entries matching the badge, and distinct unread/work states. Valid
ordinary B session200 with management access403 and no management menu passed.
No production acknowledgement was submitted. Capacity alignment shares this
deployed bundle. This supersedes only prior
current-schema SC28/unadopted-SC29 status, preserving historical failures and
independent acceptance limits. No model, provider, quota or settlement call ran.

Later October11 UTC: [B restoration and allowance receipt](account-restoration-allowance.md#october11-corrected-restoration-allowance-receipt-and-login-blocker)
passed restoration20:31:01Z and independent20:32:45Z readback: B is an active
ordinary account; old sessions, identity, fees, grants and exemptions were preserved.
Resumed618915f/dep-db5v54lckfvc73bicsa0 is Live/readiness204; original admission
was independently restored20:36:10Z. The main administrator applied one UTC-day
successful-report allowance5-to6; independent20:38:46Z readback showed6/8/USD10,
with usage and reservations unchanged. SC28 and all other policies remain.
B's callback initially returned503 before session issuance. Read-only diagnosis
proved a legacy-account password-evidence gap. After the user's password reset,
independent21:24:31Z evidence confirmed a genuine receipt, numeric observation and
new session. Hosted21:27-21:28Z owner notification5-to6/8/USD10, normal session200,
revocation-intent200, research report-list200 and administration403 passed on
Live1d77fca9. The general callback503 message remains an unresolved diagnostic
limitation; no security condition was relaxed. This supersedes pending B login
and allowance acceptance only, preserving original failure and unknown evidence.

The earlier October11 [SC28 adoption](account-restoration-allowance.md#october11-material-ci-and-sc28-adoption)
advanced SC27/r6cp0058 to SC28/r4ar0059 / gml-security-v28-account-restoration.
Compatible ffec4e1 was Live before the16:48:48Z atomic migration; independent
catalog/ACL/prior-data readback passed16:50:32Z. Installation restored nobody.
The subsequent B restoration transaction was refused with P0001 and rolled back;
its exact guard is unknown. Independent16:55:22Z readback confirmed B remains
disabled, zero restoration receipts and unchanged identity/session/fee/other-
account fingerprints. The primary record retains the refusal and attestation-
age inference without presenting that inference as the historical error message.
Resumed ffec4e1/dep-db5rv9nlk1mc73b1l1b0 is Live, readiness204. Original admission
was independently restored16:59:20Z and the bounded window then closed. Active0/
max2, spent333353720/held531144000 usd_nano, controlled-policy revision1, daily
UTC5/8/USD10, automatic/manual review, V3, exemptions, USD7 and public-signup
closure remain. No B restoration, allowance increment or model/provider request
is claimed. This supersedes only earlier current-schema SC27 status; B restoration
and hosted ordinary-account allowance acceptance remain open.

The earlier October11 UTC [controlled-policy adoption](controlled-policy-activation.md#october11-production-adoption-and-independent-readback)
advanced SC26/r6am0057 to SC27/r6cp0058 / gml-security-v27-controlled-policy.
Compatible fbff6bb was Live before migration. The atomic migration and independent
catalog/ACL/protected-data readback passed; audited revision1 enabled the frozen
UTC5-success/8-dispatch/USD10-risk ordinary daily policy, its product-scoped
three-in-one-hour/three-hour cooldown, and manual-response-review-v1.
Independent policy/receipt readback passed15:26:26Z (controller UTC); automatic
recovery remains enabled. Resumed dep-db5qljl9fdbs73dper5g is Live on fbff6bb,
with readiness204. Original admission restored/read back15:29:58Z: active0/max2,
spent333353720/held531144000 usd_nano unchanged. The window closed15:30:38Z.
USD7, V3, designated exemptions and public registration closure remain. No model
or saved-response request, fee settlement, account grant or allowance change ran.
Hosted follow-up15:36:57–15:37:59Z passed management account/incident/fee/admission
and manual-review eligibility reads. The missing saved-response ID correctly
refuses the old unknown-fee check; no provider GET ran. Existing October9 report,
44 facts, saved English,1920x1080 artwork and PDF readiness passed after login.
This supersedes only prior SC26/current-schema and inactive daily/manual-control
status. Earlier failures, unknown fees and dated evidence scopes are preserved.

The earlier October11 UTC [management adoption](protected-administration-policy.md#october11-bounded-sc26-adoption-and-confirmation-order-correction)
advanced SC25/r5si0056 to SC26/r6am0057 / gml-security-v26-administration.
The11:25:22Z atomic commit and11:26:52Z independent catalog/ACL/prior-data and
dedicated19-function principal checks passed. Only the designated main account
received the audited revision1 management grant; only the two approved Render
management settings were applied. Compatible8cddcc72 resumed as
dep-db5n7f2jnfac73b2n0qg, Live/readiness204. Original admission restored/read back
11:37:01Z: max2, spent333353720/held531144000 usd_nano unchanged. Window closed
11:41:03Z. V3, USD7, public closure and unknown-fee protection remain.
Hosted management acceptance FAILED at a summary403 after session/access200;
the confirmation-order correction and remaining hosted readback are pending.
Ordinary service is restored; no paid generation, fee settlement or allowance
mutation ran. This supersedes only the former SC25/current-schema and pending
SC26 adoption status. The primary record preserves the first rolled-back window,
the callback/hosted failures and the credential-output incident.

October10 UTC's separately authorized [idle60 adoption](session-idle60-recovery.md#october10-utc-bounded-sc25-and-v3-adoption)
advanced SC24/r5ir0055 to SC25/r5si0056 / gml-security-v25-session-idle60.
Schema committed06:52:02Z and independent catalog/ACL/data readback passed06:55:46Z.
V3 policy activation committed06:56:53Z and independent policy/fee readback passed
06:58:14Z. Only Render GMI_BFF_RESEARCH_SESSION_POLICY changed to
r5-research-idle3600-absolute14400-v3. Compatible8d368327 resumed as
dep-db4u560473hc7395qjtg, Live07:02:39Z. Original admission was restored and read
back07:03:57Z: max2, spent333353720/held531144000 usd_nano. The controller exited0;
the bounded window closed07:07:02Z. Old session rows and unknown fee holds remain.
Fresh hosted login projected60m idle/4h absolute; a completed read-only check
left all four timestamps unchanged. Existing saved language/Evidence/artwork
readback passed, with45 retained facts and enabled PDF. No new paid task ran.
This supersedes only SC24/current-schema and pending SC25/V3 status. The prior
SC24 receipt remains historical. USD7, two slots, public closure, password and
revocation protection and product30m remain; no real one-hour idle wait was run.

October10 UTC's separately authorized [session-confirmation adoption](session-confirmation-read-recovery.md#october10-utc-bounded-production-adoption)
advanced SC23/r6ss0054 to SC24/r5ir0055 / gml-security-v24-session-intent.
The03:12:18.519360Z atomic commit and03:13:32.540322Z independent complete
catalog/ACL readback preserved all prior business/source/session-intent hashes,
fees and settings. Compatible085f66ff (documentation-only successor of fully
tested3fb1d369) resumed as dep-db4qr5h42hec73elj5ig, startup03:15:56Z and
Live03:16:04Z. Original admission restored and independently read03:17:16.837646Z:
max2, spent328329570/held531144000 usd_nano. The controller exited0 and the
window closed03:17:27Z. The primary record preserves three failed windows and
the corrected credential-input/receipt transport without retaining secrets.
This supersedes only the previous SC23/current-schema and unadopted-SC24 status.
Authenticated follow-up at03:40:28Z subsequently observed session and optional
confirmation reads returning200, no misleading global error, and the existing
report/Evidence/artwork reopening. Historical403 causality remains unproven.
No new generation, unknown-fee release, public opening, plan or quota change
occurred during that follow-up. USD7, two slots and source/cost/security/custody
duties remain.

The separately approved October10 [Auth0 adoption](auth0-brand-reset-return.md)
saved12 brand/code/reset-return fields and10 native-theme fields, independently
read back by03:58:31Z. The normal /login route is the application and tenant
return target; authentication settings and account identifiers are unchanged.
The author's real English, Simplified and Traditional resets succeeded and
returned to explicitly signed-out /login pages by04:24:31Z. Actual100%/200%
acceptance and narrow-viewport coverage keep the language-specific limits in
that receipt. This supersedes the prior unapplied Auth0 proposal and pending
reset acceptance, not the earlier SC24 receipt.

October9's authorized [source-scheduling adoption](source-acquisition-fairness.md#october9-bounded-sc23-production-adoption)
advanced SC22/r4qw0053 to r6ss0054 / gml-security-v23-source-schedule.
The17:48:29.913354Z atomic commit and17:49:38.469560Z independent catalog/ACL
readback preserved old source/business hashes and fees, with the new schedule
empty and public policy inactive. Compatible46583d41 (status-only successor to
tested a80ad49b) resumed as dep-db4iijei0phs73cq92pg and was observed Live at
17:51:42Z. Original admission restored17:52:26.354280Z; independent readback
confirmed max2, spent324099545/held531144000 usd_nano unchanged.
The controller exited0 and its write window closed17:52:49Z. No paid generation,
source/image acquisition, unknown-fee release, plan or quota change was requested.
The primary record retains the initial operator-authentication failure, bounded
diagnostics and user-supplied credential replacement. Supplementary hosted saved
report/PDF reading awaits login. This supersedes only prior SC22/current-schema
and unadopted-SC23 status; local timing limits are not hosted performance claims.

Earlier on October9, the separately authorized [queue-budget adoption](model-queue-deadline.md#october9-bounded-production-adoption)
advanced SC21/r1dp0052 to r4qw0053 / gml-security-v22-queue-budget.
The08:56:21.068009Z commit and independent08:57:10.731551Z catalog/ACL readback
preserved all prior fee/configuration fingerprints, idle counters and inactive
public policy. Render resumed de614097 (docs-only successor to fully tested
328aa916) as dep-db4ap0rncjis73cd9cmg, Live08:59 UTC after1m36s.
Original admission was restored and independently read at09:00:12.000500Z:
max2, spent324099545 and held531144000 usd_nano unchanged. The controller
exited0; no provider/model generation or unknown-fee release occurred.
The durable queue now waits at most330 seconds with the unchanged execution,
session, fee, cancellation and remaining-plan protections. This supersedes only
the previous SC21/unadopted-SC22 status. Supplementary Chrome readback at
09:11:34Z subsequently passed: three Library entries, the existing English Sekiro
report with14 chapters/44 Evidence facts, decoded artwork and enabled PDF control.
Receipt44a5c227 and status98629ddc preserve that observation; no new generation or
download ran. The earlier SC21 readback remains separate.
USD7, public closure, source/custody limits and the remaining Goal persist.

Earlier on October9, separately authorized [SC21 adoption](daily-product-admission.md#october9-bounded-production-adoption)
advanced SC20/r1ar0051 to r1dp0052 / gml-security-v21-daily-product.
The migration committed at04:11:52.581473Z; independent04:12:47.408991Z
readback verified the exact catalog/ACL, inactive public policy, empty new
journal and unchanged prior fee/configuration fingerprints. Render resumed
24c7e343621204d15f7a2fe560ed9d783ca82493 (docs-only successor to fully tested
07dbccf) as dep-db46jsks728c739oiktg; startup04:14:59Z and subsequent Live health
gate passed. Original admission was restored at04:16:55.347922Z, preserving
max2, spent324099545 and held531144000 usd_nano. The write window closed04:17:15Z.
Chrome04:19:27Z reading verified existing Library capacity, Sekiro English,
44 facts, saved artwork and the enabled PDF control after user-assisted login.
No new generation, translation, strategy, PDF download or provider call was
requested. The primary record preserves initialization/launcher failures.

This supersedes only the previous SC20/schema and unadopted-SC21 status.
Unknown fees and gmltest3's old risk remain; public policy stays inactive.
USD7, two slots, source/image/custody constraints and the remaining Goal persist.
The already authorized finite recovery continues under its own bounds.

October8's separately authorized [cost/recovery production adoption](cost-recovery-production-adoption.md)
advanced SC18→SC20/r1ar0051 and separately calibrated the root/translation policy
and enabled bounded automatic recovery. Independent10:24:06.775141Z readback
verified the exact catalog, image capability and unchanged old financial rows.
Render resumed ce21dcbc as dep-db3musgm7kps73fb2vh0, Live10:26:30Z; prior research
admission was restored10:27:37.809321Z. Final10:32:45.096290Z readonly checks
confirmed active0/max2, spent324099545/held531144000 usd_nano unchanged and two
expired jobs fully provisioned with zero recovery GET checks. Original gmltest3's
265572000 unknown hold remains; risk provision is not actual settlement.
This supersedes only earlier unadopted SC19/SC20 status and the earlier schema
marker. USD7, public closure, prior source/image/custody obligations and the
unfinished original-account fairness/unified A–D Goal remain.

Earlier on October8, separately authorized [saved-image read adoption](saved-image-read-recovery.md#october8-bounded-production-adoption)
installed only the additive read_saved_report_image capability after compatible
backend50a40f3e passed CI and became Live. Independent08:27:04.328340Z readback
verified fingerprint1825ad69… and its exact ACL; r4fr0049/SC18 remained unchanged.
No report bodies, provider/model calls, cache/claim writes, fee changes or capacity
changes occurred. Frontend activation and hosted reading are distinct evidence
owned by the current handoff; this receipt does not close the broader Goal.

October7's separately authorized [finite model-risk admission adoption](finite-model-risk-admission.md#october7-controlled-production-adoption)
advanced production r6vs0048/SC17→r4fr0049/gml-security-v18-finite-risk.
Independent08:22:45.736761Z readback verified the exact catalog and unchanged
business metadata. The affected gmltest3 owner's fee-risk eligibility changed
from owner_risk_pending to available; its265572000 usd_nano unknown hold remains
intact and active count remains0. Existing designated-account membership,
two-slot/money/source/custody controls and Render USD7 stay. This supersedes only
the prior schema and indefinite owner/count admission behavior below.
No model call or fee settlement occurred in that08:22 adoption. Later October7
[attempt11](report-extension-read-contention.md) saved/reopened English reports
for all three original accounts. The separately dated21:01-21:21
[saved-artwork correction readback](library-artwork-scheduling.md#october7-hosted-correction-readback)
passed existing originals, English, Evidence and artwork, including gmltest3.
These supersede the earlier unrun-generation/readback status only; sustained
capacity/FIFO audit and unknown fees remain open. Code delivery, database
eligibility, generation and corrected reads remain distinct evidence.

The approved [strategic research expansion](evidence-grounded-strategic-research.md)
is implemented in code, with local synthetic evidence and delivery status kept
separate in that record and the [current handoff](../../PROJECT_HANDOFF.md).
October6's separately authorized [model cost recovery](model-cost-recovery.md#october6-controlled-production-adoption)
adopted r4sr0043 and r4mr0044. The later separately authorized
[execution/risk/queue adoption](durable-research-scheduling.md#october6-controlled-production-adoption)
advanced production to r4fq0047 / gml-security-v17-model-queue with two active
executions and finite unknown-risk/money bounds. The five strategic tables remain
empty; schema installation grants no strategic activation or execution plan.
Synthetic migration/HTTP/PDF evidence does not authorize source or model calls,
monitoring or a real pilot; future production changes need their own authority.

October7's separately authorized [exact recovery and hosted concurrency check](research-concurrency-acceptance.md#october7-exact-recovery-and-fourth-hosted-attempt)
settled two failed October6 extractions for2930850 usd_nano, released531144000
reserved units and verified active0/held0 at05:20:27Z, preserving SC17/r6vs0048,
original controls and two execution slots. The subsequent attempt04 saved and
reopened two English reports; its third account reached extraction but received
OpenAI HTTP500. That new cost remains unknown, and the pre-test held0 receipt
is not a post-test balance. A later separately authorized read-only ledger check
completed05:52:46.720890Z: active0 globally and for the failed account, no waiting
queue entries, one isolated unknown extraction holding265572000 usd_nano.
The two completed roots and English tasks settled6952800 usd_nano total.
[Exact ledger scope and diagnostics](research-concurrency-acceptance.md#october7-ledger-follow-through-and-failure-location-diagnostics)
retain the unresolved provider500 and earlier capacity-read cause. Hosted
three-account acceptance remains NOT ACCEPTED; USD7 Render is retained.
These dated observations do not themselves grant execution or recovery authority.

The [sustained private-access record](activated-feature-access.md) supersedes the
September29 A-only cutoff and end-plus-seven-day retention for the three exact
existing members and their new private reports. Independent September30
06:27:52.890001Z readback verified r4pa0030 / gml-security-v3-private; membership
readback06:28:13.630047Z verified three enabled owners, five saved slots each,
manual-deletion retention, and no application cumulative monetary/generation
limit. Supplier allowances, consumption and security/per-operation limits remain.
No automatic eviction, self-registration or anonymous research was enabled.
Render dep-dauao7vavr4c738e2qlg from383dcf0 was Live06:30:05Z with the
private-research-v2 selector and signup false. Earlier admissions and old-report
custody remain separate. The bounded live run saved one Vampire Crawlers joint
report with partial coverage; full quality/public acceptance remains open.
The later request diagnostics and image clock-skew correction passed full CI on
28c44ed4deaf230f4a64fe5e66a2cff45b1461b6 and normal Render Auto-Deploy
dep-daubs5ou01pc7389pft0 (startup September30 07:46:54.726620Z).
A's same saved image then returned200/434235 bytes and decoded1920x1080 on its
first request, with matching client/server reference and no diagnostic failure.
The primary record retains the earlier failures, exact tests and bounded scope;
schema, three memberships, source allowances and saved-report policy were unchanged.
The approved selected-product extension ad36d9d passed complete CI36690042091
and Render Auto-Deploy dep-dauclljbc2fs73cg0ovg, with September30
08:41:05.599598Z startup and08:42:28.8212937Z readiness204/zero/no-store.
The bounded A check then selected Final Fantasy VII Remake successfully,
generated one14-section PARTIAL report, saved and reopened it with its image;
capacity changed3/5 to4/5. IGDB/Wikidata supplied16 retained facts; four unbound
streams remained excluded. Other admitted types have synthetic acceptance;
schema remains SC3/r4pa0030. The primary record owns exact evidence and limits.
The later verified-edition correction2a4451a passed CI36729158570 and normal
Render Auto-Deploy dep-dauhr6uq1p3s738lakv0 (September30 14:34:21Z startup,
14:34:30Z Live,14:34:39Z readiness204/zero/no-store). A fresh Remake report
report-f0686e50c977 acquired all six streams, saved and reopened unchanged with
its image: main11169/own critic8586, labelled edition144024/Steam1462040 for
Store/Reviews/ITAD. Coverage remains PARTIAL, with46 facts/30 claims. The author
requested deleting A's four old reports before testing; that checkpoint held
two new test reports,2/5, including the earlier partial result. The primary
record retains the first unreproduced validation failure, the reproduced/fixed
Store title-casing defect and exact receipts. No new schema or access change.

The later [Wikidata-context correction](wikidata-statement-context.md) records
runtime95de3e217aab9de2bbe9bc845a1f758ce3f66687, material CI36751674945 and
observed Render dep-daukglo473hc739nc8vg Live/startup September30
17:36:49.442843Z. Its Hades II report retained six streams and13 contexts with
PARTIAL coverage; A's5/5 is that dated observation, not current inventory.
Neither the earlier2/5 nor later5/5 enumerates the subsequently supplied PDF
samples. This documentation correction performs no production read or deletion.
At that September30 checkpoint, SC3/r4pa0030, gml-security-v3-private and
catalog fingerprint f8166d6deb345033e3e32b84e91e75ba63f5a714af8812da10c0f362e3cb0ba4
were adopted. The October1 issuer transition below advances only the schema and
identity binding facts; session limits stay30 minutes idle/four hours absolute. The
[September30 PDF cover follow-up](reader-facing-research-pdf.md#september30-cover-navigation-and-metadata-follow-up)
has separate acceptance and deployment status; the September29 PDF record's
NOT OBSERVED does not undo these later observed deployments.

The following historical [A-only trial](a-only-research-trial.md) was deployed September29 from72125830642d648fcc79e8f57cd25d7541955472 after complete CI36594906889 passed. Forward r4tr0029 / gml-security-v2-trial was independently read back, then one existing-A trial was armed. Render dep-datugead0e5s73ditv9g was Live16:34:31Z with joint_trial startup; readiness204 and final SQL16:35:07.927756Z confirmed armed-without-start. First actual A search starts24 hours; arbitrary verified games and unlimited application monetary/cumulative-generation totals retain five active slots and end-plus-seven-day new-report retention. Public signup and all other owners remain closed. No real trial generation was performed for deployment acceptance. Restoration keeps compatible code/schema; the earlier SC1 observation below is historical.

The [security-contract and automatic-image follow-up](security-contract-visual-automation.md)
delivers r6sc0028 / frozen gml-security-v1 admission and bounded Web cache reuse.
The separately approved September28 production execution migrated and read back
r6sc0028, then proved automatic real-image preparation, cache reuse and closed
manual retry. Its one Web-only admission is closed, temporary selector removed,
restoration Live and A signed out; earlier admissions remain unchanged.

| Evidence | Recorded authority |
| --- | --- |
| Prior joint-live deployed material (September26) | `5aaf9de56b25ba50ed1804854547af51dc1421c6`; tree `f1f6cf0bdc0027f21b3407cce2b53c43c0594e8d`; normal auto-deploy Live2026-09-26T10:36:07Z, closed startup10:36:00.280709Z |
| Joint-live material CI | run `36234773049`, job `108384443423`;9,576 backend cases/two existing skips,553-file Linux and win32 typing,679-file Ruff,seven CLI paths,1,268 frontend cases,129 extension cases,protected build/loader |
| Prior repair material | `e67cf05e2c2c638fa352a16ad800017310bebcf8`, CI36232138481; forward schema/empty-intent semantics and finite joint-stop diagnostics |
| Typed-observation deployment | Material `c5034b5538258c637fa6da23c1a4324f9b0a052b`; normal Auto-Deploy `dep-daruqn0ae00c73aknveg`, Live September26 16:07:12Z, closed startup16:07:10.164905Z; the separately approved two configuration deployments used source ca9ec38, ending with `dep-das0d4gu01pc73e60lng` Live and research-closed startup17:54:37.583519Z, public-signup flag false |
| Historical October6 schema / security identity | `r4fq0047` / `gml-security-v17-model-queue`; separately authorized October6 SC14→SC17 adoption. Independent16:45:47.559405Z readback preserved all53 predecessor tables except the reviewed global capacity control: active maximum2, active-plus-unknown maximum3, held reservation ceiling USD2. Other controls, costs, owners, reports and grants preserved; no strategic activation. Resumed Render dep-db2ibvgae00c73af9mug on450604c was Live16:48:37Z. Normal login, six-report Library, exact original reopen/Evidence and existing three-language PDF bytes passed. [Primary adoption evidence and limits](durable-research-scheduling.md#october6-controlled-production-adoption); the earlier [exact translation recovery](model-cost-recovery.md#october6-controlled-production-adoption) remains historical evidence. |
| Prior saved-image-read adoption | `r6vc0042` / `gml-security-v12-visual-read`; catalog SHA6a5cfadea7d7ffbde1c09c4821f2c0c50b08055207d666b206832f3c31fba5de. October5 migration committed08:43:09.763570Z; independent08:44:55.881724Z readback matched17 table digests and exactly five changed functions, with no new function or retained inspection policy. Accounts, reports, translations, usage, recovery, image grants and cache preserved. Credential processes closed/absent after08:45:42.076357Z. Resumed Render dep-db1m7q60tbcc73bh5m00 at7e62bbe Live08:47:56Z; A's four loaded Library images and reopened Denshattack image returned200, while the previously missing Hollow Knight image remained404. No grant refill or new research. [Primary receipt and limits](saved-image-read-concurrency.md#october5-production-adoption-and-hosted-acceptance) |
| Prior language-version adoption | `r12lv0041` / `gml-security-v11-language-versions`; catalog SHA29e4528b542823ed396a4fd7f71d261ec3d23380a712b64a0138be72fc3205f0. October4 migration committed15:26:26.244462Z; independent15:28:09.887865Z readback matched15 key-table digests, exact function changes and no retained inspection policies. Registration, eight-account qualification, reports, prior translations, costs and recovery rows unchanged. Credentials closed15:28:41.619972Z; exact processes exited. Resumed Render dep-db171gp42hec73ebbcp0 at940b99a was Live15:30:38Z. Real language/provider/PDF acceptance remains separate. [Primary receipt and limits](report-language-translations.md#october4-production-language-version-adoption) |
| Prior exact-eight test-policy adoption | `r11tp0040` / unchanged `gml-security-v10-joint-recovery`; extension SHA68afa0d657935b18ecfda37bae6c60b2126c3a05f6b616780782363c9f06d956. October4 exact-eight enrollment committed05:57:53.240719Z; independent05:59:22.562895Z readback confirmed eight eligible slots/private members, closed registration false/version14, unchanged catalog, old usage and selected report/control/translation/recovery digests. Credentials closed05:59:56.479614Z. Resumed Render dep-db0umnlg1s2s73focjg0 is Live at9fa6fb0; hosted ordinary login, unlimited saved capacity and Research entry passed for the last new account. [Primary receipt and limits](test-account-product-policy.md#october4-exact-eight-enrollment-and-hosted-acceptance) |
| Prior empty test-policy schema adoption | October4 migration04:16:18.059568Z and independent04:17:20.489177Z readback adopted r11tp0040/unchanged SC10, preserving predecessor functions and selected data. At that checkpoint both policy tables were empty and registration false/version6; credentials closed04:17:48.116508Z. Render dep-db0t6r9srm7s7392or4g was Live04:19:15Z atf0e8960. [Earlier receipt](test-account-product-policy.md#october4-production-empty-schema-adoption) |
| Prior joint-recovery adoption | `r10jr0039` / `gml-security-v10-joint-recovery`; October3 migration05:00:14.994018Z, independent readback05:01:20.167710Z, SHAd18dc573903ffbfefbecd08d7c61edc3a6fe45c0a4e7035b08285e3dfc6f9066. Exactly five function definitions changed; other functions, accounting and translation policy unchanged. Credentials closed05:01:56.049939Z; resumed Render dep-db08oo8u01pc739b1iug is Live at69bddf7. [Primary receipt and limits](joint-discovery-recovery.md#october3-production-adoption) |
| Prior saved-translation adoption | `r9rt0038` / `gml-security-v9-report-translation`; October3 migration03:34:20.993445Z, independent catalog readback03:35:19.870766Z, SHAfe315258f57620769d47fddad5bd76119e851359730b36b0b59d081b7171ca15. Separate translation policy enabled and independently read back03:37:07.740197Z; existing source functions and research accounting unchanged. Credential process closed03:37:45.167191Z; resumed Render dep-db07hb49v7es73a8am80 is Live atfa459c7. Real translation/PDF acceptance remains separate. [Primary receipt and limits](report-language-translations.md#october3-production-translation-adoption) |
| Prior alias/native adoption | `r8da0037` / `gml-security-v8-discovery-alias`; October2 migration17:51:44.962716Z, independent catalog readback17:52:44.822776Z, SHA80f3889b4ed616c05e46c5c1f347d9458ac9bb2ba903e38df084ab177357a183. Native Steam and provider-independent admission restored; one bounded source-derived alias lookup admitted. Existing usage and recovery history are not rewritten. Credential process closed17:53:31.460183Z. [Primary receipt and limits](discovery-alias-native-regression.md#october2-production-adoption) |
| Prior discovery recovery adoption | `r7dr0036` / `gml-security-v7-discovery-recovery`; October2 migration13:22:05Z, independent catalog readback13:23:26Z, SHAcea7802490046650e2920726de39a79e01a1e7abfa91c140af28887e4dfb62b2. Author-approved recovery released one exact failed discovery quarantine; independent13:29:35Z readback confirmed unchanged original evidence and preserved control/usage. Token cleanup remains unproved. Credential process closed13:30:21Z; resumed Render dep-davr43mgekts73f557bg is Live. [Detailed receipt and limits](search-consistency-recovery.md#october2-production-recovery-adoption) |
| Prior preparation-artwork adoption | `r6pv0035` / unchanged `gml-security-v6-native-visual`; October1 preparation-image migration committed20:53:57.188427Z, independent readback20:54:24.477295Z. The SC6 catalog remains SHA78bb579a47d92add353330ad250d679526b267f8174b5c3e40c65452c9817543; separate preparation extension SHA40bb34e9345e169fef0367fb495d4fd61bf757b970527d4a74733fdbdd089f78. Credential process closed20:54:43.512787Z. One separate table/function admits finite images for already verified identities; no existing account/report/membership/allowance row is changed. Full private rows were not read. [Primary receipt](preparation-artwork.md#october1-production-adoption) |
| Prior native saved-artwork adoption | `r6nv0034` / `gml-security-v6-native-visual`; October1 migration committed17:25:44.871093Z, independent metadata/catalog readback17:26:26.821012Z. Exact catalog SHA78bb579a47d92add353330ad250d679526b267f8174b5c3e40c65452c9817543; durable visual catalog admitted. Credential process closed17:26:43.866188Z. Only native saved reports with a verified IGDB association gain existing artwork; account/report/membership/allowance rows and image custody are unchanged. Full private rows were not read. [Primary receipt](native-report-artwork.md#october1-production-adoption) |
| Prior Wikidata response-bound adoption | `r4wb0033` / `gml-security-v5-wikidata`; October1 migration committed16:32:39.918218Z, independent metadata/catalog readback16:33:29.218968Z. Exact catalog SHAee485d168d030c7610aab79d8d931bd1dc6fdf4b595147d6ed0c4ddf48b64460; durable visual catalog admitted. Credential process closed16:36:19.617589Z. Resumed Render dep-dav8o7d9fdbs73d6vuh0 from3b210c3 succeeded, displayed12:36:45PM EDT/duration1m31s. Only the Wikidata primary response permit advances to1.5MiB; retained projection and other provider bounds stay fixed. No account/report/membership/allowance row updates or full private-row read. [Primary receipt](wikidata-profile-response-bound.md#october-1-production-adoption) |
| Prior provider-native schema adoption | `r4ni0032` / `gml-security-v4-native`; October1 migration committed14:34:40.642706Z, independent metadata/catalog readback14:35:38.013710Z. Exact catalog SHA492eb8d5b1c0ecf363d56722e41f505b878a39b88e2577d0d33e700cf5389baa; durable visual catalog admitted. Credential process closed14:35:58.152935Z. Resumed Render dep-dav6vo17lnhs73b5lgbg from c9860e0 Live14:37:41Z. Account/report/membership/allowance rows are not updated by this migration; full private rows were not read. [Primary receipt](provider-native-adoption.md) |
| Prior SC3 issuer adoption | `r5ic0031` / `gml-security-v3-private`; October1 03:58:39Z account-preserving issuer transition and independent SC3 readback. Catalog SHA f8166d6deb345033e3e32b84e91e75ba63f5a714af8812da10c0f362e3cb0ba4 is unchanged. Four existing external identities moved to `https://login.gamemarketlens.com/`; original account/report ownership and disabled state preserved; old active sessions revoked. [Primary receipt](auth0-account-domain-migration.md#october1-production-adoption) |
| Custom-domain live acceptance | Render `dep-dautlnd9fdbs73abg3og` deployed df74d48, started October1 04:00:29Z, Live after1m43s; maintenance disabled, readiness204/empty. The author signed in as original A; five saved reports remained and the original 007 report reopened. Separate Management transport remains on the default tenant. No new research/deletion or real password-reset test. |
| Prior SC3 private-access observation | `r4pa0030` / `gml-security-v3-private`; September30 06:27:52.890001Z readback, same SC3 catalog fingerprint; 23 old discovery rows backfilled with original fields/counters preserved |
| Prior SC2 production observation | `r4tr0029` / `gml-security-v2-trial`, approved canonical transactional migration and independent readback September29 16:21:47.908342Z; exact catalog SHA42b9d73a9afa677432b2dd9655f9931dcee524ee1f1f5f9edb4653756531c7bf; durable visual catalog and scoped cost/visual-anchor metadata unchanged; full report rows not read |
| Prior SC1 production observation | `r6sc0028` / `gml-security-v1`, approved transactional migration/readback September28 in16:40–17:40Z; exact security catalog SHA95ae87e2b713ba8a48d891b3a12be3204e2815f24c76af22f714077dc5a84b2d; visual catalog, old receipts and research ledger unchanged |
| Prior typed-absence schema | `r5na0027`, approved migration from r5ri0026; read-back September26 17:28:18.313059Z; exact catalog SHAe421f1de0dd076c73b0c6497cb0e23b220d323fbbb4cb62bf084e4f696cfc66c |
| Typed-absence adoption | Explicit constrained operator request committed September26 17:28:40.443267Z and independently read back; [primary record](r5-new-account-password-observation.md) retains scope, principals, failures and separate real-entry gate |
| Prior forward adoption | `r5ae0025`→`r5ri0026` changed only the authorized revocation-intent function body; that behavior remains in r5na0027 |
| Controlled joint closure | September26 closed startup09:58:51.276967Z; previous joint worker exited10:00:00Z; SQL global/A false, manifest/five grants revoked, held/active/unfinished/unknown0 |

[Account error acceptance](../contracts/identity/phase_6g_r5_account_error_semantics.md) retains the earlier r5ae0025 receipts and failures; [joint acceptance](joint-live-acceptance.md) owns the later forward repair and live run. Source delivery, production adoption and current Git documentation head remain distinct.

The later [evidence utility correction](r4-joint-evidence-utility.md) changes saved generation notes and presentation without changing schema or runtime policy. [Current handoff](../../PROJECT_HANDOFF.md) owns its exact material CI and permitted normal deployment observation; the joint-live rows above remain dated evidence.

## Access, sessions and security service

Public registration and research are closed at the September26 R5 closure observation. Registration is false/version6 from17:52:02.966664Z; Auth0 Disable Sign Ups was independently reloaded as checked, and the Render public-signup flag was restored to false. The two database-open intervals total9m9.108496s; the second close missed its announced17:52 target by2.966664s, retained as a timing deviation. Global research remained closed, spent_units35581400 with held/active0. Account B is disabled with `disable_preserve_data`; no deletion or restoration is implied. Account A's earlier archived history was **5/5 active slots**. The later, separately user-authorized [report disposition](report-disposition-2026-09-25.md) removed all five through the product UI and refreshed to **0/5** on2026-09-25. The later authorized September26 joint saved root `report-39872cccfe7c` and read back **1/5**. Neither observation creates future execution authority. Expired custody alone does not create capacity.

Adopted V2 is **30-minute idle / four-hour absolute**, with five-minute purpose-bound sensitive authentication. Independent password-change revalidation is required, uses 600-second observations and application-wide eligibility. The continuing security allowance is **3,000 Management GETs / 24 token requests per UTC day, eight in flight, one-second GET and token permits**. These are security-service limits, not research/source/model credits.

[Independent revalidation](../contracts/reports/phase_6g_r5_independent_revalidation.md), [capacity](../contracts/operations/phase_6g_r5_public_test_capacity.md) and [V2 implementation](../contracts/identity/phase_6g_r5_session_usability_implementation.md) distinguish default/old-schema compatibility from explicitly adopted production policy. Installation alone never activates policy.

Synthetic PostgreSQL notification-loss acceptance passed within its recorded scope. **Production notification-loss causal isolation is NOT RUN**; no 15-minute worst-case guarantee is established. [Typed absent observations](r5-new-account-password-observation.md) passed code/synthetic acceptance, r5na0027 production installation/explicit adoption and one real no-reset first entry on September26. The trusted new binding produced a confirmed absent observation and ordinary same-owner V2 session, empty history and no cost-owner row. The [September26 entitlement/token record](r5-post-trial-entitlement-and-token-lifetime.md) verifies the actual Free subscription/trial countdown, adopted base-feature inclusion and Management API configured lifetime86,400s. Its separately approved original-A sign-in confirmed actual `expires_in=86400`, `scope=read:users` and `token_type=Bearer` at2026-09-26T23:17:59.787695Z; ordinary logout and task-tab closure completed by23:19:51Z. Cache deadline is86,399s from monotonic request start, subject to process lifetime; full-day reuse was not tested. One token POST is evidenced by the strict-success marker; one exact-A GET follows from the confirmed original no-retry path, without an independent counter/trace receipt. Retain24 token/3,000 GET per UTC day. Exact post-trial Attributes/verification-OTP/recovery/template composition remains open. The metadata hook adds no request, endpoint or policy; material f56d5ce passed CI36264347916/job108466036957 and normal Auto-Deploy dep-das1enavcj2c73af6c90 was observed Live, with research-closed startup2026-09-26T19:06:32.055667Z. One GET/second cannot clear100 stale users within ten seconds. Retain the two earlier credential incidents and this slice's separately documented migration-password exposure/author-reported rotation; remaining copies/history are unknown, not erased.

## Error and recovery semantics

Typed callback failures reach fixed 401/503 HTML; success remains 303 with post-commit cookies. Sensitive 409 confirmation preserves ordinary sessions. `GM401` classification uses SQLSTATE. React explicitly offers Sign in/status Retry and clears private state on 401 without replay. The three no-store headers remain shared policy.

Earlier production acceptance observed readiness204 and empty callback401. The September26 ordinary A login separately succeeded; its automatic authorized revocation-intent read returned200/empty under `r5ri0026`. No pending or same-binding expired intent now means empty after existing checks; CSRF, invalid identity/session and binding conflicts still refuse, with no automatic revocation. This does not uniquely prove the cause of the earlier production403. Production503 injection and every error's CDN behavior remain unproved. Current schema has no supported direct downgrade; only separately approved forward repair/recovery applies.

## Hosting and cost

October6 [idle cleanup and deployment filtering](idle-visual-cleanup-and-deployment-filter.md)
records saved/reloaded Render documentation filters and unchanged checks-gated
Auto-Deploy/paused Blueprint. The existing USD7 instance is retained. Separately
user-authorized Neon history is now seven days (17:46 UTC console readback), with
Launch/0.25–1 CU/five-minute autosuspend unchanged. This is not a restore drill
or a measured bill. Auth0 email success is user-reported manual testing. The
r6vs0048 expiry scheduling interface was subsequently adopted in a separate
user-authorized window, independently read back18:17:35Z. SC17 and all106 prior
function definitions remain unchanged; the new restricted catalog is recorded
in the primary receipt. No business-row read/write or capacity change occurred.
The initial failed connection and fresh retry authority are retained there.
A fresh18:26:13Z console observation showed the production compute SUSPENDED;
this is bounded actual autosuspend evidence, not an exact-five-minute SLA.

The approved [September28 Node alignment](render-node-alignment.md) changed the
existing Render NODE_VERSION override from24.14.1 to24.21.0. Deployment
`dep-dasujsvpn0mc73a54oa0` from efd270b is Live; logs selected24.21.0 and reported
research-closed startup04:17:16.975721Z. HTTPS readiness returned204/zero/no-store
at04:17:55.7203875Z. This closes the Node mismatch with system/project/CI; Auth0
Action Node22 stays independent. It does not refresh other production evidence.

The adopted platform is one **USD25/month Render 1c-2g instance** (1 CPU,
2 GB), one worker, with the existing Neon database and unchanged pool owners.
October18 17:19 UTC independent Dashboard readback confirmed the selected plan,
price and one instance on srv-daj0dkm7bikc73aac6g0. The original service was Live
on dd23c712 via Auto-Deploy dep-dbafn6e7bikc73ejllqg; the newer52510cab main commit
changes documentation only. This supersedes the earlier USD7/0.5 CPU/512 MB
current-hosting statement, not its dated measurements or other service settings.
The reconstruction reference now declares1c-2g. No configuration was saved or
Blueprint synchronization performed in this review. Workspace Pro/autoscaling
is separate and remains unadopted. The [capacity proposal](queue-fairness-capacity.md#product-queue-proposal--october18)
owns proposed admission changes; no twenty-account hosted capacity is accepted.
Common static caching and readiness were adopted in the
[performance acceptance](../contracts/operations/phase_6g_r5_1_render_performance.md).
Its 30-second platform setting is dated evidence. The current code's 25-second
Uvicorn timeout bounds request waiting, not the full application shutdown.
The [configuration runbook](deployment-documentation-maintenance.md#independent-render-configuration--current)
owns independent Dashboard/API management, original-service readback and the
field-scoped change/recovery procedure. The shutdown receipt above owns the
separately adopted300-second allowance. Free sleep describes the earlier
deployment or separately applicable free components, not this paid service.

[GPT-6 Luna execution and ledger migration](../contracts/operations/phase_6g_gpt6_luna_migration.md) is completed within its bounded acceptance. Historical model prices, usage and operations are immutable. Global and account-A accounting represent the same spend and must not be added. Sustained research, future pricing, abuse policy and wider quality remain open.

## Reports, joint and local compatibility

The protected system shares five active slots across all applicable families; roots and children consume the same capacity and there is no automatic eviction. Local filesystem report-only16/16 and explicit-root held-data maintenance5 operations/four capabilities are separate compositions, not protected route counts or hosted support guarantees. [Legacy backend retirement](legacy-backend-retirement.md) removes the old30/30 workbench and exclusive generation/capture CLI after frontend retirement. Formal report CLI and held-data read/delete, old formats and custody duties remain. Two canonical offline report CLI paths remain a separate verification contract.

Joint's fourteen-section family, six streams/five provider groups, durable source grants/permits and C17 are implemented. One controlled Hollow Knight root was saved under a fresh manifest and five grants, with six acquired streams,46 facts/36 claims and PARTIAL coverage. Nine sections have substantive content; five are insufficient. Original Generate body/enum remain unavailable; full evidence, wider quality and public source-use acceptance remain open. Research was closed again at that September26 observation; the separately adopted private membership above supersedes that current-access statement. Old `combined` remains IGDB + Wikidata only; ten families are not ten suppliers. Old twelve-section reports and price/critic annexes are not retroactively joint reports.

Single-source process-local restrictions are not durable joint grants; joint implementation does not retrofit persistence to every old source path. [Joint readiness](joint-live-readiness.md) retains the original preparation; [joint acceptance](joint-live-acceptance.md) records the separately authorized bounded execution.

## Derived research publication

The September27 [GameMarketLens PDF slice](gamemarketlens-research-pdf.md) adds
protected POST export for saved joint reports, with a deterministic publication
model, embedded licensed fonts and a killable single render worker. It preserves
canonical JSON/Markdown, slots, model usage, fees and schema. IGDB presentation
assets retain their bounded adapter. The September28 [saved-report visual slice](saved-report-visual-live-acceptance.md)
adds standard configuration/resource wiring and independent durable Web/PDF
claims, verified through normal protected entry, task PG and mocked HTTP. At that September28 observation the
production default was closed with no image key/client/provider lookup. The later
private-access policy above admits bounded automatic imagery for its new reports;
this does not reopen the old exact admissions documented below.
The separate visual extension preserves base r5na0027; the explicitly approved
one-active-admission index was adopted September28 11:46:40Z. Runtime13aab01,
CI36414461804/job108902138905 PASS, remained unchanged for the final separately
approved12:50-13:50Z attempt. Real IGDB14593 Web imagery passed both languages/all
three themes without refetch. One718302-byte/28-page PDF matched the actual response
receipt's length/SHA on new Known Folder disk; every page was viewed. The author
explicitly accepted the visual result. Both preparations' Twitch cleanup was
confirmed; earlier attempts' failures/missing receipts remain historical unknowns.
All three admissions are closed with both uses consumed and old receipts unchanged.
The selector is absent, shared IGDB key names retained, and Signed out/zero Blob
images were observed. Final restoration `dep-dat6c8rtqb8s739usukg` from13aab01
succeeded, Environment updated, closed startup13:06:10.172953Z/service Live13:06:13Z.
The credential process and task tabs ended. The primary record separates exact
request/byte evidence, initial login-counter gaps, unrun native gates and finite
private-file custody; this does not close full R4/R5/R6 or public acceptance.
A subsequent explicitly approved September28 follow-up used one new Web1/PDF0
permission under r6sc0028. Actual automatic first display and cache reuse passed;
the cache receipt added zero provider requests. Five presentation POSTs returned
404/200/200/404/404, including closed automatic/manual denial. One preparation
used token/validate/revoke1 each, metadata1/CDN3,279623 received image bytes,
confirmed Twitch cleanup. No new PDF/research/report; canonical displayed bytes
matched. All four admissions are closed; the last retains Web consumed/PDF unused.
Restoration dep-data80k9v7es73b51bbg from9394738 was Live with research-closed
startup2026-09-28T17:30:24.882872Z. Selector absent/shared key names retained,
normal logout/Signed out/Blob0 and RAM credential release17:31:24Z were observed.
The [follow-up record](security-contract-visual-automation.md) retains initial
trace truncation, unavailable response bodies and the distinction between receipt
hashes, actual image decode and original DOM serialization. That production
acceptance used finite process memory. The later [private cache implementation](durable-saved-report-visual-cache.md)
adds independently catalog-admitted v2 PostgreSQL persistence. Its separately
approved September29 adoption upgraded only the visual catalog to2354ec8e…;
physical r6sc0028/frozen gml-security-v1 stayed unchanged. Exact A/Hollow Knight
Web1/PDF1 preparation and new-instance cache reuse passed; two28-page PDFs were
inspected page by page. Configuration deployment dep-datingek1f9s738e7g00 from
f0c2545 and one same-source restart retained research/global/signup closed;
latest startup03:13:46.970014Z. The four prior admissions stay closed. The new
exact admission/private bytes were initially retained to2026-10-02T16:00:00Z,
with both claims consumed and acquisition ending September29T03:57:40Z.
Final cache-acceptance readback03:25:35Z matched both pre-restart hashes; normal
logout/Blob0/RAM release03:26:10Z passed. The author subsequently approved early
termination: one operator close committed04:39:58Z and independent04:40:24Z
readback proved closed=true, both payloads NULL/0 bytes, unchanged configuration
and claims. All five exact admissions are now closed at their respective recorded
observations. The [exact cleanup/readback record](saved-visual-cache-cleanup.md)
owns this receipt and configuration closure; its post-cutoff CLI/one-shot expiry
remain implemented. No runtime/catalog/deadline change, report deletion, or
WAL/backup/download secure erasure is implied by cache NULLs.
Local resource measurements are not a Linux production SLA. Current handoff
keeps material CI and later source/deployment observations separate.

## R6 presentation implementation

The delivered [whole-site R6 slice](gamemarketlens-website-redesign.md) adds the
GameMarketLens React/Tailwind/Base UI presentation, original brand assets,
finite public route/static validation and an independently admitted private
image bridge. Its initial joint PDF v4 supports saved complete/partial/no-image
editions with fixed vector page decoration. The [interface follow-up](gamemarketlens-interface-preferences.md)
adds bilingual presentation, themes and PDF v5's fixed wordmark/two-decimal
prices. Those initial slices had bounded synthetic acceptance; the separately
dated real Web/PDF/cache acceptance and early closure are recorded above.
The [reader-facing v6 follow-up](reader-facing-research-pdf.md) uses typed prose,
complete evidence mappings and exact-value appendices. Its September29 no-image
rendition from unchanged real originals has29 inspected pages and explicit author
reading/native-link acceptance. This is bounded offline acceptance; it does not
refresh production evidence or reopen image admission. The [current handoff](../../PROJECT_HANDOFF.md) owns exact CI
and normal deployment observations; public access and wider acceptance remain
unclosed.

## Custody and unclosed work

The [custody register](custody.md) owns exact retained objects/deadlines; [the complete responsibility register](responsibilities.md) owns A–I, seven workstreams and R1–R8 navigation. Real owner export, full account closure, current recovery, continuing research/source public use, dependencies/browser/native support, three nondevelopers/four games and exact Release acceptance remain open within their applicable scope.

G17AH remains the sole 34-row/DA authority. DA/6a/6b/W8 are not wholly closed. G17AG amended-byte final regression remains **OMITTED BY USER — NOT PASSED**. Generic proof scheduled=0; no sixth generic native proof is scheduled. G18I changes demo applicability, not historical outcomes.
