# Phase 6G — Protected research concurrency acceptance

Status: implementation and bounded October6, 2026 evidence. Local acceptance
passed; hosted three-account generation remains NOT ACCEPTED. The handoff owns
material Git/CI/deployment status. This is the primary record for the user-approved
capacity test and its search/root-admission repairs, based on actual pushed
main c12898bb9aa4258ea43624f2a775d99e91b029f6. A–D and B remain paused.

## Shared queue and the defects corrected

SC17's PostgreSQL queue is shared by root reports, translations and strategy.
Its adopted limits are two active executions, one active and one waiting per owner,
12 global waiters, eligible FIFO, 60-second waiting, 15-second claim and a
300-second execution lease. Waiting consumes neither a database connection nor
a cost reservation. Unknown remote work retains its separately bounded exposure
and money; elapsed time never proves remote completion. Reads and the independently
limited PDF path do not enter the model queue.

The prior SC17 acceptance exercised three protected translations. Inspection in
this slice found that the trial and joint root factories did not pass the existing
scheduled flag to HTTP admission, so root requests still encountered the outer
one-request guard before reaching the shared queue. Both factories now use the
actual cost adapter's scheduled property. The HTTP bound is 15 pending requests,
not 15 simultaneous model calls; SQL still owns actual execution capacity.
The existing ten-generation-per-minute limit remains.

Search/preparation has a separate, process-local FIFO: one active and six waiting
owners, one position per owner, ten seconds maximum waiting. Thirty-per-minute
search and independent control limits remain. Waiting cancellation removes only
that position. Authentication is checked again after admission before source IO.
Distinct full/duplicate/expired messages are rendered in all three languages.
Search/preparation transport deadlines are 45 seconds, with no automatic replay.

Actual three-root integration then exposed overlapping source permits being
classified as dispatch_unknown. A trial-owned acquisition gate now serializes
search, preparation and root source acquisition across their shared provider
admission. It releases after source responses/cleanup and before model execution.
Identity acquisition waits at most ten seconds; root acquisition at most60 within
the existing total execution deadline. Idempotent lease cleanup cannot release
another owner's acquisition. Durable uncertain-source rejection is unchanged.
This is a single-worker coordination mechanism, not multi-instance capacity.
No source quota, account permission, schema, model limit or Render plan is expanded.

A finite database diagnostic classifier records only reviewed SQLSTATE categories
or exact fixed discovery-contract labels. It never logs SQL, parameters or private
server exception text. The historical Edge preparation failure below still has
an unknown exact database cause; new diagnostics are not proof it is resolved.

## Hosted attempts: both ended without model calls

The user approved three existing independent sessions (Chrome normal, Chrome
incognito, Edge), one English Sekiro report per account, six existing streams and
existing automatic imagery, with a combined USD2 model ceiling. The frozen
r1r4-gpt6-luna-2026-09-23-v1 reservation is532680000 usd_nano per root;
three reserve USD1.59804. This is a reservation ceiling, not actual expenditure.

- Attempt01, 18:58:27–18:59:15Z: simultaneous searches returned Chrome429,
  Chrome-incognito429 and Edge200. Diagnostic references were
  76d0a449-cfc4-4df4-8b89-3a61426b542a and
  4839f958-5922-4fae-ad2c-5f33ab7eb0be. The process-local immediate search guard
  explained the two rejections. No report/model submission.
- Separately approved attempt02, 19:00:28–19:05:20Z: serial Chrome preparations
  matched all six streams. Edge preparation returned503, reference
  4018b373-46d5-43b8-b359-c7ea80d6f0ea. Render recorded bindings/internal_contract
  at19:02:24.881809Z, with the finite trace ending at research_trial.py's database
  execute. Browser duration7709.979ms and server duration1283ms do not establish
  lock timeout or a concurrent-transaction cause. No report/model submission.

Both windows are closed; credentials and permission to retry are not inherited.
The observed deployment was319b9b1/dep-db2jjks9v7es738ksscg, SC17/r6vs0048.
Minimal JSON receipts and actual JPEGs remain in the external task evidence root;
no credential, full report, raw provider result or account email enters this record.
The next live attempt requires a fresh bounded window after material CI/deployment.

## Third hosted attempt and background-poll correction

A separately approved attempt03 ran20:03:31–20:11:37Z against f0901cb.
Edge integration was reconnected before its requests; no new account/profile.
All three serial searches/preparations returned200, with six identity matches
and automatic preparation artwork. All three languages were explicitly English.
Three near-simultaneous generation preflights returned200/Steam age_gate, before
model dispatch. The existing available-sources continuation was then submitted
once per account; all three returned503. There was no retry after failure.

- A: a41b8259-97f3-41d1-aa5b-8d841a1c4d56; one extraction response created,
  then request observation failed at the first background GET.
- B:85090243-f644-4509-a27c-ec81ea1c4912; failed in the report-capacity precheck
  before reserve/provider/model work. Exact database/persistence cause remains
  UNKNOWN; it is not declared corrected by a diagnostic-only change.
- C:0cea0e38-487f-4791-9346-e67cb20a1f78; one extraction response created,
  then the same first-poll failure. No synthesis or saved report resulted.

The production model-request observer parsed every request as a JSON POST.
Background response polling uses a bodyless GET; the observer raised JSONDecodeError
before the GET reached the provider. A focused offline test reproduced that exact
exception. The observer now distinguishes a finite http_poll receipt and cannot
abort model transport when its diagnostic sink fails. Cost/queue/timeout/retry
limits are unchanged. The model task is created once, then that same response
is polled; no new model creation or automatic recovery is added.
[OpenAI background documentation](https://developers.openai.com/api/docs/guides/background)
confirms this GET protocol (read October6).

The finite database classifier now also sees wrapped persistence failures at the
research boundary; it previously ran only for JointStop/internal_contract.
The new regression proves an allowlisted lock label without SQL/parameter/message
disclosure. This does not establish B's actual historical cause.

An existing saved report reopened during the attempt; no three-account completion
or production memory/throughput acceptance is claimed. Two model creates occurred,
and their actual expenditure/terminal durable reconciliation remain unverified.
Scoped OpenAI Logs UI readback showed matching operation/request hashes and output
for both: A8604 input/637 output/9241 total tokens; C8352/986/9338. Cache breakdown
and explicit terminal status were not observed; UI output is not a settlement.
The approved USD2 ceiling and USD1.59804 three-root reservation are not actual cost.
No production SQL/configuration/recovery or additional live request is authorized
by this record. Hosted acceptance remains NOT ACCEPTED; B/A–D remain paused.

Evidence is external: live-attempt03.json, three actual JPEGs, and
live-attempt03-server-receipts.json. The latter contains only the three scoped
content-free server receipts (SHA256
2d41c08f91cecad6972dcc98aacd142f2025f800d18d738113e11500215fd1b2).
Provider inputs/output bodies are not copied into repository evidence.

Local feedback:37 observer/cost/execution tests and23 database/request-diagnostic
tests passed, plus the isolated installed-SDK verifier's three cases: successful
queued/in_progress/completed polling, GET timeout and GET503. Each creates once;
failed polling retains the dispatched-stage hold. SDK construction remains
prohibited in pytest. Its initial guarded failure is retained; the SDK scenario
uses the repository's established isolated-child/mock-transport/socket-guard
pattern, with zero real calls. The verifier's initial missing environment-check
arguments and initial formatting/import failures were corrected, not ignored.
The exact-edit helper's insertion-anchor postcondition failure was read back and
corrected to compare complete expected bytes; no edit was repeated blindly.
Complete applicable suites belong to the next material CI; UI/PDF/native acceptance
is NOT RERUN for this observer-only correction.

## Local capacity without a plan upgrade

The task's separately authorized manual Setup remains the dependency origin.
The exact worktree Python3.13.11 editable install, schema2 marker and three sibling
dependency trees were verified. No dependency/toolchain/configuration repair.

Two finite scenarios used actual protected translation/session/CSRF/report/PDF
code, three synthetic owners and fresh restricted PostgreSQL18.6. The entire
Windows application/fixture child process tree was limited to0.5 CPU and512MiB
aggregate commit, including the actual PDF subprocess. PostgreSQL and the parent
driver were outside the job. Peak includes schema preparation/imports; CPU below
is the measured scenario interval. These are single local samples, not Render
Linux RSS, Neon latency, real model duration, throughput or a production SLA.

| Active limit | Saved-read P50 / P95 (12 reads, ms) | Read during PDF (ms) | PDF (ms / bytes) | Wall / job CPU (s) | Peak job commit (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1, trial04-active1-final | 818.77 / 1475.01 | 639.82 | 8673.01 / 299578 | 41.50 / 15.11 | 286.96 |
| 2, trial05-active2-final | 707.32 / 1107.13 | 249.39 | 6498.59 / 299578 | 30.79 / 11.86 | 287.70 |

Both passed the recorded bounds:384MiB peak,2s read P95/read during PDF,10s PDF
and60s scenario. Three translations completed/reopened; maximum overlap matched
the active setting; a second simultaneous PDF was rejected409 by its independent
guard. These results support retaining USD7 while completing hosted validation.
No three-active, larger group, sustained load or Render memory acceptance is claimed.

Reproduce from the prepared backend with its exact .venv interpreter:
`-X utf8 -m tools.verification.research_capacity_budget --container <fresh labelled
task PostgreSQL18.6> --output <new external directory> --active-limit 1` (or2).
The fixed image digest is
4ef4dbc939d61acea57712655ddb4b4ab27419c913f94cca0cd57cb3ea3c2280.

## Actual protected root acceptance and retained failures

`tools.verification.root_research_capacity` owns a300-second offline child,
fresh task database and injected synthetic provider/model transports. root06
passed simultaneous three-owner search and preparation including the explicit
Wikidata-binding path; three root generations; two active model operations and
one waiting; accessible saved reads at saturation; six model stages; three
saved/reopened immutable roots; three cross-owner404 rejections; and final
active0/waiting0/held0. It also acquired the control-row lock while the third waited,
proving the waiter held no transaction lock. Real source/model calls and production
SQL are zero. root06/root-results.json is the final complete root evidence.

Failures retained, without weakening runtime checks:
- Budget trial01 assigned the Windows job after child creation and failed Win32
  error5. Suspended launch plus verified child membership fixed containment.
  trial02/03 were preliminary; only trial04/05 include the final PDF-overlap case.
- Root01 used lists where the strict native-arm fixture required tuples; root02
  called a synchronous gateway inside its event loop. Exact fixture fixes followed.
- Root03 exposed the genuine shared-source dispatch_unknown defect fixed above.
- Root04 reached two-active/one-waiting, then the legacy model fixture rejected
  background=true. An explicit fixture option now matches the current protocol;
  old callers retain their default. Root05 passed execution/save/reopen, but its
  output claimed held release without directly asserting held_units. Root06 adds
  that database assertion and passes; root05 alone is not held-zero proof.
- Initial admission unit feedback hit the retained ten-per-minute limit while
  testing15 long-lived outer leases. The test now advances its fake clock between
  leases; the runtime rate remains unchanged.
- Exact-edit postconditions that also matched retained insertion anchors failed
  after writing; immediate readback/full diff confirmed the intended bytes.
  Read-only missing-path/marker probes were corrected without environment repair.

Focused admission/diagnostic/HTTP/runtime/identity/service regressions passed;
the new source-lease file passed4 cases. Frontend three files passed36 tests,
typecheck passed, affected18 Python files passed Ruff/format and focused typing
passed. Complete backend, Linux/win32 typing, guarded CLI and frontend/extension
suites/builds are NOT RERUN locally: actual material CI owns their complete gates.

## Browser evidence and remaining acceptance

Connected Chrome rendered the real workspace with a synthetic transport on
loopback19787. Each of the three new reasons passed English/simplified/traditional
at320/390/640 CSS px (27 combinations): no horizontal overflow; one explicit search
only; keyboard activation retained focus and Tab reached Clear; no implicit model
or source IO. The fixture originally lacked the production gml-root theme scope;
it was restored and all27 states were repeated with actual teal controls.
A development hot-update createRoot warning at19:41:52Z is retained. A fresh
navigation/new-tab interaction had no console warnings/errors.
identity-queue-final.jpg is actual JPEG, SHA256
fe714ff6d2b2e194e7dd7e6c46b46e36af9de9e6c3f55551c5062868f4d5e278.

Real Chrome200% was not independently verified; this status-copy change does not
touch a conditional mandatory zoom-sensitive surface. Deterministic reflow,
keyboard/focus and synthetic request behavior are the accepted browser scope.
New native downloads, page-by-page three-language PDF layouts and extension
interaction are NOT RERUN; their implementation is unchanged. Capacity tests prove
existing PDF availability, not a fresh visual/native download acceptance.
Task PostgreSQL containers were stopped and retained; failed artifacts retained.

Reviewed unchanged: AGENTS, root README, positioning, walkthrough, report workflow,
sample classification, source support and runtime baseline. Their public-access,
provider/custody/translation boundaries still apply. The former root sample path
is absent; its linked legacy sample and current classification remain historical.
Only this record, the corrected scheduling statement, affected architecture/index
and compact handoff/history need documentation changes. No new tag/Release
contract, service, production SQL/config, account, monitor or purchase is adopted.