# Phase 6G-G18D - Authenticated Direct Research and PostgreSQL Capture

## 1. Decision, baseline and review provenance

The user approved this bounded backend/security/product integration slice on
2026-09-11. It connects existing aggregate identity search and five direct report
services to the existing authentication/session and owner-bound publication
boundaries. G17AK remains product scope authority; G17AH remains the sole
34-row/DA1-DA6 and release-critical scheduling authority. This document neither
creates a new research product nor replaces the report pipeline.

The native-Git and GitHub starting authority is B:

| Object | Exact identity |
| --- | --- |
| B SHA | 6d501944cb7007eab199f63b08df024224126e64 |
| B title | docs: record Phase 6G-G18C push status |
| B tree | 50cb9f41fe922928275c0d2ac4b17086d93c38b4 |
| B sole parent / G18C M | 7fd220b44c3a30548f9ad0ab72d00a46202ddbbb |
| G18C M title | feat: compose authenticated PostgreSQL report history HTTP |
| G18C M tree | 0b56843ff3a5c47be4a261fd949f7e798cb4f73d |
| G18C M sole parent | 8598b83ae8e414c3c8505aae44556c7dc553d0f1 |
| Protected infrastructure tree | da480614d66255311f5b31f908c68d699f9db336 |

Supplied independent G18C review: **Pass - bounded source/contract and delivery
review, with repository-recorded execution evidence accepted.** It checked
GitHub objects, report HTTP/models/runtime/app, PG verifier paths, execution
records and successor generation seams. It did not rerun tests/DB/browser,
inspect local worktrees, recompute all file hashes, or perform a repository-wide
security audit. This is supplied review, not a claim that Codex independently
reran G18C before this slice. This slice separately records its actual regression
and canonical executions below. Independent G18D closure/readiness review is
pending.

## 2. Exact surface and resource composition

create_report_bff_app gains only an explicit keyword-only
research_runtime_factory=None. It receives the already-created
BffReportHistoryRuntime and yields BffDirectResearchRuntime through an external
async resource context. build_direct_research_runtime fixes the five actual
service classes and requires every source/provider dependency at startup.
history is the app's actual history object. There is one auth runtime, report
service and authenticated UoW family; no new Engine or application factory.

| Entry | Disabled / enabled operations | Health capabilities |
| --- | --- | --- |
| Default filesystem app | 16 | 16 |
| Explicit local legacy app | 30 | 30 |
| Session-only BFF | 0 / 6 | No added health surface |
| Authentication-only BFF | 0 / 9 | No added health surface |
| Report BFF, research factory omitted | 0 / 13 | No added health surface |
| Same report BFF, explicit research factory supplied | 0 / 19 | No added health surface |

These are independent entry inventories, not default 35/35 and not a permanent
claim about the eventual hosted API total. Disabled mode evaluates neither
factory and performs no resource IO. Missing dependencies, wrong runtime
identity, creation failures and exit failures fail explicitly. Request
headers/query/body cannot enable research.

The existing BffHttpResources borrow/drain counter covers all 19 operations.
Startup enters history/auth and then research resources, validates identity and
configuration, and only then accepts borrowing. Shutdown stops new borrowing,
drains started requests including synchronous workers/publication settlement,
exits research resources, closes the auth adapter/client, then exits the
external Engine resource context. The external research context owns its
source/provider clients; the facade neither closes borrowed clients nor
creates per-request event loops.

| New method/path | Exact existing input and service |
| --- | --- |
| POST /api/v1/game-identities/matches/resolve | GameIdentityMatchResolveRequest; GameIdentityMatchService.resolve |
| POST /api/v1/research-reports/igdb-game-profile | SelectedIgdbResearchReportRequest; SelectedIgdbResearchReportService.run |
| POST /api/v1/research-reports/wikidata-game-profile | SelectedWikidataResearchReportRequest; SelectedWikidataResearchReportService.run |
| POST /api/v1/research-reports/igdb-wikidata-game-profile | SelectedIgdbWikidataResearchReportRequest; SelectedIgdbWikidataResearchReportService.run |
| POST /api/v1/research-reports/igdb-steam-store-profile | SelectedIgdbSteamResearchReportRequest; SelectedIgdbSteamResearchReportService.run |
| POST /api/v1/research-reports/igdb-steam-store-player-feedback | SelectedIgdbSteamResearchReportRequest; SelectedIgdbSteamPlayerFeedbackResearchReportService.run |

The original thirteen operations remain the nine authentication/session
operations plus list, detail, one artifact-kind download operation and delete.
No upload/import/publish/seed handler is added. In the extended composition,
reserved report write names that would otherwise meet a history dynamic-path
405 return 404 without invoking a handler. No anonymous filesystem/legacy app is
mounted. Browser, regeneration, Custom/Project and historical filesystem paths
remain unwired.

## 3. Request, identity and admission boundaries

All six resource-consuming POSTs use the existing mutation guard, including
search. Canonical HTTPS/Host, raw header/Cookie/framing limits, duplicate
metadata checks, same-origin Origin/Referer/Fetch Metadata, parameter-free
application/json, existing s1 and X-GMI-CSRF, and no query remain mandatory.

The new router owns a 65536-byte complete-body limit and the existing five-second
complete-read deadline. Before model construction it bounds lexical nesting to
32 and decoded JSON values/containers to 4096. It rejects duplicate decoded
keys, BOM, invalid UTF-8, unpaired surrogates, NaN/Infinity/overflowing nonfinite
numbers, trailing JSON, non-object roots and oversized bodies. It does not
truncate or repair. Existing request models are validated in JSON mode, retaining
legal arrays-to-tuples behavior. common.MAX_BODY_BYTES and the common empty-{}
body reader are unchanged.

Order is raw metadata and pure guard preflight, bounded body/model validation,
one real guard.authorize, then research admission and source/model work. All
pre-provider failures consume zero source/model calls. Owner and initial
session_id come only from the trusted authorization context. A successful
search or generated report undergoes a second real guard.authorize using the
original request Cookie/CSRF metadata. Both owner and session_id must still
match. Initial or completion refusal returns safe 401/403/503 and the original
session disposition; it publishes neither result nor report. Rotation cannot
silently transfer the request to another session.

Each authorization UoW closes before source/model execution. The completion
authorization closes before publication opens its independent owner-bound UoW.
This is a completion checkpoint, not distributed instantaneous revocation:
revocation after the checkpoint cannot retroactively cancel every commit/send.
Future React must discard old responses by account/session epoch.

The independent process-local research admission budget is:

| Flow | Rolling 60-second admissions | Concurrent in-flight |
| --- | --- | --- |
| Aggregate search | 30 | 1 |
| All five direct generation families combined | 10 | 1 |

Only successful initial authorization can consume admission. Failure does not
refund a timestamp; a slot releases after all started work and cleanup settle.
Excess requests receive immediate 429, without an unbounded queue. Only bounded
monotonic timestamps/counters are retained, never IP/query/Cookie/owner/report
data. Invalid or regressing monotonic time latches closed. Session/history calls
do not consume these slots. These are conservative single-process limits, not
per-user paid quota, distributed anti-abuse or a capacity SLA.

## 4. Pipeline, worker and Steam preservation

ResearchReportSyncExecutor exposes async run[T](Callable[[], T]) -> T.
Each existing selected service accepts a keyword-only optional executor.
The default inline adapter retains old caller ordering/results/errors/guards and
budgets. BFF composition provides the existing BffWorkerExecutor. Only the
complete run_research_report_from_validated_materials call enters that worker;
asynchronous source acquisition remains on its original event loop. Combined
deadlines/coverage/comparison, feedback filtering and 6/4/2 accepted-source
semantics, extraction/synthesis ordering and original no-retry behavior remain.

Cancellation before a phase prevents its dispatch. Async source cancellation
awaits cleanup. Once the synchronous worker starts, it settles before service
guards or resources release; it is not abandoned or force-killed. Known
cancellation before capture prevents publication. Once publication begins,
commit/close settles even when cancellation is pending. The whole workflow is
not unconditionally shielded. One bounded receive owner watches disconnect only
after full body reading. Guarantees apply to observed cancellation; inability
to observe a disconnect does not imply zero wasted provider cost. No cancel/job
HTTP endpoint, background job, queue, worker configuration or production timeout
is introduced.

October7 paid-disconnect amendment: the user's explicit preservation decision
supersedes only the above treatment of observed HTTP disconnection after durable
model dispatch. Such work continues to validation and owner-protected capture
within finite execution bounds. Explicit task cancellation, pre-dispatch cleanup,
completion authorization and publication guards remain. The precise
[implementation and verification record](../../project/model-wait-disconnect-preservation.md)
preserves the original failure evidence.

The October7 initial-language amendment extends that paid request owner to the
language already chosen in Generate. Only confirmed joint publication starts it;
the root releases its model slot before the language's separate queue/cost
admission. The same owner/session/credential proof must still authorize dispatch
and completion. Existing saved, pending, failed or unknown attempts are not
repeated by this continuation. Language failure preserves the immutable root;
response handling and reopening only read language status. Direct roots,
Steam-supplement roots and same-scope continuations share this publication owner.
No server-restart job, automatic retry, schema migration or production capacity
change is supplied. [Verification and limits](../../project/server-owned-report-language.md)
remain distinct from a new live acceptance.

Selected requests remain stateless selection context, not authentication
receipts, accepted evidence or permanent source truth. Sources are reacquired
and bindings revalidated. Steam still requires the explicit IGDB/Steam IDs and
titles; no automatic Steam choice, mismatch relaxation or source-family fallback
is permitted. Language/edition/match ambiguity retains existing semantics;
en/zh-Hans is not country or market representation.

Every Steam direct request constructs its own SteamBrowserHandoffCoordinator.
An age-gate grant can exist only in that temporary object. It is not saved,
shared, returned or paired, and begin/submit are never invoked. The safe
source_age_gate_required response explicitly states that this authenticated
entry has no browser continuation yet. A future owner/session-bound browser
flow must begin with fresh eligibility. Both browser-assisted families remain
part of selected v1.0, alongside all exact-scope regeneration; they are not
moved to Post-v1.0.

## 5. Public results and one publication attempt

Each family reuses its original selected_*_run_data projection, the corresponding
build_*_descriptor, the public pure automatic_report_history_save_request,
and G17AJ's OwnedAutomaticReportHistoryService.publish. The descriptor derives
only from the frozen request. Initial lineage is fixed to parent=None,
note=None and generation zero. No filesystem history service is constructed or
executed; transitive model imports do not grant filesystem IO.

Exact allowed result fields:

| Family | Fields |
| --- | --- |
| IGDB | operation, research_source, rendered_markdown, json_export, run_metadata |
| Wikidata | operation, research_source, rendered_markdown, json_export, run_metadata |
| Combined | operation, rendered_markdown, json_export, run_metadata |
| Steam Store | operation, research_sources, coverage, rendered_markdown, json_export, run_metadata |
| Steam Store + player feedback | operation, research_sources, coverage, rendered_markdown, json_export, run_metadata |

The combined outer export retains selection, coverage and comparison data.
Original partial/limitation/warning semantics remain public. Search preserves
the existing GameIdentityMatchResolveData, provider statuses/records, match
classification, relations, aggregation revision and safe warning meanings.

The closed data/warnings/errors envelope has generation data.result and
data.history_capture. Capture has exactly status, report_id and detail_path:

| Status | Meaning | detail_path |
| --- | --- | --- |
| saved | Legal committed=True, exact owner/ID/family binding, clean service close | /api/v1/reports/{validated report_id} |
| save_unavailable | No confirmable save result was obtained | null |
| commit_uncertain | AutomaticReportCommitUncertainError; durable outcome unknown | null |
| committed_response_unavailable | Commit returned but clean close failed | null |
| conflict | PersistenceConflictError; no overwrite or foreign-content read | null |

A valid generated result with successful completion authorization may return
200 with a fixed safe save warning for the latter four outcomes. Generation
success is distinct from saving confirmation. Owner unavailability, identity
refusal, invalid public/canonical data or impossible saved-result binding
returns no report data. There is no automatic retry, provider rerun, readback,
reconciliation write, compensation delete or filesystem fallback.

Before publication, the original family public-result limit, canonical artifact
1 MiB limit, PG projection 262144-byte limit and every capture outcome's worst
serialized envelope are validated. The direct generation envelope cap is
16777216 bytes; ordinary errors are at most 16384 bytes. Escaped/non-ASCII bytes
are counted without truncation. Pure preparation validates the HTTP-to-storage
trust boundary; the unchanged G17AJ service repeats its own defensive validation
at its write boundary. It retains exact two artifacts, metadata-v2/lineage-v2,
owner lock, latest-five, immutable initial lineage, replay/conflict and ID order.

Only one publish is attempted. If response assembly fails after publication, a
bounded report_publication_response_unavailable error replaces the result; no
second write/generation occurs. A failed network send cannot guarantee delivery
of any replacement response and does not prove rollback. PostgreSQL replay is
not HTTP generation idempotency: repeated POST may consume models again and
create another report_id.

No descriptor, owner/session UUID, raw review/reviewer identity, credentials,
private source payload, SQL exception or internal record is projected. Fixed
safe codes/messages are used; raw exception text and Pydantic input are never
returned. Selected public report prose is not blindly string-scrubbed. All
responses retain no-store/no-cache/nosniff/no-referrer and applicable Vary.
Only an original session disposition may clear a Cookie; no new c1/s1, rotation,
renewal, CORS permission, token streaming or partial report is introduced.

## 6. Approved owners and execution record

New production owners are api/bff_direct_research_models.py,
api/bff_direct_research_runtime.py, api/bff_direct_research_http.py,
api/bff_research_admission.py and services/research_report_execution.py.
Modified production owners are api/bff_report_app.py and the five selected
report services named in Section 2, with only their optional synchronous
executor seam changed. Prefix all these paths with
backend/src/game_market_intel/.

The only tooling changes are backend/tools/verification/postgresql_foundation.py
and backend/tests/unit/test_postgresql_foundation_verifier.py. The new tests
are the five unit owners test_bff_direct_research_models.py,
test_bff_direct_research_runtime.py, test_bff_direct_research_http.py,
test_bff_research_admission.py and test_research_report_execution.py, plus
backend/tests/integration/test_bff_direct_research_api.py.

Located original preservation owners, actually executed without modification:

- backend/tests/integration/test_backend_igdb_steam_store_report_api.py
- backend/tests/integration/test_backend_report_regeneration_api.py
- backend/tests/integration/test_backend_selected_igdb_report_api.py
- backend/tests/integration/test_backend_selected_igdb_wikidata_report_api.py
- backend/tests/integration/test_backend_selected_wikidata_report_api.py
- backend/tests/integration/test_backend_steam_browser_handoff_api.py
- backend/tests/integration/test_backend_steam_player_feedback_report_api.py
- backend/tests/integration/test_bff_report_history_api.py
- backend/tests/integration/test_research_report_g9b_runtime.py
- backend/tests/test_offline_execution_contract.py
- backend/tests/unit/test_bff_report_history_runtime.py

The browser harness backend/tests/acceptance_g11a_browser_app.py was located;
its browser execution is not required for unchanged frontend/WebExtension bytes.
No old test was deleted/skipped/weakened or changed to obtain a pass.

| Required gate | Actual result |
| --- | --- |
| Setup/interpreter/editable/import health | Passed live authority/import checks and pip check; supporting README marker drift is qualified below |
| Focused new HTTP/models/runtime/admission/executor plus canonical verifier unit owner | 274 passed, 1 warning, 10.99 seconds; 241 new cases plus 33 retained verifier cases |
| Original five-service/browser-shared/regeneration/history preservation manifest above | 257 passed, 1 warning, 13.68 seconds; no old test edits |
| Final Ruff format/check | Passed, 382 files already formatted |
| Final mypy src tests and modified verifier | Passed, 358 files |
| Final clean full backend | 6119 passed, 25 existing warnings, 220.68 seconds; outer measured 224.04 seconds within 600 seconds |
| Final synthetic-hostile full backend | 6119 passed, 25 existing warnings, 232.33 seconds; outer measured 235.29 seconds within 600 seconds |
| Canonical offline CLI | 7 paths, 8 outputs, 0 provider calls, outbound guard active; 8.47 seconds outer measured |
| Canonical real PostgreSQL, final corrected CLI summary | Passed, 42.32 seconds within 240 seconds; mandatory skips 0; complete cleanup |
| Surface/default import/no-startup-DB preservation | Passed in focused/full suites; independent 16/16, 30/30, 0/6, 0/9, 0/13 and 0/19 inventories |
| Scope/privacy/encoding/protected bytes | 23 approved paths: 12 added, 11 modified; all 866 other B tracked files unchanged; original AGENTS bytes preserved around the short relationship |

The real-PG invocation measured PostgreSQL 18.6, server_version_num=180006,
under the unchanged 180006 <= version < 190000 gate. It retained g17aj0013 and
actually measured 13 revisions / 8 tables / 107 columns / 36 indexes /
32 policies / 14 functions. It passed G18C29, G18B20, G18A15, G17AI225,
G17AJ112 and the original role/grant/RLS/pool/concurrency/ownership/full-migration
and downgrade/re-upgrade matrices. All three original BFF PG stage function
bodies remain byte-identical to B.

The new finite direct stage measured 25 cases, 24 synthetic source-boundary
calls and 22 synthetic model logical calls. Eleven actual report pipelines used
one extraction and one synthesis each: seven successful publication flows
cover all five direct families and per-owner latest-five, followed by four
durability fault flows. Two owners originate from real G18B HTTP signup/callback
and bootstrap, not seeded report success. The generated canonical Markdown/JSON,
PG BYTEA and G18C download bytes/length/hash match the same report. User B remains
isolated from user A's sixth-report eviction; cross-owner reads remain absent.
Existing G17AJ/G18C controlled fixtures separately retain same-ID/conflict/replay
coverage and are not substituted for new generation evidence.

IGDB/Wikidata/Steam normalization, validated material, evidence/core, renderer,
export validation, public projection, descriptor/save preparation and PG
publication all execute. Synthetic replacement is limited to existing
identity/source transports/projections and the extractor/synthesizer client
boundary. Partial combined coverage and feedback 6/4/2 source coverage retain
their original pair/filter/budget semantics; en/zh-Hans and bilingual review
metadata execute without geographic inference.

The 22 model calls are logical synthetic calls, not zero model execution.
Real external provider/network calls are zero: pytest's unchanged pre-collection
outbound/real-client guards protect focused/full suites; the canonical direct PG
stage installs and attests the existing offline guards around its synthetic
OIDC/source/model execution. Task PostgreSQL uses only the explicit fresh
loopback libpq connection. No Auth0/Resend/IGDB/Wikidata/Steam/OpenAI live
request, .env/old URL/credential access, new image download or dependency install
was needed.

The final additions explicitly cover successful search followed by session/
account/database refusal, the unchanged real five-second complete-body deadline,
and transport-send failure after durable publication. Model cancellation,
source cleanup, completion refusal, admission retention and resource shutdown
are exercised without abandoned work. The send failure leaves one publication
and two logical model calls and does not claim a replacement can reach a closed
connection.

Two fresh task containers used the existing qualified image, random suffixes,
fresh ephemeral credentials and loopback-only ports. Each canonical run cleaned
its newly admitted fixtures before empty-only historical checks, then roles/
schema; its exact container and anonymous volume were removed with container
absence verified. Repository-external test logs and synthetic CLI outputs are
retained; nonessential recursive artifact cleanup is omitted, not claimed passed.
A redundant later sandbox Docker inventory read was denied; it did not invalidate
the preceding normal-user owned cleanup verification and was not retried.

The initial native Git fetch could not write task-local FETCH_HEAD in the
sandbox; a normal-user authorized command succeeded. This was a filesystem
permission failure, not diagnosed as DNS/proxy failure. No proxy/DNS/SSH/Clash,
safe.directory, ACL, ownership, package, lock or Environment configuration was
changed. Actual worktrees were enumerated: 41 total, 38 Windows worktrees clean
at admission and three previously recorded WSL prunable entries not inspected.
The historical WSL exception was not expanded.

Automatic Setup's schema-2 marker exists and matches this root/Python and all
five package/lock hashes. Its README hash matches G18A's exact README, while the
current pre-edit README equals B after G18B/G18C documentation additions.
This supporting-document hash is stale and was not called a full marker-hash
Pass. The exact current-worktree executable, editable direct_url, import root,
necessary imports and pip check passed. No install, upgrade, venv reconstruction
or marker rewrite occurred. Repository-external task temp directories were
probed before mandatory pytest/mypy use. Early exploratory mypy probes using a
local cache are excluded from required acceptance.

Failure evidence is retained: initial Steam fixtures omitted required Steam
facts (3 passed/2 failed) and were corrected at the synthetic extractor boundary;
initial account-status fixtures used the wrong projection field (18/4); the
frozen source-exception context-manager defect and reserved write-name 405
behavior were corrected (82/5, then 87 passed). Partial tests first named the
wrong export field (13/5), then incorrectly expected the negative review request
after a positive-stratum failure (16/2); the real atomic pair short circuit
remains unchanged. The complete focused batch first had an operation-count
inspection mistake and an omitted safe-summary mapping (265/2), then passed.
Scoped Ruff/mypy findings were fixed; the final added ASGI send test required
MutableMapping rather than dict in its callback annotation. Exact-edit
pre-write and post-write count guards fired; completed bytes were read back
without repeating a completed write. A PowerShell here-string parse failure ran no
Python/write; the following old five-test run is not additional coverage.
A full-suite launcher manifest path error occurred before pytest started and
was corrected to use repository-relative Git paths. The first CLI entry rejected
an output basename without its required GUID before any child command; a fresh
compliant basename passed. The first real-PG invocation passed in 43.76 seconds,
but its text summary omitted the new direct-stage counters. The existing stage
and return mapping had executed successfully; the CLI projection was corrected,
assertions were added, and a fresh task instance produced the complete final
summary in 42.32 seconds. Initial full clean/hostile executions passed 6112 cases
in 224.02/232.60 seconds before seven final acceptance cases were added; the
6119-case final runs above supersede that execution binding. These observations
remain distinct from successful final executions and do not establish generic
executor root-cause repair.

Final execution binding is SHA-256 of the ASCII JSON mapping of the following
repository-relative Python paths to their SHA-256 values, sort_keys=True and
separators=(',', ':'):
`39e9445772f7e092b80e321e42151d02ee0eb18a54070ddd99c0116c4ae37051`.

Both final full suites recorded this nineteen-file binding before execution;
the same bytes were checked again after completion and before delivery. The
second real-PG execution used these final production/verifier bytes. Its only
subsequent Python change was a test-only ASGI send callback annotation from dict
to MutableMapping, accepted by final mypy and both final full suites. The
274-case focused run precedes that annotation correction; the full suites
re-execute all its assertions. Documentation-only completion does not change the
Python execution binding.

| Bound Python path | SHA-256 |
| --- | --- |
| backend/src/game_market_intel/api/bff_direct_research_http.py | b7ee2e5423417cfdcd2417d6bdf052ad8a6f503daefe48954f1a693628558735 |
| backend/src/game_market_intel/api/bff_direct_research_models.py | 1c51f51b9a422d41465f6b7aa96b4223fbb6c0987b2b8c55c36758ef3852f632 |
| backend/src/game_market_intel/api/bff_direct_research_runtime.py | ada614921ccdd8f15a72edb564a30bef046bdd442e13719b234d7fa9b5fd7126 |
| backend/src/game_market_intel/api/bff_report_app.py | 68f3f2675a97ddb24e8d344d3ffa6e85b004afc82b78e0a970dbea2ae842a893 |
| backend/src/game_market_intel/api/bff_research_admission.py | 7db772669b252798134299dae75a1f1508ab04e1b80778fcec665e2b26805a18 |
| backend/src/game_market_intel/services/research_report_execution.py | 5a4d5948f23da5af0b98511731165efd4490b560e19357e073dfb0cfa5a1a5e9 |
| backend/src/game_market_intel/services/selected_igdb_research_report.py | bac00935f25e9eb858e83d6c574e8e4d2a3a50cc6820026051887a7bb00af7e3 |
| backend/src/game_market_intel/services/selected_igdb_steam_player_feedback_research_report.py | 6872f0f9467c57a07b467ffed313bd6004ed3bb5c1c261e021a4e8412e020622 |
| backend/src/game_market_intel/services/selected_igdb_steam_research_report.py | e8db166ba2d1d09a905cdd814cbdb4a0e99afa0e51d4941d8184cf780b610fa5 |
| backend/src/game_market_intel/services/selected_igdb_wikidata_research_report.py | f12c65868cd6967d77d44fae9e119b22553e293757e1b79e0dfe2d89a211ce9d |
| backend/src/game_market_intel/services/selected_wikidata_research_report.py | 3c0323151c216766597bbd6dbd185a2abe30ee2500c5dd1d3cecd9acf0336d08 |
| backend/tests/integration/test_bff_direct_research_api.py | 50c785daf410c3bc5dcef954862409dcd7948370e135c435eb077ec40ebad5d9 |
| backend/tests/unit/test_bff_direct_research_http.py | d397b107fd0d408f163caefa1d75eba10344b4943484695729f8c3e6f1849e60 |
| backend/tests/unit/test_bff_direct_research_models.py | 7a4bb608b7b2b08da196103780b0dea260ac078a2ed37ede38f40bc98bf5a065 |
| backend/tests/unit/test_bff_direct_research_runtime.py | d7b6c4560f59c249a0e33dc035b08dce780eae1d6568891bdc570a4822e69ae6 |
| backend/tests/unit/test_bff_research_admission.py | 42219e484e3244cb5b6d5b9d0e36874491699afa092a46214295e670f0826904 |
| backend/tests/unit/test_postgresql_foundation_verifier.py | 8e1724d826dac97713dfa383499494954d2e3534d63c85831231fc1c1f58c3d4 |
| backend/tests/unit/test_research_report_execution.py | 11fc0ec43a7bd20b15fc3efe8ea96696aa42a3aebe16dc3b185592654c5965df |
| backend/tools/verification/postgresql_foundation.py | 29a9e667d8eaa255a4e2c202bc1fdd2f882d29bd142757a01951e353ca9f4563 |

No migration or SQL object changes occur: head remains g17aj0013 with thirteen
revisions, eight tables, 107 columns, 36 indexes, 32 policies and fourteen
functions. Actual catalog measurement is recorded separately from this retained
contract. All G17AJ persistence, G18A/B authentication core, G18C history
handlers/models, pure save helper, public projection owners, descriptor/pipeline
core, default/legacy app, frontend/WebExtension, infrastructure/proof, historical
authorities, dependencies/config/Environment/CI remain protected.

## 7. Complete remaining-owner and release register

| Owner | This slice / retained completion | Remaining work and gate |
| --- | --- | --- |
| A. Report | Five direct families now compose authenticated search/generation/capture; canonical bytes/latest-five/lineage/replay/tombstones remain | Owner/session-bound browser eligibility/pairing/capsules, all exact-scope regeneration, React, filesystem cutover and complete owner/account/report E2E. Seven families remain selected v1.0 |
| B. Legacy/custody | Advanced/Manual/Custom/decisions/Projects remain excluded from hosted v1.0; Project PG has no schedule | Actual held-data custody/export/delete duties remain; no automatic deletion or cloud migration. Reinstatement needs validated need and approval |
| C. AuthDB-4/operator/lifecycle | Existing account/session foundation retained; not composed here | Separate least-privilege M2M; authentic events/dedupe/replay/order/reconciliation; operator MFA/fresh step-up/recovery/breaker; 30-day grace/restricted cancellation/revoke/finalize/tombstones/re-registration; cross-domain account/identity/report/artifact deletion; audit minimization/retention/purge and usage/quota/cost. No Project adapter prerequisite |
| D. Migration/export-delete | No real-user FS/PG migration or export/delete execution | Bootstrap owner; inventory -> plan -> stage -> verify -> activate -> cutover; backup/copy-first IDs/bytes/hash/lineage; quarantine/idempotency/rollback/source preservation; no invented v1 fields, old roots read-only, no infinite dual-write; export scope/completeness/status/expiry; backup-retention disclosure and no secure erase. Does not wait for Project PG |
| E. BFF/React | Same explicit report BFF can compose 0/19; default product remains filesystem | Browser/regeneration ownership; account/verification/recovery/session UI; account/session changes clear prior in-flight/current/saved state; config/secrets/proxy/limits/readiness; real browser 6b/full report loop. Do not route apparently signed-in React to anonymous FS generation/history |
| F. W3-W8/Auth0/email/custody | Synthetic protocol evidence only | Actual owners/three environments/region/residency/reachability/plan/cost; permanent issuer/domain/callback/namespace/settings; restricted actual entry/readback; Action full bytes/hash/runtime/version/whole binding; Resend/DNS/templates/delivery/outage; separated principals/S1 rotation/revoke/recovery/keys/normalizer/epochs; secret manager/remote state/locks/history/recovery; DA1-DA6/provider 6a/post-BFF 6b/production W8 |
| G. Selected sources | Existing source and model boundaries reused with synthetic execution; no live acceptance | OpenCritic -> IsThereAnyDeal -> Gamalytic, each method/legal/commercial/identity/attribution/cache/retention/export-delete/cost/quota/offline/approved live. Minimum at least one complete new dimension; Preferred all three; no silent fallback or price/estimate as official sales |
| H. Hosting/managed PG/ops | Disposable task DB evidence only | Vendor/budget/region/TLS/roles/pools/migration owner; secrets/access/Host-CORS/egress; redacted monitoring/abuse/quota; encrypted backup/PITR/portable export/isolated restore; canonical parity/RPO/RTO/retention/drills/incidents/exit. Task DB is not production restore |
| I. Product/support/release | Automatic reports remain formative; Vite/Gate1 constraints retained | Seven families/evidence/limitations and necessary Steam manual actions; English UI/report, en/zh-Hans metadata and bilingual reviews; language is not geography; loopback/hosted extension/store separately accepted; support, formative and release gates |

The route is G17AK report-only -> G18A/B auth -> G18C history -> G18D direct
research/capture -> browser/regeneration + React composition -> migration,
lifecycle and data closure. Real Auth0, selected sources and hosting/recovery can
advance in parallel under separate approvals. They converge at actual 6a/6b/W8,
formative acceptance, Gates2-6 and independent activation. Shared successor
owners may combine related work; a separate architecture freeze per button is
not required.

Gate1 remains Mixed/Narrow. Gate2 needs at least three non-developers and four
games; AI/developer participants do not count. Gate3 requires final security,
legal, browser, data, migration, restore, source and operations acceptance.
Gate4 separately controls visibility. Gate5 binds exact main/tree/scope/version,
support/evidence/rollback. Gate6 requires a separate Release-qualified
executable contract. Minimum/Preferred/Post-v1.0 are not reduced; necessary
rotation/recovery is not optional and email auto-link/merge remains forbidden.

Historical estimates remain **historical pre-contraction / not recalculated /
not countdown**:

| Scope | Historical range |
| --- | --- |
| Gross | 34-61 / 41-72 |
| Critical | 14-24 / 16-27 |
| Parallel | 20-37 / 25-45 |
| Authentication | 9-14 / 11-17 |
| AuthDB-4 | 4-7, included in Data 11-18 |
| Data + PG/recovery | 13-22 inclusive |

Do not subtract a slice mechanically, double-add ranges, or create freezes just
to recalculate estimates. Generic proof scheduled slices remain zero. Full L3
and strict-P0 internal observation remain incomplete without universally
blocking all accepted offline work. G17AG remains OMITTED BY USER - NOT PASSED;
old failed grants/quarantine/custody records are not rewritten, re-counted or
read. G17AH remains sole 34-row/DA1-DA6 authority.

## 8. Delivery and bounded conclusion

Direct fast-forward only; no PR or remote feature push.
Local feature: codex/phase-6g-g18d-authenticated-direct-research.
Material title: feat: compose authenticated direct research and PostgreSQL capture.
Its sole parent is B. Material scope excludes PROJECT_HANDOFF.md and
docs/history/milestone_history.md. After required gates and fresh native/direct/
GitHub moved-main guards, the clean primary main receives --ff-only material,
then only git push --no-follow-tags origin refs/heads/main:refs/heads/main.
Only after exact first-push readback do the two status files record actual
material identity and completed readback in one status commit, followed by the
same main-only push. No third recursive status commit follows.

Protected v0.9-provider-neutral-game-research remains annotated object
3146118e5184a0ed50e0f26ab17e54443a47faa1, peeled target
6f0f503a7367d5b3b5ccaf8d12fa8e583872c005, Release ID 370723421.
No tag/Release/assets/visibility/metadata action is part of this slice.

Authenticated direct research and PostgreSQL capture are composed
and accepted with synthetic sources/providers and task-owned PG.

This is not real-user launch, live-provider acceptance, React composition,
all-seven-family authenticated closure or production activation.

Real Auth0/Resend/sources/models, W8, production restore, Gate2 and Release remain
OMITTED - NOT PASSED. No frontend/WebExtension byte changes mean full frontend,
native browser, real Chrome 200%, Save As/download and actual 6b were not rerun;
HTTP byte validation is not native browser acceptance. The four older explicit
auth PG entrypoints are NOT RERUN because their dependencies remain unchanged;
the canonical old/new mandatory matrices above were actually executed.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

Stop after delivery for independent G18D closure/readiness review. No automatic
browser/regeneration, React, AuthDB-4, migration, real-provider, hosting or
production-activation implementation follows.
