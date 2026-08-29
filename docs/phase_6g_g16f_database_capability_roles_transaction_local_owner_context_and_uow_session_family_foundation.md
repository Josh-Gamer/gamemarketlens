# Phase 6G-G16F — Database Capability Roles, Transaction-Local Owner Context, and UoW / Session-Family Foundation

## 1. Classification and starting authority

Phase 6G-G16F is an approved bounded backend security-foundation runtime slice.
It starts from pushed GitHub `main` commit
`a48bc103960d35949ead064ed3c4338aa04cb1b8` (`docs: record Phase 6G-G16E push
status`). The starting commit has tree
`4ca9e29d28e10e986a0a6f97d92ab2bc3da80733` and parent
`fee7ee0e56c8c1bfb31ee0e5eb7569e37db1c66a`.

G16F implements only reusable PostgreSQL security-session infrastructure and its
offline/unit/real-database acceptance. It does not compose that infrastructure
into the current application.

## 2. Relationship to G15 and G16A–G16E

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the overall revised-v1.0 product and operating-model authority.
[G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the PostgreSQL persistence, canonical-artifact, and filesystem-migration
architecture authority. G16B supplies the workspace, Engine/Session, metadata,
Alembic, and empty-schema foundation; G16C supplies the four-table relational
account foundation; and G16D supplies immutable records, broad repository ports
and adapters, safe error translation, and the existing broad unit of work.

[G16E](phase_6g_g16e_transaction_scoped_ownership_context_database_role_grant_pre_auth_resolution_and_row_level_security_architecture_freeze.md)
remains the subordinate planning authority for roles, grants, transaction-local
ownership, pre-auth resolution, forced RLS, and managed-PostgreSQL security
acceptance. G16F implements the first bounded code foundations selected by that
plan. It does not make G16E's RLS, grants, functions, authentication, or hosted
composition current runtime.

## 3. Current-runtime preservation

G16F changes no FastAPI, CLI, React, or WebExtension composition. FastAPI imports
none of the G16F PostgreSQL security modules, creates no Engine or Session-family
bundle, constructs no authenticated unit of work, opens no PostgreSQL connection,
and runs no role provisioning or migration at startup. Missing
`GMI_DATABASE_URL` and a syntactically valid unreachable value both preserve
database-free startup.

The current product remains exactly 30 FastAPI method/path operations and 30
health capabilities. Automatic Report History and Project Records remain
filesystem-backed. Manual Intake remains browser-local.

## 4. Exact implemented boundary

G16F implements:

- one credential-free immutable six-role capability manifest and four membership
  specifications;
- three typed Session-factory families over three distinct caller-owned Engines;
- one transaction-local PostgreSQL owner-context helper;
- three restricted provider-neutral authenticated repository protocols;
- three owner-bound authenticated facades over existing G16D adapters;
- one owner-bound authenticated PostgreSQL unit of work;
- three immutable pre-auth projections plus function-only resolver/UoW protocols;
  and
- canonical verifier coverage for role, Session-family, transaction-context,
  physical-pool-reuse, authenticated-UoW, and cleanup behavior.

These are uncomposed backend foundations. They are not a product route or hosted
runtime.

## 5. Stable capability-role manifest

`CAPABILITY_ROLE_SPECIFICATIONS` contains exactly these credential-free stable
names:

```text
gmi_schema_owner
gmi_authenticated_runtime
gmi_preauth_runtime
gmi_preauth_function_owner
gmi_operator_runtime
gmi_operator_function_owner
```

Every role specification is `NOLOGIN`, `NOSUPERUSER`, `NOCREATEDB`,
`NOCREATEROLE`, `NOREPLICATION`, and `NOBYPASSRLS`. The associated environment
membership manifest is:

| Login class | Capability role | Inherit | Set role | Admin |
| --- | --- | --- | --- | --- |
| authenticated | `gmi_authenticated_runtime` | true | false | false |
| pre-auth | `gmi_preauth_runtime` | true | false | false |
| operator | `gmi_operator_runtime` | true | false | false |
| migration | `gmi_schema_owner` | false | true | false |

The production manifest contains no login principal, password, secret, database
URL, Engine, Session, SQL DDL, or deployment action.

## 6. Verifier-only task-role provisioning

The canonical verifier may materialize the stable roles and task-unique login
principals only after it proves ownership of an exclusive task cluster. The task
database and admin names must share the verifier's random suffix; the admin must
be the current superuser/createdb/createrole login; only expected system roles and
databases may coexist; and none of the stable roles may pre-exist.

Credentials are generated for the child verification process only. They are
bound through a transaction-local verifier setting and consumed by a server-side
anonymous block; they are never written to a repository file, command line,
success summary, or underlying exception output. Task logins exercise the exact
membership classes and are removed before capability-role cleanup.

G16F creates no deployed role. G16F creates roles only inside a task-owned
verification cluster. Production role provisioning remains deployment/IaC
responsibility.

## 7. Authenticated/pre-auth/operator Session-family separation

`AuthenticatedPostgresqlSessionFactory`,
`PreAuthPostgresqlSessionFactory`, and
`OperatorPostgresqlSessionFactory` are distinct wrapper types over the existing
synchronous G16B/G16D Session-factory primitive. The bundle constructor requires
three distinct Engine identities and rejects reuse before any connection occurs.
Factory and bundle representations contain no Engine, URL, credential, or caller
data.

The caller owns every Engine and its lifecycle. G16F does not create or configure
an application Engine and does not infer credentials from environment-login
class names.

## 8. Authenticated restricted repository ports

The authenticated surface exposes only:

- account `get`;
- external-identity `list_for_user` and `update_observation`; and
- application-session `list_for_user`, `rotate`, and `revoke`.

There is no invitation repository. The protocols expose no create, delete,
issuer/subject lookup, token-hash resolution, arbitrary SQL, Session, ORM row,
commit, rollback, role, grant, or administration method.

## 9. Owner-bound PostgreSQL facades

Three immutable facades bind one trusted owner UUID to the existing broad G16D
account, external-identity, and application-session adapters. A mismatched account
lookup returns `None`; a mismatched bounded list returns an empty tuple; and a
mismatched mutation raises the safe storage not-found error. Every mismatch is
resolved before the broad adapter can access the Session.

Matching calls delegate to the existing adapter and preserve its validation,
ordering, locking, mutation, flush, and safe-error behavior. Facade
representations hide both the owner UUID and wrapped adapter.

## 10. Transaction-local owner-context helper

`set_transaction_local_owner_context` validates a real `UUID` before Session
access and executes this bound statement:

```sql
SELECT pg_catalog.set_config(
    'app.current_user_id',
    CAST(:owner_user_id AS text),
    true
)
```

The `true` argument makes the setting local to the current transaction. The
owner value is a bound parameter; it is not interpolated into SQL. SQLAlchemy or
PostgreSQL failures cross the storage boundary only through the existing safe
persistence-error translation.

## 11. Authenticated UoW lifecycle

`PostgresqlAuthenticatedPersistenceUnitOfWork` accepts only an authenticated
Session-family wrapper and one owner UUID. It validates both before creating a
Session. Entry creates one Session, explicitly begins one transaction, sets the
transaction-local owner context, and only then constructs the three restricted
facades over broad G16D adapters sharing that same Session.

One explicit commit or rollback is terminal. An uncommitted clean exit rolls
back; a body exception propagates after rollback/close; context-initialization
failure rolls back and closes without exposing a facade; and all exits clear
Session and facade references. Invitation, pre-auth, bootstrap, create, and
administrative repositories are absent.

## 12. Pre-auth projection and function-only interface

The three frozen, slotted projection types contain only the bounded output needed
for future external-identity, invitation-token, and application-session
resolution. Every timestamp is required to be timezone-aware and is normalized
to UTC. Invitation email is excluded from `repr`; tokens and token hashes are not
projection fields.

`PreAuthResolver` exposes exactly three named resolution calls. The future
`PreAuthPersistenceUnitOfWork` exposes only that resolver and its context-manager
lifecycle. No concrete PostgreSQL resolver, repository, table adapter, Session,
ORM mapping, arbitrary-SQL method, or database function is implemented.

## 13. Existing broad G16D foundation preservation

The provider-neutral broad `PersistenceUnitOfWork` retains its exact four-
repository shape, including invitations. `PostgresqlPersistenceUnitOfWork`
retains its existing one-Session behavior, repository construction order,
terminal semantics, safe cleanup, and error translation. G16F adds a separate
restricted protocol and implementation instead of narrowing or reinterpreting
the broad G16D foundation.

The `g16b0001` root, `g16c0002` head, two-revision graph, shared mappings, four
tables, existing adapters, and current migration lifecycle remain unchanged.

## 14. Role/context/pool real-PostgreSQL acceptance

The canonical verifier retains all G16B–G16D acceptance and adds real PostgreSQL
18 checks for the manifest, task role provisioning, role attributes, membership
isolation, Session-family separation, transaction-local owner context,
commit/rollback/exception/savepoint/failed-transaction clearing, physical
QueuePool reuse, authenticated-UoW context-before-repository initialization,
the pre-auth function-only surface, and role cleanup.

The physical-pool probe proves that an owner value from transaction A is absent
when the same physical connection is reused by transaction B and that B can set a
different value without observing A. No success field emits a login name, UUID,
PID, URL, credential, or endpoint.

## 15. Cluster and credential safety

The verifier fails closed unless database name, admin name, suffix, current user,
current database, server version, admin privileges, role catalogue, database
catalogue, and pre-existing stable-role absence prove task ownership. It uses
closed safe failure categories and never prints underlying exceptions.

Generated credentials remain in process memory only, are cleared from the task
role state, and are not persisted. The verifier contains no production credential
or deployment endpoint. A task verification result authorizes no provider, cloud,
managed-database, authentication, or application access.

## 16. Cleanup

The verifier finishes or rolls back and closes every Session, disposes all
role-specific Engines, revokes and drops task-login memberships and principals,
drops the six task-created capability roles, downgrades/removes task schema and
Alembic control objects, and proves both roles and database objects absent. A
failed verifier still attempts bounded cleanup and reports no pass if cleanup
fails.

The approved Docker fallback additionally removes its exact container, volume,
loopback listener, child-process environment value, and task-introduced image,
then proves those artifacts absent.

## 17. Alembic/RLS/function deferral

G16F creates no application grant, RLS policy, database function, migration, or
Alembic revision. It does not modify G16B/G16C schema ownership or table grants.
Forced RLS, exact policy predicates, deployment grants, pre-auth security-definer
functions, operator functions, and their managed-PostgreSQL acceptance remain a
separately approved future slice.

## 18. Authentication and FastAPI-composition deferral

G16F creates no authentication, OIDC flow, invitation-consumption flow, cookie,
CSRF control, application-session endpoint, authorization policy, or FastAPI
backend-for-frontend composition. It does not establish an authenticated user;
future caller code must supply a trusted internal owner UUID only after the G16E
pre-auth and application validation boundary is implemented and accepted.

G16E runtime slice 2 remains separately gated, not approved, and not started.

## 19. Docker verification-only boundary

Docker is optional task verification infrastructure, not product architecture.
The fallback uses PostgreSQL 18.6, one task-unique loopback-only listener, one
task-owned database/admin suffix, a random child-process-only password, no restart
policy, no repository mount, no production volume, no cloud service, and no
machine-wide configuration change. No Dockerfile, Compose file, or deployment
manifest is added.

## 20. Verification results

Repository Environment Setup authority and `pip check` passed. Ruff formatting
and lint passed over 244 Python files; strict mypy passed over 232 source/test
files; and the focused G16B–G16F persistence suite passed 111 tests. Clean and
exact nine-variable-hostile full pytest each passed 2,457 tests. Clean and
hostile canonical offline CLI verification each passed seven paths and eight
outputs with mock/fixture-only execution, the outbound guard active, and zero
provider calls. Both repository-external output roots were removed.

Alembic heads/history/offline SQL proved root `g16b0001`, head `g16c0002`, two
linear revisions, exactly four `gmi` domain tables, and no role, grant, RLS,
function, or G16F migration DDL. Exact runtime inventory remained 30 operations
and 30 health capabilities. Independent startup probes with the database setting
absent and with a syntactically valid unreachable value each proved 30/30 and
rejected any PostgreSQL, Alembic, or verifier composition import.

The canonical PostgreSQL 18.6 run proved server version 180006, root `g16b0001`,
head `g16c0002`, two revisions, four domain tables, every retained G16B–G16D
label, every new G16F role/context/pool label, role cleanup, migration cleanup,
and disposable-cluster cleanup with zero skips.

Frontend, WebExtension, browser, real-Chrome, native-download, authentication,
cookie/CSRF, RLS, pre-auth SQL-function, cross-user isolation, penetration,
hosted-deployment, live-provider, backup/restore/PITR, and Gate 2 checks are
`OMITTED — NOT PASSED` because their surfaces are outside this slice.

## 21. Compatibility, privacy, and non-goals

G16F is additive and internal. It changes no public API schema, report schema,
configuration key, dependency, lockfile, provider behavior, filesystem format,
history semantics, or browser storage. It persists no new user data and exposes
no secret through representations or verifier success output.

G16F creates no deployed role. G16F creates roles only inside a task-owned
verification cluster. G16F creates no application grant. G16F creates no RLS
policy. G16F creates no database function. G16F creates no migration. G16F
creates no authentication. G16F changes no application composition.

## 22. Delivery

Delivery uses the approved direct fast-forward path: one local-only feature
branch, one material commit titled `feat: add transaction-scoped ownership
context`, fast-forward of local `main`, and push of `main` only. After first-push
native/direct/GitHub reconciliation, a compact two-file status correction titled
`docs: record Phase 6G-G16F push status` is pushed to `main`, followed by final
reconciliation.

No feature branch is pushed. No pull request, merge commit, force push, tag
movement, GitHub Release, or metadata action is part of G16F.

## 23. Later G16F.1 migration-authority correction

[Phase 6G-G16F.1](phase_6g_g16f_1_migration_executor_function_owner_role_transition_and_schema_privilege_feasibility_correction.md)
is a later bounded correction to the role manifest and task verifier. G16F
remains Closed; its execution history, material commit facts, owner-context
runtime, Session families, authenticated ports/facades/UoW, and pre-auth
interface are not rewritten or reopened.

G16F.1 records that the prior environment-login graph gave the migration login a
valid `SET TRUE` edge only to `gmi_schema_owner`, while a future migration also
needs a valid chain from schema owner to each dedicated function owner. It adds
exactly those two stable capability-role membership records, freezes the
deployment-owned schema-owner database `CREATE` requirement and future migration-
owned function-owner schema `USAGE, CREATE` requirements, and proves the mechanics
with verifier-only scratch objects.

G16F.1 creates no Alembic revision, production function, RLS control, production
grant execution, authentication, or application composition. Synthetic verifier
functions are not production pre-auth or operator-function acceptance.

## 24. Later G16G runtime-slice-2 implementation

[Phase 6G-G16G](phase_6g_g16g_four_table_row_level_security_pre_auth_projection_functions_and_cross_user_security_acceptance.md)
later implements G16E runtime slice 2 without reopening G16F. It advances the
linear head to `g16g0003`, aligns schema/table ownership, installs exact grants,
enables and forces four-table RLS, creates nine policies and three production
pre-auth projection functions, and supplies the concrete resolver/read-only UoW.
Its real PostgreSQL acceptance retains every G16F context-clearing and pool-
separation gate while adding cross-user, function, FORCE-RLS, conflict,
concurrency, migration-lifecycle, unexpected-owner, and cleanup proof.

G16F's historical verification and delivery facts remain unchanged. G16G still
implements no authentication, operator function, FastAPI PostgreSQL composition,
report/project database persistence, filesystem migration, or deployment; the
30/30 filesystem runtime remains current.
