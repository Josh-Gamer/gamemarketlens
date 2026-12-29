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
  follow the [proportional review rule](windows-exact-edits.md#general-proportional-cleanup-and-final-static-review)
  and are not automatically required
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

A failed or incomplete gate blocks dependent delivery. Apply the
[failure rules](verification-failures.md#bounded-execution-and-evidence-preserving-failure-handling)
to preserve the original result, correct authorized defects and reverify.
For CI, retain the failed run and exact SHA. Distinguish a justified transient
rerun from a new fix requiring its own checks. Never reuse an earlier green
commit as proof for changed code.

Before verification record the changed owners, focused regression commands and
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

<a id="comparing-pytest-schedules-153"></a>
**Comparing pytest schedules (Goal 3 §15.3)**

Use eight backend pytest groups on pushes that run pytest. Keep the
two-group manual reference and fallback. To revert automatic selection,
set `PUSH_GROUPS` to 2 in the [planner](../../../backend/tools/verification/ci_pytest_plan.py)
and verify the same collection, matrix and final check. A normal eight-group
push does not produce a paired index or substitute for a comparison trial.

On `38616acb`, all four first attempts matched the environment, 1,310
modules and 28,943 outcomes including six skips. Times are seconds.
Spread is the difference between the slowest and fastest groups divided
by the slowest. Summed job time includes parallel work.

| Groups and run | Trigger to green | First start to green | Slowest group | Spread | Summed job time |
| --- | ---: | ---: | ---: | ---: | ---: |
| [2 · 1395](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52183059414) | 1923 | 1920 | 1894 | 30.6% | 3655 |
| [4 · 1396](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52187358842) | 798 | 794 | 764 | 20.3% | 3239 |
| [6 · 1397](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52189364290) | 783 | 779 | 756 | 41.0% | 3939 |
| [8 · 1398](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52191194152) | 638 | 633 | 613 | 40.8% | 4843 |

Eight groups cut elapsed time by 66.8% against two and used 32.5% more
summed job time. Four used the least job time. Choose eight for the
shortest wait on existing free runners. Every spread missed the target.
Track the slowest modules and runner variation on subsequent pushes.
One sample per schedule cannot establish median or tail performance.

For comparisons use the same main SHA, full test scope, standard free Linux runners and
[dependency constraints](../../../.github/ci-pytest-constraints.txt) on push
and manual runs. Check the installed environment fingerprint, runner image,
commit and event. Keep the required offline checks, CLI, frontend, extension,
build and deployment rules. Do not trigger extra production deployments.

1. Reuse a successful two-group run with complete evidence. If missing,
   dispatch `pytest_expected_groups=2` with both other fields empty. A
   narrower push can establish backend correctness. For full-workflow timing
   in that case, also measure the two-group plan on the matching full scope.
   Investigate order or isolation anomalies with focused checks first.
   Only when necessary, use `serial` with both fields empty for a full
   serial reference, then validate all four group counts against it.
2. The static job independently collects the full suite without partitioning.
   Each group verifies collection, selected IDs, actual starts, all phases
   and skips. The [final check](../../../backend/tools/verification/ci_pytest_cases.py)
   reconstructs outcomes by position in the same sorted collection. Ordinary
   three-phase passes use a compact default. Every deviation is explicit.
   The [independent collector](../../../backend/tools/verification/ci_pytest_partition.py)
   derives the expected Linux result digest from the complete roster and the
   reviewed skip identities and phases. It rejects skipped collectors. Review
   changes to platform or fixture applicability alongside those expectations.
   The final job requires the digest to match before accepting a push, issuing
   a comparison index or validating a trial. A new run cannot use an archive
   missing this proof. Each group also rebuilds timings from pytest calls
   before report generation and checks each scheduling unit against report
   totals. Its `phase_digest` binds ordered positions, counts and milliseconds
   to the inventory, plan, run and group. The final job verifies this against
   the independent collection and received times. Both paths use the same
   pytest clock. Recheck older receipts with their original code only.
   Missing, duplicate, unexpected, failed or mismatched evidence blocks acceptance.
3. From the successful final check copy the `GMI paired comparison index`
   to `pytest_index` and an exact `GMI measured N-group partition` value to
   `pytest_partition`. Set the expected count separately. Check the scheduled
   matrix and all receipts. The serial fallback emits its own index and
   plans at the same final check. Verify each original successful first
   attempt in Actions on main for this repository and workflow. Digests
   alone establish consistency. Confirm the origin separately.
   The [placement weights](../../../backend/tools/verification/ci_pytest_timings.json)
   use the median elapsed milliseconds per module from
   [CI1395](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52183059414),
   [CI1396](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52187358842),
   [CI1397](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52189364290)
   and [CI1398](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/52191194152).
   Verify all 1,310 module labels, sizes, order and receipts against the
   same suite, environment and per-case results before taking medians.
   Scale changed modules by case count and use the median rate per case
   for new modules. Historical weights affect placement only.
   On eight-way pushes, split only the four independently exercised cases
   of each panel cell and cited panel module. Keep the first and last
   ordinals together and the middle two together, in separate jobs.
   Derive shares from normalized CI1400 and CI1401 case durations for
   panel cells and paired durations for cited panels. Verify both modules'
   run identities and durations against the independently reviewed split
   digest on load and refresh. Require exactly one physical timing row
   for each split module with four cases and a positive integer duration.
   Reject aliases and case rows in that physical history. A physical
   refresh preserves the reviewed split digest. Changing split samples
   requires reviewing the original runs
   and updating the pin in [the scheduler](../../../backend/tools/verification/ci_pytest_partition.py).
   Preserve actual case ordinals, reconcile case times against the physical
   module in each job and reject changes in membership or pair placement.
   Two-way fallback and manual comparisons retain whole modules.
4. Feed the [offline summary](../../../backend/tools/verification/ci_pytest_plan.py)
   UTF-8 JSON on standard input. Supply `sha`, the index as `baseline`
   (or `serial` for the fallback), verified trial rows as `trials`,
   all baseline timing rows as `timings` and normalized Actions `runs`
   keyed by run ID. Each run needs `repository` (Josh-Gamer/gamemarketlens),
   `workflow` (.github/workflows/ci.yml), `pytest.collection` from
   `GMI independent collection` and `pytest.receipts` from `GMI pytest receipt`
   sorted by group. Replay all runs against the original inventory and
   rebuild each plan from the audited baseline weights and outcomes.
   Compare `module_phases` by group. It sums the measured reference times
   of modules in the new group and reports their observed phase times and
   drift. These exclude startup and collection. A timing change alone cannot
   identify its cause. Keep only sanitized evidence. Avoid large command-line
   payloads.

Count successful first attempts for timing. A rerun can satisfy the original
gate. Report trigger-to-green, first-start-to-green, measured queue time
separately from readiness delays, installation, collection, execution and
aggregation, slowest group, spread relative to slowest, summed job time
and reported Runner usage. State sample size, failure and rerun rates and
uncertainty. Target median ≤12 minutes, P90 ≤15 minutes and spread ≤15%.
A single trial cannot establish stability. Check the adopted layout on
an actual push before claiming improvement. Preserve full regression on
ambiguous predecessor history. Record additional work when multiple
runs on one SHA trigger that fallback.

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

[G18L](../operations/phase_6g_g18l_check_gated_deploy.md) and
[G18L.3](../operations/phase_6g_g18l_3_backend_frontend_ci.md) preserve
deployment history. Use the [actual workflow](../../../.github/workflows/ci.yml)
for predecessor preflight, backend checks and pytest groups, frontend and
extension checks, and the final `Required offline checks` verdict.

The [scope classifier](../../../backend/tools/verification/ci_contract.py)
owns exact paths and outcomes. Use `is_document`, `classify` and `job_scope`
on the uncapped whole push, including both sides of renames and deletions.
Align Render exclusions with the documentation set. A docs-only result
establishes no new business acceptance. Backend README is a business input.

- Ordinary canonical backend-only business changes retain full backend CI.
  `BACKEND_FRONTEND_PATHS` adds full frontend checks for listed owners.
  Within backend-only changes, only its `CI_CONTROL_PATHS` subset also
  schedules the extension. Do not infer one gate from the other.
- Non-backend business paths also schedule the extension. Only a business
  set entirely in `REPORT_LEAVES` selects the reports group. Mixed changes,
  frontend dependencies, configuration and unknown frontend paths retain
  full frontend coverage. Empty or unavailable scope and manual dispatch
  keep the full baseline. Respect predecessor escalation and rerun rules.
- Check job results, required steps, original scope and SHA. Skipped checks
  do not prove compatibility. Cancellation, failure or missing required work
  cannot qualify a deployment. Verify actual deployment independently.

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
verification owner, [Setup](environment.md#automatic-codex-environment-dependency-ownership),
[exact interpreter](python-authority.md), [child isolation](verification-failures.md)
and [external pytest and mypy directories](browser-and-temp-verification.md#external-pytest-and-mypy-directories).
Resolve cache and basetemp variables before invoking either tool. Avoid
duplicating complete CI suites by default. Resolve the current worktree's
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
