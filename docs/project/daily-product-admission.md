# Daily product admission, recovery and lock ordering

Role: implementation evidence and dated production adoption record.
Observed: 2026-10-08–09. The October9 receipt below advances the adopted schema;
it grants no future production authority or complete A–D acceptance.

## Authority and delivery boundary

The October9 bounded adoption advanced production to r1dp0052 / SC21, as
recorded below and in the [runtime baseline](runtime-baseline.md). The earlier
[SC20 adoption](cost-recovery-production-adoption.md) retains its dated evidence.
Native Git and the connector agreed on dab928d7f8552b6bdfbed0b62bf94c2240a7d54e
at the implementation audit and on24c7e343621204d15f7a2fe560ed9d783ca82493
before production adoption; these are distinct observations.

The approved slice includes durable request idempotency, necessary stages,
validated saved results and owner-safe reopening. The bounded native and browser
product gates are evidenced below; hosted adoption remains separate. Passing
journal or lock tests alone cannot replace complete product acceptance.

After this slice passes offline/native migration checks, applicable browser
acceptance, fixed-version Git delivery and actual CI, it proceeds directly to
production adoption. It does not wait for the administration centre or all A–D.
Before delivery, verify SC20/SC21 compatibility, Render automatic deployment
ordering and a concrete failure-recovery procedure. Present the exact adoption
checklist; execute only within applicable independent production authority.
Credential reuse alone does not authorize migration. Independently read back
after adoption and run affected-path acceptance.

Preserve the completed original-account recovery and attempt11 three-account
generation/save/reopen baseline. Do not default to another three paid reports.
The USD7 Render plan, two execution slots, public closure, old unknown fees,
account/data exit, recovery and Release responsibilities remain.

## Candidate implementation

The versioned policy and owner-scoped daily journal distinguish reserved
products, dispatched paid attempts, successful complete reports, held money
and verified spending. Designated long-term accounts retain their personal
product-limit exemption; shared provider, queue, concurrency and platform cost
protections remain. Unapproved public thresholds are not activated.

A product binds immutable research, strategy and translation operation IDs
before queue or fee admission. Stage dispatch and request registration commit
atomically before a model invocation permit. Missing acknowledgement is not
proof of zero cost. Proven non-invocation, expiry, worker fencing, late response
evidence and verified late fees have separate atomic/idempotent transitions.
Old failed work cannot resume publication or release a slot twice.

The coordinator counts success only after every required enabled stage,
validation, saving and reopening. A saved original alone is partial completion.
Read-only state recovery never creates a new paid task; the bounded evidence
below distinguishes implemented behavior from completed deployment acceptance.

## Lock audit and confirmed corrections

The audit inspected 125 composed SQL functions, their guard/trigger calls and
Python thread/async lock sites. Static inspection is not universal deadlock
proof or a production contention measurement.

| Finding | Reproduction | Correction |
| --- | --- | --- |
| Fee/control versus owner/session order | Real PostgreSQL deadlock in the earlier daily-close/recovery probe; later six-case matrix holds configuration or fee row while exercising availability, queue cancellation and model transaction entry | Policy lock → cost-configuration advisory lock → shared fee row → owner row before dependent task/report rows. Existing authorization and completion checks still run |
| Translation completion versus saved report inspection | Actual completion held report before waiting on owner; competing report NOWAIT returned 55P03 | Take owner before report, including completion paths that legitimately omit fresh-auth checks |
| Discovery versus report publication | Actual discovery held shared trial before owner; publication-style trial FOR SHARE NOWAIT returned 55P03 | Owner before shared trial for discovery, manifest and source commands; membership configuration follows the compatible order. Source operations do not join the global model-fee lock |
| Unbounded ordinary/auth/pre-auth database waits | Entry paths lacked SQL/lock limits; real blocking probes verify bounded failure and subsequent recovery | Transaction-local 5s statement / 1s lock defaults, retaining explicit operation-specific limits and pre-auth READ ONLY |
| Raw successor-session SQL failure | Native auth touch timed out correctly but escaped as SQLAlchemy OperationalError | Touch and revocation-intent gateway paths translate SQL failures to the safe persistence error, without retry or private SQL exposure |

The lock helper grants no permission. Original owner/session checks, exact
operation binding, fee/risk checks, RLS, ACLs and operator-only controls remain.
Read-only inspection avoids the shared fee lock. Canonical saved reads complete
while another model transaction waits for the fee/configuration lock.

Session rotation/revocation retains user → session-set advisory → session row,
with stable ordering for multiple sessions. Background model recovery releases
its condition before database/network work; database transactions end before
response GET. Cleanup uses bounded queries and SKIP LOCKED. PDF render admission
is nonblocking and bounded. Provider/source async leases and identity guards
retain cancellation/finally release. No additional lock cycle was confirmed
in these inspected paths. Synchronous observation logging and bounded image
preparation can still serialize work; neither was measured as a deadlock.

A per-statement deadline is not an end-to-end transaction or provider deadline.
Connection-pool waits have their own existing bound. This work does not claim
that network failures or every possible lock interleaving are eliminated.

## Local evidence and retained failures

All native runs used task-labelled, loopback-only PostgreSQL 18.6 with restricted
synthetic principals and guarded offline execution. No production SQL, provider,
model or real-account request occurred. Stopped task containers and logs are
retained outside Git.

- Earlier lock-native02 passed the first order matrix and rollback/recovery.
- secondary-native01 failed with the translation inversion (55P03).
- secondary-native02 failed because the new source probe preceded its trial
  fixture; the probe was moved after the existing strategy/source fixture.
- secondary-native03 passed translation ordering and failed with the independent
  source inversion (55P03).
- secondary-native04 passed all native cases after source/model entry ordering.
- secondary-native05 passed with ordinary authenticated default wait bounds.
- secondary-native06 exposed raw successor-session timeout propagation; it is
  retained as failed, not reclassified as an accepted run.
- secondary-native07 passed with auth/pre-auth deadlines and safe error mapping:
  all order probes, unchanged-state rollback, subsequent successful reads,
  restricted migration/rollback/catalog admission, policy/journal accounting,
  no-invocation release, expiry, late-response/fee handling and original custody.
- Focused application tests passed 250. The later auth/UoW/gateway selection
  passed 101 (overlaps the first selection; not 351 distinct tests).
- Ruff passed the 39 tracked and 38 new Python files then present; the later
  seven auth/verifier files separately passed format and lint.
- Focused mypy passed 24 inputs, then the five auth/error inputs. The first
  focused invocation lacked two integration fixture modules; the second named
  their wrong directory. Both failed invocations are retained. Correct input
  paths resolved the selection issue without weakening typing.
- Earlier pytest-locks01 had 204 passes and 15 harness failures; correcting the
  fake daily repository yielded 18/18 focused queue passes. The failed original
  run is not relabelled as passed.

The frozen successor catalog is
b85b58b30659e294f47834a757ba1e056dc819f618df8446ca07d9dd7c73cb31.
The earlier 91c9f0fe catalog covered the lock fixes. Subsequent candidate changes
add saved-original/native-language journal events and immutable receipts.
The final change from 7db511 to b85b58 modifies only the immutable-attempt guard:
closed products cannot attach new original or native-language receipts.
Signatures/ACLs, policies, indexes, tables and triggers remain unchanged in that
last comparison. Verified late-fee accounting remains allowed.

The later saved-catalog02 migration/rollback passed. Saved-native03 failed in a
new probe because SQLAlchemy treated a JSON literal as a bind parameter; that
failure is retained. Replacing it with jsonb_build_object allowed saved-native04
to pass the full isolated verifier, including concurrent request admission,
atomic original publication/binding, completion/reopening, closed-state receipt
rejection, fencing, expiry, late evidence/fees and all lock probes.

The initial protected direct-generation coordinator now freezes enabled stages,
replays existing requests without dispatch, records partial completion and
exposes an owner-only read-only status route. Focused existing application,
direct HTTP and initial-language regressions passed 265 tests. A later focused
selection passed 16 tests (overlaps the earlier selection), including request
closure, runtime ownership and protected HTTP replay/cross-account rejection.
Strict mypy passed 18 selected inputs; Ruff and format passed 15 affected inputs.
Intermediate type/import/format failures and their corrected runs are retained.
These results do not establish full multi-stage HTTP execution or browser
acceptance.

Continuation integration now checks the owned durable request before inspecting
or consuming a transient regeneration intent or browser pairing. First execution
uses the frozen parent's language and eligible strategic plan; replay neither
dispatches work nor renews transient authority. The continuation selection had
123 passes and one stale route-count assertion after the new status GET was
added. The exact count and GET-only contract were updated; the affected 10 tests
then passed. Five additional protected HTTP cases passed for direct regeneration
and initial/regeneration store/review supplements after registry state is absent.
Selected strict typing passed 14 inputs; the affected format and lint gates
passed. This does not yet prove a new full five-stage HTTP product.

Startup01 failed because the harness forced a research runtime in closed mode,
which the real app deliberately omits. Startup02 corrected that configuration
and passed against fresh restricted PostgreSQL: the same candidate assembled
history, research and continuation resources on SC20, after rollback to SC20,
and after migration to SC21. SC20 had no product coordinator; SC21 did.
Resources closed cleanly; no public policy was activated, no product/recovery job
was created and no provider request ran. Both containers are stopped and retained.
This is native resource/catalog compatibility evidence, not actual Render
deployment, paid execution, joint-trial product completion or browser acceptance.

## Protected five-stage execution checkpoint — October 8

The fresh native PostgreSQL verifier in
`backend/tools/verification/daily_product_pipeline.py` now exercises the
protected API, actual restricted storage and the adopted cost-policy branch
with fictional source/model transports and the offline socket guard. Pipeline09
exited 0: extraction, root synthesis, strategic synthesis, independent review and
zh-CN presentation all executed, saved and reopened. A second request injected
an unsupported number into language output; the original and validated strategy
remained readable, translation was rejected after fee settlement, and the
product remained partial without a complete-report success. Both requests
replayed without new source/model calls, journal events or fee changes;
cross-owner report, strategy, artifact and status reads returned 404. All
execution slots, queue entries and held fees were clear. Separate NOWAIT probes
acquired accounting locks during every synthetic model call.

This is product coordination/persistence evidence, not model-quality evaluation,
browser acceptance, production usage or adoption. Synthetic token usage and
99700 usd_nano per request must not be presented as expected real report costs.
Per-case receipts are retained even if a later case fails.

Earlier pipeline01–08 failures remain evidence: incompatible fixture policies;
an injected high-level transport inconsistent with the real startup guard;
unconfigured ordinary-account admission; a mismatched private source-use
version; and request/byte limits exhausted before the second case reached its
injected failure. Corrections were confined to the isolated fixture setup.
The two-case fixture now explicitly permits 20 source requests and 2 MiB per
provider; shared helper defaults and production limits remain unchanged.
An auxiliary read used a nonexistent source column and failed without writes.
The earlier format failure and two overlong-line lint failures are retained.

Review also found that the new stage-status projection equated settled fees with
validated output. It now reports `output_received` until the product result is
verified; a proven native-language stage retains its explicit completion proof.
A focused selection of runtime, protected request and continuation tests passed
15 cases, including settled-but-unverified output, complete results and replay.
Strict typing passed three selected inputs; six affected files passed lint and
format after the two literal line-wrap corrections. The shared strategy helper's
default invocation also passed its existing fresh native save/reopen, duplicate,
invalid, unknown and isolation verifier. Both successful containers are stopped
and retained. This checkpoint did not cover standalone paid-entry coordination
or browser reconnect; the later extension checkpoint below narrows that gap.
No new complete local-suite pass is claimed.

## Standalone product execution checkpoint — October 8

Standalone translation and strategic analysis now reserve and bind their own
idempotent product requests to an immutable, owned original report. Existing
requests replay status only. Snapshot validation runs outside accounting locks;
the fresh locked transaction compares the snapshot before admission. Saved
language revisions and strategy receipts determine completion. Session and owner
authorization is checked again before releasing either a new result or replay.

The fresh native `extensions01` verifier passed the two existing five-stage
root cases plus a saved zh-TW extension (one synthetic model request) and strategy
revision (two). The intentionally invalid root language remains partial and
retains its expected 503/PersistenceConflict diagnostic. Extension replays
created no source/model dispatch or fee event. Saved versions reopened; original
bytes and daily successful-report count stayed unchanged; cross-owner status
was denied. A second PostgreSQL connection acquired the accounting and product
locks during every synthetic model invocation. Fees are fixture values, not
real model-cost or language-quality evidence. The exact owned container was
stopped and retained.

Focused extension/runtime/request/continuation tests passed 40 cases. Strict
typing passed eight selected inputs; lint and formatting passed ten affected
files. Earlier type attempts failed on stage tuple typing/test imports and an
Any-return assertion; a later lint attempt failed on import ordering and line
lengths. Literal scoped fixes passed the subsequent checks; all failed logs
remain in the external task record. No real provider or production operation
was performed. Browser reconnect and the remaining gates below are still open.

## Browser request recovery and refusal checkpoint — October 8

Protected root, continuation, translation and analysis submissions now send one
product UUID separately from the diagnostic request ID. Duplicate submissions
within the current account epoch join the same request. Reload restores at most
eight opaque UUIDs from tab-scoped session storage and performs only owner-bound
GETs. No account, CSRF token, input, fingerprint, report or response is persisted
there. The cache limit is not an account quota; storage failure is explained and
does not weaken server admission. In-memory input deduplication does not survive
a reload: an explicitly submitted new research request is distinct from reading
the restored request. Reload and reconnect themselves never submit new work.

Status reads are serial, have transport deadlines, pause on failure and stop
automatic polling after 60 observations. The local pause does not cancel server
work or classify its fees. Manual retry reads the original request only. A hard
account boundary clears private in-memory results. Soft session checks retain
the reference, and late results require current authorization. Completed and
partial records link to saved reports; dismissing a terminal notice restores
focus and removes only local state. These notices introduce no PDF prerequisite.

Atomic pre-dispatch daily refusals now return a closed error code and the
server-calculated UTC reset instant. Root and extension paths retain completion
authorization. Only that validated refusal clears its browser recovery reference;
generic 429/503, malformed responses and network failures remain unknown. The
interface distinguishes report, attempt and cost allowances from unconfigured
policy, displays the observed reset with a timezone, and preserves saved-report
and PDF access. English, Simplified and Traditional Chinese copy is present.
Unapproved public threshold values remain unconfigured.

Focused backend admission/runtime/extension/request/continuation regression
passed 38 cases; selected strict typing passed four inputs. Final four-file
format/lint checks passed after literal corrections of one production and one
test line. The failed format/lint attempts remain retained. Frontend admission,
status, recovery, UI and language tests passed 72; workflow and four App route
owners passed 67. Frontend typecheck passed. These are focused local results,
not material CI or browser acceptance.

The earlier new recovery UI fixture misrouted capacity GETs and failed six
assertions in its 135-case selection. A route-specific fixture correction retained
all assertions; the owning UI selection passed seven, and the associated
workflow/capacity/language selection passed 76. No failed result is relabelled.
Exact logs and changed-file hashes remain in the external task checkpoint.

## Continuation, browser and formal export checkpoint — October 8

Native continuation03 passed the protected five-stage child after consuming its
owned intent. Replaying that same request after intent consumption read status
without dispatch, fee changes or another child. Parent bytes, lineage, inherited
zh-CN, saved analysis/language, reopening and cross-owner denial were verified.
The expanded fictional fixture permits 30 source requests per provider; the
2 MiB ceiling, shared defaults and production allowances are unchanged.

Continuation01 failed when the old verifier's immediate NOWAIT probe encountered
a research_cost_control row lock during strategy review. PostgreSQL recorded
55P03; the holder and duration were not captured. Continuation02 passed with
additional synthetic-only diagnostics, but that alone did not resolve the probe.
The verifier now uses canonical policy/advisory/fee/owner ordering with 1s lock
and 2s statement deadlines. Deliberately retained configuration and fee locks
both fail with 55P03, while released locks pass. Continuation03 passed these
negative controls and every model-call probe. This is bounded lock availability,
not proof of zero momentary contention or a new production deadlock finding.

Offline IAB acceptance exercised duplicate submit, reload GET-only recovery,
timeout and explicit read-only retry, partial saved-report reopening, and
terminal dismissal. Keyboard retry initially lost focus when its button vanished;
the stable status container now retains it, and dismissal restores the page
heading. The focused recovery/request selection passed 20 tests; typecheck passed.
EN320, CN390 and TW640 CSS-pixel views retained readable notices without document
overflow. Four closed daily refusals showed specific explanations; reset times
used the server instant and timezone, while unconfigured policy had no reset.
The request log showed one POST per explicit refusal test and no automatic
repost/status loop after refusal. Console warning/error capture was empty.
Native PNG signatures, dimensions, chunk inventory and hashes were recorded.
A clipped TW capture is retained as invalid evidence; a corrected native capture
and original JPEG are separate files. CSS-width acceptance is not Chrome200%.
The user confirmed this same Chrome page at 200%. The subsequent October 9
checks below complete affected English, Simplified and Traditional acceptance
under that user-established zoom. The initial stale-fixture failure is retained
and diagnosed below.

Continuation04 reached PDF export but failed because the fixture had not saved
an English reader version. No export bypass was added. Continuation05 adds the
English version through the protected synthetic translation path and passes:
two root outcomes, two translation revisions, strategy revision, five-stage child,
replay/isolation, lock negative controls and four actual protected PDF exports.
EN/CN/TW root PDFs and CN child each contain 18 pages, exact saved strategy hashes,
searchable text and source links. Independent link inspection resolved all
155/169 internal targets and 23 source URLs per file. Export and cross-owner
404 checks left source/model calls and ledger counters unchanged. All72 pages
were rendered with Poppler; selected complete cover, strategy, Evidence and
provenance pages were visually inspected. PDF layout code is unchanged; this
checks newly coordinated saved outputs, not live model or translation quality.
The earlier missing-version failure remains retained. Exact successful bytes,
SHA-256 values and request/report bindings are in product-pipeline.json.

The five latest labelled native containers were stopped and retained. Final
selected Python lint/format checks passed; the initial probe formatting failure,
pre-execution launcher parser error and exact-edit precondition stops remain in
the task logs. No real provider, production SQL or new account was used.

## Chrome fixture failure diagnosis — October 9

The first 200% attempt failed locally because the loaded browser fixture used
strategy_synthesis / strategy_review, while the product wire contract requires
strategic_synthesis / strategic_review. Own-task tool records place tab creation
at October 8 21:22:28Z, the literal fixture correction at 21:25:35Z, and its first
recorded reload at October 9 01:43:44Z. The fixture server explicitly disables
HMR. The open tab retained the malformed stage names after the file edit.
The original exception stack was not captured; preserved UI/request evidence,
this edit/load sequence and an exact invalid-stage negative control establish
the failure path. No production database, provider or model was involved.

The browser now uses a typed synthetic status builder inside the existing
TypeScript check scope. Its four states pass the real envelope/GET transport,
while the original wrong names remain rejected. The focused owner passes 37
cases and frontend typecheck passes. The fixture logs envelope rejection by
operation without storing private responses. Production validation is unchanged.
After an explicit reload of the same user-confirmed 200% tab, the final fixture
passed duplicate submission, held timeout, read-only retry and a running-to-
completed change during the held read: one POST, two status reads, correct saved
link and stable keyboard focus. Terminal dismissal returns focus to the research
heading. These checks resolve this fixture defect, not all remaining acceptance.

The original mouse attempt was obscured by expanded fixture controls and issued
zero POSTs; controls were collapsed before keyboard acceptance. The initial
timeline extractor formatted parsed timestamps as locale strings and emitted no
events; that file is retained as invalid evidence. Typed UTC comparison produced
the usable timeline02. Exact logs, PNG and hashes remain task-local. No dependency
repair, Git delivery or new production acceptance is claimed.

## Request-bound notices and final Chrome acceptance — October 9

A recovered request exposed a second presentation defect: the recovery panel
updated but the generation area retained its first pending/network notice.
Transient messages now carry the tab-local product UUID, separate from the
diagnostic request ID and never accepted as wire error metadata. Only a verified
status for that exact request supersedes its transient message. Failed status
reads retain it; unrelated requests, ordinary reads and definite daily refusals
remain visible. Completion/dismissal and account invalidation cannot resurrect
the old notice. Presentation changes perform no dispatch or status read.

The new notice cases plus product-request/workflow owners passed 77 tests;
frontend typecheck passed. Cases include running/completed/partial/failed,
unresolved reads, distinct requests, unchanged Evidence/admission errors and
late rendering after dismissal. The actual BFF workflow verifies the UUID binding
and one POST with subsequent GET only.

The same user-confirmed Chrome200% tab was explicitly reloaded after the edits.
English duplicate submission, held status timeout, explicit retry and completion
used one product POST and two status reads. Retry focus stayed on the stable
status container; old generation alerts disappeared after the verified result.
Dismissal returned focus to the research heading and did not revive the alert.
Simplified Chinese daily refusal showed its full specific explanation and
localized timezone/reset. Traditional Chinese partial completion retained its
required-stage limitation and saved-report link; keyboard reopening and existing
language/Evidence reads exposed 36 retained synthetic facts without another POST.
Each language retained viewport768 / document760 CSS pixels with no horizontal
overflow. These dimensions support layout only; the user's same-tab confirmation
owns the 200% claim.

The final request log has three explicit synthetic POSTs: English recovery,
one definite daily refusal, and Traditional partial completion. No fixture guard
rejection occurred. PNGs and product-notice-browser04.json preserve actual UI,
request counts and console observation. No live generation, native browser
download or replacement of the earlier formal vector-PDF evidence is claimed.

## Deployment sequence and recovery boundaries

Read-only Render observation at 2026-10-08T21:56Z confirmed After CI Checks Pass,
the repository's build/start commands, empty Pre-Deploy, /health/ready and the
five exact ignored documentation paths. The live build was ce21dcbce36ec60008d3f58c2cd8241220379777,
deploy dep-db3musgm7kps73fb2vh0. Native comparison to pushed main dab928d7 found
only six documentation files changed, with no intervening executable difference.
No setting, secret or production state was changed. The first navigation wait
timed out, then the same tab loaded successfully; it was not a deployment error.
The candidate's post-CI deployed SHA/readiness must still be observed. Sequence:

1. Finish the product and browser gates, then deliver the fixed candidate through
   native Git and its actual required material CI. Let the compatible candidate
   deploy against SC20; verify the live SHA and readiness before any migration.
2. Prepare the exact production checklist with current restore-point evidence,
   expected SC20/catalog identity, operation/queue inventory and authorization.
   Preserve the current account admission and cost configuration for readback.
3. Within the independently authorized window, close new research admission,
   drain/fence owned execution under its existing rules and stop the service.
   Install the pinned r1dp0052 migration atomically, without activating pending
   public thresholds or changing budget/concurrency limits.
4. Independently read back SC21/catalog/privileges and retained fees, accounts and
   reports; restart the same candidate and restore only the prior allowed
   admission after the affected-path checks pass.

A migration failure before commit rolls back and retains SC20 with the same
compatible code. A failed post-commit readback keeps research closed: do not
blindly downgrade the database or deploy an SC20-only binary over SC21. Diagnose
and repair forward within authority, or use an explicitly reviewed restore plan.
No schema fallback, permission weakening or auto-retry is authorized by this
sequence. Concrete IDs, SHA, hashes and acceptance commands belong in the final
adoption checklist once the remaining gates pass.

Native verifier:
[SC21 verifier](../../backend/tools/verification/daily_product_pg.py).
It includes the fee/auth, completion, source and login/pre-auth contention
probes. Logs and exact file hashes are retained in the task-owned checkpoint.

## Material CI failure and dependency baseline

Material 5d0ebba25688de4a25a16b130f9a48121991a77c was FF-pushed with fresh native
and connector agreement. GMI CI run37873691266/job113637243647 failed on
2026-10-09: the clean resolver installed Pydantic2.14.0/core2.50.0, while the
local native/product/browser baseline used Pydantic2.13.5/core2.46.5. Mypy1.20.2
was identical. The new TypeForm signatures rejected six dynamically constructed
field annotations and two discriminated adapters (ten errors across three
unchanged files). Ruff passed; remaining typing/runtime/frontend/extension gates
were skipped, NOT PASSED. No production migration followed this failure.

The scoped correction pins Pydantic2.13.5 in the authoritative manifest, retaining
its exact core dependency and the accepted schema/serialization baseline instead
of silently adopting a new minor during delivery. This is a compatibility pin,
not a claim of Pydantic2.14 support or a complete dependency lock/security audit.
No assertions or type gates were weakened; no local install or Setup/configuration
change was performed. Current-worktree authority and pip check passed; the three
failing inputs pass focused Linux typing, and118 selection/choice/continuation
regressions pass on the retained version. The complete corrected material CI must
include the original still-unrun frontend and extension gates via the existing
full workflow_dispatch path; a backend-only push gate alone is insufficient.
The three-workspace dependency maintenance remains separate and incomplete.

## Full-suite fixture integration correction

After the Pydantic pin, run37874573088/job113640081345 passed both complete
typing targets, then failed backend pytest with122 failures,12098 passes and
two skips. The already queued full dispatch run37874625962 was not an unchanged
retry requested after that failure. CLI, frontend and extension acceptance
remain unpassed until a corrected full run finishes.

The failures were traced to legacy fixture interfaces: the shared command probe
and frozen-model UoW lacked daily_products.lock_execution; a metadata error
observer rejected the new operation keyword; the disconnect worker/request
fixtures lacked the product-request keyword, runtime field and raw header scope;
and five route inventories omitted GET /api/v1/research-products/{request_id}.
The corrected legacy probes explicitly reject required=True, so they cannot
stand in for native product admission. The exact route-set assertions now include
only the new read-only endpoint. Provider dispatch, cancellation, fee settlement,
capture, owner/session isolation and disabled-surface assertions are retained.
No production code, timeout, retry count, schema or security boundary changed.

All20 previously failing test files pass locally (412 cases, exit0, empty stderr)
in a fresh probed external temp root. Ruff format/check and focused Linux mypy
pass on the nine changed test files. An initial focused typing command omitted
src from the search path and produced253 errors, including one genuinely missing
fixture annotation; the command-scoped MYPYPATH and annotation were corrected
without ignoring imports or changing configuration. The first exact-edit attempt
to insert a fixture method was rejected before writing because its context was
too narrow; a larger count-checked literal succeeded. Full corrected suites
remain CI-owned; earlier native SQL/browser/PDF evidence is unaffected.

## Frontend fixture integration and adoption rehearsal

On 2026-10-09, backend-scoped run37875891481/job113644315840 passed complete
Linux/win32 typing, Ruff,12220 backend tests (two skips) and both guarded CLI
paths. Full dispatch run37875970724/job113646164110 also passed those gates and
frontend typing, then failed frontend tests:1373 passed and23 failed in two
files. Subsequent build/loader/extension steps were skipped, NOT PASSED.

Twenty-two failures came from privateSelectedProduct's mocked workflow missing
the new products store. It now supplies the actual idle store, whose unused
read rejects explicitly. The remaining combined insufficient/503/401 test
incorrectly required a third identical generation after an unknown503. The
existing deduplication correctly refused that POST, so its scripted401 was never
dispatched. The corrected tests separately prove insufficient evidence, one
read-only recovery GET and no duplicate generation after503, and private-state
cleanup on a genuinely dispatched401. No runtime behavior, assertion coverage,
timeout, retry, worker, isolation or dependency changed. The five owning/recovery
files pass59 tests locally in28.01s, with exit0 and empty stderr; frontend
typecheck passes. The required corrected full CI remains outstanding.

The exact production adoption controller was separately rehearsed against
synthetic PostgreSQL18.6 restricted roles: preflight, close, migrate, independent
verify and restore. The successful fifth run retained all prior rows, a synthetic
265572000 usd_nano unknown-cost hold, two execution slots and original admission.
Close and migration rollback probes preserved SC20; the committed candidate
produced the expected SC21 catalog, empty product journal and inactive public
policy. Stage order, deadline, principal, stop/restart proof, duplicate-phase and
terminal-failure guards passed. Ten invalid URL cases and eight missing approval,
CI, restore-point or window cases were rejected without database/provider I/O.

Four failed rehearsal preparations are retained: a missing risk-control row
needed an explicit null digest; the operator could not read Alembic metadata;
direct execution of a contract-version helper was intentionally ungranted; and
the rehearsal's own revision read omitted the existing schema-owner role.
Corrections used the current authorized metadata readers and migration role;
no production or test-role grant was widened. All five rehearsal containers were
stopped and retained. These synthetic results neither authorize production
writes nor prove production inventory. Candidate CI, live compatibility and
fresh adoption preconditions remain mandatory.

## October9 bounded production adoption

The corrected material ends at07dbccf0912982eded80fdaff8dea7464da5f132.
Full CI37878370471/job113652067221 passed12220 backend cases/two existing skips,
959-file Linux/win32 typing,1262-file Ruff/format, two guarded CLI paths,
1397 frontend cases/115 files,162 extension cases/15 files, both builds and the
protected loader. The queued duplicate37878461536 was canceled before execution,
not passed. Status commit24c7e343621204d15f7a2fe560ed9d783ca82493 passed its
docs-only CI37879931963/job113657045841. This supersedes the earlier outstanding
CI/Git checkpoint only; its original failures remain above.

Render had automatically deployed07dbccf as dep-db45vi142hec73c78an0, with
startup03:32:04Z and Live03:32:06Z. An earlier direct browser health request was
client-blocked, not passed. The first authorized migration controller stopped
during local initialization: a Windows Git child inherited the input pipe being
read by the controller's thread. No database phase or service change occurred.
The cause was reproduced; Git stdin=DEVNULL passed in0.053s, and the complete
interactive entry became ready in2.335s with zero database actions. The unchanged
SQL/phase controller and corrected entry retained all10 URL and8 scope guards.

The user separately approved a new04:05:23–04:35:23Z window. Native/connector main
again agreed on24c7e34; Neon production showed a7-day history window, earliest
October2 00:06 America/New_York. No backup was created or restored. Browser-tool
launcher construction then hit unavailable process globals/imports and an
unbound handle. Its uninitialized child received no credentials or phase command,
was positively identified and stopped. A declared handle and verified minimal
Windows/Git environment allowed one initialized controller; no database phase
was replayed.

| UTC event | Independently observed result |
| --- | --- |
|04:09:47.699588 | SC20 preflight passed; active0/max2, idle queue/recovery and existing policy fingerprints |
|04:10:31.682369 | Original admission recorded and research closed; all other state preserved |
| Before04:11:00 | Render visibly Suspended; exact service unchanged |
|04:11:52.581473 | Atomic r1dp0052 migration committed |
|04:12:47.408991 | Fresh connections verified SC21 catalog/ACL, inactive public policy, empty new journal and unchanged prior fees/settings |
|04:13:38 onward | Render resumed as dep-db46jsks728c739oiktg at24c7e34; docs-only successor has the same material code |
|04:14:59 | Application startup complete; subsequent Render health gate reported Deploy succeeded / Live |
|04:16:55.347922 | Original research admission restored; independent readback retained max2, spent324099545 and held531144000 usd_nano |
|04:17:15.907 | Controller exited0 and the production write window closed |
|04:19:27.927 | Chrome saved-report readback completed after the user restored an expired login |

The accepted catalog SHA-256 is
`b85b58b30659e294f47834a757ba1e056dc819f618df8446ca07d9dd7c73cb31`.
Minimal controller receipt SHA-256:
`bc2521371b78e6d2f46cfae72ee3d00a97a26a6314f29b10f4bf2765e31e8737`.
Saved-reading receipt SHA-256:
`0326bce8d735c6ceea108f6e2d7b133a8edf470ad6904d86f028952006c56947`.
Both failed initialization records, the uninitialized launcher cleanup, original
receipts and actual JPEG Live screenshot remain in the task-owned evidence root;
no secret or report body is copied into this repository.

The existing account Library returned three reports and its capacity. Existing
Sekiro English rendered14 sections,44/44 Evidence facts, saved1920×1080 artwork,
an enabled PDF control and no visible read alerts. No strategic section was
displayed on that historical report; this is not new strategic-analysis
acceptance. No new report, translation or strategy was requested; no new PDF
download, source collection or three-account paid generation was performed.
Original gmltest3/attempt11 baselines retain their earlier scope.

## Remaining acceptance and scope

Production now uses r1dp0052 / gml-security-v21-daily-product. This supersedes
only the previous unadopted SC21/schema status. Unknown fees remain reserved;
public policy activation, fee/concurrency expansion and plan changes were not
part of this operation. The two execution slots, USD7 service and separate
source/image/custody boundaries remain.

Protected root/child/extension execution and formal multilingual vector exports
retain the earlier synthetic native/browser evidence; real200% and CSS-width
checks remain separate. No new full local suites or native download are claimed
by this production receipt. Public parameters, remaining original-account
fairness/capacity, administrator work, unified A–D, quality comparison and final
three-workspace dependency/security acceptance remain open. E is separate.

Documentation review covered AGENTS, handoff, README, architecture/workflow
owners, positioning, sample classification and the relocated legacy sample.
Only this primary record, the adopted runtime index and compact handoff/history
status are affected by the production receipt. Existing public capability and
source limits remain accurate; no PR, tag or Release is part of this slice.
