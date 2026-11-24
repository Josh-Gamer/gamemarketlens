# Bounded automatic model-cost recovery

Role: Phase6G R1/R4/R6 implementation and synthetic acceptance evidence.
Observed October7, 2026; base25544ca815b8238da4753a005fd3e27a17696446.
Delivery uses codex/bounded-model-recovery and direct fast-forward main.
The handoff and short ledger own actual Git, CI and deployment receipts.
This record is not production adoption or permission to query retained responses.

## Behavior and financial boundary

SC20/r1ar0051 adds an application-owned recovery worker for already isolated
root research, translation, strategic synthesis and strategic review. It
requires the local execution slot to have been released, plus a durable isolation
or verified execution-release receipt. It neither resumes an old executor nor
creates a new model response. Existing saved reports and language versions remain
immutable; successful cost recovery does not publish a previously failed report.

A job has one fixed24-hour horizon from isolation and at most four stored-response
GET leases, scheduled at absolute isolation ages60,300,1800 and7200 seconds.
Missed schedule points do not generate catch-up bursts. A restart retains the
attempt count. Every GET needs a committed, single-use60-second lease; an unknown
claim commit or crashed worker consumes that attempt rather than replaying it.
Only one GET lease can be active globally, independent of the shared model slots.
This does not reduce or expand the existing two model execution slots.

A missing response ID creates no GET. Wrong task/model/stage/request binding,
404, transport failure, pending status, malformed or missing usage never means
zero cost or remote termination. A binding mismatch stops further checks until
the disposition deadline. Terminal status without verifiable usage remains
unsettled. Strict frozen-policy calculation includes the provider's actual usage
and cache fields; neither old policies nor old receipts are rewritten.

Verified terminal usage settles through a narrowly granted internal function
while unrelated admitted work can remain active. The transaction validates the
operation's released-slot proof, response ID, canonical request digest, status,
evidence and current state. Exact replay is idempotent; altered replay is denied.
It cannot release someone else's slot or create an additional model permit.

At the horizon, the job becomes provisioned for its **entire existing hold**.
Provisioned amount/time and actual settlement are separate fields. The original
operation and platform held balance retain that liability; provision does not
increase spent usage, invent termination, erase debt or restore money budget.
Historical unresolved counts cease to be execution occupancy under the already
implemented SC18 rules. Finite account cooldown and actual active capacity remain
separate from platform monetary protection. Exhausted platform budget can still
refuse new work: removing that protection would require additional authority.

Later operator-confirmed settlement moves the job to settled while retaining its
prior provision amount/time and consumed check count. A settled isolation no longer
contributes to either side of the ordinary three-event cooldown calculation.
Its original timestamp is preserved. Long-term designated accounts keep their
personal-limit exemption; shared cost, supplier and concurrency guards remain.

## Transport, lifecycle and data minimization

The worker owns a separate, lazily created SDK client. Its origin is fixed to
https://api.openai.com/v1/ and SDK retries are zero. It issues only a stored
response GET, with a generated client-request ID; it never requests input-items,
new generation, cancellation, deletion or output publication.

The HTTP body is streamed with a2MiB cap, strict JSON duplicate/nonfinite rejection
and a5-second per-phase timeout. A20-second elapsed deadline is checked between
chunks; this is not a hard20-second wall-clock guarantee for every transport phase.
The durable60-second lease independently refuses late storage. Errors expose only
finite classifications; full provider errors, prompts and outputs are not logged.
Response contents exist transiently in memory for validation and hashing; only
the bounded binding/status/usage evidence is persisted.

The worker holds no database connection during HTTP or waiting. Each repository
transaction uses250ms lock and2s statement limits. Queue deadlines and committed
queue entry/cancellation or execution registration/completion wake the worker.
Normal model polling does not wake it on every observation. Failed commits do not
send a wake notification. Storage failures use bounded60/300/1800/3600-second
backoff; idle reconciliation is six-hourly to retain database suspend opportunity.
No idle or disabled cycle creates a provider client. Actual Neon suspend and
production latency acceptance are NOT RUN for this mechanism.

Shutdown joins the worker before closing its client and database engines; an
incomplete shutdown is reported, not described as complete. A replacement worker
cannot reuse an active durable lease. Multiple service processes still share the
same database claim limit.

## Schema, permissions and adoption

Migration r1ar0051 follows the exact SC19/r1ci0050 catalog, requires closed/drained
admission, installs four FORCE-RLS tables and six functions, changes five existing
definitions and advances gml-security-v20-auto-recovery. It preserves all previous
rows and starts with automatic recovery disabled. There is no startup migration,
automatic enablement or destructive downgrade.

Exact catalog SHA256:
9c448c9f6dc2df440903dddae0fecb8a355f88bb06ae9f1ca3ca6148f4128f7d.

The authenticated runtime receives claim/finish/next only. Enqueue and bound
reconciliation are internal. Configuration is operator-only, records the actor
digest and immutable request receipt, uses expected-state comparison and rejects
a changed replay. PUBLIC has no table/function grants. All application,
pre-authentication, authentication, password, operator and catalog consumers admit
the exact successor while preserving predecessor profiles.

At this October7 implementation checkpoint, production remained SC18. The later
[October8 production adoption](cost-recovery-production-adoption.md) verified SC20,
calibrated policy and enabled recovery under separate explicit authority.
Normal code deployment alone does not migrate, calibrate fees, enable recovery
or read OpenAI responses.
A separately approved adoption must identify the recovery point, closed/drained
state, exact SC18→SC19→SC20 steps, any separately selected SC19 policy transition,
the recovery configuration UUID and independent post-commit readback. Schema,
policy and enablement steps are distinct transactions. Preserve prior admission,
spent/held balances, old liabilities and max2; ambiguous outcomes stop execution.

Enabling the worker also needs explicit scope for bounded stored-response reads.
No new OpenAI key or credential inspection is implied by this repository change.
The existing Render USD7 tier, accounts, source/image grants, public-registration
closure and all retained custody/recovery/Release responsibilities remain.

## Verification and retained failures

Changed owners are recovery policy/transport/worker, post-commit wakeups,
restricted SQL/catalog admission and the Alembic successor graph.

- Final49 new policy/transport/lifecycle unit cases passed after typing edits.
  The earlier159-test affected regression batch and seven lifecycle cases passed;
  the49 overlap those runs and are not added as distinct coverage.
- Focused strict mypy passed all34 changed src/test files. Ruff/check and format
  passed39 changed Python files; the final native-verifier edit passed separately.
- Fresh task PostgreSQL18.6 native11 passed rollback, exact catalog, unchanged old
  rows, disabled default, configuration CAS/idempotence, restricted role denial,
  all startup consumers, concurrent single-flight claims, restart attempt bounds,
  settlement alongside another active owner and duplicate/altered settlement.
- Native11 also passed translation and both strategic stage mappings, expired
  lease rejection, wrong binding, original-byte preservation, four-check exhaustion,
  no-ID zero checks, full-hold provision, late manual settlement, unchanged active
  counts, budget refusal, six-hour idle scheduling, early ordinary cooldown
  recovery and PUBLIC/RLS tamper rejection.
- Synthetic provider/source/image calls and production SQL: zero. Native fixture
  timestamps and balances are changed only by the disposable task administrator.
  No private report/provider payload is part of the repository evidence.
- Complete offline backend, Linux/win32 src/tests typing and canonical CLI are
  NOT RERUN locally: actual material CI owns those gates. Frontend/extension,
  browser/real200%, trilingual PDF, production migration/worker enablement and
  paid three-account generation are NOT RUN in this backend-only slice.

External task evidence is under the chat's automatic-model-recovery directory:
native11.log, native11/catalog.json and native11/acceptance.json are the final
native evidence; previous numbered logs and failed synthetic databases remain.

Actual material CI37698789008 at5a81983 passed Ruff and complete Linux/win32
typing but failed three parameterizations of the bounded catalog-read assertion:
the test still expected SC17's61-row bound after SC20 added four tables.
The other11971 cases passed and two were skipped; canonical CLI did not run.
The assertion is corrected to the exact65-row bound without weakening the guard.
The owning test file passed all59 cases locally, with focused Ruff/check and
format passing. Corrected material CI must pass before acceptance or automatic
deployment. The failed run remains evidence.

Earlier failures retained rather than reclassified as passes:
the first editable preflight used a wrong distribution name; the corrected
worktree-local identity passed. An unsupported synthetic price policy was rejected
and replaced with the actual frozen policy. Initial log-parent absence prevented
a verifier process launch. Native02 correctly refused still-open fixture admission;
native03 queried an invalid counter column; native07 omitted the prior strategic
attempt; native09 set a budget below spent plus held and was correctly rejected.
Each fixture was corrected without changing product protection; subsequent fresh
native runs passed. Initial native catalog hashes are superseded only by the
final9c448c9f catalog above.

Initial focused typing exposed a missing Final annotation and a local name
collision, both corrected. A later wrongly rooted Git path selection supplied
no mypy targets and exposed inconsistent test imports. The final command asserts
a nonempty exact target set; test imports now follow the repository's
TYPE_CHECKING convention and strict declarations. Ruff formatting findings were
fixed by literal edits, never by rewriting with an autoformatter. An earlier
insertion helper did not enforce old-text absence on retained-prefix insertions;
their readback/diffs were reviewed, and subsequent edits used all strict
old1/new1/old0 postconditions. This is not claimed as perfect procedural evidence.

## Documentation and remaining Goal

The primary record, architecture guide, docs index, rolling handoff and one short
ledger entry change. AGENTS, root README, compatibility architecture/positioning/
walkthrough, maintained positioning and sample classification were reviewed.
The old docs/sample_report.md path is absent; its maintained sample navigation
resolves through guides/samples-and-screenshots.md. Their public workflow and
evidence boundaries do not need modification. Runtime baseline remains unchanged
because no production adoption occurred.

This supersedes only the absence of an implemented finite automatic cost check
and the inclusion of resolved events in SC18's repeated-unknown trigger. It does
not close production adoption, public daily budget/attempt parameters, sustained
fairness/capacity, stable loading/footer/admin work or unified-report A–D.
E and the full Phase6G remain separate; the existing Goal remains active.

## Historical unknown-risk disposition — October21 proposal

Role: bounded settlement and disposition evidence, with the approved October22
SC41 production receipt below. The second hold is settled; the first hold is
closed without assigning an actual cost. The user explicitly authorized this
without new model generation, invented zero cost or increased production limits.
The retained missing response ID does not keep the old hold in the active budget.

| Extraction operation | Original hold | Existing evidence / current outcome |
| --- | ---: | --- |
| 56f60bc7-60ba-485b-9e26-e64c7e6e3b62 | USD0.265572 | October7 05:26:06UTC HTTP500; provider request req_5f9c63dcfe1c4330a18e49bbc951e78d; no response ID or verified usage. October22 22:22:34UTC audited risk closure released the hold; actual cost remains unknown. |
| 2e2a9e54-3b24-4117-b187-9bf5ffb95487 | USD0.265572 | October21 12:00:14UTC: the existing guarded saved-response check verified terminal usage, settled USD0.00170705 and released the entire hold. No new generation. |

**Second hold settled.** Request812643f2-cffd-4f41-8103-d5a7b099ffa9
used one saved-response GET after purpose-bound authentication at11:55:47UTC;
its five-minute deadline remained12:00:47. The completed response
resp_0fefa4190dc8e774006ac604c31fe887d0be9e1472c850920c matches the operation,
model and request digest. Usage is8329 input (0 cache-read,8326 cache-write),
1332 output including963 reasoning,9661 total. The frozen short-context formula
is3×100 +8326×125 +1332×500 =1707050 usd_nano. Its immutable recovery receipt
retains the full policy and evidence hashes; the original reserve is not rewritten.

Independent readback confirms extraction settled, execution still released,
recovery job settled, one manual request/check and one settlement receipt.
Platform spent/held changed from USD0.513814260/USD0.531144 to
USD0.515521310/USD0.265572; active0/max2 and monetary limits are unchanged.
The database-clock12:04:32UTC owner/binding readback confirms second-owner
spent USD0.378630420 and held0; first-owner spent USD0.022811450 and
held USD0.265572 are unchanged. Neither exact operation has a daily-product
binding; settlement creates no new attempt, full success or report.
The management page independently shows the second stage settled, held0 and
USD0.00170705 actual. An earlier readback used the workstation completion clock;
use the receipt/database times for ordering, not that clock's earlier timestamp.

**First hold remains open.** Its state hash is unchanged:
8802cff54649dd7f5db81645f83a7cf15574553c5af96f7aca563d86c5549b4b.
It still has no verified response/usage, checks or settlement. Original isolation
and provision amounts remain USD0.265572. The proposed closure below would
release that amount from its owner and, at this snapshot, the platform's remaining
hold; actual spent remains unchanged. Re-read balances before applying it.
The [original concurrency record](research-concurrency-acceptance.md) owns the
failure and retained provider-request evidence.

**Freshness UI defect remains open.** The earlier requests
6a33d610-1a68-447f-b933-312b1064721f and
3dd9df03-2a87-442c-aee2-b89d885d8da2 were denied, with no committed request/check,
supplier GET or fee change. Timestamp-only readback after the first login attempt
still showed authentication10:53:57 and sensitive deadline10:58:57, although
observation assurance lasted until14:53:57. A later explicit management login
did refresh the bound assurance and enabled the successful check above.
The UI uses observation reauthentication to offer sensitive actions after their
separate five-minute freshness ends. Expose the existing purpose-bound renewal
path and distinguish those two permissions; do not extend or weaken the guard.
Successful settlement does not prove that this UI defect has been repaired.

### Proposed first-hold closure and later settlement

Use a normal compatible successor, never rewrite an old migration or directly
edit balances. Freeze its exact predecessor, function/ACL manifest and catalog
before requesting production adoption. This proposal does not install a schema.

- Add one append-only historical-risk-disposition ledger. Record exact owner,
  kind/operation/stage, original reservation and state digest, request/response
  references when present, failure reason, inspected evidence digests, explicit
  approval reference, actor/time, idempotency key and prior disposition revision.
  Closure, reinstatement and later settlement linkage are separate immutable
  entries. Actual cost remains null/unknown until supported by real usage.
- Add operator-only inspect/apply functions and an internal effective-hold helper;
  ordinary web/runtime roles receive no disposition command or table access.
  The apply command accepts only an exact approved target, amount and expected
  state. No age-triggered closure, wildcard batch, renewed execution permission,
  automatic provider check or automatic extension to future unknown fees.
- For the first exact extraction, require closed/released execution, elapsed
  recovery horizon, no active check/lease, no existing settlement, matching
  original USD0.265572 and no daily-product binding requiring a different ledger
  path. Otherwise refuse and prepare the actual additional difference.
- Atomically append the disposition and release USD0.265572 from the owner and
  platform active held balances. Keep the original operation, null extraction
  cost, isolation, provision amount/time, failure, policy and all earlier audit
  bytes. Do not mark the model remotely finished, the report successful, or the
  cost settled. No spending, attempts, report counts or budget limits increase.
- Separate original reservation, currently effective hold and historical unknown
  cost in the current incident detail and operator readback. Historical event
  amounts remain dated observations; unknown-cost attention is not a budget hold.
  Existing account-budget reads use the actual held balance. Show
  "Historical risk closed; actual cost unknown" rather than "zero cost" or
  "fees verified". Net held reconciliation must include the disposition ledger;
  old per-stage reservation fields are historical bounds, not newly available
  balance after closure.
- Amend existing operator/bound reconciliation so a later correctly bound usage
  receipt adds its exact actual cost once and releases only a remaining effective
  hold. Never subtract the already released reservation again. Keep the closure
  receipt and link the later settlement. Missing or mismatched usage remains
  unknown; an unbound invoice needs its own reviewed evidence path. The current
  model_cost_recoveries.released_units constraint starts at1; the successor must
  permit an audited zero effective release after closure while still bounding
  actual cost by the original reservation. Separate that original bound from the
  balance decrement and retain existing receipt values unchanged.
- Preserve lock order, CAS, idempotence, owner isolation and released execution.
  Known settlement racing closure has one outcome; replay cannot release twice.
  Existing recovery horizons, generation guards and new-risk protection remain.

### Preflight, independent acceptance and recovery

Before any write, independently read the exact schema/catalog, both target
states, owner/platform balances, check leases, product bindings and immutable
receipt counts. Freeze a no-generation, maximum30-minute operation window,
closure request UUID and restoration values; close/drain new admission only if
required by the frozen successor. Preserve the second hold's completed settlement
receipt above; it is no longer a target for unknown-risk closure.

Use isolated tests for missing response/usage, complete usage, stale state,
wrong owner, live execution/check refusal, double submission, settlement races,
late exact settlement, transaction rollback and append-only access denial.
Check conservation: unchanged actual spent on unknown closure; effective held
reduced by exactly the approved amount; no other owner's held value, fee limit,
report, product count, source permission or queue occupancy changes.

Independent production readback must repeat those invariants, confirm the
unknown-cost label and retained provenance, and record whether the original
budget obstruction is removed. An unapplied proposal is not a closed item.

Before commit, rollback is atomic. After commit, restoration is an appended
reinstatement that reserves the same amount again under closed/drained admission,
only while no actual settlement exists and the unchanged limits permit it. If
restoration would exceed a limit, keep new admission closed and stop for a safe
disposition; do not raise limits or erase the closure receipt. Once actual usage
is settled, preserve it and fix forward rather than restoring an unknown hold.
Retain a code version compatible with the successor; do not downgrade/drop audit.

This supersedes indefinite active-budget occupancy only for individually
approved historical dispositions. All other automatic recovery and unknown-cost
protections above remain. Implementation/catalog freezing, isolated checks and
complete material CI are verified. The separately approved October22 production
receipt below records the migration, exact hold release and independent readback;
normal protected-page confirmation is tracked separately from database acceptance.

### SC41 implementation and bounded verification — October22

The normal `r6hr0072` migration follows SC40/r6mc0071. It adds one append-only
`historical_model_risk_dispositions` table, three functions (two operator-only
inspect/apply commands and one internal effective-hold reader), and one nullable
settlement-receipt revision/FK. A zero released amount requires a linked audit;
actual usage remains bounded by the original reservation. Eight existing SC40
functions change: four password/version guards, the contract marker, two guarded
settlement paths and the current incident-detail reader. No new login or direct
runtime table access is introduced. The non-login auth function owner receives
SELECT/INSERT on the audit table plus limited SELECT columns/policies on the two
existing administration recovery tables; it cannot update/delete the audit.
The existing administration function owner can execute only the internal hold
reader. Other signatures and grants remain intact.

The application, password receiver/revalidator and operator admit the frozen
SC41 catalog explicitly. Old SC39/SC40 remain supported; there is no fallback
from a rejected SC41 catalog. Full/compact SHA256 values are frozen in
[historical_risk_catalog.py](../../backend/src/game_market_intel/storage/postgresql/historical_risk_catalog.py).
The migration does not create a disposition or change any adopted control.

Evidence: `gml-historical-risk-9b3e70d33326` under the task's local temporary root,
PostgreSQL18.6, one CPU/1GiB, loopback-only published port and the existing
provider-denying verifier guards. No live provider or production SQL was used.
[The verifier](../../backend/tools/verification/historical_risk_pg.py) passed normal
Alembic installation, rollback/preservation, exact principal admission, independent
catalog/state reads, expanded-ACL refusal, concurrent identical closure, bounded
reinstatement, late exact settlement and closure/settlement competition. Twenty
negative cases preserve balances/audit, including wrong owner/amount/digest,
unauthorized roles, open admission/active execution/claiming, repeated closure,
insufficient restoration budget, wrong request binding and audit update/delete.
Closure preserves original operations and null actual fees; exact later settlement
releases zero again and adds actual cost once. Reports, product attempts and jobs
are unchanged. Containers/logs are retained; owned empty networks were removed.

Earlier failures remain in their original temporary batches: a SQL result-column
ambiguity, diagnostic count-shape error, missing password-admission return, an
uninitialized queue fixture, a mismatched synthetic request hash, and an internal
Docker-network fixture that exposed no host port. The last failed race therefore
is not a product binding failure; the corrected test reads the original request
hash and separately proves that a wrong one is rejected. No retry/timeout or
protection was relaxed. Valid earlier results are retained.

Focused backend regression:74 passed; changed-source/test typing:27 files passed;
Ruff check/format:29 files passed. Frontend:33 focused cases and typing passed.
The actual component was inspected in English/Simplified/Traditional at320/390/640
CSS pixels; closure, original reserve, zero effective hold and **unknown actual**
are distinct. Keyboard navigation/focus and console checks passed. Two missing
receipt labels were corrected and read back. This is local component acceptance,
not a production readback; real Chrome200% was not independently verified and is
not a mandatory gate for this local text-only addition. PDF bytes are unchanged.
Full suites/builds remain owned by the actual material CI run, not repeated locally.

CI868 on `a7399796` stopped at the backend suite:10 migration-chain expectations
still named SC40/the71-revision chain;15,705 passed and2 skipped. Later CI gates
were skipped, not passed. The correction explicitly adds the SC41→SC40 edge,
updates the unique head/count, and preserves every predecessor and immutable hash.
All63 affected-file tests and their Ruff checks pass locally. The correction
changes no runtime bytes, provider budgets or database state. The original failed
[CI868](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/39824495467)
is preserved. Corrected complete
[CI869](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/39827619683)
on `8b5af92b459adb9ce820cadc022a7c13cdbc5791` passes both typing targets,15,715
backend tests (2 skipped), CLI,1,748 frontend tests,162 extension tests, both
builds, protected-bundle admission and the final required-step gate.

The original Render service automatically deployed that exact commit as
`dep-dbd54g3ncjis73eeeekg`; its log records Live at18:14:54UTC October22 and
both durable submission and the background worker started. Independent readiness
at18:20:38UTC returned204 with no-store. No manual deployment was needed.
This is compatible-code acceptance on SC39, not adoption of SC41 or fee closure.

The earlier17:59:52UTC read-only preflight passed SC39, found no active work and
preserved both fee records. A fresh22:16:08UTC baseline, after the user's separate
approval, repeated those checks before the30-minute window began. Earlier
snapshots were not substituted for that current-state check.

### Exact production difference and recovery — approved boundary

The approved production path uses the normal SC39→SC40→SC41 lineage in one atomic
migration transaction. SC40 contributes its previously delivered range constraint
and configuration-function support for4; **actual model concurrency stays3**.
Across both revisions there are three new functions and nine distinct replaced
functions (the above eight plus `configure_model_risk`). No daily limit, shared
USD2 held-risk bound, source limit, product6/queue20, PDF16, account qualification
or A/B all-admitted policy changes. No model/source request or new report is needed.

The approved maximum30-minute adoption/disposition window requires compatible
code that has passed complete CI and reached Live. First read the exact current schema,
catalog, target ownership/reservation, operation/execution/recovery/check state,
controls, balances and counts. Require no active/nonterminal work. Preserve a
baseline and stop on changed ownership, target evidence, schema or active work.
Close new task acceptance/claiming and research admission through existing guarded
interfaces, suspend the same service, then atomically migrate and independently
read the frozen SC41 catalog and unchanged original data/limits. Do not synchronize
Blueprint or change service identity. Temporary controls are restored exactly
(with the required new queue-control audit revision).

For operation56f60bc7-60ba-485b-9e26-e64c7e6e3b62 only, use a fresh inspected-state
hash and explicit approval/evidence references to close265572000 usd_nano once.
Read independently on a new connection: exactly one close receipt; platform and
that owner's effective held balance decrease by265572000; spent, other owners,
original reserve, actual null, isolation/provision and second settlement remain
unchanged. Product attempts, full-success counters, reports and execution slots
must not change. Resume the service/original controls, verify readiness and the
normal protected management detail: historical risk closed, actual cost unknown.
No public web disposition endpoint is added.

Failure before commit rolls back. After schema commit retain SC41-compatible
code/audit; read before any retry and never repeat an indeterminate write. If an
applied closure must be reversed, append `reinstate` through the same guarded
interface, only within unchanged budgets, then independently verify the balance.
If that cannot fit, keep new admission closed and stop for a reviewed remedy;
do not increase budget or erase audit. A settled actual cost is never converted
back into unknown. Restore the original service/admission state only after its
invariants are verified. A failed/closed window is not reopened automatically.

### SC41 production adoption and historical closure — October22

The approved window began at22:16:08UTC, with deadline22:46:08UTC. Queue revision5
closed acceptance/claiming and research admission, all work was drained, and the
original Render service was suspended. The atomic normal SC39→SC40→SC41 migration
passed independent frozen-catalog/ACL and unchanged-data readback at22:20:59UTC.
No new login role or direct runtime table access was granted.

At22:22:34.300987UTC the guarded operator interface appended close receipt
`23912e73-a2f2-4306-974a-f311d4159a2d`, revision1, for the first hold only.
Fresh connections and21 cross-checks at22:25:09UTC confirmed one exact receipt;
platform and target-owner held risk each fell from265572000 to0 usd_nano. Actual
cost remains null/unknown; original reservation, operation hash, isolation,
provision, execution release, second settlement, other owners, reports and product
attempt/full-success counts were preserved. Platform spent remains579225415
usd_nano. This is risk closure, not a zero-cost or estimated-cost settlement.

Original research admission and queue settings were restored under revision6.
Product6/model3, queue20/wait1800s, USD2 shared risk and continuing A/B revision12
remain unchanged. The service's Resume action rebuilt the same8b5af92b commit as
`dep-dbd8qdbrjlhs73cdhbrg`, Live22:26:23UTC; startup confirmed both durable submission
and the worker. Independent22:26:39UTC readiness returned204/no-store. The
credential broker was then closed; no model/source call, report generation,
reinstatement, budget increase or additional deployment action was performed.
After normal main-account login, the protected management page independently
read the exact operation at22:33:29UTC: original reserveUSD0.265572, heldUSD0,
actual unknown/not zero, released execution and the exact close receipt. Current
risk protection remains enabled with3 permits/3 unresolved/USD2 held maximum.
No manual supplier check or fee action was submitted. Production is restored and
healthy; this disposition acceptance is complete, not the broader capacity Goal.

Evidence stays together in the task temporary directory
`gml-historical-risk-window-20261022`: baseline, per-action receipts, independent
final checks, health response and suspension/restoration screenshots. Earlier
CI868 failure and preparation-only marker/distribution-name lookup errors remain
recorded; those lookup errors were corrected before the production window, with
no dependency repair or production change. The approved October production
window completed without failure.

## Exhausted checks and seven-day accounting follow-up

November 20 approved behavior for future isolated product stages. SC57 has four
automatic stored-response checks, a 24-hour provision and an administrator risk
indicator. The new workflow requires a durable action record before provider I/O.
The November 21 production observations below cover schema adoption and one
administrator review. Prospective automatic follow-up remains disabled.

- After the last ordinary check, identify the original owner, closed product job,
  operation, stage, response and frozen pricing policy. An active or recoverable
  executor cannot authorize cancellation. Read the exact response afresh, verify
  its binding and require a queued background response. Commit a single-use cancel
  intent before sending it. A crash or an ambiguous acknowledgement consumes the
  intent. Independently retrieve the response after the attempt, even when the
  cancellation reply has no verifiable usage.
- Independently verified terminal usage is settled once under the original
  policy. Otherwise open a limited manual task. The financial recovery operator
  receives the initial notice. At the manual deadline mark it overdue, remind
  that operator and notify administrators. Use the existing 24-hour service
  boundary for the initial manual deadline. The first administrator escalation
  fixes the final review date seven UTC calendar days later. Reminders and
  restarts cannot move it. Each phase has its own durable one-use receipt.
- At the seven-day deadline issue at most one final read of the bound response.
  No further cancellation is permitted. Exact terminal usage takes precedence.
  With missing usage, a positively matched ended request, proven maximum cost
  and an intact original reserve allow an atomic transfer of that full amount
  from held to assessed budget. Record actual cost as unknown. Late usage
  replaces the assessment with actual spending in the original owner, service
  and UTC-day ledgers; retain both receipts. A conflicting identity, unsupported
  price tier or insufficient risk bound requires a financial exception with the
  original hold. An elapsed clock alone never authorizes a financial change.
- The offline acceptance uses a second eligible account and no administrator
  action across both deadlines. Verify browse/reopen, ordinary generation while
  headroom exists, refusal only for protected paid work at a true shared limit,
  and release of transaction locks and execution permits during waiting. Check
  the same liability once per accounting scope before and after late settlement.
  The offline scenario crosses UTC day boundaries. A late receipt replaces the
  original assessment once in the original day and leaves the current day alone.
  Keep recorded provider incidents intact throughout this simulation.

The approved management action is **核验并释放可释放额度**. One action reviews
eligible items against their own immutable records. Display the configured cap,
the amount released by this action, the remaining holds and available shared
risk from the current ledger. Concurrent administrators and repeated requests
must share the same settlement and disposition receipts. Show each retained
case's missing evidence, verification location, permitted resolution and next
review date. Keep identity conflicts distinct from a missing pricing bound.
The November 20 decision authorizes raising the shared held-money cap from
USD 2 to USD 4. The number of model permissions, unresolved-risk count, account
quotas and source budgets retain their existing settings. The historical USD 2
records retain their original scope. The runtime baseline documents the adoption
and independent readback.

On November 19 at 22:09 UTC, normal management verification settled the cancelled
OpenAI extraction request `9447fb08` at USD 0 under its original default-tier
pricing policy. The response supplied explicit zero input, output, total, cached,
cache-write and reasoning token counts. Independent 22:10 UTC database readback
found one settlement releasing USD 0.233572. The task remained failed, with no
saved report or full success. The provider's reason for the long queue is unknown.

The 23:14 UTC read-only production inventory reconciled all four model
operation families and the web source journals against the owner and
shared ledgers. One closed Tavily search held USD 0.008, first reserved November
4 at 01:17:02 UTC. Available shared risk was USD 3.992. The retained provider
log verifies one credit under the original quote. Actual dollars remain unknown.

In the isolated database, the closed-source posting recorded one assessment
across two simultaneous administrator requests and a later replay. The owner,
original day and shared totals reconciled. The first fixture run failed before
posting because its synthetic close omitted the daily projection. The corrected
fixture preserves that failure and checks the complete daily projection.

A separate isolated management review scanned 27 synthetic holds in two pages.
It released one verified source reservation and kept 26 unverified model holds.
A duplicate page and a separate review produced no additional posting. A ledger
mismatch stopped processing. HTTP and frontend checks covered owner binding,
CSRF, expired management access, three languages, lost responses and reopening
the saved verification. Ordinary and exhausted model checks share one worker.
A scheduler test verified that both classes progress when continuously due.

An isolated PostgreSQL copy retained the November 19 source assessment through
UTC midnight. On November 20 two concurrent management submissions posted one
attributable synthetic invoice. The original owner's November 19 budget, the
owner total and the shared total each replaced 100 assessed nano-USD with 40
spent nano-USD. The current-day row, the second account, paid attempts and
full successes were unchanged. Independent readback found one invoice, one
posting and the original credit-log audit. No provider call was made.

The initial isolated model follow-up cancelled all six simulated responses,
including jobs with no ordinary checks and one with a recorded identity conflict.
The corrected worker checks the completed records for the original operation and
stage and requires evidence that its execution was released. In eight cases on
the full candidate schema, four incomplete histories went to manual review.
An identity conflict and a missing release record went to financial review.
Only the matched background response still queued after four completed checks
received one cancellation and a confirmation read. The already cancelled
response received one read. All eight holds and product counts reconciled.

In a restored-clock PostgreSQL test, manual review escalated once after 24 hours.
Seven days after that escalation, one final read still lacked usage. The original
17,408 nano-USD moved from held to assessed with actual cost unknown. A later
matched synthetic receipt replaced that assessment with 425 nano-USD spent in
the original UTC day. Replaying it produced no second release or settlement.
The second account, the current-day ledger and the eight product outcomes were
unchanged. The first fixture lacked execution-release evidence and correctly
failed late settlement. The corrected fixture and both readbacks are retained.

An isolated SC58 submission initially returned 503. Startup had admitted the
catalog, but the protected product transaction still excluded SC58. After the
queue and source-wait checks selected the exact SC58 catalog, a second ordinary
account submitted, completed and reopened a report while the first account's
USD 0.233572 remained held. Independent readback found one newly completed
job, one full success and no active execution. Cross-account reads returned
404. At a shared cap equal to that hold, the queue acknowledged a new request,
then the model reservation refused it with `risk_budget`. The failed request
created no model charge or saved report. The existing report remained readable.
All providers in this exercise were simulated.

The protected management HTTP path admitted the restricted management login,
rechecked recent authentication and refused an ordinary account. A separate
network-isolated posting test used the management runtime to assess a verified
source log once across concurrent requests and replay. Only the operator could
deposit provider evidence. In the real Chrome interface with synthetic data,
the first verification released USD 0.008 and the next released USD 0.
Available risk went from USD 3.992 to USD 4. The user confirmed 100% zoom.
English, Simplified Chinese and Traditional Chinese showed the budget and
invoice distinction at 320, 390 and 640 CSS pixels.

A November 21 isolated PostgreSQL test interrupted the worker process immediately
after the simulated provider received the cancellation. A new process could not
claim the live lease. After its normal 60-second expiry, another process received
one confirmation lease. The simulated provider reported completion with verified
usage. Across the three processes there was one cancel, one confirmation read
and one accounting posting, including after a replay of the result. The owner,
original UTC day and shared ledger each released 17,408 reserved nano-USD
and recorded 425 nano-USD of simulated cost. Eight dispatched attempts still
had zero saved reports and zero full successes. No live provider was contacted.

The first November 21 production migration stopped before commit. Adding the
nullable `assessed_case_id` column changes the full-row JSON for each of the
eight existing cost recovery receipts. The original empty-table fixture missed
this. A fresh SC57 connection found all 106 readable table digests unchanged
after rollback, and the original queue and cost controls were restored.

An eight-row isolated fixture reproduced the old mismatch on that table alone.
The corrected verifier derives the expected successor row by adding the new
null field to the complete predecessor row. It hashes the complete successor
row and checks that the new field is null. Changing a historical amount while
preserving the row count failed the comparison. The separate production window
passed precommit and independent conservation checks and restored the controls.
See the [runtime baseline](runtime-baseline.md#code-deployment-and-observation-are-separate).

At 10:29 UTC the operator deposited the previously matched one-credit Tavily
log. The independent read still showed USD 0.008 held. At 10:44:06 UTC the
recently authenticated administrator reviewed the single eligible item in the
normal management interface. A fresh database connection confirmed one posting
and no invoice. The original owner, UTC day, product and shared ledgers moved
USD 0.008 from held to assessed. Recorded spending and the saved result digest
were unchanged. The product remained partial, with the same attempt and
success counts. No new supplier request was made.

The administration inventory can show older model and source holds on demand.
The model follow-up scheduler starts at its first activation time. Periodic
discovery of earlier holds, including source reservations, remains open.

**Factorio product recovery.** The archived foreground replay ended at GET 278.
The provider completed the original extraction about a minute later. The
historical ledger settled USD 0.0019118 and released USD 0.2316602. No
report was saved. In a November 24 offline reproduction, one process persisted
a synthetic v7 attempt and response ID, then exited. A new process restored
that journal with a valid simulated successor lease and 85 seconds left in
the original phase. Its single lookup of the same ID returned terminal usage.
A second application of the same settlement left the amount unchanged.
The normal product coordinator refused continuation in both the dispatched
and settled cases. The replacement made zero model creates and saved zero
reports. The fixture exercised two separate Windows processes and a serialized
typed ledger. The earlier PostgreSQL accounting evidence stands separately.

### SC69 report recovery and selected language in isolation

The Factorio timeline above identified two missing inputs to takeover. The new
worker needs the permitted evidence used to parse the original model response
and the selected source fields used to publish the report. Recovery first uses
the same owner's immutable original or Steam supplement. For a fresh collection,
the worker can temporarily retain eligible normalized fields under the original
account, request, operation, plan digest and source permissions. The existing
per-source limits apply, including ten selected critic entries and two offers.
The database caps the entire checkpoint at 2 MiB. The worker checks the original
source and product deadlines on every read. Ending the task deletes the row.
Revoking a source grant clears its material in the same transaction. Once either
deadline expires the material cannot be read by the application. Physical
cleanup after a time-based expiry runs on the next queue maintenance pass.

An eligible successor reads the registered extraction response by ID. It can
use the original synthesis reservation of up to USD 0.235108 only while the
original task, permissions and budget remain valid and enough time remains
for synthesis and cleanup. Loss of eligibility releases the unused synthesis
reservation. Any unknown cost of an already dispatched extraction stays on its
own ledger. A settled event review explicitly truncated by the output limit
can advance to the originally requested language after the original report has
been saved. The missing review remains visible in the task and success count.

On PostgreSQL 18.7 the normal Alembic path from SC68 to `r6rr0100` added
one private table, one model-execution column, two cleanup triggers and five
functions. Two functions grant execution to the existing authenticated runtime.
Nineteen existing function bodies changed. All 466 pre-existing functions kept
their signatures, owners and ACLs. All three application roles admitted both
catalogs. A rolled-back installation restored the SC68 fingerprint. The
seven-day login and revocation cases passed on SC69. The SC68 financial
enrollment and posting function definitions and permissions matched across
the upgrade. On SC68 the upgraded application retained the original four-field
receipt for a truncated event review and settled its simulated cost exactly
once. The language handoff requires the SC69 capability. An intermediate
compatibility run attempted that handoff on SC68 and was refused. The final
SC68 run ended before that handoff, saved the report and settled the four calls.
It also logged one `55P03` at 07:47:05 UTC while renewing a job and locking its
user row. The blocker transaction is unknown. The SC69 two-process replay
recorded no lock timeout. These runs do not establish a load reliability bound.

Two separate Linux processes exercised a simulated fresh collection with no
parent or supplement. The first exited before publication with a queued
extraction. The second read the same response across lease renewal and saved
one report under the original operation and deadlines. The independent read
matched all four source digests, 14 ordered facts and three typed projections.
The six-stream round-trip fixture also covered selected OpenCritic and Steam
review fields. The product, account and service each recorded 99,700 simulated
nano-USD, with one attempt, five model stages and zero complete successes.
No execution slot, reservation or temporary input remained. The owner reopened
the report, and another account received HTTP 404. A separate normal submission
with a truncated review produced the selected English edition. Repeating the
submission and reopening the edition left its model-call count unchanged.
The restarted worker's English edition reopened under the same report and
revision. Its 17-page PDF contained the same release-date translation on
pages 3 and 4. The independent ledger receipt for the final two-process run
has SHA-256 `053d144298c9e0355dde4c52445da734787eb78209b122136e83727bc83779da`.

Production adoption requires authority for the short-lived source fields,
handoff of the already reserved synthesis amount, and the selected-language
transition after truncation. Deploy code compatible with SC68 first. Close
admission and drain research, queued jobs, model calls and pending saved
reviews before migration. Verify the old catalog, deadlines, unsettled
liabilities, session configuration and queue controls on an independent
connection. After commit verify both SC69 fingerprints, runtime grants,
existing reports and held amounts before restoring the original controls.
Before commit a failed migration rolls back to SC68. After commit keep the
compatible database, close admission and claiming, and reconcile in-flight
tasks under their original deadlines. Existing reports and unknown charges
keep their original ownership and accounting. This isolated run made no
hosted change, external source request or real model call.

**Hollow Knight source liability.** At 21:38 UTC on November 23, an independent
read of the closed request `51f041fc-ece2-4dd6-853b-095b64a488ea` found the
USD 0.008 Tavily reservation in both the original source record and product
ledger. Actual dollars were unknown, assessed spending was zero and there was
no matched log. The November 24 03:41 UTC read found the same single hold.
At 04:15 UTC, Tavily's authenticated Logs API returned two search rows for the
original key and UTC dispatch day. One matched the dashboard entry at
09:53:38.566 UTC on November 23, with basic search and one credit. Its search
ID differed from the ID of the Logs lookup. GML recorded an invalid original
supplier ID. The supplier row supplied neither a response digest nor a client
correlation ID. At 04:36 UTC, a separate database read confirmed the original
account, search text (with the supplier's quote omission), response digest and
dispatch interval. The check found no other overlapping search for that supplier
account and no prior use of the candidate log. Available shared active-risk
capacity was USD 3.920. The original supplier ID remains missing.

The approved one-time disposition binds a reduced custody record by digest to
this operation. Operator deposit preserves the candidate and both request IDs'
roles. A separate financial administrator action transfers the original USD 0.008
to conservative budget consumption on the original UTC day. The journal keeps
actual USD and independently verified credits unknown. Isolated PostgreSQL
checks covered concurrent submissions, cross-account denial, competing dispatch
and substitution of a later attributable invoice. The SC68 rehearsal preserved
function owners and grants and rolled back to SC67. After the production
migration, the operator deposited the approved evidence. A separate connection
still found USD 0.008 held in both ledgers and zero postings. On November 24 at
06:11 UTC the financial administrator used the normal management page. Of ten
reservations, only this search qualified. A fresh connection found one posting,
one assessment event and one matching financial review decision. The source
and the original November 23 product charge both showed zero held and USD 0.008
assessed. Owner and global balances each showed the same transfer. Global
shared risk fell from USD 0.080 to USD 0.072, leaving USD 3.928 available under
the USD 4 cap. Recorded spending stayed at USD 0.997768955. The product day
retained its four paid attempts and zero complete successes. The search ID on
the original receipt, independently verified credits and actual USD remain
unknown. The retained candidate shows one credit. The November 24 manual
checkpoint for this reservation is closed. A future attributable invoice can
replace its conservative amount through the existing financial review path.

For new searches, a complete, bounded JSON response can retain its top-level
request ID when result rows or usage cannot be projected. Logs matching still
requires the same source ID. The lookup envelope ID, adjacent searches and
untrusted content confer no credit or monetary settlement.
