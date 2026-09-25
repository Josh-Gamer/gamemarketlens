# Maintenance.6 — Top-Level Python Backend Workspace Migration and Root-Orchestration Rebaseline

## Classification and reason

Maintenance.6 is a repository-structure refactor, Python backend build/workspace
boundary migration, Codex Environment lifecycle rebaseline, and current-command
alignment. The user selected it because the confirmed future direction includes a
separately approved Docker and cloud-deployment lifecycle. This maintenance slice
creates only the explicit prerequisite boundary; it does not implement Docker,
deployment, productionization, or a service split.

## Starting authority and delivery path

The exact starting GitHub pushed `main` authority is:

- commit `a0d03516c9d64fabd12fc9108716b9a27ee28377`;
- title `docs: record Maintenance.5 push status`;
- tree `c8657c0670a786b76b4b56b6bca4f880fef56dfe`;
- sole parent `2d8627657cca85af066d581611ac9afdee9e173c`.

Delivery uses one isolated local feature branch/worktree and direct
fast-forward delivery to `main`. No remote feature branch, pull request, merge
commit, force push, tag, GitHub Release, or repository-metadata change is part of
this slice.

## Target ownership and tree

The repository root remains the orchestration and public-navigation owner. The
Python modular monolith moves as one build/workspace boundary:

```text
backend/
  .env.example
  README.md
  pyproject.toml
  conftest.py
  data/
    examples/
    research_reports/
    sample/
    templates/
  src/
    game_market_intel/
  tests/
  tools/
    __init__.py
    diagnostics/
frontend/
webextension/
docs/
.codex/
AGENTS.md
PROJECT_HANDOFF.md
README.md
other repository-level control files
```

Generated Python state is backend-owned at `backend/.venv/` and backend-local
Ruff, mypy, and pytest cache paths. The root no longer owns `pyproject.toml`,
`.env.example`, `conftest.py`, `src/`, `tests/`, `data/`, `tools/`, a Python
virtual environment, or Python tool caches. React and the WebExtension remain
unchanged sibling workspaces.

## Move and byte-identity contract

The migration uses native `git mv` for the exact root-to-`backend/` relocations.
The pre-migration manifest records every source and destination path, Git blob,
file mode, and SHA-256. Production `src/game_market_intel/**`, every checked-in
`data/**` file, `.env.example`, `conftest.py`, and tools without a real sibling-
repository path dependency remain byte-identical. The completed move proves the
entire production source and data trees preserve their original blobs, hashes,
modes, UTF-8/LF identity, and binary identity.

Only moved tests with repository-sibling assumptions may distinguish a local
`BACKEND_ROOT` from `REPOSITORY_ROOT`, both derived deterministically from
`Path(__file__).resolve()`. Tools may receive the same path-only distinction only
when necessary. No Python production source content changes.

## Package, configuration, data, and tools

The import package remains `game_market_intel`; the FastAPI entrypoint remains
`game_market_intel.api.app:app`; the CLI remains `game_market_intel.cli`.
`backend/pyproject.toml` preserves project name
`game-market-intelligence-agent`, version `0.1.0`, Python
`>=3.12,<3.14`, exact runtime and development dependencies, Hatchling, wheel
package `src/game_market_intel`, pytest `src`/`tests` ownership, strict mypy, and
Ruff settings. Its existing `readme = "README.md"` now resolves to the concise
backend boundary README without reaching outside the build context.

The byte-identical configuration sample is `backend/.env.example`. An optional
local file, if a user creates one, belongs at `backend/.env`; this slice neither
creates nor reads it and does not change any setting name or loading behavior.
All four checked-in data families move to `backend/data/`, and diagnostics move
to `backend/tools/`, without changing IDs, fixtures, source data, or behavior.

A wheel continues to package the Python package. Checked-in `backend/data/`
remains external source-checkout/editable-install data; Maintenance.6 does not
claim wheel-only portability for those files. That limitation remains a later
Docker/package-design consideration.

## Environment and root orchestration

`.codex/environments/environment.toml` remains the repository-wide lifecycle
owner. It resolves the repository root, then the explicit backend root; creates
only `backend/.venv`; installs editable development dependencies from
`backend/` with `python -m pip install --disable-pip-version-check -e ".[dev]"`;
keeps fixed-lock `npm ci` ownership for the two sibling Node workspaces; validates
imports under `backend/src`; validates editable `direct_url.json` against exactly
`backend/`; checks backend-local metadata/site-packages and `pip check`; and
publishes one atomic schema-2 marker at
`backend/.venv/.gmi-codex-environment-complete.json`.

Package-hash authority includes `backend/pyproject.toml`, `backend/README.md`, and
both Node manifests and lockfiles. A schema-1 marker is incomplete. Cleanup owns
backend virtual-environment and cache paths, existing Node-generated paths, and
the transition-only legacy root `.venv` and Python caches. It removes no arbitrary
user path. All checked-in Python quality and FastAPI actions use the backend
interpreter and backend working directory; Node actions stay in their sibling
workspaces. No Docker action is added.

## Current commands and documentation

Current public and engineering instructions enter `backend/` before Python
installation, CLI execution, FastAPI launch, or Python verification. Backend-local
sample inputs use paths such as `data\sample\competitors.csv`; repository-root
navigation to templates uses `backend/data/templates/`. Historical delivery-time
statements and fixed Release evidence remain historical and are not rewritten.
Maintenance.5 therefore continues to state accurately that Maintenance.6 had not
been implemented at Maintenance.5 delivery time.

## Verification contract

Verification is offline and uses one validated repository-external task-owned
temporary root. It must prove:

- target-tree and prohibited-root-path invariants, rename recognition, file modes,
  blob/SHA-256 identity, and a complete source-to-destination migration manifest;
- byte-identical production source, data, frontend, WebExtension, screenshots,
  and unaffected package/lock files;
- exact candidate Cleanup and Setup body execution, their SHA-256 values, a fresh
  schema-2 marker, backend-local interpreter/site-packages/editable root/imports,
  healthy `pip check`, fixed Node installs, and legacy-root cleanup;
- Ruff formatting/lint, strict mypy over `src tests`, focused tests, one clean full
  offline pytest run, and the exact seven-variable hostile full run;
- credential-free Examples, Custom, and synthetic automatic-report CLI smokes,
  LF/exact-final-LF output, embedded-Markdown identity, and no unrequested project
  or history output;
- unchanged 23 FastAPI method/path operations, 22 health capabilities, field order,
  public schemas, provider/source/report/runtime behavior, and local proxy origin;
- an isolated copy containing only tracked `backend/` files can parse package
  metadata and build the equivalent wheel without an index or parent-tree input;
- unchanged frontend typecheck, full test suite, and build; unchanged WebExtension
  typecheck, full test suite, production build, and acceptance build;
- one bounded loopback replacement-path browser smoke over synthetic/mock-only
  data, including report/evidence/download/focus behavior, clean console, expected
  request ledger, and desktop/narrow overflow checks;
- complete current-document link, command, Markdown, encoding, whitespace,
  privacy, diff, staged-tree, and repository-scope review.

Real Chrome 200%, native Windows Save As/filesystem completion, screenshot refresh,
WebExtension real-browser handoff, live-provider acceptance, Docker/container/
deployment acceptance, and automatic Codex task-start/task-end dispatch are
omitted—not passed—unless independently observed. Exact checked-in candidate
Setup/Cleanup body execution is mandatory and reported separately.

## Unchanged product contracts and non-goals

Maintenance.6 changes no API operation or field, public schema, provider, source,
query, transport, prompt, model, budget, report, evidence/fact/claim, browser
handoff, persistence, history, React behavior, WebExtension behavior/permission,
asset, screenshot, dependency, lockfile, package version, tag, Release, or
repository metadata contract.

It does not add a Dockerfile, `.dockerignore`, Compose, container build/runtime,
cloud resource, reverse proxy, static React serving, production ASGI/CORS/CSRF,
authentication or authorization, multi-user isolation, database, object storage,
secret manager, logging/monitoring expansion, background job, scaling, CI/CD,
GitHub Action, generated client, API version, second Python package, shared-package
split, service split, report history, reopen/refinement/comparison, agent
assistance, G11E, Release preparation, tag, or GitHub Release. The accurate result
is: `backend/` becomes the explicit Python build/workspace boundary required
before a separately approved Docker/local-deployment foundation.
