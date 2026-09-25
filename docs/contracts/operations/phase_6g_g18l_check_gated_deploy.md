# Phase 6G-G18L — Minimal CI and Check-Gated Auto Deployment on the Existing Origin

2026-09-14. This record defines the approved CI bootstrap and staged activation.
Actual GitHub runs, failures, deployed revisions and final switch observations
belong in [current status](../../../PROJECT_HANDOFF.md) and
[milestone history](../../history/milestone_history.md); the contract itself is not a
claim that hosted CI or automatic deployment already succeeded.

The subsequently approved [G18L.1](phase_6g_g18l_1_scoped_ci.md) narrows reviewed
internal-backend frontend scheduling and assigns ordinary complete offline suites
to CI. It supersedes the unconditional business-frontend scheduling below while
preserving this bootstrap's actual historical runs and failures.

## Baseline, predecessor and scope

Native fetch, FETCH_HEAD, origin/main, local main, direct remote main and GitHub
connector agreed on B `27a83b8cbaee4f55c0afb1f0250018c61f28ff81`, title
`feat: support a canonical portfolio application domain`, tree
`4cb716d45224fd76c1e299ee12b5f69d096d8f99`, sole parent
`7f0de4133d1d54b7d05eb964022ccd5849e9f4fd`. The supplied G18K authority,
Render entry and render.yaml blob identities matched. The assigned worktree
was clean and detached at B; the local/remote feature and phase path were unused.
Local feature: `codex/phase-6g-g18l-check-gated-deploy`.

G18K delivered only M, with no S or second push. Its bounded independent review
and recorded 842 focused/6,848 full-backend, Ruff/mypy and corrections remain
accepted, without inventing a rerun. The author explicitly defers custom domains,
purchase and DNS. Keep the unused prepared custom-origin code and tests.
The application URL remains [GMI on Render](https://gmi-portfolio.onrender.com).

Only the existing `gmi-portfolio` service `srv-daj0dkm7bikc73aac6g0` is in scope.
Fresh Chrome reads confirmed the linked private Josh-Gamer repository/main,
Free/Oregon, live SHA `0a0deae36f383a9ff381c7847ca3b1e2257f7c4a`, live deploy
`dep-daj8dquk1f9s73clllo0`, Auto Deploy Off, no build filters, Blueprint Auto Sync
No and PR previews Off. This running revision is separate from B. No environment
values, secrets, Cookie/storage or provider credentials were read.

GitHub Actions is enabled; account GitHub Pro included usage was 5/3,000 minutes,
0/2 GB storage, with an Actions $0 budget and Stop usage Yes. Render Hobby showed
2/500 pipeline minutes, no card on file and $0 unbilled charges. These are dated,
account/workspace-wide observations, not unlimited-free promises. This task uses
standard Linux only, no paid runner, upgrade, schedule, keepalive or new service.
Recheck consumption before further runs; diagnose failures before a bounded
correction, and stop when free quota is near exhaustion or payment is required.

## Workflow and verification owner

[ci.yml](../../../.github/workflows/ci.yml) is a JSON-form YAML workflow named `GMI CI`,
with one serial job/check `Required offline checks` (`verify`), Ubuntu 24.04 and
a 45-minute timeout. It runs on main pushes and explicit workflow_dispatch only.
A concurrency group avoids overlapping running jobs without cancelling an active
run. There are no privileged triggers, PR workflow changes or deployment Actions.
Only `contents: read` is granted; checkout does not persist Git credentials.

The three official Actions were resolved and their interfaces checked:
[checkout](https://github.com/actions/checkout/commit/d23441a48e516b6c34aea4fa41551a30e30af803),
[setup-python](https://github.com/actions/setup-python/commit/ece7cb06caefa5fff74198d8649806c4678c61a1),
[setup-node](https://github.com/actions/setup-node/commit/249970729cb0ef3589644e2896645e5dc5ba9c38).
Full SHAs are pinned. Business commands use setup-python's absolute executable,
Python 3.13.11, Node 22.20.0 for the existing backend Action-parity contract,
then Node 24.14.1 for frontend/extension. Both Node setup steps are required by
the final gate; the runner remains one serial Linux job. The official Python
manifest includes an Ubuntu 24.04 x64 archive; Node's official
[22.20.0](https://nodejs.org/en/blog/release/v22.20.0) and
[24.14.1](https://nodejs.org/en/blog/release/v24.14.1) releases are available.
This is not a claim that Ubuntu matches Render's Linux distribution.
The lightweight stdlib scope/final checks use the runner's `/usr/bin/python3`.

Business acceptance runs:

- Editable installation of existing backend/dev requirements and pip check;
  OS/image/Python/Node and resolved Python dependency evidence; Ruff format/check;
  complete strict mypy `src tests` for both Linux and Windows typing targets;
  one full backend pytest from `backend/` on the Linux runner. The Windows
  typing target is static coverage, not a Windows runtime matrix.
- The existing collection-early network/OpenAI guards remain in force. Existing
  config, Render/default/custom origin, research barriers and controlled activation
  regressions stay in the full suite. Explicit PostgreSQL acceptance functions
  requiring a separately supplied database are not invoked by ordinary pytest;
  collection is not a real PG/migration gate. Platform-specific branches retain
  their existing contracts. No real Neon/Auth0/source/model call is authorized.
- The existing `tools.verification.offline_cli_smoke` owns all seven CLI paths,
  external GUID output roots, provider scrubbing and child guards. No second CLI
  acceptance framework is introduced.
- Frontend lockfile-fixed `npm ci --include=dev`, typecheck, selected offline
  tests, actual protected/same-origin build and the production Python
  `load_protected_bundle` loader. The admitted filename/size/SHA-256 map is logged.
  Bootstrap and shared/mixed/unknown inputs run `test:all` once. Only the exact
  reviewed reportWorkflow pair uses reports; the exact manualIntake/manualIntakeDraft
  pairs use legacy plus App.reportOnly/applicationProfile report compatibility.
- Extension typecheck, `npm test -- --run` and production build after locked
  installation are included in the initial/shared/unknown baseline and extension
  changes. Backend-only changes exclude unchanged extension checks. No Chrome,
  native picker or explicit user Send is simulated or claimed by CI.

Installations download dependencies; business tests remain offline. No deployment
hook, Render API key, production database URL, Auth0 secret/keyring or source/model
secret is added. No cache or uploaded artifact is needed; the normal bounded run
logs retain platform defaults (observed 90 days). No entire workspace, venv,
private report, database or unbounded custom log is uploaded. Render builds
independently: a matching SHA is not proof of byte-identical dependency resolution
or artifacts. Check the actual Render build and its admitted public bundle.

## Paths and fail-closed results

[ci_contract.py](../../../backend/tools/verification/ci_contract.py) is a small stdlib
scope/outcome verifier, not a general change-analysis or deployment service.
Checkout fetches full history. The classifier verifies event/ref/checkout SHA and
uses the entire push's before-to-head diff with NUL-delimited paths and
`--no-renames`, so deletes and both rename endpoints remain visible. Invalid
identity/ancestry fails; unknown/empty scope and manual dispatch run full checks.

Exact documentation exclusions, mirrored in Render `buildFilter.ignoredPaths`:
`AGENTS.md`, `PROJECT_HANDOFF.md`, `PROJECT_PHASE_CONTEXT.md`, `README.md`, `docs/**`.
Root documents are not build/runtime inputs; some offline tests inspect reference
docs, which does not make docs-only changes a new runtime acceptance.
`backend/README.md` is package metadata and is deliberately not excluded.
Dependencies, locks, render.yaml, the workflow itself, unknown and mixed files
all enter business checks. The workflow uses a short classifier on every push
instead of native trigger path filters, whose documented diff limit can truncate
large changes. Documentation exclusions skip installations/heavy steps, never the
whole job; the final gate explicitly validates that separate exclusion.
[GitHub diff limits](https://docs.github.com/ja/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons),
[Render filters](https://render.com/docs/monorepo-support#setting-build-filters).

The final always-run step demands outcome=conclusion=success for every required
step and rejects a failed/cancelled job, missing result, neutral or unexpected
skip. No continue-on-error, ignored exit, retry or successful upload can conceal
failure. Render accepts success/neutral/skipped checks, so correctness depends
on this required-step contract and matching documentation filters. Zero checks
or a failed check do not trigger native checksPass deployment.
[Official Render check behavior](https://render.com/docs/deploys#integrating-with-ci).

Local deterministic regressions cover each path class, unknown and mixed files,
a three-commit fixture with 353 changed names including an earlier business
change, deletion and rename, every required-step non-success/missing outcome,
job cancellation and the explicit documentation exclusion. This is offline
refusal logic plus official platform rules, not an observed production failure
commit being blocked. No deliberately broken commit is pushed to main.

## Local bootstrap evidence and material manifest

The current worktree's schema-2 Setup marker, both node_modules, exact Python
3.13.11 executable/import/editable/site isolation and pip health were verified.
Local Node is 22.20.0; no local dependency reinstall or version change occurred.
Ruff format/check passed all 412 Python files; complete mypy passed 385 files;
139 CI regressions passed in 1.50 seconds. After aligning the existing Blueprint
assertions with the approved filters/off-or-checksPass stages, the combined CI and
Render-entry gate passed 194 tests in 2.40 seconds; full Ruff/mypy passed again.
Canonical CLI passed seven paths/eight outputs with zero provider calls and active
network guards. Initial new-file
format differences and an authoring-only f-string error (before writing the
workflow) were corrected, not recorded as passed runs. No test retry, weakened
assertion, worker or timeout modification was used. Safe external logs/cache and
synthetic CLI outputs are retained. Full backend/frontend/extension and protected
build acceptance are assigned to the actual fresh Linux run after bootstrap;
these are not represented as locally rerun or as already passed on GitHub.

M manifest: workflow; CI verifier and test; existing Render Blueprint regression;
render.yaml filters while keeping Off; this authority; AGENTS; root/backend README;
G18K successor decision (ten files).
The public architecture, positioning, demo walkthrough and sample-report/schema
references were reviewed without runtime changes: schema `3c.3`,
`automatic_research_report_v1`, finite entry, provider boundaries and data duties
remain. PROJECT_PHASE_CONTEXT remains historical. Status-only S is limited to
PROJECT_HANDOFF and milestone history after actual results are known.

Initial restricted native HTTPS Git failed before a remote response. Allowlisted
Process/User/Machine generic proxy and Git-specific transport variables were
unset; no system/global/local Git proxy configuration matched. DNS returned a
synthetic-range address, which does not establish causation. The supported
approved host execution path completed native fetch/direct reads and agreed with
the connector. No proxy override, persistent OS/Git/Clash/DNS/Environment change or
provider permission was involved; failed attempts are excluded incidents.

## Bootstrap platform correction

M `357da77246145a25ac1d77cc8f8089295ba638a0` was delivered and retained.
Real run `34768525673`, job `103753743187`, failed complete mypy with 11 Linux
platform typing errors in three files. All later business checks were unrun;
the always-run gate also failed. Job time was 1m16s; account included usage
advanced from 5 to 7 of 3,000 minutes, with $0 billable usage. Render stayed Off.

The minimal correction makes Win32 branches explicit to mypy without removing
Windows handle, process or directory checks. Pure isolation-policy unit fixtures
receive a synthetic Windows directory only on Linux; native Win32 tests retain
the real Windows boundary, while Linux verifies unsupported-isolation rejection.
The UNC fixture uses a spelling recognized by both path implementations. CI now
checks both complete platform typing targets on its same Linux runner; this
workflow correction also requires the full initial extension baseline.
No assertion, offline guard, worker, timeout or suite scope is weakened.

Local correction evidence: Ruff format/check 412 files; complete mypy 385 files
for both Windows and Linux targets; 359 focused cases; full backend 6,987 passed
in 295.92s with the existing Starlette deprecation warning. An initial fixture
format-only failure was corrected before these accepted checks. The correction
manifest is four platform source/test files, workflow and this authority.
Corrective commits/runs remain linear and visible; no amend or forced push.
Hosted results and actual final chain remain in the two final status records.

C1 `e73a86064ce9b660cead91f6830440039f9ea143` retained M as sole parent.
Real run `34769544923`, job `103756500973`, passed both complete mypy targets
but failed backend pytest: 6,941 passed, 5 failed, 40 setup errors, one existing
Windows-only skip, in 264.58s. The 40 parity errors required the already-adopted
Node 22 runtime; they are not authority to relax its version assertion. The five
policy failures showed the synthetic directory needed real inert fixture files
for path admission before its mocked process boundary. Later business steps were
unrun and the final gate failed; Render stayed Off.

C2 only wires official Node 22.20.0 before backend checks and restores 24.14.1
before frontend/extension, includes that setup in required-step rejection tests,
and creates the synthetic directory plus never-executed powershell.exe fixture.
No Action-version assertion or production behavior changes. Its four-file manifest
is workflow, CI verifier, isolation unit fixture and this authority. Local full
Ruff and both complete mypy targets passed; 292 affected regressions passed in
8.14s. The Windows full backend result remains C1 evidence (NOT RERUN for C2);
full Linux backend/CLI/frontend/extension/build must run again on this correction.

## Staged activation and operational acceptance

1. M bootstraps CI and filters with Render still Off. Commit on the local feature,
   fast-forward main, push main only and reconcile native/direct/GitHub authority.
   Real required checks on M or its minimal corrective successor must succeed
   before any auto-deploy activation.
2. Show the exact existing service/origin, successful check and SHA, then use the
   authorized native Render setting to select After CI Checks Pass. Apply only the
   five ignored paths above; no included-path restriction. Do not sync the Blueprint,
   which still contains initial `GMI_BFF_MODE=disabled`. Keep Free/Oregon, existing
   Auth0/Neon/keys, expected origin/callback and `tls-only-free` unchanged.
3. If activation requires a subsequent substantive commit, A has sole parent M
   (or the last accepted minimal correction) and changes only render.yaml's
   off-to-checksPass declaration. Push main only;
   observe A's own checks and a native automatic event after those checks. If the
   platform natively triggers already-checked M and the declaration is correct,
   do not invent A. A manual deploy button never proves automatic deployment.
4. Verify the auto-deploy SHA equals the successful CI SHA, actual build, HTTPS
   shell/JS/CSS/protected marker, anonymous same-origin session, unchanged origin
   and fixed research 503. Recheck Auto Deploy, Blueprint Auto Sync and previews.
   No login is required if anonymous smoke suffices; otherwise at most two ordinary
   Sign ins with existing A/B, user-entered password/MFA, no new account/mail.
5. S is the sole child of the last material commit, changes only the two status
   files, pushes main and is read back. Its light documentation check proves the
   exclusion only. Verify no duplicate business build; do not manually deploy S.
   Feature remains at the final material commit; task may end detached at S.

Retain failed runs/history and keep auto-deploy Off if bootstrap fails. Diagnose
and make only an approved minimal correction; no amend, force-push or conversion
to On Commit. A hosted smoke failure requires stopping auto-deploy on this same
service and preserving the last healthy version/event. Only an already compatible
same-origin/schema rollback is allowed; no database, issuer or key change.
At least one successful real automatic deployment is required for complete CD;
CI success or a configured switch alone is partial completion.

No new database/resource, migration/seed/reset/recovery, generation, live source,
model, registration/mail operation, domain/DNS change, PR, remote feature, tag or
Release is part of this slice. Native/200%/Steam Send/download/cold-start/PG proof
is NOT RERUN here. G18I portfolio scope and existing data/retention duties remain.
Next: minimal durable cost control, explicitly budgeted controlled report
creation, then public registration and purpose-limited mail/recovery/deletion.
Commercial Model H, ProjectPG, FullL3 and enterprise HA are not reinstated.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
