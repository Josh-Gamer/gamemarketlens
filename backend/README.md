# GameMarketLens backend

Python/FastAPI owns game identity, source acquisition, evidence, report
generation, publication, account isolation and recovery. This workspace also
provides the retained formal-report CLI and explicit-root local data maintenance.
React and the WebExtension are separate sibling workspaces.

Start with [local development](../docs/guides/local-development.md) for setup and
offline verification, or the [feature map](../docs/architecture/overview.md#feature-to-code-navigation)
to find an API, its owner and tests. This README is a developer entry, not a
production adoption or migration runbook.

## Environment and local startup

[pyproject.toml](pyproject.toml) owns dependencies and supports Python 3.12 or
3.13. Use this workspace's `.venv`; run the commands below from `backend/`.
Human checkout installation is documented once in the
[development guide](../docs/guides/local-development.md#human-checkout-setup).
Codex worktrees use automatic Setup and the applicable [contributor rules](../AGENTS.md);
agents must not install or repair dependencies manually.

The default application is filesystem-backed and requires neither PostgreSQL nor
an account. It exposes formal report operations, not the retired workbench:

```powershell
.venv\Scripts\python.exe -m uvicorn game_market_intel.api.app:app --reload
```

The application factory does not automatically load `.env`. A human who
intentionally uses an untracked local file must explicitly add `--env-file .env`
from this directory. Never display or commit it. Ordinary product commands can
use ambient provider configuration; local execution is not necessarily offline.
IGDB client ID and secret must belong to the same Twitch application.

The API defaults to `127.0.0.1:8000`. If selecting another port, set the frontend
process's `VITE_GMI_BACKEND_ORIGIN` accordingly. Optional
`GMI_REPORT_HISTORY_ROOT` enables backend-controlled local report history;
`GMI_PROJECT_STORAGE_ROOT` has a separate held-data purpose.

## Build and test

Hatchling builds the `src/game_market_intel` package using
[pyproject.toml](pyproject.toml); this does not package the frontend or provision
a database. Use the existing Setup/CI environment rather than installing another
build tool for routine work.

Run focused tests with `.venv\Scripts\python.exe -m pytest <test-path>`.
Quality commands are `-m ruff check .`, `-m ruff format --check .` and
`-m mypy src tests`, using the same interpreter. Select checks under the
[verification policy](../docs/contracts/contributing/verification-selection.md);
actual CI owns complete applicable suites.

Use the [credential-free CLI verifier](../docs/guides/local-development.md#credential-free-cli-acceptance)
for offline acceptance. The retained CLI exposes `research-report list/run`
and explicit-root `projects list/show/delete`; ordinary commands are not
credential-free acceptance substitutes. Historical examples in `data/` are
inputs and evidence, not instructions to restore retired commands.

PostgreSQL and native-browser verification require their own isolated resources
and authorization; an API test does not prove browser acceptance. The special
[Auth0 Action tooling](../docs/phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md)
retains its separate Node runtime and synthetic-artifact requirements, independent
of the frontend's Node pin.

## Main code locations

| Responsibility | Entry |
| --- | --- |
| Local API and CLI | [api/app.py](src/game_market_intel/api/app.py), [cli.py](src/game_market_intel/cli.py) |
| Protected configuration and composition | [bff_application_config.py](src/game_market_intel/api/bff_application_config.py), [protected_app.py](src/game_market_intel/api/protected_app.py) |
| Research and evidence pipeline | [services](src/game_market_intel/services/), [source adapters](src/game_market_intel/sources/) |
| Persistence and publication | [storage](src/game_market_intel/storage/), [migrations](alembic/) |
| Web and Render entry | [protected_web_app.py](src/game_market_intel/api/protected_web_app.py), [render_entry.py](src/game_market_intel/api/render_entry.py) |
| Offline checks and operator tools | [tools](tools/), [tests](tests/) |

The [architecture guide](../docs/architecture/overview.md) maps individual features
to routes, code, tests and external dependencies. [Source support](../docs/product/source-support.md)
owns current supplier capabilities and limitations.

## Historical local data maintenance

For authorized read/delete access to existing Project/D1 data, configure the
exact existing root with `GMI_PROJECT_STORAGE_ROOT` and run:

```powershell
& .\.venv\Scripts\python.exe -m uvicorn `
  game_market_intel.api.local_data_app:create_local_data_app `
  --factory --host 127.0.0.1
```

This separate factory exposes health, Project list/show, exact decision-context
read and Project delete. Without a root it returns 503; startup does not scan data
or construct providers. Bind only to loopback: this is not an authenticated
hosted product. Default formal/protected applications do not mount these routes.

CLI `projects list/show/delete --project-storage-root <explicit-root>` also
remains. Deletion includes private sidecars but not original inputs or separate
exports. Follow the [held-data guide](../docs/guides/legacy/README.md) and
[custody rules](../docs/project/custody.md); retirement did not erase retained data
or authorize new analysis/capture.

## Restricted operator work

Account export, disablement and cache cleanup remain separately authorized
operations, not developer startup steps. Their existing owners retain request
formats, role requirements, receipts, limitations and recovery evidence:

- [Owner data export](../docs/r4_owner_data_export.md).
- [Account disablement](../docs/contracts/identity/phase_6g_r4_account_disablement.md).
- [Saved visual cleanup](../docs/project/saved-visual-cache-cleanup.md).
- [Operations and recovery](../docs/operations/README.md).

## Configured protected BFF entry

The separate `game_market_intel.api.protected_app:create_protected_app` factory
defaults to disabled: no routes or clients/pools. Enabled configuration is finite
and fails closed. The [configuration owner](src/game_market_intel/api/bff_application_config.py)
and applicable [contract](../docs/contracts/operations/phase_6g_g18g_configured_bff_entry.md)
define its inputs; the [runtime baseline](../docs/project/runtime-baseline.md)
identifies adopted versions. Historical key/route counts are not a current recipe.

```powershell
& .\.venv\Scripts\python.exe -m uvicorn `
  game_market_intel.api.protected_app:create_protected_app `
  --factory --host 127.0.0.1 --workers 1 --lifespan on `
  --no-access-log --no-proxy-headers --log-level info
```

Use a controlled supervisor environment without implicit `UVICORN_*` overrides.
Do not add `--reload` or `--env-file`, put credentials/keyrings in command
arguments, or substitute ordinary database credentials for restricted roles.
Startup performs read-only role/catalog admission; it does not create roles,
migrate, issue grants or generate keys. Optional administration uses its own
restricted role and independent account grants.

Loopback HTTP is only an internal/process binding. A protected browser workflow
requires trusted HTTPS, same-origin hosting/callbacks, Secure cookies and origin
checks. Session, fee, execution occupancy and publication states remain separate;
shutdown or an unknown response must not be interpreted as a refund or success.

## Same-origin protected Web entry

Use `game_market_intel.api.protected_web_app:create_protected_web_app` with the
same single-worker/lifespan/logging options and explicitly chosen HTTPS
termination. Set `GMI_WEB_BUNDLE_ROOT` to an absolute path containing one complete
[protected frontend build](../frontend/README.md#build-profiles-and-hosting).
Startup validates its profile, dependency graph and hashes; local, incomplete,
mixed or changed output fails closed. No runtime build or anonymous fallback
occurs. New disk bytes take effect only after a successful new startup.

Public HTML shells contain no private report. Report reads, downloads and saved
artwork retain session/owner checks and distinct source/image permissions.
Reopening reads saved images; a cache miss does not authorize another provider
acquisition. Web and PDF image paths retain separate bounds. See
[Web delivery](../docs/contracts/operations/phase_6g_g18h_protected_web_delivery.md),
[artwork recovery](../docs/project/recovered-report-artwork.md) and
[saved visual custody](../docs/project/durable-saved-report-visual-cache.md).

## Deployment and further reading

[Render's entry](src/game_market_intel/api/render_entry.py) serves the protected
Web/API composition. Dashboard/API manage online configuration; `render.yaml`
is a checked rebuilding reference, not an automatic production configuration
source. CI-gated code deployment remains separate. Consult the
[configuration and shutdown runbook](../docs/project/deployment-documentation-maintenance.md#independent-render-configuration--current)
before operational work; building or testing grants no production authority.

| Question | Maintained owner |
| --- | --- |
| Adopted schema, session and platform facts | [Runtime baseline](../docs/project/runtime-baseline.md) |
| Identity, data and migration constraints | [Identity/data architecture](../docs/architecture/identity-and-data.md), [contract catalog](../docs/contracts/README.md) |
| Source acquisition, model work and reports | [Reports/sources architecture](../docs/architecture/reports-and-sources.md), [daily admission](../docs/project/daily-product-admission.md) |
| Current work and outstanding gates | [Handoff](../PROJECT_HANDOFF.md), [responsibilities](../docs/project/responsibilities.md) |
| Website behavior | [Report workflow](../docs/guides/report-workflow.md) |

Historical migration, role, fee, session and publication contracts retain their
independent lifecycles. The [preceding backend entry](https://github.com/Josh-Gamer/gamemarketlens/blob/0f8a38ab54e526ce72b5b13bc885a5e4022a85f8/backend/README.md)
preserves dated phase inventories and old recipes. Read their linked contract
only when relevant; old activation states and finite trial examples are not
current configuration or approval.

## R4 controlled Steam Store configuration

This historical inbound anchor now routes to the existing
[Steam Store configuration contract](../docs/contracts/sources/phase_6g_r4_steam_store_enablement.md).
Its bounded trial example and acceptance are historical. Use
[source support](../docs/product/source-support.md) and the
[runtime baseline](../docs/project/runtime-baseline.md) for current behavior;
do not apply an expired example to production.
