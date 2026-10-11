# Controlled policy activation

Role: implementation and adoption record. Started October 11, 2026 on pushed
main `91bd7a88d8aba1a70c25ba5d4ceeba0ecfcaa982`. SC27 production activation,
independent readback and affected hosted reads passed October11.
Account restoration and the ordinary-account allowance test remain NOT PASSED.

## Authority and scope

The user's October 11 instruction "我觉得这三个可以启用吧" approves production
activation of the frozen ordinary-account daily policy, its product-scoped
cooldown, and administrator manual saved-response/fee review. This supersedes
only the offline-only/non-activation restriction for these exact controls in the
existing Goal and [administration record](protected-administration-policy.md).
Public registration remains closed. No new model generation, provider response
GET, account grant or fee settlement is implied by toggling these controls.

The approved daily version remains `public-five-stage-2026-10-10-v1`: five
complete successful reports, eight dispatched product attempts, USD 10 risk per
UTC day; three distinct dispatched-unknown products within an hour trigger a
three-hour cooldown. Existing designated exemptions, two execution slots,
platform risk/cost limits and the Render $7 service remain unchanged.
Manual review remains purpose-authorized and reauthenticated, with its existing
four lifetime requests per stage, one-hour spacing, exact binding and verified
usage settlement. Unknown fees remain reserved. Enabling it issues no GET.

The separate earlier request to restore the existing B account and test an
administrator allowance increment remains open. Do not replace that account,
revive old sessions, infer a private membership or grant it an exemption.

## Fresh read-only observations

October 11, 14:26–14:27 UTC, existing Neon owner SQL editor, explicit read-only
transactions followed by ROLLBACK: the exact B identity remains disabled,
not deleted, verified and ordinary; zero unrevoked sessions, cost-owner rows,
enabled private memberships or designated exemptions; one disablement receipt.
Auth0 separately showed that identity unblocked. Application disablement is the
current restoration boundary. No account mutation occurred.

At the same observation, daily active_version was NULL, manual review false,
automatic review true, and active non-exempt account count zero. The earlier
SC26 adoption does not establish these new controls as enabled.

## Implementation and offline evidence

SC27/r6cp0058 installs two operator-only functions: minimal readback and a
revisioned activation/restore operation. Every mutation is actor-bound,
idempotent and append-only audited; exact stale state refuses. Daily activation
uses only the approved immutable payload and simultaneously selects its existing
cooldown. Manual review can be restored independently. Restoration to inactive
preserves usage, risk, reservations and recovery history. The older arbitrary
policy configuration helper becomes internal to this bounded operator interface.

Lock order: password policy, existing configuration advisory lock, global cost
row, control revision, daily policy, manual control. No owner/session lock or
provider IO. New changes require closed/drained admission, no source/model work,
no automatic lease and no unfinished manual request/lease. Replays return the
original receipt without reapplying its state. Legacy request UUID collisions
refuse rather than mistaking an old receipt for a new activation.

- Initial four-file Ruff check found formatting/import/line-length issues;
  corrected with literal edits, then Ruff and format checks passed. That result
  covers the component before later migration/compatibility additions only.
- Component run `gmi-policy-control-20261011-01` passed on fresh PostgreSQL18.6:
  14 permission refusals, invalid/stale input rejection, open/busy rejection,
  automatic-recovery prerequisite, full transaction rollback, replay after
  restore, concurrent single winner, global-before-policy lock observation,
  independent restore and unchanged protected data. Zero provider calls.
- Container `gmi-r6-3bcffb43a29e` stopped and retained; artifacts remain in the
  task-owned local Temp directory. This is not final migration acceptance.
- Successor preparation `gmi-policy-control-20261011-capture` captured 93 tables,
  722 columns, 1384 constraints, 192 indexes, 233 policies and 167 functions;
  SHA256 `08a43a8245026de83e835bf316821e0af0d3091ec3301d45c28f5cda944c969b`.
  Preparation is not acceptance. Its task container is stopped and retained.
- Independent migration run `gmi-policy-migration-20261011-01`, task
  ab6c2923-411d, passed actual Alembic SC26 rollback and SC27 adoption, preserved
  predecessor rows, exact metadata admission from eight principals, SC26/SC27
  application startup, 13 metadata/ACL drift refusals and the controlled-policy
  cases above, including legacy UUID collision. Result SHA256:
  f0a930ca164eac7525bf922b3fedd5af6340c801805190db65e09a0da14340d9.
  No production SQL or provider call ran; the container is stopped and retained.
- Compatible consumers cover ordinary application and management pools, password
  receiver/revalidation, raw operator reads, saved images, cost/product admission
  and discovery recovery. SC27 consumes owner allowance adjustments rather than
  treating the successor as an allowance-free predecessor; its unit regression
  exercises both SC26 and SC27.
- Final changed-file Ruff check/format passed36 files. Strict mypy passed1085
  source files. The intended focused typing path selection was empty because its
  Git pathspec was relative to backend, so that invocation used the configured
  complete target; it is recorded as such, not a focused result.
- Focused unit run had213 passes and two graph failures: the new head expectation
  omitted the existing SC26 parent assertion. Added that assertion without
  changing predecessor hashes; the affected two files then passed all9 cases.
  The final215-case focused set is satisfied across those runs. Original failures
  remain retained. Full local backend/frontend/extension suites NOT RERUN -
  actual material CI owns their applicable scope.
- No UI/wording/layout changes: existing SC26 management browser/zoom evidence
  retains its own scope; this slice requires production affected-path readback,
  not a new layout claim. No real allowance increment or manual GET is claimed.
- Documentation review: README gains stable activation semantics and this primary
  record owns the checklist/results. AGENTS, architecture/positioning/workflow
  entries and their current guides remain applicable; the relocated legacy sample
  is unchanged. No provider/report/visual or authentication contract changes.
  Subsequent Git/CI and production results are recorded below.

## Deployment and recovery plan (executed October11)

1. Freeze/test the final SC26+SC27 compatible code and applicable consumers,
   including dedicated administration, ordinary pools, password security,
   operator, saved reports and cost/product admission. Complete Git/actual CI.
2. Observe that exact compatible code Live on current SC26 before migration.
   Verify current PITR, exact migration principal, schema fingerprint and idle
   state. Record original admission and policy settings; close admission and
   stop the service for the controlled migration/configuration transaction.
3. Atomically migrate SC26 to SC27. Migration does not enable policies. With the
   restricted operator and exact expected revision/values, activate the frozen
   daily/cooldown policy and manual review; independently read back receipt,
   version, exact limits, permissions, unchanged automatic review and accounting.
4. Restore original admission and compatible service, verify real affected
   read paths. Do not default to paid report generation or manual response GET.
5. Before commit, any failure rolls back. After commit, retain compatible SC27
   code; the audited configuration operation restores the recorded inactive
   states with a new revision/receipt. Do not downgrade/delete the audit or
   revert to an SC26-only executable. Failure stops adoption; investigate before
   any separately bounded retry. Existing applicable credentials remain reusable.

## October11 production adoption and independent readback

Material fbff6bb1278537e6d4ca144f6f655b4a8fc81354 was FF-merged/pushed from
codex/controlled-policy-activation. Native fetch/FETCH_HEAD/local main/origin/main,
direct remote and GitHub connector agreed. Actual CI38149792325/job114500667035
passed12,996 backend tests with two existing skips,1450-file Ruff/format,
dual1085-file typing and both guarded offline CLI paths. Frontend/extension
steps were skipped by the backend-only classifier; their unchanged UI retains
SC26 evidence, not a new full-suite claim. Compatible fbff6bb became Live as
dep-db5qfjfavr4c73fbljd0 before production SQL.

The exact private-IPC execution helper was tested against a fresh isolated SC26
fixture. The first rehearsal lacked its translation-policy record; the second
stopped because a proof output directory already existed. Both failures remain
retained. After correcting only fixture/output setup, all seven exact phases,
invalid-target rejection and unopened-window rejection passed in
rehearsal2; result SHA256
6a14350d78434b3bc277d5b0d5d43c25b80fcd98557992286fa20b1594195a3d.
All three task containers are stopped and retained. No provider or production
call occurred in rehearsal. The validated helper SHA256 is
1c08c0d39dace0d51ccd51944968513bed8de9bcb20f37413fc787e303db1f91.

The production window opened15:17:52Z with the observed Neon7-day PITR history
available; no restore test, new backup or retention change was performed.
Controller completion times (UTC, distinct from database audit timestamps):
preflight15:19:03Z, original admission closed15:20:19Z, SC27/r6cp0058 atomic
migration15:22:45Z, independent catalog/ACL/data verification15:24:03Z,
activation15:24:58Z and independent readback15:26:26Z. Render was visibly
Suspended before migration and activation. The append-only revision1 receipt
is dedeb41c-4f00-45d7-a2f3-19d807196d99; its database occurred_at is
15:25:15.344306Z. These clock sources are not silently equated.

Independent reads verified the exact frozen UTC5-success/8-dispatch/USD10-risk
policy, manual-response-review-v1 enabled and automatic recovery still enabled.
The selected daily version also activates its catalog-verified three-distinct-
products/one-hour/three-hour cooldown. Old business/source fingerprints,
account bindings, fees, reservations and recovery history were unchanged.
The service resumed compatible fbff6bb as dep-db5qljl9fdbs73dper5g and became
Live; an independent public readiness GET returned204 with zero response bytes.
Original admission was restored and independently read15:29:58Z: active0/max2,
spent333353720 and held531144000 usd_nano unchanged. All seven controllers
exited0. The write window closed15:30:38Z. USD7, V3, public signup closure and
designated exemptions remain. No model task, provider response GET, settlement,
account restoration or allowance increment ran.

The existing application tab failed twice at Chrome focus attachment; a fresh
same-browser tab worked. The user completed ordinary login and the separate
purpose-bound management confirmation when autofill was unavailable. Hosted
readback at15:36:57–15:37:59Z (displayed server UTC) passed account selection,
incident/execution/fee/admission/timeline reads and the activated daily5/8/USD10
projection. gmltest4 remains correctly exempt. The gmltest3 unknown-fee stage
shows its USD0.265572 hold, zero occupied slots and the manual-review preview;
its missing saved response ID correctly refuses a check. No provider GET was
submitted. The old October9 report reopened with14 sections,44 retained facts,
saved English, decoded1920x1080 artwork and enabled PDF. No PDF download or new
model task ran. Existing ordinary-user denial/zoom evidence is retained at its
SC26 scope; it was not rerun. Render and management screenshot bytes are retained
as original JPEGs, not relabelled native PNG proof.

Receipt8c8c4a12 was FF-pushed; actual docs CI38151861801 passed its Markdown
scope. This follow-up supersedes that receipt's pending hosted-read status only.
The SC27 receipt supersedes SC26/current-schema and inactive-control status;
previous failures and dated acceptance scopes remain. B restoration and the
ordinary-account increment test are still open. The user's next-order amendment
requires bounded obsolete-runtime compatibility consolidation after that test
and a safe delivery point, before resuming the rest of the existing Goal;
historical migration/data/session/fee-recovery/audit compatibility remains.
