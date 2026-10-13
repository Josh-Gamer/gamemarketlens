# Deployment, documentation and brand maintenance

Role: current bounded maintenance record, started October13,2026 UTC.
The user approved repository changes and Git/CI delivery, plus the exact GitHub
About/Website update. Production configuration needs separate approval.
No production database, account, deletion, model or data-provider operation is
part of this batch. Remaining B/C/D work resumes afterward.

## Baseline and independent B checkpoint

Native fetch, HEAD/main/origin/main/FETCH_HEAD/direct remote and GitHub agreed on
`d3cc257bff10f7d4f8006391519650565f45e564` before the clean maintenance branch.
The [B foundation](competition-product-integration.md#b-foundation-delivery-boundary--october13-2026-utc)
is delivered, not activated. Its owning record retains the passed CI and
unchanged PostgreSQL evidence. The exact automatic-deployment timeline below
is the independent platform observation used by this maintenance audit.
Candidate SQL is not registered or adopted. Remaining B persistence, publication,
product orchestration, UI/PDF and successor adoption remain open.
The earlier strategic-comparison worktree and its drafts are untouched.

[Runtime baseline](runtime-baseline.md) owns adopted SC30/session/platform facts.
This checkpoint performs no new schema read or migration. The B foundation can
return to its predecessor code without a database downgrade; subsequent code
rollback must remain compatible with the adopted schema and retained liabilities.

## Bounded document disposition

| Material | Disposition and reason |
| --- | --- |
| Root README | Rewrite current introduction/navigation; retain explicit local environment loading and genuine access limits. Move no runtime code. |
| PROJECT_HANDOFF | Replace accumulated receipts with current work/blockers/next steps and evidence links. Preserve unique dated receipts through stable Git provenance and topic owners, without another full archive copy. |
| AGENTS and contributor modules | Point amendments only: remove fixed second push and mechanical per-edit records; one documentation policy owns maintenance. Preserve safety and applicable acceptance. |
| docs index and architecture/responsibilities | Keep existing subject owners; shorten repeated navigation and add only missing feature-to-code links. |
| Runtime baseline and source support | Keep sole ownership of adopted facts and per-source limits; correct only proven stale current statements. |
| Large report-language, source-fairness, administration, access, PDF and image records | Retain unique adoption/failure/fee/custody evidence. Consolidate current navigation rather than mass-copying or deleting dated evidence. |
| September25 inventories, rule migration and existing raw archives | Keep as historical migration evidence. Do not regenerate them as current inventories or copy another entire entry into archive. |
| Existing compatibility routers | Keep where current inbound links or fixed proof dependencies require them; assess redundant text separately. |
| Old runtime code, database migrations and retained-data readers | Analysis only. No code deletion in this maintenance batch. |

Entry inventory before/after: README 182/123 lines, AGENTS 231/245,
handoff 2698/129 and docs index 44/32 (excluding the final empty split element).
The combined entry surface falls from 3,155 to 529 lines; mandatory applicable
contracts still apply. AGENTS retains compatibility anchors, so its line count
alone is not a readability measure. Handoff shrank from 209,558 to 11,708 bytes.

The practical reduction is one current-work snapshot, one production-fact owner
and one topic owner for each evidence set, instead of repeating receipts and
stale versions in the README, handoff and architecture overview. The fixed
seven-document final reading list becomes an affected-document review. No whole
document was deleted or copied into a new archive: only proved duplicate/stale
passages were removed, and unique historical evidence remains directly linked.
Current source-support, responsibility, custody and recovery records were
reviewed as applicable and retained because they own independent obligations.

## Deployment observations and limits

The following audit predates the approved configuration write. The shutdown
receipt below supersedes its unconfirmed allowance; other bounded findings remain.

Sources checked October13:
[Render deploy lifecycle](https://render.com/docs/deploys),
[Blueprint specification](https://render.com/docs/blueprint-spec), and
[Blueprint management](https://render.com/docs/infrastructure-as-code).
The documented flow starts the new instance alongside the old, waits for
readiness, switches traffic, then sends the old instance SIGTERM after60seconds.
The subsequent shutdown allowance defaults to30seconds and is configurable up to
300seconds. Those are platform rules, not proof of an individual live setting.

Read-only dashboard observations for `srv-daj0dkm7bikc73aac6g0`:
main repository, a 0.5c-512mb service plan, protected frontend build, Python module
start command, `/health/ready`, and **After CI Checks Pass** auto-deploy.
The service belongs to Blueprint `exs-dairu8p5efls73en668g`; its visible Auto Sync
value is **No**. No setting was changed or sync triggered. Therefore a committed
Blueprint edit alone would not adopt a production setting.
The shutdown allowance was not exposed by the inspected service UI and remains
independently unconfirmed; repository `render.yaml` still declares30seconds.

Repository startup supplies Uvicorn `timeout_graceful_shutdown=25`.
Installed Uvicorn shutdown first closes listeners/connections, waits for request
tasks, cancels remaining tasks at that timeout, then awaits application lifespan.
That25seconds does not bound lifespan or shielded worker cleanup. Application
readiness becomes false before resource cleanup; resource borrowing closes before
existing borrowers drain. Direct-research exception handling maps unavailable
borrows to503, so a lower RuntimeError does not establish a production500.
Existing integration tests exercise that503 and model-before-resource close.

The model queue still has a finite330-second wait. Current plan budgets separately
cover research270, strategy120 and translation270 seconds plus queue/completion
allowances. A five-second arithmetic difference is not a measured cleanup margin,
and300seconds would not guarantee the entire multi-stage request.
Already dispatched work is shielded while the process survives. SIGKILL can still
interrupt it; durable execution/fee recovery, not a successful process drain,
must own that outcome. The bounded lifecycle review and offline evidence below
do not establish survival of active work across platform-forced termination.

## Repository and live configuration comparison

This table preserves the pre-write audit, when render.yaml declared 30 seconds.
The later shutdown receipt supersedes that row with the saved 300 and records
the filter incident/recovery. Other unconfirmed values are not mismatches and
must not be silently filled from defaults or old receipts.

| Setting | render.yaml | October 13 independent observation |
| --- | --- | --- |
| Repository / branch | main; repository implicit in Blueprint | Josh-Gamer/game-market-intelligence-agent, main: aligned |
| Service / runtime / plan | gmi-portfolio / python / 0.5c-512mb | Same visible service, Python 3 and 0.5c-512mb: aligned |
| Instances | 1 | Compute page independently shows 1 instance and Autoscaling Off: aligned |
| Build / start | Protected frontend build; render_entry module | Exact command text aligned; no pre-deploy command |
| Health check | /health/ready | Aligned |
| Service auto-deploy | checksPass | After CI Checks Pass: aligned |
| Ignored paths | AGENTS.md, PROJECT_HANDOFF.md, PROJECT_PHASE_CONTEXT.md, README.md, docs/** | Exact five exclusions aligned |
| Shutdown allowance | 30 seconds | Not exposed in inspected settings; current API value unconfirmed |
| Node override | 24.21.0 | This deploy's log selected 24.21.0 via NODE_VERSION: aligned |
| Python override / CA path | 3.13.11 / /etc/ssl/certs/ca-certificates.crt | Current override values not independently read; no secret-bearing environment page opened |
| Mode / ingress | sync:false placeholders | Existing values intentionally unmanaged by these placeholders; no values read or changed |
| Blueprint synchronization | No auto-sync field in this file | Auto Sync No; stays paused by explicit user instruction |
| Region / maintenance | Not declared | Oregon / maintenance disabled; preserved |

No contradictory value was proved among the independently comparable fields.
The significant operational distinction is that a repository Blueprint edit
does not apply while synchronization is paused. No whole-file synchronization,
manual deployment, restart or production configuration write ran in this audit.

Actual delivery sequence for the same full SHA `d3cc257bff10f7d4f8006391519650565f45e564`:
[required CI job](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/38356873685/job/115161715988)
completed successfully at **06:38:09 UTC**; Render
[deploy dep-db6t3lvavr4c73bq03rg](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-db6t3lvavr4c73bq03rg)
shows **Auto-Deploy** at **06:38:15 UTC** and its live log at **06:39:43 UTC**.
The dashboard displays EDT; these times are converted to UTC. This demonstrates
one actual CI-gated automatic deployment, not a guarantee about every future run.

<a id="shutdown-adoption-proposal--not-applied"></a>

## Shutdown setting — saved 300; subsequent deployment verified

The user separately approved this production setting and supplied the existing
API access through local hidden input. On October 13, the authenticated GET at
**08:24:05.0624906 UTC** established the original value **30** for service
`srv-daj0dkm7bikc73aac6g0`. Main/FETCH_HEAD/direct remote and GitHub agreed on
43247d01; material cfd3d8f was Live with no deployment in progress.

At **08:25:08.5593853 UTC**, one PATCH submitted only
`{"serviceDetails":{"maxShutdownDelaySeconds":300}}`. Independent GET at
**08:25:21.4516006 UTC** confirmed **300**, but also exposed unexpected
`buildFilter: null`. Other selected service fields were unchanged. The helper
stopped at its drift check without retry, disposed its in-memory credential,
and did not deploy. This is a failed preservation check, not a clean adoption.

A recovery helper's creation and launch were rejected before execution by
automatic approval review with only "blocked by policy". It was not reformulated
or executed. Under the user's direct Dashboard-recovery instruction, the original
five ignored paths were restored through the existing Settings form:
AGENTS.md, PROJECT_HANDOFF.md, PROJECT_PHASE_CONTEXT.md, README.md and docs/**;
included paths remain empty. Reloaded Dashboard readback confirmed those paths,
After CI Checks Pass, and Blueprint Sync paused. The recovery observation was
recorded at **08:36:19 UTC**; Live remained cfd3d8f / dep-db6tsm4s728c739ag56g,
with no additional deployment observed. The user clarified that 300 remains
the approved target. It was not rolled back to 30 or patched a second time.

Evidence boundaries:
- Last independent API shutdown value: 300 at the timestamp above. The Dashboard
  has no shutdown field; another API GET after its filter restoration was
  **NOT RUN**. Dashboard restoration is not that missing API read.
- The prior field-only PATCH is retained as incident evidence, not a safe recipe
  to repeat. Omitted build filters were not preserved in this observed call;
  the exact upstream cause is unknown.
- Non-secret before/attempt/after/failure/recovery receipts and the restored
  filter screenshot are retained in the task-owned external adoption evidence.
  No API credential is stored in repository evidence.
- Material commit 5d5993eddbbdcb53fd406bc963b5b0abf70dfcf9 aligns render.yaml
  and its two exact assertions with the saved 300. Fresh native fetch, local refs,
  direct remote and GitHub agreed after the push. No complete service object or
  Blueprint sync was used.

Keep Uvicorn request cancellation at **25**, Blueprint Auto Sync **No**,
service auto-deploy **checksPass**, one instance and the existing plan.
No migration, environment replacement, worker, scaling or paid test is included.
300 seconds is the documented platform ceiling and a bounded mitigation, not
a guarantee that a full multi-stage request can drain. Research/translation
can each consume 270 seconds, later stages can queue, and cleanup takes time.
No fixed five-second cleanup margin is established. Forced termination still
requires durable execution/fee recovery.

The declaration's actual [CI 38371837744](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/38371837744)
completed successfully at **09:03:28 UTC** (job 115210460473). All required
backend/typing/CLI/frontend/extension checks ran and passed. Render then recorded
**Auto-Deploy at 09:03:33 UTC**, deployment dep-db6v7p8jo6nc7387v290, on that exact
commit. The new process logged application startup complete at **09:05:04 UTC**
and service Live at **09:05:07 UTC**. The public /health/ready endpoint returned
**204 at 09:05:37.9111225 UTC**. Render displayed EDT; those log times are converted
to UTC. This verifies the normal checksPass delivery path after filter restoration.

This is the first observed deployment after the saved setting, not a measurement
of a 300-second active drain. The inspected deployment log showed startup but
did not establish the outgoing process's shutdown duration. The post-restoration
API read above and an active-work/forced-termination test remain **NOT RUN**.
No paid workload was generated, no stored report was mutated, and no manual
deploy, Blueprint synchronization or additional configuration PATCH was used.
The unchanged lifecycle/cancellation/recovery tests below retain their bounded
offline scope; they do not prove universal crash recovery.

Recovery remains configuration-scoped. The recorded prior allowance is 30;
if a later failure requires restoring it, first establish supported update
semantics that preserve the five filters and obtain independent readback.
Do not blindly reuse the incident PATCH, bypass the rejected helper, sync the
whole Blueprint, or downgrade the database. Saved configuration and deployed
instance behavior remain distinct. Restore the repository declaration through
normal Git/CI only when the platform restoration is actually established.

## Shutdown lifecycle findings

| Boundary | Current implementation and bounded conclusion |
| --- | --- |
| New HTTP work | Uvicorn closes listeners/connections before request draining. Application readiness turns false and resource borrowing closes at lifespan shutdown. There is no proved global signal-time barrier for already queued in-process stages. |
| Undispatched model queue | Cooperative request cancellation sets the queue cancel event; short transactions cancel the ticket. Unknown commits are not retried. Durable ticket expiry remains the fallback after abrupt process loss. |
| Dispatched research/strategy/translation | Owned work is shielded and drained while the process survives. The initial-language continuation can outlive the HTTP request; it is not a persistent restart worker. Later admitted stages can exceed the platform window. |
| Fees and execution | Durable permits, response binding, terminal/unknown accounting and expiry/recovery are separate from local task cancellation. A released slot never proves fee settlement; recovery GETs do not recreate a report or model response. |
| Restart | Existing queue/idempotency/fencing and recovery tests cover no replay of an unknown commit or expired claim. This audit does not establish universal crash recovery or exactly-once behavior across every possible kill point. |
| Resource order | Borrowers drain before research clients and engines close. The added actual-Uvicorn shutdown path proves that cancellation does not close these resources under the synthetic in-flight model. New reads return 503 during the drain. |
| Background recovery | Normal shutdown stops/wakes/joins the owned worker before closing lookup/client and database resources. Its 30-second join can fail; the generic closer continues other cleanup after an error. A stalled worker could therefore outlive later resource closure. This unproved failure-path hazard needs a separate bounded investigation; no production duration or stall frequency was measured. |
| Images | Image work shares owned runtime/resource boundaries; durable saved bytes and claims remain separate. A process kill can interrupt acquisition; saved-read recovery is finite, not permission for unbounded provider retries. |

The earlier inference "a RuntimeError necessarily becomes HTTP 500" is false
for the inspected direct-research route: its outer handler maps unavailable
resources to 503. Readiness and drain mechanisms already exist and were reused.
No runtime behavior was changed beyond correcting a misleading comment.
A global drain coordinator or separate durable worker would require a distinct
design: freeze new stage admission, record handoff state, fence late workers,
and retain fee/report publication invariants. That redesign and active-load
SIGKILL testing are outside this bounded batch.

## Brand and repository-name assessment

GitHub About now exactly reads:
"Evidence-backed game market research with inspectable sources, multilingual reports, and saved research history. A controlled-access portfolio project."
Website is `https://gamemarketlens.com/`. The saved fields were independently
read back through the repository connector and a reopened UI dialog on October
13. Root README now uses GameMarketLens. Topics, visibility, integrations,
package names, environment keys, database identifiers and historical names were
not changed.

Do not rename the repository in this batch. A later rename to `gamemarketlens`
would improve the public entry but requires coordinated native remote updates
for every worktree/clone, Render's Git-provider/Blueprint association and fresh
CI/deploy verification. Inspect Actions reusable-workflow/action consumers,
badges, release/raw links and external integrations first.
[GitHub's rename documentation](https://docs.github.com/en/repositories/creating-and-managing-repositories/renaming-a-repository)
describes redirects for repository web/Git access but not redirects for calls
to an action hosted in the renamed repository. Do not rely on a redirect if
the old name is reused. The current Git remote, Render link and repository URL
remain unchanged. The current repository contains one Actions workflow using
pinned checkout/setup-python/setup-node actions; no repository-hosted action or
reusable-workflow reference was found in that workflow. Render visibly links
the existing repository and main branch. Current docs contain repository links;
rename redirects are not a substitute for updating maintained entry links,
remote URLs and provider bindings. External consumers, GitHub Apps/webhooks and
other clones were not inventoried. Recommend a separate rename window only
after that inventory; no rename is needed for the approved brand text.

<a id="rule-amendment-map"></a>

## Rule amendments and precise supersession

Only the following approved portions are superseded:
fixed two-push/status-correction delivery, mechanical per-edit ledger/acceptance
documents, duplicated entry receipts and unrelated default historical reading.
Safety/privacy/data/fee/authorization/truthfulness conditions remain binding.
The concrete clause replacements are:

1. AGENTS Approval gate, authority-and-approval's delivery envelope/sequences,
   and git-delivery's default path replace the fixed correction/second push
   with actual CI/deployment readback and meaningful optional evidence updates.
2. AGENTS Documentation maintenance and documentation-review's single-owner
   rules replace automatic per-edit records/ledger rows and repeated receipts.
   Milestone naming applies when a milestone is actually created.
3. Documentation-review's final audit replaces the fixed seven-file scan with
   affected guides/owners, preserving failed or omitted acceptance and the
   mandatory correction of contradictory current claims.
4. Browser acceptance adds impact-based batches and reuse of a still-confirmed
   zoom context. Required real 200%, keyboard/focus and narrow reflow triggers
   are unchanged; simulated width is still not real zoom.
5. original-entry-context is explicitly historical navigation. Its copied
   wording cannot create a second conflicting mandatory checklist.
6. The unchanged rules below retain their own applicability and exceptions;
   reference material is not silently elevated to a new gate, and mandatory
   modules are not collectively downgraded to recommendations.

| Rule owner | Applicable classification / retained duty |
| --- | --- |
| authority-and-approval | Mandatory scope, external authority and stop conditions; delivery envelope stays but no fixed second commit. |
| git-delivery | Mandatory native Git, one delivery path, FF and exact read-back; meaningful later evidence changes remain allowed. |
| documentation-review | Mandatory single-owner maintenance and relevant stale-state/link review; optional readability advice stays distinguishable. |
| privacy | Mandatory secret, private-input and truthful-evidence boundaries. |
| engineering | Mandatory when relevant to changed source/UI; no demand to reread unrelated presentation details for a docs edit. |
| product-scope | Mandatory product/status boundaries; recommendations are not approval or shipped capability. |
| verification-selection | Mandatory applicable test selection and actual-CI ownership; docs paths do not prove semantically harmless changes. |
| verification-failures | Mandatory failure preservation, serial heavy suites and bounded cost-first exceptions. |
| environment / python-authority | Mandatory when executing/configuring owned tools; Setup and exact interpreter remain required. |
| vitest-processes | Mandatory for Vitest execution, not unrelated Python/docs work. |
| browser-surfaces / browser-and-temp-verification | Mandatory for affected browser/temp work; batch actual layout checks without replacing required real zoom. |
| windows-exact-edits | Mandatory repository edit/encoding protocol and bounded contention rules. |
| git-network-recovery | Mandatory only upon native transport failure; no persistent network repair. |
| milestone-and-paths | Mandatory for relevant filenames/numbering, not a requirement to create a milestone. |
| repository-sources | Mandatory when repository-source fallback is needed. |
| baseline-pointers / phase-pointers | Navigation to current facts and relevant historical relationships; history grants no new authority. |
| original-entry-context | Historical entry context; active rules have named owners and later explicit supersession. |

## Offline verification and delivery boundary

The October 13 declaration follow-up passed **451 focused tests** with the
canonical pytest options: CI contract, Render entry, both installed-Uvicorn/
lifespan shutdown paths and saved-history resource draining. Ruff format/check
passed both changed test files. No lifecycle code changed, so the broader
maintenance cancellation/queue/recovery evidence below remains applicable.
Complete typing/backend/frontend/CLI acceptance belongs to this material CI;
no new UI zoom, PostgreSQL migration or paid workload is required for this
declaration change.

The first attempt failed fixture setup because its new basetemp parent was
absent. Creating that task-owned parent resolved the preparation error.
An intermediate successful run cleared addopts for verbosity, also enabling
pytest cache; it is excluded from canonical acceptance. The final run retained
the repository's no-cache option and passed 451 in 4.39 seconds. Neither test
assertions nor timeout/worker policy changed. Initial sandboxed Git status/diff
could not treat the external active checkout as a worktree; normal reviewed
execution in that same checkout succeeded without moving its drafts.

- The revised shutdown integration test passed both paths: normal lifespan
  draining and the installed Uvicorn Server.shutdown cancellation path. A
  blocked synthetic model retains its resources until completion, new reads
  return 503, and request cancellation remains cancellation.
- Thirteen adjacent suites passed: Render entry/readiness and CI contract,
  README/demo identity boundaries, research queue cancellation, model queue,
  report continuations, automatic recovery/lifecycle, history runtime, source
  scheduler/durable scheduler and source acquisition. No live provider or
  production database was used. Complete backend/dual-platform typing and
  guarded CLI remain owned by actual material CI.
- Ruff check and format passed for both changed Python files. Focused mypy
  passed five source/test owners after correcting the selected import closure;
  the initial two-file invocation could not resolve an existing test helper.
  No runtime assertion, retry policy, timeout or worker count was weakened.
- GitHub branding was saved and independently read back. Feature navigation
  and retained-code candidates were checked against current registration and
  call sites; this is not live acceptance of dormant B.
- Final README/demo/CI-contract verification passed 400 tests after the entry
  edits. Git diff --check passed. The changed Markdown and its known repository
  inbound links have no new missing path/anchor. One inherited missing anchor
  remains: documentation-reorganization.md points at the already-absent
  PROJECT_HANDOFF.md#current-slice-and-delivery; this batch does not expand into
  historical link repair.
- Material maintenance commit cfd3d8f518d2a9e21edf29f418916d6a4af6fa21 passed
  [actual CI 38362161510](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/38362161510/job/115178668497)
  at 07:31:32 UTC on October 13. Full backend pytest: 13,538 passed and two
  configured skips; both complete typing targets passed 1,163 source files;
  guarded CLI passed two paths with zero provider calls. The backend-only
  classifier correctly skipped frontend/extension gates; no product UI changed.
  Render [dep-db6tsm4s728c739ag56g](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-db6tsm4s728c739ag56g)
  identifies that exact SHA, Auto-Deploy at 07:31:36 UTC and Live at 07:33:16 UTC.
  No manual deploy or Blueprint sync triggered it. The subsequent field-scoped
  proposal clarification contains documentation only; its eventual push/CI
  must still be independently checked and must not be preclaimed here.

Preparation failures are retained: guessed filenames/Windows wildcard reads,
a browser navigation timeout followed by successful state read, an overlong
handoff-edit command rejected before execution, and overly strict edit-helper
postconditions when an inserted heading retained its old substring. Smaller
literal edits and independent complete diff/readback checks confirmed the
intended bytes; no failed command was relabeled as a test pass.

No product layout changed, so no new zoom/keyboard/reflow acceptance is required.
No new isolated PostgreSQL migration run, paid call or active-load SIGKILL test
was performed. Existing bounded migration/reader evidence is retained at its
owner. Task-owned external test/proof artifacts remain available; nonessential
cleanup was not performed. The later shutdown receipt records the saved setting
and recovery; deployment and active-work acceptance are separate observations.
