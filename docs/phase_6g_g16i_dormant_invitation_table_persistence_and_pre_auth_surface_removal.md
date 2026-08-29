# Phase 6G-G16I — Dormant Invitation Table, Persistence, and Pre-Auth Surface Removal

## 1. Classification and starting authority

Phase 6G-G16I is an explicitly approved bounded PostgreSQL/runtime-maintenance
slice. It starts from pushed `main` with root `g16b0001`, current head
`g16g0003`, three revisions, four account tables, nine RLS policies, and three
pre-auth projection functions. The shipped application remains filesystem-backed
with exactly 30 FastAPI method/path operations and 30 health capabilities.

G16I is not authentication, hosted composition, a provider integration, report
persistence, filesystem migration, or deployment work.

## 2. Relationship to G15 and G16A–G16H

G15 remains the revised-v1.0 product and operating-model authority. G16A remains
the PostgreSQL persistence/migration architecture authority. G16B–G16D remain
the historical workspace, relational, and persistence foundations. G16E remains
the security architecture authority; G16F/G16F.1 and G16G remain its implemented
security slices. G16H remains the Auth0 and public verified-email registration
planning authority.

G16I changes only the current-head status of the unused invitation member. It
does not rewrite any earlier decision-time or delivery fact.

## 3. G16H public-registration decision

G16H selects public verified-email self-registration. Ordinary signup has no
invitation exchange, resolver, row, endpoint, token entry, resend, or acceptance
step. That decision makes the already-uncomposed G16G invitation surface
unnecessary for the selected v1.0 path.

Public registration remains future and unimplemented. G16I creates no Auth0
tenant, application, user, session, route, Cookie, CSRF token, or email flow.

## 4. Why dormant invitation removal is selected

Retaining the surface would preserve an unused table and indexes, a token-hash
lookup function, a dedicated policy and grants, repository mutation methods, and
ongoing downgrade/verifier maintenance. It would also leave ambiguity about
whether ordinary registration might silently become invitation-based.

G16I therefore removes the complete current invitation capability rather than
keeping a compatibility shim. No replacement invitation abstraction or export is
introduced.

## 5. Current-runtime preservation

The current application remains filesystem-backed. Automatic Report History and
Project Records keep their filesystem adapters; Manual Intake remains browser-
local. FastAPI still constructs no PostgreSQL Engine, Session, security factory,
or unit of work, opens no PostgreSQL connection, provisions no role, and runs no
migration at startup.

Missing `GMI_DATABASE_URL` still permits startup. A syntactically valid but
unreachable value still causes zero connection attempts. The current inventory
remains exactly 30 operations and 30 health capabilities.

## 6. Empty-only no-data-loss boundary

`g16i0004` may remove `gmi.invitations` only when the exact historical table is
empty. One row is sufficient to abort the entire migration transaction. The
version remains `g16g0003`; the row, constraints, indexes, owner, grants, RLS,
policy, and function remain intact.

The migration never infers that dormant means disposable data. It performs no
archive, transform, copy, or lossy fallback.

## 7. Historical migration immutability

The existing `g16c0002` and `g16g0003` files remain byte-identical. They continue
to contain the invitation DDL and security objects that were delivered in those
historical slices. G16I is a new linear child revision; it does not edit history.

## 8. `g16i0004` revision

The exact graph is:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
```

Current head has exactly four revisions, three business tables—`gmi.users`,
`gmi.external_identities`, and `gmi.application_sessions`—eight policies, and two
pre-auth functions.

## 9. Upgrade preconditions

Upgrade fails closed unless the version table has the expected owner and exact
`g16g0003` row, schema/table ownership matches G16G, all six capability roles and
the required `SET` chain exist, and the invitation relation, RLS flags, exact
policy, exact hardened function, and grants match the historical contract.

Unexpected overloads, objects, owners, role attributes, privileges, or current
role state reject the migration rather than being normalized silently.

## 10. ACCESS EXCLUSIVE and RLS-aware emptiness guard

Upgrade takes `ACCESS EXCLUSIVE` on `gmi.invitations` so no concurrent writer can
race the emptiness decision. It switches to `gmi_schema_owner`, temporarily uses
`NO FORCE ROW LEVEL SECURITY`, checks `SELECT EXISTS`, and restores FORCE before
any destructive DDL. The temporary state is transaction-local in effect because
any failure rolls back all DDL.

This avoids treating a FORCE-RLS-hidden table as empty.

## 11. Function-first removal order

The removal order is explicit:

1. revoke the pre-auth runtime's execute grant;
2. drop `gmi.preauth_resolve_invitation(bytea)`;
3. revoke exact invitation table and column privileges;
4. drop `rls_invitations_preauth_function_select`;
5. drop `gmi.invitations`.

Function absence is verified before the table is removed.

## 12. RESTRICT and no-CASCADE boundary

The function, policy, and table use explicit `RESTRICT`. `CASCADE` is forbidden.
The migration also uses no `IF EXISTS`: an absent or renamed expected object is
drift and must fail. A task-private view depending on the table proves that an
external dependency blocks the table drop and rolls back the complete migration.

PostgreSQL authority: [DROP TABLE](https://www.postgresql.org/docs/18/sql-droptable.html),
[dependency tracking](https://www.postgresql.org/docs/18/ddl-depend.html),
[DROP FUNCTION](https://www.postgresql.org/docs/18/sql-dropfunction.html), and
[DROP POLICY](https://www.postgresql.org/docs/18/sql-droppolicy.html).

## 13. Exact current-head absence

At `g16i0004`, the current catalog contains no invitation table, index,
constraint, policy, function overload, table/column grant, or function execute
grant. Current SQLAlchemy metadata contains only the three remaining tables.

Current production modules contain no invitation record, port, repository,
mapped row, UoW property, projection, resolver method, or package export.

## 14. Exact historical downgrade reconstruction

Downgrade to `g16g0003` recreates the invitation columns in their historical
order and with exact types/nullability, primary key, unique constraint, foreign
key, seven checks, and three indexes. It restores `gmi_schema_owner`, exact
column grants, ENABLE/FORCE RLS, the one permissive pre-auth function-owner
policy, and the SQL/STABLE/STRICT/SECURITY DEFINER function with its fixed safe
search path.

PUBLIC execute remains absent and `gmi_preauth_runtime` receives exactly execute
without grant option.

## 15. Version-aware ORM compatibility

Current ORM metadata intentionally does not map the historical invitation table.
Mapping parity is asserted only at current `g16i0004`. Historical downgrade
checkpoints use exact private catalog and raw-SQL inspection; they do not require
current Python to remap a capability the product removed.

## 16. Record, port, and repository removal

`InvitationRecord`, `InvitationRepository`, `PostgresqlInvitationRepository`,
the invitation converter, mutation methods, and related exports are removed.
User, external-identity, and application-session contracts retain their prior
validation, ordering, mutation, idempotency, and safe error translation.

## 17. Generic UoW removal

The generic persistence UoW now owns exactly three repositories sharing one
Session: users, external identities, and application sessions. Its commit,
explicit rollback, exceptional rollback, Session close/clear, and error
translation behavior is unchanged. The authenticated UoW continues to expose
the same three owner-bound facades.

## 18. Pre-auth surface removal

`PreAuthInvitationProjection`, `resolve_invitation`, the PostgreSQL function call,
result-shape validation, and resolver export disappear. The digest validator
remains because application-session lookup still requires an exact 32-byte
digest. Identity and application-session lookups retain input-before-Session
validation, one bound function call, exact shape checking, and safe error
translation.

## 19. Package-export removal

The PostgreSQL package exports no invitation row or repository. Storage modules
export no invitation record, port, or pre-auth projection. Static tests prove
absence from module attributes, `__all__`, and the current import surface.

## 20. Real PostgreSQL positive upgrade

The canonical verifier starts from a task-owned empty PostgreSQL 18.6 database,
migrates through `g16g0003`, and upgrades an empty invitation table to
`g16i0004`. It proves the version advances once, the invitation surface is absent,
the remaining three-table metadata is exact, and the owner/grant/RLS/function
catalog remains valid.

## 21. Nonempty rejection

At exact `g16g0003`, the verifier inserts one private synthetic invitation row
with task-administrator authority and requires the G16I upgrade to fail. It proves
the version and complete historical invitation contract remain unchanged and the
same row is preserved, then deletes the row privately and upgrades successfully.

No identifier, email, digest, timestamp, row value, SQL, URL, credential, host,
port, PID, or task-object name enters safe output.

## 22. External-dependency rejection

At a separately reset `g16g0003` checkpoint, the verifier creates one private
dependent view over the empty invitation table. `DROP TABLE ... RESTRICT` must
fail. The version, table, function, policy, grants, RLS, and dependency remain
after transactional rollback. The verifier removes the dependency and proves a
subsequent upgrade succeeds.

## 23. Downgrade, re-upgrade, and full-history lifecycle

The verifier proves:

```text
empty → g16b0001 → g16c0002 → g16g0003 → g16i0004
g16i0004 → g16g0003 → g16c0002 → g16b0001 → base
base → g16i0004
g16i0004 → final authorized downgrade and cleanup
```

At the historical checkpoint, pre-auth runtime cannot directly select the table;
the restored function resolves exactly one matching synthetic digest and returns
zero rows for an absent digest. It makes no lifecycle or authentication decision.

## 24. Security-boundary preservation

The remaining user, external-identity, and application-session model retains
transaction-local owner context, application predicates, role separation,
column/command restrictions, ENABLE/FORCE RLS, function-owner hardening, search-
path poisoning resistance, referential-conflict privacy, pool reuse isolation,
and session/identity concurrency acceptance.

PostgreSQL authority: [ALTER TABLE](https://www.postgresql.org/docs/18/sql-altertable.html),
[row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html), and
[transactions](https://www.postgresql.org/docs/18/tutorial-transactions.html).
Alembic authority: [Operations](https://alembic.sqlalchemy.org/en/latest/ops.html).

## 25. Cleanup

Cleanup is fail closed. Negative diagnostics finish first; synthetic invitation
rows and dependencies are removed at `g16g0003`; re-upgrade succeeds; Sessions
and connections close; Engines dispose; the final migration downgrade completes;
synthetic account data is removed; task database privileges/memberships/roles and
database objects are removed; the listener, container, volume, task-only image,
and child-process setting are removed and their absence is checked.

No pre-existing role, database, listener, volume, image, or configuration is
mutated or removed.

## 26. Authentication sequencing

G16I does not start authentication. The next possible authentication database
mutation foundation remains unapproved. It must continue the G16H invitation-
free public registration design and requires a separately executable contract.

## 27. Docker verification-only boundary

Docker is optional verification infrastructure only. The real gate uses one
temporary PostgreSQL 18.6 container with a task-unique loopback listener,
task-owned database and roles, child-process-only random credentials, no restart
policy, no repository mount, and no production volume. This creates no Dockerfile,
Compose file, deployment manifest, or product runtime dependency.

## 28. Verification results

The canonical real PostgreSQL 18.6 verifier passed with `server_version_num`
`180006`, root `g16b0001`, head `g16i0004`, four revisions, three business tables,
eight policies, two pre-auth functions, all bounded invitation-removal and
remaining G16B–G16G security labels passed, mandatory skips `0`, and complete
role/database/container/volume/listener cleanup.

Static revision, migration-order, historical-hash, current-surface, mapping,
repository/UoW, pre-auth, safe-output, and current-application preservation tests
pass. Environment authority and `pip check` pass; Ruff format/lint pass across
251 Python files; strict mypy passes 237 source/test files; the focused
PostgreSQL/persistence matrix passes 179 tests; and independent clean plus exact
nine-variable-hostile full pytest each pass 2,519 tests. Clean and hostile
canonical offline CLI each pass seven paths/eight outputs with the outbound guard
active and zero provider calls. Alembic head/history/bidirectional offline SQL,
historical migration hashes, exact 30/30 inventory, and absent/unreachable
database no-connect startup probes pass.

## 29. Compatibility, privacy, and non-goals

Current API schemas, report families, evidence contracts, history/lineage,
Project Records, filesystem behavior, frontend, WebExtension, and exact 30/30
inventory are unchanged. No live provider/model/browser request runs. No
credential, `.env` value, private row, SQL text, local endpoint, or scratch name
is recorded as product evidence.

Not implemented: authentication, OIDC callback, user/session issuance, Cookie,
CSRF, auth mutation roles/functions/tables, operator functions, FastAPI PostgreSQL
composition, report/Project Records PostgreSQL persistence, filesystem migration,
backup/restore/PITR, hosted deployment, source runtime, Gate 2, PR, tag, or Release.

## 30. Delivery

The selected path is direct fast-forward delivery: local-only feature branch →
material commit → fast-forward local `main` → push only `main` → native/direct/
GitHub reconciliation → compact two-path status correction → second push and
reconciliation. The feature branch is not pushed. No pull request, merge commit,
force push, tag, Release, asset, or repository-metadata action is authorized.

Current head has no invitation capability. Historical migrations still contain
invitation DDL. Downgrade recreation does not restore the product decision.
Public verified-email self-registration remains selected. No current application
or authentication runtime is added.
