# Phase 6G-G16C — Account, External Identity, Invitation, and Application Session Relational Foundation

## 1. Classification and starting authority

Phase 6G-G16C is an explicitly approved backend-database-schema-only and account-
persistence-relational-foundation runtime slice. It starts from pushed `main`
`1ad3e49a732cf51c7e6e0a778f9556537d99b547`, title `docs: record Phase 6G-G16B
push status`, tree `0c866a08fb2b80374c611691d8f2acbc0bc7c04c`, sole parent
`58b3feb007f6338907696c611ed4627872a99f3a`.

G16C adds relational storage structure only. It adds no usable account or session
capability, API operation, health capability, provider/model/browser execution,
application database composition, or current persistence change. Delivery uses
the approved direct fast-forward path with no pull request or remote feature
branch.

## 2. Relationship to G15, G16A, and G16B

[G15](../../phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the overall revised-v1.0 product and operating-model planning authority.
[G16A](../../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the subordinate PostgreSQL persistence, canonical-artifact, repository/
unit-of-work, filesystem-migration, database-test, and recovery architecture
authority.

[G16B](phase_6g_g16b_postgresql_workspace_sqlalchemy_session_and_alembic_empty_schema_foundation.md)
remains the implemented PostgreSQL workspace, synchronous Engine/Session, shared
metadata/Base, Alembic environment, and empty-schema foundation. G16C implements
only the second bounded G16A item: four account-foundation mappings and one matching
linear migration.

## 3. Current-runtime preservation

The current application remains the local filesystem-backed Python modular
monolith, FastAPI, React, and optional loopback WebExtension. FastAPI composition
imports no PostgreSQL package, constructs no Engine, opens no database connection,
and runs no migration. Automatic Report History and Project Records retain their
current filesystem adapters, Manual Intake remains browser-local, and the exact
30-operation/30-health-capability inventory remains unchanged.

## 4. Exact four-table relational boundary

The shared `gmi` metadata and the database at Alembic head contain exactly these
business tables:

```text
gmi.users
gmi.external_identities
gmi.invitations
gmi.application_sessions
```

The mapped rows are adapter-private SQLAlchemy 2.x structures. They are not API,
Pydantic, service, authentication-state-machine, authorization, cookie, or domain
models. They use explicit foreign-key columns and define no ORM relationship or
cascade behavior.

## 5. Users

`gmi.users` owns an application-supplied UUID primary key; bounded role and status
values; application-supplied UTC creation/update timestamps; and a nullable deletion
timestamp. Roles are exactly `user` and `operator_admin`. Statuses are exactly
`active`, `disabled`, `deletion_pending`, and `deleted`.

Named checks require update time not to precede creation and require the deletion
timestamp exactly when status is `deleted`. The table stores no password, email,
display name, organization, tenant, billing field, MFA secret, or provider token.

## 6. External identities

`gmi.external_identities` binds an application-supplied UUID to one existing user
through a restrictive foreign key. The unique identity authority is exactly
`issuer + subject`. A normalized email is only a nullable provider snapshot and is
not unique or authoritative.

Named checks bound and trim the issuer, bound the subject, bound and trim a present
email snapshot, require an email snapshot when verification is true, and prevent
last-seen time from preceding creation. The database does not canonicalize the
issuer as a URL and stores no OIDC access or refresh token.

## 7. Invitations

`gmi.invitations` stores an application-supplied UUID, bounded invited-email
snapshot, unique 32-byte opaque token hash, application-supplied lifecycle
timestamps, and an optional restrictive consumed-user foreign key. Raw invitation
tokens are never persisted.

Named checks enforce token width, future expiry, paired consumption time/user,
valid lifecycle timestamps, and mutual exclusion between consumed and revoked
states. Deterministic indexes cover invited email, expiry, and consumed user.
G16C selects no token format, generator, HMAC-key owner, hash implementation,
email delivery, or invitation-acceptance flow.

## 8. Application sessions

`gmi.application_sessions` stores an application-supplied UUID, a restrictive user
foreign key, one unique 32-byte opaque session-token hash, application-supplied
creation/last-seen/idle/absolute-expiry/revocation timestamps, a bounded revocation
reason, a nonnegative rotation counter, and bounded safe client metadata.

Named checks enforce the expiry ordering, last-seen interval, revocation reason
state, token width, nonnegative rotation, JSON-object shape, and a 4096-byte maximum
for the JSON text representation. Deterministic indexes cover user, absolute
expiry, and their composite lookup. The table stores no raw session token, cookie,
CSRF token, identity-provider token, IP address, user agent, device fingerprint,
browser history, or provider/account state.

## 9. Constraint, index, and privacy contract

Every primary key, foreign key, unique constraint, check constraint, and index has
a deterministic name shared by SQLAlchemy metadata and Alembic. Foreign keys retain
PostgreSQL's restrictive default behavior and define no delete or update cascade.
Email is not identity authority. Token values and token-generation algorithms are
outside this slice; only the selected opaque 32-byte digest representation is
stored.

All identifiers and business timestamps are application supplied. There is no
server UUID generator, extension, server `now()` default, `onupdate`, trigger,
native enum, seed row, role, grant, RLS policy, view, function, or sequence.

## 10. Alembic revision and downgrade boundary

Alembic remains one environment with one linear history:

```text
root: g16b0001
head: g16c0002
revision count: 2
branches: 0
merge revisions: 0
```

Upgrade creates the four tables in dependency order and only their required
constraints and indexes. Downgrade drops the four tables in reverse dependency
order, leaves the `gmi` schema present at `g16b0001`, and leaves zero application
tables. Downgrade to base removes the still-empty schema without conditional or
cascading DDL.

## 11. RLS, repository, and authentication deferral

RLS remains selected under G16A, is not implemented by G16C, and is required before
hosted application composition. G16C implements no database role, grant,
transaction-local application-user context, repository port or adapter,
`PersistenceUnitOfWork`, service/use-case layer, registration, login, logout,
password recovery, email verification, session cookie, CSRF policy, authorization
middleware, account deletion, or data export.

## 12. Real PostgreSQL verification

The canonical verifier accepts only an explicit task-owned database using the
exact synchronous psycopg driver and PostgreSQL 18.6 or newer within major 18. It
requires the database to be initially empty and then proves the G16B root state,
G16C head state, exact tables/columns/types/nullability, exact relational names,
mapping parity, all four mapped-row round trips, the required rejection matrix,
explicit transaction rollback, downgrade, re-upgrade, and complete cleanup.

Success output is closed to the PostgreSQL version and accepted numeric version,
root/head/revision/table counts, and pass labels for mapping parity, row round trip,
constraint matrix, migration lifecycle, transaction rollback, and cleanup. It
emits no connection value, database identity, host, port, credential, UUID, email,
issuer, subject, token hash, client metadata, local path, or SQL parameter.

## 13. Implemented versus deferred capability

G16C implements exactly four adapter-private mappings, four matching PostgreSQL
tables, their strict constraints/indexes, one linear Alembic revision, static
mapping/migration verification, and real PostgreSQL lifecycle and constraint
acceptance.

Repositories, unit of work, RLS, roles/grants, authentication/OIDC, FastAPI
composition, Project Records persistence, automatic-report persistence, filesystem
migration, backup/restore/PITR, selected-source runtime, and hosted deployment remain
separately gated and unimplemented.

## 14. Verification results

Repository Environment Setup completed from the checked-in contract. `pip check`
passed; Ruff format and lint passed over 221 files; strict mypy passed over 209
source and test files; the focused PostgreSQL foundation, account-model, and
verifier suite passed 30 tests; and clean plus exact nine-variable-hostile full
pytest each passed 2,370 tests. Clean and hostile canonical offline CLI
verification each passed seven paths and eight outputs with mock/fixture-only
execution, the outbound guard active, and zero provider calls.

Alembic heads, history, and offline SQL proved one root (`g16b0001`), one head
(`g16c0002`), two linear revisions, exactly four `gmi` business tables, and no
forbidden DDL or business seed. The runtime inventory remained 30 FastAPI
method/path operations and 30 health capabilities; a fresh hostile-setting child
loaded neither the PostgreSQL package nor Alembic. The mandatory zero-skip real
PostgreSQL 18.6 verifier passed mapping parity, row round trip, the complete
constraint matrix, upgrade/downgrade/re-upgrade, transaction rollback, and final
cleanup. Exact-scope, schema, migration, runtime, encoding, mode, privacy, link,
Markdown, and diff gates also passed before commit.

Frontend, WebExtension, browser, real-Chrome, native-download, repository CRUD,
unit-of-work, RLS, role/grant, authentication, persistence-migration, backup,
restore, PITR, hosted-deployment, live-source, live-provider/model, and security-
penetration gates are **OMITTED — NOT PASSED** for this backend-schema-only slice.

## 15. Delivery

The material delivery changes exactly the eleven paths authorized by the G16C
implementation contract. `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` remain unchanged until the first push is
reconciled; one later compact status commit changes exactly those two paths.

Delivery uses local feature branch → verified material commit → fresh moved-main
guard → fast-forward local `main` → first push → native/direct/GitHub
reconciliation → compact status correction → second push → final reconciliation.
There is no pull request, remote feature branch, merge commit, force push, tag,
Release, asset, or repository-metadata action.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
