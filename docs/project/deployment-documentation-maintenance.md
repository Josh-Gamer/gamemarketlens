# Deployment, documentation and brand maintenance

Role: current operations guide plus dated October 13, 2026 maintenance evidence.
Current configuration instructions are under
[independent Render management](#independent-render-configuration--current);
[shutdown findings](#shutdown-lifecycle-findings) and
[resource assessment](#resource-assessment--october18) distinguish current
observations from the older offline measurements and untested risks.
Earlier observations below are history, not a second current configuration.
The [runtime baseline](runtime-baseline.md) owns adopted production facts.

## Resource assessment — October18

Current scope: measure the adopted compute plan and propose changes from evidence;
this is not a completed hosted capacity or optimization acceptance. The
[runtime baseline](runtime-baseline.md#hosting-and-cost) owns the independently
observed plan/instance values. Dashboard Metrics on the same service exposed a
2 GB memory limit, 1 CPU limit and 29 requests in its selected 30-minute window
around 17:24 UTC. These UI observations establish neither a workload peak nor a
latency distribution. Response-time percentiles and autoscaling remain gated by
workspace Pro; no purchase, instance change or configuration write was made.

The default remains one PDF render per process, a 192 MiB render-child address-space
limit on Linux (RLIMIT_AS, not RSS), 12-second rendering and a 24-second
image-preparation/export budget. Linux CPU allowance is 15 seconds; up to three
bounded images are prepared. The [capacity record](queue-fairness-capacity.md) owns
the measured, opt-in deadline candidate and its separate adoption/recovery boundary.
A compute upgrade does not implicitly change these limits. The October 13 Windows figures below and the
later successful saved-report exports are useful regressions, not measurements
of overlapping research and PDF load on this Linux service.

Read-only Shell sampling around18:00–18:06 UTC on instance z7tpd (dd23c712)
confirmed Debian12/Python3.13.11, cgroup CPU100000/100000 and memory2147483648
bytes. Current memory was300929024bytes; cumulative instance peak368697344bytes;
OOM/max events were zero. The Python process reported296216KiB RSS. These are
low-load observations, not a workload-attributed peak or throughput test. A
metadata probe initially failed because of shell quoting; its corrected read
succeeded. No credentials, environment values or process arguments were read.
The shell was exited before the later automatic deployment.

The separately approved one-time Linux setup completed on October18. Native Git
archive supplied only tracked backend files at4fca9d83; the unchanged dependency
manifest was built on official Python3.13.11-slim-bookworm. The seven observed
Render versions were constrained: SQLAlchemy2.0.55, FastAPI0.146.0, httpx0.28.1,
Pydantic2.13.5, ReportLab5.0.1, Pillow12.3.0 and Uvicorn0.54.0. Other resolved
packages have a recorded inventory, not a claim of full production equality.
No build failure, dependency repair, host/WSL setting or production change occurred.

Base digest: sha256:20080e807bfc404f8450b185cf0fc95d553462673598549613735f70a5b4d5d0.
Measured image ID: sha256:43ce58ef22422ae84d6bb1d8e6421be5522c1cc24dd6f42ea99e841649c6d282.
Each fresh unprivileged container independently reported CPU100000/100000,
2GiB memory, zero additional swap, PID cap128 and no network. Capabilities were
dropped; no credentials, home directory or Docker socket was mounted. PID/network
containment is local test configuration, not an observation of Render settings.
A read-only bind supplied the new measurement probe; production modules remained
the archived4fca9d83 bytes. Synthetic PDFs/results were written only to task output.

### Local Linux renderer results

The new publication_capacity_probe runs the real PdfEngine with unchanged limits.
Each case used three original synthetic2.1-megapixel images, about2.34MiB total.
Input preparation precedes the timer: these are render/export measurements, not
image-download, full HTTP, database, model or production-load measurements.

| Synthetic case | Characters / pages | Elapsed seconds | Sampled parent / child peak RSS MiB | Result |
| --- | --- | --- | --- | --- |
| Representative | 29,818 /26 | 4.326 | 212.1 /138.0 | Rendered |
| Large English | 93,813 /43 | 2.886 | 213.2 /138.3 | Rendered |
| Large Simplified Chinese | 93,816 /59 | 2.805 | 213.9 /138.4 | Rendered |
| Large Traditional Chinese | 93,816 /59 | 2.681 | 213.0 /138.2 | Rendered |
| Canonical character limit | 300,000 /94 | 3.532 | 212.5 /138.7 | Rendered |
| Large Chinese, cancel after0.3s | No PDF released | 0.317 | 213.7 /30.0 | Expected PdfCancelled; child exited |

The cancellation peaks are retained in the raw measurement; do not compare them
with successful exports as a capacity improvement. Across successful cases the
simultaneous process RSS sum was350.1–352.4MiB; shared pages can be counted twice.
Container lifetime peaks were313.9–426.9MiB and include preparation/cache effects,
so they are not render-attributed peaks. Sampling at10ms can miss brief peaks;
CPU samples are lower bounds. All cases ended with no observed child left running,
zero process-read errors and no cgroup OOM/max event. Five successful samples do
not establish percentiles, stable throughput or a reliable user-count limit.

The initial representative probe used the older fixture helper. Later cases fixed
the export timestamp but retained fixture-generated identity variation; each
input/output hash is recorded. They are bounded stress cases, not identical-input
speed comparisons or real translation/readability acceptance. Parameter comparisons
must reuse one frozen synthetic input rather than assume regenerated hashes match.
Three existing Linux regressions also passed in3.61s: one shared immediate PDF
lease, actual worker success/timeout cleanup and cancellation without a released
private result or remaining child. Five probe tests, focused four-file strict
typing and Ruff/format passed locally. Initial import-root/type/format feedback
was corrected without weakening assertions or installing dependencies. Commit
`34f6423db04b02a3c097165b60566ffa20bef13c` passed actual
[CI854](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/39155914382)
in 11m8s. Render automatically deployed the same commit as
`dep-dbahejp42hec73dkm3r0` (Live, 1m59s), retaining service
`srv-daj0dkm7bikc73aac6g0`. The independent HTTPS readiness read at
2026-10-18T19:04:04.8063915Z returned 204 with `Cache-Control: no-store`.
No configuration change or forced deployment was performed.

Task-local evidence is under gml-capacity-ui-f3c93722-34fb-4c54-805f-70460b6849c5:
linux-setup/smoke-result.json and linux-results/*/measurement.json preserve versions,
limits, input/output hashes and resource counters; adjacent command receipts bind
image/probe hashes and exits. No private report or provider response is included.
These October18 standalone results did not justify higher PDF limits. The later
[matched overlap and rollout recommendation](queue-fairness-capacity.md#acceptance-rollout-and-restoration)
supports explicitly adopting a 16-second render deadline after approval; hosted
validation is still required. The standalone checks alone do not close that gate.

The subsequent task-Linux HTTP/PostgreSQL overlap, sustained arrivals and
20/50/100-owner checks are maintained in that capacity record. Their remaining
hosted calibration must include actual image preparation, research and saved reads;
local measurements and preloaded images cannot substitute for it.

Windows and local Linux results establish correctness and relative resource
changes, not hosted capacity. Calibrate matching cases against scoped Render
observations; do not multiply throughput by CPU/RAM ratios or extrapolate one
185-second report into a latency distribution. A temporary same-plan Render
ephemeral instance is an optional billed calibration route, not yet approved.
No new paid research/source collection or production stress window is open.
Measure DB/source/model waits independently. Keep one worker/instance, current
pools, private no-store and time/fee/session protections until evidence and
separate production approval justify a specific adjustment.

A larger PDF memory/time limit is only a candidate if a valid bounded report
actually reaches the present limit; a second renderer or worker is not presumed
beneficial on one CPU. Compare responsiveness and headroom, not just render speed.
The [product queue proposal](queue-fairness-capacity.md#product-queue-proposal--october18)
owns admission, fairness, restoration and the remaining acceptance plan. It is
not a measured maximum user count. Hosted overlap, peak resource use and a
before/after optimization result remain **NOT VERIFIED**; this item stays partial.

## Baseline and independent B checkpoint

The initial native/connector baseline was d3cc257bff10f7d4f8006391519650565f45e564.
The [B publication checkpoint](competition-product-integration.md#b-collection-publication-checkpoint--october-13-2026-utc)
reached safe delivery at 7f853b1b; candidate SQL remains inactive and product
orchestration/UI/PDF/successor adoption remain open. Its record owns B evidence.
Other strategic drafts were untouched. Code rollback must remain compatible
with adopted SC30 and retained liabilities; this review performs no schema read.

## Bounded document disposition

This was the first maintenance batch, not a completed library-wide review.
The [later scope decision](documentation-reorganization.md#current-systematic-review)
retains the partial census and delivered cleanup; the user ended exhaustive
review in favor of product clarity and task/code navigation. Original prose
remains in Git at 7f853b1b; no new full archive copy was created.

### Actual file consolidation at 7f853b1b

| Material | Completed disposition and retained evidence |
| --- | --- |
| artwork-loading-alignment.md | Deleted into [reader/language](library-reader-language.md#october12-artwork-loading-alignment): 40 tests, browser matrix, three screenshot hashes, preparation failures, commit/CI/deploy and hosted-read scope. Ledger caller updated. |
| popup-library-layout.md | Deleted into [cover thumbnails](library-cover-thumbnails.md#october2-popup-and-cover-layout): historical dimensions, tests/CI/deploy, four hashes, real200% NOT VERIFIED, denied extension action, unknown404 references, Chrome/Edge differences. Ledger/extension/handoff callers updated. |
| retention-concept-layout.md | Deleted into [interface preferences](gamemarketlens-interface-preferences.md#october9-retention-card-and-homepage-note): rejected balancing trial, accepted trilingual layout, tests/browser checks, three hashes, failure and CI/deploy. Ledger caller updated. |
| research-experience-backlog.md | 740→432 lines: repeated items1–28 replaced by a linked historical index. Cancelled batches, missing captures, unknown images, failures and unique SC3/SC4 backup/restore tail remain; item29/30 anchors survive. |
| AGENTS and Python rules | AGENTS core81/full192 lines, 15,755 characters versus245/19,873; all52 compatibility IDs/destinations remain, three known callers point to owners. Python147→56 lines; Python/Vitest/failure total359→313. Exact applicability changes are in the amendment map below. |
| README, handoff and docs index | Entry-only pass: README182→123, AGENTS231→245, handoff2698→129, index44→32; combined3155→529 lines. Handoff209,558→11,708 bytes. These are historical pass metrics, not current/full-library totals. |

Docs Markdown fell445→442. All10 merged screenshot hashes remain; no test/tool
used the three deleted files as fixed proof input. No screenshot, receipt,
backup, provider response or private retained object was deleted.
Current facts now have single owners instead of duplicated entry receipts.

Large language, administration, image, source and access topics were **not
section-reviewed** in that bounded pass. Their unique evidence barred wholesale
deletion, but did not prove every paragraph needed retention. Historical
inventories, rule mappings, frozen archives, recovery manuals and unknown
external links likewise remain candidates for evidence-aware review. No code,
migration, API or retained-data reader was deleted.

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

Historical pre-write audit, October13: repository/main, gmi-portfolio/Python,
0.5c-512mb, one instance/autoscaling off, build/start/health, checksPass and five
ignored paths matched the declared values. Pre-deploy was blank, region Oregon
and maintenance disabled. Deploy logs confirmed Node24.21.0; Python/CA overrides
and shutdown were then unconfirmed, not mismatches. YAML declared30seconds;
Blueprint Auto Sync No meant committing YAML did not apply it. No setting changed.

The shutdown receipt and subsequent name/sync reads supersede those initial
unknowns. Private sync:false mode/ingress values were never claimed verified.
Use [independent management](#independent-render-configuration--current) for the
current process; the old paused association is no longer active.

One independently observed delivery established the earlier checksPass sequence:
d3cc257bff10f7d4f8006391519650565f45e564
[CI115161715988](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38356873685/job/115161715988)
passed06:38:09 UTC;
[Auto-Deploy dep-db6t3lvavr4c73bq03rg](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-db6t3lvavr4c73bq03rg)
started06:38:15 and logged Live06:39:43 UTC (converted from Dashboard EDT).
This was one actual sequence, not a guarantee of future deployments.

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

## Offline resource supplement — October 13

This is a bounded resource review at 7f853b1b, not production capacity acceptance.
The existing single-render lease in [PdfEngine](../../backend/src/game_market_intel/publication/engine.py)
rejects a second export immediately rather than queuing it. The BFF prepares
assets under that lease and rechecks authorization before release. One child
per process renders with a192MiB process limit, 12-second render timeout and
bounded cancellation/kill cleanup; Linux also limits CPU to15seconds. The
24-second preparation budget and Uvicorn25seconds are separate clocks.

Image inputs are bounded to3MiB each,8MiB total and2.1million decoded pixels
per image. RGB pixel storage alone can approach6.3MB per image before decoder,
Python, copies and PDF buffers. JSON/base64 transport adds another copy and
encoding overhead. Preparation caches at most eight single-image presentations
and admits at most two active acquisitions. These local bounds are not a global
service-memory reservation shared with the two model execution slots.

The existing offline publication_limits verifier exercised one strict1MiB
canonical input,300,000 publication characters and three seeded original
2.1-million-pixel images. Current Windows/Python3.13.11 measurement, sampled
every10ms: parent peak198,533,120bytes; child-tree peak154,415,104bytes; parent
increment11,259,904bytes; render3.3347seconds;94pages; PDF2,849,548bytes.
Image bytes were818,725 /817,860 /818,315. PDF SHA256:
e54ea9d8173e66b263fe6911dd2de1824a000781269901f82978b866b67895c6.
The synthetic PDF and measurements.json remain in the task-owned external
maintenance-resource-20261013 directory. The [earlier maximum-input result](reader-facing-research-pdf.md#isolated-synthetic-final-files)
remains separately dated, not overwritten.

This measurement includes renderer font work and image decoding, but no live
BFF baseline, concurrent research/translation, background recovery or Linux
cgroup behavior. Peaks are independently sampled, not a simultaneous sum or
a proved worst-case ceiling. Browser font shards live in the browser; PDF fonts
are loaded by the child. The192MiB child bound does not cap the parent or full
service. The existing512MiB plan may have limited headroom under overlapping
work; no production OOM, safe concurrency or required upgrade is proved here.

The focused PDF resource test passed real synthetic three-image export plus
immediate409 pdf_busy and an available session read while the first export was
held. CI/Render entry, README/demo identity boundaries, publication limits/assets
and application-resource tests passed in the same seven-file focused selection.
No runtime timeout, assertion or worker policy changed. Existing shutdown and
source/model cancellation tests are reused for unchanged code.

Next decision if measured production pressure emerges: add a shared bounded
memory/admission budget or isolate PDF work, with explicit throughput/latency,
512MiB cost and rollback comparison. A paid plan change or independent worker
needs separate approval. Active-load shutdown, overlap capacity, arbitrary
font/language worst cases and forced termination remain NOT RUN. The recovery
worker join hazard above remains open; this resource sample does not resolve it.

## Brand and repository-name assessment
GitHub About now exactly reads:
"Evidence-backed game market research with inspectable sources, multilingual reports, and saved research history. A controlled-access portfolio project."
Website is `https://gamemarketlens.com/`. The saved fields were independently
read back through the repository connector and a reopened UI dialog on October
13. Root README now uses GameMarketLens. Topics, visibility, integrations,
package names, environment keys, database identifiers and historical names were
not changed.

### Authorized rename preflight — October 13

The user replaced assessment-only scope with Josh-Gamer/gamemarketlens.
Preflight found the target API404 and admin/push access to the same private
repository1276786507/main7f853b1b. No repository webhooks or GitHub Pages were
enabled; installed Apps were Render, Vercel, ChatGPT Codex Connector, Claude and
Cursor. Installation did not prove an active Vercel deployment. Pinned Actions
had no maintained old-slug hosted-action/badge dependency; unknown external
clones/integrations remained outside the audit.

Shared origin belongs to other worktrees. With extensions.worktreeConfig already
enabled, only the task's gamemarketlens remote and current links changed.
Appending a second origin URL would not isolate pushes:
[Git's URL rules](https://git-scm.com/docs/git-config#Documentation/git-config.txt-remoteurl).
Local directories, packages, database identities and App permissions stayed intact.

Recovery: stop on failed name/integration checks; rename the same repository
back only if the old name is available, reverse only task-owned links/remotes,
and use a compatible forward code correction after delivery. Never create a
replacement repo, force-push, downgrade data or blindly resume Blueprint sync.
A needed Render connection write requires its own field-level approval/readback.
[GitHub redirects](https://docs.github.com/en/repositories/creating-and-managing-repositories/renaming-a-repository)
exclude hosted-action calls and project-site URLs.

### GitHub rename execution

GitHub Settings accepted the name. Connector readback preserved repository ID,
owner, visibility, branch, permissions and About/Website. New-URL native fetch/
ls-remote agreed with all local authority refs at
7f853b1b5332f046cb17e4ebb0f8704907902322. Render service and then-paused Blueprint
links automatically followed the new repo/main without a write; checksPass and
filters remained. Shared origin was unchanged.
[Actual new-name CI and Auto-Deploy](#blueprint-resource-repair--one-sync-attempted-unresolved)
subsequently proved delivery beyond a redirect. Historical commit links remain.

### Production name adoption and remaining Blueprint discrepancy

The user independently approved these two exact fields and their readback:
Render service Name and Neon Project name, both gmi-portfolio → gamemarketlens.
During this name-only step, only the two Dashboard name forms were saved.
No sync, replacement resource, database operation, account change or new paid
workload was performed; the later separately approved sync is recorded below.

For Render service srv-daj0dkm7bikc73aac6g0, the read-only API baseline at
**10:48:43.5893112 UTC** and independent readback at **10:49:55.9169820 UTC**
matched on every selected field except Name. Shutdown remained300seconds,
checksPass stayed enabled, ignored paths retained the exact five exclusions,
included paths stayed empty, plan0.5c-512mb/one instance/Oregon/Python and
build/start/health commands were unchanged. This also closes the missing
post-filter-restoration shutdown API read noted in the earlier receipt.
The helper issued GET only, kept the credential in memory and disposed it on exit.

Reloaded Dashboard showed gamemarketlens on the same service. Its default URL
remained gmi-portfolio.onrender.com, internal address gmi-portfolio:10000, and
custom domains gamemarketlens.com/www.gamemarketlens.com. The repository/main
association remained Josh-Gamer/gamemarketlens. No default-domain migration ran.
The matching render.yaml declaration changes only service name; no fromService
reference exists there. Custom/www homes and /login returned200; custom/default
readiness returned204. The shell response adapter did not expose a final
redirect host, so those statuses do not prove the complete hosted login flow.

**Blueprint resource mapping is NOT VERIFIED.** The service retains its
Blueprint-managed link to exs-dairu8p5efls73en668g, but that Blueprint's Resources
page showed no resources. An independent Blueprint GET at
**10:54:28.1787813 UTC** confirmed resources=[], status=paused, autoSync=false,
new repository/main and render.yaml path. Last sync remains
2026-09-25T09:20:02.655542Z; its historical detail shows updates to gmi-portfolio.
No pre-rename resource-list snapshot was captured, so this is not proof that the
rename caused detachment. Service configuration readback passed, but the
conflicting mapping observations prevent claiming full association acceptance.
At that observation, configuration writes stopped without a sync or reattachment.
The later separately approved sync and actual CI-gated deployment are recorded
below; neither healthy service access nor a deployment repairs this discrepancy.

Neon General settings were reloaded after saving Project name; they show
gamemarketlens on unchanged project spring-water-72485860. Overview readback
retains production branch br-square-heart-armkku0s, one database/compute,
AWS us-west-2, PostgreSQL18, Launch plan,0.25–1CU and7-day restore history.
No SQL, connection string, role, database or endpoint was read or modified.
Auth0 read-only Dashboard verification found main Regular Web Application and
tenant Friendly Name already **GameMarketLens**; no repeat write was needed.
Tenant/application identities, connections, callbacks and internal apps remain.

Name recovery is field-scoped: restore the affected Name to gmi-portfolio on
the same resource only if proved necessary, and restore its YAML declaration
through normal Git/CI. Stop on a failed mutation or recovery. Non-secret
before/after/comparison receipts and screenshots remain under task-owned
repository-rename.

<a id="blueprint-resource-repair--prepared-not-applied"></a>

### Blueprint resource repair — one sync attempted, unresolved

**Historical failed attempt; superseded operationally by independent management
below, not reclassified as successful repair.** No pre-rename resource-list
snapshot exists, so rename causation remains unknown. Public
[Blueprint API](https://api-docs.render.com/reference/update-blueprint) offers no
resources-array/association-only write; the
[existing-resource procedure](https://render.com/docs/infrastructure-as-code#adding-an-existing-resource)
uses sync. Auto Sync No still permits manual sync and did not explain resources=[].

Name-only declaration d9a00a6091fdfbd8582c8bcb71d62161b3e981b0 passed native new-URL
delivery and [CI38387990328](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38387990328)
at11:19:52 UTC: backend13,553/two configured skips, both typing targets1,165 files,
frontend1,582/133, extension162/15, CLI and builds.
[dep-db717oeq1p3s73erjhv0](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-db717oeq1p3s73erjhv0)
automatically started11:20:01 and was Live11:21:28 UTC on that SHA.

| Observation, October13 UTC | Result |
| --- | --- |
| API11:19:19.1536361Z preflight | Eleven service fields matched YAML, including300seconds, checksPass and filters; Blueprint resources=[], autoSync=false. Dashboard independently confirmed Node24.21.0, Python3.13.11 and CA path, then hid them. Private/unlisted values remained unmanaged/unread. |
| One separately approved agent Manual sync after Live | Loading then no plan/new sync entry. Creation/deletion/unapproved drift would have stopped the attempt; none was observed. |
| API11:24:21.5051189Z | resources=[]; lastSync2026-09-25T09:20:02.655542Z, paused/autoSync=false; all selected service settings unchanged. No new sync ID or successful repair. |
| Later user actions | Another reported manual click still showed four historical syncs/no new deploy. User renamed the same Blueprint to gamemarketlens; repo/main/YAML/paused bindings remained. These were not additional agent sync attempts. |

The initial read-only helper creation/launch was policy-rejected. After explicit
user retry and reviewed permissions, an allowlisted GET helper ran with hidden
key input, saved only non-secret comparison receipts and disposed the key.
No rejected command was disguised. Evidence remains in repository-rename.
The user declined external support contact; no message was sent. The subsequent
two-route authorization replaced deferral, preserving this failed observation.

### Independent Render configuration — current

On October13 the user authorized either verified re-management of the original
service or independent Dashboard/API configuration. New-Blueprint preview for
Josh-Gamer/gamemarketlens, main, default render.yaml reported that the file was
found but had an issue. It supplied no resource change list or original-service
binding to verify. Deploy Blueprint was never submitted; no replacement or
second service was created. The
[official replication flow](https://render.com/docs/infrastructure-as-code#replicating-a-blueprint)
can create independently suffixed resources, so a name match alone was insufficient.
The unsafe/unverifiable route was stopped without repeated deployment attempts.

The chosen route is **independent configuration management**. Preflight retained
service srv-daj0dkm7bikc73aac6g0, its repository/main, plan, commands, health path,
five filters and checksPass; the original Blueprint was paused. The only mutation
was one Disconnect Blueprint on exs-dairu8p5efls73en668g. The confirmation stated
that the YAML and managed resources would remain and could be connected later,
consistent with the [official resource-retention rule](https://render.com/docs/infrastructure-as-code#deleting-resources).
Recovery planning allowed Cancel before submission; afterward, stop on unexpected
service changes and restore only affected recorded fields. Reconnecting requires
a reviewed original-ID-only preview, never a blind sync or replacement service.

Independent reload at approximately11:56 UTC showed no Blueprint instances and
removed the service's Blueprint-managed badge. The original service remained
Live on the same ID, repository/main, Python runtime, Oregon and0.5c-512mb plan.
Exact DOM readback preserved name, build/start commands, /health/ready,
After CI Checks Pass and all five ignored paths. The current service URL remained
gamemarketlens.com. No service delete/recreate, plan, database, account, domain,
business policy, model/provider request or whole-file sync was executed.

Dashboard/API now own online configuration. render.yaml is a checked rebuilding
reference; it does **not** automatically drive production settings. It omits
private values and some separately managed fields, so it is not a credential
backup or an unattended recreation procedure. No active Blueprint can auto-sync.
For each future approved configuration change: read the original affected fields,
compare the exact proposed difference, prepare field-level restoration, apply
only the approved change, and independently read back it and coupled fields.
Preserve checksPass and the build filters; never reuse the earlier PATCH that
cleared filters. Service/DB identity and unapproved fields stay outside the write.

The 300-second shutdown API evidence remains the 11:24:21 read above; Dashboard
does not expose it and no new post-disconnect API read is claimed. The disconnect
changed management association only. Non-secret confirmation, preview failure,
retained-service screenshots and field readback remain under repository-rename.
After disconnect, the homepage returned 200 at 11:57:22.1525254 UTC; readiness
returned 204 on the custom domain at 11:57:28.8566612 and the original default
domain at 11:57:35.4257537. These reads do not establish active-work shutdown or
new business acceptance.

After CI passed, Render automatically started
[dep-db71ugp42hec73f4e1g0](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-db71ugp42hec73f4e1g0)
at 12:08:35 UTC for exact commit7f910468b0270f3cc33d156d6ef159391c036e1b.
Independent deploy-detail readback showed Auto-Deploy, Deploy succeeded/Live and
duration1m39s. HTTPS readiness returned204 with zero bytes at12:10:25.3266505 UTC.
No manual deploy or new sync triggered it. This verifies the retained repository,
main branch and checksPass deployment path after disconnection.

The follow-up changes only five existing Markdown owners. Exact-worktree
preflight and453 focused tests passed; all five changed files passed relative
link/anchor checks. The old browser tab lost its debugger connection during
readback; a fresh same-profile read-only tab recovered access without login,
settings writes or retries of the Disconnect operation. Screenshot evidence is
independent-auto-deploy-live.jpg in the same external proof directory.
This configuration-management outcome closes the two-route Blueprint task;
it does not establish a cause for the former resources=[] platform anomaly.

### GitHub deployment display — October 13, 2026

This is a bounded platform observation, not a runtime adoption. REST readback
identified Render as the app behind both `main - gmi-portfolio` and
`main - gamemarketlens`; their deployment log URLs bind the same original
service srv-daj0dkm7bikc73aac6g0. These are renamed-service history, not two
running services. At the read, GitHub had 535 deployment records.

The authorized metadata change added inactive status19708138198 to the latest
old-environment deployment7035496643 (7f853b1b). GitHub's API timestamp is
2026-10-13T14:49:39Z. Independent REST readback preserved its SHA and prior
statuses; the repository sidebar then displayed the old environment as inactive.
No history or environment was deleted; older individual statuses were untouched.
No extra Render deployment or Actions run was observed after this status change.

Code delivery and GitHub deployment reporting are separate evidence:
[ea8d2cd7](https://github.com/Josh-Gamer/gamemarketlens/commit/ea8d2cd740047b055d9ef1cf3f548b1290a574aa)
exists on main, [CI38413156170](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38413156170)
passed, and Render Auto-Deploy
[dep-db744t2jnfac73ejp1s0](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-db744t2jnfac73ejp1s0)
was independently Live. Custom-domain readiness returned204 at14:45:08.8768836Z.
However, GitHub's latest new-environment record remained deployment7037060622,
d9a00a60, success19697109882, with the old onrender.com environment URL.
The missing newer records' cause is **unresolved**, not proven to be renaming,
Blueprint disconnection or a failed application deployment.

No supported persistent environment-URL override was found in the reviewed
Render Dashboard or [Git-provider documentation](https://render.com/docs/git-provider).
README/About retain the formal website. The existing environment is present;
creating another would not backfill records. A
[deployment creation emits an event](https://docs.github.com/en/rest/deployments/deployments)
that external apps can consume; Render and Vercel list that subscription.
Without proof that no deployment would be triggered, no replacement record was
created and no older SHA was relabeled. Current-record freshness and a stable
custom-domain URL remain unverified. Normal deployments ec3b797e and 49d84a1e
were independently Live; the final bounded check after 49d84a1e at 16:25 UTC still
showed 535 GitHub records and the same d9a00a60 latest entry. Per the user's latest
scope, stop investigating this display-only discrepancy and continue B. No
further reporting probe, forced deployment, rebinding or automation is scheduled.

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
6. AGENTS replaces its unconditional three-entry reading sequence with common
   boundaries, continuation-specific handoff and task-triggered owner modules.
   Privacy, custody and historical records still apply when their risks arise.
7. Python-authority's frontend execution rules move to the existing Vitest owner;
   its platform-failure paragraph moves to verification-failures. Python-only
   work no longer reads an unrelated frontend checklist. Operative conditions
   remain; frozen history retains the old timing evidence without a second rule.
8. Other owners retain their applicability and exceptions. Reference material
   is not elevated to a gate; mandatory modules are not collectively downgraded.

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

Dated acceptance below is reused only for unchanged code. Local feedback is
distinct from complete CI; documentation changes do not refresh production proof.

| Material / scope | Observed result |
| --- | --- |
| Initial shutdown review | Installed-Uvicorn and normal lifespan paths passed: synthetic dispatched model retains resources, new reads return503, cancellation remains cancellation. Thirteen adjacent suites covered readiness/CI, README/demo, queues, continuations, recovery, history and sources. Ruff passed two changed files; focused mypy passed five owners. |
| cfd3d8f518d2a9e21edf29f418916d6a4af6fa21 | [CI38362161510/job115178668497](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38362161510/job/115178668497) passed07:31:32 UTC: backend13,538/two skips, both typing targets1,163 files, two zero-provider CLI paths. Backend classification skipped frontend/extension correctly. [Auto-Deploy dep-db6tsm4s728c739ag56g](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-db6tsm4s728c739ag56g) started07:31:36, Live07:33:16 UTC. |
| Shutdown declaration follow-up | 451 canonical focused tests passed in4.39s: CI/Render entry, both shutdown paths and saved-history draining; Ruff passed both changed tests. Lifecycle implementation unchanged. Its complete CI/deploy is in the shutdown receipt. |
| Entry and consolidation feedback | Earlier README/demo/CI selection400 passed; final d9a00a60 plus documentation selection453 passed. 24 changed Markdown files had no new relative-link/anchor defects; all52 AGENTS IDs and10 merged screenshot hashes remained. |
| 7f910468b0270f3cc33d156d6ef159391c036e1b | [CI38393151285/job115281654629](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38393151285) final check passed12:08:26 UTC. Backend13,553/two configured skips; Linux/win32 typing1,165 files each; frontend1,582 tests/133 files; extension162/15; both guarded CLI paths and builds. Subsequent Auto-Deploy is in the independent-management receipt. |

Preparation failures are retained, not reclassified as passes:

- Missing basetemp parent caused fixture setup failure; after creating the
  task-owned parent the canonical451 passed. An intermediate run cleared
  addopts/enabled pytest cache and is excluded from acceptance.
- Two-file typing could not resolve an existing test helper; the five-owner
  closure passed. Wrong distribution and unit-vs-integration test paths were
  corrected (the latter initially ran zero tests); no dependency repair.
- Guessed filenames/Windows wildcards, pre-execution JavaScript quoting failure,
  navigation timeout and lost debugger connection required corrected reads.
  An overlong edit command was rejected before execution; smaller literal edits
  and complete readback/diff verified intended bytes. Strict substring
  postconditions and a trailing blank line were corrected, not suppressed.
- Sandboxed Git could not recognize the external checkout; reviewed execution
  in the same checkout succeeded without moving drafts. No assertion, timeout,
  worker count, permission protection or provider isolation was weakened.

The inherited documentation-reorganization link to the removed handoff anchor
was unresolved in that earlier pass; its historical delivery link is corrected
by the subsequent systematic review. Git history preserves the original failure.
No new layout/download acceptance, isolated migration, paid workload,
active-load SIGKILL or production overlap-capacity test ran. External evidence
and task artifacts remain retained. The worker-join hazard and other untested
limits above remain open; no blanket shutdown or recovery guarantee is claimed.
