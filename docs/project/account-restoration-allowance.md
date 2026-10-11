# Phase 6G R4 — Ordinary account restoration and administrator allowance

Role: implementation and acceptance record, October 11, 2026 UTC.
Scope: the user-approved restoration of existing account B and management
allowance acceptance, before bounded obsolete-runtime compatibility convergence.
This record does not close the remaining A–D Goal.

## Starting authority and bounded implementation

Native worktree dependency-security-repair, branch codex/account-b-restoration,
starts at pushed main 9afe696816f7d2e4be2a8ef53783e3bf29c93b78.
SC27 production, controlled-policy revision 1, two execution slots, USD7 Render,
V3 sessions, preserved unknown fees and closed public registration are the
predecessor. Earlier SC27 status CI38152316412/job114508116090 passed its
documentation scope; it is not acceptance of this new implementation.

The existing B identity was found unblocked in Auth0 but disabled in the
application, with revoked sessions and no paid-cost owner, enabled private
membership or long-term exemption. This dated observation is not a fresh
production preflight. No raw identity, credential or report body belongs here.

SC28/r4ar0059 adds one operator-only restoration function and one append-only
receipt table. It binds a disabled ordinary account to its original disablement,
unchanged row timestamp and exactly one verified external identity. A human
operator's provider-safe observation must be at most ten minutes old, within a
maximum thirty-minute execution window. The receipt records that attestation;
it does not claim that SQL queried Auth0. Restoration never revives sessions,
research eligibility, private membership, exemption, administrator permission,
old work or fees. Existing entitlement-bearing cases refuse this narrow path.

The request identifier is idempotent. Replays return the historical receipt,
including after a later disablement, without changing the account again.
Password coordination, global configuration and the cost row precede the user
row. The operation requires closed, idle admission and bounded operator timeouts.
A fresh login is required after restoration.

## Verification selection and deployment order

Local owners: the new restoration SQL/catalog/migration, exact SC28 consumer
admission, migration graph and operator compatibility. Focused migration and
resource/catalog regressions, changed-file static/type checks, and a fresh
PostgreSQL18.6 restricted-role migration rehearsal are required. Native cases
cover rollback, exact old-data preservation, expiry/CAS/identity/security
refusal, append-only audit, replay after redisablement, lock contention, and
SC27/SC28 application startup. Full applicable offline suites and dual-platform
typing belong to the actual material CI; they are not rerun locally by default.

No UI layout changes are proposed. Hosted acceptance must use the actual
management account search/selection and ordinary-account allowance form,
verify an independent receipt and owner notification, and check ordinary
management access refusal. No source or model generation is part of the test.

The compatible application must deploy and remain healthy on SC27 before any
SC28 production migration. Migration installation restores nobody. Before
production work, prepare the exact PITR/idle/identity/state checklist and finite
execution window. An uncommitted migration rolls back to SC27. After SC28 commits,
retain compatible code; do not deploy an SC27-only binary. Restoration reversal,
if actually required and authorized, uses the existing audited disablement API,
never deletion of audit or revival of sessions. Allowance changes are day-scoped
and must preserve usage/fees; a correction uses the existing audited CAS path.

## Current evidence

Focused local feedback passed 155 migration-head, account-disablement,
application-resource, owner-allowance, password-catalog and security-contract
cases. Changed-file Ruff check passed; final formatting/type checks and native
acceptance are recorded separately below. Complete local suites are NOT RERUN -
CI-owned; no previous CI substitutes for this material change.

Isolated preparation captured the exact SC28 metadata hash
b4b6290e501d540daa26e8274462341473be4cbf42c4980f8bbca9cfe4c16235:
94 tables,729 columns,1399 constraints,194 indexes,236 policies,168 functions.
Capture alone is NOT migration acceptance. The first captured definition was
superseded after adding expiry rechecking following the observed account lock.

Original failures retained:
- Native1 stopped before restoration: the old direct-insert fixture hit the
  password revalidation guard (P0002). It was replaced by the real function-only
  sign-in path using an offline Management mock; no security guard was disabled.
- Native2 stopped during fixture sign-in: it supplied an absent-reset response
  although that isolated predecessor still required a numeric observation.
- Native3 stopped in the same fixture's strict timestamp parser: the numeric
  timestamp used +00:00 instead of the required Z wire format. The fixture now
  uses the existing validated wire format. No production issue is inferred.
- Initial lint/format feedback found long/compact fixture lines. A changed-file
  locator also mishandled Git's relative untracked paths; it was corrected to
  resolve both inventories from the root. Required checks remain gates.
- Earlier literal-edit postconditions failed where the replacement retained its
  old prefix; readback proved the intended bytes and context was corrected.
  The edit helper now rejects that overlap before writing.

- Native4 reached SC27/SC28 startup but the schema-only fixture lacked the
  operational cost-control singleton. Explicit inert control and closed-trial
  records now establish the tested preconditions.
- Native5's live-session setup attempted to un-revoke a revoked session and was
  correctly rejected by password_session_update. The replacement obtains a fresh
  session through real guarded sign-in, creates only the synthetic disabled-bit
  anomaly, verifies refusal, and repairs it through audited disablement.
- Focused typing initially found inferred module-selection/export errors in the
  operator adapter; an explicit ModuleType annotation fixed them without changing
  catalog selection. A later new fixture line exceeded88 characters; only the
  adjacent string-literal layout changed after the native pass.

Native6 passed on fresh PostgreSQL18.6: restricted SC27-to-SC28 migration and
exact rollback, prior rows preserved, installation restores nobody, eight
principal metadata checks, SC27/SC28 application startup, eleven catalog
mutations refused, seven prohibited principals, eleven invalid identity/window
inputs and ten security/entitlement refusals. Restoration/audit failure rollback,
observed owner-lock deadline expiry, concurrent replay exactly once and replay
after redisablement passed. Old sessions and all unrelated data were preserved.
All provider/model/production calls in these cases were zero. Original native1-5
failures remain above. Final changed-file Ruff check/format passed36 files;
focused typing passed19 source files. The passing native definition is unchanged
by the subsequent formatting-only string concatenation.

## Concrete production and hosted checklist (not yet executed)

- Complete applicable material CI and confirm its SC27-compatible binary Live
  before a maximum30-minute adoption window. Recheck current seven-day PITR
  availability; record restoration capability rather than claiming a restore test.
- Fresh read-only checks must match SC27/r6cp0058 and its exact catalog,
  controlled-policy revision1, daily5/8/USD10, automatic/manual review enabled,
  V3 sessions, current fees/holds and two slots. Model/source queues, request
  journals and automatic/manual review leases must be idle.
- Recheck B's exact stable identity, verified email, provider-unblocked state,
  unchanged disabled ordinary row and original audited disablement. Reject
  entitlements, grants, active sessions or conflicting state. Provider observation
  must be at most ten minutes old at restoration, not reused from earlier notes.
- Preserve original admission, close it, visibly suspend the compatible Render
  service and atomically install r4ar0059. Independently verify schema fingerprint,
  permissions, policy and prior-data fingerprints; migration alone restores nobody.
- Execute exactly one idempotent B restoration with the restricted operator,
  then independently verify its receipt, active ordinary status, revoked old
  sessions and unchanged identity, fees, grants, exemptions and other accounts.
  No connection secrets or private identity text are written to the repository.
- Resume the compatible service, verify health and restore original admission.
  Through the existing management UI, select B and preview a UTC-day successful
  report limit increase5-to6; keep paid attempts8 and riskUSD10. Apply once only
  after matching the preview, independently read the receipt, and verify B's
  notification/updated allowance plus ordinary management denial after fresh login.
  This increases an allowance; it generates no report and consumes no model fee.
- Before commit any failure rolls back. After schema commit retain the compatible
  SC28 binary; no down-migration or old-only binary. If an authorized account
  reversal is needed, use audited disablement; if an allowance correction is
  needed, use its audited CAS interface. Never delete receipts or revive sessions.
  An unexpected result stops dependent adoption steps and remains recorded.

Actual material CI, production adoption/restoration and hosted ordinary-account
allowance acceptance remain **NOT YET PASSED**. No B production mutation,
allowance increment or paid generation ran in this slice. After safe delivery,
the next approved slice is bounded obsolete-runtime compatibility convergence.
