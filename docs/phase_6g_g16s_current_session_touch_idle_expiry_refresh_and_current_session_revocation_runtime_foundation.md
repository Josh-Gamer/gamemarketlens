# Phase 6G-G16S — Current-Session Touch, Idle-Expiry Refresh, and Current-Session Revocation Runtime Foundation

## 1. Classification and starting authority

G16S is a bounded backend/database-security runtime slice implementing AuthDB-3A.
It starts from pushed `main` `673de94ba7788114e8a0c33cbb16752d06169c49`,
title `docs: record Phase 6G-G16R.1 push status`, tree
`69fe898aceec50aea564dd033a1688daa8a701e1`, sole parent
`b878fb0139c1232b20770a9c18ff4e0ee39f2f32`. The result is an implemented,
uncomposed persistence foundation, not a shipped authentication capability.

## 2. G16R and G16R.1 closure revalidation

G16R remains Closed planning and G16R.1 remains a Closed contract correction.
Independent source, migration, test, graph, catalog, and documentation inspection
revalidated both as **Pass**. G16S implements the corrected exact-`auth0`
AuthDB-3A contract while both predecessors remain Closed.

## 3. Relationship to G15/G16A/G16H/G16J/G16Q/G16R/G16R.1

G15 remains the hosted-workspace operating-model authority; G16A remains the
PostgreSQL persistence architecture authority; G16H retains Auth0, Cookie, CSRF,
opaque-session, and BFF sequencing; G16J retains the authentication-database
decomposition. G16Q remains Closed and supplies stable count-ten eviction plus
the shared per-user session-set lock domain. G16R and G16R.1 supply the exact
implemented contract and provider correction.

## 4. Exact material boundary

The slice adds two provider-neutral request/result pairs, two function-only auth
gateway methods, one linear migration, the exact audit-mapping expansion, focused
tests, the real-database verifier expansion, and authority documentation. It does
not add FastAPI composition, configuration, dependency declarations, frontend,
WebExtension, provider transport, or deployment behavior.

## 5. Current-application preservation

The current application remains filesystem-backed with exactly 30 FastAPI
method/path operations and 30 health capabilities. Startup performs no database
connection and exposes no current-session HTTP operation.

## 6. Revision identity and graph

The single linear head is `g16r0009`, parent `g16p0008`:

```text
g16b0001 → g16c0002 → g16g0003 → g16i0004 → g16j0005
→ g16l0006 → g16n0007 → g16p0008 → g16r0009
```

No branch point or merge point exists.

## 7. Exact implemented inventory

Current head has 9 revisions, 6 business tables, 69 columns, 31 indexes,
25 FORCE-RLS policies, 10 production functions, 26 auth-function-owner ACL
groups, 8 auth-runtime EXECUTE signatures, 8 capability roles, 5 environment
login classes, 3 capability-role memberships, 5 environment-login memberships,
4 Engine/Session families, 16 authorization failure categories, and 13 audit
event names.

## 8. Provider-neutral Python contracts

`CurrentApplicationSessionTouchRequest` and
`CurrentApplicationSessionRevocationRequest` validate exact UUID, 32-byte opaque
digest, signed-bigint lock key, and aware UTC timestamp inputs. Their result
records expose only bounded `available`/`unavailable` and
`revoked`/`unavailable` projections.

## 9. Function-only gateway evolution

`AuthPersistenceGateway` and `PostgresqlAuthPersistenceGateway` expose exact
`touch_current_application_session` and
`revoke_current_application_session` methods. Typed SQL binds preserve fixed
parameter order and exact result-key order. No generic repository method is
treated as AuthDB-3A authority.

## 10. Byte-identical auth UoW

`storage/postgresql/unit_of_work.py` remains byte-identical. The existing auth
unit of work supplies the expanded gateway through one caller-owned auth Session,
with explicit commit, rollback, and inactive-state protection unchanged.

## 11. Security-audit mapping evolution

The SQLAlchemy mapping expands exactly five audit check constraints for
`session_touched` and `session_revoked`. The table, columns, nullability, index
inventory, policies, and all unrelated constraints remain unchanged.

## 12. Exact provider-alias preservation

`provider_alias` remains non-null text constrained to exact `auth0`. Both new
audit rows insert `provider_alias = 'auth0'`; the provider constraint is never
dropped, recreated, widened, or weakened.

## 13. Touch function identity and signature

`gmi.touch_current_application_session(uuid, uuid, bytea, bigint,
timestamptz, uuid, uuid)` returns outcome, user ID, session ID, last-seen time,
idle-expiry time, and a timestamp-update flag.

## 14. Current-session proof

Touch requires an active expected user, the exact expected session, exact token
digest, no revocation, non-expired idle and absolute windows, finite bounded
observation time, and no backward timestamp. Authentication mismatch returns one
generic unavailable projection without mutation or audit.

## 15. Five-minute coalescing

An observation before `last_seen_at + 5 minutes` returns the stored timestamps,
sets `timestamps_updated` false, and creates no write or audit. At the boundary
the mutation is eligible and `timestamps_updated` is true.

## 16. Idle-expiry refresh and absolute ceiling

Persisted touch writes only `last_seen_at` and `idle_expires_at`. The new idle
expiry is `least(observed_at + 12 hours, absolute_expires_at)`, so touch never
extends the absolute lifetime.

## 17. Touch audit and cardinality

Each persisted touch inserts exactly one `session_touched`/`succeeded` audit row
with null reason, attempt, intent, and external identity; exact `auth0`, user,
session, event, and correlation linkage are preserved. Coalesced and unavailable
calls insert zero rows.

## 18. Revoke function identity and signature

`gmi.revoke_current_application_session(uuid, uuid, bytea, bigint,
timestamptz, uuid, uuid)` returns outcome, user ID, session ID, revocation time,
and revocation reason.

## 19. Current-session local revocation

Revocation uses the same current-session proof, writes only `revoked_at` and
`revocation_reason = 'user_logout'`, and returns `revoked`. A repeat call or an
unavailable session returns one generic unavailable projection with no write.

## 20. Logout/Auth0 separation

`user_logout` is a local application-session reason. No Auth0 logout, provider
session termination, OIDC end-session request, browser Cookie mutation, or
network call is performed.

## 21. Revocation audit and cardinality

Each successful local revocation inserts exactly one
`session_revoked`/`succeeded` audit with reason `user_logout`, exact `auth0`,
user/session/correlation linkage, and null attempt, intent, and external identity.
Repeat and unavailable calls insert zero rows.

## 22. Shared session-set lock domain

Both operations accept the provider-neutral per-user session-set lock key and
take the same advisory-lock domain used by G16Q sign-in issuance and eviction.
Correctness does not rely on global lock-key uniqueness.

## 23. Exact lock order

Each function locks the expected user row, then the per-user advisory lock, then
the target session row. Event identifiers are locked in deterministic numeric
order when a persisted audit is eligible.

## 24. Concurrency outcomes

Touch/touch serializes to one eligible mutation when observations share a
boundary. Touch/revoke, revoke/revoke, revoke/sign-in, and interactions with G16Q
eviction follow commit order without contradictory terminal state, duplicate
audit, cross-user mutation, or deadlock. Event-ID collision raises the existing
safe conflict and rolls back the complete transaction.

## 25. RLS preservation

Policy delta is zero. All 25 exact policies remain enabled and forced, including
the existing auth-function-owner SELECT, UPDATE, and audit INSERT paths.

## 26. ACL and EXECUTE delta

The migration adds one logical UPDATE ACL group for
`application_sessions(last_seen_at, idle_expires_at)` and two exact auth-runtime
EXECUTE signatures. Revocation reuses the existing revoked-at/reason grant.

## 27. SECURITY DEFINER hardening

Both PL/pgSQL functions are `VOLATILE`, `PARALLEL UNSAFE`, `STRICT`,
`SECURITY DEFINER`, non-leakproof, owned by `gmi_auth_function_owner`, and use
fixed `search_path = pg_catalog, gmi, pg_temp`. PUBLIC has no EXECUTE.

## 28. Upgrade preconditions and order

Upgrade proves exact `g16p0008` graph/catalog/provider state and absence of new
overloads. After role-safe data checks it locks application sessions, security
audits, and users in lexical order, evolves five constraints, grants the exact
column privilege, creates the functions, grants runtime EXECUTE, and verifies
the final catalog before restoring the session role.

## 29. Downgrade and data preservation

Downgrade fails closed on lifecycle audit history, `user_logout`, unexpected
dependencies, overloads, grant drift, function drift, or catalog drift. A clean
downgrade removes two functions and EXECUTEs, restores the predecessor UPDATE
grant and five constraints, and preserves already written touch timestamps.

## 30. Historical migration immutability

`g16b0001` through `g16p0008` remain byte-identical at their recorded SHA-256
digests. G16S changes only the new linear child migration.

## 31. Unit/static acceptance

Contract, gateway, mapping, migration, graph, hash, catalog, UoW, and verifier
tests cover exact field order, runtime type guards, SQL bind/result shape,
function hardening, offline SQL, predecessor immutability, and safe summary
closure.

## 32. Real PostgreSQL acceptance

The canonical verifier owns one task database and task role family, requires
PostgreSQL 18.6, runs all nine revisions, exercises touch/revoke behavior,
concurrency, role and catalog boundaries, guarded downgrade/re-upgrade, full
base cycles, and reports zero mandatory skips.

## 33. Application 30/30 no-connect preservation

Application import and health-capability inspection retain exact 30/30 without a
reachable database. The new migration and gateway are not imported into FastAPI
composition.

## 34. Privacy and safe output

Requests keep token digests and identifiers out of representation. The verifier
emits only bounded counts and pass/fail fields; it does not emit database URLs,
credentials, role suffixes, token material, digests, or generated identifiers.

## 35. Cleanup

Verifier success and failure paths dispose four Engine families, remove rows and
scratch objects, revoke task grants, drop task roles, clear credentials, and
empty the task database before external task infrastructure removal.

## 36. Verification results

Delivery evidence comprises environment/editable-install checks, Ruff, strict
mypy, focused and clean/hostile full pytest, clean/hostile offline CLI, Alembic
heads/history/offline SQL, 30/30 no-connect, static/privacy checks, and the
PostgreSQL 18.6 zero-skip verifier. Frontend, WebExtension, browser, real Chrome,
native download, Auth0, OIDC, email, live-provider, hosted-deployment,
backup/PITR, and Gate 2 are omitted and not passed.

## 37. AuthDB-3B/3C and AuthDB-4 exclusions

Rotation, own-session inventory/set revocation, broader account lifecycle, token
keyring runtime, and hosted authentication remain outside G16S. AuthDB-3B,
AuthDB-3C, and AuthDB-4 remain unapproved and unimplemented.

## 38. Provider-neutral/Auth0/BFF sequencing

The database contracts accept already validated provider-neutral inputs. A later
BFF remains responsible for Cookie and CSRF checks, opaque-token hashing,
provider interaction, request timing, and HTTP response behavior. G16S adds no
Auth0 adapter or network edge.

## 39. Compatibility and current product state

G16S preserves G16Q eviction/replay, provider constraints, RLS, current
filesystem persistence, automatic reports, Custom Analysis, and all 30/30
application surfaces. The two new functions are implemented but uncomposed.

## 40. Delivery

G16S uses direct fast-forward delivery: one exact material commit followed by a
two-file pushed-status correction. It creates no PR, merge commit, remote feature
branch, force push, tag, Release, asset, or repository-setting mutation.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 41. Later G16T application-session rotation planning relationship

[G16T](phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later closes only the docs-only AuthDB-3B exact contract for future in-place
same-row rotation. G16S remains Closed and unchanged at current head
`g16r0009`; `g16t0010` and `gmi.rotate_application_session` do not exist.
G16T does not modify G16S source, migration, tests, verifier, evidence, or
30/30 preservation. Rotation runtime remains separately unapproved,
unimplemented, and not started; AuthDB-3C and AuthDB-4 remain future.

## 42. Later G16U application-session rotation implementation relationship

[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements the exact G16T contract as linear child `g16t0010`. G16S
remains Closed and its touch/coalescing/idle-refresh/local-revocation semantics
remain unchanged. Rotation and G16S mutations serialize through the shared
per-user session-set lock and re-read the current digest/state after waiting.
AuthDB-3C and AuthDB-4 remain future.

## 43. Later G16V own-session management planning relationship

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later freezes the exact AuthDB-3C future contract. G16S remains Closed and its
touch, coalescing, idle-refresh, local-current-revocation, provider-alias, and
shared session-set lock semantics remain unchanged. The future revoke-one and
revoke-all functions reuse that lock domain, while the safe list remains a
separate authenticated owner-context read. G16V creates no runtime; current head
remains `g16t0010` and AuthDB-4 remains future.

## 44. Later G16W own-session management implementation relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements the G16V contract at `g16v0011`. Revoke-one and revoke-all use
G16S's shared per-user session-set lock and re-prove the current actor after
waiting; concurrent touch and current revoke retain their existing outcomes.
G16S remains Closed, and its coalescing, idle-refresh, local-current-revocation,
audit, and downgrade semantics are unchanged. AuthDB-4 and application
composition remain future.

## Later G17I relationship

G17I separately uses G16S's existing current-session revoke function as the
current-logout persistence edge. The service supplies the exact current digest,
actor/session identities, normalized guard observation, shared actor lock, event
UUID, and correlation ID, then independently validates the `user_logout`
projection. Current commit or close ambiguity produces
`reauthentication_required / clear_cookie`; no retry or post-commit rollback is
introduced. G16S remains Closed and byte-identical.
