# R5 — New-account password observation

Status: approved contract increment and implementation/acceptance record,
2026-09-26 UTC. This is the slice's single primary record. It does not record
production adoption or a successful real first entry. Exact Git delivery, actual
material CI and the permitted normal deployment observation belong to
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
| Profile field | Database-account reset date is absent at creation; exact-user API exposes date-time | Earlier numeric responses and failed inclusion filtering are retained | A qualified omission becomes B only with trusted local binding; actual never-reset shape remains unobserved |
| Identity | Profile and Action events are distinct inputs | Adopted native auth0 database connection and exact-user exclusion request | Sole matching non-social identity only; imported/custom/linked and uncertain history remain refused |
| Provider guarantees | No end-to-end reset-visibility bound is established here | Prior controlled reset and required-check evidence is bounded | No claim that omission proves never-reset, or that all users are protected within fifteen minutes |

The existing exclusion-based field request remains exact; earlier live rejection
of inclusion-based `last_password_reset` selection is preserved.
No new real GET/token response, token lifetime, post-trial email/OTP/recovery
entitlement or end-to-end fifteen-minute guarantee was observed.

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
switch V2, budgets, registration or research. Production remains the archived
`r5ri0026` until a new approved observation proves otherwise.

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

## Production approval and open acceptance

Section8 approval must separately fix the existing tenant/connection/login client/
M2M and exact private identity, plan entitlements, request/mail bounds, a fixed
UTC window, migration/operator inputs, recovery limitations and final closure.
No subject/email/owner private mapping or secret is retained in this repository.

Proposed business ceiling is four ordinary authorizations, six exact-user GETs
and two token POSTs, including failures and automatic checks. Reset, resend,
provider-test, game-source/model calls, new reports, positive research allowance
and incremental spending remain0. Reusing cached tokens is valid; no restart is
allowed merely to obtain an expires_in observation.

The approved production layer must distinguish compatible code deployment,
schema installation, explicit adoption, real no-reset first entry, and sustainable
post-trial support. None follows automatically from synthetic success.
Unknown migration/commit, mismatched object, insufficient budget, unsafe credential
tooling or contradictory response stops that layer. No new credential is read
from an old helper, receipt, browser storage or .env.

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
