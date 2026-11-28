# Research queue and capacity

## Current checkpoint — October26 hosted cohort

**Implementation evidence; bounded production observation.** The approved
A/B/designated-long-term cohort ran on Live63a1b898, with CI883 and the unchanged
runtime tree of pushed main1c941331. No deployment, migration, setting, account
grant or C/Gamalytic activation occurred. Fresh SC42 catalog, controls and fee
readbacks are recorded below; the [runtime baseline](runtime-baseline.md#code-deployment-and-observation-are-separate)
owns adopted settings. Earlier failed/closed windows remain historical evidence.

### Approved scope and observed results

The user separately approved A and the exact designated long-term account in
addition to B. The three-hour window began16:44:58UTC; no sample was repeated.
Total bounds were15 gpt-6-luna/default creates, USD3.609564 maximum risk,
153 content/57 artwork requests,12 saved reads and four PDF exports. Each product
kept five stages and the USD1.203188 quote,922000 input tokens per call and output
caps4096/6144/16384/8192/32768. These are protection ceilings, not actual spending.
No model retry, source allowance increase or temporary account exemption ran.

| Account | Saved report | Terminal result | Server acceptance to close | Actual model cost |
| --- | --- | --- | --- | --- |
| A administrator | report-ec467eec48d3 | Partial; four valid analyses retained, two excluded |186.275s|USD0.017026685|
| Ordinary B | report-a9b5ce308a51 | Complete |159.642s|USD0.016357250|
| Designated long-term | report-5157c821eaf6 | Complete |197.443s|USD0.017671935|

The requests were accepted16:47:00–16:47:01UTC and closed by16:50:18UTC.
All15 model stages settled; total actualUSD0.051055870. Independent typed attempt,
saved original/strategy/translation hash and owner/operation checks passed.
Each account consumed one product attempt; complete-success credits are0/1/1.
A's exact saved v3 strategy identifies f3/f6 as `finding_content_invalid` in
synthesis; review excludes none and retains four. The record does not preserve a
more specific validation exception or the omitted sections. The reader accurately
says the report is saved and two analyses were not included, but its explanation
currently falls back to no per-unit detail. Do not infer timeout, duplicate
billing or an evidence-role conflict from that generic category.

All three normal saved reopen paths show ready Web/PDF artwork. B cannot read A's
report, and administrator A cannot read B's report: both normal routes return
`report_not_found` without report content. A denied page still has a generic
bottom announcement saying the report opened; that wording is a retained UI
follow-up, not an isolation failure. Initial background-tab task notices lagged
terminal database state; later normal navigation/query shows the saved outcome.
Browser interruption prevents a reliable client-observed completion latency claim.

### PDF and overlap evidence

Three fresh files were verified in the Windows Downloads Known Folder: existing
A English48 pages/372 valid internal targets, new B Simplified51/477 and existing
A Traditional49/404. All retain embedded artwork; inspected cover, summary,
positioning, chart, competitor and appendix pages show readable layout. The new
B strategic-evidence heading stays with its content. This is targeted visual
review plus whole-file link checks, not a new exhaustive page-layout suite.
New B file SHA256 is
c715a1f05d83db53c3ad2c8f01244a9a751ecef101a6d31eadd4181812ba1fbf.
Existing A has no saved Simplified variant; no translation was created solely
for export. New B supplies that language, so only three of four permitted exports
were needed. The first inspection's stdout hit Windows GBK encoding after writing
its receipt; ASCII-safe output and independent file readback corrected that
inspection failure, without changing the PDF.

Render server logs prove English PDF request c001500c-b0fa-4b20-bbf8-d0fb392cc4fd
ran16:47:16.315–16:47:21.331UTC during all three active products and returned200
in5.016s. New B and Traditional returned200 in4.343s/4.019s. These are full HTTP
export durations, not isolated renderer timings. Filesystem/CUA clocks differ
from server UTC, so they establish new bytes, not cross-system overlap timing.
Post-cohort normal report reads returned200; no separate concurrent-read latency
or public-load percentile is claimed.

### Remaining boundary and safe checkpoint

The complete durable result, new-report PDF and research/PDF overlap gaps now
have hosted evidence. The three-account cohort also completed, including correct
partial accounting, but **actual three-way model-call overlap remains unverified**.
The16:48:31 readback proves three active execution permissions andUSD1.438296 held
risk. Fifteen settled calls and those permissions do not prove simultaneous
supplier execution. Background job tasks deliberately use a clean Context;
`diagnostic_provider_response` currently emits only with an HTTP trace, so that
path lacks provider start/duration logs. OpenAI's inspected normal detail UI
shows only minute-level creation time, not an interval sufficient for this proof.
Do not inherit HTTP/session context to add telemetry, derive call intervals from
DB registration/update timestamps, or create more paid reports merely for a peak.
A bounded job-owned timing trace or equivalent supplier evidence is the remaining
measurement requirement; no P95, sustained throughput or public-scale capacity
is established by these three samples.

Final independent readback at17:20:49UTC confirms unchanged queue revision8,
product6/model-permit3,USD2 risk and continuing all_admitted revision12; zero
nonterminal products, model/source turns, active cost slots or held risk. Historical
unknown actual costs remain preserved under their prior closures. No recovery
mutation is needed. The finite cohort is closed after its read/export checks;
full hosted capacity acceptance is not relabelled complete. No new CI was run
for this observation; existing material checks remain valid.

Task-local receipts are together under
gml-capacity-access-20261026-3f5c890e: cohort preflight/ongoing/terminal/final,
three exact artifact readbacks, A exclusion metadata, cross-owner refusals,
server PDF records and PDF hashes/link checks. Earlier reconciliation remains in
gml-capacity-reconcile-20261026-7849a810/reconciliation.json (SHA256
687504eb6462fc3954d0a9c815626b02e63612f0bc5d3885e61d1af0059c6652);
it verified retained October21 partial receipts and old files, not this live run.

### Background provider trace repair — October26

The hosted run found an observation gap, not proof of fewer supplier calls.
A dedicated job trace now carries only product-request UUID, worker UUID and
fence, alongside the existing bounded provider/cost references. It is installed
inside the validated job scope; task creation keeps its empty Context. HTTP
request/session context is neither inherited nor reconstructed. No queue,
permission, source, fee, deadline, schema or provider request behavior changes.

The existing provider timer begins just before create, after admission, and
includes polling and execution-receipt work up to each observation. Later parsing
and settlement are outside that timer. The job timer covers a different interval.
Neither timer proves GPU time or a permission's full holding interval; unknown
remote completion and missing logs remain unknown. Receipts can support future
approved observations without making another paid sample an implicit requirement.

Focused offline checks cover three overlapping synthetic creates with separate
job/fee references, actual worker-to-thread propagation from a clean context,
HTTP compatibility, invalid results, timeout/unknown holds, cancellation, expired
claims and a failing log sink. No provider retries or fee rules changed. Initial
lint found six long lines; the first worker fixture also attempted an unbound
synthetic cost operation inside a product scope and was correctly refused. The
fixture now checks worker propagation separately from the cost-owner tests;
protection was not relaxed. Corrected Ruff/format and four-file focused typing
pass. Both affected regression groups now pass. Material6fd94c8e passed actual
CI885/run40372020538:16903 backend tests,2 existing skips, Linux/win32 typing on
1547 files, both offline CLI paths and the required-step gate. Unchanged frontend
and extension steps were correctly excluded by the existing scope classifier;
their valid acceptance is reused. Automatic Render dep-dbfpc1cs728c73bah000 reached
Live18:05:58UTC with joint/worker startup. Independent readiness returned204 with
no-store (server Date18:08:08UTC), and the normal Chrome homepage completed its
signed-in check. Native HEAD/FETCH_HEAD/origin/main/main/direct remote and GitHub
agree at6fd94c8e. No configuration, database or paid call changed. A live job trace
and actual three-way provider-call overlap remain unverified; the closed cohort
is not repeated. This factual closeout is retained for the next coherent docs
batch rather than triggering another material CI/deploy solely for its receipt.
Restore by reverting this observation-only change and allowing ordinary checked
deployment; no data/configuration rollback, task replay or risk release is needed.

### Precise response timing and next hosted scope — October27

The post-SC44 management acceptance is closed below. The separately approved
October27 cohort has now reached the bounded safe checkpoint recorded here.
The October26 window remains closed; neither window authorizes another sample.

An observation-only correction preserves the old timer and adds UTC create/GET
start/end, per-transport and cumulative milliseconds, and the last returned
response time before execution-receipt writes. Transport time includes JSON
decoding but excludes subsequent receipt transactions. The received-response
interval still includes polling and earlier local work; it is an upper observed
request window, not supplier GPU time. A failed/foreign GET retains the previous
nonterminal receipt rather than fabricating a terminal response. Account/request/
worker/fence/cost bindings, admission, retry/timeout and settlement stay unchanged.
The [official background guide](https://developers.openai.com/api/docs/guides/background#polling-background-responses)
distinguishes queued/in_progress from terminal observations; overlapping client
windows alone do not establish simultaneous remote computation.

Focused regression group:74 cases passed; the final added log-field assertions
also passed the affected10 cases. Synthetic clocks separate3s create/5s GET
from7s invocation-receipt/11s observation writes, including both transport
failures and a foreign response. Privacy, one-create, unknown hold and separate
job bindings remain asserted. Six-file Ruff/format and focused strict typing
pass. Initial four missing-field regressions,16 old whole-metadata expectation
failures and formatting findings were corrected without relaxing product rules.
Two focused typing commands omitted integration helper roots; supplying both
existing test roots in that child process resolved import discovery. A wrong
root-level interpreter path never launched Python or wrote files. Complete
backend/dual-platform/CLI checks belong to the new actual material CI. Existing
layout, task-state offline and SC44 database evidence is reused; no schema,
configuration, dependency or presentation change is proposed by this patch.

**Separately approved October27 cohort, now closed:** A administrator,
ordinary B and the existing designated long-term owner each submit one Celeste
Simplified Chinese research through normal selection, after all three normal
sessions and fresh policy/storage/fee preflight are ready. Use adopted SC44/A/B,
product6/model permissions3, sharedUSD2, source/PDF/account controls unchanged.
One window, at most3h; no creation retry, extra sample, C/Gamalytic or phase switch.
Per product: original extraction4096, original synthesis6144, strategy16384,
review8192 and requested-language32768 output tokens, each input<=922000,
gpt-6-luna/default with the existing reasoning and retention policy. The frozen
A/B reservations areUSD0.233572/0.235108/0.242788/0.236644/0.255076:
five creates/USD1.203188 each; total15 creates/USD3.609564 maximum risk,
153 content and57 image requests, zero incremental source charge only if existing
supplier grants still match. Each create has at most135 retrieval GETs under
the existing240s response deadline (2025 GETs total theoretical cap); no GET
failure triggers another create. These ceilings are not expected consumption.
Supplier project RPM/TPM not freshly read remain unknown; inspect available
limits/pricing before dispatch and stop on mismatch, not raise settings.

Reuse the same three tasks for foreground/background, one normal refresh and
Library recovery, saved result/owner isolation and at most12 report reads.
A bounded client-read-only connection interruption may happen only after a task
ID is durably accepted; never interrupt submission, supplier work or fees to
manufacture recovery. No extra paid translation/PDF is needed for unchanged
layout. If native app switching or a client-only interruption cannot be safely
observed, preserve that gap rather than claim a simulation as hosted proof.
Correlate actual POST/GET/state timestamps, distinct response IDs and request/
stage hashes with fee and task records. Report permission occupancy, transport
overlap, outstanding requests and remote-status evidence separately; do not
claim GPU overlap or three-way execution from terminal counts or upper windows.
Missed overlap gets no extra paid retry. Independently read attempts, verified
complete/partial/failed outcomes, saved hashes, actual/unknown/held fees, leases
and zero duplicate dispatch. Stop new test actions on unsafe/unknown state,
query existing IDs and let accepted work reach safe terminal/recovery; retain
results and unknown costs. No migration/configuration rollback is needed.
Reverting this telemetry patch uses normal compatible checked deployment only.
Resume the preserved C draft and its unaccepted SC45 catalog proof after the
bounded observation below; no additional concurrency search or paid peak-chasing
is scheduled.

#### October27 hosted outcome and remaining limits

Material f1e13ddb passed actual CI892/run40523821797: 16924 backend tests with 2
existing skips, strict Linux/win32 typing on 1553 files, both offline CLI paths and
the required gate. Unaffected frontend/extension checks were correctly excluded.
Automatic dep-dbgbo6gae00c7381hutg is Live. Native remote main agrees; this run made
no deployment, schema, control or account changes. Fresh project limits showed
gpt-6-luna at 2M TPM/5000 RPM; competing usage and remote compute capacity remain
unknown. A and the designated long-term owner have independently verified
explicit exemptions; B retains ordinary daily protection.

| Account | Report | Accepted-to-terminal, server clock | Actual USD | Retained/rejected analyses |
| --- | --- | --- | --- | --- |
| A | report-87f733c5b948 |221.297s|0.018020875|3/3|
| B | report-df524638384e |221.926s|0.017825060|4/2|
| Designated long-term | report-be2c424a661a |262.423s|0.020057685|5/5|

All three saved partial results; 15 calls settled, totaling USD 0.055903620. Each
account records one attempt and zero full successes. Independent typed counters,
saved original/strategy/translation hashes and exact operation bindings pass.
The saved nested artifact has no synthesis exclusions: every omitted unit is
explicitly review_rejected. Neither timeout nor numeric-validation failure is
established. Saved metadata lacks the rejected review's explanatory text; the
reader truthfully reports counts and that limitation. Do not treat these as full
content acceptance or infer the rejection's substantive correctness.

Thirty distinct create/terminal log records cover 15 responses. Three issued
requests awaiting terminal responses overlap: the request-level overlap evidence
is obtained, with a peak of 3. Observed create/final-GET transport intervals peak
at 2. Intermediate GETs are not logged individually and no in_progress observation
is retained. The outstanding windows include polling and do not prove continuous
remote execution or simultaneous computation. Remote execution remains unknown;
provider-internal GPU parallelism is not an added acceptance gate or a reason for
more paid reports. Browser/server clock differences prevent a combined
click-to-readable latency claim.

A refresh found the same accepted task. A 38-second B-only read interruption
produced ERR_INTERNET_DISCONNECTED and an accurate unknown-state message; one
status retry resumed the same task without generating another report. Library
recovery, seven bounded detail reads, all three saved Simplified versions and
Web/PDF artwork pass; A/B cross-owner routes both refuse content. Long-term
artwork's initial status read failed; a read-only recheck confirmed both saved.
All observed document visibility states were visible. Render CDP focus control
was unavailable during a paused response; native Alt+Tab is NOT VERIFIED.
Prior trilingual PDF/file evidence is reused; no extra PDF export or standalone
translation ran beyond the three approved requested-language stages.

Final independent 15:36:28 UTC readback shows zero active jobs/model/source turns,
cost slots or held risk, with SC44, queue revision 10, product concurrency 6,
model permits 3, shared risk USD 2 and continuing all_admitted revision 12
unchanged. Readiness returned 204/no-store.
The paid cohort is closed; no recovery mutation or retry is needed.

The remaining narrow hosted check is native foreground/background switching.
Switching away from a completed saved report can verify foreground re-read and
reading continuity, but cannot prove that an active task finishes while hidden.
Prefer the next already-authorized normal task: retain its accepted ID, observe
real visible/hidden transitions through native app switching, then correlate its
server completion and same-task refresh after returning. Do not cancel submission,
disconnect supplier work, change concurrency or repeat the three-account cohort.
If no suitable active task exists, keep that case unverified; any necessary new
paid sample first needs a frozen minimal call/cost/window/stop scope and applicable
authority. Reuse the completed refresh, read interruption, saved-report and fee
checks. These observations do not establish public-load capacity or P95 latency.

Receipts remain in gml-provider-timing-20261027 and the matching read-only
gml-management-adoption-20261027-6a2e2a65 results. Cohort summary SHA256:
f52a3a36f7a5eb7c093ae11ebda21837a0e1eacefe67ab5450173772da70052f.
Preserve the failed entitlement read and the first notes query, which mistook
SavedSemanticResearch for its nested artifact. The corrected exact artifact paths
and 14 offline checks preceded successful metadata readback; no product or fee
rules changed. This bounded safe checkpoint is not full public-load acceptance.

### October28 saved-result and Steam follow-up — implementation checkpoint

SC45/r6po0076 is now adopted after full CI896 on d7774729, compatible deployment,
atomic migration and independent restoration readback. Existing saved-report
and task explanations are verified through A's normal browser path; the final
protected management-page check is recorded below. The October27 paid cohort
remains closed; this adoption made no new source/model call or report.
C/Gamalytic stays separate and inactive. The earlier implementation/rehearsal
paragraphs below preserve their original pre-adoption limits; the final receipt
owns current production evidence.

The saved-result repair separates received outputs with content exclusions from
interrupted execution and unknown outcomes. New bounded exclusion metadata has
reader/Web/PDF presentation; old reports retain an explicit lack-of-detail
fallback. Internal partial status, full-success rules and monetary records stay
unchanged. Focused domain/wire/reader checks and the affected synthetic
browser/PDF reading acceptance pass; complete material CI/delivery and production
adoption remain pending.

The management candidate replaces three existing function bodies and appends
verified corrections to historical product incidents. It keeps original journal
events, notices and personal read markers; independent fee/risk events continue
to require attention. Only closed saved products with received, settled outputs
qualify. Reconciled money does not prove received output.

Native PostgreSQL component proof now passes restricted replacement, identical
owners/ACL/settings, transaction rollback, independent row conservation,
historical correction once, no repeated relighting, false-failure-burst removal,
and retained interruption/unknown/missing-cost attention. The final independent
readback has five received-output projections, zero temporary policies, zero
full-success credits and the unknown stage still present. Receipt
gml-outcome-history-69a3d45cd3fb/proof/result.json has SHA256
9fefa1d55d57cf317f2cf7f101fa1d1a8f92fb02fa02b7d3fb3a809de76a2bfb.
This is a component rehearsal on SC44, not successor migration/admission proof:
the unchanged SC44 gate correctly rejects the unfrozen candidate definitions.

Two failed preparations remain preserved: internal Docker networking exposed no
loopback port before SQL (7e624697df18); the first full fixture lacked the current
session/owner binding and the unchanged admission guard rejected its insert
(84177e0f140c). The corrected fixture binds its synthetic authenticated session;
no guard or timeout was relaxed. Databases are stopped, owned empty networks
retired, logs/data retained. No new service/dependency or Docker-global change.

The Steam defect was a required age-gate choice that the durable operation could
not publish. Normal private generation now permits a limited report without
optional supplementation when independent protections and substantive evidence
suffice. Identity/taxonomy alone cannot dispatch the report models; useful tags
remain alongside substantive evidence. Explicit low-level choice compatibility,
identity/session stops and source/fee fences remain. The corrected focused group
passes59 tests; earlier fixture failures (local writer, exception type and a
tag-only model-rejection sample) are preserved as test-premise corrections.

The new joint_optional_store_pg verifier passes the normal SC44 queue path:
one accepted request, the submitting HTTP client closed before execution,
one age-gated Steam request, five simulated settled/native stages, saved source
gap, protected JSON/reader reopen, foreign-owner404 and terminal replay without
dispatch. Independent readback before database shutdown confirms completed
state, validated full-success receipt, matching original/artifact hash, purged
execution inputs, released worker, zero held risk/active execution and99700
synthetic fee units. Its receipt gml-optional-store-474e2e421b5e/
independent-final.json has SHA256
beaebe42978be8b5b0d58f685a7acd925e3cf8a328a845cf987080f97fb7d7c0.
This is native HTTP/database evidence, not browser/PDF or live-provider acceptance.

The earlier155f4653803a run saved successfully but its verifier used strict
model_validate on stored JSON strings. Correct model_validate_json readback
passes; original HTTP-reopen/replay checks were not reached, so that run remains
failed. The fresh474e2e421b5e run covers those missing checks. Its first independent
connection command used the wrong fixture role and executed no SQL; corrected
fixture metadata enabled the readback above. Both databases are stopped and
their owned empty networks removed; failed logs, data and receipts remain.

The durable no-substantive-evidence gap now has an unadopted implementation:
JointInsufficientData records a bounded refusal receipt before the caller fences
the product. It binds the existing account/request/root run, database timestamp
and six ordered source reason codes. Status and library discovery project only
a matching closed, uncalled, uncharged failure; generic old failures, cancellation,
expiry, saved results and unknown fees do not acquire that explanation. Late
transport evidence still records the actual invocation and its risk. The English,
Simplified and Traditional notices explain that no report was created, show the
saved source gaps on request and promise no automatic retry.

The five-file backend group passes84 tests; the additional worker-boundary group
passes5. The latter verifies current account/request context across the worker
thread, recording before return, failure propagation and unchanged nonqueue
behavior. The frontend refusal/status/recovery group passes91 tests and typecheck
passes. Focused strict typing and Ruff checks pass. Preserve the initial three
frontend selector failures (the reason shared a row with its source), corrected
missing recovery-fixture field, wrong test import, and isolated mypy source-path
preparation failure; none required a production-rule or timeout change.

The unadopted successor is now frozen as SC45/r6po0076. It adds a journal action
and one authenticated-runtime validation helper, extends the existing immutable
trigger, and includes the management corrections above. No new table, column,
login role or runtime direct-table grant. Existing function owners and ACLs are
preserved; temporary CREATE grants are revoked. An already claimed invocation
can still be observed and settled. Exact full/compact catalog SHA256 values are
5ba30662856892dd33c3346a625e28d16726c1bdee0522a1f207a4a588a7d475 and
711e4114ff2f02e215491eac1d4a411b9d34622d6d6a3d9ca5181273aac42042.
The corrected component rehearsal397a486cbd1b passes restricted replacement,
rollback and row conservation; old SC44 catalog hashes remain rejected.

Fresh normal HTTP/PostgreSQL proof2b768b1ecb2e passes the restricted Alembic
SC44-to45 path and exact admission without altering pre-existing rows. After
reliable identity and durable acceptance, all three dispatched synthetic source
transports fail; the receipt also records the three unavailable/not-admitted
streams without pretending six calls occurred. Closing the original HTTP client
does not lose the refusal: task query, library discovery and terminal idempotent
submission return the same saved reason, with foreign-owner isolation. The replay
response was corrected to read the owner-bound attempt; it performs no new work.

Independent final readback validates the actual stored ProductAttempt, rather
than expecting its computed properties in JSON: zero dispatched attempts,
full-success credits, spent or held units; no saved/original report; exactly one
refusal event; purged execution inputs and released worker. Receipt
gml-product-outcome-2b768b1ecb2e/independent-final.json has SHA256
e971816ba0afa9a8f63a1c2f576e8cd94756c2ded18f3c976b2537935c0cdfe3.
Four separate native probes reject receipt erasure, mutation, execution restart
and forged INSERT. Attempt/job hashes and event counts stay identical; helper
ACL and removed temporary grants pass. This proves the normal durable refusal
and these guards, not a new browser, production or adversarial lease-loss test.

Preserved failures: unsupported fixture owner seeds stopped before DB bootstrap;
151dd3475ad0 then exposed missing parentheses in JSON subtraction (SQLSTATE22P02),
fixed before recapturing the catalog. The fe18215622c3 run passed refusal/save/
accounting checks but failed because terminal replay omitted its explanation;
the corrected fresh run covers that gap. A focused mypy command omitted two
integration-fixture modules; including those unchanged modules passes. A separate
readback used the nonexistent postgres role and ran no SQL, then used the
documented task administrator. No timeout or product guard was weakened.
All ended databases are stopped, owned empty networks retired, evidence retained.

Focused catalog/admission104 and replay/accounting118 test groups pass (overlap;
not a summed case count), as do the affected strict typing/static checks.
The same Chrome20803/outcome-review tab passed trilingual saved-report, task and
management-state checks, explanation/keyboard/focus and evidence return, light/dark
presentation and320/390/640 reflow. The user set and visibly confirmed100% and
200%; the agent checked in-page behavior under each state, not browser-chrome
automation. Temporary viewport/media overrides were reset before200%. No final
console errors or unexpected requests occurred. Initial fixture-only failures
(missing root theme context, unsupported unknown enum and internal-ID headings)
were corrected without product changes; their earlier console/screenshot evidence
is not acceptance of the final fixture. B's existing Chrome account page was
successfully attached and confirmed; the earlier attachment failure remains
historical, not a current sign-out conclusion.

Network-guarded product PDF rendering produced English21 pages/134 internal
links and both Chinese variants22 pages/148 links each, with valid targets.
Reading-note pages and adjacent pages2/3/4/11/12/13/14 were visually inspected:
the exclusion explanation and strategic-evidence heading stay with content,
with readable spacing and centered page numbers. This synthetic fixture verifies
presentation and saved exclusion metadata, not fresh live model quality.
Evidence stays together in gml-outcome-reading-7fb2f2d1921c40e98258779991fc0d44;
browser100/200 receipt SHA256 values are
a2c825e45dedc85451c987991a6ff0b514020828e2ad58a406ea2569b5a43f8f and
00ff5b603de45a7124008190ff0ad4137ef1718db9e033f2eb4e274f6cc080d8.
PNG signature/IHDR/chunks/CRC and digests are retained with the native captures.

Material62a30952 was delivered by native fast-forward/push and independently
confirmed by native remote and GitHub reads. CI894/run40710306222 failed:
backend16987 passed/two skipped, with13 failures; complete typing and Ruff passed,
but downstream CLI/frontend/extension checks did not run. Ten historical graph
tests still expected the old head/count, one capability test omitted SC45, and
two task tests expected one receipt read instead of partial-status plus failed
status/library reads. The bounded test correction keeps historical hashes/lineage,
owner checks and no-dispatch assertions; all84 cases in the affected12 files,
focused typing and Ruff pass. Runtime/migration bytes and prior native/UI/PDF
evidence are unchanged. Corrected d7774729 passed full CI896/run40720024788:
17000 backend tests/two skips, complete Linux/win32 typing and Ruff, both guarded
CLI paths, frontend148 files/1871 tests, extension15 files/162 tests and builds.
The run took19m9s. Duplicate backend-only CI895 was cancelled, not passed; CI894
remains failed. Complete local suites were NOT RERUN — CI-owned.

The first ordinary push failed with TLS unexpected EOF. The allowlisted
command-only loopback proxy recovery succeeded without persistent settings.
Native remote and connector refs confirmed d7774729. Auto-deploy had not started
after CI, so one approved latest-commit deployment was used: dep-dbh233d9fdbs73db95tg.
It reached Live with checksPass retained. This is manual deployment evidence,
not a claim that the automatic trigger ran. C's unpublished SC45/r6gc0076 remains
untouched/inactive and must be renumbered after this adopted successor.

**SC45 adoption — October28 UTC:** the bounded window started16:29:37, with
deadline16:59:37. Exact SC44/roles/catalog and zero active/held work passed
preflight. Existing controls closed new research/claims at queue revision11;
the service was suspended before the transaction. The frozen migration replaced
nine function bodies, added one restricted runtime helper and extended the
journal constraint/trigger. Four temporary read policies, schema CREATE and
append grant were removed before commit; no new login role or direct runtime
table permission. Lock3s and statement10s limits were unchanged.

Independent post-commit readback at16:38:29 confirmed both successor digests and
exact security/ACLs. All121 report records,91 artifacts,99 image records,
product/source/fee ledgers and security records were conserved. Model-validated
daily usage stayed18 rows,10 full successes,34 paid attempts,380493185 spent units
and zero held units; these are historical aggregates, not this window's usage.
Exactly10 eligible incidents received append-only outcome corrections; original
events/notices and both read-marker sets are unchanged. Actual/unknown fees were
not reconciled or cleared. Inactive C tables/checkpoints stayed empty/null.

Compatible d7774729 resumed as dep-dbh2amks728c73ama23g, Live at16:41:37;
worker startup and readiness204/no-store passed. Restore readback at16:44:18
confirmed original admission and queue revision12, with product6/model3/USD2,
PDF16/PDF1/AS192MiB/CPU15s/total24s and all_admitted revision12 unchanged.
All active and held counts are zero. Broker write actions are now closed.
Committed recovery retains compatible SC45, closes new admission/claims if needed
and preserves results/fees; no destructive downgrade or automatic paid retry.

Executor21 offline guards and exact restricted SQL rehearsal passed before this
window. The first SQL preparation failed before connection because the internal
Docker network did not publish loopback; a task-only no-masquerade bridge enabled
the verified port. Initial failure, corrected proof, logs and all receipts remain
in gml-outcome-adoption-20261028-52c0d456; ended container and both owned empty
networks were removed. Migration/restore receipt SHA256 values:
880f2bb14300298c8a190b2b09df0b6ad33aad78c016236b2d79cf6a28ce3ec5 and
4bd7673745d47922e62d188a806d8ef0851fb8d02fdea68e2c90793982949d0c.

Normal A library/task/reopen reads pass on the resumed version. The October27
Celeste task reports saved/readable; its note identifies three excluded analyses
and the stored lack of reviewer detail. The exact October21 report-bcf64c31f284
reopens with one excluded analysis, honest missing-section/rule fallback, and
saved Web/PDF image status. Neither is shown as a whole-report failure; this
does not reconstruct its historical page state. A's normal protected management
readback at17:03:17UTC also passes: the October27 incident retains its original
stopped event and adds an output-received/not-full-success correction; all five
stages remain settled, fees unchanged and holds zero. Interrupted incidents still
show separately as stopped/new faults. No read markers or fee actions changed.
No new source/model/image acquisition, report generation or translation ran.
New detailed review metadata and durable no-evidence refusal have native offline
proof, not a fresh live-provider sample. The Render build's npm summary reported
two moderate/one high finding; exact advisory/reachability analysis remains for
the Goal's dependency review, not an unverified clean-security claim.

### October28 production fault follow-ups — original diagnostic evidence

The pre-repair side readback identified Expedition 33 events
8a572fbc-252d-4b79-b961-3d7a2bae1a08 and
abc4fb1f-94d4-4ef8-b810-0b9410bc773c (05:23:39/05:24:14 UTC) as Steam
age-gate stops, with no observed model send, report, unknown fee or held risk.
Native code on f1e13ddb converted JointSteamAccessRequired to
ResearchCostUnavailable in the queued path.

The historical Hollow Knight diagnostic covers
task62c03619-0d26-4a61-9137-4b28c47aff6e,
incident743fdc2c-895d-4e1c-9029-804745476733 and report-4fad4aa0eafc
(saved Simplified revision4b753ce2-31eb-47d1-959c-21b61ccb4e4b): five
settled calls/USD0.020114875, no holds/unknowns and zero full-success credits.
That attributed readback rejected f-pricing for mixing a GOG quote with Steam
numeric context while six analyses remained. The old projection created
product_stopped despite original_saved. This preserves the original diagnostic;
it does not assert that historical model calls were rerun.

On October29 at00:38:46 UTC, authenticated read-only Chrome inspection reopened
that exact report/revision, its task and management incident. Report and task
both say the saved report can be read; the notes identify one omitted analysis
in pricing and disclose that the specific historical review explanation was not
retained. Other analyses and both supplier price cards remain visible. Web/PDF
artwork status is saved; no new PDF export or collection ran. The management
timeline retains the original stopped event at06:10:29 and the corrective update
recorded16:38:01 on October28. Both retain original_saved=true,
complete_saved=false, five dispatches, USD0.020114875 actual, zero held/unknown
costs; all three execution permits are released. The update explicitly records
received model output without full-success credit. No retrospective explanation,
fresh Steam live acceptance or new model/source call is claimed. The normal
read-only path remained available after sensitive-action freshness expired.
Metadata receipt: gml-c-commercial-reader-1a10bde89933425f94fc7a95dbfa607d/
saved-hollow-and-commercial-receipt.json, SHA256
2449774cf5bc3af44c139a650c7bbfb8c697f7350891d80eb448e1774ee31494.

### Reader follow-ups and remaining management boundary — October27 UTC

The next coherent batch removes the route shell's unconditional report-open
announcement. Loading, owner denial and transport failure remain owned by the
actual detail reader. It also reads existing task status immediately after the
same store resumes following foreground session verification. Initial discovery,
read serialization, bounded polling and owner/session binding remain unchanged;
no dispatch, mutation, fee or complete-success rule changes.

The five affected frontend suites pass101 tests; TypeScript passes. Earlier
route-test failures occurred during first transformation of two real lazy modules,
then before capacity discovery finished. Preloading those modules in test setup
removes compilation from the existing3-second route-read budget. React.lazy,
Suspense, StrictMode and protected HTTP assertions still run; production loading,
timeouts and assertions were not relaxed. Temporary diagnostics were removed.

The user confirmed100% and then200% in the same Chrome tab460321187. Agent checks
covered English/Simplified/Traditional denial, completion and unavailable-status
messages, keyboard/focus, and separate320/390/640 CSS-pixel reflow, with no horizontal
overflow. Resume queried the same task after session confirmation; retries were
reads. Visibility transitions used scoped CDP focus emulation, not OS Alt+Tab.
Default focus emulation was restored, viewport overrides cleared and user zoom
retained. Console error/warning reads were empty. No production/source/model call
occurred; PDF bytes were unaffected.

Task-local receipts: gml-capacity-followups-20261026-53b7b0.
browser-checks.json SHA256:
6dc0a288ccb377cd2d54104935c861f98c2b6d99a7062ab4f42ebd809dd99897.
The illustrative completion-200.jpg has its actual JPEG signature and SHA256:
0f31358affa2e9899215ec9bbacda82abbe9e80d6ba19155d84f09bb73088142.
Native PNG capture exceeded3s and one10s tool wait; no PNG pass is claimed.
A browser-wide viewport override did not affect the target and was not counted;
scoped metrics were then independently read back. Earlier fixture-port/transport/
session-stamp failures remain fixture failures. Native window automation stopped
when URL policy could not be established; user confirmation supplied real zoom.
One documentation replacement failed its old-zero assertion before writing;
readback confirmed unchanged bytes before the corrected literal replacement.

Management freshness remains a proven presentation defect on the deployed version:
read_administration_access reports observation assurance, while administration_guard
requires authentication within5 minutes for sensitive actions. The local successor
draft now separates these meanings. It projects database observed_at and the minimum
of authenticated_at+5 minutes, assurance expiry and current session deadlines.
Expired/missing sensitive timing never grants client-side action availability.
The existing identity/grant/session/fee guards and observation assurance remain.

The UI draft deducts the full access-read latency, uses elapsed monotonic and wall
time without treating client clock offset as authority, and never extends a deadline
after a backwards clock change. It updates on expiry/visibility and rechecks before
dispatch. Expiry preserves submitted/saved/uncertain outcomes and read-only status
checks; it does not retry a mutation, renew assurance or invent a check reference.
Old access payloads remain readable but fail closed for sensitive actions.

Local domain/adapter regressions55 and protected HTTP regressions18 passed.
Seven focused frontend suites initially passed70; the expanded two-suite expiry/
outcome regression passed19. After ensuring an early browser timer is rearmed
without renewing the deadline, all seven affected suites passed74 together.
TypeScript, three-file focused mypy and six changed Python-file Ruff/format checks
passed. The first interpreter probe used the wrong distribution name; the corrected
metadata/source/site preflight passed without environment repair. Several literal
insertion postconditions rejected before writing; exact readback confirmed unchanged
bytes. Initial three line-length/format findings were corrected literally.

Lineage decision for the next coherent batch: main's delivered, inactive r6np0074/SC43
remains immutable; the management successor is r6af0075/SC44. The separate unshipped
commercial r6gc0075/SC44 draft is preserved untouched and must be reconciled to SC45
after incorporating this accepted main. It must not be adopted as a prerequisite
for this repair. The SC44 draft changes six existing functions (access projection,
four exact-version helpers and the marker), with no table/data change, new function
signature or persistent permission. Production is still SC42: any eventual SC42
toSC44 adoption must separately account for the previously frozen inactive SC43
delta, not describe the combined migration as only six replacements or enable C.

SC44 consumer version wiring and isolated PostgreSQL18.6 admission now pass.
The restricted migration login installs/rolls back exactly six function bodies;
owners, ACLs, security settings and every existing row are unchanged. Committed
Alembic adoption, three BFF logins, operator, management, password receiver/checker
and product/model queue catalogs pass. Full/compact fingerprints are frozen in
administration_freshness_catalog.py; no unknown-profile fallback was added.
The actual synthetic V3 sign-in/challenge binds assurance to its exact session.
299/300/301-second checks retain observation but refuse sensitive operations with
42501 after expiry. Readback equals the minimum stored deadline; repeated reads
do not renew it. Earlier assurance expiry, ordinary/old/revoked-session and removed
grant cases pass. Sessions cannot be shortened through fixture UPDATE; that
protection is retained, not claimed as an earlier-session expiry simulation.
Reports, fees, allowances and audit rows are conserved across rolled-back cases.

Native receipt: task-local gml-administration-freshness-4742f42b5cd6/native/result.json,
SHA256 d0cf638b48fcbccbfd74486a3bf648c4288b76a0a0d933b4cdc2cd28312858fe.
The calibration and failed attempts remain alongside that evidence: internal
Docker networking initially exposed no loopback binding before any SQL; the first
native expiry fixture supplied invalid allowance values, then attempted a forbidden
session shortening. Neither is a product failure or a passed test. Valid values
and the existing session restriction are now independently checked. All five
ended task containers/empty networks were ownership-checked and removed after
logs/catalogs/receipts were retained; no global Docker setting changed.

Additional focused regressions81 passed (66 initially; 15 Alembic cases first
failed from repository-root cwd, then passed from backend with the same interpreter).
Eight-file mypy and focused Ruff/format checks pass after literal formatting and
explicit-export repairs. The HTTP projection now retains the old three-key wire
shape when the predecessor database supplies no observed_at; SC44 reads publish
the five-key shape, including an explicit null sensitive deadline after expiry.
This preserves code-first compatibility with old databases without fabricating
freshness. Protected HTTP/domain checks33 pass; focused three-file typing passes.
The earlier unobserved typing process is not claimed passed. A two-file typing
scope missed the integration fixture, and the first correction guessed a missing
unit path; resolving the actual integration path fixed that command-scope error.
One verifier import/format correction also passed its focused checks.

The offline management fixture now supplies server-timing metadata and a current
synthetic UTC allowance day. Its0/30/120/300s controls change simulated server
authentication age; expiry runs on the ordinary browser clock. Legacy payload and
reread controls do not grant or renew sensitive access. TypeScript passes.
The script's old19785 port was OS-excluded; no OS setting was changed. A checked
loopback20787 server hosts the current fixture. Native Windows automation stopped
because it could not confidently determine the browser URL; that is not a zoom
pass. Chrome integration resumed in a later turn with user-confirmed100%.
User-confirmed100% Chrome acceptance passed English/Simplified/Traditional,
light/dark, keyboard and all nine320/390/640 reflow combinations. Natural30s
expiry retained prepared allowance previews, saved adjustments and uncertain
write outcomes, while refusing new writes and preserving read-only refresh.
Rereading access did not renew sensitive authority; a legacy payload retained
observation while withholding sensitive controls. No console warning/error was
observed. An unrelated account-admission fixture read fails closed and is not
claimed as acceptance of that panel.

The first manual-check expiry inspection found that removing a focused control
lost keyboard focus to the document. A local fix transfers focus to the expiry
notice only when the removed form owned focus; it does not steal focus elsewhere.
Ten focused manual-recovery cases and TypeScript pass, including submit/select/
outside-focus cases, no dispatched check and no invented request reference.
Chrome natural expiry on the amended bytes independently confirmed notice focus
and zero check dispatch. The adjacent unsubmitted allowance form had the same
focus loss: two new regression cases failed with focus on body, while outside
focus passed. The equivalent local correction now passes all15 allowance tests
and TypeScript. Final review also found that an expired preview still offered
Edit proposal, discarding the preview into an unavailable form. Its focused
regression failed before the fix; editing now disables alongside confirmation,
retains the preview and dispatches nothing. All15 allowance tests and TypeScript
pass on the amended bytes. Same-tab Chrome natural30s expiry now independently
confirms the allowance form moves focus to its expiry notice; a prepared preview
retains its heading focus, contents and request reference with both confirmation
and Edit proposal disabled. The visible synthetic request log records one preview
and no change dispatch; console warnings/errors are empty. A transient browser
input observation timed out but readback confirmed its control had applied; one
later input missed the30s fixture window before any preview/change. Neither was
counted as a pass; a fresh bounded synthetic window supplied the final proof.
User-confirmed same-tab200% acceptance now passes English/Simplified/Traditional
in light/dark views: expiry notices, retained previews, disabled mutation controls
and keyboard navigation remain readable without horizontal overflow. Natural30s
expiry at200% retained the prepared preview and its request reference; read-only
refresh remained available. Console warnings/errors were empty. Existing100%
saved/uncertain outcome and removed-form focus evidence is reused, not claimed as
a repeated200% matrix. The batch was delivered as2fac65a7. Actual CI887
(run40452278705) failed only the news-capability predecessor assertion: it expected
SC43 alone and omitted explicitly admitted SC44. Backend16918 passed/two existing
skips; CLI/frontend/extension did not run and are not accepted. The corrected
test explicitly permits only SC43/SC44, still rejects every predecessor and an
unknown successor, and passes24 focused runtime/capability cases plus Ruff/format
and focused mypy. The first test-only mypy command omitted the source lookup path
and reported71 import/type errors; the corrected command explicitly resolves this
worktree's src and passes without configuration/dependency changes.
No product guard or migration changed in that correction. Corrected2fe72c40
passes full CI889/run40454633395: backend16919/two existing skips, frontend1818
in145 files, extension162 in15 files, complete typing/CLI/builds and final gate.
The duplicate backend-only push run888 was cancelled in favor of this full run,
not counted as a pass. No workflow was modified. Render did not auto-trigger;
one Deploy latest commit reached Live dep-dbg3hc2jnfac73f5l13g after exact main
readback. The specific-commit dialog was cancelled before submission because it
would disable auto-deploy; checksPass remained enabled. Production outcome follows.
No source/model/provider call ran. A handoff-only line
wrap encountered Windows errno22 before writing; byte comparison against the
retained successful edit and native HEAD confirmed no change. One bounded
identical retry passed with immediate readback; the OS cause remains unknown.

#### Frozen SC42-toSC44 management adoption boundary

The pre-adoption baseline was SC42/r6da0073; inactive SC43/r6np0074 was already
immutable on main. The ordered migration to r6af0075 includes both successors
in one transaction; its actual October27 outcome is recorded below.
The independently exercised combined delta is50 new function signatures and59
replaced existing bodies; SC44 alone replaces six. Existing function ownership,
ACLs and security settings are unchanged. SC43 adds five private, forced-RLS
tables, two nullable product_jobs checkpoint columns and their bounded integrity
check, eleven existing constraint replacements and two guarded model triggers.
Its50 functions expose21 EXECUTE interfaces to the existing authenticated runtime;
29 remain internal. The existing no-login function owner receives only the
specified SELECT/INSERT and limited UPDATE permissions on the new tables. No new
login role or runtime direct-table grant is involved. Exact definitions/ACLs are
owned by news_product_foundation.py, news_product_install.py and the frozen catalogs;
the unshipped commercial draft and C activation are excluded.

Combined rehearsal a4da52c34728 passed on isolated PostgreSQL18.6 using the actual
restricted migration login: both installs atomically roll back to exact SC42,
and committed Alembic44 admits all required consumers. Every existing field is
conserved; only the two explicitly added null fields differ and all five new
tables remain empty. The same expiry/session/grant/fee conservation cases pass.
Receipt gml-management-combined-a4da52c34728/native/result.json SHA256:
552ccc7c5721ee117b4a14602169268e553350456c958598f33f0e78c2150994.
Logs and catalog evidence are retained; this ended task's container and empty
owned network were removed. This is migration correctness, not capacity evidence.

The standing user approval for subsequent production migrations covers this
bounded adoption after all delivery gates. The window is at most30 minutes:
read-only exact SC42/catalog/role/version/control preflight; stop new acceptance/
claiming through existing restricted controls, drain to the migration's existing
quiescence gates, then stop the application before the atomic upgrade. Keep the
existing3s lock/10s SQL limits; any failure stops without an automatic retry.
Do not clear unknown costs or cancel retained work merely to satisfy quiescence.
Independent fresh connections must verify the SC44 marker, Alembic revision,
full/compact fingerprints, exact privilege delta and preservation of old rows,
reports, images, fees, sessions, grants and controls before service restoration.

Code first requires full applicable CI, checksPass deployment and readiness.
While new code reads SC42, management information remains readable and sensitive
controls fail closed until the migration supplies timing. After SC44, cached old
frontends need a normal reload to consume the new closed wire shape. Neither
transition changes authentication or the five-minute server guard.

Restore original admission/queue controls only after all consumer admissions and
health checks pass. Keep product6/model3/PDF16,20 pending tasks,30-minute waiting,
USD2 shared risk, account quotas, continuing A/B policy and source limits unchanged.
Use A's normal management page for one fresh sign-in, read-only access/allowance/
incident checks, natural five-minute expiry and reread; reuse SQL/offline mutation
refusal evidence. No production allowance adjustment, fee lookup/settlement,
research, translation, image collection or paid provider call is in this window.
Browser login/TLS problems remain separate; missing user login is a pending gate.

Before commit, roll back and restore the captured original controls/service.
After commit, retain SC44 and its compatible new code; the current pre-SC44 binary
is not a valid database rollback target. Resume the compatible service with
research admission/claiming still closed, verify consumer admissions/readiness,
then restore captured controls. On failed admission/readback, keep new acceptance/
claiming closed and preserve stored outcomes and unknown fees. No downgrade,
table deletion, C activation or unrelated configuration change is authorized.

The executor in gml-management-adoption-20261027-6a2e2a65 was initially
unfrozen/unregistered, then bound to CI889/Live2fe72c40. Its21 offline guard cases pass:
expired/stopped windows refuse new work, failed successor readback cannot reopen
admission, and original parameters/fees/images survive idempotent recovery.
The amended readback SQL also passes under restricted migration capabilities on
isolated PostgreSQL18.6: exact42/44 catalogs, eight security tables, existing
product bindings and complete artwork outcomes/cache hashes are conserved; both
new fields are null and all five C tables are empty. Security conservation uses
the suspended pre-migration snapshot, not earlier normal sign-in activity.
Receipt sql-proof-v2/result.json SHA256:
6c4dec3efbeec60cd90a2fbe26b19e0bcab7c3d22f2dd983d0032516534b697d.
This is changed-query/guard evidence, not a full production-window execution.
The first query rehearsal stopped before bootstrap because its internal Docker
network exposed no loopback binding; the empty database and original failure
were retained in the record. The corrected task network published only127.0.0.1.
Both ended containers and their empty owned networks were removed after logging.
The previous C-worktree broker was not reused as this executor's interpreter;
the task-local receiver passed cross-process fake-input checks before user input.

#### SC44 adoption and bounded recovery — October27 UTC

The standing migration/recovery authority covered the frozen delta above.
The30-minute window began05:43:52UTC, with no active work. Restricted controls
closed admission/claiming at queue revision9; Render was suspended before upgrade.
The broker reached its300s outer limit and returned an unknown outcome. That
failure and stop record remain preserved; the migration was never replayed.
A new-connection read independently proved committed SC44/r6af0075, both exact
catalog fingerprints, unchanged old rows/reports/images/fees and all eight
security-table hashes. New checkpoint fields are null and all five C tables empty.
The precise internal point consuming the outer wait remains unknown; no SQL
timeout or data loss is inferred from the broker timeout.

Compatible2fe72c40 resumed Live as dep-dbg3qst9fdbs73cmm44g; actual worker startup
and readiness204 passed while research stayed closed. A separate bounded
restoration kept the original failure intact, required that independent commit
proof and passed nine offline guards. It restored only the captured controls,
with no migration replay or larger limits. Independent06:03:06UTC readback proves
queue revision10 accepting/claiming, original cost admission, all conserved
usage/fee/report/image hashes and zero active/held counts. Restoration finished
within the original window; all broker production-write actions were then removed.
Recovery receipt management-committed-recovery.json SHA256:
9fb6b555e46511114edf432f1c04b54b2dfd0477ec4e4fac1a6cd77d41049e68.
Readiness204/no-store passed again after restoration. C remains inactive.
The [runtime baseline](runtime-baseline.md) owns adopted values.
Normal A management-page acceptance passed October27 after user sign-in.
The13:55:59UTC access response gave sensitive_expires_at13:57:20UTC. Natural
expiry removed the B allowance form/preview and moved its focused input to the
reauthentication notice while preserving read values. Allowance13:58:29 and
incident13:58:41 refreshes returned200 without restoring write controls. A full
reload independently returned200 at13:59:15UTC with sensitive_expires_at=null;
the legacy reauthenticated flag remained true but correctly granted no sensitive
action. B's5/8/USD10 limits and A's explicit long-term exemption were readable.
No mutation was submitted; reuse the existing SQL refusal and three-language
100%/200% offline proofs without claiming a live mutation check. The task-local
management-browser-acceptance.json receipt has SHA256:
beeff14b0dd584d99f40419964028daa7edbe198d366fbbb66d23316e36d5399.
The management adoption is at its safe delivery checkpoint; the separate
actual-model-overlap limitation remains unchanged. No source/model/image call,
fee adjustment, quota change or notification-read mutation ran.

The saved metadata alone could not distinguish A's f3/f6 content errors; that
initial uncertainty is retained. October27 read-only provider inspection then
matched operation ed9a8861-e6d9-4782-9441-9b1dcd754ddc and both excluded-unit hashes
exactly. Both findings assign e-0-fact-7e54c97975ee to supports and counterevidence.
There are no duplicate IDs within either array, no duplicate subjects and no
missing recommendation fields. This is a conflicting evidence role, not numeric
word-order failure. The existing distinct-reference guard correctly excludes the
two units; no reason supports weakening it or altering the saved report/counts.

The same operation's independent review contains only f1/f2/f4/f5, all limited,
matching the four retained findings and zero review exclusions. The existing
semantic-generation overlap regression covers this local isolation. No fresh
model/source call, report mutation or cost change was made. Minimal metadata-only
receipt a-exclusion-readback.json in the same task directory has SHA256:
221b5bf034c18287cec7047789b3584bd312dca4d0d7e4ee477e572937e9c58b.
Original response contents were inspected in memory and not retained. This closes
the cause gap, not the future model-quality limitation or unobserved historical UI.

Material a1e44688 passed complete actual CI886/run40428743546: backend16903 with2
existing skips, frontend1796, extension162, typing/CLI/builds and required-step
gate. Automatic Render dep-dbfvidnf3r2c73b21p8g became Live at01:08:36UTC;
fresh service-page readback confirms a1e44688 after clearing its stale page view.
Joint startup and the existing worker are present. Independent readiness returned
204/no-store at01:09:25UTC; normal Chrome homepage loaded the matching new bundle
with no console warning/error. Existing login was expired, so this is not a new
hosted protected-report or active-task transition proof. The changed reader/recovery
behavior has the offline browser/HTTP evidence above. No schema, production parameter or
account grant changed. Hosted three-way provider-call observation remains open;
no paid regeneration or closed-window replay is part of this batch.

## Product queue proposal — October18

**The initial SC39 hosted window failed and restored controls; later adoption superseded that recovery.**
Original design baseline 52510cab;
[runtime baseline](runtime-baseline.md#hosting-and-cost) owns the adopted compute
plan. The user's later October 18 instruction requests measurements and bounded
queue implementation for public multi-user scenarios; 20 users is an example,
not a fixed product ceiling. The selected settings below now have production
adoption approval; isolated burst/sustained evidence supports the choice without
proving an optimum. Exact migration/permission and live-call windows remain
separate execution boundaries. Public registration and current
account/model/source protections remain unchanged. No new worker service or paid
subscription is proposed.

**Current decision preparation — October 21.** Reliability triage is bounded and
closed for this comparison; the original uncaptured claim blocker and partial
trigger remain unknown, and their failed groups are not relabelled as passes.
Detailed closure and source/PDF receipts below own the evidence. Final changed-file
static review covers 202 Python files. Three verifier formatting failures and two
long receipt strings were repaired by exact edits; AST equality confirms unchanged
SQL, assertions and execution logic, so their native runs are reused. A repeated
replacement line caused one postcondition failure; independent full-byte/context
readback confirmed the intended single edit. The corrected three-file checks pass,
and the original failures remain in the task evidence. Complete suites are owned
by the material CI; no local full-suite pass is claimed.

| Layer | Candidate for separate adoption review | Evidence boundary |
| --- | --- | --- |
| Product admission | 20 nonterminal tasks, one per owner; 20 new acceptances/minute, 3/owner/minute; 30-minute acceptance wait | A finite waiting policy, not 20 simultaneous users or a production latency guarantee. Queue-full is explicitly not accepted. |
| Product progress / models | 6 progressing products; 3 model/fee execution permissions | Offline candidate. Four permissions were effective, but the matched pair reached only 3 actual calls and did not establish an end-to-end benefit or group reliability. No further 3/4 or higher search is currently justified. |
| Shared sources | Keep global 2, provider 1, waiting 12 and current rate guards | The finite search/preparation overlap passed; IGDB waits contributed to interactive delay. It neither proves supplier capacity nor authorizes a second provider turn. |
| PDF | Recommend explicit production `GMI_BFF_PDF_RENDER_SECONDS=16`; compatibility default remains 12s. Retain one render, AS 192 MiB, CPU 15s and whole-engine 24s | The matched native pair includes three 12s failures and three 16s completions, including a 12.694s normal CN render. This supports the render-only change, not hosted acceptance. The rollout checklist below requires approval, independent readback and normal/overlap exports. |
| Schema | SC38→SC39 is sufficient for this candidate; SC40 only adds optional range support for 4 | Both successors are implemented for compatibility; shipping code does not apply either migration or enable the queue. Exact function/ACL scope is maintained in the adoption boundary below. |

At the first failed October21 window's close, SC39 remained installed with queue
acceptance/claiming disabled and model2/PDF12 restored. The later successful
activation and SC42 receipt supersede that recovery state; see the current
checkpoint above.
The queue UI's three-language100%/200%, keyboard and narrow-screen checks remain
complete only within their synthetic fixture scope.
Material 532c9e7a was pushed through the feature/fast-forward path. CI855 stopped
at complete typing before tests/builds: a test import reached the same fixture
under two module names. Correcting the import graph also exposed five test-only
annotation errors. The event parser now has one lightweight owner; its algorithm
and failure assertions are unchanged. Eleven worker-observation and sixteen
parser/readability cases pass; five-file Ruff and complete Linux typing (1,377
files) pass locally. CI857 on 98a2b8bd passed both complete typing targets, then
failed four backend tests (15,637 passed; two skipped): three obsolete exact route
inventories and a storage-to-service import boundary violation. The inventories
now name the three queue operations and still assert their absence without the
research runtime. The unchanged private claim codec and prepared Steam data type
now have shared data owners; the architecture assertion is unchanged. All301
affected regressions, 26-file Ruff/format and 22-file focused typing pass. An
initial local typing command added verification tools as roots and duplicated a
test module; the corrected command uses CI's src/tests discovery boundary. No
SQL, permission, timeout or product rule changed. CI859 on f9027bca subsequently
passed complete backend typing/tests, Ruff and the canonical offline CLI, then
failed three frontend route inventories (1,721 passed). All three omitted the
new read-only task-discovery endpoint. The corrected fixtures explicitly model
disabled SC38 discovery and retain exact GET/no-generation and owner boundaries.
Fifteen affected tests and frontend typing pass. Local tightening initially
misclassified the existing saved-image POST read and omitted the language query;
both fixture errors and the original CI failure remain recorded. No product
code, assertions, timeout, worker or retry policy was weakened. Corrected commit
759e0ebd passed complete actual CI860 (run39597891500/job119214668712),
including backend, CLI, frontend, protected build and extension plus the final
required-step check. Automatic Render deployment dep-dbcb24dg1s2s738l09bg
is Live on that exact commit; readiness returned204.

The user subsequently approved applying the capacity conclusions to production.
Proceed toward product 6/model-permit 3 and explicit PDF 16s with the unchanged
source and monetary controls. Before writing, freeze and verify exact migration,
control before-values and restoration steps; separately identify any new privilege
or paid-call scope not covered by that approval. No closed live window is reopened.
Earlier two-progress values and dated measurements remain historical inputs.

### Pre-queue constraints and measured gap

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

The user approved this bounded restructuring and offline acceptance on October18.
Implementation continues from pushed main `34f6423d` on the feature branch, with
the new queue disabled until separate production adoption. The approved Linux
environment is already prepared. Production migration, actual grants, limits
and live-call windows remain separate; local measurement uses no paid providers.
The typed state, bounded execution-input and admission-quote checks cover 50
unit cases: 19 current quote cases passed after the subject/language/collection
binding changes; 31 unchanged state/input cases reuse their earlier result.
Affected strict typing and formatting checks pass. Waiting holds do not count as
dispatch or complete success, consume the execution clock, extend old source
licenses or release unknown fees.

An earlier isolated PostgreSQL 18.6 checkpoint verified three private RLS tables,
atomic installation/rollback, predecessor-data preservation and 28 restricted
or internal functions. Its 103 case groups include normal-report admission under
the current continuing policy, concurrent same-request replay, daily actual and
reserved usage, queue/rate refusal without acceptance, owner polling, cancellation
and job/session/fence/quote binding at daily insertion. Pending acceptance creates
no issued execution plan, daily attempt, model fee or execution slot. Disabled
acceptance cannot bypass an existing job through the legacy daily entry.

Five synthetic accounts support actual concurrent restricted-connection checks:
claims select the oldest accepted eligible tasks, respect two product-progress
slots and return only the selected input; temporary authentication context is
restored. Renewal preserves the original fence and deadlines without heartbeat
event growth. Pending cancellation fences its worker and admits the next waiting
task. Revoked sessions pause the same task; a separate stored-session helper check
rejects insufficient remaining execution time. These checks do not renew sessions.
Fresh synthetic same-owner sign-in resumes the original paused task and hold
once; foreign/missing proof is refused. Bounded orphan reconciliation now uses
actual database-time lease expiry: unused work requeues once with the original
input, wait and hold; started work enters recovery without restarting its clock
or assuming zero cost. Simultaneous reconcilers and a late event-write failure
prove idempotency and atomic rollback. Actual session revocation pauses unused
work; revoked eligibility fails it. Even a closed queue expires unused waits and
purges their input. An executing-task reauthorization fixture retains its
original deadline and reservation. Full checkpoint recovery is still pending.

Normal report start now atomically binds the current unchanged plan, converts
the pending hold into one daily reservation and writes both journals. Concurrent
starts create one plan/attempt. A deliberately stricter temporary INSERT
constraint proves late failure rolls all preceding writes back. Start alone
counts no paid attempt or complete success; existing model fees/slots and saved
reports remain unchanged. Cancellation fences the former worker and retains
the started reservation for reconciliation. Two additional INSERT privileges
are limited to the existing no-login function owner on daily days/attempts;
application principals receive no new direct table rights. These changes remain
unadopted candidates for the separate production ACL review.

Independent translation and saved-report strategy now use the same atomic start.
Canonical owned originals are checked at acceptance and again before execution;
deleted/missing/corrupt artifacts, changed target/comparator hashes and withdrawn
permission are refused. Initial journals bind the exact original and UTC time,
exchange one pending hold, and replay without dispatch or complete success. An
existing parent alone remains a failed extension, not a new partial result.
Typed uncertain-dispatch fixtures preserve risk. Actual maintenance also closes
cancelled, proven-unused extensions without new fees or a success count.

Eight current function definitions now check the job lease at stage binding,
model-queue mutation, model request registration, research/translation/strategy
commands and bound daily completion. A new invoker trigger also protects direct
application updates of daily attempts; its restricted owner-bound gate requires
a current execution lease. Native cancellation rejects thirteen mutation calls
from the former worker. A transfer fixture rejects the old fence;
a real database-time lease expiry rejects the replacement too. Logout prevents
new execution while exact-bound completion remains a distinct, lease-checked
path. Independent catalog readback proves all existing function ACLs and all
other definitions, including restricted fee recovery, are unchanged. Late response
observations still retain their original exact-binding checks; they grant no
new dispatch or publication. Runtime roles cannot assume the no-login function
owner; its existing journal rights remain for restricted recovery. A rollback
role fixture verifies that distinction after logout. These are boundary tests
with synthetic operation links, not complete translation/strategy publication
or paid recovery proof.

Root report and artifact inserts now independently require their current job
lease, bound research operation and admitted identity. A saved-result checkpoint
requires both artifact byte digests and the owned original-journal binding; it
does not declare success, release risk or authorize another dispatch. Replay
adds no event, a late event failure rolls back the checkpoint, and cancellation
retains an already saved result while refusing later writes. A different legacy
owner can still publish while the queue worker holds the global fee lock. These
are rollback-only storage fixtures, not canonical generation or HTTP acceptance.
New start records use the existing typed journal's UTC serialization; complete
model roundtrip and a subsequent journal write preserve immutable bindings.

A private AFTER UPDATE trigger projects a safely closed daily journal into its
terminal job in the same transaction. It validates owned saved bytes and result
bindings, clears execution-only input and fences the former worker; it never
creates a success receipt or changes money. Eight additional fixture groups
cover no-result failure/cancellation, premature closure rejection, event-failure
rollback, complete versus partial results, retained unknown risk and late
settlement without success promotion. They use typed rollback-only journal
fixtures, not complete provider execution/recovery. An existing parent alone
does not make a failed standalone translation/strategy a new partial result;
those complete paths still need their separate integration checks.

Three additional source-function hooks share the same private lease validator.
They retain policy/owner/source lock order without adding a global model-fee
lock. Eight native groups cover original research/competition links, stale
workers, cancelled joint/turn/dispatch calls, preserved parent guards and
idempotent exact-proof turn cleanup after logout. Another owner reaches its
original source guard while the first holds the fee lock. Running turns and
competition links are rollback-only fixtures, not full collection acceptance.

Private claim decoding now verifies input/quote digests and restores the stored
session with its current idle boundary. Five native groups exercise the existing
owned async executor and authenticated unit of work: worker/fence context follows
its thread, later ordinary transactions clear it, and stored cancellation rejects
the captured old worker. Refused context rolls back and closes the transaction.
The focused claim/session/UoW selection passed 54 tests; six-file typing and
nine-file formatting passed. Two test typing findings and one import-format
finding were corrected; the five affected worker tests passed again. This is
execution-context integration, not the unfinished dispatcher or HTTP lifecycle.

The existing internal daily reaper now also considers already fenced recovering
jobs before their execution deadline. Its independent operation/fee checks remain
unchanged; legacy requests still require their original deadline. Native tests
observe a real started lease expire, fence its worker, then use the existing
scheduled maintenance entry to close unused work. Late event-failure injection
rolls back usage, journal and task changes together. Early closure records a fence,
not an invented expiry; it purges input and releases only unused reservations.
The exact inventory now has 12 changed predecessor definitions with unchanged
ACLs, including this reaper. Paid orphan checkpoint recovery remains unfinished.

Corrected development failures are retained: raw driver execution originally
misread PL/pgSQL %ROWTYPE and rolled back installation; the accounting fixture
initially lacked a translation cost bound; the hold projection omitted explicit
UTC window boundaries and was corrected. Fresh labelled runs passed after the
respective corrections. Admission preparation also corrected a two-owner fixture
being given a third owner, configuration ordering, and a call to the deliberately
retired daily-policy setter. The fixture now seeds its synthetic personal limits
without restoring that grant. An existing-output-directory refusal occurred before
database verification. The five-account claim fixture required an explicit local
cohort addition; no production account or privilege changed. Its first full claim
run reached the session fixture and correctly refused shortening idle expiry.
The corrected test uses rollback-only revocation plus a read-only time check;
no session guard was relaxed. The first start-test run stopped at identity
admission while the fixture mixed host and database clocks; the fixture now uses
the database clock for both identity and quote creation. Identity checks were
not weakened. The first execution-fence run stopped at a wrong test-session
attribute before its logout check; the corrected fixture uses the existing
application-session interface. Literal-edit pre/postcondition and format findings
were independently checked and corrected before acceptance. Publication checks
first rejected an unfinished-root fixture, then correctly refused a recovering
account selected for the legacy test. The corrected fixtures preserve both guards.
A subsequent actual journal-write failure exposed new-start UTC text differing
from the typed serializer; the new record format was corrected, not the immutable
guard. A claim-test string comparison also confused omitted trailing fractional
zeros with changed time; it now compares exact timezone-aware timestamps. All
four failed runs and their byte hashes remain in the prior terminal checkpoint
source manifest; the current manifest chain links those checkpoints. Earlier
failed logs remain task-local. The later source-hook format findings were corrected
before its native run; no assertion or permission was weakened. Extension tests
then exposed three fixture gaps: absent translation control, a lazy ORM savepoint
before direct fixture writes, and an old accounting placeholder without an original
binding. Each was corrected without weakening production guards; all three failed
logs and source hashes remain in the chained extension manifest. The 99-group
extension checkpoint preceded the current 103-group recovery checkpoint.

Earlier component receipt: queue-recovery-813a77fff971/product-job-schema-result.json,
SHA256 25bc34b43f661bfd763fab0785bf97c076cac2f2fac535ab062e176502a809b1.
Its adjacent source manifest binds 46 Python files and chains prior failures;
the synthetic database is independently confirmed stopped. The verifier receipt
key was subsequently renamed to `nonselected_definitions_and_existing_acls_preserved`
for accuracy: its old wording included the deliberately changed reaper. That
label-only correction did not change SQL, assertions or this run's explicit
12-function inventory, and is not another native pass.
The retained verifier is [product_jobs_pg.py](../../backend/tools/verification/product_jobs_pg.py).
That earlier receipt contains component checks, not completed queue or production
acceptance. Its SQL start checks do not establish complete application paths.
The current unfinished scope is listed after the newer checkpoints below. Orphan detection
uses real database time; executing-task pause/transfer still uses fixture
transitions. Neither is OS-kill/restart or full application recovery acceptance.
The SC39 candidate has isolated native checkpoints dated October19 UTC.
The saved-original checkpoint catalog fingerprint was
3506b261a77dabcee7331c9c4b260d1103045e219baa4cbb8ea154e946f7c729.
Its **28 migration/repository case groups** passed, binding 151 unchanged source
hashes and a stopped, non-OOM database. The receipt is
queue-resume-owner-migration-5f0c8489fe44/product-queue-migration-result.json,
SHA256 8e47589242324580adeda61029736e867d7dee587e7f85ec5f4fd12bd7545b67.
Coverage includes atomic rollback, catalog/data/ACL preservation, tamper refusal,
commit-before-acceptance, exact replay, parent bindings and terminal input purge.
Explicit English, Simplified Chinese and Traditional Chinese require a reserved
language stage; only an explicit null omits it. Invalid language is rejected.

The earlier **106 component groups** used fingerprint cfa559c491646be21183662fc22d81d7f14bd51afff457534f94bf6d556a734e:
queue-language-components-e3f6a18c6148/product-job-schema-result.json,
SHA256 6670df46ef1bc13ee1b9efa89d4b9a9ab3a19df65ea6a62d010c508cfcd0ca94.
Its 28-group migration companion was queue-language-migration-456202d5e58f,
receipt SHA256 61a8415c921b9ca285d0ba874c43da0f7a745ed33c88249b40d39d4291324749.
That catalog's 106-group component revalidation also passed at
queue-resume-owner-components-060277f3e4c7/product-job-schema-result.json, with the
same receipt bytes and 151 unchanged source hashes. Its database stopped without
OOM. Earlier receipts remain historical; adjacent manifests identify each run.

The complete protected HTTP-to-worker PostgreSQL checkpoint now covers normal
selected-game A/B, independent translation and strategy, regeneration and Steam
supplement publication: queue-renewal-repair-3f228b617a85/product-queue-pipeline.json,
SHA256 33f0823b72ee18f188d6e197924611011e1ddce7b66ca710692ba30d714492d8.
The run exited zero with 146 unchanged source hashes; its database stopped with
no OOM. It verifies short acceptance, submitting ASGI-client closure, saved full
A/B plus language, exact product-attempt counts, released risk/slots, purged
execution inputs, terminal replay and owner isolation. This is not a real TCP
disconnection, process restart or load measurement. Earlier standalone evidence
with an unavailable outer exit remains historical, superseded for these paths.

The expanded gate exposed and corrected loop-owned regeneration checks running
in a storage thread, overstrict validation of legal Steam canonical URL slugs,
and transient heartbeat lock timeouts. Renewal now tolerates unavailable storage
only inside the last confirmed lease; expiry or definite ownership loss still
cancels. It does not extend task/session/fee deadlines or retry paid work. The
47 operation, 11 command and 16 worker tests, plus nine-file typing, passed.
The missing synthetic Steam grant and test-only clock errors were fixture failures,
not reasons to weaken production source or ownership guards.

The test database uses 1 CPU/1 GiB: a preceding 512 MiB catalog read caused a
confirmed database OOM. Its failed log is retained; this is not a Render OOM or
an application-capacity result. The planned application measurement remains
1 CPU/2 GiB with database/driver resources separate. Source-fixture interception
was corrected for default HTTPX clients without weakening offline socket guards.

Real TCP and Linux process tests now establish response-loss replay, unused-claim
restart, and continuation after the original report was saved. Exactly five
synthetic model boundaries per completed product were observed across restarts;
the saved plan/deadline stayed unchanged. The function-owner RLS check refuses
changed owner, request, report, cancellation, expired deadline and revoked policy,
then restores the ambient owner context. No grants or RLS were relaxed.
Receipt: queue-linux-owner-resume-b3751b4b3b2d/linux-lifecycle.json,
SHA256 7796970ea55420b179a198af46a1d9063eec541707411f307dc4f72d506945ec.
It binds 151 unchanged sources, eight stopped non-OOM app containers, separate
Linux driver/database resources, and zero live calls. A second run adds forced
restart after saved strategy and saved translation, plus graceful shutdown after
the original. Each completed with five total model boundaries and unchanged plan
and deadlines: queue-linux-checkpoints-8062da7f9ec3/linux-lifecycle.json,
SHA256 29001b52e96d7d741624407074ad4b2cf9bffab8a71ff9e41f046b7983825e0f.
Its source hashes stayed unchanged and all containers stopped without OOM.
Neither run is load acceptance. Subsequent exact formatting edits preserve the
four affected Python ASTs; the task-local format proof records that boundary.
The previous saved-original run failed because the background function owner had
no report RLS context; its failed receipt remains in queue-linux-resume-41e5f8614002.
The fix scopes the read to the immutable task owner. Unit fixture failures (an
unfinished original, an unspecified mock and an accidentally equal changed hash)
are retained; corrected focused start and automatic-product runs passed 40 and
46 cases. Broader final typing and acceptance still remain due.

The subsequent unknown-model kill test retained recovery state and risk with
exactly one dispatch boundary and no duplicate invocation:
queue-linux-uncertain-ce3f05b49adc/linux-lifecycle.json,
SHA256 4a2b5019d22fadb4dfb3917907148693c27fa35972966e4b1c6a869c70f68db9.
Its unchanged-source run exited zero; all containers stopped without OOM.
This bounded observation does not establish final unknown-fee reconciliation.

Saved-source continuation passed a forced Linux restart with unchanged collection
bytes, receipts, plan and deadlines; exactly five model stages completed without
recollection. Receipt: queue-linux-collection-b4def999b2cf/linux-lifecycle.json,
SHA256 8d5e893084b5112bd4c8422640890fc006201f0027542f0edf2d795c6da473a6.
Its 151 source hashes stayed unchanged and all containers stopped without OOM.
The accompanying focused start/automatic-product selection passed 91 cases;
11-file strict typing passed after correcting a test-command scope that had
incorrectly included verification tools. This is not full CI or load acceptance.

Fresh authentication exposed two continuation gaps: saved-source inspection
reused pre-claim eligibility after acquiring a model permit, and automatic-plan
guards still required the historical session. Inspection now requires the exact
closed collection and current successor lease. Four exact plan guards use one
internal current-task proof; non-queue execution keeps the original session
triple. No plan, source session, receipt, operation or deadline is rewritten.
Before claiming, an existing strategic model attempt still prevents retry.

The corrected saved-source/fresh-sign-in Linux run completed with exactly five
model boundaries, unchanged saved collection/receipts/plan/deadlines, exact replay
and owner isolation. Missing or mismatched owner/session/worker/fence proofs,
revoked policy and unavailable/expired source artifacts were refused. Receipt:
queue-linux-plan-session-92e6be725143/linux-lifecycle.json, SHA256
d395403a94e2531de7b27cd9a37403c2cce480826a9d20272575cc191df2b061.
Its 151 source hashes stayed unchanged; all containers stopped without OOM.
A second fresh-authentication run resumes after the original was saved, before
competition collection began. It completes exactly five model stages with the
original plan/deadlines and no repeated research generation:
queue-linux-original-auth-b3b270708c9c/linux-lifecycle.json, SHA256
1eabcd44c764f214fb52865e6d5cf785b41d427e559dcc856533f2ecdc631130.
Its unchanged-source run stopped all containers without OOM. A missing saved
collection in that earlier checkpoint is expected, not a retention failure.
These are not load, hosted or live-provider acceptance.

The preceding plan-session candidate capture was
53815992a1ce97e7c11a7d799bd5a2cde5fcc963b7d657cfa90364ba66439afb;
queue-plan-session-capture-d37b37d35010 retains six passing capture checks.
The same candidate passed 28 migration groups and 106 component groups:

- queue-plan-session-migration-efa1dd97f3dc/product-queue-migration-result.json,
  SHA256 0569f8b3d15deaca58fe002f7c893de832384e08717b76676e853f27c9f85fba;
- queue-plan-session-components-corrected-4a433a755e26/product-job-schema-result.json,
  SHA256 585ed5066e9e9de8fd52a49e9bce16c2e566537ea99a38862086ee9c4af10f51.

Both runs retained unchanged source hashes and stopped without OOM. The first
component run stopped at its stale exact changed-function list (d361c3bd6ccc;
log SHA256 8c9b24a8327d1d5715faa50472fc187143399294fa1d59b5e2e646e5e1a4d5a6).
The corrected verifier names the five added transformations and checks all 34
new functions' precise owner, search path and runtime/operator grants. An exact
edit precondition caught repeated test-list text before writing; unique-context
edits were then read back. Three affected source files pass strict typing; seven
affected files pass Ruff and format checks. Prior b2c69c3d/e3e16001 captures remain
historical. Full branch CI and the remaining lifecycle/load/UI gates are open.

Failed reauthentication runs are preserved. The first fixture expected 200
instead of the documented 202 for a nonterminal job (b4f448830966 receipt SHA256
3ddbbd32a774155bdbf3a4b5769b95304c4bd4b52c3388f94f23fc2f2ad3390e).
After correcting that assertion, 784c93fea605 reached authenticated continuation
but produced a partial result at the inspection guard (receipt SHA256
0b7919e06f07f5b1ede481b25315caf12e359b5ef7e34735285316f411dd4a23).
Both retained saved work and fees, used no live calls, and stopped without OOM;
neither is a completed recovery pass. A third run reached the historical-plan
session guard and stopped partial (eff7c29f5bda receipt SHA256
7228f8137a62f7e8607e34b3e8ae41c0112247c631815b9a74d623f522c0cbb5);
its captured database stderr identifies the strategic-admission refusal. The
subsequent passing run above resolves these two code failures within its scope.

Completed standalone extensions now have a conservative continuation path:
settled translation or strategy outputs are independently reopened and validated
before the original task finishes. No model/source plan or new reservation is
created. Unfinished or changed journals are rejected. The focused adapter suite
passed 159 cases; six source files passed strict typing and eleven affected files
passed Ruff/format checks after two test-only line-width corrections.

Real Linux SIGKILL acceptance covers saved translation and saved-only strategy:
fees, saved revisions, stage journals and execution clocks remain unchanged;
terminal replay, owner isolation and execution-input purge pass without another
model invocation. Translation passed within
queue-linux-completed-extensions-6deb4739f5f6/linux-lifecycle.json (SHA256
 d68b6db4344a7aa0f211dac0de68c0b38345355ffa98b3619b3a49125b789599).
That overall run failed at the strategy fixture's wrong model-stage names, before
its restart. The corrected strategy-only run passed without repeating translation:
queue-linux-strategy-extension-3141b5ceaee6/linux-lifecycle.json (SHA256
 b2e5e943fd5f48fbeaef0111368aac2826a30b679229ade37fcc11d077d17869).
Both runs bind 151 unchanged sources; every task container stopped without OOM.
These are lifecycle checks, not load or hosted-capacity evidence.

The preceding completed-extension capture is
8c8cd20a207af2ee0925e8b4f2d6d082909ac30d2fe684f57207d1b87490b123.
Its six capture groups passed in queue-extension-capture-e4c2c4318d09;
product-queue-migration-result.json SHA256
69db8a7881589ed5407b49b5fd862ddd292824d4655eb405535a18fe35281eb2.
It adds three tables and 35 functions, changes 22 existing bodies without changing
their ACLs, and grants two existing-table INSERT privileges only to the function
owner. The extension continuation helper is internal, with no runtime/operator
execute grant. Runtime roles receive no direct queue-table privileges.
The preceding 28/106 migration/component results above are not a final pass for
this successor; repeat those gates after the remaining recovery changes freeze.
Admission/claiming stay closed with capacity unset. Production remains SC38; no
production grant, migration or new CI has been adopted for this branch.

Standalone strategy now also resumes a closed source checkpoint before either
model stage has begun. It reuses the exact operation, source plan, request binding,
original, receipts and clock; changed authority, bytes or dispatched stages are
refused. The 166-case focused regression and five-source strict typing passed;
ten affected files passed Ruff/format. Two initial test assumptions (accounting
rechecks and a fake repository assertion) were corrected, preserving the failed
log and the no-rebinding/no-recollection checks.

The source-checkpoint capture 540539054eb0a6403e812b435bd78a5215a2c829d484614ec333d4b49828eeb2
passed six groups in queue-source-extension-capture-33ce0eae48ac
(result SHA256 d55bb4b69fff8272c9796e632ea11b6bc090cdeb36268ce5462e988b5a683adf).
Fresh-authentication testing then found that checking for no strategy attempt
inside the saved-source lookup also refused the current worker after reservation.
Restart eligibility now owns that prohibition; inspection requires the unchanged
saved-source binding and current task/session/worker/fence. New source dispatch
and the existing strategy session/fee guards are unchanged.

The fresh-session repair captured catalog
8df09ef1cde135b77f5bcec6a5f12125f663d5b49cd67d51745403e3962bab8b
with the same 35-function/permission envelope. Six capture groups passed in
queue-source-auth-guard-capture-fed958df1c36/product-queue-migration-result.json
(SHA256 0d68c33aacfb0b13aad90303a927c055aba240eaade0dae08a5ebad00e970eff).
The full migration/component gates remain due after recovery changes freeze.

Real TCP/Linux SIGKILL after standalone collection then completes only its two
unused model stages. Exact source receipts and clocks, permission revocation,
terminal replay, owner isolation and execution-input purge pass without new
source calls: queue-linux-source-extension-corrected-3473d9793d16/linux-lifecycle.json
(SHA256 648916ca843e593e0065c249701952fdc32104b3c3f5f512c4319fc6760f954b).
All 151 source hashes remained unchanged and containers stopped without OOM.
This is lifecycle evidence, not burst/load/hosted capacity acceptance.
The first run failed the unchanged 30-second startup gate (1ec43df4e319;
receipt SHA256 422bf6b668c440e9d1edd18722a6ebbb518f0afe8e55cbe1239ce7c4edc9bdc2).
Its cause remains unproved. A diagnostic run started in 16.24 seconds but stopped
at a fixture configuration error: an automatic request plan was incorrectly sent
to the legacy standalone configuration (2a4afb21b585; receipt SHA256
06808dac8023d6b7c9914e085bb8727859446489a3119d07114205029da4d6f6).
The passing fixture uses the existing finite standalone policy and exact synthetic
source targets. Neither failure caused a production or environment change.
The failed fresh-session run 462e9b7caf63 preserves the collection-binding refusal
(receipt SHA256 f1ff15935be414976a9db888b9127dcaa710a1c1e8997ee1c701d3af517d2bb2).
A corrected-run boundary fixture tried a direct model-attempt INSERT; the existing
permit trigger correctly refused it (666962f0210f; receipt SHA256
ca487dc7b45162ff6aca170ccc4ea252e39c663d45d294d4d7e96d6488187a4e).
The fixture now uses the actual permit/reservation commands and rolls back before
HTTP continuation. An earlier wrong bootstrap entry stopped at argument parsing
(c9299405cbf1; log SHA256 322b82318c7affca17ad0025d488caad6817aba49c7dc39c9b1930705e30cc0c).
These failures changed no production state and are not acceptance passes.
The corrected real SIGKILL/fresh-sign-in run passed under one CPU/two GiB:
queue-source-auth-permit-75280d5428cc/linux-lifecycle.json (SHA256
a72c1a0f4174bf817cba037f52d29be39c9d0d79fe52bf746497d35bf5897729).
It completed only the two unused standalone model stages, retained the exact
source receipts and execution clock, rejected revoked authority and a second
restart after model reservation, and checked replay, owner isolation and input
purge. All 151 source hashes stayed unchanged; all containers stopped without OOM.
This is simulated-provider lifecycle evidence, not hosted capacity acceptance.

The longer uncertain-dispatch test waited through the actual 300-second model
permit and found an overdue task still recovering. With external fee lookup off,
next_model_recovery selected the 2580-second product deadline instead of the
queue-owned model deadline (4013a5ac5e72; receipt SHA256
a369c657db48ba69c84bbc67fcf7f56c0817d9e764c2eab90601931498c34d5c).
The successor adds only queue-owned permit deadlines and already-fenced,
non-resumable queue work to that existing wake-up function. This schedules local
maintenance without enabling external lookup, changing deadlines or forgiving
unknown cost. Legacy scheduling and existing function permissions remain.
The wake-up-only capture was 7800d42fc90866454dde31fe63989037809cb34b94578a48ac92fb235fa54b4d:
queue-wakeup-capture-553dd51cf609/product-queue-migration-result.json (SHA256
5cd026139dff5d854a0c19c05c42ff23006017a407a216bd556b6835f24c2b0a).
Its six groups confirm 35 added functions and 23 changed predecessor bodies;
no further ACL, table or runtime-grant expansion. Two-source strict typing and
five-file Ruff/format pass. The first corrected run closed and released the slot,
but a new test incorrectly expected confirmed invocation count=1 despite no
retained response observation (927aeeac9771; failed receipt SHA256
fb375e5098e697de98a76069fdcc83460e92f93d7b38470d9ffa935a6139e6f6). That fixture assertion now requires unconfirmed,
not dispatched, zero confirmed paid attempts, retained liability and no success.
The corrected fresh Linux run passed: queue-unknown-unconfirmed-b1911512718c/
linux-lifecycle.json, SHA256 1fa68cddafc05fb71a9336bb6fb41526d9c9aeb62378e830bc2f9246533e67af.
It waited through the actual 300-second model deadline, independently read back
failed/input-purged/slot0, retained233572000 usd_nano unknown risk, spent0,
and verified replay without another model call. All151 source hashes were
unchanged; containers stopped without OOM. No shortened clock or external fee
lookup was used. This is lifecycle acceptance, not hosted capacity.

A further bounded gap is being verified: an independently valid saved extension
must project partial work even when the product has no full success receipt.
The candidate requires this task's settled operation, owner, original, language
and artifact hash; an unchanged parent alone remains a failed extension.
Four-file Ruff/format and source strict typing pass after literal formatting
corrections. Independent catalog capture passed with unchanged scope:
e50ed5a8e0d3fe851129756d7e495af71d2ac9e919ff0141232e740a234b1522;
queue-partial-capture-4b2202dee019/product-queue-migration-result.json, SHA256
d0813dd5db206ab6966017c539cda37daa46fc1a8b967d4db3ec99d4cc2ba978.
The first Linux case passed the intact/missing/changed-byte translation guards,
then stopped because its new assertion used a nonexistent issues field. The
saved format uses untranslated_unit_ids; only that test assertion was corrected
(6577a608473a; failed receipt SHA256
7171b298cfe1c50e3648f18743c15fd690f4b762953f1255df8fa00f125b52c5).
The second run passed partial translation after real SIGKILL, but strategy
cancellation stayed recovering (9f9b66cadaee; failed receipt SHA256
bae338a0d04631641f23d31526c51048634297435cdcdcb2b07ded6e644368d6).
Rollback-only diagnosis found two gaps: committed cancellation did not wake the
sleeping recovery loop, and background terminal projection lacked the job owner's
RLS context. The repair notifies the existing loop after confirmed cancellation
or orphan reconciliation, and scopes/restores the exact job owner during terminal
projection. It grants no additional access and does not retry an unknown commit.
119 focused cases and four production-module strict typing pass; seven-file
Ruff/format pass. Two preliminary focused typing commands failed test-module
mapping; complete src/tests typing remains due, without exclusions or suppression.
The new independent six-group catalog capture is
b95bf699d4a9be8dbaa5745f91c77b03555c1fb7ff54167405686d0b2cfaa8f6:
queue-terminal-context-capture-9faa43223642/product-queue-migration-result.json,
SHA256 8bd85918c1f7d057b3e32fb546f5efd5eb6ffed037b90241b750bb0f627b6b8c.
Its scope remains three tables, 35 added functions, 23 changed predecessor bodies
with existing ACLs and two existing no-login owner INSERT grants. All151 source
hashes were unchanged and the isolated database stopped without OOM.
The corrected partial-result Linux run passed both translation and strategy:
queue-partial-context-notification-fc5945f8fb10/linux-lifecycle.json, SHA256
b3541576326ad8bef96b3fd4d9b245b30fcfe29a32067031693846b9a0fa58a9.
It used actual SIGKILL, HTTP recovery/cancellation, unchanged saved revisions,
fees and execution clocks, no repeated model dispatch, input purge and owner
isolation. Missing/changed artifacts were refused; absent/foreign ambient owner
contexts were restored. Independent terminal readback confirmed both partial
states with input purged and worker released. All151 source hashes were unchanged;
containers stopped without OOM (application peaks up to281620480 bytes). This is
lifecycle evidence, not load or hosted capacity. No production adoption occurred.

Completed saved translation and strategy outputs also pass actual SIGKILL followed
by fresh synthetic sign-in and explicit task reauthorization. Each uses a fresh
isolated fixture: queue-completed-translation-auth-57e4910c36be/linux-lifecycle.json
(SHA256 9d69f7762b590b6a700027166a711d1f8540aceb0d2cdc4d2114ba6aa2091c31)
and queue-completed-strategy-auth-bcaff1fec232/linux-lifecycle.json
(SHA256 86f92a4dc22cdb3661dd782277b0158ecaf01b777f9e1a3ec06c143064f49e0e).
Both preserve the original request, saved revision, settled stages, fees and
execution clock; replay adds no call, input is purged and owner isolation holds.
The final model-boundary totals remain six and seven respectively, including
five stages of the earlier root. All151 source hashes were unchanged in each run;
containers stopped without OOM. Application peaks were301867008 and285548544 bytes.
These are one-CPU/two-GiB lifecycle checks, not sustained or hosted capacity.

The final-candidate migration gate first exposed an unused-start replay gap:
the extension service sent a same-lease confirmation through checkpoint recovery
(197968c5b0dc; failed log SHA256
c5ddcb0084ceaf092655db9776ae0a6d14f8b858735c6baa6e2cdbc79129f511).
The service now uses the existing guarded SQL start-replay path for that lease's
still-planned journal and returns no execution authority. A newly claimed worker
still needs the original checkpoint checks. The 127-case targeted regression,
source strict typing and three-file Ruff/format pass after literal formatting
corrections. No SQL definition or privilege changed in this repair.
The corrected fresh-cluster migration passes all28 groups against b95bf699:
queue-replay-corrected-migration-0da056afc6c5/product-queue-migration-result.json,
SHA256 092afe4032ea3e37bfbb745fbff9146b687bb051e8ef5cd7283e54bdce00691e.
This includes atomic rollback/data preservation, catalog-tamper refusal, exact
ACL differences and restricted application/password/operator consumers. Source
hashes stayed unchanged and the isolated database stopped without OOM. Complete
protected components initially stopped during installation because their exact
change inventory omitted the recovery wake-up function already covered by the
full migration gate (56f6375e0a92; failed log SHA256
779d66100a7cf785d665d6dab856a6b82802dc99c2aaa28d593938e1109d8fe9). The inventory is corrected; exact definition/ACL
assertions remain. The database stopped without OOM and all151 source hashes
were unchanged. Corrected components, including the new synthetic UTC allowance
boundary, remain pending. The next run (34bd600a3590) reached the new UTC
fixture but its synthetic future date was correctly refused by the current-day
allowance guard (failed log SHA256
4cef40bbb0650d9f6029ea6f547a0c4b7e5eb83c1f91a9d4df8488a52084a685). The corrected verifier retains that refusal and
uses a rollback-only prior-day pending row under all table/trigger constraints;
it does not change the clock or relax date validation. The failed fixture stopped
without OOM and unchanged151 source hashes. No production adoption or Git
delivery is claimed here. The corrected protected component run passes107 groups:
queue-components-utc-current-046054feb373/product-job-schema-result.json, SHA256
fa0293148cda2f5cf1d03586f286b0f1d8b06a0e99f60a4181f9aee5d180e24e.
Current-day allowance still rejects future-date reads; a rollback-only prior-day
pending record does not consume today's quota, and all six current usage/reservation
limits still refuse. No daily attempt or paid call is created. This complements
the existing cross-day domain/repository checks; it is not an actual wall-clock
midnight HTTP run. All151 source hashes stayed unchanged; the fixture stopped
without OOM. The original failed checks remain above.

The dispatcher/operation checks cover commit-before-start, scope/fence/lease
loss, cancellation/draining, saved-output readback and retained partial/unknown
work. Real-session synthetic HTTP checks include ten extension, twelve report,
one validated Steam and five regeneration cases: exact replay, CSRF/origin,
owner isolation, consumed/expired intent, changed pairing and deleted parent.
Regeneration also has nine operation-level cases. Resource/lifecycle checks
cover owned closure and default-off behavior; retained SC39 tasks remain readable
and cancellable with the worker flag off. SC38 returns an explicit unavailable
list capability without querying queue tables. The 59-file typing and 60-file
Ruff checkpoint preceded the latest retained-read changes. Current complete src/tests strict typing passes
all1353 files (queue-final-src-tests-typing.log, SHA256
332f3066377c024fb721796572bd91745f360da4270876bce42747b7f004b77a);
all151 source hashes stayed unchanged during that check. Current132-file Ruff
passes; format checking identified one worker condition wrap and two verifier
files for literal cleanup. Final formatting, actual CI and delivery remain due.

The UI now distinguishes accepted waiting, preparation, actual stage, recovery,
authentication required, cancellation requested, terminal and unknown states.
A bounded owner list restores tasks without browser storage; recent finished work
is collapsed until selected. Reads never resubmit work, and account invalidation
discards late results. Targeted protocol/store tests passed 60 cases, followed by
22 UI cases after exact request-count expectations included the new list GET.
TypeScript build-mode checking passed. Polling now serializes slow reads, pauses
when hidden and uses bounded backoff with jitter (24–72 seconds, not an ETA).
Only selected server-state fields reset backoff; reordered JSON keys do not.
The focused polling/protocol run passed 34 cases. Real browser/zoom acceptance
remains due.

Failed fixture runs remain task-local: policy/version setup, audit/risk deltas,
nested loops, strict receipt shapes, wrong session fields and returning-account
sign-in. A SQL literal-edit error was caught at readback and repaired; a later
capture failed on an unparenthesized CASE comparison, then the repaired SQL passed
capture, migration and components. Retained-read tests initially used an invalid
synthetic password policy; both profile cases passed after correcting that fixture.
The UI's initial extra-GET assertions and missing request argument failed before
correction. No failed or unrun result is relabelled as passed.

The first real Linux 20-owner burst (7d25df51b7d3) failed before worker release:
14 durable admissions, five503 responses from SQL lock timeouts, and a separate
409 saved-capacity refusal. Four timeout statements were password-revalidation
claims on advisory18417/22; one was daily-execution locking on18413/14.
Worker/recovery lock waits also occurred. No model dispatched; independent
readback found spent0/held0/active0 and zero daily attempts. Application
peak372592640 bytes; no OOM. Result SHA256
4823b7c3bb29aa1a943efe11ef7876faac16e612f488d37eea2c57fff7227f83.

The later ea22fcb93cf0 precondition check failed before its burst because the
bootstrap administrator had eight historical fictional reports, not five.
Corrected run838b108a26ff retains the capacity refusal/no-task/no-fee check, then
deletes four fictional reports through the owner's API. All20 submissions were
accepted, but only the original three accounts completed. The17 new accounts
correctly failed a fee guard: SC35 creates a continuing NULL owner total, whereas
this fixture uses finite global totals. The fixture now aligns each new owner
with its existing bounded USD10 total and one active operation; ordinary daily
limits and exemptions are unchanged. This does not resolve the earlier five503s.
Result SHA256496fff581290b8247a2a790711486cefc2505fe8b7ab0ba4d8b9c7e6ea6c683b;
independent final readback: three paid attempts/complete successes, spent299100
synthetic units, held0/active0. No real provider or production operation occurred.
The earlier2350a7292408 bootstrap guard failure remains in its retained log
(SHA2565fcb29158514af1e0f64316f887935145025cac1e01219c7f8ce53315edc346e).

Evidence correction: earlier prose counts of151 sources are superseded by the
actual stored maps, which bind146 distinct paths and omit seven subsequently
added files. They do not prove coverage of every current source. Run838b108a26ff
uses an explicit154-path manifest including the cleanup test; all stayed unchanged.
Original manifests and failed outcomes are preserved.

After checking exact task labels, stopped containers, empty endpoints and ended
manifests,29 old internal networks were retired; the three unrelated networks
remained unchanged. Containers, logs and evidence were retained. Nine focused
retirement checks pass. The host verifier's --retire-network completion step
requires the ended manifest and repeats ownership/in-use checks, saves a receipt,
removes only the exact network ID and independently reads back its absence.
The task finalizer now calls it after database readback/log capture/shutdown;
run838b108a26ff exercised that completion path. No pool or Docker global setting
changed. Lock diagnosis retains bounded SQL timing without query parameters.

On November 28, 77 archived offline batches matched their task IDs, images,
completed receipts and saved workload logs. The inventory after retirement
confirmed removal of 111 stopped containers and 34 private database volumes.
The other 43 databases retained diagnostic logs. No image was removed. The
first final inventory query timed out. A separate read matched every remaining
container, volume and image to the original inventory less those exact IDs.
The queue finalizer now archives clean, successful fixtures before removing
private anonymous storage. Failed runs, shared volumes and diagnostics remain
available. A Docker smoke check observed one container, one volume and the
owned network disappear after log capture.

The fee-aligned309dd3d05907 burst reproduced contention independently of saved
capacity:18 accepted and two503s on the daily-execution mutex; no dispatch,
attempt or fee. Timing showed candidate reads/compilation inside that global
critical section. The candidate is now prepared without that mutex; atomic SQL
admission still locks and revalidates policy, identity/proof, priced stages,
quotas and capacity before storing acceptance. Execution retains its lock order.
The76 focused cases and canonical1354-file src/tests typing pass. An initial
cleanup-tool typing failure was repaired with annotations; a tests-only typing
invocation could not resolve the project roots and is not a pass.

Post-fix9b03600a1592 still accepted18 and returned two503s, now both in password
revalidation's18417/22 mutex. No models, daily attempts, held/spent fees or active
execution remained. This is partial diagnosis, not a concurrency pass. Results:
309dd3d05907 SHA2568673845ac1bf62337db69adfd592f92f9529f206b7d8a7feb9d221e452efd9b2;
9b03600a1592 SHA256a1a2118ea3738cf24db5ff442a7d92b4e30af7a085a825d83d344fa6fb7d8a39.
Both154-path manifests stayed unchanged; both networks retired after readback.
Including838b108a26ff, three new completed batches exercised final cleanup.
Independent final inventory has no remaining queue-test network or running task
container; the same three unrelated networks remain.

The bounded blocking graph in f4015c30ab54 captured84 samples and reproduced
16 admissions/four password-mutex503s. Successful SQL claims could remain idle
in transaction while awaiting the application's separate COMMIT, retaining the
tenant mutex. No attempt/model/fee occurred. Result SHA256
91d6e10fdf8f1afadfc1bc6caa6ddbb27840df28fb125b178c09d0d79c0bb4db.
The gateway now executes each single atomic function call in an autocommit
connection, releasing locks at the server command boundary. SQL bodies, lock
order, security checks, timeouts, provider limits and uncertain-result refusal
are unchanged. This uses [Psycopg's documented single-command transaction mode](https://www.psycopg.org/psycopg3/docs/basic/transactions.html#autocommit-transactions),
not removal of the function's atomicity. All130 focused password/callback tests
and canonical1354-file typing pass. The first focused run failed an old route
count; the corrected assertion explicitly includes the three approved queue
lookup/action routes and retains the exact recovery-route difference.

Counterpart3d29ba482c9b passed20 admissions,20 completed jobs, one product attempt
each, FIFO claim order, owner isolation, saved-result reopening and input purge.
The100 synthetic model stages used the unchanged two-slot limits. Separate
readback found20 attempts,20 completed jobs, no retained input or pending hold,
and active0/held0/spent1994000 synthetic units. Its ad-hoc success-count SQL read
state->>'successful_report', a Python property absent from serialized JSON; NULL
silently excluded every row. The returned zero is invalid, not an actual count.
The workload verifier separately parsed each ProductAttempt and asserted that
property; this does not replace the failed independent readback. The original
result, correction and new unavailability receipt are preserved.

The corrected offline readback uses stored kind/result after full model validation,
then compares all attempts in each owner/day against the actual persisted
`daily_product_days.usage.successful_reports`. It cross-checks scoped task state,
verified result/original ownership, request binding, saved report state and artifact
hashes. Partial/failed requests have no full-success receipt; saved partial output
and unknown fees remain. Missing fields/rows, malformed receipts, wrong counters
and inconsistent task/report bindings fail explicitly, never default to zero.
The load runner now retains a read-only repeatable snapshot and its hash before
validation and before database disposal; previous evidence cannot be overwritten.

Original-batch recheck remains **NOT PASSED**:3d29ba482c9b's database was on tmpfs
and had already stopped. Retained logs/aggregates do not contain the complete
attempt/day/report rows. The relevant partial/failure diagnostic records also
lack those complete snapshots. No database was restarted or report regenerated
to manufacture replacement evidence.31 new synthetic snapshot/boundary cases
and46 existing accounting/saved-evidence cases pass; targeted typing with src
(750 files), lint and format pass. The initial tests-only type invocation omitted
source roots and failed; the corrected invocation passes. These checks validate
the verifier, not the lost batch or real PostgreSQL execution of its new query.
Current production counting logic is unchanged. The original independent
readback remains NOT PASSED; its invalid zero is withdrawn, while its separate
valid workload checks remain. The following new batch supplies only the missing
terminal cross-check and does not retroactively pass the old batch.

Minimal successor36d25f4d03fb (October19) passed the protected HTTP/worker path
for one complete, one partial and one failed report, using synthetic provider
responses. Before stopping PostgreSQL, the corrected read-only query checked
all three task/attempt bindings, their persisted owner/day counters and both
saved reports' artifact hashes. The complete case counts1; partial retains its
saved original and counts0; failed has no saved original and counts0. The three
stored daily counters total1 full success and3 paid attempts. Missing fields
were never substituted with zero. Final active/held/pending/input counts were0;
219250 synthetic spent units were preserved. Reopening, replay and owner
isolation passed. Combined raw snapshot SHA256:
5edceaf25c936dc1c188960ffa861f22219b07839f4ad14427f51fbfde40f5a1.
All176 frozen source files stayed unchanged. Snapshots, receipts and logs were
retained before database stop; the exact empty network was retired after all
six owned containers exited. No live calls or production operations occurred.
This closes the missing three-state independent-count check only; overload,
sustained arrivals, overlap, browser and actual CI gates remain open. Existing
77 verifier/accounting regressions are reused; the three added runner paths
passed lint/format and real isolated PostgreSQL execution. Initial formatting
and exact-edit count-check failures were retained and corrected.
Original20-request batch result SHA256:
ca14eff16b2832bcdbb6de2f5633a4c93c6967fce25a9364495c8299a89b3316.
No lock timeout or idle password-claim transaction was observed in that original run.
Acceptance p50/p95/max was9.85/10.73/10.81 seconds; completion after worker release
262.37 seconds; wait p50/p95/max108.13/231.70/233.35 seconds. Application peak
573931520 bytes, no OOM. These instrumented synthetic timings still leave slow
admission to investigate; they do not establish hosted throughput or real-provider
latency. Full-capacity refusal passed separately before synthetic report removal.

Both new batches retired their empty networks after readback/log capture and
shutdown; all containers/evidence remain. The original start maps cover154 paths.
The counterpart's three additional changed paths were captured only in a157-path
mid-run observation; both recorded sets stayed unchanged through completion.
That observation does not replace a complete start manifest. Future runs must
pass an explicit path list to hashing, avoiding the REPL helper's captured old
list. No Git/CI delivery or production change is claimed for these drafts.

The next50-owner batch3ec51a3fea66 had a complete160-path start manifest;
all bytes remained unchanged through the workload. It failed during admission
with HTTP ReadTimeout before worker release. Read-only state was20 queued jobs,
zero daily attempts/counters and zero model/held/spent/active execution. The
separate saved-capacity409 check passed. Database logs contain18 password-claim
mutex timeouts and one worker-claim timeout; missing client responses cannot be
classified as observed503s. The load driver's first exception discarded its
response list; its new typed observer retains all responses and marks transport
loss as unknown, with no retry or relaxed acceptance/timeout. Four focused cases
and canonical1356-file typing pass; lint/format pass after exact line wrapping.
Initial typing exposed duplicate imports of full fixture helpers; separating the
pure observation function resolved those imports without changing test assertions.

The new PostgreSQL readback queries executed read-only before this workload and
correctly rejected a nonexistent request. At its end, the internal-network change
made host forwarding unavailable; the retained connection failure was followed by
read-only psql inside the existing database container. Its real queued-state
snapshot was correctly rejected as nonterminal, not assigned a zero success pass.
Snapshot SHA256 d82191396b73bd12fa067db1de608c8dca24c3eae7b767f448fccf5a78ef6262;
load-result SHA256 f5742ce7fb011794be1cd1e4ec21cef918a4376e5c4281c13766d9f32b3b623c.
The initial host launch also stopped before app/driver startup until the exact
internal network was prepared. These failures remain recorded. After snapshot,
logs and source hashes were retained, the batch stopped and its proven-empty
network was retired; containers/logs remain. No report was regenerated for the
readback, and no product counting/fee rule changed. Terminal independent
acceptance remains NOT PASSED; these observations do not replace it.

Uninstrumented counterpart6fd1a14e0f34 reproduced the admission problem with
all162 workload source hashes unchanged. All50 client outcomes are retained:
20 accepted/queued,12 explicit queue-full429 responses and18 HTTP503 responses.
Database logs independently contain18 password-claim mutex18417/22 timeouts;
this is separate from the saved-capacity refusal. No request reached execution.
Read-only state is20 queued jobs, zero attempts/daily rows/reports and no model
or fee activity. The corrected verifier rejected this nonterminal snapshot;
SHA256490956450c439c51b0c5b83ac431747e2a76e2670c17dcfedee45e9a2e03c8e7.
Disabling SQL tracing/lock sampling did not remove the failure. App peak was
561942528 bytes, with no OOM. The database and all batch processes stopped;
its empty owned network was retired, retaining containers, logs and snapshots.
The lifecycle runner now captures the same independent snapshot at existing
report completion/failure checkpoints before disposal. Ruff, format and CLI
import checks pass; this hook is not new terminal acceptance evidence.

The local shared-observation candidate preserves every frozen predecessor guard
through the fresh decision, replacing only its tenant mutex with a shared lock.
Stale observations end that transaction before entering the original exclusive
claim; uncertain failures do not fall back or retry. SC38 retains its old path.
Capture44eb38e62e30 and independent migration8c24855d1af4 agree on catalog
af8855ef507fcef8aa8bf45dfeea180b6fe9539b20851ed649b3147b9ad4441e.
That predecessor candidate added36 functions: one extra function is executable only by the
existing password-revalidation role; no login role or direct table grant is added.
All32 migration groups pass, including actual concurrent different-owner probes,
exclusive-writer exclusion, principal/ACL admission and unchanged data. The144
focused password/callback/resource cases and canonical1358-file typing pass.
Initial capture4e749be7295d failed a schema lookup before its role switch;
independent readback proved SC38 and no candidate objects after rollback. Its
failed log/readback remain; the role-order correction was checked on fresh data.
All three ended databases are stopped, with logs/manifests retained and no custom
network to remove. This is isolated evidence, not production adoption or a load pass.

Same-scope50-account load b0fc744a71f4 still failed: seven clients received202
and43 recorded ReadTimeout/unknown, while independent SQL found20 queued tasks
(13 persisted without a received response). No attempt, daily row or model
dispatch exists;20 product reservations remain, with model active/held/spent zero.
The corrected verifier rejects the queued snapshot as nonterminal; SHA256
e7051fc27c5bd599243dc00f6da3e348a53b94619147d52f2fee1d6fff108e10.
All166 workload hashes were unchanged; app peak536952832 bytes, no OOM. The
workload log has one worker-claim18413/14 timeout and no password-mutex timeout;
this does not establish acceptable HTTP latency. Original responses, PostgreSQL
logs and snapshots remain; all batch containers stopped and its empty network
was independently retired. No request was regenerated to make readback pass.

A separate no-network driver measurement found50 concurrent HTTP-client
constructions cost5.83 seconds wall/5.61 seconds CPU before any request. Client
construction now precedes the burst barrier, retaining one isolated client per
owner, no preconnection, the same50 requests and15-second response timeout.
This removes measurement overhead; it does not establish an application fix.
Counterpart c358524f9d05 still failed: all50 responses were ReadTimeout/unknown;
independent SQL found20 queued tasks and20 pending product reservations, with
no attempt, daily row, saved result or model active/held/spent activity. The
corrected readback rejected the nonterminal snapshot, SHA256
ccf1cec2fdee054cb976f1665dde326bebb9ca72ad9f62c153a38fb568fe0b55.
All166 frozen sources stayed unchanged. App peak549523456 bytes; no OOM or
workload PostgreSQL error was recorded. Bootstrap negative-test errors remain
separate. The complete response list, row snapshot, accounting and logs were
retained before database stop; the empty owned network was independently retired.
No report was generated to replace lost independent evidence.

A bounded worker observer separates scheduling from execution without retaining
arguments, results or exception messages. Ten observer tests and canonical
1359-file typing pass; the initial command-scope/import/generic typing failures
were corrected, with logs retained. Timing batch5fc8780188fd still had50 client
timeouts and20 queued tasks, no dispatched attempt or model fees. Its corrected
nonterminal readback fails as expected (snapshot SHA256
4239169f1e2aa4f919993352f46823ea1e69d5ee358949679daa74931c08295c).
All168 frozen sources remained unchanged. Of1889 bounded timings, none dropped:
burst replay/identity/acceptance execution medians were5.014/3.867/3.453 seconds,
plus scheduling waits. These overlapping samples are not summed as CPU time.
A five-pair read-only comparison on the same stopped-workload database found
full catalog transfer about1.85MB and application CPU25–32ms per call; a
server-side digest of the same catalog reduced application CPU to1.5–1.8ms.
The probe excluded outer schema/type/trigger checks and is not a validated
replacement or capacity pass. No runtime check, pool, timeout or quota changed.
App peak565624832 bytes, no OOM. Row snapshots, logs, timings, probe output and
hashes were retained before database stop; its empty owned network was retired
with all containers retained. No historical report was regenerated for readback.

The local compact-transfer candidate hashes the entire same bounded JSONB
catalog in PostgreSQL and retains all outer schema/type/trigger projections,
overflow sentinels and per-transaction validation. No catalog result is cached.
Capture a07820e6763b and independent migration727315668391 agree on compact
fingerprint2fa93c582e52969ffc5b7fe36536d2a47615cc11c337a9720ee23afda2ecfe81;
the complete catalog remains af8855ef507fcef8aa8bf45dfeea180b6fe9539b20851ed649b3147b9ad4441e.
All32 native groups pass, including restricted consumers and real RLS, column,
schema/type, function body/config/ACL, trigger and overflow drift refusals.
Fifty-four focused catalog/transaction/readback tests and1360-file typing pass;
initial test formatting feedback was corrected. Both databases are stopped,
with frozen-source manifests and logs retained; neither used a custom network.
This changes only the local SC39 runtime projection, not production or DDL.
Counterpart38fb77c34d8c failed with50 ReadTimeout/unknown responses. Unlike
the earlier batch, independent capture found no persisted task, attempt, daily
counter, report or model activity; no pending product reservation or fee exists.
All50 explicit request IDs remain in the corrected capture. The verifier rejects
missing scoped tasks rather than reporting zero as a successful acceptance;
snapshot SHA256a5695246f368ff9e27811ac52bc29f6694c6df15122e0d220b2b84f60b02b793.
The initial ad-hoc scope check encountered SQL aggregate NULL, and the first
capture helper lacked its package working directory. Both failures are retained;
the unchanged verifier then captured the existing rows read-only. No task was
resubmitted. App peak201715712 bytes, no OOM; different reached states prevent
treating this as a like-for-like end-to-end memory improvement. All169 sources
were unchanged; no workload PostgreSQL error was logged. Logs/rows/hashes were
retained before stop, and the empty owned network was independently retired.
The compact projection has safety/equivalence evidence but has not solved latency.

Correlated observer batch d542ae13a5f9 (October19,15:06–15:09 UTC) retains
all171 start hashes and records4059 admission /1896 worker events, zero dropped.
The bounded tool records anonymous sequence, operation label, timing and status;
it never records SQL parameters, request bodies, credentials or query text.
Sixteen observer/submission tests, Ruff/format and1361-file typing pass. The
same50-owner burst still has50 client ReadTimeout/unknown outcomes. Server
response attempts after disconnect are400 at median17.13s, maximum19.14s;
they are not delivered rejection or acceptance receipts. Replay/identity/admit
worker medians are5.004/3.871/3.596s, with additional scheduling waits.
Password checks median0.183s /maximum0.887s; no admission observer event dropped.
The SQL/worker/password intervals overlap and are not summed as CPU. These
measurements narrow the diagnosis but do not establish a single root cause.

Corrected independent readback of the existing50 requests finds20 queued jobs,
no attempt/day/report rows, no model queue rows, and active/held/spent all0.
The20 pending product reservations are distinct from model execution holds.
Terminal verification correctly fails on nonterminal jobs, without defaulting
missing success fields to zero. Snapshot SHA256:
2f89fb6ccd2b4c460e919619ae821d8f7f696196e541a3e9b201fdf4f906605c.
The initial full-save-capacity refusal remains separately passed. No product
rule, timeout, slot/pool limit or fee was changed, and no report was regenerated
for this readback. Peak application memory204636160 bytes; no OOM. Rows,
logs and timings were retained before stop. The controller timed out during
Docker stop; independent inspection confirmed all four task containers exited.
Its verified empty internal network was then retired; containers/logs remain.

Transaction initialization follow-up (October19): authenticated transactions now
set the same owner/proof/worker values and5s statement /1s lock limits in one
statement. Owner checks and live authorization/catalog validation remain; no
pool, deadline, slot, counting or fee rule changed.59 targeted tests and complete
1361-file typing pass. Native batch2ec1291fc0f7 passed all32 existing groups,
including new same-connection setting checks after both commit and rollback.
Initial formatting and exact-edit postcondition failures were corrected and retained.

The comparable50-owner batch9805f15c7e88 still failed: all50 client outcomes
were ReadTimeout/unknown. This is not a capacity improvement or delivered refusal.
Read-only capture found13 queued/pending jobs, no attempt/day/report/model rows,
and active/held/spent all0. The corrected verifier rejects these nonterminal jobs;
it never substitutes zero for a missing success field. Snapshot SHA256:
474a64fdae73274d062533c379f9f36b6d13aa037663279374fd32e7999bcaaf.
The separate saved-capacity refusal passed. All174 source hashes stayed unchanged;
application peak204255232 bytes, no OOM. Logs and snapshots were retained before
stop; all four owned containers exited and the exact empty network was retired.
The first timing summary included the separate capacity request and selected the
wrong password event kind; its corrected companion preserves that original and
restricts statistics to the50 burst requests. No failed result was overwritten.

Single-statement catalog follow-up (October19): read-only task163cc9331248
compared body digests, row digests and one-statement assembly. The selected
one-statement snapshot preserves the existing full/compact fingerprints and every
field, ACL, trigger and overflow bound. It avoids five round trips per catalog
check; it does not cache across transactions. The alternative digest formats were
not adopted. Alternating native query samples were47–59ms for the selected form
and57–76ms for six statements; these are synthetic microbenchmarks, not hosted
capacity.70 focused regressions,1361-file typing and independent native32-group
batch358e913c4a0e pass, including changed-catalog refusal and existing permissions.

Comparable burst ca52bf703d46 still failed all50 client requests with ReadTimeout;
no capacity improvement is claimed. Its read-only snapshot has20 queued/pending
jobs, no attempt/day/report/model rows and active/held/spent all0; nonterminal
independent verification correctly fails. Snapshot SHA256:
6bc6793a97aa696294ff3ef7d577c4fa2871af3da466421c93b7937e8e69bf50.
The separate saved-capacity refusal passed. All174 source hashes stayed unchanged;
app peak203153408 bytes, no OOM. The2942 admission and1893 worker observations
dropped no events. They retain substantial waits before first SQL as well as
catalog execution and worker scheduling; no single cause is proved. Logs and
snapshots preceded shutdown; all four containers exited and the owned empty
network was independently retired. No report was generated to replace a missing
readback, and no timeout, pool, concurrency, product count or fee rule changed.

Connection-boundary observation (October19,4293c4ce0b58) narrows the wait:
361 reused acquisitions had median0.779s/p95 3.501s/max6.500s;27 new connections
had median0.009s/max0.189s. Acquisition includes pool checkout, pre-ping and
scheduling, so this does not prove pure pool wait or justify a larger pool.
All50 client outcomes remained unknown, with20 queued jobs and zero attempt,
report or model-queue rows; active/held/spent were all0. Corrected readback rejects
nonterminal jobs; snapshot SHA256
750ab9bb7802b5da38355904a5e021cb370618b60a123399ebcc8f9d9c6703e2.
The separate saved-capacity refusal passed;174 source hashes stayed unchanged.
All five containers exited after capture; the exact empty network was retired.
The first probe failed before DB access because its script path omitted tools;
the corrected launcher performed only the same read-only capture. Observer
regressions pass13 cases, lint/format and fresh-cache1361-file typing. Preserve
the outer-tool interruption, source-root/cache typing failures and exact-edit
postcondition failures; no assertions or runtime limits were changed for a pass.

Normal-report transaction follow-up (October19,7f2f28c9061e) put exact replay,
identity/window validation, plan quotation and atomic queue admission into
one owner-authorized transaction; the later short-lock change below supersedes
that transaction boundary. Existing SQL checks, parsers and completion
reauthorization remain. One-shot Steam supplement preparation stays outside the
transaction. No source/model IO, permission, limit, counting or fee rule changed.
The original133-case run had132 passes and one incomplete mock failure; the
corrected affected52 cases pass, plus46 supplement/local-flow regressions,
1362-file typing and lint/format. Initial mock, import-order, distribution-name
preflight and exact-edit postcondition failures remain in local diagnostics.

The comparable50-request burst returned20 accepted,24 explicit queue-full
refusals and6 HTTP503 responses; no client ReadTimeout remained, but admission
still fails. All six errors were1s lock waits in research_trial_window at the
shared fee advisory lock(18413,14). Existing transaction consolidation alone
has not solved this contention. The separate full-save-capacity refusal passed.
Read-only capture before stop found20 queued/pending tasks and retained inputs,
no attempt/day/report/model-queue rows, and active/held/spent all0. These are
nonterminal observations, not a successful-report count. Corrected terminal
verification fails explicitly. Snapshot SHA256:
09de2da003f861063dc2184bd9bf402565baa74cc163da1dfdf7cffdc65899f7.
All176 source hashes stayed unchanged. Logs, raw snapshot and accounting preceded
database shutdown; all four containers exited and the exact empty network was
independently retired. No production operation or real-provider call occurred.

Short-lock follow-up (October19,6bd463941546) commits verified identity/grant
preparation before quoting/admitting in a fresh owner-authorized transaction.
Exact replay, current session/policy checks and atomic cost/queue admission remain;
no provider work is permitted by the preparation commit.99 focused transaction,
worker-start and protected-report cases pass, plus1362-file typing and lint/format.
The frozen50-account burst still FAILED: all50 clients reached their unchanged
15s read timeout. Server timings recorded16-24s completion and no SQL lock error;
102 complete catalog checks had median1.307s/p95 2.887s. This measured overhead
does not authorize caching authority or omitting checks. A bounded read-only
query comparison(ad27cbcc8e9e) preserved all metadata and hashed all878066 source
bytes across252 functions. Seven alternating samples after warm-up reduced the
median from64.3ms to53.8ms(about16%); no representation/fingerprint change was
adopted because this did not establish a burst-level improvement. Its176 source
hashes were unchanged; zero product/provider work and accounting were read back
before stop, and both containers exited before the owned empty network retired.
The first single-transaction run's six503s remain a distinct failed result,
not a capacity refusal.

Before stop, corrected independent readback saved20 queued/pending tasks with
inputs retained and no attempt/day/report/model-queue rows; active/held/spent were0.
It explicitly refused terminal acceptance. These are unknown client outcomes,
not failed-generation or zero-success conclusions. Snapshot SHA256:
dbd44ae66d560dbe484bcae91b2036c55420bcd404fb575b7285410c70fedcc5.
The separate full-save-capacity refusal passed. All176 source hashes were stable;
snapshots/accounting/logs preceded shutdown. All four owned containers exited and
the exact empty network was independently retired; containers and logs remain.

A submission-work gate candidate now limits concurrent short admission workers
to two per application. Waiting HTTP requests use no worker thread; all product
submission routes share the same gate. Durable capacity, model slots, SQL
authorization/accounting and the15s diagnostic response bound are unchanged.
Cancellation before admission performs no work; cancellation after entry drains
the active transaction before releasing its slot. This is not a capacity pass.
80 focused transaction/runtime/HTTP cases and1362-file typing passed. The next
extension/lifecycle run passed54 and failed one stale shutdown assertion: it
expected an unfinished journal to close during deployment, contrary to existing
finite-lease/checkpoint recovery. The test now requires draining before resource
closure and preserves that journal; the corrected17 lifecycle/worker cases pass.
No runtime behavior was weakened to satisfy the test. Original failures remain
in the task-local admission-gate logs. The frozen successor e555c715e8ff FAILED
the same50-account workload:20 clients received202,16 explicit queue-full429,
and14 ReadTimeout. No SQL lock error was recorded. Before stop, independent
readback found the same20 queued tasks; none of the14 unknown clients had a task.
No attempt/day/model queue was created; active/held/spent remained0. These are
nonterminal states, not a successful-report count. The snapshot SHA256 is
a6147922416a7264c85afc7f70713ef31538737269bc346f68e3642428e005ce.
All177 source hashes were unchanged; readback/accounting/logs preceded stop, and
all four containers exited before exact empty-network retirement. The outer8s
readback client wait ended first; inspection proved the same container finished
capture successfully at11s. It was not rerun or mistaken for terminal acceptance.

The next local candidate adds one guarded, non-reserving preflight to reject an
already unavailable queue before identity preparation or quote compilation. It
reuses exact request replay and current owner/session authorization; a clear
preflight is not admission, and final atomic SQL is byte-identical.183 focused
repository/transaction/worker-start/report cases pass. The37-function catalog was
observed on isolated batch16f7c8201cad: full SHA256
189c9c328a97629a76101647810cdfc8d621815e17212ce71ceb1875552bcd23,
compact90bd558967e4189aec24803c3cbca7da05e4509c790b9768b6bd80b8cbc01f24.
Removing only the new preflight from the snapshot exactly reproduces the previous
catalog; all252 prior function bodies/ACLs are unchanged. Both connections agreed,
predecessor data survived and queue revision1 remained closed/unset. This is
structural observation, not migration or capacity acceptance. The first final
inspection used an unqualified nonexistent table and failed read-only; the corrected
contract-version query was saved before stop. Independent fresh-cluster migration
validation remains required; previous36-function evidence is not relabelled.
All177 source hashes were stable; the stopped container/logs and shared bridge
were retained. Production remains
SC38 with no new permission, configuration or call. Capacity remains unaccepted.
The first capture25e70af6b388 stopped before SC39: its extra synthetic login was
rejected because stored session time exceeded the request observation; the later
three clock samples were within host brackets and do not prove a persistent drift
or fix. A schema-only capture a0b624e57a1e then lacked the existing NOLOGIN
administration fixture role and rolled back at SC21. Both failures, unchanged177
source hashes, readbacks and logs were retained before stop. Neither installed
the preflight or dispatched providers. The corrected schema observation restores
that exact fixture prerequisite; it does not substitute for restricted migration,
authentication or capacity acceptance. Fresh batch2456c1742b24 then passed all34
restricted migration/startup/repository groups against the frozen37-function
catalog, including rollback, owner isolation and no-write preflight/replay.
Independent final state was failed4/cancelled2 test jobs, three intentionally
closed attempts and active/held/spent0. All177 source hashes were unchanged;
readback and logs preceded database stop. The earlier synthetic-login failure
remains recorded; this success does not establish an intermittent login fix.
An extra typing command mistakenly targeted src/tools instead of the configured
src/tests and reported6930 diagnostics in that unsupported scope; it is retained
as a failed command, not treated as the CI gate or suppressed with type ignores.
The canonical src/tests check then found one missing narrow parameter annotation
in the new refusal test. Adding only Literal types preserved every assertion;
the corrected1362-file win32 check passed. The failed runs remain retained.

The corrected50-account Linux batch77dd76b914d5 passed:20 accepted and30 explicit
queue-full429 responses, no client timeout or503. Submission P95 10.814s/max10.919s;
all20 tasks completed in213.862s after worker release. FIFO/replay/isolation and
one-attempt-per-product checks passed; peak measured active models/execution
never exceeded two. Both independent terminal snapshots have SHA256
b2790306027d30cc608b5d2969f6832c1278aac8109d2a8f5bfe57b346149b51:
20 complete successes,20 daily successes and20 saved originals/artifacts; no
missing field default. Separate response/task readback found no task for any of
the30 refusals. Final active/held/pending/input/running-model counts were0; spent
1994000 synthetic usd_nano was retained. Full-save-capacity refusal passed separately.
The extra reader first failed to import tools before connecting; its unchanged
script passed through the verified backend runpy entry, with both logs retained.
No product data or rule was altered to obtain the match. Application peak memory
233570304 bytes/no OOM. All177 measured source hashes stayed stable; the only
pre-measurement test change wrapped a Literal annotation after a format failure.
Readbacks/logs preceded database stop; all five batch containers are retained and
the exact empty owned network was retired. This is synthetic workload evidence,
not hosted capacity, sustained-load or whole-queue acceptance.

The unchanged-code100-account batch ba0d0325c9a9 FAILED:19 received202, four503
and77 ReadTimeout/unknown. Independent response/task readback before stop found
20 queued tasks: all19 acknowledged tasks plus one unknown-response task; none of
the503s had a task. There were no attempt/day/model-queue rows and no model
dispatch; active/held/spent0 is not a report-success count.20 pending reservations
and20 execution inputs remained attached to the queued tasks. The corrected
terminal verifier explicitly refused this nonterminal snapshot; SHA256
c325ac7d89f6e654de57c30579afe15b7b45090ce29cb85d969a313405890bfa.
Unlike the earlier lock failures, no workload SQL lock error was recorded. The
four503 traces ended after pre-auth lookup, before a password command or durable
admission; their exact application refusal cause remains unproved. Do not infer
that old lock diagnosis applies. All177 source hashes were stable; independent
readback/accounting/logs preceded stop. Four ended containers/logs and row snapshots
were retained, and only the exact empty owned network was removed. The50-account
pass remains valid within its scope; no timeout, capacity or security rule changed.

A closed-admission diagnostic,07351db5e19b, captured100 real HTTP submissions
without dispatching research. It returned one503 and99 client timeouts; this is
diagnostic evidence, NOT capacity acceptance. The503 arose during password
revalidation, unlike the four earlier pre-auth refusals. All201 observed session
projection/resolver/pre-auth cleanup/auth-transaction entries returned normally.
Connection acquisition P95 was2.896s/max5.769s; overlapping acquisition durations
must not be summed into wall time. Independent readback at2026-10-19 19:21:35 UTC
found no jobs, attempts or model rows and no active/held/spent risk. It preceded
database shutdown; source hashes, logs and containers remain, and the exact ended
empty network was retired. The prior four503 causes remain unproved.

The next candidate places normal-report initial and return-time authorization
inside the existing two-slot short-submission gate. Every fresh authorization,
revocation and response-binding check remains; saved reads/control requests remain
independent. This is not a larger database pool or model execution limit.51 focused
cases passed; a final23-case unit check and corrected1362-file typing pass. Initial
formatting and one test-union typing failure are retained with their exact fixes.
A target-only observer typing command also failed import discovery; canonical
src/tests typing passed without suppressing errors.100-account load acceptance
for this candidate remains pending.

Batch d0b67779eacf never reached submissions: the application missed the offline
30s startup wait. All probes were connection failures; controlled stop ended the
application with137 and no OOM, not an observed runtime crash. Independent
readback at2026-10-20 07:57:58 UTC found no jobs/attempts/days/model rows and no
active/held/spent risk; this is zero dispatch, not a successful-report count.
All178 measured source hashes were stable. A network-disabled import-only probe
completed in98.131s without a fixture or database. The same required application/
fixture imports run once per process; no repeated request work is included.
The local load startup wait alone is now180s; submission responses retain15s,
other lifecycle starts retain30s and production timers are unchanged. This does
not establish production cold-start duration. Original logs, snapshot/hash and
containers remain; evidence preceded database stop, and only the ended empty
owned network was retired. The corrected burst remains a required open gate.

Successor ceac1b68225d reached protected HTTP startup in12.614s but FAILED the
100-account burst: all100 responses timed out. Independent capture before stop
found20 queued tasks among those unknown responses,20 pending reservations/inputs
and no dispatched attempt/day/model rows; active/held/spent0 is not a full-success
count. The terminal verifier correctly refused the nonterminal state; snapshot
SHA256 7c8a0e088b997afd362d96f7d43d6c2d92d1b0e77c593ffc2d13acf2bd521ed2.
Full-save-capacity refusal passed separately. No workload lock sample/error was
recorded. Connection-acquisition P95 was0.001144s; the90 started admission steps
waited P95 11.002s after authorization. None completed return-time authorization
before client timeout. Per-step gating has not established a usable submission
path; inspect whole-request scheduling rather than raise the15s response budget.
All178 source hashes were stable; raw readback/accounting/logs preceded shutdown.
No generation was repeated to change a count. The minimal three-terminal and
50-account evidence remain valid in their original scopes; overall acceptance
and Git/CI delivery remain open.

The whole-submission candidate now holds two short async submission slots across
initial authentication, admission and response authorization. Normal research,
regeneration, translation and strategy share this gate; independent reads,
control, cancellation and background work do not. Each DB operation still drains
on cancellation and preserves fresh authorization; no model/DB/response limit
changed.46 focused tests and1362-file typing passed. The concurrency regression
checks a maximum of two complete submissions, not a fixed completion order
between concurrent requests. A formatting failure was corrected explicitly.

Batch e7f77c8ff271 improved but FAILED:20 HTTP202,43 explicit queue-full429 and
37 ReadTimeout/unknown. Accepted-response maximum7.174s; explicit-refusal maximum
14.920s. Independent READ ONLY capture at2026-10-20 08:37:17 UTC found exactly20
acknowledged queued tasks; no refused or unknown request had a task. All20 retained
pending reservations/inputs; no attempts/models were dispatched, active/held/spent0.
This is not a full-success count. The terminal verifier correctly remains NOT
PASSED because work is queued. Snapshot SHA256:
5ee88f73180a32d1b4ddd84fd66d2e7ede1dab1173a51847530f95b477def7eb.
Full-save-capacity refusal remains separately passed. No workload SQL error,
lock sample or OOM; five database errors belong to bootstrap negative controls.
Measured peak application memory197832704 bytes. The85 observed catalog checks
consumed16.542s in aggregate across overlapping workers, not wall time; admission
worker median0.276s, authorization median0.070s. Tail submissions still exceed the
unchanged15s response budget; retain catalog/authorization checks while locating
their cost. All178 source hashes stayed stable through capture. Raw snapshots,
logs and manifest preceded shutdown; four ended containers and evidence remain,
and the owned empty network was independently retired. A host REPL variable error
preceded the separate accounting query, issued no SQL and was corrected without
restarting the already launched reader. No production operation or live call.

The short-ingress candidate is bounded independently of durable queue capacity:
24 simultaneous submissions (two processing, up to22 waiting), with at most8s
waiting before any operation starts. The observed20 acknowledgements in7.174s
motivate this conservative offline candidate, not a production throughput or
response-time guarantee. Overflow/expired wait returns exact429
research_submission_busy with processed:false. It makes no assertion about a
previous use of the same request ID. Fresh browser submissions are sent once;
only their never-processed reference is retired, while existing tasks remain
readable. Once processing starts, the wait timer cannot cancel or relabel it.
Durable queue-full retains its separate accepted:false proof. Production adoption
of these bounds remains unapproved. The burst gate still requires20 accepted,
zero unknown responses, exact refusal envelopes, no refused task and independent
terminal/accounting agreement; generic429/503 or timeouts still fail.

Read-only catalog probes on isolated2f341ab0c839 found no JIT execution and no
stable gain from disabling JIT.24 full catalog reads took1.403–1.675s serially,
1.775–1.940s at concurrency2 and2.122–2.360s at4; fingerprints stayed identical.
These host-driver/database probes are not application or hosted capacity.
Equivalent aggregation experiments showed only a modest gain and were not
adopted. Keep catalog/permission checks, pool sizes and two execution slots.
53 targeted backend cases,80 frontend cases and affected Python/frontend typing
passed. The initial circular import and four lint/format findings were corrected;
the original failed outputs remain.

The2f341ab0c839 startup failed before any burst: its100 fictional password
observations had expired during diagnosis, and the test server denied the
Management refresh transport. READ ONLY capture at2026-10-20 09:08:30 UTC
found zero jobs/attempts/model dispatches and100 expired observations; this is
zero-dispatch evidence, not a successful-report acceptance. Logs, raw capture,
source hashes and manifest preceded shutdown; the owned empty network was
retired. The fixture now freezes synthetic identity profiles at preparation and
serves them through the real password revalidation client, with no live network,
TTL extension or authorization bypass. Three focused cases,1363-file typing
and affected lint/format checks pass. The intermediate composite-module typing
collision and import-format failures remain recorded.

Batch dd462d017263 passed the 100-account ingress checks: 20 accepted, 76 exact
ingress-busy refusals and four exact queue-full refusals; no timeout or 503,
maximum response 6.876s. Saved-capacity refusal remained a separate passing check.
The workload still FAILED: 14 complete, one partial and five queued at the bounded
execution deadline. At 09:29:20 UTC, an expired password revalidation observation
raised P0002 inside product_job_authorized/claim_product_job, aborting head
selection and blocking later accounts. A separate business-guard failure at
09:29:30 preceded partial closure; its entry/expiry sequence remains to be established.
The synthetic refresh transport was available and logged a token metadata event;
this is no longer the previous fixture's missing-transport failure. No lock
sample, observer error or OOM occurred. Application peak was 236257280 bytes;
observed product/model/risk concurrency never exceeded two. These are local
1-CPU/2-GiB synthetic results, not hosted capacity.

Before database shutdown, an independent all-request capture correctly remained
NOT PASSED because five tasks were nonterminal. Snapshot SHA256:
78a2095a02a31198a8ff8e99cd80a381f25ff552b8c029675a7380fa883cc0c2.
The separately scoped 15-terminal readback passed: 14 verified full results, one
saved partial, 15 saved artifact/hash bindings and 14 daily successes. No field
was defaulted to zero; no refused request had a task. Terminal snapshot SHA256:
d40d7bdb21738a79f0d51a9202b61402234543e3df140c7fa75daeae40af41a0.
The 09:37:17 UTC readback retained 15 attempts, five pending reservations/inputs,
active/held zero and 1475500 synthetic spent units. It does not pass the five
queued tasks or the whole workload. All 180 frozen source hashes stayed stable.
Raw snapshots, logs and manifest preceded shutdown; four ended containers and
evidence remain, and the exact empty owned network was independently retired.
An initial output-directory assertion stopped before setup; its corrected
absent-child invocation and original log are retained, not counted as a burst.

The background-head correction preserves the 600s observation lifetime. An
expired observation pauses only that task, returns a private same-session
verification receipt and lets other owners proceed. Existing bounded verification
runs outside SQL locks; guarded resume rejects changed revision, cancellation or
session binding. Heartbeats verify before renewal. Candidate38 functions add
one authenticated-runtime resume function; no new login/table grant. Capture
e7e9c35c4a8b and independent migration f53bddeecc73 agree on the frozen catalog;
40 migration/permission/repository cases, 92 focused cases and 1364-file typing
pass. The minimal actual-SQL expiry/refresh/revocation/cancellation checks preserve
session/task/plan clocks and accounting. This does not close active-stage expiry.

Successor d4f831487c75 (October20) again acknowledged20 of100 submissions, with
76 exact ingress-busy and four queue-full refusals, no timeout/503, maximum6.995s.
All20 reached a terminal state:18 complete and two partial. The whole workload
remains FAILED. One language call encountered the synthetic ProductWire probe's
all-user row-lock timeout. A password_business_guard expiry was observed near the
other partial closure, but its exact operation is not established: the bounded
worker trace dropped its tail. The earlier completion-stage attribution is
withdrawn, not a proven root cause. Do not conflate the test probe with production
lock contention or this unresolved expiry with the corrected queue head. One pause
and same-session resume occurred; no task remained queued. Product/model/risk
concurrency stayed at most2, application peak234602496 bytes, no OOM.

Before shutdown, independent all-request readback PASSED:20 saved artifact/hash
bindings,18 verified complete results and18 stored daily successes; both partials
remain excluded. Snapshot SHA256:
b2487db2e376fb2a1335952ca4d260f061b11d8e97417b0dc926384369a5873d.
At10:17:41 UTC, attempts20, pending/input/active0, held255076000 and spent1974000
synthetic units were retained; unknown cost was not cleared. All182 source hashes
stayed stable. The initial reader import-path failure and two diagnostic SQL-name
errors produced no successful observation; corrected reads, original logs and
manifests precede database shutdown. Only the ended, empty owned network was
retired. No live-provider call, production operation or CI delivery occurred.

The concurrent fixture now observes caller-owned SQLAlchemy transactions across
copied operation contexts instead of trying to lock every account row. Separate
heartbeat/owner work is excluded by its operation scope. Six focused tests pass:
retained transactions (including copied worker contexts) fail, actual commit/
rollback/close release the check, other operations stay independent, and missing
scope fails closed. The existing serial native lock probe and its negative
controls remain unchanged. Focused typing and lint/format pass; one initial
format finding was corrected. Successor0e021a6e4fbd then used that observer:
20 of100 requests were accepted,76 explicitly ingress-busy and four queue-full;
no503/client timeout, maximum5.478s. All97 reached model boundaries passed the
transaction check;19 complete and one partial task terminated. The load assertion
still FAILED, independently of the successful accounting readback. Concurrency
remained at most2 across434 samples, peak238243840 bytes, no OOM.

The bounded trace identifies this partial at automatic competition binding:
OwnedCompetitionProduct._bind_automatic called daily_products.read after its
confirmed password observation expired at10:44:08.141283 UTC. The database guard
rejected it at10:44:08.166 UTC; a new observation was confirmed during cleanup.
This is a fresh-check/transaction handoff race, not a failed provider response.
It does not retroactively prove the earlier batch's exact missing call site.

Independent readback at10:45 UTC PASSED for20 saved reports,19 verified full
results and19 stored daily successes; the partial was excluded. Snapshot SHA256:
9538f25bf93455d2b9de2e0ee04c9446b384dc933bf54f04b7c65955789c9ac1.
Pending/input/active/held0 and1934000 synthetic spent units were preserved.
All184 source hashes remained stable. Original preparation failed before any
business-database connection because the isolated network hid the published port;
corrected preparation retained that failure and used the internal network for
the workload. Readback/logs/hashes preceded shutdown; the three stopped containers
and evidence remain, and only their verified empty network was retired.

The confirmed-observation fast path now refreshes within the existing ten-second
security-check budget before handing off to business SQL. Both the read-only probe
and atomic claim apply that lead. Existing 600-second observation lifetime, strict
business guard, session/task deadlines, ACLs and unconfirmed-response reconciliation
are unchanged; no expired evidence is admitted or uncertain write retried.
Capture64f0c50cd881 independently differs from the prior candidate only in those
two function bodies. The new full/compact catalog fingerprints are
a678a9a2c2a51493ff64efc3bc0e1a233df297f0cf2a20433db1d23a0bff8d87 /
f26a01dc4be26c8c8da0bb644911c9c44b265a242259139f42f66e5192d64d0e.

Fresh isolated migration1ca3961a88ad passed42 cases, including a still-valid
five-second observation, bounded refresh, and a business read after the old expiry.
The original expiry stays unchanged; new confirmed evidence lasts exactly600s.
Session/task/plan/wait clocks and paid counters are unchanged, and revoked,
cancelled, stale-revision and repeat-resume controls retain their rejection.
The result file SHA256 is
25452ac54cbdf84cde178fcb7d13d20bb8eaf7a586f5baa8805dedc4a3159881.
Pre-stop independent readback/logs/catalogs were retained for both databases;
containers are stopped. Their default bridge is not a task-owned cleanup target.
The capture launch originally timed out while Created; independent zero-running
inspection preceded explicit start. This was not a test pass or production action.
Focused64 tests plus32 catalog cases, four-file typing and Ruff/format pass.

Successor04db91c31dca PASSED the affected100-account burst at1 CPU/2GiB:
20 accepted/20 complete,76 explicit ingress-busy and four queue-full refusals,
no503/client timeout, longest response3.613s and wait157.723s. FIFO, request replay,
owner isolation and one attempt per product passed; all100 model boundaries
passed the transaction check. Across351 samples product/model/risk concurrency
stayed at most2. Peak application memory236240896 bytes; no OOM. These are
synthetic timings, not hosted throughput or sustained-arrival acceptance.

Workload and separate post-run readbacks agree:20 verified complete results,
20 saved reports and20 stored daily successes, with no missing-field defaults.
Snapshot SHA256:
70bf2770d7a67c4b6fabacabe6c8a136fda221da5696365c254a65d68df7d700.
Final attempts20, pending/input/active/held0, spent1994000 synthetic units.
Read-only comparison found17 refreshed owners, including two refresh starts
2.510/7.821s before the old expiry; every original expiry remained unchanged
and each replacement lasted600s. There were no operation-failure events.
All184 source hashes were stable. Evidence was captured before database shutdown;
the four stopped containers/logs remain, and their verified empty internal network
was retired through the checked lifecycle helper. Old failed batches remain failed;
complete/partial/failed counter coverage from the minimal successor is reused.
No production change, provider call, CI or deployment is claimed for this repair.

### Short open-loop arrival and PDF overlap baseline — October20

Batch c461c684668f ran at 11:31–11:39 UTC with one CPU/two GiB, two product-progress
slots and two model/risk slots. Twenty independent owners submitted every 2s over
38s, without waiting for prior responses or completion; maximum driver scheduling
lag was 0.96ms. Model stages used explicit synthetic 2/1/4/1/2s delays and Steam-store
responses 0.75s. This is a short arrival train, **not steady-state or hosted capacity**.
All 20 were accepted and completed in 432.786s; FIFO and 100 model transaction checks
passed. No operation failed. Ordinary full-storage refusal stayed separate and
passed before only fictional reports were removed through the owner API.

| Measured result | This workload |
| --- | --- |
| Acceptance response P95 / maximum | 0.906s / 1.035s |
| Queue wait P95 / maximum | 346.282s / 347.448s |
| 456 owned report/list/task reads P95 / maximum | 0.739s / 1.510s; all 200/no-store |
| English / Simplified / Traditional PDF | 9.922s / 8.469s / 7.344s; 25 pages each |
| Reads while PDF requests were active | 33 successful; maximum 0.497s |
| Application cgroup peak / OOM | 318660608 bytes / none |
| Observed product / model / risk concurrency | 2 / 2 / 2 across 833 samples |
| Database connections | 15 peak, including independent driver observers |

Workload and separate read-only process agreed on 20 verified complete results,
20 saved reports and 20 explicit daily successes, without missing-field defaults.
Snapshot SHA256: becdd0bb76b769f0518290f8173e56cc6199ff3260ff828538c833293c548f47.
Final active/held/pending/input counts were 0; 20 attempts and 1994000 synthetic spent
units remain. All 185 workload source hashes were stable. At 11:40 UTC, after
readback/logs/PDF hashes, all four containers stopped and only their verified empty
internal network was removed. Containers and evidence remain in the task-owned
queue-sustained-c461c684668f directory. Three-file Ruff/format and 16 focused
host/fixture/response-observation cases passed. Initial verifier syntax/format and
an incorrect distribution-name preflight were corrected before this workload;
neither changed product rules or dependencies. No production, real provider,
CI or deployment action occurred.

This 25-page synthetic sample has no artwork and does not accept large-image PDF
capacity or visual layout. Existing PDF limits were unchanged. Reuse the valid
complete/partial/failed readback and other prior scopes; old failures remain failed.
Full queue acceptance and hosted capacity remain unproven. No synchronous fallback
from queue errors.

### Product-progress comparison with two model permits — October20

One fresh isolated batch per candidate used the same 185 frozen source hashes,
one CPU/two GiB, 20 ordinary owners arriving every8s for152s, the preceding
synthetic stage delays, report/list/task reads and three real PDF renders.
Arrivals overlapped completed products. Admission capacity20, model/risk capacity2,
source limits, wait1800s and PDF limits stayed fixed. This finite workload
compares stage interleaving; it proves neither steady-state nor hosted capacity.

| Measurement | Product2 / b38e99507be0 | Product4 / 4686c1557aa1 | Product6 / 357170d9d158 |
| --- | --- | --- | --- |
| Complete / partial / failed | 20 / 0 / 0 | 20 / 0 / 0 | 20 / 0 / 0 |
| Batch elapsed; average complete reports/minute | 282.75s;4.24 | 250.43s;4.79 | 233.95s;5.13 |
| Acceptance P50 / P95 / maximum | 0.51 /0.92 /1.25s | 0.61 /1.95 /2.15s | 0.50 /1.20 /1.78s |
| Product waiting P50 / P95 / maximum | 54.48 /103.13 /107.52s | 34.51 /67.45 /71.32s | 1.96 /30.18 /40.39s |
| Accepted-to-terminal P50 / P95 / maximum | 84.07 /127.02 /129.42s | 77.81 /101.90 /102.61s | 66.75 /94.30 /98.34s |
| Read P95 / maximum; count | 0.49 /0.92s;363 | 0.66 /1.45s;281 | 0.52 /1.39s;274 |
| PDF EN / Simplified / Traditional HTTP duration | 7.04 /8.90 /10.64s | 11.34 /10.42 /12.47s | 8.44 /8.32 /9.26s |
| App cgroup peak; DB connections including observers | 309.13MiB;16 | 321.59MiB;18 | 317.54MiB;19 |
| Sampled model-permit occupancy | 55.25% | 72.93% | 74.41% |

Every accepted task completed before its wait deadline; FIFO,100 model transaction
checks per batch, owner reads/no-store and PDF overlap passed. Separate read-only
processes agreed with workload readback on20 verified results,20 saved reports and
20 explicit daily successes per batch. Active/held/pending/input counts ended at0;
20 attempts and1994000 synthetic spent units remain in each evidence snapshot.
No product operation error, OOM or live provider call occurred. Later inspection
of the preserved database logs found0/5/1 background lock timeouts for product
2/4/6: product4 had four renewals and one claim; product6 had one renewal. The
worker permits idempotent renewal retries only while the confirmed lease remains
valid. This code path alone does not prove recovery or execution isolation. The
previous broad no-retry claim is withdrawn. Completed reports/accounting remain
valid; those runs did not independently verify lease reliability. The targeted
lock/fencing checks below provide separate evidence. Full-storage refusal was
retained separately. Source hashes stayed stable; readback/logs were saved before
all task containers stopped and only their verified empty internal networks were
retired. The three task-owned queue-sustained-{2,4,6}-<batch> directories preserve
receipts/PDFs; queue-product-progress-comparison-20261020.json holds derived metrics.
Three-file lint/format and13 affected verifier tests pass. An unsupported pytest
flag was rejected before collection, then corrected; no test or dependency changed.

The additional product8 control (b1cbeb32fad0) retained the same workload and
limits, changing only three verifier candidate allowlists. Actual progress reached8
and model/risk concurrency remained2. All20 reports completed; a separate reader
confirmed20 saved/verified results and20 explicit daily successes, with final
active/held/pending/input0 and the same1994000 synthetic spent units. The independent
snapshot hash is114671b47924c9b2e55ffe9417b6f69d00c4394b565d92104f3a4ab2cf055519.
Logs and185 stable source hashes were retained before shutdown; the verified empty
task network was retired. The existing13 verifier tests and three-file lint/format
checks pass. These results do not pass the separate lease-reliability item.

| Product6 versus product8 | Product6 | Product8 |
| --- | --- | --- |
| Full / partial / failed reports | 20 /0 /0 | 20 /0 /0 |
| Batch elapsed; average full reports/minute | 233.95s;5.13 | 266.58s;4.50 |
| Submission-to-saved-completion P50 bounds | 66.75–67.67s | 106.41–108.59s |
| Submission-to-saved-completion P95 bounds | 94.30–94.74s | 133.24–134.36s |
| Submission-to-saved-completion maximum bounds | 98.34–99.03s | 133.85–134.44s |
| Queue wait P50 / P95 / maximum | 1.96 /30.18 /40.39s | 1.72 /50.47 /51.00s |
| Inside execution P50 / P95 / maximum | 59.73 /74.48 /82.28s | 87.10 /112.36 /113.41s |
| Protected read P95 / maximum | 0.52 /1.39s | 0.86 /1.36s |
| PDF EN / Simplified / Traditional HTTP time | 8.44 /8.32 /9.26s | 8.76 /11.95 /10.19s |
| DB connections including observers; background lock timeouts | 19;1 | 21;15 |
| App peak memory; CPU usage including startup | 317.54MiB;109.00 CPU-s | 320.17MiB;152.25 CPU-s |
| Admission plus daily-stage reservation time, relative to6 | 1.00 | 1.47 |

Timing bounds use accepted-to-saved-completion timestamps and add the full POST
round trip for the upper bound; client polling/browser paint are unmeasured. FIFO
claiming and completion before each wait deadline passed for all20 owners in both
batches. Eight had nine renewal, five product-claim and one model-recovery claim
lock timeout (15 final events; the user had observed12 mid-run). Thirteen waited
on advisory18413/14, one on the owner users row, and one on research_cost_control.
No deadlock was recorded. Exact blocker identities and high-resolution lock-wait
distributions were not captured in these comparative runs. The new targeted
reliability evidence below cannot retrospectively identify their blocker PIDs.

Product6 remains only the next offline baseline:8 worsened end-to-end latency,
throughput, reads, contention and reservation duration. Reduced median queue wait
did not offset longer execution-internal time. Do not expand the product candidate
search. The retained queue-product-eight-control-20261020.json and derivation
source record owner-level timing, separate admission/daily and model-risk holds;
these are different protections, not one combined cap. Peak model held risk was
unchanged and final charges agree. All evidence uses synthetic suppliers and one
finite run per candidate; it is neither a production recommendation nor proof
that two model calls are optimal. Safe recovery does not establish that the lock
scope is necessary. The subsequent renewal audit below changes runtime locking;
repeat the affected6/8 comparison before choosing the next baseline. Permit samples
include validation/save work, not exact remote-call utilization. Cgroup CPU
includes startup; peak is not PDF RSS.

### Targeted lease and claim contention — October20

Separate offline reliability checks passed in queue-lease-9d86a691f546. This is
not hosted capacity acceptance or a new throughput comparison. Runtime SQL,
250ms lock bounds, 30s leases, retries and production controls are unchanged.
The one-CPU/two-GiB application exercised two normal reports with actual advisory
18413/14 and owner-row renewal blockers, then six and eight concurrent products.
Both injected renewal failures recovered in about1.1s, before the last confirmed
lease expired, with the original worker/fence. Each of the16 completed products
has one claim and one saved result; none entered recovery or takeover. Aggregate
mock logs and stored stage keys both show80 calls/stages (16 of each kind), but
mock events lack request IDs for direct per-request wire correlation. Independent
post-run readback confirmed16 verified
full results,16 saved reports and16 explicit daily successes, with no missing
field default. Final spent1595200 synthetic units remains; active/held/input0.
Snapshot:39d1aa05caba92e7ab4fc51c6c1bec03f63fea747bc4abb6eb7a30bb0bfda1a5.

New lock snapshots show renew/claim waits behind ordinary start, model journal,
candidate publication and strategy transactions on the shared advisory lock;
recovery claims also wait on the shared cost row. Observed holder transaction
ages reached0.53s, including short idle-in-transaction intervals; these ages are
not measured lock-hold durations. The observer sampled the first1200 polls at
50ms intervals per group, not every instant of the full run. Whole-run logs had
no unforced timeout in these shorter groups. This proves the contention path,
not that every original timeout had the same blocker or that contention vanished.

A separate unused claim crossed its real30s lease: stale renewal was refused,
reconciliation raised the fence1→3, only the successor renewed, and cleanup added
no attempt, spending or report. Its write denial also depends on being unstarted;
it is not proof of paid-work replay safety. Existing active-worker expiry/drain,
cancellation and restricted mutation-fencing checks retain that separate scope.
Two additional real55P03 probes covered empty product/recovery claims. All ten
observed state-table hashes stayed identical after rollback and after release;
no provider lookup or new recovery lease occurred. This does not exercise an
ambiguous remote response again. Claim details and full lock/events are retained
beside the strict independent readback, source hashes and database logs.

Earlier fixture failures remain: CLI selection and CSRF errors dispatched nothing;
an owner blocker placed before password verification instead caused safe auth
failure, with one full/one failed result and preserved actual charges. The final
fixture targets renewal after authentication, without bypassing its SQL guards.
That completed batch changed verification only; it did not prove the global lock
necessary. All task containers/logs remain; its verified empty internal network
was removed after independent readback.

The follow-up audit found that renewal took the global cost mutex and cost-control
row despite modifying only one lease. The candidate removes those two dependencies,
retaining policy, owner, job and session protection. Configuration is a committed
snapshot; it is not row-locked after the owner, which would conflict with existing
claim/admission lock order. Existing deadlines and monotonic leases remain intact.
An independent isolated catalog capture changes only renew_product_job, with no
ACL change (full98ef65e7, compact7d7d931f). The corrected verifier passed109 component
checks in queue-lease-e7183478eec3 and42 frozen migration checks in
queue-lease-27cb405c23a6. Actual global-cost/config/other-owner locks do not block
renewal; owner/session/policy locks and revoked sessions still prevent it. Reused
wrong-owner/worker/fence, cancellation and real expiry checks also pass. Two prior
verifier failures are retained: its old definition list omitted the existing
password-claim successor, then an added preflight name was incorrect. Exact
catalogue readback resolved these without weakening the checks.

The actual background follow-up queue-lease-e77df26eded0 completed all16 reports,
short owner-lock recovery, real unused expiry/fencing and empty-claim rollback.
Global-cost blocking no longer prevented renewal; the six/eight task windows had
no unforced SQL lock timeout. The original verifier exited1 because concurrent
print calls joined intact JSON events on one line. Its failed output is retained.
A strict adjacent-record parser and serialized fixture logging fix this tooling
issue; four focused tests pass. Separate read-only replay recovered765 events,
including80 model calls and80 no-transaction checks, without dropping failures.
Independent readback confirmed16 full results/saves/successes; spent1595200,
held/active/input0,18 claims including the unused predecessor/successor. Snapshot:
ccef29d33278569029ee180cbbe2a168cab870801371553479e327aabb190535.
No report was regenerated for the parser correction. Original data/log hashes,
corrected postprocessing and the independent reader remain together; the task's
empty internal network was removed only after readback and shutdown.

The affected sustained comparison completed in queue-sustained-6-5f30d25b4ab2
and queue-sustained-8-51c9652e68d9, using the same 185 frozen source files, 20 owners
arriving every 8 seconds, model concurrency 2, unchanged source/PDF controls, and one-CPU/
two-GiB application containers. Both produced 20 full reports, zero partial/failed
reports, 20 saved results and 20 explicit daily successes. Each job was claimed once;
all terminal fences were 2, with no recovery/takeover or retained execution input.
Each run has 100 mock model events and 100 stored stage records; wire events still
lack per-request IDs. Final synthetic spending 1994000 and held/active/input0 match.
Both independent readers passed before shutdown; task containers/logs remain and
their verified empty internal networks were removed.

| Fixed-renewal observation | Product 6 | Product 8 |
| --- | ---: | ---: |
| Whole batch seconds / full reports per minute | 232.43 / 5.16 | 253.45 / 4.73 |
| Acceptance P50/P95/max seconds | 0.50 / 1.19 / 1.96 | 0.52 / 0.73 / 1.45 |
| Product queue P50/P95/max seconds | 2.33 / 34.46 / 38.15 | 2.07 / 28.22 / 35.31 |
| Started-to-terminal P50/P95/max seconds | 60.09 / 71.56 / 77.37 | 78.82 / 100.03 / 101.31 |
| Submission-to-readable upper bound P50/P95/max seconds | 65.94 / 88.31 / 93.46 | 91.28 / 112.81 / 113.41 |
| Read/reopen P50/P95/max seconds | 0.24 / 0.48 / 1.45 | 0.29 / 0.69 / 1.31 |
| English / Simplified / Traditional PDF seconds | 6.17 / 7.64 / 6.47 | 7.00 / 8.73 / 11.39 |
| Model permit occupancy / peak | 73.69% / 2 | 74.38% / 2 |
| Application CPU seconds, including startup | 106.21 | 132.35 |
| Application cgroup peak MiB / observed database connections | 318.73 / 17 | 320.26 / 19 |
| Peak admission/daily risk, synthetic nano-USD | 8463788000 | 9932804000 |
| Admission/daily risk-time, nano-USD seconds | 1010777369380 | 1297224322088 |
| Background SQL lock timeouts | 1 product claim; 0 renewal | 0 |

The submission bound adds the complete POST roundtrip to committed acceptance-to-
terminal duration; it excludes subsequent browser polling/paint. Permit occupancy
is not actual provider-call utilization. PDFs had no artwork; the connection
peak includes the observer. FIFO and no starvation passed for this finite workload,
not arbitrary sustained load. Full report throughput here is a batch measurement,
not a demonstrated long-run production rate; partial throughput is unmeasured.

Product 6 retained one 55P03 at 13:54:30.651 UTC in claim_product_job on advisory
18413/14. It did not lose an existing lease or repeat a claim. The targeted real
claim-lock fault/rollback tests above retain separate recovery evidence; the exact
blocker PID for this uninstrumented performance run is unknown. Product 8 had no
SQL lock timeout in this run. Neither result promises zero lock coordination.
Necessary atomic capacity, fee reservation and settlement locks remain. Do not
move receipt validation outside its transaction without equivalent rollback/conflict
protection. Existing model-I/O checks show no open database transaction, but do
not time every post-model validation step.

Retain product 6 for the next offline model/source comparison: product 8 shortened
queue waiting but reduced full throughput 8.3%, increased total P95 27.7%, and
increased risk-reservation duration 28.3%. It did not justify expanding product
concurrency further. This is one post-repair observation per candidate, without
confidence intervals; it does not select the final production configuration or
prove that model concurrency 2 is optimal. The bounded renewal repair and affected
comparison are verified; overall queue/hosted acceptance remains incomplete.
The detailed derivation is queue-renewal-fixed-comparison-20261020.json beside
the batch evidence. Independent snapshot hashes are 89eee31cb7571538f8c43c7d88b6f7ff7c1bc081476baa13b0d8037905dbb27f
and 319087078f8b2e6400c83fbc58181185d66affa1956e7dea08c96ceaa0684127, respectively.

### Instrumented model concurrency 2/3 — October20

Offline batches queue-sustained-6-2a6ea34fcf82 and
queue-sustained-6-2ac13c5057a7 used the same workload and 185-file source manifest,
plus two observer files recorded in a supplemental manifest. The latter was
captured after the first run, with both files predating both runs; it is not a
start-time capture. Product concurrency6, 20 owners every8s, model stage delays
2/1/4/1/2s, source/PDF controls and one-CPU/two-GiB application limits match.
Observation overhead is included; compare these two instrumented runs together,
not directly against the earlier uninstrumented 6/8 times.

| Observation | Model2 | Model3 |
| --- | ---: | ---: |
| Full / partial / failed reports | 20 / 0 / 0 | 20 / 0 / 0 |
| Whole batch seconds / full reports per minute | 253.98 / 4.72 | 204.09 / 5.88 |
| Submission-to-readable upper P50/P95/max seconds | 85.87 / 108.74 / 112.37 | 62.73 / 72.24 / 74.21 |
| Product queue P50/P95/max seconds | 15.55 / 50.92 / 58.27 | 6.65 / 23.39 / 26.65 |
| Per-request model-queue wait P50/P95/max seconds | 35.64 / 41.70 / 44.62 | 8.39 / 15.32 / 23.03 |
| Actual mock-call occupancy / sampled permit occupancy | 39.50% / 76.47% | 32.82% / 69.63% |
| Report-source wait P50/P95/max seconds | 0.05 / 2.13 / 4.23 | 1.06 / 4.46 / 6.63 |
| Read/reopen P50/P95/max seconds | 0.27 / 0.64 / 1.18 | 0.29 / 0.66 / 1.18 |
| English / Simplified / Traditional PDF seconds | 8.96 / 9.29 / 13.96 | 10.08 / 13.82 / 11.45 |
| Application CPU seconds including startup / peak MiB | 132.14 / 327.98 | 127.72 / 323.28 |
| Database connection peak including observers | 20 | 18 |
| Per-request SQL total P50/P95 seconds | 17.35 / 24.81 | 17.61 / 26.31 |
| Event-loop delay P95/max seconds | 0.011 / 0.323 | 0.011 / 0.163 |
| Sampled execution-fee hold peak, synthetic nano-USD | 948112000 | 1427544000 |
| Background lock timeouts | 2 fee-recovery claims | 1 renewal, 1 product reconciliation, 1 fee-recovery claim |

Independent readback before shutdown proves100 actual mock-call intervals per
run, peak simultaneous calls2/3 respectively, 60 model queue tickets, 20 saved
full results and20 explicit daily successes. Each product has one claim and fence2;
there is no takeover, retained execution input, pending reservation or final hold.
Final synthetic spending is1994000 in each run. Fee/risk active controls agree at
2/3; max_unresolved remains3, and both monetary caps remain10000000000. At model3,
one unresolved operation therefore reduces available execution capacity; no extra
unknown-risk headroom was silently granted. Sampled execution holds and spending
stay within their caps. Future-stage/daily admission reservations are a different
metric from current execution holds. Independent accounting snapshot hashes:
50a8178e2cf5b31d1b2de761d09c5f8bad737c0d99af4a2f57cee4f98c5a4fb9 and
58da7900a002d9ba15f2910df0690d0546147a69b3f04a4f570a790da032b76d.

Model3 improved finite-batch full throughput24.4% and total P95 by33.6%. There was
still eligible-owner waiting at full model capacity for about50.3 sampled seconds
(130.8 at model2); this observation does not independently re-prove every session,
fee or source gate. Actual calls account for about201 seconds in either run,
whereas sampled permit time is388/426 seconds. The difference includes processing
inside the broader execution permit; it is not all avoidable idle time. SQL and
source/model intervals overlap and must not be summed as disjoint user latency.
The collector metrics exclude40 preparation-source turns per run. Interactive
search during research, slow/failing model mixes, large-image PDF overlap and
precise post-return CPU/lock attribution remain unverified by this comparison.

Model3's renewal timeout at14:37:07.137 UTC waited on the same owner's users row;
reconciliation waited on advisory18413/14 and fee recovery on research_cost_control.
These are distinct from the removed global dependency in renewal. Final ownership
and accounting passed, but exact natural blocker PIDs were not captured. Retain
this reliability item and audit no-work recovery locking/owner transaction length;
do not remove revocation serialization or lengthen lock timeouts to hide it.
The prior owner-lock/expiry fault tests remain applicable within their scope,
not a blanket pass for this model3 workload. All task containers/logs remain;
empty networks were retired after readback. Detailed intervals, samples and
calculations are in queue-model-comparison-20261020.json and both batch directories.
The observer's three focused tests, six-file Ruff/format checks and focused strict
mypy pass. An initial annotation failure is retained; the post-run type correction
and explicit existing-loop invariant do not replace the recorded measurement
hashes or claim a new workload run. Full material CI remains pending.

The follow-up diagnostic queue-sustained-6-a735a39d1043 retained the same product6/
model3 workload and added bounded read-only lock sampling (187 source hashes).
It stopped on an overlapping English PDF503 after14.36s; seven tasks had been
accepted. This is a failed diagnostic, not a throughput comparison or reliability
pass. The original successful2/3 evidence remains unchanged. Sampling captured
renewal PID302 blocked by publication PID881 on its owner transaction: the holder
also owned advisory18413/14 and continued report readback, authorization and
publication work. Its observed transaction age reached1.99s; that is not an exact
lock-hold measurement. Reconciliation and fee-recovery waits share these broader
transaction dependencies. Inspect work inside publication locks and no-work
recovery claims before changing concurrency; keep all revocation/fee/fence gates.

Before shutdown, corrected independent readback verified two complete saved
reports and two daily successes; five processing jobs remained incomplete. All
seven had one claim, no repeated claim, no active model queue entry or unresolved
fee; global active/held were0 and synthetic spent358500. Every captured daily
usage matched its validated attempts. The initial read-only script had a newline
syntax error and is retained separately; correction performed no product write.
Terminal snapshot SHA256:
1a7cccc1f51f21c3370670636088168f94678a342402c0ef6719881feb0b1ff1.
The full interrupted snapshot, fencing, lock graph, actual function definitions
and logs remain in the batch directory; the stopped empty network was removed.
The PDF exception subtype was not captured and remains unknown; no memory OOM
was recorded. Do not infer a larger timeout is the fix. Diagnostic-tool13 focused
checks and three-file lint/format passed before that run.

The bounded repair removes global/fee/control locking from an empty
reconciliation pass and rechecks deadlines under the owner/job locks. A renewed
lease must not be fenced from an expired candidate snapshot. Batch b5d837f438dc
passed 113 component checks, including the actual blocking PID, unchanged
worker/fence/events/fees, and no-work isolation under held global locks.
Capture 5ea31ff0caeb independently changed only reconcile_product_jobs; all other
bodies, ACLs and catalog objects match the prior unadopted SC39 candidate. The new
full/compact fingerprints are b2fedc792479262efe990939e438b17d120eb6d9c303a981eb8ac3d1c41f6d6a
and f7652cb2940c81d0a7db53e686244adf3cb791b3d89308df79918dba13b007df.
Fresh migration 6846baf40801 passed 42 checks. Production SC38 is unchanged.

Replay 50db4ee0f5f5 retained the 20-owner/product6/model3 workload: 20 full reports,
100 mock calls with actual peak 3, one claim each, no takeover, and HTTP 200 for
all three PDF languages. Final active/held were zero; synthetic spent was 1994000
nanoUSD. Independent snapshot
6ff0b10348a400b2ea49fb195d31d5b560bf161184542b7d76292fdfacab4148
agrees with 20 daily successes; all 189 measured source hashes stayed unchanged.
Four lock timeouts remain: three claim_product_job and one claim_model_recovery.
No renewal/reconcile timeout occurred in this run, but reliability is still open.
Publication P95 was 0.835s versus saved-validation P95 of 0.061s; this does not
support removing canonical validation. Total readable P95 was 104.31s, without
an established performance improvement. PDF durations were 13.70/10.22/9.34s
(English/Simplified/Traditional); the earlier 503 remains unresolved. The offline
observer records exception types/code locations without messages or inputs; four
focused tests and strict typing pass. Containers/logs remain; the stopped empty
network was retired. Inspect remaining claim contention before model4 comparison.
Full material CI and hosted/large-image acceptance remain pending.

The subsequent idle-claim repair avoids global/cost locks when product capacity
is full or no candidate exists, and when fee maintenance has no pending work.
Actual candidates still take the original locks and recheck current authority.
Batch 2554256c5baa passed 117 component checks: an injected 250 ms claim lock
timeout changes no data; later concurrent claims remain unique. Idle/full polls,
enabled/disabled fee recovery and local orphan closure preserve existing rules.
No timeout, retry, monetary or concurrency limit was increased.
Capture 94906bb2eb59 changed only claim_product_job and claim_model_recovery
relative to the preceding candidate; other bodies, ACLs and objects are identical.
Full/compact fingerprints are a5dc7b4e853110327d27dc9cf41876b1bf5d385815058864e6a86575e88f850c
and 7e25e4c1313c17170f4917d8a13d7f6951350b55e398c1d5b61fef798d2ed84b.
Fresh migration f958d0479e24 passed 42 checks; production SC38 remains unchanged.

Model 3 replay d02db461c291 passed within its measured scope: 20 full reports,
100 mock calls with actual peak 3, all three PDFs returned HTTP 200, no lock
timeout, takeover or duplicate claim. Final active/held were zero; synthetic
spent was 1994000 nanoUSD. Independent snapshot
628296bfbaf0ac521ca84d3fc6a4af203c2b57eb486faf6c3092fa48510e8f2e
matches 20 daily successes. All 190 source hashes remained unchanged. Submission
to readable P95 was 33.11s, queue P95 2.13s and read P95 0.60s; PDF durations were
5.00/5.88/8.31s. Per-request model wait P95 was 0.83s; sampled sustained eligible
owner waiting at full model capacity was zero. The bottleneck evidence changed:
do not mechanically move to 4 or reuse the earlier 2/3 performance ratio.

Matched model 2 replay f16e5c1e447a failed on English PDF 503 after 16.56s. The
safe observer identifies engine.isolated_render line 139: its render deadline
was reached. This does not retroactively identify the earlier diagnostic 503.
Before stopping, independent readback confirmed 2 full, 1 partial and 5
nonterminal jobs; all 8 had one claim. The partial did not increase complete
success; daily successes were 2, active/held zero and synthetic spent 338500.
Terminal snapshot:
fd3cdfcd4646fa94e19b94d4200eae876d98dd6ac5e8f1d60cb5c9664f079f14.
No lock timeout or OOM occurred. Recorded CPU throttling covers the whole process,
not this render alone. The comparison failed and has no valid throughput
conclusion. Both batches retain logs/snapshots; stopped empty networks were
retired. The deadline remains an unresolved reliability observation; a later
successful run must not rewrite it as passed.

The instrumented model2 follow-up b45c4a527d9e saved 20 full reports, with 100
mock calls, no lock timeout, one claim per task and no takeover. Independent
readback ddd31e0b146dc8722ebad3cbaac1e7ce3b8b98835cf25aafe47d576eb51ed7b2
confirms 20 daily successes and zero final active/held risk. Total-readable P95
was 86.10s; full throughput 5.21/min; reads P95 0.54s. All three PDF requests
returned 200 (7.07/7.95/7.30s); isolated render portions were 6.20/7.07/6.28s.
Only offline PDF telemetry differs from the preceding successful model3 source
set; the workload and product logic are unchanged. These are single-run
directions, not a stable hosted optimum. Database readback preceded shutdown;
all batch containers stopped and the empty labelled network was retired.

PDF diagnosis uses the existing 1 CPU/2 GiB image without real providers.
Artifacts are retained in pdf-child-diagnostic-1792512545312,
pdf-large-resources-1792512809544 and pdf-fixed-pair-1792513313596 under the
existing task temporary root. The first diagnostic launcher lacked its module
path and failed before rendering; the corrected launcher result is separate.
Seven observer tests, focused strict typing and Ruff pass; actual CI is pending.

| Limit | Measurement baseline and current disposition |
| --- | --- |
| PDF concurrency | Keep one for the next decision point. The three-language overlap runs completed exports while preserving reads, but the single CPU was throttled during rendering. Two simultaneous renders have not been measured; spare RAM is not evidence for increasing concurrency or a proof that one is optimal. |
| Linux child memory | Keep RLIMIT_AS soft/hard 192 MiB provisionally. Independently verified caps apply to virtual address space, not RSS. The higher-byte 94-page fixture reached sampled 177.49 MiB VMS and 161.63 MiB RSS; no memory rejection occurred. Samples can miss peaks. Its three normalized images total 4.65 MiB, not the full 8 MiB encoded ceiling. |
| Child CPU | Keep RLIMIT_CPU soft/hard 15 CPU seconds. The earlier observed child CPU lower bound was 6.95s; the later native overlap pair reached 7.87s. These samples are lower bounds, not proof of unused CPU headroom. CPU time remains independent of wall time and is not a 15-second HTTP deadline. |
| Render wall time | Keep 12s only as the measurement baseline. The earlier 10.94s and 7.55s measurements wrap the entire isolated_render call, including serialization, Popen and cleanup; the enforced deadline starts after Popen. They do not establish exact remaining headroom or stability. Use the aligned interval and all outcomes in the bounded comparison below. |
| Preparation/render budget | Retain 24s pending real saved-image preparation timing. It begins in PdfEngine.render and excludes prior projection and later release authorization; payload serialization/startup/cleanup also prevent treating it as an exact whole-request deadline. The earlier successful HTTP exports were 7.84–12.45s; failed HTTP attempts and newer aligned outcomes are retained separately below. Prebuilt synthetic image projections do not measure real acquisition latency. |

The [Python resource definitions](https://docs.python.org/3/library/resource.html)
distinguish virtual address space, resident memory and CPU time. These limits
are measurement baselines, not immutable requirements. Production values remain
unchanged and are not implicitly approved by offline results.

The October20 timing audit corrects the earlier comparison: timeout=12 starts at
engine.py's deadline assignment after Popen, and covers input/output pipe exchange
and child waiting. The observer's older elapsed includes earlier serialization and
startup plus later validation/cleanup. HTTP adds projection and authorization.
The parent checks expiry between 50ms communicate polls; scheduling can delay a
check. Neither older elapsed nor the configured limit is an exact HTTP deadline.
The 10.943487s sample has no stored phase clocks, so its exact guarded duration
cannot be reconstructed or subtracted from 12s to claim 1.06s of spare capacity.

The retained sustained-batch inventory contains 50 attempted exports: 48 HTTP200
and two HTTP503. a735a39d1043 failed after 14.36s HTTP with no precise failure-stage
receipt; f16e5c1e447a failed after 16.56s HTTP, with an exception frame at the actual
render expiry check. The latter proves deadline enforcement, not whether CPU,
filesystem scheduling or another cause produced the delay. Later successes do not
resolve either original failure. Both batches stopped further planned exports;
unattempted languages are not successes. These differing workloads/versions are
an inventory, not a pooled failure rate or comparable latency distribution.
The complete safe inventory is pdf-attempt-audit-20261020.json in the task temp root.

Offline telemetry now separates setup, guarded waiting and post-wait cleanup,
retains exception classes/child exit codes, and marks timeout durations as censored
rather than completed latency. Missing phase observations remain unknown. Nine
focused tests, strict typing and Ruff pass. A native Linux, network-none, 1 CPU/2GiB
probe (pdf-timing-scope-1792518137066) rendered the same 94-page/high-byte fixture
before and after an explicit 50ms deadline injection: guarded times 3.880s and
3.633s; total isolated calls 3.913s and 3.659s. The injected failure was observed at
50.38ms, killed its child and left no child process; both following/original PDF
outputs had 94 pages. This checks instrumentation, cleanup and lease reuse, not
normal workload failure frequency, overlap capacity or the cause of the old timeout.
No production rendering code, limit, dependency or provider call changed.

The aligned fixed-input baseline stopped after two rounds on October20. Both
used product6/model3, native Linux source bytes, 1 CPU/2GiB, one PDF render,
AS192MiB, CPU15s and unchanged 12s/24s budgets. Inputs were identical 94/59/59-page
English/Simplified/Traditional projections with three normalized images each.

| Round / language | Guarded interval | Whole isolated call | HTTP | Outcome |
| --- | ---: | ---: | ---: | --- |
| 3491dd2aeccf / English | 9.632s | 9.661s | 10.678s | 200 |
| 3491dd2aeccf / Simplified | 7.444s | 7.473s | 9.179s | 200 |
| 3491dd2aeccf / Traditional | 7.979s | 8.004s | 9.356s | 200 |
| 9e00c60ccfcc / English | 9.502s | 9.582s | 11.596s | 200 |
| 9e00c60ccfcc / Simplified | 10.045s | 10.076s | 11.519s | 200 |
| 9e00c60ccfcc / Traditional | 12.070s | 12.155s | 13.887s | 503; deadline |

These add six attempted exports, five successes and one timeout to the historical
inventory above; the planned third baseline round did not run. The failed guarded
time is censored, not a completed-render latency. The child had exited with code0
by cleanup, but the parent expiry check rejected the result; this is not a passed
export. Sampled child CPU was 6.01s, peak VMS154.84MiB/RSS138.15MiB, with no cgroup
OOM and CPU throttling in all122 sampled-period deltas. This supports CPU contention
as a contributor in this run, not proof of the older timeout cause or exact CPU/IO
attribution: child IO counters were unavailable and sampled CPU is a lower bound.

The first round independently matched 20 full reports/daily successes, 100 mock
calls, one claim each and zero active/held fees (snapshot c574fe06d2bcd2d66a6d041afbbd1545d8673d688adb47f1927cb6ff809e63d9).
The stopped second round matched five full reports/successes and five unfinished
jobs, zero active/held fees and 677450 synthetic nanoUSD spent (snapshot
9031990f3c07a17d6e72ae79471654921315e91210f369146416effb62beac85). All ten jobs had
one claim; no takeover or lease expiry occurred before application shutdown. No
unfinished job is a success. A separate renewal lock timeout prevents a reliability
pass; the checkpoint correction and targeted validation are recorded below. Both
databases stopped after independent readback; logs and inputs remain, and empty
labelled networks were retired. The second round has no completed-throughput result.

The bounded October 20 comparison used the corrected checkpoint/translation code,
identical input hashes and eight-second arrivals at product 6/model 3. Source limits,
PDF concurrency 1, AS 192 MiB, CPU 15s and the overall 24s allocation stayed fixed.
The reused baseline and four new rounds are retained under
pdf-deadline-comparison-1792520605094 in the existing task temporary root.

| Cap / round | Attempted PDF outcomes | Guarded seconds, English / Simplified / Traditional | Full reports/min; complete rounds only | Read P95 |
| --- | --- | --- | --- | --- |
| 12s / 52425eb52f31 | 3 successes | 10.372 / 8.039 / 9.361 | 6.37 | 0.520s |
| 16s / d3ce1ac8c5c3 | 3 successes | 8.801 / 6.512 / 10.252 | 6.70 | 0.488s |
| 12s / 646d8972d54b | 3 successes | 6.202 / 7.468 / 8.611 | 6.52 | 0.528s |
| 16s / 8ea0000aaf51 | 3 successes | 8.987 / 9.602 / 6.527 | 6.71 | 0.468s |
| 12s / 4bb0012a73cd | 1 deadline failure; 2 unattempted | 12.017 censored / unrun / unrun | Incomplete; no throughput result | Not compared |

The final baseline stopped at its first export failure; no retry or third 16s
round followed. The 12s arm has six successes/one failure among seven attempts;
16s has six successes among six attempts. These small, unequally completed samples
are not a production failure-rate estimate. Every successful 16s render also
finished below 12s: throughput differences cannot be credited to the extra allowance,
and responsiveness during a render that actually needs 12–16s remains unverified.

The failed English input hash matches successful rounds. Guarded/whole-call/HTTP
times were 12.017/12.083/13.096s; parent expiry killed the child (exit -9), making
the duration censored. Sampled CPU was 6.95s, VMS 155.6 MiB/RSS 138.3 MiB, with no
OOM. Throttling affected 120 of 121 CPU-period deltas. This supports contention as
a contributor, without proving exclusive CPU attribution or earlier timeout causes;
child IO remains unavailable. No database lock timeout occurred.

Each complete round independently matched 20 full saved reports/successes,
100 settled mock calls, one claim each and zero active/held risk. Interrupted
readback instead matched two full successes, three unfinished jobs, 298650 synthetic
nanoUSD spent and zero active/held fees. No duplicate claim or takeover event
occurred; unfinished leases remained for normal recovery after application shutdown,
without dispatching recovery. Terminal snapshot:
2cbdbc836466ea6737ba63b70872d4bb550219fe4e5eaeec04734868726aa7a1.
The first read-only fencing query used nonexistent lease_until; its error and the
corrected lease_expires_at catalog/readback are retained separately. No data changed.
All databases stopped after readback; only their empty owned networks were retired.
Containers, logs, failure receipts and unattempted cases remain.

A separate network-none 16s probe passed actual 94-page renders before/after a
50ms injected deadline, cancellation, shutdown and single-render exclusion, with
no child left behind. /proc confirmed AS 192 MiB and CPU 15s. Separately labelled
clock simulation confirms that 10s preparation leaves 14s of the overall 24s
allocation. It does not measure live saved-image preparation.

Decision: recommend explicitly adopting a 16s render deadline in production,
subject to the rollout approval and verification below. The later matched native
pair includes a normal CN completion beyond 12s; the original cap is not
sufficiently reliable for these large inputs under overlap. Keep concurrency 1,
AS 192 MiB, CPU 15s and overall 24s. Offline support does not grant production
permission or establish hosted capacity. Hosted verification must check large
saved reports, reading and cancellation; concurrent real research still needs a
valid call window. The tradeoff is up to 4s more wall waiting/contention before
rejection, without larger CPU/memory/concurrency allowances. The compatibility
implementation accepts only `GMI_BFF_PDF_RENDER_SECONDS=12` or `16`; absence keeps
12s. Separate production approval is required before setting 16. Recovery unsets
the field or restores 12 and deploys a fresh process through the existing lifecycle;
it is not a hot change to an active child. In-flight cancellation, saved reports
and fees retain their existing protections. Production has not adopted 16s.

The configuration increment passed 203 focused cases covering parsing, two-app
composition, both deadlines against the original 24s allocation, cancellation,
shared single-render exclusion and real-child timeout cleanup. Final acceptance
uses the corrected 203-case run (4.04s) and eleven-file typing with distinct fresh
children of the verified external temporary root. Earlier default-temp checks,
format/type failures and an incorrect test dependency path remain in
`pdf-configuration-checks.json` (SHA256
`a09813d2201dcc14f415ee6772ceea0f3d910b23d8abaefb1e3f81a3579720a8`);
`pdf-configuration-final-checks.json` records the corrected boundary. Eight-file
Ruff/format checks pass. No existing assertion was weakened; CPU/memory caps and
dependencies are unchanged. Actual CI remains pending.
Old timeout causation remains independently open.

A fixed-input pair verified all 781 source files and identical PDF bytes
(af6e096d98564159cb0e25de523a52cc83f253dc6de3dacf5407494aa503c40c).
Windows-bound code rendered in 2.49s versus 1.63s for a temporary Linux-local
copy, both using 1.59s child CPU. The former had sampled disk waits; the latter
did not. This demonstrates local filesystem overhead in that pair, not the
root cause of the earlier deadline or hosted capacity. Earlier exploratory
pairs used generated identifiers and are not identical-input comparisons.
Child IO counters were unavailable and are explicitly unknown, not zero.
Native-source overlap dc116dbc045f used product6/model2, 20 sustained accounts,
43/59/59-page synthetic PDF projections and three 2.1M-pixel images per export.
All 20 reports and 100 mock calls completed; all PDFs returned 200. Read P95 was
0.52s; whole isolated-render call times were 8.79/10.94/10.85s, while HTTP times were
10.21/12.45/12.23s. Application cgroup peak was 406.33 MiB. Independent terminal
snapshot b1a6e6e5287682bd0d5f5b61dfcd2113517aa9e40ae7dce77ff479d86c7342ed
confirmed 20 daily successes/saved reports, no missing-field defaults, no duplicate
claim/takeover and zero final active/held risk. One claim_product_job timeout on
advisory lock (18413,14) remains; completion is not an overall reliability pass.
The earlier d904ea9612d3 preparation attempt was stopped: a launcher import failed
before connection; corrected catalog capture passed, but the subsequent fresh-only
fixture correctly rejected that already bootstrapped cluster. No load ran there.

Diagnostic bbc479d19ac6 retained product6/model3 and the original PDF limits,
added existing lock sampling, and used fixed 94/59/59-page inputs. It is not a
matched throughput comparison. All 20 reports/100 calls and three PDFs completed;
read P95 was 0.48s, render times 7.55/6.89/8.61s, cgroup peak 423.93 MiB.
Corrected independent snapshot
99bab8e95819bba0fc65e141c712ec6d78768b7ad03eb266fad80981684ed184
confirmed 20 full successes, no duplicate claim/takeover and zero final active/held
risk. The original reader rejected the new diagnostic case name before writes;
the corrected reader maps model_3_locks explicitly to three and additionally
requires a stopped, error-free observer. All business/count/fee checks remain.
The fixed-input maker also retains its first rejected assertion: the canonical
fixture's null language uses the existing English fallback, not an invalid body.

The diagnostic captured another global claim timeout: waiting PID1998 was blocked
by PID2555 holding (18413,14). The holder was idle in transaction at sampled ages
0.42–0.57s, moving through a savepoint, catalog lookup, password guard and
strategy_command. All PDFs had already ended. Query arguments were not retained,
so this does not yet identify the strategy action or exact Python work. Existing
native fault injection proves blocked claim rollback leaves no lease/fee/event,
followed by unique FIFO claims after release. The remaining reliability task is
to inspect and, where proven safe, shorten this strategy transaction; do not
increase lock timeouts, add retries or call the whole batch passed.

Both workloads retained all 192 source hashes and verified the 781-file native
Linux render copy; all containers stopped after readback and their empty labelled
networks were retired. The standalone higher-byte probe
pdf-byte-heavy-1792515273332 also passed at original caps (94 pages, 3.67s wall,
3.55s child CPU); all resource and actual PDF receipts remain in the existing
task temporary root. Its image normalization is included in input preparation,
not render timing. These synthetic projections are resource evidence, not large
saved-report semantic acceptance or hosted capacity. Production remains unchanged;
model4 waits for the remaining reliability work.

The next caller diagnostic ae07531819e4 separated a different failure: one
renew_product_job owner-row timeout, blocked by translation admission transaction
3212/PID1925. The owner/global locks remained held while Python parsed and bound
an already saved original (a 189.65ms application gap between database calls).
This identifies an avoidable critical-section dependency; it does not identify
the exact strategy action in the earlier global-claim incident.

OwnedReportTranslationService now validates the authorized snapshot after closing
its first read transaction, then recaptures and compares every field/type/owner
under the original execution locks before reservation. A changed, deleted,
corrupt or unauthorized original fails closed. No timeout, retry, fee rule,
permission or schema changed. Eight admission/race unit cases plus the existing
32 snapshot cases pass; focused Ruff/format and typing pass. Early test harness
language/wrapper/type-path errors remain recorded separately from these passes.

Matched diagnostic b89d4cefe1fb changed only that service in the 781-file native
source snapshot, retaining product6/model3 and the same sustained/reading/PDF
workload and observer. It completed 20 full reports, 100 mock calls and three
PDFs with no lock timeout. Translation admission lock-to-transaction-return
P95/max fell from 409.92/623.02ms to 75.38/103.72ms across 20 admissions per run;
these client-observed intervals include scheduling and commit time. Submission
to readable-result P95 was 47.67s (prior 75.38s), full throughput 6.75/min
(prior 5.67/min), read P95 0.54s and peak database connections 19. This is one
paired diagnostic, not a hosted performance guarantee or a stable optimum.

Independent snapshot
6d588bc4280324cbbb23e4b3c368f19fbbc57df1c39eeb0040728ab9a782254d
confirms 20 complete successes/saved reports, no missing-field defaults, one claim
each, no takeover and zero terminal active/held fees. The actual mock model peak
was 3; max_unresolved 3 and USD 10 risk amount were unchanged. This all-success load
does not replace existing partial/failure protection cases. All 193 measured source
hashes matched; readback preceded database shutdown and empty-network retirement.
Logs, original failures and both snapshots remain in the existing temporary root.
The post-fix replay passes its affected scenario. Earlier global-claim contention
and the PDF deadline remain separately scoped evidence; model4 must not be used
to bypass their required reliability assessment. Actual CI and production adoption
are still pending for this coherent queue batch.

The aligned PDF baseline 9e00c60ccfcc exposed a separate renewal obstruction.
Five lock samples show renewal PID999 waiting for the owner row held by
checkpoint PID1271, which was itself waiting for the global execution mutex
(18413,14) held by cost-settlement PID287. The settlement transaction lasted
698.73ms including scheduling and waits; its initial execution-lock call took
327.70ms. This is not the earlier translation parsing gap or proof of the
unidentified strategy action. The checkpoint needlessly propagated global
contention to its owner while waiting. No lease expired and no takeover or
second claim occurred before the interrupted workload stopped.

OwnedProductJobService.checkpoint now acquires the existing execution locks
before its unchanged fresh authorization and protected checkpoint call. It keeps
all owner/session/fence, revocation and fee guards; no timeout, retry, schema,
permission or production limit changes. Five lock-order/failure unit cases plus
the existing execution/worker checks pass (87 total); focused typing and Ruff
pass. Native regression 8a68355c8033 holds the actual global mutex, observes the
real checkpoint waiting before owner authorization, then completes original
250ms-timeout renewal with the same worker/fence. After release, the checkpoint
completes with fee, report and claim snapshots unchanged. All 44 SC39 migration
checks pass; independent catalog readback preceded database shutdown. Result
SHA256: 3fe7fb0e31f3b188f50b5cf9f3dc4bc5ac19a58472a7dc2444f668d9cbab8211.

The first native run 7bb58bc1920a passed 42 existing migration cases but did not
invoke the new checkpoint case: its scope receipt explicitly does not pass this
regression. The corrected run invokes it through the frozen-runtime repository
suite. Both logs and receipts remain; neither run called providers.

Affected-scenario replay 52425eb52f31 changed only the checkpoint service in
the 783-file native runtime copy. Original product6/model3 and PDF limits, fixed
inputs, eight-second arrivals, reading and diagnostic observers were retained.
All 20 reports and 100 mock calls completed; there were no lock timeouts, expired
leases, takeovers or duplicate claims. Independent snapshot
789a797bce0cf1dddba344bdf66268599156c9522f760f9d3d868b0acf40e0f6
matched 20 full saved reports/daily successes, all settled stages, 1994000 synthetic
nanoUSD spent and zero active/held fees. The full and partial rules were unchanged;
this success-only workload does not replace their earlier failure/partial tests.

PDF guarded/whole-call/HTTP seconds were 10.372/10.413/11.968 for English,
8.039/8.106/9.887 for Simplified and 9.361/9.386/11.559 for Traditional. All three
succeeded; the repeated guard interval above 10s still supports deadline comparison,
not stability at 12s. Peak sampled child CPU was 6.61s; application peak during
PDFs was 408.25MiB. Read P95/max was 0.520/0.790s, full throughput 6.37/min, and
submission-to-readable upper-bound P95/max was 52.18/54.17s. Peak database
connections were 20. Do not infer a performance gain against the truncated failed
round. All 189 recorded workload hashes matched on readback; the database stopped
after independent proof and its empty labelled network was retired.

The focused lock-isolation and affected replay gates pass. The bounded 12s/16s
comparison above stopped at a new baseline PDF expiry, without a lock failure.
No production setting or real provider call changed; earlier failures are not
retroactively passed. Model4 capacity and hosted acceptance remain pending.

The subsequent bounded caller audit found another avoidable critical section in
OwnedStrategyService.execute: saved-original validation and bundle construction
ran inside execution/owner locks. They now run after the capture transaction
closes; the original locked reservation rechecks the plan and every exact snapshot
including owner, types and artifacts. Changed, missing, corrupt, revoked, expired
or cancelled inputs cannot reserve or dispatch. The automatic A/B competition
path uses its separate execution service; this fix does not prove a new throughput
gain in the sustained workload or identify the older strategy_command blocker.

The strategy-admission-4cde4be2-9d74-417e-bb60-353fb3f277ca receipt retains 32
admission/race/deadline cases, covering product-bound and standalone execution,
plus one claim-loop recovery case. Focused four-file typing and Ruff pass. Native
SC13 compatibility verification exercised actual save/reopen, duplicate rejection,
invalid output, unknown cost and owner isolation. Independent readback matched
the saved artifact and one completed, one failed and one uncertain attempt; the
uncertain attempt still held 17408 synthetic units and one execution permit.
Readback SHA256: 378cdbfb82adaac62a64f58e2fe516e6de8fd6eac0d8422ff9b67017fe626f66.
This is not SC39 load or daily-success acceptance. The database stopped only after
readback; no task network was created. Fixture-date/import-path and idle-poll
expectation failures remain with the corrected results. Existing native SC39
claim-timeout rollback/fencing proof is reused; the new worker case confirms two
failed claims cause no dispatch, then exactly one execution after recovery, using
unchanged 2s/5s backoff and 2s idle polling. Actual CI remains pending.

The October20 user extension adds bounded model and shared-source evaluation to
the existing Goal. The actual SC39 fixture permits model active counts1–3; both
the table constraint and configure_model_risk reject4. This is an implementation
constraint, not measured proof that4 is unsafe or unhelpful. The comparison above
separates mock calls, permits and waiting and supports preparing a bounded4
candidate, alongside the open lock/source checks. It does not establish3 as the
production optimum. Any4 candidate must use a
normal compatible migration: table constraints, configuration functions, management
models, catalog/version checks and affected tests. Preserve consistency, fee and
unknown-risk checks; never edit historical migrations or remove capacity validation.
Any required schema approval precedes that extension. Keep version support, offline
measurement, real-supplier acceptance and production adoption as separate statuses.
No real-call or production limit change is authorized by this offline comparison.

#### Bounded four-model extension proposal

Status: isolated extension approved on October20. Fresh eb41dd25857c rehearsal
confirmed the exact SC39 predecessor, atomic rollback, rejection of open/busy
controls, unchanged data/ACLs, one changed constraint and six function bodies.
Full0703989e and compactc09d546d fingerprints are now frozen; seven actual
catalog consumers passed independent read-only admission. Application, worker,
password, account, daily-fee and management compatibility is implemented locally.
Targeted163 cases,63 migration-graph/history cases,19 frontend snapshot cases,
frontend typecheck and35-file Python typing/lint/format pass. The original
catalog capture left controls at2 and recorded its absent risk row as absent.

Fresh1441f28e844c then passed the complete Alembic path to r6mc0071 and restricted
four-permit verification in model_capacity_pg.py. Four simultaneous synthetic
transport callbacks had distinct durable dispatch records, four running queue
entries and one active permit per owner. The fifth owner waited without money
reservation; cancellation, duplicate dispatch, out-of-range5, mismatched controls,
insufficient risk money, expired waiting/undispatched tickets and old-executor
refusal passed. A new coordinator recovered durable tickets. This is not an
OS-kill product-worker result or a throughput measurement. Recent unknown work
left room for only three new executions; after observing the actual finite
quarantine (58.90s remaining), four became available without changing audit data
or releasing the unknown monetary hold.

Independent native readback before shutdown matched all stored final fields:
17 closed operations, four settled synthetic stages totaling1760 USD-nano,
one unresolved dispatched stage retaining17408 USD-nano, zero active execution
and no waiting/running queue entries. The12 pre-existing synthetic reports and
zero product attempts stayed unchanged: model-stage settlement is not report
success. Global/owner monetary fixtures and the restored risk ceiling were
USD10; active and recent-unknown controls were4, owner concurrency1. No missing
amount was interpreted as zero. Successor product accounting and process recovery
now also pass in the bounded cases below. Matched3/4 load is recorded below;
four-call saturation and the new model4 claim-timeout assessment remain open.

The shared Linux fixture now explicitly selects SC40; its default remains SC39.
Candidate adoption uses one guarded operator CAS with strict catalog admission,
matched cost/model controls and unchanged money/owner bounds. Focused59 cases pass.
Fresh f06825005bcd passed full/partial/failed HTTP flows: independent driver and
native readbacks agree on1 complete,1 partial,1 failed,2 saved reports and exactly1
daily success, with219250 synthetic USD-nano spent and zero active/held residue.
A host-only result-export command had a string-escaping syntax error; its snapshot
was rechecked unchanged, with no regenerated report or database correction.
Fresh fe39e33d91cb passed OS kills while queued, after claim and after original
publication:3 saved complete reports,3 successes,15 mock calls,299100 USD-nano
spent, no repeated dispatch and unchanged saved plan/deadline. Fresh65c7b2c97418
killed an unconfirmed extraction; after the unchanged permit deadline (263.00s
remaining), it failed with zero report success, released execution/inputs and
235108000 undispatched USD-nano, retaining233572000 unknown USD-nano. There was
exactly one model boundary, no retry and no invented paid-dispatch evidence.
All three use four permits but bounded sequential fault tasks, not four concurrent
full reports. Independent readbacks precede database shutdown; all1847 Python
source hashes stayed stable per run, no SQL lock timeout occurred, and only empty
task networks were retired. Containers, logs and snapshots remain. These results
do not establish throughput, hosted capacity, real-provider or production adoption.

### Matched SC40 model3/4 observation — October20

Batches119fbd2d1aca and6ec64d5d581d used the same1847 Python source hashes,
20 owners arriving every8s, product concurrency6, unchanged source/PDF limits,
and one-CPU/two-GiB application containers. The guarded model/risk configuration
was3/3 versus4/4; monetary limits stayed USD10 and owner concurrency stayed1.
Twenty-four focused observation tests and affected Ruff checks pass. The observer
now records owner status and base-report GET bytes after database closure, including
polling lag; this is not selected-language browser paint time. Failed reads and PDF
transport timeouts are retained before assertions, never defaulted to zero.

| Observation | Model permission3 | Model permission4 |
| --- | ---: | ---: |
| Complete / partial / failed reports |20 /0 /0 |20 /0 /0 |
| Batch seconds / complete reports per minute |201.68 /5.95 |211.40 /5.68 |
| Submission-to-readable P50/P95/max seconds |50.53 /61.01 /64.55 |59.35 /69.75 /70.17 |
| Acceptance P50/P95/max seconds |0.55 /1.15 /1.25 |0.88 /2.59 /2.77 |
| Product queue P50/P95/max seconds |1.73 /8.84 /15.97 |3.70 /16.73 /17.38 |
| Read/reopen P50/P95/max seconds |0.28 /0.68 /0.96 |0.39 /0.86 /1.24 |
| Actual mock-call peak / execution-permission peak |3 /3 |3 /4 |
| Actual mock-call occupancy / sampled permission occupancy |33.25% /68.39% |23.79% /55.32% |
| Per-request model-wait P95 / SQL total P95 seconds |12.32 /20.38 |3.45 /26.35 |
| Report-source waiting P95 seconds |3.28 |4.54 |
| CPU seconds including startup / peak memory MiB |111.69 /317.58 |134.54 /319.18 |
| Peak database connections including observers |19 |21 |
| Peak execution fee hold, synthetic USD-nano |1427544000 |1671868000 |
| Database lock timeouts |0 |1 product claim |

All six PDFs succeeded. Guarded render intervals were7.61/6.15/6.18s and
6.64/8.69/10.64s for English/Simplified/Traditional; corresponding HTTP times
were8.82/8.03/7.76s and7.57/10.33/12.63s. These inputs had no images. They do not
replace the larger image-bearing deadline comparison or resolve its failures.
SQL/source spans overlap permission time and cannot be summed as disjoint phases.
This finite all-success workload does not measure partial-report throughput.

Independent driver and native readbacks before shutdown agree on20 full saved
reports and20 daily successes per batch. Each run observed100 mock calls and
1994000 spent
USD-nano, zero active/held/pending/input residue and no unknown risk. Each job had
one claim and terminal fence2; no takeover or repeat dispatch was observed. Native
snapshots are15e5478baa1fcb43e4c8cff2d199dbe29438ac4c092dc14193d25c19ca3f51f6
and08797d17426bfa2a11b1c1109dc519af78f3789a27ea9c1c1d362d1f113b71e7.
Both databases stopped after evidence; only empty owned networks were retired.

Model4 reliability is NOT PASSED: at20:25:39.094 UTC PID905 timed out in
claim_product_job on advisory lock18413/14. Its blocking PID/transaction was not
captured. Existing rollback/fencing fault tests and successful final accounting
remain valid but do not identify this blocker. Diagnose this bounded claim case
before further four-call comparison; do not lengthen lock timeouts or add retries.

Four permissions reduced model waiting but did not improve the measured user path:
P95 increased14.34% and complete throughput decreased4.60%. Actual calls never
exceeded3, so this is not a saturated four-call benchmark or a proven capacity
ceiling. Retain3 as an offline candidate, not production adoption or final optimum.
No broader parameter search is justified now. Shared interactive search/identity
measurement remains open. Native SC40 source readback confirmed global2/provider1,
waiting12 and per-owner6; this is isolated-schema evidence, not a production readback.
The safe derivation is sc40-model-3-4-reviewed-comparison.json in the existing task
temporary root. Overall queue/browser/CI/hosted acceptance remains incomplete.

The bounded follow-up f30f26998e36 stopped at an English PDF503. Its extra
SQL caller/transaction trace and50ms lock observer are diagnostic overhead, not
an additional comparable model4 throughput result. The trace retained25150 events
with zero dropped;141 lock samples recorded40 successful claim calls, maximum
observed query round trip73.7ms. Two sampled claim blockers were strategy_command
and COMMIT on PID314; neither timed out. Transaction age is not lock-hold time.
The original20:25:39 claim timeout was not reproduced and its blocker is still
unknown; do not mark overall reliability passed or infer a repair from this run.

The PDF failure is retained alongside successes: guarded wait12.036s, whole
isolated render12.064s and HTTP16.453s. No images were supplied. Child CPU4.69s,
RSS66.97MiB/VMS80.43MiB are sampled lower-bound/peak observations, not evidence of
hitting CPU15s or AS192MiB; no OOM was recorded. The cgroup was throttled in102 of
122 additional periods. Diagnostic overhead and CPU competition are relevant
observations, not a proven cause of this or the older uninstrumented timeout.
The existing12s/16s comparison and its stopped/unrun samples remain separate.

Before database shutdown, the retained native snapshot contained2 complete,
1 partial and5 unfinished jobs. The terminal-only verifier correctly rejected
that whole scope; its failed receipt remains. A separately labelled terminal
subset then passed against all7 owner/day journals: exactly2 daily successes,
with the partial result excluded. Five request-bound originals were saved,
including2 belonging to unfinished tasks. Twenty mock responses were observed;
spent398200 USD-nano, active/held/unknown0, pending/input5. Every job had one claim;
no takeover/repeated claim was observed. Recovery of the interrupted tasks was
not exercised. The partial task's core extraction/synthesis settled and its
unstarted strategy/language stages were cancelled; its precise failure reason
was not captured and is not silently accepted. The stopped database, logs and
inputs remain; only its verified empty network was retired. All1848 Python
hashes were stable during the workload.

The initial launcher failed before creating an application or driver because a
new diagnostic case was missing from its constructor allowlist. Zero jobs were
read back before the exact correction; the failed launcher log remains. Thirteen
related observation tests passed; the final typed observer passed6 focused tests,
two-file strict typing and five-file lint/format after recorded corrections.
The bounded review hash is87d1770d044916eaf504ded46ecfd3d394e7a848f85e099dc5333da0ccb59253.
A later read-only query on a network-none copy of the stopped test database
confirmed no user cancellation and unexpired execution/session deadlines for
the partial task. Its terminal state cleared the lease, so this cannot establish
its last renewal or cancellation cause. No application/worker ran on that copy;
the original volume was mounted read-only. Metadata snapshot SHA256:
dedccb0c278152c2bac69fb2c06273d7b4c52050ac8fdb1bf9eb406572b8707e.

Evidence availability correction at21:01 UTC: the previous task temporary root
was absent for an unknown reason. The two snapshots above were recovered from
the same session's retained objects and match their original SHA256 values;
other recovered summaries are explicitly labelled in recovery-manifest.json in
capacity-evidence-recovered-20261020 beside the current Goal attachment. This is
evidence recovery, not a fresh database or workload pass. Stopped test containers
remain. Raw files not recovered remain unavailable; do not claim a new full
revalidation from the summaries. No production parameter, retry, lock timeout
or dependency was changed.

The October 21 reliability follow-up 35ac914d2a59 completed 20 full reports and
100 mock calls. Independent native readback before shutdown matched 20 saved
reports and successes, 1994000 spent USD-nano and zero active, held, unknown or
pending-input residue. Every job had one claim and terminal fence 2. All 1848
source hashes stayed unchanged. The test observer recorded 184 renewals: 182
returned current authority; two returned null after their reports had already
committed completion. Neither was an execution loss. No operation failure,
takeover, duplicate claim or workload SQL error was observed.

The 562 lock samples included nine claim-wait observations. The retained SQL tail
contains 51 successful claims, maximum query round trip 200.6 ms. Sampled blockers
included atomic model-dispatch accounting, collection registration and checkpoints.
Transaction age is not lock-hold time. The bounded SQL ring retained 50000 events
and dropped 53432 earlier events; no complete caller trace is claimed. PostgreSQL
logs, renewal outcomes and final accounting were retained independently. Diagnostic
overhead disqualifies this run from performance ranking. Native readback SHA256:
2892515e9810ea8515a9d9368ddf25351e421de75e2fa39d5365ec64ebcd55cb.

Three image-free PDFs passed unchanged caps; guarded intervals were
9.085 / 9.937 / 10.520 seconds. Earlier failures and the larger-input 12s/16s
comparison remain part of the decision. They do not establish stable 12-second
headroom or implicate the 192 MiB address-space or 15-second CPU cap. The
16-second render-only candidate retains its missing acceptance and separate
production-approval requirements.

A further read-only query on the existing network-none metadata copy found the
older partial request's session unrevoked, its idle deadline at 21:44:05 UTC and
its confirmed password observation valid until 20:51:04 UTC, all after the
20:44:02 partial closure. Those expiry causes are excluded; the cancellation
cause is still unknown. The stopped original container's log was recovered;
its 25150 SQL events exactly match the retained trace. Its two recorded JointStop
exceptions occurred later during shutdown and cannot explain this partial.
No worker ran on the copy, which is stopped again. Authentication-timing hash:
14d60f18731b8fe782f1fd8567e6cdea1446682433504831727d3bf35694d6ab.

Current safety and reliability decision (October 21):

| Observation | Safety finding | Reliability disposition |
| --- | --- | --- |
| Task-claim timeout | A claim grants authority only after commit. Native pending-claim rollback/fence checks and worker fault injection verify no unconfirmed dispatch, unchanged state on rollback and one execution after bounded recovery. The matched pair and follow-up have no duplicate claim, dispatch or fee discrepancy. | The transient failure class is covered; the original blocker was not retained. Later short accounting/checkpoint blockers do not establish its cause. Do not label the historical timeout repaired or the four-permit group reliable. |
| PDF deadline | The parent stopped the child; reports and model accounting were preserved. No OOM or CPU-limit termination was observed. The scoped 12–16s fault check verifies completion, cancellation, single-render exclusion and cleanup. | The later native full-overlap pair below retained all three 12s failures and returned all three 16s exports, including a normal CN render at 12.694s. This supports a provisional 16s render-only candidate, not a failure-rate or hosted-capacity claim. Keep AS 192 MiB, CPU 15s, concurrency 1 and whole-engine 24s. Live image preparation and hosted adoption remain unverified. |
| Unexplained partial | Independent stored-result/count/fee checks preserve the valid original and exclude a full success. A new saved-original cancellation probe below verifies the affected cleanup branch. | The historical trigger is still unknown; later shutdown errors do not explain it. The new probe proves safe cancellation handling, not the historical cause or its absence under load. |

The corrected single-request probe a5a8a6c297c3 injected CancelledError after the
original publication checkpoint. Real Linux HTTP and independent PostgreSQL
readback agree: one readable partial, zero full successes, two mock model calls,
39700 USD-nano spent, zero held/active/unknown fees, one claim and terminal fence 2.
Execution input was cleared; same-key resubmission did not dispatch again and
another account received 404. Native snapshot SHA256:
4aae7bd8d91e6dade923209838e7d66fc4d50624b3f35f94b5ed7885e05d321b.
The earlier 2738fcc8eb0f probe stopped at a verifier error: its injection read the
request ID from the wrong object and raised AttributeError, and its stage-log
assertion ran before logs were persisted. Preserve its partial/save/fee evidence,
but it is NOT a cancellation pass. The corrected probe asserts the exact injected
request and CancelledError category after drain; no product rule was relaxed.

Worker diagnostics now correlate renewal-check failure, unavailable renewal
authority and execution cancellation with the request ID and exception class,
without logging exception messages, inputs or credentials. This repairs the
observability gap only; retry, timeout, lease and fee behavior are unchanged.
The 28 affected worker/observer cases, 35 event/readback cases, focused typing
and Ruff checks pass. Original outer-tool interruption, output-directory
precondition failure, static formatting failures and incomplete focused-type
selection remain in reliability-final-693aa537-81ff-4284-ac0a-8e1e6b10a124 beside
the Goal attachment; corrected checks are separate. Both new task databases are
stopped and only their verified empty networks were removed.

The original matched application logs were recovered from stopped containers;
read-only metadata copies recovered all 60 queue-operation finish times per arm.
Both copies used network none, preserved their original volumes read-only and are
stopped. This is an analysis of existing work, not a new workload or capacity pass.
The resulting decision separates four questions:

| Question | Current evidence | Decision |
| --- | --- | --- |
| Four permissions effective? | Existing isolated fourth-permission/fifth-wait protection checks pass; the original timeline contains four simultaneous scheduler grants. | Yes, offline. |
| Four actual calls demonstrated? | Both matched groups have 100 mock calls and peak actual concurrency 3. Calls last 1–3 seconds with spaced arrivals. | No; this load does not prove sustained four-way overlap or a hard three-call ceiling. |
| End-to-end benefit? | Four permits had lower throughput and higher submission-to-readable latency in this matched workload. | Not demonstrated; this is not a general optimum. |
| Reliability passed? | The historical claim blocker was not captured; normal large-PDF deadline failures and the unexplained partial remain. | No group-level pass. Preserve the independent safety checks. |

The following are summed operation-seconds, not user elapsed time. Scheduler
occupancy begins at the observed queue-ready return and ends at the stored
slot-release timestamp; it includes the ready state before financial reservation.
It must not be relabelled as the original sampled financial-permit occupancy.

| Within scheduler occupancy | Model 3 | Model 4 |
| --- | ---: | ---: |
| Ready, before first actual call | 143.18 | 179.29 |
| Actual mock calls | 200.63 | 200.84 |
| Between calls: validation, settlement and next-call preparation | 38.81 | 54.06 |
| Last return to recorded release | 53.99 | 65.52 |

For initial research specifically, source-scheduling waits overlap 63.98 / 72.76
operation-seconds of the first row (unioned within each request, not added again).
Thus some model scheduling capacity is occupied during non-model work. The
remaining interval is not an identified database bottleneck: parsing, checks,
accounting and scheduling were not all separately timed. Recorded release precedes
transaction commit; wall/monotonic alignment spread is below 23 ms. The product
journal's dispatched_at is an accounting observation, not a replacement for the
recorded wire-entry timestamp.

Queue-acquire spans overlap full scheduler capacity for 48.69 / 5.32 wall seconds.
They include guard checks, polling and SQL. The earlier recovered summary field
fullModelEligibleWaitingSeconds likewise describes sampled overlap, not proof that
capacity was the sole blocker for an otherwise qualified call. Original summaries
remain intact; no model-only eligible-wait conclusion is drawn from those names.
Reconstruction and method: matched-permit-timeline-7fc34fd8 beside the Goal
attachment, review SHA256
0cc9f7f40c4c26651e648dab4872f99a58eca3aefd6c297aa009dc25604d9065.

The October21 bounded occupancy review separates the lifetime of the account,
request and fee-operation binding from the interval occupying a scheduler permit.
Those bindings and their audit/recovery records remain intact; unbinding them is
not an optimization goal. Non-wire work is not automatically avoidable occupancy.

| Interval / owner | Disposition |
| --- | --- |
| Saved-report translation: snapshot validation and immutable translation binding | Moved before queue acquisition. This also serves the normal product's initial language stage. Exact owner/artifact/metadata checks, current permissions, product lock and fee reservation still run after waiting. |
| Saved-report strategy: saved-snapshot parsing | Moved before acquisition. Time-sensitive bundle/source checks remain after waiting, followed by the original atomic current-plan, exact-snapshot, cancellation and reservation checks. |
| Joint initial research: source waits after research-cost reservation | Retained. The existing queue-ready → running transition, cost operation and daily-product binding authorize those source boundaries and recovery. Deferring only this permit would break that coupling; separating authorities is not this minimal fix. |
| Automatic original / competition stages | Existing pre-queue reads are reused. Required post-wait frozen-plan, collection/result and operation checks remain; the current evidence does not identify another safely removable block. |
| Model return → validation / settlement / publication | Retained until validated result and bound fee/execution state are safely settled. Early release cannot imply that unresolved work or risk disappeared. |

The four focused suites pass 50 cases, including changed/deleted/wrong-owner
snapshots, plan change/expiry, cancellation and corrupt input before reservation.
Nine-file typing and four-file Ruff/format pass. The initial format failure and
three omitted transitive type-check roots remain beside corrected evidence in
permit-preparation-final.json, SHA256
32652b0abd4ae80af0c11ae46055d55432314bfe9d529b3eade0e1646284aabd.
No SQL, retry, lease, budget or production limit changes accompany this ordering
fix. Translation removes snapshot validation/binding construction from permit
occupancy; strategy removes saved-snapshot reading/parsing. Neither path has a
before/after duration or throughput measurement. The focused tests prove ordering
and protection, not a measured speedup. The earlier timings predate these changes.
For joint research, current source authorization, dispatch ownership, exact
post-wait checks and atomic settlement remain necessary. Whether other preparation
or post-return intervals can safely occupy a shorter permit interval is not
determined by the existing timeline; their individual cost is not resolved.
No further safe change or material bottleneck change is established. Close this
bounded review and proceed with product 6/model-permit 3 as the currently supported
candidate, not a proven optimal limit; no additional 3/4 pair or model 5 is planned.

Queue poll failures now distinguish claim, reconcile and dispatch setup using
existing finite database labels, without SQL or private error messages. The 36
affected worker/diagnostic cases and focused typing pass; import wrapping was
corrected after its retained Ruff failure. Retry intervals and authority checks
are unchanged. This improves future attribution, not the missing historical cause.

The lease harness also had a stale empty-poll expectation. Its corrected two-case
native check holds the global or cost lock while empty polling returns None;
all ten table snapshots remain unchanged. The existing pending-job lock-timeout,
rollback and fencing assertions are retained. The first launcher lacked its module
search path and failed before database access; its failure and corrected result
are separate. No full report workload was repeated for this correction.

The remaining PDF deadline-region check used the same synthetic input in each
paired arm, with full rendering followed by an explicit output hold. The 12s arm
expired at 12.011s; the 16s arm returned a valid 26-page PDF at 14.698s. A second
render was refused in 3.7ms during that interval. A focused cancellation/reuse
check stopped at 12.582s and then rendered successfully in the same process.
All owned children exited and render leases were released; Linux AS 192 MiB and
CPU 15s remained enforced. These Windows-source-bound, network-none fault probes
verify deadline behavior, not normal rendering speed, HTTP responsiveness, live
image preparation or Render capacity. Production limits are unchanged.

Two failed test scripts remain failed: pre-render idle plus full rendering exceeded
16s; the corrected paired script then wrongly required a cancelled render to have
already completed. Its valid paired outcomes are retained; only cancellation and
the previously unrun same-process reuse were repeated with the corrected premise.
No product assertion, input or rendering work was reduced. Independent artifact
readback checks PDF hashes, outcomes, limits and cleanup; review SHA256
d7d4d4f88d6c3ee7e5449fa0cef35de213bf86e1755cad20be616df79dfff2b2
(pdf-deadline-region-review.json in reliability-final-693aa537-81ff-4284-ac0a-8e1e6b10a124
beside the Goal attachment). All probe containers are stopped; none used a network.

This closes the bounded diagnostic step with the historical claim blocker and
partial trigger explicitly unknown. It does not pass the original failed groups
or whole-queue reliability. Preserve the native rollback, cancellation, fee and
saved-result proofs; do not repeat entire historical workloads to erase failures.
Retain product 6/model 3 only as an offline candidate. The first shared-source
probe below was interrupted by PDF failure and also exposed an owner-row renewal
timeout. Resolve those affected reliability questions before resuming the source
comparison or deciding whether one matched 3/4 sensitivity pair is useful.
No such pair or model 5 was started here. If required, changed durations/arrivals
must match in both arms;
do not bypass protections to manufacture a four-call peak. A 4/5 proposal still
requires actual four-call utilization, comparable end-to-end benefit, model-only
eligible waiting and headroom in reads/search/PDF, accounting and recovery, plus
exact approval for new constraints or production changes. Hosted acceptance,
remaining queue gates and delivery are open.

**Interrupted shared-source baseline — October 21.** The isolated SC40 batch
84c9f0347fca retained product 6/model 3, one turn per provider, two global source
turns, twelve waiting turns and one PDF renderer. The actual source index and
command fingerprint were read back before/after; no supplier limit was changed.
It scheduled 20 products at eight-second intervals plus twelve search/preparation
arrivals. Only seven products and three searches ran before the first PDF failed;
remaining interactions are explicitly unattempted, not zero-latency successes.
Three search HTTP durations were 1.024/6.890/4.918s. IGDB's last two queue waits
were 5.370/2.315s; same-provider occupancy overlapped 3.753/1.578s respectively.
The rest can include fairness, polling and checks; these overlaps do not establish
a sole bottleneck. Mock transport, turn occupancy and HTTP latency are separate.
Wikidata identity has no wire-call span. This is no supplier-RPS or capacity pass.

The image-free English PDF exceeded the unchanged 12s parent guard at 12.010s
(whole render 12.500s; HTTP 14.752s). Sampled child CPU was 4.28s, peak VMS/RSS
102621184/88244224 bytes, with no OOM. CPU throttling and disk-sleep samples coexist;
Windows source bind mounts prevent attributing this to Render or CPU alone.
Retain the failure. A follow-up frozen-input pair used the same three full image
payloads, 1 CPU/2 GiB and a fixed 25% CPU companion. Native-volume guard times were
7.589/9.788/11.570s; Windows-bind times were 10.623/8.616/9.117s (EN/CN/TW).
All six rendered, but ordering was mixed and the native TW sample had only 0.430s
before the deadline. This is neither a filesystem-only explanation nor a stable
failure-rate estimate. Earlier reconstructed-fixture samples had unequal payload
hashes and are excluded from matched-input conclusions. Child VMS reached
163905536 bytes in the native pair; this is distinct from RSS and the 192 MiB
address-space limit. The 15s CPU guard, PDF concurrency 1 and 24s whole budget
remain unchanged. The completed native-volume full-overlap 12/16s comparison
below replaces the pending comparison, not this earlier result. Retained
filesystem results are in filesystem-pdf-5a7558ad beside the Goal attachment
(review SHA256 955dc7cb1346a0c93856708429d4d76e06628de6679dfbabbb1b428c929a00d8).

**Native PDF overlap and cleanup closure — October 21.** Both arms used the same
frozen large EN/CN/TW reports and three image payloads, product 6/model 3/provider
1/global source 2/PDF 1, eight products at eight-second intervals and three searches.
Only the PDF wall guard differed; AS 192 MiB, CPU 15s and whole-engine 24s remained.
Application CPU/memory were 1 CPU/2 GiB. These are local isolated Linux observations;
image bytes were preloaded, so live acquisition and Render capacity are unverified.

| PDF guard / outcome | EN | Simplified Chinese | Traditional Chinese |
| --- | ---: | ---: | ---: |
| 12s: guarded duration, all HTTP503 | 12.023s | 12.027s | 12.012s |
| 16s: guarded duration, all HTTP200 | 8.974s | 12.694s | 9.855s |
| 16s: whole isolated render / HTTP | 9.001 / 9.875s | 12.733 / 14.449s | 9.910 / 11.159s |

The failed samples are censored wall-time observations, not missing or successful
renders. The CN result supports a bounded 16s candidate; faster EN/TW results do
not establish a deadline-induced speedup. One pair cannot estimate failure rates.
Peak child VMS/RSS were 163938304/145997824 bytes; sampled child CPU reached
7.87s (sampling is a lower bound), with cgroup throttling and no OOM. VMS is not
RSS; CPU seconds are not wall seconds.
The 43/59/59-page PDFs retain exact page text, boxes and annotation counts against
the same frozen-input baseline. Three representative pages were visually checked;
this is not fresh full-layout acceptance. Each arm independently retained eight
full saved reports/day successes, no partial/failed result, spent 797600 USD-nano,
zero held/active/unknown risk and pending inputs/reservations, one claim per task,
no takeover/replay dispatch and foreign404. Read/search/PDF remained no-store.

The 12s arm is NOT a reliability pass: it also recorded two workload lock timeouts.
One cleanup ran after its report had closed, unnecessarily seeking global lock
18413/14 behind another account's registration/commit work. The other renewal
waited on the owner's users row behind daily-product commit/WAL work. Its next
renewal succeeded at 08:29:11.420 UTC before the previously confirmed 08:29:33.486
expiry, with the same fence; no execution loss, takeover or duplicate dispatch
occurred. Existing real owner-lock and expired-fence fault proofs remain applicable.
The 16s arm had no workload SQL/operation error; its eight successes do not pass
the original failed groups or establish long-run reliability. Review:
pdf-native-overlap-a2b31cdb/review.json beside the Goal attachment, SHA256
a4c661dfea56c0a40a26a725f5e6f6f4726d59b5224fe949b392711e7d66f0da.

Closed-request cleanup now returns through an owned read transaction without the
global lock; unfinished requests still acquire the original lock and re-read
before fencing. No timeout, retry, SQL permission or fee rule changed. The 69
focused cases, typing and Ruff checks pass. A native held-global-lock probe refuses
the control but returns the closed request in 0.062s; invalid request bindings
remain refused and all database rows match before/after. Normal frozen mock
password revalidation preceded that snapshot; no real provider/report call ran.
Initial scripts failed on a retired network, missing password refresh and missing
idle-deadline proof respectively; their failures are retained, not passed checks.
The corrected receipt is reliability-final-693aa537-81ff-4284-ac0a-8e1e6b10a124/
closed-cleanup-native/v4/result.json (SHA256
b605f3a9a3042cb76edf76fe64da3a401ca51073883afacaad56cb041c341551).
All task databases/containers are stopped and verified empty owned networks retired.
Production PDF limits remain unchanged. Hosted adoption, source capacity, remaining
queue gates and material CI/delivery remain open; no model 5 comparison is proposed.

**Completed shared-source baseline — October 21.** After the targeted reliability
closure above, batch 189202e8b9ee completed the previously interrupted path with
product 6/model 3, provider 1/global source 2/waiting 12, and the offline PDF 16s
candidate. The other PDF limits and eight-second arrivals were unchanged. The
same native code volume strategy, frozen EN/CN/TW inputs and images were used;
providers/models were simulated. No extra heavy lock sampler ran. This is one
baseline, not a new 3/4 comparison or a ranking against diagnostic-heavy runs.

Independent pre-stop readback verifies 20 complete saved reports/day successes,
zero partial/failed results, 1994000 USD-nano simulated spend, and zero held,
active, unknown risk, pending inputs or reservations. Every job had one claim
and terminal fence 2. There were no workload SQL errors or failed measured spans.
Of 171 renewals, 167 succeeded and four were correctly refused after terminal
closure. This bounded run passes its reliability checks; it does not turn earlier
failed groups into passes or estimate long-run failure rates.

| Observed HTTP path | Samples | Median | P95 / maximum |
| --- | ---: | ---: | ---: |
| Product acceptance | 20 | 0.665s | 1.313 / 1.813s |
| Submission to saved result readable | 20 | 56.704s | 67.421 / 69.911s |
| Library/status/report reads | 224 | 0.303s | 0.632 / 1.338s |
| Interactive search during research | 6 | 3.790s | 6.981 / 6.981s |
| Identity preparation during research | 6 | 6.617s | 11.169 / 11.169s |

Median averages the middle pair; P95 uses nearest rank. Six observations cannot
estimate a production tail. All twelve interactions returned HTTP200/no-store;
no starvation occurred in this finite workload. Product wait median/P95/max were
2.052/16.614/19.027s. Full throughput including drain was 5.869/min; partial
throughput was zero. Readable timing includes status polling and report bytes,
not browser paint. The original driver order-statistic summaries remain preserved.

The slowest preparation's IGDB wait was 8.744s, including 6.854s overlapping
another IGDB turn and 1.067s overlapping globally full capacity. These overlap
and must not be added. Its IGDB turn then lasted 0.110s. The slowest search's
IGDB wait was 6.397s, including 3.770s of same-provider occupancy. Single-provider
serialization contributes to delay; fairness, polling and checks also remain.
The unchanged SC40 source function/index were independently read back. Peaks
were two global turns and one per provider; a turn may contain several client
methods. These are not supplier HTTP/RPS measurements. Wikidata's synthetic
identity path has no transport span. Raising provider concurrency would require
an approved successor to the unique index and guarded claim function; this run
does not justify bypassing those protections or infer real supplier headroom.

All 100 mock model calls returned, with actual peak 3 and 32.7% aggregate
three-call utilization over submission-to-readable wall time. This is not proof
of model-only eligible waiting. Do not start another 3/4 pair merely to manufacture
a peak of four; the existing four-permission status table remains authoritative.
PDF guarded times were 8.486/8.489/10.083s; all three exports' bytes exactly match
the already reviewed frozen-input PDFs. This does not erase the matched 12s
failures. Application memory peaked at 419069952 bytes, without OOM; event-loop
lag P95/max was 0.0104/0.171s. The maximum observed client SQL duration was 0.501s,
not an isolated lock-wait measurement. Test database clients peaked at 20,
including driver/observer connections; do not use this to resize production pools.

Evidence: source-baseline-fa0980b7 beside the Goal attachment; independent snapshot
SHA256 c669c37a973b59febe14d78bdba98d5a400b6f4dbeb4ae219201f8b2b1ebea76;
review-v2.json SHA256 e6bdb7a811de553328cfcd2ef53c5d84cb6b9219c6ed4368285060f6e7ee4d51.
The review launcher initially named an absent Node executable; the existing runtime
then analyzed the preserved data. Version 2 corrects the median convention only.
All batch containers are stopped; the verified empty owned network is removed,
with logs/data retained. Normal browser gates, material CI/delivery, supplier/hosted
validation and separately approved production adoption remain open.

Browser preparation found that a failed status read/action left an unqualified
previous state in Recent requests. Entries now say Last confirmed status when
their read/action or list refresh is unavailable; a successful status read removes
that qualifier. English, Simplified and Traditional normal-menu projections were
observed. The 26 owning component tests and frontend typing pass; the first four
new assertions failed because an exact text lookup targeted adjacent text nodes,
then passed with the same behavioral assertions scoped to their rendered row.
No task, fee or polling behavior changed. Subsequent human-confirmed Chrome
100%/200% checks on the same tab passed the affected offline UI: three-language
states, server-list rediscovery without the local journal, keyboard cancellation,
reauthentication of the same request, partial-result navigation, queue-full
nonacceptance and duplicate-click suppression. Light/dark and 320/390/640 CSS-pixel
reflow remained readable without horizontal overflow. Anonymous state removed
private task/preparation content. The synthetic identity switch returns the same
server fixture, so cross-account isolation relies on the separate native tests.
The CDP buffer was truncated: the retained subset had no exception, but this is
not proof of a clean full-session log. The fixture prohibits external fetches;
no live account/provider/model was used. Full CI and hosted adoption remain open.
Compact evidence is in queue-ui-cc19ddea-e960-4bce-b619-f11cf736dacd;
`browser-acceptance-final.json` SHA256
65afc2753dc041ce272656463a63b8468450f262544a786579cd89b6cb89ba43.

**Earlier interrupted probe, continued.** PostgreSQL recorded a renewal timeout
on the owner's users row at 07:28:00.726
UTC; its blocker was not sampled. Each job had one claim; final nonterminal leases
extended beyond server exit. The verifier now records safe request/fence renewal
outcomes in ordinary capacity runs too, without enabling the heavier SQL sampler,
changing retries or exposing messages. Eleven affected observer tests pass.

Native readback before shutdown of the database verified one complete, one partial,
five saved originals and five unfinished jobs. Only one full success was counted.
The partial closed after the test's PDF-triggered stop request; a later strategy
command was fenced after closure. This does not explain the older unknown partial.
Spent was 338350 USD-nano; active execution, execution-held risk and unknown risk
were zero. Future product-stage risk remained 3641820000 USD-nano across unfinished
plans, matching their daily ledgers. It was neither cleared nor reported as zero.
The full-batch terminal readback remains failed; the explicit terminal subset and
all owner/day counters pass. An initial readback assertion wrongly equated product
plan holds with execution holds; corrected checks preserve both scopes and the
failed attempt. Preparation also retained a pre-connection port-preflight failure.

The 15 source-observation tests, eleven renewal-observer tests, focused typing and
eight-file Ruff/format checks pass. A wrong expected diagnostic label was corrected
to the existing lock_unavailable vocabulary; product behavior did not change.
Review and original failures are in shared-source-91362099 beside the Goal attachment;
review-corrected.json SHA256:
ce7666d47ecaba7ee2f1ad21cfff478efcd81e43610f908c60f2638905b094fb.
Both task databases are stopped, owned empty networks retired, logs/data retained.
No production setting, provider call, new CI run or delivery occurred.

**Affected registration/renewal diagnosis — October 21.** Eight synthetic requests
completed as five full and three partial reports; independent saved-result/day
readback counts exactly five successes, with spent 617600 USD-nano and no held,
active or unresolved execution risk. Each job had one claim, with no takeover.
The batch nevertheless failed reliability: one captured global-lock blocker was
automatic collection registration doing pure input reconstruction while locked;
another wait included WAL commit time. A separate compact-catalog renewal timeout
recovered before its confirmed lease expiry. Two partial cancellation roots remain
unknown; one partial followed collection accounting uncertainty. The image-free
PDF failed its 12s guard at 12.045s (whole 12.091s, HTTP 15.651s), without OOM.
These outcomes do not explain every older timeout or partial result.

The minimal registration repair moves pure reconstruction before the transaction
and preserves stored-input, session, deadline, fee and receipt checks. Its 150
targeted tests, focused typing and seven-file static checks pass. The affected
eight-request replay a2a913542dc4 passed native saved-result/counter and fee
readback: eight full successes, spent 797600 USD-nano, no held/active/unknown risk,
inputs or pending reservation. Each job had one claim; replay caused no dispatch
and foreign reads returned 404. There were no operation or workload SQL errors;
75 renewals succeeded and one stale renewal was refused after normal completion.
The earlier cancellation roots remain unknown. The lighter SQL observer changes
overhead, so this is no throughput comparison. PDF still failed at guard 12.014s
(whole 12.038s, HTTP 13.488s); overall reliability remains open. The replay review is
registration-recheck-11f86ee1/review.json beside the Goal attachment, SHA256
be0d2b47455b8723b1ee8b0f5f7bd239cf8af5c22f2bc73110e7036b5402d54e.
The observer now preserves bounded exception causes
without messages, inputs or SQL values. The original diagnostic also incorrectly
expected HTTP202 for terminal replay (the contract is HTTP200); that check failed
and remains failed, independently of the successful result/count readback. A
separate read-only field-query failure remains retained. Evidence is in
renewal-owner-42d0bfd4 beside the Goal attachment (review SHA256
738e3fbde7e64359c6f282e7c028cb274dcba7574d3d4053468e1282b15b36f4). The database is stopped and its verified empty
network removed; logs/data remain. No production change or new delivery is claimed.

Preparation 63131bfae482 never started an application: its fixture selected 4 before
the driver-required guarded transition from 2, so the precondition rejected it
after queue-control configuration but before report requests or model calls.
Keep this preparation error separate from capacity results. Both diagnostic
databases are stopped, their empty owned networks retired, and containers/logs
retained. The 27 observer/worker tests and affected Ruff checks passed. Detailed
outcomes are in sc40-reliability-35ac914d2a59/reliability-review.json beside the
Goal attachment (SHA256 4daf03bdcb90a3d4b03d8f556ba9063f37885344c11aa83ae860f49b4d39d9bf).
No production setting, real call, new CI run or delivery is implied.

Two script/fixture failures remain separate: 1c79d932121f queried the wrong
version-table name before any execution; corrected read-only inspection confirmed
public.gmi_alembic_version and zero calls. bc0302b3e603 passed four-permit/expiry
checks but its legacy timestamp mutation conflicted with append-only incident
audit. The successor waited for real database time instead of altering the
audit or disabling a trigger. All three databases were stopped after evidence;
no dedicated network was created, dependencies changed or live call made.

The earlier87447da2da16 capture failed by calling len on scalar catalog fields;
its corrected independent read-only result remains separate. The fresh capture
retains an initial container-observation timeout and a pre-connection temporary
script import-path failure. The same verified script then completed through the
backend module path, without dependency repair. Earlier wrong-role, launcher and
bootstrap-only failures remain preserved. No real calls or production writes
occurred. The user prioritized closing model3 lock reliability before any model4
performance comparison. Preserve the valid model2/3 outcome and accounting
evidence; establish the blocking transactions and affected recovery/fencing
checks first. If a repair changes the bottleneck, refresh the affected model3
baseline before comparing4. The approved successor follows r6pq0070 with a
separate SC40 catalog/profile; it does not amend historical migrations.

| Area | Proposed exact scope |
| --- | --- |
| Database | Change only model_risk_control.max_active's allowed range from1–3 to1–4 and replace configure_model_risk with a successor accepting1–4. Preserve its signature, quiescent CAS, audit write, money/unknown-risk checks and atomic update of research_cost_control.max_active. No new table, role, LOGIN, grant or direct runtime table access. |
| Compatibility | New successor catalog/upgrade modules and migration; freeze actual full/compact snapshots, counts, constraints, bodies and ACLs from isolated PostgreSQL. Add explicit SC40 branches to product job repository/worker, controlled-policy, password-recovery and administration catalog admission. SC38/SC39 support and their exact gates remain. |
| Management | RiskSnapshot.max_active in administration_admission_state.py and the risk.max_active wire validator in frontend/src/administrationAdmissionWire.ts accept1–4. Preserve max_unresolved>=max_active and every other validation. Existing platform cost-table range1–16 needs no enlargement; each owner's execution limit stays1. |
| Fixture controls | Start quiescent, then use the existing operator configuration interface to set both active limits4 and max_unresolved4. Leave monetary caps at10000000000, all daily/owner limits unchanged, and each product's five-call plan unchanged. One recent unresolved operation reduces available execution to3 during the existing finite quarantine; its full monetary hold remains after quarantine. Do not silently set5 for extra headroom. Read every field back independently. |
| Verification | Validate four actual concurrent calls; a fifth waits/refuses according to the existing gate. Exercise inconsistent controls, out-of-range5, insufficient money, retained unknown fees, cancellation, lease expiry, process restart, old-worker fencing and duplicate dispatch. Cross-check full/partial/failed results, saves, attempts/successes and fees before shutdown. Then compare3/4 with product6, identical source/PDF/arrival/delay inputs; include remaining slow/failure and interactive-source gaps. |
| Recovery | Preserve the SC39 fixture and all evidence. Abort/rollback an uncommitted migration. After commit, stop new admission/claims and drain or fence existing work under current rules; preserve pending work, saved results and unknown fees. Restore lower active controls only through quiescent CAS when their unresolved/held bounds permit it. Retain the compatible successor schema instead of destructive downgrade. |

Implementation cost is one bounded schema/function successor plus admission and
management compatibility, not new infrastructure or a new scheduling architecture.
Exact new fingerprints are outputs of the isolated rehearsal, not guessed inputs.
Production adoption, real supplier calls, actual account/project limits and any
production budget/concurrency change remain separately unapproved. Existing
model3 lock reliability is the immediate prerequisite to the model4 comparison;
shared-source work remains in the approved capacity scope.

Search, identity preparation and collection share source turns; the actual unique
source_one_provider index permits one running turn per provider. This comparison
prepared identities before load: it did not measure interactive search contention.
Next measure search/prepare latency during research, source waiting/concurrency/
rate/capacity, slow/failing and near-simultaneous model returns, and large-image PDF
overlap. Preserve existing fair scheduling; isolate any new schema proposal.
Supplier limits, real-call validation and production changes remain separately
bounded and approved. Applicable browser, material CI, deployment and SC39 adoption
are still open; production settings and existing A/B operation remain unchanged.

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
| Submission | Existing protected product POST routes return202 plus stable request_id, state and status URL only after atomic durable acceptance. Same key/input replays the same job; different content is409. Durable capacity/rate refusal is429 with accepted:false; ingress overload separately says processed:false without asserting the absence of an earlier task. Budget/permission errors keep their distinct semantics. |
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

The final SC38-to-SC39 candidate adds 38 functions: 17 executable by the existing
authenticated runtime, two by the existing operator runtime, one by the existing
password-revalidation runtime, and 18 internal only. It changes 25 predecessor
function bodies with their signatures/ACLs retained. Three new private tables and
two INSERT privileges on existing daily-product tables for the no-login function
owner complete the persistent privilege delta; no new login, runtime table access
or PUBLIC execution is added. This replaces the earlier 18-entry estimate.

- Owner proof required: admit_product_job, preflight_product_job,
  replay_product_job, read_product_job, list_product_jobs, read_product_job_holds,
  cancel_product_job, reauthorize_product_job and the lease-check-only
  require_product_job_application_write gate.
- Background job-bound execution: claim_product_job, renew_product_job,
  reject_unstarted_product_job, start_product_job, resume_product_job,
  resume_verified_product_job, checkpoint_product_job and reconcile_product_jobs.
- Existing operator principal only: read_product_queue_control and
  configure_product_queue_control.
- Existing password-revalidation principal only: check_password_revalidation,
  a read-only fresh-observation check retaining the original claim fallback.

The static exact-signature inventory, derived from the installer and hook owners,
is retained as reliability-final-693aa537-81ff-4284-ac0a-8e1e6b10a124/adoption-manifest/schema-delta.json
beside the Goal evidence (SHA256 8df8e0fe791b34931dab146d715639396ca074345ec6628093e410c75c617252).
It agrees with the frozen SC39 scope and is not a new production or database
readback. Production grants remain unapproved; refresh the exact catalog/ACL
comparison in the approved preflight. SC40 is a separate optional range extension,
not necessary to adopt a model-three configuration.

The private journal terminal trigger replaces the proposed finish_product_job
entry: completion follows the validated journal transaction, with no additional
runtime endpoint authorized to declare success.

Function owners/search_path, no-PUBLIC-execute, current role memberships and
owner/fence predicates are part of the migration tests. No direct queue-table
grants to application principals or runtime DDL. Internal validation helpers
grant no external execution. Existing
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

Deliver compatible code with the queue disabled and PDF default 12s. The bounded
production checklist uses SC38/r6sv0069 → SC39/r6pq0070 and the exact manifest
above; SC40 and model 4 are excluded. Before writing, require complete actual CI,
that compatible commit Live, exact catalog/ACL/predecessor readback, valid existing
account/source authority and zero active work. The first window started at
12:37:24UTC. Fee admission closed and read back, but a60s outer tool wait reset
the credential session. No migration, service suspension or paid call occurred.
Original admission was restored at12:47:16; independent12:48:27 readback matches
all baseline controls, owner/daily digests, fees and zero active work; readiness204.
The failed receipt is retained. The explicitly renewed12:52:52–13:22:52UTC window
then stopped on OperationalError after134.348s in the migration action. The
original executor omitted SQLSTATE/phase, so the database cause is unknown.
Independent catalog readback proves SC38 remained intact; no SC39 commit occurred.
At13:03:40UTC, the separate recovery read matches every original control, owner/
daily digest, fee balance and zero active work. Original service759e0ebd is Live
again (resumption dep-dbcbetqfngtc739log40), readiness204. PDF16 was only an unsaved
draft and was discarded; the field remains absent. No model/source sample ran.

The independent credential broker passed15 fake cross-process checks and retained
access throughout recovery. A proposed renewed executor adds safe phase, statement
hash/timing and SQLSTATE records only;32 window guards and6 error/privacy checks
pass offline. SQL10s, lock3s and connection30s bounds remain unchanged. Later
read-only settings show idle-transaction5min/transaction-timeout0; its later empty
blocking-PID/selected-lock view cannot identify the original blocker.

The explicitly approved diagnostic window began13:14:12UTC. SC39/r6pq0070
committed with full catalog/ACL checks; independent13:22:31 readback confirmed
queue revision2, model/fee3 and preserved policy/owner limits. The original service
resumed Live at13:24:50 on759e0ebd (dep-dbcbphon74is7381d3u0), with PDF16 read
back in the replacement environment. This success does not explain the earlier
OperationalError. New test operations stopped when the failure was identified.

**Activation omission and failed live acceptance.** The checklist omitted
`GMI_BFF_PRODUCT_QUEUE_ENABLED=true`. The field remained absent/default false;
B therefore used the synchronous route and no durable job was created. Database
queue controls alone did not enable the product path. Request
8a5a6976-8f9c-4797-9936-45ee88ae0864 saved report-b8bb14d3d088, then ended503 at
13:43:15 after strategic synthesis. Subsequent bounded inspection of the existing
supplier log found the concrete rejection: summary IDs were f-exec/f-feedback/
f-competitors, but the eleven finding IDs omitted f-feedback. The original
summary-membership validator rejected the whole draft before independent review.
Only IDs, references and lengths were retained in strategy-output-shape.json;
no private response prose was copied. The14:04:55 independent database read
confirms synthesis settled, review not dispatched/released, strategic execution
released and no stored strategic artifact. This does not establish that every
remaining finding would pass all semantic checks. Three model stages settled
forUSD0.011830025; review/language were cancelled. Validated owner/day readback proves one paid
attempt, zero complete successes and no new held/active risk. Existing unknown
USD0.265572 remains unchanged. Browser TLS/status-read failures also occurred;
no causal link to the model result is established and no generation was retried.

The independent reader's original missing owner context and wrong strict Python
JSON entry point failed; their receipts remain. Corrected transaction-local owner
context and model_validate_json match the actual storage adapter. A later read
connection failed with SQLSTATE null/disconnect; the separate successful safety
read validated stored attempts/usage, saved report and fee deltas without writes.
Five PDF exports were requested (three serial/two while the UI still showed the
research running); complete temporal overlap was not established. New English/
Traditional files were verified, but Simplified filesystem and complete overlap/
timing gates were not. Sampled children retained AS192MiB/CPU15s. The observer
initially missed worker-thread children and later lost its final summary on Shell
reconnection; no complete resource/hosted PDF pass is claimed.

Recovery kept SC39 and all saved/fee records. Independent13:50:16 readback confirms
queue revision3 accepting/claiming false, model/fee2, zero active jobs/executions,
original revision12/all_admitted and daily controls, spent527351335 and
held265572000 USD-nano. PDF16 was removed, restoring its absent/12 state; recovery
deployment dep-dbcc59lg1s2s739nu6s0 is Live at13:49:56 on the same code. New instance
ddl8k independently reports PDF12 and absent queue flag; readiness204. Receipts
remain in gml-capacity-renewed-20261021 in the task temporary area. A corrected
activation plan must include both application flags, bootstrap/route readback and
failure diagnosis before requesting a new bounded window. This window is closed;
SC39 installation does not complete capacity adoption or authorize another paid run.

**Bounded local repair, October21.** A missing summary target now produces a
finite, hashed `summary_reference_invalid` exclusion; existing valid findings
still undergo their independent review and save as partial. No substitute finding
is invented, and summary omissions do not inflate rejected-finding counts.
Duplicate identities, unbound evidence/subjects, permissions, numeric bindings,
owner/execution and cost protections remain hard stops. Safe diagnostics add only
allowlisted component names/line numbers, never model text or exception messages.
No stored report is rewritten or paid request retried. The extended saved-v3
exclusion vocabulary sets a compatibility floor: after a new exclusion is saved,
rollback must retain this reader support; do not revert to759e0ebd and strand it.

Local verification:318 focused backend cases,13-file Ruff/format and typing,
30 frontend cases and TypeScript passed. The initially incorrect test assumption
that the generator itself releases an unused review reservation was corrected:
the operation owner owns that cleanup. Nine synthetic PDF cases passed; all three
new partial-notice pages were visually read. The existing reader component passed
three-language320/390/640 reflow, keyboard evidence/return focus and no console
errors. Real Chrome200% was not independently verified for this copy-only change;
no global layout/typography or real-zoom trigger changed. Test PDFs and UI receipts
remain in gml-capacity-repair-20261021-pytest01 and gml-summary-repair-ui-20261021.
Complete material CI, automatic deployment and hosted acceptance remain pending.

**Historical configuration-only plan (adopted in the checkpoint below).** SC39 is already installed;
reuse its exact catalog/ACL proof after fresh readback. No migration, new permission,
SC40, new account grant or old-window replay is proposed. The previous live bounds
below are retained as the proposed ceiling, requiring a new explicit window.

| Configuration | Exact proposed adoption / restoration |
| --- | --- |
| Application path | Set `GMI_BFF_PRODUCT_QUEUE_ENABLED=true` on the existing service; it is currently absent/default false. Read back only this field and the PDF field, then verify the replacement process and bootstrap receipt before any paid sample. Restore the exact original absent state after safely closing/draining durable work. |
| Queue | Fresh CAS from recovered revision3/off to revision4: accepting/claiming true, maximum_nonterminal20, maximum_progress6, accepted_per_minute20, accepted_per_owner_minute3, wait_seconds1800, lease_seconds30, recovery_batch10. A changed predecessor requires a revised exact plan. |
| Model/fees | Quiescent CAS changes both active limits2→3. Keep max_unresolved3, max_held_units2000000000, global monetary limit null, frozen policies and all owner/daily limits. Restore active2 through the same function only after drain and exact held/unresolved checks; never clear an unknown hold. |
| Existing formal policy | Keep revision12/all_admitted, null expiry and its hash. Briefly close fee admission during configuration, restore its exact prior enabled state after independent control/application checks. No new account or source permission. |
| PDF | Explicit16s in the same process replacement, preserving all other limits. Restore the exact original absent/12 field state if required. |

Application preflight uses `capacity_activation_check.verify_application_activation`:
exact deployed/runtime SHA, ready204, effective PDF16, both explicit flags, fresh
startup and product_queue_started receipts sharing boot/ordered sequence, and a
protected research_job_list response. Startup proves submission wiring and worker
start, not claim/cost correctness. Task listing alone works with the queue off and
cannot prove activation. Its22 local cases cover missing/false/stale evidence and
the actual enabled/disabled/failing resource bootstrap. The next operator executor
must consume independently collected observations, with a current window timestamp;
synthetic fixtures are never production evidence. Database/control/account readback
and normal202/task/result/fee acceptance remain separate mandatory gates.

The proposed new maximum30-minute configuration and maximum3-hour verification
windows retain the previous ceiling: ordinary B selects Celeste and generates Simplified Chinese
once; at most five gpt-6-luna/default model creates, USD1.203188 risk,51 content
source requests and19 artwork requests. Reuse the frozen five-stage per-request
input/output ceilings and zero creation retries. Retain up to six existing-report
exports and twelve saved reads below. Verify202/task finding, refresh, terminal
full/partial semantics, save/reopen, images/Evidence/PDF, owner isolation and exact
attempt/success/actual/held counters. No extra generation to force three live calls
or catch missed overlap. Missing samples/overlap and hosted three-call throughput
remain unverified. Any failure or unknown write outcome stops; no window reopens
automatically. After commit keep the compatible schema, stop acceptance/claims,
drain or fence tasks and preserve every result/fee before restoring lower controls.

### October21 capacity adoption and reader-outcome checkpoint

Observed on production47665c1be3d20452772133f9cc406b0d3b14f7cc after complete CI861.
The approved configuration window began15:33:55UTC; the three-hour acceptance
window ends18:39:54UTC and is not permission for further unrequested calls.
SC39/r6pq0070 remains installed; SC40 was not applied. Independent16:29:37UTC
catalog/control readback confirms queue revision4 accepting/claiming,20 maximum
nonterminal tasks,6 progressing products,20 accepted/minute,3 per owner/minute,
one nonterminal task per owner and1800s waiting. Model/fee active limits are3;
max_unresolved3 and shared held-risk USD2 are unchanged. Both application flags,
PDF16s, the replacement process and queue-worker startup were independently
verified. Later automatic deployment dep-dbcdtq0473hc73acg410 was Live on the
same commit. PDF concurrency1, AS192MiB, CPU15s and whole-engine24s remain.

Two real durable requests for B were accepted and reached readable saved results:
23914f82-61ec-476d-9b9a-0ad4b8ee70e4 saved report-c55a8a1c9e0e;
the user's separately authorized single retry0a5cc49c-7290-42c6-856a-b88745455425
saved report-5e3728713383. Each has one claim and five settled model calls, cleared
execution input and released save reservation. Actual charges were respectively
USD0.019319625 and USD0.016296330. Neither is full success: first8 retained
findings/1 excluded and19/20 translations; retry4 retained/3 excluded and29/29
translations. At16:29:06UTC independent typed accounting checks confirmed both
partial states, active saved reports, no new held/active cost and zero full-success
credit. The day's3 product attempts also include the preserved earlier synchronous
failure. Historical unknown USD0.265572 is unchanged, not settled or cleared.

**Passed within scope:** durable acceptance/status/terminal finding, saved reads,
originals/images/Evidence, bounded per-request dispatch, protected counters/fees
and quiescent cleanup. Existing account-isolation and offline recovery evidence
is reused, not claimed as a fresh paid run for every account. Five existing-report
PDF export events have independently read-back files across English48 pages,
Simplified52 pages and Traditional49 pages; image/link inventories and rendered
pages were checked. A final new-report export was requested, but its new file was
not found in the known download folder at this checkpoint; no duplicate export
is authorized to replace missing evidence. The resource observer measured at most
one PDF child, AS192MiB/CPU15s and child RSS below134MB, but child lifetime is not
the guarded renderer clock.

**Still open:** a complete (rather than saved-with-exclusions) real result on the
new durable path, the final new-report PDF file, genuine hosted research/PDF
overlap, and hosted multi-user/model3 throughput. Saved reads overlapped research;
measured PDF exports followed it. Neither serial export nor20 offline completions
is proof of those missing gates. Product6/model3 is an evidence-backed choice,
not an established optimal upper bound. No further capacity tuning or live retry
is scheduled in this checkpoint.

**Current recovery state:** no rollback was needed in this successful configuration
window. At16:29:37UTC nonterminal tasks and model/source/collection/recovery/owner
execution counts were zero; admission and continuing A/B revision12/all_admitted
remained enabled. Adopted controls remain in effect under the existing approval;
closing the acceptance window does not expire formal operation. If later safety
requires restoration, close acceptance/claiming, safely drain/fence, preserve
results and unresolved fees, then restore the frozen predecessor controls through
the approved interfaces. Do not silently reopen a closed window. This is a safe
checkpoint with explicitly incomplete hosted acceptance, not full capacity closure.

**Bounded content/presentation repair.** Narrow inspection of the two saved B
outcomes and their exact draft logs found supporting IDs repeated as contrary
IDs. The semantic draft supports field had dropped its inherited role description;
it now retains that description, and the synthesis prompt distinguishes negative
sentiment supporting a mixed-feedback claim from evidence contradicting that claim.
The overlap validator still excludes the offending finding; valid independent
findings, costs and incomplete-success protection remain. This reduces ambiguity
in the contract; improved live model compliance has NOT been verified by another
call. The single missing first-sample translation retained its original text.

Web and PDFv30 now describe saved/readable content and actual omitted-unit counts,
with reasons behind a disclosure/appendix link. Saved translations supply chapter
mapping and permission/older-version/missing-checked-translation distinctions.
Older analysis projections expose an exclusion count, but not each chapter or
exact reason; the UI explicitly says those details are not recorded. It does not
invent the B-specific citation conflict or translation diagnosis for other reports.
A read-only same-owner execution receipt separates settled-output notes from
unfinished processing; failed status reads remain unknown, never stopped. A final
review also found that late fee reconciliation can leave every stage settled
without proving output receipt. Durable and legacy status now retain an unknown
outcome for that case; late settlement cannot relabel it as content-only omissions.
The original fee record and partial-success protection are unchanged. Targeted
backend67/frontend34 cases, three-file typing and frontend typecheck passed; these
supplement the earlier results below and do not change the PDF layout.
Internal partial state, validators, full-success counting and fee rules are unchanged.

Focused frontend184 tests and backend101 tests passed, including valid/partial/
failed accounting, owner-only reads, source-role overlap, translation preservation
and nine actual three-language PDFs. Twelve-file focused typing passed after fixing
a local renderer variable-name collision; the earlier failed typing result remains.
An initial backend run lost its observable final exit and is NOT counted as passed;
the corrected scoped run completed with exit0. A subsequent PDF/version selection
completed74 cases with zero failures/errors in its saved JUnit result; the outer
output was truncated, so that XML and the finished process are its retained proof.
Final v30 overview/appendix pages were rendered and visually reviewed in all three
languages. On October21 the same offline reading-notes Chrome tab passed the
user-confirmed100% and200% checks (CSS viewport1536 to768; DPR1.25 to2.5),
EN/CN/TW, light/dark, keyboard disclosure/focus and320/390/640px reflow. Content
omissions, interrupted execution and unavailable status retain distinct messages;
counts1/3 and an unspecified exclusion count were checked. No horizontal overflow,
console warning/error or external request was observed in this bounded pass.
Native PNG signatures/IHDR/chunks/hashes and DOM measurements are retained. An
initial ARIA selector mismatch and one HMR connection timeout were resolved by
reading the actual DOM; neither was counted as a product failure or a pass.
The fixture imports existing report styles and uses synthetic saved projections;
it does not prove live model behavior or every production route. Material ac58ab27
was FF-pushed; CI863 failed only the prompt-asset integrity test (15,685 passed,
two existing skips). The approved strategy prompt changed, but its frozen test
hash was omitted from focused selection. The reviewed-byte hash is corrected;
the integrity case plus 36 strategy-provider cases and changed-file Ruff/format
pass. No validator, runtime, browser or PDF byte changes accompany this correction.
CLI/frontend/extension gates were skipped in failed CI863, not passed there.
Corrected full CI865 (run39656065431, job119417011437) passed on0b17d6d5:
15,686 backend tests with two existing skips, both complete typing targets,
canonical offline CLI, 1,730 frontend tests/build and162 extension tests/build.
Redundant backend-only CI864 was cancelled, not passed. The original failure stays
retained. The separately approved single Deploy latest commit reached Live on the
original service at19:34:09UTC, deployment dep-dbch6l3rjlhs73bfln5g, exact0b17d6d5.
An independent reload confirmed Live; readiness returned204/no-store, and settings
still showed After CI Checks Pass and /health/ready. No configuration or database
change accompanied that deployment. The acceptance window closed at18:39:54UTC;
formal controls persist, and no extra paid call or automatic reopening follows.
Evidence remains in task-local gml-capacity-renewed-20261021; no raw provider output
or private report content was committed.

**A incident follow-through, October21 (bounded diagnosis).** Both incidents ran
34f6423db04b02a3c097165b60566ffa20bef13c; the successor deployment started only
at12:33UTC. They must not be attributed to the later durable-queue runtime.

- For report-bcf64c31f284 at06:42UTC, the exact supplier draft contained six
  findings. The sixth recommendation put one evidence ID in both supporting and
  counter-evidence roles. The actual review contained only the first five;
  the saved report independently exposed one excluded finding. This confirms
  the invalid draft structure and preserved valid analysis, while the exact
  persisted exclusion-reason entry was unavailable in this readback. The deployed
  role-description repair addresses the ambiguous model instructions; the validator
  continues to reject conflicts. Existing offline regressions preserve valid
  findings and partial accounting. No new live model-compliance pass is claimed.
- The actual Chinese supplier response contains22 translation units; the saved
  root has25 stored units and no untranslated entries. Those are different
  representations, not evidence of three missing translations. The list's
  `<no output>` label does not establish an empty response. Reopening the exact
  saved Chinese revision on0b17 shows a readable saved report and one excluded
  analysis. Because this historical saved record exposes neither its chapter nor
  per-item reason, the disclosure explicitly says so instead of inventing them.
  No whole-report failure was observed on either inspected reading version;
  the original generation-screen state remains unverified.
- For request74495666-cb07-449f-bf54-638f3c62bb40, nine retained server events show
  start07:53:39.753590, disconnect at6162ms and HTTP400 send-complete at6643ms.
  application_cancelled=false; browser delivery remains unknown. This proves a
  server-observed disconnect, not its initiating cause. Local Clash/Mihomo proxy
  or egress instability is a candidate alongside browser-initiated abort and
  service-side termination. The server flag does not rule out a browser abort;
  HTTP400 sent after the disconnect does not prove the server initiated it.
  Attribution needs contemporaneous target-connection/proxy or browser network
  evidence correlated with this request. Neither today's proxy state nor a later
  successful retry establishes the historical cause. No proxy configuration is
  changed. Earlier independent no-model/no-save and released-hold evidence is
  retained, not remeasured by these logs. The07:52:44 Steam age handoff remains a
  normal separate interaction.
- The session boundary, session manager, joint workspace and supplement component
  have unchanged bytes between that runtime and0b17. Ordinary foreground return
  makes a soft session check without changing execution ownership; hard session
  loss still cancels and clears private state. Four synthetic integrated cases
  now pass for result-before-check, check-before-result, denied session and lost
  connection after supplement submission and visibility switching. They also
  check one POST under double submission, request-ID recovery, accurate unknown
  state and no automatic redispatch. Frontend typing passes. The initial run's
  3pass/1fail was a new test's incorrect wording expectation and incomplete mock
  envelopes; corrected mocks/assertion pass4/4 without changing product guards.
  Both receipts remain. These tests simulate visibility events, not a native
  Alt+Tab or the historical network. No runtime cancellation defect is established,
  so no security/lifecycle change is made on that unproven premise.
- Existing current-runtime recovery tests are reused: durable job states distinguish
  accepted/queued from started processing; exact refusal evidence means not accepted.
  A lost response retains its request reference, recovers by GET and never repeats
  the POST. Unavailable/404 reads cannot establish no execution, cancellation,
  zero fees or success. Account-scoped discovery finds accepted work after reload,
  even without a browser journal. Three-language UI tests distinguish current
  server state from last-confirmed state and tell users not to resubmit merely to
  find a task. These checks cover product behavior under simulated connection loss,
  not Clash/Mihomo itself or the historical browser's received screen.

Current failure evidence, unknown costs and saved results remain intact. These
checks made no new model/source call, report, translation or acceptance window.
Full CI866 on e339748d65d29fe65dfa5cd02ae1443f9262bcff passed: 15,686 backend
cases with two existing skips, both full typing targets, offline CLI with zero
provider calls, 1,734 frontend cases (including the four new continuity cases),
162 extension cases and all required builds/loader checks. The reused recovery
suites also passed in this run. Normal Auto-Deploy dep-dbchma9srm7s73d19m6g reached
Live at that exact commit; independent readiness at20:07:24UTC returned204 with
no-store. No manual deployment, runtime-byte change or production-control change
was needed for this test/documentation batch. Unchanged reader/PDF acceptance is
reused; no new visual, native Alt+Tab or real-network reproduction is claimed. First
historical-risk disposition, C/D and remaining Goal work stay open.

**Supplier read-only check, October21.** The existing OpenAI project shows Standard
as its default tier, and gpt-6-luna inherits2,000,000TPM/5,000RPM (50,000IPM) from
the organization; its rate editor shows the same values and was cancelled unchanged.
The organization lists20,000,000TPD under the separate Batch queue column. The
project has no spend limit; the organization USD100 display says not enforced.
Neither is substituted for application fee protection. SDK2.54.0 creation/retrieval
uses max_retries0; the application does not repeat a failed creation. These limits
are [rate bounds](https://developers.openai.com/api/docs/guides/rate-limits#how-do-these-rate-limits-work),
not simultaneous-call or latency guarantees. Three maximum922000-input requests
can exceed the2M token-minute limit; the conservative input cap must not be mistaken
for expected usage, and no worst-case three-call supplier pass is claimed. This
read grants no provider setting, spending or retry change.

**PDF recommendation: explicitly adopt 16 seconds, not merely ship an option.**
This configuration-only portion needs no database or permission change.

| Approval / execution step | Exact scope |
| --- | --- |
| Target and delta | Existing Render service `srv-daj0dkm7bikc73aac6g0`: set only `GMI_BFF_PDF_RENDER_SECONDS=16`. Read and preserve whether the field was absent or exactly `12`; any other current value requires a revised difference. No full configuration or Blueprint sync. |
| Fixed protections | One render; Linux RLIMIT_AS 201326592 bytes; CPU 15s; total preparation/render allocation 24s. Effective rendering is min(16s, remaining overall allocation). One instance/worker, pools, fees, sessions, no-store, checksPass and source limits remain unchanged by this PDF field. |
| Apply / independently read back | Within the proposed 30-minute combined configuration window, confirm compatible deployed SHA and no active PDF child, save the single field and let the ordinary service lifecycle replace the process. Independently GET that field, read the replacement instance/commit and readiness, then verify the configured engine receives 16s and the child retains AS/CPU limits. Read only this allowlisted field/constants; never dump the environment. An API setting alone is not evidence that the old process changed. |
| Normal exports | Within the proposed 3-hour combined verification window, reuse existing lawful large English, Simplified and Traditional saved reports/images: at most one serial export per language. Inspect actual downloaded bytes, page count, text/images and links. Record input/version hashes, guarded render, preparation/whole-engine and HTTP times separately. Missing existing samples are gaps, not authorization to generate or translate them. |
| Overlap | Repeat those three exports serially while the already budgeted queue-adoption normal research runs, with up to twelve owner-protected saved-report reads. Confirm actual temporal overlap with source/model work, usable reads, one renderer, bounded CPU/memory and no leftover child, lease or fee corruption. These exports/reads invoke no model or new source collection. Research must be covered by the same exact new call/fee approval; no old closed window is reopened and no extra report is generated solely to catch overlap. Missed overlap remains unverified. |
| Stop / recover | On invalid/unknown readback, crash/OOM, export failure or material read degradation, stop new test operations and preserve evidence. Cancel/drain the active child through existing lifecycle. Restore the precise original field state (remove if absent, otherwise `12`), replace the process and independently read back readiness, field and limits. Do not change saved reports, queue tasks, actual/unknown fees or other resource settings. The independent queue recovery below still governs any live jobs. |

Six exports and twelve reads are bounded hosted checks, not a latency distribution
or public-load acceptance. Success requires the setting, new process and actual
normal/overlap results; offline 16s support alone does not complete adoption.
The combined approval request must state its real research/model/source ceiling
separately rather than treating PDF-only work as permission for paid calls.

For the next configuration-only window, quiesce work and independently read
the installed SC39 catalog/ACL/control; do not repeat migration. Atomic control
failure rolls back. After activation, stop new admission/claims, retain jobs/results/
fees, drain or fence work and keep the compatible schema; never downgrade away
accepted jobs or replay unknown calls. Binary rollback cannot bypass queue ownership
through the old synchronous entry or lose the new saved-exclusion reader support.
The closed migration outcome above is separate from this unexecuted proposal.

### Preparation evidence and remaining gates

The earlier preparation batch changed only the compute reconstruction reference
and two queue-error messages plus translation-in-progress copy. Messages no longer claim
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
