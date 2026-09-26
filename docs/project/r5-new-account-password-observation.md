# R5 — New-account password observation

Status: approved contract increment and implementation/acceptance record,
2026-09-26 UTC. This is the slice's single primary record. Code/synthetic gates,
production installation, explicit adoption and one real no-reset first entry
passed within the distinct scopes below. Sustainable public onboarding remains
open. Exact Git delivery and actual material CI belong to
[handoff](../../PROJECT_HANDOFF.md).

## Scope and authority

Starting pushed main was `1d9d556636b39326a632a3fbf6e8c6214b69a461`,
tree `8c6eb8fd08366e14340924b6f9f0adee4f38bdaf`, sole parent
`9f57162a7acc16b3d8ba1be1847f3b8e0e26db40`. Native fetch/FETCH_HEAD,
main/origin/main, direct remote and GitHub agreed. The assigned worktree was
clean and detached at that SHA; the local feature is
`codex/r5-new-account-password-observation`. No old approval is inherited.

The author approved implementation, focused/synthetic acceptance and direct
feature → material → FF main → main-only push → actual CI → compact two-file
status correction. Production SQL/adoption, real identities, supplier business
requests, mail and recovery objects require the separate section-8 approval.

## Supplier facts and the project decision

[Auth0's profile reference](https://auth0.com/docs/manage-users/user-accounts/user-profiles/user-profile-structure)
describes a database-account password-reset date that is absent at creation.
[Get a User](https://auth0.com/docs/api/management/v2/users/get-users-by-id)
documents the exact-user endpoint and a date-time property. These facts do not
prove that every omission means the account has never changed its password.
The support-article body was unavailable during this slice's source review;
no new searchable-field claim is derived from it.

| Topic | Official fact | Archived repository observation | This design / still unverified |
| --- | --- | --- | --- |
| Profile field | Database-account reset date is absent at creation; exact-user API exposes date-time | Earlier numeric responses/failed inclusion filtering remain; this bounded live first entry durably confirmed absent | B requires trusted local binding and the strict parser; one real omission is not a universal never-reset guarantee |
| Identity | Profile and Action events are distinct inputs | Adopted native auth0 database connection and exact-user exclusion request | Sole matching non-social identity only; imported/custom/linked and uncertain history remain refused |
| Provider guarantees | No end-to-end reset-visibility bound is established here | Prior controlled reset and required-check evidence is bounded | No claim that omission proves never-reset, or that all users are protected within fifteen minutes |

The existing exclusion-based field request remains exact; earlier live rejection
of inclusion-based `last_password_reset` selection is preserved.
The bounded live acceptance below observed one normal exact-user check producing
an absent observation, durable confirmation and same-owner V2 issuance. It did
not expose or retain the raw profile. A necessary token permit was consumed, but
its numeric expires_in was not captured; post-trial email/OTP/recovery entitlement
and an end-to-end fifteen-minute guarantee remain unestablished.

The following is a normative increment to
[independent revalidation](../contracts/reports/phase_6g_r5_independent_revalidation.md):
only its unconditional treatment of an absent top-level password-reset property
is superseded, and only after the successor's explicit adoption. Null, malformed,
future, regressed, untrusted and contradicted observations remain unavailable.
The original V2, C1, verified-email, exact issuer/subject, session, cutoff,
purpose/target, privacy, cost and source contracts remain binding.

| Observation | Meaning and admission |
| --- | --- |
| A: present | Original exact numeric timestamp, fractional precision and conservative ceiling cutoff. Original monotonic behavior remains. |
| B: absent | The verified response omitted the property. There is no reset value or cutoff; this is not a never-reset assertion. Requires a trusted first binding and all checks below. |
| C: unavailable/contradicted | HTTP/framing/JSON/identity failure, null/empty/0/bool/bad time, unsupported history or conflicting local fact. Cannot establish or refresh safe admission. |

## Exact eligibility and first binding

B requires the existing trusted client to read exactly the configured issuer and
subject. HTTP200, bounded identity-encoded JSON, framing and duplicate-key checks
must pass. The sole identity must be native auth0, on the configured database
connection, with matching subject, exact boolean non-social status and no extra
fields. Linking, import, custom-database and uncertain historical accounts remain
outside this bounded compatibility path.

The existing signed OIDC/password/C1/verified-email handoff prepares the attempt.
AuthDB commits the lawful owner and identity plus a minimal first-binding record,
returning an internal `binding_ready` result with no session/cookie. The record
binds owner, identity, attempt, replay digest, proposed session and observed time,
plus a SHA-256 of issuer and subject. It is not derived from a client flag,
email auto-link, account creation time or absence of history.

After that commit, a fresh unit of work calls independent revalidation outside
business locks. Only successful durable completion and independent confirmation
permit the same prepared activation to issue its ordinary V2 session. The cookie
is returned only after that transaction actually commits. Failure can leave a
lawful bound account/attempt; it is not described as a zero-write failure.
A later explicit ordinary sign-in can reconcile it. Sign-in never becomes sign-up.

Eligibility rechecks active/nondeleted owner, verified current sole identity,
exact identity binding, adopted policy and binding chronology. Any known owner
cutoff, password receipt, persisted numeric observation/request or trusted
password-change signal disqualifies B. Pre-adoption existing accounts are not
backfilled. Unknown-identity Action notifications retain only an identity
hash and first-seen time; they cannot become a future no-history exception.

## Monotonic state and transactions

A first qualifying timestamp converts B to A and advances the original cutoff.
A cannot become B after a missing/null/regressed response. B completion cannot
overwrite present observations or clear/lower a cutoff. An unorderable trusted
Action is a contradiction even when it supplies no numerical cutoff.

The original owner lock serializes Action/completion/confirmation/business guards.
A shared identity advisory lock orders prebinding Action signals with first
binding. The same checks apply when Action commits before an in-flight GET
completes or between completion and confirmation. Identity changes and
disabled/deletion_pending/deleted owners refuse. Credential/session proof is
rechecked by the existing issuance and business guards.

Claim → committed permit → exact GET → durable complete → separate confirm remains
mandatory. An unknown claim/permit commit dispatches no HTTP; a lost completion
reply can reconcile the same request, without a new GET or renewed lease.
Unknown confirmation never returns success. Late or expired observations receive
no grace. Checks remain bounded by ten seconds and the original start+600-second
lease; they do not extend idle or absolute session deadlines.

B grants no research eligibility, positive cost balance, operator role or report.
Protected reads, sensitive intents, source/model dispatch, publication and C17
retain their original authorization. Ordinary logout and legitimate settlement
and close of already dispatched usage remain independent of a new successful GET.
There is no private fallback, automatic Generate or automatic replay.

## Schema, roles, compatibility and adoption

One additive successor, `r5na0027`, follows unchanged `r5ri0026`. Its default
adoption fields are null. Present observations retain their existing values;
absence has a distinct type and a null numeric value. Requests preserve their
original provenance. Two minimal tables store first bindings and known signals;
an index supports known-time lookup. No receipt or cutoff is invented/deleted.

Actual PG18.6 catalog SHA-256:
`e421f1de0dd076c73b0c6497cb0e23b220d323fbbb4cb62bf084e4f696cfc66c`.
Counts are31 tables/305 columns/521 constraints/80 indexes/95 policies/57 functions;
all three session triggers are read independently after migration and compared.
Complete finite fingerprints remain mandatory.

Receiver retains exactly four executable functions; checker retains five.
BFF/runtime gets no broad DML, operator privilege or new executable surface.
The internal eligibility function is restricted to the appropriate function
owner. The sole new operator function is `adopt_password_absence(uuid)`.
A minimal email_verified column read is added to the internal password owner.
RLS remains enabled and forced. Temporary migration CREATE grants are revoked.

Code supports the predecessor's original numeric wire and refuses B there.
The unchanged six-argument completion wire accepts the all-null timestamp trio
only on the new adopted schema. Startup never migrates, adopts, seeds or probes
a provider. Downgrade refuses; recovery requires a separately approved forward
repair and never deletes security history or revives credentials.

Adoption requires the exact successor, active V2, required/application coverage,
3000/24 limits and eight in flight, the constrained operator principal, closed
global research, drained global/owner work and zero in-flight checks. It changes only its own
request/time pair, is idempotent only for the same request and cannot silently
switch V2, budgets, registration or research. The approved September26 window
installed r5na0027 and explicitly adopted it, with independent read-back as
recorded below; this supersedes only the earlier uninstalled/unadopted status.

Owner exports select revision-specific columns. Old profiles remain exact;
new exports include minimal first-binding provenance and observation kind.
Digests, identity signals, raw profiles, credentials and global controls
are excluded. This is synthetic export compatibility, not real owner export acceptance.

## Verification and retained failures

Local verification uses only the assigned editable worktree environment,
network-isolated children, signed synthetic OIDC, real MockTransport clients,
function-only logins and dedicated labeled PG18.6 clusters. No production clock
override, dependency repair, test retry, weakened assertion, constraint change or
live provider request is used. Synthetic observation timestamps are aged together,
preserving exact10s/600s spans and actual session I/D.

At the pre-delivery checkpoint: the original focused parser/client/gateway/OIDC/
export set passed220 cases; additional export and migration cases passed31.
Initial strict typing passed six source/test owners; the final focused check
passed eight source/test owners. React account/error/recent-auth
checks passed24 existing cases; the corrected first-use App/transport suite passed2.
Full backend/Linux+win32 typing/CLI and shared-auth frontend/build/loader belong to
the actual material CI, not a duplicated full local run. Extension is unchanged;
a skipped gate will not be called a pass.

Final expanded task-PG acceptance passed41 gates, including the signed first
binding, B-to-A old-session/source/model/publication denial with lawful settle/
close, both Action orderings, unknown/late commits, disabled/pending/changed
identity, both revision exports, all five principals, actual C17 and durable
3000/24/eight-in-flight/one-second/10-second/600-second checks. The final affected
unit and migration set passed149 cases. Ruff lint/format passed693 files.
The original and subsequent focused counts overlap; they are not added.

All13 task-owned PG containers have stopped. Sanitized gate/catalog/export
artifacts and failed attempts remain in the task's external synthetic directory;
no directory or receipt cleanup was attempted. Browser/native/real200% were not
run: production frontend/layout bytes did not change; actual App/transport
components and the signed ASGI/PostgreSQL chain were tested separately, not
claimed as one native browser or live first-entry acceptance.

Retained failed attempts and scoped corrections:
- Material fbc4c4b / CI36251752969 / job108430968334 failed three catalog
  metadata tests still asserting predecessor query sentinels30/293/56.
  Exact successor sentinels32/306/58 now retain finite overflow detection.
  Both complete typing targets passed; later CLI/frontend/build/extension steps
  were skipped after pytest failure, not passed. The corrected material must
  receive its own complete CI. The first-use component also now asserts one
  explicit status retry remains unavailable without replay or private UI. The
  corrected metadata suite passed59 cases and the first-use component passed2;
  Ruff passed for the affected Python test. Production/migration bytes remain
  identical to the41-gate accepted material.
- Initial exact-edit verification selected an insufficient context after adding
  the eight-line type. Complete byte/diff verification and explicit author approval
  allowed continuation; no automatic restoration was performed.
- The initial environment probe used the wrong distribution name; the exact
  worktree editable-install check then passed without environment modification.
- Initial PG callback failed because the internal password owner lacked the new
  email_verified column read. The minimal grant repaired the implementation.
- A signed fixture omitted required same-origin headers and used the wrong intent
  method. Its corrected protocol passed; no endpoint rule changed.
- New gateway unit fixtures used an invalid permit envelope; corrected finite
  envelopes passed. A frontend fixture omitted the normal capacity-read route;
  its corrected response preserved the no-generation request assertion.
- The expanded signup fixture hit the existing ten-initiation/minute limiter.
  It now waits through that real minute between phases; the limiter stays intact.
- A pending-state fixture used unsupported status pending. The actual
  deletion_pending state is used; the database constraint was not relaxed.
- The added first-reset business fixture first selected policy from the
  wrong table; it now joins password_session_evidence. It also required the
  exact SessionAuthorizationRequired refusal instead of the outage fixture's
  JointStop/SQL error. Two independent simulated accounts initially shared one
  provider account reference and correctly hit the overlapping-budget guard;
  their explicit fixture references now differ. No production schema, refusal,
  budget/history or settlement assertion was weakened.
- A Windows errno22 write failed before changing bytes. Exact unchanged bytes and
  native diff were verified; the first bounded identical retry succeeded. Cause
  remains unknown, not asserted to be a sharing violation.

## Approved production window and bounded adoption

The author approved the section8 table, selected one exact private email and
allowed repeated scoped diagnosis. The original September26 16:30-17:30 UTC
window was explicitly extended to18:30 UTC. Existing origin gamemarketlens.com,
Render srv-daj0dkm7bikc73aac6g0, Neon spring-water-72485860 /
br-square-heart-armkku0s / ep-restless-night-arv3aoeu / gmi_portfolio,
the adopted Auth0 tenant/native connection/login client and existing read:users
M2M remain fixed. Only the existing gmi_portfolio_migration and
gmi_portfolio_operator logins perform migration and adoption respectively.
No subject/email/owner private mapping or secret is retained in this repository.

The approved business ceiling is four ordinary authorizations, six exact-user
GETs and two token POSTs, including failures and automatic checks. One initial
verification mail is allowed; reset, resend, provider-test, source/model calls,
new reports, positive research allowance and incremental spending remain0.
Cached tokens are valid; no restart may manufacture an expires_in observation.
New minimal receipts/mail have a September30 16:00 UTC deadline. A newly created
author-controlled zero-allowance identity, if created, has October3 16:00 UTC
custody with later explicit disposition, not automatic deletion. Old deadlines,
backup exclusions and the absence of accepted current recovery remain unchanged.

Fresh native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub
agreed on ca9ec38cdb4c61a938168fcd488cee1f78c7ce8b immediately before migration;
both delivery worktrees were clean, main/origin0/0, with no unrelated MOVED MAIN.
The normal Render deployment dep-daruqn0ae00c73aknveg was independently observed
Live at16:07:12Z, source c5034b5538258c637fa6da23c1a4324f9b0a052b,
research-closed startup16:07:10.164905Z and SDK2.54.0. This supersedes only the
prior unavailable-browser/NOT OBSERVED deployment checkpoint.

| Production step | September26 UTC evidence |
| --- | --- |
| Complete read-only preflight |17:25:46.606035Z; exact r5ri0026 catalog6589611f27b594a36ba1b7290d6c83c989d4f0b7df58b0d1b68405d1e77fef92; migration/operator principal checks, five exact runtime LOGIN memberships and receiver4/checker5 surfaces passed |
| Closed/drained baseline |required/application3000/24, max_inflight8/current0, active V2; global false, spent_units35581400, held/active0, all owner/operation work drained; registration false/version2 |
| Daily service counters |GET5/token4 before this live acceptance; these pre-existing daily totals are not requests generated by this slice |
| Single canonical migration |r5ri0026 to r5na0027 in one transaction; complete catalog checked before commit and through an independent connection; read-back17:28:18.313059Z, successor SHAe421f1de0dd076c73b0c6497cb0e23b220d323fbbb4cb62bf084e4f696cfc66c |
| Explicit adoption |one operator call, request3a17677a-9d41-4590-b1fd-31bb4d0207ce, committed17:28:40.443267Z; independent migration-reader confirmation completed17:28:52.410236Z |

Runtime membership metadata is not five new runtime LOGIN connection tests.
The canonical migration file remained SHAcee7994497227e7afeb7288030c0bd94177e571ea33c8e2370527cdaaa9abb82.
No role grants were changed for diagnosis; the approved migration retains the
receiver/checker boundaries. V2,600s,3000/24, required status, research allowance
and existing security history remain unchanged. No backup/copy/restore was created.

### Retained live diagnostics and credential incident

Two earlier connection attempts timed out before successful SQL preflight.
Credential-free probes found the local Neon hostname resolving through198.18.*;
traditional PostgreSQL SSLRequest timed out, while direct TLS passed certificate
verification/TLS1.3/postgresql ALPN. Task connections used verify-full with the
existing CA bundle, channel_binding=require and sslnegotiation=direct, supported
by [Neon](https://neon.com/blog/postgres-17) and
[libpq](https://www.postgresql.org/docs/current/libpq-connect.html).
No OS/proxy/DNS/Git setting or dependency was changed.

The first connected helper incorrectly required only five total memberships and
also counted the database owner's five administrative memberships. A bounded
catalog query showed the five actual runtime logins individually satisfy the
existing contract. The fixed helper selects those exact names and preserves all
membership/flag/function checks; no production role was altered. An owner-console
SET ROLE probe separately failed42501 and its read-only transaction was explicitly
rolled back. The owner's existing direct registration-column read/update rights
were then verified; no role impersonation or grant was used for that control.

A proposed helper with dynamic diagnostic-code loading was rejected before launch
with opaque blocked-by-policy output. It was not retried through another wrapper.
A fixed-code, narrower helper was separately accepted. Browser navigation/CDP
waits and one blocked status-tab load were retained; already submitted mutations
were reconciled from their resulting page rather than clicked twice.

During earlier console inspection the author had opened Neon Connect, and an
accessibility snapshot unexpectedly exposed the migration password. The value
was not repeated, reused or written to this repository. The author reported
rotating it and privately supplied fresh URLs. Successful current-principal
connections prove those inputs work, not that old copies were erased or the old
password independently retested. Temporary inputs stayed in their task processes;
the fixed process retained them across diagnosis/preflight/migration/adoption.
Both input listeners had exited after their original17:30 process deadline when
checked after adoption. No old helper, .env or browser storage was read.

### Real first-entry checkpoint

The exact designated email had zero GMI identity bindings before acceptance.
An owner-console CAS opened registration at17:31:29.286422Z, false/version2 to
true/version3, preserving the existing administrative changed_by marker. That
marker is not asserted to identify an active application operator. No owner,
identity, session or security observation was inserted manually.

The production React page still reported self-service registration unavailable:
the independent Render navigation flag GMI_BFF_PUBLIC_SIGNUP_ENABLED was false.
An unsaved Auth0 toggle was discarded by reload; the later explicit Save and
closure Save were observed separately. GMI was closed again at17:34:17.310984Z,
false/version4, after2m48.024562s. A fresh Auth0 settings reload confirmed Disable
Sign Ups checked. Normal authorization, exact-user GET/token, mail and new-account
counts for this checkpoint are0; provider administration/read-only SQL traffic
is nonzero. Research/source/model/report and new expenditure remain0.

The author separately approved exactly the false-to-true Render flag save/build/
deploy and its false restoration/save/build/deploy. Both used source
ca9ec38cdb4c61a938168fcd488cee1f78c7ce8b. Opening deployment
dep-das085ou01pc73e5f2b0 reached Live, with research-closed startup
17:44:07.976600Z. The formal page then exposed Create account. The second
database opening committed17:45:41.882730Z, true/version5. Auth0 Disable Sign Ups
was unchecked, explicitly saved and independently reloaded before normal entry.
No private or manufactured signup request was used.

The author completed password creation and normal email verification directly
in Chrome, confirmed a new Auth0 account and exactly one verification mail, and
reported successful GMI entry. No password, OTP, token, cookie or raw profile was
read or retained. The normal UI independently showed Signed in and Saved reports:
0/5. Minimal owner-console read-back established:

| First-entry fact | September26 UTC evidence |
| --- | --- |
| Trusted binding |17:51:41.676742Z, after explicit adoption; exactly one designated identity, verified email, exact issuer, ordinary active user |
| Required check |started17:51:41.771718Z, durable outcome observed/kind absent/reset_value null; independently confirmed17:51:42.308399Z |
| Existing bounds |request deadline=start+10s and observation expiry=start+600s; no invented reset time, owner cutoff or password receipt |
| Ordinary issuance |17:51:42.340054Z, same owner and V2; zero reports and zero research-cost-owner rows |
| Logout/relogin/logout |first user_logout17:55:33.665080Z; same owner's second V2 session17:59:45.629276Z; final user_logout18:00:01.533990Z; UI signed out with registration unavailable |

The absent type is derived from the deployed strict client's accepted response
and persisted request/confirmation, not an independently retained raw supplier
body. It proves this bounded missing-field path; it does not prove that arbitrary
missing fields are safe. No reset, fabricated receipt, field PATCH, manual
identity insert, cutoff deletion or old-account backfill was used.

An initial diagnostic compared absolute expiry with created_at+4h alone and
returned false. Source review confirmed the unchanged V2 rule is
min(created_at+4h, verified auth_time+4h). A corrected read-only projection passed
for both sessions, alongside bounded30m idle and same-owner evidence. No runtime
deadline, assertion or policy was changed to make that observation pass.

Registration closure committed17:52:02.966664Z, false/version6. The announced
17:52:00Z close target was missed by2.966664s; this is a retained timing deviation,
not an on-time pass. The second interval was6m21.083934s, below the separately
approved seven-minute bound. Aggregate database-open time was9m9.108496s, below
ten minutes. The first Auth0 closure click did not persist through reload; the
checkbox was checked again, the settled Save control used, and a fresh reload
confirmed Disable Sign Ups checked. Database registration was already closed
during that correction.

Restoration deployment dep-das0d4gu01pc73e60lng reached Live, with research-closed
startup17:54:37.583519Z/SDK2.54.0. Independent environment read-back showed
GMI_BFF_PUBLIC_SIGNUP_ENABLED=false; the final product page showed self-service
registration unavailable. No other environment value changed. Existing B
disable/preserve-data state was not modified; no old report was read or changed.

Final bounded read-back completed by18:00:16Z: two ordinary authorizations, one
exact-user GET and one necessary token POST/permit; daily counters moved from5/4
to6/5. The second login reused the still-valid durable observation. One initial
verification mail is author-confirmed; reset/resend/provider-test0. Research
remained false, spent_units35581400 unchanged, held/active0; source/model/new
reports/positive allowance/new spending0. Admin/console/SQL traffic is nonzero.
No further business request or background polling is scheduled.

Real no-reset first binding, same-owner normal relogin, empty space, no default
research allowance and ordinary logout passed within this single-identity scope.
B-to-A resets/races remain the recorded synthetic acceptance; no live reset was
added. Native picker/download, real200% and broader browser/accessibility checks
were not performed by this first-entry exercise. The repository continuation
changes acceptance/status Markdown only; the already passed material CI owns
the complete code gates, with no duplicate full local suite.

The Auth0 trial banner showed nine days earlier and eight days after the later
settings reload. Neither banner proves sustainable post-trial email/OTP/recovery
rights. No newly issued M2M expires_in or fifteen-minute end-to-end guarantee was
established by this production installation/adoption.

No backup, receipt or synthetic directory cleanup is part of this slice.
Existing expiry dates and unresolved disposition remain independent; no TTL is
extended by this document. At2026-09-26T14:59:44Z the September25 objects are expired,
R5 September26 16:00Z remains future, and later September27/28/30 and October2
deadlines are unchanged. This is a dated comparison, not a permanent statement.

Joint14 guidance/immutable originals, partial coverage and incomplete original
response evidence, ten families, combined=IGDB+Wikidata, five slots, C17 pairing,
legacy opt-in, recovery/export/full closure and all remaining A–I/seven-workstream/
R1–R8 obligations remain. G17AH retains sole34-row/DA authority; DA/6a/6b/W8 are
not closed. G17AG remains OMITTED BY USER — NOT PASSED; generic proof scheduled=0.
No PR, remote feature, tag or Release is selected.
