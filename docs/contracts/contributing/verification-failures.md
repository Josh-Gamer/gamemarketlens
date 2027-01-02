# Verification Failures — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 1039–1162 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Mandatory Windows verification execution policy

### Bounded execution and evidence-preserving failure handling

Follow [authority and stop conditions](authority-and-approval.md#stop-conditions-environment-exception-and-tool-authority).
A failed or missing mandatory check blocks dependent delivery. Retain its
original scope, version, observations and safe diagnostics. For ordinary
in-scope failures, diagnose, repair without weakening protection, then run
the applicable gates on the corrected material. Keep failed, skipped and
unknown outcomes alongside the new result. Continue independent authorized
work. Stop unsafe operations and report unresolved gates. No retry of a
denied action or uncertain write follows from repair authority.

Isolation, correct toolchain, exact authorized Setup, observable exit codes,
substantive acceptance and evidence preservation are requirements. A new generic
external runner is not a default prerequisite for a few bounded operations.
Prefer the accepted repository-owned verifier/command, then a verified exact
executable with explicit cwd/arguments, and only when necessary and separately
allowed a minimal purpose-specific launcher. This is not a script ban: the
canonical offline CLI verifier, tracked Setup and G17W bounded Node subprocess
owner retain their network, secret, timeout, output and process boundaries.
When Setup execution is authorized and needed, obtain its exact nonempty body
through structured TOML parsing and verify identity before execution; extraction
alone grants no execution permission.

Treat known stable platform restrictions as environment constraints; do not
deliberately reproduce them as test attempts. When applicable authority and the
current tool permit the required execution context, use it directly. Known
Windows examples include Vitest/esbuild or Vite `spawn EPERM`, TypeScript
`.tsbuildinfo`, pytest temporary-directory cleanup and mypy cache writes.
This consolidates the former Python-authority platform paragraph; it never
authorizes bypassing a policy denial or changing Setup-owned dependencies.

Give each operation a clear purpose, target and side effects. Prefer transparent
operations without combining unrelated download, installation, execution,
deletion and audit work. There is no magic command-length safety threshold:
short commands are not inherently safe or guaranteed approval, and long commands
do not establish Auto-review causation. An independently allowed operation may
use an ordinary approved representation to satisfy OS/argument transport limits;
that does not authorize reformulating an explicitly policy-denied action.

When isolation is required, construct only the necessary child environment.
Remove excluded provider-authority keys and prove absence with key-presence
booleans; empty strings, quiet output or an unverified null-setting API are not
proof. Never read/print prior secret values. Preserve necessary OS variables and
discovered Git/Node/Python paths without changing User/Machine or unrelated
Process state. A child's minimum environment is contextual, not one universal
allowlist or a reason to build a new environment framework.

On resource-constrained machines, default to serial top-level scheduling of
heavy acceptance suites such as complete frontend Vitest and backend pytest.
First reduce avoidable test cost: scope repeated DOM queries, reuse controls
while they remain mounted, wait for the actual required state, and avoid
redundant verification when unchanged-byte evidence is sufficient. Preserve
test coverage, substantive assertions, isolation, workers, pool, file
parallelism and retries; do not skip a required acceptance gate.

If measured complex interactions still exceed their test budget after that
cost review, a coding agent may increase the affected test's timeout without
another permission request. Keep the adjustment local to the demonstrated
case, record the original failure, cost review/reductions, measured duration
and new budget, and rerun the affected tests. A further full-suite run is not
required when all of the following hold:

- The latest required canonical full run completed with an observable result;
  all failures were confined to these identified cases and classified as test
  waiting timeouts. Every other case passed.
- The final correction changes only those cases' local test or individual
  query/wait timeout values. Test interactions, fixtures, assertions, production
  code, shared helpers and global runner configuration remain unchanged from
  that full run; no other subsequent code/configuration change requires a full
  gate. A timeout that is itself asserted behavior is not a waiting budget.
- Every affected case passes a focused rerun with the required process preflight
  and unchanged workers, pool, isolation, file parallelism and retries. Any
  newly observed non-timeout failure must be resolved under the ordinary gate
  rules and cannot be dismissed through this exception.
- Preserve the original failed full-run result, exact budget changes and focused
  results. Record the additional full run as `NOT RERUN - local-wait-budget
  exception`, never as a new full-suite pass. The focused result resolves only
  the identified waiting failures, not broader timing stability.

Otherwise, retain the full-suite gate required by the change's scope. An explicit
request to repeat the full suite or evaluate scheduling/timing stability wins.
No additional user permission is needed for the qualifying exception. It does
not skip the initial required full run or any independent backend/native gate.
Production/provider timeouts and global test-runner settings remain outside
this authority. One overlapping timeout does not prove all timeouts are
load-related; unresolved assertions, worker/RPC errors, unhandled errors or
other required-gate failures still block delivery.

Classify the observed failure before choosing handling: opaque pre-execution
policy rejection, OS launch error (including 206), closed input channel,
environment/locator preparation error, outer-wait interruption, child timeout,
or assertion/test failure. Record process-start status and exact safe error
text; keep unsupported root causes unknown. An opaque pre-execution rejection
may use the bounded resubmission exception below; all other policy denials stop
the rejected action. Continuation outside that exception must be materially safer
and independently allowed. Never execute the same denied action through another
interpreter, encoding, wrapper or split. OS length-error handling is no authority
for that bypass.

For an already approved local repository read, file creation, exact edit,
offline verification command or [eligible native Git step](git-delivery.md#codex-worktree-branch-preparation),
allow at most two additional submissions of identical tool arguments after
2 and 5 seconds respectively. Apply any tighter count or time limit. All
conditions below must hold.

- The tool reports only an opaque `blocked by policy` rejection, without an
  actionable reason, explicit no-retry instruction, or higher-priority prohibition.
- The tool explicitly confirms rejection before process start. Unknown process
  state, timeout, cancellation, partial execution, and unknown effects do not qualify.
- The platform explicitly permits that identical resubmission. Silence is
  insufficient. Preserve all permission, approval and safety requirements.
- A read-only check proves the same target/worktree authority and unchanged
  pre-action state, including relevant bytes or continued absence of a new file.
  No unrelated change exists. Apply the linked Git checks to every Git step.
- Exclude credential access, live provider requests, database or infrastructure
  execution, installation and deletion. Remote access is limited to an authorized
  Git ref read or the specified branch push through the existing approved
  transport. No other external write qualifies. Never split a refused operation
  after the fact, combine it with other effects or change its form to obtain
  execution. The exception never covers mixed Git operations.

Keep the original rejection, safe error text, unchanged-state evidence, attempt
count and each result. Count attempts across tool calls, turns and continuations;
do not reset the limit. After each rejection, repeat the unchanged-state check
before the next permitted submission. Do not change the command, interpreter,
encoding, wrapper, target, security settings or permissions to obtain execution.
If the limit is exhausted or any condition fails, stop and report the blocker.
This exception supersedes the general immediate-stop wording for qualifying
pre-execution rejections only. It is not a retry of a started test, failed assertion,
verification gate, runtime operation, or unknown side effect. It changes no test
coverage, worker/pool/retry configuration, production timeout or acceptance gate.
The existing proportional final-static/cleanup skip rule retains its precedence
for those two activity classes; this exception does not turn their skip into retry.

Retain file-scoped exact-edit/read-back/diff, substantive schema/security/
semantic/integrity acceptance, privacy, scope and native-Git delivery evidence.
Static implementation does not make required acceptance optional. Do not add a
combined final-static runner just to complete a checklist. Apply the existing
General proportional cleanup and final static review rule when evidence is
sufficient; concrete safety/correctness/permission/authority gaps still stop
work. Report omitted, historically user-waived and policy-blocked activities
separately, never as passed; a new probe cannot rewrite an old disposition.
Unknown root cause is a valid bounded result, not a reason for unlimited probing.
See the [maintenance evidence record](../../maintenance_codex_bounded_execution_and_failure_classification.md)
for the source limits and incident ledger.

<!-- End of retained source segment. -->
