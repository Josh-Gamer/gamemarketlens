# Shared source scheduling and slow-provider isolation

Status: implemented and SC23 adopted, October9 UTC; supplementary hosted
saved-report/PDF readback awaits login. This primary evidence record covers
the approved second concurrency slice, from pushed main98629ddc.
Protected product and SC23 migration rehearsals, bounded synthetic capacity,
six-source interactive overlap and source UI acceptance have passed within the
scopes below. Saved-read timing failures are retained and classified in the
final sections. The bounded attribution review is complete; its demonstrated
repeated parsing has a scoped correction and one predeclared native regression,
without relaxing2s/10s or replaying full acceptance until it passes. Native
translated and historical-original PDFs and source/PDF desktop100% plus
corrected user-confirmed PDF200% acceptance retain their stated fixture scope.
The original material and two CI corrections were FF-pushed through a3f997e5;
backend CI684 and complete CI685 passed. Source-entry/read materiala80ad49b
passed its applicable CI686 and was followed by SC23 production adoption below.
PROJECT_HANDOFF and the ledger own current Git and supplementary readback state. Earlier candidate sections
preserve development history; later results supersede only their named gaps.

## Authority and retained boundaries

SC23/r6ss0054 is adopted below. The predecessor SC22 queue330/remaining-plan/cancellation guards,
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
authority boundaries. The bounded SC23 production receipt below now applies.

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
with Ruff and format checks passed. Unchanged native and browser evidence is
retained, not rerun. Corrected material CI and adoption are recorded separately.

### October9 exact SC23 adoption-helper rehearsal

The reviewed external helper fixes material a3f997e502b4b52095afaf92b61efd33483fd1af
and the migration/catalog/upgrade/manifest hashes. Its accepted phase-v2 SHA256 is
02f7f78f3aa2460469f17728a6a02b57f202a00ef026d3d366c5190c47bf827e;
entrypoint-v2 SHA256 is
f7cbb89a890d8056b08e3cfa9deb50617102b8cf8fab6b6d2ef2eb858c279c80.
Credentials enter memory over UTF-8 stdin, never arguments, files or logs.
Initialization checks actual clean native authority, exact complete CI, compatible
Live SHA, current PITR, direct TLS endpoint and existing operator/migration roles.
The controller limits the whole window to30 minutes, enforces ordered one-time
phases and stops on error; it neither retries nor restores automatically.

Rehearsal01 failed before SC23 because its synthetic baseline reopened admission
before the SC21-to-SC22 setup migration. The corrected setup preserves the existing
close-and-drain requirement. Rehearsal02 stopped during read-only preflight:
the operator cannot read joint_source_grants. The v2 helper separates source
fingerprints/quiescence into the migration role's existing function-owner role;
operator access remains unchanged. Neither failed run changed production or
reached an SC23 migration. Their logs/containers remain retained stopped.

Rehearsal03 used a fresh labelled PostgreSQL18.6 container and restricted
principals, with no production/provider access. At16:24:31–16:24:39 UTC it passed
phase-order/deadline/stopped-service/principal guards, close rollback,
precommit-deadline rollback, migration rollback to independently verifiedSC22,
SC23 commit and fresh NullPool readback. It verified source/business row hashes
before commit, the empty new schedule and the exact SC23 catalog
d61749f61c1de671a23d7764d7cf2bc51bb0fc326914a58a2b80d584bc9fed9c.
Restoring admission preserved all old rows, two model slots and the synthetic
265572000 usd_nano unknown-fee reservation byte-for-byte. No recovery worker,
real provider or model ran. The successful container also remains stopped.
Evidence is under the external source-fairness task's sc23-adoption directory:
rehearsal01.log, rehearsal02.log, rehearsal03.log and rehearsal-result03.json.
This receipt covers only isolated migration rehearsal; production has not been
changed by this helper.

### Final BFF source-entry correction

Full CI685 (37957969817/job113916843418) passed a3f997e5:1319-file
Ruff/format,993-file Linux and win32 typing,12395 backend tests/two existing
skips, two isolated formal CLI paths,1411 frontend and162 extension tests,
both production builds and the protected loader gate. Its frontend/extension
evidence remains applicable to the following backend-only correction.

Before adoption, read-only entry review found that provider-scoped scheduling
still sat below the BFF's whole-search/preparation serial gate and10s queue.
A slow preparation could therefore block another owner's unrelated search.
The SC23 runtime now selects a separate bounded front door: at most seven
whole interactive requests, one per owner and30 admitted starts per minute.
No extra outer queue is retained; actual provider turns still share the durable
two-total/one-per-provider/owner-rotation bounds and original parent deadlines.
Duplicate/full refusals consume no new global rate entry. Failure/cancellation
releases the owner; clock faults remain fail-closed. SC22 keeps its original
serial10s entry, and model capacity/fees/source quota SQL are unchanged.
This is a source-entry closure, not the later generation-entry fairness slice.

The four-file admission/resource regression passed with exit0; focused win32
typing passed four files and six-file Ruff/format passed after literal wrapping
corrections. Native attempt47 failed waiting for a synthetic Steam preparation
pause: actual IGDB preparation uses IGDB/OpenCritic/ITAD and never traversed that
Steam hook. Its preparation returned200 in2.338s, with no model request.
The fixture now pauses the observed OpenCritic preparation instead, preserving
the same6s independent-search check and source/provider limits. Attempt47's
database is retained stopped with its original log; this is a failed fixture
setup rather than a product search timeout. Corrected native acceptance and
actual corrected-material CI remain required before production adoption.

Attempt48 reached the real paused preparation and completed the other owner's
search in1.451s. During two slow-source reports, searches took3.187/2.081/2.600s
and preparation2.324s. It nevertheless FAILED the unchanged saved-read gate:
body0.426s passed, hero2.372s and thumbnail2.486s exceeded2s (all HTTP200).
The failure prevented final PDF/product acceptance; it is not recorded as passed.
The container is stopped/retained with all partial diagnostics. Cache reads hit,
with fresh authorization, original checks and release taking most image time.
No source-queue wait was identified on these saved-image paths; individual SQL
waits and host scheduling remain relevant, without a proven single cause.

Formal timing now defaults to the same workload/assertions without monkeypatched
per-SQL/call-stack timing, a20Hz database-lock sampler or GC/loop probes. Those
optional diagnostics remain available via --profile-reads and retain their old
receipts. Request/status/source timing remains enabled. Attempt49 is the one
bounded unprofiled acceptance after this measurement separation; no2s read/10s
PDF threshold, security check, request count, fixture delay or product assertion
was relaxed. This change does not attribute all prior latency to instrumentation.
The slow-report overlap assertion selects the first search by kind, so the
new earlier preparation/search scenario cannot accidentally satisfy that check.

### User-directed bounded performance attribution and threshold review

Production adoption and delivery are held pending this review. Attempt49 had
already started before the user rejected acceptance-by-repetition; it completed
with exit0. Its body0.220/0.452/0.293s, hero1.503/1.390/1.390s, thumbnail1.318/
1.368/1.409s and combined PDF/read interval5.913s pass the old local assertions.
Its two five-stage products finished, all32 source turns finished, peak wire
concurrency stayed2 and final occupancy was zero. The saved268865-byte PDF hash
is6146fc5c3ed3f38e1da403b780c28efda92db91565535e5d28d233cd6ba903f2.
The container is stopped/retained. This pass does not establish stability or
resolve attempt48's cause, and no further full acceptance repetition is planned.

Threshold provenance:60fd72b7's SC21 capacity record predeclared36 protected
JSON report reads with nearest-rank P95<=2s, JSON reads during PDF<=2s and
PDF<=10s, under an aggregate0.5CPU/512MiB Windows job excluding PostgreSQL and
the parent driver. Source run33 carried2s into each individual body/hero/
thumbnail read on an uncapped host. No separate derivation for saved-image
latency or a production SLO was found. The new source verifier's PDF timer also
covers the three concurrent read rounds, not only the PDF HTTP completion.
Neither a sample maximum nor a mixed read/PDF wall interval should be labelled
the original JSON P95 or pure PDF response time.

One finite diagnostic matrix is predeclared: idle/off, idle/profiled,
loaded/profiled, loaded/off. Each cell uses the identical warmed saved original,
image cache and three concurrent body/hero/thumbnail reads repeated three times,
plus one PDF whose HTTP duration is measured independently. Loaded cells each
execute two six-source/five-stage synthetic products, three third-owner searches
and one preparation; the first Steam review turn retains4x3.2s source delays.
The application/source permissions, two model slots, source quotas, image grants,
security checks and dependencies are fixed; no optimization is made between cells.
The whole child is limited to600s, with100s per cell and30s per read; these are
investigation safety stops, NOT revised product latency acceptance thresholds.
Timing misses are recorded without aborting later measurements; correctness,
cache/claim immutability, cross-owner denial, complete product stages and no
extra read-triggered acquisition still assert. One bootstrap, four cells and no
automatic repeated matrix. Preparation/style errors before execution were fixed;
no failed matrix has been discarded. The measurement helper records a complete
src/tools Python fingerprint before and after, source/request timings, optional
SQL/lock/GC probes and a common1Hz process/host resource sampler. No unrelated
process list, private inputs, credentials or production state is collected.
Order, warmup, small sample counts, cumulative fixture ledger growth and host/VM
scheduling limit causal claims. These local observations do not establish Render
performance and do not replace source-isolation or security acceptance.

### Bounded matrix result and decision, October9 17:00 UTC

The first preparation exited1 before any measured cell: the new helper used
data.csrf rather than the actual data.csrf_token. The exact key was corrected;
performance-matrix-01 and its stopped labelled database remain retained.
The one measured matrix, performance-matrix-02, completed all four cells and
their substantive assertions, then exited1 because the helper checked model
client closure inside the still-active application lifespan. Runtime ownership
closes those clients when the lifespan exits. The check is now placed after
lifespan exit, preserving its assertion. This local correction received static
checks only; NO matrix/full-acceptance rerun was made. The original exit1 and
missing in-run fixed_code_verified field are retained, not relabelled a pass.
An independent post-exit fingerprint readback verified identical src/tools bytes
without database access or workload replay.

Measured src/tools fingerprint:
8e84d5bd1d07122f01584443d06e80122c6a2636af15147ab6bc9d6e931fffc3.
Fixed saved-original digest:
368b95c45510e0f6b00ddd9674029a2142df4abdf69ae940e0bdae7079f4635b.
Unmodified comparison.json digest:
7d6940ac36bca459b947ce9e7566d6489e6c7bcb90729efc2d1cd2b50930c58f.
The later helper shutdown-check correction is NOT part of this measured hash.
Artifacts live under the existing external gml-source-fairness-
2f5a2a74cd2b4092b7e43478a8a95fb1/performance-matrix-02 directory:
comparison.json, requests.json, analysis.json, post-exit-readback.json and four
saved PDFs. Both diagnostic databases are stopped/retained. Zero live providers,
production SQL, dependency changes, CPU-cap changes or model purchases occurred.

Times below are seconds, median / maximum for three requests of each non-PDF
kind; PDF is one separately timed HTTP response per cell. These are not P95
estimates or production percentiles. Idle means no concurrent research/search;
the same read group and PDF remain concurrent in every cell.

| Cell | Body | Hero | Thumbnail | PDF HTTP |
| --- | --- | --- | --- | --- |
| Idle, probes off | 0.151 / 0.179 | 0.648 / 0.781 | 0.674 / 0.764 | 2.946 |
| Idle, probes on | 0.183 / 0.208 | 0.757 / 0.847 | 0.741 / 0.890 | 3.350 |
| Loaded, probes on | 0.317 / 0.334 | 1.153 / 1.509 | 1.128 / 1.489 | 4.931 |
| Loaded, probes off | 0.328 / 0.413 | 0.893 / 1.266 | 0.916 / 1.154 | 4.346 |

Separate findings:

- Source isolation: both loaded cells finished reads/PDF before the delayed
  Steam turn ended (13.204 /13.088s, four responses each). Each cell's53 source
  wire events finished, peak concurrency2, per-provider peak1, final occupancy0.
  Three independent searches completed in3.616/1.369/0.930s and
  3.519/0.992/1.013s respectively; the two five-stage products per loaded cell
  completed all stages and settled. Earlier attempt48 separately proved a
  search completes while another preparation is deliberately held.
- Read/security correctness: all40 measured responses returned200, exact saved
  body/Evidence checks passed, all four foreign-owner image reads returned404,
  cache/grant state and image acquisition call counts stayed unchanged, and
  the PDFs contained images and searchable text. This is the matrix's stated
  security scope, not a substitute for all security regression suites.
- Absolute latency: this matrix's samples meet the old local2s/10s values.
  Attempt48's2.372/2.486s image failures remain FAILED. Passing samples do not
  erase them, establish timing stability, or make the matrix process exit0.
- Resource contention: loaded/off median hero/thumbnail grew about38%/36% over
  idle/off; body about117%, PDF about48%. The process used2.234/2.484 CPU seconds
  in the two idle cells,14.172/15.297 in full loaded off/on cells. Those loaded
  totals include model/source completion and must not be divided by read time.
  During profiled reads host CPU samples reached93.4% across eight logical CPUs;
  whole loaded-cell peaks were98.0%/93.8%. Lowest available RAM was1203MiB and
  process private memory stayed below228MiB. Host/VM/GIL/threadpool/IO shares
  were not separately identified, and page pressure was not measured. No other
  heavy test suite ran; ordinary tool/read orchestration and host activity were
  not eliminated. This is evidence of variable shared conditions, not proof
  that every delay is external to the application.
- Diagnostic cost: idle hero/thumbnail medians rose about17%/10%, PDF14%;
  loaded on versus off rose about29%/23%, PDF13%. Body did not move consistently.
  Optional SQL frame capture,20Hz lock sampling and GC/loop probes therefore
  contaminate acceptance timing; order/host changes prevent a pure causal
  overhead estimate. Direct frame-observer time was56ms for the idle cell and
  at least393ms for the loaded cell, excluding uninstrumented sampling/wrapper
  overhead. The5000-entry cap was reached after the saved-read interval, so
  read-path counts are complete but whole-product profiler totals are truncated.
- Repeated work: each of the12 successful profiled image reads performed10
  connection acquisitions,62 SQL execute calls, four original snapshot reads,
  three session-gateway calls, four password-authorization sequences and three
  full original validations. SQL execute includes SET/context/authentication
  commands; it does not mean62 business queries or62 TCP handshakes. Original
  validation wall totals were33–51ms idle and39–66ms loaded; sequential SQL
  wall totals117–210ms idle and268–472ms loaded. PDF additionally performed18
  connection acquisitions,151 SQL calls and eight original validations.
  Repeated decoding is a scoped optimization candidate; fresh authorization
  and release-time unchanged/deletion/revocation checks must remain. No check
  was removed and these nested timings must not be summed as an exclusive
  breakdown of total response time.
- Lock waits: in profiled read intervals, sampled blocked-query ages peaked
  at23.290ms idle and62.383ms loaded. The source48 failure had a sampled
  transaction-id blocker around365ms; it was not a complete2.486s explanation.
  Query age is not exact accumulated lock-wait duration, and50ms sampling can
  miss short waits. No deadlock/cycle or lock held throughout delayed provider
  IO was established. GC126ms and loop-delay180ms in the loaded matrix occurred
  after saved reads, so they do not explain those particular read latencies.

Decision: do not adopt a blanket3s/5s relaxation from these small samples.
Keep the existing2s and10s assertions unchanged in this slice. The original
36-body-read P95<=2s remains a distinct capacity criterion. Source isolation,
security semantics and absolute latency must have separate outcomes; a failure
in one must neither suppress the other evidence nor be marked passed by it.
Formal absolute timing should exclude optional intrusive probes and measure
PDF HTTP completion independently from concurrent read-group wall time.
For images, the evidence supports investigating request-local repeated parsing
before proposing a new absolute budget; it does not support an arbitrary new
numeric SLO. No assertion has been downgraded to a warning or deleted here.

This bounded attribution is complete with the stated uncertainty. Delivery and
SC23 adoption remain held: the retained performance failure disposition,
corrected-helper execution status and corrected-material CI must be handled
explicitly, not closed by another unchanged full acceptance until it passes.
The next implementation is confined to demonstrated read-path costs and
measurement semantics, preserving fresh authorization, original integrity,
ownership and no-new-acquisition rules.

### Scoped follow-up after bounded attribution

Fresh native fetch/FETCH_HEAD/main/origin/main/direct remote and connector agree
on a3f997e502b4b52095afaf92b61efd33483fd1af. The only runtime change added here
reuses canonical original validation within one image/PDF request worker, for
at most one exact original snapshot. Full typed row/artifact/owner equality is
required. Changed/failed validation invalidates the witness; scope exit clears
it even from copied contexts, and another worker cannot reuse it. Every fresh
database read, session/CSRF/source/owner authorization, transaction close,
release-time snapshot check, cancellation and image grant check remains.
This removes repeated parsing, not security checks, connections or SQL. It
introduces no schema/configuration/credentials/dependencies or durable cache.

Local regression is predeclared for test_request_original_validation,
test_report_read_snapshot, test_private_image_witness and test_saved_image_read,
with focused four-file Ruff/format and typing. Cases cover exact reuse after
independent read/rollback/close, changed owner/metadata/artifact/types, denial,
rollback/close failures, exception/scope cleanup, copied contexts and threads.
After these pass, one focused native loaded-read scenario will check actual
HTTP wiring and one-parse-per-image/PDF counts, old2s/10s targets, exact saved
content, no new image acquisition, foreign denial and full load completion.
It will not repeat the four-cell attribution matrix or the full source suite.
Failures remain classified without unchanged retries. Corrected-material CI
owns full suites. UI layout and SQL migration bytes remain unchanged, so their
valid evidence is reused.

### Corrected-read regression and failure disposition, October9

The predeclared four-file local suite passed55 tests in4.16s. Four-file
Ruff/format and focused mypy passed. Initial style findings and five test-only
mypy import-export errors were corrected without ignores or relaxed assertions;
the affected12 tests then passed in0.61s. No full backend suite or attribution
matrix was replayed. The complete applicable backend suite remains owned by
the new material CI, not by these focused results.

Exactly one corrected-runtime native scenario ran and exited0:
request-validation-native-01. It used the same fixture/load definition as the
loaded diagnostic cell: two five-stage six-source products, three searches and
one preparation for another owner, and three concurrent body/hero/thumbnail
rounds plus one PDF. Four3.2s synthetic Steam-review responses hold that source
turn. The optional SQL/lock/GC profiler was off; a lightweight canonical-parser
counter and the common1Hz resource sampler were on. Fixed-code verification,
application shutdown/client closure and sampler shutdown all passed. Its
labelled database gmi-r6-78cd59ecbff1 is stopped and retained.

Source isolation and correctness passed separately: both products completed all
five settled stages, final model occupancy was zero, all10 saved responses were
200 with exact body/Evidence and unchanged image claims/cache, foreign-owner
image access remained404, and no extra image acquisition occurred. Every actual
HTTP read performed exactly one canonical original validation. Thus repeated
image validation fell from three to one and PDF validation from eight to one;
fresh database/authentication/close checks were retained, not counted as saved
work. Searches finished in3.461/0.953/1.067s. Total loaded-cell time32.886s
includes completing both products, not only saved reads.

The original numeric latency assertions were unchanged and passed for this
bounded corrected-runtime sample:
- body:0.229/0.168/0.187s;
- hero:0.710/0.957/0.742s;
- thumbnail:0.744/0.897/0.751s;
- separately timed PDF HTTP:3.532s,268867 bytes, searchable text and images.

Measured src/tools hash:
29776ecb78cd7c0869018a1c3d7b32a3eb8083ed215739be492e14ee1a823c30.
Saved-original hash:
3bb3da04bfc7eb99e328cec1fb4d2a21a9c050939c8ab0849f049d1b3362d334.
comparison.json hash:
1fbd79a249d0fbd01c7d2088f806b69a7c499c5129c3bcbe70bc789cdbddd861.
PDF hash:
42ef981fc384cc71a8b97410de70a9e372395a8f91f7d25da84d9cfc26362e33.
Only the helper's explanatory module docstring was corrected after execution;
no measured runtime or scenario semantics changed. This new bootstrap has
different synthetic timestamps/identifiers and original digest from the matrix.
It is a corrected-path regression, not a same-original elapsed-time A/B study
or evidence for an exact speedup percentage.

Disposition: attempt48 remains a historical absolute-timing failure with
incomplete causal attribution; the matrix remains an exit1 diagnostic with
its closure-check error preserved. Neither is relabelled passed. The targeted
implementation removes proven redundant parsing and the single declared
regression verifies its actual HTTP effect, safety and old latency bounds.
The performance-review hold is resolved for this scoped repository correction;
timing stability under every host condition and Render latency remain unproven.
No numeric relaxation, security downgrade, broad refactor or unchanged
full-acceptance retry is used to close the slice. Source-scheduling migration
and layout bytes are unchanged; applicable earlier isolation/capacity,
migration/rollback, native PDF, desktop100%/200% and reflow evidence remain
limited to their recorded scope. Corrected material CI, Git delivery and SC23
production adoption/readback were outside that corrected-read follow-up. Its
operations invoked no live provider, model, image, production SQL or paid generation.

### October9 bounded SC23 production adoption

Current applicable authority is the user's standing authorization for necessary
database migrations and existing-account login, with previously approved
credential reuse. Native fetch/FETCH_HEAD/local main/origin/main/direct remote
and GitHub connector agreed on46583d413c348e24ea868ed45b4ea28dfa45a6f2.
Materiala80ad49b had actual CI37965712155 acceptance as recorded in the handoff;
the only successor changes were the two status documents. Render independently
showed a80ad49b Live before adoption. At17:34 UTC the Neon production restore UI
showed its existing seven-day history window and an October2 earliest point.
No restore, snapshot creation, plan change or backup purchase was performed.

The accepted phase-v2 bytes and SQL hashes from rehearsal03 were unchanged.
Entrypoint-v3 changed only the material pin to a80ad49b; SHA256
90dee0b66f4862c9bafbea79ea6f77a70c293863007b8870dcb766041f732c46.
Its syntax/import, clean native authority and fixed-hash checks passed without
database IO. This did not repeat the unchanged rehearsal or performance matrix.

The first production controller stopped in preflight with OperationalError
and exited1, before any close/migrate/restore or Render action. Its original
error classification was insufficient to identify the cause. A bounded
read-only connection/SELECT diagnostic connected as migration, then failed
while connecting as operator; a final operator-only connection probe returned
the redacted driver reason, password authentication failed. Neither diagnostic
wrote business data, ran a migration or retried automatically. The first
classifier's unknown result remains retained, not retroactively called a
specific SQL or lock failure. Five offline sanitizer cases verified the final
probe; no password, connection URL or raw error was written into evidence. The user supplied a different
operator URL through a dedicated hidden-input console into process memory.
Migration credentials were reused; no role/password/permission was changed.
The failed controller and both diagnostics all exited1 before the new window.

A new29-minute window began17:45:18.713Z with that replacement. The unchanged
ordered controller passed the following distinct gates:

| Gate | Observed UTC | Result |
| --- | --- | --- |
| SC22 preflight | 17:46:17.352524 | Exact catalog/ACL, idle source/model work, max2/active0, inactive public policy |
| Close admission | 17:46:49.573925 | Only original enabled flag changed; prior ledger/settings preserved |
| Independent Render suspend | 17:47:38.270 | Service visibly Suspended before DDL |
| Atomic migration commit | 17:48:29.913354 | r4qw0053 to r6ss0054 / SC23 |
| Fresh-connection readback | 17:49:38.469560 | Catalog/ACL, empty new source schedule, old source/business hashes and fees preserved |
| Compatible Render Live | 17:51:42.457 | dep-db4iijei0phs73cq92pg, resumed46583d41, duration1m45s |
| Restore original admission | 17:52:26.354280 | Independent readback max2, spent324099545/held531144000 usd_nano |

The read-back source catalog was
d61749f61c1de671a23d7764d7cf2bc51bb0fc326914a58a2b80d584bc9fed9c.
The controller exited0 and the write window closed17:52:49.910Z, well before
its18:14:18.713Z deadline. There was no new report, model generation, source
acquisition, image acquisition, concurrency/fee-cap increase or unknown-fee
release. The existing authorized finite recovery mechanism remains in place.

External receipts remain under the task's sc23-adoption evidence directory.
production-attempt01.json hash:
4eb600fbf158f814c6c5ce8c1269b5145890c7584c2baab2edb8860603b0a68b.
production-connection-diagnosis01.json hash:
61ae2aba3a8c75bd757030bc4815eb320eb4294b039821eb93683971f63714c7.
production-attempt02.json hash:
ac5f8303729ec3a4f17825517f6d77598e4d99e6f85b3efc62674ce1bb96a0b4.
The suspended/Live screenshots are actual JPEG1521x688, signature/decoder
verified; the initially assumed PNG suffix was corrected without conversion.
Live screenshot SHA256:
8a98e022c1f6c87d33da8cb512748d70f07f1cc842698de897f7742327a05158.

SC23 source scheduling is now adopted. This supersedes only prior statements
that this slice's migration had not run. The separate local latency failures,
bounded Render-performance uncertainty, closed public policy, unknown costs,
two model slots, USD7 plan and all remaining Goal responsibilities persist.
The subsequent login revealed an empty Library; the author confirmed deleting
the previous reports in every test account, then explicitly requested one new
report for acceptance. The [bounded follow-up](steam-choice-request-recovery.md)
records that new saved report, Evidence/artwork/PDF readback and the discovered
Steam-choice request-notice correction. It supersedes only this paragraph's
login/no-new-generation assumption; the migration evidence is not rerun.
Strategic execution was not available and is not marked live-passed.
