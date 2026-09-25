# Maintenance.5 — Streamlit Retirement and Credential-Free Reviewer Path Rebaseline

## Decision and classification

Maintenance.5 is a bounded runtime, dependency, test, and Environment retirement
plus a current-authority documentation rebaseline with historical-evidence
preservation. It removes the current Streamlit delivery surface and establishes
React plus the CLI as the replacement reviewer model without creating another
analysis implementation.

The user-approved reason is product ownership clarity. Streamlit's remaining
unique value was single-process convenience, not unique product capability:
React already owns the complete current product/reviewer UI, while the CLI
provides the shortest credential-free, headless, single-command proof over the
same Python services. Retirement removes duplicated runtime, dependency, test,
Environment, and documentation cost.

## Starting authority and risk posture

Implementation starts from pushed `main`
`ad3032a7e1f7a621ccddcda5073ad9812b569658` (`docs: record Maintenance.4 push
status`), tree `1838f06e238b324bafeccbc88a4c6cbf9b668a20`, with sole parent
`f6134013993b55c0125f616848fd48cd73162d18`.

The repository is private and the package remains version `0.1.0`. Those facts
reduce external compatibility risk; they do not erase historical obligations.
Fixed tags and GitHub Releases remain immutable, historical Streamlit delivery
facts remain accurate in their time-scoped records, and the v0.8 screenshot is
preserved byte-identically in the current tree as historical evidence.

## Replacement reviewer model

React is the complete current product and reviewer surface. It owns the primary
provider-neutral selected-game workflow, secondary Advanced tools, Custom
Analysis, Project Records, report/evidence inspection, and browser-local current-
response downloads over the existing local FastAPI wrapper.

The CLI is the shortest credential-free and headless proof. One Hades example
command demonstrates the shared current-analysis service, mock-default provider,
citation validation, and Markdown/JSON export without credentials or network
access. The optional `synthetic-foundation` command separately demonstrates the
checked-in automatic-report foundation.

No Docker image, Compose file, one-command React wrapper, cloud deployment, or
new permanent harness is a prerequisite for this rebaseline. FastAPI remains a
local thin delivery wrapper, and the Chrome/Edge WebExtension remains an optional
exact-local-origin Steam handoff into React.

## Exact runtime, dependency, test, and Environment boundary

The retirement deletes only the production package files
`src/game_market_intel/ui/streamlit_app.py` and
`src/game_market_intel/ui/__init__.py`, plus the two direct Streamlit integration
tests `test_streamlit_smoke.py` and `test_streamlit_local_persistence.py`.
`pyproject.toml` drops only `streamlit>=1.42,<2`.

The checked-in Environment removes the complete `Run Streamlit` action and adds
no replacement action. Setup, Cleanup, mutex, completion marker, package hashes,
Python authority probe, frontend and WebExtension `npm ci`, quality actions,
FastAPI, React, local-service checks, ports, and network/proxy behavior remain
unchanged.

The approved scope correction also removes only retired-Streamlit source reads,
assertions, and non-goal participation from
`test_local_persistence_boundary_contract.py` and
`test_cli_local_persistence_contract.py`. Minimal test naming may follow the
remaining CLI owner. CLI `ProjectPersistenceService` wiring, storage separation,
command surface, and persistence non-goal protections remain intact.

Verification exposed that existing current-analysis CLI files used Windows CRLF
translation and omitted a final line feed. The user separately approved the
minimal correction: CLI-written current-analysis Markdown and JSON now use LF
and end in one LF, while the JSON export's embedded Markdown remains byte-equal
to the Markdown file. Only the shared CLI writer and its direct integration
contract change; command options, schemas, report content, services, provider
selection, persistence, and automatic-report atomic writer remain unchanged.

Shared analysis, examples, FastAPI, storage, report, schema, source, provider,
prompt, fixture, template, frontend, and WebExtension implementations are
neither copied nor replaced. There is no second analysis path.

## Templates and historical v0.8 asset

The repository-owned format examples remain unchanged:

- `data/templates/competitors_template.csv`;
- `data/templates/player_feedback_template.txt`;
- `data/templates/player_feedback_template.csv`;
- their existing unit-test contract.

They are checked-in format-only starter templates, not Streamlit-owned files,
and this slice does not claim that React provides template downloads.

`docs/assets/streamlit-demo.png` moves through Git to
`docs/assets/releases/v0.8/streamlit-demo.png`. Its SHA-256 remains
`24978eac979bf5e42c3059540b8b0d03b04ad2ec419ac0243f7d7be8cb624d98`;
PNG signature, 1280 × 720 IHDR dimensions, chunk structure, bytes, and historical
privacy meaning remain unchanged. The move reorganizes only current `main`.
Fixed v0.8 tag and Release trees retain their original path and content.

## Preserved runtime contracts

Maintenance.5 keeps exactly 23 FastAPI method/path operations and 22 health
capabilities. Public current-analysis schema `3c.3`,
`automatic_research_report_v1`, `general_game_report_v1`, API request/response
field order, current-analysis and automatic-report services, CLI command and
content semantics apart from the explicitly approved file newline correction,
React behavior, Project Records, WebExtension production behavior, fixture/mock
defaults, and raw-input/report non-retention boundaries remain unchanged.

No provider, source, analyzer, evidence, prompt, model, budget, report,
persistence, history, browser permission, or production transport changes are
part of the retirement.

## Fresh-environment contract

The material candidate must pass one zero-state lifecycle using the exact
candidate Environment Cleanup body followed by the exact candidate Setup body
with `CODEX_WORKTREE_PATH` bound to the candidate worktree. Exact-body execution
is reported only as exact checked-in body execution unless client automatic
dispatch is independently observed.

Fresh Setup must prove the worktree-local Python 3.12/3.13 authority, editable
distribution root, current `src/` imports, healthy `pip check`, and a completion
marker bound to the new `pyproject.toml` hash. It must also prove that Streamlit
has no import spec or installed distribution, wheel metadata has no Streamlit
requirement, tests have no `streamlit.testing` import, and no Environment action
launches Streamlit. The freshly installed WebExtension graph must resolve the
Maintenance.4 path to `nanoid@3.3.18` with no 3.3.17 copy and no lock rewrite.

## Verification matrix

| Boundary | Required evidence |
| --- | --- |
| Static retirement | Deleted runtime/tests, removed dependency/action/ignore entry, no source/test import, no replacement UI path |
| Preservation | Setup/Cleanup body identity, unaffected source/test manifests, data/tools/frontend/WebExtension trees, templates, schemas, prompts, fixtures, screenshots, PNG bytes |
| Python | Ruff format/lint, strict mypy, full offline pytest, hostile seven-variable pytest, focused service/API/schema/persistence/package tests |
| Package | Offline wheel build and inspection; CLI/FastAPI imports present; no `game_market_intel/ui/` or Streamlit requirement |
| CLI replacement | Hades, Trails, Custom preview/run, catalogue, and synthetic automatic-report smokes with external outputs |
| React | Typecheck, canonical default-parallel Vitest, build, and loopback-only credential-free replacement-path browser smoke |
| WebExtension | Typecheck, default tests, production build, isolated acceptance build, installed `nanoid@3.3.18` graph |
| Contracts and docs | Exact 23/22 inventory, unchanged schema hashes, Markdown/fence/table/link/Mermaid/reference checks, final scoped diff |

The browser gate is replacement-path continuity only. It covers existing mock/
fixture React examples, Custom Analysis, synthetic automatic report, report/
evidence/raw-result views, browser-local downloads, absence of a current
Streamlit route/link, clean console behavior, and released loopback services.
Real Chrome at 200%, native Windows Save As, screenshot refresh, WebExtension
handoff, live providers, Docker, and deployment are omitted and must be reported
as **OMITTED — NOT PASSED**.

## Exact non-goals

This slice creates no `backend/` directory and moves none of `pyproject.toml`,
`src/`, `tests/`, `data/`, or `tools/`. It adds no backend-directory migration,
Dockerfile, Compose, Docker build, cloud deployment, CI/CD, deployment manifest,
auth, CORS/CSRF redesign, multi-user support, database, object storage, API
operation, schema, report, provider/source, prompt/model/budget, analyzer,
evidence, persistence/history, WebExtension behavior/permission, repository
metadata/visibility/license, tag, or GitHub Release change. Maintenance.6 is not
started.

No credential, `.env`, provider dashboard, Cookie/session, private browser state,
private artifact, live provider acceptance, real-Chrome 200%, native Save As, or
screenshot-refresh permission is implied.

## Delivery path

Delivery is direct fast-forward only: one local-only
`codex/maintenance-5-streamlit-retirement` branch produces the verified material
commit, clean unchanged `main` fast-forwards and first-pushes only that commit,
and only `PROJECT_HANDOFF.md` plus `docs/history/milestone_history.md` receive the
compact pushed-status correction and second push. There is no remote feature
branch, pull request, merge commit, force push, tag, GitHub Release, or repository
metadata action.
