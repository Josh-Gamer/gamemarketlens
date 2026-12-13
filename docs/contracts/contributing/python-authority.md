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

Before pytest or mypy use [external directories](browser-and-temp-verification.md#external-pytest-and-mypy-directories)
and [provider isolation](verification-selection.md#tests-and-quality-gates).
For platform constraints and failure handling, read
[verification failures](verification-failures.md). For Vitest execution, read
[the Vitest owner](vitest-processes.md#canonical-frontend-execution); Python
authority does not define a separate frontend runner contract.

The October 13 maintenance amendment moves the frontend rules formerly below
this paragraph to that existing Vitest owner and preserves their operative
conditions. The original timing observations remain in
[the frozen pre-amendment segment](https://github.com/Josh-Gamer/gamemarketlens/blob/7f853b1b5332f046cb17e4ebb0f8704907902322/docs/contracts/contributing/python-authority.md).
They are historical evidence, not a demand to reread or repeat those probes.

<!-- End of retained source segment. -->
