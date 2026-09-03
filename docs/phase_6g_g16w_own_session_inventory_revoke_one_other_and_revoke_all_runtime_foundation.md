# Phase 6G-G16W — Own-Session Inventory, Revoke-One-Other, and Revoke-All Runtime Foundation

## 1. Classification and starting authority

Phase 6G-G16W is a bounded backend/database-security runtime implementation of
the G16V AuthDB-3C contract. It started from pushed `main`
`89298c8b57063b0a77b848d6c56b4e141a5afc53`, title
`docs: record Phase 6G-G16V push status`, tree
`fc1e9c80681afd0497f8fa31fe1b5d9136a1f245`, with sole parent
`79d3dddb8068053a9dce791a2a1cb4f0e9e3c14a`.

## 2. Existing Codex task-worktree and Environment boundary

Implementation used the already registered Codex task worktree. No second
worktree was created. The Automatic Setup completion marker, exact worktree
root, backend-local interpreter, editable installation, package import roots,
dependency hashes, `pip check`, and workspace ownership checks passed. No
`.env`, credential, live provider, or external service was read or invoked.

## 3. G16U/U.1/V closure revalidation

G16U remains **Pass** and Closed. G16U.1 remains **Pass** and Closed with its
canonical starting-tree correction intact. G16V remains **Pass** and Closed as
the exact planning authority implemented here. Source, migrations, tests,
graph, catalog, documentation, fixed-v0.9, and fresh G16W execution gates
revalidated those conclusions.

## 4. Relationship to G15/G16A/G16H/G16J/G16Q/G16R/G16S/G16T/G16U/G16V

G15 remains the hosted-workspace product target; G16A remains the canonical
persistence architecture; G16H remains Auth0/BFF planning; G16J remains the
AuthDB mutation decomposition. G16Q's maximum-ten and stable eviction,
G16S's touch/current revoke, and G16U's rotation are unchanged foundations.
G16R's AuthDB-3A, G16T's AuthDB-3B, and G16V's AuthDB-3C contracts are now
implemented by G16S, G16U, and G16W respectively. None is composed into the
current FastAPI application.

[G16W.1](phase_6g_g16w_1_own_session_lock_order_and_function_hardening_authority_documentation_alignment.md)
later corrects only G16W documentation describing actor lock order, revoke-all
active-row lock order, and exact function-hardening/search-path attributes. The
G16W runtime, migration, tests, verifier, inventory, acceptance evidence,
closure, and application-composition boundary were already correct and remain
unchanged.

## 5. Exact material boundary

G16W changes only the approved provider-neutral persistence records and ports,
authenticated PostgreSQL summary adapter and UoW construction, function-only
auth contracts and gateway, audit-model constraints, one linear migration,
their unit/static/real-PostgreSQL verifier coverage, and aligned authority
documentation. It adds no endpoint, frontend, provider, deployment,
configuration, dependency, lockfile, or current application composition.

## 6. Current-application preservation

The current product remains filesystem-backed with exactly 30 FastAPI
method/path operations and 30 health capabilities. Report History, Project
Records, Manual Intake drafts, startup behavior, and all current user-facing
paths are unchanged. FastAPI imports no PostgreSQL composition, constructs no
Engine at startup, and attempts no database connection at startup.

## 7. Revision identity and graph

`g16v0011` is the sole child of `g16t0010`, with no branch label or dependency.
The complete linear graph is:

```text
g16b0001 -> g16c0002 -> g16g0003 -> g16i0004 -> g16j0005
-> g16l0006 -> g16n0007 -> g16p0008 -> g16r0009
-> g16t0010 -> g16v0011
```

## 8. Exact implemented inventory

Current head contains exactly 11 revisions, 6 business tables, 69 columns,
31 indexes, 25 FORCE-RLS policies, and 13 production functions. Security
inventory is exactly 27 auth-function-owner logical ACL groups, 11 auth-runtime
EXECUTE signatures, 8 capability roles, 5 environment login classes,
3 capability-role memberships, 5 environment-login memberships, and
4 Engine/Session families. The verifier has 16 safe failure categories and
the audit constraint admits 15 event names.

## 9. Owner-safe summary aliases and record

`ApplicationSessionBrowserFamily` is closed to `chrome`, `edge`, `firefox`,
`safari`, and `other`. `ApplicationSessionOperatingSystemFamily` is closed to
`windows`, `macos`, `linux`, `ios`, `android`, and `other`.
`AuthenticatedApplicationSessionSummary` is frozen and slotted and contains
only `session_id`, `created_at`, `last_seen_at`, `idle_expires_at`,
`absolute_expires_at`, `browser_family`, and `operating_system_family`.

## 10. Safe metadata projection

The summary query reads JSON scalar keys only to validate
`client_kind = 'browser'` and project the two closed family values. The record
contains no client-kind field, token digest, user identifier, revocation state,
rotation counter, provider subject, raw user agent, IP address, or complete JSON
metadata. Missing family values project as `None`; unknown values fail closed.

## 11. Active predicate and stable ordering

A row is visible only for the owner, for an active user, with `revoked_at IS
NULL`, `idle_expires_at > observed_at`, and `absolute_expires_at > observed_at`.
Results order by `last_seen_at DESC`, `created_at DESC`, then `session_id ASC`.
The adapter also rejects future last-seen values and invalid timestamp shapes.

## 12. Limit-11 invariant probe

The database query uses `LIMIT 11`. Zero through ten rows are valid. Eleven
rows mean the maximum-ten invariant was violated and produce a generic
`PersistenceValidationError`; the extra row is never published.

## 13. Service-derived current-marker compatibility

The summary is compatible with a later service that receives one trusted
current-session UUID, compares it with the returned safe rows, and requires
exactly one match. G16W does not implement that service or publish a current
marker from untrusted client input.

## 14. Authenticated protocol narrowing

`AuthenticatedApplicationSessionRepository` now exposes exactly
`list_active_summaries(user_id, *, observed_at)`. The previous full-record
`list_for_user`, `rotate`, and `revoke` methods are absent from this authenticated
protocol and concrete facade. The broad internal repository remains unchanged.

## 15. Dedicated PostgreSQL summary query

`PostgresqlAuthenticatedApplicationSessionRepository` owns a direct typed
SQLAlchemy query over the authenticated Session. Owner mismatch returns an
empty tuple before SQL execution. It selects only the columns required for the
safe projection and active predicates, performs no row lock, and translates
database errors through the existing safe translator.

## 16. Authenticated-runtime privilege narrowing

`gmi_authenticated_runtime` no longer has table-level SELECT on
`application_sessions` and has no UPDATE privilege on that table. Its exact
session SELECT columns are `session_id`, `user_id`, `created_at`,
`last_seen_at`, `idle_expires_at`, `absolute_expires_at`, `revoked_at`, and
`safe_client_metadata`. Direct digest, rotation, and mutation access is denied.

## 17. Authenticated UoW construction

`PostgresqlAuthenticatedPersistenceUnitOfWork` constructs the summary adapter
directly from the authenticated owner UUID, active Session, and active-state
guard. The existing broad, auth-function, and pre-auth UoW class bodies remain
byte-identical.

## 18. Read and mutation transaction-owner separation

Owner-context authenticated transactions own safe reads. Auth-function
transactions own revocation mutations through SECURITY DEFINER functions.
Authenticated code does not receive session-table UPDATE or direct access to
the auth mutation implementation.

## 19. Revoke-one Python contract

`OtherApplicationSessionRevocationRequest` validates owner, current session,
32-byte current digest, target session, signed lock key, UTC observation time,
audit ID, and correlation ID. Its result is frozen/slotted and returns only
`revoked` with owner-safe target fields and exact reason
`user_revoked_session`, or an empty `unavailable` projection.

## 20. Revoke-all Python contract

`AllApplicationSessionsRevocationRequest` validates the same actor proof without
a target ID and carries one aggregate audit ID. Its frozen/slotted result returns
only `revoked` with owner UUID, revocation time, and exact count 1 through 10,
or an empty `unavailable` projection.

## 21. Function-only gateway evolution

`AuthPersistenceGateway` and `PostgresqlAuthPersistenceGateway` add exactly two
typed methods. Each executes one schema-qualified SELECT from its function,
binds every argument explicitly, requires one exact ordered row shape, and
projects only the closed result. No INSERT, UPDATE, or DELETE statement is
issued by the gateway.

## 22. Byte-identical auth UoW

`PostgresqlAuthPersistenceUnitOfWork` remains byte-identical and supplies the
existing function-only gateway without new table repository access. Commit,
rollback, entry failure, error translation, and Session lifecycle semantics are
unchanged.

## 23. Audit mapping evolution

The audit model admits exact event `all_sessions_revoked`. Existing
`session_revoked` admits `user_logout` and `user_revoked_session`.
The aggregate event admits exact reason `user_revoked_all_sessions`, has a user
link without a session link, and remains outside OIDC-attempt ownership.

## 24. Exact provider-alias preservation

Both new success audits write exact non-null `provider_alias = 'auth0'`, matching
the existing database constraint and G16R.1 correction. G16W creates no Auth0
network adapter, tenant, callback, token exchange, or provider request.

## 25. Revoke-one function identity and signature

The exact function is:

```text
gmi.revoke_one_other_own_application_session(
  uuid, uuid, bytea, uuid, bigint, timestamptz, uuid, uuid
)
```

Its exact catalog and DDL contract is `LANGUAGE plpgsql`, `VOLATILE`,
`PARALLEL UNSAFE`, `STRICT`, `SECURITY DEFINER`, non-LEAKPROOF, owner
`gmi_auth_function_owner`, and `search_path = pg_catalog, gmi, pg_temp`.
PUBLIC EXECUTE is absent, the only EXECUTE grant is the exact signature grant to
`gmi_auth_runtime`, and no overload exists.

## 26. Actor current-session proof

The function validates bounded inputs and observation time, locks the expected
user row `FOR UPDATE`, acquires the per-user session-set advisory transaction
lock, then locks and proves the current actor application-session row `FOR
UPDATE` by UUID, owner, 32-byte digest, active lifetime, and monotonic
observation time. Only after that actor proof does it apply the target-owner and
noncurrent predicates before target `FOR UPDATE`.

## 27. Owner-safe target locking

Target lookup places `user_id = expected_user_id` and `session_id <>
current_session_id` before `FOR UPDATE`. A foreign, missing, expired, revoked,
or current target returns the same generic `unavailable` result. No foreign
target row is locked or disclosed.

## 28. Revoke-one exact mutation and audit

First success updates only the target row's `revoked_at` and
`revocation_reason = 'user_revoked_session'`, then writes exactly one
`session_revoked`/`succeeded` audit linked to that target. A repeat returns
`unavailable` and writes no audit.

## 29. Revoke-all function identity and signature

The exact function is:

```text
gmi.revoke_all_application_sessions(
  uuid, uuid, bytea, bigint, timestamptz, uuid, uuid
)
```

Its exact catalog and DDL contract is `LANGUAGE plpgsql`, `VOLATILE`,
`PARALLEL UNSAFE`, `STRICT`, `SECURITY DEFINER`, non-LEAKPROOF, owner
`gmi_auth_function_owner`, and `search_path = pg_catalog, gmi, pg_temp`.
PUBLIC EXECUTE is absent, the only EXECUTE grant is the exact signature grant to
`gmi_auth_runtime`, and no overload exists.

## 30. Stable active-set locking

Revoke-all validates bounded inputs and observation time, locks the expected
user row `FOR UPDATE`, acquires the per-user session-set advisory transaction
lock, then locks and proves the current actor application-session row `FOR
UPDATE`. After that actor proof it locks the exact active own set in database
lock order `session_id ASC`, matching the implemented SQL:

```sql
ORDER BY candidate.session_id ASC
FOR UPDATE
```

The set includes the proven current session and excludes revoked or expired
rows. This mutation lock order is distinct from the section 11 session-summary
display order: `last_seen_at DESC`, `created_at DESC`, then `session_id ASC`.

## 31. Revoke-all exact mutation/count/audit

The active count must be 1 through 10. Success updates exactly that set to
`revoked_at = observed_at` and
`revocation_reason = 'user_revoked_all_sessions'`, requires the affected count
to match, and writes one `all_sessions_revoked`/`succeeded` aggregate audit.

## 32. Future-time and active-count guards

Both functions reject non-finite time, observations more than five minutes
ahead of transaction time, and observations earlier than relevant persisted
timestamps. Revoke-all rejects a zero or above-ten active set. These failures
use bounded SQLSTATE `23514` translation and commit no partial state.

## 33. Event collision and rollback

Audit identifiers are checked before mutation. A colliding event ID raises the
bounded conflict SQLSTATE `23505`. Mutation-count mismatch, late collision,
constraint failure, and statement failure roll back row and audit changes as
one transaction.

## 34. Concurrency outcomes

The shared user-session-set lock serializes revoke-one, revoke-all, touch,
current revoke, rotation, sign-in, and count-ten eviction. Real PostgreSQL tests
cover competing one/all revocations and verify a single lawful winner followed
by generic unavailable state, without deadlock, retry, or partial audit.

## 35. RLS preservation

All six business tables retain ENABLE/FORCE RLS and the exact 25 policies.
Policy delta is zero. Owner-context reads remain default-deny for missing or
malformed context, and function-only mutations do not weaken RLS ownership.

## 36. ACL and EXECUTE delta

Auth-function-owner logical ACL groups remain exactly 27. The authenticated
session-table grant is narrowed to eight safe SELECT columns with zero UPDATE.
Auth-runtime EXECUTE signatures increase from 9 to 11 only for the two new
functions. No new role or role membership is added.

## 37. SECURITY DEFINER hardening

Both functions use exact signatures and `LANGUAGE plpgsql`, `VOLATILE`,
`PARALLEL UNSAFE`, `STRICT`, `SECURITY DEFINER`, non-LEAKPROOF, owner
`gmi_auth_function_owner`, and `search_path = pg_catalog, gmi, pg_temp`.
PUBLIC EXECUTE is absent, only each exact `gmi_auth_runtime` EXECUTE grant
exists, and no overload exists. Catalog-qualified references and the exact
search path prevent temporary objects and search-path poisoning from
redirecting their queries.

## 38. Upgrade preconditions and order

Upgrade verifies all ten predecessor hashes, exact predecessor catalog and
security state, expected owners/grants/constraints, and absence of conflicting
objects. It locks affected tables, narrows authenticated privileges, evolves
audit constraints, creates functions under the function owner, grants the two
exact EXECUTEs, and verifies the final state. It uses no conditional DDL,
replacement function, CASCADE, branch, or merge revision.

## 39. Downgrade and data preservation

Downgrade fails closed when new audit history, new revocation reasons,
dependencies, overloads, or catalog/security drift exist. A lawful downgrade
revokes the two EXECUTEs, drops both functions with RESTRICT, restores G16T
audit constraints and authenticated grants, and preserves all compatible table
rows.

## 40. Historical migration immutability

All ten predecessor migration files remain byte-identical. G16W records their
exact SHA-256 values and checks them before upgrade or downgrade. The migration
graph is linear and has one base and one head.

## 41. Unit/static acceptance

Tests cover aliases, frozen/slotted records, type/time/digest/count validation,
protocol shape, owner mismatch without query, projection/ordering/limit guards,
UoW construction, gateway binds and row shapes, audit constraints, migration
SQL, predecessor hashes, protected UoW bodies, and verifier contracts.

## 42. Real PostgreSQL acceptance

The repository-owned verifier passed on exact PostgreSQL 18.6 with zero
mandatory skips. It exercised graph/catalog/role/grant/RLS inventories,
owner-safe summaries, function behavior, actor and target isolation,
unavailable/repeat/collision cases, concurrency, downgrade blockers,
downgrade/re-upgrade, historical lifecycle, pool isolation, and cleanup.

## 43. Application 30/30 no-connect preservation

Dedicated no-connect tests supplied a valid unreachable database setting while
rejecting Engine construction and psycopg connection attempts. FastAPI started,
health returned exactly 30 capabilities, route inventory remained exactly 30,
and both database counters remained zero.

## 44. Privacy and safe output

Public verifier output contains counts and bounded pass/fail categories only.
It omits database URLs, credentials, token digests, UUID fixtures, role suffixes,
safe metadata fixtures, local paths, SQL exceptions, and provider secrets. The
summary record and mutation results expose no token or raw client identity.

## 45. Cleanup

All Sessions closed, futures completed, Engines disposed, rows and task roles
removed, and the task database, listener, container, anonymous storage, and
repository-external CLI roots were removed. No task-owned artifact remains.

## 46. Verification results

Automatic Setup and dependency checks passed. Ruff format/check passed over
272 files; strict mypy passed 251 source/test files; focused pytest passed 311;
independent clean and exact seven-variable-hostile full pytest each passed
2,756 with 18 known Alembic warnings. Clean and hostile offline CLI each passed
7 paths, 8 outputs, zero provider calls, and active outbound guard. Alembic
offline SQL, 30/30 no-connect, PostgreSQL 18.6 zero-skip acceptance, scope,
encoding, privacy, and cleanup gates passed.

## 47. AuthDB-4 exclusions

AuthDB-4 remains future and unapproved. G16W adds no account-deletion,
role-management, operator mutation, session-cookie lifecycle, CSRF, recovery,
hosted database composition, backup, restore, or PITR capability.

## 48. Provider-neutral/Auth0/BFF sequencing

The next composition layers remain separate: trusted request authentication,
provider-neutral current-session service, BFF routes, opaque Cookie issuance and
clearing, CSRF, Auth0 OIDC handling, and React account/session UX. G16W provides
only the uncomposed persistence boundary those layers can call later.

## 49. Current product state and compatibility

G16W's runtime verdict is **Pass**, and G16W is **Closed**. Current database head
remains `g16v0011`; AuthDB-3A/3B/3C persistence runtime is implemented,
uncomposed, and Closed. The current application is still the local filesystem-
backed and PostgreSQL-uncomposed 30/30 product. G16W is implemented and tested
backend/database infrastructure, not a current user-facing session screen or
authentication flow. Existing provider-neutral game identity, reports, Report
History, Project Records, and Manual Intake remain behaviorally unchanged.

## 50. Delivery

G16W uses direct fast-forward delivery: local feature branch, exact material
commit `feat: add own-session management`, fast-forward of clean `main`, push of
`main`, then the exact two-file pushed-status correction with title
`docs: record Phase 6G-G16W push status`. The feature branch stays local-only.
No PR, merge commit, force push, tag, Release, asset, or Release-metadata action
belongs to this slice.

## 51. Later G17E SessionSvc-3A implementation relationship

[G17E](phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md) later
composes G16W's existing owner-bound `list_active_summaries` port through one
uncomposed application service. The G16W storage summary, exact maximum-ten
bound, canonical `last_seen_at DESC, created_at DESC, session_id ASC` order,
closed browser/OS families, RLS ownership, grants, functions, and database
catalog remain unchanged. A successful G17E inventory read receives the raw
tuple, explicitly rolls the read UoW back, closes it, and validates/projects only
after close. G17E adds no persistence mutation, commit, audit, migration, or
database object and does not alter G16W's Closed verdict.

## Later G17I relationship

G17I separately composes G16W's three existing revocation gateway operations in
the provider-neutral `OwnSessionRevocationService`. It neither changes nor
duplicates G16W's functions, grants, policies, audit ownership, lock order,
failure categories, or database verifier. One-other remains a target no-oracle;
all-session count remains internal. Real PostgreSQL service acceptance passes
with zero mandatory skips and full cleanup. G16W remains Closed and its database
inventory is unchanged.
