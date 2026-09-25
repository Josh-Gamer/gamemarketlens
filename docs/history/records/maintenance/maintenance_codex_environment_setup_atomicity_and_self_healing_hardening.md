# Maintenance — Codex Environment Setup Atomicity and Self-Healing Hardening

## Decision and classification

The corrective slice recorded here is **Maintenance.1 — Codex Environment
Governance and Delivery-Record Closure**.

This maintenance is repository-tooling and contributor-governance work. It
hardens the tracked Windows Codex Environment lifecycle and closes the associated
dependency-ownership and native-Git recovery rules. It adds no product user
story, application runtime behavior, API operation, source, provider, schema,
report, persistence, or report-history capability.

The implemented Environment mode is deliberately complete: automatic Setup owns
the worktree-local Python editable environment plus lockfile-fixed frontend and
WebExtension installations; Cleanup owns their symmetric removal and its
allowlisted generated artifacts. Ordinary implementation, test, documentation,
governance, review, and verification slices do not own manual dependency
recovery.

## Starting authority and observed defect

The independently resolved starting GitHub `main` for the Environment change was
`fd8492922106b6a898599f8541c84431ee81ab8a` (`docs: record Phase 6G-G11D.2A
push status`), tree `192e0c6292216eac86a5b1e460c4056ebe750dbd`, with sole parent
`300a40924f25978d8af1d7eea4394bf434ddbf93`.

Before the change, a worktree could contain `.venv\Scripts\python.exe` while
`game_market_intel` still failed to import. That observation was classified as an
incomplete or stale worktree environment, not an application-package or G11D.2A
defect and not proof that automatic Setup had completed. The former lifecycle
treated executable presence too weakly, did not publish a root-bound completion
marker, did not prepare the WebExtension workspace, and did not serialize Setup
against Cleanup.

## Tracked lifecycle contract

The tracked [Environment configuration](../../../../.codex/environments/environment.toml)
implements the following Windows contract:

- `CODEX_WORKTREE_PATH` is required for Setup and Cleanup. It is resolved as a
  filesystem directory and must exactly equal the local Git top level containing
  the expected Python, frontend, and WebExtension manifests and lockfiles.
- Every removal target is resolved as an exact strict descendant of that root.
  There are no wildcard, parent-traversal, root, or broad-process cleanup paths.
- Setup and Cleanup share a finite-wait `Local\` Windows mutex whose name is
  derived from the normalized-root SHA-256. The name reveals no worktree path.
  Abandoned acquisition is explicit, and release/disposal occurs through
  `finally`.
- Setup records SHA-256 values for `pyproject.toml` and both Node workspaces'
  manifests and lockfiles. It fails if those tracked inputs change during Setup.
- A valid `.venv\.gmi-codex-environment-complete.json` is published only after
  the complete Python, frontend, WebExtension, hash, and repository probes pass.
  Its root value is a hash rather than an absolute path. Publication uses a
  validated temporary JSON file followed by a same-directory move.
- A missing, invalid, wrong-root, wrong-hash, or unhealthy marker/environment is
  incomplete. Setup invalidates the marker before work; a failed Setup removes
  it, so executable presence alone can never mean complete.
- Python bootstrap accepts only a supported 3.12 or 3.13 non-worktree base
  interpreter, creates the current worktree `.venv`, probes bundled pip, and
  performs the single editable `.[dev]` installation. It does not upgrade pip.
- Live Python authority checks cover the exact executable, supported version,
  distribution metadata, editable `direct_url.json`, exact editable root,
  worktree package imports, `.venv`-local metadata and site-packages, required
  development modules, `pip --version`, and `pip check`. An incomplete Python
  environment is removed and rebuilt inside Setup.
- Frontend and WebExtension hydration each use their own checked-in lockfile via
  `npm.cmd ci --no-audit --no-fund`, followed by workspace-health and script
  probes. Setup does not use `npm install`, update dependencies, change registry
  or proxy configuration, or alter a manifest or lockfile.
- Cleanup takes the same mutex, invalidates the marker, deletes only the exact
  allowlisted Python, frontend, WebExtension, build, coverage, and cache paths,
  and proves their absence. It does not delete unrelated untracked content.

The Environment Git blob delivered by the preceding maintenance is
`218bbeac5b4525f2074235a835d9bdb6791a4efd`. This correction does not modify that
blob, any manifest, any lockfile, `pyproject.toml`, application source, or tests.

## Dependency ownership correction

[AGENTS.md](../../../../AGENTS.md) is the current stable authority. Before the first
Python or Node invocation, an ordinary task must identify the exact worktree and
check for the marker, worktree-local Python executable, and both `node_modules`
trees, then use live worktree-local authority and health probes. Missing or
unhealthy state without proven automatic Setup is an Environment blocker.

Ordinary slices must not create or rebuild `.venv`, run `pip install` or
`pip install -e`, upgrade dependencies, or run frontend/WebExtension `npm ci` as
recovery. Manual hydration is limited to an explicitly approved Environment
maintenance or an explicitly user-authorized one-task recovery. A manual run is
reported as manual and never proves automatic Setup or client dispatch.

Historical delivery records remain facts. In particular, G11D.1 recorded a
task-specific lockfile-fixed WebExtension `npm ci`, and G11D.2A recorded
task-specific lockfile hydration before its unchanged quality gates. Those runs
are not rewritten as automatic Setup and grant no standing permission after this
maintenance.

## Evidence classification and lifecycle limits

The evidence must keep repository-script behavior separate from Codex client
dispatch:

| Surface | Result | Evidence classification |
| --- | --- | --- |
| Tracked Setup/Cleanup program | Implemented | Confirmed by the delivered Environment blob and static inspection. |
| Existing and repeated Setup | Recorded passed | The pushed status records exact checked-in Setup-body execution, a stable valid marker, and a clean tracked tree. |
| Missing-marker and incomplete Python recovery | Recorded passed | The pushed status records exact checked-in Setup-body self-healing; this is not task-start client-dispatch evidence. |
| Missing frontend/WebExtension dependencies and zero-state rebuild | Partly recorded | The pushed status records a complete zero-state exact-body rebuild; it does not separately identify two independent missing-Node-workspace exercises. |
| Mutex and failure release | Statically confirmed, not independently rerun | The checked-in programs prove one shared finite-wait root-derived mutex and `finally` release/disposal; the pushed status does not preserve a separately attributable concurrency-run result. |
| Exact Cleanup | Recorded passed | The pushed status records exact checked-in Cleanup-body removal of all ten owned paths. |
| Post-Cleanup Setup | Recorded passed | The pushed status records exact checked-in Setup-body restoration of the complete environment and marker. |
| Actual fresh task-start automatic Setup | Not independently verified | Created client tasks did not expose a project binding or lifecycle-config path and produced none of the expected dependency or marker artifacts. |
| Actual task-end automatic Cleanup | Not independently verified | No reliable client task-end dispatch observation was available. |

The recorded exact-body rows support the tracked script's self-healing and
complete-environment behavior; static inspection confirms the atomic marker and
shared mutex design. Nothing in this record upgrades an unpreserved concurrency
run into a passed gate. These rows do not establish that every Codex client will
dispatch task-start Setup or task-end Cleanup. It is therefore incorrect to call
exact-body execution “automatic Setup,” to call exact Cleanup “task-end automatic
Cleanup,” or to turn a client-dispatch gap into a tracked-script failure.

The prior maintenance's recorded final-tree gates were Ruff format/lint over 279
files, strict mypy over 179 sources, 1,719 pytest tests, frontend typecheck plus
46-file/793-test Vitest and a 607-module build, and WebExtension typecheck plus
12-file/64-test Vitest and production/acceptance builds. Browser, real-Chrome
200%, and live-provider gates were omitted—not passed—because product and browser
runtime did not change. This governance correction does not reclassify or
retroactively rerun those results.

## Delivery-record correction

The approved delivery design called for an independent local-only Environment
validation commit and later byte-identical blob transfer into an independent
material branch. The actual immutable pushed ancestry is different:

1. `e676ad7f96ecc83df2912c5edc6a57d4e0bc0420` (`chore: validate Codex
   environment lifecycle hardening`), tree
   `6faa19e3dbf78f7d2791a87e510a495934c627e1`, has the starting authority as its
   sole parent.
2. `546f70343b0522351f4fa0ba8f21ea6266f57d8c` (`fix: accept virtual
   environment root in authority probe`), tree
   `a96b6887c22e7f46cb1beca1e70748542b4401f7`, has `e676ad7…` as its sole
   parent.
3. `21a584ea8b7223c0f909d1048038383cec4c5f35` (`docs: record Codex
   environment lifecycle hardening status`), tree
   `b11ccde6c77d35e5277a814a2fea95d5c98ec6bf`, has `546f703…` as its sole
   parent.

Thus the commit intended as local-only validation was pushed as a direct ancestor
of `main`, followed by the root-probe correction and status commit. The original
maintenance changed the Environment by 795 insertions and 34 deletions, and the
status commit changed the two status documents. No history rewrite is attempted;
this document records the deviation rather than describing the planned
independent-blob-transfer path as executed.

## Stable native-Git recovery authority

For an already approved native Git read or delivery action over an HTTPS remote,
an ordinary network/transport failure may activate the bounded recovery in
[AGENTS.md](../../../../AGENTS.md) without a second user confirmation. Authentication,
MFA, permission, ref, ancestry, non-fast-forward, repository-integrity, or
platform network-denial failures never activate it.

The task must rerun allowlisted diagnosis, query only the loopback listener table,
inspect only address, port, process ID, and process basename, and select only an
unambiguous recognizable user-controlled proxy-core candidate. It must then prove
that candidate with one exact command-scoped `git -c http.proxy=... ls-remote`
against the configured HTTPS remote and expected ref. Only the first successful
candidate may be used, and only for the current repository's required Git fetch,
direct read, push, and reconciliation commands.

The stable authority is the rediscovery and exact validation procedure—not an
endpoint, port, process, or historical availability result. No endpoint is stored
in this repository. The recovery cannot be used for npm, pip, providers, live
sources, browsers, `curl`, other repositories, or unrelated network access, and
it cannot mutate Process-wide or persistent Windows, Git, repository,
Clash/Mihomo, DNS, TUN, PAC, `NO_PROXY`, Environment, or transport settings.
After recovery, native fresh fetch, `FETCH_HEAD`, local and fetched `main`, direct
remote, GitHub connector, commit/tree/parent, ahead/behind, push result, and fresh
post-push read-back must agree.

## Verification matrix for this correction

This correction is governance- and documentation-only. Its required checks are:

- exact two-file material scope: `AGENTS.md` and this document;
- the Environment blob and all manifests, lockfiles, application source, tests,
  schemas, operation inventory, capability inventory, and product trees unchanged;
- required dependency-ownership and Git-recovery clauses present, with the old
  per-task-confirmation and ordinary-slice hydration permissions absent;
- historical npm-hydration facts retained as task-specific evidence;
- Markdown headings, fences, tables, links, UTF-8 without BOM, LF/final LF,
  trailing whitespace, private-path/secret/endpoint checks, file modes, and
  `git diff --check` clean;
- complete unstaged and staged diff review plus staged-tree equality.

Python, React, WebExtension, browser, real-Chrome 200%, and live-provider gates
are omitted—not passed—for this correction because no executable configuration,
dependency, product runtime, source, test, schema, provider, or browser behavior
changes. The preceding maintenance results remain historical evidence, not gates
rerun by this correction.

## Delivery path and non-goals

This correction uses direct fast-forward delivery: a local-only correction branch
produces one material governance commit, `main` is fast-forwarded and pushed, then
only `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` receive the
compact pushed-status correction and second push. No remote feature branch, pull
request, merge commit, rebase, force push, tag, or GitHub Release is part of the
slice.

The slice does not modify the Environment program, dependency declarations or
versions, application runtime, backend or frontend behavior, WebExtension
production behavior or permissions, API operations, sources/providers, prompts,
models, budgets, report facts/claims/sections, public schemas, project or report
persistence, history/refinement, deployment, or G11D.2B. It grants no provider,
credential, `.env`, dashboard, or live-source access.
