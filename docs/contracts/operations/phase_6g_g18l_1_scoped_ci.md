# Phase 6G-G18L.1 — Scoped CI and Local Verification Ownership

2026-09-14. The user explicitly requested skipping frontend CI for internal
backend changes and removing routine duplicate full local/CI runs. This bounded
maintenance follows G18M's completed material and two-file status delivery;
it does not retrospectively waive any G18M acceptance.

Starting main: `5d0dc2fe1091724784a801abd20d779a00227b0e`, tree
`c4b5e35d7d8974e56d3e47441759242d92b0f5ff`, sole parent G18M material
`37f3d82abb1bb1249a5f49a8ada4130893175bc0`. Fresh native/direct/GitHub reads
agreed, 0/0. The assigned worktree was clean; the new local feature
`codex/phase-6g-g18l-1-scoped-ci` and this authority path were unused.
G18M's feature stays at its material checkpoint.

## Scheduling and verification owners

The existing stdlib `ci_contract.py` still examines the complete main push,
including deletions and both rename endpoints. No path-trigger limit, network
permission, dependency change, cache, extra runner or deployment hook is added.

| Changed scope | Local default | Actual material CI |
| --- | --- | --- |
| Reviewed backend internals | Ruff, affected typing and focused regressions | Full backend, both complete typing targets, canonical CLI; no frontend install/tests/build |
| BFF/API, identity/session, services, public report schema/export, configuration or unknown/mixed scope | Affected checks | Existing full backend and applicable full frontend/build |
| Reviewed frontend report/legacy leaves | Affected tests/typecheck | Existing report/legacy group and compatibility/build |
| Shared frontend or workflow/classifier | Affected checks | Existing full frontend/build and applicable extension checks |
| Exact five document exclusions | Proportional document review | Lightweight scope/final gate only |

The internal allowlist covers Python storage, sources (excluding the browser
capsule bridge contract), LLM, ingestion, research-report providers, two cost
policy/provider leaves, Alembic revisions and Python unit/integration tests.
CI's own test is excluded. Non-Python configuration, unknown owners, public
schemas/exports, BFF and identity/session composition are not inferred internal.
A new directory requires review before narrowing; a directory move cannot hide
the old shared path because the complete diff retains both endpoints.

All six frontend setup/install/typecheck/test/build/loader steps use the same
explicit frontend condition. Backend-only still requires every backend step;
the final gate requires every excluded step to be explicitly skipped and rejects
missing steps, unexpected success/skip, failures, cancellation or inconsistent
frontend/extension outputs. A skipped frontend group is not a new frontend pass.
The fixed document exclusions and Render filters remain unchanged.

[verification selection](../contributing/verification-selection.md#local-feedback-and-ci-acceptance-ownership) now assigns
complete ordinary offline suites to the actual material CI, with local focused
feedback. Explicit full-local requirements, concrete wider risks, unavailable
CI, version/release acceptance and applicable Windows/PG/native/browser evidence
retain their own gates. CI win32 typing never claims Windows runtime; ordinary
pytest never claims real PG. Failures require diagnosis and a scoped correction,
not retries or weakened assertions. Full local runs are recorded
`NOT RERUN - CI-owned` when not needed.

## Evidence and delivery

Local Python 3.13.11 interpreter/import/editable ownership and absence of an
overlapping task test process passed. Ruff format/check and affected mypy passed
for the two Python files; `pytest tests/unit/test_ci_contract.py` passed
199 tests in 1.79s. Initial formatting differences in the test were corrected.
Two insertion preconditions stopped before those replacements wrote; verified
larger literal anchors resolved them. One authoring-only JavaScript syntax error
started no command. These are not failed runtime acceptance or claimed passes.

The tests cover internal and shared/unknown/mixed scopes, every backend-required
and frontend-excluded outcome, unchanged report/legacy grouping, full workflow
condition agreement, cancellation/missing/failure refusal and the existing
353-path multi-commit rename/delete fixture. No assertion, guard, worker, retry
or timeout is removed or relaxed.

The workflow itself is a shared input, so this maintenance's actual CI must run
the complete baseline once. No local full backend/frontend/extension or canonical
CLI is duplicated. PG, native/200%, login, download and new app probes are not
applicable to this scheduling-only change. No deliberately empty backend commit
or manually dispatched run is created merely to demonstrate the branch.

Material scope: workflow, classifier, its test, AGENTS, root/backend README,
a successor note in G18L authority, and this authority. Actual commit, CI and
automatic-deployment status belong in the two usual post-push status files.
Direct fast-forward/main-only delivery retains both material checkpoints;
no remote feature, PR, tag or Release. Existing checksPass may automatically
deploy this business input on the same service; no cloud setting/manual action
is authorized by this maintenance. G18M already used its full 19-request budget;
no additional application probe or replacement hosted-byte claim is made here.

G18M's accepted Live deployment is `dep-dajoasgjo6nc73cisalg` on material
`37f3d82abb1bb1249a5f49a8ada4130893175bc0`; its 19 stateless requests passed.
Its S run `34809990717`, job `103869248917`, passed the lightweight docs
gate with all business steps skipped; a fresh dashboard still showed six events
and that same Live material. These remain separate historical evidence.

Research stays fixed 503. Actual source/model calls, new login/account/mail,
real Neon writes, new resources and payments remain zero. R2-R8 and A-I remain
open; this changes verification scheduling, not the product or release scope.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
