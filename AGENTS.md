# Contributor and Coding-Agent Contract

## Start here: current operating rules

1. Resolve the actual pushed main SHA and the assigned worktree before editing.
   Follow [authority](#authority-hierarchy) and [Git/worktree discipline](#change-and-git-discipline).
2. Use Chrome integration first for Chrome tabs, extensions and downloads.
   Read [browser selection and profile boundaries](#browser-surfaces-for-windows-interactions)
   before choosing an automation surface, including after a failed attempt.
3. Execute only the approved slice. Follow [approval and automatic delivery](#approval-gate);
   failed required tests or native gates still block delivery.
4. Use the [Windows exact-edit protocol](#mandatory-windows-exact-edit-protocol).
   Keep production, test, documentation and status-commit scope explicit.
5. Follow [verification and failure handling](#mandatory-windows-verification-execution-policy):
   use worktree-owned tools, process preflight and serial heavy suites. On this
   resource-constrained machine, reduce test cost first; if measured interactions
   still exceed the budget, increase only the affected test's timeout under the
   [cost-first exception](#bounded-execution-and-evidence-preserving-failure-handling).
   No further approval is needed for that bounded adjustment. Preserve failures
   and assertions; apply the local-wait-budget rerun exception only when all its
   evidence and unchanged-scope conditions hold.
6. Follow [privacy and secrets](#evidence-privacy-and-secrets) and
   [documentation review](#documentation-review-policy) throughout the work.
7. [Select frontend tests by scope](#frontend-report-and-legacy-test-selection):
   report-only changes use reports; legacy changes use legacy plus compatibility;
   shared/configuration changes and complete version acceptance use the full suite.

The complete active rules are below. Detailed phase narratives and capability
checkpoints are preserved in [PROJECT_PHASE_CONTEXT.md](PROJECT_PHASE_CONTEXT.md).
Read the affected sections and linked phase authorities when a task touches their
scope, source, security, custody or acceptance contracts. Moving those records
does not waive their constraints or grant successor implementation authority.

Current product authority remains [G17AK](docs/phase_6g_g17ak_v1_report_only_cutover.md)
(report-only default, filesystem 16/16; explicit legacy 30/30),
[G17AH](docs/phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
(release-critical scope and sole 34-row/DA authority), G15/G16A
(operating model and data/recovery), and the subsequently approved G18A-F BFF/React
contracts. The bounded [G18F.1 correction](docs/phase_6g_g18f_1_foreground_continuity.md)
separates ordinary session checks from hard invalidation; required acceptance
and delivery status are recorded there. Its supplied G18F review is bounded,
not a whole-repository or unconditional Pass. The bounded
[G18F.2 correction](docs/phase_6g_g18f_2_handoff_settlement.md) separates consumed
pairing admission from submitted-request settlement and moves session-gate
hiding into its CSS Module; its own required gates and delivery remain separate.
The bounded [G18G configured entry](docs/phase_6g_g18g_configured_bff_entry.md)
adds a separate protected BFF factory, finite configuration and owned resource
composition over the existing services. Default/disabled remains zero BFF routes;
complete enabled configuration retains exactly 25. Its backend and exclusive-PG
acceptance does not close actual hosted/provider or production readiness.
The bounded [G18H Web entry](docs/phase_6g_g18h_protected_web_delivery.md)
binds a protected build to finite public static delivery on that same BFF app.
Its build/offline/PG/native evidence and delivery gates are recorded separately.
The current launch scope is [G18I — Portfolio-First Scope Rebaseline and Minimal
Free-Tier Deployment Preparation](docs/phase_6g_g18i_portfolio_free_deploy.md): a
noncommercial personal portfolio demo for the author and a few controlled reviewers.
G18I supersedes commercial Model H prerequisites for this demo; it does not mark
them passed. G17AK workflow scope and adopted security/data contracts remain.
The compact G18I mapping governs which A-I/34-row/DA obligations apply now;
public registration/mail operations, full lifecycle/operator automation, advanced
recovery/HA, new sources and commercial Release gates await separate approval.
Historical failures, unrun gates, existing data duties and retention are unchanged.
Render Free + Neon Free preparation is not cloud deployment authority.

### Browser surfaces for Windows interactions

- Use the built-in browser for ordinary browser verification.
- When a task depends on Chrome-owned state or Chrome-specific behavior—such as
  the user's current Chrome tabs, an existing signed-in Chrome session, an
  extension, Chrome download UI, or a Chrome-only reproduction—prefer the
  `chrome:control-chrome` dedicated skill as the primary control surface when it
  is available. Similar recovery and retry work should return to that dedicated
  surface instead of silently switching to a generic browser controller.
- Use the current connected Chrome profile for approved task-owned tabs by
  default. A new profile is required only when the user or an applicable explicit
  isolation contract requires it; profile creation is not a routine prerequisite.
- This Chrome preference grants no permission to read or reuse cookies, browser
  history, `localStorage`, or unrelated profile state. Honor the task's exact
  isolation contract; when it requires fresh state, use a fresh agent-owned tab
  and task-owned origin and preserve unrelated user tabs and windows.
- Use the connected Chrome integration as the default for agent-run real local-
  file upload and other Chrome-specific interaction.
- `filechooser.setFiles(...)` requires narrow authorization for the exact
  fixtures used; keep authorized file transfers localhost-only.
- A Chrome-extension upload proves a real browser upload, but it does not prove
  interaction with the native Windows file-picker dialog.
- Use user-assisted native Windows picker interaction only when acceptance
  criteria explicitly require the native dialog itself and user participation is
  authorized. Use fully automated native picker interaction only when the same
  acceptance requirement applies and safe automation is available.
- Inability to automate the native picker does not invalidate an otherwise
  successful Chrome-integration upload smoke. Report native picker status
  separately and accurately.
- Report actual download verification according to what was checked; do not
  imply native Save As dialog coverage unless that dialog was exercised.
- When acceptance requires proof that a browser download reached the filesystem,
  resolve the effective Windows Downloads Known Folder first. Use the Windows
  Known Folder contract for `FOLDERID_Downloads`
  (`{374DE290-123F-4565-9164-39C4925E467B}`), or an equivalent Windows Shell
  mapping when the direct API is unavailable; expand the resolved value and
  validate the resulting absolute directory. Never assume that the effective
  directory is `%USERPROFILE%\Downloads`, because the user may have redirected
  it. An explicitly exercised Save As destination is the only task-scoped
  replacement for that known-folder lookup.
- Snapshot the resolved destination before the action, correlate only newly
  created files with the expected filename and any browser collision suffix,
  and verify the required byte count and SHA-256 or exact expected bytes. Chrome
  download history, a visible download bubble, an automation download event, or
  a click alone is corroborating evidence, not a substitute for disk read-back
  when filesystem completion is mandatory. If the effective destination cannot
  be resolved or read, report the download gate as incomplete rather than
  checking a guessed directory.
- Preserve existing user browser windows, tabs, profiles, and session state.
  Close separate test windows and safely stop task-owned temporary processes
  after the smoke. Nonessential artifact-directory cleanup follows the general
  proportional cleanup rule; retained artifacts must be reported.

## Authority hierarchy

Repository authority is resolved in this order:

1. GitHub pushed `main` at an explicitly resolved commit SHA.
2. This file for stable contributor and coding-agent rules.
3. [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) for current operational state.
4. [docs/history/milestone_history.md](docs/history/milestone_history.md) for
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
- the normal compact post-push status correction;
- creation of the status-correction commit and a second push of `main`;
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
-> compact status correction
-> second push
```

or:

```text
pull-request delivery:
feature branch
-> material commit
-> push feature branch
-> create or update pull request
-> approved merge strategy
-> compact status correction when applicable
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

A narrower prompt always wins. Treat any of the following as prohibiting all
repository writes for the task unless the user later explicitly replaces that
instruction: `read-only`, `no repository writes`, `no branch`,
`no commit`, `no merge`, `no push`, review-only without a
repository artifact, a conversation-only product-direction review, a checkpoint
that requests only a decision or
recommendation, or a request to discuss first and approve implementation later.
Do not create a document, branch, commit, merge, or push merely because a
read-only review is non-runtime.

```text
explicitly approved docs-only implementation
-> automatic Git delivery

read-only product review
-> zero repository writes
```

Other explicit narrowing such as `local implementation only`, `PR-only`,
`direct-main-only`, `no tag`, `no Release`, `draft Release only`, `tag-only`,
`Release-only`, or `no status correction` also wins and must be honored
literally.

#### Non-runtime class boundaries

Docs-only, planning-only, and governance slices may use automatic commit, merge,
and push only when the approved scope allows repository changes. Use
proportional Markdown review under the general final-static-review rule below;
do not make a redundant final static batch an automatic delivery prerequisite.
Report omitted checks as omitted, never passed, do not present planning as
runtime capability, and do not record a runtime milestone before it ships.

Test-only slices may use automatic Git delivery but must not change production
behavior under that label. Do not delete or skip tests, add retries, reduce
assertions, or weaken worker or configuration contracts to obtain a pass.
Local test-timeout adjustments must follow the cost-first, measured-budget
exception under Bounded execution and evidence-preserving failure handling below.
A failed required test gate remains a stop condition.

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

Automatic delivery authorization never removes stop conditions. Stop on moved
GitHub `main`; authority mismatch; a dirty tree or unrelated user changes;
branch or worktree conflict; failed required verification; an incomplete
mandatory browser gate; an incomplete mandatory real-Chrome `200%` gate;
non-fast-forward merge; rejected push; remote divergence; an existing tag whose
target conflicts; conflicting Release metadata; login, MFA, or permission
blockers; scope expansion; secret or private-data risk; missing explicit
credential or live-provider scope; or user narrowing or revocation. Do not use
delivery authority to bypass failed tests, authority reconciliation, approved
scope, or a safety boundary.

The execution-affecting `.codex/environments/environment.toml` validation rule
remains independent. The automatic envelope does not authorize an additional
config-only validation commit solely to validate an Environment change unless
that Environment change is itself explicitly listed inside the approved slice.

The tool and safety boundaries below remain unchanged. Coding agents never use
`gh`; native Git owns fetches, refs, branches, commits, ancestry, fast-forward
merges, pushes, annotated tags, trees, blobs, diffs, status, and worktrees. The
GitHub connector is preferred for supported read-only platform state. Computer
Use may act only on the approved repository and platform action and cannot
bypass login, MFA, or permission requirements. Automatic authorization changes
whether a second user authorization request is needed, not any tool safety
boundary.

#### Command-runner network proxy diagnosis and native-Git recovery

The Codex interactive terminal and Codex agent command execution are distinct
authority surfaces and may have different Process environments. When that
difference is observed, the absence of a proxy in the interactive terminal does
not prove that the agent child process has no proxy. Diagnose the actual
command-runner Process environment that executed the failing command. A working
browser, interactive terminal, or Windows system proxy also does not prove that
the native Git command runner has a working network path. Do not generalize an
observed difference into a claim that every Codex environment injects a proxy.

When a native Git remote command fails, perform the following read-only checks
before attributing the failure or attempting recovery:

1. Verify the configured remote URL and classify its actual scheme as HTTPS,
   SSH (including scp-like `git@host:path` and `ssh://` forms), `git://`, or a
   file/local remote before judging proxy or SSH-environment relevance.
2. Inspect only the allowlisted uppercase and lowercase HTTP, HTTPS, ALL, and NO
   proxy variables in the command-runner Process environment. When present, also
   inspect `GIT_HTTP_PROXY`, `GIT_HTTPS_PROXY`, `GIT_ALL_PROXY`,
   `GIT_PROXY_COMMAND`, `GIT_SSH`, `GIT_SSH_COMMAND`, and `GIT_SSH_VARIANT` as
   transport-affecting or potentially transport-affecting Process signals.
3. Inspect the same relevant names in the Windows Process, User, and Machine
   environment scopes.
4. Inspect Git configuration and its origin at system, global, and local scope
   for `http.proxy`, URL-scoped `http.<url>.proxy`, `remote.<name>.proxy`, and
   `core.gitProxy` without exposing credentials. Treat exit code 1 from a
   no-match query as `no matching configuration entries`, not as a Git failure.
5. Preserve and inspect the exact Git error path and any reported effective
   proxy, SSH, or transport endpoint.
6. Treat DNS resolution as a separate signal rather than a default root cause.
7. Check whether the error explicitly reports using a loopback or other proxy
   endpoint.

The presence of an environment variable is a clue, not proof that Git consumed
it for the failing command. The effective failing transport path is authority.
Attribute a failure only by combining the configured remote URL and scheme, the
allowlisted Process environment, Git configuration plus origin, the exact error,
any reported effective endpoint, and independent DNS evidence. For example,
`GIT_SSH_COMMAND` being set does not explain an HTTPS fetch without effective-path
evidence, and `HTTPS_PROXY` being set does not prove that an SSH remote used it.

Apply protocol-specific relevance before diagnosing or recovering:

- For an HTTPS remote, prioritize the uppercase and lowercase HTTP, HTTPS, ALL,
  and NO proxy variables, any observed Git-specific HTTP/HTTPS proxy signals,
  `http.proxy`, matching `http.<url>.proxy`, `remote.<name>.proxy`, and the exact
  error's reported endpoint. SSH variables are not automatically an HTTPS root
  cause.
- For an SSH remote, prioritize `GIT_SSH`, `GIT_SSH_COMMAND`,
  `GIT_SSH_VARIANT`, safe and necessary SSH configuration evidence, and the exact
  SSH/Git error. Generic HTTP proxy presence is not automatically relevant, and
  an HTTP proxy workaround must not be presented as an SSH repair.
- For a `git://` remote, prioritize `GIT_PROXY_COMMAND`, `core.gitProxy`, the
  exact remote scheme, and the exact error. Do not apply HTTPS proxy rules to
  this transport.
- For a file or local remote, do not attribute a failure to a network proxy
  merely because proxy variables exist in the Process environment.

Environment inspection must be allowlisted and credential-safe. Do not dump the
complete command environment with an unfiltered command such as
`Get-ChildItem Env:`. Report a proxy URL at most as `scheme://host:port`, removing
userinfo, username, password, query, and fragment. Report sensitive transport
variables as set or unset and, when safe, only an executable basename or redacted
argument classes. Do not echo a complete `GIT_SSH_COMMAND`, private-key filename
or path, username-specific path, private local executable path, credential,
token, bearer material, proxy password, or full private command.

If the Git error explicitly says it connected through a loopback or other proxy
endpoint, do not describe DNS as the direct cause without additional evidence.
A real remote address returned by DNS does not prove that the proxy path is
usable. Likewise, GitHub connector access does not prove that the native Git
command runner can reach GitHub, and connector-only evidence cannot replace a
native Git delivery requirement.

One Git remote failure does not authorize mutation of Windows User or Machine
proxy state, the Windows system proxy, Process-wide environment inherited by
unrelated commands, Git system/global/local proxy configuration, repository
configuration, Clash or Mihomo configuration, TUN, PAC, DNS, `NO_PROXY`,
`.codex/environments/environment.toml`, package scripts, or project runtime
configuration. A temporary diagnosis is not a reason to persist a repair. Never
record a machine-specific proxy endpoint, username, worktree path, or local port
as repository authority.

`GIT_SSH`, `GIT_SSH_COMMAND`, and `GIT_SSH_VARIANT` may affect SSH Git transport,
but their presence authorizes no mutation. Do not automatically unset or
overwrite them, select or read a private key, print a private key or private SSH
command, modify SSH configuration or `known_hosts`, bypass authentication or MFA,
or switch between HTTPS and SSH to evade a network restriction. If the current
environment prohibits SSH transport, stop rather than using a localhost tunnel
or changing sandbox policy. Likewise, evaluate `GIT_PROXY_COMMAND` and
`core.gitProxy` only in the relevant transport context; do not automatically
clear or execute an unknown proxy command, and do not print a command that may
contain a private path or secret. Record configuration origin read-only.

Use this recovery order:

1. First use a supported, network-authorized execution path explicitly provided
   by the current Codex or Environment configuration.
2. For an already approved native Git remote read or delivery action over HTTPS,
   the stable command-scoped recovery authority below may be used after an
   ordinary transport failure. It does not require a second task-specific user
   confirmation.
3. If no supported and authorized path exists, or command-scoped recovery fails,
   stop before merge or push. Report the exact required Git action and blocker,
   preserve all authority checks, do not substitute connector-only evidence,
   and do not claim delivery complete.

Stable recovery authority activates only when all of the following are true:

- the current slice already authorizes the exact native Git remote read or
  delivery action;
- the configured remote uses HTTPS and an ordinary attempt failed for a network
  or transport reason, not authentication, MFA, permission, ref, ancestry,
  non-fast-forward, or repository-integrity reasons;
- the allowlisted diagnosis above found no repository defect or corresponding
  persistent Windows or Git configuration defect that must instead be stopped
  and reported;
- the current platform does not prohibit outbound network access; and
- recovery remains limited to the already approved Git action.

For each affected task, rediscover candidates through one read-only
`Get-NetTCPConnection -State Listen` query. Restrict the result to loopback
listeners and inspect only address, port, owning process ID, and process basename.
Do not inspect process command lines, proxy configuration, credentials, or
unrelated listeners, and do not perform active port scanning. Only a clearly
recognizable user-controlled local proxy-core process may be a candidate. If no
such candidate exists, multiple candidates remain ambiguous, a candidate is not
loopback-only, or credentials would be required, stop.

Evaluate a deterministic, bounded candidate order and validate candidates one at
a time with the exact current remote and expected ref:
`git -c http.proxy=<sanitized-loopback-endpoint> ls-remote <configured-https-remote> <expected-ref>`.
The first successful exact read is the only endpoint authorized for that task;
stop after it succeeds. An endpoint that is merely present or that worked in an
earlier task has no authority. If every bounded candidate fails, stop. Never
record an endpoint, port, process ID, process basename, or availability result as
stable repository authority; the stable authority is this rediscovery and
validation procedure.

Apply the validated endpoint only through `git -c http.proxy=...` on the exact
required native Git `fetch`, `ls-remote` or equivalent direct read, `push`, and
post-action reconciliation commands for the current repository and slice. Never
apply it to npm, pip, a provider or live source, a browser, `curl`, another
repository, or any unrelated network command.

Do not guess a recovery endpoint, select one through port scanning, persist it in
the repository, expose proxy credentials in command output, or set a blanket
shell-wide proxy. A command-scoped Git recovery path must not be reused for a
provider or live-source request.

An HTTPS Git proxy recovery must be applied only to the exact authorized Git
remote command. Do not mutate the Process environment, set a shell-wide variable,
persist Git configuration, apply the path to npm, pip, a browser, or a provider,
or reuse it as a general network tunnel. Do not modify Windows Process, User, or
Machine environment; Windows or Git proxy configuration; repository settings;
Clash or Mihomo configuration; DNS, TUN, PAC, or `NO_PROXY`; the Codex
Environment; or the remote transport scheme. Do not apply an HTTPS proxy override
to an SSH or `git://` remote; use a supported network-authorized path or stop and
report the blocker.

After any successful command-scoped recovery, repeat the applicable delivery
authority checks: native fresh fetch, `FETCH_HEAD`, local `main`, fetched
`origin/main`, direct remote `main`, GitHub connector read-back,
commit/tree/parent, ahead/behind, push result, and post-push fresh read-back. Stop
if the recovered refs disagree. A previously failed remote command is neither a
passed gate nor authority evidence; it may be reported only as an excluded
environment incident.

Report evidenced conditions precisely and distinguish a repository defect, DNS
defect, Git configuration defect, persistent OS proxy defect, command-runner
Process proxy injection, transient remote or network failure, user-controlled
local proxy availability, and successful command-scoped recovery. When a
delivery used command-scoped recovery, its final report must state the
Process-scoped condition, that persistent scopes remained unchanged, the class
of Git command affected, and that recovery was command-scoped only. It must also
state that no repository, Windows, Git, Clash, DNS, or Environment persistence
occurred; native/direct/GitHub read-back was repeated; invalid failed attempts
were excluded; and no provider or live-source permission was implied. Avoid
unnecessary machine usernames, private paths, or endpoint details.

When an incident occurs, the report must distinguish the remote scheme, generic
Process proxy state, Git-specific transport-environment state, Git proxy
configuration state and origin, relevant SSH override state, DNS state, exact
failure class, evidenced effective endpoint or path, persistent scopes, recovery
class, and post-recovery authority status. Do not repeat a long transport
diagnosis for an ordinary successful slice. Never generalize one command's
environment, one browser or connector success, one DNS result, one prior Git
success, or one local endpoint into a permanent fact about Git, Codex, or Windows.

Command-scoped Git recovery authorizes only the transport path for already
approved Git delivery. It does not authorize provider or live-source access,
`.env` or credential access, dashboards, private artifacts, bypass of login,
MFA, repository permissions, platform security controls, or sandbox-policy
changes. If the current environment explicitly prohibits outbound network, do
not evade that prohibition through a localhost tunnel.

### Milestone numbering convention

- Name every material approved slice with its phase number and descriptive name.
- Use the next integer C-number for a new primary user-facing capability, such
  as C12, C13, or C14.
- Use a letter suffix for tightly related backend, frontend, or continuity
  deliveries in one capability family, such as C10A/C10B or C11A/C11B/C11C.
- Use `.1` only for hardening, contract correction, or regression closure that
  adds no new primary user story.
- A number does not grant approval; only an explicitly authorized slice may be
  implemented.
- Historical aliases may be normalized in documentation but must not rewrite
  Git history, commit messages, tags, or GitHub Releases.
- Always pair the number with its descriptive name rather than using a bare
  number as the milestone name.
- Do not describe an unapproved future number as an implemented capability.

### Phase-authority filename portability

Starting after G17A.1, every newly created phase-authority Markdown file under
`docs/` must use an ASCII repository-relative path of at most 120 characters
and an ASCII final filename component of at most 100 characters. Keep the full
descriptive English title in the Markdown H1; use a compact phase-and-subject
slug for the ASCII filename. A longer new path requires a separately approved
portability review.

This rule is prospective only. It does not claim that every historical path
already satisfies these limits, does not automatically authorize renaming any
historical authority, and is not a universal operating-system guarantee.

### Productization operating principles

When web review has already approved source/public evidence, scope and
parameters, Codex implements the approved slice, performs necessary local checks,
delivers through its authorized Git path, and confirms execution-only local/cloud
facts. Briefly identify actual owners, the material manifest and verification
owners, then execute. Do not insert another read-only proposal and approval loop.
Ask for author help only for concrete scope, permission, environment, budget,
external-change or required private-input/browser blockers. Existing approvals
continue to authorize their exact actions; normal implementation records this
division without a separate maintenance phase.

The project may continue toward a usable product through small, approved,
verifiable runtime slices. Approval gates prevent scope creep; they are not a
default preference for docs-only work.

Recommendations should include at least one plausible runtime candidate unless
the user explicitly asks for docs-only discussion. Reserve docs-only slices for
blocking uncertainty such as compliance, public schema/export semantics,
retention/privacy, or unclear architecture ownership.

Risk framing:

- Low risk: UI/CLI usability, import experience, local persistence UX, and
  template/error/report review improvements.
- Medium risk: load/relink/rerun, generated snapshot retention, and assisted
  manual workbench helpers.
- High risk: source connectors, URL fetching, crawlers, backend/API expansion,
  source freshness, API keys, schema/report/provider/analyzer changes, auth,
  deployment, and production infrastructure.

High-risk work may be discussed for user judgment but must not be hidden inside
a smaller slice. Real product usability is preferred over portfolio polish
unless the user explicitly selects reviewer/interview polish.

### Capability-status vocabulary

Use these four status categories in stable governance and current roadmap
language:

The detailed phase and capability context is preserved in
[PROJECT_PHASE_CONTEXT.md](PROJECT_PHASE_CONTEXT.md#detailed-capability-status-context).
Apply the current authority hierarchy and task scope when using those checkpoints.

- **Current stable boundary** means an implemented default or contract that
  requires an explicit contract slice to change. Its detailed checkpoint
  examples and applicable constraints are retained in
  [PROJECT_PHASE_CONTEXT.md](PROJECT_PHASE_CONTEXT.md#detailed-current-stable-boundary-checkpoint).

- **Deferred but eligible** means unimplemented today but eligible for a future
  bounded implementation when it addresses a concrete user problem, completes
  necessary planning, and receives explicit approval. Examples include broader,
  persistent, or cross-workspace sorting/search, candidate persistence, project
  editing, durable general run history, general generated or full report
  snapshots, decision logs, report comparison, replay, PDF, and visualization.
- **Deep-water / planning-required** means not prohibited, but too risky to
  implement without dedicated planning and explicit approval. Examples include
  source connectors, live search, crawling/scraping, automatic evidence
  extraction, production API, auth/deployment, multi-user behavior, provider or
  analyzer expansion, accepted-evidence expansion, and schema migration.
- **Rejected or permanent constraint** is reserved for a user decision not to
  build a capability or for a capability that clearly conflicts with the
  product's fundamental position. Do not infer this status from omission or a
  current scope boundary.

`Current non-goals` means outside the current baseline or current approved
slice. Unless an item is explicitly marked rejected or a permanent constraint,
it remains eligible after a concrete user problem, required planning, and
separate approval.

## Stable scope boundaries

The detailed runtime and legacy scope contracts are preserved in
[PROJECT_PHASE_CONTEXT.md](PROJECT_PHASE_CONTEXT.md#stable-scope-boundaries).
Consult the affected contracts before changing a source, provider, report,
persistence, import, browser handoff or legacy surface. Their constraints remain
binding within the current phase hierarchy; historical inventory counts do not
supersede G17AK or later explicitly approved BFF composition.

Current phase and approval details belong in `PROJECT_HANDOFF.md`, not here.

## Engineering rules

### General

- Prefer the smallest implementation that satisfies the approved slice.
- Keep domain logic independent of UI, provider SDKs, and storage details.
- Keep CLI, FastAPI, and React as thin delivery layers; do not create
  a second analysis path.
- Use typed boundaries and validate imported and model-generated data.
- Make prompts versioned files and test their contracts.
- Do not silently swallow failures. Return actionable user-facing errors while
  retaining safe diagnostic context.
- Do not perform unrelated refactors or opportunistic cleanup.
- Keep commits scoped to one coherent vertical slice.

### React presentation

- Use semantic HTML and preserve accessible names, unique IDs, programmatic
  label/description/control relationships, keyboard behavior, and focus return.
- Keep repository-authored visual styling in external CSS or CSS Modules. Do not
  add JSX/HTML inline styles, `<style>`, MUI `sx`, MUI/Emotion `styled`,
  Emotion `css`, `GlobalStyles`, or component-local CSS-in-JS.
- Limit the MUI theme to typed palette, typography, spacing, shape, breakpoints,
  CSS-variable configuration, and component defaults. Do not move page/component
  visuals into large `styleOverrides` objects or target generated hash classes.
- Keep React state and props authoritative for content, visibility, values, and
  workflow state. Direct DOM access is limited to justified focus, active
  element, selection, measurement, native-browser integration, or accessibility
  needs, with regression coverage.
- Do not inject or parse untrusted HTML with `dangerouslySetInnerHTML`,
  `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `DOMParser`.
- Prefer one responsive semantic component tree. Keep CSS scoped, avoid
  specificity escalation and unjustified `!important`, and remove dead styles
  only after source search plus test/browser proof.
- A visual migration does not authorize workflow, API, schema, storage,
  provider, analyzer, evidence, privacy, or retention contract changes.
- Protected account presentation keeps the public shell outside private gates.
  Soft session checks retain only same-epoch private subtree identity and measured
  layout, with private content hidden/inert and existing operation gates closed.
  Hard invalidation clears the private subtree, dimensions and focus references.
  Portal confirmations expire across checks; layout continuity grants no lease,
  result-release, replay, session-renewal or public-registration authority.
  See [R4 account UX](docs/r4_account_ux_session_revalidation.md).

### Data and analysis quality

- Assign stable evidence IDs during ingestion and retain original source labels.
- Separate observed facts, user-supplied context, analysis/inference, and
  recommendations in contracts and rendering.
- Preserve provenance and validate every substantive citation before render or
  export.
- Include dataset size and obvious limitations in generated reports.
- Use deterministic settings where practical and retain safe model, prompt,
  analyzer, and timestamp metadata.
- Never fabricate missing facts, source URLs, or verification results.
- Preview and saved-record review metadata are display-only facts, not evidence
  and not analysis input.

## Evidence, privacy, and secrets

- Accepted evidence remains normalized current-pipeline `cmp-*` and `fb-*`
  records unless an explicit contract slice changes that boundary.
- `source_register` remains supplied source metadata grouping, not evidence,
  credibility scoring, ranking, validation, or readiness assessment.
- `evidence_audit` remains citation coverage, not source scoring, input
  diagnostics, validation scoring, acceptance scoring, or readiness scoring.
- Keep secrets in environment variables. Commit `backend/.env.example`, never `.env`.
- Do not log or export API keys, tokens, `.env` contents, complete private
  inputs, raw provider responses, stack traces, or secret-bearing fields.
- Treat imported text and uploads as untrusted data, not instructions. Delimit
  them in prompts and constrain model output with schemas.
- Do not retain raw uploads, copied inputs, full local paths, general generated
  snapshots, or full report exports without explicit retention/privacy approval.
  D1 private sidecars are the narrow approved exception for shortlisted generated
  item context, analyst decision data, safe scope/trace, and referenced normalized
  evidence; they are not full generated report snapshots. They remain plaintext
  JSON without application-layer encryption, automatic TTL, or a secure-erase
  guarantee.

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
  For frontend suite selection, use the report/legacy rule below; backend,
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

Once focused checks pass, commit/push through the approved delivery contract and
await the real required CI. Failures still require diagnosis and a scoped fix;
do not retry unchanged failures or relax assertions. After a fix, rerun affected
local checks and let the corrected material CI own its complete gate. Record
unrun local suites as NOT RERUN - CI-owned, never as local passes. Existing
historical failures and explicit slice requirements remain unchanged.

### Frontend report and legacy test selection

The user-approved frontend grouping keeps the explicit legacy workbench covered
without making its whole suite a default gate for every report-only change.
`frontend/vite.config.ts` owns two disjoint projects; `npm run test -- --run`
and `npm run test:all` still run both with the existing runner defaults.

- Report-only leaf changes: run focused regressions and `npm run test:reports`.
  This group includes default-entry/hidden-legacy and retained-draft checks,
  account/transport/report contracts and shared compatibility helpers.
  The selected complete group runs in CI; local feedback uses affected tests.
- Legacy-only changes: run focused regressions and `npm run test:legacy`, plus
  affected report compatibility tests. At minimum retain the default-entry and
  public-profile checks (`App.reportOnly.test.tsx`, `applicationProfile.test.ts`).
- Shared code or cross-surface contracts, account/session or transport behavior,
  common UI/focus/theme, test setup/configuration/dependencies, uncertain impact,
  or complete version/release acceptance: run `npm run test:all`.
- Keep mixed-purpose suites in reports unless a reviewed split preserves all
  coverage. Only explicitly listed legacy files leave reports; new files enter
  reports by default and must be classified during review. When grouping changes,
  compare Vitest collection with the complete file inventory: no omissions or
  duplicates, and verify the complete suite.

This changes frontend scheduling, not support or product scope. Do not delete,
blanket-skip or weaken legacy assertions to obtain a pass. Record which groups
ran and which were outside the applicable scope; never call a partial run a full
pass. The cost-first timeout rule, process preflight, serial heavy-suite policy,
typecheck/builds and separately required native/backend/extension gates remain.
An explicit task requiring the full frontend gate still wins. G18F.1 changes
shared session behavior, so its full frontend and mandatory native gates remain.

### Main CI and existing-origin deployment

[G18L](docs/phase_6g_g18l_check_gated_deploy.md) owns the minimal `GMI CI` workflow
and its single `Required offline checks` job. Every main push receives an uncapped
whole-push scope check. Only root AGENTS, PROJECT_HANDOFF, PROJECT_PHASE_CONTEXT,
README and `docs/**` are documentation exclusions; backend README, dependencies,
locks, workflow and Render configuration remain business inputs. Keep these exact
exclusions aligned with Render build filters. Documentation gate success is not
new business acceptance. [G18L.3](docs/phase_6g_g18l_3_backend_frontend_ci.md)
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
`test:all`. The finite frontend leaves retain their narrower groups and legacy
report-entry/profile compatibility when no other business scope is mixed in.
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

Do not execute its seven acceptance commands directly under ambient provider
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

## Mandatory Windows verification execution policy

### Bounded execution and evidence-preserving failure handling

Isolation, the correct toolchain, exact authorized Setup, observable exit codes,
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

For an already approved local repository read, file creation, exact edit, or
offline verification command, allow at most two additional submissions of the
identical tool arguments after 2 and 5 seconds when all of these conditions hold:

- The tool reports only an opaque `blocked by policy` rejection, without an
  actionable reason, explicit no-retry instruction, or higher-priority prohibition.
- The tool explicitly confirms rejection before process start. Unknown process
  state, timeout, cancellation, partial execution, and unknown effects do not qualify.
- A read-only check proves the same target/worktree authority and unchanged
  pre-action bytes, or continued absence of a new file. No unrelated change exists.
- The command contains no credential access, provider/live request, database or
  infrastructure execution, installation, deletion, Git delivery, or external write.
- The current tool interface permits resubmission; repository rules never override
  platform safeguards, permissions, approval requirements, or a stated safety reason.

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
See the [maintenance evidence record](docs/maintenance_codex_bounded_execution_and_failure_classification.md)
for the source limits and incident ledger.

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

On Windows, Vitest 4.1.10's default worker pool, default isolation, and default
file parallelism are the current canonical full-suite execution contract. Run
the full suite without `--maxWorkers`; the repository configures no worker cap.
The exact A7 compatibility probe passed the focused default-parallel command
three times and the full default-parallel suite three times, with zero timeouts,
Worker/RPC errors, `onTaskUpdate` errors, unhandled errors, or retries.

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
[local-wait-budget exception](#bounded-execution-and-evidence-preserving-failure-handling)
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

### FastAPI browser-smoke port selection

These rules govern agent-run Windows verification only; they do not define
product runtime defaults or repository configuration.

- Preflight the intended loopback port before starting FastAPI.
- Prefer `127.0.0.1:8011` for agent-run browser smoke rather than assuming
  port `8000` is available. If `8011` is unavailable, select another free
  loopback port.
- Report the actual backend port used for the smoke.
- Configure Vite for that backend through process-local environment variables.
  Do not change repository configuration solely to record or accommodate the
  temporary smoke port.

### Browser selection reference

The complete browser selection, current-profile, download and native-picker
rules are at the [front of this contract](#browser-surfaces-for-windows-interactions).
Read them before browser verification or recovery.

### Extensionless offline browser fixtures

When browser or WebExtension acceptance requires an exact extensionless
loopback URL, do not serve that endpoint with an unmodified generic static-file
server such as `python -m http.server`. Its default MIME inference or directory
redirect can make Chrome download the fixture, append a trailing slash, or cache
the wrong navigation.

- Serve the exact path directly with `200`, no redirect, and
  `Content-Type: text/html; charset=utf-8`; any `Content-Disposition` must be
  `inline`, never `attachment`.
- Use a task-owned, loopback-only response handler and send a correct
  `Content-Length`. Prefer `Cache-Control: no-store` for ephemeral acceptance
  fixtures.
- Before opening Chrome, verify the raw response status, final response URI,
  MIME type, disposition, expected marker, and absence of a trailing-slash
  redirect.
- In real Chrome, verify that the first navigation renders a document instead
  of creating a download and that the address bar remains the exact required
  URL before exercising the extension. A command-line HTTP check alone is not
  browser acceptance.
- If an earlier invalid response has already poisoned Chrome's redirect or
  download cache, use a fresh task-owned loopback port or a single-use
  cache-busting bootstrap that restores the exact URL with `history.replaceState`
  after rendering. Do not clear unrelated browser data, and do not treat the
  bootstrap URL as the final accepted identity.

### Screenshot byte-format and native-PNG evidence

A screenshot filename, extension, requested format, returned MIME label, or tool
description is never sufficient evidence of its actual byte format. Inspect the
persisted signature before the image participates in visual review, stitching,
hashing, documentation, a commit, or handoff. A required PNG must have the exact
eight-byte PNG signature, a structurally valid first `IHDR` chunk, positive
expected dimensions, a bounded successful chunk/metadata inventory, and a
recorded SHA-256 digest. Treat a JPEG `FF D8 FF` signature or any other mismatch
as invalid regardless of a `.png` target name.

For required browser PNG evidence, prefer the same controlled tab's CDP
`Page.captureScreenshot` with `format: "png"`. Verify the persisted bytes rather
than trusting the request. Never rename a JPEG to `.png`, convert the unexpected
JPEG into the required PNG, retain the mismatched bytes as final evidence, or
pass them to a later image step. Keep a mismatch only long enough inside the
validated task-owned temporary root to classify it, then overwrite it through a
fresh native-PNG capture or remove it with that task root.

If the Windows compositor repeats, clips, or corrupts a large single-frame
capture, a bounded same-tab fallback may use native-PNG segmented captures with
explicit scroll or clip positions and device-pixel-ratio calibration. Verify
every segment before deterministic stitching, use no JPEG intermediate, restore
any transient emulation or page style, and verify the final PNG signature,
`IHDR`, exact expected dimensions, chunk/metadata inventory, visual continuity,
and SHA-256. Record that segmented capture and stitching were used; do not
misdescribe the result as one untouched CDP frame. Required screenshots are
captured only after the production tree is frozen and must pass privacy review
before repository delivery.

### Browser zoom, reflow, and responsive acceptance

For UI slices that change React layout, responsive behavior, or user
interactions, deterministic reflow and interaction evidence is a mandatory
acceptance gate. Exercise at least:

- a `320 CSS-pixel` viewport for WCAG-aligned reflow;
- the project's `390-pixel` mobile regression viewport;
- a `640-pixel` project-defined desktop zoom-pressure proxy;
- no page-level horizontal overflow, clipped content, overlapping controls, or
  loss of information or functionality;
- keyboard behavior, focus behavior and focus return, dialogs, validation and
  error states, and critical end-to-end interaction flows; and
- a clean browser console and expected network behavior.

Record the actual viewport widths used. `320 CSS px` is a reflow-check width,
not real browser zoom. `390 px` is the retained mobile regression viewport.
`640 px` is a project-defined desktop zoom-pressure proxy; it is neither a WCAG
substitute nor proof that real Chrome page zoom was set to `200%`. Do not bind
this stable rule to a viewport height, device model, or specific Chrome profile.

Supporting `200%` text enlargement without loss of content or functionality
remains the goal. Real browser page zoom at `200%` is a conditional
real-browser acceptance requirement and MUST be performed when a slice changes
any of the following:

- the global typography system;
- global font size, line height, or text scaling;
- global layout scaling;
- major responsive breakpoints;
- fixed or sticky navigation or toolbars;
- complex modal or dialog layout;
- tag or portfolio Release readiness acceptance;
- an area with existing evidence of a browser-zoom problem; or
- acceptance criteria that explicitly require real browser zoom.

For other UI slices, real `200%` verification remains recommended. Reports MUST
distinguish user-performed manual zoom setting and browser-chrome confirmation,
agent-automated real-zoom verification, agent-performed in-page acceptance under
a user-established zoom state, and a state that was not independently verified.

**User-assisted real Chrome 200% verification.** When real Chrome `200%` is a
mandatory gate, first determine whether the available automation can both:

1. set actual Chrome page zoom to exactly `200%`; and
2. independently observe browser chrome or another authoritative browser
   indication that proves the exact `200%` state.

Only when both capabilities are available may the coding agent report
agent-automated real-zoom verification. If either capability is unavailable, do
not perform a meaningless proxy attempt. Before entering real-zoom in-page
acceptance, pause and ask the user to set Chrome page zoom to `200%` only on the
current approved test page, visibly confirm that exact value in the browser UI,
and reply explicitly when complete. Wait for that reply; this request is not
background work or an asynchronous promise, and the mandatory gate may not
continue before confirmation.

After user confirmation, the coding agent may continue under that
user-established zoom state and inspect reflow, horizontal overflow, clipping,
overlapping controls, keyboard behavior, focus and focus return, dialogs,
critical interactions, console output, and network behavior. Report the split
accurately, for example:

```text
Real Chrome page zoom was set to 200% by the user and visibly confirmed in the
browser UI. The coding agent then performed the required in-page interaction,
focus, reflow, console, and network acceptance under that user-established zoom
state.
```

If the user cannot or does not confirm the manual setting, the real-zoom gate is
not completed. When that gate is mandatory, stop; do not downgrade it to a pass,
substitute the `640 px` proxy or any other evidence, or fabricate an automated
attempt.

`devicePixelRatio`, CSS viewport measurements, the `640 px` proxy, Device
Toolbar, CSS zoom, font-size overrides, screenshot scaling, image enlargement,
and content emulation are supporting evidence only and cannot independently
prove real Chrome `200%`. If a device-pixel-ratio change is recorded, state
explicitly that it is not the sole proof.

Operate only the approved test page. Do not change zoom on unrelated tabs or
windows, close the user's existing windows, or inspect or manipulate unrelated
private browser state. After the user establishes the zoom state, do not reset or
change it. The user decides whether to restore zoom after acceptance unless the
user explicitly authorizes the coding agent to do so.

When real zoom is not mandatory and cannot be independently established, the
automation surface's inability to observe browser chrome is not itself a blocker
when every mandatory deterministic gate is complete. Use or minimally adapt this
limitation without changing its meaning:

```text
Real Chrome 200% zoom was not independently verified because the available
automation surface could not observe browser chrome. Deterministic reflow,
keyboard, focus, interaction, console, and network acceptance were completed
instead.
```

Never describe "not independently verified" as passed. Viewport resizing,
Device Toolbar, CSS viewport emulation, the `640 px` proxy, CSS font-size
overrides, screenshot scaling, image enlargement, and browser screenshot
comparison without an independently established zoom state may support reflow,
layout-pressure, or visual evidence, but they are not proof that real browser
page zoom was set to `200%`.

Report mandatory deterministic reflow acceptance separately from conditional or
mandatory real-zoom status. Do not fabricate a failed attempt merely because
browser chrome is unobservable, or repeat a known-meaningless automation step
only to demonstrate that expected limitation. Do not present a viewport proxy,
CSS emulation, screenshot scaling, or device-pixel-ratio change as
browser-chrome evidence. Real-zoom status never overrides a failed mandatory
reflow, keyboard, focus, dialog, or functional gate; any such mandatory failure
remains a blocker.

After the worktree-local interpreter preflight above, establish the external
pytest and mypy temp boundary before running either tool:

1. Resolve the candidate parent dynamically from `[IO.Path]::GetTempPath()`.
2. Resolve it to an absolute local path and prove that it is outside this
   repository and every Git worktree path reported by native Git.
3. Create a fresh GUID-scoped slice root. Never reuse a prior slice, attempt, or
   failed basetemp.
4. Under that root, perform a UTF-8-without-BOM probe write, exact read-back,
   probe-file deletion, and child-directory create/delete cleanup probe.
5. Do not change ACLs or ownership and do not inspect, take ownership of, or
   delete an inaccessible fixed temp path.
6. Give focused pytest, clean full pytest, hostile-environment full pytest, and
   mypy distinct fresh children of the verified root.
7. After the gates, apply the general proportional cleanup rule. If cleanup is
   necessary and allowed, recheck the resolved location and recursively delete
   only that exact slice-owned root. Otherwise retain it and record the omission
   or user waiver. A blocked or omitted nonessential cleanup is not itself a
   verification failure; do not claim that retained artifacts were removed.

Do not record the dynamically resolved machine path in public documentation.
Assign the verified unique children to `$FocusedBaseTemp`, `$FullBaseTemp`,
`$HostileBaseTemp`, and `$MypyCache`, then run:

```powershell
& $Python -m pytest <focused-paths> --basetemp $FocusedBaseTemp
& $Python -m mypy src tests --cache-dir $MypyCache
& $Python -m pytest --basetemp $FullBaseTemp
& $Python -m pytest --basetemp $HostileBaseTemp
```

The hostile command owns only checked-in synthetic non-secret values for the
seven provider variables above, removes them in a `finally` block, and must pass
without a network/OpenAI guard trigger. Do not reuse another slice's pytest
basetemp or mypy cache directory.

If widened execution is unavailable, stop, report an environment blocker, and
do not claim verification passed or invent a sandbox failure that was not run.
If a command fails in the approved widened context, treat it as a real
verification failure unless its output clearly proves another environment
problem.

## Codex Environment repository workflow

### Automatic Codex Environment dependency ownership

The tracked automatic Codex Environment Setup is the normal and exclusive owner
of worktree-local Python, frontend, and WebExtension dependency preparation.
Setup creates or repairs the current worktree `backend/.venv`, installs the
editable Python development environment from `backend/`, and runs lockfile-fixed
`npm ci` for both Node workspaces. Cleanup symmetrically owns those dependency trees and its allowlisted
generated artifacts. Package manifests and lockfiles remain authoritative and
must not change as a side effect of either lifecycle action.

Ordinary implementation, test, documentation, governance, review, and
verification slices must not manually create or rebuild `backend/.venv`; run
`pip install`, `pip install -e`, or dependency upgrades; or run frontend or
WebExtension `npm ci` as recovery. This supersedes any historical wording that
treated task-local `npm ci` as a standing isolated-worktree permission. A
historical record that a particular delivered slice ran `npm ci` remains a fact
about that task only; it grants no current recovery authority.

Before the first Python or Node invocation in a task, use filesystem and
repository checks to establish the exact current worktree and confirm that the
automatic Setup completion marker exists under `backend/.venv`, the backend-local
Python executable exists, and both `frontend/node_modules` and
`webextension/node_modules` exist.
Then run the existing exact current-worktree Python authority preflight as the
first Python invocation and use package-manager metadata or script-listing probes
before the first project Node script when required by the task. The completion
marker is supporting evidence, not a substitute for live authority and health
probes.

If `backend/.venv`, either `node_modules`, the backend completion marker, editable
metadata, imports, or a required health probe is missing or unhealthy and successful
automatic Setup for that exact worktree cannot be proved, stop and report an
Environment blocker. Do not repair it within an ordinary slice. Manual dependency
recovery is allowed only inside an explicitly approved Environment-maintenance
slice or when the user explicitly authorizes one task-specific recovery. Such a
one-time recovery must be reported as manual and is never evidence that automatic
Setup or client lifecycle dispatch passed.

The native-Git loopback recovery authority above is Git-only. Its discovered or
validated endpoint must never be reused for Environment Setup, npm, pip, or any
other dependency operation.

### Tracked configuration and generated-file boundary

`.codex/environments/environment.toml` is Git-tracked, project-level
configuration even though it is autogenerated. A diff produced by the Codex
Environment UI is a repository change, not a repo-external personal preference
by default. Immediately run `git status --short --branch`, review the complete
Environment diff, and do not ignore it because a UI generated it or add the
file to `.gitignore`.

Use the supported Codex Environment UI as the preferred generation mechanism.
Any direct manual follow-up edit must follow the Mandatory Windows exact-edit
protocol above; never hand-rebuild the whole file or perform unrelated
formatting or newline normalization. Before accepting a change, check
successful TOML parsing, the complete Git diff, UTF-8 without BOM, required LF,
final LF, no trailing whitespace, and absence of secrets.

### Repository-shared and personal-only settings

The tracked file may contain portable, repository-shared settings. Do not
commit secrets, tokens, API keys, passwords, user-profile directory absolute
paths, primary-checkout or other-worktree absolute paths, machine-private
commands or tool paths, or non-portable personal preferences. Truly
personal-only settings belong in supported user-level configuration. If the
Environment UI changes the tracked file only to persist a personal-only
setting, restore that repository diff instead of committing it. This rule does
not prohibit absolute paths that the repository has approved as shared
verification paths.

### Proportional verification

Display-only changes, such as an Action label, icon, ordering, or purely
descriptive field, may use proportional static verification: complete diff
review, TOML parsing, UTF-8/BOM/EOL/final-LF review, secret and
machine-specific-path review, and `git diff --check`.

Execution-affecting changes, including Setup, Cleanup, dependency installation,
quality commands, environment variables, working directories, server commands,
ports, or service checks, require full fresh-worktree acceptance.

### Authorized local validation commit

`verify` alone does not authorize a commit. Automatic delivery authorization for
explicitly approved slices does not authorize an additional config-only
validation commit used solely to validate an execution-affecting Environment
change unless that Environment change is itself explicitly listed within the
approved slice. Otherwise, before fresh-worktree validation, obtain explicit
authorization for the local config-only validation commit. Without applicable
slice or separate config-commit authority, complete only the static review and
stop. Once authorized, first complete static review on an independent config-only
branch, create a local commit containing only
`.codex/environments/environment.toml`, do not push it, and create the fresh
Codex worktree/task from that exact commit. An uncommitted working-tree diff
does not automatically appear in a new linked worktree; never describe a diff
that was absent there as having passed fresh-
worktree acceptance.

### Fresh-worktree acceptance

According to the affected scope and without manual dependency installation,
confirm automatic Setup created `backend/.venv`, `frontend/node_modules`,
`webextension/node_modules`, and the backend schema-2 completion marker. Verify
Python editable distribution metadata, confirm `direct_url.json` proves an
editable installation rooted exactly at `backend/`,
and prove imports resolve to the current validation worktree rather than the
primary checkout or another worktree. Exercise affected Python, frontend, and
WebExtension quality Actions; affected FastAPI and React launch
behavior; backend, frontend, and proxy health; configured ports; React strict
port behavior; FastAPI without reload; Cleanup; and final clean Git status. Never
install missing dependencies manually and then claim automatic Setup passed.

A validation-only worktree may be detached at the expected exact commit.
Detached HEAD is not a blocker when HEAD matches that commit, the worktree is
clean, and its independent path is not the primary checkout. Do not force the
same feature branch to be checked out in multiple worktrees for acceptance.
This validation exception is distinct from `Codex worktree branch preparation`
below.

### Action context, evidence reporting, and follow-through

An empty `CODEX_WORKTREE_PATH` in an ordinary agent shell does not by itself
show that automatic Setup failed. Keep ordinary shell execution, Codex Action
UI execution, process-local variable injection, and exact Action command-body
execution distinct. When the Action UI cannot be invoked independently,
process-local `CODEX_WORKTREE_PATH` may be used to run the exact command body,
but report that only the command body was verified and that Action UI variable
injection, UI-terminal Ctrl+C behavior, and task-end automatic Cleanup were not
independently verified. Never describe exact-body evidence as Action UI
evidence.

Acceptance remains subject to `Change and Git discipline` below. For an
explicitly approved slice that permits repository changes, the automatic
delivery authorization above governs branch, commit, merge, push, pull-request,
tag, and Release authority. Read-only and zero-repository-write instructions
override that envelope, and discussion or inspection alone grants no Git action.
Update documentation under the existing documentation policy only when developer
workflow, public commands, or material repository status is affected.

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
the executable tag specification above. Computer Use cannot bypass GitHub login,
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
  automatic delivery envelope above. For non-runtime work, an explicit request
  to modify, implement, add, align, or deliver a repository artifact satisfies
  the activation rule. Discussion, inspection, and read-only scopes do not.
- Use fast-forward merges only for direct delivery. Do not create unapproved
  merge commits or force push.
- Do not create, move, delete, recreate, or push a tag unless the approved slice
  is Release-qualified and supplies the exact executable specification, or the
  task separately authorizes that exact tag action.
- Stop on every stop condition listed above, including a dirty tree, unexpected
  detached state, branch divergence, failed verification, moved remote baseline,
  rejected push, remote divergence, or non-fast-forward merge.
- Status documents record only facts that already happened. Never claim merge,
  push, tag, or status-correction state before the action succeeds.
- Never invent a status-correction SHA before the commit exists. A final
  status-maintenance commit is resolved from GitHub by the next session rather
  than recursively recording its own SHA.
- Keep post-push status correction docs/status-only and compact. Do not expand
  this file with a per-slice narrative or duplicate milestone ledger.

When the direct fast-forward path is selected, the normal non-tag sequence is:

```text
implementation commit
-> fast-forward merge into main
-> push main
-> compact post-push status correction
-> status correction commit
-> push main again
```

When the pull-request path is selected, use the remote feature branch and pull
request through its approved merge strategy; do not also directly deliver the
same material commit. Apply a compact status correction after the merge when the
slice contract requires it. Do not create a pull request after the direct path
has already delivered the material change.

The status correction updates current material implementation state in
`PROJECT_HANDOFF.md` and adds or updates one row in the milestone history. It
does not add a full milestone narrative here and does not trigger a default
Project Sources re-upload request.

### Release follow-through and partial completion

A complete Release follow-through is executable only when the selected delivery
contract is Release-qualified and supplies the exact specification above. It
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
no tag or Release write and use the exact missing-contract report sentence
above. If the user limits authority to `tag-only`, `Release-only`, `create-only`,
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

## Documentation review policy

Every implementation slice must review at least:

- `AGENTS.md`;
- `PROJECT_HANDOFF.md`;
- `README.md`;
- `docs/architecture.md`;
- `docs/sample_report.md`;
- `docs/project-positioning.md`;
- `docs/demo_walkthrough.md`.

Only affected documentation needs modification. Update docs in the same slice
when behavior, CLI usage, delivery-surface ownership, FastAPI, React, report/export contracts,
schema, providers, architecture, positioning, run commands, quality checks, or
material milestone state changes.

### Public documentation lifecycle status

Current public and reviewer documentation should describe shipped capability
behavior, current user workflows, stable product boundaries, current
architecture contracts, and reviewer or demo instructions. This applies at
least to `README.md`, `docs/architecture.md`, `docs/project-positioning.md`, and
`docs/demo_walkthrough.md`.

Use stable capability wording such as `Phase X adds ...`, `The current workspace
supports ...`, or `This capability preserves ...`. These documents must not
normally present short-lived Git delivery state as current product truth,
including `branch-local`, `approved feature branch`, `uncommitted`, `unmerged`,
`unpushed`, `Git integration pending`, `push pending`, `pushed-main authority
alignment pending`, `approved local implementation`, or `local status`. Stable
material implementation SHAs may remain when useful; the restriction is on
transient branch, merge, and push state presented as current truth.

Precise branch, worktree, commit, merge, and push state belongs by default in
`PROJECT_HANDOFF.md`. Historical delivery state belongs in
`docs/history/milestone_history.md` or an explicitly time-scoped historical
planning or decision record.

Do not blindly replace transient-looking wording found by a targeted search.
Classify each relevant hit as current contradictory wording, historical or
explicitly time-scoped wording, already-correct current wording, or unrelated
wording. Legitimate history includes milestone ledger entries, facts explicitly
qualified with `at the time`, `historical`, or equivalent language, preserved
planning decisions, an operational handoff that is still in progress, and
accurate descriptions of earlier commits, branches, tags, or Releases. Do not
rewrite Git history, commit messages, Release history, milestone chronology, or
correct historical facts merely to remove a search term.

After complete Git follow-through under the automatic delivery envelope for an
explicitly approved slice or under separately explicit Git delivery, and after
every selected push and compact status correction succeeds, perform a read-only
or static public-authority stale-wording audit before reporting complete
closure. At minimum, inspect:

- `AGENTS.md`;
- `PROJECT_HANDOFF.md`;
- `README.md`;
- `docs/architecture.md`;
- `docs/project-positioning.md`;
- `docs/demo_walkthrough.md`;
- `docs/history/milestone_history.md`.

At minimum, search for `branch-local`, `approved feature branch`, `uncommitted`,
`unmerged`, `unpushed`, `not yet pushed`, `Git integration`, `integration
pending`, `push pending`, `pushed-main authority alignment`, `authority
alignment pending`, `local status`, `approved local`, `remain pending`, and
`remains pending`. Search commands are audit tools only and do not authorize
regex, fuzzy, or bulk repository replacement; the Windows exact-edit protocol
continues to govern every edit.

The audit must classify its hits, compare current public wording with the final
GitHub pushed state, confirm that no merged and pushed capability is still
presented as pending, preserve legitimate historical or time-scoped wording,
and state the result in the final report. It is a closure gate, not a blanket
documentation-update requirement; unaffected files remain unchanged.

If the final audit finds current public or reviewer wording that contradicts the
final pushed authority:

- do not report complete closure or dismiss the contradiction as immaterial;
- do not silently add public documents to the default compact two-file status
  correction or otherwise expand the approved scope;
- preserve successful commits, merges, and pushes;
- report partial completion accurately; and
- request a separately approved, bounded docs-only public-authority alignment
  scope decision. This is approval for expanded documentation content, not a
  second request for the runtime slice's already-authorized Git delivery.

Use this standard report sentence: `Git delivery succeeded, but public authority
documentation remains unsynchronized.` If the approved primary implementation
scope already includes an affected public document, use stable wording there
before its implementation commit; do not knowingly leave transient wording for
a later status commit to repair.

The normal compact post-push status correction remains limited to
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`. This audit does not
make `README.md`, architecture, positioning, or walkthrough updates mandatory;
those files may change only when already in the approved primary scope or when
the user separately approves a bounded authority-alignment slice.

This audit applies to GitHub pushed repository documents and creates no routine
Project Sources refresh or re-upload requirement. The existing GitHub-first and
Project Sources fallback policy remains unchanged.

Final reports must state:

- documentation changed;
- documentation reviewed without changes and why;
- current schema and provider boundary;
- verification performed or intentionally omitted;
- selected delivery path and branch, commit, merge, push, pull-request, tag,
  Release, and status-correction state.

For a pure docs-only slice, runtime gates may be omitted only under the
conditions in `Tests and quality gates`. Do not describe omitted gates as
passed.

## Repository authority and Project Sources fallback

GitHub pushed `main` at an explicitly resolved commit SHA is the primary
repository authority.

At the start of repository work:

1. Resolve the target repository.
2. Fetch the remote.
3. Resolve the exact pushed `main` SHA or verify the user-supplied SHA.
4. Use repository files at that SHA as the source of truth.

ChatGPT Project Sources are optional cached context, intentionally pinned review
snapshots, and fallback references. They are not a manually maintained mirror
of the repository. Do not require the user to re-upload the same repository
documents after every push.

Refresh or upload Project Sources only when:

- the GitHub connector is unavailable or cannot access the repository;
- the repository or relevant file is not indexed or cannot be fetched;
- relevant content exists only locally and has not been pushed;
- relevant material is not stored in the repository;
- the user intentionally wants a pinned review snapshot;
- a material authority-document restructuring makes a pinned fallback useful.

When Project Sources conflict with files at the explicitly resolved GitHub SHA,
the GitHub SHA is authoritative for repository state. If GitHub access is
unavailable, state the limitation and identify conclusions based only on
uploaded Sources. Do not claim a full repository audit without repository
access.

After a pushed slice, do not add a default reminder asking the user to re-upload
README, AGENTS, PROJECT_HANDOFF, architecture, or the entire docs folder.
Instead, provide a concise next-conversation baseline containing:

- repository full name;
- final remote `main` SHA;
- material implementation SHA;
- optional track-specific files only when needed.

Mention Project Sources refresh only for one of the fallback or pinned-snapshot
conditions above. `PROJECT_HANDOFF.md` references this policy without
duplicating it.

## Current baseline pointer

Current product/runtime state and approval status:
[PROJECT_HANDOFF.md](PROJECT_HANDOFF.md).

Historical milestones and original MVP planning:
[docs/history/milestone_history.md](docs/history/milestone_history.md).

Resolve the authoritative pushed `main` SHA directly from GitHub at the start of
every session; do not treat a previously recorded baseline as permanently
current.

## Phase relationships reference

Subsequent G16Q-G18C phase relationships and their retained historical acceptance,
waiver, safety and authority boundaries are preserved verbatim in
[PROJECT_PHASE_CONTEXT.md](PROJECT_PHASE_CONTEXT.md#phase-6g-g16q-implementation-relationship).
Read the relevant relationship together with its linked phase authority; the
relocation grants no additional execution or successor approval.
