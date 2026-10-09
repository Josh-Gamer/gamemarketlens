# Queue cancellation and strategy execution budget

Status: implementation and bounded offline evidence, October9 2026. This is the
first code-only prerequisite of the approved queue/deadline work. It does not
complete the queue, source scheduling, account fairness or A–D Goal.

## Behavior and boundaries

Before this correction, root admission drained its reservation worker on an HTTP
cancellation but never signalled the worker's queue wait. It could remain queued
until the original deadline. The root now supplies a thread-safe cancellation
signal, checked before entry, while waiting and after claim. Cancellation still
drains the worker: a racing committed reservation retains its receipt and closes
through the existing undispatched-cost path. It never infers zero cost after
dispatch, cancels a remote response, or starts a replacement request.

Strategy orchestration previously started its120-second plan clock before queue
admission. It now starts after reservation. The provider adapter also receives
that same absolute monotonic deadline, capped by the plan and existing270-second
operation maximum. Pending response GETs stop within this bound, retain unknown
usage and never retry creation. A caller cannot extend the plan by supplying a
later deadline. Plan/source expiry, current session checks, cost settlement,
publication checks and the300-second execution lease remain enforced.

## Verification and delivery ownership

Changed owners: shared owned-worker cancellation, root reservation, strategy
orchestration and its existing cost-bound provider; synthetic fixtures follow
the new optional cancellation argument. No dependencies, SQL, migration, schema
fingerprint, API representation, frontend or extension bytes changed.

Current-worktree Setup marker, six manifest hashes, both sibling dependency
trees, exact Python3.13 executable/import/editable metadata were verified before
execution. No installation or environment repair occurred in this slice.

Initial focused34 tests passed. After binding provider waits to the plan,
the following focused run passed72 tests:

- unit/test_research_queue_cancellation.py
- unit/test_strategy_queue_budget.py
- unit/test_strategy_provider.py
- unit/test_model_response_wait_budget.py
- unit/test_research_cost_provider.py
- unit/test_model_queue.py
- integration/test_bff_research_cost_api.py

The cancellation tests use real worker threads/events: signal once, drain on
repeated cancellation, pre-entry cancellation, no transaction after cancellation,
and exactly one close for a racing receipt. Synthetic elapsed-clock tests cover
80/330-second queue waits distinct from119/120-second execution, and pending
responses bounded by90/120 seconds with no second creation or fabricated usage.
The330-second case is an orchestration test, not an adopted queue allowance.

Ten changed Python files pass Ruff and format checks; focused strict typing
passes13 selected source/test owners. Complete backend, dual-platform typing
and guarded CLI acceptance belong to actual material CI, not these focused
checks. Native database migration/capacity and new real200%/EN/CN/TW/vector-PDF
layout are NOT RERUN: SQL, presentation and export bytes are unchanged. Existing
SC21 capacity and October7 three-account generation/save/reopen baselines remain
in their own records. No live source/model/image call or production write ran.

Retained local diagnostics: the first literal import edit preserved its old
substring, so the old-zero postcondition failed although intended bytes matched;
full readback/diff, reversal of that own edit and a larger unique literal closed
the check. Initial new-test formatting needed an EOF/format correction. The first
seven-owner mypy command omitted three imported integration fixture owners and
reported missing modules; including their exact files resolved command scope.
No ignored typing errors, assertion weakening, dependency repair or retries were
added. Later pre-write overlap guards rejected two edit payloads before writing.

The seven required documentation entries were reviewed. The former
docs/sample_report.md is absent; the maintained sample-classification guide and
its legacy sample pointer were reviewed instead. Public workflow/architecture,
source and custody boundaries are unaffected, so only this record and the compact
handoff/ledger delivery status change.

## Deployment compatibility and remaining work

This code is compatible with the existing SC20 and SC21 SQL contracts because
all new arguments stay inside Python and existing repository commands are
unchanged. Normal Render deployment remains CI-gated; no database-first step,
new setting, wider concurrency or service upgrade is required. The b933e622
predecessor remains binary-compatible with the unchanged database for an
authorized binary recovery. No schema downgrade or fee mutation is proposed.

The runtime and durable SQL queue still use60 seconds; increasing that bound
requires a versioned catalog change and compatibility/deployment acceptance.
Root source acquisition, the270-second model ceiling/300-second lease,
30-minute product lifetime, session deadlines, frontend observation and all
required strategy/language stages must be coordinated before that adoption.
Search/source scheduling and account-fair generation entry remain next.

After the three concurrency items, the same Goal prioritizes optional
revocation-intent read semantics/local recovery, Auth0 branding and Chinese email
copy, then supported reset-success login return. The stale-binding theory is
unverified, not a production cause. Auth0 production changes need their concrete
readback/rollback checklist and applicable separate approval; real reset inputs
remain user-controlled. None of these six items completes A–D.
