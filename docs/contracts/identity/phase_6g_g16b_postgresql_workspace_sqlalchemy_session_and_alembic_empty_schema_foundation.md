# Phase 6G-G16B — PostgreSQL Workspace, SQLAlchemy Session, and Alembic Empty-Schema Foundation

## 1. Classification and starting authority

Phase 6G-G16B is an explicitly approved backend-infrastructure-only and database-
foundation-only runtime slice. It starts from pushed `main`
`f551006f0a08016ab3628c3ab9bcdf781bba5f90`, title `docs: record Phase 6G-G16A
push status`, tree `9a590a487c0cd9a520044505c710870d6ee4c7be`, sole parent
`56d388953c29303fa45ba818788f715ce5836a07`.

G16B adds no user-facing capability, application-persistence cutover, business
table, authentication implementation, provider integration, API operation, or
health capability. Its delivery path is direct fast-forward delivery with a local-
only feature branch and no pull request.

## 2. Relationship to G15 and G16A

[G15](../../phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the overall revised-v1.0 product and operating-model planning authority.
[G16A](../../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the subordinate PostgreSQL persistence, canonical-artifact, repository/
unit-of-work, filesystem-migration, database-test, and recovery architecture
authority.

G16B implements only G16A's first bounded foundation: the backend dependency and
configuration boundary, synchronous SQLAlchemy Engine and Session factories,
shared empty metadata/Base, Alembic environment, one empty-schema migration, and
real-PostgreSQL foundation verification. G16A remains authoritative for the later
architecture that G16B deliberately does not implement.

## 3. Current-runtime preservation

The current product remains the local Python modular monolith, FastAPI, React, and
optional loopback WebExtension with exactly 30 FastAPI method/path operations and
30 health capabilities. Automatic Report History remains backed by its configured
filesystem root; Project Records remains backed by `LocalJsonStorage`; Manual
Intake remains browser-local.

FastAPI composition imports no G16B PostgreSQL package, constructs no Engine,
requires no database setting, makes no database connection, and runs no migration.
The application continues to start when the database setting is absent or points
to an unreachable but syntactically valid target. Existing services, routes,
schemas, report families, providers, analyzers, and current startup commands are
unchanged.

## 4. Dependency and supported-version contract

The ordinary backend dependencies add exactly these bounded families:

```text
SQLAlchemy>=2.0.52,<2.1
alembic>=1.19.1,<1.20
psycopg[binary]>=3.3.4,<3.4
```

The verified worktree-local resolution is SQLAlchemy 2.0.52, Alembic 1.19.1,
psycopg 3.3.4, and psycopg-binary 3.3.4 on Python 3.13. These resolved patch
versions are execution evidence, not a repository lock. G16B adds no Python
lockfile, SQLAlchemy mypy plugin, async driver, psycopg-owned pool, container SDK,
or SQLite adapter.

## 5. Database configuration and secret boundary

`AppSettings.database_url` is an optional `SecretStr` with validation alias
`GMI_DATABASE_URL`. Missing, blank, and whitespace-only values normalize to
`None`. Settings construction neither parses the value nor connects. Explicit
PostgreSQL factory code alone validates a nonblank value.

The verifier-only `GMI_TEST_DATABASE_URL` is not an application setting, sample
entry, startup input, CLI product option, report field, or log field. The verifier
accepts no database URL command-line argument. Complete values, credentials,
connection parameters, local identities, and SQL parameters are excluded from
success and failure output.

Only the exact synchronous `postgresql+psycopg` driver is accepted. A username and
database name are required; passwordless and supported local-socket forms may omit
a password or host. Other PostgreSQL drivers, async dialects, other database
families, malformed values, and missing required components fail with bounded
secret-safe errors.

## 6. SQLAlchemy metadata, Engine, and Session foundation

`POSTGRESQL_METADATA` has default schema `gmi` and deterministic `ix`, `uq`, `ck`,
`fk`, and `pk` naming conventions. `PostgresqlBase` is the sole SQLAlchemy 2.x
`DeclarativeBase` and owns that exact metadata. G16B defines zero mapped classes
and zero tables.

The synchronous Engine factory uses these exact defaults:

```text
pool_pre_ping = True
pool_size = 5
max_overflow = 5
pool_timeout = 30
pool_recycle = 1800
hide_parameters = True
echo = False
```

Engine construction makes no connection. There is no module-global Engine or
automatic connectivity check. The synchronous Session factory binds the caller's
Engine with `autoflush=False` and `expire_on_commit=False`; it creates no global
Session. A `PersistenceUnitOfWork`, repository ports, PostgreSQL repositories, RLS
context, and business mappings remain deferred.

## 7. Alembic environment and empty-schema revision

The backend owns one Alembic environment under `backend/alembic`, exactly one head,
and exactly one revision:

```text
revision: g16b0001
message: create gmi schema
down_revision: None
branch_labels: None
depends_on: None
```

Online migration accepts an externally supplied SQLAlchemy connection or the
explicit backend process setting after the same strict URL validation. Offline SQL
uses an inert non-secret URL and makes no connection. An Engine created by the
environment is disposed by the environment; a caller-owned connection is not.

The upgrade creates only schema `gmi`. The downgrade drops only that still-empty
schema without `CASCADE`, `IF EXISTS`, or `IF NOT EXISTS`. Alembic owns
`public.gmi_alembic_version` as control metadata. Application startup never runs
Alembic.

## 8. Real PostgreSQL verification contract

Acceptance requires PostgreSQL major 18 with `server_version_num` from 180006
inclusive to 190000 exclusive. The database name must match the task-owned G16B
pattern and the initial database must contain no non-system object outside the
default `public` schema. Every other database name or nonempty database fails
before migration DDL.

The verifier proves one revision/head, empty-to-head upgrade, exact revision state,
zero domain objects, synchronous Engine and Session operation, one bounded
`SELECT 1`, transactional rollback, empty-metadata no-drift, downgrade to base,
re-upgrade, and final downgrade/cleanup. It emits only the PostgreSQL version,
accepted numeric version, Alembic head, schema lifecycle, zero domain-table count,
rollback result, and cleanup result.

## 9. Environment and test strategy

The repository-owned Environment Setup rebuilds only worktree-owned artifacts,
verifies the editable backend points to the current worktree, checks manifest and
lock hashes, retains Python 3.12/3.13 authority, and republishes a completion marker
for the exact manifests. `pip check`, package imports, Ruff, strict mypy, focused
tests, clean and hostile full pytest, clean and hostile offline CLI verification,
Alembic static checks, inventory checks, and the real PostgreSQL verifier are
mandatory before the material commit.

Unit tests use mocks or no-connect construction only. They do not substitute a
fake result for the real PostgreSQL gate. SQLite is not an acceptance substitute.

## 10. Security and privacy boundary

Database settings remain backend-only and are never placed in frontend code,
reports, logs, command-line arguments, tracked sample values, or public errors.
Engine parameter hiding is mandatory. No `.env` or credential is read by delivery
work; the verifier reads only its explicit process setting.

The approved real-database fallback uses one task-unique local PostgreSQL 18.6
instance with random child-process-only credentials and loopback-only binding. It
uses no restart policy, reusable production volume, repository mount, cloud
service, or repository file. The task container, task data volume, listener, child-
process setting, and any image introduced solely for the task are removed after
verification.

## 11. Implemented versus deferred capability

G16B implements:

- bounded dependency and optional secret configuration foundations;
- strict synchronous PostgreSQL URL validation;
- synchronous Engine and Session factories;
- empty shared `gmi` metadata and `DeclarativeBase`;
- one Alembic environment and `g16b0001` empty-schema revision; and
- one real-PostgreSQL foundation verifier.

G16B does not implement accounts, identities, sessions, invitations, projects,
Project Records, automatic reports, artifacts, migration batches, provider usage,
audit tables, business views/functions/triggers, RLS, roles/grants, repositories,
unit of work, filesystem import, persistence cutover, authentication, hosted
deployment, or selected-source runtime.

## 12. Verification results

The verified dependency resolution is SQLAlchemy 2.0.52, Alembic 1.19.1, psycopg
3.3.4, and psycopg-binary 3.3.4. The repository Environment Setup completed on
Python 3.13, republished its exact-manifest marker, and retained editable package,
frontend, and WebExtension workspace authority.

Alembic static inspection reports one head and one revision at `g16b0001` with no
branch or merge revision. Offline SQL makes no connection, creates only the
Alembic control table and `gmi` schema, and contains no domain table or `CASCADE`.

The mandatory real PostgreSQL gate passed on PostgreSQL 18.6 with
`server_version_num` 180006: schema lifecycle, Session operation, transaction
rollback, no-drift, downgrade, re-upgrade, zero-domain-object assertions, and final
cleanup all passed with zero skipped gates. The task container, anonymous data
volume, listener, process setting, and newly introduced image were removed.

Ruff format and lint passed over 218 Python files; strict mypy passed over 207
source and test files; and the focused configuration/PostgreSQL suite passed 32
tests. Clean and exact nine-variable-hostile full pytest each passed 2364 tests.
Both final runs completed without a warning summary and created no PostgreSQL
Engine or connection.

Clean and hostile canonical offline CLI verification each passed seven paths and
eight outputs with mock/fixture-only execution, the outbound network guard active,
zero provider calls, and zero PostgreSQL calls. Their repository-external output
roots were removed. Independent startup probes with the database setting absent
and with an unreachable but syntactically valid value each proved 30 operations,
30 health capabilities, zero Engine construction, and zero database connections.

## 13. Delivery

The material commit changes exactly the twenty paths authorized by the G16B
implementation contract. `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` remain unchanged until the first push is
reconciled; one later compact status commit changes exactly those two paths.

Delivery uses local feature branch → verified material commit → fresh moved-main
guard → fast-forward local `main` → first push → native/direct/GitHub
reconciliation → compact status correction → second push → final reconciliation.
There is no pull request, remote feature branch, merge commit, force push, tag,
Release, asset, or repository-metadata action.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
