# Phase 6G-G18I — Portfolio-First Scope Rebaseline and Minimal Free-Tier Deployment Preparation

Original G18I status: **prepared, not deployed**. Documentation checked 2026-09-13.
This remains its implementation record and deployment guide, with the bounded
G18J correction below. During G18I, no cloud resource, account connection, mail,
credential access or live source/model request was authorized or performed.
Real source/model call budget remains **0**.
The subsequent [G18J.2 correction](phase_6g_g18j_2_controlled_activation.md) records
the deployed public entry, actual Auth0 signup-navigation rejection and bounded
controlled-account activation adjustment. Its evidence does not close all G18J
cloud acceptance or rewrite the historical preparation record below.

## Phase 6G-G18J - Render Free Shutdown Compatibility Correction

2026-09-13. The actual Render Free Blueprint preview of baseline
`87b715c84a883d0b938daac03edf85675a780831` rejected
`services[0].maxShutdownDelaySeconds` with
`max shutdown delay is not supported for free tier services`.
The author connected the dedicated repository after signing in; the workspace
was Hobby with no card on file and no existing service or Blueprint. Creation
stopped at validation: no service, deployment or application URL existed.

The author approved this bounded correction: omit that unsupported Blueprint
field and set only the Render launcher's Uvicorn request-drain timeout to
25 seconds. The platform's documented default shutdown delay is 30 seconds.
Uvicorn waits for application lifespan shutdown separately; 25 seconds is not
a bound on total cleanup or a guarantee against platform SIGKILL. Original
quiesce, dispatched-work settlement and resource-close ownership remain intact.
[Render shutdown](https://render.com/docs/deploys#graceful-shutdown),
[Blueprint field](https://render.com/docs/blueprint-spec#maxshutdowndelayseconds).

This correction supersedes the original 300-second/280-second preparation
assumptions retained below. It does not turn G18I's historical evidence into
cloud acceptance. Disabled mode, strict ingress, all research barriers, TLS,
identity checks, database schema g17aj0013 and the zero source/model budget
remain unchanged. No frontend, dependency or Environment change is included.

Verification: Ruff format/check passed (408 files); strict mypy src/tests passed
(382 files); focused Render tests passed 54/54; one canonical isolated full
backend run passed 6701/6701 (263.62 seconds, one existing Starlette deprecation
warning). Native disabled startup/PORT/root-404/canonical BFF envelope and
incomplete-auth0 fixed-error exit 2 passed; task-owned children were stopped.
The first native smoke incorrectly expected FastAPI's default detail body and
failed after observing 404. Source review identified the original BFF
not_found envelope; the corrected smoke passed without a production response
change. That failed attempt is retained, not counted as a pass. Windows child
termination does not prove graceful shutdown. Test/cache artifacts are retained.

Frontend, CLI/extension, exclusive-PG, hostile-provider repetition and real
cloud acceptance were not run for this correction; their owners are unchanged.
The required public documentation was reviewed; only this guide needs a scoped
addendum because product/schema/provider contracts are unchanged. Actual
corrected Blueprint admission, Linux deployment, enabled identity/PG binding,
platform shutdown, restart and cold-start remain separate G18J cloud gates.

## Decision and retained responsibilities

The first launch is a noncommercial personal portfolio demo for the author and
a few controlled reviewers. Prefer one Render Free Web Service plus Neon Free,
with the existing Auth0/OIDC/BFF identity implementation. It is not a commercial
SaaS release or a claim of continuous availability. The default local 16/16 and
explicit legacy 30/30 compositions stay unchanged.

Keep search/explicit selection, existing report families and evidence/limitations,
Source → Fact → Claim, own history/reopen/exact downloads/delete, regeneration,
applicable Steam handoff, PostgreSQL transactions/owner isolation and G18F.1/F.2
continuity/settlement. The hosted preparation entry deliberately keeps research
unavailable until a separately approved cost-control change permits it.

| Earlier A-I / 34-row / DA responsibilities | Current interpretation |
| --- | --- |
| Main report workflow, controlled verified access, owner isolation, secret custody, fee control, actual platform compatibility, basic data handling | Required for the capability actually exposed in the demo. |
| Public self-registration/custom mail, AuthDB-4/operator/lifecycle automation, commercial 30-day grace, old-data migration, Terraform/HCP/live roots, three permanent environments, HA/SLA/on-call, full PITR/RPO/RTO, new sources, original commercial Release | Reassess before the corresponding public/commercial operation; not universal demo prerequisites and not passed. |
| Existing data/privacy duties, security defects, historical failed or unrun gates, unknown side effects | Never waived or automatically passed. No old private evidence read; no retention reset. |

G17AK owns retained workflow scope; adopted G17AH security and G16A custody remain.
The old commercial cost floor and Model H complete Minimum are not the current
demo launch gate. Gate2's three nondevelopers/four games becomes a later feedback
target. Generic proof and ProjectPG gain no schedule. Older phase bodies remain
historical authorities for their original operations, not a new implementation grant.

## Bounded reference and compatibility decision

Read-only reference: [airbrb-deploy at the resolved master commit](https://github.com/Josh-Gamer/airbrb-deploy/tree/537bce91ad1b6148fce6752edcb9f48a5104b7c9).
Read deployment.md, backend/vercel.json, backend/api/index.js, backend/src/app.js,
backend/src/service.js, both package manifests and frontend/vercel.json.
It uses separate Vercel frontend/backend entries, an exported Express application,
a frontend SPA rewrite and externally held Upstash JSON state. Borrow managed
hosting, explicit build/entry configuration and external persistence. Do not copy
fixed credentials, authorization/body logging, whole-database snapshot writes or
read-error-to-empty-state behavior. No reference resource or repository was changed;
course-era versions/quotas are not current platform evidence.

The following is the compact gap table issued before code edits, with final
implementation disposition. “Source” means checked-in code/offline evidence;
“Docs” means current official support; “Cloud” remains unexecuted.

| Actual gap | Minimal handling in this slice | Source / Docs support | Later cloud check |
| --- | --- | --- | --- |
| Build/root/PORT/same origin | One native Python service; repository-root protected build; one existing Web factory | Source: recipe and launcher tests. Docs: Python/Node native runtime | Linux install, CA availability, cold start, 512 MB peak RSS |
| Render TLS terminates before HTTP ASGI | Strict default host and fixed HTTPS scheme only at selected Free ingress; never trust forwarded headers | Source: Host/raw_path/client preservation and negative tests. Docs: public TLS termination, no public bound port/private inbound for Free | HTTP redirect, Host/raw_path fidelity, no alternate ingress, spoofed headers cannot affect identity |
| Probe and shutdown | TCP health probe; one worker; 300 s platform shutdown, 280 s Uvicorn grace | Source: original lifespan acquired/closed once. Docs: TCP and bounded deploy shutdown | Cold PG admission, shutdown/kill ambiguity, old/new overlap |
| Neon privileges/TLS | Existing eight capabilities and three SQL-created runtime logins; direct verify-full/CA | Source: original parser/admission/schema unchanged. Docs: SQL roles and managed PG | Actual grants, SECURITY DEFINER ownership, FORCE RLS, SET LOCAL/locks, cold connections |
| Free identity and controlled enrollment | Pre-create database accounts; provider Disable Sign Ups; original verified-password C1 | Source: existing Action/activation/sign-in. Docs: basic database login/email test features | Actual Free tenant entitlement, password marker, verified email and first PG binding |
| Paid-source control | All twelve research/continuation operations return 503 before request-body/provider work | Source: restart-safe launcher barrier, no enable switch | Separate durable spend admission before enabling any paid work |
| Vercel alternative | No alternate deployment configuration | Docs/source comparison below | Would need more entry/bundle/continuity work; not selected |

### Render Free

The current price table lists 512 MB RAM for Free; it does not publish a precise
Free CPU allocation. Do not reuse an old 0.1-CPU assertion as a current guarantee.
Hobby includes 5 GB monthly outbound and 500 standard build minutes; listed
overages are $0.15/GB and $5/1,000 minutes. Confirm the actual workspace billing
screen before future creation. [Render pricing](https://render.com/pricing)

Free services have 750 instance-hours per workspace/month, sleep after 15 idle
minutes, take roughly a minute to wake, and may restart. Their filesystem is
ephemeral, there is no persistent disk or incoming private-network traffic, and
SMTP ports 25/465/587 are blocked. High outbound traffic, including database/API
traffic, can cause suspension under an unpublished threshold. Exhausted bandwidth
or build allowance can bill an attached payment method; without one, service/build
availability is limited instead. Do not add a card, upgrade or use keepalive pings.
Do not choose Render Free Postgres: its database expires after 30 days.
[Free-service limits](https://render.com/docs/free)

Native environments include Python and Node on Debian 12, so no Dockerfile or
second service is needed. Pin Python 3.13.11 (the tested local interpreter) because
the current default 3.14.3 is outside backend's >=3.12,<3.14 contract; pin Node
24.14.1 explicitly. This selects supported versions, not a Linux installation pass.
[Native runtimes](https://render.com/docs/native-runtimes),
[language versions](https://render.com/docs/language-support),
[Python selection](https://render.com/docs/python-version),
[Node selection](https://render.com/docs/node-version)

Render redirects public HTTP to HTTPS, terminates TLS at its load balancer and
forwards HTTP to the service. The bound PORT is not directly public. The new
adapter admits only one exact raw Host equal to the default onrender.com hostname,
and only incoming HTTP ASGI scopes; it changes only scheme to HTTPS. Header/client/
raw_path contents remain unchanged. The default-host Free topology is the trust
boundary; an environment label alone cannot establish it. Custom domains, paid
private ingress, alternate proxies or direct exposure need a new reviewed entry.
Secure Cookies, CSRF, Origin and original raw-path checks remain authoritative.
[Web-service network contract](https://render.com/docs/web-services)

Omit healthCheckPath deliberately: Render's TCP probe avoids sending HTTP into
the protected HTTPS/Host gates and adds no anonymous business health route.
A listening socket is not proof of database or identity readiness.
[Health checks](https://render.com/docs/health-checks)

Render documents request durations up to 100 minutes; that is no application
deadline guarantee. Deployments overlap old/new instances and later signal the
old one; shutdown grace is bounded, with a configurable maximum of 300 seconds.
The recipe uses 300 and Uvicorn 280, leaving platform margin. Original resource
quiesce/drain/close is unchanged. A forced kill can interrupt settlement; inspect
durable history before any explicit new action, never replay an uncertain request.
Process-local rate limits can overlap/reset, and temporary pairing/intents can
vanish on sleep/restart; neither is cumulative spend control.
[Request comparison](https://render.com/docs/render-vs-heroku-comparison),
[deploy lifecycle](https://render.com/docs/deploys)

### Neon Free

Current documentation lists 100 CU-hours/project/month, 0.5 GB storage/project
and 5 GB public egress/project/month. Free suspends idle compute after five
minutes; its short restore history is six hours with a 1 GB change limit and one
manual snapshot. Free needs no payment card and is not an expiring trial.
These limits are not a backup service-level commitment.
[Neon plans](https://neon.com/docs/introduction/plans)

The supported-version page lists PostgreSQL 14 through 18, including 18.6.
Choose 18.6 for the first controlled compatibility check. Managed Neon does not
supply an unrestricted PostgreSQL superuser; standard SQL capability ownership,
membership and SECURITY DEFINER support are a plausible fit, not proof that this
repository's exact admission will pass.
[PostgreSQL compatibility](https://neon.com/docs/reference/compatibility)

Console/API/CLI-created roles receive neon_superuser membership. Use those only
for separately authorized administration; create application logins through SQL.
SQL-created roles receive ordinary defaults, which must still be audited and
restricted. Runtime logins must never inherit neon_superuser or owner roles.
[Role behavior](https://neon.com/docs/manage/roles)

Choose a direct endpoint for this initial single-process service, migration and
backup. PgBouncer transaction pooling changes session behavior and is unnecessary
here. At 0.25 CU Neon lists 104 connections, seven reserved. The existing three
pools permit 5 + 5 overflow each, up to 30/process or nominally 60 during two-process
overlap. That arithmetic is below 97 available connections, not memory/load proof.
Existing pre-ping, 1,800 s recycle and 30 s pool wait stay unchanged. A cold wake
may exceed the existing five-second connection timeout; fail closed and measure
before proposing any adjustment. [Connection pooling](https://neon.com/docs/connect/connection-pooling)

All three server-only SQLAlchemy URLs must use postgresql+psycopg, distinct
logins, the same direct Neon host/port/database, sslmode=verify-full and
connect_timeout=5. The existing finite parser accepts only those two query fields;
do not paste an incompatible provider-generated URI or silently strip parameters.
PGSSLROOTCERT selects /etc/ssl/certs/ca-certificates.crt; validate that file and
hostname verification on the actual Debian runtime. The launcher rejects pooled
hosts and lesser TLS modes. No parser, pool or schema change was justified.
[Secure connections](https://neon.com/docs/connect/connect-securely)

### Why not Vercel in this slice

Vercel FastAPI supports lifespan; claiming otherwise would be incorrect. A
same-origin function plus frontend assets is possible, but needs a different
entry and public-bundle arrangement. Instance-local startup is not a singleton
or cross-request registry guarantee. Existing in-memory pairing/intents make
Render's single long-lived worker a smaller fit; do not implement a queue or
distributed registry just to fit Vercel.
[FastAPI integration](https://vercel.com/docs/frameworks/backend/fastapi)

Hobby Fluid functions have a 300-second maximum, a 4.5 MB request/response limit,
and the standard Python uncompressed bundle limit is 500 MB. The frontend's
600-second wait budget is not proof the backend runs for 600 seconds; the current
model client uses a 30-second timeout with no retries, and workflows can make
multiple calls. No overall <300-second completion proof exists. Historical G18H
synthetic downloads were 21,482-byte Markdown and 53,712-byte JSON, but accepted
research/detail envelopes allow 16 MiB (successful raw report projection is bounded
to 1 MiB). Small observed exports do not establish all allowed requests/responses
fit 4.5 MB. Current dependency/package size on Linux also remains unmeasured.
[Function limits](https://vercel.com/docs/functions/limitations)

## Prospective setup: perform only after explicit resource/deployment approval

1. Confirm the actual Render workspace, Neon project plan and Auth0 tenant are
   Free without attached payment methods, trial expiry or paid add-ons. Stop on
   an upgrade/card requirement; do not attach accounts or resources from Airbrb.
   Choose one dedicated demo database and one ordinary Render Free Web Service.
   A later cloud authorization must name these resources and allowable identity
   tests; it does not automatically authorize source/model requests.
2. Prepare the Neon capabilities and migration below with a separate administrator.
   Preserve g17aj0013, existing schema and all role checks. Record only redacted
   version/privilege/admission results; never paste connection strings into chat.
3. Configure the controlled Auth0 flow below, retaining generation closure.
4. Create the service from repository-root render.yaml only after that approval.
   Its JSON syntax is a valid YAML subset and allows dependency-free inspection.
   Leave Root Directory empty, branch main, plan free, native Python; auto-deploy
   trigger is off. There are no databases, disks, workers, cron jobs or hooks.
   The creation itself may run the first disabled build; it is still a deployment
   action requiring the later approval.
5. Use exactly the checked-in build/start commands. Build installs ./backend
   production dependencies and frontend npm ci --include=dev, then explicitly
   selects protected with empty VITE_GMI_API_BASE. Start uses the absolute
   $PWD/frontend/dist path and python -m game_market_intel.api.render_entry.
   Do not copy a Windows venv, build at runtime or put data/secrets in dist.
   The original descriptor/hash/finite-path admission owns static delivery.
   [Blueprint fields](https://render.com/docs/blueprint-spec)
6. First retain GMI_BFF_MODE=disabled: zero routes and no acquired resources.
   This is process/build admission, not a working authenticated demo. Supply the
   complete server configuration through the platform's server-side environment
   UI only in the later authorized session; then deliberately select auth0 and
   manually deploy. Do not enable auto-deploy on later main pushes.

### Server configuration and role provisioning

Nonsecret topology: GMI_BFF_MODE, GMI_BFF_EXPECTED_ORIGIN (the exact HTTPS default
Render host), GMI_BFF_ISSUER, GMI_BFF_CLIENT_ID, GMI_BFF_CALLBACK_URI (that origin
plus /api/v1/auth/callback), GMI_BFF_CONNECTION_ID, GMI_BFF_CONNECTION_NAME,
GMI_BFF_C1_CLAIM, GMI_BFF_OIDC_ORIGINS and GMI_BFF_REPORT_MODEL.
The issuer/allowed origins must exactly match the existing finite Auth0 profile.
The recipe owns GMI_RENDER_INGRESS, PYTHON_VERSION, NODE_VERSION, PGSSLROOTCERT and
GMI_WEB_BUNDLE_ROOT; Render owns PORT, RENDER and RENDER_EXTERNAL_HOSTNAME.

For this portfolio demo, the author configures the service credentials in the
hosting platform; approved reviewers sign in and use the service without supplying
API keys. This user-confirmed ownership model does not add a user credential
settings page or authorize actual platform/secret configuration in this slice.

Server-only secrets: GMI_BFF_LOGIN_CLIENT_SECRET; GMI_BFF_SESSION_KEYS, GMI_BFF_CSRF_KEYS,
GMI_BFF_TRANSACTION_KEYS, GMI_BFF_PKCE_KEYS, GMI_BFF_AUTH_MUTATION_KEYS;
GMI_BFF_AUTHENTICATED_DATABASE_URL, GMI_BFF_PREAUTH_DATABASE_URL,
GMI_BFF_AUTH_DATABASE_URL; GMI_BFF_IGDB_CLIENT_ID, GMI_BFF_IGDB_CLIENT_SECRET and
GMI_BFF_OPENAI_API_KEY. Follow the exact existing formats/rotation windows in
[G18G's finite configuration](phase_6g_g18g_configured_bff_entry.md).
Even the closed research preparation retains the original complete configuration
requirement; it supplies no fake key or credential default. Resource construction
does not call those providers, and the new barrier prevents research dispatch.
No actual credential is needed for this repository preparation or disabled mode.

Use the existing [capability manifest](../../../backend/src/game_market_intel/storage/postgresql/security_roles.py)
and migrations, not a new provisioning runtime. In a fresh dedicated database:

- An authorized Neon administrator creates the eight NOLOGIN capabilities:
  gmi_schema_owner, gmi_authenticated_runtime, gmi_preauth_runtime,
  gmi_preauth_function_owner, gmi_operator_runtime, gmi_operator_function_owner,
  gmi_auth_runtime and gmi_auth_function_owner. All must have NOSUPERUSER,
  NOCREATEDB, NOCREATEROLE, NOREPLICATION and NOBYPASSRLS.
- Through SQL create distinct authenticated, preauth and auth LOGIN roles with
  those same restrictive attributes, private separately delivered passwords and
  exactly one membership each in the matching *_runtime capability:
  INHERIT TRUE, SET FALSE, ADMIN FALSE. No direct schema/function/table grants,
  extra memberships or inherited administrative capability may leak in.
- Use a separate migration LOGIN, with gmi_schema_owner membership INHERIT FALSE,
  SET TRUE, ADMIN FALSE. Give schema_owner SET TRUE / INHERIT FALSE / ADMIN FALSE
  membership in all three function-owner roles, plus nongrantable CREATE on the
  dedicated database. Never deliver migration/operator credentials to the Web app.
- Bootstrap requires temporary CREATE on that database and public schema for the
  migration login. Run as that login itself: current_user must equal session_user
  at the g16g0003 precondition, and its public.gmi_alembic_version must belong to
  it. Do not set PGOPTIONS/SET ROLE globally. The original migrations perform
  their own ownership transitions and owner/function grants.
- From backend in an authorized admin session with server-only GMI_DATABASE_URL,
  run python -m alembic upgrade g17aj0013, then python -m alembic current.
  Revoke the temporary bootstrap CREATE privileges. Restrict public schema CREATE
  and database TEMPORARY as required by existing admission; in particular auth
  runtime must have no temporary-object privilege. Never migrate on Web startup.
- Inspect pg_roles and pg_auth_members (including inherit_option, set_option,
  admin_option), schema/table/function owners, function search_path and grants,
  RLS/FORCE RLS and transaction-local owner isolation. Existing startup admission
  must pass unchanged for all three actual runtime credentials. A rejection is
  a platform compatibility failure to resolve, not permission to skip checks.

This is a human setup sequence derived from the existing migration/provisioning
contracts, not a tested Neon provisioning script. The destructive exclusive-PG
fixture verifier requires a task-exclusive actual superuser/container inventory;
do not point it at managed Neon or weaken it to obtain a pass. Actual Neon
role creation, migrations, negative cross-owner checks and lock semantics remain
a later cloud gate. No new schema or ProjectPG work is included.

### Controlled Auth0 Free identity

Free pricing advertises up to 25,000 MAU and no-card signup, but that is not proof
every tenant feature is included. Use the default Auth0 domain, one regular Web
application and one database/password connection. Do not add paid password
protection, a custom domain, Resend or custom SMTP.
[Auth0 pricing](https://auth0.com/pricing)

An authorized author pre-creates only the approved demo accounts and delivers
credentials privately. Enable the database connection's provider-level
Disable Sign Ups control; verify public signup endpoints are actually closed.
Hiding the React button is insufficient. Disable unselected identity connections.
[Database signup control](https://auth0.com/docs/authenticate/database-connections/passwordless-authentication-for-db-connect)

Complete real email verification via the trusted identity flow; never manually
set email_verified to claim a passed test. The built-in email provider is for
development/testing only (ten emails/minute), suitable only within an explicitly
controlled test acceptance, not public production mail.
[Email verification](https://auth0.com/docs/manage-users/user-accounts/verify-emails),
[built-in email limitations](https://auth0.com/docs/customize/email),
[email provider scope](https://auth0.com/docs/customize/email/smtp-email-providers)

Render the existing backend/tools/auth0_post_login_action.py profile-bound Action,
using actual approved public profile values only in that later session; the bare
.cjs template is not a deployable Action. Keep its client/connection/strategy,
verified-email and authentication.methods password checks, exact C1 claim,
issuer/sub, signature, state/nonce/PKCE, opaque Secure Cookie and CSRF.
Confirm the actual Free tenant permits this post-login Action and supplies the
required password-authentication signal.
[Post-login event](https://auth0.com/docs/actions/reference/post-login/post-login-event-object),
[Action limits](https://auth0.com/docs/customize/actions/limitations)

Pre-creating an Auth0 user does not create a PG identity binding. The existing
BFF sign_up intent owns first verified activation, whereas sign_in requires the
existing binding. With provider signup disabled, cloud acceptance must prove that
the initial activation intent can authenticate the pre-created account despite
screen_hint=signup. Do not create a shared owner or insert a binding by hand.
If the provider blocks that flow, the only proposed follow-up is a bounded
controlled-account first-activation navigation adjustment; no second auth system
or paid upgrade is authorized here. This pending provider behavior does not
block disabled-mode repository preparation.

### Costs, retained data, stop and recovery

This launcher always blocks search, model generation, regeneration intents,
pairing and submit paths before they can acquire research work. The server-side
503 barrier survives restarts and old/new overlap; it has no environment bypass.
A later enabling slice must name eligible accounts, enforce durable cumulative
admission/reservations across process restarts, include an operator kill switch
and handle uncertain submissions without automatic retries. An alert or
process-local limiter is not a hard total-dollar limit. Do not remove this
barrier merely because API keys exist. Model charges are separate from hosting.

Use only author-owned synthetic reports for initial platform tests. Store committed
reports and account state only in Neon; temporary Render storage is disposable.
Keys remain separately retained server-side across restart; never regenerate
long-term keyrings as a startup convenience. Tell reviewers about sleep, low
concurrency, maintenance interruptions and lost temporary intents before use.

Basic human-operated data procedure, to rehearse before other people's persistent
private data is accepted:

1. Export each own saved report through the existing authenticated Markdown/JSON
   download path; record byte counts and SHA-256 locally. Exported files are
   snapshots and cannot be revoked by later deletion.
2. Delete reports through the original owner-bound confirmation path; verify they
   disappear from own list/read/download and remain inaccessible to another owner.
   This is not account erasure, backup deletion or guaranteed physical byte purge.
3. With generation closed and changes paused, take a direct-connection PostgreSQL
   custom-format dump using the PostgreSQL 18 pg_dump tool from a separately
   approved, adequately privileged backup session. Use a private libpq service/
   password file, not credentials in shell arguments; use verify-full/CA.
   Schema-owner FORCE RLS can prevent a complete dump: a row-security or
   permission error is a failed backup, never permission to disable FORCE RLS.
   Confirm table/owner counts and encrypted local custody. The existing
   unrestricted-superuser fixture cannot certify the managed backup principal.
4. Restore with PostgreSQL 18 pg_restore --exit-on-error into a fresh isolated
   dedicated test database with the same required capability ownership and
   memberships. Verify g17aj0013, role admission, report hashes and cross-owner
   denial before declaring backup usable. This is a manual rehearsal, no RPO/RTO
   or zero-loss promise. Neon short history alone is insufficient.
5. The initial demo's deletion fallback is full disposal of the dedicated test
   dataset, not an unimplemented per-account erasure promise: export requested
   own reports, stop/suspend the demo, revoke access, and under explicit owner
   approval delete that dedicated Neon project/branches/snapshots and the
   corresponding demo Auth0 users; securely remove author-controlled dumps and
   test exports, record completion and provider-side retention limits. Recreate
   only under new resource authority. Explain this whole-demo reset policy and
   obtain participant agreement before accepting reviewer data. If preserving
   other users' data is required, first approve and test a scoped deletion path.
   Do not claim the current report-delete endpoint erases identities or provider
   backups. Prior project/private-evidence retention contracts remain untouched.

At any failed cloud gate, keep generation closed and suspend the service or
redeploy disabled mode. Suspending also stops the old process; changing an
environment variable alone is not an instantaneous kill. For rollback choose
only an already accepted revision with this cost barrier and compatible schema;
never fall back to the unauthenticated local factory or an older unguarded
launcher. Do not automatically downgrade the database. An interrupted request
may already have saved; inspect durable history before deciding on a new action.

## Repository verification and delivery boundary

Material paths: render.yaml; backend/src/game_market_intel/api/render_entry.py;
backend/tests/unit/test_render_entry.py; this guide; AGENTS.md; README.md;
backend/README.md; frontend/README.md; docs/architecture.md;
docs/project-positioning.md. No frontend production/test configuration, schema,
lockfile, Environment, workflow or historical phase body changes.
Only PROJECT_HANDOFF.md and docs/history/milestone_history.md belong to the later
compact status commit.

Local verification uses the existing qualified worktree Python 3.13.11 and installed
frontend dependencies; no dependency reinstall. Final Python gates use distinct
children of a dynamically resolved external GUID temp root after exact write,
read-back and cleanup probes; clean and hostile suites run serially.

| Gate | Observed result |
| --- | --- |
| Backend Ruff check / format check, full backend scope | Passed; 408 files formatted. |
| Full strict mypy src tests, fresh external cache | Passed; 382 source files. |
| Focused Render/Web/config/resources/auth/session/history | 410 passed, 8.87 s. |
| Clean full backend, canonical external temp boundary | 6,701 passed, 274.87 s. |
| Hostile synthetic-provider full backend | 6,701 passed, 274.58 s; offline guards intact. |
| Frontend reports-project profile + Web-bundle tests | 45 passed across two files; 1.46 s; process preflight clean. |
| Explicit protected build and original Python bundle loader | TypeScript/Vite passed; six public files, 733,795 bytes, largest 659,066; descriptor and hashes admitted. |
| Native disabled installed module / incomplete auth0 | Real child startup and loopback 404; incomplete mode exit 2 with fixed error. Owned child stopped; native graceful shutdown not asserted. |
| New configuration/encoding/links/scope | One free, disabled, manual-deploy service; exact ten material paths; UTF-8 without BOM/LF; guide local links valid. |

One existing Starlette/AnyIO deprecation warning remains in Python tests; Vite's
existing >500 kB chunk warning remains. The first new focused run had 53 passes
and one wrong anonymous-status expectation: retain missing-Origin 403 and add
same-origin anonymous 401. Two test typing errors were corrected without weakening
production or assertions. Earlier passing runs before the final external-temp
protocol and initial locator/format/read-surface failures are not substitutes for
the canonical results above. No test-runner retry, skipped assertion, test-budget
increase or existing production-timeout adjustment was used.

Full frontend reports/legacy/all, extension, canonical CLI matrix, exclusive PG,
real Chrome/200%/Send, new certificates, Linux build/runtime and real Render/Neon/
Auth0/provider acceptance were NOT RUN in this slice. The unchanged frontend
source/configuration required build/profile coverage, not a new full frontend
claim. Actual cloud RSS/cold start, ingress, grants/locks, identity enrollment,
backup/restore/deletion and fee admission remain future gates. Source/document
support is not a pass on those gates. Retain ignored build output, test caches and
external synthetic test/log artifacts; no temporary service or credential remains.
Walkthrough and both report samples were reviewed unchanged because their local
workflow, schema and synthetic disclosures are unchanged.

No deployment signal was found in tracked configuration, non-sample native Git
hooks, or GitHub B check-runs/statuses/workflow runs (all zero). Administration-only
hook inventory was not available through the connector; this is not an exhaustive
inspection of external accounts. The new Blueprint disables automatic deployment.
An initial restricted HTTPS Git connect attempt failed; generic proxy, Git-specific
proxy/SSH environment names were unset in Process/User/Machine, and Git system/
global/local proxy queries had no matching configuration. DNS returned an address,
which did not establish a DNS cause. The supported host execution path succeeded
without a proxy override, transport switch or persistent change. That failed
attempt is excluded; native/direct/GitHub authority is checked again for delivery.
No repository, Windows, Git, Clash, DNS or Environment persistence or provider
permission resulted from this execution-surface recovery.

Delivery follows exactly direct fast-forward B → M → S.
B is 5febdce0e0179b93598de7e823b0409aada0dcf6, title
docs: record Phase 6G-G18H push status, tree
adbdb33b2869348fae9edfcb89c53e41613463ad, sole parent
8da4ef92ac5a57aa404e2ec31102178e03646cf8.
The local feature is codex/phase-6g-g18i-portfolio-free-deploy.
M title: feat: prepare free-tier portfolio deployment.
S title: docs: record Phase 6G-G18I push status.
Only main is pushed, with native/direct/GitHub read-back after each push; feature
remains M. Final commit identities live in the status records rather than a
self-referential material record. No PR, remote feature, tag, Release or cloud
deployment is part of this delivery.

Stop after independent review of this prepared result and a separate explicit
free-resource/deployment authorization. The historical G18H full-frontend outcome
(1,070 passed / five wait failures, followed by five focused passes, full NOT RERUN)
remains historical evidence; this slice cannot relabel it a new full pass.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
