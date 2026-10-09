# Shared source scheduling and slow-provider isolation

Status: implementation in progress, October9 UTC. This is the primary evidence
record for the approved second concurrency slice, from pushed main98629ddc.
Protected product and SC23 migration rehearsals, bounded synthetic capacity,
six-source interactive overlap and source UI acceptance have passed within the
scopes below. Saved-read timing has intermittent failures retained in the final
section; corrected-observer attempts45/46 pass unchanged thresholds in bounded
acceptance, without a universal latency guarantee. Native translated and
historical-original PDFs are verified
on disk. Source/PDF desktop100% and corrected user-confirmed PDF200% acceptance
are complete within the stated fixture scope. Material05720 CI failed and its
scoped correction is local; corrected full CI, deployment and SC23 production
adoption remain open. Earlier candidate sections preserve development history;
later explicit results supersede only their named gaps.

## Authority and retained boundaries

SC22/r4qw0053 is adopted. Its queue330/remaining-plan/cancellation guards,
two model slots, USD7 plan, old unknown fees, closed public registration,
source permission/use/retention/request/byte caps and session rules remain.
SC22 existing-report Chrome readback is complete in the
[queue record](model-queue-deadline.md); no new generation was needed.
This slice must finish the actual protected search/preparation/report paths,
compatible versioned SQL, isolated migration/rollback and product/read/PDF
acceptance before delivery. An unconnected scheduler is not the deliverable.
On October9 the user authorized subsequent necessary database migrations and
account login within this ongoing Goal, with Chrome saved credentials preferred.
This supersedes repeated per-migration approval requests in earlier slice notes;
concrete scope, compatibility, test/Git/CI gates, recovery and failure stops still
apply. Credential reuse remains authorized. Other production configuration,
external collection/model/image calls and scope expansion retain their distinct
authority boundaries. No SC23 production operation has run.

## Confirmed predecessor coupling

The process SourceAcquisitionGate serializes a complete identity/preparation
operation against the whole report acquisition. Reports already have at most
two internal streams, but the outer gate excludes other accounts' searches.
SC22 discovery and joint source SQL additionally reject cross-operation
discovery activity; removing only the process gate would turn ordinary overlap
into dispatch_unknown, not provide safe concurrency.

The source entry lock order added in SC21 remains policy, owner, trial and
applicable allowance/run; provider I/O occurs after committed short permits.
IGDB token issuance/validation/query/revoke is a necessary bounded lifecycle.
Wikidata and other independent provider work must not inherit its exclusion.
Legacy and new unknown dispatch evidence, token-cleanup uncertainty and exact
operator recovery receipts must remain distinguishable. Local release must
never refund occupied source requests/bytes or assert remote termination.

## Candidate local scheduler

source_scheduler.py now provides a process-owned scheduling core and task-owned
turn scope. JointGameEvidenceService has a candidate per-provider integration;
only explicit offline injection enables it so far. Runtime construction still
uses the SC22 gate. A single event loop grants total and provider capacity
together: at most two active turns, one per provider,
twelve waiting turns and six occupied turns per owner. IDs are UUIDs; counters
retain no request text or response content. As of10:38UTC, owners rotate after
each completed turn; within an owner the oldest provider-eligible turn runs.
An eligible owner with no active turn precedes an owner already executing.
New owners join behind existing owners, without task-type priority. A
provider-blocked turn does not reserve total capacity. This supersedes the
earlier per-turn FIFO candidate, which let a report's queued source burst get
ahead of an independent account's one search.

The revised candidate waits at most90s per turn, further shortened by the
original parent deadline minus the full service allowance.90s allows two
preceding44s lifecycles plus margin; it does not guarantee every full queue
will succeed. Search has one120s deadline and preparation one300s deadline,
shared by subsequent providers/edition steps. The earlier20s/60s wait and41s
search prototype are superseded. Provider HTTP caps, legacy SC22 timing and
report120s acquisition/240s execution remain unchanged. These candidate values
still need whole-path load/SQL/cleanup/frontend coordination, not production
adoption or a conclusion about the30-minute product deadline. The core accepts
no service allowance above44s.
Duplicate active/queued work and nested same-scheduler acquisition, including
child-task inheritance, are rejected before callback invocation.
Each callback runs once; its bounded cleanup unwinds before the local turn is
released. A late value returned after timeout is rejected. No detached timer
reassigns a still-unwinding turn, and no automatic provider retry is introduced.

Durable cross-process fencing, provider quarantine/expiry and quota checks,
SC22-compatible activation and complete protected product wiring remain open.
The11:04UTC checkpoint below adds accurate waiting reasons and report dispatch
fences. The candidate alone does not establish worker-loss, supplier-rate or
database concurrency acceptance.

## Verification ownership and current results

Local focused owners: new scheduling core and its unit tests; subsequent changed
BFF/transport/SQL owners get their relevant regression selections. Material CI
will own complete applicable backend/type/CLI and affected frontend suites.
Isolated PostgreSQL migration, permissions, locks, finite worker-loss cleanup
and Windows browser/resource/PDF checks remain separate from ordinary pytest.

Current local worktree Setup schema2, editable import and interpreter authority
passed; no dependency installation or environment configuration changed.
Focused offline scheduling/gate/report tests:30 passed (22 core,4 legacy gate,
4 candidate report-composition cases). Five-file strict mypy and Ruff lint/format
passed. The10 affected existing report/source/language files also passed191
cases. These event-driven ordering/cancellation tests and tiny deadline
boundaries are not real provider-latency or resource measurements.
They cover independent progress, shared2/one-provider limits, FIFO across all
three purposes, duplicate/owner/global queue caps, cancel after grant before
callback, cleanup holding its own turn, latest-start rejection, service timeout
and late completion, nested acquisition, unknown-error preservation, malformed
budgets and cross-event-loop rejection.

The new report cases run the actual six collectors, projections and synthetic
model composition for two distinct owners through one candidate gate. An event
holds Steam while a third owner's independent Wikidata turn gets service; both
reports finish after release. Separate429/503 cases exclude only the failed
Steam Store stream. Cancellation drains the report's active/waiting turns and
permits a subsequent Steam turn without retry. The report envelope round-trips
through its typed JSON validator. This is not database save/reopen acceptance;
SQL admission is a double, and the third interaction is still a scheduled turn,
not the complete BFF search. Existing191-case regression uses the default legacy
gate and remains applicable after the candidate-only context fix below.

A regression using the real frozen IdentityServiceError found that an async
generator context manager overwrote the original failure with FrozenInstanceError
when assigning its traceback. The explicit task-owned context now preserves the
original exception instance and reason, releases its own local turn and retains
unknown semantics. The reproduced failure and corrected22-core/30-focused pass
are both retained. This was found in the new local candidate, not claimed as a
confirmed production incident root cause.

Retained development failures: first format check identified three multiline
comprehensions; literal corrections preserved behavior. Initial mypy found
typeshed's heterogeneous gather result typed as a tuple versus a list equality;
explicit list conversion preserved the exact expected values. A later added
test name exceeded88 characters and was shortened before rerunning. The final
affected tests/type/lint/format passed. One pre-write import replacement was
rejected because the old literal survived in the new block; no bytes changed,
then a larger unique exact context was used. A second helper insertion was also
rejected before writing by that check and corrected using its preceding context.
Later format/lint checks caught two long lines, three wrapping choices and one
extra final blank line; all were corrected literally. Focused mypy initially
could not resolve three existing integration-test fixture imports; a unit-only
MYPYPATH did not resolve them. A command-local path containing the existing
unit and integration directories resolved the actual modules, after which
strict typing passed without ignores or configuration-file changes. Complete
src/tests typing remains material-CI-owned. A PowerShell brace-path read failed
to parse and a guessed tests/conftest.py read found no file; subsequent literal
reads located the actual backend/conftest.py isolation boundary. No required
failure was waived.

### Candidate BFF search and local dispatch fencing

The October9 follow-up revalidated native fetch/FETCH_HEAD/local main/origin/main/
direct remote and GitHub connector at98629ddc before edits. The same feature
branch now wires the actual BffTrialResearch.search path under explicit candidate
injection. IGDB and Wikidata each acquire one provider lifecycle before starting
their original HTTP execution clock. The shared discovery operation remains
accounted, while candidate request locks exclude only the same provider. The
IGDB turn includes bounded revocation; alias discovery retains the same parent
deadline and original durable key limits. Normal runtime construction still uses
the legacy gate; preparation has not yet been converted or activated.

Local turn context is now bound to the owner, provider and source-step UUID.
TrialIdentityTransport checks it both before the durable permit and immediately
before transport dispatch. Child transport/cleanup tasks can use a live inherited
turn; a closed, expired or different operation's turn cannot authorize a new
request. A successor's same-provider slot does not reactivate an old context.
This is a local fence only; cross-process SQL fencing, lease expiry and unknown
outcome recovery still require the versioned implementation and isolated tests.
No permit/byte allowance refund or remote-termination claim is introduced.

The initial8 search/fence cases plus22 core and4 report cases passed34 tests.
After adding four cancellation-stage cases, the final12 search/fence cases passed.
Nine existing identity/discovery/preparation files passed470 cases; the12 changed
Python files passed strict mypy and Ruff lint/format. The new cases exercise the
actual BFF search, matching, projections and permitted transport wrappers, with
synthetic admission and HTTP doubles. A slow Steam report turn permits search
completion; slow Wikidata still allows IGDB dispatch after the unchanged4s
source-name wait. A30s advance of the injected provider clock while queued proves
execution begins with its full original token cap, not real30s latency evidence.
Cancellation at token/validate/games/revoke retains the provider until cleanup,
then admits the successor without duplicate calls or leaked local occupancy.

The prototype41s aggregate search cap is NOT adopted or fully accepted: reserving
24s for the IGDB lifecycle leaves at most17s for waiting, and therefore cannot
accommodate every normal24s predecessor. Whole-path calibration must coordinate
this bound, queue caps, preparation variants, cleanup and the frontend45s wait
before activation. This known budget gap is not a passed slow-response gate.

Retained follow-up preparation failures: two guessed identity filenames and
Windows literal wildcard paths were absent/invalid; corrected exact paths were
read. A refreshed interpreter preflight initially used the wrong distribution
name; reading pyproject.toml and using game-market-intelligence-agent passed the
same exact editable-authority checks without installation. Several insertion
attempts failed the old-literal-survives-new precondition before writing, then
used distinct surrounding context. Lint/format found line wrapping/import issues;
these were corrected literally. Focused mypy rejected an implicit fixture
re-export; importing its actual module resolved it without ignores. All final
applicable local checks above passed. This remains uncommitted work; no source
slice CI, Git delivery, browser/SQL/resource/PDF or production pass is implied.

## Candidate preparation lifecycle integration

October9 follow-up, still uncommitted from98629ddc. Native fetch/FETCH_HEAD/main/
origin/direct remote and GitHub connector agreed. Actual preparation service and
neutral/native/purchase helpers now forward one explicitly supplied parent
deadline, including additional IGDB bundle/edition verification. Wikidata takes
its turn before the unchanged8s HTTP cap. Steam/OpenCritic/ITAD binding transports
acquire before durable begin and keep the turn through source parsing and owned
transport cleanup. Candidate local service bounds14s/22s preserve their10s/18s
HTTP bounds plus cleanup; these are not an adopted whole-request timing profile.

Binding dispatch checks owner/provider/operation before permit reservation and
again immediately before I/O. Rejected post-permit dispatch still follows
existing finish accounting, without allowance refund or a zero-cost claim.
Waiting cancellation or insufficient remaining execution budget closes the
unused transport without a discovery begin or request. Same-provider successors
wait for cleanup; independent providers may progress within the total bound.

An actual BFF lifecycle test reproduced FrozenInstanceError: Python's generator
context manager tried to change the traceback of immutable IdentityServiceError.
Explicit IdentityDiscoverySession entry/exit preserves the original exception
and existing durable close. No exception dataclass or unknown-token protection
was weakened; this extends the earlier core exception fix to the actual BFF.

Offline evidence: the first86 preparation regressions had56 passes/30 fixture
failures because SimpleNamespace doubles lacked source_gate. Adding the real
legacy gate without changing assertions produced32 passes across the four
affected files. The new lifecycle suite initially passed7 and reproduced the
frozen-exception defect; after correction an affected five-file batch passed42.
Final coverage adds9 preparation cases; the six-file batch including them
passed88. It exercises real Steam/Wikidata preparation, native OpenCritic/ITAD
projection, provider independence, cleanup, waiting cancellation/budget refusal
and post-permit fencing using synthetic HTTP/storage. It is not PostgreSQL or
real latency evidence. Strict mypy and Ruff lint/format passed26 changed Python
files. Earlier search/core/report results retain only their recorded scope.

Other retained preparation/check failures: invalid literal Windows glob reads,
pre-write literal overlap refusals, nine lint/style and three new-test typing
findings, all corrected. Two edit-helper postconditions wrongly required an
empty or already-existing replacement to occur once. Immediate full reads/diffs
confirmed intended bytes. At that checkpoint the helper checked complete
expected contents. This turn re-read the normative exact-edit contract and
restored both old-literal zero/new-literal one assertions in addition to full
expected-content comparison. Unique surrounding context now satisfies all
three checks. No permission, dependency or retry setting changed.

At the preceding checkpoint BffDirectResearchRuntime.prepare_trial still had
the legacy whole-operation entry. The10:38UTC candidate now bypasses that
wrapper only for a scheduled gate and supplies one parent deadline to native,
purchase and ordinary preparation. Production still constructs the legacy
gate; no source concurrency or timing setting was adopted.

## Owner rotation and standard entry evidence, October9 10:38UTC

Three new ordering cases cover a third owner ahead of a finished report's
remaining source burst, an older report receiving service despite a search
burst and later owners, and cancellation removing owner-rotation history.
The initial five-file candidate batch passed50. Formatting and one test
literal-provider typing finding were corrected with unchanged behavior.

Four standard BFF preparation-entry cases use the actual direct/history
builders, source parsing and synthetic storage/HTTP. Independent preparation
continues while report IGDB is held; all steps retain one parent deadline.
Disconnect drains the same operation with no replay. A latest-start rejection
creates neither a discovery run nor a source request.

The first entry batch had49 passes/one test assertion failure: the test assumed
Steam preparation used only one provider turn. Actual preparation also checks
OpenCritic and ITAD. The corrected assertion requires exactly those three
providers, three distinct operation IDs, one shared deadline and one published
scope, preserving the no-replay requirement.

A real elapsed21s hold, with no mocked clock, exercises the actual BFF search
entry and synthetic IGDB/Wikidata transports. Search still waits beyond the
discarded20s candidate cap and41-24=17s latest start, then completes both
providers with exactly token/validate/games/revoke and the unchanged4s token
cap. The final six-file batch passed51. This is one boundary injection, not
an actual supplier distribution, three-user load or resource acceptance.

The affected direct runtime/HTTP/API and private-disconnect regression passed
250 cases. Strict mypy and Ruff lint/format passed31 changed Python files.
Earlier results retain only their recorded scope. Additional bounded reads
used two incorrect guessed filenames; no command altered those absent files.
All verification processes exited; there were no live provider/model calls.

That10:38UTC checkpoint left source-wait presentation, frontend timing and
report transport fences pending; the following checkpoint supersedes those
implementation gaps only. Whole-path acceptance and SC23 remain open.

## Waiting semantics and dispatch fences, October9 11:04UTC

Queue admission refusal and exhausted pre-dispatch waiting now retain separate
source_queue_busy/source_wait_expired reasons in actual identity aggregation,
optional preparation, report outcomes, BFF errors and English/Simplified/
Traditional copy. Ordinary provider timeout/permission/network errors retain
their separate meaning. An unstarted source cannot claim attempts, responses
or start timestamps in either Python or browser validation. Shared publication
copy is ready for PDF; this is not a rendered-PDF acceptance result.

Browser search/prepare response limits now match candidate server120/300s
budgets plus15s for receiving completion, without extending server/session
limits or adding replay. Read/image/product response limits are unchanged.
Report HTTP checks the exact owner/provider/run-stream turn before acquiring a
committed source permit and again before sending. A broken fence hard-stops;
a post-permit refusal finishes the permit without refunding its occupation.
Late inherited child contexts cannot borrow a completed turn.

Focused offline results:38 cases passed for projection/schema/preparation;
56 passed for scheduled report/fences and legacy source/lifecycle regressions.
The final18-case projection suite also covers optional OpenCritic/ITAD wait
refusal through the actual BFF preparation builder while retaining canonical
Steam preparation. These use synthetic storage/HTTP/model responses, not
PostgreSQL, paid calls or persistence/resource acceptance. Frontend five-file
canonical Vitest passed57 with zero matching processes before launch; it covers
three-language regional preparation/error copy, response deadlines, no replay,
old report readability and refusal of invented attempts. TypeScript passed.
Ruff lint/format and strict mypy passed all40 changed/new Python files.

Retained failures:pytest19 had23 passes/15 failures (new tests used the wrong
HTTP error key and fixture tuple arity; frontend outcome enum order drifted).
After correction,pytest20 had36 passes/two new-test failures because strict
Python validation received JSON lists; validating the actual JSON encoding
preserved the semantic assertion andpytest21 passed38. Pytest22 passed56;
23/24 passed18 (the latter adds an explicit result-type assertion). Initial
mypy11 found nullable-message and category-union errors in the new tests;
12/13 passed40 after precise typing. A Ruff invocation resolved untracked
paths relative to backend incorrectly and reported12 missing files; root-based
paths corrected it. Subsequent lint findings were line lengths/import layout,
resolved by exact edits. Bounded read/path mistakes and pre-write literal
refusals changed no target bytes. No failed check is relabelled a pass.

Pending: source lifecycle SQL/global/provider/unknown fencing, predecessor
catalog compatibility and migration/rollback, activation, whole-path load,
report acquisition budget, cleanup and protected browser/PDF/resource gates.
Runtime construction still uses SC22; no material Git/CI delivery or production
adoption is claimed. No source/model/image requests ran in this checkpoint.

## Durable queue checkpoint, October9 11:21UTC

Native fetch/FETCH_HEAD/local main/origin/direct remote and GitHub again agreed
on98629ddc. The existing candidate branch and dirty files were retained.

The candidate source_schedule_schema now adds a durable queue with total2,
provider1, waiting12, owner6, fixed provider lifecycles14–44s, maximum90s wait
and a latest start that reserves the complete lifecycle. Requests are bound to
owner, operation, provider, step, purpose, session, credential and policy.
Duplicate request IDs or replacement IDs for the same operation/provider/step
cannot reset a ticket. SQL rotates owners after service; eligible idle owners
precede already-active owners. New arrivals do not overtake queued owners.

Its short lock order is policy, current owner, then source control. Under that
control lock it updates only queue/rotation rows; it acquires no foreign owner,
trial, allowance or model lock. Expiration retains terminal queue evidence,
releases execution capacity and leaves all old tables and source occupations
unchanged. This proves neither remote termination nor successful token cleanup.
Authenticated principals have command access, no raw queue-table access.

The new source_schedule_pg verifier bootstraps a fresh labelled PostgreSQL18.6,
admits exact SC22, checks installation rollback and executes restricted SQL
with the existing three synthetic session proofs. Run3/cluster979f8fde3845
passed six groups: simultaneous same-provider claims and global2; owner
rotation under later arrivals; twelve-waiting/six-owner bounds; duplicate,
changed-session/cross-owner and insufficient-budget rejection; expired-worker
release while that owner's row is independently locked; and table ACL/final
zero waiting/running occupations. All predecessor data was unchanged.
Expiry is an explicit timestamp boundary simulation, not real slow-provider
latency. HTTP/provider/model/image calls and production SQL were zero.
Evidence is retained in task-external source-pg-3/source-queue.json and its log.

Retained failures:run1 rolled back a SQL CASE condition syntax error; parentheses
corrected that expression. Run2 passed installation rollback but its extra
to_regclass read failed because the migration login lacks direct schema usage.
The verifier now checks pg_class/pg_namespace without widening permissions;
run3 passed. Initial Ruff findings were line lengths/wrapping, corrected by
literal edits. A noncanonical mypy invocation incorrectly included the untyped
verification-tools graph and reported2063 errors in107 files. That invocation
is failed, not a type pass. The unchanged canonical type scope is src/tests,
confirmed in pyproject/CI; focused typing of the new production schema module
passed. Ruff lint/format passed all three new files. The final verifier edit
after run3 changes formatting only. All three synthetic clusters are stopped
and retained; no interfering verifier process remains.

This checkpoint is queue preparation, not an SC23 migration or product adoption.
Parent/source permit binding, dispatch-time clocks, old-unknown classification,
the async runtime adapter, exact successor catalog/migration, integrated
load/reads/PDF/browser evidence and material Git/CI remain required. Runtime
still constructs the legacy SC22 source gate. No delivery or production change
is claimed.

## Parent fences and async composition, October9 UTC

The bound queue validates the existing logical parent, exact owner/session/
credential and absolute source deadline before enter/claim. Each permit also
requires its active provider/step turn and live parent. Search120s,
preparation300s, report120s source acquisition and the existing session bound
are ceilings; queueing cannot reset them. Fresh service begins at grant rather
than consuming the old discovery20s clock while waiting. IGDB's last4s remain
cleanup-only; no request/byte cap or source permission is widened.

The successor permit bodies retain old unknown-operation exclusions pending
their provider-scoped replacement. Guarding the base joint body covers both
trial and nontrial dispatches, but report positive-path native cases remain.
Parent/dispatch helpers are private to function owners. Installation rollback
restores the exact three prior function definitions and all predecessor rows.

Native PostgreSQL run7 passed six durable queue groups plus six binding groups:
restricted discovery permits after a60s-old parent; missing/wrong owner,
session, operation or turn rejection; cleanup-only tail; expired-worker
rejection after capacity reuse; closed-parent rejection with exact-turn cleanup;
and helper ACL/exact occupied requests and bytes/final zero active or waiting.
These are synthetic boundary clocks, not measured supplier latency. The
predecessor snapshot has no seeded legacy-unknown scenario; the group name
alone must not be read as that acceptance.

The async adapter waits without a local execution slot, connection or worker.
Short UoW commands use the existing owned BFF worker executor. Cancellation
drains an in-flight commit before cancelling its ticket; a known duplicate
never cancels the original ticket. The local deadline conservatively subtracts
SQL round-trip time. Inherited contexts expire with their owning scope.
Source repositories bind the current turn only for dispatch actions.

Run8 also passed actual async worker/UoW/SQL composition: four synthetic IGDB
permit/observation stages, exact541696-byte/four-request occupation, parent close,
queue finish and zero remaining execution capacity. Supplier HTTP was zero.
This is adapter acceptance, not full BFF search/report acceptance. Task-external
source-pg-7/8 JSON and logs remain; all eight task clusters are stopped, retained.

Preparation now records its logical parent before queueing so durable validation
can succeed. Refused/cancelled waiting closes a known-admitted parent without
a permit or HTTP. This supersedes the earlier candidate's no-parent-before-wait
assertion while retaining zero collection.

Pytest25 passed43 scheduler/legacy-gate cases. Pytest26 passed53 with one stale
preparation assertion expecting no parent; the corrected exact begin/close/
no-HTTP assertion and unchanged seven-file batch passed54 in pytest27.
Strict typing passed new adapters/repositories and affected identity/preparation/
report paths/tests. Inspected new/affected files passed Ruff lint/format.
Complete material CI has not run.

Retained failures:run4 used to_regprocedure, requiring schema usage the migration
login lacks; pg_proc/pg_namespace lookup corrected it without any permission
grant. Run5 expected an existing trial. Run6 copied zero trial rows and hit a
source FK failure. The bootstrap has no business trial fixtures, so run7 builds
a complete explicit synthetic scope. Earlier narration that these were only
closed trials was incorrect. Initial lint found wrapping; typing found a
string/Literal mismatch and a test's inferred string, corrected explicitly.
Pre-write literal refusals and unsuccessful guessed-path/Windows-glob reads
changed no bytes. No failed result is relabelled passed.

Still required: provider-scoped unknown handling, report SQL cases, full parent
entry integration, SC23 catalog/migration and compatible activation, report
budget, protected browser/PDF/save/reopen and resource gates, Git/CI.
Production remains SC22; the original Goal is active.

## Provider-scoped uncertainty, October9 UTC

The candidate now records discovery parents before dispatch and applies the old
uncertainty protection to the provider actually requested. Same-provider
unfinished requests remain denied. Legacy open/failed parents with permits still
block that provider unless covered by their existing exact recovery receipt.
Fenced terminal provider turns require observed responses and, for IGDB, observed
token cleanup before a partial parent can cease blocking that provider. No old
permit, failure flag, recovery receipt, occupied request or byte is erased.

Native run12 passed the prior six queue/six binding/one async composition groups
and six seeded uncertainty groups: no-dispatch failed parents; unfinished and
completed-but-unobserved legacy tokens; same-parent independent provider permits;
partial failure isolation; expired executor capacity reuse with retained unknown
requests; private helper ACLs, exact occupations and zero active/waiting turns.
Exact accepted-receipt behavior uses a seeded synthetic receipt, not a new
operator recovery decision or production settlement. Candidate installation
rollback restores both exact predecessor functions and all data.

Run9 stopped before mutation because the joint predecessor literal omitted the
SC22 recovery-receipt clause; the actual restricted database definition supplied
the correction. Run10's fixture exceeded its finite eight-day bound by one
microsecond because it used separate wall-clock calls; statement time now binds
the fixture. Run11 hit the existing single-open-trial index. Independent cases
now explicitly close only this verifier's named finite trial before creating the
next, retaining all evidence and occupations. These fixture corrections do not
change runtime constraints. Runs9–12 and their logs are retained; their task
clusters are stopped. Small literal-anchor refusals changed no bytes; lint
wrapping was corrected. Ruff and strict typing passed the new runtime helper.

This closes the seeded discovery uncertainty gap only. Native report dispatch,
full protected product composition, catalog/migration, browser/resource/PDF and
Git/CI gates remain pending. Production stays SC22 with the legacy gate.

## SC23 migration and runtime composition, October9 UTC

The r6ss0054 candidate installs three source-schedule tables and four restricted
functions, binds dispatch to an exact durable turn and preserves predecessor
business rows. Observed full fingerprint:
d61749f61c1de671a23d7764d7cf2bc51bb0fc326914a58a2b80d584bc9fed9c.
The source projection has3 tables/21 columns/46 constraints/7 indexes/6 policies.
Only source_turn_command is executable by authenticated runtime; helpers remain
private, with forced RLS and no direct authenticated table access.

SC22 retains its original gate. Exact SC23 admission constructs the durable
scheduler in BffApplicationResources and shares it with search, preparation and
report builders. Password, recovery, cost, image, operator and application
catalogue consumers recognize the exact successor. Bounded runtime inventories
add only the three tables/four functions; drift still fails closed.

Native run20 passed SC22/SC23 profiles and actual resource-graph startup,
migration rollback followed by SC22 restart, predecessor-data equality, and five
rollback-isolated drift rejections: direct table read, public helper execution,
disabled RLS, extra column and helper search path. Native report paths with and
without trial linkage passed exact request/byte occupation and close accounting.
Missing and wrong-provider turns were rejected through JointStop with the exact
SQLSTATE/P0001 and underlying source-dispatch reason verified. Source/model
occupancy ended at zero. Supplier HTTP and model requests were zero.

This supersedes earlier migration/catalogue/report-permit gaps only. Complete
protected product, browser, timing and resource gates remain open. Root270s
includes source work; internal report acquisition remains120s/execution240s.
A turn's90s is a ceiling shortened by parent time minus full service allowance,
not an additional90s entitlement. Do not extend sources independently of the
root/model lease. Whole-path tests must prove accurate missing-source outcomes
and retained valid results at the boundary. Product30/session60 decisions remain
later work.

Retained native failures: run13 correctly rejected ad-hoc changed SC22 catalogue;
run14 caught a wrong discovery table in the migration precheck; run16 caught
missing successor entries in bounded runtime inventories. Run15 passed migration
preparation. Run17 passed startup and one report, then correctly rejected a
second overlapping synthetic grant. Reusing the same finite grant fixed that
fixture; run18 passed both report paths. Run19 passed all five drift cases but
expected raw DBAPIError instead of sanitized JointStop. The corrected test keeps
the exact SQL cause assertion; run20 passed. All task clusters1-20 are stopped
and retained with logs/receipts.

Pytest28:115 passed/3 failed on stale metadata-bound73 expectations. Three new
tables require76, retaining the overflow sentinel; the corrected affected file
passed59 in pytest29. Focused strict typing passed seven catalogue/resource
owners after making TABLES an explicit export. All78 then changed/new Python
files passed Ruff lint/format. Complete material CI has not run. Exact-edit
precondition refusals changed no bytes; one empty deletion's helper readback
failed after the intended redundant import removal, and immediate readback/full
diff confirmed the exact scope. Failed guessed-path/glob reads and initial
formatting failures remain recorded. A source-schedule mode now exercises the
existing protected five-stage product verifier.

## Protected product and resource follow-up, October9 UTC

Native run21 passed the existing five-stage protected ASGI product verifier
against SC23 and the actual application-created durable source gate. Two roots
cover success and an injected translation-correspondence rejection, preserving
the original/strategy and the partial state. Two language extensions, strategy
extension and consumed-continuation child completed with immutable originals,
saved reopen, owner isolation and idempotent replay without new model/source
dispatch. All eight source turns finished (prepare2/report6); fee/model local
occupancy drained. The fixture has IGDB/ITAD evidence, not six available sources.

Protected saved-content PDF exports passed byte signature, strategy digest,
searchable text, annotations and cross-owner denial: root en/zh-CN/zh-TW and
child zh-CN,18 pages each,194129/272722/283129/273230 bytes respectively.
Their exact hashes/receipts are retained in source-pg-21/product-pipeline.json.
This establishes endpoint/persistence behavior, not browser download or visual
page acceptance. Expected injected translation/partial-completion exceptions
are in the successful verifier log; no real provider call occurred.

Native resource run22 stopped during the added actual search, before load:
SQL reported "Trial discovery permission unavailable." The reused product
fixture had only IGDB/ITAD allowances, not Wikidata. Its IGDB lifecycle finished
with exact4 requests/541696 occupied bytes; Wikidata dispatched none and its
turn cancelled. The fixture now explicitly grants finite synthetic Wikidata
discovery permission only when that search case is selected. No runtime
permission checks or production grants changed. Runs21/22 clusters are stopped,
retained. Corrected run23 passed all three waves under the unchanged resource
limits:9 complete products/45 synthetic model responses and30 finished source
turns (search6/prepare6/report18), model overlap2 and zero held/active/waiting/
ready counts at the end. Wave times were50.284/48.289/50.265s, total162.206s;
peak aggregate committed memory329.30MiB, saved-read P95 886.16ms, maximum
read during PDF527.99ms, maximum PDF6633.42ms, idle growth24.44MiB. The Windows
job capped0.5CPU/512MiB before startup and included the ASGI driver/fixtures;
PostgreSQL/controller were excluded. The injected1s model responses do not
represent a real provider distribution or hosted capacity. All three owners'
searches ran before the report waves; slow-source interactive overlap remains
open. The task cluster is stopped and its receipts/logs are retained.

Expanded local six-collector tests now cover each of the six streams through
slow response followed by success,429 and503. Two reports and a third owner's
independent provider progress under shared total2/provider1 limits; both report
results validate and all local turns drain. Together with waiting-reason
projection, pytest30 passed37 cases. These event-held synthetic cases do not
establish elapsed-provider latency, native multi-owner source fairness or
resource capacity.

## Remaining product and resource acceptance

Before integrated acceptance, fix the exact workload and injection schedule:
three owners, two concurrent report source lifecycles, a third interactive
search/preparation and continuing later interactive arrivals; inject bounded
slow response, timeout,429 and failure independently in each provider family.
Verify older reports and interactions both receive service, duplicate/full
queue failures dispatch nothing, and same-provider/global maxima hold.
Exercise cancellation/grant races, worker loss, late completion and old/new
durable unknown records without quota refund or stale dispatch.

Retain the existing0.5CPU/512MiB Windows aggregate job scope (PostgreSQL and
controller excluded), peak commit<=384MiB, saved-read P95<=2s, read during
PDF<=2s, PDF<=10s and three-wave idle growth<=32MiB where still applicable.
The existing nine-product/45-response capacity workload remains a regression,
not a new real-model distribution. Fix search/preparation start/completion
thresholds from actual integrated provider lifecycles before measurement;
the full deadline must include their scheduling and cleanup, not just HTTP.
Record service order, wait/execution durations, reads/Evidence/saved images/PDF,
resource peak, stop reasons and final zero local occupancy. Report load-related
rejections explicitly rather than widening caps or weakening acceptance.

The run21 root en/zh-CN/zh-TW PDFs were rendered through Poppler26.07.0 into
54 page PNGs. Every page was visually inspected via nine contact sheets; no
clipping, overlap or missing Chinese glyphs was observed. Page PNG signatures,
IHDR dimensions and hashes are retained in rendered/png-inventory.json. The
viewer downscaled contact sheets from2160x2060 to1610x1536; this is visual
layout review, not a claim of original-resolution screenshot capture. Synthetic
translation prefixes and preserved English originals are deliberate fixtures;
this does not establish real translation quality, artwork or B chart acceptance.
No browser download has yet been verified. The first Poppler command failed
before rendering because its filename argument was split; corrected literal
argument construction produced all54 pages. One contact-sheet orchestration
reference failed before any shell execution and was corrected.

Focused strict typing of the37-case test pair passed after correcting MYPYPATH
to include src alongside tests/unit and tests/integration. The preceding
256 import-untyped errors were caused by that incomplete check invocation,
not resolved by exclusions or weakened types. Later broad entry-file reads
truncated and two guessed fixture paths were absent; no bytes changed.

## Integrated six-source overlap and completion-clock correction

Runs24-27 retain their failures. Run24 stopped because the synthetic Wikidata
identity lacked its explicit video-game P31 statement. Run25 reached saved root
publication but its strategic plan still granted only the old IGDB/ITAD fixture
streams. Both were fixture defects; the verifier now supplies the correct
fictional identity and finite grants for exactly its requested six streams.
No runtime identity or permission check was weakened.

Run26 completed all five model stages in both roots, but one final product
completion failed with "Successful result lacks complete bound stages." Saved
originals and settled usage survived. The completion adapter minted its result
timestamp from the application clock while the journal dated closure with the
database clock. A host time ahead of that closure can fail the retained ordering
guard. The adapter now dates verified saved content using the journal's database
clock inside the existing ordered final transaction, after recapturing and
comparing the original snapshot. New native-language receipts use the same
clock. Existing receipt, owner, hash, stage, expiry, rollback and saved-content
checks remain. This finding is local acceptance evidence, not a claim about
an earlier production incident.

Run27 then completed and saved both roots, but post-verification read the
nonexistent SourceOutcome.status field; the corrected assertion uses the
formal disposition field. Run28 passed the entire protected ASGI scenario:
two concurrent six-source/five-stage reports, three later third-owner searches,
then that owner's preparation. A Steam review lifecycle held four synthetic
responses for3.2s each; its native turn lasted13.287938s. Searches completed in
2.198261/1.383349/1.290855s and preparation in1.997795s. These met the predefined
search<10s/preparation<40s bounds; independent search finished before the slow
Steam lifecycle. Both reports finished, their exact saved JSON and strategy
reopened, idempotent replay made no new calls, and another owner was denied.
All30 source turns finished (12prepare/12report/6search); maximum provider
wait16.995441s, total simultaneous wire requests2, no provider overlap and
held/model/queue occupancy zero at completion. No production SQL or real
provider calls occurred. This run has no resource cap; run23 remains the
separate0.5CPU/512MiB synthetic resource evidence.

A deterministic native regression now freezes the journal clock after original
publication while validation executes later on the host. It requires valid
completion with that authoritative time and refuses a receipt even1microsecond
in the future without writes. Native run29 passed on SC21 with the existing
completion, save/reopen, idempotence, cleanup, lock-order and timeout-recovery
cases. Focused source typing passed again with the required fresh external cache.
The preceding default-cache invocation remains recorded as an excluded final gate.
This database-clock correction needs no schema upgrade; SC21 execution and
SC22/SC23 startup evidence establish predecessor compatibility.

The browser fixture uses existing production components and guarded synthetic
transport to expose the two new source reasons in search and preparation.
Initial Vite startup warned that its broad dependency scan failed; the approved
target page nevertheless rendered. The captured startup output was truncated,
so that warning's exact cause remains unconfirmed. A separate old fixture still
imports the removed StrategyResearch component; do not claim its acceptance.

## Browser acceptance and saved-read load gap

The user confirmed this slice's actual Chrome page at200% on October9. The agent
then tested that same page; CSS widths did not substitute for zoom evidence.
The initial English long waiting labels squeezed provider names into mid-word
breaks. A two-column source row now preserves a minimum readable provider width.
English, Simplified and Traditional Chinese pass320/390/640 CSS-pixel reflow
without horizontal overflow; these are separately labelled proxy/mobile checks.
The unchanged real200% Chrome page passes all three languages, keyboard
selection/cancellation, search-button focus return and preparation-heading focus
after verification. Generate remains enabled with four eligible streams and two
explicit not-started reasons; Tab advances to the optional Steam disclosure.
Both search refusal reasons are local, translated and bounded; the guarded
fixture logs only session/reports/search, never a research or model operation.

Vite hot reload of the fixture entry produced duplicate React root/removeChild
errors. A deliberate clean reload, followed by the full relevant interaction,
had no new console error or warning. Earlier errors and the one initial search
which was not dispatched in that disturbed page are not counted as passes.
JPEG screenshots were captured through Chrome, persisted and signature/hash
checked; user-authorized JPEG fallback is used, never relabelled PNG. Clean
screenshots, reflow measurements and search reason records remain under the
task temporary root as source-clean-chrome.json, source-fixed-reflow.json and
source-search-errors.json. The affected four frontend files passed24 tests with
the mandatory process preflight; frontend typecheck passed after the CSS/copy
fix. The stale preparation one-minute promise now accurately explains source
and model capacity waiting and validated saving in all three languages.

Run30 added native saved-body/Evidence/artwork/PDF reads during slow acquisition.
It stopped before load because the seeded historical report had no matching
discovery manifest or saved-image grant. The corrected fixture explicitly adopts
one finite synthetic durable grant with one Web and one PDF preparation, using
the existing operator interface and exact original digest; runtime checks remain.
Run31 populated that grant successfully, then a simultaneous saved thumbnail
returned503 service_unavailable. Run32 preserved the failure and isolated its cause:
SQLSTATE42883, absent read_saved_report_image function in this fresh test database.
The fixture had omitted the separately adopted additive saved-reader capability;
this was not evidence of a source-lock deadlock. The corrected fixture installs
and verifies that exact capability through the restricted migration role before
SC22/23, then verifies it survives both migrations. Runs30-32 and stopped clusters
remain retained. No production function or permission was changed for this fix.

Run33 passed the unchanged load and thresholds: three body/Evidence reads were
196.07-217.14ms, six full/thumbnail saved-image reads877.03-1243.24ms; PDF plus all
parallel reads completed in5697.50ms. Exact body/Evidence, cache/claims and provider
image-call counts were unchanged; foreign image access returned404. The268856-byte
vector/text PDF SHA256 is efa425fe3a5b5bd7333cc70d961aee6b1d5ccdb6f79f66b503266c6f1cecf88f.
Both six-source/five-stage reports saved and reopened; replay caused no dispatch,
all30 source turns finished and model/source occupancy returned to zero. Searches
completed in1.591206/4.194348/0.884875s and preparation in2.405833s while the delayed
Steam turn took13.193999s. Peak wire concurrency remained2. This is an uncapped
host/native SC23 ASGI synthetic delay test, not hosted capacity or live sources.
Thresholds remain reads<2s and PDF<10s; they were not relaxed.

Several exact insertion anchors were rejected before writes because the old
literal would survive the replacement. Corrected straddling anchors passed the
same count/read-back checks. Incomplete intermediate fixture edits and import
formatting failed local lint before correction; final affected fixture lint and
format checks passed. No dependency, production or real-provider operation ran.

### Native download and historical-original correction, October9 14:00-14:23 UTC

Run34 completed the actual SC23 protected ASGI workload and browser hold, then
exited0 with unchanged model/source dispatch counts and zero final occupancy.
Its new root was opened in the production React Library/reader through a
loopback-only, synthetic-session bridge. A Simplified Chinese PDF request
returned200,437652 bytes and SHA256
b133284b1f74bc2da7cbc08a800e3bdb81a8dcdb05fc94f5700bb7d2d775fa5e.
The native Windows Downloads Known Folder was resolved and recorded locally.
The new GameMarketLens-Clockwork Orchard-简体中文-2026-10-09.pdf was absent from
the before-inventory and matched those exact bytes/hash. The integration's
download-event wait timed out after20s; independent filesystem proof confirmed
the completed download, so it was not repeated just to satisfy the callback.
pypdf found31 pages,34028 searchable characters and retained strategic text.
This HTTP fixture proves neither production TLS nor native browser cookies.
The separate source page's user-confirmed200% does not certify this PDF tab.

Opening an untagged historical original exposed a real reader gap: no selected
language version meant the primary PDF button stayed disabled, although the
canonical original and explicit no-analysis response were available. The reader
now enables a clearly named Download original PDF after the automatic saved
language read proves not_generated/not_requested for an untagged original.
Failed, pending or unconfirmed language reads cannot use this fallback. Strategy
read/revision validation still runs; existing analysis is included or export is
blocked. No extra confirmation card, model request or manual preflight is added.

Six new export cases cover English/Simplified/Traditional interface copy with and
without saved analysis; a seventh preserves the unavailable-language guard.
The initial two-file batch passed34/failed6: two mock assertions forgot the
existing read=saved image POST; four expected the interface language although
untagged originals default to English. Updating the fixture to the actual
read-only paths, without weakening security assertions, produced17/17 passes in
reportOwnedStrategy.test.tsx. The unchanged ReportLanguage.test.tsx23 cases
already passed. Full app and separate PDF-fixture TypeScript checks passed.

After more than ten minutes, run34's refreshed session returned503. Its setup
used a finite password observation at issuance but deliberately denied all later
Management transport, so a long browser hold lacked the required offline
revalidation profile. Run35 supplies the exact same fictional profile responder
used at issuance; no production authentication rule or observation duration is
changed. The bridge also forwards only action=read confirmation requests and
records structured error codes. A known-no-image response has its real finite
meaning. Previously unsupported fixture routes are not production incidents.
Run35 refreshed successfully after the initial ten-minute observation and
exited0 after the bounded browser hold. Its final assertion compares model
observations, synthetic provider events and counters before/after browser work;
they were unchanged and final local occupancy was zero. Both reports completed
six streams and five settled stages. The stopped run35 cluster is retained.

The historical Orchard Relay original downloaded through the primary button,
without a language or strategy query override: HTTP200,268872 bytes, SHA256
e477198368618430addf001549fc130e19d3827d6801f4e7f4f57fd95f97cf6a.
Known-Folder before/after inventory proves a new native file with identical
bytes. It has12 pages,15614 searchable characters and3 saved image objects.
The original has no saved analysis; original facts and images remain present.
No model or live source request was introduced by download or state recovery.

### Corrected zoom and desktop acceptance, October9 14:29-14:35 UTC

The user corrected the prior PDF200% setting. That earlier zoom conclusion is
withdrawn; download/hash proof remains valid. The user then explicitly confirmed
the current PDF tab's Chrome menu at200%. Agent in-page rechecks covered English,
Simplified and Traditional layout, primary PDF focus, Evidence opening,
scrollable dialog and Escape focus return. No page horizontal overflow occurred:
innerWidth768, document scrollWidth760. These measurements support layout, not
independent proof of browser zoom. No automation changed the user's zoom.

The user separately confirmed both existing source and PDF tabs at100%. The
normal desktop viewport was1536 CSS pixels, document scrollWidth1521. All three
interface languages retained the PDF button and separate source exclusion
reasons. The Evidence dialog closed to its invoking button at100%. Source
preparation kept four matched streams and two distinct not-started reasons;
no report/model-generation action was used. Source and PDF consoles had no
warnings/errors during the checks. Two initial synthetic searches used names
different from the fixture's exact requested_name and safely failed binding;
the exact Synthetic Lantern query and preparation subsequently passed.

Independent IAB PDF reflow at320/390/640 CSS pixels had document widths305/375/625,
an enabled44-pixel-high original-PDF button and keyboard focus at each width.
Temporary viewport overrides were reset. Existing source reflow and source200%
records above remain separate; none is relabelled as desktop100%.

Screenshot bytes are JPEG FFD8FF, as permitted by the user. Immediate captures
after language switching sometimes showed a stale/intermediate frame; those
are retained as capture failures and excluded from final visual evidence.
Stable captures were taken after fresh DOM confirmation. Selected SHA256:
- corrected PDF200% CN:
  8e0a057c263a71eb18bdb702621a6792c352e87f14d6af643ce7ea3ba5303596;
- corrected PDF200% TW:
  802e3331e19beacfb11009a14573a84175e9049b75527f13d97c3bada7c826a0;
- corrected PDF200% Evidence:
  e75967e2292088b8734f536da93f2e810489f355c73fb38b189ce4d20711d8e4;
- PDF100% EN/CN/TW:
  6ad2f83b799cbd734ad2c77eb1cf2583756fbf0430d2c37d2b923d7229c9aad0 /
  6208c030540bf7a089edf4f5a6ba2b3ee9495bbe2e90e369c0cd69a8a9ed90ce /
  e93ec7b17f38618bddc385031620690b0f62ca2f6f0cf75b3e3a0570c70af3fe;
- source100% status:
  c626ee508a9c5c63a5f90615d97f1bac88eb19f17d9441fb9f05d546157697d2.

The browser scope is the actual React protected reader and synthetic local
session/SC23 data bridge, with existing-history reads and native downloads.
Excluded fixture cards have no allowlisted bridge routes and are not product
image-failure evidence. This does not replace live TLS/cookie/source acceptance.
The updated Goal is adopted without a new Goal or a completion claim.
The exact12-page historical native PDF was additionally rendered with Poppler:
all12 native PNGs passed signature/IHDR/CRC/decode checks at662x936 pixels.
Three four-page contact sheets were visually reviewed for cover/artwork,
chapter boundaries, prices, limitations, Evidence and provenance. No clipping
or collision was found; searchable text/vector content remains in the PDF.
Earlier54 rendered pages retain their dated three-language coverage.

## Concrete SC23 adoption and recovery checklist

Status: prepared scope, not an executed production receipt. Repository work and
subsequent necessary migrations are authorized by the user's October9 instruction;
normal gates and stop conditions remain. No live source/model/image test is
included. Final material SHA, actual CI, current production/backup facts and
execution timestamps must be filled from independent observations, never guessed.

1. Reconcile native fetch/FETCH_HEAD/local main/origin/main/direct remote and
   GitHub connector at the material SHA. Complete the applicable material CI
   before adoption. Re-read current production schema, exact catalog and Render
   deployment; dated SC22 facts are not substitutes for this precheck.
2. Deploy the tested dual-SC22/SC23 code through normal Render ordering first.
   SC22 must still select its original source gate and admit all existing
   cost/password/image/recovery catalogs. Do not automatically migrate on boot.
   Before database commit, the known previous SC22 artifact remains a valid
   application rollback. Preserve the USD7 plan and two model slots.
3. Record the current usable backup/PITR recovery point and exact original
   admission settings. Close new research admission through the existing
   operator interface, allow already-owned work to reach a safe terminal state,
   and confirm no active model/queue work, recent open discovery parent or live
   joint run. Short-pause the existing service before changing dispatch semantics.
   If draining or a required precheck fails, stop without forcing old tasks closed.
4. With the existing migration role, run only r4qw0053→r6ss0054 in one transaction.
   Its exact predecessor admission,3s lock timeout,10s statement timeout and
   quiescence guard remain unchanged. Do not alter source quotas, grants,
   request/byte occupations, model limits, unknown fees or account policy.
5. Before commit verify the SC23 marker, expected catalog fingerprint above,
   three new tables/four functions, forced RLS, intended execute grants and no
   direct authenticated table access. Verify predecessor business rows and
   fees/occupancy against pre-adoption values without reading report text.
   On transaction failure, rollback and independently verify unchanged SC22;
   no automatic migration retry or database downgrade.
6. After commit perform independent fresh-connection catalog/ACL/version readback.
   Restart only the compatible material artifact, verify startup and restored
   service health, restore the exact previous admission setting and independently
   read it back. A pre-SC23 binary is not a valid post-commit rollback. If a
   post-commit gate fails, keep new research closed and use a reviewed SC23-
   compatible forward fix; preserve the database and all unknown-state evidence.
7. With the existing authorized account login, reopen an existing report and
   its Evidence/saved artwork and verify the affected PDF control/read behavior.
   Do not repeat the three-account paid-generation baseline. Source-scheduler
   activation is proven by startup/catalog and offline protected-path evidence;
   actual new provider requests need their own bounded live authorization.
8. Record material/status commits, actual CI/deployment, backup/prechecks,
   transaction/independent readback, restored settings, read-only acceptance and
   any unexecuted scope separately. No production completion claim until then.

## October9 material CI correction and saved-image latency investigation

Material05720a9b6f0251093d62c601bc3fd2aca1d04bd9 was FF-pushed.
CI37946763368/job113874922077 failed:11 failures,12362 passed and two
existing skips in408.97s. Formatting/lint and complete Linux/win32 typing
passed; CLI/frontend/extension steps did not execute after the backend failure.
Ten failures were exact migration-head/count expectations still fixed toSC22;
the remaining architecture assertion found storage importing services.
The correction addsSC23/54 revisions while preserving historical hashes and
every linear-edge assertion, and moves shared source values/context into
source_scheduling.py. Storage now consumes neutral values; existing scheduler
imports remain compatible. No runtime deadline, permission or quota is relaxed.

Local affected14-module pytest completed exit0, covering the eleven previously
failing modules and local/durable/source-gate cases. Four changed production
modules passed focused win32 typing;14 changed files passed Ruff/format.
The first supplementary interpreter probe used an incorrect distribution name
and stopped atPackageNotFoundError; the actual pyproject distribution name
then passed exact interpreter/editable/current-root/site isolation checks.
No dependencies or environment settings were changed. Intermediate Ruff import/
line-layout failures were corrected by exact edits, not automatic reformatting.

Native attempt36 used a fresh labelled PostgreSQL18.6 container and unchanged
source/read thresholds. Search completed in2.250/2.869/2.178s and preparation
in2.435s. Saved body/Evidence reads completed in0.298/0.511/0.309s, but the
third saved hero/thumbnail reads took2.115/2.175s, exceeding the asserted2s
bound although both returned200. This is a failed performance gate, not a
source identity failure or a passing whole-product run. Original logs and
saved-read-attempts.json are retained under the task's source-pg-36 evidence.
Its isolated container is stopped and retained. No production SQL or provider/
model request occurred. Before another acceptance attempt, the native verifier
now attaches the existing content-free request/visual timing observer, capped
at5000 records and written on failure as well as success. Thresholds, workload,
assertions, worker limits and retries are unchanged. Cause remains under
investigation; a later successful run alone will not erase this failure.

Render still showedde614097 Live before correction; production remainsSC22.
A new full workflow_dispatch is required after the correction, because a
backend-only push would not supply the unexecuted frontend/extension acceptance.
Deployment and migration remain blocked until these required gates pass.

Attempts37 and39 also exceeded the unchanged2s image target:3.329/3.350s and
3.491/3.527s respectively. Attempt38 passed the original workload, including
both complete five-stage products and zero final occupancy, but that incidental
pass does not resolve the intermittent failure. All four isolated containers
are retained stopped. These runs are offline synthetic measurements, not
production capacity or a confirmed production root cause.

Attempt38's component measurements exposed duplicate original reads within
each saved-image request. The correction retains a fully validated immutable
snapshot only inside that request; each read still opens a fresh authenticated
transaction, compares all original fields/owner/artifacts, and checks current
image permission. Denial, failure, close or new load discards the witness.
No connection, cross-request content cache or authority is retained.
The image/snapshot/cache unit selection passed45 tests; the new witness plus
protected image HTTP selection passed35 (overlapping) tests. Three production
modules passed win32 typing. A first focused test typing invocation reported
three unavailable sibling test-module imports and two new test typing errors;
the latter were corrected. Complete CI typing remains required.

Attempt39 proves this reduction alone does not close the timing failure.
Its two image requests used one original capture each; decode took75/91ms,
selection27/30ms, but preparation began after1057/2278ms and one database
execute took1129ms. Diagnostics now also record slow caller locations and
connection timing, plus bounded lock metadata in the isolated database.
They retain no SQL parameters, query text, report bodies or credentials.
Attempt40 passed both five-stage products/30 completed source turns and zero
final occupancy. Body/Evidence reads took0.194/0.254/0.337s; saved hero/thumbnail
pairs took0.868/0.884,1.082/1.225 and1.773/1.791s. Its849 lock samples included
37 waits, maximum141ms; maximum observed connection acquisition was133ms.
It does not establish stability or explain every earlier delay.

The subsequent capture correction combines the initial original/cache capture
in one fresh authenticated transaction, rolls back and closes before full
detached validation, and retains the independent final authorized recheck.
Its affected68-test selection passed, with two further rollback/close-failure
cases subsequently added and passed. Attempt41 still FAILED: third-round
body/Evidence3.962s, hero5.310s, thumbnail5.338s. Earlier reads were within2s.
The515 database samples recorded31 waits, maximum779ms, with no observer error;
this is not evidence of a deadlock. All these containers are retained stopped.

Slow caller evidence revealed synchronous verifier-owned source-turn SELECTs
executing directly inside the ASGI event loop: two measured calls took1109.896ms
and858.576ms. This observer contaminated the concurrency measurement; it is not
a confirmed production defect or a complete explanation for all delay.
The same query now runs through asyncio.to_thread, closes its connection and
still validates owner/provider/running state before the synthetic response.
Five dedicated tests prove the loop continues while that query blocks and
wrong owner/provider/state/database errors cannot dispatch a response.
Together with the14 image witness cases,19 tests passed in2.92s. Targeted Ruff
and format checks passed. Attempt42 FAILED: first hero2.860s although body0.210s
and thumbnail1.116s passed. Its837 samples included22 wait records, maximum
957ms. The fixture correction alone does not resolve the product timing gate.

Attempt43 passed both five-stage products/30 turns/zero occupancy. Body reads
were0.248/0.460/0.211s; hero1.159/1.309/1.017s; thumbnail0.879/1.362/1.040s;
PDF5.108s/268861 bytes. Its857 samples recorded36 wait sets, maximum369ms;
SQL/component diagnostics reached their5000-record cap. This incidental pass
is retained separately from stability. PID/caller correlation showed a PDF
strategy metadata read holding the owner fence while querying for an artifact
after inspection had already confirmed no strategy attempt existed.

The service now skips that necessarily empty artifact query only after an
authorized no-attempt result. The artifact foreign key and read query's attempt
join make a saved artifact without an attempt impossible. Explicit absent run
IDs still reject; a failed latest attempt still reads and validates any earlier
saved result. The related51-test selection passed in5.05s; changed production
file typing and Ruff/format passed. An earlier whole-test-module import in the
new observer test caused canonical typing to load duplicate test modules; the
minimal typed observer was extracted instead. Complete win32 src/tests typing
then passed993 files. Earlier incorrect focused import-path invocations remain
failed diagnostics, not CI acceptance.

Attempt44 FAILED: second body2.472s, hero4.838s, thumbnail4.937s (all200).
The first round passed0.239/1.044/0.884s. The request log shows PDF returned200
at8.043s, but the aborted gate did not validate its final PDF artifact. Some
SQL calls on distinct owner connections stalled together for about565ms;
this cannot be attributed solely to the previously observed owner lock.
The lock sampler and application observer do not yet distinguish Python/host
pauses from all database waits. Attempts42–44 containers are stopped/retained,
along with logs and partial evidence. No deadlock or production cause is claimed.

Before another bounded diagnostic attempt, reduce the observer's per-call
stack work and separately measure event-loop/garbage-collection pauses. A local
5000-call metadata-only microbenchmark measured extract_stack225.178ms versus
frame traversal11.557ms; it does not explain all observed seconds of delay.
No threshold, workload, worker count, provider protection or retry rule changed.

The corrected metadata-only observer records operation time separately from its
own work; its5000 captured observations in attempt45 cost365.594ms total and
0.343ms maximum each. A separate5000-query in-memory SQLite comparison measured
239.075ms without observer,427.774ms with source-line stacks and193.139ms with
metadata stacks. This local microbenchmark confirms avoidable observer work,
not a complete explanation of earlier multi-second pauses. The new bounded
process observer restores its GC callback and stops its task even on exceptions;
a synthetic222.520ms loop-block probe verified detection and cleanup. It never
changes GC settings, limits, worker behavior or runtime protection.

Attempt45 PASS: both complete five-stage products,30 finished source turns,
peak two provider requests and zero final occupancy. Body0.249/0.204/0.172s;
hero0.879/0.817/0.801s; thumbnail0.827/0.776/0.743s; PDF3.749s/268863 bytes,
SHA256 a9aa95cd2a595ff079fdf9214d9a6c2b659528724aa445068e548d1c6656d1f7.
Search4.604/1.968/0.713s and preparation2.404s completed during slow sources.
One168ms generation2 GC pause coincided with a195ms loop delay after saved reads.

One explicit same-version stability follow-up, attempt46, also PASS: both
five-stage products,30 turns, peak two and zero final occupancy. Body0.246/0.453/
0.353s; hero0.932/1.324/1.071s; thumbnail0.809/1.205/1.111s;
PDF4.630s/268872 bytes, SHA256
 aebb8672435755a89cbdb7dd0c560d53e60c4f93f54e316b52169e0b8621a24f.
One127ms GC pause coincided with a200ms loop delay. Both runs preserve exact
body/Evidence, saved-image claims and cross-owner denial, with no new image,
source or model dispatch from reads/replay. Both containers are stopped/retained.

This closes the current corrected native acceptance with its measured scope;
it does not relabel attempts36/37/39/41/42/44 as passed or prove every historical
stall's cause. The confirmed excess reads, unnecessarily held no-strategy query,
synchronous fixture DB observation and source-line profiling costs are corrected.
Other host/Python/database contributions to the earlier transient latency remain
unattributed. No production latency, deadlock absence or continuous-load SLA is
inferred. Complete corrected CI, deployment and SC23 adoption are still pending.

### Corrected material CI typing follow-up

The pushed correction cd7013f1 completed Ruff/format but both push CI682
(37956764021) and already-scheduled full CI683 (37956959288) failed at
tests/unit/test_report_extension_snapshot.py:178: comparison-overlap between
SavedStrategy | None and the SimpleNamespace test substitute. CI used mypy1.20.2;
the earlier local typing result does not supersede this actual failure.
Backend tests, formal CLI, frontend and extension were NOT RUN in those jobs.

The test now uses a SavedStrategy-typed mock constrained to a real saved fixture's
interface. It retains the same identity, earlier-completed receipt, failed-latest
attempt, read count and post-transaction validation assertions. Production code,
browser layouts, native load thresholds and dependencies are unchanged.
Complete local Linux typing passed993 files; the affected32 tests passed in1.82s,
with Ruff and format checks passed. Complete material CI remains required before
adoption; unchanged native and browser evidence is retained, not rerun.
