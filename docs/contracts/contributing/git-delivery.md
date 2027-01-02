# Git Delivery — Complete Segment

Normative contributor rules. MUST READ when the root AGENTS task-domain table applies.
Originally relocated from AGENTS.md lines 1755–1938 at
`59c3ae5e5e6b532471ec951025f677d2f2bf13e7`. The October 13, 2026 user-approved
[maintenance amendments](../../project/deployment-documentation-maintenance.md#rule-amendment-map)
supersede only the named delivery/documentation obligations; independent safety,
authority and evidence requirements remain binding.

## Change and Git discipline

### GitHub CLI, native Git, connector, and Computer Use authority

Coding agents MUST NOT run any `gh` CLI command. The prohibition includes
authentication, API reads, repository operations, pull request operations,
Release operations, and Actions operations. The Codex sandbox must not depend on
a user's local `gh` credential; repository workflows must remain executable
through native Git and an approved connector, and a user must not be asked to
refresh sandbox `gh` authentication for a coding-agent task.

Native Git is the repository authority for fetches; branches and refs; commits;
ancestry; trees and blobs; diffs; status; worktrees; merges; pushes; annotated
tag creation and push; and tag-object and peeled-target verification. Git writes
must stay inside the automatic delivery envelope for an explicitly approved
slice that permits repository changes or the separately explicit Git scope of a
task. Read-only and zero-repository-write instructions override both. This tool
division grants no product scope, safety exception, or permission to ignore a
narrower prompt.

Use the available GitHub connector first for pushed-`main` read-back, commit
metadata, comparisons, repository files, and any other read-only GitHub platform
state the connector actually supports. If a needed interface is unavailable,
report that limitation accurately; do not fall back to `gh`.

Connector evidence never satisfies or substitutes for a mandatory native-Git
remote gate. A connector success proves only that connector's supported platform
read path; it does not prove that the native command runner fetched, resolved,
pushed, or re-read the configured remote. When the delivery or acceptance
contract requires native `fetch`, direct remote-ref resolution, push, tag, or
post-action reconciliation, execute and preserve that native proof separately.
If the required native action is blocked, the native gate remains incomplete
even when the connector shows the expected commit or file. Do not claim native
delivery complete from connector-only evidence.

Computer Use may operate GitHub only when the platform action is part of an
approved delivery contract or is separately explicit in the task scope.
Typical eligible actions are reading live Release state when the connector has
no Release interface, creating or editing a draft or published GitHub Release,
and publishing a Release. Annotated tags remain native-Git actions and require
the [executable specification](authority-and-approval.md#automatic-delivery-authorization-for-explicitly-approved-slices).
Computer Use cannot bypass GitHub login,
MFA, or repository permissions; stop and ask the user to handle an unmet login,
MFA, or permission requirement. Preserve the user's unrelated browser windows
and tabs, operate only the approved repository and platform action, and do not
inspect or manipulate unrelated private browser state.

Release read-back, create, draft, edit, and publish are distinct operations that
must be covered by the executable Release contract. Automatic delivery
authorization covers them only for a Release-qualified slice with that
specification; permission to use Computer Use does not itself make a slice
Release-qualified. Pull requests, tags, and Releases remain subject to the
approval gate and any narrower prompt. A task outside the automatic envelope
without explicit GitHub platform-write authorization has no platform-write
authority.

If Release metadata cannot be re-read through the connector and the current task
does not modify or depend on that Release, the missing interface is not a Git
workflow blocker. Distinguish Git tag authority reverified in the current task
from previously recorded Release authority. Do not claim that unobserved Release
metadata was reverified, and do not claim that the Release changed.

### Codex worktree branch preparation

A newly created Codex worktree may legitimately begin with a detached `HEAD`
at the exact verified GitHub pushed `main` commit. This expected detached
baseline is not a stop condition only when all of the following are true:

- the working tree is clean;
- `HEAD` equals the exact verified GitHub pushed `main` SHA;
- after fetch, local `origin/main` equals that same verified SHA;
- the one explicitly approved feature branch does not exist locally;
- the approved branch does not exist on the remote;
- the approved branch is not checked out in any other worktree; and
- the worktree is writable.

When all conditions are satisfied, create the approved branch directly from
the verified baseline:

```powershell
git switch -c <approved-branch-name> <verified-baseline-sha>
```

Do not switch to `main` first.

Stop and report an unexpected detached state if any condition above is not
satisfied, including a dirty working tree, a `HEAD` / `origin/main` / GitHub
baseline mismatch, a moved baseline, a local or remote branch-name conflict,
the branch being checked out in another worktree, branch-creation failure, an
unwritable worktree, or a detached state that cannot be explained by the
approved new-worktree workflow.

- Preserve user-authored work in a dirty tree. Inspect status before editing and
  stop on unrelated changes that overlap the task.
- An explicitly approved slice that permits repository changes carries the
  [delivery envelope](authority-and-approval.md#automatic-delivery-authorization-for-explicitly-approved-slices)
  subject to [narrower limits](authority-and-approval.md#read-only-and-zero-repository-write-overrides).
  For non-runtime work, an explicit request
  to modify, implement, add, align, or deliver a repository artifact satisfies
  the activation rule. Discussion, inspection, and read-only scopes do not.
- Use fast-forward merges only for direct delivery. Do not create unapproved
  merge commits or force push.
- Do not create, move, delete, recreate, or push a tag unless the approved slice
  is Release-qualified and supplies the exact executable specification, or the
  task separately authorizes that exact tag action.
- Follow the [stop conditions](authority-and-approval.md#stop-conditions-environment-exception-and-tool-authority).
  Allow only the reviewed scope to differ during exact staging and local
  commit. Require clean worktrees for fast-forward and push. Halt Git
  delivery on unexpected changes, unexpected detached state, divergence,
  moved main, rejected push or non-fast-forward merge. Failed or incomplete
  checks block dependent delivery. Preserve the failure, correct authorized
  defects and reverify. After a failed CI run, an in-scope corrective commit
  may follow local verification and fresh Git checks. Verify its own CI.
- Status documents record only facts that already happened. Never claim merge,
  push, tag, or status-correction state before the action succeeds.
- Never invent a commit SHA or preclaim CI, deployment or acceptance. Resolve
  the final pushed state directly; do not create a self-referential status loop.
- Use a few logical commits. There is no fixed commit count or mandatory second
  status-correction commit/push. Meaningful later facts or evidence may justify
  an in-scope follow-up, subject to the same verification and native Git gates.

For [bounded resubmission](verification-failures.md#bounded-execution-and-evidence-preserving-failure-handling),
plan separate, verifiable steps by their effects before delivery. Record each
baseline and result. Resume at the first confirmed incomplete step. Before
each permitted resubmission, independently confirm the
same repository, worktree, authority, delivery path and applicable gates by
authorized read-only checks. Also verify the following for that step.

- **Read-only inspection.** Confirm the same target and inputs. The command
  must leave files, index and refs unchanged. This excludes fetch.
- **Exact staging.** Confirm the same branch, HEAD, index, approved literal
  paths, modes and worktree bytes. Verify the resulting staged diff exactly
  matches the approved change and preserves unrelated entries.
- **Local commit.** Confirm the same branch tip, reviewed index tree, working
  state and commit message. Keep all hooks, signing and checks. Verify the
  resulting commit's parent, tree and branch tip.
- **Local fast-forward.** Confirm the clean target worktree, unchanged target
  and source tips, current pushed main and fast-forward ancestry. Require
  `--ff-only`. Verify the resulting target equals the reviewed commit.
- **Remote branch push.** Confirm the same configured remote, single destination
  branch, refspec, verified source commit and allowed ancestry. Independently
  re-read the native remote ref and require its original value or original
  absence. If already delivered, reconcile without pushing again. Retain
  native remote verification and all required CI and deployment checks.

Mixed operations, fetches, forced updates, deletions, permission changes,
tags and Releases fall outside this exception. A Git rejection, including
a rejected push, still stops delivery. Keep the existing
[transport rules](git-network-recovery.md) separate.

Direct delivery without a tag normally follows this sequence.

```text
local feature branch -> verified material commit -> fast-forward main -> push
-> actual CI and applicable deployment read-back
```

A selected pull-request path uses its approved remote branch and merge strategy;
do not also directly deliver the same material commit or create a PR afterward.
A scope-limited tag or Release still requires the
[approved specification](authority-and-approval.md#automatic-delivery-authorization-for-explicitly-approved-slices).

[Documentation maintenance](documentation-review.md) owns current snapshots,
evidence placement and milestone criteria. Ordinary edits need neither a new
ledger row nor a standalone acceptance document. No routine Project Sources
re-upload is implied.

### Release follow-through and partial completion

A complete Release follow-through is executable only when the selected delivery
contract is Release-qualified and supplies the exact tag and Release details. It
uses this sequence:

```text
release preparation implementation
-> implementation commit
-> selected direct or pull-request material delivery
-> resolve exact release target
-> create annotated tag
-> create or update the specified GitHub Release
-> read back and verify tag and Release metadata
-> compact post-release authority sync
-> authority-sync commit
-> push main when that sync is part of the selected path
-> final verification
```

For an explicitly approved runtime or non-runtime slice that permits repository
changes, the automatic delivery envelope authorizes this sequence without
action-by-action reauthorization once the Release-qualified executable
specification exists. Read-only and zero-repository-write instructions still
override the envelope. The sequence defines completion but does not make an
underspecified slice Release-qualified; when required details are absent, make
no tag or Release write and use the exact
[missing-contract sentence](authority-and-approval.md#automatic-delivery-authorization-for-explicitly-approved-slices).
If the user limits authority to `tag-only`, `Release-only`, `create-only`,
`draft Release only`, `no-docs-follow-through`, or another narrower scope, honor
that scope literally. Complete Release follow-through includes the compact post-
release authority sync.

After a tag and GitHub Release are created, repository authority documentation
must be synchronized with the verified live state. If current docs still say the
Release does not exist, report exactly: `Release creation succeeded, but
repository authority documentation is not yet synchronized.` Do not report the
complete workflow as finished until the authorized sync succeeds.

Release documentation must distinguish the material implementation commit, the
annotated tag / Release peeled target, the post-release authority-sync commit,
and current pushed `main`. Never move, delete, or recreate a tag merely to point
it at later documentation commits.

If tag or Release creation succeeds but a later documentation edit, commit, or
push fails, preserve the successful tag and Release unchanged, report partial
completion, and resume from the reconciled live GitHub Release state within the
original unrevoked delivery contract. Do not keep claiming that the Release does
not exist, and do not repeat successful tag or Release writes as a recovery step.

<!-- End of retained source segment. -->
