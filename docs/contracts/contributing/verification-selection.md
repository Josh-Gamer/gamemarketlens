# Verification Selection — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 716–890 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Tests and quality gates

- Tests must remain offline and must not call live model or data-provider APIs.
- `backend/conftest.py` owns collection-early provider isolation. Before test-module
  collection it removes exactly `GMI_PROVIDER`, `OPENAI_MODEL`,
  `GMI_RESEARCH_REPORT_PROVIDER`, `GMI_RESEARCH_REPORT_OPENAI_MODEL`,
  `OPENAI_API_KEY`, `GMI_IGDB_CLIENT_ID`, and `GMI_IGDB_CLIENT_SECRET` from the
  pytest process through test-owned monkeypatch state and restores process state
  at unconfigure. It never reads or records their prior values.
- The same pytest boundary blocks DNS, outbound socket activity, and construction
  of real synchronous or asynchronous OpenAI SDK clients. Direct
  `socket.create_connection`, `socket.socket.connect`, and
  `socket.socket.connect_ex` remain blocked. The only socket helper retained is
  an authenticated private loopback `socketpair` used by Windows event loops so
  in-process FastAPI `TestClient` continues to work; it is not a general
  localhost or external-host allowlist.
- Tests that exercise provider selection must explicitly own synthetic settings,
  injected fake clients, or fake transports in test scope. Ambient machine
  configuration is never test input, and a synthetic API key never authorizes a
  real SDK client or provider request.
- Each reproducible bug fix requires a regression test when reasonable.
- Verify in proportion to the approved change. Runtime slices normally require
  formatting, linting, type checks, focused tests and applicable offline suites.
  For frontend suite selection, use the report/legacy rule below; backend,
  extension and explicit phase acceptance gates keep their own scope.
  Additional final static checks, including a repeated `git diff --check`,
  follow the general proportional rule below and are not automatically required
  when they add no necessary evidence. This does not waive required test gates.
- A pure Markdown slice may omit runtime gates only when no source, frontend,
  tests, dependencies, config, data, assets, command contract, report/export
  behavior, or runtime behavior changed. Report omitted gates as omitted, not
  passed.
- Repository-wide strict mypy always includes both production code and tests.
  The complete `src tests` zero-error gate is owned by the actual material CI run
  when CI is available. Local focused typing is feedback, not that complete pass;
  do not duplicate both complete platform targets locally by default.
- A no-new-errors or baseline-delta result cannot replace a full zero-error pass.
  Baseline type debt is not an exemption, and focused mypy cannot substitute for
  the repository-wide gate.

### Local feedback and CI acceptance ownership

Before verification, record the changed owners, focused regression commands and
any checks that CI cannot provide. For ordinary approved maintenance, local work
owns worktree/interpreter/Setup health, formatting/linting, affected type checks
and focused regressions. Actual material CI owns the complete offline backend,
complete Linux/win32 typing, canonical CLI, and the applicable frontend/extension
suite and build. Do not run those complete suites locally and then again in CI
by default. A green older commit does not substitute for the current material CI.

Keep necessary local Windows-specific runtime, task-PG/migration/permission,
native browser/200% and other explicit acceptance outside CI. Run the affected
platform tests; a complete local suite needs a concrete wider risk, unavailable
CI, an explicit full-local requirement, or version/release acceptance. Linux
win32 typing is not Windows runtime, and ordinary pytest is not task-PG.

Once focused checks pass, commit/push through the approved delivery contract and
await the real required CI. Failures still require diagnosis and a scoped fix;
do not retry unchanged failures or relax assertions. After a fix, rerun affected
local checks and let the corrected material CI own its complete gate. Record
unrun local suites as NOT RERUN - CI-owned, never as local passes. Existing
historical failures and explicit slice requirements remain unchanged.

### Frontend report and legacy test selection

The user-approved frontend grouping keeps the explicit legacy workbench covered
without making its whole suite a default gate for every report-only change.
`frontend/vite.config.ts` owns two disjoint projects; `npm run test -- --run`
and `npm run test:all` still run both with the existing runner defaults.

- Report-only leaf changes: run focused regressions and `npm run test:reports`.
  This group includes default-entry/hidden-legacy and retained-draft checks,
  account/transport/report contracts and shared compatibility helpers.
  The selected complete group runs in CI; local feedback uses affected tests.
- Legacy-only changes: run focused regressions and `npm run test:legacy`, plus
  affected report compatibility tests. At minimum retain the default-entry and
  public-profile checks (`App.reportOnly.test.tsx`, `applicationProfile.test.ts`).
- Shared code or cross-surface contracts, account/session or transport behavior,
  common UI/focus/theme, test setup/configuration/dependencies, uncertain impact,
  or complete version/release acceptance: run `npm run test:all`.
- Keep mixed-purpose suites in reports unless a reviewed split preserves all
  coverage. Only explicitly listed legacy files leave reports; new files enter
  reports by default and must be classified during review. When grouping changes,
  compare Vitest collection with the complete file inventory: no omissions or
  duplicates, and verify the complete suite.

This changes frontend scheduling, not support or product scope. Do not delete,
blanket-skip or weaken legacy assertions to obtain a pass. Record which groups
ran and which were outside the applicable scope; never call a partial run a full
pass. The cost-first timeout rule, process preflight, serial heavy-suite policy,
typecheck/builds and separately required native/backend/extension gates remain.
An explicit task requiring the full frontend gate still wins. G18F.1 changes
shared session behavior, so its full frontend and mandatory native gates remain.

### Main CI and existing-origin deployment

[G18L](../operations/phase_6g_g18l_check_gated_deploy.md) owns the minimal `GMI CI` workflow
and its single `Required offline checks` job. Every main push receives an uncapped
whole-push scope check. Only root AGENTS, PROJECT_HANDOFF, PROJECT_PHASE_CONTEXT,
README and `docs/**` are documentation exclusions; backend README, dependencies,
locks, workflow and Render configuration remain business inputs. Keep these exact
exclusions aligned with Render build filters. Documentation gate success is not
new business acceptance. [G18L.3](../operations/phase_6g_g18l_3_backend_frontend_ci.md)
supersedes the G18L.1/G18L.2 finite internal-backend allowlist for future pushes.
Canonical `backend/**` business inputs, alone or with ordinary documents, retain
full backend CI and skip all six frontend installation/typecheck/test/build
steps. This includes backend API/session/services/export, CLI/verifiers, package
metadata, dependencies, migrations and tests. Backend README remains a business
input. Five exact browser/CI owners retain frontend `test:all`:
`backend/src/game_market_intel/api/web_bundle.py`,
`backend/tests/unit/test_web_bundle.py`,
`backend/src/game_market_intel/sources/steam_store_browser_capsule.py`,
`backend/tools/verification/ci_contract.py` and
`backend/tests/unit/test_ci_contract.py`.
Frontend dependencies/configuration, workflow/Render configuration, unknown or
noncanonical business paths and mixed frontend/backend changes retain
`test:all`. The finite frontend leaves retain their narrower groups and legacy
report-entry/profile compatibility when no other business scope is mixed in.
Empty/unknown scope and workflow_dispatch retain the full baseline. Whole-push
rename/delete coverage, extension scheduling and required-step validation remain
unchanged. A skipped frontend gate is not frontend compatibility acceptance;
explicit complete acceptance requirements and historical results still apply.
Scope exclusions and required step outcomes are validated explicitly; failure, cancellation or missing work
must never qualify a business deployment. Hosted bootstrap/activation and current
switch state are distinct facts in the phase and status records.

This is the existing personal portfolio service only. Keep Blueprint Auto Sync,
PR previews, public registration and research closed. CI has no production secrets,
live database/source/model access or migration authority. Disposable hosted runners
may install the existing dependencies; this grants no local Environment recovery.
Free-minute limits remain account-wide and finite. No domain purchase is pending.

### Canonical offline CLI verification

Ordinary maintenance and Release acceptance for credential-free CLI behavior
MUST use the repository-owned verifier from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke `
  --output-root <repository-external-task-owned-GUID-root>
```

Do not execute its seven acceptance commands directly under ambient provider
configuration and describe that execution as offline acceptance. Raw CLI execution
is reserved for explicitly approved product or provider behavior. The canonical
verifier owns an external empty child working directory for each command, reads no
repository `.env`, scrubs all child `GMI_*` and `OPENAI_*` values before setting
the two mock authorities, runs network and OpenAI-constructor guard probes before
importing the CLI, requires zero provider calls and zero outbound network, stops on
the first failure, and never retries. Accepted attempts and excluded attempts must
remain explicit. Any accidental provider activity is a hard stop, not a warning.
Isolation must not remove or disable normal user-configured OpenAI product behavior.

Canonical commands when the respective local gate is required, subject to the
verification-owner policy and interpreter preflight below. This is not a default
instruction to duplicate CI's complete suites. Resolve the current worktree's
backend and run the selected Python gates from `backend/`:

```powershell
$Repo = (Get-Location).Path
$Backend = Join-Path $Repo "backend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Missing current-worktree backend Python virtual environment."
}

Set-Location -LiteralPath $Backend
& $Python -m ruff format --check .
& $Python -m ruff check .
& $Python -m mypy src tests --cache-dir $MypyCache
& $Python -m pytest --basetemp $FullBaseTemp
git diff --check
```

<!-- End of retained source segment. -->
