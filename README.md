# GameMarketLens

Evidence-backed game market research with inspectable sources, multilingual
reports, and saved research history.

GameMarketLens brings game facts, sampled player feedback, professional criticism
and pricing into one report. Readers can follow sources, distinguish observations
from analysis, and see where the available evidence is incomplete.

[Open GameMarketLens](https://gamemarketlens.com/) ·
[Report workflow](docs/guides/report-workflow.md) ·
[Sources and limitations](docs/product/source-support.md)

## What you can do

- Search for a game and confirm its identity before starting research.
- Read fourteen-section reports with sources, coverage and limitations.
- Save research and reopen it from your Library without repeating model work.
- Read English, Simplified Chinese and Traditional Chinese versions of the same
  research, and download a complete PDF. Adding or retrying a language version
  is a separate explicit model operation; switching saved versions is not.
- Use the optional browser extension to submit a permitted same-game Steam page.
- With separately granted administrator access, inspect incidents and fees,
  manage account allowances, and acknowledge notifications without changing
  execution or fee state.

The interface supports English / 简体中文 / 繁體中文 and Light / Dark / Follow system.
Library dates follow the browser's time zone; precise stored UTC remains
inspectable. Report evidence and PDF dates keep explicit UTC.

## Access and evidence limits

This is a **controlled-access, noncommercial portfolio project** for the author
and approved reviewers. Public registration and arbitrary-user research are
closed. Authentication, account isolation, source permissions, service capacity
and cost controls remain required. Reports remain until manual deletion under
the adopted private-access profile; deletion is not secure erase or full account
closure.

A report can be useful with partial coverage. Sampled reviews are not a
representative survey, citations are not a truth score, and prices are not sales
or revenue. Supplier implementation does not establish unrestricted public or
commercial source-use permission. Wider quality, human, accessibility, recovery
and release acceptance remain open; see [responsibilities](docs/project/responsibilities.md).

## Architecture and deployment

React/TypeScript provides the website. A Python/FastAPI modular monolith owns
identity, source acquisition, evidence, report generation and publication.
Protected deployments use Auth0 for sign-in and PostgreSQL for owner-scoped
reports, permissions, accounting and recovery. Provider clients sit behind
bounded source/model admission. Saved reads and exports do not generate research.

Render serves the built frontend and API together. Normal main-branch delivery
runs GitHub Actions before the service automatically deploys an accepted business
change. Dashboard/API manage online configuration; render.yaml is a rebuilding
reference and does not automatically apply production settings. The
[configuration runbook](docs/project/deployment-documentation-maintenance.md#independent-render-configuration--current)
records the independent management boundary and verification evidence.
[Runtime baseline](docs/project/runtime-baseline.md) owns adopted production facts;
[architecture](docs/architecture/overview.md) owns code navigation.

## Start here

| You want to… | Read |
| --- | --- |
| Use and interpret reports | [Report workflow](docs/guides/report-workflow.md), [source support](docs/product/source-support.md), [samples](docs/guides/samples-and-screenshots.md) |
| Develop locally | Quick start below and [local development](docs/guides/local-development.md) |
| Find a feature's code and tests | [Architecture and feature navigation](docs/architecture/overview.md) |
| Maintain or continue work | [AGENTS](AGENTS.md), [current handoff](PROJECT_HANDOFF.md), [documentation index](docs/README.md) |
| Operate or recover retained data | [Operations](docs/operations/README.md), [custody](docs/project/custody.md), [local data maintenance](docs/guides/legacy/README.md) |
| Inspect a dated decision or release | [History](docs/history/milestone_history.md); the existing [v0.9 release](https://github.com/Josh-Gamer/gamemarketlens/releases/tag/v0.9-provider-neutral-game-research) retains its original evidence scope |

## Local quick start

Python3.12 or3.13 is supported. The backend, frontend and WebExtension are sibling workspaces; run commands from the stated working directory.

For a human's fresh checkout, from repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Codex worktrees use automatic Environment Setup instead; agents must follow [AGENTS](AGENTS.md) rather than manually repairing dependencies.

For a credential-free verification path from `backend/`, supply a new empty external directory:

```powershell
.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke --output-root <new-external-task-owned-directory>
```

Replace the placeholder with a real repository-external task-owned path. The verifier runs two isolated formal-report CLI paths and creates one mock Markdown/JSON pair, with network/provider isolation. Ordinary product commands under ambient provider configuration are not automatically offline.

For local application development, from `backend/`:

```powershell
.venv\Scripts\python.exe -m uvicorn game_market_intel.api.app:app --reload
```

The factory does not automatically load `.env`. A human who intentionally uses an untracked local file must opt in explicitly with `--env-file .env` from `backend/`. Never commit or display that file.

In another terminal from repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Vite uses127.0.0.1:5173 and the backend defaults to127.0.0.1:8000. See [local development](docs/guides/local-development.md) for port/profile/history settings. These commands were statically checked for this documentation update; no server or provider was run to validate them.

## Other development surfaces

The default local API uses filesystem reports without implicit accounts or
PostgreSQL. The [maintenance backend/CLI](docs/guides/legacy/README.md) is an
explicit-root read/delete path for retained data; the former generation/capture
workbench is retired. The [optional extension](webextension/README.md) has
separate formal, offline and hosted acceptance boundaries.

Commands above were statically checked; this documentation update does not
claim a fresh server, provider or public acceptance run. For current work and
open gates, use the [rolling handoff](PROJECT_HANDOFF.md).
