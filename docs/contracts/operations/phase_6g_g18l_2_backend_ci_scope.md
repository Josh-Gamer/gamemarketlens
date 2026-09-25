# Phase 6G-G18L.2 - Backend Metadata and Internal Verifier CI Scope Correction

2026-09-14. Approved bounded classifier/test correction. Starting main is
`edbea84df0ef2929828d8f2355265c1b7fb5507a`, tree
`829e0c8ad817540b4130aa1c188f268c2707866e`, sole parent
`36de8ca5df2615cfa94736ddc8b672979686008b`. Fresh native fetch, FETCH_HEAD,
local/main/origin/main, direct remote and GitHub commit/tree/parent agreed,
ahead/behind 0/0. The assigned worktree was clean; branch and authority were unused.

## Three reviewed business inputs

The classifier recognizes exactly these additional leaves:

- `backend/README.md`: Python package metadata named by pyproject.toml's
  project.readme; installation and backend checks remain necessary.
- `backend/tools/verification/research_cost_luna.py`: explicit, isolated
  task-PG acceptance that consumes existing backend services/API and a synthetic
  bundle; it does not define the production frontend/API contract.
- `backend/tools/verification/research_cost_luna_sdk.py`: the internal SDK
  HTTP-mock helper consumed by that verifier; no production entrypoint imports it.

Alone, together, or mixed only with other reviewed internal backend files and
ordinary documents, these inputs select `business / frontend=none / extension=false`.
They are exact leaves, without a tools-directory or research_cost_* wildcard.
The existing five DOCUMENT_PATHS and Render ignoredPaths remain byte-for-byte
unchanged. In particular, backend/README.md is not a docs-only exclusion.

Backend Python setup, Node 22, installation, version reporting, Ruff, complete
Linux/win32 typing, offline backend and canonical CLI remain required. All six
frontend steps are explicitly skipped: Node 24, install, typecheck, tests,
protected build and bundle loader. Extension scheduling remains unchanged.

Shared/API/identity/session/public schema, frontend dependencies/configuration,
browser capsule/bridge, CI classifier/test/workflow, Render configuration,
unreviewed verifiers and unknown/noncanonical business paths retain the existing
frontend checks. Mixed shared scope cannot be diluted by approved leaves.
Unmixed report/legacy frontend groups keep their original rules.

## Regression and verification ownership

The owning test remains tests/unit/test_ci_contract.py. Native Git confirmed the
fixed ten-file G18M.1 input against actual material
`831236639476a0cea605b8f89973fd70162e8a2c` ->
`36de8ca5df2615cfa94736ddc8b672979686008b`. Under the new classifier it selects
`business / none / false`. This deterministic input does not rerun historical CI
or change G18M.1's actually passed frontend acceptance into a skip.

Local worktree interpreter/import/editable/Setup ownership passed. The only
matching Node processes were Codex computer-use tool hosts, not test suites.
Affected Ruff check/format and mypy passed two files; the complete owning
classifier/gate suite passed 388 tests in 3.47s. Coverage includes each leaf,
all seven nonempty combinations, the fixed manifest, shared/unknown inputs,
full required outcome/conclusion success, explicit excluded skips, missing and
inconsistent scope refusal, and unchanged document/workflow/Render agreement.
The original 353-path multi-commit fixture remains. A new native-Git fixture
retains shared rename origins, deleted frontend paths and Unicode/space names
through a later docs commit, exercising the existing NUL-delimited whole-push
reader. No range, rename/delete or final-gate implementation changed.

One insertion postcondition stopped before writing; a larger literal boundary
resolved it. Initial Ruff format identified two new-test layout differences,
corrected by exact edits. No assertion reduction, retry or timeout change was
used. Synthetic Git fixtures and cache artifacts are retained in a fresh
repository-external task directory; no prior task resources were changed.

Full local backend/frontend/extension/CLI: NOT RERUN - CI-owned.
This maintenance changes the classifier and its own excluded test, so its actual
material CI selects business/all/true and must run the existing full baseline.
No fake backend commit, workflow_dispatch or historical rerun demonstrates the
narrower branch. The first future real matching push will supply that evidence.

## Delivery and limits

Material scope is the classifier, its test, AGENTS, root/backend README and this
compact authority. The existing workflow already has the correct six-step
condition and is unchanged. Dependencies, Render filters/configuration,
application runtime, migration, cost policy, Luna parameters and report behavior
are unchanged. Actual CI and automatic-deployment metadata are recorded in the
normal two-file post-push status correction, using direct fast-forward/main-only.

No task-PG, SDK verifier, product browser/200%/download acceptance or application
HTTP probes are executed here. Historical probes retain their original SHA.
No real database/model/source/login/account/mail, secret environment, cloud
configuration/resource/payment, manual deployment/restart, PR, tag or Release.
Research remains fixed 503 and the protected paid model remains gpt-5.6-luna.
R2 operating preparation is next; R2 is not executed by this maintenance.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
