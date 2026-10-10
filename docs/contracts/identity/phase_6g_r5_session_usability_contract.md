# Phase 6G — R5: Research Session Usability and Independent Revocation Contract

## October10 approved idle60 successor

The current Goal approves V3 `r5-research-idle3600-absolute14400-v3`: initial
and qualifying-activity idle expiry use3600 seconds, bounded by the same immutable
four-hour D. This supersedes only the V2 1800-second idle target for newly issued
V3 sessions. Existing V2 sessions keep their stored policy and deadlines.
Five-minute fresh/sensitive authentication, independent password revalidation,
revocation, account isolation and passive-read rules below remain mandatory.
Passive polling and credential rotation do not extend either deadline.

Implementation, SC24/SC25 compatibility, separate activation and acceptance are
tracked in [idle60/recovery](../../project/session-idle60-recovery.md).
Approval and candidate support are not production adoption; the
[runtime baseline](../../project/runtime-baseline.md) owns that evidence.
The product's30-minute limit has its own budget and acceptance, independent of
this session change. The dated V2 rules below remain the exact legacy policy.

## 2026-09-24 UTC — independent revalidation continuation

The separately approved [independent revalidation implementation and adoption
record](../reports/phase_6g_r5_independent_revalidation.md) adds exact-user Management reads,
a 600-second observation limit and persistent fail-closed adoption. It preserves
the V2 deadlines and sensitive five-minute rule below. Production migration,
credentials, ongoing budgets and V2 adoption were separately confirmed in that
record. At22:57 UTC on2026-09-24, production atomically adopted V2 with
required compensation; the matching graph subsequently reached Live.
The earlier active-V1 statements below are historical checkpoints.
Synthetic or finite live acceptance does not establish a provider visibility SLA
or a 15-minute end-to-end guarantee.

## Approved direction and implementation status

The author approved this original contract during the
[OpenCritic live acceptance](../sources/phase_6g_r4_opencritic_critic_evidence.md).
Ordinary research uses **30 minutes idle and four hours absolute**; sensitive
operations require **real authentication within five minutes**. This is an
approved target with a separately approved
[default-unactivated implementation](phase_6g_r5_session_usability_implementation.md).
Production `r5-fresh-auth-300-v1` remains active. This contract alone grants no
background task, Auth0 grant, plan upgrade, credential or production transition.

The [existing R5 record](phase_6g_r5_password_session_safety.md) retains its
implementation, active policy and limited live acceptance. Its five-minute
fallback cannot be claimed for the proposed four-hour successor.
The independent [joint-report implementation](../reports/phase_6g_r4_joint_report_implementation.md)
originally used the active300s proof. The separate R5 implementation adds versioned
I/D admission to its existing source/cost/publication owners without opening production.
[OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
distinguishes idle from absolute expiry and calls for application-specific
tradeoffs. The durations here are the author's product decision, not an OWASP
certification or a vendor guarantee.

## Ordinary research session

Implemented, default-unactivated policy identifier: `r5-research-idle1800-absolute14400-v2`.
For issuance time t and verified signed authentication time a:

- Absolute deadline D = min(t + 14400 seconds, a + 14400 seconds).
- Initial idle deadline I = min(t + 1800 seconds, D).
- Admission requires database time strictly before both I and D.
- An admitted, explicit user operation advances I to
  min(database activity time + 1800 seconds, D).
- No touch, rotation, cookie renewal, source/model stage or SSO refresh advances D.
  Already expired sessions cannot be revived.

Qualifying activity includes explicit search, selection, Generate, history/report
opening and individual-original retrieval. Passive session-status requests,
tab continuity checks, progress rendering and timers do not manufacture activity.
No mouse/keyboard tracking or heartbeat is introduced. Browser time is display
only. Existing five-minute last-seen coalescing must not shorten the promised
30-minute idle interval to 25 minutes; authoritative activity and audit write
coalescing need separate treatment.

Fresh login continues through actual OIDC attempt/callback validation, signed
auth_time/iat, issuer/audience, nonce/state, identity binding and current cutoff.
The short fresh-auth attempt admission limit remains distinct from the longer
research session. An old SSO assertion does not establish recent authentication.
Explicit new authentication issues a new session; it never rebinds an earlier
paid operation. Ordinary research and report reads require the valid ordinary
session plus their existing scope, budget, capacity and owner checks, without
five-minute step-up for every action. Long-running work remains subject to I/D.

## Sensitive operations and direct session revocation

Recent authentication means a server-verified auth_time within 300 seconds,
bound to the same owner, current credential generation, requested purpose,
exact target and a finite one-use intent. Recheck it inside the mutation
transaction after acquiring the relevant locks. A client timestamp or boolean
is not proof. Failed/cancelled step-up performs no sensitive mutation and never
automatically replays paid work.

Apply this requirement to the existing other-session deletion and revoke-all
operations. Ordinary current-session logout remains available immediately.
Session rotation retains its ordinary authorization and immutable D. Future
account closure, identity/security changes and full-owner export need their
own recent-auth implementation contract; this document creates none of those
routes. Explicit report deletion keeps its existing owner and confirmation
semantics and does not become account closure.

### What exists in the application

Source review at material `af61ff16` confirms:

| Existing surface | Actual result |
| --- | --- |
| GET /api/v1/sessions | Lists the current owner's application sessions. |
| DELETE /api/v1/sessions/{session_id} | Revokes one selected other own application session; retains the current cookie. |
| POST /api/v1/sessions/revoke-all | Revokes all active own application sessions, including the current one; clears the current cookie. |
| POST /api/v1/auth/logout | Signs out the current application session. |

The UI says “Revoke this other session” and “Revoke all my sessions.”
There is no separate bulk “all others while keeping this session” operation.
These are GMI application-session actions, not proof of logging every device out
of Auth0 or deleting already downloaded data.

The path is
[AccountSessionBoundary](../../../frontend/src/AccountSessionBoundary.tsx) /
[accountSession](../../../frontend/src/accountSession.ts) →
[BFF session routes](../../../backend/src/game_market_intel/api/bff_session_http.py) →
[session_revocation](../../../backend/src/game_market_intel/authentication/session_revocation.py) →
[auth gateway](../../../backend/src/game_market_intel/storage/postgresql/auth_gateway.py).
The existing G16V SQL functions lock the owner/session set, validate the current
credential, update revocation state and audit in a transaction. R5 wraps them
with its policy lock and password-session guard.

A user who completes genuine authentication with the new password should be
able to invoke those direct application revocations without waiting for the
Post Change Password notification. The code path has no notification-receipt
precondition. This is a source-level capability finding, not a new production
test of “notification deliberately lost + new-password login + revoke.”
That exact scenario remains required synthetic/finite live acceptance for the
successor. No real revocation, password reset or Auth0 API mutation was performed
to write this contract.

## Committed events and missing-notification risk

A password-change or revocation event already received and committed must deny
the old session on its next protected operation. Longer ordinary timeouts cannot
weaken the monotonic cutoff, owner state, credential-generation or transaction
checks. Preserve independent Action/HMAC/receiver ownership, exact identity
mapping, replay/order handling, four-function receiver privileges, read-only
catalog admission and the five-second connection/eight-second total budget.

**Under the proposed successor, until independent compensation is verified,
a continuously active old session can survive for its remaining four-hour
absolute lifetime when the notification is lost.** Thirty-minute idle expiry
does not bound an attacker who stays active.
A late committed event may shorten that interval. Neither repeated delivery of
the same notification nor querying only local GMI state is an independent signal
that a password changed at Auth0.

## Independent compensation: public-product priority

A 15-minute detection-and-denial interval is an evaluation target, not an
implemented guarantee. The investigation must establish an independent supplier
signal and the full interval through GMI's committed cutoff. It must account for
provider update visibility, cache age, scheduling/admission timing, request
latency, 429/outage behavior and transaction races. A successful HTTP read alone
does not prove a worst-case bound.

Public official documentation was read on 2026-09-23 UTC; no Management API
business call, token creation, tenant change or account enumeration was made.

| Candidate or condition | Verified documentation | Remaining boundary |
| --- | --- | --- |
| Exact-user profile read | [Get a User](https://auth0.com/docs/api/management/v2/users/get-users-by-id) documents GET /api/v2/users/{id}, field selection, and last_password_reset as a date-time. | Candidate independent signal only. Verify actual connection coverage, missing/null semantics, visibility after each relevant password-change method, exact granted scope and tenant availability. Do not infer a 15-minute bound. |
| Search for changed users | [Auth0 Support](https://support.auth0.com/center/s/article/User-Search-and-last-password-reset) states last_password_reset is not searchable. | Do not design compensation around a guessed search query or enumerate the whole account. |
| Auth0 session management | [Official session guide](https://auth0.com/docs/manage-users/sessions/manage-user-sessions-with-auth0-management-api) documents read:sessions/delete:sessions for specific or all user sessions; Enterprise plans; deletion is asynchronous/eventually consistent. | Auth0's session layer is distinct from GMI's. No Enterprise entitlement, immediate GMI revocation, or use of these endpoints is established here. |
| Free rate reference | [Free policy](https://auth0.com/docs/troubleshoot/customer-support/operational-policies/rate-limit-policy/rate-limit-configurations/free-public) currently lists Management API burst 2 and sustained 2/second. | Public reference, not a fresh measurement of this tenant's plan, available headroom or effective endpoint quota. |
| Paid self-service reference | [Essentials/Professional policy](https://auth0.com/docs/troubleshoot/customer-support/operational-policies/rate-limit-policy/rate-limit-configurations/essentials-professional-b2b) lists Read Users burst 40/sustained 500 per minute; other limits also apply. | Not approval to upgrade or proof that the project has this plan. |
| Token and request budgets | [Management tokens](https://auth0.com/docs/secure/tokens/access-tokens/management-api-access-tokens) separates token quotas by audience; [rate policy](https://auth0.com/docs/troubleshoot/customer-support/operational-policies/rate-limit-policy) also depends on API, endpoint, tenant and subscription. | Verify exact existing app/grant, credential custody and actual plan/quota before implementing calls. A token quota is not unlimited API capacity. |

One attempted public “retrieve users by ID” guide URL was unreadable; the current
Get a User reference was accessible. No immediate-consistency or all-connection
guarantee is inferred from that failed read.

Prefer evaluating a narrowly scoped exact-identity supplier check before adding
infrastructure. Its implementation, invocation strategy, cache/failure policy,
request budget and finite acceptance still require a concrete approved slice.
No polling, scheduler, new API, grant or plan purchase is authorized here.
If the provider cannot support the target within the adopted plan, report the
specific alternative/cost and retain the four-hour limitation.

## Business authorization and implementation owners

Keep the existing server-only owner/session/digest/policy/deadline proof.
Source admission, each model dispatch, publication, history, originals, deletion
and regeneration must validate current I/D, credential, owner and cutoff in the
owning transaction. Legitimate already-incurred usage still settles/closes after
expiry or revocation; uncertain dispatch retains unknown occupation.
Do not return a private report after failed authorization, refund spent usage,
borrow a fresh session for an old operation, or introduce a third model stage.

The separately approved implementation coordinates business_session, oidc_handoff,
current_session, session_rotation, mutation guards, BFF transport/UI, PostgreSQL
issuance/activity/intent functions and strict catalog fingerprints. Existing
report/cost transactions continue to own admission and settlement. Legacy defaults
are not substituted for a missing or expired versioned proof.

Additive r5su0021 follows r4jg0020; production remains at r4oc0019. No old
migration is edited and startup performs no migration/seed. Old report families,
cost policy, five shared slots, receiver admission and narrow privileges remain.
Existing v1 sessions/evidence/operations keep their original policy and deadline;
they are neither extended nor reinterpreted.
Version-aware code must handle valid predecessor rows while v2 issuance remains
disabled until an approved production transition; normal v1 issuance continues.
Transition requires fresh authority, exact catalog/deploy compatibility,
recovery arrangements and no unresolved paid operations. Rollback cannot restore
old tokens, cutoff or spent.

## Required successor acceptance

Use controlled clocks and synthetic PG for I/D just-before/at/after boundaries,
activity versus passive checks, renewal/rotation, predecessor sessions, sensitive
proof expiry/purpose/replay, and both transaction orderings around revocation.
Include real components for new-password authentication followed by direct
other-session revocation with notification absent, without claiming Auth0 live
password acceptance from mocks.

Independent compensation needs separate evidence of supplier semantics and plan,
lost-notification detection, staleness, 429/outages and worst-case denial timing.
Preserve paid usage settlement/unknown, publication privacy, owner/family/slot
isolation, current route inventory and receiver startup compatibility.
Full applicable CI and separately bounded production acceptance remain required.
The implementation record owns completed bounded local evidence and subsequent CI;
this contract itself supplies no production-policy Pass. Independent compensation
and separately authorized production acceptance remain unverified.

## Parallel public-product priorities and preserved scope

Treat both as high-priority public-product work:

1. One Generate report using all adopted, permitted and identity-bound sources,
   including Wikidata, with explicit requested/acquired/missing coverage. If one
   of five sources is ordinarily unavailable, use the other four; if two are
   unavailable, use the other three, provided the joint contract's minimum
   identity/evidence requirements hold. Never manufacture evidence when none
   remains. Authentication, identity conflict, budget/unknown and publication
   failures retain their own stop semantics.
2. Usable research sessions plus direct revocation and independently verified
   compensation for lost password-change notifications.

Neither priority waits indefinitely for the other. The approved
[joint-report contract](../reports/phase_6g_r4_joint_report_contract.md) now fixes family,
version/scope, source permissions, minimum evidence and deterministic partial
behavior, with professional media and prices as first-class report sections.
Existing combined remains IGDB + Wikidata. The independent
[account semantics contract](phase_6g_r5_account_semantics_contract.md) reuses
G16H's lifecycle register and records the callback401/503 implementation gap.
Joint and session implementations have their own bounded records; the account
contract remains a separate candidate. None adds a provider request to completed
OpenCritic acceptance or switches production R5.

B remains disabled, not closed/deleted. Generic login rejection and accurate
401/503/account-lifecycle copy remain a separate UX task. No existing report,
custody deadline, backup, v0.9 tag/Release, sole G17AH 34-row/DA authority,
G17AG OMITTED BY USER — NOT PASSED status, A–I obligations or R6–R8 scope changes.
The three-nondeveloper/four-game target remains.
