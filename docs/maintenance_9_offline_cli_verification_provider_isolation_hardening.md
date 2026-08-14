# Maintenance.9 — Offline CLI Verification Provider-Isolation Hardening

## Classification and authority

Maintenance.9 is a bounded test/tooling/governance-only slice. It adds a
repository-owned offline CLI verification harness, subprocess provider and
environment isolation, regression coverage, and verification-authority alignment.
It is not a runtime feature, provider change, or security certification.

Implementation started from GitHub pushed `main` commit
`fc5ca6cfe5aa2e62abf204282f7169aa8917f7a6`, titled
`docs: sync v0.9 Release authority`, with tree
`193afcddecf88ca5373f9dd05f5a240eb5e11efb` and sole parent
`c986c3a5d87aff2283b2c17abdc2c4efde569b3d`. Native Git, direct remote read,
and the GitHub connector agreed before implementation. The fixed v0.9 annotated
tag object remained `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeling to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. Latest GitHub Release ID
`370723421` remained `v0.9 — Provider-Neutral Game Research`, published,
non-draft, non-prerelease, latest, and without custom assets.

## Incident boundary

Maintenance.7 disclosed one excluded attempt that inherited ambient research-
provider configuration and initiated two live OpenAI calls before it was stopped.
Its outputs were destroyed, the attempt was excluded, and the accepted rerun used
a newly isolated fixture-only task root. No accepted v0.9 artifact or gate came
from that invalid attempt, so the fixed Release evidence remains valid.

Pytest already removes provider configuration before collection and blocks DNS,
outbound sockets, and real OpenAI client construction. An operator or coding-agent
CLI subprocess does not inherit pytest monkeypatch state. Maintenance.9 closes
that verification-process gap with a canonical CLI entrypoint; it does not reopen
the incident or change normal product CLI semantics.

## Canonical authority and invocation

`backend/tools/verification/offline_isolation.py` owns the immutable ordered
provider environment tuple:

```text
GMI_PROVIDER
OPENAI_MODEL
GMI_RESEARCH_REPORT_PROVIDER
GMI_RESEARCH_REPORT_OPENAI_MODEL
OPENAI_API_KEY
GMI_IGDB_CLIENT_ID
GMI_IGDB_CLIENT_SECRET
```

Pytest, existing CLI subprocess helpers, and the canonical verifier import that
same tuple or its shared child-environment builder. Synthetic hostile values are
test-owned, non-secret, and immutable. Original ambient values are neither
printed nor persisted.

Run the verifier from `backend/` with the current worktree interpreter:

```powershell
.\.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke `
  --output-root <repository-external-task-owned-GUID-root>
```

The caller supplies an empty or not-yet-created, GUID-scoped external output root.
Repository-internal, symbolic-link, non-directory, or nonempty roots fail closed.
The caller owns inspection and deletion of the eight accepted final files.

## Child isolation contract

Every CLI path receives a new child process, `shell=False`, a list of arguments,
and no retry. The parent does not mutate its own environment. Its child builder
case-insensitively removes every ambient `GMI_*` and `OPENAI_*` entry, removes
ambient `PYTHONPATH` and `PYTHONHOME`, sets only the exact backend root required by
the bootstrap, and sets `GMI_PROVIDER=mock` plus
`GMI_RESEARCH_REPORT_PROVIDER=mock`. Keys, models, and IGDB credentials remain
unset. Proxy absence is not safety authority.

Each child runs from a fresh empty repository-external working directory. That
directory contains no `.env`; inputs and outputs are absolute; checked-in inputs
are resolved by the parent; and temporary child directories are deleted after
each command. The harness never opens, copies, renames, deletes, or parses a
repository `.env`.

Before importing `game_market_intel.cli`, the child installs process-only guards
for DNS helpers, socket creation/connect/connect-ex/sendto, and both OpenAI SDK
constructors. The sole socket exception is the validated private loopback pair
required by Windows event loops. Local DNS/socket and constructor probes must be
blocked with stable messages that disclose neither synthetic targets nor keys.
Any attempted provider construction or outbound activity fails the command and
the whole verifier before real activity, without warning fallback or retry.

## Exact smoke and output contract

The verifier runs these seven existing credential-free paths:

1. `examples list`;
2. `examples run hades`;
3. `examples run trails-first-chapter`;
4. `custom-preview` with the checked-in sample inputs;
5. `custom` with the checked-in sample inputs;
6. `research-report list`;
7. `research-report run synthetic-foundation`.

The accepted output root contains only:

```text
hades-report.md
hades-report.json
trails-first-chapter-report.md
trails-first-chapter-report.json
custom-report.md
custom-report.json
automatic-report.md
automatic-report.json
```

The parent verifies UTF-8, LF-only bytes, exactly one final LF, exact embedded
Markdown, current-analysis schema `3c.3`, mock/offline provider metadata, evidence
and citation resolution, automatic schemas `automatic_research_report_v1` and
`general_game_report_v1`, fixture metadata, zero provider calls, and complete
claim → fact → source relationships. It rejects persistence/history, Project
Record, raw provider/browser capture, secret markers, and private paths. Catalogue
and preview output must contain the expected IDs and recognition facts without an
error or scoring claim.

Success states only: `7 CLI paths`, `8 output files`, `mock/fixture only`,
`0 provider calls`, and `outbound network guard active`. It makes no live-provider
claim.

## Acceptance matrix

| Gate | Required result |
| --- | --- |
| Shared isolation authority | Exact seven-name tuple; broader child scrub; parent environment unchanged |
| Clean ambient verifier | Seven paths; eight files; guard probes; mock/fixture; zero provider calls |
| Hostile ambient verifier | Same semantics under exact synthetic seven-variable values plus extra `GMI_*` / `OPENAI_*` coverage |
| Failure injection | Missing guard, network attempt, OpenAI construction, or child failure stops immediately; no accepted output; no retry |
| Ruff | Format check and lint clean |
| Mypy | Strict zero-error pass over `src tests tools` |
| Focused pytest | Verifier, offline contract, CLI, config, provider, runtime-boundary, and route/capability tests pass |
| Full pytest | Clean and exact hostile seven-variable suites pass offline, with actual counts recorded at delivery |
| Preservation | 23 FastAPI operations; 22 health capabilities; schemas unchanged; production sources and excluded workspaces have zero diff |
| Static/docs | UTF-8 without BOM; LF/final LF; links/fences/headings; no private path or secret; `git diff --check` |

All pytest basetemps, mypy cache, CLI output roots, and tool temporary state use one
prevalidated repository-external task-owned GUID root and distinct fresh children.
The root is deleted after verification and its absence is proved.

## Material-candidate acceptance result

The material candidate passed Ruff format and lint over 184 files and strict mypy
over 182 `src tests tools` files with zero errors. The focused matrix passed 71
tests. Clean and exact seven-variable hostile full pytest each passed 1,719 tests
without retry. All three pytest results reported only the existing Starlette/httpx
deprecation warning.

Fresh clean and compliant hostile canonical verifier runs each completed seven CLI
paths, produced exactly eight accepted files, retained mock/fixture authority,
reported zero provider calls, and kept the outbound network guard active. All
accepted child working directories were external, empty, `.env`-free, and removed.
The task-owned outer temporary root and all accepted files are deleted only after
the remaining static and Git candidate gates complete.

Two pre-acceptance environment/tool-wrapper attempts are excluded. An ordinary
sandbox invocation could not enumerate its newly created external child directory;
the guard and CLI had not run, no outputs remained, and the accepted run used a new
root under the repository's mandated widened-execution policy. A later hostile
wrapper unnecessarily read the seven prior Process-scope values into memory solely
for restoration. It printed, persisted, and used none of them, and the verifier
itself still passed offline, but that wrapper violated the narrower no-prior-value-
read contract and is excluded. The accepted hostile run used another fresh root,
set only the checked-in synthetic values, read no prior values, and cleared the
disposable shell process in `finally`. Neither excluded attempt made or authorized
a provider request, network fallback, `.env` access, credential use, or accepted
artifact.

## Scope and non-goals

Maintenance.9 may change only the approved verification tooling, tests, this
subject contract, and minimal AGENTS/README authority. It changes no production
source, package or lock file, dependency, Environment configuration, data,
frontend, WebExtension, screenshot, API operation, health capability, schema,
report, provider, prompt/model/budget, persistence, privacy, or retention behavior.
Normal CLI commands and explicit user-configured OpenAI behavior remain available.
The verifier is not a public `--offline` or `--mock` product option.

Frontend typecheck/Vitest/build, WebExtension typecheck/Vitest/builds, browser
acceptance, real Chrome 200%, native Windows Save As, screenshots, live providers,
Docker/container, deployment, authentication, multi-user operation, tag actions,
and GitHub Release actions are **OMITTED — NOT PASSED**. Zero diff on excluded
surfaces is a static scope gate, not runtime acceptance.

Delivery uses the approved direct fast-forward path: a local-only feature branch,
one material commit, a fresh moved-main check, fast-forward of local `main`, first
push and read-back, then a compact two-file pushed-status correction and second
push. No feature-branch push, pull request, merge commit, force push, tag, Release,
asset, or repository-metadata action belongs to this slice.
