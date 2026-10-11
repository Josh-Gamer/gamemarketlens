# Phase 6G-G16E — Transaction-Scoped Ownership Context, Database Role/Grant, Pre-Auth Resolution, and Row-Level Security Architecture Freeze

## 1. Classification and authority

Phase 6G-G16E is an approved docs-only, planning-only database-security
architecture-governance slice. It selects **Option B — planning/security freeze
first**. This document is repository authority for a later, separately approved
implementation; it does not itself approve or implement a PostgreSQL role, grant,
function, policy, migration, transaction context, authentication flow, or
application composition.

After successful delivery:

```text
G16E planning/security architecture: Closed
G16E runtime implementation: not approved and not started
```

That block records G16E's historical closure state. Subsequently, G16F/G16F.1
implemented runtime slice 1 and
[G16G](phase_6g_g16g_four_table_row_level_security_pre_auth_projection_functions_and_cross_user.md)
implemented runtime slice 2. G16E remains the design authority; authentication
and application composition remain unimplemented.

[G16H](../../phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
is the later subordinate authentication/provider planning authority. It selects
Auth0 Customer Identity Cloud and public verified-email self-registration while
leaving authentication runtime and application composition unimplemented.

G16E is the subordinate current authority for transaction-scoped internal owner
context, database access classes, stable capability-role topology, role and grant
ownership, pre-auth lookup functions and projections, four-table RLS, table-owner
and `BYPASSRLS` controls, Alembic versus deployment/IaC security ownership,
managed-PostgreSQL portability, real-database security acceptance, and the RLS/
authentication/source/deployment sequence.

[G16F](phase_6g_g16f_database_capability_roles_transaction_local_owner_context_and_uow_session.md)
and
[G16F.1](phase_6g_g16f_1_migration_executor_function_owner_role_transition_and_schema_privilege.md)
are later implemented subordinate authority. G16F remains Closed. G16F.1
corrects only the migration-to-function-owner `SET` chain, schema-owner database
`CREATE`, function-owner schema `USAGE, CREATE`, and ownership-mechanics verifier.
Neither slice implements this document's RLS policies or production functions.

G16G is the later implemented subordinate authority for those exact RLS policies,
grants, three production pre-auth functions, concrete resolver/read-only UoW, and
real cross-user acceptance. It does not implement authentication, operator
functions, or FastAPI composition.

This classification is exact:

```text
docs-only implementation
planning-only database-security architecture freeze
governance and authority alignment
zero production-runtime implementation
zero database execution
zero provider/model/browser execution
```

## 2. Relationship to G15 and G16A–G16F.1

[G15](../../phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the overall revised-v1.0 product and operating-model authority for
**Bounded Hosted Research Workspace v1.0** under **Model H — Privately Hosted
Individual-Account v1.0**.

[G16A](../../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the overall PostgreSQL persistence, canonical-artifact, repository/UoW,
filesystem-migration, database-test, and recovery architecture authority. Its
broad selection of explicit owner predicates plus RLS, a `NOBYPASSRLS` request
runtime, separate migration and backup roles, and short transactions is unchanged.

[G16B](phase_6g_g16b_postgresql_workspace_sqlalchemy_session_and_alembic_empty_schema_foundation.md),
[G16C](phase_6g_g16c_account_external_identity_invitation_and_application_session_relational.md),
and
[G16D](phase_6g_g16d_account_persistence_repository_ports_postgresql_adapters_and_explicit_unit.md)
remain implemented foundation authority:

| Slice | Current authority | Explicit limit |
| --- | --- | --- |
| G16B | PostgreSQL workspace, synchronous Engine/Session, shared `gmi` metadata/Base, Alembic environment, `g16b0001` empty-schema root | No business schema or application composition |
| G16C | Four account-foundation tables and linear `g16c0002` head | No repository, UoW, RLS, auth, or application composition |
| G16D | Four immutable records, repository ports/adapters, safe errors, one explicit one-Session UoW | No owner context, roles/grants, RLS, auth, or application composition |

G16E narrows the later database-security contract without reopening any prior
slice or treating selected architecture as shipped capability.

## 3. G16D closure and current-runtime preservation

G16D remains **Closed** under the accepted **B — Mixed / Narrow / G16D Closed
with retained limitations** decision. At G16E planning closure, relevant
downstream limitations were:

- cleanup-error observability is narrow;
- post-commit close ambiguity remains a later service/composition concern;
- commit-failure plus rollback-failure category priority remains bounded;
- `revocation_reason` still requires later safe-code discipline;
- concurrent identity/session mutation is not yet proven; and
- RLS, roles, pools, and cross-user acceptance are not implemented.

G16F/G16F.1 and G16G later close the role/context/pool and RLS/cross-user items
without changing the historical G16D result. Authentication and application
composition remain later concerns.

G16E changes no G16D runtime code or test. It does not reinterpret G16D's
repository results as authentication or authorization results.

Phase 6G-G14.2 remains Closed. Overall revised-v1.0 Gate 1 remains **Mixed /
Narrow — accepted with retained bounded limitations**. G16E neither reopens that
closure nor starts Gate 2.

The shipped product remains the local Python modular monolith with local FastAPI,
React, the optional loopback unpacked Chrome/Edge WebExtension, filesystem-backed
Automatic Report History, filesystem-backed Project Records, one browser-local
Manual Intake draft, seven selected-game report families, exactly 30 FastAPI
method/path operations, and exactly 30 health capabilities.

Current FastAPI composition still imports no PostgreSQL package, constructs no
Engine, Session, or `PersistenceUnitOfWork`, opens no database connection, runs no
Alembic migration, and requires no PostgreSQL for startup.

## 4. Option-B selection and runtime decomposition

Option B freezes the security architecture before any runtime rollout. The later
work is deliberately split so role/context/pool semantics can be proven before
four-table RLS and pre-auth functions become migration authority.

| Work item | Bounded content | Status after G16E |
| --- | --- | --- |
| G16E planning/security freeze | This document and bounded authority alignment | Closed planning; no runtime |
| G16F runtime slice 1 — Database Capability Roles, Transaction-Local Owner Context, and UoW/Session-Family Foundation | Credential-free role manifest; task-database role provisioning; separate authenticated/pre-auth/operator session families; transaction-local context helper; authenticated UoW plumbing; pre-auth function-only interface; real PostgreSQL role/context/pool acceptance | Closed; no RLS, production function, authentication, or composition |
| G16F.1 correction — Migration Executor, Function-Owner Role Transition, and Schema-Privilege Feasibility | Exact migration-login → schema-owner → function-owner `SET` chain; database/schema privilege requirements; synthetic ownership-mechanics acceptance | Closed; zero Alembic revision and zero production function |
| G16G runtime slice 2 — Four-Table RLS, Pre-Auth Projection Functions, and Cross-User Security Acceptance | One linear revision after `g16c0002`; four-table ENABLE/FORCE RLS; exact policies and grants; three pre-auth functions; function ownership/EXECUTE; cross-user, search-path, pool, concurrency, lifecycle, and cleanup acceptance | Closed and implemented; no authentication, operator function, or composition |
| G16H authentication/provider architecture | Auth0 selection; public verified-email self-registration; issuer+subject identity; opaque session, Cookie/CSRF, lifecycle, future auth mutations/BFF sequencing | Closed planning; no tenant, migration, role, function, route, Cookie, or runtime |

G16F/G16F.1 include no table RLS rollout, authentication runtime, or FastAPI
composition. G16G implements the separately approved database-security slice but
includes no OIDC, login, cookie, CSRF, operator function, or FastAPI composition.
The G16G invitation table/resolver are implemented but dormant; G16H's ordinary
self-registration never reads or consumes them.

## 5. Threat and trust boundaries

The architecture distinguishes five trust decisions:

1. Browser credentials, callback parameters, hashes, and session identifiers are
   untrusted inputs.
2. OIDC/OAuth protocol validation, digest validation, lifecycle checks, and
   application authorization belong to the FastAPI BFF and service layer.
3. A pre-auth database projection is bounded lookup data only; it establishes no
   authentication state.
4. Only after independent checks may the application derive one trusted internal
   user UUID and enter an authenticated transaction.
5. Explicit application owner predicates remain mandatory while RLS supplies a
   separate database defense-in-depth boundary.

The protected assets include account lifecycle state, issuer/subject bindings,
invitation and session digests, owner-scoped records, operator authority,
migration credentials, backup visibility, and database object ownership.
Principal threats include IDOR, cross-user reads or writes, connection-pool owner
leakage, role escalation, permissive grants, table-owner or `BYPASSRLS` bypass,
unsafe `SECURITY DEFINER` resolution, token/existence oracles, and operator/
migration credential reuse.

## 6. Database access classes

Distinct future connection and service boundaries are mandatory:

| Access class | Connection boundary | Permitted surface | Forbidden surface |
| --- | --- | --- | --- |
| Schema migration | Deployment-only executor; never a request pool | Controlled Alembic work through `gmi_schema_owner` | Application requests, provider work, ordinary query traffic |
| Ordinary authenticated application runtime | Dedicated authenticated pool | Owner-scoped direct table operations allowed by exact grants and RLS | `BYPASSRLS`, DDL, pre-auth/operator/migration authority |
| Pre-auth resolver | One dedicated pre-auth pool shared by three lookup classes | `EXECUTE` on exactly three independently grantable/revocable functions | Direct table access, mutation, owner context, authentication decisions |
| Operator/admin service | Dedicated operator pool | Purpose-specific functions after application auth, operator authorization, and reauthentication; MFA optional per section 20 | Ordinary table browsing, support impersonation, inherited request-pool authority |
| Backup/restore | Managed control plane or one separately controlled principal | Backup, restore, PITR, and isolated verification | FastAPI or request traffic |

The three pre-auth lookup classes are identity resolver, invitation resolver, and
application-session resolver. They share one capability role and one separate
pool, but remain three exact function grants that can be reviewed, granted, or
revoked independently.

One ordinary request role with `BYPASSRLS` is forbidden. A request connection must
not change among application roles with `SET ROLE`. Authenticated, pre-auth, and
operator credentials must not share a pool. Migration and backup/restore never use
request pools.

## 7. Stable capability roles and environment login principals

### Stable `NOLOGIN` capability roles

These exact environment-independent names are frozen:

| Capability role | Object ownership or privilege surface | Request use |
| --- | --- | --- |
| `gmi_schema_owner` | Owns `gmi`, its tables, and table-owned security objects | Never used by application requests |
| `gmi_authenticated_runtime` | Owner-scoped direct table capability; no object ownership, DDL, or role administration | Ordinary authenticated pool only |
| `gmi_preauth_runtime` | No direct table privilege; `EXECUTE` only on the three pre-auth functions | Pre-auth pool only |
| `gmi_preauth_function_owner` | Owns three pre-auth functions; bounded column `SELECT`; explicit RLS policies; not a table owner | `NOLOGIN`; never granted to callers |
| `gmi_operator_runtime` | No direct table privilege; later exact operator-function `EXECUTE` only | Separate operator pool only |
| `gmi_operator_function_owner` | Owns later purpose-specific operator functions; separately reviewed grants/policies; not a table owner | `NOLOGIN`; never a request principal |

Every capability role is conceptually:

```text
NOLOGIN
NOSUPERUSER
NOCREATEDB
NOCREATEROLE
NOREPLICATION
NOBYPASSRLS
```

`gmi_schema_owner` owns the four application tables but is never a request role.
All four tables later use `FORCE ROW LEVEL SECURITY`. Function-owner roles are
separate from table ownership so `SECURITY DEFINER` execution remains subject to
the explicit role-specific policies.

### Environment-specific login membership

Deployment/IaC supplies environment-specific `LOGIN` principals and credentials.
Concrete login names and passwords are not repository authority.

| Login class | Membership target | `INHERIT` | `SET` | `ADMIN` | Use |
| --- | --- | --- | --- | --- | --- |
| Authenticated request login | `gmi_authenticated_runtime` | `TRUE` | `FALSE` | `FALSE` | Authenticated pool |
| Pre-auth request login | `gmi_preauth_runtime` | `TRUE` | `FALSE` | `FALSE` | Pre-auth pool |
| Operator service login | `gmi_operator_runtime` | `TRUE` | `FALSE` | `FALSE` | Operator pool |
| Migration executor login | `gmi_schema_owner` | `FALSE` | `TRUE` | `FALSE` | Deployment process only |

The stable capability-role graph also contains exactly two deployment-provisioned
memberships:

| Granted role | Member role | `INHERIT` | `SET` | `ADMIN` |
| --- | --- | ---: | ---: | ---: |
| `gmi_preauth_function_owner` | `gmi_schema_owner` | `FALSE` | `TRUE` | `FALSE` |
| `gmi_operator_function_owner` | `gmi_schema_owner` | `FALSE` | `TRUE` | `FALSE` |

The direction is exact: each function owner is granted to `gmi_schema_owner`.
Together with the migration login's one direct membership, this gives the
migration session a valid explicit `SET` chain to every object-owner role without
giving a request principal any owner transition.

No authenticated, pre-auth, or operator request principal may be a member of
`gmi_schema_owner`, a function-owner role, or the migration login; have a
membership chain with `SET TRUE` to a privileged role; or have `BYPASSRLS`,
`CREATEROLE`, `CREATEDB`, or `SUPERUSER`. Request principals receive no `ADMIN`
option. A managed service that cannot express this separation fails the
portability gate.

## 8. Transaction-local owner context

### Exact name and setting method

The exact PostgreSQL application setting is:

```text
app.current_user_id
```

An authenticated UoW sets it with a bound statement equivalent to:

```sql
SELECT pg_catalog.set_config(
    'app.current_user_id',
    CAST(:owner_user_id AS text),
    true
)
```

The third argument is always `true`. Session-scoped `SET
app.current_user_id = ...` and `set_config(..., false)` are forbidden for request
ownership. The UUID is never interpolated into SQL text.

The FastAPI/auth service derives one trusted internal UUID. A typed application
boundary validates it as a UUID. The authenticated UoW requires that value at
construction or entry, explicitly begins/acquires its transaction, and sets the
context before exposing repositories. Repositories neither set, read, nor parse
the setting. Every user-owned repository method retains an explicit
`owner_user_id` predicate.

### Canonical policy expression

Planning examples use this expression consistently:

```sql
NULLIF(
    pg_catalog.current_setting('app.current_user_id', true),
    ''
)::uuid
```

G16E creates no database helper merely to shorten the expression.

### Fail-closed behavior

| Setting state | Required result |
| --- | --- |
| Missing | `current_setting(..., true)` returns `NULL`; comparison is not true; no row access |
| Blank | `NULLIF` returns `NULL`; no row access |
| Malformed non-UUID | UUID cast fails and the transaction fails safely; no fallback/default user |
| Valid UUID | Only rows with that owner UUID can satisfy the authenticated policy |

A malformed value must not be converted into “no user” and allowed to continue.

### Transaction and pool lifecycle

The setting applies to one top-level transaction. `COMMIT` clears it, `ROLLBACK`
clears it, and rollback to a savepoint preceding the set clears it. Every new
authenticated transaction sets it again. Connection reuse must begin without a
prior owner's context.

SQLAlchemy pool rollback-on-return is an additional safety net, not the authority
for clearing. Real-database acceptance must prove transaction-local clearing
directly, including physical connection reuse. No nested UoW or savepoint product
behavior is selected.

## 9. Authenticated/pre-auth/operator UoW and pool boundaries

The future conceptual families are distinct even if later public runtime names
differ:

| UoW family | Credential/pool | Exposed authority | Required invariants |
| --- | --- | --- | --- |
| `AuthenticatedPersistenceUnitOfWork` | Authenticated | Owner-scoped repositories | Requires one UUID; sets transaction-local context before repository exposure; one Session; explicit commit/rollback; no provider/model/browser/network work |
| `PreAuthPersistenceUnitOfWork` | Pre-auth | Exactly three function calls | No owner context; no ordinary repository ports; no direct table `SELECT`; no mutation; establishes no auth state |
| `OperatorPersistenceUnitOfWork` | Operator | Purpose-specific functions only | Authenticated operator-admin principal; reauthentication under section 20; safe audit evidence; no impersonation |

G16D's full repository set must not be exposed through the pre-auth UoW. The
operator UoW does not inherit authority from an authenticated request pool. G16E
defines these boundaries but implements no class, factory, or function.

## 10. Pre-auth identity resolver

The exact conceptual contract is:

```text
gmi.preauth_resolve_external_identity(
    p_issuer text,
    p_subject text
)
```

It returns zero or one row. The exact issuer-plus-subject equality predicate is
inside the function.

| Allowed output | Type/nullability |
| --- | --- |
| `external_identity_id` | UUID |
| `user_id` | UUID |
| `user_role` | TEXT |
| `user_status` | TEXT |
| `user_updated_at` | TIMESTAMPTZ |
| `user_deleted_at` | nullable TIMESTAMPTZ |

It excludes issuer echo, subject echo, normalized email, token material, provider
tokens, OIDC tokens, credentials, and password data. A row establishes only that
one stored binding was found; it does not establish authentication or account
acceptance.

## 11. Pre-auth invitation resolver

The exact conceptual contract is:

```text
gmi.preauth_resolve_invitation(
    p_token_hash BYTEA
)
```

It returns zero or one row.

| Allowed output | Type/nullability |
| --- | --- |
| `invitation_id` | UUID |
| `invited_email` | TEXT |
| `created_at` | TIMESTAMPTZ |
| `expires_at` | TIMESTAMPTZ |
| `consumed_at` | nullable TIMESTAMPTZ |
| `consumed_by_user_id` | nullable UUID |
| `revoked_at` | nullable TIMESTAMPTZ |

It excludes the stored hash, supplied hash, and raw invitation token. A row does
not mean the invitation is valid, current, unused, unrevoked, email-matched, or
authorized.

## 12. Pre-auth application-session resolver

The exact conceptual contract is:

```text
gmi.preauth_resolve_application_session(
    p_session_token_hash BYTEA
)
```

It returns zero or one row.

| Allowed output | Type/nullability |
| --- | --- |
| `session_id` | UUID |
| `user_id` | UUID |
| `created_at` | TIMESTAMPTZ |
| `last_seen_at` | TIMESTAMPTZ |
| `idle_expires_at` | TIMESTAMPTZ |
| `absolute_expires_at` | TIMESTAMPTZ |
| `revoked_at` | nullable TIMESTAMPTZ |
| `user_role` | TEXT |
| `user_status` | TEXT |
| `user_updated_at` | TIMESTAMPTZ |
| `user_deleted_at` | nullable TIMESTAMPTZ |

It excludes stored and supplied session hashes, raw session tokens,
`safe_client_metadata`, `revocation_reason`, OIDC access/refresh tokens, cookies,
and CSRF tokens. A row does not mean the session is active, unexpired, unrevoked,
accepted, or authorized.

### Consolidated input/output boundary

| Function | Inputs | Cardinality | Projection purpose | Never returned |
| --- | --- | --- | --- | --- |
| `gmi.preauth_resolve_external_identity` | issuer text; subject text | 0..1 | Binding ID, user ID, bounded user lifecycle fields | Input echoes, email, credentials, tokens |
| `gmi.preauth_resolve_invitation` | 32-byte digest | 0..1 | Invitation identity and bounded lifecycle fields | Any digest or raw token |
| `gmi.preauth_resolve_application_session` | 32-byte digest | 0..1 | Session/user identity and bounded lifecycle fields | Any digest, raw token, metadata, reason, cookie, CSRF value |

The application validates both digest inputs as exactly 32 bytes before database
execution. Database behavior remains fail closed for malformed input.

## 13. `SECURITY DEFINER` hardening

All three functions are frozen with these properties:

```text
SECURITY DEFINER
owner: gmi_preauth_function_owner
owner: NOLOGIN and NOBYPASSRLS
owner: not a table owner
volatility: STABLE, never IMMUTABLE
STRICT where compatible with the final implementation
zero or one returned row
no side effect
no dynamic SQL
no temporary-table dependency
no LEAKPROOF claim
fully schema-qualified object references
secure search_path: pg_catalog, gmi, pg_temp
pg_temp last
PUBLIC EXECUTE revoked in the same migration transaction
EXECUTE granted only to gmi_preauth_runtime
```

The functions do not log input, output, hash, issuer, subject, or identity values.
The function owner receives only required column-level `SELECT` and explicit RLS
`SELECT` policies. The caller receives no table privilege and no membership in the
function-owner role. A caller can reach only the reviewed function body.

Function creation and replacement must keep `REVOKE ... FROM PUBLIC` and the
exact caller grant in the same migration transaction so no default-public execute
window exists. Temporary-object/search-path poisoning, unintended overloads, and
object-resolution changes are mandatory real-database tests.

## 14. Schema, table and function grant matrix

### Schema and function surface

| Principal | `gmi` schema | Tables | Functions | Explicit exclusions |
| --- | --- | --- | --- | --- |
| `PUBLIC` | No `CREATE`; no app authority | No application table privilege | No pre-auth `EXECUTE` | No ambient access |
| `gmi_authenticated_runtime` | `USAGE`; no `CREATE` | Exact direct grants below | No pre-auth/operator function authority by default | No DDL or broad grants |
| `gmi_preauth_runtime` | `USAGE`; no `CREATE` | None | `EXECUTE` on exactly three pre-auth functions | No direct read or mutation |
| `gmi_preauth_function_owner` | `USAGE`, `CREATE`; no grant option | Required column-level `SELECT`, constrained by explicit RLS policies | Owns exactly three pre-auth functions | No table ownership or mutation; schema `CREATE` exists only for owned function lifecycle |
| `gmi_operator_runtime` | `USAGE`; no `CREATE` | None | Later exact operator functions only | No direct browsing |
| `gmi_operator_function_owner` | `USAGE`, `CREATE`; no grant option | Later reviewed minimum plus policies | Owns later operator functions | No table ownership; schema `CREATE` exists only for owned function lifecycle |

No request role receives `TRUNCATE`, `REFERENCES`, `TRIGGER`, `ALTER`, `DROP`,
`CREATE`, or `ALL PRIVILEGES`.

### Per-table command and RLS summary

Every table later receives both `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL
SECURITY`. Request roles are not table owners and are `NOBYPASSRLS`.

| Table | Authenticated direct grant | Authenticated policy | Pre-auth function-owner access | Authenticated INSERT/DELETE |
| --- | --- | --- | --- | --- |
| `gmi.users` | `SELECT` only | `SELECT` own | Exact projection columns; role-specific `SELECT` policy | None / none |
| `gmi.external_identities` | `SELECT`; column `UPDATE` on `normalized_email`, `email_verified`, `last_seen_at` | `SELECT` own; `UPDATE` own with `USING` and `WITH CHECK` | Exact lookup/projection columns; role-specific `SELECT` policy | None / none |
| `gmi.invitations` | None | No authenticated owner policy | Exact lookup/projection columns; role-specific `SELECT` policy | None / none |
| `gmi.application_sessions` | `SELECT`; column `UPDATE` on `session_token_hash`, `last_seen_at`, `idle_expires_at`, `revoked_at`, `revocation_reason`, `rotation_counter`, `safe_client_metadata` | `SELECT` own; `UPDATE` own with `USING` and `WITH CHECK` | Exact lookup/projection columns; role-specific `SELECT` policy | None / none |

### Deterministic policy names

Policy names use:

```text
rls_<table>_<role-class>_<command>_<scope>
```

Frozen examples are:

```text
rls_users_authenticated_select_own
rls_external_identities_authenticated_select_own
rls_external_identities_authenticated_update_own
rls_application_sessions_authenticated_select_own
rls_application_sessions_authenticated_update_own
rls_users_preauth_function_select
rls_external_identities_preauth_function_select
rls_invitations_preauth_function_select
rls_application_sessions_preauth_function_select
```

The later runtime may use these exact names unless a separately approved contract
proves a better deterministic scheme.

## 15. `gmi.users` RLS

`gmi_authenticated_runtime` receives `SELECT` only. It receives no direct
`INSERT`, `UPDATE`, or `DELETE`.

The authenticated policy is `FOR SELECT TO gmi_authenticated_runtime` with a
`USING` predicate equivalent to:

```sql
user_id = NULLIF(
    pg_catalog.current_setting('app.current_user_id', true),
    ''
)::uuid
```

Ordinary users never directly update `role`, `status`, `deleted_at`, `created_at`,
or `updated_at`. First-login creation, lifecycle changes, role changes, deletion,
and export remain later purpose-specific auth/service function scope.

`gmi_preauth_function_owner` receives only identity/session resolver projection
columns and an explicit RLS `SELECT` policy. It receives no mutation authority.

## 16. `gmi.external_identities` RLS

Authenticated direct grants are `SELECT` and column-level `UPDATE` only for:

```text
normalized_email
email_verified
last_seen_at
```

The authenticated `SELECT` policy is own rows only. The `UPDATE` policy uses both
`USING` and `WITH CHECK` so `user_id` equals the transaction-local owner before
and after the update. Column grants plus policy prevent changes to
`external_identity_id`, `user_id`, `issuer`, `subject`, and `created_at`.

The pre-auth function owner receives only columns required for exact
issuer-plus-subject equality and the bounded projection, plus an explicit RLS
`SELECT` policy. An authenticated user may list/read all own identities but may
not resolve or enumerate another user's identity. Linking, insertion, unlinking,
and deletion remain later auth-service scope.

## 17. `gmi.invitations` RLS

The ordinary authenticated runtime receives no direct `SELECT`, `INSERT`,
`UPDATE`, or `DELETE` and no owner policy. A pending invitation does not become
visible merely because `consumed_by_user_id` is `NULL` or later equals a user.

The pre-auth function owner receives only columns required by
`gmi.preauth_resolve_invitation` and an explicit RLS `SELECT` policy. Invitation
issuance, revocation, and consumption remain later purpose-specific auth/operator
function scope. G16D's full `InvitationRepository` must not be exposed through
ordinary authenticated composition merely because it exists.

## 18. `gmi.application_sessions` RLS

Authenticated direct grants are `SELECT` and column-level `UPDATE` only for:

```text
session_token_hash
last_seen_at
idle_expires_at
revoked_at
revocation_reason
rotation_counter
safe_client_metadata
```

The authenticated `SELECT` policy is own rows only. The `UPDATE` policy uses both
`USING` and `WITH CHECK` so `user_id` equals the transaction-local owner before
and after the update. Column grants plus policy prevent changes to `session_id`,
`user_id`, `created_at`, and `absolute_expires_at`.

The pre-auth function owner receives only columns needed by
`gmi.preauth_resolve_application_session` and an explicit RLS `SELECT` policy.
Ordinary users may later list and revoke their own sessions through bounded
services, but may never read or mutate another owner's session. Session insertion
remains later auth-session issuance scope.

No ordinary authenticated `INSERT` or `DELETE` policy exists on any of the four
tables. First-login bootstrap, identity linking, invitation consumption, session
issuance, account deletion, and operator lifecycle changes require later exact
purpose-specific security-function contracts and separate approval.

## 19. Application predicates plus RLS defense in depth

The authority layers remain distinct:

| Layer | Owner | Meaning |
| --- | --- | --- |
| Application authentication/authorization | FastAPI BFF and service policy | Whether a trusted request may attempt a use case |
| Explicit owner predicate | Every owner-scoped repository method | The application-selected row scope |
| RLS | PostgreSQL | Defense in depth against cross-owner access |
| Pre-auth projection | Exact lookup function | Bounded data for later independent evaluation only |

RLS does not replace BFF authorization. Application and RLS predicates are
deliberately duplicated and must authorize the same row set.

Missing context normally produces no visible or mutable rows. Owner mismatch and
absent row remain indistinguishable at repository/service boundaries. A direct
permission error or unexpected policy failure is an internal persistence/security
outcome, not automatic user-facing `403` authority.

Public errors do not leak SQL, parameters, policy/function/role/table/constraint
names, record values, issuer, subject, email, UUID, hash, credential, connection
value, or stack trace. Constraint failures remain generic safe categories.

PostgreSQL referential-integrity checks can bypass RLS. Foreign-key or unique-
constraint behavior must therefore never serve as a secret-existence oracle.
Owner and pre-auth existence decisions come only from explicit bounded lookup and
service results.

### Pre-auth acceptance sequence

```text
receive untrusted browser credential or OIDC callback
→ validate protocol material outside PostgreSQL
→ compute or validate a bounded digest where applicable
→ call one exact pre-auth projection function
→ treat its result as lookup data only
→ independently evaluate account, invitation, or session lifecycle
→ obtain one internal user UUID only after those checks
→ open an authenticated owner-scoped UoW
→ re-read owner-authoritative state where needed
→ apply service authorization
→ only then establish an authenticated request
```

A lookup result does not establish successful authentication, an active user, a
permitted role, a valid invitation, an accepted session, an authorized request,
email authority, or provider-token validity. Issuer plus subject remains external
identity authority. Normalized email remains a provider snapshot.

## 20. Operator/admin and backup/restore paths

**Current amendment — October 10, 2026, explicit user direction.** Administrator
accounts do not require MFA. This supersedes only the mandatory operator-MFA
condition in this document and inherited operator-MFA prerequisites for the
current management-centre implementation and acceptance. Existing optional MFA
is not disabled. Fresh reauthentication, exact stable identity/session/grant
binding, server-side authorization, revocation, dedicated operator connections
and audit remain required. No provider setting or production grant is adopted
by this amendment. Historical MFA-only checks are not acceptance of this change.

`users.role = operator_admin` is an application role value. It does not select or
assume a PostgreSQL role and does not grant operator credentials.

Operator access requires ordinary application authentication,
`operator_admin` authorization, purpose-bound reauthentication without mandatory
MFA, a separate operator service connection, purpose-specific
`SECURITY DEFINER` functions, no ordinary table browsing, no support
impersonation, and a safe audit event for every action. Later functions require
bounded fields such as actor user ID, subject user ID where applicable, a closed
reason code, request correlation ID, and operation kind. G16E defines no function
body or auth behavior. Operator database use must be independently revocable.

Backup/restore belongs to the managed PostgreSQL control plane or one separately
controlled principal. It may require privileged visibility but is never an
application role or pool and is never reused by FastAPI. G16E provisions no role
and selects no managed provider.

## 21. Alembic versus deployment/IaC ownership

### Deployment/IaC ownership

Deployment/IaC owns:

```text
managed PostgreSQL instance/provider provisioning
environment-specific LOGIN roles
credentials and secret-manager entries
stable NOLOGIN capability-role provisioning
role-membership options
`CREATE` on the selected environment database for `gmi_schema_owner`, without grant option
network access and TLS configuration
backup/PITR control-plane permissions
migration executor identity
```

Alembic never creates or drops cluster-level roles. No role password or concrete
environment login name enters Git. A schema migration may reference the stable
capability-role names only after deployment preflight proves exact roles,
attributes, memberships, and schema-owner database `CREATE` authority exist. The
database privilege is not `CREATEDB`, database ownership, a concrete database name
in Git, or a credential.

### Future Alembic ownership

A separately approved security revision owns:

```text
ENABLE ROW LEVEL SECURITY
FORCE ROW LEVEL SECURITY
CREATE POLICY and DROP POLICY
three pre-auth SECURITY DEFINER functions
function-owner `USAGE, CREATE` on schema `gmi`, without grant option
function creation while the dedicated function-owner role is current
REVOKE PUBLIC EXECUTE
exact function EXECUTE grants
schema/table/column grants to stable capability roles
ownership alignment inside the application database
```

G16E creates no revision. Current Alembic authority remains `g16b0001` root,
`g16c0002` head, and revision count two.

### Controlled deployment sequence

```text
deployment/IaC provisions six stable roles and four environment login classes
→ deployment provisions four login memberships and two stable owner-role memberships
→ deployment grants environment-database CREATE to gmi_schema_owner
→ deployment validates exact attributes, membership options, privileges, and no request-owner SET path
→ controlled migration executor uses SET LOCAL ROLE gmi_schema_owner for schema/table/policy/grant work
→ migration grants exact gmi USAGE, CREATE to function owners without grant option
→ migration uses SET LOCAL ROLE gmi_preauth_function_owner before creating/replacing pre-auth functions
→ migration uses SET LOCAL ROLE gmi_operator_function_owner before later operator functions
→ migration returns to gmi_schema_owner through the session user's allowed role set when needed
→ Alembic upgrades one linear history
→ post-migration verifier checks roles, grants, policies, and functions
→ application request credentials become active
```

Production application startup never runs Alembic.

For a future upgrade from `g16c0002`, the migration first inspects the exact owner
of `gmi` and its four known tables. It transfers only those exact objects, only
when the migration session currently owns them and has the valid `SET` chain to
`gmi_schema_owner`. An unexpected owner is a stop condition. There is no
superuser fallback, broad ownership rewrite, or cascading ownership rewrite.

## 22. Downgrade and rollback

A future security-revision downgrade must:

1. stop or drain affected request traffic;
2. revoke request `EXECUTE` and table grants first;
3. select each dedicated function-owner role through the validated `SET` chain,
   then drop or replace only its exact security functions;
4. drop policies;
5. remove `FORCE`/`ENABLE RLS` only when returning to the exact prior schema
   contract;
6. leave cluster roles and credentials under deployment/IaC ownership; and
7. prove no request principal gains unrestricted table access during transition.

Database/schema privilege revocation, when required by an approved downgrade,
returns to `gmi_schema_owner` through the same migration-session role set. It does
not use a request role, superuser fallback, or unvalidated owner transfer.

Alembic downgrade does not drop environment roles. If safe downgrade cannot be
proven after incompatible writes, use a forward corrective migration or an
accepted restore/PITR plan. Application rollback never silently downgrades the
database.

## 23. Managed-PostgreSQL portability

G16E selects no vendor. A candidate provider must pass every required capability:

| Required capability | Acceptance evidence | Failure result |
| --- | --- | --- |
| Custom `gmi` schema | Create/own/use boundary works without request ownership | Stop/rebaseline |
| Stable `NOLOGIN`, `NOBYPASSRLS` roles | Exact attributes can be provisioned | Stop/rebaseline |
| Membership with `SET FALSE` for request roles | Exact membership semantics are supported | Stop/rebaseline |
| Migration-to-owner `SET TRUE` chain | Migration login can select schema owner and both function owners; request roles cannot | Stop/rebaseline |
| Database/schema `CREATE` privileges | Schema owner can create the application schema and function owners can create only their owned functions | Stop/rebaseline |
| Separate migration principal | Request configuration cannot reach migration authority | Stop/rebaseline |
| RLS and `FORCE ROW LEVEL SECURITY` | Four-table owner and role behavior matches PostgreSQL contract | Stop/rebaseline |
| `SECURITY DEFINER`, function ownership, function-level `EXECUTE` | Exact owner/caller split and revocation work | Stop/rebaseline |
| Custom transaction-local settings | `app.current_user_id` behaves transaction locally through the pool | Stop/rebaseline |
| TLS hostname/certificate verification | Client can require verified TLS | Stop/rebaseline |
| Backup/PITR and isolated restore | Managed recovery can be exercised separately | Stop/rebaseline |
| Portable logical export | Provider exit produces a usable PostgreSQL export | Stop/rebaseline |

The provider must support the exact design without making the ordinary request
role a table owner or granting it `BYPASSRLS`. The model is not weakened to fit a
provider.

## 24. Real-PostgreSQL security acceptance matrix

Future acceptance is zero-skip against real PostgreSQL 18. Unit mocks do not
substitute for database semantics.

| Area | Minimum real-database proof |
| --- | --- |
| Role and ownership | All capability roles `NOBYPASSRLS`; function owners `NOLOGIN`; request roles not owners; no role escalation, DDL, or migration config |
| Context | Missing/blank/malformed fail closed; A sees A only; B sees B only; context precedes repository use; explicit predicates remain |
| Cross-user isolation | User A cannot read, list, update, rotate, revoke, lock, or infer user B; invitations remain hidden |
| Column/command grants | Protected columns cannot change; no ordinary INSERT or DELETE |
| Pre-auth functions | No direct table read; exact 0..1 projections; no disallowed field or mutation; no authentication conclusion |
| Function hardening | Exact owner and search path; intended object resolution; no dynamic SQL or public execute |
| RLS/table owner | Four tables enabled and forced; no request bypass; owner behavior tested; predicates agree |
| Pool reuse | Commit, rollback, exception, failed transaction, and physical reuse clear context |
| Concurrency | Rotation/rotation, rotation/revocation, identity update, row locking, and owner mismatch remain isolated |
| Operator/migration | Only explicit operator path; audit evidence; no operator or migration credential in ordinary composition |
| Privacy | Bounded pass fields and safe failure categories only |
| Cleanup | Task-owned database lifecycle starts empty and proves removal |

### Role and ownership acceptance

Prove all application capability roles are `NOBYPASSRLS`; function-owner roles
are `NOLOGIN` and `NOBYPASSRLS`; ordinary, pre-auth, and operator runtimes are not
table owners; request principals cannot `SET ROLE` to schema, function-owner, or
migration roles; they have no `ADMIN` option; and ordinary runtime cannot
`CREATE`, `ALTER`, `DROP`, `TRUNCATE`, `REFERENCES`, `TRIGGER`, disable RLS, or
force RLS. Migration authority is absent from request configuration.

Also prove the migration login has `SET TRUE / INHERIT FALSE / ADMIN FALSE` to
`gmi_schema_owner`, that schema owner has the same exact options to both function
owners, and that there is no extra owned-role membership edge. Prove database
`CREATE`, scratch-schema ownership by `gmi_schema_owner`, exact function-owner
schema `USAGE, CREATE` without grant option, function creation while each owner is
current, request-role schema/function creation rejection, and full scratch cleanup.

### Context and cross-user isolation acceptance

Prove missing, blank, and malformed context fail closed. With users A and B,
prove each valid context sees only its owner. Context is set before repository
use and repositories keep explicit owner predicates.

User A cannot read B's user row; list or update B's identities; list, rotate, or
revoke B's sessions; infer B through owner-mismatch differences; access pending
invitations; or create a cross-user lock/visibility leak.

### Column and command acceptance

Prove ordinary runtime cannot update `users.role` or `users.status`; reassign an
identity's `user_id`; change identity `issuer` or `subject`; reassign a session's
`user_id`; change session `created_at` or `absolute_expires_at`; insert any account
table row; or delete any account table row.

### Pre-auth and function-hardening acceptance

Prove pre-auth runtime cannot select a table directly. Each resolver returns zero
or one exact projection row, returns no digest or unapproved column, mutates no
state, and establishes no accepted auth state. `PUBLIC` cannot execute it; only
`gmi_preauth_runtime` can.

Prove the function owner is `NOLOGIN`, not a table owner, and subject to the
intended policies. The search path is exact and trusted; temporary-object or
search-path poisoning cannot alter resolution; every table/function reference is
the intended object; dynamic SQL is absent; and public execute is absent.

### RLS and table-owner acceptance

Prove RLS is enabled and forced on all four tables, ordinary runtime cannot bypass
it, and table-owner behavior under `FORCE ROW LEVEL SECURITY` is understood and
tested. Superuser or `BYPASSRLS` is never a request acceptance path. Application
predicates and RLS authorize the same rows.

### Pooled-connection reuse acceptance

Using a real SQLAlchemy Engine, Session, and pool, prove commit, rollback, and
exception rollback clear context; connection reuse starts without prior context;
A followed by B on the same physical connection leaks no A context; B followed by
no-context access sees no B rows; and a failed transaction plus check-in preserves
no context. A mock Session is insufficient.

### Concurrency acceptance

Prove at minimum concurrent session rotation versus rotation, session rotation
versus revocation, concurrent identity observation updates, owner mismatch under
row locking, and no cross-user lock or visibility leak.

### Operator and migration acceptance

Before operator runtime is accepted, prove only the explicit operator path
succeeds, ordinary authenticated runtime cannot invoke operator functions, every
operator action creates the required safe audit event, and operator and migration
credentials are absent from ordinary request composition.

### Privacy-safe verifier output

Verifier output excludes connection value, database name except a bounded task-
owned classification when already permitted, host, port, username, password,
UUID, email, issuer, subject, hash, function input, row content, SQL, policy
expression, private path, and container endpoint. It emits only bounded pass
fields and safe failure categories.

### Task-owned PostgreSQL fallback

Future acceptance may use one temporary task-owned PostgreSQL 18 container only
when needed. This does not select Docker as product architecture. The verifier
accepts only an exact task-owned database-name pattern, starts empty, runs the
complete migration/security lifecycle, removes synthetic rows, downgrades/cleans
where authorized, drops task database/roles as appropriate, stops the listener or
container, removes task-only volume/image artifacts, and proves cleanup. G16E
runs none of this.

## 25. Authentication sequencing

Exact OIDC-vendor selection was not required before RLS architecture or its
bounded runtime implementation. G16F/G16F.1 and G16G now implement both G16E
runtime slices. G16H later selects Auth0 Customer Identity Cloud and the public
verified-email self-registration architecture without creating a tenant,
application, or runtime.

The frozen sequence is:

```text
G16E security architecture freeze
→ G16F runtime slice 1: role/context/UoW and pool-family foundation — Closed
→ G16F.1 migration/function-owner feasibility correction — Closed
→ G16G runtime slice 2: RLS/pre-auth functions/real-database isolation acceptance — Closed
→ G16H Auth0/public verified-email self-registration architecture — Closed planning

in parallel:
OpenCritic method planning
later IsThereAnyDeal method decision
later Gamalytic method decision

future authentication path:
authentication database mutation foundation
provider-neutral OIDC/session/CSRF services
Auth0 adapter
public registration and first verified-login activation
OIDC authorization-code callback
state/nonce/PKCE
issuer/audience/client validation
application-session issuance and rotation/revocation
cookie and CSRF enforcement
authorization service
operator reauthentication (MFA optional under section 20 amendment)
rate limiting and abuse controls
audit events
account export/delete
FastAPI BFF/database composition
React account experience
```

First verified-login bootstrap, identity insertion, and session insertion database
functions remain future authentication runtime. G16H selects no invitation
consumption: `gmi.invitations` and the invitation resolver remain dormant and
uncomposed. Social OAuth, organizations, teams, billing, enterprise SSO, JWT in
the SPA, user-supplied provider keys, ordinary-user mandatory MFA, and support
impersonation remain unselected.

## 26. Selected-source parallel track

OpenCritic method planning may begin in parallel with G16E planning or later
runtime work and does not depend on an exact OIDC vendor. OpenCritic runtime
requires an accepted method, ownership/RLS and authentication foundations, secret
and quota/cost ownership, provider-usage persistence, and a provider-specific
report/persistence contract. IsThereAnyDeal and Gamalytic each require their own
method decision.

| Provider | Intended source type | Current status under G16E |
| --- | --- | --- |
| OpenCritic | `opencritic_critic_aggregate` | Method planning eligible; no runtime request |
| IsThereAnyDeal | `multi_store_price_history` | Separate later method decision; no runtime request |
| Gamalytic | `third_party_commercial_performance_estimate` | Separate later method decision; no runtime request |

Every later source preserves **Source Record → Fact → Claim**, no truth winner,
no source-count-as-quality rule, no representative-market claim without
methodology, no silent fallback or provider substitution, no raw review/article
retention by default, and independent provider acceptance before unified
orchestration.

Minimum credible revised v1.0 still requires at least one accepted selected new
source dimension. Preferred revised v1.0 still includes all three. If none passes,
Gate 5 requires explicit rebaseline. G16E performs no provider method
implementation or request.

## 27. Docker and deployment boundary

PostgreSQL is the selected database technology. Docker is an optional verification
or development mechanism. G16B through G16D used Docker only for temporary task-
owned real-PostgreSQL verification.

This does not imply that PostgreSQL requires Docker, FastAPI or React must be
Dockerized, production PostgreSQL should be a self-hosted container, or Compose is
selected. Local development may keep React and FastAPI native while using Docker
for repeatable PostgreSQL tests. Production planning prefers managed PostgreSQL.

Deployment architecture, vendor, domain, TLS and same-origin topology, secret
manager, observability, WAF/rate limits, backup/PITR, and hosted WebExtension
remain unselected and later gated.

## 28. Revised dependency graph and roadmap

All nodes marked “future” are not implemented and receive no approval from G16E.

```mermaid
flowchart TD
    G15["G15 overall planning authority"]
    G16A["G16A PostgreSQL architecture<br/>closed planning"]
    G16B["G16B workspace / empty schema<br/>implemented foundation"]
    G16C["G16C four tables<br/>implemented foundation"]
    G16D["G16D repositories / UoW<br/>implemented foundation"]
    G16E["G16E security architecture<br/>closed planning freeze"]
    RS1["G16F/G16F.1 runtime slice 1<br/>implemented"]
    RS2["G16G runtime slice 2<br/>implemented; g16g0003 head"]
    G16H["G16H Auth0/public-registration architecture<br/>Closed planning; no runtime"]
    AUTHDB["Future auth DB mutation<br/>not approved / not implemented"]
    AUTHSVC["Future auth/session services + Auth0 adapter<br/>not approved / not implemented"]
    AUTH["Future auth runtime / BFF composition<br/>not implemented"]
    REPORTS["Future report PostgreSQL<br/>not implemented"]
    PROJECTS["Future Project Records PostgreSQL<br/>not implemented"]
    FSMIG["Future filesystem migration<br/>not implemented"]
    BACKUP["Future backup / restore / PITR<br/>not implemented"]
    HOST["Future hosted deployment<br/>not implemented"]
    FORMATIVE["Future formative validation<br/>not started"]
    GATE2["Future Gate 2<br/>not approved / not started"]
    GATE3["Future Gate 3<br/>not started"]
    GATE4["Future Gate 4<br/>not started"]
    GATE5["Future Gate 5<br/>not started"]
    GATE6["Future Gate 6<br/>not started"]
    AUTHPLAN["G16H authentication/provider planning<br/>Closed"]
    OPENCRITIC["Parallel OpenCritic method planning"]
    ITAD["Later IsThereAnyDeal method planning"]
    GAMALYTIC["Later Gamalytic method planning"]

    G15 --> G16A
    G16A --> G16B
    G16B --> G16C
    G16C --> G16D
    G16D --> G16E
    G16E --> RS1
    RS1 --> RS2
    RS2 --> G16H
    G16H --> AUTHDB
    AUTHDB --> AUTHSVC
    AUTHSVC --> AUTH
    AUTH --> REPORTS
    REPORTS --> PROJECTS
    PROJECTS --> FSMIG
    FSMIG --> BACKUP
    BACKUP --> HOST
    HOST --> FORMATIVE
    FORMATIVE --> GATE2
    GATE2 --> GATE3
    GATE3 --> GATE4
    GATE4 --> GATE5
    GATE5 --> GATE6

    G15 --> AUTHPLAN
    G16E --> AUTHPLAN
    AUTHPLAN --> G16H
    G15 --> OPENCRITIC
    G16E --> OPENCRITIC
    OPENCRITIC --> ITAD
    ITAD --> GAMALYTIC
```

Both G16E security runtime slices are implemented; G16H is planning only. Source
runtime joins only after its separate method, ownership/RLS,
authentication, secrets, quota/cost, and persistence contracts are accepted.
Hosted deployment joins only after the selected database, authentication, source,
filesystem-migration, and recovery work is accepted.

## 29. Compatibility, privacy and explicit non-goals

At G16E closure, the slice preserved the public APIs, schemas, report families,
evidence graph,
Source Record → Fact → Claim contract, history/lineage compatibility, Project
Records, filesystem behavior, private-evidence archive boundary, post-v1.0
minimization review, and exact 30/30 inventory. It preserved `g16b0001` as root,
`g16c0002` as head, two revisions, and four business tables.

The later G16G implementation preserves the same application/API inventory and
four business tables while advancing the linear Alembic head to `g16g0003` and
revision count to three.

No current application import, constructor, dependency, operation, health
capability, source, provider, model, browser, or WebExtension path changes.

G16E does not create or modify production Python, tests, mappings, ports,
adapters, UoW, migration, role, grant, policy, function, database, Docker asset,
auth flow, IdP/email tenant, provider method/runtime, public schema, report family,
dependency, lockfile, environment configuration, deployment, repository metadata,
tag, or Release. It reads no credential or environment value and calls no live
provider, model, database, browser, or WebExtension.

G16G now implements the approved RLS/grant/pre-auth-function subset. Nothing here
means PostgreSQL-backed FastAPI, login, session issuance, operator functions, a
managed database/IdP, OpenCritic, IsThereAnyDeal, Gamalytic, Dockerized product
architecture, or Gate 2 exists.

G16H prospectively selects Auth0 Customer Identity Cloud and public verified-
email self-registration as planning authority only. The implemented invitation
table/function remain dormant and uncomposed; ordinary registration has no
invitation lookup or exchange. No G16E/G16G RLS, grant, projection, migration, or
verification fact is changed.

G16E's original four-table policy architecture was implemented by G16G and
remains historical authority for `g16g0003`. G16I later removes only the unused
invitation member from current head. The remaining transaction-local owner
context, capability-role separation, grants, ENABLE/FORCE RLS, function-owner
hardening, cross-user isolation, and pre-auth identity/session model are
unchanged. Current `g16i0004` has three tables, eight policies, and two pre-auth
functions; exact G16G invitation reconstruction remains available on downgrade.

## 30. Verification boundary

The original G16E docs-only delivery required proportional Markdown/static
verification: exact material-path
scope; complete material and staged diff review; staged tree/blob equality;
`git diff --check`; heading, fence, table, Mermaid, and relative-link checks;
official-link review; strict UTF-8 without BOM; LF, final newline, no trailing
whitespace; text modes; privacy and secret review; and explicit current/future
status wording.

It also verifies current 30/30 preservation, `g16b0001`/`g16c0002` preservation,
and fixed v0.9 authority preservation. Runtime, test, database, migration, Docker,
provider/model, build, WebExtension, and browser gates are **OMITTED — NOT
PASSED** because the exact slice is documentation only. Previous runtime results
are not represented as newly passed G16E evidence.

### Authoritative references and supported decisions

- [PostgreSQL 18 Row Security Policies](https://www.postgresql.org/docs/18/ddl-rowsecurity.html),
  [CREATE POLICY](https://www.postgresql.org/docs/18/sql-createpolicy.html), and
  [ALTER TABLE](https://www.postgresql.org/docs/18/sql-altertable.html) support
  default-deny behavior, command/role-specific policies, owner and `BYPASSRLS`
  behavior, forced RLS, and the referential-integrity caveat.
- [PostgreSQL 18 SET](https://www.postgresql.org/docs/18/sql-set.html) and
  [configuration-setting functions](https://www.postgresql.org/docs/18/functions-admin.html)
  support transaction-local `set_config`, missing-aware `current_setting`, and
  commit/rollback/savepoint clearing semantics.
- [PostgreSQL 18 CREATE ROLE](https://www.postgresql.org/docs/18/sql-createrole.html)
  and [GRANT](https://www.postgresql.org/docs/18/sql-grant.html) support stable
  `NOLOGIN`/`NOBYPASSRLS` capabilities and exact `ADMIN`, `INHERIT`, and `SET`
  membership choices.
- [PostgreSQL 18 CREATE FUNCTION](https://www.postgresql.org/docs/18/sql-createfunction.html)
  and [Privileges](https://www.postgresql.org/docs/18/ddl-priv.html) support
  `SECURITY DEFINER` hardening, trusted `search_path`, `STABLE`/`STRICT`, exact
  function grants, and same-transaction removal of default `PUBLIC EXECUTE`.
- [PostgreSQL 18 pg_dump](https://www.postgresql.org/docs/18/app-pgdump.html)
  supports the separate backup/restore authority and `row_security` acceptance
  concern; it does not make backup credentials suitable for requests.
- [SQLAlchemy 2.0 Session transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html),
  [Session basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html), and
  [connection pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html) support
  explicit transaction boundaries, one-Session concurrency ownership, and direct
  pool-reuse/reset acceptance.
- [Alembic 1.19 Operations Reference](https://alembic.sqlalchemy.org/en/latest/ops.html)
  supports migration-owned connection execution and upgrade/downgrade
  responsibility; cluster-role provisioning remains deployment/IaC ownership.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
  supports issuer-plus-subject identity authority and exact issuer validation.
  [OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html)
  supports the later callback, PKCE, redirect, token, and authorization-server
  security boundary.
- OWASP's [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html),
  [CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html),
  [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html),
  [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html),
  and [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
  guidance supports deny-by-default authorization, every-request validation,
  session lifecycle, CSRF, MFA, and sensitive-value logging exclusions.

These are primary/authoritative design sources. No blog, tutorial, provider
marketing page, or live service response is architecture authority.

## 31. Delivery

The approved delivery is one direct fast-forward path:

```text
local feature branch
→ docs-only material commit
→ fast-forward local main
→ push main
→ native/direct/GitHub reconciliation
→ compact two-file pushed-status correction
→ second push of main
→ final native/direct/GitHub reconciliation
```

The material commit changes only the five approved authority paths. The compact
status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. There is no pull request, remote feature
branch, force push, merge commit, tag action, Release action, or repository
metadata action.

Delivery closed only G16E planning/security architecture at that time. G16F/
G16F.1 and G16G later implemented its two security slices; G16H later closes only
authentication/provider planning. Authentication mutation/runtime, FastAPI BFF
composition, and Gate 2 remain not approved and not started.
