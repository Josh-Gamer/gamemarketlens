# Environment — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 1614–1754 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Codex Environment repository workflow

### Remote database connection waits

Current normative addition approved by the author on 2026-09-28. Local agent and
operator tools connecting to an authorized remote database must default to a
15-second connection timeout, rather than 5 seconds or less. When measured
connection or TLS-negotiation latency requires it, use a bounded 20–30-second
connection timeout within the approved task window and record the reason. Do not
start a connection that cannot fit the remaining window; never extend that window
implicitly. Configure a safe in-process timeout adjustment before collecting
credentials, so diagnosis does not require repeated credential entry.

Connection establishment is separate from SQL statement timeouts, lock waits,
provider requests and image-preparation deadlines. This rule does not widen those
limits, production service contracts, test timeouts or request/preparation budgets.
Preserve existing time-limited inputs only in their originally approved process
and retention window. Release them on closure or cutoff. Never extend an old
window. Keep earlier failures and unknowns. Never reset quotas. The only
automatic migration retry is the independently verified
[pre-dispatch path](#migration-timing-and-interrupted-upgrades) below.

### Local Windows credentials

After the normal interpreter preflight, use the
[masked manager](../../../backend/tools/credential_window.py) from the verified
worktree. It makes no database or provider requests. The trusted launcher
checks the project mapping and obtains its SHA-256 independently. Keep that
mapping outside Git in the restricted operator directory. It has exactly four
fields. Set `version` to `GameMarketLens/credentials/v1`, `environment` to
`neon-production` and `provider` to `original-project-responses-read`, and
include the reviewed read plan's exact `target` object as the fourth field.
No passwords, URLs or API keys belong in it.

```powershell
& .\backend\.venv\Scripts\python.exe -I -B .\backend\tools\credential_window.py $mappingPath $mappingSha256
```

For the [Render observer](../../../backend/tools/standing_session.py), use
a separate reviewed UTF-8 JSON mapping with exactly `workspace`, `service`
and `purpose` (`gml-render-deployments-instances-read-v1`). Verify both IDs
and the file SHA-256 independently. Use the same interpreter flags and
append one of these argument lists to the manager command in place of
the two mapping arguments.

```powershell
--render $observerMapping $observerSha256
--all $mappingPath $mappingSha256 $observerMapping $observerSha256
```

- Render-only mode leaves the first four entries untouched. Combined mode
  provides both tabs and a confirmed five-entry clear. The original mode
  still manages only the original four. Check the workspace and key in the
  provider console before saving or replacing. Only Services (service
  information) and Deploys (deployment information) may have Read. Require
  no access to environment variables, secret files, running deployments
  or anything else. Neither local format nor a successful GET proves scope.
- Bind the [fifth entry](../../../backend/tools/render_credential.py) to
  the reviewed workspace, service, permission set and observation purpose.
  Before use, verify the current authorization, remaining shared GET limit,
  deployment, service, independent permissions receipt and deadline. Pin
  the saved revision in `Review`, derive `stored_binding` in memory and
  use `serve` for automatic loading. Preserve the original journal across
  windows. Replacement or removal invalidates further reads under the old
  review. Never use this key to deploy or inspect other service data.
- Initialize missing entries only. Select a database role and enter the exact
  direct URL in the masked field. The manager validates host, login, database
  and permitted options before storing only the bound password. For Responses
  confirm the original project and a restricted read-only project key in the
  provider console. The local format check cannot attest server permissions.
  Never enter an admin, generation or Neon API key here.
- Each [WinCred entry](../../../backend/tools/project_credentials.py) uses
  `CRED_TYPE_GENERIC` and `CRED_PERSIST_LOCAL_MACHINE` with a distinct role
  under the full target digest. This is the current Windows user on this
  machine. Other code running as the same user can access generic credentials.
  Use a trusted account, desktop and installation. Do not capture input,
  use clipboard history, collect dumps or enable HTTP diagnostics. The tool
  has no credential list, plaintext export, file or environment fallback.
- Local status verifies storage and format only. Replace one entry after
  rotation or confirmed invalidation. Clear any selected entry or the
  explicitly confirmed project set only on user instruction. Local clearing cannot revoke an issued remote key. Retry no
  operation on a lost acknowledgement. Stop using revoked grants immediately.
  Recheck non-secret status if a management action is interrupted.
- Closing a window ends its active use. Stored entries survive restarts,
  plan changes, expired tickets, timeouts and task boundaries. Every new use
  needs its own live project, role, purpose, sample and operation authority.
  An older memory-only window cannot transfer secrets or adopt storage.
  Do not read secret values from an existing process or prior input.
- [HistoryAudit](../../../backend/tools/response_history.py) is the trusted
  operator entry for a separately reviewed historical binding or supplement.
  Supply the verified target, a `HistoryPlan`, its independently approved pin
  and the stable private journal directory. Validate the actual grant, prior
  sends, holder, reviewed edition, exact settlement digest and deadline before
  calling `run`. Use `revoke` to stop subsequent steps. A database plan alone
  cannot supply this approval. The [fixed lookup](../../../backend/tools/history_binding.py)
  uses a fresh Owner read-only transaction. Only after rollback and close may
  the tool issue one reply GET and one input GET for the bound observation.
  Keep the exclusive journal, including interrupted requests. No pagination,
  retries, redirects, model creation or automatic restart. Review prior
  requests against the approved batch limit before any new operation. Never
  reload, modify or repurpose a previous one-shot launcher.

### Dedicated database window

Use [local Windows credentials](#local-windows-credentials) for newly launched
approved operations. A session grants no operation rights. Before a migration
check the [recovery receipt and its limits](../../project/custody.md#sc124-historical-recovery-for-sc125).

In a dedicated Windows PowerShell at the verified worktree root, use the
usual interpreter preflight. The trusted launcher first checks the active
Goal, project and branch mapping in the Neon control plane, deployed
compatibility, role boundaries, safety and fee evidence. It pins the reviewed
non-secret JSON plan bytes by SHA-256. Supply the absolute plan path and
digest from that review in the same trusted session. Do not accept an
untrusted plan with a self-provided checksum.

```powershell
& .\backend\.venv\Scripts\python.exe -I -B .\backend\tools\database_window.py $planPath $reviewedSha256
```

1. The [plan reader](../../../backend/tools/database_plan.py) accepts the
   exact shape in [the synthetic manifest](../../../backend/tests/unit/test_database_plan.py).
   Use the exact authorized goal (`GameMarketLens/Goal-2` or
   `GameMarketLens/Goal-3`), `neon-production`, `independent-readback`,
   the pinned revision and contract, the allowed role list, UTC start and
   end, zero mutations and provider calls, and distinct SHA-256 references
   to mapping, safety and fee evidence. The target has project and branch
   IDs, the direct host, database and three distinct login names. No URLs,
   passwords, pooler or project API key. Keep this plan and its exclusive
   audit file in the restricted evidence directory outside Git. Use a clean
   process without PG overrides, Tcl library overrides or TLS key logs.
2. Choose the connection wait before entering a URL. For 20, 25 or 30 seconds
   select the measured cause and retain the supporting timing. Use 15 when
   there is no such observation. Select an authorized role. Initialize only
   that role if missing, using the separate local manager.
3. Choose **只读核验或手动重连**. The process checks scope, purpose, target,
   role and time bounds and issues a single-use ticket before vault access.
   A ticket does not consume the Goal authorization. No approval checkbox
   is involved. The independent read lasts at most 100 seconds or the
   remaining approved window, whichever is shorter. That deadline does
   not expire stored entries. Each authorized operation uses a fresh TLS
   connection with certificate verification and channel binding. The read
   window uses `Session(..., use_vault=True)`. A missing entry or unavailable
   store stops the operation. Diagnose before any new manually requested read.

   If the entire read plan expires, leave the window open. After rechecking
   Goal authority, target, role mapping and the current safety and fee evidence,
   place the next reviewed plan in the same restricted journal directory as
   `<sha256>.json`. Supply only its independently verified lowercase digest in
   **后续只读计划 SHA-256** and use **载入已核计划**. The in-process equivalent is
   `Session.adopt(pin)`. The new plan must start later and preserve the exact
   goal, target (including every login), environment, role list, batch,
   revision and contract. Keep the same purpose except for the single
   independently reviewed transition below.
   Goal 3 also has a separate `paired-receipts-v1` purpose. It requires
   only Owner, the exact manifest `batch_sha256` from the
   [metadata query](../../../backend/tools/database_archive.py) and explicit
   approval for both archived samples. Keep all zero-call and zero-mutation
   requirements. Neither plan can switch to the other or invoke an upgrade.
   The archive plan checks stored metadata only after the independent
   identity, revision and contract checks. Its restricted journal adds two
   rows of booleans in manifest and `CHECKS` order after rollback and close.
   Missing evidence returns `metadata_incomplete`. A failed read supplies
   no inventory. Neither result grants access to artifact text, proves
   recoverable replies, establishes novelty or confers permission to reuse
   data. Verify these and the actual control version separately.

   A separate `paired-origin-v1` plan requires the same fixed batch, Owner
   and zero-call, zero-mutation limits plus explicit access to the two saved
   originals, editions, analyses and applicable source permissions. The
   [origin check](../../../backend/tools/database_origin.py) validates bytes
   in memory. After rollback and close only two rows of `ORIGIN_CHECKS`
   booleans enter the restricted journal. These checks establish neither
   provider response availability nor independent input lineage, current
   experiment rights, freshness of the holdout or permission to dispatch.

   To move from metadata to originals in a trusted session that supports
   both, independently review the origin plan and pin its bytes. Include
   `from_scope_sha256` equal to the active metadata plan's `Scope.key`
   (the journal's scope digest) and a new `safety_receipt` for the explicit
   original-access decision. Check its contents and provenance separately.
   A digest alone confers no rights. This field is forbidden for standalone
   plans and same-purpose renewal. Only this direction between these two
   fixed Owner audits is allowed. Confirm the updated window purpose and
   deadline before requesting a fresh independent read. The old operation
   and its tickets confer no access to the new query.

   A new goal, process or unsupported transition requires a separately
   reviewed session. Do not transfer credentials or hot-patch a running
   window. In-flight, revoked, closed and previously consumed plans cannot
   be used for this switch.
   Switching consumes no login, performs no database operation and retires
   outstanding permits from the prior plan. No directory watcher or external
   command channel is enabled. This window takes no secret input.
4. The [readback](../../../backend/tools/database_readback.py) checks the
   server, login, transaction, role privileges and SC125 marker. Migration
   and Owner also verify the Alembic revision. Operator uses the catalog
   marker without asking for additional grants. Owner checks audit visibility
   across the 158 protected relations. All three run read-only and roll back.
   Revisit those pins at schema changes. These checks cover neither full
   catalog fingerprints nor row conservation. The operator must independently
   attest the branch mapping. The database connection verifies the pinned
   endpoint, database and login.
5. Record the safe outcome, stage timings and available SQLSTATE. The window shows transient diagnostics.
   The journal retains the ticket, scope hash, role, step, outcome and time. Unobserved causes stay unknown, including
   slow connections without compute-start evidence. After a recoverable
   setup failure, diagnose and explicitly request a fresh connection if
   authorized. Cancel stops one operation. Authentication rejection blocks
   the role for this session. Verify revocation or rotation before a new
   authorized session. **本窗口禁用此角色** blocks further use of that role.
   **结束会话**, Escape, closing the window or ending the launching shell
   terminates current use. Mutable working buffers are cleared on release.
   Python, Tk and driver copies cannot be guaranteed physically overwritten.

The GUI accepts no SQL, plugins or writes. The
[migration coordinator](../../../backend/tools/database_migration.py) runs
a separate, fixed sequence for reviewed in-process adapters. The SC124
to SC125 registration is isolated only. Never replay it in production.

The coordinator admits only explicitly registered, adjacent catalog pairs.
Its trusted local launcher must verify the fixed adapter and dependencies before
import, supply a separately reviewed scope digest and keep the plan and
its restricted journal outside Git. Bind the exact target, all three roles,
the validity window, deployment, recovery assessment, control, fee and
access projections and the two catalog pairs. Bind the adapter class and
source with `adapter_pin` in the plan. The coordinator checks this again
before use. A digest alone grants no authority. Neither a credential nor
a GUI plan can start the transition. The [plan tests](../../../backend/tests/unit/test_database_plan.py)
use a fake adapter, including failed comparisons after successful reads.
The coordinator revokes the production plan on exit. The claim survives
revocation. Reconcile any incomplete run before further action.

For a directly necessary new transition, pin its approved deployment,
old and new catalog pairs, exact ACL expectations, recovery applicability,
fee and safety records, compatibility evidence and control projections.
Register its reviewed environment and adapter in code. Verify all three
roles and their actual target on fresh connections. Keep Owner strictly
read-only. Normalize only individually verified control and audit changes.
The trusted adapter owns transactional preimage checks, SQL and lock
timeouts, drain evidence, service changes and independent platform readback.

Use one stable restricted journal directory per project. Before pausing,
the coordinator claims the branch, database and revision exclusively,
then checks the controls, drain, quiescence, upgrade, conservation, service
and restoration in order. A lost response stops writes and requests one
fresh read. A new permit cannot clear the claim. Reconcile missing terminal
records with actual durable state before any further action. Do not relocate
or remove the claim to replay a write. For a separately admitted writer,
[WriteFence.once](../../../backend/tools/database_diagnostics.py) guards
send and commit inside one operation. A driver acknowledgement still needs
independent readback.

### Migration timing and interrupted upgrades

Before each production migration, rehearse the reviewed application and
actual migration scripts on a fresh disconnected task PostgreSQL matching
the current and target revisions and applicable production profile. The
[rehearsal](../../../backend/tools/verification/migration_lifecycle.py)
runs with assertions and offline guards enabled. Pass the labelled fixture,
its migration engine and task UUID, both registered catalog modules and
the independently verified candidate commit to `rehearse`. Use synthetic
principals, verified loopback TLS and deny-only transports. Retain separate
schema, grants, protected data, rollback and recovery checks. Never exercise
a production downgrade or dispatch business work during this rehearsal.

For SC145 and later, use the [catalog measurement tool](../../../backend/tools/verification/catalog_measurement.py)
in the guarded task database. Generate the complete and compact digests,
canonical byte count and object counts together from one installation.
Review the emitted group against the target revision and contract before
updating the baseline as a unit. Keep the independent migration verifier.
The lifecycle rehearsal checks the group again after upgrade. Reject
partial updates, identity mismatches and any unexplained drift. Never
generate or refresh expectations from a production database under test.

Verify both cold starts through the real Render factory. Check identity,
session, password roles, administration, history, research, continuation,
experiment boundary, scheduler settings, persistent queue and worker.
Observe readiness before, during and after startup, clean shutdown, released
pools and no outbound work. The current profile covers six runtime roles.
Extend the profile and checks for any different required mode. Retain both
[startup records](../../../backend/tools/database_lifecycle.py). Bind the
script digest, deployment, application commit, server, configuration,
catalogs and recovery evidence in a reviewed `HostedUpgrade`. The trusted
launcher must verify the actual files, reviews and receipts independently.
A digest alone cannot attest their origin. Reuse matching evidence and
repeat affected checks after changes. Missing or failed required checks
stop migration before maintenance. After commit, verify actual deployment,
startup, health, workers, restored switches and independent reads again.

For hosting transitions, pin the [budget and two readers](../../../backend/tools/database_hosting.py)
in the plan using measured latency and a separate handoff reserve. Prepare
both views in advance. Poll only pending status within authorized read limits.
Record command, primary observation, independent observation, durable receipt
and readback times separately. Match service, deployment, release, ticket
and current state. Confirm within 45 seconds of the second observation,
before the reserve. Reconcile a lost acknowledgement by reading the exact
stored receipt. Never repeat a write or backdate a late confirmation. Keep
drain, platform suspension and database quiescence distinct. Allow pooled
connections to exit within the separate quiescence check.

Estimate remote round trips, payload sizes and remaining time
against observed latency, separately from connection setup. Use the
[diagnostic trace](../../../backend/tools/database_diagnostics.py) from
the first transactional statement through identity, preimage, upgrade,
postimage and commit. Budget the earlier of the transaction and operation
deadlines. Reserve time for verification and commit, and separate overall
window time for independent reads and service restoration. Keep statement,
lock and idle limits. Preserve the original phase, safe cause and SQLSTATE
when a wrapped driver error supplies one. Never publish its message,
query or parameters. Cancellation alone does not establish a timeout.

Use `collect_diagnostics()` around a run and `capture` with the applicable
`Stage` around each operation before translating errors. The coordinator retains ordered
`failures` even when independent reconciliation also fails. For a changing
phase, use `Trace.failure` before finishing the trace. Report only
`Failure.safe()` and bounded trace summaries. A dash in SQLSTATE means no
usable code. Keep the stage, category, line and elapsed time. A negative
probe must bind its own exact expected code and verify rejection and rollback.
An absent or different rejection fails the probe. Never suppress unexpected
exceptions or render raw tracebacks to the operator.

For [isolated rehearsals](../../../backend/tools/verification/migration_rehearsal.py)
use the fixed revision verifier and its rollback-only transaction. For
latency injection, enter `delayed_cursors` on the idle isolated task writer
before `Trace.watch`. Measure completed cursor calls, retain the actual
timeouts and verify rollback from a separate connection. No production
delay injection. A later successful run cannot identify an earlier cause.

For local isolated PostgreSQL migration rehearsals, start the database
container with `--memory=2g` by default. Match its task and isolation
labels, verify the effective limit (2,147,483,648 bytes) independently,
and record the cgroup peak, OOM and OOM-kill counters before cleanup.
For memory pressure compare actual data-directory use, process memory
and stage times. A tmpfs capacity is not its usage. A normal final exit
cannot exclude an earlier OOM. Keep the client and hosted limits unchanged.

Reconcile on a fresh connection against complete expected state, including
both catalogs, grants, protected data, control audit, costs and service
state. Preserve confirmed postimage, confirmed preimage and unresolved
outcomes separately. Never redispatch a committed or unresolved write.
The [SC128 to SC129 check](../../../backend/tools/database_reconciliation.py)
requires a verified preimage after an uncertain upgrade and restored controls.
The [suspension check](../../../backend/tools/database_suspension.py) also
requires the entire ordered journal before any upgrade ticket. SC133 to
SC134 requires the interrupted platform step and an unchanged offline image
with zero other connections. SC134 to SC135 requires acknowledged suspension,
a denied quiescence read and no installed supplement. Verify the returned
service independently while controls are still paused, then verify restored
settings, both events and conservation. Bind those events into the next
protected history. Neither branch permits an ambiguous database write.
After two SC134 holds, the final fixed slot additionally requires the nested
read refusal, disjoint ticket histories, four distinct events and continuous
restored images. A new plan and independent reviews remain necessary.
Use the [pool census](../../../backend/tools/database_hosting.py) to observe
pre-suspension idle application connections, including the password receiver
and revalidation pools. Refresh statistics and check revocation within the
plan deadline. Stop on a transaction, a new or unidentified client, or an
incomplete release. Require zero clients on a fresh connection and again
inside the upgrade.
Prepare both platform views before maintenance. Never backdate a receipt.
Each path requires a separately reviewed plan. Pin the original claim, journal,
readbacks, explicit decision, fix, rehearsal and fresh recovery assessment.
Keep all original claims and receipts. The coordinator consumes a distinct
exclusive recovery slot for the same target and revision before pausing.
Missing or changed evidence stops it. Never replay an attempted change.

For an explicitly authorized transient failure before sending the pause,
use the [connection recovery checks](../../../backend/tools/database_prewrite.py).
Verify the entire driver transcript, nested ticket sequence, independent
Owner readback against the complete preimage and absence of pending activity.
A driver flag alone is insufficient. Retain the original unknown and denial.
A reviewed migration launcher may prepare a new plan after each proven
pre-dispatch stop. Derive the delay from the complete verified chain,
starting at five seconds and increasing by five seconds to one minute.
Use the remaining execution, verification and restoration budget without a
separate attempt ceiling. Recheck revocation and time before and after each
wait. Pin the same target, deployment, decisions and original hard deadline.
The current transport recognizes a lost connection, a connection timeout,
an unambiguous negotiation timeout or a compute wake during the initial
Operator dial. Stop on certificate, binding, credential or permission
failure, a composite TLS error or an unclassified failure on this
write-capable path. Interactive read-only connections still require
their own explicit reconnect. Require new tickets, full preflight
and an exclusive successor tied to the last consumed claim. Keep both
zero-client checks. A possible send, unknown outcome, changed state,
invalid approval or inadequate time stops this path.
Use independent reconciliation before any further decision.

For a separately authorized **read-only** preflight, the cause of a
connection loss may remain unknown. Permit autonomous recovery only
when the recorded execution boundary proves no target SQL or business
side effect and an independent connection and original audit confirm
unchanged protected state and accounts, no pending work or uncertain
writes and retirement of the old executor. Require validated recovery
controls and one exclusive successor. Recheck authority, bindings,
revocation and time on both sides of bounded backoff. Keep the first
failure and its status. Use a new plan, tickets, connections and complete
snapshots for all required roles under the original deadline, scope and
risk limits. Never renew a one-time business grant. Stop on suspected
certificate, identity, credential or permission faults, mixed failures,
conflicting or missing evidence, drift, expiry or repeated failure
without progress. Reconcile any uncertain effect before proceeding.
Neither elapsed time nor a missing error code proves eligibility.

For the [isolated session rehearsal](../../../backend/tools/verification/session_upgrade.py)
use the [fresh PostgreSQL namespace](../../project/evidence-grounded-strategic-research.md#fixed-input-experiments-in-isolation)
and run `python -m tools.verification.session_upgrade <task-uuid>` from the
backend. Use only the task's synthetic roles. This fixed in-process adapter
requires a migration plan, exact loopback namespace and offline guards.
It cannot run through the read-only GUI. The same Session holds all three
inputs across preflight, Operator changes, the registered upgrade, fresh
read-only Owner audits, conservation checks and restoration. Hosting is
simulated. After an expired preflight, `adopt_rehearsal` accepts a separately
reviewed time window only for identical scope before any change. It never
renews a ticket or removes a durable upgrade claim. Close the session to
revoke further use.

Run `tests/unit/test_project_credentials.py`, `tests/unit/test_render_credential.py`,
`tests/unit/test_standing_session.py`, `tests/unit/test_database_session.py`,
`tests/unit/test_database_plan.py`
and `tests/unit/test_database_upgrade_session.py` in the verified backend
pytest environment. On Windows also use synthetic inputs to check normal close,
callback failure, abrupt exit and closing the launching PowerShell through
the venv redirector. Run the fixed SQL separately in isolated task PostgreSQL
with two fresh connections per matching role and all six wrong-role pairs.
Verify the before and after protected snapshots. Offline tests do not establish
production TLS latency, real provider behavior or production adoption.

### Automatic Codex Environment dependency ownership

Use the platform-specific bodies in the [tracked Environment](../../../.codex/environments/environment.toml).
On Windows resolve `setup.win32.script` and `cleanup.win32.script` via TOML.
The generic slots are empty. Parsing the bodies does not execute them or
establish successful lifecycle dispatch.

Automatic Codex Environment Setup is the normal and exclusive owner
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

The [loopback recovery authority](git-network-recovery.md) applies only to Git. Its discovered or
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
Direct edits must follow the [Windows exact-edit protocol](windows-exact-edits.md).
Never hand-rebuild the whole file or perform unrelated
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
Keep this exception separate from
[branch preparation](git-delivery.md#codex-worktree-branch-preparation).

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

Apply [Git discipline](git-delivery.md#change-and-git-discipline).
For expressly approved repository changes the
[delivery envelope](authority-and-approval.md#automatic-delivery-authorization-for-explicitly-approved-slices)
governs branch, commit, merge, push, pull-request,
tag, and Release authority. Read-only and zero-repository-write instructions
override that envelope, and discussion or inspection alone grants no Git action.
Update documentation under the existing documentation policy only when developer
workflow, public commands, or material repository status is affected.

<!-- End of retained source segment. -->
