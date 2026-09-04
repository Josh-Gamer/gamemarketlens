# Phase 6G-G16K — Authentication Capability, OIDC Attempt, and Minimal Security-Audit Foundation

## 1. Classification and starting authority

G16K is an explicitly approved bounded backend/database-security runtime slice.
It starts from pushed `main` `8a766be9a2d92bcea599f86a910a2e1d34864329`
and implements AuthDB-1 without composing it into the current application.

## 2. Relationship to G15 and G16A–G16J

G15 remains Model H authority; G16A remains persistence/migration authority;
G16B–G16I remain immutable implementation history; G16H remains managed-OIDC
planning authority; G16J remains the exact AuthDB decomposition and contract
authority. G16K implements only G16J AuthDB-1.

## 3. Exact implemented boundary

The implemented inventory is five linear revisions, five business tables,
fourteen policies, six production functions, eight NOLOGIN capability roles,
five environment-login classes, three capability membership edges, five login
membership edges, and four separated request/service Engine pools.

## 4. Current-application preservation

FastAPI imports no PostgreSQL composition, creates no Engine or Session, runs no
migration at startup, and remains filesystem-backed at exactly 30 operations and
30 health capabilities. There is no authentication route or health capability.

## 5. Role and membership manifest

`gmi_auth_runtime` and `gmi_auth_function_owner` are credential-free safe
NOLOGIN roles. The auth login class inherits only `gmi_auth_runtime`; schema owner
may SET only the auth function owner through the frozen non-inheriting edge.

## 6. Auth Session-family separation

`AuthPostgresqlSessionFactory` and
`PostgresqlSecuritySessionFactories.auth` require a fourth, pairwise-distinct,
caller-owned Engine/pool. Construction is lazy and credential-free.

## 7. Provider-neutral auth persistence contracts

`AuthPersistenceGateway` exposes exactly create, consume, record-failure, and
cleanup. `AuthPersistenceUnitOfWork` exposes only the gateway and explicit
commit/rollback lifecycle. Frozen slotted records normalize aware timestamps to
UTC and suppress sensitive projections from representation.

## 8. Private mappings

`OidcAuthorizationAttemptRow` maps seventeen bounded columns and
`SecurityAuditEventRow` maps nine minimal columns in shared `gmi` metadata. They
contain no relationship, provider SDK, raw secret, JSON payload, or foreign key.

## 9. Function-only PostgreSQL gateway

`PostgresqlAuthPersistenceGateway` validates inputs before SQL and invokes one
fully qualified, statically bound function per method. It performs no direct
table DML and translates database failures to the existing safe taxonomy.

## 10. Auth UoW lifecycle

`PostgresqlAuthPersistenceUnitOfWork` is new → active → closed, begins exactly
one auth Session transaction, exposes the gateway only while active, requires one
terminal commit or rollback, rolls back by default, and always closes.

## 11. `g16j0005` revision and graph

The single graph is `g16b0001 → g16c0002 → g16g0003 → g16i0004 → g16j0005`.
The new revision contains no role DDL, conditional DDL, dynamic SQL, or CASCADE.

## 12. Attempt table

`gmi.oidc_authorization_attempts` stores exact identities, opaque digests,
bounded issuer/client/intent/destination, timestamps, terminal state, and
correlation ID with the frozen constraints and ten physical indexes.

## 13. Audit table

`gmi.security_audit_events` is a nine-column append-only minimal event ledger
with five physical indexes including its primary key, exact names/outcomes/
reasons, provider alias `auth0`, and no raw provider payload or update/delete
authority.

## 14. PKCE-envelope storage boundary

Only a 61-byte opaque envelope is stored: version byte `0x01`, twelve opaque
nonce bytes, thirty-two opaque ciphertext bytes, and sixteen opaque tag bytes.
G16K implements no encryption, decryption, digest derivation, or comparison claim.

## 15. Attempt state machine

Attempts move from active to consumed-pending or failed. AuthDB-1 never writes
`completed_at`; that transition and its grant remain outside this slice.

## 16. Create function

`gmi.create_oidc_authorization_attempt` validates the complete frozen input,
creates sign-in/operator attempts with one event and sign-up attempts with two,
supports exact replay, and rejects divergent or colliding replay atomically.

## 17. Consume function

`gmi.consume_oidc_authorization_attempt` locks by handle digest, returns the
private projection only for a valid first consume, records bounded failure audit
for all other outcomes, and returns one generic unavailable shape.

## 18. Failure function

`gmi.record_oidc_authorization_attempt_failure` applies only to consumed-pending
attempts, records one of five post-consume failure categories, accepts exact
replay, and rejects divergent replay.

## 19. Cleanup function

`gmi.cleanup_oidc_authorization_attempts` accepts 1–500 rows, uses deterministic
`FOR UPDATE SKIP LOCKED`, enforces the frozen four retention classes, and never
deletes audit events.

## 20. RLS matrix

Both tables ENABLE and FORCE RLS. Four attempt and two audit policies are
PERMISSIVE and name only `gmi_auth_function_owner`; no request or PUBLIC policy
exists.

## 21. Grants and SECURITY DEFINER hardening

The auth runtime receives schema USAGE and EXECUTE on four exact signatures only.
The function owner receives exact column/table grants, owns the four hardened
PL/pgSQL functions, and uses `pg_catalog, gmi, pg_temp`; PUBLIC EXECUTE is absent.

## 22. Upgrade preconditions/order

Upgrade verifies the prior catalog, owners, FORCE RLS, version table, safe roles,
exact membership paths, database/schema authority, and new-object absence before
creating grants, tables, policies, and functions under controlled role changes.

## 23. Empty-only downgrade

Downgrade locks both tables, observes emptiness through the function-owner RLS
path, and fails closed for attempt rows, audit rows, or external dependencies.
Successful empty downgrade revokes exact grants and drops exact objects with
RESTRICT in one transaction.

## 24. Historical migration immutability

The four predecessor migration files and their accepted hashes are unchanged.
Historical invitation reconstruction/removal and full base/head traversal remain
verified.

## 25. Real PostgreSQL verification

The canonical verifier covers PostgreSQL 18.6, exact catalogs, role and pool
separation, function-only access, replay, collision, concurrency, retention,
downgrade rejection, re-upgrade, full history, and zero mandatory skips.

## 26. Safe output and privacy

Success emits only version, inventory counts, bounded passed labels, mandatory
skip count, and cleanup. Failure emits only a closed category; no connection,
principal, row, digest, envelope, UUID, SQL, or path is emitted.

## 27. Cleanup

Verification closes Sessions, disposes Engines, removes synthetic rows and
scratch dependencies, downgrades to base, revokes memberships and task grants,
drops task roles, clears child-process credentials, and removes temporary
verification infrastructure.

## 28. Compatibility and non-goals

There is no Auth0/OIDC network flow, Cookie/CSRF, account/session issuance,
FastAPI composition, React account UX, report/project database persistence,
filesystem migration, selected-source runtime, or hosted deployment.

## 29. AuthDB-2 sequencing

Verified Account Activation and Initial Session Issuance is only a descriptive
next candidate. It has no final phase number, remains unapproved, and is not
started.

## 30. Verification results

Repository Environment Setup and `pip check` passed. Ruff format/lint passed 260
Python files; strict mypy passed 245 source/test files; the focused G16K/current-
application suite passed 114 tests. Independent clean and exact seven-variable-
hostile full pytest each passed 2,549 tests. Clean and hostile canonical offline
CLI each passed seven paths/eight outputs with mock/fixture authority, outbound
guard active, and zero provider calls. Alembic heads/history and bidirectional
offline SQL, historical migration immutability, mapping parity, current-app no-
connect startup, and exact 30/30 preservation passed.

The zero-skip PostgreSQL 18.6 verifier passed `server_version_num` 180006, root
`g16b0001`, head `g16j0005`, five revisions, five tables, fourteen policies, six
functions, eight capability roles, five login classes, and four Engine families.
It covered all frozen replay, collision, failure, retention, SKIP LOCKED,
concurrency, downgrade/re-upgrade, historical lifecycle, privacy, and cleanup
paths with mandatory skips zero.

Pre-final failures exposed and corrected real implementation or verification
defects: incomplete PL/pgSQL block terminators, over-broad TEMP expectations and
cleanup grants, premature consume misclassification, retention-fixture timing,
and one SQLAlchemy test type narrowing. Fresh complete gates passed after the
corrections. Frontend/WebExtension, browser/real Chrome/native download,
Auth0/OIDC/email, live source/model provider, composed-BFF penetration, hosted
deployment, managed PostgreSQL, backup/restore/PITR, and Gate 2 are **OMITTED —
NOT PASSED**.

## 31. Delivery

G16K uses direct fast-forward delivery with one material commit, one compact
two-path pushed-status correction, and two `main`-only pushes. It creates no PR,
tag, Release, asset, or repository-metadata change.

## 32. Later G16L planning relationship

[G16L](phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later closes the planning-only AuthDB-2 split and exact first future contract.
It does not alter G16K evidence or current `g16j0005`: G16K remains the
implemented/uncomposed AuthDB-1 foundation, while possible `g16l0006` remains
unimplemented. Existing-binding sign-in and repeat-session issuance are deferred
beyond the selected first sub-slice; no authentication runtime is approved.

## 33. Later G16M implementation relationship

[G16M](phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
later implements only the G16L AuthDB-2A first sub-slice as linear child
`g16l0006`. G16K's `g16j0005`, five-revision/five-table/14-policy/six-function
counts and verification remain immutable historical checkpoint evidence. G16M
adds a registration-control singleton, the verified activation/first-session
function and private gateway surface, but remains uncomposed; the current
application stays filesystem-backed 30/30 and AuthDB-2B remains unapproved.

## 34. Later G17K AuthDB-1 runtime relationship

[G17K](phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md)
later implements the bounded provider-neutral application-service caller of
G16K's unchanged `create_oidc_authorization_attempt` gateway. It supplies the
exact handle/state/nonce digests, AES-GCM-sealed PKCE verifier, sealing key ID,
issuer/client/intent/destination/times/correlation, and started-event IDs. Exact
database replay is accepted only with exact identity/time parity; divergent
collision or persistence ambiguity returns no private intent and is not retried.
G16K remains the sole database/audit owner. G17K changes no storage source,
migration, schema, role, grant, function, policy, event vocabulary, or database
inventory and remains uncomposed from FastAPI.

## 35. Later G17P AuthDB-1 callback relationship

[G17P](phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md) later
implements one uncomposed provider-neutral application service over G16K's
unchanged AuthDB-1 consume and terminal-failure functions through the current
`PostgresqlAuthPersistenceUnitOfWork`. Exact consume unavailable commits its
database-owned terminal/audit effect; valid consume commits and closes before
PKCE or provider work. A separate best-effort UoW records only post-consume
failure. G17P changes no G16K table, column, index, policy, function, ACL, role,
gateway, UoW, migration, or execution evidence and adds no FastAPI composition.
