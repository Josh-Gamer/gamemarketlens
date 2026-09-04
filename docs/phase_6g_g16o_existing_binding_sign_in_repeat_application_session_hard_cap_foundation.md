# Phase 6G-G16O — Existing-Binding Sign-In and Repeat Application-Session Issuance with Hard Ten-Session Cap Foundation

## 1. Classification and starting authority

G16O is the explicitly approved, bounded backend/database-security runtime
slice that implements G16N's first AuthDB-2B sub-slice. Work started from pushed
`main` commit `dd59d659138beba2bb975cabd65f356186260355`. It is an uncomposed
persistence foundation, not a current hosted-login capability.

## 2. Relationship to G15 and G16A–G16N

G15 retains Model H and selected-source authority. G16A retains canonical
artifact, filesystem migration, recovery, and cutover authority. G16H retains
future Auth0, Cookie/CSRF, and lifecycle architecture. G16J and G16L retain
historical decomposition authority; G16M retains implemented AuthDB-2A evidence.
G16N remains the Closed exact planning contract for this hard-cap child. G16O
implements only that child and does not rewrite any predecessor decision.

## 3. Exact implemented boundary

G16O adds provider-neutral request/result records, one function-only gateway
operation, four authorization-attempt linkage columns, one partial session
index, aligned constraints and audit allowlists, three ACL groups, one hardened
function, migration lifecycle checks, and zero-skip real-PostgreSQL acceptance.

## 4. Current-application preservation

FastAPI remains filesystem-backed with exactly 30 method/path operations and 30
health capabilities. It imports no PostgreSQL composition, creates no Engine or
Session, opens no database connection at startup, and runs no migration. Report
History, Project Records, Manual Intake, React, WebExtension, public schemas,
providers, models, and source behavior are unchanged.

## 5. Revision identity and graph

The sole linear head is `g16n0007`, whose sole predecessor is `g16l0006`:

```text
g16b0001 → g16c0002 → g16g0003 → g16i0004 → g16j0005 → g16l0006 → g16n0007
```

There are no branches, dependencies, role/login DDL, policy DDL, conditional
DDL, dynamic SQL, or `CASCADE`.

## 6. Exact current inventory

The current PostgreSQL inventory is seven revisions, six business tables, 69
columns, 31 physical indexes, 25 FORCE-RLS policies, eight production
functions, 24 auth-function-owner ACL groups, and six auth-runtime EXECUTE
signatures. The stable role/login/membership/Engine counts remain 8/5/3/5/4.

## 7. Provider-neutral request/result

`ExistingBindingSignInSessionRequest` is frozen and slotted with 18 fields in
the SQL-input order. `ExistingBindingSignInSessionResult` is frozen and slotted
with the exact ten returned fields. Inputs validate bounded text, normalized
email, UUIDs, signed lock keys, 32-byte opaque digests, closed JSON-safe metadata,
and aware UTC time. Sensitive values and private identifiers are suppressed from
`repr`; the outcome is only `issued` or `unavailable`.

## 8. Function-only gateway

`AuthPersistenceGateway` and `PostgresqlAuthPersistenceGateway` add only
`sign_in_existing_binding_and_issue_application_session`. The adapter uses one
fully qualified static statement, typed binds and columns, exactly one row, and
strict shape/outcome validation. It exposes no Session, ORM row, provider SDK,
cryptography, dynamic SQL, or arbitrary query surface.

## 9. Auth UoW preservation

The existing auth UoW production file is byte-identical. Its lazy entry,
transaction, commit/rollback, terminal guard, safe error translation, and
function-only gateway boundary are preserved. Regression coverage proves the new
method becomes inaccessible after a terminal operation.

## 10. Mapping delta

`oidc_authorization_attempts` gains nullable `sign_in_user_id`,
`sign_in_external_identity_id`, `sign_in_session_id`, and exact 32-byte
`sign_in_replay_digest`. `application_sessions` gains the partial active-order
index on `(user_id, last_seen_at, created_at, session_id)` where
`revoked_at IS NULL`. Audit and attempt checks are rebuilt to admit only coherent
G16M or G16O terminal states.

## 11. Module-docstring alignment

`auth_gateway.py` now describes bounded authentication persistence rather than
an AuthDB-1-only surface. `auth_models.py` now describes bounded authentication
persistence rather than AuthDB-1-only mappings. The two G16N decision-time drift
records remain historical and are marked resolved by G16O.

## 12. Existing-binding eligibility

The function accepts only a consumed, nonterminal `sign_in` attempt observed
from consumption through the inclusive ten-minute completion boundary. It reads
the issuer from the locked attempt and revalidates issuer+subject, expected
external-identity UUID, expected user UUID, and exact ownership. A pre-auth
projection is routing evidence only, never mutation authority.

## 13. User role/lifecycle

Basic sign-in permits `user` and `operator_admin` only when status is `active`.
Disabled, deletion-pending, and deleted users receive generic unavailable.
Operator basic sign-in grants no step-up, fresh MFA, or sensitive mutation
authority. The function changes no user role, status, timestamp, deletion state,
provider lifecycle, or operator state.

## 14. Verified-email snapshot

The caller supplies an already normalized, provider-validated verified email.
Success sets the identity snapshot to that email, `email_verified=true`, and
`last_seen_at=p_observed_at`. Same, changed-unowned, and null-legacy snapshots
are accepted; another identity owning the email commits a generic local failure.
PostgreSQL performs no normalization, email linking, reassignment, second
identity creation, or account merge.

## 15. Repeat session row

Success inserts exactly one requested session for the locked owner with the
opaque 32-byte token hash, equal created/last-seen observed time, 12-hour idle
expiry, 30-day absolute expiry, null revocation fields, rotation counter zero,
and closed safe metadata. No raw token or Cookie enters PostgreSQL. Existing
sessions are never refreshed, extended, rotated, adopted, revoked, or deleted.

## 16. Active predicate

The sole active predicate is:

```sql
revoked_at IS NULL
AND idle_expires_at > p_observed_at
AND absolute_expires_at > p_observed_at
```

Equality at either expiry is expired. Revoked and expired-unrevoked rows are not
counted or rewritten. Future-dated created/last-seen state fails with transaction
rollback.

## 17. Hard ten-session cap

At active count 0–9, exactly one session is issued and the final count is 1–10.
At count 10 or greater, the attempt commits `session_capacity_reached`, creates
no session, updates no identity, and returns generic unavailable. No eleventh
active session can commit, including under concurrent count-nine issuance.

## 18. No-eviction boundary

G16O chooses no victim, changes no revocation timestamp or reason, deletes no
session, emits no eviction audit, and returns no victim or count. The stable
`last_seen_at`, `created_at`, `session_id` order is used only for locking and
future compatibility. Stable least-recently-seen eviction remains separately
unapproved and unimplemented.

## 19. Attempt sign-in linkage

Success writes completion time plus exact sign-in user, identity, session, and
replay digest while every activation field remains null. Selected local failure
writes failure time/category plus only the sign-in replay digest. Existing G16M
`sign_up` activation linkage remains valid and unchanged.

## 20. Durable replay

The opaque replay domain is `gmi.auth.sign-in-session-replay.v1`; G16O does not
implement its future HMAC derivation. Exact success replay proves attempt,
identity/email, session, two audit rows, time, and correlation equality, writes
zero rows, and returns the same result with `replayed=true`. Exact local-failure
replay proves the terminal attempt and one audit row. Any divergence is a 23505
conflict; one attempt never issues a second session.

## 21. Local failures

The only committed local categories are `sign_in_intent_rejected`,
`identity_not_found`, `account_unavailable`, `normalized_email_conflict`,
`session_issuance_conflict`, and `session_capacity_reached`. Each writes the
terminal attempt plus exactly one `login_failed` event and returns no category or
private object. Malformed input/state, future-dated state, divergent replay,
final uniqueness races, audit-ID conflict, and unexpected database errors roll
back without terminalizing the attempt.

## 22. Audit events

Success inserts `login_succeeded` linked to attempt/user/identity/session and a
sign-in `session_issued` linked to attempt/user/session. Local failure inserts
only `login_failed`, linked only to its attempt. All use the exact correlation
UUID. Audit contains no email, issuer, subject, token/hash, digest, metadata, IP,
provider payload, free-form error, or SQL.

## 23. Audit-attempt constraint alignment

Migration order and verification use the exact five rebuilt audit constraint
groups: name, reason, intent, attempt, subject-links. Their allowlists and
cross-column rules admit G16M activation history and the new G16O success/failure
states while rejecting every incoherent combination.

## 24. Function signature and hardening

`gmi.sign_in_existing_binding_and_issue_application_session` has exactly 18
inputs and ten output columns. It is `LANGUAGE plpgsql`, `VOLATILE`, `PARALLEL
UNSAFE`, `STRICT`, and `SECURITY DEFINER`, with fixed search path
`pg_catalog, gmi, pg_temp`. It has no overload, dynamic SQL, or call to another
production function. Its owner is `gmi_auth_function_owner`; sole EXECUTE
grantee is `gmi_auth_runtime`, and PUBLIC EXECUTE is revoked transactionally.

## 25. Locking and concurrency

The exact function order is attempt row; identity advisory lock; email advisory
lock; ordered identity rows; ordered user rows; user-session-set advisory lock;
active sessions ordered by last-seen/created/session UUID; session-digest
advisory lock; ordered proposed-session collision rows; sorted event-ID advisory
locks; audit collision reads; then identity/session/attempt/audit mutation.
Registration control is neither read nor locked. Row constraints remain final
correctness authority when synthetic advisory keys collide.

## 26. RLS preservation

Policy delta is zero. All 25 existing FORCE-RLS policies retain exact names and
semantics. The function owner uses existing user, identity, session, attempt,
and audit policies; it does not access authentication control. Runtime and
PUBLIC receive no direct table policy, grant, owner path, or BYPASSRLS.

## 27. ACL delta

Exactly three auth-function-owner ACL groups are added: SELECT and UPDATE on the
four sign-in linkage columns, and UPDATE on identity normalized email plus
verified state. The final count is 24. Historical grants remain exact. Runtime
receives only EXECUTE on the new signature, bringing its exact count to six;
there is no table ALL, grant option, DELETE, control access, or default-privilege
change.

## 28. Migration preconditions/order

Upgrade requires exact `g16l0006` state: 6/65/30/25/7 inventory, 21 ACL groups,
five auth EXECUTEs, preserved 8/5/3/5/4 role and Engine counts, exact ownership,
RLS, constraints, policies, signatures, bodies, grants, and immutable historical
hashes. It takes ACCESS EXCLUSIVE locks on all six tables in lexical order,
rechecks data/catalog state, applies columns/index/constraints/grants/function,
then proves exact `g16n0007` inventory. It performs no cleanup or rewrite.

## 29. Preserve-compatible downgrade

Downgrade rejects any sign-in linkage/digest, new local category, login audit,
sign-in session audit, or external dependency. Compatible repeat session rows
and identity email/verified/last-seen values are preserved byte-for-byte. Once
guards pass, it revokes/drops with `RESTRICT`, restores exact G16L constraints,
drops the four columns, proves exact 6/65/30/25/7, and supports exact re-upgrade.
It never deletes or rewrites data to make downgrade succeed.

## 30. Historical migration immutability

`g16b0001`, `g16c0002`, `g16g0003`, `g16i0004`, `g16j0005`, and `g16l0006`
remain byte-identical at their frozen SHA-256 values. Historical invitation
downgrade/recreation remains verifiable; no current invitation surface returns.

## 31. Real PostgreSQL acceptance

The canonical verifier passed PostgreSQL 18.6 (`server_version_num=180006`) with
the exact 7/6/69/31/25/8 inventory, 24/6 ACL/EXECUTE counts, all historical and
G16O schema, role, RLS, replay, concurrency, hard-cap, downgrade/re-upgrade, and
cleanup matrices, and `mandatory_skips=0`. Mocks, SQLite, or static SQL are not
substitutes for this gate.

## 32. Privacy and safe output

Public records, errors, verifier summaries, documentation, and delivery reports
expose no provider issuer/subject, normalized email, raw token, hash, replay
digest, lock key, metadata, fixture UUID, SQL, database URL, credential, role
suffix, host, port, PID, container, or machine-specific private path. Expected
failure is always generic unavailable.

## 33. Cleanup

The verifier deletes task rows, downgrades to base, removes task-owned objects,
roles, Engines, database state, and listeners, and proves clean state. Every
task-owned PostgreSQL container is removed. The verification-only PostgreSQL
image introduced for this slice is removed after the final canonical run.

## 34. Eviction/AuthDB-3/4 exclusions

G16O excludes eviction; touch/coalescing, rotation, logout, revoke/list-own, and
session lifecycle; provider receipts; tombstones; deletion/export; account and
registration-control mutations; operator controls; audit retention/minimization;
rate limits; and email-attempt persistence. Those remain separately reviewed
future AuthDB-2B follow-on, AuthDB-3, or AuthDB-4 work.

## 35. Provider-neutral/Auth0/BFF sequencing

Future provider-neutral services retain normalization, HMAC/advisory/replay
derivation, raw session-token generation, state/nonce/PKCE, encryption, and
token/CSRF codecs. Auth0 retains discovery, JWKS, exchange, and ID-token/email
validation. FastAPI retains routes, Cookies, CSRF, middleware, credentials, and
composition. Authentication traffic cannot be accepted before later work owns
audit retention/minimization and the remaining application boundaries.

## 36. Compatibility and non-goals

Existing five gateway methods and UoW behavior remain compatible. G16O adds no
provider SDK, cryptography, configuration, route, response model, health
capability, report/project database persistence, filesystem migration, source,
model, deployment, backup, or managed-PostgreSQL behavior. Fixed v0.9 remains
unchanged.

## 37. Verification results

Repository Environment Setup, Python 3.13.11, editable-install authority, and
`pip check` passed without dependency or lockfile change. Ruff format/lint passed
262 files; strict mypy passed 247 source/test files; the focused suite passed 129
tests; independent clean and exact seven-variable-hostile full pytest each passed
2,602 tests. Independent clean and hostile canonical offline CLI each passed
seven paths/eight outputs with mock/fixture authority, outbound guard active, and
zero provider calls. Alembic head/history, 4,562-line upgrade SQL, 1,263-line
`g16n0007:base` downgrade SQL, exact no-connect 30/30 tests, historical hashes,
and static migration checks passed. Real PostgreSQL 18.6 acceptance passed with
zero mandatory skips and complete cleanup. Unexecuted UI, provider, hosted, and
deployment gates are reported as **OMITTED — NOT PASSED**, never as passed.

## 38. Delivery

The approved delivery path is a local-only feature branch, one material commit,
direct fast-forward into local `main`, first `main`-only push and reconciliation,
then a compact two-file status correction and second `main`-only push followed by
final reconciliation. No feature-branch push, pull request, merge commit, force
push, tag, Release, asset, or repository-metadata action belongs to G16O.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 39. Later G16P planning relationship

[G16P](phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later records a **Pass** closure review of G16O and freezes future `g16p0008` as
an in-place evolution of the same 18-input/10-output sign-in type signature.
That future contract replaces count-ten capacity failure with one stable
least-recently-seen revocation plus issuance, adds one `session_evicted` audit
event and one two-column ACL group, renames the seventeenth input to neutral
terminal-event ownership, and preserves exact historical v1 replay including
`session_capacity_reached`. G16P creates no migration or runtime. The current
G16O function still performs no eviction, current head remains `g16n0007`, and
the current application remains filesystem-backed 30/30.

## 39. Later G16Q implementation relationship

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements G16P's contract at `g16p0008`. G16O remains the historical
hard-cap implementation authority: G16Q evolves only count-ten behavior while
preserving G16O v1 success, local-failure and capacity-failure replay.

## 40. Later G17Q Runtime-4 sign-in-caller relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later freezes provider-neutral Runtime 4 as the future caller of the evolved
sign-in function. New calls use replay v2, `stable-lrs-eviction-v1`, and maximum
ten; G16O's replay-v1 hard-cap behavior remains historical authority for its
time. R1 routes absent-binding sign-in through the same function with fresh
opaque expected IDs, while active user and operator projections use their
exact pre-auth IDs. G17Q changes no G16O migration, runtime behavior, signature,
gateway, UoW, or acceptance evidence.
