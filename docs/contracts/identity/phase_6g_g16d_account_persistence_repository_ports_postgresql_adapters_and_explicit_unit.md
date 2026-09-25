# Phase 6G-G16D — Account Persistence Repository Ports, PostgreSQL Adapters, and Explicit Unit-of-Work Foundation

## 1. Classification and starting authority

Phase 6G-G16D is the explicitly approved backend-persistence-adapter-only,
account-repository-foundation, and explicit-unit-of-work-foundation runtime slice.
It starts from pushed `main` `3a73197a02a701b8ec16e49d909a19167b4a21d8`,
title `docs: record Phase 6G-G16C push status`, tree
`5e5f7f7524f7a9a8e43209a7e5d190b038e6d0f1`, sole parent
`f77071db95d69705395ceecc7c3d25f6c0a058f2`.

G16D changes no table, column, constraint, index, schema, migration, API operation,
health capability, current persistence composition, provider behavior, or browser
behavior. Delivery uses direct fast-forward with a local-only feature branch and
no pull request.

## 2. Relationship to G15, G16A, G16B, and G16C

[G15](../../phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the overall revised-v1.0 product and operating-model planning authority.
[G16A](../../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the PostgreSQL persistence, canonical-artifact, repository/unit-of-work,
filesystem-migration, database-test, and recovery architecture authority.

[G16B](phase_6g_g16b_postgresql_workspace_sqlalchemy_session_and_alembic_empty_schema_foundation.md)
remains the synchronous Engine/Session, shared metadata/Base, Alembic environment,
and empty-schema foundation. [G16C](phase_6g_g16c_account_external_identity_invitation_and_application_session_relational.md)
remains the exact four-table relational-schema authority. G16D implements only the
next adapter layer over those unchanged foundations.

## 3. Current-runtime preservation

The current product remains the filesystem-backed Python modular monolith,
FastAPI, React, and optional loopback WebExtension. FastAPI imports no PostgreSQL
package or persistence unit of work, creates no Engine or Session, opens no
database connection, and runs no migration. Automatic Report History and Project
Records retain their filesystem adapters, Manual Intake remains browser-local,
and the exact 30-operation/30-health-capability inventory remains unchanged.

## 4. Immutable account persistence records

The internal `UserRecord`, `ExternalIdentityRecord`, `InvitationRecord`, and
`ApplicationSessionRecord` are frozen, slotted dataclasses. They are neither ORM
rows nor API, Pydantic, authentication-claim, cookie, or frontend models. Every
timestamp rejects naive input and normalizes an aware value to UTC. Hash bytes and
safe client metadata are defensively copied; nested metadata is frozen against
shared mutation. Record representations exclude email, issuer, subject, token-
hash, and client-metadata fields.

## 5. Repository-port contract

Four provider-neutral protocols define durable operations only:

- `AccountRepository` stages and reads users and locks one user for a caller-
  supplied lifecycle replacement;
- `ExternalIdentityRepository` stages identities, resolves issuer/subject, lists
  at most 16 identities in creation/identifier order, and locks an exact owner-
  scoped observation update;
- `InvitationRepository` stages and resolves hash-only invitations and locks
  exact consume/revoke transitions; and
- `ApplicationSessionRepository` stages and resolves hash-only sessions, lists at
  most 100 owner sessions in reverse-creation/identifier order, and locks exact
  owner-scoped rotation/revocation transitions.

Repositories do not decide authentication, role/status transition policy,
invitation eligibility, expiry acceptance, cookie behavior, CSRF, or request
authorization.

## 6. Pre-auth and owner-scoped lookup boundary

Issuer-and-subject identity resolution, invitation-token-hash resolution, and
session-token-hash resolution are explicit pre-auth lookups. They do not establish
a valid invitation, active session, active account, permitted role, successful
authentication, or authorized request.

Identity observation and session rotation/revocation require the explicit user
predicate. An absent row and an identifier owned by another user produce the same
safe not-found category. Lists are owner-scoped. G16D uses application predicates
only; later RLS must separately model authenticated, pre-auth, operator, migration,
and runtime-role access.

## 7. PostgreSQL repository adapters

Four synchronous SQLAlchemy 2.x adapters receive one caller-owned Session and one
active-unit-of-work guard. They use typed statements, deterministic ordering,
exact limits, and `SELECT ... FOR UPDATE` on every mutation path. They project a
fresh immutable record for every read and never expose a mapped row.

Adapters create no Engine or Session, accept no URL, read no setting, run no
migration, and never commit, roll back, or close the Session. They may flush staged
changes so database constraints fail within the bounded translation boundary.

## 8. Explicit PersistenceUnitOfWork

`PersistenceUnitOfWork` exposes the four repository ports plus explicit `commit`
and `rollback`. `PostgresqlPersistenceUnitOfWork` accepts only a caller-supplied
Session factory. Construction is connection-lazy; entry creates exactly one
Session and shares it across the four adapters.

One top-level transaction attempt may select one terminal commit or rollback.
Repeated or post-terminal access fails before Session access. Exit never auto-
commits: an uncommitted or exceptional body rolls back, the body exception is not
suppressed, the Session closes exactly once, and adapter/Session references are
cleared. Nested units of work and savepoint product behavior are not implemented.

## 9. Error translation and safe failures

The bounded family distinguishes not-found, conflict, validation, unavailable,
operation, and unit-of-work-state failures. PostgreSQL SQLSTATE is a private
classification input only: unique violations map to conflict; foreign-key, check,
null, truncation, invalid-text, and numeric-range violations map to validation;
operational/interface failures map to unavailable; other SQLAlchemy failures map
to operation failure.

No SQL statement, parameter, URL, database/schema/table/constraint/column name,
record value, identifier, email, identity value, token hash, stack trace, or local
path crosses the storage boundary.

## 10. Transaction and idempotency behavior

User lifecycle replacement preserves identifier and creation time. Identity
observation preserves issuer, subject, and creation time and rejects a backward
last-seen timestamp. Invitation pending-to-consumed and pending-to-revoked
transitions are allowed; exact terminal replay is idempotent and every divergent
or cross-terminal replay conflicts.

Session rotation requires the owner and expected counter, increments exactly once,
preserves identifier, owner, creation, and absolute expiry, and supports exact
post-increment replay. Stale/divergent rotation and rotation after revocation
conflict. Session revocation supports exact replay and rejects a divergent second
revocation. G16D deletes no account-foundation row.

## 11. RLS and authentication deferral

RLS remains selected and mandatory under G16A, is not implemented by G16D, and is
required before hosted application composition. G16D creates no role, grant,
policy, `BYPASSRLS` runtime, or transaction-local application-user context. It
implements no registration, login, logout, OIDC, password recovery, email flow,
session cookie, CSRF, authorization middleware, account deletion, or export.

## 12. Real PostgreSQL verification

The canonical verifier retains the G16C root/head/revision/table, exact schema,
mapping parity, mapped-row round trip, constraint matrix, transaction rollback,
downgrade/re-upgrade, metadata-drift, and cleanup gates. It additionally requires
one atomic four-record commit/read, explicit rollback, exception rollback, shared-
Session ownership, lifecycle and idempotency transitions, owner mismatch behavior,
and real unique, foreign-key, check, and not-found error translation.

It accepts only the exact synchronous driver, a task-owned `gmi_g16d_<hex>` empty
database, and PostgreSQL 18.6 or newer within major 18. Success and failure output
remain closed to bounded non-secret categories and pass labels.

## 13. Implemented versus deferred capability

G16D implements four immutable records, four repository protocols, four
PostgreSQL adapters, one explicit one-Session unit of work, one bounded error
family, one PostgreSQL error translator, and real repository/UoW acceptance.

It does not implement RLS, roles/grants, transaction-local user context,
authentication/OIDC, FastAPI composition, Automatic Report History or Project
Records PostgreSQL repositories, filesystem import/cutover, provider-usage or
audit repositories, backup/restore/PITR, hosted deployment, or selected-source
runtime.

## 14. Verification results

Repository Environment Setup completed from the checked-in contract. `pip check`
passed; Ruff format and lint passed over 232 Python files; strict mypy passed over
220 source and test files; the focused persistence-record, port, repository,
unit-of-work, foundation, mapping, and verifier suite passed 83 tests; and clean
plus exact nine-variable-hostile full pytest each passed 2,423 tests. Clean and
hostile canonical offline CLI verification each passed seven paths and eight
outputs with mock/fixture-only execution, the outbound guard active, zero provider
calls, zero PostgreSQL Engine or Session construction, and zero database
connections. Both repository-external output roots were removed.

Alembic heads, history, and offline SQL proved one root (`g16b0001`), one head
(`g16c0002`), two linear revisions, exactly four `gmi` business tables, and no
G16D DDL, RLS, role, or grant. The mandatory zero-skip real PostgreSQL 18.6
verifier passed mapping parity, the complete constraint matrix, repository
create/read and transition behavior, explicit unit-of-work commit/rollback and
exception rollback, safe error translation, upgrade/downgrade/re-upgrade, and
final cleanup. The task container, listener, child-process setting, and image
introduced solely for the task were removed; no task volume or database artifact
was retained. Runtime inventory, protected-file, exact-scope, architecture,
encoding, mode, privacy, link, Markdown, and diff gates passed before commit.

The following gates are **OMITTED — NOT PASSED**: frontend typecheck; frontend
Vitest; frontend build; WebExtension typecheck/tests/build; browser acceptance;
real Chrome; native Windows download acceptance; RLS; database roles/grants;
transaction-local user context; registration; login/logout; OIDC; email delivery;
password recovery; session-cookie behavior; CSRF; authorization middleware;
account deletion/export; FastAPI repository composition; automatic-report
PostgreSQL persistence; Project Records PostgreSQL persistence; filesystem
migration; backup; restore; PITR; hosted deployment; live OpenCritic; live
IsThereAnyDeal; live Gamalytic; live IGDB/Twitch/Wikidata/Steam/OpenAI; and
security penetration testing.

## 15. Delivery

The material commit changes exactly the eighteen paths authorized by the G16D
implementation contract. `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` remain unchanged until the first push is
reconciled; one later compact status commit changes exactly those two paths.

Delivery uses local feature branch → verified material commit → fresh moved-main
guard → fast-forward local `main` → first push → native/direct/GitHub
reconciliation → compact status correction → second push → final reconciliation.
There is no pull request, remote feature branch, merge commit, force push, tag,
Release, asset, or repository-metadata action.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
