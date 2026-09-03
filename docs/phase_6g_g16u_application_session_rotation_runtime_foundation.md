# Phase 6G-G16U — Application-Session Rotation Runtime Foundation

## 1. Classification and starting authority

Phase 6G-G16U is the approved bounded backend/database-security AuthDB-3B
runtime slice. It started from pushed `main` commit
`50cdd9ed98af105678848bc26202ed19736af70b`, whose tree is
`b96a89510f8e687e4441eb6707a6c6a6fb5ef315` and whose sole parent is the G16T
material commit `c1cc1bd0a9b082efa8d5c038cff5aca70da1db64`. G16U implements the
exact G16T contract without composing PostgreSQL into the current application.

## 2. Existing Codex task-worktree and Environment boundary

Implementation used the existing Codex task worktree and its Automatic Setup
environment. No second worktree, dependency installation, environment repair,
`.env` read, provider credential, or persistent machine configuration belongs to
this slice. The backend-local Python 3.13.11 environment remains authoritative.

## 3. G16S and G16T closure revalidation

The bounded source, commit, graph, migration-hash, and authority review returned
**Pass** for both G16S and G16T. G16S remains the closed AuthDB-3A runtime
foundation. G16T remains the closed planning authority whose exact AuthDB-3B
contract is implemented by G16U. No material contradiction was found.

## 4. Relationship to G15/G16A/G16H/G16J/G16Q/G16R/G16S/G16T

G16U is subordinate to G15's hosted-workspace direction, G16A's PostgreSQL
architecture, G16H's authentication sequencing, and G16J's AuthDB decomposition.
It preserves G16Q capacity/eviction, G16R's 3A/3B/3C split, G16S touch/revoke,
and G16T's exact rotation decisions. Those authorities retain their decision-time
history.

## 5. Exact material boundary

G16U adds one migration, one provider-neutral Python request/result pair, one
function-only gateway method, one private audit-name evolution, focused tests,
an expanded task-owned PostgreSQL verifier, and current-authority documentation.
It adds no route, service, provider adapter, raw-token codec, or browser surface.

## 6. Current-application preservation

The current application remains filesystem-backed and PostgreSQL-uncomposed with
exactly 30 FastAPI method/path operations and 30 health capabilities. FastAPI
constructs no database Engine or Session, starts without a database, and exposes
no authentication, Cookie, CSRF, or session-rotation route.

## 7. Revision identity and graph

The sole linear head is `g16t0010`, parent `g16r0009`:

```text
g16b0001 → g16c0002 → g16g0003 → g16i0004 → g16j0005
→ g16l0006 → g16n0007 → g16p0008 → g16r0009 → g16t0010
```

There are no branch or merge revisions.

## 8. Exact implemented inventory

The implemented foundation has 10 revisions, 6 business tables, 69 columns,
31 indexes, 25 ENABLE/FORCE-RLS policies, 11 production functions, 27 logical
auth-function-owner ACL groups, and 9 auth-runtime EXECUTE signatures. It keeps
8 capability roles, 5 environment-login classes, 3 capability-role memberships,
5 environment-login memberships, 4 Engine/Session families, 16 auth failure
categories, and 14 audit event names.

## 9. Provider-neutral Python rotation contract

`ApplicationSessionRotationRequest` and `ApplicationSessionRotationResult` are
frozen, slotted, bounded records. The request carries UUIDs, exact 32-byte old
and new digests, two signed-bigint advisory keys, bounded safe client metadata,
an aware UTC observation time, and audit/correlation UUIDs. The result exposes
only `rotated` state or a fully empty generic `unavailable` state.

## 10. No expected-counter input

The request intentionally has no expected rotation-counter field. The locked
current row is the counter authority, and the function increments that value
exactly once after all checks and locks succeed.

## 11. Function-only gateway evolution

`PostgresqlAuthPersistenceGateway.rotate_application_session()` is the only new
application persistence entry point. It applies the active guard before Session
use, requires the exact request type, executes one typed static function call,
requires one row with exact ordered keys, validates the bounded projection, and
uses existing safe PostgreSQL error translation. It performs no direct table DML.

## 12. Byte-identical auth UoW

`backend/src/game_market_intel/storage/postgresql/unit_of_work.py` remains
byte-identical. Rotation reuses its one-Session explicit transaction, commit,
rollback, terminal-state, non-reuse, and cleanup-priority behavior.

## 13. Security-audit mapping evolution

The closed audit allowlist adds only `session_rotated`, ordered between
`session_touched` and `session_revoked`. Its exact branch requires outcome
`succeeded`, null reason/attempt/intent/external identity, non-null subject user
and application session, and the existing provider alias.

## 14. Exact provider-alias preservation

The mapping and migration retain `provider_alias TEXT NOT NULL` and the exact
constraint `provider_alias = 'auth0'`. Successful rotation writes exact
`provider_alias='auth0'`; this is an internal audit compatibility value, not a
provider network call or provider-specific Python request field.

## 15. Rotation function identity and signature

The migration creates exactly one function:

```sql
gmi.rotate_application_session(
    uuid, uuid, bytea, bytea, bigint, bigint, jsonb,
    timestamptz, uuid, uuid
)
RETURNS TABLE (
    outcome text,
    user_id uuid,
    session_id uuid,
    last_seen_at timestamptz,
    idle_expires_at timestamptz,
    absolute_expires_at timestamptz,
    rotation_counter integer
)
```

No overload or compatibility alias exists.

## 16. Input and metadata validation

Both digests must be exact 32-byte built-in byte sequences and must differ. Both
lock keys must fit signed PostgreSQL bigint. Observation time must be finite,
must not exceed the bounded future-skew limit, and is normalized to UTC in
Python. Metadata must be a JSON object within 512 encoded bytes, must contain
`client_kind='browser'`, accepts only the closed browser/operating-system family
values, contains only string values, and rejects unknown or nested content.

## 17. Current-session proof

Rotation requires an active user and the exact session UUID owned by that user,
the exact current digest, null revocation state, idle and absolute expiries later
than the observation, non-regressing time, and a nonnegative stored counter.
Missing, foreign, inactive, terminal, expired, stale, or mismatched state returns
the same empty `unavailable` row with no mutation and no audit.

## 18. Temporal and integer-ceiling rules

Equality at idle or absolute expiry is expired. Observation time cannot precede
stored last-seen time. Counter `2147483646` can advance to `2147483647`;
`2147483647` rejects with safe validation SQLSTATE `23514`, with no wrap, reset,
partial update, or audit.

## 19. Same-row and same-session preservation

Successful rotation updates the existing row in place. User UUID, session UUID,
creation time, absolute expiry, active count, and revocation state are preserved.
No replacement session or old-digest history row is created.

## 20. Exact mutation columns

The exact successful mutation set is:

```text
session_token_hash
last_seen_at
idle_expires_at
rotation_counter
safe_client_metadata
```

No other session, user, identity, authorization-attempt, or audit-history row is
rewritten.

## 21. Idle refresh and absolute ceiling

`last_seen_at` becomes the observation time. `idle_expires_at` becomes the lesser
of observation plus 12 hours and the unchanged absolute expiry. The update
cannot regress time or extend the absolute lifetime.

## 22. Rotation-counter semantics

Every lawful commit increments the locked row's counter exactly once. Generic
unavailable, validation failure, digest conflict, event conflict, and rolled-back
transactions leave the counter unchanged.

## 23. New-digest collision ownership

Any existing active, revoked, or expired row owning the proposed new digest
causes safe conflict SQLSTATE `23505`. The check is global but returns no owner or
lifecycle detail, takes no foreign-row lock, mutates no foreign row, and is backed
by the existing unique constraint as final integrity authority.

## 24. Exact lock order

Runtime lock order is: active user row `FOR UPDATE`, per-user session-set advisory
lock, exact current session row `FOR UPDATE`, new-digest advisory lock, global
new-digest existence read without foreign-row locking, event-ID advisory lock,
one row update, then one audit insert.

## 25. Cross-user deadlock avoidance

The function never locks a foreign collision row. Competing users proposing the
same digest serialize on the caller-supplied digest advisory domain; at most one
lawful commit owns the digest and other transactions receive the same safe
conflict without a cross-user oracle.

## 26. Rotation audit and cardinality

Every successful rotation appends exactly one `session_rotated` row with the
request event/correlation UUIDs, observation time, subject user, session UUID,
`succeeded`, and `auth0`. It contains no digest, token, metadata, provider
subject, email, IP, free-form payload, or SQL.

## 27. No-grace semantics

After commit, the old digest immediately stops resolving and cannot mutate the
session. Only the new digest resolves the same session UUID. There is no previous
digest column, grace window, or dual-token acceptance.

## 28. Replay and repeated-old-request behavior

Repeating a committed old-digest request returns generic `unavailable`. It does
not reconstruct the prior result, increment again, write a second audit, or
create a replay record. A later new-digest-to-next-digest rotation is a distinct
operation.

## 29. Lost-response compatibility

If a caller loses the response after commit, database state still contains only
the new digest on the same row; the old digest is unusable and no raw token is
stored for repair. A later BFF must require fresh authentication when it cannot
deliver the replacement Cookie. G16U implements no BFF or Cookie.

## 30. Auth0/Cookie separation

Rotation performs no Auth0, OIDC, OAuth, email, or other network call. Audit
provider compatibility remains internal. Raw token generation, `s1` encoding,
Cookie flags, CSRF, HTTP timing, and response delivery remain outside this slice.

## 31. Concurrency outcomes

Same-session rotations serialize and re-read: one lawful old-digest commit wins
and a waiter returns unavailable. Sequential rotations retain the UUID and
monotonic counter. Shared session-set locking preserves G16S touch/revoke and
G16Q sign-in/eviction commit-order outcomes, prevents an eleventh active session,
and avoids contradictory terminal mutations. Same-new-digest races have at most
one winner and complete rollback for conflicts.

## 32. RLS preservation

Policy delta is zero. All six business tables retain ENABLE/FORCE RLS and the
exact 25-policy names, commands, roles, and predicates. Rotation reuses the
existing auth-function-owner SELECT/UPDATE/INSERT policy paths.

## 33. ACL and EXECUTE delta

One logical rotation ACL group grants auth function owner column-level UPDATE on
the exact five mutation columns, with no table-wide UPDATE or grant option. One
EXECUTE signature is granted only to `gmi_auth_runtime`. Target counts are 27
logical ACL groups and 9 auth-runtime EXECUTE signatures.

## 34. SECURITY DEFINER hardening

The function is `SECURITY DEFINER`, `VOLATILE`, `PARALLEL UNSAFE`, strict, not
leakproof, owned by `gmi_auth_function_owner`, and fixes search path to
`pg_catalog, gmi, pg_temp`. PUBLIC EXECUTE is revoked immediately. No other
runtime role receives EXECUTE or direct table privileges.

## 35. Upgrade preconditions and order

Upgrade proves exact predecessor head/catalog, roles, ownership, grants,
policies, constraints, function inventory, audit names, and immutable predecessor
hashes before DDL. It takes ACCESS EXCLUSIVE locks in lexical order on
`application_sessions`, `security_audit_events`, and `users`; rebuilds only the
five audit constraints; grants the exact columns; creates/hardens the function;
then proves the exact target catalog before Alembic advances the version row.

## 36. Downgrade and data preservation

Downgrade targets `g16r0009` and fails before destructive work when rotation
audit history, dependencies, overloads, ownership/ACL/config drift, grant drift,
policy/RLS drift, constraint drift, or catalog drift exists. A lawful downgrade
drops the exact function with `RESTRICT`, restores G16S grants and constraints,
and preserves changed digest, counter, timestamps, metadata, UUIDs, and
revocation state. It never deletes audit history to force compatibility.

## 37. Historical migration immutability

All nine predecessor migrations remain byte-identical. Their SHA-256 values are:

| Revision | SHA-256 |
| --- | --- |
| `g16b0001` | `980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a` |
| `g16c0002` | `c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804` |
| `g16g0003` | `27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8` |
| `g16i0004` | `f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7` |
| `g16j0005` | `f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f` |
| `g16l0006` | `d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564` |
| `g16n0007` | `92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8` |
| `g16p0008` | `b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c` |
| `g16r0009` | `784694d9a59a721ea0d6d708b47d8ec2afc3942b39a17aa44a922dca73aa272d` |

## 38. Unit/static acceptance

Unit and static acceptance covers exact record shapes and validation, defensive
copies, integer and time boundaries, result invariants, exact typed gateway SQL,
one-row/key-order enforcement, safe error translation, UoW preservation, exact
14-name audit mapping, linear graph, offline SQL, locks, grants, constraints,
downgrade guards, prohibited SQL, and predecessor hashes.

## 39. Real PostgreSQL acceptance

The repository-owned major-18 verifier exercises PostgreSQL 18.6 catalog,
ownership, RLS, ACL, EXECUTE, success, continuous rotation, generic unavailable,
digest/event collisions, counter ceiling, concurrent same-session, touch,
current-revoke, ordinary sign-in, count-ten eviction, same-new-digest, and
digest-lock-key collision outcomes, temporary relation/function and search-path
poisoning resistance, old/new pre-auth resolution, replay/no-grace, guarded
downgrade, row preservation, re-upgrade, full lifecycle, and cleanup with zero
mandatory skips.

## 40. Application 30/30 no-connect preservation

No-connect acceptance retains exactly 30 method/path operations and 30 health
capabilities with missing and unreachable database configuration. API startup
imports no PostgreSQL composition and creates no Engine or connection. Report
History, Project Records, and Manual Intake remain filesystem-backed.

## 41. Privacy and safe output

Runtime code and verifier emit no raw token, digest, UUID, metadata, SQL,
credential, database URL, endpoint, provider subject, email, or local absolute
path. Failure output is limited to the closed safe category
`application_session_rotation_failed` and the existing bounded categories.

## 42. Cleanup

Acceptance closes Sessions and workers, disposes Engines, returns migrations to
base where required, removes synthetic rows, roles, memberships, task database,
listener/container/volume/network, task-only image when required, and external
temporary roots. Cleanup failure is a hard failure.

## 43. Verification results

Automatic Setup authority, `pip check`, full Ruff format/check, strict mypy,
focused tests, clean and hostile full pytest, clean and hostile offline CLI,
Alembic graph/offline SQL, 30/30 no-connect, PostgreSQL 18.6 with zero mandatory
skips, static/documentation/privacy checks, protected-path checks, and cleanup are
the required delivery gates. The delivered checkpoint records their exact
completed results in repository operational history.

## 44. AuthDB-3C and AuthDB-4 exclusions

AuthDB-3C own-session inventory, revoke-one-other, and revoke-all remain future
work. AuthDB-4 provider events, account lifecycle/deletion, and operator controls
also remain future. G16U creates no schema, function, service, or route for them.

## 45. Provider-neutral/Auth0/BFF sequencing

The required sequence remains database foundations, later provider-neutral
services, Auth0 adapter, FastAPI BFF, opaque Cookie/CSRF controls, then React
account UX. G16U advances only the database/persistence foundation and does not
skip that sequence.

## 46. Compatibility and current product state

G16U is compatible with G16Q active-session capacity and stable eviction and
with G16S touch/revoke through the shared per-user lock domain. The hosted
individual-account v1.0 target remains planning authority. The shipped product
remains the local filesystem-backed 30/30 runtime without browser authentication.

## 47. Delivery

G16U uses direct fast-forward delivery: a local-only feature branch, one material
commit titled `feat: add application-session rotation`, fast-forward into clean
`main`, push only `main`, then an exact two-file pushed-status correction titled
`docs: record Phase 6G-G16U push status` and a second `main` push. There is no PR,
merge commit, tag, or GitHub Release action.

## 48. Later G16U.1 correction relationship

[G16U.1](phase_6g_g16u_1_g16u_starting_authority_tree_correction_and_closure_alignment.md)
corrects only the recorded starting tree. The runtime implementation, migration,
source, tests, verifier, inventory, closure result, material commit, and status
commit are unchanged.

## 49. Later G16V own-session management planning relationship

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later closes the docs-only AuthDB-3C exact contract. G16U remains Closed at
implemented head `g16t0010`; rotation source, migration, tests, verifier,
same-row identity, no-grace behavior, provider alias, and inventory remain
unchanged. Future `g16v0011`, the safe summary, and both planned revocation
functions do not exist. G16V creates no runtime or FastAPI composition, and
AuthDB-4 remains future.

## 50. Later G16W own-session management implementation relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later advances the linear head to `g16v0011` and implements G16V's safe summary,
authenticated access narrowing, revoke-one-other, and revoke-all. G16U remains
Closed: same-row identity, no-grace rotation, digest/counter mutation, exact
`session_rotated` audit, source, migration, tests, verifier, and canonical tree
metadata remain unchanged. Both new mutations share the session-set lock with
rotation. FastAPI composition and AuthDB-4 remain future.

## 51. Later G17F provider-neutral rotation-service contract

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) later exactizes one
future service over G16U's unchanged same-row rotation runtime. The service may
generate one fresh s1/new digest and replacement c1 before one function-only
UoW call, but generic database `unavailable` retains the Cookie and discloses no
terminal reason. Commit ambiguity and known commit followed by close failure
instead require reauthentication and clear intent. G17F adds no schema,
migration, function, gateway, UoW, verifier, or current FastAPI composition.

## 52. Later G17G application-service runtime relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later uses
G16U's existing request/result/gateway/UoW and database function once, with no
change to persistence source or database inventory. One fresh digest replaces
the old digest on the same row and the existing function remains the sole owner
of the `session_rotated` audit. Exact generic unavailable retains and publishes
no replacement; commit ambiguity and post-commit close failure require
reauthentication. Only successful commit and close expose the request-local
replacement intent to a future caller. FastAPI and browser transport remain
uncomposed.
