# Phase 6G — R1/R4: Durable Research Scheduling and Execution Accounting

Status: SC15 evidence, SC16 risk isolation and SC17 fair queue/restart passed
local acceptance on October6, including protected three-user capacity. Separately
authorized production adoption completed October6: SC17, two active executions,
finite unknown-risk/money bounds, resumed service and protected read/PDF checks.
Real provider load, ongoing capacity and wider recovery acceptance remain open.
The handoff owns actual material CI and Git delivery status.
This is the primary record for the user's prioritized cost/concurrency follow-up.
At this record's starting checkpoint, A–D and B were paused for recovery.
The current Goal has resumed; [SC21 fairness](queue-fairness-capacity.md) and the
current handoff own the later scope. Starting authority here was main4c2aecf,
after the inherited Sekiro repair and successful automatic deployment.

## Scope and invariant

Separate local execution, remote execution evidence and financial reconciliation.
A verified terminal response may end execution occupancy while its complete cost
reservation remains held. A timeout, disconnected browser, process exit or elapsed
lease alone is not remote termination, cost evidence or permission for another POST.
Unknown remote work remains bounded exposure. Preserve owner/session/source grants,
one-use stage permits, exact original reports, idempotent settlement and recovery.

Implement and verify one coherent layer at a time. The first layer records bounded
request/response identity and remote terminal evidence in the protected database,
then releases only proved-finished execution independently of unsettled costs.
Durable fair queueing, per-owner admission and restart handling follow; none are
accepted merely because this evidence layer is implemented.

The implementation evaluated two active executions before three, one active/one
waiting per owner, bounded waiting and independent PDF capacity using synthetic
workloads. At that implementation checkpoint these were candidates and production
maximum was one. The separately authorized adoption below supersedes that setting
with two; three-active execution is not adopted or accepted. Repository changes
alone grant no production migration/configuration, credentials, external services,
provider requests, model retry, purchases or monitoring. The dated adoption
window grants no authority to repeat a production action or reuse its credentials.

## Verification ownership

Local: exact prepared-worktree interpreter, affected Ruff/typing/unit tests,
isolated PostgreSQL migration/catalog/permission/counter/concurrency cases,
protected runtime and any changed browser workflow.
Actual material CI: complete applicable backend, dual typing and offline CLI,
plus frontend gates only if their scope is changed.
Synthetic work must exercise real protected owners with fake providers, including
unknown A with independent B, deduplication, cancellation, restart, revoked grants,
late terminal evidence and settlement replay. The first evidence-only catalog projection passed migration/rollback and preserved
all existing rows. Its 2 new tables,16 columns,33 constraints,3 indexes,4 policies
and3 functions were inspected. The subsequent SC15 application/password/operator
profile checks passed, but execution registration failed: the first implementation
incorrectly expected root session proof on research_cost_operations. The actual
owner is password_cost_bindings. This failed run is retained as execution-cases-01;
the fix joins that exact owner and requires a new catalog projection and rerun.
The corrected root binding passed the next catalog projection and SC15 profile
checks. execution-cases-02 then failed at terminal release. A rollback-only probe
in that exact synthetic database identified SQLSTATE42702: the local stage variable
was ambiguous with the evidence table's stage column. Rename the local variable;
this is a code fix, not an assertion relaxation. execution-cases-03 passed root
release, concurrent late settlement, unknown/queued retention and translation,
but failed the strategy fixture: it sent original inputs on dispatch, contrary to
the existing reserve-only contract. Restrict fixture inputs to reserve; no runtime
assertion or admission rule was relaxed. execution-cases-04 then passed. The added
real-service check in execution-cases-05 also passed: ordinary translation and
strategy services register/observe terminal responses, close uncertain local work,
release slots, retain full cost holds and reject a second POST. Reads preserve the
original and do not create a translation. All five runs used disposable synthetic
PostgreSQL only, with zero real provider calls and zero production SQL.

The prior accepted catalog SHA256 was
7699b72ec132e134e3525551c11831f772fa75c200e1ae8589821160475d856e.
Final review found an additional late-command boundary: old strategy fail could
clear an execution release flag, and ordinary settlement remained callable after
release. The SC15 successor now makes repeated fail read-only and rejects other
writes to an evidence-released strategy, preserving operator reconciliation.
execution-catalog-04 and execution-cases-06 passed that successor and its counter
regression, including late fail/settle while a different owner holds the slot.
The evidence repository also bounds SQL statements to5 seconds and lock waits to
1 second; the real contention case fails closed without altering counters.
Final SC15 catalog SHA256:
6ab5f958e8ef96db86659a2d3b4ca019994be307d2156460c5bb62c2b1d11369.
The new restricted migration and transaction rollback preserve all predecessor
rows and add no account/source/allowance authority. Permission tests reject
cross-owner completion, internal proof reads by six restricted principals and
expanded PUBLIC table access. Simultaneous terminal completion releases once;
late settlement while another owner holds the only slot preserves that slot.
Request-digest, response-ID and terminal-status conflicts reject settlement.

Reproduction: from the prepared backend, run its exact .venv interpreter with
`-X utf8 -m tools.verification.model_execution_pg --container <fresh task-owned
PostgreSQL18.6 container> --output <new external task directory>`. The verifier
owns synthetic credentials, provider isolation and its 240-second child deadline.
The final accepted output is execution-cases-06/execution-results.json; earlier
failed runs and intermediate passed projections remain distinct. Synthetic task containers were stopped, not deleted.

Focused structural/runtime checks initially failed 3 assertions that still expected
the SC14 table inventory bound54. The reviewed two-table addition requires bound56;
the exact assertion was updated, retaining the bounded-query checks. Initial Ruff
feedback found line wrapping/import formatting issues; exact edits resolved the
first29-file check. A newly added PostgreSQL case file's formatting feedback was
also corrected, including the added service verifier's final message wrapping.
Focused mypy passed39 source/test files. The affected 142-case rerun passed,
resolving the three inventory-bound failures; the earlier 53 transport cases also
passed. Ruff/format cover43 changed Python files. Complete backend, Linux/win32
typing and canonical CLI are NOT RERUN locally—actual material CI owns them.
Frontend, extension, native download, real200% and three-language PDF acceptance
are not rerun for this backend-only evidence layer: their bytes/workflows are
unchanged. This is not new browser/PDF acceptance or hosted provider acceptance.

## SC16 unknown-risk isolation — October6

Starting authority is pushed main91863426. Migration r4ri0046 preserves all
predecessor data, adds three forced-RLS risk tables and four functions, and admits
only catalog ac8a1f1821cba54647e54ea91b5c5a6aa127152567fff605f6e1474ea9b1eab9.
A locally closed unknown request transfers into durable risk occupancy. Its money
stays reserved; timeout never proves remote termination or zero usage. One
unresolved operation blocks that owner, while independent owners can execute
within approved active, unresolved-exposure and held-money bounds. Only bound
terminal evidence or reviewed cost recovery resolves isolation. Late/replayed
settlement cannot decrement another owner's slot. Root, translation and strategy
share this policy. Operator adoption requires closed quiescent admission, a prior
digest and finite caps; migration seeds no authority or capacity expansion.

Restricted migration rollback and application/password/operator profiles passed.
risk-cases-01 verified unknown A/independent B, shared exposure/money limits,
per-owner denial, simultaneous two-owner reservations, cross-owner rejection,
late completion/settlement replay, translation/strategy isolation, unchanged
originals, internal ACLs and trigger/permission drift rejection. This is real
synthetic PostgreSQL service evidence, not fair-queue or hosted load acceptance.
Reproduce with prepared Python: tools.verification.model_risk_pg, fresh task
PostgreSQL18.6 container and external --output. Projection:3 tables,18 columns,
35 constraints,4 indexes,6 policies,4 functions and3 admission triggers.
Production SQL and real provider calls:0.

Preserved failures: risk-catalog-01 lacked temporary creator EXECUTE for triggers
(SQLSTATE42501); migration-only grant then revoke fixed it. The first trigger
projection included predecessor triggers; restrict to the three cost parents,
retain overflow detection and reproject before admission. Corrected catalog and
risk-cases passed. First pytest command used root paths from backend cwd and
failed collection. Corrected selection ran181 cases with two stale migration
counts failing; both owning suites then passed15 after reviewed45→46 update.
Seven strict error-adapter cases passed. Focused mypy found a reused operator
projection variable; distinct naming fixed both errors and37 files passed. A standalone adapter-test typing command omitted
its source owner and reported import-untyped; explicitly including source and test
passed both files. No typing suppression was added.
Exact-edit guard rejections, a postcondition also matching an existing correct
test substring, and Ruff wrapping feedback were inspected and fixed exactly.
A guessed distribution name failed the first environment probe; actual editable
distribution/site isolation passed without environment repair.

Frontend typecheck and4 focused files/63 tests passed: both errors in all three
languages, diagnostics, focus and saved-version retention. Actual React synthetic
browser acceptance at127.0.0.1:19841 exercised search, selection and keyboard
generation. Both errors rendered English/simplified/traditional at320/390/640 CSS
px (18 combinations), no horizontal overflow, console errors or implicit retry.
Focus stayed on generation and Tab advanced to the Steam disclosure. One guessed
traditional locator failed; observed 產生報告 passed. This fixture is UI acceptance,
not a production account/database request. Real200% was not independently checked;
this status-only UI changes no mandatory zoom-sensitive surface. PDF/extension
bytes are unchanged; new PDF/download acceptance is NOT RERUN. Complete backend,
dual typing, guarded CLI and frontend suites/builds remain actual-CI-owned.

Next: durable fair waiting, process-exit fencing/recovery and protected multiuser
capacity acceptance. SC16 alone does not remove process-local generation max1.
Production remains SC14; no migration/configuration or provider authority is
inherited.

## SC17 fair queue and restart fencing — October6

Starting authority: actual pushed main78a36bf. Migration r4fq0047 requires SC16
and quiescent disabled admission; it seeds no capacity or account authority.
Final exact catalog80997be5fc3dfe7dbaa8120c6d157e847bb81ec1e6d817ae333d2f6f984c176d:
2 forced-RLS tables,16 columns,31 constraints,5 indexes,4 policies,3 functions
and the six current cost-parent triggers. Restricted migration/rollback and
application/password/operator consumers passed, preserving predecessor rows.

Authenticated queue commands own short transactions,5-second statement and
1-second lock limits. At most12 waiters, one waiting and one active per owner,
eligible FIFO,60-second wait,15-second reservation claim and300-second local
execution lease are enforced in PostgreSQL. The waiting adapter releases its
connection between2-second checks. The scheduled HTTP guard supports15 requests,
but the root trial/joint factories still selected its default1 at this checkpoint.
The October6 [root/search correction](research-concurrency-acceptance.md) fixes
that wiring and separately verifies three actual roots. The durable active
setting remains1–3 and is not raised by startup. No idle
heartbeat, health-triggered sweep, provider retry or monitor was added.

An authorized queue mutation performs bounded expiry recovery. Waiting expiry
costs nothing. A dead worker's undispatched stages are released; dispatched or
uncertain stages transfer into risk isolation with their full financial hold.
The old worker is fenced from dispatch/accounting; a bound late terminal
observation may resolve risk but cannot release someone else's active slot.
Only reviewed operator reconciliation may settle fenced work. An exhausted risk
or monetary cap intentionally stops new work; saved reports and PDFs stay usable.
This prevents an unlimited lease from blocking normal slots, not all possible
service outages or unbounded spending. Financial reconciliation still matters.

queue-cases-03 and queue-capacity-05 passed real restricted PostgreSQL with three
synthetic owners: FIFO, duplicate/cross-owner rejection, two active/third waiting,
no wait-time reservation, expiry, pre/post-dispatch restart, translation/strategy
fences, late completion/replay, exact ACL/drift rejection and unchanged originals.
The latter also exercised the actual protected ASGI/session/CSRF/runtime/SQL path:
three translations completed and reopened, peak model overlap2, queued owner read
returned200/no-store, independent anonymous read401, PDF returned valid bytes
during saturation, then active and waiting counters returned0. No external IO.

One local measurement, with Python allocation tracing enabled: saved read289.88ms,
saturated PDF3057.22ms/299579 bytes, scenario22.94s wall/17.81s CPU and16835813 traced
peak bytes. Includes startup/session/queue/read/PDF/completion; excludes hosted
network, real model latency, native allocations and OS RSS. Not a benchmark,
production throughput promise or three-active acceptance. PDF SHA256:
8a888d6eca48146804e750a66dfe90cc0a1a82e0ee0944c1b0fc7a18c3fbccc3.
Reproduce with prepared Python: tools.verification.model_queue_pg, a fresh
task PostgreSQL18.6 container and new external --output. Its child is isolated
and bounded240s. Existing containers/data and failed outputs are retained.

React distinguishes queue full, duplicate waiting, wait expiry, owner unknown
and shared risk capacity, with diagnostic references and no automatic retry.
Pending copy explains a possible one-minute capacity wait. The three queue
errors passed English/simplified/traditional at320/390/640 CSS px (27 states),
keyboard activation, retained focus and no overflow/implicit provider execution.
The synthetic browser request log is separate from protected-PG capacity proof.
queue-ui.jpg SHA256de0f8789bf7c057698e212795e0ec52011139be292bd8b7783d012e0f882f9a4.
Older development HMR errors at15:48Z remain in the tab log; the fresh navigation
acceptance did not reproduce them. A guessed Game title locator and a query not
matching the fixed synthetic title failed; observed Game name/Synthetic Lantern
passed. Real200% is not independently verified; this status-copy slice changes no
conditional mandatory zoom surface. Native download and new three-language PDF
layout acceptance are NOT RERUN; the load case verifies existing PDF availability.

Preserved failures: the first projection bound truncated31 constraints to30;
the overflow bound was corrected before exact catalog admission. The first
three-owner gateway rejected the new synthetic subject; its finite owner set
was extended. Queue SQL then exposed ambiguous state; qualifying q.state fixed
it and required a new fingerprint. Protected capacity01 used the custom login
domain as management issuer; the existing canonical synthetic tenant fixed it.
Capacity02 masked a test exception in lifecycle cleanup; diagnostic_lifespan
preserved the capacity03 failure. Its anonymous probe inherited client cookies;
capacity04's empty-cookie probe returned400. A separate cookieless client with
valid request metadata proved401 in capacity05, without changing app guards.
No failed assertion was weakened or reclassified as a pass.

Focused Python queue/error20 cases passed; five migration/bounded-inventory
failures in the broader selection were fixed and all68 owning cases passed.
The first broader command used the wrong Alembic cwd; the corrected run retained
its five concrete inventory failures. Source typing caught a str/Literal mismatch;
finite exception instances resolved it. Final48-file Ruff/format and41-file
mypy passed. Frontend3 files/54 cases and typecheck passed after pending-copy
changes. Complete backend, dual typing, guarded CLI, frontend/extension/build
acceptance remains actual-material-CI-owned. Initial static selection incorrectly
stripped the backend prefix from already-relative untracked paths; corrected
path handling passed. Exact-edit guard rejections made no writes.

At the SC17 code-delivery checkpoint, production remained SC14/max1. The following
separate adoption supersedes that production-status statement only. B and A–D
remain paused; no model/source pilot, monitoring or wider-phase closure follows.

## October6 controlled production adoption

The user approved the prepared SC14→SC15→SC16→SC17 sequence and finite limits in
one30-minute window,16:32:32–17:02:32Z. Fresh native fetch/FETCH_HEAD/local
main/origin/main/direct remote and GitHub connector agreed450604c48bfbc11716ce85c3ae65aae208249b61.
Render's existing service srv-daj0dkm7bikc73aac6g0 was Live on that exact commit,
deploy dep-db2huenavr4c73apar2g. Deployed source and dependency bytes were unchanged;
only the reviewed schema/control adoption occurred. Materialaaa7994
CI37492242189 remains the runtime gate.

The exact adapter was rehearsed in isolated PostgreSQL under restricted roles,
including migration rollback, predecessor hashes and final operator readback.
Probe05 passed. Earlier probes retain four failures: missing local tools import,
missing translation policy suffix, an incorrect strategy singleton assumption,
and ungranted direct version-function EXECUTE. The corrections use backend module
resolution, the real policy suffix, owner-keyed strategy counts and the existing
metadata reader; no permission was broadened. Final core SHA256:
5554cc7d98888ce51d2ff218621164602c8c970173f9ba48eba2ea4bcfd6d904.
Single-window runner SHA256:
18cc8a2bef9eaadcb4c1a8775b21b035de709e73c32bbf8fe9c8f9cdbd490e8b.

Computer Use first stopped because it could not establish Chrome's URL safely.
The credential process was terminated before any write permit; its interruption
record is retained. At the user's direction, Chrome integration then connected
to the existing task tabs. Fresh hidden owner/migration/operator input was used
within the unchanged deadline; no prior credential was recovered. All three
role/profile/quiescence preflights passed. A PowerShell permit-preparation check
misparsed an automatically converted DateTime through local date formatting and
rejected it before writing. String-preserving JSON plus invariant ParseExact
validated the same deadline; no production write was retried or window extended.

Neon project spring-water-72485860, production branch br-square-heart-armkku0s,
showed a six-hour PITR history and available16:39Z point. No backup, restore,
retention change or purchase was made. Render Suspended was independently observed
before the write permit at16:42:00Z. The owner snapshot at16:42:35.647739Z covered
53 existing tables, with zero held/active counters and no unreleased cost parents.
The largest existing per-operation reservation was532680000 usd_nano.

After operator closure, the existing migration role committed all three revisions
in one transaction. Independent16:44:51.411676Z readback verified exact SC17 and
all53 old table hashes unchanged except the intentionally closed global control;
seven new tables were empty. The operator configured the approved risk limits and
restored prior enabled admission. Final independent16:45:47.559405Z readback:

| Adopted item | Verified value |
| --- | --- |
| Schema / security | r4fq0047 / gml-security-v17-model-queue |
| Exact catalog | 80997be5fc3dfe7dbaa8120c6d157e847bb81ec1e6d817ae333d2f6f984c176d |
| Global active maximum | 2 |
| Active plus isolated-unknown maximum | 3 |
| Aggregate held reservation ceiling | 2000000000 usd_nano (USD2) |
| Owner policy / waiting | One active, one waiting; existing60-second queue deadline |
| Existing data / controls | Only global max_active changed; enabled states, frozen policies, owners, reports, costs and grants preserved |
| New rows | One risk control and one change receipt; the other five new tables empty |
| Strategic activation | Still absent; existing strategic tables preserved |

Final60-table readback receipt SHA256:
076c92268e4f666e87efcd6ebf9faef527694306b519fa13200b9584628692f8.
The credential process exited0 at16:45:48Z with no stderr and no retained URLs.
This helper made no provider requests. A cap being reached still intentionally
stops new research; it does not deny saved-report reads or PDFs. This is not a
promise of unlimited throughput, zero financial holds or absence of all outages.

Render resume created dep-db2ibvgae00c73af9mug on450604c. Startup completed
16:48:28.784358Z and service Live was observed16:48:37Z, with the existing
USD7/0.5CPU/512MB/single-instance plan unchanged. Normal browser-saved-credential
login succeeded without reading/exporting a password. Library showed six reports;
report-7e05657b93bf reopened with14 sections and working Evidence navigation.
Its prior failed translation remains failed. Selecting a missing language still
disables PDF instead of presenting an incomplete translation as a saved version.
No generation, translation, retry, deletion or source search was submitted.

The earlier complete report-d2511c933b26 reopened in its three saved revisions.
Each PDF was requested once through the ordinary protected UI. Windows Downloads
Known Folder resolved to the user's redirected Downloads location; a pre-action
snapshot distinguished the new collision-suffixed files. All new files have valid
PDF header/EOF, readable pages, substantial extractable text and these exact hashes:

| Saved language | Bytes | Pages | SHA256 |
| --- | ---: | ---: | --- |
| English | 1134952 | 33 | a1e69d7f4f98a54f3e9129bec9c37dedd9f7578dce5439341f9d7eb47d5cfe64 |
| Simplified Chinese | 1232834 | 34 | b04cdc9702ddb40be40c9b8a999cca596dcb0c22bd4781c9cd1e7f4ec9ef0e96 |
| Traditional Chinese | 1259493 | 34 | b87d74addd1da635383711f153a74af906c78c7fab2be29b221758c7aded2989 |

Chrome's first download-event wait timed out after40 seconds; the UI acknowledgement
and independent new disk bytes proved that export completed, so it was not retried.
Private PDFs remain in Downloads; only minimal receipts/hashes enter repository
records. JPEG screenshots and minimal operation receipts remain in the external
task evidence directory. No secret, report body or raw provider response is committed.
All production operations ended before the approved deadline; credentials cannot
be reused. Existing image presentation was observed, not a new image-call audit.

This acceptance verifies production adoption, read/reopen/Evidence and actual
three-language PDF availability. Full visual page-by-page/native Save As/real200%
acceptance and hosted real-model multiuser load are NOT RERUN. Local synthetic
three-owner/two-active capacity and the complete material CI remain their distinct
proofs. No new monitoring, provider trial, scaling, pool change or public access.
The existing private-visual expiry worker's60-second wake remains separate from
the new queue's on-demand recovery; actual Neon idle/sleep acceptance remains open.
For this evidence-only repository follow-through, runtime suites are NOT RERUN;
only the affected record/baseline and normal two-file delivery status change.
README, AGENTS, architecture, positioning, walkthrough and sample classification
were reviewed unchanged because their stable capability/provider limits still apply.

## Inspection and retained limits

The pre-SC15 implementation couples active_count to financial completion. SC14 reconciliation
can release the existing unknown hold only with reviewed actual usage. This is why
one uncertain translation can exhaust the one-slot production limit.

Static review found no frontend setInterval/refetchInterval/heartbeat loop.
The Render health handler reads a cached readiness callable without a business DB
request. Each SQLAlchemy engine uses pool5/overflow5,30-second acquisition and
1800-second recycle. PDF has a separate nonblocking process-local render lock.
These facts do not establish current Neon sleep, wake-up latency or actual memory.
Existing Render capacity should be measured before changing workers/pools/plans.

The exact-worktree Python 3.13.11 editable-install/site isolation preflight passed.
Existing task-authorized manual Setup remains this worktree's dependency origin;
it is not an automatic Setup claim. The focused model-execution, transport,
recovery-transport and cost-provider regression run passed 53 tests on October 6.
No live providers were called. This does not pass database or product integration.
Bounded insertion attempts were rejected by the exact-edit guard before any write;
context-spanning literal replacements passed read-back checks. A guessed marker filename was absent during read-only inspection;
the actual schema-2 .gmi-codex-environment-complete.json and all three dependency
trees were then found. No installation or configuration repair occurred in this slice.

Documentation review covered AGENTS, handoff, README, architecture, positioning,
walkthrough and the relocated sample guide. Only the affected architecture/index,
this record and compact handoff/history change. Root sample_report.md is absent;
its legacy guide and current sample classification retain their existing scope.
Unchanged product/source/report-language/custody statements remain applicable.
New evidence keeps only owner/operation/stage/model identifiers, hashes and remote
status; no prompt, output, credential or fabricated usage is persisted. Financial
and security evidence retain their separate custody, not a new automatic TTL.
