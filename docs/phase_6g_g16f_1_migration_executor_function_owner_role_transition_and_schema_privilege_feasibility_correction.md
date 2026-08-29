# Phase 6G-G16F.1 — Migration Executor, Function-Owner Role-Transition, and Schema-Privilege Feasibility Correction

## 1. Classification and starting authority

Phase 6G-G16F.1 is an explicitly approved bounded backend security-contract
correction. It starts from pushed `main`
`e4becb4ec711edd06d066f87f4f1684a2f636810`, title `docs: record Phase
6G-G16F push status`, tree `7b327010fd0cb904b379b35071e090fe114cdcbb`,
and sole parent `580b060b343ae5bb0581ff07a69f3794dc047918`.

This slice corrects role-membership and migration-ownership feasibility in the
credential-free production manifest and proves the corrected mechanics in one
exclusive task-owned PostgreSQL 18 cluster. It creates no Alembic revision and
changes no current application composition.

## 2. G16F closure preservation

G16F remains **Closed**. Its owner-context, Session-family, restricted-facade,
authenticated-UoW, and pre-auth-interface runtime contracts are unchanged.
G16F.1 records a downstream function-ownership migration-authority defect; it
does not relabel that defect as a failure of the delivered G16F runtime.

## 3. Defect statement

The G16F environment-login graph gave the migration login `SET TRUE` only to
`gmi_schema_owner`. A future migration could therefore perform schema, table,
policy, and grant work as the schema owner, but it had no valid `SET TRUE` chain
to either dedicated function-owner role. Creating a function as
`gmi_schema_owner` would make the table owner the function owner; attempting a
later owner transfer without membership would also fail.

The prior contract also did not freeze two required object privileges:

- `gmi_schema_owner` needs `CREATE` on the selected environment database before
  it can create the `gmi` schema; and
- each dedicated function owner needs `USAGE, CREATE` on `gmi` before it can
  create or replace functions there.

## 4. PostgreSQL ownership requirements

The session user must have a valid `SET` membership path to a target role before
`SET ROLE` or `SET LOCAL ROLE` can select it. A function is owned by the current
role that creates it. A function-creating role needs `CREATE` on the containing
schema, while a schema-creating role needs `CREATE` on the containing database.

G16F.1 therefore freezes explicit role transitions and object privileges instead
of relying on inherited authority, superuser behavior, database ownership, or an
unavailable post-creation owner rewrite.

## 5. Corrected role graph

```mermaid
flowchart LR
    MIGLOGIN["environment migration LOGIN"] -->|"SET TRUE; INHERIT FALSE; ADMIN FALSE"| SCHEMAOWNER["gmi_schema_owner"]
    SCHEMAOWNER --> SCHEMADDL["schema / table / policy / grant DDL<br/>future; unimplemented"]
    SCHEMAOWNER -->|"SET TRUE; INHERIT FALSE; ADMIN FALSE"| PREOWNER["gmi_preauth_function_owner"]
    PREOWNER --> PREFN["pre-auth functions<br/>future; unimplemented"]
    SCHEMAOWNER -->|"SET TRUE; INHERIT FALSE; ADMIN FALSE"| OPOWNER["gmi_operator_function_owner"]
    OPOWNER --> OPFN["operator functions<br/>future; unimplemented"]

    AUTHLOGIN["authenticated request LOGIN"] -. "no owner-role SET path" .-> SCHEMAOWNER
    PRELOGIN["pre-auth request LOGIN"] -. "no owner-role SET path" .-> PREOWNER
    OPLOGIN["operator request LOGIN"] -. "no owner-role SET path" .-> OPOWNER
```

The function and RLS nodes are prospective only. G16F.1 implements neither.

## 6. Environment-login memberships

The four existing environment-login membership classes remain byte-for-byte in
meaning:

| Login class | Granted capability role | INHERIT | SET | ADMIN |
| --- | --- | ---: | ---: | ---: |
| authenticated | `gmi_authenticated_runtime` | true | false | false |
| pre-auth | `gmi_preauth_runtime` | true | false | false |
| operator | `gmi_operator_runtime` | true | false | false |
| migration | `gmi_schema_owner` | false | true | false |

The migration login has one direct owner-role membership only. No environment
login receives direct membership in a function-owner role.

## 7. Stable capability-role memberships

The credential-free manifest adds exactly two stable edges:

```text
GRANT gmi_preauth_function_owner
TO gmi_schema_owner
WITH INHERIT FALSE, SET TRUE, ADMIN FALSE

GRANT gmi_operator_function_owner
TO gmi_schema_owner
WITH INHERIT FALSE, SET TRUE, ADMIN FALSE
```

The granted role is the function-owner role and the member is
`gmi_schema_owner`. Reversing that direction is invalid.

## 8. Database CREATE requirement

Deployment/IaC must perform the environment-specific equivalent of:

```text
GRANT CREATE ON DATABASE <selected environment database>
TO gmi_schema_owner
WITH GRANT OPTION FALSE
```

The manifest contains no database name. This is not `CREATEDB`, database
ownership, `LOGIN`, `CONNECT` credential provisioning, or an application setting.

## 9. Function-owner schema USAGE/CREATE requirement

A future database-local migration, acting as `gmi_schema_owner`, grants exact
`USAGE, CREATE` on schema `gmi` without grant option to:

- `gmi_preauth_function_owner`; and
- `gmi_operator_function_owner`.

These privileges exist only so each role can create, replace, or recreate the
functions it genuinely owns. Request roles receive no schema `CREATE`.

## 10. Corrected migration role-switch sequence

Deployment/IaC first provisions all six capability roles, four environment-login
classes, four login memberships, two stable capability-role memberships, and the
database `CREATE` grant. It validates attributes, membership options, and absence
of every request-principal owner-role `SET` path before Alembic begins.

The future migration connection starts as the environment migration login. For
schema, table, policy, and grant work it executes:

```sql
SET LOCAL ROLE gmi_schema_owner;
```

Before the three future pre-auth functions are created or replaced it executes:

```sql
SET LOCAL ROLE gmi_preauth_function_owner;
```

Before a future operator function is created or replaced it executes:

```sql
SET LOCAL ROLE gmi_operator_function_owner;
```

It may return to `gmi_schema_owner` with `SET LOCAL ROLE gmi_schema_owner` or a
later-reviewed equivalent. The environment migration session user remains the
basis of the allowed role set, and transaction end clears local role selection.

## 11. Existing `g16c0002` owner-transition rule

The prospective G16G migration must distinguish two paths:

- From zero, roles and database privilege are preflighted and each new object is
  created while its intended owner role is current.
- Upgrading from `g16c0002`, the migration first inspects the exact owner of the
  `gmi` schema and the four known tables. It transfers only those exact objects,
  only when the migration session currently owns them and has a valid `SET`
  chain to `gmi_schema_owner`.

An unexpected owner is a stop condition. There is no superuser fallback, broad
ownership rewrite, `REASSIGN OWNED`, or cascading ownership rewrite. G16F.1
performs no production ownership transfer.

## 12. Request-role non-escalation

Authenticated, pre-auth, and operator request principals retain only their
matching runtime memberships. Neither those principals nor their runtime roles
have a direct or transitive `SET TRUE` path to `gmi_schema_owner`,
`gmi_preauth_function_owner`, or `gmi_operator_function_owner`.

They cannot select an owner role, create a schema, or create a function in the
owner-only scratch schema. They receive no `ADMIN` option and cannot grant these
memberships onward.

## 13. Verifier-only synthetic ownership proof

The canonical verifier remains limited to one exclusive task-owned PostgreSQL 18
cluster. It provisions the production manifests, grants database `CREATE` to the
schema owner, creates one task-private non-`gmi` scratch schema while
`gmi_schema_owner` is current, and proves that role is the actual schema owner.

It grants exact scratch-schema `USAGE, CREATE` without grant option to the two
function owners. In independent rolled-back transactions it switches to each
function owner, creates one zero-argument SQL function that returns a harmless
constant, verifies actual ownership, revokes default `PUBLIC EXECUTE`, verifies
the revocation, returns to the schema owner, and rolls the function back.

Those synthetic functions use no application table, identity value, dynamic SQL,
production function name, or durable behavior. This is ownership-mechanics
acceptance only; it is not pre-auth, operator-function, RLS, or authentication
acceptance.

## 14. Cleanup

Every scratch transaction is finished before cleanup. The verifier removes exact
scratch functions and schemas if present, revokes the task-database `CREATE`
grant, closes Sessions and connections, disposes role-specific Engines, revokes
the four task-login memberships and two stable capability-role memberships,
drops the four task LOGIN roles and six task-created capability roles, performs
the retained Alembic/database cleanup, and proves absence.

A pre-existing stable role, unexpected database/role, shared or managed database,
cleanup failure, or remaining listener is a stop condition. The verifier never
drops a pre-existing role.

## 15. RLS/function/auth deferral

At G16F.1 closure, G16E runtime slice 2 was not approved or started. G16F.1
itself creates no security revision, RLS enablement or policy, production
`SECURITY DEFINER` function, table/column/function grant, authentication flow,
session issuance, cookie/CSRF behavior, or FastAPI PostgreSQL composition.

[Phase 6G-G16G](phase_6g_g16g_four_table_row_level_security_pre_auth_projection_functions_and_cross_user_security_acceptance.md)
is the later approved and implemented runtime slice 2. It consumes the exact
role-transition and privilege authority corrected here to create `g16g0003`,
four-table RLS, nine policies, three pre-auth functions, and the concrete
resolver/read-only UoW. Authentication, operator functions, and application
composition remain separately unimplemented.

## 16. Verification results

The material tree must pass the checked-in Environment authority, `pip check`,
Ruff format/lint, strict mypy, focused and complete persistence/security tests,
clean and hostile full pytest, clean and hostile offline CLI, unchanged Alembic
graph/offline SQL, exact 30/30 inventory, application no-connect probes, and one
zero-skip PostgreSQL 18.6 verifier.

The completed material verification reported no broken requirements, 244 Ruff-
formatted files, a clean Ruff lint pass, strict mypy success across 232 source
files, 112 focused G16B–G16F.1 tests, and 2,462 tests in each independent clean
and exact hostile full-suite run. Both canonical offline-CLI runs passed seven
paths and eight files with fixture/mock-only execution, the outbound guard
active, and zero provider calls. Alembic offline upgrade and downgrade SQL,
30/30 inventory, and both absent-setting and unreachable-setting no-connect
startup probes passed without changing the two-revision graph.

The real verifier result is bounded to PostgreSQL version `18.6`,
`server_version_num` `180006`, root `g16b0001`, head `g16c0002`, two revisions,
four domain tables, passed capability-role membership chain, schema-owner database
`CREATE`, exact function-owner schema privileges, both function-owner creation
checks, `PUBLIC EXECUTE` removal, request-role escalation denial, scratch cleanup,
role cleanup, and database cleanup. Mandatory skips are zero.

Frontend, WebExtension, browser, real-Chrome, native-download, production
function, RLS, authentication, provider, deployment, backup/restore/PITR, and
Gate 2 gates are **OMITTED — NOT PASSED**.

## 17. Compatibility, privacy, and non-goals

At G16F.1 closure, the filesystem-backed application, public API/report schemas,
exactly 30
FastAPI method/path operations, exactly 30 health capabilities, G16D repositories,
G16F Session families and owner context, and the two-revision Alembic graph
remained unchanged. G16G later preserves the same application inventory while
advancing the linear graph to three revisions and head `g16g0003`.

All new production records are frozen, slotted, deterministically ordered,
credential-free, URL-free, environment-name-free, password-free,
SQL-execution-free, and safe in representation. Safe verifier output omits task
database, login, schema, function, suffix, UUID, PID, host, port, URL, password,
SQL, private path, and container endpoint.

## 18. Delivery

G16F.1 uses direct fast-forward delivery: local feature branch, one material
commit titled `fix: correct migration function-owner authority`, fast-forward of
clean `main`, push of `main`, compact two-file pushed-status correction titled
`docs: record Phase 6G-G16F.1 push status`, and a second push of `main`.

No pull request, remote feature branch, merge commit, force push, tag movement,
Release, asset, or metadata action is authorized. Delivery was authorized, but no
executable tag or Release contract was part of this slice.
