# R4 - Retained Real-Report Backup and Isolated Recovery Acceptance

2026-09-16 UTC. **Accepted; isolated verification resources cleaned up.**
This run recovered the retained Hades report through a native Neon copy in the
same project. It adds no product code or production failover capability.

## Authority and retained object

Starting main was `d93910c32838c08bc8567520cebaa4aab680812c`, tree
`6bc1af46dc0f20dd6ba14e43526dd9900fe6ae3d`, sole parent/accepted runtime
`943fc5e9d495d28f1b20d560a7e7a143ed3b2e1e`. Native/direct/GitHub reads agreed;
the assigned and main worktrees were clean. Render service
`srv-daj0dkm7bikc73aac6g0` remained Live at `dep-dal42q3ncjis73bhrumg` and that
runtime material. Its observed 08:46:26.249928Z startup was closed, with null
policy/ends_at and SDK 2.54.0. No deployment or restart was requested.

All resources below belong to project `spring-water-72485860`; the database is
`gmi_portfolio`.

| Object | Exact ID / parent | Final disposition |
| --- | --- | --- |
| Production source | `br-square-heart-armkku0s`; endpoint `ep-restless-night-arv3aoeu` | Unchanged |
| Backup `r4-report-backup-20260916t095411z` | `br-snowy-credit-arlislu6`; parent `br-square-heart-armkku0s` | Retained, no compute, no automatic deletion |
| Backup's transient compute | `ep-dry-pond-arkfu19g` | Deleted before creating the verification compute; no checker connection |
| Check `r4-report-restore-check-20260916t100230z` | `br-mute-fire-aryjoore`; parent `br-snowy-credit-arlislu6` | Deleted after acceptance |
| Verification compute | `ep-gentle-frost-ark0ghkk` | Fixed 0.25 CU minimum/maximum for acceptance; deleted first |

Backup custody ends **2026-09-22T16:29:28.551199Z**. The author must dispose of
that exact backup at the fixed deadline; this run creates no cleanup automation
or extension. The retained branch is not WORM or immutable storage.
Old R2 `br-empty-cloud-ardwji9z` was not connected, changed or deleted; its separate
2026-09-22T00:13:59.317150Z deadline remains. Local original artifacts were not read.

The current Console automatically created a primary compute and exposed no
no-compute creation option. The author explicitly amended the resource limit:
two new endpoints cumulatively, at most one retained at a time, removing the
backup endpoint before creating the verification endpoint. Two new branches were
created exactly once. Both used current committed data plus schema, not historical
T0 or schema-only, and Auto-delete Never. The parent chain was read back.
Console creation times were 09:56:35Z for backup and 10:04:32Z for check, converted
from its Asia/Shanghai display at second precision; no microsecond recovery point
or parent LSN is claimed.

## Accepted material and identity conditions

Four author-private, repository-external files implement fixed read-only SQL,
three-phase orchestration, masked in-memory input and focused tests. They reuse
the existing report validator/repository, owner-bound UoW, three startup admissions,
role contract and fixed cost-catalog fingerprint. No migration or cost command,
including `research_cost_command(..., inspect, ...)`, was called.

The accepted aggregate SHA-256 over those four files and eleven repository source/
migration owners was
`750eec7c17b48a06e60475ec438dd7960873ea152561a568bc79d223b0725bdd`.
Final offline focused verification passed **37/37**, including forbidden SQL,
wrong target/parent, bytes/metadata/child/ledger/role failures, masked input,
secret-safe errors, failure stop behavior and the amended compute cleanup guard.
Synthetic tests are not platform or live admission evidence. Product full suites,
new synthetic PG, browser account/HTTP, 200% and download gates were not rerun.

The author confirmed only approved project data and controlled A/B bindings,
with no concurrent generation, fee configuration, deletion or schema change.
Native copies include database, role and identity/session/audit/cost state beyond
one report; no raw rows, credentials or artifacts were exported to disk.
Existing audit, operator and three distinct runtime logins were privately entered.
The actual migration login was excluded using version-table ownership and the
canonical membership contract. Audit full visibility was established; runtime
roles retained RLS and their existing restricted admission contracts.

Connections used exact direct endpoints, `verify-full`, the existing trusted CA,
explicit READ ONLY, row_security on, and finite connect/statement/transaction/idle
timeouts. PostgreSQL 18.6 and revision `g18m0014` passed. The source direct host was
`ep-restless-night-arv3aoeu.c-4.us-west-2.aws.neon.tech`; the check host was
`ep-gentle-frost-ark0ghkk.c-4.us-west-2.aws.neon.tech`. No pooler, SET ROLE,
FOR UPDATE, table lock, grant, schema change or production SQL write was used.

Two initial preflights remain failed evidence. The first incorrectly required
backend `pg_stat_ssl` to prove client TLS. Subsequent libpq observation confirmed
client TLS with verify-full while backend SSL was false. The next overly broad
schema-owner membership test rejected an ADMIN-only creator edge. The corrected
check proved no SET/INHERIT edge and a different actual migration login; it did
not grant privileges or exempt migration identities. All three early connections
were rolled back and closed before the final material ran.

## Real acceptance

| Phase | Completed UTC | Connections opened / closed / rollback | Stable objects |
| --- | --- | --- | --- |
| source-before | 09:53:52.104082 | 10 / 10 / 10 | Baseline accepted |
| restored | 10:09:38.960625 | 12 / 12 / 12 | Equal to source-before |
| source-after | 10:12:52.038939 | 10 / 10 / 10 | Equal to source-before |

All 32 final-run connections and engines were released, with zero commits and
zero checked-out connections. Private credential processes were stopped afterward.

- Active parent `report-20e565687637`, Hades / IGDB 113112, generation 0, retained
  its scope, descriptor, timestamps, ownership, root/parent and validated metadata.
- Original JSON: **48423 bytes**, SHA-256
  `3ffeaf0523ccc50a9c4c1b8373c777cc94ad21200eb64fa9b15c14cdc7cd9178`.
  Original Markdown: **18147 bytes**, SHA-256
  `ee4c0cfdf7c3a415291d5aaa37beb6ad94ecfdd22da28731d061c70f031913fb`.
  These were original BYTEA, not regenerated exports.
- Child `report-5e0ac2c0bf74` remained a `user_deleted` tombstone with lineage,
  no artifact and no active/reconciliation read. Deletion did not mean row absence.
- Full ordered report/artifact, all three cost-table and stable A/B identity/user
  summaries matched in all phases, as did selected application catalog/ACL/RLS/
  policy/function/role/membership/revision projections. Cost fingerprint stayed
  `c8a4779ac4b7c459b2cd6cf9138d23dcd572bb3a43245f6d392420494839e433`.
- Policy `r3-hades-igdb-luna-2026-09-15-v1`, model `gpt-5.6-luna`, global/owner
  spent **2954580 usd_nano**, held **0**, active **0**, global disabled and owner
  ineligible were preserved. Both operations retained settled stages, closed state
  and released slots; the ledger was not reset to old R2 empty-table expectations.
- Three independent runtime admissions passed on the restored target. Actual
  authenticated owner-bound UoW let A read and validate the parent; B received
  `PersistenceNotFound` and its list omitted A's parent. This is repository
  isolation evidence, not a new browser login or HTTP 404 assertion.

Dynamic session rows, authorization attempts, audit rows and identity last_seen_at
were not compared as equal-time snapshots. This is not byte-for-byte acceptance
of all copied session data or external Auth0 tenant configuration.

## Cleanup, capacity and later recovery

Endpoint deletion and the empty-compute state were read back before deleting the
exact verification branch. The branch then disappeared from the list, while the
backup's parent, Never expiration and empty-compute state were verified again.
An initial branch-delete click was blocked before execution by automatic review
for missing authorization; the original explicit cleanup clause and exact passed
target evidence resolved it. Only one branch-deletion submission executed; no
cascade, alternate channel or production rollback was used.

Free capacity before/after showed branches **2/10 -> 3/10**, compute
**2.15/100 CU-hrs**, storage **0.03/0.5 GB** and transfer **0.02/5 GB**.
No payment, upgrade or new billing arrangement occurred. Metering may lag/round;
exact incremental consumption is unavailable. Real data was copied and cloud
resources were consumed, even though those usage displays were unchanged.

A later operator must obtain fresh authorization, confirm the custody deadline,
exact retained ID and full copy scope, and verify current budget/capacity. Create
an isolated child of that backup with one minimum compute, read back its parent/
endpoint/direct host, and repeat the identity/TLS, report bytes, tombstone, ledger,
restricted-role and A/B checks using accepted source owners. Release all
connections before deleting that new test endpoint and branch. Do not reuse this
run's deleted IDs or silently extend custody. No app/keyring/session replay is part
of this procedure.

A production recovery needs separate approval and reconciliation of costs,
identities, revocations and deletions after the chosen recovery point. An old
ledger must never directly resume dispatch; research remains closed until
separately approved. This same-project supplier-held copy does not cover loss of
the whole project/account/provider, independent logical/offline backup, full
account export/deletion, external Auth0 recovery, disaster cutover, all R4, HA,
PITR precision or v1.0 acceptance.

The preceding approximately 30-second session failure remains unexplained.
R3 baseline failures/supplemental evidence and R4 isolation/privacy exceptions
remain historical evidence. Remaining family/hosted bridge, data lifecycle,
A-I, applicable G17AH/DA and R5-R8 duties are not closed. G17AG amended-byte full
regression remains **OMITTED BY USER - NOT PASSED**.

Repository delivery is restricted to this record, PROJECT_HANDOFF.md and
history/milestone_history.md in one docs-only commit, local feature, direct
fast-forward and main-only push. Documentation CI scope/final gate is separate
from the 37 private focused tests; resolve its result by the final pushed SHA.
No recursive status commit, remote feature, PR, tag or Release belongs to this run.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
