# Windows Exact Edits — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 891–1038 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Mandatory Windows exact-edit protocol

### Repository text and encoding authority

- `.gitattributes` is the repository authority for Git text/binary classification and end-of-line conversion.
- `.editorconfig` supplies editor defaults and does not override Git attributes.
- Ordinary tracked text uses LF in both the Git index and the working tree.
- `*.bat` and `*.cmd` use LF in the Git index and CRLF in the working tree.
- Paths marked `-text` are binary and must not be newline-normalized.
- Text remains UTF-8 without BOM unless a path-specific rule or an explicitly approved migration states otherwise.
- For child tools whose stdin/stdout contract is UTF-8, explicitly encode and
  decode that transport as UTF-8. In Python, use `encoding="utf-8"` with text-mode
  subprocess pipes, or pass explicitly encoded bytes. Reading the source file
  as UTF-8 does not configure subprocess pipe encoding; never rely on the
  Windows locale default. Confirm the tool's transport contract before applying
  this rule. It does not authorize reformulating a policy-denied action.

In Windows Codex worktrees, repository edits MUST use small, file-scoped,
literal exact replacements.

- Do not use `apply_patch`.
- Do not use a dedicated patch tool.
- Do not use `git apply`.
- Do not create a temporary patch-root copy.
- Do not use copy-edit-copy-back workflows.
- Do not use fuzzy matching or regex replacement for repository edits.
- Do not reconstruct or rewrite an entire existing file from a newly assembled
  replacement document unless the file is explicitly generated.
- Creating a new approved file directly at its target path is allowed.

For every replacement:

1. Read the current file from the approved writable worktree.
2. Detect the file's encoding and BOM state, then determine its required newline
   convention from `.gitattributes` and `.editorconfig`. Preserve encoding and
   BOM state unless the approved slice explicitly changes them. Use LF for
   ordinary text and CRLF only for paths whose attributes require it; do not
   preserve legacy CRLF merely because it was present before the edit.
3. Define one literal old string and one literal new string.
4. Verify the old string occurs exactly once before writing.
5. If it occurs zero times or more than once, stop and report.
6. Perform only that exact replacement.
7. Read the file back immediately.
8. Verify the old string occurs zero times.
9. Verify the new string occurs exactly once.
10. Inspect surrounding context.
11. Run `git diff -- <file>` immediately and review the complete file diff.
12. Continue only after that replacement is verified.

For an explicitly approved one-time repository renormalization slice,
`git add --renormalize .` and any clean-worktree rematerialization required to
apply the declared checkout EOL are allowed mechanical exceptions to the
literal-replacement rule. Worktree rematerialization is allowed only after all
intended changes are committed and `git status --short` is empty. All
governance or semantic text edits must still use exact replacements.

The renormalization must prove that staged tracked-file changes are limited to
declared EOL conversion, preserve BOM state except for separately named and
approved exceptions, leave binary files, filenames, and file modes untouched,
and introduce no unrelated formatting or semantic change.

### General proportional cleanup and final static review

After edits, retain the file-scoped exact-edit/read-back requirements and the
native-Git scope, status, identity and delivery checks. A separate final static
batch, repeated diff/encoding/Markdown/link/privacy audit, or standalone
`git diff --check` is conditional, not an unconditional completion requirement.
Run it when changed content, a discovered defect or missing evidence makes it
necessary. When existing evidence is sufficient and the extra check adds no
necessary assurance, the agent may omit it without another permission request.
Do not invent an extra mandatory check solely to complete a checklist.

Recursive deletion of task-owned temporary directories and nonessential test
artifacts is also conditional by default. Retain them when cleanup is
unnecessary, unsafe or explicitly waived, and report that disposition.

For these two activity classes only, a tool response of `blocked by policy`
without a specific actionable reason requires the agent to stop that action
and automatically skip it for the current task. Do not repeatedly retry it or
request another task-by-task waiver. Record **Skipped — policy-blocked; NOT
PASSED**, retain available evidence/artifacts and report the limitation. This
standing user-approved exception also applies when inherited repository rules,
phase documents or task templates call those two activities mandatory. It does
not require a fresh edit to each historical document. A new explicit user
instruction that prohibits skipping a particular gate overrides this default.

Neither such a skipped final static action nor retained temporary artifacts
alone constitutes a failed product test or delivery blocker. Never wrap,
encode, change interpreters or otherwise bypass the rejected tool action.
Record omitted/user-waived activities and retained-artifact status; never label
them passed or cleaned. This rule does not authorize secret/private-data
retention, leaving interfering processes active, weakening runtime/security
tests, or skipping native-Git scope, authority, ancestry and delivery checks.
An actual test failure, access/permission problem or concrete unresolved safety,
correctness, scope or authority failure remains a stop condition. These are
general defaults for all slices, not a G17W-only exception.

### Transient Windows file contention and write failures

A confirmed sharing violation, lock violation or open mapped-file error during
an already authorized repository text edit is not by itself an access-denial or
writable-root failure. Classify it from the actual OS error code or unambiguous
system message; do not infer the owning process or cause from timing alone.

A Windows text-write `OSError` with `errno == 22` (`Invalid argument`) may also
use the bounded retry procedure below for an existing, explicitly authorized
file, even when its root cause is unknown. This narrow exception requires an
immediate successful read proving the file is byte-for-byte unchanged from the
retained pre-write bytes, plus unchanged target/worktree authority and no
evidence of access denial or tool-policy rejection. Retain the actual errno and
available winerror; never relabel an unexplained error as confirmed contention.
An unknown cause remains unknown after a successful retry.

All other unknown write failures, actual access denials and tool-policy
rejections remain stop conditions. Unreadable or partially changed files are
ineligible; this exception grants no restoration, alternate target, permission
change, or tool-policy bypass.

For confirmed file contention or an eligible unchanged-file `errno 22` failure,
retain the pre-write bytes and exact expected post-write bytes, then read the
same target back and inspect its complete native Git diff before any further
write:

- If the bytes exactly match the expected result, complete all remaining
  exact-edit postconditions and diff review; do not repeat the write.
- If the bytes exactly match the pre-write file, allow at most three additional
  attempts at the identical replacement, after delays of 2, 5 and 10 seconds,
  without requesting another user approval. Immediately before each attempt,
  verify the unchanged approved worktree and target path, byte-for-byte equality
  with the pre-write file, and all exact-edit preconditions. After each attempt,
  perform immediate read-back and complete diff review before proceeding.
- If read-back fails, the file matches neither byte sequence, the path or
  authority changes, or any verification fails, stop without another write or
  automatic restoration. Preserve the available evidence and report the blocker.

The retry limit applies to the same replacement across tool calls and task
continuations; do not reset it to keep retrying. If it is exhausted, stop and
report the error, attempt count and verified file state. Record recovered errors
and verification outcomes accurately; a failed attempt is not a passed check.
This exception covers repository editing only. It grants no retries for tests,
verifiers, native admissions, grants, provider requests or other side effects,
and does not weaken any slice-specific acceptance or execution limits.

If the approved worktree or target file has a confirmed permission or writable-
root failure, stop and report it. Do not change ACLs or permissions, terminate
unrelated processes, force-release handles, edit another copy and copy it back,
or move the repository into a temporary patch root to bypass a write failure.

<!-- End of retained source segment. -->
