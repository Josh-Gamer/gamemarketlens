# Verification Selection — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 716–890 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Tests and quality gates

- Tests must remain offline and must not call live model or data-provider APIs.
- `backend/conftest.py` owns collection-early provider isolation. Before test-module
  collection it removes exactly `GMI_PROVIDER`, `OPENAI_MODEL`,
  `GMI_RESEARCH_REPORT_PROVIDER`, `GMI_RESEARCH_REPORT_OPENAI_MODEL`,
  `OPENAI_API_KEY`, `GMI_IGDB_CLIENT_ID`, and `GMI_IGDB_CLIENT_SECRET` from the
  pytest process through test-owned monkeypatch state and restores process state
  at unconfigure. It never reads or records their prior values.
- The same pytest boundary blocks DNS, outbound socket activity, and construction
  of real synchronous or asynchronous OpenAI SDK clients. Direct
  `socket.create_connection`, `socket.socket.connect`, and
  `socket.socket.connect_ex` remain blocked. The only socket helper retained is
  an authenticated private loopback `socketpair` used by Windows event loops so
  in-process FastAPI `TestClient` continues to work; it is not a general
  localhost or external-host allowlist.
- Tests that exercise provider selection must explicitly own synthetic settings,
  injected fake clients, or fake transports in test scope. Ambient machine
  configuration is never test input, and a synthetic API key never authorizes a
  real SDK client or provider request.
- Each reproducible bug fix requires a regression test when reasonable.
- Verify in proportion to the approved change. Runtime slices normally require
  formatting, linting, type checks, focused tests and applicable offline suites.
  For frontend suite selection, use the retained-report rule below; backend,
  extension and explicit phase acceptance gates keep their own scope.
  Additional final static checks, including a repeated `git diff --check`,
  follow the general proportional rule below and are not automatically required
  when they add no necessary evidence. This does not waive required test gates.
- A pure Markdown slice may omit runtime gates only when no source, frontend,
  tests, dependencies, config, data, assets, command contract, report/export
  behavior, or runtime behavior changed. Report omitted gates as omitted, not
  passed.
- Repository-wide strict mypy always includes both production code and tests.
  The complete `src tests` zero-error gate is owned by the actual material CI run
  when CI is available. Local focused typing is feedback, not that complete pass;
  do not duplicate both complete platform targets locally by default.
- A no-new-errors or baseline-delta result cannot replace a full zero-error pass.
  Baseline type debt is not an exemption, and focused mypy cannot substitute for
  the repository-wide gate.

### Local feedback and CI acceptance ownership

Before verification, record the changed owners, focused regression commands and
any checks that CI cannot provide. For ordinary approved maintenance, local work
owns worktree/interpreter/Setup health, formatting/linting, affected type checks
and focused regressions. Actual material CI owns the complete offline backend,
complete Linux/win32 typing, canonical CLI, and the applicable frontend/extension
suite and build. Do not run those complete suites locally and then again in CI
by default. A green older commit does not substitute for the current material CI.

Keep necessary local Windows-specific runtime, task-PG/migration/permission,
native browser/200% and other explicit acceptance outside CI. Run the affected
platform tests; a complete local suite needs a concrete wider risk, unavailable
CI, an explicit full-local requirement, or version/release acceptance. Linux
win32 typing is not Windows runtime, and ordinary pytest is not task-PG.

For related work, collect locally checked changes on the feature branch into a
reviewable, reversible batch before advancing and pushing main. A local checkpoint
is not delivered or CI-accepted. Do not push each small verification/documentation
increment merely to obtain another complete run. Reuse still-applicable evidence;
keep actual material CI and checksPass deployment gates at batch delivery. Workflow
changes require an evidence-backed scoped proposal and the existing runner budget.

CI963's full backend pytest took 1,263 seconds. Its frontend tests and protected
build could only start after the backend and CLI finished. Use independent backend
and frontend/extension jobs on the existing standard Linux runners. A separate
preflight uses repository Actions read access for one status lookup of the exact
push predecessor on main in this workflow. Failed, unfinished, ambiguous or
unavailable history makes the current commit run full regression, including
when the correction alone would be backend-only. The preflight reads no logs
or artifacts. Other jobs have only contents read access. Both test jobs classify
the complete push against its event SHA and check the outcome and conclusion of
each of its own steps. The final required check compares both results and their
commit and original push scope. For a transient failure use GitHub's failed-job
rerun. If backend passed and frontend was scoped out, rerun **Frontend and
extension checks** on that original business run. From attempt two, that job
runs the full frontend and extension suites and both builds. Its dependent final
check reuses the successful backend result on the identical SHA. A new commit
needs its own checks. For pytest, measure startup,
collection, test phases and module durations in the full run.

[CI965](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/44896723875)
passed 21,325 backend cases with six skips. Startup to session took 4.47 s,
collection 35.19 s, fixture setup 25.27 s, calls 1,446.50 s and teardown 2.85 s.
The longest calls were the large mixed-report reopen (21.17 s), the real-clock
source wait (21.05 s) and the large strategy evidence reopen (17.61 s).
The slowest module took 64.38 s and the top twenty accounted for 33.7% of
reported test-phase time. The frontend/extension job completed in 6 min 8 s
while backend ran. CI962 and CI963 on the identical predecessor SHA reported
18 min 16 s and 21 min 3 s of pytest time, illustrating runner variation.

The same-SHA [serial CI968](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/44903377984)
and [two-group CI969](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/44905806054)
both passed 21,368 cases with six skips. The disjoint groups executed 10,198 and
11,176 cases with exactly the serial per-case outcomes. GitHub trigger-to-green
fell from 23:16 to 12:50. Summed Linux runner use was 32:01 and 29:04.
The separate frontend job accounted for 2:40 of the 2:57 runner reduction.
The slower backend job took 12:19 and frontend took 6:13 in the two-group run.

The companion [serial CI970](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/44907340115)
took 22:34 end to end, with 30:31 summed Linux time.
[Three-group CI971](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/44909356871)
took 10:42 and 36:22 respectively. It verified 6,220, 7,188 and 7,966 case
outcomes against its same-commit serial reference. All four runs collected the
same 21,374 IDs, with 21,368 passes and six skips. The two- and three-group
commits differed only in CI tooling, its own checks and this guidance.
Compared with two groups, three saved 2:08 elapsed and used 7:18 more runner
time. Its last backend job took 10:17 and frontend took 8:58. Each configuration
has one hosted sample. Two groups give the lower measured runner use.

Regular business pushes run backend pytest in two groups. Each collects all
current test IDs and executes its share once. The CI968 timing layout assigns
modules while the module list matches. Added or renamed modules trigger a
deterministic rebalance by current case count. Both runners must agree on the
current SHA, complete collection, collection skips and both group manifests.
The final gate checks actual executions against that inventory. Documentation
pushes with a verified green predecessor skip the peer. Manual dispatch with
an empty partition runs a fresh serial reference.

For a controlled comparison, the serial reference emits two- and
three-group plans balanced by whole-module time and bound to its commit. Enter
the selected plan in `pytest_partition` on that same main SHA. Each group
collects the full suite and checks its assigned node IDs, actual phase outcomes
and collection skips. The final gate requires distinct execution receipts.
Lint, both type checks, CLI, frontend and extension run once. Measure trigger
to green in the GitHub summary and sum runner time from Usage. A changed commit
requires a fresh serial reference for this comparison.

The November 21 slow-test review retained real 10-second admission expiry and
21-second search waiting. A separate unit test advances its own event loop
while the actual acquisition lock is occupied. Mixed-report fault tests use
fresh copies of saved inputs. All positive generation/reopen modes still run.
The same 51 Windows cases passed in 47.15 s before and 22.85 s after. Seven
process-local negative controls failed at the intended assertions, covering
deadline, plan, owner, settlement, version, partial count and saved reopening.
Five distinct capacity drafts retain their own serialization and saved readback.
Sharing only the inputs and SDK envelopes preserved all 18 non-timing measures
for each draft. These five cases took 66.98 s before, then 64.05 s and 50.31 s
on the same Windows machine.

Once the coherent batch passes focused checks, commit/push through the approved
delivery contract and await the real required CI. Failures still require diagnosis
and a scoped fix; do not retry unchanged failures or relax assertions. After a
fix, rerun affected local checks and let the corrected material CI own its
complete gate. Record unrun local suites as NOT RERUN - CI-owned, never as local
passes. Existing historical failures and explicit slice requirements remain
unchanged.

### Frontend report and legacy test selection

The explicitly approved [legacy frontend retirement](../../project/legacy-frontend-retirement.md)
supersedes the two-project scheduling rule and legacy-UI support requirement in
this section. Backend legacy compatibility, historical acceptance and custody
duties are unchanged. This retirement is not permission to remove assertions
to obtain a pass in ordinary maintenance.

`frontend/vite.config.ts` now owns one project, `reports`; `test:reports`,
`test:all` and `test -- --run` all collect every retained frontend test.
Local feedback uses affected tests; actual material CI owns the complete selected
suite. Shared/configuration/dependency/unknown changes retain the full gate.
Default-entry, old-route rejection, retained-draft, account/transport, report,
image/PDF and mixed compatibility assertions stay covered. When collection changes,
compare it with the complete file inventory and verify no omissions or duplicates.

The process preflight, serial heavy-suite policy, runner defaults, workers,
isolation, zero retries, timeout policy, typechecks/builds and separately required
native/backend/extension gates remain. Explicit full-gate requirements win;
historical G18F acceptance is neither rerun nor superseded by this scheduling change.

### Main CI and existing-origin deployment

[G18L](../operations/phase_6g_g18l_check_gated_deploy.md) owns the minimal `GMI CI` workflow
and its single `Required offline checks` job. Every main push receives an uncapped
whole-push scope check. Only root AGENTS, PROJECT_HANDOFF, PROJECT_PHASE_CONTEXT,
README and `docs/**` are documentation exclusions; backend README, dependencies,
locks, workflow and Render configuration remain business inputs. Keep these exact
exclusions aligned with Render build filters. Documentation gate success is not
new business acceptance. [G18L.3](../operations/phase_6g_g18l_3_backend_frontend_ci.md)
supersedes the G18L.1/G18L.2 finite internal-backend allowlist for future pushes.
Canonical `backend/**` business inputs, alone or with ordinary documents, retain
full backend CI and skip all six frontend installation/typecheck/test/build
steps. This includes backend API/session/services/export, CLI/verifiers, package
metadata, dependencies, migrations and tests. Backend README remains a business
input. Five exact browser/CI owners retain frontend `test:all`:
`backend/src/game_market_intel/api/web_bundle.py`,
`backend/tests/unit/test_web_bundle.py`,
`backend/src/game_market_intel/sources/steam_store_browser_capsule.py`,
`backend/tools/verification/ci_contract.py` and
`backend/tests/unit/test_ci_contract.py`.
Frontend dependencies/configuration, workflow/Render configuration, unknown or
noncanonical business paths and mixed frontend/backend changes retain
`test:all`. The finite report leaves retain the reports group when no other business scope
is mixed in; retired legacy paths/deletions are unknown paths and retain test:all.
Empty/unknown scope and workflow_dispatch retain the full baseline. Whole-push
rename/delete coverage, extension scheduling and required-step validation remain
unchanged. A skipped frontend gate is not frontend compatibility acceptance;
explicit complete acceptance requirements and historical results still apply.
Scope exclusions and required step outcomes are validated explicitly; failure, cancellation or missing work
must never qualify a business deployment. Hosted bootstrap/activation and current
switch state are distinct facts in the phase and status records.

This is the existing personal portfolio service only. Keep Blueprint Auto Sync,
PR previews, public registration and research closed. CI has no production secrets,
live database/source/model access or migration authority. Disposable hosted runners
may install the existing dependencies; this grants no local Environment recovery.
Free-minute limits remain account-wide and finite. No domain purchase is pending.

### Canonical offline CLI verification

Ordinary maintenance and Release acceptance for credential-free CLI behavior
MUST use the repository-owned verifier from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke `
  --output-root <repository-external-task-owned-GUID-root>
```

Do not execute its two retained formal-report acceptance commands under ambient provider
configuration and describe that execution as offline acceptance. Raw CLI execution
is reserved for explicitly approved product or provider behavior. The canonical
verifier owns an external empty child working directory for each command, reads no
repository `.env`, scrubs all child `GMI_*` and `OPENAI_*` values before setting
the two mock authorities, runs network and OpenAI-constructor guard probes before
importing the CLI, requires zero provider calls and zero outbound network, stops on
the first failure, and never retries. Accepted attempts and excluded attempts must
remain explicit. Any accidental provider activity is a hard stop, not a warning.
Isolation must not remove or disable normal user-configured OpenAI product behavior.

Canonical commands when the respective local gate is required, subject to the
verification-owner policy and interpreter preflight below. This is not a default
instruction to duplicate CI's complete suites. Resolve the current worktree's
backend and run the selected Python gates from `backend/`:

```powershell
$Repo = (Get-Location).Path
$Backend = Join-Path $Repo "backend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Missing current-worktree backend Python virtual environment."
}

Set-Location -LiteralPath $Backend
& $Python -m ruff format --check .
& $Python -m ruff check .
& $Python -m mypy src tests --cache-dir $MypyCache
& $Python -m pytest --basetemp $FullBaseTemp
git diff --check
```

<!-- End of retained source segment. -->
