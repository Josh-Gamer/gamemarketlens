# Phase 6G — R5: Password-Change Notification and Bounded GMI Session Safety

## 2026-09-24 UTC — independent read and controlled V2 adoption

The approved [independent revalidation continuation](../reports/phase_6g_r5_independent_revalidation.md)
adds separate exact-user Management observations, fixed 600-second freshness,
and an atomic required-compensation/V2 transition. Notification receipts retain
their original provenance and four-function receiver. A provider read or Action-
caused refusal alone does not prove production lost-notification causality.
Production actions and continuing service budgets received the exact confirmation
in that record. The2026-09-24 continuation installed r5ir0022 and adopted V2
with required compensation. Its separately approved A/test resets have their
own evidence and custody; the accepted historical reset below was not repeated
implicitly. The production notification-loss causal case remains NOT RUN.

## 2026-09-23 UTC — approved usability successor contract

At that checkpoint the author approved the separate [research session usability and independent
revocation contract](phase_6g_r5_session_usability_contract.md): ordinary idle
30 minutes/absolute four hours, sensitive real authentication within five
minutes, committed-event denial at the next protected operation, direct
application-session revocation, and independent lost-notification compensation
as a public priority. Its 15-minute target is unverified. Under the proposed
successor, a continuously active old session may retain its remaining four hours
if that independent protection is absent. This is contract approval only. Production remains active on
`r5-fresh-auth-300-v1`; no new API, background task, plan upgrade or production
policy transition is included. Multi-source report continuity is an equal,
parallel priority. The following accepted R5 evidence remains unchanged.

## 2026-09-23 UTC — private production wiring and bounded live acceptance

This dated continuation supersedes the candidate-only production status below;
the original implementation and synthetic results remain historical. The author
separately accepted the persistent global effect of `r5-fresh-auth-300-v1`:
every applicable session has D no later than trusted auth_time + 300 seconds,
and ordinary configuration rollback cannot safely restore older sessions.
This is a permanent product behavior until a separately approved forward change.

Production already had `r1lm0018`; no migration or R1/R4 policy transition was
replayed. A separate constrained `gmi_password_receiver_r5` LOGIN, independent
32-byte HMAC secret and Auth0 Action secret were provisioned without exposing
their values to the agent. The existing Post Login C1, formal connection and
native recovery mail were preserved. The independent
`gmi-r5-post-change-password` Action version 1 was deployed and bound only to
Post Change Password. Render candidate configuration was deployed after one
bounded connection-timeout correction: receiver connect ceiling 2 -> 5 seconds,
URL connect_timeout=5; TLS, privileges, eight-second receiver budget and
fail-closed behavior remained. The earlier failed candidate and local two-second
timeout are retained as failures, not live acceptance. The compatible Render
29-route graph was observed Live on runtime `cf8e443` after the approved
pause/drain and activation sequence. The single operator transition activated
`r5-fresh-auth-300-v1`; no automatic deactivation or rollback was attempted.

The formal 2026-09-21 registration test identity was used. A disabled B identity
mistakenly used during preparation was refused by GMI, with no new binding.
The author completed password recovery in the native Auth0 UI. Four real reset
successes occurred across the original and separately approved repeat windows:
the first reused the original password, so the author requested a distinct
password; the second established a changed-password fresh login; the third
timing repeat lacked an exact pre-deadline HTTP result; the fourth closed that
evidence gap. Each extra reset and its fixed window was separately authorized.
The fourth recovery used one initial email OTP and no Resend. Provider
accepted/delivered status from a safe single-message endpoint was not observed;
author receipt, UI completion, Action delivery and database receipt are distinct
evidence levels.

The fourth notification receipt was `applied`:
Auth0 reset text 07:17:14.378Z, GMI decision 07:17:14.799863Z and monotonic
cutoff 07:17:15 UTC. Two independent old sessions for the same owner had
trusted auth_time 07:14:25/07:14:41, natural D 07:19:25/07:19:41 and no explicit
logout. Both were valid when the notification committed. Before either D,
protected `/api/v1/reports` requests returned HTTP 401, and the UI subsequently
became Signed out. The anonymous `/api/v1/session` check returned HTTP 200 by
design. This proves the notification cutoff, rather than natural expiry alone,
blocked those old protected requests. The prior third-round UI observation
remains unproven on its own. The author then logged in with the fourth new
password; the fresh session was the same owner, auth_time 07:20:39 > cutoff,
Saved reports 0/5, and was normally signed out.

Final read-only control check: password policy active; research disabled;
spent 32454700 usd_nano unchanged, held 0, active 0, unsettled operations 0;
four receipts for this owner in the accepted live windows. No game source,
model, report, research allowance, account creation or paid operation was added.
Live paid in-flight settlement and provider delivery telemetry remain untested.
Keep the active receiver, Action, matching secrets and Render configuration:
removing them would break the active policy. Long-lived service secrets and
database audit/cutoff records are distinct from task-owned private test receipts;
the latter remain under author custody until 2026-09-26T16:00:00Z without
automatic cleanup. Earlier synthetic and CI evidence remains separate from
this live proof. Existing Reviews/backup Sep25, ITAD Sep27, registration mail
Sep28 and GPT-6 task receipt Sep30 custody remain unchanged.

## Approved boundary and implementation

This is a default-closed candidate implementation with offline, synthetic
PostgreSQL and synthetic account-component acceptance. It does not activate
production, upload an Auth0 Action, send mail, reset a password, create a real
principal/key, enable research, or adopt five-minute sessions as a public default.
The fixed policy is `r5-fresh-auth-300-v1`:
`D = min(original absolute limit, verified auth_time + 300 seconds)`.
It affects every session using the active policy, not only reset accounts.
Touch, rotation, cookie reissue and an old SSO assertion cannot advance D.

Production owners are the existing authentication JWT/callback/handoff/current
session and inventory modules; AuthDB gateway/UoW; protected BFF configuration,
resource graph, history/direct/continuation handlers and publication boundary;
report repositories and durable research-cost admission. New focused owners:

- `authentication/password_recovery_security.py`: framing, signature, event and
  conservative timestamp interpretation.
- `authentication/business_session.py`, `api/bff_business_authorization.py` and
  `storage/postgresql/password_authorization.py`: request-scoped server proof
  and transaction binding.
- `api/bff_password_config.py`, `api/bff_password_change_http.py`,
  `storage/postgresql/password_recovery_gateway.py`,
  `password_recovery_catalog.py` and `password_security_roles.py`: finite opt-in
  receiver, owned connection lifetime, schema and principal admission.
- `tools/auth0_post_change_password_action.cjs` and its Python offline renderer:
  independent Action, with no change to the existing C1 or Resend transport.
- `tools/password_change_receipt.py`: exact UUID/digest read-only reconciliation
  callable using an already admitted connection; no DSN/env/list/resend/GET API.

Paths above are under `backend/src/game_market_intel/` except `tools/`.
The single additive migration is
`backend/alembic/versions/r5ps0017_password_session_safety.py`, with sole
predecessor `r4it0016`. Predecessor migration bytes are unchanged. The successor
derives amended function bodies from exact immutable predecessor literals, never
from runtime-selected SQL. No startup migration/seed is introduced.

## Provider facts and transport

The [Auth0 trigger](https://auth0.com/docs/customize/actions/explore-triggers/post-change-password)
is asynchronous and nonblocking; notification failure cannot roll back an
already completed password change. The
[event contract](https://auth0.com/docs/actions/reference/post-change-password/post-change-password-event-object)
uses tenant.id, connection.id/strategy and user.user_id; user_id and
last_password_reset are optional. Missing identity stops producer delivery;
missing reset time stays null. Correlation ID is not a trusted unique event ID.
Actual tenant field availability, precision, trigger paths and entitlement still
require later live acceptance. The producer creates a transport UUID/time only.

[Fresh authentication guidance](https://auth0.com/docs/authenticate/login/max-age-reauthentication)
requires validating signed auth_time; prompt=login alone is insufficient.
The [Action limits](https://auth0.com/docs/customize/actions/limitations) were
reviewed; this implementation uses only Node crypto/https, a single ten-second
request, no dependency addition, retry, redirect, mail or detached request.
Timeout/error closes the owned request/socket before settlement. No event or
exception material is logged. Deployment literals are rendered without key bytes;
the future Action secret name is `GMI_PASSWORD_CHANGE_HMAC_KEY`.

Only `POST /api/v1/auth/password-change-events` is added. The signature binds
domain/version, POST, exact path, fixed origin, key ID, integer send time, UUIDv4
and raw-body SHA-256. Canonical fields have bounded unambiguous ASCII encoding;
the signature uses lowercase HMAC-SHA256 hex and constant-time comparison.
The independent 32-byte key uses canonical base64url without padding. Signing
freshness is inclusive ±60 seconds; it does not extend D.

The receiver rejects query/root-path/target mismatch, duplicate headers/JSON keys,
unknown fields, invalid types/lengths, unsupported compression/transfer framing,
browser cookie/auth headers and bodies over 4096 bytes before business SQL.
Headers are bounded to 32 entries/8192 bytes; body reading has a two-second bound.
Per process there are at most two active requests, burst four and twelve/minute.
This is finite local admission, not a distributed abuse service. Total receiver
budget is eight seconds, connect five, SQL statement five and lock two; timeout
terminates the owned async connection and task. Generic responses are 200 for
recorded results, 409 conflict, 400 invalid, 429 admission refusal and 503 unavailable
or inactive. No private event/owner/session/signature is returned.

## Data, issuance and business authorization

Six tables hold policy, owner cutoff, receipts, fresh-auth attempt intent,
immutable session evidence and cost-operation binding. Migration initializes
inactive. Only the constrained operator capability configures/activates policy;
notification and ordinary BFF logins cannot. A separate nonprivileged receiver
login can execute its exact finite functions. Function owners have fixed
search_path, no PUBLIC EXECUTE, FORCE RLS and minimum column privileges.
No runtime SET ROLE, dynamic SQL or application BYPASSRLS is introduced.
The synthetic export-reader test retains the existing separately authorized
export capability model; it does not provision a production principal.

Receipt uniqueness is namespace + delivery UUID. Identical digest returns the
original historical result; changed digest conflicts. Existing exact
issuer+subject mapping is mandatory, with configured tenant/database connection.
Unknown identity records no owner, subject or reset text and creates no identity
or cost row. Disabled, deletion_pending and deleted users stay unchanged.
Raw reset text supports UTC with up to nine decimal places; numeric comparison
retains that precision. Fresh auth_time must be strictly greater than
ceil(reset time). Equal/older events are stale. Missing, malformed or more than
60-seconds-future timestamps are unorderable; reception is never occurrence.
Same-precision distinct resets remain indistinguishable. Lost/unorderable
notifications cannot claim immediate revocation; D is the candidate fallback.

Sign-in, signup/first binding, controlled activation and same-owner reentry use
the existing issuance owners. Both navigation variants carry max_age=0 only for
the active candidate, with persisted fresh-auth intent. The JWT preserves strict
integer auth_time/iat through callback/handoff into AuthDB; bool/float/string
substitutes are rejected. Issuance checks signed times against the attempt,
iat, database clock and cutoff. The 60-second clock tolerance is not added to D.
The database trigger clamps the original expiry; immutable evidence preserves
auth_time, attempt ID, policy and D through ordinary attempt cleanup.
Rotation keeps session ID but replaces the credential digest; old proof and old
cost operations cannot continue, even if another valid same-owner session exists.

Request-local proof is built only from the server's resolved cookie digest and
session context: owner, session, credential generation, policy and D. It is never
accepted from JSON/query/capsule input. The UoW binds it transaction-locally.
History/list/detail/original/delete and root/child/regeneration publication use
their actual report transaction. Source/search entry and every model-stage
dispatch recheck; reserve freezes the operation proof rather than borrowing a
later current session. Publication refusal produces no private fallback.
Definite auth refusal is 401 with hard invalidation/no new cookie; database or
provider unavailability is 503, not a false claim of expiration/password change.
Already committed dispatch can continue remotely; valid spend still settles and
closes without restoring access. Definite pre-commit refusal remains distinct
from uncertainty after a commit attempt. Existing quotas/spend/eligibility and
report originals/lineage are preserved.

## Serialization and limits

Every affected path takes the shared policy advisory barrier; activation takes
the exclusive barrier before its policy row. Within it:

| Path | Relevant existing/new lock order |
| --- | --- |
| Notification | delivery advisory lock, receipt lookup, exact identity lookup, user row, owner cutoff/receipt writes |
| Sign-in | attempt, identity/email advisory locks, ordered identity rows, ordered user rows, user-session advisory and ordered sessions, digest/audit locks; insert/return guards recheck database clock |
| Signup/controlled first binding | attempt, registration-control advisory, identity/email advisory and binding/user locks, session/audit locks; same insert/evidence guards |
| Touch/rotation/revocation | retained user/session-set/digest order, user and current session validation, then deadline/cutoff guard |
| Read/publication/delete/source admission | owning user row, current session, evidence/cutoff and original report/owner rules |
| Reserve/dispatch | global cost row, owner cost row, user, current session, frozen cost binding; operation mutation |
| Settle/close | existing global/owner cost serialization; no fresh user authorization requirement |
| Disablement | shared policy barrier followed by its existing cost/user/session order |

The task verifier observes actual blockers through pg_blocking_pids before
releasing transactions. It covers both notification orderings for touch,
rotation, issuance, reserve, dispatch, and opposite read/publication orderings.
It also holds an observed user lock across D for issuance and next-stage denial.
These finite cases do not establish universal deadlock freedom.

No database lock is held over network, user input, streaming or filesystem I/O.
Decision timestamps are taken after relevant waits using clock_timestamp();
received time, database decision, commit confirmation, actual dispatch and response
completion are different events. A pre-expiry authorization/commit cannot retract
bytes already fetched/downloaded or promise instant cancellation. The possible
360-second bound requires the assumed clock/auth_time/checkpoint limits; it is
neither a production SLA nor a claim that all browser content disappears at D.

## Configuration and activation matrix

Candidate settings are `GMI_BFF_PASSWORD_RECOVERY_MODE=candidate`,
`GMI_BFF_PASSWORD_TENANT`, `GMI_BFF_PASSWORD_KEY_ID`,
`GMI_BFF_PASSWORD_HMAC_KEY` and `GMI_BFF_PASSWORD_DATABASE_URL`.
Issuer/origin/connection reuse the existing finite deployment configuration.
The receiver has a distinct login on the same database with finite TLS options
and connect_timeout=5. Disabled is the default and reads none of the new secrets.
These names are a contract, not instructions to set production values.

On 2026-09-23 the first Render candidate deploy `dep-daplro7lk1mc73c2ru20`
at `ac9835a` failed during password database admission. The startup log
suppressed the underlying exception; a separate read-only local receiver check
passed with a ten-second ceiling and timed out at two seconds. The approved
bounded correction raises only the receiver startup and transaction connect
ceiling from two to five seconds, requires `connect_timeout=5` in its URL,
and retains the eight-second request budget, TLS, privilege checks, and
fail-closed/no-retry behavior. Hosted acceptance still requires a new Live
candidate deployment; the failed deploy is not a timeout-root-cause proof.

| Schema / policy / configuration | Actual candidate behavior |
| --- | --- |
| r4it0016 + disabled | Original admission/session behavior, 28 complete BFF routes, no receiver/secret read |
| r4it0016 + candidate | Startup refusal; no partial enabling or migration |
| r5ps0017 inactive + disabled | Accepted original mode, no forced five-minute policy |
| r5ps0017 inactive + complete receiver | Prepared 29-route graph; event returns unavailable/inactive without receipt/cutoff mutation; no silent activation |
| r5ps0017 active + matching complete configuration | 29 routes, strict fresh auth and transactional proof |
| Active + disabled/missing/mismatched configuration | New startup refuses; already borrowed old graph and old SQL/read/reserve/dispatch paths fail closed at database guards |
| Entire BFF disabled | Zero BFF routes; no new resources |

The exact catalog includes 18 tables, 32 functions and three triggers, with SHA256
`9ab639d4ab2d78543abc97216016d04c1498fceeadc8b875b539dbb76f4cf9a5`.
ITAD/report-family/cost/disablement admission adopts this actual revision.
No fake r4 revision or partial historical fingerprint is used. Minimum owner
export includes cutoff, owned receipts, session basis and cost bindings without
credential hashes or unknown-owner receipts; no new full-closure claim follows.

Future production activation must quiesce/drain old processes and in-flight
network/output work, restrict principals/entrypoints, migrate with an approved
data/custody/window plan, deploy the compatible graph, then explicitly activate.
The database barrier fences participating transactions; it cannot recall work
already authorized before activation or stored in an old process. A real old
binary deployment was not tested. Downgrade is deliberately refused: no clearing
cutoffs/receipts or restoring expired credentials is represented as lossless rollback.

## Acceptance and retained failures

Local ownership: worktree venv/editable imports, affected Ruff/type checks,
focused offline tests, real JS parity, exclusive loopback PG18.6 and actual account
components through an injected synthetic transport. Material CI owns the complete
backend, Linux/win32 src+tests typing, canonical seven-path offline CLI, frontend
test:all, protected build/production loader and applicable extension gates.
Exact CI/delivery and any bounded auto-deploy observation belong to
[handoff](../../../PROJECT_HANDOFF.md); an older green commit is not this material's pass.

Accepted local evidence:

- Affected Ruff format/lint: 75 Python files; focused win32 mypy: 65 files.
  The standalone account smoke TSX also passed explicit strict TypeScript checking.
- Latest eight new/affected security suites: 109 passed, including execution of
  the actual JS producer. Earlier focused groups: 223, 95 and 51 passed (overlap,
  not an additive total). Existing direct/continuation/metadata failure assertions
  now enforce 503/no private fallback and correct 401 behavior.
- Ten existing migration-head test files adopt r5ps0017/17 revisions while retaining
  immutable predecessor hashes and full linear-chain checks: 63 passed. A test-only
  mypy invocation lacked source resolution; the affected src+tests command above
  passed65, with no typing-rule change.
- The six existing account/transport/F.1/F.2 frontend files passed99.
- Final fresh task PG attempt14: 34 named gates passed, including actual r4
  admission before migration, least privileges, inactive/active policy, observed
  bidirectional races, cross-D waits, real receiver connection/JS socket termination,
  exact receipt inspection, actual minimum export reader, non-restoration of all
  unavailable statuses and attempt cleanup preserving evidence/history.
  These 34 test gates are not G17AH's 34 release rows.
- Synthetic browser smoke uses actual App/AccountSession/Provider/styles through
  `frontend/tools/r5-account-smoke.*`. Expiry followed by explicit action clears
  private draft/content; check shows signed out; 503 says unavailable; restored
  service alone does not retry. Explicit fresh sign-in returns a blank workspace
  without research replay. This is component/browser fixture evidence, not
  BFF/TLS/Auth0 or native Chrome 200%/file-picker/download acceptance.

Initial failures remain excluded: wrong version-table/outcome fixture assumptions;
reused synthetic digest and missing synthetic global cost policy; multiple-base
exception constructor error (fixed directly at RuntimeError); missing test
authorize_source seams; production publication DB failure falling back to private
bytes (now 503); configured inactive graph/static policy mismatch (bounded fix);
a receiver resource test missing its fixture-only TLS setting; export helper
using dataclass replacement for a Pydantic object; and final state helper's
ambiguous SQL parameter type (explicit cast). No assertions were removed.
Attempt12 rejected the old fingerprint after SQL wrapping: comparison showed
only whitespace in five function bodies, all other metadata identical, then the
reviewed constant was updated. Attempt13 passed 32 gates before the fixture
SQLSTATE42P08; attempt14 corrected that fixture and passed all 34.
The earlier interrupted/hung fixture run and 838/839 intermediate result are not
full passes. Windows temporary-directory ACL issues were handled in approved
execution using new task directories. One exact-edit new-anchor check failed
after an intended removal; full file/diff inspection confirmed the removal,
and the helper now validates uniqueness before writing. No semantic change was
hidden by formatting or blanket retries.

The first material CI run35780781282 at ade8229d56c08f163f7a03afaf4ad4d0e241beb5
failed with39 failed/8204 passed/2 skipped; later CLI/frontend/build/extension
steps were skipped and are not accepted evidence. It exposed stale exact-field,
catalog-bound, SQL-mock and precommit-error expectations, plus a real eager
psycopg import violating disabled-factory zero resource IO. The correction loads
the async driver only when applying a notification. Focused rerun also exposed
an authorization query outside the session-summary adapter's safe SQL error
translation; it now shares the existing error boundary. Both guard and projection
failures retain privacy-safe errors. Tests explicitly retain owner-filtered reads,
lock ordering, no private response on publication failure, durable/uncertain
capture distinctions and legal settlement/close. Field assertions now include
the actual immutable auth-time/policy/generation evidence. No skip, timeout,
retry, workflow or classifier setting was changed. SQL/migration/PG catalog and
frontend product bytes are unchanged by this correction; full PG/UI acceptance
was not repeated for these two bounded Python changes. Corrected local acceptance:
747 tests across17 affected/adjacent files, Ruff16 and win32 typing249 passed.
The first focused correction retained three failures (two result-shape expectations
and the SQL translation defect); its replacement is the747-test pass. Corrected
CI and Git status are recorded in the handoff.

All test keys/accounts/operations/reports are synthetic. Docker was initially
stopped after the cross-day continuation; the existing installation was started
without installation/configuration changes. Task containers are stopped;
failed containers and repository-external synthetic evidence are retained.
The task fixture browser tab/server were closed. No private old custody directory
was read. No production migration/SQL/grant/Action/secret/provider/source/model,
mail/reset or real report operation occurred.

## Usability, future acceptance and continuing obligations

The candidate can interrupt ordinary drafting, browser handoff, generation and
reading. Synthetic cases prove extraction spend remains after synthesis denial;
completed model work is not published after revocation; a lock wait crossing D
cannot issue credentials or authorize the next stage; subsequent reading/history
access requires explicit reauthentication. F.1/F.2 preserve settlement and do not
auto-login or replay old research/capsules/paid operations. This interruption cost
is intentional candidate behavior, not a UX defect repaired by extending D.
Human value and acceptable frequency remain a product decision.

Future activation separately requires product acceptance of frequency, real Auth0
fresh-auth/event/entitlement evidence, secret/principal custody, migration/window
and rollback limitations, real reset/failure/cost settlement and closing acceptance.
There is no new queue, worker, polling, TTL, cleanup or Management API platform.

Fresh custody reference 2026-09-22T20:19:59Z precedes Reviews
2026-09-25T16:00Z, ITAD 2026-09-27T16:00Z and registration mail
2026-09-28T16:00Z. This comparison does not extend, clean or schedule them.
Identity/session/attempt/audit and new security evidence have separate custody;
unknown receipts are minimized and retained without a new automatic deletion rule.

Historical registration overall PARTIAL, unobserved formal Resend status,
first closure failure/timeout, unknown deployment root cause, immutable C1 and
Free OTP entitlement limits remain. Reports4/5 and child PARTIAL remain;
four Neon operations are UNABLE TO VERIFY, condition C ended, old recovery copies
are unavailable, and no equivalent backup/PITR is accepted. D1-D4 were user-deleted;
baseline/final-files have unknown independent deadlines and are not reconstructed.
R1-R8, seven workstreams, three nondeveloper/four-game target, seven old families
plus ITAD, IGDB+Wikidata-only combined, five shared slots/no eviction/no default
positive quota/no BYOK, legacy opt-in and unscheduled ProjectPG all remain.
G17AH is the sole 34-row/DA authority; DA/6a/6b/W8 are not closed.
G17AG amended-byte final regression remains OMITTED BY USER — NOT PASSED.
Generic proof scheduled slices=0; existing v0.9 tag/Release unchanged.

Delivery uses a local feature branch, direct fast-forward main and main-only push,
then one compact handoff/history status correction and native/direct/GitHub readback.
No PR, remote feature branch, tag or Release is part of this slice.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
