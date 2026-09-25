# Phase 6G — R5: Account State, Login Errors and Closure Semantics Contract

## 2026-09-25 UTC — account-error implementation

The approved [R5 account-error implementation](phase_6g_r5_account_error_semantics.md)
now supplies typed callback/handoff denial versus unavailability, fixed401/503
HTML and explicit React recovery. Success remains303. Sensitive proof failure
is409/reauthentication_required and preserves a valid ordinary session; ordinary
invalid sessions are401. Production V2 and required independent revalidation
were already adopted, with600-second observations and application3000/24/8.
The separately approved r5ae0025 migration was adopted in production on
September25 after complete CI and compatible code became Live. A new read-only
connection verified its exact catalog and unchanged policy/usage and permissions
at13:27:19Z. Only three revalidation functions gained the typed owner-denial signal;
r5pt0024 compatibility remains. Full closure and provider identity deletion are
unimplemented. Earlier findings below are dated history where explicitly marked.

## 2026-09-24 UTC — historical separate scope

The [independent password revalidation and controlled V2 adoption
slice](../reports/phase_6g_r5_independent_revalidation.md) precedes this contract's generic
account-error and full-closure implementation. Existing eligibility, 401/409/503,
ordinary logout and retained disabled-account data remain protected. This
contract is not a prerequisite for that slice's authorized production adoption
and receives no new callback page, lifecycle transition or full closure.

## Authority and scope

Original contract approval only, 2026-09-24 UTC, following the successful bounded
[OpenCritic root and closure](../sources/phase_6g_r4_opencritic_critic_evidence.md).
Source review uses main80d7249ba302e82bdc471cc658838b158f2a9092 and its accepted
runtime af61ff16. No runtime, production policy, account mutation, reset,
deletion, lookup endpoint, background task or plan upgrade is authorized here.

The existing [G16H lifecycle register, sections29–31](../../phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md#30-account-status-lifecycle)
remains the single state/lifecycle authority. This document supplies public error
semantics, actual capability findings and the bounded successor implementation.
It does not establish another account register or claim that every G16H planned
transition is implemented. The [disablement implementation](phase_6g_r4_account_disablement.md)
and [original live operation](phase_6g_r4_live_account_disablement.md) retain their
separate evidence. The independent
[joint-report implementation](../reports/phase_6g_r4_joint_report_implementation.md) extends
owned report/admission export and catalog compatibility, without implementing
this contract's callback or account-state changes. The separately approved
[R5 session implementation](phase_6g_r5_session_usability_implementation.md)
applies401/409/403/503 semantics only to its sensitive-session workflow and keeps
account eligibility checks. Generic callback303 classification, lifecycle/support
and full closure remain this separate contract's unimplemented scope.

Fresh Sep24 safe audit confirms B=disabled, action=disable_preserve_data.
B is not nonexistent, closed or deleted. Its Auth0 identity and retained GMI data
were not deleted. No fresh login/reset/lookup for B was performed to write this
contract; metadata read-back and the existing transactional implementation are
the evidence. The real prior observation that a password was reusable remains;
no password-history change or new reset test follows.

## Historical call-chain findings — 2026-09-24 UTC

The following gap inventory records the pre-implementation review. The current
failure mapping and accepted owners are in the September25 implementation record.

| Owner | Verified behavior | Boundary or gap |
| --- | --- | --- |
| [BFF authentication routes](../../../backend/src/game_market_intel/api/bff_auth_http.py) → [runtime composition](../../../backend/src/game_market_intel/api/bff_auth_runtime.py) | Authorization starts via the existing protected configured provider. Callback validates its transaction, provider result and handoff before issuing an application cookie | _callback maps non-ready outcomes to a303 restart; owned callback exceptions also restart. This can conceal an infrastructure failure as a return to the sign-in entrance |
| [OIDC handoff](../../../backend/src/game_market_intel/authentication/oidc_handoff.py) → [PG auth gateway](../../../backend/src/game_market_intel/storage/postgresql/auth_gateway.py) | Validated issuer/subject binding and existing SQL sign-in/activation functions issue a session only for an admissible active owner; R5 proof is persisted through the adopted wrapper | A provider-authenticated identity is not proof of GMI account eligibility. Email similarity is not a binding |
| Existing g16n0007/g16l0006 SQL owners | Existing-binding sign-in checks active status; activation rejects incompatible pre-existing states | No password change, email reuse or new registration may bypass that state check or automatically restore a disabled owner |
| r4ad0015 disablement transaction | Locks operation/cost/owner/user/session state, writes disabled, revokes retained unrevoked application sessions and disables existing owner research eligibility; preserves data, spent/unknown and previous revocations | Operator-only finite operation; no self-service full closure or general re-enable capability is thereby established |
| [Current session](../../../backend/src/game_market_intel/authentication/current_session.py), mutation guard, session inventory/rotation/revocation | Disabled/deleted owner is unavailable; deletion_pending has its own internal outcome; R5/current credential checks remain | Browser hiding alone is not this protection; each owning transaction still decides |
| [BFF sessions](../../../backend/src/game_market_intel/api/bff_session_http.py) | Ordinary unauthenticated bootstrap can return200 with authenticated=false. Protected operations map anonymous/invalid/account unavailable/pending to401, rejected to403 and unavailable service to503 | Preserve this bootstrap contract. Do not mechanically convert every anonymous bootstrap into401 |
| [accountSession](../../../frontend/src/accountSession.ts), [AccountSessionBoundary](../../../frontend/src/AccountSessionBoundary.tsx) and BFF decoder | Checking/authenticated/anonymous/unavailable states; hard invalidation clears the private workspace; sign-in and explicit Retry are distinct; GMI does not receive passwords | Callback restart loses useful failure classification. Transport/React must preserve a finite503 explanation and prevent any password diagnosis after a verified callback |
| Report workflow, publication/history/original/export and PG cost/report guards | Owner status, session proof, capacity, cost and publication are independently protected; disablement does not remove originals or settle/refund usage | No new B live transaction race was exercised. Exact source/model/disablement race acceptance belongs to the successor tests |

The existing account UX layout/continuity acceptance remains in
[its record](r4_account_ux_session_revalidation.md). This read-only review is
bounded to the imported path, not a whole-repository security certification.

## Selected public error contract

Use the same public message, response structure, destination and action for
unknown identity, wrong credentials, provider-blocked identity, disabled owner
and deleted owner at the same unauthenticated entrance. Do not introduce a
public account lookup, existence flag, email reflection or account-state query.
Status/redirect differences must not distinguish those account cases. Timing and
rate/admission behavior receive bounded anti-enumeration tests; this is not a
claim of constant-time behavior for Auth0 or the network.

[OWASP authentication guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
includes nonexistent and locked/disabled accounts in generic authentication
responses and warns that status/URL differences can also disclose identity.
It does not require hiding a genuine infrastructure outage as a password error.

| Path and selected wire outcome | Protected internal reason | Public English copy and executable next action |
| --- | --- | --- |
| Existing bootstrap200/authenticated=false | anonymous, invalid_session, account_unavailable or deletion_pending | “Sign in to continue.” Existing Sign in; no public explanation of owner state |
| Failed callback authentication or validated callback followed by business denial:401 | Existing provider/transaction validation result, or the closed GMI handoff reason; account state remains internal | “Sign-in could not be completed. Return to GMI and try signing in again.” Fixed Return to GMI link to `/`, then explicit Sign in; no support service is invented |
| Protected operation401 | invalid/expired/revoked/rotated session or account_unavailable/pending | “Your session is no longer available. Sign in again to continue.” Clear private state; explicit login, never replay Generate or a submitted mutation |
| Sensitive-operation409/reauthentication_required | missing/expired/wrong-purpose recent-auth proof | “Please sign in again to confirm this action.” Preserve the valid ordinary session; bind step-up to the exact owner/action/target and require explicit confirmation after return |
| Protected operation403/forbidden | same-origin/CSRF failure or authenticated authorization denial | “This action is not available.” Return to the workspace or explicitly check the session; do not disclose another owner/target's existence |
| Actual service dependency failure503/service_unavailable | provider/database/runtime unavailable, safely categorized; no raw exception | “The service is temporarily unavailable. Try again later.” Explicit status retry; no password claim, automatic paid replay or forced new identity |
| Admission429 | rate/capacity admission before authentication semantics | “Too many requests. Try again later.” Respect any valid bounded retry information; no automatic business retry |

The implemented callback correction returns finite HTML at the existing route:
401 uses the denial copy above;503 says “The service is temporarily unavailable.
Return to GMI and try again later.” Both provide only Return to GMI at `/` and
all three no-store headers. The transaction cookie clears only after target
validation; an existing ordinary session cookie is preserved. Success retains
its303/post-commit cookie flow.
No query parameter containing an owner, email, subject, raw provider error or
internal account reason is added. The page uses the same public copy across
account-state denials; provider error text is never inserted as HTML.
A safe correlation identifier may be shown for support without an identity lookup.
Infrastructure classification must be propagated as a typed outcome from its
actual owner, not guessed from exception strings. Do not classify invalid internal
schemas as a wrong password or manufacture successful authentication.

The September25 implementation record identifies the shipped error surfaces and
synthetic acceptance; it adds no support service or public correlation lookup.
Existing finite internal codes remain inside protected audit/operation records.
Any required new outcome is a versioned allowlist addition shared by backend and
decoder, with exact tests. Raw email/token/password/provider text is not logged.
Public messages do not erase the true disabled/deletion state internally.

## Effect of disabled status and recovery boundaries

Disabled refuses new GMI sessions and protected research, report reads/originals,
exports and sensitive actions. Existing session revocation and owner-state checks
apply at next protected admission, including each source/model/publication
boundary. Already incurred usage still settles/closes legally; uncertain dispatch
retains its hold. Revocation cannot erase already downloaded files or retroactively
withdraw a response delivered before the disabling transaction committed.

Password recovery changes a provider credential; only subsequent independently
validated real authentication proves a new authentication event. Neither action
changes the GMI owner state. An available email, fresh login or re-registration
cannot re-enable the old owner, link old data, restore deleted records, copy
entitlement or allocate research credit. Exact issuer/subject collision rules
and tombstones remain authoritative. Public signup stays closed in production.

Direct GMI session revocation is separate: the existing UI can revoke one other
session or all sessions including the current one. There is no “all others,
keep this session” bulk endpoint. A genuinely new-password-authenticated active
owner can use the existing path without waiting for a password-change notification;
the exact notification-lost scenario has not received a new live acceptance.

The [R5 usability contract](phase_6g_r5_session_usability_contract.md) selects
30-minute idle/four-hour absolute ordinary sessions and five-minute real
authentication for sensitive intent. It preserves committed-event next-operation
denial. The later approved production adoption is active
r5-research-idle1800-absolute14400-v2 with required independent revalidation and
600-second observations; the previous active-V1 checkpoint is historical.
Expired observations fail closed when refresh is unavailable. Production complete
notification-loss isolation is NOT RUN and a fifteen-minute worst-case guarantee
is not established. Notification retries and local reads are not independent.

## Lifecycle distinctions and verified-owner receipts

Reuse G16H's active/disabled/deletion_pending/deleted register. Do not invent a
parallel public state machine. The following are distinct operations/evidence:

| Operation | What its successful receipt can say | What it cannot establish |
| --- | --- | --- |
| disable_preserve_data | “The account is disabled. Access is blocked; data is retained.” Only in a protected operator/verified-owner receipt | Account nonexistent, Auth0 identity deleted, data erased or full closure |
| Application-session revocation | Exact session scope revoked; next protected operation denied | Disabled account, provider-wide logout or removal of downloaded data |
| Auth0 identity deletion | Exact provider identity deletion confirmed under its own authority | GMI reports/cost/audit/backups deleted |
| Explicit report Delete | Exact owned report/originals removed from active history and slot released according to the existing deletion contract | Other reports/children, Auth0 identity, audit/cost records or backups erased |
| Full closure | All required product/provider actions reached their defined terminal state, with listed lawful/approved retained categories and deadlines | Instant physical secure erase or deletion from provider internal logs/backups without evidence |

The official [Auth0 delete-user API](https://auth0.com/docs/api/management/v2/users/delete-users-by-id)
documents irreversible DELETE /api/v2/users/{id} and204 on success. This is a
documentation fact only; no token/grant, current tenant permission, delete call or
new plan was obtained. The public narrative delete-user guide rendered only
navigation in this read; the actual API reference supplied the limited fact.

Full closure remains an unimplemented lifecycle operation. Before implementation,
map every actual owned persistence domain, artifact, lineage, identity binding,
cost/usage/unknown, security/audit/tombstone and provider record to an exact executor,
dependency, verification and retention rule. Authentication and current owner
status are rechecked with locks; require five-minute real authentication,
purpose-bound one-use intent and explicit confirmation. This successor five-minute
requirement supersedes G16H's historical proposed ten-minute closure step-up;
its other planned durations are not newly activated by this document.

Use G16H's selected deletion_pending grace/cancellation design when that separate
implementation is authorized, with explicit scope and current legal/custody
reconciliation. The historical30-day grace,365-day tombstone/audit and35-day backup
proposal are not production facts and do not override this task's exact custody
dates. No scheduler or new cancellation session is created here.

A closure operation needs a durable exact-target operation ID and per-domain
outcomes: pending, confirmed, failed or unknown; authorization denial is distinct.
Local access remains denied during partial/unknown provider or data cleanup.
After uncertain mutation, verify narrowly before deciding a separately authorized
retry; never blindly repeat deletion or reactivate to recover from failure.
Unsettled cost/unknown usage must reach the approved accounting boundary without
forgiving spent or restoring sessions. Completion requires every mandatory
domain confirmed and every retained category explicitly enumerated with its
custodian/deadline/reason. Evidence must support the literal “account closed”
receipt; partial completion says which categories remain and does not say closed.
A delivered email alone is not deletion proof.

Only an authenticated owner, a purpose-bound independently verified receipt
recipient or an authorized operator sees those truthful details. A public callback
continues the generic denial. Any future receipt-retrieval mechanism requires
separate exact authentication and expiry design; no email-only lookup is added.

## Historical successor plan — 2026-09-24 UTC

The bounded error correction below is now implemented by the September25 record.
Its tests and delivery evidence supersede this original docs-only checkpoint.
Full-closure cases and live provider acceptance retain separate authority.

One bounded account-error correction reuses callback/handoff/session outcomes,
BFF decoder and current AccountSessionBoundary. Add the finite callback401/503
page and safe transition messages; retain the lifecycle register and existing
operator implementation. Coordinate the separate R5 proof changes without combining
this copy correction with account deletion, Auth0 APIs or new entitlement.

Required synthetic cases: unknown/disabled/deleted/provider-denied have equivalent
public outputs; validated callback business denial never blames credentials;
service failure remains503; bootstrap anonymous remains200; expired/revoked/
rotated401 clears private content; authenticated403 does not enumerate targets;
malicious provider errors never reach HTML/logs; pending state cannot research;
disabled sign-in/reads/source/model/publication are denied under both transaction
orderings; legitimate settlement and unknown survive; five-minute sensitive proof
and30m/4h successor boundaries; no email-based re-enable/link/credit; actual React
Sign in/Retry/confirmation paths. Full-closure fixtures must separately cover
partial provider/data failures and truthful receipts before its implementation.

Use existing authentication/session/PG/BFF/component test owners, serial heavy
gates and applicable shared frontend/build CI. None of these new successor cases
was run as runtime acceptance in this docs-only slice. Existing accepted tests and
B's original live disablement remain intact.

This work is a parallel public priority with the
[joint-report contract](../reports/phase_6g_r4_joint_report_contract.md) and R5 independent
compensation. The next account implementation is the bounded error/receipt
semantics correction; full closure and provider compensation retain their own
explicit implementation and finite live authority.
