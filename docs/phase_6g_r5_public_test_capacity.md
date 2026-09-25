# Phase 6G — R5: Public Test Capacity for Independent Password Revalidation

## 2026-09-24 UTC — approved implementation; production adoption not authorized

The author approved an independent capacity slice for approximately 100 daily
active users, averaging two hours of use per day. Finish the preceding controlled
R5 adoption first, then implement, simulate, verify and deliver this slice.
Public registration, real Auth0 pressure tests, purchases and capacity-policy
production adoption are not authorized. Before external adoption, provide exact
objects, a fixed window, continuing budgets, cost and custody for final approval.

The completed predecessor is main 8ca73f43a123f6805b8c3bd5f62bdb4addd47fe7,
tree 531e25702edea5160e9f95cc5d867f8f59649851, parent 6580aa7, with successful
docs CI 36073347967. Native fetch/direct/GitHub agreed, clean and 0/0.
The assigned branch is codex/phase-6g-r5-public-test-capacity.
Its Python interpreter/module/editable metadata/site isolation passed.
Production's last authorized SQL read at September 24 23:29:42 UTC proved
r5ir0022, V2, required=true, two owners, 320 GET / 24 token per UTC day,
closed/drained research, registration false/version 2 and B disabled.
Task credential processes exited. Accepted runtime is 0832d10, deployed as
runtime-equivalent 6580aa7 in dep-daqqltmgekts739e68cg. These are predecessor
facts, not a fresh successor SQL read or capacity adoption.

## Concrete baseline and selected implementation

At the predecessor, Python adoption and two DB constraints cap GET at 1,000,
despite the adopted 320 daily policy. Claim rejects every tenant request while
any prior request deadline + 5 seconds remains, including successful checks.
The token cache uses actual expires_in minus one second and is lost on exit.
This slice adds acquisition coordination across event loops and threads in the
same process. Required observation reuse remains 600 seconds.

Implementation owners are the Management client, PostgreSQL gateway, additive
migration/catalogs, explicit operator policy helper and their focused/PG verifiers.
Existing migrations remain byte-identical. Use r5pc0023 after r5ir0022.
Migration/configuration alone must preserve the adopted320/two-owner policy;
a separate idempotent operator update explicitly selects application-user
coverage,3000GET/24token per UTC day, max8 in-flight checks and1GET/second.
The same issuer, standard database connection and single exact verified binding
remain mandatory. Local disabled/deleted users and invalid session proofs are
never eligible. No tenant enumeration, email matching, social/enterprise/linking,
new registration or research allowance is introduced.

Application-user coverage removes only the fixed owner allowlist; it does not
turn missing/null/invalid/regressed password timestamps into success. Such users
are covered by the same fail-closed check and may still require the existing
normal recovery path before a valid supplier observation is possible.
required=true,600 seconds from durable check start,10-second total check budget,
existing I/D/fresh-auth/cutoff/settlement and fixed response parsing remain.

Same-user requests share pending work and recheck their own authorization before
success. Cross-user HTTP may overlap within eight slots; durable shared permits
are spaced at least one second apart across workers/restarts. Actual HTTP
dispatch may have scheduling jitter. Duplicates wait within the leader's
original deadline; exhausted capacity returns explicit unavailability.
There is no detached worker, unbounded queue, automatic HTTP retry, stale grace
or unknown-outcome budget refund. Committed observed/regressed results release
slots; unknown outcomes retain their bounded deadline + 5-second crash lease.

Durable70%/90% threshold records and sanitized service warning logs provide
operator visibility for GET/token budgets without a new email/Slack integration.
Unknown delivery of a warning is distinguishable from its committed threshold
record. Midnight and restart do not reset an already consumed UTC-day budget.

At1GET/second,100 simultaneous stale users require at least100 seconds to all
finish. This slice must report bounded overload outcomes honestly; it cannot
claim all100 complete inside the retained10-second check deadline. A continuous
two-hour session requires approximately12-13 observations, so100 users imply
roughly1200-1300 successful reads before failures and fragmented-return overhead.
3000 is a finite cap, not a proof that every arrival pattern is served.

## Verification and delivery ownership

Local tests use actual HTTP client/gateway code with MockTransport and controlled
clocks. PostgreSQL 18.6 acceptance passed 17 named gates: predecessor code-first
admission; additive policy/budget preservation; exact catalog/privileges; operator
CAS/replay; denied runtime writes; 100-user burst (8 admitted / 92 bounded busy);
identity/session refusals; shared one-second permits; durable 70/90% flags and
3,000 hard cap; 24-token cap; UTC rollover; eight gateway checks in 8.994 seconds
with peak HTTP concurrency 2; 20 same-user waiters sharing one GET; fresh reuse
after client replacement; 600-second expiry; 429 charged once; exhausted budget
with zero upstream I/O. Final complete catalog SHA-256 is
be048630a780d5da09682ed4732fcaad0c493c199b79fb5fd24027b25f778299
(29 tables / 292 columns / 74 indexes / 91 policies / 55 functions / 497 constraints).

Restart scenarios replace the client/cache and reconnect to the same durable DB;
they simulate process loss, not an actual Render restart or operating-system
crash. A separate client test models 25 cold starts: 24 token+GET pairs, then a
refusal with no 25th upstream request. No Auth0 load traffic is generated.

The first PG run failed finite BFF column admission (old 285-row cap); the
correction uses the reviewed 293 cap and revision-specific function set.
The second run passed 16 gates; final third run added predecessor compatibility
and passed all 17. The failed run and synthetic evidence are retained outside
the repository; every task container is stopped. The initial focused regression
run had 177 passes and six old catalog-query fixture failures. All six were
corrected without weakening assertions; the affected 66 cases passed.
Client/gateway focused acceptance and strict typing are recorded in the handoff.

Actual material CI owns full backend/Linux+win32 typing/offline CLI acceptance;
frontend/extension steps remain outside this backend slice.
Required failures remain blockers and are preserved. Direct FF/main-only delivery,
then compact status correction; no PR, remote feature branch, tag or Release.
Production adoption remains pending a separate exact confirmation even after
implementation, local acceptance, CI and normal compatibility deployment succeed.

## Auth0 Free: confirmed rights and unresolved mail entitlement

Fresh read-only Chrome evidence on September 25 around 00:36 UTC shows this
tenant has ten trial days remaining. Its team subscription lists Free / USD 0,
25,000 users and 1,000 M2M tokens, with Auth0 Database Connections and Custom
Email Provider included. Email Workflow is explicitly marked Trial; its tooltip
covers welcome, password-reset and account-verification emails. No plan, settings,
credentials or provider state were changed during these reads.

The [pricing table](https://auth0.com/pricing) likewise lists Free database
connections/passwordless, but excludes Email Workflow.
[Trial guidance](https://support.auth0.com/center/s/article/Question-regarding-the-Free-and-the-Trial-plan)
says trial-labelled features cease when Free takes over. Included external SMTP
connectivity does not establish entitlement to every hosted email workflow.
Existing Resend delivery and successful verification/recovery during the trial
prove trial behavior only. Exact post-trial verification OTP and reset-email
availability remains UNCONFIRMED; obtain explicit Auth0 clarification or separately
authorized bounded post-trial acceptance. No support message, purchase or fallback
authentication change is authorized by this implementation. Resend's independent
quota and deliverability remain separate from Auth0 entitlement.

[Verification OTP documentation](https://auth0.com/docs/manage-users/user-accounts/verify-emails)
requires Universal Login, Flexible Identifiers and Identifier First; this is
distinct from passwordless login and MFA. Its technical prerequisites alone
do not prove a pricing entitlement.
[SMTP documentation](https://auth0.com/docs/customize/email/smtp-email-providers)
requires an external provider for production; the built-in test provider's
10-email/minute limit is not the installed Resend quota.

## Token sizing and limits of the capacity target

Fresh native API Settings at September 25 00:40 UTC shows Maximum Access Token
Lifetime = 86,400 seconds for the exact Management audience. This is configured
lifetime, not a newly issued token's actual expires_in; no token POST was made.
The client caches according to each actual response, capped at 86,400 minus one
second, and exposes only numeric lifetime metadata.
[Management token documentation](https://auth0.com/docs/secure/tokens/access-tokens/management-api-access-tokens)
excludes internal Auth0 audiences from custom-audience M2M token quota. The
application's 24/day safety cap is separate from the dashboard's 1,000 figure.

At the original capacity baseline, the checked-in Render recipe selected Free;
render_entry.py explicitly runs one worker with reload disabled. The author's
subsequent paid-instance upgrade is recorded below and supersedes idle-spin-down
assumptions for the current service.
[Render Free](https://render.com/docs/free) permits one instance, spins down after
15 idle minutes, and may restart at any time. A new client loses the memory token
but reuses any durable fresh user observation; token acquisition is needed only
when a stale check actually occurs.

For each process lifetime, count the first required token and each later expiry;
sum those counts across processes, then add failed/unknown token attempts.
At 86,400-second response lifetime, a continuously busy single worker requires
roughly 1–2 acquisitions per UTC day, depending on boundary alignment. At a
3,600-second lifetime, expiry at 3,599 seconds can require 25/day. Two live workers
would each own a cache; this implementation coordinates the budget/rate globally
but does not share bearer tokens between processes.

The 25-cold-start simulation demonstrates that 24/day is insufficient for that
specific fragmented arrival pattern, even with 86,400-second tokens. Retain 24
as requested: do not claim unconditional support for every 100-DAU arrival pattern.
As an optional later envelope, 96/day covers a modeled day with one two-hour busy
period and up to 88 additional 15-minute idle/wake intervals (89 acquisitions),
plus seven expiry/deployment/failure events. This is an engineering allowance,
not a measured restart rate or guarantee against arbitrary provider restarts.
Increasing to 96 would require a separate code/constraint/policy change and
explicit adoption; this slice does not increase the token cap.

For uninterrupted two-hour user sessions, checks at 0, 600, ..., 6,600 seconds
use 12 GETs each; including an exactly two-hour final access uses 13. Thus 100
users consume 1,200–1,300 GETs before failures and fragmented visits. The 3,000
cap leaves 1,700–1,800 for those effects, not infinite headroom.
At one permit/second, a simultaneous 100-user stale burst cannot all finish
inside ten seconds. Excess users receive bounded unavailability and can later
make a deliberate new attempt; there is no automatic business replay.

[Free rate limits](https://auth0.com/docs/troubleshoot/customer-support/operational-policies/rate-limit-policy/rate-limit-configurations/free-public)
list Management 2 requests/second. One GET/second leaves nominal headroom for
token calls, but reserves nothing against other tenant consumers. Handle 429
without retry and keep committed usage.

## September 25 paid-instance amendment and accepted implementation

Material 154152ef062c9a8e11644fa948f6060208486c4d passed actual CI36079234143
(job107897210411): 8,623 backend cases passed, two existing skips, complete
543-file Linux/win32 typing, Ruff and seven canonical offline CLI paths.
Frontend/extension steps were correctly outside that material's scope.
Native Render read-back at approximately05:20 UTC showed matching Live deploy
 dep-daqscqavcj2c739pnvg0. This is compatible code delivery, not DB adoption.

The author independently upgraded the existing service to USD7/month. Native
Compute confirmed 0.5c-512mb,0.5CPU,512MB and one manually scaled instance.
Paid instances remove Free idle spin-down; restart/deployment/cache loss still
exist. With one warm worker and actual86,400-second tokens, retain24/day: roughly
1-2 routine acquisitions leaves22-23 for restarts/expiry/failures. The96/day
Free-idle model above is historical sizing, not the current recommendation.
Neon Free wake-up latency and actual supplier expires_in remain separate limits.

At05:29 UTC, before the author required a separate performance slice and final
production confirmation, the prior explicit setting-change authorization was
used to save Common static files edge caching. Production assets still sent
no-store, so no static-cache improvement is claimed. The six-file performance
checkpoint is isolated on a different local branch and excluded from this
capacity delivery. The author then required full response-header coverage or
restoration to None. Because authenticated download/redirect coverage was not
complete, None was saved and read back at05:33 UTC under that explicit fallback
authorization. No cache effectiveness or full live coverage is claimed. Further
performance production changes await final section7 confirmation. The independent
performance slice owns baseline,
measurements, cache compatibility, paid ingress and final configuration review.

## 7. Exact external adoption — APPROVED 2026-09-25 UTC

This table is the final-confirmation boundary required by the author's original
section7 and the capacity request. The author explicitly approved the complete
06:00-10:00 UTC table in this conversation on September25,2026. This supersedes
the unexecuted08:00-12:00 proposal. The original03:00-05:00 proposal had expired
without execution. The authorization includes the existing paid-instance baseline;
it grants no performance-slice adoption or additional purchase.

| Item | Exact proposed authority |
| --- | --- |
| Window | September 25, 2026, 06:00–10:00 UTC (Beijing 14:00–18:00). This advances the prior unexecuted 08:00–12:00 proposal after the author requested adoption now. Do not start if approval or readiness arrives after this window; no automatic extension. |
| Existing application | Render srv-daj0dkm7bikc73aac6g0, origin https://gamemarketlens.com, existing USD7/month 0.5c-512mb single instance/one worker. Require successful material CI and normal checksPass deployment before SQL. No configuration Save/deploy, manual restart or new service. |
| Existing provider | Issuer https://dev-te4jlf78n2vyb8mg.us.auth0.com/; Management audience is that issuer plus api/v2/. Standard connection con_pjymA3fa09Wp0T18 / Username-Password-Authentication. Reuse M2M gmi-r5-password-revalidation / ckkMTzufy1zIpC3z3NnOLWjAWAESQIKf with read:users only. No new app, grant, role, secret rotation or login method. This scope can read tenant users; application code restricts exact targets. |
| Database | Neon spring-water-72485860 / br-square-heart-armkku0s / ep-restless-night-arv3aoeu / gmi_portfolio. Fresh preflight must confirm r5ir0022, required V2, existing receipt cefdcb10-60f2-4682-90fc-1ea7b28fca48, two owners, 320/24, registration false/version 2, B disabled and closed/drained research. Any mismatch stops mutation. |
| Recovery copy | At most one branch r5-public-test-precutover-20260925T060000Z from the exact production branch; remove only its automatically created compute after branch creation and verify no compute. Extra fee USD 0 required. Copy custody ends September 25 16:00 UTC; no extension of older objects, restoration, automatic deletion or retention automation. Stop if any included object's custody is expired or unresolved. Record returned branch ID. |
| SQL migration | Existing migration principal applies only r5ir0022 → r5pc0023, once transactionally. Verify complete catalog/hash and existing receiver four/checker five functions. No new LOGIN or direct runtime DML. Migration preserves two-owner 320/24 until the following operator transaction. |
| Policy mutation | Existing operator invokes expand_password_revalidation with the fixed request/expected IDs below. At most one commit attempt; on uncertainty read the same receipt, never use a new ID. Target required=true, application coverage, 3,000 GET / 24 token per UTC day, eight slots, one GET permit/second and 600-second observations. Preserve already-spent daily usage, registration, identity/account state, research allowances and V2 security. |
| Live acceptance | Maximum 12 Management user GETs, 2 M2M token POSTs and 2 normal authorization flows, inclusive of service, manual and failed/unknown calls attributable to this acceptance. Reuse A and R5-registration-test-user only; B remains disabled. Zero reset, recovery/verification mail, OTP, resend, provider test, pressure test, source/model call or report generation. Session creation and ordinary logout are the only intended user mutations. Stop if the normal login unexpectedly requires an email/OTP step. |
| Continuing authority | All existing eligible application users on the same formal connection; no public registration opening. Separate continuing hard caps of 3,000 GET / 24 token per UTC day, including live acceptance usage; eight in-flight, global one-second GET permit spacing, finite ten-second check budget, no automatic HTTP retry. At 70/90%, durable flags plus sanitized service warnings; stale/exhausted/unknown fails closed. Do not reset daily counters at adoption. |
| Costs and unresolved rights | Existing author-selected Render base USD7/month; additional USD0. No further upgrade, overage consent or purchase. Free email workflow entitlement remains unresolved and blocks any claim of public launch readiness. A higher 96-token option is outside this proposal. Check current free capacity before creating the copy; stop if fee-free execution cannot be established. |
| Credentials and custody | Author supplies existing migration/operator credentials through a task-only masked memory window, never chat/tool output/files. Agent sees only validation outcomes. Retain at most through 10:00 UTC, then close task processes and clear task clipboard without reading it. Existing Render service secrets remain with the author/provider. New deidentified acceptance receipts and task security evidence expire September 26 16:00 UTC; prior deadlines remain unchanged. |
| Stop/recovery | Before adoption, leave the existing two-owner required policy in place. After adoption, never downgrade, restore a stale backup, weaken required/freshness, or drop credentials to recover availability. On material safety failure, this proposal includes at most one Render Suspend on the named service; preserve accounting and obtain a separately specified forward repair before resumption. Unexpected mutation, fee, identity, catalog or permission requires a narrow new confirmation. |

The exact operator call is prepared for the approved transaction, not executed:

```sql
SELECT gmi.expand_password_revalidation(
    '76662436-23fa-4b50-bbb4-92cd4e49720e'::uuid,
    'cefdcb10-60f2-4682-90fc-1ea7b28fca48'::uuid
);
```

Read back the returned receipt, coverage, required flag, daily limits, in-flight
count, current usage/alert flags, registration state and complete catalog through
the admitted operator/checker surfaces. One successful native login/protected
read per approved identity plus logout is sufficient; local simulation owns
load, expiry, exhaustion and outage behavior. No repeat of historical resets.

Production capacity adoption and public launch have not occurred. The handoff
records current implementation, Git/CI delivery and compatibility deployment;
those facts never grant the above external authority.

Documentation review updated this phase, handoff/history, README, architecture,
positioning and walkthrough. The latter two also correct inherited current
five-minute/inactive-production wording to the already accepted predecessor V2.
AGENTS.md and the sample report were reviewed without changes: contributor rules
and report schema are unaffected. New production acceptance remains separate.
Synthetic task artifacts are retained; no private provider response or credential
was added to repository evidence.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
