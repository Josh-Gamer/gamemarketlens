# Phase 6G — R1/R4: Durable Research Scheduling and Execution Accounting

Status: SC15 execution evidence and SC16 unknown-risk isolation passed local
acceptance on October6; fair queue/restart and production adoption remain open.
This checkpoint is one serial layer, not completion of the prioritized task. The handoff
owns actual material CI and Git delivery status.
This is the primary record for the user's prioritized cost/concurrency follow-up.
The A–D Goal and B remain paused. Starting authority is main4c2aecf, after the
inherited Sekiro repair and observed successful automatic deployment.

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

Evaluate two active executions before three, one active/one waiting per owner,
a bounded queue and independent PDF capacity with synthetic workloads. These are
candidates, not production settings. Current production maximum remains one.
No production migration/configuration, credentials, new external services,
provider requests, model retry, purchases or monitoring are authorized by this
repository implementation. Any eventual adoption requires a concrete bounded
decision after offline verification.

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

## Inspection and retained limitations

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
