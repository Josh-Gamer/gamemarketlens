# GameMarketLens

**English (current)** · [Simplified Chinese](README.zh-CN.md) ·
[Traditional Chinese](README.zh-TW.md)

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
  research, and download a PDF with a concise appendix and links to protected
  saved Evidence. Adding or retrying a language version is a separate explicit
  model operation; switching saved versions is not.
- Use the optional browser extension to submit a permitted same-game Steam page.
- With separately granted administrator access, inspect incidents and fees,
  manage account allowances, and acknowledge notifications without changing
  execution or fee state.

The interface supports English / Simplified Chinese / Traditional Chinese and
Light / Dark / Follow system.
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

Python 3.12 or 3.13 is supported. The backend, frontend and WebExtension are sibling workspaces; run commands from the stated working directory.

For a human's fresh checkout, from repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Codex worktrees use automatic Environment Setup instead; agents must follow [AGENTS](AGENTS.md) rather than manually repairing dependencies.

For local application development, run from `backend/`:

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

Vite uses `127.0.0.1:5173` and the backend defaults to `127.0.0.1:8000`.

For development, offline verification and historical local data maintenance, see
[the development guide](docs/guides/local-development.md).
