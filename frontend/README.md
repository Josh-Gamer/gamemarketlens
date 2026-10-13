# GameMarketLens frontend

React, TypeScript and Vite provide the website, using Tailwind CSS, Base UI
primitives and GameMarketLens components. The backend owns authorization, source
admission, model work, publication and accounting; the browser presents those
states and never grants access itself.

The website supports English, Simplified Chinese and Traditional Chinese, plus
Light, Dark and Follow system. See the [report workflow](../docs/guides/report-workflow.md)
for current user behavior and [runtime baseline](../docs/project/runtime-baseline.md)
for adopted deployment facts. Public registration remains closed.

## Environment and local startup

[package.json](package.json) pins Node 24.21.0; [package-lock.json](package-lock.json)
owns resolved dependencies. Use the existing
[human checkout setup](../docs/guides/local-development.md#human-checkout-setup).
Codex worktrees use automatic Setup under [AGENTS](../AGENTS.md), not manual
dependency repair. There is no root Node workspace.

From `frontend/`, run `npm run dev`. Vite binds `127.0.0.1:5173` and its local
proxy defaults to the backend at `127.0.0.1:8000`; an intentionally different
backend uses process-local `VITE_GMI_BACKEND_ORIGIN`. Start the API using
[the development guide](../docs/guides/local-development.md#default-local-application).

## Main code locations

| Responsibility | Entry |
| --- | --- |
| Routes and workspace composition | [App.tsx](src/App.tsx), [JointReportWorkspace.tsx](src/JointReportWorkspace.tsx) |
| Protected API and session boundary | [bffTransport.ts](src/bffTransport.ts), [AccountSessionBoundary.tsx](src/AccountSessionBoundary.tsx) |
| Library, reading and languages | [RecentReportsWorkspace.tsx](src/RecentReportsWorkspace.tsx), [ReportLanguagePanel.tsx](src/ReportLanguagePanel.tsx) |
| Shared presentation and artwork | [components](src/components/), [PrivateGameVisual.tsx](src/components/PrivateGameVisual.tsx) |
| Verified build output | [webBundle.ts](src/build/webBundle.ts), [vite.config.ts](vite.config.ts) |
| Tests and fixtures | Adjacent `*.test.ts(x)` files, [test support](src/test/), [offline tools](tools/) |

The [feature map](../docs/architecture/overview.md#feature-to-code-navigation)
connects these components to API methods, backend owners and tests. The
[WebExtension](../webextension/README.md) has a separate build and explicit user
permission flow; it is not background website collection.

## Behavior and security boundaries

- Search and selection do not generate reports. New research and translations
  are explicit admitted actions; reopening or switching saved versions does
  not repeat model work.
- Account/session changes invalidate private UI state. Saved report and image
  reads retain current owner/session checks; private bytes are not public assets.
- Saved-image reads do not silently fetch replacements from a provider. Missing,
  expired or disallowed images leave the report readable; use the permitted
  retry action when offered. PDF imagery has its own authorization boundary.
- Daily allowances, saved capacity, execution occupancy and fee recovery are
  separate. A stopped request is not proof of cancellation, refund or settlement.
- The retired workbench is not part of this application. Existing local Project
  data remains under the [held-data guide](../docs/guides/legacy/README.md).

For details use [language handling](../docs/project/report-language-translations.md),
[artwork recovery](../docs/project/recovered-report-artwork.md),
[account experience](../docs/project/account-login-experience.md) and
[source limits](../docs/product/source-support.md). Typography and asset custody
belong to [font provenance](src/assets/fonts/README.md) and the
[regional font record](../docs/project/traditional-interface-typography.md);
do not duplicate their inventories here.

## Build profiles and hosting

Missing `VITE_GMI_APP_PROFILE`, or exact `local`, selects the local filesystem
API. Exact `protected` selects the report BFF; empty or unknown values fail.
URL parameters, browser storage and failed requests cannot change the profile.

Protected builds require trusted HTTPS and same-origin relative `/api/v1`
requests. Nonempty `VITE_GMI_API_BASE` is rejected. Session/CSRF state stays in
memory; OIDC tokens, credentials, owner IDs and provider settings must never
enter `VITE_*` values. Explicit profile builds and tests disable Vite
environment-file loading.

For a protected build, use a **fresh terminal**, from `frontend/`:

```powershell
$env:VITE_GMI_APP_PROFILE = 'protected'
$env:VITE_GMI_API_BASE = ''
npm run build
```

Close that terminal afterward so the process settings do not affect a later
local build. Use `local` for an explicit local build. The Vite HTTP proxy is
only for local development, not protected browser acceptance.

Each build emits `.vite/manifest.json` and `gmi-web-bundle.json`, binding the
profile and complete asset graph to hashes. Serve the entire output through the
[backend Web factory](../backend/README.md#same-origin-protected-web-entry);
do not relabel, mix or copy a descriptor onto unrelated assets. Generated output
remains ignored. For an isolated output use
`npm run build -- --outDir dist/<task-build>`. Full format and asset limits live
in [Web delivery](../docs/contracts/operations/phase_6g_g18h_protected_web_delivery.md),
[management inventory](../docs/project/protected-administration-policy.md#finite-management-build-inventory)
and [font admission](../docs/project/traditional-interface-typography.md#finite-font-admission).

Render builds the protected frontend and serves it with the Python API on one
HTTPS origin; there is no separate static service. Code deployment follows
actual CI. Dashboard/API manage production configuration independently of
`render.yaml`; consult the [deployment runbook](../docs/project/deployment-documentation-maintenance.md#independent-render-configuration--current).
Historical finite trial profiles are not today's deployment state or permission.

## Build and test commands

Run from `frontend/` after the existing setup:

| Command | Purpose |
| --- | --- |
| `npm run build` | TypeScript build and Vite output for the selected profile |
| `npm run typecheck` | TypeScript project checks |
| `npm run test:reports` | Retained reports test project |
| `npm run test:all` | All retained frontend projects; currently the same reports project |
| `npm test` | Interactive Vitest watch mode |

Use [verification selection](../docs/contracts/contributing/verification-selection.md)
and [Vitest process rules](../docs/contracts/contributing/vitest-processes.md) to
choose focused local feedback; actual CI owns complete applicable suites.
Do not use watch mode as a completed acceptance result. Relevant UI changes
also require keyboard, narrow-screen and actual browser zoom checks under the
[browser contract](../docs/contracts/contributing/browser-and-temp-verification.md);
unit tests and 640-pixel emulation do not establish real 200% acceptance.

Continue with [local development](../docs/guides/local-development.md),
[architecture](../docs/architecture/overview.md) or [current handoff](../PROJECT_HANDOFF.md).
Dated evidence belongs to its existing topic, including
[whole-site delivery](../docs/project/gamemarketlens-website-redesign.md) and
[retirement boundaries](../docs/project/legacy-frontend-retirement.md).
