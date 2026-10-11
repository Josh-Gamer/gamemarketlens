# Local development and offline review

Status: commands statically checked against the current workspaces; they were not executed as live application acceptance in the documentation task. Python metadata requires3.12 or3.13. Backend, frontend and WebExtension are independent sibling workspaces; there is no root package.json.

## Codex worktrees

Automatic Environment Setup owns dependencies. Agents must read [AGENTS](../../AGENTS.md) and the mandatory interpreter/verification rules, use this worktree's `backend/.venv/Scripts/python.exe`, and stop on an unhealthy setup. The following manual installation instructions are for a human's ordinary fresh checkout, not permission for an agent to bypass Setup.

## Human checkout setup

From repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

In a second terminal, from repository root:

```powershell
cd frontend
npm ci
```

[Backend metadata](../../backend/pyproject.toml) owns Python dependencies; frontend's checked-in package-lock owns Node dependencies. No database is required for the default local filesystem composition.

## Default local application

Run from `backend/`:

```powershell
.venv\Scripts\python.exe -m uvicorn game_market_intel.api.app:app --reload
```

The factory does not automatically load `.env`. If a human intentionally chooses an untracked local file, explicitly add `--env-file .env` from `backend/`; never display or commit it. Ambient configured providers can affect ordinary product commands; “local” does not guarantee offline execution.

Run from `frontend/`:

```powershell
npm run dev
```

Vite binds127.0.0.1:5173 and proxies to127.0.0.1:8000 by default. When intentionally selecting another backend port, set `VITE_GMI_BACKEND_ORIGIN` in that frontend process. Default report-history capture is separately enabled by a backend-controlled `GMI_REPORT_HISTORY_ROOT`; the browser never chooses the root. Legacy Project storage is independently configured.

## Credential-free CLI acceptance

From `backend/`, use the repository-owned isolation verifier with a **new, empty, repository-external task-owned directory**:

```powershell
.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke --output-root <new-external-task-owned-directory>
```

The angle-bracket value is a placeholder, not a literal command argument. The verifier owns the two retained formal-report CLI paths, one mock Markdown/JSON pair, clean child working directories, provider-environment isolation and blocked outbound/OpenAI construction. It reads no repository `.env`. Ordinary `research-report` commands are not automatically offline under ambient configuration; retired `sample`, `custom`, `custom-preview` and `examples` commands are unavailable.

Retained formal examples, historical sample inputs and held-data commands are described under [backend](../../backend/README.md). [Backend retirement](../project/legacy-backend-retirement.md) supersedes the old legacy command inventory; historical formats and custody duties remain.

## Verification and protected builds

From `frontend/`: `npm run typecheck`, `npm run test:reports`, `npm run test:all`, `npm run build` exist. Reports is the sole retained frontend project; both test scripts collect it. The retired workbench has no frontend test group. Select tests by actual changed scope and CI ownership; these are not instructions to duplicate all complete suites locally. WebExtension independently supplies typecheck/test/build/build:test.

Protected administration is optional: `GMI_BFF_ADMINISTRATION_MODE` defaults to
`disabled`; its supported opt-in value is `candidate`. Enabling it also requires
`GMI_BFF_ADMINISTRATION_DATABASE_URL` for a separately admitted login in the same
database, with only the `gmi_administration_runtime` capability. Ordinary request,
password and operator credentials cannot substitute for this restricted web role.
The exact SC26 catalog, password-security composition and controlled account grant
must be admitted; configuration never grants an account or runs a migration.
SC25 remains supported with management disabled. The loopback-only
`frontend/tools/administration-smoke.mjs` serves synthetic UI acceptance without
provider/database/Auth0 access; it is not production authorization or evidence.
See the [management record](../project/protected-administration-policy.md) for
migration, verification and adoption boundaries. Do not place credentials in
commands, tracked files or browser inputs.

Protected BFF/Web delivery has explicit finite configuration and separate database/identity authority. Building code is not permission to configure production, start live research or create resources. Follow [architecture](../architecture/overview.md), [verification rules](../contracts/contributing/verification-selection.md) and the [backend workspace](../../backend/README.md). Explicit-root local held-data read/delete access is described [separately](legacy/README.md).
