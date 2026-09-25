# Phase 6G-G16G — Four-Table Row-Level Security, Pre-Auth Projection Functions, and Cross-User Security Acceptance

## 1. Classification and starting authority

Phase 6G-G16G is the explicitly approved backend-database-security runtime slice
that implements G16E runtime slice 2. It started from pushed `main`
`6bbf7b1bf507f74ae6d1437ffb574bbf252aa28f`, whose title, tree, sole parent,
native/direct/GitHub read-back, clean worktrees, zero ahead/behind state, and fixed
v0.9 annotated tag were reconciled before the isolated worktree was created.

## 2. Relationship to G15 and G16A–G16F.1

G15 remains the revised-v1.0 product/operating-model authority. G16A remains the
PostgreSQL persistence and filesystem-migration architecture authority. G16B–D
provide Engine/Session/Alembic, four account tables, records, repositories, safe
errors, and generic UoW. G16E froze this security design. G16F/G16F.1 implemented
runtime slice 1: capability roles, Session families, transaction-local context,
authenticated facades/UoW, pre-auth interfaces, and the corrected migration role
chain. G16G implements runtime slice 2 without implementing authentication.

## 3. Current-runtime preservation

The current application remains filesystem-backed with exactly 30 FastAPI
method/path operations and 30 health capabilities. FastAPI imports no G16G
security module, creates no Engine, Session, factory, or UoW, opens no PostgreSQL
connection, provisions no role, and runs no migration. Missing or unreachable
`GMI_DATABASE_URL` therefore causes no startup database activity. Automatic
Report History and Project Records remain filesystem-backed; Manual Intake
remains browser-local.

## 4. Exact implemented boundary

G16G delivers one security revision, ownership alignment, exact schema/table/
column/function grants, four-table ENABLE/FORCE RLS, nine policies, three
production pre-auth projection functions, `PostgresqlPreAuthResolver`,
`PostgresqlPreAuthPersistenceUnitOfWork`, and real PostgreSQL security acceptance.
No new table, column, constraint, index, mapping, dependency, public operation, or
health capability is introduced.

## 5. Immutable Alembic revision

`g16g0003` is the sole new revision, directly after `g16c0002`; `g16b0001`
remains the root. The three-revision graph is linear. The revision is self-
contained, names every object and role explicitly, and imports no mutable runtime
manifest. Historical revisions and the Alembic environment remain byte-identical.

## 6. Ownership-alignment transition

Upgrade accepts only two coherent states: all five objects owned by the migration
session, or schema `gmi` plus all four tables already owned by
`gmi_schema_owner`. Mixed and third-party states fail before security DDL. For the
historical state, the schema is transferred first, a bounded transaction-local
schema-owner switch grants the still-current session only the temporary schema
lookup needed by PostgreSQL, the four exact tables are transferred, and that
temporary privilege is revoked. No `REASSIGN OWNED`, `DROP OWNED`, `CASCADE`, or
broad rewrite exists. Final ownership is exact.

## 7. Alembic version-table migration privilege

The migration LOGIN remains owner of `public.gmi_alembic_version`.
`gmi_schema_owner` receives only `SELECT`, `INSERT`, `UPDATE`, and `DELETE`, with
no grant option. This lets the one-transaction downgrade continue through G16C
and G16B while the schema-owner role is current. The asymmetric grant remains
after security downgrade and is revoked only by verifier/deployment teardown.

## 8. Upgrade role lifecycle

Upgrade proves `current_user = session_user`, exact version-table ownership,
safe attributes for all six stable roles, and the migration-login → schema-owner
→ function-owner `SET` chain. Ownership and the version grant precede
`SET LOCAL ROLE gmi_schema_owner`; function creation uses
`SET LOCAL ROLE gmi_preauth_function_owner`; schema ownership resumes afterward.
Upgrade ends with `SET LOCAL ROLE NONE`, allowing Alembic to update its version
row as the migration LOGIN.

## 9. Asymmetric security-preserving downgrade

Downgrade revokes function execution and drops the three signatures as the
pre-auth function owner, then remains `gmi_schema_owner` while revoking grants,
dropping policies, removing FORCE, disabling RLS, and revoking schema application
privileges. It deliberately does not reset to role none. Ownership is never
returned to an environment LOGIN, and the version-table DML grant is preserved.

## 10. Schema and table grant matrix

`PUBLIC` has no `gmi` authority. Authenticated, pre-auth, and operator runtimes
have schema `USAGE` only. Both function owners have `USAGE, CREATE`, without
grant option. Authenticated runtime has table SELECT on users, identities, and
sessions plus exact observation/session UPDATE columns. Pre-auth function owner
has only the exact lookup columns. Pre-auth runtime, operator runtime, and
operator function owner have no direct table access. No request role receives
INSERT, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN, ALL, CREATE, or grant
option.

## 11. Four-table RLS matrix

All four tables have RLS enabled and forced. Nine explicit permissive policies
exist: two on users, three on external identities, one on invitations, and three
on application sessions. Authenticated select/update policies compare `user_id`
to the canonical transaction-local UUID expression. Pre-auth function-owner
select policies use true. There is no PUBLIC, INSERT, or DELETE policy and no
unapproved policy.

## 12. Authenticated owner context

Missing and blank `app.current_user_id` values select no owned rows. Malformed
non-UUID values fail the statement and require rollback. A valid context is
transaction-local and clears on commit, rollback, body exception, failed
transaction, and physical connection reuse. RLS is defense in depth and explicit
application owner predicates remain mandatory. Because the runtime role can set
a custom GUC, RLS is not an arbitrary-SQL sandbox.

## 13. External-identity pre-auth function

`gmi.preauth_resolve_external_identity(text, text)` matches exact issuer and
subject, joins the owning user, and returns only identity/user IDs plus bounded
user role, status, update, and deletion fields. It returns zero or one row and
never returns issuer, subject, normalized email, verification state, token, or
credential.

## 14. Invitation pre-auth function

`gmi.preauth_resolve_invitation(bytea)` matches one exact 32-byte token hash but
returns neither supplied nor stored hash. Its bounded lifecycle projection does
not discard pending, expired, consumed, or revoked rows. Interpretation is left
to a future authentication/application layer.

## 15. Application-session pre-auth function

`gmi.preauth_resolve_application_session(bytea)` matches one exact stored hash,
joins the owning user, and returns bounded session and user lifecycle fields.
It returns no hash, revocation reason, rotation count, client metadata, cookie,
CSRF value, OIDC token, or credential, and does not accept or reject lifecycle
state.

## 16. SECURITY DEFINER hardening

All three functions are SQL, STABLE, STRICT, SECURITY DEFINER, non-LEAKPROOF,
owned by the NOLOGIN/NOBYPASSRLS pre-auth function owner, and configured with
exact `search_path = pg_catalog, gmi, pg_temp`. `pg_temp` is last. Bodies are
fully schema-qualified and static. Default PUBLIC EXECUTE is revoked in the
creation transaction; only pre-auth runtime receives EXECUTE, and no overload
exists.

## 17. Concrete pre-auth resolver

`PostgresqlPreAuthResolver` receives one caller-owned Session and one active-UoW
guard. It validates issuer, subject, and exact 32-byte hash inputs before Session
access, executes exactly one bound fully qualified function statement per call,
accepts zero or one row, validates exact keys/types/closed role and status values,
normalizes projection datetimes through existing immutable records, and maps
SQLAlchemy failures to bounded persistence errors. Its representation and errors
expose no lookup value or database detail.

## 18. Concrete pre-auth UoW

`PostgresqlPreAuthPersistenceUnitOfWork` accepts only a
`PreAuthPostgresqlSessionFactory`. Entry creates one Session, explicitly begins
one top-level transaction, sets it READ ONLY, creates the resolver, and then
marks the UoW active. It exposes only `resolver`, context entry, and context exit.
Every exit rolls back, closes once, clears references, and leaves a terminal UoW;
entry failures perform bounded rollback/close. It never commits or sets owner
context.

## 19. Cross-user/IDOR acceptance

The same authenticated LOGIN was exercised with user A and user B contexts.
Each sees only its user, identities, and sessions through direct RLS queries and
the authenticated facades. A→B and B→A reads, observation updates, rotations,
revocations, enumeration, and `FOR UPDATE` acquisition return no target or the
existing bounded not-found result. Invitations remain inaccessible.

## 20. Column and command restrictions

Real-role acceptance rejects user lifecycle updates, identity ownership/issuer/
subject changes, session ownership/creation/absolute-expiry changes, every
account INSERT/DELETE/TRUNCATE, schema creation, table alteration, RLS toggles,
and owner-role assumption. Allowed own-row observation, rotation, and revocation
continue through existing G16D adapters and G16F facades.

## 21. Table-owner FORCE-RLS acceptance

While `gmi_schema_owner` is current it still owns all four tables, but FORCE RLS
and absence of a schema-owner row policy make ordinary rows invisible. No request
acceptance uses superuser, `BYPASSRLS`, or `row_security = off`.

## 22. Function and search-path acceptance

Catalog inspection proves exact signatures, owner, flags, language, search path,
and EXECUTE ACLs. Task-private temporary tables and a colliding temporary
function do not change fully qualified resolver calls or results. Direct exact
and absent function calls agree with concrete resolver projections.

## 23. Pool and concurrency acceptance

Authenticated, pre-auth, and operator physical pools are distinct. A→B reuse on
one authenticated physical connection exposes only B; later no-context reuse
exposes neither. Pre-auth receives no owner context. Deterministically coordinated
rotation/rotation, rotation/revocation, observation/update, and cross-owner locked-
row cases use transaction-local lock/statement timeouts and preserve existing
idempotency/conflict semantics without retry relaxation.

## 24. Migration lifecycle

The task migration LOGIN proves empty→head, head→G16C security removal,
G16C→head, full head→base across the older revisions, and base→head from the
historical-login ownership state. A separately reset diagnostic gives one known
table an unexpected owner and proves G16G rejects it before RLS, policy, function,
grant, or partial ownership change.

## 25. Cleanup

Acceptance finishes workers and Sessions, disposes every Engine, performs the
authorized downgrade, removes scratch objects and synthetic rows, revokes the
version-table grant and schema-owner database CREATE, removes memberships and all
task roles, drops the task database objects, stops the loopback listener, and
removes the task container and volume. Absence is required; cleanup failure is a
hard verifier failure.

## 26. Authentication/operator/composition deferral

Pre-auth lookup is not authentication. G16G creates no registration, login,
logout, OIDC callback, invitation consumption/issuance service, user bootstrap,
session issuance, cookie/CSRF handling, operator/admin function, FastAPI database
composition, React account experience, or provider execution.

[G16H](../../phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
prospectively selects Auth0 Customer Identity Cloud and public verified-email
self-registration. G16G remains Closed and no runtime here changes. The invitation
table and `preauth_resolve_invitation` remain implemented dormant foundations,
uncomposed and disconnected from ordinary signup; external-identity and session
projections remain lookup data rather than authentication decisions.

## 27. Docker verification-only boundary

The real gate used one temporary PostgreSQL 18.6 container with a task-unique
loopback listener, task database/admin patterns, random child-process-only
credentials, no restart policy, no repository mount, and no production volume.
This is verification infrastructure, not product architecture. Container and
volume were removed after each run; the task-only image is removed at final
verification cleanup.

## 28. Verification results

Environment Setup and `pip check` pass. Ruff format checks 249 Python files, Ruff
lint passes, strict mypy passes 236 source/test files, and the focused persistence/
security suite passes 186 tests. Independent clean and exact nine-variable-hostile
full pytest each pass 2,526 tests. Clean and hostile canonical offline CLI each
pass seven paths, eight files, mock/fixture-only execution, outbound isolation,
and zero provider calls. Alembic graph and bidirectional offline SQL, mapping no-
drift, exact 30/30 inventory, and absent/unreachable-setting no-connect probes
pass.

The final canonical real PostgreSQL 18.6 run reports root `g16b0001`, head
`g16g0003`, three revisions, four tables, every bounded ownership/grant/RLS/
policy/function/context/cross-user/predicate/FORCE-RLS/projection/search-path/
conflict/pool/concurrency/lifecycle/negative-owner label passed, mandatory skips
`0`, and security/role/database/container/volume/listener/image cleanup passed.

## 29. Compatibility, privacy, and non-goals

No request role owns a table or bypasses RLS. Referential-integrity checks are not
disabled by RLS; unique-hash conflict is translated to the existing generic safe
conflict without owner, hash, constraint, SQL, parameter, or value. Verifier
output contains only bounded labels and version/count fields. Frontend, browser,
provider, authentication, deployment, recovery, and Gate 2 gates are explicitly
omitted—not passed.

G16H is planning only. It creates no tenant, role, function, revision, route,
Cookie, session, or application composition and does not alter `g16g0003`, the
three-revision graph, four tables, nine policies, or three projection functions.

## 30. Prospective current-head note: G16I

G16G remains Closed. Its delivered `g16g0003` four-table, nine-policy, and
three-function facts and verification statistics remain historical and are not
rewritten. [G16I](../data/phase_6g_g16i_dormant_invitation_table_persistence_and_pre_auth_surface_removal.md)
is the current-head removal authority: `g16i0004` removes the empty unused
invitation table, grants, policy, function, and Python persistence/pre-auth
surface. Downgrading from `g16i0004` to `g16g0003` restores the exact G16G
invitation state; re-upgrading removes it again. G16I adds no authentication or
application composition.

PostgreSQL 18 authority: [row security, default deny, FORCE RLS, and referential-
integrity behavior](https://www.postgresql.org/docs/18/ddl-rowsecurity.html),
[CREATE POLICY](https://www.postgresql.org/docs/18/sql-createpolicy.html),
[GRANT](https://www.postgresql.org/docs/18/sql-grant.html),
[role membership](https://www.postgresql.org/docs/18/role-membership.html),
[SET ROLE / SET LOCAL ROLE](https://www.postgresql.org/docs/18/sql-set-role.html),
[SECURITY DEFINER and safe search paths](https://www.postgresql.org/docs/18/sql-createfunction.html),
[default function privileges including PUBLIC EXECUTE](https://www.postgresql.org/docs/18/ddl-priv.html),
and [ownership-transfer requirements](https://www.postgresql.org/docs/18/sql-altertable.html).

## 30. Delivery

G16G uses direct fast-forward delivery: a local-only feature branch, one exact
17-path material commit, fast-forward local `main`, push only `main`, native/
direct/GitHub reconciliation, then one compact two-path pushed-status correction
and final reconciliation. No PR, merge commit, force push, tag movement, Release,
or metadata action is part of this slice.
