# Phase 6G — R4: Five-Report Capacity Hard Guard, Explicit User Deletion UX, and Bounded Offline/PostgreSQL Acceptance

## Scope and owners

Starting pushed main: `a393a190906a03aa4c142d8281e1163246fff804`, tree
`ab443149b61d8b02bba5c786425924c6b721ec92`, sole parent
`0415f68e3dcf176a8cd8d86188d84cea74d57c16`.
The approved slice changes protected report admission/publication, its shared React
workflow and deletion copy, focused acceptance and affected documentation.
[PROJECT_HANDOFF](../../../PROJECT_HANDOFF.md) owns material/status delivery and exact CI
and deployment evidence. This record is not a replacement for G17AH's sole 34-row/DA
authority or the existing R1–R8/source/custody records.

Backend owners are the existing owned-history service/PG repository, paid research
execution and continuation handlers, finite response models and metadata validator.
Frontend owners are the session report workflow, existing research/regeneration/
history workspaces and one capacity notice. Tests below own bounded acceptance.
No schema, DDL, migration, provider, model, SDK, pricing, research-cost policy, source method,
extension, CI classifier, dependency, Environment or production switch is changed.

## Protected capacity and compatibility

All seven families (`igdb`, `wikidata`, `combined`, `steam`,
`steam_browser`, `feedback`, `feedback_browser`) share five active reports
per owner. Every root and child uses one slot; retired rows use none. Normal
publication never evicts. Explicit owner deletion frees one slot and preserves
the existing noncascading parent/child and tombstone rules. Deleted or invalid
parents cannot authorize regeneration. Optional local filesystem/global latest-five
history remains unchanged.

The short fail-closed owner history read finishes before reserve, source or model
work. It covers all five direct operations through paid execution, initial browser
begin and submit, regeneration intent/run and browser-child begin/submit. Search,
history/list/detail, exact artifact access, deletion and cancellation remain usable.
This early read is not a reservation and does not eliminate a later race.

Final publication locks the active owner, handles exact replay, validates the
complete bounded active set, rejects a true new report at five, then inserts the
metadata and two immutable artifacts in one transaction. More than five is an
integrity error, including replay; nothing is auto-repaired. Exact replay at five
still succeeds. No report transaction spans source/model work. Independent owners
do not share the report lock. Commit uncertainty, reconciliation and clean-close
rules remain distinct.

Early full rejection is the finite `report_capacity_full` error with no new
cost/source/model work. A late full rejection keeps the generated result/current
exports and uses the existing capture `conflict` plus a finite warning explaining
that it was not saved and completed research usage still applies. The five capture
states are unchanged. Dispatched known costs settle/close normally; no refund,
free retry, automatic deletion or regeneration follows.

Current list/new-row retention policy is exactly `per_user_five_explicit_delete`.
The validator additionally accepts exactly the historical `per_user_latest_five`
dictionary. Historical active records, eviction tombstones, v1/v2 metadata,
lineage, original bytes/hashes, reads, downloads, exports and deletion stay
compatible; no stored record is rewritten. Old binaries may reject new metadata
or restore auto-eviction: keep research closed and verify compatibility before
reopening after rollback. No production rollback/restore was exercised.

## User flow and session boundaries

One in-memory snapshot belongs to the current AccountSession hard epoch and is
shared across protected components; it is never localStorage or cross-account
state. Counts 0–3 display normally; 4/5 says one slot remains; 5/5 asks the user to
delete and offers Manage saved reports into the existing history. Creating actions
are disabled and the workflow also rejects programmatic generation when full or
unknown. Loading/failure never becomes a fictitious 0/5.

Entry, confirmed save/delete, capacity rejection and explicit Refresh trigger a
coalesced history read. There is no polling or automatic research retry. The
delete dialog identifies title, family, saved time and ID, states one-slot release,
noncascade and the limited scope: costs/audit/tombstones, downloaded copies and
independent backups remain; neither secure erase nor full account deletion is
claimed. Cancel sends no delete. Pending/failed/unknown deletion invalidates
capacity without optimistic decrement; only server confirmation/read-back can
restore it. Freeing capacity never resumes a blocked generation/intent.

F.1 soft checks retain legal in-flight results; F.2 consumed pairing admission
remains separate from submitted settlement. Hard invalidation cancels/hides old
private work and prevents late old counts/results from entering a new epoch.

## Bounded acceptance and retained failures

All fixtures are synthetic. No real account/report, production PG, real source,
model, extension Send, secret, .env, Cookie/storage or old private receipt was read
or used.

| Gate | Actual local evidence |
| --- | --- |
| Affected Python static | Ruff check/format and strict mypy: 15 files passed |
| Focused backend | Combined eight-file selection: 346 passed; subsequent capacity/API/export selection: 139 passed (overlaps, not added) |
| Actual React/workflow | Existing affected four-file selection: 102 passed; new capacity suite: 12 passed; final history/capacity/account selection after copy correction: 31 passed (overlaps) |
| Type/build | TypeScript passed; protected same-origin production build and production bundle loader passed (6 assets); existing >500kB chunk warning retained |
| Real task PG | PostgreSQL 18.6 / schema r4ad0015; six named bounded checkpoints passed |
| Browser | Built-in browser, actual App/workspaces with synthetic transport: 320/390/640 CSS px reflow, keyboard history focus, dialog identity/cancel/focus return, disposable-fixture deletion 5→4 and unknown/manual refresh; no horizontal overflow; final corrected-page console had no new errors; captured requests were localhost assets with no loading failures |

The PG verifier uses the existing foundation helpers, task GUID labels, independent
connections and observed owner-lock waits/barriers: last-slot race, full/full
rejection, unchanged originals, A/B isolation, delete/publication, root/child
noncascade, historical policy/eviction compatibility, replay/overfull integrity,
real commit/close failure boundaries and reconciliation. Two operations both
passed early 4/5 admission; one saved and one finally conflicted. Four synthetic
model stages settled; final synthetic spent=1760 usd_nano, held=0, active=0.
The source/model pause had no open report transaction. This PG service/cost test
and the separately composed actual BFF+doubles tests are distinct evidence,
not a claim of real hosted BFF/provider execution.

First failures are retained, not relabeled passes: old DTO/test request expectations;
an incorrectly targeted synthetic read-failure hook; two new component tests using
the wrong selected-family button; initial TypeScript narrowing/fetch typing;
mypy flat-test-module/import-export/operation typing; affected Ruff formatting;
and the first PG run's uninitialized synthetic global cost row after its first
five checkpoints. Bounded test/type/fixture corrections retained assertions and
the fresh PG rerun passed all six. A transient development HMR error from an
undefined copy-condition variable was corrected to the existing mode field before
final type/component/browser checks. No retries, skipped tests, assertion reduction
or timeout increase was added. Initial sandbox Git failures were excluded
environment attempts; the supported widened native-Git path succeeded without
proxy or configuration changes.

Initial material CI 35409443442 on exact `0ba31cbcb91f85435917110c4baa3213fe5f4653`
classified business/all/true and failed full mypy on one stale current-list DTO
policy assertion. Subsequent product steps were skipped, not passed. The bounded
correction updates that backend assertion, clarifies the frontend test name and
asserts rejection of the historical policy in the current list DTO; historical
stored-policy acceptance remains covered separately. The backend DTO suite passed
31 tests. An isolated single-file mypy invocation lacked its existing source/test
module context; that incomplete invocation was excluded and rerun with the four
explicit module owners (passed); the paired wire suite passed 28 tests.

Second CI 35409721318 on `d75123255d833dac91c6b8d4ab12d2e308707b3c`
passed full linux/win32 mypy (428 files each), then failed five parameter cases
of the old no-history-read assertion: 7873 passed, 5 failed, 2 skipped. The new
contract requires one early owner capacity read. Its correction asserts exactly
that read, its owner/absent report ID and off-event-loop thread, preserving the
no-publication boundary; the full runtime unit module passed 18 tests. Finite
capacity error/warning wire assertions also reject fabricated refund messaging.
Third CI 35410299256 on `bac142527a8c79a1d33decf3fbb1fbabd3115a09` passed
full backend (7878 passed, 2 skipped), both mypy targets and all seven CLI paths.
Frontend finished with 65 files/1082 tests passed and 2 files/36 tests failed:
the old handoff/Store fixtures omitted the new capacity GET response and retained
the old request counts. The correction supplies synthetic capacity and asserts
its exact entry/post-save reads; all 36 tests passed locally with expiry,
single-dispatch, cancellation and session assertions intact. Production code,
timeouts and CI configuration are unchanged. Subsequent CI build/extension steps
were skipped, not passed. PROJECT_HANDOFF records final exact CI evidence.

Task PG containers/volumes were label-verified and removed. The local Vite
process/tab and two temporary smoke source files were removed; synthetic evidence
and isolated test caches remain outside Git. Real Chrome 200% page zoom, native
Windows picker/Save As, filesystem download read-back, actual owner delete/export,
real concurrent generation and hosted user acceptance were NOT RUN in this slice.
320/390/640 viewport evidence is not real zoom evidence. Full backend pytest,
linux/win32 mypy, seven offline CLI paths, complete frontend and extension gates
belong to actual material CI under the unchanged complete-diff classifier.

## Custody, production and remaining route

Start UTC was 2026-09-18 around 17:43; fresh 2026-09-19T00:20:32Z recheck still
preceded all deadlines. Final UTC/deadline status is recorded with delivery.
The five archived active roots (combined Hades, direct/browser Store, browser/direct
Reviews) were not read, changed, copied, deleted or evicted. The two previously
user-deleted roots remain historical; no restoration or repeated deletion occurred.

| Existing custody object | Unchanged deadline (UTC) |
| --- | --- |
| R2 branch br-empty-cloud-ardwji9z | 2026-09-22T00:13:59.317150Z |
| Three old active reports and br-snowy-credit-arlislu6 / br-old-paper-ar7pfas0 | 2026-09-22T16:29:28.551199Z |
| Original and (1) JSON downloads | 2026-09-22T16:32:25.113694Z |
| Original and (1) Markdown downloads | 2026-09-22T16:33:15.021781Z |
| Two new Reviews roots and necessary safe live receipts | 2026-09-25T16:00:00Z |

Capacity does not discharge custody, backup, recovery or full-account obligations.
No TTL, reminder, monitoring or automatic cleanup was added. Archived global/A
spent=29,045,550 and cap=2,150,006,630 usd_nano are separate scope readings,
not sums or renewed authority; no production recount was made. Existing checksPass
auto-deploy/normal startup is an authorized production side effect. No manual
deploy/restart/wake or switch/eligibility/allowance change is authorized here.
Exact deployment/source/status and associated closed startup are separately checked
read-only or explicitly marked unverified.

R1 persistent cost, R2 wiring/migration, R3 originals and R4 metadata/Store/two-game
Reviews acceptance (including first failure, separately approved correction/retry
and closed end state) remain. This slice does not rerun live work. R4 children,
multi-game quality, real owner export/scoped deletion/full closure, sustainable
research/author controls/quotas/source abuse and custody/recovery remain open.
R5 public signup/verification/recovery/mail/abuse/support remains in the route;
R6 combines seven workstreams and real value, R7 binds exact version/main/tree/
build/deployment/evidence/migration/rollback to a separate release contract,
and R8 is bounded post-release maintenance.

The seven workstreams and independent OpenCritic/IsThereAnyDeal/Gamalytic branch
remain: at least one new information dimension accepted for Minimum, all three
Preferred, each requiring its own use/access/method/cost go-no-go. Combined remains
IGDB+Wikidata. At least three nondevelopers across four games remains the real
feedback target; agent/developer testing does not count. Legacy stays local/opt-in,
Project PG unscheduled, local and direct Render use remain, keys server-side/no
BYOK. DA/6a/6b/W8 are not globally closed. G17AG amended-byte final regression is
**OMITTED BY USER — NOT PASSED**. Full L3/generic proof/enterprise HA is not made
a universal prerequisite; existing v0.9 tag/Release stays untouched.

## Material manifest

The initial material contains 37 files; CI assertion/fixture corrections add the
existing backend DTO/direct-runtime and frontend handoff/Store tests, for this
41-file combined material manifest. The compact post-push correction records
delivery in PROJECT_HANDOFF.md and docs/history/milestone_history.md. It also
marks the source matrix's old next-candidate wording as historical and records
that bounded documentation alignment here; production/test bytes stay fixed.

- `PROJECT_HANDOFF.md`
- `README.md`
- `backend/README.md`
- `backend/src/game_market_intel/api/bff_direct_research_http.py`
- `backend/src/game_market_intel/api/bff_direct_research_models.py`
- `backend/src/game_market_intel/api/bff_direct_research_runtime.py`
- `backend/src/game_market_intel/api/bff_report_continuation_http.py`
- `backend/src/game_market_intel/api/bff_report_history_models.py`
- `backend/src/game_market_intel/api/bff_research_http_common.py`
- `backend/src/game_market_intel/research_reports/report_history_validation.py`
- `backend/src/game_market_intel/services/owned_report_history.py`
- `backend/src/game_market_intel/storage/postgresql/report_history_repositories.py`
- `backend/src/game_market_intel/storage/report_history_records.py`
- `backend/tests/integration/test_bff_report_capacity_api.py`
- `backend/tests/integration/test_bff_report_history_api.py`
- `backend/tests/unit/test_account_export.py`
- `backend/tests/unit/test_bff_direct_research_runtime.py`
- `backend/tests/unit/test_bff_report_history_models.py`
- `backend/tests/unit/test_report_capacity_guard.py`
- `backend/tools/verification/report_capacity_postgresql.py`
- `docs/architecture.md`
- `docs/history/milestone_history.md`
- `docs/phase_6g_r4_live_bilingual_reviews.md`
- `docs/phase_6g_r4_report_capacity_guard.md`
- `docs/v1_source_support_matrix.md`
- `frontend/src/AccountUx.test.tsx`
- `frontend/src/App.tsx`
- `frontend/src/AutomaticReportRegenerationWorkspace.tsx`
- `frontend/src/AutomaticResearchReportWorkspace.tsx`
- `frontend/src/ForegroundContinuity.test.tsx`
- `frontend/src/GameMatchTechnicalPreviewWorkspace.tsx`
- `frontend/src/RecentReportsWorkspace.tsx`
- `frontend/src/ReportCapacity.test.tsx`
- `frontend/src/SavedReportCapacity.tsx`
- `frontend/src/SteamBrowserHandoffSettlement.test.tsx`
- `frontend/src/SteamStoreReportAction.test.tsx`
- `frontend/src/bffWire.test.ts`
- `frontend/src/bffWire.ts`
- `frontend/src/reportWorkflow.test.tsx`
- `frontend/src/reportWorkflow.tsx`
- `frontend/src/test/capacityFetchFixture.ts`

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
