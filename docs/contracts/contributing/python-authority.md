# Python Authority — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 1163–1301 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

### Worktree-local Python interpreter authority

For ordinary coding-agent execution in an already prepared Codex worktree,
every Python invocation MUST directly call the current worktree's
`backend\.venv\Scripts\python.exe`. This applies to ordinary shell commands,
manual verification, Ruff, mypy, pytest, FastAPI, Python scripts, import probes,
and any task-specific Python execution. Resolve the interpreter from the current
repository root as shown in `Tests and quality gates`; do not rely on `PATH` or
virtual-environment activation alone.

Do not invoke `python`, `python3`, or `py` as an executable, use a system-level
Python, or use the `backend/.venv` from the primary checkout or another worktree.
Before the first Python execution in a task, invoke the preflight through the
exact current-worktree executable and verify all of the following:

1. `backend\.venv\Scripts\python.exe` exists in the current worktree.
2. `sys.executable` resolves to that exact worktree-local interpreter.
3. `game_market_intel.__file__` resolves inside the current worktree's
   `backend/src` tree.
4. Editable distribution metadata and its `direct_url.json` exist.
5. `direct_url.json` identifies an editable install rooted exactly at the current
   worktree's `backend` directory.
6. Imports and package site directories do not resolve to the primary checkout,
   another worktree, or system site-packages.

If any check fails, stop and report an environment blocker. Do not recover by
using a system interpreter, invoking bare `python` / `python3` / `py`, manually
creating `backend/.venv`, running `pip install` or `pip install -e`, changing
`PATH` or an IDE interpreter, reusing another worktree's `backend/.venv`,
changing repository configuration, or installing or upgrading dependencies.

This authority governs ordinary coding-agent task execution and prohibited
manual recovery; it does not change the supported Codex Environment automatic
Setup lifecycle. A coding agent must not manually invoke system Python to
reproduce, replace, or bypass Setup. Automatic Setup is a separate,
execution-affecting tracked-config surface: changing it requires separately
approved scope, authorization for a config-only local validation commit, and
fresh-worktree acceptance. These rules do not authorize a change to
`.codex/environments/environment.toml`.

Known stable Windows sandbox restrictions MUST be treated as environment
constraints, not as verification attempts that need to be intentionally
reproduced.

Do not first run a command in a context already known to fail only to record the
expected sandbox failure. When a required command is known to need approved
widened execution, run it directly in that approved context.

Known stable restrictions include:

- Vitest / esbuild `spawn EPERM`;
- Vite `spawn EPERM`;
- TypeScript `.tsbuildinfo` write failures;
- pytest temporary-directory or basetemp permission/cleanup failures;
- mypy cache database write failures.

Frontend verification:

```powershell
cd frontend
npm run typecheck
npm test -- --run
npm run build
```

On Windows, Vitest 4.1.11's default worker pool, default isolation, and default
file parallelism are the current canonical full-suite execution contract. Run
the full suite without `--maxWorkers`; the repository configures no worker cap.
The [October9 security maintenance](../../project/dependency-security-repair.md)
records the patch's focused Windows verification and separate full CI gate.
The historical Vitest 4.1.10 A7 compatibility probe passed the focused
default-parallel command three times and the full default-parallel suite three
times, with zero timeouts, Worker/RPC errors, `onTaskUpdate` errors, unhandled
errors, or retries. Those repeated runs are not new 4.1.11 acceptance.

The former one-worker policy remains historical evidence from the Vitest 3
worker/RPC architecture. The original two-worker contract was based on the
expanded 14-file / 234-test B1 suite. A later React Custom maintenance exact
tree completed 14/14 files and 247/247 assertions twice under direct-console
canonical execution but exited 1 both times with the identical child-process
`onTaskUpdate` RPC timeout. The B2.1 263-test exact tree also passed the
two-worker command twice with exit 0, so the failure was intermittent and
timing-sensitive rather than a simple suite-size threshold. The upstream
60-second `onTaskUpdate` Worker/RPC mechanism substantially matched the local
symptom, but the precise local trigger was not fully isolated.

With one worker, the maintenance exact tree passed three times and the B2.1
exact tree passed twice, all with exit 0 and no worker/RPC error. That evidence
made one worker the former Vitest 3 stability mitigation; the read-only
lifecycle audit did not confirm a repository-local test defect, and the passing
threads-pool diagnostic did not become the contract.

Do not reintroduce a worker cap in a later slice without a reproducible
regression and a separately approved tooling evaluation. Default pool,
isolation, file parallelism, timeout, retry, reporter, and assertions remain
unconfigured. This Windows full-suite contract is testing infrastructure, not
product runtime behavior or a guarantee for every machine or future Vitest
version. Focused test commands remain slice-specific.

For ordinary frontend runtime and test slices, the selected complete successful
default-parallel Vitest suite is owned by CI under the verification-owner policy.
If a complete local run is independently required, one successful run suffices.

The first canonical full-frontend Vitest invocation in a task MUST receive a
repository-external outer waiting allowance of at least 30 minutes. The current
Windows suite routinely takes more than ten minutes, so a shorter orchestration,
tool, or shell wait is not the default contract. This allowance governs only how
long the caller waits for the existing process; it does not change Vitest or
per-test timeouts, workers, `maxWorkers`, pool, isolation, file parallelism,
retry, reporter, assertions, package scripts, or checked-in configuration.
Focused and WebExtension commands may retain proportional outer waits.

Outside the local-wait-budget exception below, the required full run must
complete with exit code 0 under the repository's checked-in default worker pool,
isolation, file parallelism, timeout, retry and reporter contract.

Repeated full-suite runs are not required by default. The evidence-bound
[local-wait-budget exception](verification-failures.md#bounded-execution-and-evidence-preserving-failure-handling)
also permits resolving a completed run's identified waiting failures with focused
reruns when its final correction contains only local timeout values. In that
case, preserve the failed full result and report the focused resolution separately;
do not claim the original run exited 0 or that a new full run passed.

Outside that exception, repeated full-suite execution is required only when:

- the approved slice explicitly evaluates test infrastructure or timing stability;
- a reproducible flaky, Worker/RPC, timeout, lifecycle, or scheduling defect is
  under diagnosis; or
- the user or approved prompt explicitly requires repetition.

Historical milestone or verification records that mention two, three, or other
repeated successful runs remain historical evidence. They do not create a
standing repetition requirement for ordinary future slices.

A real Vitest failure includes an assertion failure, a test timeout reported by
Vitest, a Worker/RPC failure, an unhandled error, or a completed Vitest process
with a non-zero exit. A real Vitest failure remains a stop condition. A later
incidental successful run does not automatically erase the earlier failure. The
failure may be superseded only after an explicitly approved diagnostic or
stabilization decision has classified the cause and completed the required
correction or evidence-bound resolution.

<!-- End of retained source segment. -->
