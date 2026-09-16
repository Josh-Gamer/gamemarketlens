# Phase 6G-G18L.3 - Backend-Only Frontend CI Scope Correction

2026-09-16 UTC (September 17 in Asia/Shanghai). Approved bounded CI scheduling
correction, separately authorized after R4.1 completed. Starting main is
`1415dd925c4eca565dba5ceedd9ed1807cb4f9fb`, tree
`43c3fe4a082dd8bd64e94792975b1da34313b0ba`, sole parent
`9deee5a1e0eddb352f9ad21244845f54dde573b5`. Native fresh fetch, FETCH_HEAD,
local/main/origin/main, direct remote and GitHub SHA/tree/parent agreed;
ahead/behind 0/0 and the assigned worktree was clean.

## Future-push classification

Canonical `backend/**` business paths, alone or with ordinary documentation,
select `business / frontend=none / extension=false`. This replaces the finite
G18L.1/G18L.2 internal allowlist. API, session, services, report/export schema,
CLI/verifiers, backend dependencies, metadata, migrations and tests retain full
backend CI without independently triggering frontend installation or tests.

Five exact owners still select frontend-all: the protected bundle loader
`backend/src/game_market_intel/api/web_bundle.py`, its
`backend/tests/unit/test_web_bundle.py` test, Steam's
`backend/src/game_market_intel/sources/steam_store_browser_capsule.py`,
`backend/tools/verification/ci_contract.py` and
`backend/tests/unit/test_ci_contract.py`. These directly deliver/validate
browser assets or govern CI. Frontend/shared/root configuration, unknown or
noncanonical business paths, and mixed frontend/backend pushes retain all.
Unmixed finite report/legacy leaves retain their existing narrower suites and
legacy compatibility. Empty/unknown scope and workflow_dispatch remain full.

Backend setup, Node 22, installation, Ruff, both full typing targets, offline
pytest and canonical CLI are required. All six frontend steps are explicitly
skipped for backend-only scope: Node 24, install, typecheck, tests, protected
build and bundle validation. Document exclusions, extension scheduling,
uncapped whole-push/rename/delete coverage, required outcome/conclusion checks
and workflow/Render configuration remain unchanged. Backend README remains a
business input. A skipped frontend gate is no frontend compatibility evidence;
explicit complete acceptance and historical results are not overridden.

## Local regression and acceptance ownership

Current-worktree Setup/interpreter/editable/import and dependency health were
verified during this task; no install or Environment repair was performed.
Process preflight found no current-worktree test runner. Ruff format/check and
focused mypy passed both affected Python files. The complete classifier/gate
file passed 394 tests, including canonical backend families, mixed browser/CI
owners, malformed/unknown fallback, excluded skips and failed/missing steps.
Existing native-Git whole-push, rename, deletion, Unicode and space-name fixtures
remain. Test cases for newly admitted paths moved to the backend-required
assertions; no test was skipped, no assertion or timeout weakened.

Native Git verified the seven-file R4.1 correction manifest from 7455473 to
9deee5a; its deterministic input now selects backend-only. This does not rerun
or rewrite actual R4.1 CI 35115809912: its 1087 frontend tests really passed.
Full local backend/frontend/extension/CLI: NOT RERUN - CI-owned.
This rule change itself selects business/all/true and requires the full material
CI baseline. No fake backend push or dispatch is used to claim a real skip;
the first future matching push will supply that operational evidence.

## Delivery scope and limits

Six material files: classifier, owning test, AGENTS, root/backend README and this
compact record. The existing workflow already consumes frontend=none correctly.
Application code, dependencies, workflow YAML, Render filters/settings, SQL/RLS,
providers and export behavior are unchanged. The compact handoff/history status
correction records actual material CI, direct fast-forward/main-only delivery
and the existing service's automatic-deployment read-back.

No live data, credential/environment access, product login/research request,
manual deploy, cloud setting/resource change, task-PG, browser/200% product gate,
real export/deletion, PR, tag or Release is part of this correction. R4.1
acceptance and all remaining R4-R8/public-v1.0 and custody duties are preserved.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
