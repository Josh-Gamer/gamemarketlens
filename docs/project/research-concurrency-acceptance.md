# Phase 6G — Protected research concurrency acceptance

Status: historical implementation and bounded October6–7, 2026 evidence.
At attempt04, local acceptance passed and two of three hosted reports saved;
that attempt was NOT ACCEPTED. The later October7 attempt11 three-account
generation/save/reopen baseline and subsequent read repairs supersede that
pending status; see [runtime baseline](runtime-baseline.md) and current handoff.
This record retains the earlier search/root-admission repairs and failures from
main c12898bb9aa4258ea43624f2a775d99e91b029f6. The Goal is active.
[SC21 fairness](queue-fairness-capacity.md) extends the queue evidence; sustained
hosted capacity remains a separate open scope, not a reversal of attempt11.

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

## October7 exact recovery and fourth hosted attempt

This dated section supersedes only attempt03 A/C's unverified cost/reconciliation
status above. It does not resolve attempt03 B's historical capacity-read cause.
Native Git and GitHub agreed on e4d1523d5f3e98c023e74bb0ca201de954db54a8 before
execution. Render remained at87c0f93/dep-db2lm23l550s73bhs7hg; no new deployment,
migration, account, source entitlement, model policy or USD7 plan was introduced.

### Exact recovery, separately authorized

The fresh read-only window completed04:50:10Z: two exact database inspections
and two OpenAI response GETs, with no model creation or SQL write. Terminal
responses, operation/request binding, cache breakdown and frozen-policy arithmetic
supported the two exact settlements below. Full inputs/outputs were not retained.

| Attempt03 owner | Cost operation | Actual usd_nano | Released reservation usd_nano |
| --- | --- | ---: | ---: |
| A | edfac269-5304-46fa-9ac0-f4c4e2769ca8 | 1393925 | 265572000 |
| C | 254e1a08-15a4-4335-ab95-c1b36a7d6c19 | 1536925 | 265572000 |

A used8604 input/8601 cache-write/637 output tokens; C8352/8349/986.
Both had zero cache-read tokens. Total actual charge is2930850 usd_nano
(USD0.00293085), distinct from the531144000 released reservation.

The first authorized write window stopped05:08:57Z at database preflight with
SQLSTATE42501: the helper incorrectly executed security_contract_version, which
the operator role cannot execute. Zero writes; commit not started. No grant or
role widening followed. With fresh explicit authorization and fresh hidden input,
the corrected helper inspected the existing version/catalog definitions instead.
Restricted-role local validation included the complete preflight, atomic two-task
settlement, bad second binding rollback, idempotent SQL and already-released-slot
protection. Its earlier missing tools path and fixture admission-order failures
are retained; no runtime assertion was weakened.

The corrected window began05:19:22Z and succeeded05:20:27.168906Z using only the
existing recovery interfaces in one transaction. Admission was disabled and
restored inside that transaction. Global spent233938545 became236869395;
held531144000 became0; active remained0, max_active2, enabledtrue and the original
policy/control values were restored. Both exact risk isolations were resolved
without releasing execution twice. SC17/r6vs0048 stayed unchanged. The credential
process exited. This held0 receipt precedes attempt04 and is not its final state.

### Attempt04 outcomes and limits

The approved window began05:21:12.337Z, with a latest cutoff05:51:12.337Z.
Same A/B/C independent Chrome-normal/Chrome-incognito/Edge sessions, one English
Sekiro report each, six requested source streams and existing automatic artwork.
One serial search/preparation per account showed six matched identities.
Browser network capture returned no corresponding rows, so those UI successes
are not relabelled independently captured search/preparation HTTP200 receipts.

Three Generate clicks occurred05:24:21.197/.203/.199Z. All showed Steam age_gate;
each existing available-sources continuation was clicked once at05:25:03.784/
.782/.783Z. Steam Store missingness remained explicit. No failed request was
retried. New execution stopped after B's failure was observed05:26:58.218Z;
read-only evidence capture closed05:37:47.489Z, before the cutoff.

| Account | Result | Saved count before → after | Read-back |
| --- | --- | --- | --- |
| A | Root and English presentation saved | 6 → 7 | report-18b22e8b52e3; English revision1ebb09d4-d5e4-4e24-b523-147c811582a3 |
| B | Extraction provider HTTP500; application503 | 0 → 0 | RESEARCH_ATTEMPT_UNCERTAIN; no report or retry |
| C | Root and English presentation saved | 0 → 1 | report-34d143f4a9e9; English revision2d644579-4f07-413c-8207-27ca6b4f6830 |

The successful root request IDs42d9bf16-bbaa-4f77-956f-3c1f237c670a and
a0f17216-f2de-4d83-a196-1479df358075 finished200 at05:25:50.180619Z and
05:25:50.506228Z, with server durations30056/30380ms. Their per-account mapping
was not independently bound; the saved-reader identities above were observed
directly. Deduplicated settlement receipts total4171700 usd_nano for these
two roots only. This is not the complete attempt04 cost.

English generation also invoked the existing afterGeneration/read/execute
presentation path: two translation operations, not merely six root model stages.
Requests d1075275-0cfb-44b9-ab44-174350a99e0e and
d6720e39-19e3-4773-803d-b014fd37b215 finished200 at05:26:27.783050Z and
05:26:18.104461Z. Their saved English revisions reopened with14 sections.
The earlier USD1.59804 estimate covers three root reservations only, not all
language-presentation reservations. Complete actual translation and B costs were
not independently reconciled in this window; neither the root subtotal nor a
reservation is presented as the full USD2-budget expenditure.

B diagnostic ac8fe4a2-a8df-449c-8d01-b01dab534627 maps to cost operation
56f60bc7-60ba-485b-9e26-e64c7e6e3b62 and provider request
req_5f9c63dcfe1c4330a18e49bbc951e78d. Extraction returned HTTP500 after5727ms
at05:26:06.412803Z, with no response ID and unverified execution evidence.
The subsequent application503 took46132ms. OpenAI Responses UI search for that
exact provider request returned zero results; this does not prove no execution
or no charge. No settlement, fee clearing or fresh SQL inspection of B occurred.
B passed its old capacity-precheck stage and reached the model this time; the
historical capacity-read failure remains UNKNOWN, not proven fixed.

A/C translations completed after B's provider error. A new protected library
navigation at05:26:02.213Z showed seven reports by05:26:20.299Z, and both saved
English reports reopened. Thus no site-wide block was observed in this interval.
This is neither measured API latency/P95 nor a read at simultaneous two-root
saturation; those roots had already finished. No production memory/SLA, larger
load, full three-account completion or permanent absence of blocking is claimed.
A's reader showed the no-permitted-artwork fallback; C's showed IGDB artwork.
The fallback's exact cause was not diagnosed and artwork completeness is not passed.

The user's transient sign-in failure is retained separately. A contemporaneous
callback401 was observed without a finite cause; correlation to the screenshot
is not conclusive. Subsequent authenticated library reads and B's model dispatch
worked. Neither cookie loss, expiry nor provider fault is inferred as the cause.

### October7 evidence and follow-through

Content-free receipts and reviewed actual JPEG viewport captures remain outside
the repository in the task evidence directory. Repeated AX rows are not counted
as additional requests. SHA256 anchors:

| Artifact | SHA256 |
| --- | --- |
| attempt03-readonly-review.json | fb4ad288d3ad7df6bf021bc72a2f1b6b88088e9ff55f1fd1e379123704216ad7 |
| recovery-validation-03/recovery-validation.json | c392cccfbc5800a92052ddfb7be42eb4fd24e54bbf654c866164082e37025e49 |
| attempt03-recovery-result-02.json | 5f34e3d1a087bf693d7262ca05f9bc2c535052fe6424dc0c26497157eae3c397 |
| live-attempt04.json | 5cb986a7589461f7ec70b3ee451d8cf1e21a50753394beb07aa74a7e788b827d |
| live-attempt04-server-receipts.json | 5b03f7181ed64654db7efb7ae3e21be24f7a5de6dd9cdc0e24aa689a4271099e |
| live-attempt04-translation-a.json | 574a0ce4c557941f1dc71b4e502c420fe97bd088b282ad8395b69678fc311552 |
| live-attempt04-translation-c.json | b5512af6daa22293ba42ffa8ea9e97eb1982e363cdf862047698ec822714041a |
| live-attempt04-closure.json | c6b9355d812b81822fb2e86bedcfbdc8923380099acecbe15aef1492359e8906 |
| attempt04-A.jpg | 6233834a702218ed293dbd414203eb4f5d9ea1b490bddef367928a8ff09b62bd |
| attempt04-B.jpg | 4764429ad4546cf0d3ada0aefead1338f71c0933cf657b109a71fe8d029d8f3f |
| attempt04-C.jpg | e761bccf1ebd17f91bf598a7d1cd105a5343b084bcec50e4513ea7d2ca0ec536 |

This follow-through changes evidence documents only. Full runtime suites,
new PDF/native-download/three-language layout/real200% checks are NOT RERUN;
prior scoped CI and local evidence above remain dated, not refreshed.
SC17/r6vs0048, six-stream boundary, two execution slots and USD7 are retained.
Actual hosted three-account acceptance remains NOT ACCEPTED, B/A–D paused.
A fresh bounded exact B ledger/provider-evidence review is required before any
approved recovery; a500 or absent UI log alone never authorizes zero-cost release.
Any subsequent live retry needed fresh authority at that checkpoint. The user's
later October7 instruction authorizes continued diagnosis and bounded retries
until the cause is found, and reuse of freshly supplied credentials in this chat.
That instruction does not waive monetary/risk guards or authorize inferred usage.

## October7 ledger follow-through and failure-location diagnostics

Status: implementation and bounded read-only production evidence. This section
supersedes attempt04's previously uninspected ledger state and incomplete known
cost subtotal only; it does not pass three-account completion or diagnose the
historical capacity-read/callback failures.

A freshly supplied operator credential was used for one allowlisted repeatable-
read READ ONLY transaction05:52:24.808514–05:52:46.720890Z. Only the three attempt04
roots, two English tasks and finite control/queue/risk projections were inspected.
No report/source/model text, secret, SQL mutation or new provider call. The dedicated
broker retains this fresh credential only in process memory for the user's
explicitly authorized investigation; connections close after each bounded read.
This is a current user exception to repeated credential entry, not inherited
historical credentials or permission for arbitrary SQL.

- Both completed roots are settled:2081475 and2090225 usd_nano. Their English
  tasks settled1271675 and1509425. Confirmed total6952800 (USD0.0069528).
- B operation56f60bc7-60ba-485b-9e26-e64c7e6e3b62 is closed, its queue is finished,
  and its execution slot is released. Extraction265572000 (USD0.265572) remains
  held/unknown; undispatched synthesis267108000 is released. No response ID exists
  in the inspected execution record; remote status remains unknown.
- Global and B active counts are0; queue contains finished13 and no waiting or
  running entries. The sole unresolved risk belongs to B, isolated05:26:06.454876Z.
  Admission is enabled; max_active2/max_unresolved3/max_held2000000000 are unchanged.
  Root plus English known expenditure and B's retained exposure totalUSD0.2725248;
  the reservation is not reported as an actual charge.
- B's owner_risk_pending guard prevents another paid attempt until independently
  reviewed terminal/usage evidence resolves this exact risk. Empty Responses UI
  searches by provider-request ID and operation ID prove neither zero cost nor
  termination. The existing recovery interface requires bound response evidence;
  no row was cleared, no account swapped and no retry bypass was introduced.

Evidence: attempt04-ledger-read-01.json SHA256
67e81adfcc582e4162f59370e997d20b0e7d3196fcb01d9b5cf3f95007552498.
Broker self-test verified the fixed five-operation allowlist, SELECT-only queries,
safe projections and zero connections. Its SHA256 is
d17638d354de240f511d8dc94d8fec659f4a556835247bd87cacb3949d9f2dbf.

The protected runtime now observes the capacity read separately, with start,
available/failed/interrupted, elapsed milliseconds and finite database categories.
Connection-pool timeout, invalidated connection, operational failure without
SQLSTATE and driver-interface failure are distinct; none implies a guessed
network/authentication cause. Provider diagnostics distinguish create/retrieve,
poll count, and exact allowlisted error code/type. Unknown labels become
unclassified; error messages, SQL, credentials and bodies never reach the sink.
Transport attempts, timeouts, reservations, settlement and response validation
are unchanged. These fields improve future evidence, not historical diagnosis.

Official references read October7:
[OpenAI error codes](https://developers.openai.com/api/docs/guides/error-codes)
classify HTTP500 as a provider server error; the internal cause is not supplied by
that status. [Request correlation](https://developers.openai.com/api/reference/overview)
supports retaining request/client-request IDs, not assuming UI-search completeness.

Local feedback:78 focused provider/database/request/execution/BFF regressions passed.
Five affected files passed Ruff/format; focused seven-file typing passed after
including required integration-test imports. Initial feedback retained: formatting
differences in the new test file, one non-exported test time reference, and missing
helper paths in focused typing. Literal corrections resolved them. Exact-edit
insertion/deletion postconditions briefly rejected intended retained/empty anchors;
immediate complete readback confirmed intended bytes, without blind rewrites.
Read-only Windows wildcard/path probes failed and were corrected. No dependency
repair, test relaxation, external call or database write followed these failures.

Complete backend/dual-platform typing/CLI gates are CI-owned, not rerun locally.
Frontend/extension, new native downloads, three-language PDF layouts and real200%
are NOT RERUN for this backend-observation change; no UI/schema/export changed.
SC17/r6vs0048, six source streams, all account/custody limits and USD7 remain.
A–D/B stay paused; hosted three-account acceptance remains NOT ACCEPTED.

Material6ee035d was fast-forwarded/pushed. Actual CI37579759300/job112656487158
passed11724 backend/two existing skips,881-file Linux/win32 typing,1144-file
Ruff/format and both guarded CLI paths with zero provider calls. Unchanged
frontend/extension gates were scope-skipped. Render Auto-Deploy
dep-db2u66k9v7es73c3fof0 at that exact material was independently observed Live
06:18:07.376Z, still0.5 CPU/512MiB. No manual deployment/configuration/SQL change.
diagnostic-deployment.json SHA256
a099aa2abc05c5f9a34a723d30e3b2fe1362bdaa1b313eaad847d2707cf39dbb.

The explicitly approved redacted OpenAI support request was sent through the
official Help Center. Its AI response could not inspect the exact request.
Human escalation was requested and the page confirmed Escalation requested at
06:14:41.861Z, with no case reference or authoritative usage/terminal evidence.
Generic retry/idempotency/streaming suggestions were not adopted as a verified
provider contract or reconciliation. openai-support-receipt.json SHA256
042b8a734a0bcbed409db21fb29b0c2c0ed800e18dd390087f0631b24b30ae17;
the approved draft SHA256 is
d23ac26dd2ed421e7f142fc30c1f8e7384b10916e21b86131a2ec9be24fe883d.
Only scoped identifiers/options/times/failure observations were sent; no credential,
private source/report text or raw provider response. Existing user tabs were
preserved. Stale-tab/focus/navigation timeouts were resolved through fresh observed
tabs; no browser security setting changed.

The user then approved existing gmltest5 as the third test account and a USD3
ceiling: three root plus English worst-case reservations totalUSD2.459268.
Adding attempt04's known expenditure and retained unknown reserve gives
USD2.7317928 exposure, not expected or actual expenditure. The gmltest5 identity
was observed in the original incognito profile; A/C sessions required renewed login.
No new source/model request or report generation ran. The user's subsequent
instruction prioritizes repairing indefinite owner-wide model blocking before
claiming replacement-account acceptance. That repair is not implemented or adopted
by this diagnostic slice. Existing B risk stays unresolved; the new three-account
window has not started.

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