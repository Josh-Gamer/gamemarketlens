# Vitest Processes — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 1302–1379 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

### Worktree-scoped Vitest process preflight and rerun hygiene

Before every command that starts Vitest, inspect the currently running processes
for an already-running Vitest invocation attributable to the current worktree.
This preflight applies to frontend and WebExtension focused, owning-file, and
full-suite Vitest commands, including the first command in a task. Ordinary
slices permit only one current-worktree Vitest invocation at a time: never start
a focused or full-suite invocation while another Vitest invocation for that
worktree remains active.

Attribute a process positively from the available command line, current-worktree
path, frontend or WebExtension `node_modules` path, Vitest or vite-node command,
parent/child ancestry, and known launch PID or process tree. On Windows, use a
read-only process inspection that exposes the process ID, parent process ID,
name, and command line when available. Process name alone is insufficient.

Never terminate Node, npm, Vite, repository, or browser-acceptance processes by
name or broad category as Vitest cleanup. Protect Vite development and browser-
acceptance servers or helpers, unrelated WebExtension tooling, another
worktree's Vitest, user-owned Node processes, and every other unrelated process.
Only a positively attributable current-worktree Vitest process tree may be a
cleanup target under this rule.

If a Codex, shell, tool, or orchestration outer wait limit ends before Vitest
completes, while Vitest itself reports no assertion failure, test timeout,
Worker/RPC failure, or unhandled error and produces no final exit result, the
attempt remains an incomplete environment execution. It is not a Vitest pass.
It is not a Vitest test failure. Inspect the current-worktree Vitest process
state immediately and do not launch a replacement while a matching process
exists.

If the original invocation completed naturally and has a trustworthy observable
final result, use that result and do not rerun merely because the outer wait
ended. If it remains legitimately active and its final result can still be
observed reliably, allow or poll that invocation to completion without starting
a duplicate. If it is orphaned or interrupted, or its final result can no longer
be obtained reliably, terminate only its exact positively attributed current-
worktree Vitest process tree. Then inspect again and prove that zero matching
current-worktree Vitest processes remain before any rerun.

Only after that zero-residual gate may the exact same canonical command be rerun
with only a larger repository-external outer waiting allowance. Residual-process
cleanup after an incomplete outer wait is environment and process hygiene, not a
Vitest retry, so that exact-command rerun does not violate the zero-test-retry or
single-pass semantics. It does not erase or reclassify a real Vitest failure; any
assertion failure, Vitest-reported test timeout, Worker/RPC failure, unhandled
error, or completed non-zero exit remains governed by the existing failure and
stop-condition rules.

When a Node- or Vitest-like process cannot be safely attributed to both the
current worktree and the interrupted or current invocation, do not guess and
terminate it. Use its command line, ancestry, known launch PID, worktree path,
and process-start relationship to resolve the ambiguity. If attribution remains
unsafe and another run could overlap it, stop verification and report a process-
attribution blocker.

This process hygiene does not authorize changes to the Vitest or per-test
timeout, retry, workers, `maxWorkers`, pool, isolation, file parallelism,
reporter, assertions, package scripts, Vitest or Vite configuration, Node
version, or dependencies. Only the repository-external waiting allowance and
the precisely attributable process lifecycle may change.

The final verification record for an outer-wait interruption must state whether
a residual current-worktree Vitest process tree was found; whether the original
completed naturally or was precisely cleaned up; whether zero matching processes
were confirmed before a rerun; whether the exact canonical command was reused;
and whether only the repository-external outer wait changed. Record only these
minimal safe facts, not a raw process dump, username, or private path.

This single-pass rule does not replace or relax independently required frontend
typecheck, frontend production build, applicable focused tests, Ruff,
repository-wide strict mypy over `src tests`, pytest, applicable browser/reflow/
focus acceptance, mandatory real Chrome `200%` acceptance, or
`git diff --check`.

Required Vite server or manual browser smoke must also run directly in the
approved widened context.

<!-- End of retained source segment. -->
