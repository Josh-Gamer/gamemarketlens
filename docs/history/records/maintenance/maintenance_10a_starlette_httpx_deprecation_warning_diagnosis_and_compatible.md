# Maintenance.10A — Starlette/httpx Deprecation Warning Diagnosis and Compatible Correction

## Classification and authority

Maintenance.10A is a bounded diagnostic-first dependency-compatibility, test,
and governance correction. It removes one exactly reproduced Starlette TestClient
deprecation path and adds a regression boundary without changing intended product
behavior. It is not a product feature, source/provider change, API expansion,
schema migration, persistence change, or Phase 6G-G12 implementation.

Implementation started from GitHub pushed `main` commit
`5553b6179b7d39528b301d897775406209bd0ba1`, titled
`docs: record Maintenance.9 push status`, with tree
`aed4a85c5cd74623031a858be5da13d8d7aaa6cd` and sole parent
`eb87563a2c961e0931e4b80f63914aed79b54103`. Native Git, direct remote read,
and the GitHub connector agreed before implementation, with local and remote
`main` ahead/behind zero/zero. The fixed v0.9 annotated tag object remained
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeling to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release ID `370723421`
remained `v0.9 — Provider-Neutral Game Research`, published, non-draft,
non-prerelease, and latest.

## Exact diagnosis

The pre-correction clean full suite passed 1,719 tests and emitted exactly one
warning:

```text
category: starlette.exceptions.StarletteDeprecationWarning
message: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
warning summary: backend/.venv/Lib/site-packages/fastapi/testclient.py:1
emitting source: backend/.venv/Lib/site-packages/starlette/testclient.py:47
```

The minimal triggering test was
`tests/integration/test_backend_api.py::test_backend_app_imports_and_reports_local_health`.
Running it normally produced one pass and the same one warning. Running it with
`-W error::starlette.exceptions.StarletteDeprecationWarning` failed during
collection with exit code 4 and the same warning; no blanket warning filter,
retry, test deletion, or skip was involved.

Installed Starlette first attempts `import httpx2 as httpx`. Because `httpx2`
was absent, it caught `ModuleNotFoundError`, imported legacy `httpx`, and emitted
the warning before FastAPI's convenience re-export completed. The first
project-owned traceback frame was the `TestClient` import in
`backend/tests/integration/test_backend_api.py`; project code did not call a
deprecated `httpx` or Starlette API. This is root-cause outcome B: a direct test-
dependency compatibility boundary.

This classification agrees with the primary documentation: the
[Starlette TestClient documentation](https://www.starlette.io/testclient/)
identifies `httpx2` as the current backend and explains the legacy `httpx`
fallback, while the
[Starlette release notes](https://github.com/Kludex/starlette/blob/main/docs/release-notes.md)
record `httpx2` support and the corresponding extra/warning transition. FastAPI's
[testing documentation](https://fastapi.tiangolo.com/tutorial/testing/) confirms
that `fastapi.testclient.TestClient` is the Starlette TestClient convenience
surface.

## Dependency and correction boundary

Before correction, the exact relevant resolved versions were Python 3.13.11,
FastAPI 0.141.1, Starlette 1.6.0, HTTPX 0.28.1, HTTP Core 1.0.9, AnyIO 4.14.2,
Pydantic 2.13.4, and pytest 8.4.2; `httpx2` was absent.

The correction adds only `httpx2>=2,<3` to the `dev` optional dependencies in
`backend/pyproject.toml`. Exact Environment Cleanup followed by Setup resolved
HTTPX2 2.10.0, HTTP Core 2 2.10.0, and Truststore 0.10.4. Every previously
recorded relevant version remained exact. The new transitive packages are direct
resolver necessities of HTTPX2; `pip check` reports no broken requirements. No
Python lockfile, direct Starlette pin, major dependency upgrade, pip upgrade, or
production dependency change was added.

Four integration-test helper annotations now import `Response` from `httpx2`,
matching the response objects returned by the selected TestClient backend. One
regression test asserts that FastAPI's TestClient inherits from `httpx2.Client`.
No production source changed. The existing runtime `httpx>=0.28,<1` dependency
remains because production provider transports continue to own that independent
surface.

Before and after the correction, the same existing request, request-body,
response, error-envelope, route, capability, Project Records, CLI, provider, and
report tests pass. The after state differs only in selecting Starlette's current
test HTTP client and no longer emitting the deprecation warning. Warning-as-error
is the acceptance authority; no repository warning suppression was added.

## Verification matrix

| Gate | Accepted result |
| --- | --- |
| Exact reproducer | Post-correction trigger plus new backend-selection regression: 2 passed normally and 2 passed with the exact Starlette warning treated as an error |
| Focused offline pytest | 347 passed across all changed/directly owning API tests, request/error/route contracts, offline execution and CLI verification, CLI/report, provider, and configuration tests |
| Full offline pytest | Clean normal: 1,720 passed with no warning summary; exact seven-variable hostile normal: 1,720 passed with no warning summary |
| Full warning-as-error pytest | Clean: 1,720 passed; exact seven-variable hostile: 1,720 passed |
| Ruff | 184 files already formatted; lint clean |
| Mypy | Strict success with zero issues in 182 source files |
| Canonical offline CLI verifier | Clean and hostile each passed 7 paths, 8 outputs, mock/fixture only, 0 provider calls, with outbound network guard active and no orphan child directory |
| Environment | Exact candidate Cleanup to Setup completed; schema-2 marker matches the current manifest hash; imports and editable metadata resolve only to the current worktree; `pip check` passes |
| Offline package | One 122-entry wheel built with no index and no install; SHA-256 `8e7abbaa6aad28373af3768c66ff23d83197427e28404b64424b683a82519e0a`; metadata contains `httpx2<3,>=2; extra == 'dev'` and no test entries |
| Public preservation | Existing tests retain exactly 23 FastAPI method/path operations, 22 health capabilities, current-analysis schema `3c.3`, `automatic_research_report_v1`, `general_game_report_v1`, and request/response field contracts |
| Scope/static | Only the approved manifest, exact warning-owning/direct test files, and this contract change; UTF-8 without BOM, LF with final LF, clean diff check; zero frontend, WebExtension, data, asset, production-source, provider/source, persistence, or history implementation diff |

All pytest basetemps, mypy caches, canonical CLI outputs, logs, and package build
artifacts use one prevalidated repository-external, task-owned, GUID-scoped root.
The offline wheel build reused only Hatchling 1.30.1 and Trove Classifiers
2026.6.1.19 wheel bytes already downloaded by exact Setup, through a command-
scoped import path. It did not install those packages into the final environment,
contact an index, reuse another worktree environment, or persist configuration.
The task root is deleted and absence proved only after static and Git gates finish.

Pre-acceptance execution feedback is excluded from passed gates. One restricted-
execution pytest attempt encountered the known external-basetemp Windows access
failure and did not constitute a test failure. Two CLI wrapper invocations stopped
before the verifier because of an invalid non-GUID child name and then an invalid
interpreter path. Two package-build attempts stopped before a wheel existed while
the command-scoped build backend and its missing metadata helper were established.
The accepted invocations above used the exact contracts without retrying a test or
product operation.

## Scope and non-goals

Maintenance.10A changes no production behavior, API operation, health capability,
schema, request/response order, provider or source, prompt/model/budget, Project
Records behavior, automatic-report history, persistence, privacy, retention,
frontend, WebExtension, data, screenshot, asset, Environment configuration, or
fixed v0.9 Release authority. No test is removed, skipped, retried, or weakened.
No warning is filtered globally or locally. No `.env`, credential, or private
value is read, and no live provider request occurs.

Frontend typecheck, frontend Vitest, frontend build, WebExtension typecheck,
WebExtension Vitest, WebExtension builds, browser acceptance, real Chrome 200%,
native Windows Save As, screenshot refresh, live providers, Docker/container,
deployment, authentication, multi-user operation, Phase 6G-G12 runtime, tag
actions, and GitHub Release actions are **OMITTED — NOT PASSED**. Zero diff on
excluded surfaces is a static scope result, not runtime acceptance.

## Git delivery

Delivery uses the approved direct fast-forward path: local-only branch
`codex/maintenance-10a-starlette-httpx-warning`, one material commit, a fresh
moved-main check, fast-forward of local `main`, first push and native/direct/
GitHub read-back, then a compact pushed-status correction limited to
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` followed by the
second push and final reconciliation. No feature-branch push, pull request, merge
commit, force push, tag, Release, asset, or repository-metadata action belongs to
this slice.
