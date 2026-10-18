# Research queue and capacity

Current proposal and bounded observations appear first. The dated SC21 record
below remains historical evidence, not current production capacity acceptance.

## Product queue proposal — October18

**Proposed, not implemented or adopted.** Starting pushed main 52510cab;
[runtime baseline](runtime-baseline.md#hosting-and-cost) owns the adopted compute
plan. The user's later October 18 instruction requests measurements and bounded
queue implementation for public multi-user scenarios; 20 users is an example,
not a fixed product ceiling. The candidate values below are comparison points,
not approved production limits. Measure bursts of 20/50/100 accounts and sustained
arrivals before freezing capacity. Production migration, permissions and limits
still need an exact independently approved window. Public registration and current
account/model/source protections remain unchanged. No new worker service or paid
subscription is proposed.

### Current constraints and measured gap

| Layer | Current code / consequence |
| --- | --- |
| HTTP entry | BffResearchAdmission accepts10 generation starts/60s, at most15 active entry leases, one per owner and3 new starts/owner/60s. These are process-local. |
| Product ownership | BffProductRuntime durably records request identity/status, but awaits the operation in the original HTTP request. Replays read; they do not resume work. |
| Model queue | Twelve waiting tickets, eligible FIFO, one waiting/active ticket per owner, two execution slots. SC22 changes waiting to330s; SC38 strictly admits that successor lineage. This is code lineage, not a fresh production function read. |
| Product plan | A/B has finite2580s execution allowance. The journal/automatic plan binds owner, request, subject, policy and costs; it does not provide a restartable job executor. |
| UI | Status supports running/completed/partial/failed and stage facts. It cannot yet truthfully identify a durable queued product or queue position. |

The actual entry implementation, held at one synthetic instant, accepts10 of
20/50/100 distinct owners and rejects10/40/90. Advancing the clock60s while
holding those requests accepts only five more before the independent15-entry
cap. These offline probes dispatch nothing and are not a20-user product pass.
The dated Celeste live sample took184.93s, but one observation is neither a
throughput distribution nor evidence for every report/source/language.

### Proposed bounded behavior and cost

The20-product/two-progress/30-minute combination below is the first sensitivity
case, not a final recommendation. Compare it with measured2/4/6-progress cases
without raising model slots. The updated Goal requires choosing from evidence;
accepted queue capacity is not the total number of registered or active users.

- Accept at most **20 nonterminal products**, including up to **two processing**
  and18 waiting; one outstanding product per account across research and standalone
  translation/strategy. Duplicate same-ID submissions return the existing task;
  conflicting inputs or another active ID do not create work.
- Permit at most **20 newly accepted products/60s**, retaining3/owner/60s and
  existing authentication, ingress, source and execution protections. This is a
  narrow10→20 successful-admission change, not a100-request execution limit.
  Count durable acceptance atomically so restart does not reset the allowance.
- Return202 with the owned task ID/status immediately after durable acceptance.
  Queue-full returns429, explicitly NOT ACCEPTED, with no task/fee/success claim.
  Rejected requests are never placed in an invisible queue or automatically retried.
- Queue wait is at most **30 minutes from acceptance**, including authorization
  pauses. This is a proposed user-wait policy, not a measured guarantee. With two
  processing products and equal 200s service time, the last of 20 reaches the
  30-minute expiry boundary rather than being guaranteed execution. The 185s
  sample would imply 27.75 minutes. Variability, recovery and budgets can reduce
  throughput. At300s, some requests must expire; do not hide that or claim success.
  The2580s execution ceiling starts only at dispatch for new-version plans; old
  plans/deadlines are never extended. Model waits retain330s.
- Select the oldest eligible account, retaining an accepted product's place
  across A–E internal stages. The two processing products finish or reach their
  finite terminal/recovery boundary before another product replaces them.
  Ineligible/paused owners cannot block other owners. Newer repeated submissions
  cannot jump older accounts; independent translations share the same policy.
- Reuse daily accounting: one pending personal attempt/report reservation and
  the full planned personal risk at acceptance; one dispatched attempt only on
  first actual invocation; complete success only after required publication.
  A–E stages do not add attempts. Global model risk/slots remain reserved only
  through existing dispatch mechanisms. Undispatched cancellation/expiry releases
  only proven-unused holds; unknown invocation/fees stay held until fenced/reconciled.
  Twenty A/B pending owners imply at mostUSD24.063760 aggregate personal planned
  risk, notUSD24 of spend or permission to raise the sharedUSD2 held-risk cap.
  The largest stage isUSD0.255076; two such holds plus the retainedUSD0.531144
  unknown totalUSD1.041296. Other live holds must still be checked at dispatch.
- Admission, claim, each paid/source stage and result release recheck owner,
  eligibility, session, revocation, source rights, report capacity and budgets.
  Preserve idle60min/absolute4h and remaining-execution checks. If a late dispatch
  lacks sufficient session time, show an explicit sign-in/continue action for the
  **same task**, without renewed fees, duplicate dispatch or automatic session
  renewal. The30min queue deadline does not restart. A waiting30min plus worst-case
  execution43min cannot be promised under a60min idle session without user activity.

### Implementation boundary and separate production approval

The updated Goal requires implementation, production adoption and normal-user
acceptance. This design remains **proposed** until the restructuring slice is
approved; the Linux setup authorization alone does not approve persistence or
production limits. Local measurement uses no paid provider calls.

Reuse the existing Render process, PostgreSQL, ownership/usage journals and
model/source schedulers. No Redis, Celery, separate service or new LOGIN role.
The first implementation covers all currently supported product work: normal
selected-game A/B research, final Steam-supplement submission/regeneration,
standalone translation/retry and saved-report strategy/retry. Search, identity
preparation, supplement pairing/control, saved reads and PDF stay short independent
operations. C/D use the same protocol when their own product integration is ready;
this does not enable C/D or E.

| Contract | Concrete proposed change |
| --- | --- |
| Submission | Existing protected product POST routes return202 plus stable request_id, state and status URL only after atomic durable acceptance. Same key/input replays the same job; different content is409. Capacity/rate refusal is429 with not_accepted; budget/permission errors keep their distinct semantics. |
| Recovery UI | Extend owner GET /api/v1/research-products/{request_id}; add a bounded owner task list plus CSRF-protected cancel and reauthorize actions. Never expose another owner's queue row, input, session digest or costs. Existing report reads remain independent. |
| Persistent state | Three proposed tables: product_jobs, product_job_events and singleton product_queue_control. Jobs reference the existing request/plan/fee/report identities and include validated command, original request hash, normalized-command hash, policy/subject bindings, session ID/digest, acceptance/wait deadline, stage/checkpoint references, lease owner/expiry, increasing fence and terminal reason. Events contain minimal transitions; heartbeats do not append unbounded events. |
| Ordinary inputs | Default32KiB normalized command cap, no cookie, token, password, raw HTML or raw provider response. Strategy inputs retain their existing16KiB wire limit. Do not truncate accepted content to fit a smaller queue field. |
| Steam exception | Current submit wire input allows256KiB and contains a one-use pairing secret plus capsule. Validate/consume pairing before queue admission; retain only the bounded parsed projection and provenance, never pairing secrets or raw capsule. Give this validated projection a separate256KiB cap. Oversize/invalid input is explicitly not accepted; a lost pairing/control step remains a control error, never an invisible queued job. |
| Checkpoints and custody | Reuse lawful saved original/analysis/translation references and current execution/fee receipts. New command/projection content exists solely for execution and recovery. Remove it transactionally after safe terminal closure; keep minimal idempotency/fee/security metadata under its existing contract. Ambiguous dispatch keeps the minimum unresolved recovery input until explicit resolution, not an arbitrary report-like permanent copy. Old finite source/retention deadlines remain binding. |
| Unique execution | Database claims with monotonic fences; heartbeat renews only the current claim. Every stage/publish/settle boundary verifies the job fence and existing owner/operation checks. Late workers cannot publish or settle after losing ownership. |
| Authorization | Background claim returns only the selected job's validated proof/input. Recheck session, eligibility, policy, source rights, quotas and costs before execution and release. Never persist a browser token or provide general owner impersonation. Explicit reauthentication binds a new valid same-owner proof to the same job without resetting queue deadline, fees or prior dispatch. |
| Time | Separate acceptance wait from execution clock for the new plan version; compile/bind the executable plan under current policy at first dispatch. Reserve a validated admission quote and reject changes beyond it; do not silently enlarge a plan or refresh an old finite license. Previously issued plans remain unchanged. |
| Cancellation | Waiting cancellation wins atomically against claim; dispatched cancellation requests local stop but does not promise provider cancellation/refund. Confirmed partial results survive; ambiguous paid calls remain recovering with held risk. |
| Compatibility | Disabled-by-default queue capability and successor catalog admission. SC38 code path remains available only while no accepted queue ownership/fee hold would be bypassed. There is no implicit synchronous fallback from a queue failure. |

Proposed restricted database interface has12 entry points, to be catalog-frozen
and independently verified before any production grant:

- Owner proof required: admit_product_job, read_product_job, list_product_jobs,
  cancel_product_job and reauthorize_product_job.
- Background job-bound execution: claim_product_job, renew_product_job,
  checkpoint_product_job, finish_product_job and reconcile_product_jobs.
- Existing operator principal only: read_product_queue_control and
  configure_product_queue_control.

Function owners/search_path, no-PUBLIC-execute, current role memberships and
owner/fence predicates are part of the migration tests. No direct table grants
or runtime DDL. Internal validation helpers grant no external execution. Existing
daily-product admission and automatic-plan functions need a successor time/fence
binding; their exact changed bodies/signatures and full ACL delta must be frozen
after implementation and before production approval. These proposed names are a
reviewable local implementation boundary, not permission to deploy unseen SQL.

A bounded dispatcher polls/claims without holding transactions over network waits.
Initial test candidates compare2/4/6 product-progress slots while **model execution
stays at2** and source limits remain unchanged. Waiting policy candidates vary
independently; the earlier20/30-minute values are not frozen. An accepted product
retains its fairness identity across stages. Eligibility pauses do not block
other accounts. Recovery has its own bounded work allowance and cannot indefinitely
consume every execution slot. Shutdown stops admission/claims first, drains or
fences jobs, then closes recovery and clients/pools. Forced termination is tested
separately; platform300s and Uvicorn25s are not changed.

Never blindly repeat an ambiguous model/source dispatch after a lost response.
Persisted dispatch intent plus the existing receipts distinguish safe undispatched
continuation, verified checkpoints, partial closure and unresolved recovery.
Exactly-once remote invocation is not claimed. The existing worker-join failure
hazard needs a lifecycle regression before dispatcher adoption.

Server facts drive these client states: queued, processing, awaiting_auth, recovering,
completed, partial, failed, cancelled and expired. Transport failure is unknown,
not stopped. A task list supports refresh/relogin; browser-only remembered IDs
are convenience hints, not authority. Visible polling backs off5→10→20→30s with
jitter and one in-flight read, pauses when hidden/terminal, and does not renew
idle sessions. Initially show no numerical position or ETA.

Implementation cost is concentrated in transactional admission/plan timing,
narrow background authorization, fencing all publication/fee transitions,
cross-route recovery and the three-language task UI. This is a coherent product
lifecycle change, not just a queue-table addition. The local implementation slice
includes migrations exercised only on labelled isolated PostgreSQL and compatible
disabled code delivery. Production migration/configuration, any new grants,
limits and minimal real-call budget still require a separate exact approved
adoption window after rehearsal and complete actual CI.

### Acceptance, rollout and restoration

Before production approval: real protected HTTP + restricted task PostgreSQL
20/50/100-owner bursts, finite variable stage times and A/B plans; verify fairness,
no starvation within eligibility/deadline, max two model executions and the
selected independent product-progress cap, queue-full/expiry,
parallel duplicate/cancel, disconnect/refresh, process kill at claim/dispatch/save,
restart/deploy fencing, privileges/session revocation, all account classes and
cost/hold conservation. Three-language UI must render server facts. Also measure
polling/SQL pressure, sources, saved reads and PDF overlap. Simulated providers
remain distinct from hosted/paid acceptance; no dozens of live calls.

Ship compatible code with the new queue disabled. Before a later independently
approved window, freeze exact migration/configuration delta, privileges, data
preservation, rollback proof, hosted resource baseline and minimal live budget.
Quiesce existing work; migrate atomically; read catalog/ACLs/control independently;
then enable only after acceptance. Precommit failure rolls back. Postcommit
recovery closes new queue admission/claims, preserves jobs/reports/fees, fences
owned work and uses compatible code or forward repair. Never downgrade away
accepted jobs or replay unknown calls. A binary rollback must not bypass queued
owners through the old synchronous entry. No current production setting changes
in this proposal. Implement and measure the bounded queue as requested; C/D
independent preparation can continue while a later production approval is pending.

### Preparation evidence and remaining gates

The current batch changes only the compute reconstruction reference and two
queue-error messages plus translation-in-progress copy. Messages no longer claim
one minute or that the entire product incurred no earlier model calls. Stage
refusal remains distinct from earlier valid work and actual charges. No queue,
rate, concurrency, schema, permission or fee setting is changed.

Five focused backend modules passed, including offline 20/50/100-owner admission
probes; five-file typing and changed-Python Ruff/format passed. The two affected
frontend suites passed 43 tests; TypeScript passed. Initial new-test line-length
and computed-field typing errors were corrected; an initial interpreter probe
used the wrong distribution name and was corrected without dependency repair.

The final production-root component passed 27 browser combinations: three
languages, pending/full/expired states and measured 320/390/640 CSS-pixel widths.
Keyboard activation, status focus, disabled duplicate actions and no overflow
were checked; the existing tests retain completion/focus-return coverage. Browser
console had no warnings/errors and inspected resource URLs stayed loopback-only.
Initial fixture typography and viewport calibration were corrected before the
final checks. A fresh-tab profile conflict and native screenshot timeouts were
bounded; no download, real-model or production state was involved. Real Chrome
200% was not independently verified for this local copy-only change; no global
layout/typography change or real-zoom trigger was introduced. PDF is unchanged.

Preparation delivered as 4fca9d83. Actual CI853 (run39151363289) passed:
14906 backend cases with two existing skips, complete 1299-file Linux/win32
typing, both guarded CLI paths, 1650 frontend and 162 extension cases plus builds.
Auto-Deploy dep-dbagkt9srm7s73ael7qg was independently Live on that commit;
HTTPS readiness returned204/no-store around18:09 UTC. Native pushed/main refs
and the connector agreed; no queue or fee limit was changed.

Hosted resource overlap, restartable product execution and public20/50/100-owner
acceptance remain unverified; the baseline probes must not be relabeled as those
passes. Final production-root English/Chinese copy visuals were also reviewed;
the earlier screenshots made before fixture typography correction are not final
acceptance evidence.

## SC21 historical evidence

Starting authority was pushed main6c3765fe on October9, 2026. This dated slice
extended acceptance of the then-adopted shared queue, with no production policy,
schema, source/model call or capacity change.

## Verification ownership

Local Windows owns exact-worktree Python/Setup authority, focused queue and
product regressions, and restricted PostgreSQL18.6 acceptance. Complete backend,
dual typing and guarded CLI belong to actual material CI. Frontend/browser/PDF
source is unchanged; existing product and three-account evidence is retained,
not rerun or relabelled as a new pass.

The new queue_fairness_pg verifier covers six permutations of research,
translation and strategy tickets under the current SC21 functions; two active
root reservations, same-owner duplicate rejection, cross-owner denial, concurrent
claims, eligible FIFO without an active-owner head blocking another owner,
idempotent ready reads, permit expiry, fee/counter conservation and immutable
saved reads. Synthetic root reservations are never dispatched. This cannot prove
translation/strategy publication or real provider latency by itself.

## Results and retained failures

The first native run passed on a fresh labelled PostgreSQL18.6 container, using
restricted application/operator/migration principals and the SC21 migration.
All six mixed-kind permutations passed, including simultaneous newer/older
claimers with one free slot. Every wave preserved four saved originals and ended
with spent/held/active/ready/waiting all zero. No model execution or product
attempt was created. A never-consumed ready permit expired with zero released
or unknown fees. These are actual assertions, not inferred from successful HTTP.

Receipt fairness-results.json SHA256:
a512019bee43a574ca18bb7729f0338ade2fc9e3239b1b6e5ec6ccde9755d00b.
Task-owned external directory: gml-queue-fairness-77502198fa89.
The synthetic container was stopped and retained. Six wave intervals were
1.16–1.37 seconds; this excludes setup and is not a hosted throughput estimate.

Focused queue/product-execution/product-operation regressions:61 passed in1.27s.
Ruff/format passed for the new verifier. Complete backend/dual typing/CLI are
NOT RERUN locally — actual material CI owns those gates. No production code,
schema, frontend or PDF bytes changed. There is no new browser200% or native
download acceptance; applicable existing evidence remains bounded.

Initial Ruff format/line-length feedback was corrected with literal edits.
Read-only PowerShell wildcard-path probes returned invalid-path/no-match results;
corrected rg glob filtering resolved inspection. No environment repair occurred.
Mandatory documentation review found two historical record headers that could
be read as current failure/pause status; their exact dated scope and pointers
are clarified without rewriting prior unsuccessful attempts.

## Remaining scope

The original three-account generation/save/reopen baseline remains complete.
A finite isolated queue test cannot establish hosted capacity or a production SLA.
The following capacity slice retains the shared two slots and uses no live calls.

## SC21 sustained local capacity and admission repair

Starting authority: material8491f42f and compact status13b34499, whose actual
CI37886668685/job113678089370 and37887598054/job113680981399 passed.
The first is complete backend/typing/CLI; the second is documentation-only.

The existing Windows job harness gains an explicit product mode. Three fictional
owners submit three consecutive waves, nine full products /45 synthetic model
responses in total. Each response waits one second; a finite first-stage hold
establishes two active /one waiting before reads and PDF. Requests use the actual
protected five-stage path, restricted SC21 persistence, idempotency and save/
reopen/ownership checks. Each wave preserves all earlier originals and must
end with zero held fees, active executions, ready permits and waiters.

Predeclared targets: unchanged0.5 CPU /512 MiB aggregate job limits, peak commit
at most384 MiB;36 saved reads with nearest-rank P95 at most2s, reads during PDF
at most2s and each PDF at most10s; each wave at most60s, scenario at most180s.
Two-second post-wave idle samples must grow no more than32 MiB after the first
wave. This finite threshold is not a proof against every long-term memory leak.
Startup/import/bootstrap peak is included; PostgreSQL and the parent driver are
outside the job. Results are not Linux RSS, hosted TLS/Neon performance, real
model latency/quality or a SLA. The three-wave child deadline is240s after setup.

Local ownership: exact environment marker/editable authority, targeted Ruff and
fresh native task databases under the job. Actual material CI owns full
backend/dual typing/CLI. The initial verifier-only scope was superseded by the
transaction-admission repair below. SQL/source collection/PDF renderer/UI remain
unchanged; existing layout/browser200% evidence is reused, not newly passed.
The default setup branch remains available for its original SC21 acceptance.

Preparation feedback: initial format/E501/import-order findings were corrected
literally. One edit postcondition detected an unchanged anchor inside the
intended insertion; readback proved the exact intended bytes, then a literal
keyword-argument correction made the condition pass. Missing-path inspection
probes were corrected using the file inventory. No failed native run is hidden.
The first native run2e93f23a4029 failed in wave1: its inherited2 MiB
cumulative source allowance exhausted before two model callers were established.
IGDB had22 requests/1939456 bytes occupied, ITAD14/1966080; the next bounded
permit correctly returned provider_quota, and the test rejected an incomplete
HTTP200 result. Retained child log SHA256:
9b9a730b3a92ba8570c65e8c03cb0d00511f0de4d74cf468ced9bd2f5c0bf073.
The labelled container was stopped and preserved; no capacity pass is claimed.

Correction is fixture-only:90 requests times the largest admitted preparation
response bound512 KiB gives47185920 cumulative bytes per synthetic source.
Request bounds, source accounting and every resource/performance assertion stay
unchanged. The default single-flow fixture retains2 MiB. One read-only diagnostic
queried an absent table and made no change; direct source counters and code
established the cause. Continue on a new fresh labelled task cluster.
Dependencies and production state were unchanged.

The second native run d055bfea809a reached two active /one waiting but failed
before the PDF render probe. Read-only inspection found the first saved artifact
was automatic_research_report_v1, whose PDF route returns unsupported; the
verifier had assumed every saved artifact used the exportable joint schema.
The corrected selector validates all three joint fixtures and chooses IGDB100,
while retaining every legacy original in the immutability check. Early PDF
responses are now included in assertion diagnostics; no time target is relaxed.
The failed run completed its three synthetic products during cleanup, with
spent299100 /held0 /active0 and nine finished stage tickets. This is partial
cleanup evidence, not capacity acceptance. Child log SHA256:
d2390730b23f85f01481aeb2ee37b1ddda0416e037d87a0a20f2da7472ceb891.
Missing-path inspection failures were corrected using the repository inventory.
A documentation edit retained its own old anchor, so the immediate old-zero
postcondition failed; readback proved the intended addition, and a small literal
wording correction completed that check.

The third native run51e84b59e541 failed at product admission with SQLSTATE55P03
waiting for advisory lock18413/14 (1s limit). Background recovery also hit its
250ms shared-fee-row wait. No database deadlock was logged. Later synthetic
model lock probes and completion failed; the retained final state was active1 /
held255076000 /spent179400, not zero and not accepted. The stopped task database
preserves that state; it is unrelated to production. Child log SHA256:
5430ea8483dd6bb9d47d98e32272ac9b4e9c88fe72914d00f3baada633521fbf.

Code review found repeated full SC21 catalog admission after the shared lock.
A three-call read-only probe against that failed synthetic database measured
537.45/342.73/315.93ms without CPU throttling. This identifies avoidable work
inside the critical section; it does not alone prove the full repair.

The slice now includes transaction-bound catalog admission reuse. Each outer
application transaction still validates the frozen complete catalog before its
first product lock. Only successful schema checks are reused; a new Session,
new transaction or savepoint rollback rechecks. Identity, policy, fees, risk,
owner/operation bindings, SQL lock order and timeouts are not cached or removed.
No SQL body, SC20/SC21 marker/fingerprint, production configuration or dependency
changes. Required SC21 and optional predecessor behavior keep their old gates.
Local related regressions47 passed, including new rollback/new-transaction/
independent-session/failed-admission controls. Ruff/format findings were fixed
with exact edits. Actual material CI and corrected native capacity are required.

The fourth native run8f429620e67e logged no lock timeout, but rejected one
private execution window as deadline; cleanup ended held0 /active0 /spent199400.
The exact window comparison was not retained, so its cause remains unresolved.
A subsequent five-sample read-only clock probe placed the database timestamp
inside the host request/response bracket, not proof of the earlier clock state.
The next verifier records owner equality, closed state and relative timestamps
only on that failure, without changing the admission decision or clock.
Child log SHA256:
9792b9a59a31e1b097628710f2b8129ebba98e08802d8683a79483051782b9af.
The stopped isolated database is retained. No production action occurred.

The fifth native run9b368cb1d3ce completed waves1/2 but wave3 returned one503
at the shared advisory lock18413/14 (SQLSTATE55P03). No window failure diagnostic
or deadlock was recorded. Waves1/2 took62.238/52.177s; wave1 exceeds the declared
60s target. Their PDF/read checks passed; this is not a full capacity pass.
Final synthetic state was active0 /held0 /spent797600. Child log SHA256:
88ec6b8157020de6934bdedeb5c82f025077edf291be91634c7c82a25ef78f1f.
The labelled container is stopped and retained. A read-only inspection first
used an absent default role, then the verified task role; no data was changed.
The sixth native run019ba1569437 used bounded synthetic SQL timing and database
lock-wait logging. It completed waves1/2 in55.221/45.478s, but all three wave3
windows failed. Diagnostics proved the database start was0.817/0.744/0.090ms
ahead of the application clock; owner/closed/24h-end checks were otherwise valid.
The only SQL timeout was a250ms background recovery wait; no deadlock or1s
execution-lock timeout was recorded. Final active0 /held0 /spent598200. Log SHA:
b297c9a4c5159197158e70e7c59e6991f728c09bbdb4c7220e4480b91940981f.
The labelled task database is stopped and retained.

SQL timing also located a remaining complete SC21 admission during publication:
read_account_product_policy bypassed the transaction proof after the global lock.
It now reuses that proof only, still checks authorization and reads current owner
policy; new/rolled-back transactions retain the predecessor catalog gate.
A private execution receipt at most100ms ahead may wait once for that exact
lower bound after closing the database transaction. Strict require_active then
runs again; timestamps/expiry are never shifted, no SQL/model request is retried,
and larger drift, a stalled clock, closed/wrong-owner or finite future windows
still fail. No SQL/catalog/schema/configuration change is involved.
Targeted61 regressions passed, including both fixes and SC20 optional behavior;
changed11 files pass Ruff/format. The corrected seventh native run09e95a8ebe51
passed all declared targets without another code change or weakened assertion.
Nine products /45 synthetic responses and27 stage tickets completed; each wave
ended active0 /held0 /waiting0 /ready0. Independent task-database readback confirmed
SC21, nine completed results,27 finished tickets and spent897300 usd_nano.
There were no PostgreSQL error/deadlock records in this run.

Measured wave wall times44.262/51.246/45.278s; entire scenario146.895s.
All36 saved reads: P50 217.735ms /P95 480.959ms; worst read during PDF418.297ms;
PDF3562.930/4726.028/5003.359ms. Peak aggregate commit322.961MiB (startup included);
measured scenario CPU51.359s. Idle private commit216.289/227.781/242.871MiB,
growth26.582MiB, remains inside the declared32MiB finite bound. Diagnostic trace
allocation is included; these measurements do not establish hosted capacity.

Retained task-local evidence under gml-product-capacity-09e95a8ebe51:
budget-results.json SHA256
b042d86fec563d7ee045414b8fc48136203b351637e83c8f6eb1d425ebb50027;
child.log SHA256
eefb2681bd08386b1b05dc629e293ddfc51b8607cbbb9768089c70d74a6386dc.
Three actual PDF byte hashes are in that results file; canonical originals,
complete strategy/language and read-only replay were checked on every wave.
Prior failures remain above. This is the pre-delivery checkpoint; the current
handoff and ledger own subsequent actual CI/Git/deployment results.

Deployment order is code-only after applicable CI. Both the SC20 predecessor
branch and SC21 retain their frozen catalog/ACL contracts; no production SQL,
new marker, migration or configuration is needed. Render's existing automatic
deployment can use the already adopted SC21 database. The prior13b34499 code
remains compatible with that same database if binary rollback becomes necessary;
no schema rollback or fee mutation is proposed. Any manual production recovery
would require its applicable authority. No new live provider/model/image calls
or repeated three-account paid generation are part of this acceptance.
Existing EN/CN/TW/PDF layout and real200% evidence is reused because presentation
bytes are unchanged; the new protected ASGI/native checks cover affected saving,
reopening, strategy, language, PDF integrity and idempotency under contention.
Two literal-edit old-zero checks caught retained anchor text; immediate complete
readback/diff established intended bytes and unique literal follow-ups closed
those checks. No fuzzy edit or unobserved restoration was used.

October9 user steering is merged into the same Goal: after this slice's gates
and delivery, prioritize queue-wait/full-execution budgets, search/preparation
isolation from source collection, then account fairness of shared generation
entry limits. Two slots, USD7 and cost/source protection remain; production
operations retain their specific authorization boundary.

Material60fd72b7 was FF-pushed, but actual CI37891461067/job113693096066
failed strict typing with14 diagnostics confined to three new test modules;
backend pytest and CLI did not run. Ruff/format passed. The correction adds
explicit test parameter/return annotations and a typed window-options mapping;
assertions, runtime and native-capacity bytes remain unchanged. A first local
three-test-only mypy invocation could not discover the editable source package
(no py.typed marker); including the four affected source owners resolved that
command-scope issue. Seven-file focused typing, Ruff/format and19 affected tests
then passed. Full dual-platform typing/backend/CLI remain actual-CI-owned.
The earlier capacity result is reused for identical production/verifier bytes;
this annotation-only correction does not claim a new native or hosted run.
