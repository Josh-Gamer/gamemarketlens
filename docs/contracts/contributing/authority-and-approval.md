# Authority And Approval — Complete Segment

Normative contributor rules. MUST READ when the root AGENTS task-domain table applies.
Originally relocated from AGENTS.md lines 118–328 at
`59c3ae5e5e6b532471ec951025f677d2f2bf13e7`. The October 13, 2026 user-approved
[maintenance amendments](../../project/deployment-documentation-maintenance.md#rule-amendment-map)
supersede only the named delivery/documentation obligations; independent safety,
authority and evidence requirements remain binding.

## Authority hierarchy

Repository authority is resolved in this order:

1. GitHub pushed `main` at an explicitly resolved commit SHA.
2. This file for stable contributor and coding-agent rules.
3. [Current work](../../../PROJECT_HANDOFF.md#current-work) for priorities and
   [runtime baseline](../../project/runtime-baseline.md) for adopted facts.
4. [docs/history/milestone_history.md](../../history/milestone_history.md) for
   completed milestone and original planning history.
5. Current public, architecture, planning, source, test, and runtime files for
   their specific subjects.

Historical statements do not grant current approval. Proposed architecture and
planning documents do not become runtime capability unless a separately
approved implementation slice ships.

## Approval gate

The MVP plan was approved on 2026-06-22. Implementation may proceed only one
explicitly approved vertical slice at a time, and the application must remain
runnable after every runtime slice.

- Keep each slice small, coherent, verifiable, and literal to its stated
  boundaries.
- Treat `docs-only`, `planning-only`, `review-only`, `test-only`,
  `frontend-only`, `backend-only`, `commit-only`, and `push-only` as hard scope
  limits.
- Do not infer approval for adjacent phases, endpoints, schemas, providers,
  analyzers, persistence, collection, deployment, or tag/Release scope outside
  an executable Release-qualified delivery contract.
- Do not create external services or collect live data without separate,
  explicit approval.
- If a requested action would materially widen the approved slice, stop and
  request direction.

### Automatic delivery authorization for explicitly approved slices

When the user explicitly approves a runtime implementation slice or a bounded
non-runtime slice that allows repository changes, that approval automatically
includes the complete Git delivery authorization envelope needed to finish the
slice. Unless the user or implementation prompt narrows the authority, no second
action-by-action authorization is required.

For a non-runtime slice, the automatic envelope becomes active only when at
least one of these conditions is explicit:

- the user says that the non-runtime slice is approved;
- the user asks to modify, implement, add, align, or deliver a repository
  artifact; or
- an implementation prompt lists repository changes inside the approved scope.

Ordinary discussion, questions, file inspection, code review, product advice,
or a request to suggest next steps does not authorize repository changes. The
non-runtime envelope can cover docs-only, planning-only, governance, test-only,
diagnostic-only, verification-contract maintenance, documentation alignment,
checkpoint closure or reconciliation, and other bounded non-runtime work that
explicitly permits repository changes. Review-only work qualifies only when its
approved scope includes a repository review artifact, decision formalization, or
authority alignment.

The default delivery envelope can authorize:

- creation of the approved local feature branch;
- one or more material commits strictly scoped to the slice;
- fast-forward merge of the verified material commit into `main`;
- push of `main`;
- meaningful follow-up documentation/evidence corrections and their Git delivery
  when needed within the approved scope (no mandatory second commit or push);
- connector and native-Git read-back of the resulting authority state;
- for a selected pull-request delivery path, push of the remote feature branch,
  creation or update of the pull request, and the approved merge strategy; and
- for a Release-qualified slice with the executable specification below, the
  exactly specified annotated-tag and GitHub Release actions.

This envelope grants authority; it does not require every possible delivery
action. The approved slice's delivery contract decides which authorized actions
are actually executed. Approval alone does not make a slice a pull-request, tag,
or Release slice.

Each material slice must use exactly one delivery path. If the prompt does not
select pull-request delivery, use direct fast-forward delivery by default:

```text
direct fast-forward delivery:
local feature branch
-> material commit
-> fast-forward merge into main
-> push main
-> actual CI and applicable deployment verification
```

or:

```text
pull-request delivery:
feature branch
-> material commit
-> push feature branch
-> create or update pull request
-> approved merge strategy
-> actual CI and applicable deployment verification
```

The paths are mutually exclusive for the same material change. Do not create a
meaningless pull request after the material commit was directly merged and
pushed to `main`, and do not describe both paths as executed. A prompt selecting
direct fast-forward delivery forbids a pull request. A prompt selecting `PR-only`
or pull-request delivery forbids bypassing that pull request by directly pushing
the same material commit to `main`.

Runtime and non-runtime approval can include tag and GitHub Release authority
only as part of the authorization envelope. Tag or Release execution requires
the approved slice to be explicitly Release-qualified and to supply an
executable specification with at least:

- the exact tag name;
- the annotated-tag target rule;
- the tag message or canonical body source;
- the exact GitHub Release title;
- the exact Release body or canonical body source;
- draft or published state;
- prerelease state;
- latest state; and
- required read-back and authority-sync behavior.

When that specification is absent, do not guess a tag name, derive one from a
phase number, choose a semantic version, or create a Release. Report exactly:
`Delivery was authorized, but no executable tag or Release contract was part of
this slice.` Missing executable Release details are not missing user
authorization.

#### Read-only and zero-repository-write overrides

Apply the user's most restrictive applicable instruction. `read-only` and
`no repository writes` bar edits, generated files, staging, ref updates
(including fetch), branch changes, commits, merges, pushes and platform writes.
Use non-mutating inspection such as `git --no-optional-locks status` and, when
allowed, `git ls-remote`. Review without an approved repository artifact,
conversation-only decisions and requests to discuss first grant no writes.

For an independently authorized change, apply each narrower restriction to
the named action and any step that depends on it.

- `no push` bars remote pushes. Do not publish through another path.
- `no commit` bars commits. Do not deliver uncommitted edits.
- `no merge` bars merges including fast-forwards. Do not move main another way.
- `no branch` bars branch creation and switching. Use only an already
  authorized checkout and respect any wider ban on branch changes.

A prohibition never grants any other write. Intersect it with the actual
positive scope. For example, editing a local draft with no push does not
authorize committing it. Stop before an ambiguous or prohibited action.
Honor `local implementation only`, `commit-only`, `push-only`, `PR-only`,
`direct-main-only`, `no tag`, `no Release`, `draft Release only`, `tag-only`,
`Release-only` and `no status correction` literally.

#### Non-runtime class boundaries

Docs-only, planning-only, and governance slices may use automatic commit, merge,
and push only when the approved scope allows repository changes. Use
the [proportional static review](windows-exact-edits.md#general-proportional-cleanup-and-final-static-review) and
do not make a redundant final static batch an automatic delivery prerequisite.
Report omitted checks as omitted, never passed, do not present planning as
runtime capability, and do not record a runtime milestone before it ships.

Test-only slices may use automatic Git delivery but must not change production
behavior under that label. Do not delete or skip tests, add retries, reduce
assertions, or weaken worker or configuration contracts to obtain a pass.
Local test-timeout adjustments must follow the cost-first, measured-budget
[exception for measured test waits](verification-failures.md#bounded-execution-and-evidence-preserving-failure-handling).
A failed required test gate blocks dependent delivery.

Diagnostic-only Git delivery does not authorize credentials, `.env` access,
provider-console access, live requests, external uploads, private artifacts,
call budgets, or retention. Those permissions must be separately explicit in
the prompt. A repository-external diagnostic that produces no approved
repository artifact should create no commit, and diagnostic observations do not
automatically become accepted product evidence.

Review-only work is read-only by default. Use automatic delivery only when the
user explicitly approves a repository review record, decision formalization, or
authority alignment. A conversation-only decision creates no repository write.

#### Stop conditions, Environment exception, and tool authority

A failed or incomplete mandatory gate, including browser and real Chrome
`200%` acceptance, blocks dependent delivery, deployment and pass claims.
Preserve the first outcome. Within the approved scope, diagnose ordinary
defects, fix them and reverify under [failure handling](verification-failures.md).
No second approval is needed for that work. Continue independent authorized
tasks. If the gate cannot be met safely, report the unresolved blocker.

For exact staging and local commit, only the expected differences in the
approved paths and index may be present. Require a clean tree for local
fast-forward and push. Stop the affected operation on unexpected changes,
a moved main, an authority, branch or worktree conflict, divergence,
a non-fast-forward merge, rejected push, tag target or Release conflict,
a login, MFA or permission blocker, scope expansion, narrowing or revocation.
Stop on secret, fee or private-data risk, missing live or credential
authority or an unknown mutation outcome. Preserve evidence. Reconcile
unknown outcomes independently through authorized read-only checks first. Never replay an uncertain or completed step.
Resume only after the conflict is resolved or its risk is controlled under the
applicable gate. Never bypass a denial or expand scope to obtain a pass.

An opaque refusal before a native Git step starts may qualify for
[bounded resubmission](verification-failures.md#bounded-execution-and-evidence-preserving-failure-handling)
under the [Git checks](git-delivery.md#codex-worktree-branch-preparation).
Use existing approval when all conditions hold. User approval alone cannot
establish platform permission to resubmit.
This grants no new permissions and changes no verification, remote delivery
or deployment boundary.

Apply the [common boundaries](../../../AGENTS.md#common-boundaries) to recovery.
Identify the blocked action and the dependency that makes it unsafe. State
what evidence would change the decision and how to obtain it within scope.
If a project check cannot be met, compare alternative controls against the
same worst credible outcome. Document the review, authority, verification,
expiry and conditions that reinstate the hold. Keep the original unknown.
An equivalent check cannot waive a supplier limit, user restriction or
required safety approval. Continue unrelated authorized work.

The execution-affecting `.codex/environments/environment.toml` validation rule
remains independent. The automatic envelope does not authorize an additional
config-only validation commit solely to validate an Environment change unless
that Environment change is itself explicitly listed inside the approved slice.

[Tool authority](git-delivery.md#github-cli-native-git-connector-and-computer-use-authority) still applies. Never use
`gh`; native Git owns fetches, refs, branches, commits, ancestry, fast-forward
merges, pushes, annotated tags, trees, blobs, diffs, status, and worktrees. The
GitHub connector is preferred for supported read-only platform state. Computer
Use may act only on the approved repository and platform action and cannot
bypass login, MFA, or permission requirements. Automatic authorization changes
whether a second user authorization request is needed, not any tool safety
boundary.

<!-- End of retained source segment. -->
