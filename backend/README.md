# Python backend workspace

This directory owns the Game Market Intelligence Agent Python modular monolith,
its FastAPI wrapper, and its CLI. The repository-root README is the public
product entrance.

## Phase 6G — R5 research sessions and adopted V2

The [implementation and acceptance record](../docs/contracts/identity/phase_6g_r5_session_usability_implementation.md)
owns post-lock idle/absolute admission, purpose-bound recent-auth intents and
direct own-session revocation. Unconfigured defaults retain V1 compatibility;
production has separately adopted V2/required and the schema chain through r5ae0025.
See the [adopted runtime baseline](../docs/project/runtime-baseline.md) for exact
observation dates,30m idle/4h absolute and continuing security limits. Joint
research remains closed. Additive r5su0021 follows r4jg0020; installation never
transitions the global policy automatically.
The finite operator transition requires exact catalog/configuration, a closed and
drained ledger, and a separate production authorization.

The [independent revalidation continuation](../docs/contracts/reports/phase_6g_r5_independent_revalidation.md)
adds r5ir0022 and its four original optional `GMI_BFF_PASSWORD_REVALIDATION_*` inputs,
an independently admitted function-only LOGIN and atomic V2/required-check adoption.
Its unconfigured default is disabled; no optional secret is read on an incompatible
old schema. The current adopted required service is not that unconfigured default.
Run `python -m tools.verification.password_revalidation_postgresql --container
<task-container> --output <new-absolute-external-directory>` against a fresh
task-labelled loopback postgres:18.6 container. This verifier establishes canonical
offline isolation, checks old active V1 before migration, then exercises exact
catalogs, concurrent checks, real BFF/source/cost owners and C17 submit.

The [account-preserving domain migration](../docs/project/auth0-account-domain-migration.md)
adds the optional `GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER` setting for a
canonical default Auth0 tenant origin. With a custom identity issuer, Management
token/API traffic stays on that separately pinned tenant. Explicit r5ic0031
migrates existing identity bindings and revokes old sessions without changing
account UUIDs, report originals or SC3. Never run it on a populated database
without its exact reviewed inventory and quiescence plan. Synthetic acceptance:
`python -m tools.verification.issuer_cutover_pg --container <fresh-task-container>
--output <new-absolute-external-directory>`. Production cutover requires the
record's separate credential window and acceptance.

Run the original guarded session verification from this workspace:
`python -m tools.verification.research_session_offline --container <task-container> --output <new-absolute-external-directory>`.
Use a fresh task-labelled loopback postgres:18.6 instance. The launcher establishes
the offline environment before imports; its real BFF/PG and signed mock OIDC
evidence does not authorize live provider, source or model calls.

## Native private game identities

The native-source profile supports verified Wikidata/Steam entry and independent
OpenCritic/ITAD collection by exact provider IDs. Explicit r4ni0032 advances
r5ic0031 to SC4 without rewriting existing account/report/allowance rows.
It is not a startup migration. Run
`python -m tools.verification.native_identity_pg --container <fresh-task-container>
--output <new-absolute-external-directory>` from this workspace for isolated
PostgreSQL18.6 migration/catalog and actual BFF preparation, confirmation,
generation, save/reopen and owner/session-denial checks with synthetic providers.
The [primary record](../docs/project/research-experience-backlog.md#item19--native-entry-and-independent-collection)
owns limits and failures; the runtime baseline owns production adoption.

## Phase 6G — R4 joint game evidence (protected, default closed)

The [joint implementation](../docs/contracts/reports/phase_6g_r4_joint_report_implementation.md)
adds the separate fourteen-section `joint_game_evidence` family. Existing
collectors feed one bounded merge and two model stages; ordinary source failures
retain substantive remaining evidence. Dedicated PG18.6 verification is
`python -m tools.verification.joint_postgresql --container <task-container> --output <new-external-directory>`.
It requires a fresh task-labelled loopback postgres:18.6 container, synthetic
principals and no live keys; see the verifier's explicit validation.

Additive r4jg0020 has no startup migration or default grant. The implementation
record owns the exact operator transaction, finite JSON/key settings, default-off
compatibility, source/model budgets and closed forward-repair boundary. It grants
no production migration, source activation or live report permission.

## Preserved R4 OpenCritic critic evidence (protected, default closed)

[Read contract and acceptance](../docs/contracts/sources/phase_6g_r4_opencritic_critic_evidence.md)
adds `igdb_opencritic_critic_evidence` through existing Generate/history/export.
`GMI_BFF_RESEARCH_MODE=opencritic_selected` requires strict numeric-capable JSON
`GMI_BFF_RESEARCH_OPENCRITIC` (<=4096 UTF-8 bytes), an exact finite author/game
profile and the current GPT-6 policy. `GMI_BFF_OPENCRITIC_API_KEY` is an author
server-side secret, deferred until compatible r4oc0019 admission. Disabled or
r1lm0018 composition never reads it or constructs a source client; missing key
constructs none. This guide grants no production configuration or migration.

Synthetic acceptance uses the worktree-owned interpreter with
`-m tools.verification.opencritic_postgresql` with `--container <exact-task-container>`
and `--output <new-external-directory>` against an empty labeled task-owned loopback
PG18.6 cluster. The verifier creates synthetic roles/data and runs actual BFF,
publication, R5 and export owners. It must never target production. The phase
record owns request bounds, two SDK MockTransport stages and the18 accepted gates.

## Phase 6G — R5 password/session safety

The [earlier live acceptance](../docs/contracts/identity/phase_6g_r5_password_session_safety.md#2026-09-23-utc--private-production-wiring-and-bounded-live-acceptance)
recorded active `r5-fresh-auth-300-v1`, its independent Action/receiver and then-current
r1lm0018 schema. Later V2/required, capacity and account-error adoption supersede
that deployment snapshot only; see the [runtime baseline](../docs/project/runtime-baseline.md).
Preserve applicable security and data constraints. The original migration
initialized r5ps0017 inactive; a wholly unconfigured deployment can still default
`GMI_BFF_PASSWORD_RECOVERY_MODE=disabled`, but this is not the current production
state or a safe rollback. Startup never migrates or activates the policy.

Focused offline feedback uses `.venv/Scripts/python.exe -m pytest` on the
`test_password_*.py` and business-session/publication tests. Real JS parity executes
the checked-in artifact with synthetic event/key/transports. Exclusive PG18.6
acceptance uses `python -m tools.verification.password_session_postgresql` with
`--container` and a new repository-external `--output` directory. It requires an
empty, labeled task-owned loopback cluster and creates synthetic roles/data;
never point it at production. The phase record owns the 34 accepted gates.

`tools.password_change_receipt.inspect_receipt` accepts only an admitted connection
factory and exact delivery UUID/digest; it exposes no env/DSN/list/mutation.
Future use needs its own bounded operational permission. Frontend synthetic smoke
files are verification-only, use actual account components with injected transport,
and confer no Auth0/BFF/TLS acceptance.

## Phase 6G — R4 ITAD price snapshot (protected only)

[Contract and bounded acceptance](../docs/contracts/sources/phase_6g_r4_itad_price_snapshot.md)
adds `igdb_itad_price_snapshot` through the existing protected BFF/React path.
At that ITAD checkpoint the old seven local/CLI paths were unchanged. Later
[backend retirement](../docs/project/legacy-backend-retirement.md) preserves formal
report commands and retires exclusive legacy generation. ITAD configuration names:
`GMI_BFF_RESEARCH_MODE=itad_price_selected`,
`GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT` (strict JSON <=4096 UTF-8 bytes) and
`GMI_BFF_ITAD_API_KEY` (author server-side SecretStr, never VITE/query/log/export).
The original offline acceptance used only a synthetic key. Personal permission
is user-confirmed; actual account/quota and live results have separate bounded
[evidence](../docs/contracts/sources/phase_6g_r4_live_itad_price_snapshot.md). This guide grants no
production activation authority.

The protected UI uses one Generate report action and POST
`/api/v1/research-reports/available-sources`. The server selects an existing family
from the unchanged owner/profile/selection gates. Optional ITAD absence or finite
availability failure retains one IGDB report with a saved missing-price limitation;
identity, malformed data, permissions, cost and capacity still fail closed.
The strict ITAD endpoint retains its original no-price error contract. Supplier
quote age beyond seven days now produces a warning, not expiry; exact values,
actual expiry, future-date and integrity checks remain.

Synthetic profile structure (all identity and numeric selectors are strings):
```json
{
  "owner": "00000000-0000-4000-8000-000000000001",
  "start": "2026-09-19T06:00:00Z",
  "end": "2026-09-19T06:30:00Z",
  "policy": "r3-hades-igdb-luna-2026-09-15-v1",
  "query": "Synthetic Quest",
  "language": "en",
  "igdb": {"id": "1942", "title": "Synthetic Quest", "revision": "1"},
  "steam_app_id": "1145360",
  "country": "US",
  "shops": ["61", "35"],
  "platform": "Windows",
  "vouchers": "false",
  "contract": "selected_igdb_itad_price_snapshot_v1"
}
```
That R4 acceptance used `GMI_BFF_REPORT_MODEL=gpt-5.6-luna` historically.
Future execution uses `gpt-6-luna` after the separately controlled
[R1/R4 migration](../docs/contracts/operations/phase_6g_gpt6_luna_migration.md); protected
configuration/ledger requirements remain. Other source profiles cannot be mixed. Window <=one hour,
single in-flight and two process-local attempts; this is not durable across boots.
A future live run must not auto-resume across restart. Country/shops/base URL/
bounds are not client options; no BYOK/user OAuth/background refresh.

[R4 saved-parent admission](../docs/contracts/reports/phase_6g_r4_saved_parent_child_admission.md)
adds one optional object to that same strict JSON profile:
`"saved_parent": {"report_id": "report-0123456789ab", "scope_sha256": "<64 lowercase hex>", "json_sha256": "<64 lowercase hex>", "markdown_sha256": "<64 lowercase hex>"}`.
These are synthetic placeholders, not runnable hashes or live configuration.
All four fields are required when the object is present; no extra fields or null.
The author selects one verified active metadata2/lineage2 initial ITAD root.
Its actual regeneration scope hash, original artifact hashes, exact selected
identity and immutable descriptor are rechecked at intent creation and run.
Owner/current session, finite current window, source/cost and capacity gates
remain. The root may predate this window; generated <= saved <= current UTC is
required. Without this object, only the current resource graph's confirmed
owner/session/window receipt admits the root; restart never reconstructs it.
The new grant permits one execution attempt per resource graph across intents
and sessions, consumed under a lock before direct dispatch and never refunded.
It is not a durable ledger: another boot with the same configuration recreates
an unused grant. Future real work must stop on boot change and require a new
author decision/window. Same-scope children keep the strict ITAD family and never
fall back to the unified entry's optional-source behavior. No free-text refinement,
new route, client grant input, schema change or production activation is added.

Keep research closed when ITAD is unused. Closed/unconfigured/missing-key or
old-schema startup creates no ITAD client. New code supports exact old
`r4ad0015` catalog for auth/old history with ITAD unavailable before work.
New `r4it0016` extends only operation/family and outer-contract CHECKs.
Startup never migrates, seeds or grants. Unknown/partial catalogs fail closed.
The task PG18.6 verifier exercised old/new closed, new enabled, original exports,
owner isolation, fees/capacity and safe rollback. The separately approved
[production migration](../docs/contracts/sources/phase_6g_r4_itad_production_migration.md) subsequently
verified r4it0016 and finite data preservation. New exact owner-export/disablement readers accept
r4it0016; older binary compatibility with new schema is NOT RUN.

Downgrade checks **every** row, including retired/user-deleted/tombstones; any
ITAD record blocks reduction to old CHECKs. Do not delete/relabel rows to roll
back. Empty-new-family rollback was verified only in the task synthetic database.
Runtime gains no DDL/grants/RLS expansion. The unified report entry brings the
protected route count to27 at that checkpoint. R5 adds one finite capability
read for28 enabled/zero disabled at that checkpoint. The later R5 session-intent
path gives29, or30 with the separately configured receiver; disabled remains zero.
Historical25/26/27/28 counts retain their original scope.

## Earlier R4 author-assisted account disablement

The local single-owner `tools.account_disablement` entry atomically disables a
normal account, revokes every retained unrevoked session and closes existing owner
cost eligibility while preserving reports, identities and financial state. It has
no public Web route or bulk/enable/delete option. Use a separately authorized
private request and secure operator password entry from this worktree's backend:

```powershell
& .\.venv\Scripts\python.exe -m tools.account_disablement disable --request C:\Private\GMI\disable.json
& .\.venv\Scripts\python.exe -m tools.account_disablement inspect --request C:\Private\GMI\disable.json
```

The example path is synthetic. [Request format, outcomes and acceptance](../docs/contracts/identity/phase_6g_r4_account_disablement.md)
explain the exact operator role, finite window, 10,000-session bound, commit
uncertainty and explicit read-only inspection. Production migration and real
account operations are separate. This is not Auth0 logout, deletion or erasure of
previous downloads. The new `r4ad0015` head has sole predecessor `g18m0014`;
ordinary startup retains the exact old profile, while this CLI returns
`schema_not_ready` there. Startup never migrates, grants or seeds. New-schema owner
exports include the retained disablement audit category and actual revision.

## Author-assisted owner data export

`tools.account_export` is the local, single-owner retained GMI data export tool.
It requires an explicit private request, secure password input, a separately
approved complete reader and local Windows NTFS custody. It creates a plaintext
ZIP with safe projections, original report bytes and a custody/integrity manifest.
It grants no production access, self-service Web route or deletion authority.
See [R4 usage and bounded acceptance](../docs/r4_owner_data_export.md) for the exact
request format, command, limits, exclusions and future real-run prerequisites.

The [G18F candidate](../docs/contracts/reports/phase_6g_g18f_react_protected_reports.md) supplies a
bounded native-acceptance resource owner in
`tools.verification.g18f_protected_workflow`; it is not a production launcher.
`--tls-probe` creates a fresh one-day localhost/loopback-constrained public root
and server certificate. Root private material is never persisted; server private
material stays only in the task-owned ignored run directory. Trust installation
and its cleanup require the task's explicit authority. The probe alone proves
no BFF, account, report or browser-workflow acceptance.

With an explicitly supplied fresh task `GMI_TEST_DATABASE_URL` and
`GMI_G18F_TLS_DIRECTORY`, the separately approved `--native` mode reuses the
canonical PostgreSQL verifier's actual BFF/auth/history/research/continuation
resource graph. It serves the protected React build on
`https://g18f.localhost:8443`, plus the checked-in Steam fixture on loopback
HTTP4179. The synthetic authorization page uses the original BFF state/PKCE/
callback/session flow; it never issues a session cookie itself. No actual
Auth0, source or model endpoint is called. The existing no-argument
`tools.verification.postgresql_foundation` remains the canonical PG gate.

The native owner admits bounded local fixture actions for at most one hour;
an explicit `stop-native` file inside that run directory ends the native
interval and lets the remaining canonical checks and owned cleanup complete.
Access logs and proxy-header trust are disabled. A ready-server message is not
an acceptance result. Original BFF 0/13, 0/19 and 0/25 contracts and every
production handler/schema/RLS/grant remain unchanged. Bounded G18F native
acceptance and final canonical-PG cleanup passed; consult the phase record for
the exact task-resource and browser evidence boundaries before execution.
Production activation and independent closure/readiness remain separate.

Run normal Python installation, CLI, FastAPI, and verification commands from
this directory. The editable development environment lives at `.venv/`, and an
optional local configuration file would live at `.env` beside the tracked
`.env.example` sample.

The default module/factory registers exactly 16 automatic-report operations and
16 health capabilities under [G17AK](../docs/contracts/reports/phase_6g_g17ak_v1_report_only_cutover.md).
It reads no Project data, even when the existing Project root setting is present.
The default application remains local and filesystem-backed, without accounts
or PG composition. Start that default entry without a local environment file to
read only the current backend process environment:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

The legacy workbench and its analysis/capture commands are retired. For explicitly
authorized access to existing local Project/D1 data only, configure the exact
existing root through the process's GMI_PROJECT_STORAGE_ROOT and run:

```powershell
& .\.venv\Scripts\python.exe -m uvicorn `
  game_market_intel.api.local_data_app:create_local_data_app `
  --factory --host 127.0.0.1
```

This maintenance factory exposes health, Project list/show, exact run decision-context
read, and Project delete: five operations/four data capabilities. No configured root
returns503; startup does not scan data or construct providers. Record replies are
no-store. Bind only to loopback; this is not an authenticated hosted product.
CLI `projects list/show/delete --project-storage-root <explicit-root>` also remains.
Private D1 JSON can be read through the exact decision-context endpoint; no new owner
ZIP/export format is introduced. Deletion includes private sidecars, while original
inputs and separate exported files remain. The default formal app mounts none of
these routes. See [backend retirement](../docs/project/legacy-backend-retirement.md).

For ordinary backend configuration, using
this directory's optional `.env` requires explicit opt-in:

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

## Configured protected BFF entry

[G18G](../docs/contracts/operations/phase_6g_g18g_configured_bff_entry.md) adds the separate formal
factory `game_market_intel.api.protected_app:create_protected_app`. Missing mode
or literal `GMI_BFF_MODE=disabled` registers zero routes and acquires no clients
or pools. `GMI_BFF_MODE=auth0` requires every field in the phase record's finite
22-key table; invalid or incomplete configuration fails closed. An explicit
Python input mapping never supplements missing fields from the environment.
The loader reads no `.env`, generates no long-term keys, and has no legacy
settings aliases. Keep credentials and complete JSON keyrings out of command
arguments and logs; the actual deployment secret-delivery contract is separate.

From this backend directory, the installed Uvicorn factory recipe is:

```powershell
& .\.venv\Scripts\python.exe -m uvicorn `
  game_market_intel.api.protected_app:create_protected_app `
  --factory --host 127.0.0.1 --workers 1 --lifespan on `
  --no-access-log --no-proxy-headers --log-level info
```

Use a controlled supervisor environment with no implicit `UVICORN_*` overrides,
particularly reload, environment-file or logging configuration. Do not add
`--reload` or `--env-file`; explicit workers=1 overrides `WEB_CONCURRENCY`.
The recipe was checked against installed Uvicorn 0.52.4, including a real
loopback disabled-mode startup/shutdown and closed failure for incomplete
`auth0` configuration. Plain loopback HTTP is a process smoke/internal binding;
it does not serve an enabled protected browser workflow. That workflow requires
separately selected HTTPS termination, same-origin protected React hosting and
callback routing while preserving Secure cookies and request-origin checks.
No reverse-proxy trust, TLS deployment, certificate installation or public
hosting is configured here. Access-log suppression does not prove protection
of upstream callback/proxy logs. Single-worker operation is this slice's
validated contract; distributed admission, rolling restart and cross-process
continuation ownership remain separate work.

Complete enabled configuration composes three separately owned authenticated,
pre-auth and auth PostgreSQL Engine/pool families, performs read-only startup
role/object admission, then builds the existing auth/history/research and
continuation services. It preserves exactly 25 protected BFF routes and the
existing quiesce/drain/close lifecycle. Startup does not provision roles, migrate
schemas, or issue source/model/OIDC requests. The three explicit
`GMI_BFF_*_DATABASE_URL` fields identify distinct login roles in one database;
`GMI_DATABASE_URL` does not supply or override them. Five distinct typed keyring
formats retain their original rotation/time-window contracts. A restart uses
the externally retained keys and PG state; in-memory continuation intents are
lost and fail closed.

## Same-origin protected Web entry

[G18H](../docs/contracts/operations/phase_6g_g18h_protected_web_delivery.md) adds
`game_market_intel.api.protected_web_app:create_protected_web_app`.
Use that target with the same factory/lifespan/single-worker/logging options
above and explicitly selected trusted HTTPS termination. For direct Uvicorn TLS,
use the selected certificate/key paths with `--ssl-certfile`/`--ssl-keyfile`;
the resulting HTTPS host and port must exactly match `GMI_BFF_EXPECTED_ORIGIN`.
This recipe creates no certificate or trust and enables no proxy-header trust.

Web configuration adds only `GMI_WEB_BUNDLE_ROOT`: an explicit absolute path
to a complete output from this repository's protected frontend build.
Do not pass secrets on the command line. An explicit input mapping is a single
snapshot of the 22 BFF fields plus this path, without ambient supplementation.
Disabled mode reads no bundle and registers neither business nor static routes.

Startup validates the closed build descriptor, profile/HTML marker, eager/lazy
dependency closure, file types/paths, sizes and SHA256 before entering the
original BFF lifespan. Missing/local/mixed/tampered/unknown/reparse-linked
outputs fail with a fixed error. No nearby-output search, build/download,
runtime HTML rewriting or anonymous fallback occurs.

R6 admits public GET/HEAD shells for `/`, `/research`, `/library`, `/account`,
`/methodology` and the strict `/reports/report-[0-9a-f]{12}` shape. The shell
contains no private report. Eight fixed brand/manifest aliases and the closed
hashed asset graph include verified PNG/ICO/SVG and self-hosted WOFF resources.
There is no arbitrary SPA fallback, directory listing or public descriptor.
Only admitted content-hashed assets receive the existing public cache policy;
shells and stable aliases remain no-store, with fixed MIME/length, nosniff and
same-origin referrer policy. No personalized bytes or Set-Cookie are added.
The separate report presentation POST requires existing session/CSRF/owner checks,
exact game/original-hash/time admission and validated image bytes. GET cannot
prepare an image. Standard configuration uses closed v1 (13 fields) or explicit
v2 (14 fields, adding display_ends_at) in `GMI_BFF_SAVED_REPORT_VISUAL` and an
independently admitted visual catalog. Web and PDF each allow at most one
preparation. Default admission is absent, with no image credential lookup or
request. A confirmed saved report requests Web authorization automatically:
v1 reuses finite process memory; v2 reuses exact private PostgreSQL bytes across
restarts, only after fresh release checks and before its display cutoff. A miss
cannot refill a consumed durable claim; denial/failure allows manual retry
without automatic renewal. PDF remains independent and explicit. Three no-store headers, release-time session/original
checks and private Blob expiry preserve the boundary. Migration r6sc0028 separates
the frozen security contract from physical Alembic progress; legacy r5na0027 stays
compatible. Neither migration nor visual adoption happens at startup.
See [configuration and prior acceptance](../docs/project/saved-report-visual-live-acceptance.md)
plus [security/automatic image behavior](../docs/project/security-contract-visual-automation.md),
[durable cache](../docs/project/durable-saved-report-visual-cache.md) and
[exact expired-cache cleanup/readback CLI](../docs/project/saved-visual-cache-cleanup.md).
The operator-only `tools.saved_visual_cleanup` reserves a new private receipt,
checks the original cutoff/exact selector, uses the existing close function and
independently reads back closed/two NULL payloads without resetting claims.
It has no scheduler, startup migration or implicit production authority.
Disk changes take effect only after new successful startup; shutdown drains
the original owners. Schema installation/configuration never occurs implicitly.

Canonical task-PG accepts `--web-bundle-root <absolute-task-build>` to run a
separate Web stage through the existing seven-family/continuation matrix.
The no-argument API-only gate remains valid and reports Web as not_run.
For explicitly approved native verification, the existing test-only
`tools.verification.g18f_protected_workflow --native --web-bundle-root <path>`
reuses that Web factory and retains only synthetic issuer/control routes.
Its Web mode has a 30-minute window and never installs old fixture static
handlers over production root/assets. The original native mode remains separate.
Temporary TLS trust and user extension Send/Chrome menu 200% still need actual
task qualification; a PG result alone is not browser or production acceptance.

## Render portfolio entry and historical Free preparation

[G18I](../docs/contracts/operations/phase_6g_g18i_portfolio_free_deploy.md) adds the separate module
`python -m game_market_intel.api.render_entry` and repository-root `render.yaml`.
It reuses this Web factory and original lifespan, binds `0.0.0.0:$PORT` with one
worker, and defaults to disabled/zero routes. The original Free topology has been
superseded by the adopted USD7/month single-instance service, Common cache, HTTP
readiness and safe Blueprint. Direct Neon connections retain `verify-full` plus
the Debian CA bundle. It never trusts Forwarded headers. Historical mode literals
containing `free` remain code identifiers, not the current billing tier.
[G18K](../docs/contracts/operations/phase_6g_g18k_canonical_domain.md) adds the explicit
`GMI_RENDER_INGRESS=tls-only-free-custom-origin` choice for one confirmed custom
host. The existing `tls-only-free` mode still requires the platform hostname.
`RENDER_EXTERNAL_HOSTNAME` always remains Render's automatic service identity;
`GMI_BFF_EXPECTED_ORIGIN` alone selects the exact application origin, without
ports, aliases or redirects. Its callback must be that origin plus
`/api/v1/auth/callback`. The custom choice requires separate DNS/TLS/origin/Auth0
callback and deployment confirmation. The original Blueprint's BFF mode remains
disabled by default. The G18K record preserves the earlier prepared-code/deferred-cutover checkpoint.
Later [C17 domain acceptance](../docs/contracts/sources/phase_6g_c17_steam_candidates.md)
and current runtime evidence govern the adopted canonical domain; the historical
deferral is not a current deployment claim.
Research defaults to closed in this launcher. The original R3 profile admits
fixed Hades search and IGDB direct generation/regeneration. The separate R4
metadata profiles below can admit exact IGDB/Wikidata/combined members for one
owner and UTC window. A separate `steam_store_selected` profile admits only the
exact Store direct/browser families described below; feedback stays closed.
The separately authorized [G18J cloud acceptance](../docs/contracts/operations/phase_6g_g18j_cloud_acceptance.md)
records the original Render/Neon/Auth0 deployment, TLS/role admission, controlled
identity bindings and bounded session/restart evidence. Its zero source/model
count is historical. Current R3 provider/data acceptance belongs in
[current status](../PROJECT_HANDOFF.md).
The guide owns setup, shutdown, data handling and cost boundaries. Local default
and legacy entries do not reproduce this protected hosted composition. Verify
changes with the applicable local gates. [G18L](../docs/contracts/operations/phase_6g_g18l_check_gated_deploy.md)
adds GitHub offline checks and the native Render checksPass activation contract.
[G18L.1](../docs/contracts/operations/phase_6g_g18l_1_scoped_ci.md) assigns complete ordinary offline
suites to CI and focused feedback to local verification.
[G18L.3](../docs/contracts/operations/phase_6g_g18l_3_backend_frontend_ci.md) skips all six frontend
steps for canonical backend paths, including BFF/API, session, services, exports,
CLI/verifiers, dependencies and this package README. Full backend installation,
Ruff, both typing targets, tests and canonical CLI remain required; this README
remains a business/deployment input. The protected bundle loader and its test,
Steam browser capsule, CI classifier and its test keep frontend checks. Frontend
or shared configuration, unknown/noncanonical inputs and mixed frontend/backend
changes retain the existing frontend gates. Explicit complete acceptance still
applies, and a skipped frontend gate supplies no frontend compatibility evidence.
Explicit Windows/PG/browser acceptance stays separate.
[current status](../PROJECT_HANDOFF.md) records the actual checked/deployed SHA
and live switch. Keep Blueprint Auto Sync off: syncing the initial disabled BFF
configuration would replace the separately accepted hosted configuration.
[G18J.2](../docs/contracts/operations/phase_6g_g18j_2_controlled_activation.md) adds controlled-account
activation navigation selected by this Render entry. The original BFF sign_up
intent opens Auth0 login with prompt=login, omitting screen_hint=signup while
public provider registration remains disabled at that checkpoint. R5 now uses
the optional exact-string `GMI_BFF_PUBLIC_SIGNUP_ENABLED` configuration: absent or
`false` preserves Render controlled navigation; `true` selects the existing public
sign_up profile with `screen_hint=signup` and `prompt=login`. Other values fail.
GET `/api/v1/auth/capabilities` exposes only the public boolean in a no-store
envelope, without DB/provider/body reads. Disabled BFF still has zero routes.
Generic BFF/Web callers retain their original explicit Python boolean defaults
when the flag is absent. If supplied, the flag and
`controlled_account_activation` must be opposite; conflicting settings fail.
For example explicit `false` requires Python `True`, while explicit `true`
requires Python `False`. This flag governs navigation/UI discovery, not provider
configuration or a new signup-endpoint authorization policy. Callback validation,
C1, first binding, session and cost owners are unchanged. See the
[R5 implementation and separate live-mail checklist](../docs/contracts/identity/phase_6g_r5_public_signup_activation.md).

## G18M durable research cost admission and settlement

Protected direct generation, regeneration and browser submit share the existing
execution owner with an explicit PostgreSQL cost dependency. Integer `usd_nano`
reservations atomically bind global/eligible-owner budgets and execution slots;
one-use stage permits precede each model attempt. Verified usage settles before
report parsing/publication. Unknown effects retain conservative occupancy, and a
durable close fences future dispatch before releasing undisbursed stages. Report
deletion, login, restart and TTL do not renew allowance. No Web billing endpoint,
automatic provisioning or production migration is performed. R3 adds only its
finite research configuration; allowance remains a separate operator action.

G18M added revision `g18m0014`, a single child of `g17aj0013`: three internal
cost tables and three restricted functions. Phase 6G — R4 adds the separate
`r4ad0015` head above it while preserving this exact older runtime profile.
Application admission precisely accepts the old structural catalog (revision row unobservable under its existing grants,
as explicitly approved) or the complete new catalog plus exact revision reader.
The old schema and unconfigured new schema cannot run durable research. Render
retains its outer fixed 503 when closed. R2 applied the existing migration to
Neon; startup and CI never migrate it.

For a freshly provisioned, labelled synthetic task-PG with fresh restricted role
state, use `python -m tools.verification.research_cost --container <task-container>
--role-state <fresh-role-state.json> --output <new-receipt.json> --bundle <protected-dist>`
from this worktree backend and its own interpreter. This independent verifier uses
existing foundation primitives and no-socket fake providers; ordinary pytest keeps
its network guards. It refuses nonempty previous cost operations. Never point it at
Neon or a shared/user database. Earlier foundation inventories below describe their
own checkpoints, not the new cost catalog. See [G18M](../docs/contracts/operations/phase_6g_g18m_durable_research_cost.md)
for observed gates, manual restore reconciliation, retained synthetic resources and
separate R2 migration/R3 activation requirements.

[G18M.1](../docs/phase_6g_g18m_1_luna_cost.md) fixed the historical protected
paid model to `gpt-5.6-luna`. The [R1/R4 migration](../docs/contracts/operations/phase_6g_gpt6_luna_migration.md)
selects `gpt-6-luna` for future execution; closed old-model configuration
remains readable but cannot dispatch.
Its versioned settlement schedule accepts reasoning and cache writes, selects
whole-request long-context pricing and validates original SDK JSON before
coercion. Reservation input/output fields are conservative maxima; settlement
uses its own published rates. Existing policy JSON without the schedule retains
its original settlement meaning but old models cannot reserve or dispatch anew.
No policy or real allowance is provisioned by startup.
The bounded `tools.verification.research_cost_luna --container <fresh-labelled-task>
--output <new-external-directory>` verifier prepares only an explicitly owned,
empty task cluster, uses its real restricted roles and no-socket SDK mock, then
leaves research disabled and preserves unknown occupancy. Ordinary pytest guards
remain enabled. This is separate from Neon migration and real research activation.

## R4 controlled bilingual Reviews configuration

[Reviews enablement and bounded acceptance](../docs/contracts/reports/phase_6g_r4_bilingual_reviews_enablement.md)
connects the existing feedback direct/browser services. Set
`GMI_BFF_RESEARCH_MODE=steam_feedback_selected` only under separate live authority
and provide exactly one `GMI_BFF_RESEARCH_STEAM_FEEDBACK` JSON object.
Expired synthetic shape only; these are not deployment values:

```json
{
  "owner": "11111111-1111-4111-8111-111111111111",
  "start": "2026-09-17T00:00:00Z",
  "end": "2026-09-17T00:30:00Z",
  "policy": "r3-hades-igdb-luna-2026-09-15-v1",
  "query": "Synthetic Quest",
  "language": "en",
  "families": ["feedback", "feedback_browser"],
  "igdb": {"id": "1942", "title": "Synthetic Quest"},
  "steam": {"app_id": "1145360", "title": "Synthetic Quest"}
}
```

Only `["feedback"]` or `["feedback","feedback_browser"]` is valid. The strict
Store JSON/identity/window bounds below also apply. Store JSON, metadata JSON
and legacy R3 fields cannot mix; the Store profile retains its own two families.
`closed` ignores residual profile inputs and blocks new sources/models. Expiry
blocks new admission/dispatch, while known usage may still settle/close and
unknown occupancy remains. Startup never provisions quota or migrates.

Reviews uses the existing `player_feedback` capability. Initial browser begin
requires genuine direct Store age gate; children need fresh capture and an
owned confirmed-parent receipt. The default Reviews HTTPX hook emits only four
finite stratum categories; attempts are distinct from model calls/fees.
No UI/schema/bridge/source-method change or live entitlement is implied.

From this worktree's `backend/`, run focused tests using
`.\.venv\Scripts\python.exe -m pytest tests/unit/test_steam_feedback_controlled.py tests/unit/test_steam_reviews_observation.py tests/integration/test_steam_feedback_controlled_api.py --basetemp <fresh-task-temp>`.
For a new task-labelled loopback PG18.x container, reuse:
`.\.venv\Scripts\python.exe -m tools.verification.steam_store_research_postgresql --feedback --container <task-container> --output <new-outside-repository-directory>`.
The verifier requires labels `gmi.slice=phase-6g-r4-steam-feedback` and
`gmi.task=<task-uuid>`, and the derived `gmi-r4-feedback-<first-12-uuid-hex>`
container name. It uses synthetic credentials, injected clocks, source/model
doubles, outbound isolation and the existing r4ad0015 contracts.
Real Reviews, Reviews Send, multi-game quality, native download and public
ongoing research remain unaccepted; see the [source matrix](../docs/v1_source_support_matrix.md).

## R4 controlled Steam Store configuration

The [Store implementation and acceptance](../docs/contracts/sources/phase_6g_r4_steam_store_enablement.md)
connects existing Store families without changing schemas, models, prices or PG
objects. Production remains `closed`; do not apply this example to Render.
A separate `GMI_BFF_RESEARCH_MODE=steam_store_selected` requires exactly one
`GMI_BFF_RESEARCH_STEAM_STORE` JSON object. Do not mix old R3 fields or the
metadata JSON with it. Keep the existing Luna model and policy. Expired synthetic
shape example:

```json
{
  "owner": "11111111-1111-4111-8111-111111111111",
  "start": "2026-09-17T00:00:00Z",
  "end": "2026-09-17T00:30:00Z",
  "policy": "r3-hades-igdb-luna-2026-09-15-v1",
  "query": "Synthetic Quest",
  "language": "en",
  "families": ["steam", "steam_browser"],
  "igdb": {"id": "1942", "title": "Synthetic Quest"},
  "steam": {"app_id": "1145360", "title": "Synthetic Quest"}
}
```

Only `["steam"]` and `["steam","steam_browser"]`, in that order, are allowed.
Canonical string IDs, normalized bounded titles/query, one nonzero canonical UUID
and a positive UTC-Z window <=60 minutes are mandatory. Steam AppID is
1..4294967295; IGDB keeps its existing finite ID rule. JSON is <=4096 UTF-8 bytes,
depth four, 128 nodes, with no duplicate/unknown keys or invalid scalars.
Two IDs alone do not prove official cross-source identity equivalence.
Aggregate search is reused; no Steam search or public config API is added.

Direct permits bind owner, current profile/window, family and all five composite
fields. Execution re-fetches IGDB then Store and requires both. Only a registry-
owned coordinator can retain genuine age-gate eligibility after identity recheck.
Direct-only configuration gives no usable browser eligibility. 429/503, arbitrary
redirect, timeout or parse failure cannot qualify.

Explicit begin consumes eligibility with no source/model/reserve call. Submit
claims owner/session/purpose/capability/pairing/composite, mints a browser permit
and reserves a separate operation. It re-fetches IGDB and parses the fresh inert
capsule with no Store GET. Pairing TTL cannot revoke a claimed request; the
research window still gates reserve/dispatch. Known dispatched usage may settle
and close after expiry; unknown holds remain. Cancel only cleans the matching
flow, including after window expiry, and never starts research under closed mode.

Five confirmed root receipts, immutable originals, five capture outcomes and
lineage remain. Protected history now follows the shared five-slot, explicit-delete
[R4 capacity contract](../docs/contracts/data/phase_6g_r4_report_capacity_guard.md), including
children; ordinary publication never evicts an older report. Browser children
need fresh capture; age-gated direct children do not switch family. Changed profile/session, restart,
deleted/evicted parent or lost receipt fail closed. Startup never seeds, refunds,
resets costs or migrates. The policy name grants no renewed USD3/live window.

Default HTTPX Store requests emit a safe `steam.store.page` attempt at the request
boundary; attempts are not server receipts. Browser capsules emit none. Fixed host,
no redirects/cookies/auth, `trust_env=False`, 1 MiB/10s and zero retries remain.
No raw capsule/page is logged or saved.

From `backend/`, use this worktree interpreter against a new label-verified
loopback task PG:
`python -m tools.verification.steam_store_research_postgresql --container <task-container> --output <outside-repository-directory>`.
This reuses r4ad0015, existing role/catalog admission, sessions, costs and publication
with synthetic transports and outbound isolation. API hashes do not prove native
Save As. Live access/reuse go/no-go, exact identities, budget/window, manual page
access, permissions, custody and closing require separate authorization.

## R4 controlled metadata configuration

[R4 metadata implementation and acceptance](../docs/contracts/sources/phase_6g_r4_metadata_source_enablement.md)
and the [seven-family matrix](../docs/v1_source_support_matrix.md) distinguish
finite code availability from live permission. Production remains closed.
There is no migration, new route, public DTO or source in this slice.

Set `GMI_BFF_RESEARCH_MODE` to `metadata_search` or `metadata_selected` only
under a separately approved exact live contract. Supply one
`GMI_BFF_RESEARCH_METADATA` JSON object; never mix the old R3 owner/query/ID
fields with it. Historical examples below used `gpt-5.6-luna`; a future
approved execution window requires `GMI_BFF_REPORT_MODEL=gpt-6-luna`
and the matching transitioned cost policy.
The following is an expired, synthetic shape example, not deployment values:

```json
{
  "owner": "11111111-1111-4111-8111-111111111111",
  "start": "2026-09-17T00:00:00Z",
  "end": "2026-09-17T00:30:00Z",
  "policy": "r3-hades-igdb-luna-2026-09-15-v1",
  "query": "Synthetic Quest",
  "language": "en",
  "families": ["igdb", "wikidata", "combined"],
  "igdb": {"id": "1942", "title": "Synthetic Quest"},
  "wikidata": {"qid": "Q42", "title": "Synthetic Quest"}
}
```

Search mode permits only the six common keys (owner/start/end/policy/query/
language); omit families and both members. Selected mode requires unique
families from the three shown above and exactly the members those families need.
Wikidata-only needs no IGDB member; combined needs both. IDs are strings:
canonical positive decimal IGDB ID (1–16 digits), QID with Q and 1–16 nonzero-
leading digits. Query/title normalization follows existing services, bounded to
120/180 scalars and 480/720 UTF-8 bytes. Owner is canonical nonzero UUID; language
is en; UTC Z timestamps define a positive window of at most 60 minutes.
JSON rejects duplicates, unknown fields, numeric/boolean scalars and more than
4096 bytes, depth four or 128 value nodes. Invalid configuration fails closed.

Search is free of model reservations. Selection and each dispatch bind the exact
server-issued scope; only up to five confirmed root saves can regenerate in the
same owner/session/profile/window. Capacity does not alter an already saved
response. Restart, changed profile/session, deletion or retention cannot rebuild
lost permission; children cannot become roots. History downloads read stored bytes.
The historical R3 policy name identifies the exact supported price snapshot,
not reuse of its old game/window/USD5 authorization. Known dispatched usage may
settle after expiry; unknown usage stays held. Startup/reconfiguration does not
seed, refund or reset cost. Close by using the existing `closed` mode; residual
metadata/R3 fields cannot reopen routes.

Local synthetic acceptance uses the existing exclusive empty task-PG contract:
`python -m tools.verification.metadata_research_postgresql --container <task-container> --output <outside-repository-directory>`.
It admits only its label-verified localhost task container; it takes no production
DSN. Full backend and Linux/Win32 mypy/retained CLI acceptance belong to material CI.
No browser/native filesystem download acceptance is implied by API byte checks.

## R3 bounded Hades configuration

R3 adds no migration, report schema or authentication system. Render defaults to
`closed`; the standalone BFF retains its existing behavior when no controlled
configuration is supplied. Active configuration requires every field below.
Invalid values fail closed. Expiry stops new research while shell/history remain
available. Host, TLS, Origin, fetch metadata, CSRF and session checks are unchanged.

| Server-only setting | Exact R3 meaning |
| --- | --- |
| `GMI_BFF_RESEARCH_MODE` | `closed`, `search_only` or `igdb_only` |
| `GMI_BFF_RESEARCH_OWNER` | One canonical internal author UUID; private configuration only |
| `GMI_BFF_RESEARCH_START`, `GMI_BFF_RESEARCH_END` | Absolute UTC timestamps ending in `Z`, at most 60 minutes apart |
| `GMI_BFF_RESEARCH_POLICY` | `r3-hades-igdb-luna-2026-09-15-v1` |
| `GMI_BFF_RESEARCH_QUERY`, `GMI_BFF_RESEARCH_LANGUAGE` | `Hades`, `en`; all other search filters empty |
| `GMI_BFF_RESEARCH_IGDB_ID` | Absent in search-only; exact positive ID from explicit real selection in IGDB-only |

The first configuration batch opens only search. The second pins the selected
IGDB ID and enables only IGDB direct generation and direct regeneration through
the original BFF. It preserves the original UTC end. A restart may require the
second explicit search; selection is never restored automatically. The final
batch sets `closed`. Publish each batch to the accepted build and verify the
running SHA/startup receipt; saving environment values alone is not activation.

For the approved author login, Render's exact authenticated GET /api/v1/session
also returns a private X-GMI-R3-Owner response header from the validated server
session context. Capture only that header and the safe session summary for the
private configuration receipt; never record Cookie/CSRF or the full response.
No owner is added to JSON, frontend state, ordinary logs or Git. Anonymous,
invalid-origin and expired-session responses expose no owner. Other entry
factories retain their existing response behavior. This adds no route, database
lookup or operator privilege.

The operator separately configures global and the same owner limits to
5,000,000,000 `usd_nano` and concurrency one each. Both constrain the same cost;
the combined risk is USD 5. The six bounded actions are global-disabled setup,
owner-ineligible setup, owner eligible, global enabled, global disabled, owner
ineligible. Every action requires explicit COMMIT and limited read-back. Unknown
commit outcomes are read back, never replayed. Reserve the final two actions for
shutdown. Do not replace an existing policy, clear cost rows or add privileges.

The installed OpenAI SDK is pinned to 2.54.0. The exact Luna model, default service
tier and medium/standard reasoning remain fixed. Extraction/synthesis output caps
are 4096/6144 including reasoning; the complete request, including strict schema
and all parameters, is bounded to 262144 bytes before dispatch. The existing
922000-input acceptance boundary is not an independently verified official limit.
Server-minted scope/window context is required at reserve and each durable stage
permit. Known settlement, close and source-token cleanup remain legal after
expiry or closure; an in-flight authorized call is not promised to be cancelled.

Only the first confirmed `saved` parent from this author/session/window can create
a same-scope direct intent. Stored descriptor, owner, IGDB scope, timestamps and
lineage are rechecked. A child, old report or lost/consumed intent cannot become
a new parent. Original history-capture outcomes and canonical artifact bytes
remain unchanged. The two-search/two-report/four-model-attempt bounds are execution
limits for this acceptance, not new durable count quotas.

Transport receipts contain only finite request category, process/sequence, UTC,
stage, request size and validated usage/settled amount. They contain no owner,
credential, provider body or prompt. Count all Twitch token/validate/revoke calls:
a normal aggregate search uses six source requests and one IGDB fetch uses four,
so the complete two-search/two-report plan uses at most twenty, with Steam zero.

Use the worktree interpreter for `python -m tools.verification.r3_sdk` (actual SDK,
no sockets), and `tools.verification.r3_postgresql --container <new-r3-task>
--output <new-external-directory>` only on a fresh owned, labelled synthetic PG.
The finite `r3_operator` helper is shared with private operator execution; it has
no arbitrary SQL or reset action. `r3_browser --port <task-loopback-port>` supplies
synthetic local UI data only. These checks do not prove live provider acceptance.

Live acceptance additionally requires confirmed save, history reopen, both actual
download files and known fees before one conditional regeneration. Close global,
owner and Render admission before deleting the exact saved child once. Preserve
the parent/downloads for seven days under author custody, with exact deadlines in
private receipts; do not schedule automatic deletion. Existing R2 custody remains
separate and its recovery branch cannot overwrite later R3 data.

<a id="existing-postgresql-foundation-and-local-configuration"></a>
## Retained PostgreSQL foundation and local configuration

The phase-by-phase relationships below preserve their original component scope
and introduction-time acceptance. Statements such as uncomposed, unactivated,
current filesystem or future hosted apply to that named checkpoint, not today's
adopted service. Later explicit composition/adoption supersedes only those facts;
all independent constraints, local configuration and API contracts remain. Use
[architecture](../docs/architecture/overview.md) and [runtime baseline](../docs/project/runtime-baseline.md)
for the current composition. No command here grants a production operation.

The default local runtime still requires no PostgreSQL. Its optional backend-only
`GMI_DATABASE_URL` secret setting is not consumed by default local composition.
G16B exposes the reusable synchronous SQLAlchemy and Alembic foundation.
G16C adds exactly four relational account-foundation tables: users, external identities,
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

G16G historically advanced the linear Alembic graph to `g16g0003`, four business
tables, nine policies, and three pre-auth functions. G16I then advanced the same
graph to the historical `g16i0004` checkpoint with four revisions. That
checkpoint has exactly three business tables—users, external identities, and application
sessions—with ENABLE/FORCE RLS, eight policies, and two lookup-only pre-auth
projection functions. The dormant invitation table, mapping, record, port,
repository/UoW surface, policy, grants, function, projection, and resolver method
are absent from current runtime and metadata. Historical `g16c0002` and
`g16g0003` remain immutable; downgrading to `g16g0003` recreates their exact
invitation state.

The `g16i0004` upgrade takes an ACCESS EXCLUSIVE lock and temporarily uses the
table owner with FORCE RLS disabled only to inspect emptiness. A nonempty
invitation table aborts the transaction with the row and historical surface
preserved. Function, grants, policy, and table are removed explicitly with
`RESTRICT`; no `CASCADE` or conditional DDL hides drift. Roles and
environment-login memberships remain deployment/IaC provisioned; Alembic creates
no role or credential. Public verified-email self-registration remains selected
future architecture and has no invitation step.

`PostgresqlPreAuthResolver` calls only the remaining identity and application-
session functions, and
`PostgresqlPreAuthPersistenceUnitOfWork` owns one explicit read-only transaction
that is always rolled back. Returned projections are stored lookup data only;
they do not authenticate a caller or accept invitation, session, or user
lifecycle state. Authenticated, pre-auth, and operator Engines/pools remain
distinct, caller-owned, and uncomposed. No operator function exists.

[G16O](../docs/contracts/identity/phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
extends the implemented G16M AuthDB-2A foundation with G16N's exact hard-cap
first sub-slice as linear Alembic head `g16n0007`: seven revisions, six business
tables, 69 columns, 31 indexes, 25 FORCE-RLS policies, eight production
functions, 24 exact auth-function-owner ACL groups, six auth-runtime EXECUTE
signatures, eight stable capability roles, five environment-login classes,
three capability-role memberships, five environment-login memberships, and
four distinct request/service Session pools. The
canonical command remains `python -m tools.verification.postgresql_foundation`
against one exclusive task-owned PostgreSQL 18.6+ database. This verified
activation/sign-in/session foundation remains uncomposed: current FastAPI creates
no Engine or Session, opens no database connection, and remains filesystem-
backed 30/30. G16O implements no automatic eviction; stable least-recently-seen
eviction remains unapproved and not started.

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

Phase 6G-G16Q advances the Alembic head to `g16p0008`: 8 revisions, 6 business
tables, 69 columns, 31 indexes, 25 policies, 8 functions, 25 auth-function-owner
ACL groups, and 6 auth-runtime EXECUTE signatures. The canonical sign-in
function issues without eviction at counts 0–9, stably evicts one victim at
count 10, and fails closed above 10. Run the zero-skip verifier with
`python tools/verification/postgresql_foundation.py`. This foundation is not
composed into FastAPI.

[G16R](../docs/contracts/identity/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
is Closed planning. It froze `g16r0009`, with parent `g16p0008`, for
two hardened function-only auth operations: five-minute-coalesced current-
session touch/12-hour idle refresh and local current-session revocation. It
created no revision or Python/SQL runtime surface in that planning slice.

[G16S](../docs/contracts/identity/phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
implements the corrected G16R/G16R.1 contract. Its head is `g16r0009`:
9 revisions, 6 business tables, 69 columns, 31 indexes, 25 policies, 10
functions, 26 auth-function-owner ACL groups, and 8 auth-runtime EXECUTE
signatures. `touch_current_application_session` and
`revoke_current_application_session` are available only through the auth
function gateway and existing auth unit of work. The canonical task-owned
PostgreSQL 18.6 verifier covers touch, coalescing, idle refresh, local
revocation, conflict rollback, concurrency, catalog, grants, guarded downgrade,
re-upgrade, and cleanup with zero mandatory skips. PostgreSQL remains
disconnected from FastAPI.

[G16T](../docs/contracts/identity/phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration.md)
is Closed planning and freezes `g16t0010` over `g16r0009` for in-place
same-row application-session rotation.

[G16U](../docs/contracts/identity/phase_6g_g16u_application_session_rotation_runtime_foundation.md)
implements that exact contract. Its `g16t0010` checkpoint has 10 revisions, 6
business tables, 69 columns, 31 indexes, 25 policies, 11 functions, 27 logical
auth-function-owner ACL groups, and 9 auth-runtime EXECUTE signatures.
`rotate_application_session` is exposed only by the typed auth function gateway
and unchanged auth unit of work. The PostgreSQL 18.6 verifier covers same-row
success, no-grace/repeated-old behavior, generic unavailable state, digest and
event collisions, counter ceiling, concurrency, guarded downgrade, re-upgrade,
and cleanup with zero mandatory skips. PostgreSQL remains uncomposed from
FastAPI and the application remains filesystem-backed 30/30.

[G16V](../docs/contracts/identity/phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path.md)
is Closed planning and freezes `g16v0011` for an owner-safe active-session
summary, authenticated facade and privilege narrowing, revoke-one-other, and
revoke-all.

[G16W](../docs/contracts/identity/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
implements that exact contract. Current head is `g16v0011`: 11 revisions,
6 business tables, 69 columns, 31 indexes, 25 policies, 13 functions, 27 logical
auth-function-owner ACL groups, and 11 auth-runtime EXECUTE signatures. The
authenticated owner-context repository returns only safe active-session
summaries through eight direct SELECT columns and has no session UPDATE grant.
`gmi.revoke_one_other_own_application_session` and
`gmi.revoke_all_application_sessions` are exposed only through the typed auth
function gateway and unchanged auth UoW. The PostgreSQL 18.6 verifier covers
summary safety, actor/target isolation, both mutations, audit/count invariants,
concurrency, guarded downgrade/re-upgrade, and cleanup with zero mandatory
skips. PostgreSQL remains uncomposed from FastAPI; the current application stays
filesystem-backed 30/30 and the current-marker service remains future.

[G16X](../docs/contracts/identity/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap.md)
then closes Outcome B planning for three bounded provider-neutral service
slices. [G16Y](../docs/contracts/identity/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session.md)
implements only SessionSvc-1 in `game_market_intel.authentication`: strict
opaque `s1` token/keyring/digest/advisory-key primitives and one current-session
resolve/touch service over the existing pre-auth read-only and auth function-
only UoWs. The foundation is accepted but uncomposed; current FastAPI does not
import it, construct PostgreSQL objects, read/write an authentication Cookie, or
expose authentication/session routes. The local product remains filesystem-
backed at 30/30. SessionSvc-2 CSRF, SessionSvc-3 lifecycle orchestration, OIDC,
Auth0 configuration, FastAPI BFF, and React account/session UX remain future.

[G16Z](../docs/contracts/identity/phase_6g_g16z_session_svc_2_contract_freeze.md)
later closes planning only for Outcome B's SessionSvc-2 split. The current
authentication package still has exactly `__init__.py`, `session_security.py`,
and `current_session.py`. Future SessionSvc-2A would add `csrf.py`, extend the
current service with a private same-package proof handoff, and preserve the
public safe resolution; future SessionSvc-2B would separately own request
policy. Neither runtime is approved or present, and there is no current
configuration, environment, API, Cookie, or BFF edge. The local application
remains filesystem-backed and PostgreSQL-uncomposed at 30/30.

[G17A](../docs/contracts/identity/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
implements only the corrected SessionSvc-2A Python foundation. The package has
ten ordered public exports and adds a private same-package proof handoff, a
separate bounded CSRF HMAC keyring, a private strict `c1` codec, and a safe
bootstrap service. SessionSvc-1 and SessionSvc-2A are accepted but uncomposed:
FastAPI still constructs neither service, reads no CSRF key, opens no PostgreSQL
connection, and exposes no authentication or CSRF route. The shipped product
remains filesystem-backed 30/30 with no authentication Cookie or complete
browser CSRF enforcement. SessionSvc-2B, SessionSvc-3, OIDC/Auth0, FastAPI BFF,
and React account/session UX remain future.

[G17B](../docs/contracts/identity/phase_6g_g17b_session_svc_2b_contract_freeze.md) later freezes
one exact future `authentication/mutation_guard.py` contract with four appended
public names, one private trusted-origin record, strict same-origin JSON policy,
metadata-first ordering, one private session resolution, and at most one guard
clock/c1 verification. The exhaustive future runtime/test scope is five paths;
the current Python, tests, database, configuration, and API are unchanged.
SessionSvc-2B remains unapproved, unimplemented, uncomposed, and not user-facing.

[G17C](../docs/contracts/identity/phase_6g_g17c_session_mutation_guard_runtime_foundation.md)
implements exactly that five-path SessionSvc-2B foundation. The authentication
package now exposes fourteen ordered safe public names and adds one strict,
provider-neutral guard over the existing private proof and c1 seams. Metadata
preflight remains ahead of session work, and only an authenticated proof reaches
one guard clock read and one c1 verification. The implementation is accepted
but uncomposed: FastAPI imports and constructs no guard, opens no PostgreSQL
connection for it, and exposes no authentication/session route. The current
application remains filesystem-backed 30/30; browser Cookie delivery, complete
CSRF enforcement, SessionSvc-3, OIDC/Auth0, AuthDB-4, and BFF remain future.

[G17D](../docs/contracts/identity/phase_6g_g17d_session_svc_3_contract_freeze.md) later froze
SessionSvc-3 as three bounded application-service runtimes. 3A owns one
public current-session resolution, one owner-bound `list_active_summaries` read,
and exactly one service-derived current marker. Its exact six-path contract,
corrected by
[G17D.1](../docs/contracts/identity/phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md),
adds existing export-test owner
`backend/tests/unit/test_session_mutation_guard.py` as the fourth modified file
and is implemented and accepted by
[G17E](../docs/contracts/identity/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md).
3B separately owns fresh-
secret rotation and replacement-Cookie/c1 intent. 3C separately owns logout,
revoke-one-other, and revoke-all orchestration. A later same-package guard path
may hand private digest/observation material directly to 3B/3C without making it
public or resolving the current session twice. Future transport classifies a
typed safe browser metadata record and 3B maps it to the existing persistence
contract. G17E composes the existing owner-safe summary port through an
uncomposed application service, explicitly rolls successful reads back, and adds
no inventory-owned mutation, commit, or audit. CurrentSessionService may still
perform its existing touch. There is no database, migration, configuration,
dependency, FastAPI, Cookie, frontend, or WebExtension delta; the current
application remains filesystem-backed and PostgreSQL-uncomposed at 30/30.

[G17F](../docs/contracts/identity/phase_6g_g17f_session_rotation_contract_freeze.md) later
exactizes only SessionSvc-3B. Future reserved G17G may add one private guard
material path, one shared `SafeBrowserClientMetadata`, one fresh s1/new digest,
one guard-owned replacement c1, one existing auth UoW/rotation call, and one
closed replacement intent/result across exactly nine Python source/test paths.
The current 18 exports would append exactly six to reach 24. Generic database
`unavailable` maps to service unavailable with retained Cookie; only a known
guard `invalid_session` clears. G17F changes no Python, persistence, migration,
verifier, configuration, dependency, API, frontend, or WebExtension file, and
G17G remains unapproved and unstarted.

[G17G](../docs/contracts/identity/phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md)
later implements that exact nine-path/24-export contract. The uncomposed
`CurrentSessionRotationService` validates one private guard material result and
the complete temporal prerequisite, issues one fresh canonical `s1` plus one
guard-owned replacement `c1`, derives the existing locks, and composes the
unchanged rotation request/gateway/UoW once. Exact generic `unavailable` rolls
back and retains; commit ambiguity or successful commit followed by close
failure clears and requires reauthentication; only commit plus close returns the
replacement intent. There is no FastAPI route, Cookie serialization, database-
object, configuration, dependency, frontend, or WebExtension change. The
current application remains filesystem-backed and PostgreSQL-uncomposed at
30/30; SessionSvc-3C and transport composition remain future.

[G17H](../docs/contracts/identity/phase_6g_g17h_session_revocation_contract_freeze.md) later
freezes SessionSvc-3C as one bounded future `OwnSessionRevocationService` with
current, one-other, and all-session methods. The contract reuses one exact
private guard-material execution, `CookieDisposition`, the deterministic user-
session-set lock, and the existing auth gateway/UoW requests without changing
them. Operation-specific public results preserve clear-on-current/all success,
retain-on-other success, generic unavailable/no-oracle behavior, and different
commit/close ambiguity semantics with zero retry. The future runtime has an
exact eight-Python-path boundary, 28 package exports, five export owners, and
extends the existing PostgreSQL integration owner, including its stale module-
description correction. G17H is docs-only: no Python, persistence, migration,
API, Cookie/CSRF transport, OIDC/Auth0, frontend, or WebExtension runtime changes.
G17I is reserved but unapproved and unstarted; the current product stays 30/30.

## Later Phase 6G-G17I relationship

G17I separately implements and accepts the exact G17H contract in
`authentication/session_revocation.py`. The service exposes current, one-other,
and all-session revoke methods; reuses the existing mutation-guard private
material and storage contracts; and adds no adapter, migration, API, Cookie,
provider, or framework ownership. The authentication package has exactly 28
ordered exports with five equality owners. The existing PostgreSQL integration
owner now truthfully covers SessionSvc-1/2A/2B/3A/3B/3C. The service remains
uncomposed and not user-facing, and current FastAPI remains filesystem-backed
30/30.

## Phase 6G-G17K current relationship

G17K implements G17J's first provider-neutral OIDC runtime in two direct-only
authentication modules. `oidc_transaction.py` owns the K2 wire, three-domain
transaction HMAC bundle, PKCE S256, AES-256-GCM verifier envelope, and canonical
AAD. `oidc_initiation.py` owns immutable request/configuration/result records and
the uncomposed AuthDB-1 authorization-attempt initiation service. The package
root remains exactly 28 exports and the five existing equality owners are
unchanged. There is no API route, Cookie serialization, provider network,
callback, migration, configuration reader, or startup composition; FastAPI
remains filesystem-backed 30/30.

## Phase 6G-G17M current relationship

G17M adds five direct-only authentication runtime modules for strict OIDC JSON,
Cookie-isolated bounded HTTPX, discovery/JWKS validation and caching, typed
authorization adaptation, and a provider-neutral façade. The adapter requires
explicit immutable configuration, clocks, and optional transport; no application
startup path constructs it. Its tests use MockTransport and perform zero live
provider calls. `pyproject.toml`, configuration, storage, AuthDB, Alembic, API,
and package-root exports remain unchanged; PyJWT and idna are not added. Runtime
2A remains uncomposed and not user-facing, Runtime 2B is unimplemented, and
FastAPI remains the filesystem-backed 30/30 application. See the
[G17M runtime authority](../docs/contracts/identity/phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md).

## Phase 6G-G17N current relationship

G17N extends the direct-only provider adapter with the separately approved
Runtime-2B mode. `oidc_jwt.py` owns strict compact-JWS preprocessing, local RSA
key construction, one fixed-RS256 PyJWT `decode_complete` verification, exact
strict/PyJWT parser comparison, bounded claim validation, and the deep-frozen
provider-policy seam. `oidc_provider.py` owns the confidential
`client_secret_basic` token request, strict success/error parsing, and closed
five-outcome result. The package root remains exactly 28 ordered exports and no
new full-equality owner is added. Runtime 2B is uncomposed and accepted with
MockTransport and ephemeral keys only; there is no live provider call, route,
Cookie/header transport, callback, AuthDB handoff, migration, provider config,
frontend, or change to the filesystem-backed 30/30 application. See the
[G17N runtime authority](../docs/contracts/identity/phase_6g_g17n_oidc_token_validation_runtime_foundation.md).

## Phase 6G-G17O callback-contract relationship

[G17O](../docs/contracts/identity/phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md)
independently closes G17N.1 as Pass and freezes Runtime 3 as planning only.
Runtime 1 and corrected Runtime 2 remain implemented/accepted but uncomposed;
Runtime 3 remains unimplemented, unapproved for runtime, uncomposed, and not
user-facing.

Future G17P is reserved, not approved, with exactly three new Python owners:

```text
backend/src/game_market_intel/authentication/oidc_callback.py
backend/tests/unit/test_oidc_callback.py
backend/tests/integration/test_oidc_callback_orchestration_postgresql.py
```

That future boundary modifies no existing Python path and requires real
PostgreSQL 18.6 plus MockTransport/ephemeral-RSA integration acceptance. The
authentication package remains exactly 28 exports with five equality owners,
the database remains `g16v0011`, and current FastAPI remains the
filesystem-backed 30/30 application with no callback, route, Cookie, Auth0, or
BFF edge.

## Phase 6G-G17P direct-module runtime boundary

G17P implements Runtime 3 only in direct module
`game_market_intel.authentication.oidc_callback`. Its exact Python ownership is:

```text
backend/src/game_market_intel/authentication/oidc_callback.py
backend/tests/unit/test_oidc_callback.py
backend/tests/integration/test_oidc_callback_orchestration_postgresql.py
```

The service and nine related direct-module types are not exported from
`authentication.__init__`; the package remains at 28 ordered exports with five
equality owners. Acceptance passed 62 new unit tests, the requested 1,537-test
focused suite, clean/hostile 4,243-test full runs, and independent PostgreSQL
18.6 plus MockTransport acceptance with mandatory skips zero and zero live
provider calls. Runtime 3 is implemented and accepted but uncomposed and not
user-facing. There is no FastAPI import or edge, route, Cookie/redirect, Auth0,
Runtime-4, AuthDB-2, session, storage, migration, or startup composition.

## Phase 6G-G17Q decision-time direct-module boundary

G17Q froze, but did not implement, the next two direct-module foundations.
Reserved G17R owns exactly:

```text
backend/pyproject.toml
backend/src/game_market_intel/authentication/identity_normalization.py
backend/src/game_market_intel/authentication/auth_mutation_security.py
backend/tests/unit/test_identity_normalization.py
backend/tests/unit/test_auth_mutation_security.py
```

Reserved G17S owns exactly:

```text
backend/src/game_market_intel/authentication/oidc_handoff.py
backend/tests/unit/test_oidc_handoff.py
backend/tests/integration/test_oidc_authentication_handoff_postgresql.py
```

G17R would add the direct-module-only `NormalizedVerifiedEmail`,
`normalize_verified_email`, and `AuthMutationHmacKeyring` surface. G17S would
add the direct-module-only credential-intent, request, outcome, result, and
`OidcAuthenticationHandoffService` surface. Neither slice may change an
existing Python, storage, migration, or API path, and neither adds a package-root
export. At that decision point Runtime 4 was unimplemented and uncomposed; the
package stayed at 28
ordered exports with five equality owners, the database stays at `g16v0011`,
and FastAPI stays the filesystem-backed 30/30 application with no Auth0, BFF,
route, or Cookie edge.

## Phase 6G-G17R implemented direct-module boundary

G17R now directly owns `idna>=3.19,<3.20` in `[project].dependencies` and
implements exactly these direct imports:

```python
from game_market_intel.authentication.identity_normalization import (
    NormalizedVerifiedEmail,
    normalize_verified_email,
)
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
```

The exact production/test paths are
`authentication/identity_normalization.py`,
`authentication/auth_mutation_security.py`,
`tests/unit/test_identity_normalization.py`, and
`tests/unit/test_auth_mutation_security.py`. Nothing is re-exported from the
authentication package root. These synchronous primitives perform no network,
storage, UoW, entropy, environment, Cookie, or application-service work. G17S
later consumes these primitives; FastAPI still has no Runtime-4, Auth0, BFF,
route, or Cookie edge, and the package/database/application stay at 28 exports,
`g16v0011`, and filesystem-backed 30/30 respectively.

## Phase 6G-G17S implemented direct-module boundary

G17S adds exactly these direct imports:

```python
from game_market_intel.authentication.oidc_handoff import (
    ApplicationSessionCredentialIntent,
    OidcAuthenticationHandoffOutcome,
    OidcAuthenticationHandoffRequest,
    OidcAuthenticationHandoffResult,
    OidcAuthenticationHandoffService,
)
```

Its exact new Python paths are
`src/game_market_intel/authentication/oidc_handoff.py`,
`tests/unit/test_oidc_handoff.py`, and
`tests/integration/test_oidc_authentication_handoff_postgresql.py`. The five
names remain direct-module-only and are not added to the 28-name authentication
package root. The synchronous service has one public method,
`complete_handoff`, and composes injected pre-auth/AuthDB-2 UoWs only; it owns no
Engine, HTTP, provider, route, Cookie, CSRF, or environment configuration.

Runtime 4 is implemented through G17R/G17S but remains uncomposed and not
user-facing. The database remains `g16v0011`, and FastAPI remains the
filesystem-backed 30/30 application.

## Phase 6G-G17U implemented Auth0 profile boundary

[G17U](../docs/contracts/identity/phase_6g_g17u_auth0_provider_profile_runtime_foundation.md)
implements G17T's pure, synchronous direct-module-only surface:

```python
from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration,
    adapt_auth0_authorization_request,
    build_auth0_provider_claim_policy,
)
```

Its only Python owners are `src/game_market_intel/authentication/auth0_profile.py`,
`tests/unit/test_auth0_profile.py`, and
`tests/integration/test_auth0_protocol_profile.py`. The four-field profile is
immutable and redacted. A1 checks the same intent's exact eight standard values,
then prepends the fixed sign-in/sign-up parameters and reuses the generic URL
bound. C1 constructs the existing deeply frozen claim-policy boundary and checks
only the exact signed attestation child. Trusted composition still owns issuer,
metadata, client, redirect and environment provenance; lexical namespace checks
do not prove ownership. The password-method flag proves neither fresh password
entry nor MFA.

This is an offline foundation, uncomposed and not user-facing. Its acceptance
owners use unit tests and the real protocol adapter with MockTransport and
synthetic RS256 keys. No existing Python, dependency, configuration, storage,
API or package-root export changes. The package remains 28 ordered names;
PostgreSQL remains at `g16v0011`; the current filesystem-backed product remains
30/30. Tenant, Action, live harness, BFF, Cookie/CSRF and browser authentication
require separately approved work and independent closure after this delivery.

## Phase 6G-G17W offline Auth0 Action tooling

[G17W](../docs/phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md)
owns the pure `tools.auth0_post_login_action.render_auth0_post_login_action`
function and its fixed sibling CommonJS body. Pass the existing exact
`Auth0ProviderProfileConfiguration` with four synthetic values. The renderer
revalidates through its public constructor and returns complete deterministic
bytes; the caller alone publishes `gmi-auth0-post-login.cjs` after success.
The body alone is not deployable. No CLI, application configuration, package-root
export, installation script, SDK or npm dependency is added.

Canonical commands run from this worktree's `backend/`, after the existing
Environment/interpreter preflight. Replace notation with absolute task-owned,
repository-external paths and the validated official Node executable:

```text
<backend-local-python> -m pytest tests/unit/test_auth0_action_renderer.py tests/integration/test_auth0_action_claim_parity.py --basetemp <external-pytest-root>
<validated-node> --version
<validated-node> --check <external-synthetic-artifact>
<validated-node> tests/unit/auth0_post_login_action.test.cjs --artifact <external-synthetic-artifact>
<validated-node> tests/unit/auth0_post_login_action.test.cjs --capture <external-synthetic-artifact>
```

Node must be 22.x and at least 22.12.0; G17W acceptance specifically uses the
official standalone v22.23.2 binary. This is a task execution pin, not an Auth0
hosted patch guarantee or a production engine change. Missing or incompatible
Node is a failure, never a skip. Python tests discover Node once through their
child-only PATH, then invoke its resolved absolute path with minimal OS/temp
environment, no startup modules, bounded pipes and a ten-second deadline.
The Node owner uses built-in tests and VM execution with a 1,000 ms synchronous
limit around the actual entrypoint; VM is not an OS security sandbox.

The capture mode reads one bounded UTF-8 JSON event from stdin and writes only
the bounded outcome/claims/denials envelope. It is test-only. Standalone behavior
uses the same canonical synthetic profile and renderer bytes as the Python
parity owner; the latter also tests independent profile variations. All test
artifacts stay outside Git and are never promoted to deployment. Existing strict
`mypy src tests` remains mandatory; the separate renderer check uses
`mypy tools/auth0_post_login_action.py` with child-only `MYPYPATH=src` to resolve
the same local source without adding a package export or typing marker.
Tenant/deployment/binding, harness/live 6a, BFF/Cookie/CSRF/React/6b and hosted
authentication remain separately approved work; the filesystem product is 30/30.

## G17AI PostgreSQL automatic-report history foundation

[Phase 6G-G17AI](../docs/contracts/reports/phase_6g_g17ai_pg_report_history_foundation.md) adds
adapter-private `AutomaticReportRow` and `AutomaticReportArtifactRow` mappings to
the shared metadata and the linear `g17ai0012` child of `g16v0011`. That historical
checkpoint has twelve revisions, eight business tables, 107 columns, 36 indexes,
31 RLS policies and thirteen production functions. Earlier checkpoints and
their acceptance counts remain historical; G17AH retains release-critical and
34-row disposition authority under G15/G16A.

The new 30-column report and eight-column artifact tables use owner-composite
keys, explicit caller-supplied values, bounded JSONB projections, canonical
BYTEA artifacts and minimal-tombstone shapes. The authenticated runtime has only
SELECT/INSERT/DELETE on these tables, with exactly six command-specific owner
policies and ENABLE/FORCE RLS. Downgrade is empty-only under the controlled
migration owner. The canonical `tools.verification.postgresql_foundation`
verifier owns task-only PostgreSQL 18.6 acceptance, including canonical bytes,
owner isolation, transaction/pool behavior and nonempty downgrade preservation.
Its report checks use the typed authenticated Session factory, not a report
repository. Strict typing includes `src`, `tests` and
`tools/verification/postgresql_foundation.py`; actual commands, results, failures
and cleanup are recorded in the G17AI authority.

This foundation does not connect the current service or API to PostgreSQL.
The product still starts without a database and retains the filesystem-backed
30-operation/30-capability contract. G17AI's acceptance remains its historical
storage-only checkpoint.

## G17AJ owner-bound report repository and atomic publication

[Phase 6G-G17AJ](../docs/contracts/reports/phase_6g_g17aj_pg_report_publication.md) adds the internal
`OwnedAutomaticReportHistoryService(uow_factory, clock=...)` with publish, list,
read, delete, read_regeneration_context and explicit reconcile_publication.
The trusted caller supplies a UUID owner; the existing authenticated UoW binds
that owner and its one Session to a narrow report repository. No raw Session or
transaction methods are exposed by the repository.

Publication prepares immutable canonical intent before opening a transaction.
The owner-row lock serializes publication/deletion. At the original G17AJ
checkpoint, publication wrote metadata plus two artifacts and latest-five
retirement in one transaction. R4 replaces that normal eviction path with exact
replay, active-set integrity validation and a five-slot check before insertion;
only an explicit owner deletion frees a slot. A short admission read also runs
before cost reservation, sources or models. A late race preserves the generated
response with capture `conflict` and `report_capacity_full`, without refunding
completed work. New retention metadata is `per_user_five_explicit_delete`; the
exact historical `per_user_latest_five` remains readable/exportable/deletable.
Read/list use a bounded LEFT JOIN snapshot; v1 remains readable/deletable and v2
offers validated same-scope intent. Parent/root retirement preserves descendants.
Writes return durable results only after explicit commit and clean close.
Commit uncertainty and post-commit close failure are separate safe errors.
Reconciliation is read-only current evidence; absent/retired is indeterminate.

At G17AJ, the linear `g17aj0013` child added one hardened owner-lock function,
thirteen column UPDATE grants and one retirement policy. That checkpoint inventory is
13 revisions/8 tables/107 columns/36 indexes/32 policies/14 functions.
The old twelve revisions, mappings, authentication and filesystem behavior remain
unchanged. The canonical PostgreSQL verifier adds an independent service/repository
matrix while preserving the old SQL acceptance; strict typing still includes
`src tests tools/verification/postgresql_foundation.py`.

These are internal backend capabilities. Current FastAPI/React still uses
filesystem storage at 30/30; no startup Engine, connection or migration is added.
Application/BFF composition, real owner/session integration, filesystem
migration/cutover and actual regeneration require subsequent approval.

## G18A explicit session-only HTTP component

[Phase 6G-G18A](../docs/contracts/identity/phase_6g_g18a_bff_session_http.md) composes accepted
session services through `api.bff_session_runtime.build_bff_session_runtime`,
`api.bff_session_http.build_bff_session_router` and
`api.bff_session_app.create_session_bff_app`. The default factory configuration
is disabled: zero routes and no runtime/resource IO. Enabled `auth0` mode needs
an explicit canonical HTTPS origin and an async resource context yielding the
runtime. Missing enabled configuration fails startup. The mode names the
selected direction; this component makes no Auth0 request or login flow.

The explicit app has exactly six operations: GET /api/v1/session (combined
session/CSRF bootstrap), GET /api/v1/sessions, POST /api/v1/session/rotate,
POST /api/v1/auth/logout, DELETE /api/v1/sessions/{session_id}, and
POST /api/v1/sessions/revoke-all. It has no docs, health, report, legacy, login,
callback or synthetic-session endpoint. Every mutation requires exact
application/json, an empty object, same-origin metadata and the existing CSRF
authorization. GET uses the same origin admission. Duplicate security headers
and duplicate session Cookie keys are rejected before service IO.

The runtime receives explicit codec/keyring/UoW/clock/UUID dependencies.
Its resource owner closes its Engines after started service work drains;
one complete synchronous service operation remains in one framework worker.
Safe JSON excludes owner IDs and opaque session tokens. Replacement tokens
travel only through secure __Host-gmi_session Set-Cookie; commit/close uncertainty
retains each original service's distinct Cookie/error disposition. The authority
records exact budgets, status mappings, cancellation and real-PG acceptance.

The current api.app:app stays at 16 operations/16 capabilities without BFF
imports or startup DB connections. Historical legacy30/30 is now retired; the
separate explicit-root local_data_app has five read/delete/health operations.
At the G18A checkpoint, head/inventory were g17aj0013 and 13/8/107/36/32/14. This component
does not protect the existing report API. OIDC HTTP, account UI, full report
owner binding, resource configuration, abuse/readiness, migration, real browser
6b and hosted activation remain separately approved work. Never present a
session router alongside anonymous report/history routes as secure hosting.

## G18B explicit authentication-only HTTP component

[Phase 6G-G18B](../docs/contracts/identity/phase_6g_g18b_oidc_http.md) provides the opt-in
`api.bff_auth_app.create_authentication_bff_app` factory. Its default disabled
configuration constructs no authentication resources and exposes zero routes.
Enabled configuration requires an explicit async resource factory using
`api.bff_auth_runtime.build_bff_authentication_runtime` on the owning loop, with
validated origin/provider/profile, explicit keys, clocks, three UoW families,
endpoint policy, client credential and optional httpx transport. Missing enabled
configuration fails startup; there is no environment-secret loader or ready-made
production launcher.

POST /api/v1/auth/sign-up and sign-in accept same-origin strict empty JSON and
return a bounded authorization URL plus transaction Cookie. GET callback accepts
bounded top-level navigation input, executes real Runtime3/4 and returns only
303 Location: /, clearing tx and setting s1 only after successful durable handoff.
The existing six session routes are reused directly: enabled total nine, with no
new health/report/legacy/debug endpoints or default-app import. Owned workers
keep complete DB transactions off the provider event loop; shutdown drains work,
closes the adapter, then releases external resources. Fixed local budgets are
ten initiations and sixty callbacks per rolling minute, four shared in flight.

The real-PG/synthetic-provider matrix is part of the existing canonical verifier.
It proves HTTP-issued session bootstrap and session operations, not native browser
SameSite/HttpOnly, real Auth0/6a/6b/W8 or hosted readiness. Future React must use
top-level navigation after the same-origin initiation POST. Deployment must
exclude sensitive callback/authorization URLs from upstream access logs. Default
product remains filesystem-backed 16/16 and reports remain unprotected by this
explicit component. See the phase authority for full acceptance/failures, byte
binding, limitations and all nine remaining owners.

## G18C explicit authenticated PostgreSQL report-history BFF

[Phase 6G-G18C](../docs/contracts/reports/phase_6g_g18c_authenticated_report_history_http.md) adds
`api.bff_report_app.create_report_bff_app`. Its async resource factory must use
`api.bff_report_history_runtime.build_report_history_bff_runtime` with the
existing BffAuthenticationHttpConfig and all explicit auth dependencies. The
same AutomaticReportUnitOfWorkFactory feeds auth/session inventory and one
OwnedAutomaticReportHistoryService. Disabled is zero routes/no resource IO;
missing or mismatched enabled dependencies fail startup. No default enabled
app, secret/config loader or production launcher is provided.

Without an explicit research resource factory, enabled report BFF has exactly
thirteen operations: nine reused authentication/session handlers plus GET
/api/v1/reports, GET /api/v1/reports/{report_id}, GET
/api/v1/reports/{report_id}/artifacts/{artifact_kind}, and DELETE
/api/v1/reports/{report_id}. Artifact kind is markdown or json in one operation.
Every request resolves/authorizes its opaque session anew; owner comes only
from that trusted context. GET requires same-origin metadata and no query/body;
DELETE requires the existing CSRF preflight/authorization and strict empty JSON.
Authentication and report UoWs run sequentially within one owned worker and
close before response publication. Shared borrowing drains before auth/client
and external Engine disposal.

List uses safe summaries and per_user_latest_five retention. Detail projects
the existing public schema and safe lineage, preserving the combined wrapper;
it does not publish private descriptors or regeneration capability. Downloads
return stored bytes with exact length/hash, attachment filename derived only
from the validated report ID, no-store and nosniff. Response budgets are list
64 KiB, detail 16 MiB, small/error 16 KiB and each raw artifact 1 MiB. Existing
session and database limits stay unchanged. Missing/retired/other-owner reports
share 404; idempotent deletes share completed. Commit uncertainty and committed
response unavailability are separate 503 outcomes and never trigger retry.

The canonical verifier includes HTTP registration/session-to-PG access and
cross-owner/exact-byte/deletion-fault evidence; the authority records actual
execution, cleanup, final hashes and omissions. Synthetic HTTPS/ASGI and
MockTransport are not browser Save As, real Auth0/6a/6b/W8 or production recovery.
At G18C the inventories were filesystem16/16, legacy30/30, session-only0/6 and
authentication-only0/9. Legacy generation is now retired; current local counts
are formal16/16 and separate held-data maintenance5/four capabilities. No health capability list or
schema/migration is added. G18C itself did not compose search/generation/capture.
G18D adds the optional direct path below; G18E subsequently adds protected
continuation/regeneration. React accounts/report UI, FS migration and deployment
remain uncomposed.
Advanced/Projects remain excluded; the full nine-owner register and gates remain.

## G18D authenticated direct research and PostgreSQL capture

[Phase 6G-G18D](../docs/contracts/reports/phase_6g_g18d_authenticated_direct_research.md) adds the
keyword-only research_runtime_factory to the same create_report_bff_app.
The existing history factory creates auth/history; the research async resource
context receives that actual BffReportHistoryRuntime and yields a
build_direct_research_runtime result with complete trusted AppSettings,
identity/source services and provider dependencies. It owns its source/provider
clients and closes after the app drains all started work. No .env/secret loader,
new app, Engine or UoW family is introduced. Disabled evaluates neither factory.

The optional enabled composition has nineteen operations: the original thirteen
plus aggregate POST /api/v1/game-identities/matches/resolve and five POSTs under
/api/v1/research-reports: igdb-game-profile, wikidata-game-profile,
igdb-wikidata-game-profile, igdb-steam-store-profile and
igdb-steam-store-player-feedback. Each retains its original exact request.
There is no upload/import/publish endpoint, arbitrary URL/source payload,
caller owner/model/prompt/budget or regeneration parameter.

Each POST uses existing session/CSRF and same-origin guards. A bounded 64 KiB
strict JSON reader preserves JSON array semantics; original session/empty-body
limits remain. Process-local rolling limits are search 30/minute with one active
search and all direct generation 10/minute with one active generation. Search
and generated results require a second real authorization with the original
Cookie/CSRF and identical owner/session. Auth transactions close before sources
and models; publication opens only after the completion check closes.

Source clients stay on their loop. The five real services use an optional
ResearchReportSyncExecutor for the complete synchronous report core; old callers
default inline, BFF uses the existing owned worker. Cancellation drains started
workers and prevents later capture; dispatched publication settles before close.
Steam services use a fresh request-local handoff coordinator. In research-only
0/19 mode, age-gate errors retain their meaning with no authenticated browser
continuation. G18E's explicit continuation factory enables bounded retention.

Generation data contains result and history_capture. The validated original
public result retains Markdown/JSON/metadata/coverage. Capture is saved only
after legal committed=True, owner/ID/family binding and clean close; only saved
has /api/v1/reports/{report_id}. save_unavailable, commit_uncertain,
committed_response_unavailable and conflict have null detail_path and fixed safe
warnings. They may accompany a valid current report with HTTP 200; they never
mean confirmed history availability. Invalid identity/publication data returns
no report. No provider/publish retry, reconciliation write or filesystem fallback
occurs. The generation envelope limit is 16 MiB; existing family, artifact,
projection and 16 KiB error limits remain.

At the G18D checkpoint five direct families were composed. Its supplied bounded
source/contract and delivery review is recorded in G18E. React/default FS cutover,
real Auth0/sources/models, actual 6a/6b/W8 and production restore/activation remain
separate.

## G18E owner/session-bound continuation and exact-scope regeneration

[Phase 6G-G18E](../docs/contracts/reports/phase_6g_g18e_owned_browser_regeneration.md) adds the
keyword-only continuation_runtime_factory to the same create_report_bff_app.
Its async context receives the actual BffDirectResearchRuntime and yields
build_report_continuation_runtime(direct, monotonic_clock=..., utc_clock=...).
The direct factory is required. Disabled remains zero; history-only 13 and
research-only 19 remain available; both explicit factories enable exactly 25.
No default enabled launcher or health capability list is added.

Six new POSTs under /api/v1 are research-reports/igdb-steam-store-profile/user-page,
research-reports/igdb-steam-store-player-feedback/user-page,
reports/{report_id}/regeneration-intents, research-reports/regeneration-intents/run,
research-reports/regeneration-intents/igdb-steam-store-profile/user-page and
research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page.
The user-page endpoints retain the original begin/submit/cancel request family.
Intent creation accepts {}; direct execution accepts only regeneration_intent_id.
Private stored descriptors never cross the HTTP boundary.

Initial begin requires a real matching direct-service age-gate grant retained
after a same-owner/session completion check. A saved browser-parent regeneration
uses its validated server-owned metadata-v2 scope instead; it is not evidence
of a new live age-gate detection. Existing coordinator token/nonce and single-use
rules remain. Eligibility is 300 seconds; pairing and intent are 600 seconds,
with original replay semantics and new global bounds of 32 active/128 total
records including replay records and pending pairing reservations. No unexpired
replay is evicted, no failed probe renews a TTL, and restart loses pending state.

Every request reauthorizes its original session/CSRF; wrong owner, session,
purpose, capability or scope fails before token access. Control requests share
60/minute and four active slots. All initial/direct/browser/regeneration report
execution shares the existing 10/minute, one-active generation admission.
Control JSON is 65536 bytes; user-page submit outer JSON is 262144 bytes, with
begin/cancel still limited to 65536. Five-second, depth-32/node-4096 strict
reading, page_html 32768 scalars/131072 UTF-8 bytes and page_url 2048/8192 limits
do not enlarge original parser/source/model budgets.

Real original browser services use the shared owned worker for synchronous report
work. No auth/report transaction spans source/model IO. A claimed flow stays
terminal after source/capsule/parent/DB/cancellation/response failure. Completion
reauthorizes the exact original owner/session and rechecks the parent; G17AJ
finally checks it under its existing owner lock. Children preserve exact scope,
root/parent/generation and rerun_same_scope lineage. Current report, BYTEA and
authenticated downloads retain canonical byte identity and original durability
outcomes. Cancellation drains started workers and dispatched commit/close;
response failure triggers no regeneration, retry, reconciliation or compensation.

Registry state contains bounded control metadata, not HTML, raw reviews, s1/c1
credentials or full reports; private object representations are redacted.
Resource shutdown drains all routers, clears continuation state, then closes
direct and auth resources. This is one-process synthetic/task-PG acceptance,
not multi-instance routing, React integration, native extension/browser/6b,
real Steam age verification, hosted activation or secure erasure.
