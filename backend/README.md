# Python backend workspace

This directory owns the Game Market Intelligence Agent Python modular monolith,
its FastAPI wrapper, and its CLI. The repository-root README remains the public
product entrance.

Run normal Python installation, CLI, FastAPI, and verification commands from
this directory. The editable development environment lives at `.venv/`, and an
optional local configuration file would live at `.env` beside the tracked
`.env.example` sample.

Start the module application without a local environment file to read only the
current backend process environment:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

To use this directory's optional `.env`, opt in explicitly:

```powershell
python -m uvicorn `
  game_market_intel.api.app:app `
  --reload `
  --env-file .env
```

The application factory does not automatically load `.env`. The file is ignored by
Git and must not be committed or displayed. IGDB client ID and secret settings must
come from the same Twitch application; OpenAI, Project Records, and Report History
remain independently configured. Uvicorn defaults to port 8000. If another local
process owns it, use an available loopback port and set
`VITE_GMI_BACKEND_ORIGIN` in the frontend process to that same origin.

The current local runtime still requires no PostgreSQL. `GMI_DATABASE_URL` is an
optional backend-only secret setting and is not consumed by current product
composition. G16B exposes the reusable synchronous SQLAlchemy and Alembic
foundation. G16C adds exactly four relational account-foundation tables: users,
external identities,
invitations, and application sessions. G16D adds internal immutable persistence
records, repository protocols, synchronous PostgreSQL adapters, safe database-
error translation, and one explicit one-Session unit of work over those unchanged
tables. G16F adds backend infrastructure only: a credential-free capability-role
manifest, distinct caller-owned authenticated/pre-auth/operator Engine and
Session-family wrappers, a transaction-local owner-context setter, restricted
owner-bound authenticated facades and unit of work, and a pre-auth function-only
interface. The authenticated unit of work excludes invitations, pre-auth lookup,
create, and administrative methods. Caller code must supply distinct Engines for
the three Session families; constructing the factories opens no connection.
Role provisioning exists only in the task-owned real-database verifier, while
production deployment roles and grants remain deployment/IaC responsibility.
G16F.1 extends that credential-free manifest with two stable owner-role `SET`
chains: `gmi_schema_owner` may select each dedicated pre-auth/operator function-
owner role with `INHERIT FALSE`, `SET TRUE`, and `ADMIN FALSE`. The environment
migration login still has only one direct owner membership, to
`gmi_schema_owner`; request roles have no direct or indirect owner-role `SET`
path. Deployment/IaC remains responsible for granting database `CREATE` to the
schema owner.

G16G advances the one linear Alembic graph to root `g16b0001`, head `g16g0003`,
and three revisions while retaining exactly four business tables. The migration
LOGIN owns `public.gmi_alembic_version`; `gmi_schema_owner` owns schema `gmi` and
the four account tables. The security revision aligns historical ownership,
grants exact version-table DML needed by the one-transaction Alembic lifecycle,
installs exact schema/table/column privileges, enables and forces RLS on all four
tables, creates nine policies, and creates three lookup-only pre-auth projection
functions under `gmi_preauth_function_owner`. Roles and environment-login
memberships remain deployment/IaC provisioned; Alembic creates no role or
credential.

`PostgresqlPreAuthResolver` calls only those exact functions, and
`PostgresqlPreAuthPersistenceUnitOfWork` owns one explicit read-only transaction
that is always rolled back. Returned projections are stored lookup data only;
they do not authenticate a caller or accept invitation, session, or user
lifecycle state. Authenticated, pre-auth, and operator Engines/pools remain
distinct, caller-owned, and uncomposed. No operator function exists.

The current application still does not consume PostgreSQL. Current FastAPI
constructs no Engine, Session, security factory, or UoW; startup remains
database-free and never runs migrations. Missing `GMI_DATABASE_URL` still permits
startup, and an unreachable value causes no connection attempt. Migration
commands must be invoked explicitly from this backend workspace. The real
foundation verifier reads only `GMI_TEST_DATABASE_URL` from its process
environment. Docker remains optional verification infrastructure only. Database
URLs must never be placed on command lines or printed.

When the optional backend-only `GMI_REPORT_HISTORY_ROOT` is configured, G12.4B
adds four `Cache-Control: no-store` same-scope regeneration operations under
`/api/research-reports`: v2 parent intent creation, one direct-run endpoint, and
dedicated Steam Store profile/player-feedback WebExtension re-handoff endpoints.
The browser never supplies or receives the history root. Intent and pairing state
is process-memory-only, expires after ten minutes, and is lost on app restart.
Metadata-v1 detail remains readable but cannot create a regeneration intent.

Checked-in examples, research-report fixtures, sample inputs, and format-only
templates live under `data/`. Backend diagnostics live under `tools/`.

The React application and Chrome/Edge WebExtension remain independent sibling
workspaces at `../frontend/` and `../webextension/`.

Maintenance.6 creates this explicit Python build/workspace boundary. It does not
implement Docker, deployment, production hosting, or a service split. The wheel
continues to package `game_market_intel`; external checked-in `data/` portability
for wheel-only installs remains a later package-design consideration.
