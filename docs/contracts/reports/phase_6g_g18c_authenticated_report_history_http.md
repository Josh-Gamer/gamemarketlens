# Phase 6G-G18C - Authenticated PostgreSQL Report History HTTP Composition

## 1. Decision and authority

The user explicitly approved this bounded backend/security/data integration
slice on 2026-09-11. It composes authenticated access to existing PostgreSQL
report history. It does not replace the database, repository, publication
service, local product, generation path, or React application.

Expected and preflight-confirmed pushed B:
`8598b83ae8e414c3c8505aae44556c7dc553d0f1`.
Title: `docs: record Phase 6G-G18B push status`.
Tree: `334f05f028d1743dafba265cfb3ac88a53befd17`.
Sole parent / G18B M: `6d47cd11217eaf165d12532e01c72469a304182e`.
That M has title `feat: compose OIDC authentication HTTP and session flows`,
tree `786c5f0b5a56c0b4d2bede24d86316926a943590`, and sole parent
`60d13b0f958a5344972ea932c99da5e3de38cf6b`.

The supplied independent G18B review is accepted as:
**Pass - bounded source/contract and delivery review, with repository-recorded
execution evidence accepted.** It checked GitHub objects, authentication
HTTP/runtime/lifespan, shared HTTP mechanisms, callback executor integration,
real-PG verifier structure, and successor report service interfaces. It did
not rerun tests/DB/browser, inspect local worktrees, recompute every execution
file hash, or perform a repository-wide security audit. G18B failures, fixes,
execution bindings and omissions retain their original meaning. MockTransport,
HTTPS ASGI and Cookie jars are not real Auth0, deployed TLS or browser 6b.

[G17AK](phase_6g_g17ak_v1_report_only_cutover.md) remains product-scope authority.
[G17AH](../../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
remains the sole 34-row/DA1-DA6 and release-dependency authority. G15 tiers,
G16A report data/recovery, and actual provider/browser/activation gates remain.
Independent G18C closure/readiness review is pending.

## 2. Actual affected allowlist

Material scope is exactly these fourteen paths; the first nine are new:

- backend/src/game_market_intel/api/bff_report_history_models.py
- backend/src/game_market_intel/api/bff_report_history_runtime.py
- backend/src/game_market_intel/api/bff_report_history_http.py
- backend/src/game_market_intel/api/bff_report_app.py
- backend/tests/unit/test_bff_report_history_models.py
- backend/tests/unit/test_bff_report_history_runtime.py
- backend/tests/unit/test_bff_report_history_http.py
- backend/tests/integration/test_bff_report_history_api.py
- docs/phase_6g_g18c_authenticated_report_history_http.md
- backend/tools/verification/postgresql_foundation.py
- backend/tests/unit/test_postgresql_foundation_verifier.py
- AGENTS.md (short appended current relationship only)
- backend/README.md
- docs/architecture.md

PROJECT_HANDOFF.md and docs/history/milestone_history.md are reserved for S,
after M's completed first push and authority readback. They are excluded from M.

No existing production owner is changed. All thirteen migrations; database
mappings/functions/grants/RLS; G17AJ records/ports/validation/repository/service;
G18A/G18B authentication and session cores; 28 authentication exports and five
equality owners; current api.app/product_surface/legacy; frontend/WebExtension;
package/lock/config/Environment/CI; infrastructure/proof and historical
authorities retain their bytes and modes. No new Alembic revision is created.

## 3. Explicit surface and lifecycle

| Entry point | Disabled / enabled operations | Health capability contract |
| --- | --- | --- |
| Default api.app:app | 16 current operations | 16 |
| Explicit local legacy | 30 current operations | 30 |
| create_session_bff_app | 0 / 6 | No new capability list |
| create_authentication_bff_app | 0 / 9 | No new capability list |
| create_report_bff_app | 0 / 13 | No new capability list |

Counts belong to separate applications. They do not add up to a default 29/29
product, and do not freeze the eventual hosted API total.

The new app includes exactly three router builders: G18B authentication,
G18A session, and build_report_history_router. The four new operations are:

| Method | Path |
| --- | --- |
| GET | /api/v1/reports |
| GET | /api/v1/reports/{report_id} |
| GET | /api/v1/reports/{report_id}/artifacts/{artifact_kind} |
| DELETE | /api/v1/reports/{report_id} |

Markdown and JSON are values of one artifact path operation. The other nine
operations are reused handlers, not mounted subapplications or copies.
No anonymous filesystem app, global history, Project/Advanced/Custom,
generation, regeneration intent/run, publish/import/upload/seed/debug endpoint
is installed. There is no default enabled module-level app or secret loader.

build_report_history_bff_runtime is async and runs on its app loop. It
defensively validates BffAuthenticationHttpConfig, explicit dependencies and a
UTC clock; invokes the real build_bff_authentication_runtime; then creates one
OwnedAutomaticReportHistoryService. The same AutomaticReportUnitOfWorkFactory
is passed to authentication/session inventory and report service. No new
Engine/Session family, raw Session/SQL/owner-GUC endpoint, filesystem fallback,
or request-supplied service/context exists.

One BffHttpResources coordinator owns borrowing and draining across all
routers. Shutdown stops new borrows, waits for dispatched work and transaction
close, closes the auth adapter/client, then exits the external Engine resource
context. Loop-bound availability checks run at async boundaries. Disabled mode
has zero routes, does not evaluate the runtime factory, and performs no
keyring/Engine/Session/provider/storage IO. Missing or mismatched enabled
dependencies fail startup rather than falling back.

## 4. Authentication, HTTP admission and transactions

For every GET, raw metadata and complete body validation precede exactly one
CurrentSessionService.resolve. Only exact authenticated resolution and a
validated SafeAuthenticatedSessionContext permit the report call.

DELETE first uses the existing pure SessionMutationGuard.preflight_metadata,
then validates the strict empty JSON body. One owned worker calls
guard.authorize exactly once and, only when authorized, service.delete.
Preflight is not authorization; no bootstrap is used to obtain an extra c1.
owner is exclusively the freshly resolved context.user_id. An owner header,
query/body field, Cookie field, title, email, subject or report ID cannot select
another user. operator_admin sessions have the same own-report boundary.

The complete synchronous authentication/guard -> report service chain runs in
one owned worker. Authentication UoWs close before the report UoW starts.
Services retain their own transaction boundaries; no encompassing transaction
or cross-service Session is introduced. DELETE retains G17AJ's active-owner
lock, artifact removal and minimal tombstone transaction.

Each new request revalidates the session. An already authorized in-flight
request may complete concurrently with later revocation. This slice does not
claim distributed retrospective cancellation of all authorized work. Report
mutation still checks active owner. No second resolution or new lock system
is added to suggest a stronger guarantee.

Cancellation before dispatch does no auth/report work. Cancellation after
dispatch drains the started worker and closes its UoWs; it does not abandon,
retry, or equate disconnect with rollback. Response preparation and necessary
close precede send. A send failure does not reverse a durable mutation.

Existing raw helpers enforce 128 header fields, 32768 header bytes, 8192 Cookie
bytes/128 pairs, 1024 body bytes and a five-second complete-body deadline.
HTTPS and canonical Host are required. All report GETs require exact same-origin
Sec-Fetch-Site; a present Origin must match, otherwise a valid same-origin
Referer is required. Callback navigation exceptions do not apply. No CORS,
Forwarded trust, bearer-token substitution, credential decoding or repair is
added. Duplicate session Cookies are rejected even if equal; existing critical
transaction Cookie duplication remains rejected.

report_id is exact report-[0-9a-f]{12}, bound to the unescaped raw canonical
path. Encoded forms, traversal, case repair, suffixes and arbitrary filenames
cannot select data. artifact_kind is exact markdown or json; invalid values
return 400. GET accepts no query, body or Content-Type. DELETE accepts no query
and only parameter-free application/json containing {}, with legal JSON
whitespace. Extra keys, BOM, arrays, null/scalars and invalid UTF-8 fail.

Range, If-Range, If-Match, If-None-Match, If-Modified-Since and
If-Unmodified-Since are rejected. No unauthenticated 304, partial response or
global HTTP behavior change is used. Raw/framing/size/deadline failures map to
400/413/408, origin or mutation preflight to 403, and only after metadata
admission does anonymous/invalid authentication map to 401. Early failures
perform no report service/UoW work and, where applicable, no authentication
UoW, provider, filesystem or background side effect.

## 5. Public projection, exact bytes and errors

All JSON uses a closed data/warnings/errors envelope and strict, extra-forbid
BFF models with credential-safe repr. Responses never serialize complete
private records, owner/session identity fields, projection_json, execution
descriptor, scope digest or storage locator. Legitimate user report content
is preserved; privacy is not implemented by deleting matching user strings.

List preserves the service's saved_at DESC / report_id ASC order, at most five.
It rejects oversized, duplicate, unordered, wrong-owner or invalid results
rather than truncating or filtering them. An empty owner has an empty list.
Each summary contains only report_id, operation, report_family, saved_at,
generated_at, root_report_id, parent_report_id, generation_number,
research_object_id and research_object_title. Retention is exactly
per_user_latest_five, retention_limit 5, secure_erase_guaranteed false.

Detail calls service.read once for its validated consistent bundle. It returns
summary, metadata_version, lineage_version, refinement_kind, refinement_note,
the existing safe parent_snapshot or null, strict UTF-8 markdown,
PublishedAutomaticReportJson parsed from stored bytes, and two fixed artifact
descriptors. Combined outer wrapper/public schema remain intact. Descriptors
contain only byte_count, sha256 and the local relative download_path generated
from validated ID/fixed kind. The display JSON projection is not byte authority.
Metadata-v1 remains readable/downloadable/deletable; no v1 descriptor or
regeneration-available claim is fabricated.

An authenticated artifact request calls the same service.read and validates
the whole bundle before returning the selected stored BYTEA unchanged. There
is no JSONB/model reconstruction, temporary file, FileResponse, provider call,
charset/newline/BOM repair, arbitrary root or title-derived filename.
Content-Type is text/markdown; charset=utf-8 or application/json.
Content-Disposition is attachment with validated ASCII report ID and .md/.json;
Content-Length is the exact byte count.

| Response | Complete serialized byte limit |
| --- | --- |
| List JSON | 65536 |
| Detail JSON | 16777216 |
| Ordinary error / delete JSON | 16384 |
| Each raw artifact | 1048576 |

These are local HTTP budgets; G18A's 16384 limit and existing database/source/
model artifact limits are unchanged. Large escaped/non-ASCII content is not
truncated. Existing canonical validators remain authoritative; the HTTP owner
adds result/owner binding, safe projection and serialization budgets without
rerendering each report.

Anonymous, invalid_session, account_unavailable and deletion_pending map to
401 authentication_required, preserving the original clear/retain/no-action
disposition. Guard rejection maps to 403 with its original Cookie action.
Session unavailable is 503 with retain. PersistenceNotFoundError maps to the
same 404 report_not_found for absent, retired and other-owner IDs. Integrity,
unavailable/owner-unavailable and invalid results map to safe 503.

Only a legal committed=True deletion result and normal close produce 200:
outcome completed, operation delete, and the requested validated report_id.
Deleted and no_op are indistinguishable; other owners' existence is not queried.
No child cascade, physical lineage deletion, Project/account/FS/backup operation
or secure-erasure guarantee is added.

AutomaticReportCommitUncertainError maps to 503 report_delete_uncertain.
AutomaticReportPostCommitCloseError and known-committed response assembly
failure map to 503 report_delete_response_unavailable. Neither means rollback
or definite absence. No automatic retry, second delete, compensation, restore
or reconciliation endpoint exists. A later explicit read establishes only
current active state, not whether the earlier request executed.

Business failures never log out a valid session. Only a session-service clear
disposition clears __Host-gmi_session; report operations do not renew/set s1/c1
or touch the transaction Cookie. Success, errors and attachments carry
Cache-Control no-store, Pragma no-cache, X-Content-Type-Options nosniff,
Referrer-Policy no-referrer and Vary Cookie, Origin. No report content, note,
descriptor, raw Cookie, SQL parameter or private owner is logged.

## 6. Acceptance and execution record

Final acceptance passed on the bounded implementation:

| Gate | Actual execution |
| --- | --- |
| Worktree Setup/interpreter/editable/import/dependencies | Passed; pip check: no broken requirements |
| Focused report models/runtime/HTTP/API plus verifier unit contract | 200 passed, 1 existing warning, 9.25 seconds |
| Backend-wide Ruff format/check | Passed, 371 formatted files checked |
| Mypy src tests and modified canonical verifier | Passed, 347 files |
| Full backend clean | 5878 passed, 25 existing deprecation warnings, 216.59 seconds |
| Full synthetic-hostile | 5878 passed, 25 existing deprecation warnings, 204.58 seconds |
| Canonical offline CLI | 7 paths, 8 outputs, 0 provider calls, outbound guard active |
| Canonical task PostgreSQL | Passed, 39.39 seconds, mandatory skips 0 |
| Default import/surface/no-startup-DB and affected preservation | Passed in both full suites; default and legacy remain separate |
| Scope and protected bytes | 868 B tracked blobs: 863 byte-identical; exactly 5 approved modifications and 9 new files; existing modes preserved |

The full suites ran serially, with canonical clean and hostile child
environments. No dependency, configuration, production timeout, retry,
assertion or security coverage was weakened. The new 167 tests plus original
33 verifier tests make the 200 focused cases; full-suite count is measured,
not a preselected historical count.

The real database measured PostgreSQL 18.6 / server_version_num 180006,
within 180006 <= version < 190000. The existing image was
sha256:4ef4dbc939d61acea57712655ddb4b4ab27419c913f94cca0cd57cb3ea3c2280.
One fresh loopback task-owned container, ephemeral process-only credentials
and a fresh suffix were used. No image download, shared/business database,
.env/old URL/credential access or Docker/WSL/OS configuration change occurred.
The canonical invocation passed first time; its task container and anonymous
volume were removed and absence verified. The container was
gmi-g18c-cf147737580249008dbd5632b10d53ae.

The new stage executed 29 cases through real HTTP signup/callback/session
issuance and the existing role-specific PostgreSQL UoWs. It verifies A/B
same-ID different-content ownership; operator own-only behavior; B-only
detail/both artifacts 404 and harmless A delete; CSRF/metadata negatives;
stored bytes, lengths and attachment headers; real pre-commit, post-durable-
commit and post-close failures without replay; minimal tombstones, intact
children, and revoked-session rejection. Each UoW's thread/lifecycle and
nonoverlap, owner arguments, provider call count and resource-close ordering
are checked. Only internal accepted publication prepares task fixtures; no
HTTP seed/upload or production publication route is added. New report fixtures
are removed before the historical empty-only migration matrix.

The canonical run also actually passed the retained G18B 20 authentication
cases, G18A 15 transaction-fault cases, G17AI 225 history negatives and G17AJ
112 publication negatives, along with the complete original catalog, role,
pool, concurrency, security, downgrade/re-upgrade and cleanup matrices.
Current measured catalog is g17aj0013: 13 revisions, 8 tables, 107 columns,
36 indexes, 32 policies and 14 functions. These measured results are distinct
from the preserved historical inventory, not inferred from old Pass records.

Focused tests additionally exercise seven report families across metadata-v1/v2,
the combined wrapper, empty/invalid lists, wrong result binding, whole-bundle
failure, strict UTF-8, control/Chinese/astral serialization stress near the
1 MiB content budget, every operation's anonymous/invalid/expired/revoked/
account-state rejection, exact one resolve/authorize, pure preflight ordering,
body deadline/framing/disconnect, missing routes, safe repr/log projections,
known-committed assembly/send failure and owned-worker cancellation/shutdown.
Large response-budget stress is deliberately separate from canonical rendering;
canonical report integrity remains covered by the unchanged service/repository
and executed original PG matrices. ASGI attachments are exact-byte evidence,
not native browser Save As evidence. The in-flight revocation test permits a
previously authorized request to finish and rejects a later request.

Failures and corrections remain part of the record:

- Initial new API execution passed 19 cases. An expanded focused run recorded
  one surface-count assertion failure and six setup/teardown errors: current
  FastAPI stores included routers differently, and automatically generated
  pytest parameter IDs for megabyte strings exceeded Windows environment
  limits. Exact operation enumeration plus actual absent-route HTTP assertions
  replaced the count assumption; short explicit parameter IDs retained the
  same large data/assertions. The corrected focused run passed 143 cases.
- Initial Ruff/mypy found import ordering/unused imports, long lines, the
  Pydantic json field-name collision, combined-export narrowing, typed
  factory parameter-name compatibility and test imports/literals. These were
  corrected within the allowlist; no broad ignores or configuration changes.
- A later focused/verifier run failed the existing safe-summary key assertion
  because report contains the forbidden substring port. New summary fields
  use bff_owned_history_http/cases; the original assertion is unchanged.
  Verifier-only correction passed 33 tests, then final focused acceptance
  passed 200.
- An edit script syntax error performed no write. A literal precondition
  mismatch stopped the verifier replacement before writing that file; actual
  source was reread and a new exact replacement verified. An emoji-bearing
  readback print encountered the Windows output codec after a successful write;
  explicit UTF-8 readback completed without repeating it. Earlier insertion
  guards/readbacks retain their recorded checks; final files contain no
  duplicate blocks or unintended change.

Final execution binding is SHA-256 of the ASCII JSON object mapping each
following repository-relative Python path to its SHA-256, sort_keys=True,
separators=(',', ':'):
`cbcb9a9e985478cf46eddd5d234eedca74ac6e7d68c83b681f47fca9ec536ef0`.
Both full suites checked it before and after execution. The PG invocation
bound `50e760a8b601e132dd163762dfe695e1400acf3eb6075f009990e7e97308765a`;
only two new unit-test files subsequently gained DELETE-state and boolean-
version cases. All four production files and the canonical verifier retain
their PG-accepted bytes. The final focused/static/full gates bind the added
test cases. Material delivery rechecks the final binding.

| Bound Python path | SHA-256 |
| --- | --- |
| backend/src/game_market_intel/api/bff_report_app.py | 69f0d97efa50280e8f67ddb6679ef0c5aaf6e021dd37479e838c9c3d71e47abf |
| backend/src/game_market_intel/api/bff_report_history_http.py | 46aa9f3483fb81ef0e145d463b8747058c97c1dd5a51241c869076e148295436 |
| backend/src/game_market_intel/api/bff_report_history_models.py | c2abeaf9165c63fd0ec1f538c4e864c2f32f497f708ddf0a6a484e3eb6bc8f83 |
| backend/src/game_market_intel/api/bff_report_history_runtime.py | 3e53cf9f52008d01107e555eb8288bf8628366b8f5f92e8163ad8d19abf4a7d1 |
| backend/tests/integration/test_bff_report_history_api.py | 114487b6cddea22f324c711663742df3988d5b0230bab153a376da339cf29589 |
| backend/tests/unit/test_bff_report_history_http.py | a3ea35f9c8e44de713ee5b1eaeb96824858b7898c60f2332be360fe7d11f68d2 |
| backend/tests/unit/test_bff_report_history_models.py | 673e7eccb03a86b96ebb604aa425b7a58179bc98d1045614c0614f3913d66384 |
| backend/tests/unit/test_bff_report_history_runtime.py | 9ddeb4c2e0b94d29adf4cb8a08c84a932bcda469f7b92d2f2f348db2ce8be9e3 |
| backend/tests/unit/test_postgresql_foundation_verifier.py | ef2cde4f7719c597ca5292eb2a4c24e190a0ec6d776c72240b6c74491d71b7db |
| backend/tools/verification/postgresql_foundation.py | b85add0456bf9fd487cb23d7d578b73c83ed82cd3c110a2d456cd5116e90268c |

Synthetic test/type-check outputs are retained at the task-specific external
C:/tmp/gmi-g18c-86b89a68-4f10-4fd7-b445-1de71b42bb93 paths. Canonical CLI
outputs are retained at
C:/tmp/gmi-g18c-cli-988af768-bee4-43b8-933c-6fb11d055bd0.
Retention follows proportional cleanup; no unrelated temporary directory,
historical quarantine or actual held data was inspected or removed.

Preflight used native Git plus the GitHub connector, fresh task-local FETCH_HEAD
and direct main readback. HTTPS origin, B's full object identity and its sole
parent were confirmed. Actual primary main is D:/Transfer/文档/Game Market
Intelligence Agent; the task owns the new local feature branch. There were
41 actual worktrees: 38 Windows clean, the same three historical WSL paths
unverified/prunable, zero locks. No safe.directory or ACL repair occurred.

Current-worktree backend/.venv/Scripts/python.exe, Python 3.13, editable
game-market-intelligence-agent direct_url/import root, dependency directories
and schema-2 Setup marker were inspected. Dependency marker hashes match.
The supporting README hash is the pre-G18B G18A README while pushed G18B changed
that documentation; no dependency/environment repair or installation was needed.
An initial wrong distribution-name probe and an overly broad marker equality
probe failed read-only, then were resolved from pyproject and Git blob evidence.

Native sandbox FETCH_HEAD permission and direct network access failed; approved
execution succeeded with unchanged commands and no persistent transport edits.
Allowlisted Process/User/Machine proxy and Git proxy-origin checks found no
configured proxy; DNS was recorded separately, not asserted as direct cause.
The three historical WSL ownership exceptions remain unverified. rg is absent.

Frontend/WebExtension and native browser/200%/Save As are OMITTED - NOT PASSED.
ASGI byte evidence is not native browser download acceptance. Real Auth0,
Resend, provider 6a, browser 6b, W8, live sources/models, production restore,
Gate2 and Release are OMITTED - NOT PASSED. The four original explicit PG
entrypoints retain G18B executed evidence and are NOT RERUN here: their
production dependencies are unchanged, and their existing default pytest
skips/collection are not presented as explicit entrypoint acceptance.

## 7. Complete remaining-v1.0 register

Minimum/Preferred/Post-v1.0 scope is retained. Required rotation and recovery
remain mandatory; email auto-link/merge remains forbidden. The table identifies
hard dependencies, the next deliverable, actual acceptance and blocking gates.
No future implementation phase/file or global field freeze is created here.

| Owner | Current state | Hard dependency and next deliverable | Acceptance, tier and blocking gate |
| --- | --- | --- | --- |
| A. Report History | G17AI/G17AJ bytes/latest-five/lineage/replay/tombstones retained; this slice composes authenticated list/read/download/delete | Protect search and all seven generation/capture families, owner/session-bound regeneration and pairing, React and applicable FS cutover/full E2E | Selected Minimum report lifecycle remains incomplete; protected generation, browser 6b, data continuity and Gate3 block full completion |
| B. Legacy/custody | Advanced/Manual/Custom/decisions/Projects excluded from hosted v1.0; no Project PG/cloud continuity/exclusive migration scheduled | Preserve old formats and actual held-data custody/export/delete obligations; no automatic delete/upload/migration | Excluded product scope; retained-data duties remain binding. Reinstatement requires validated need and approval, not an adapter prerequisite |
| C. AuthDB-4/operator/lifecycle | Existing auth/session database foundation; lifecycle uncomposed | Separate least-privilege M2M; authentic events/dedupe/replay/order/reconciliation; operator MFA/fresh step-up/recovery/breaker; 30-day grace/restricted cancellation/revoke/finalize/tombstones/re-registration; cross-domain account/identity/report/artifact deletion; audit minimization/retention/purge and usage/quota/cost | Required selected lifecycle/security/data scope; corresponding Gate3/activation acceptance. No nonexistent Project-table adapter dependency |
| D. Report migration/export-delete | No FS inventory/import/stage/activate/cutover or cross-domain export/delete | Bootstrap owner; inventory -> plan -> stage -> verify -> activate -> cutover; backup/copy-first IDs/bytes/hash/lineage; quarantine/idempotency/rollback/source preservation; v1 invents no fields, old roots read-only, no infinite dual-write; export scope/completeness/status/expiry | Selected data continuity; migration/export/delete/recovery Gate3. Does not wait for Project PG; disclose backup retention and no secure-erase guarantee |
| E. BFF/React | Explicit 0/9 auth component plus this 0/13 report-history BFF; default product still FS | React account/verification/recovery/session UX; all generation/regeneration/pairing protection; config/secrets/proxy/limits/readiness; final account/report loop | Selected Minimum product composition; real browser 6b/full E2E and Gate3 block final acceptance. No anonymous FS app mount shortcut |
| F. W3-W8/Auth0/email/custody | Synthetic protocol evidence, no actual convergence | Actual owners/three environments/region/residency/reachability/plan/cost; permanent issuer/domain/callback/namespace/settings; restricted actual entry/readback; Action full bytes/hash/runtime/version/whole binding; Resend account/key/DNS/templates/delivery/outage; separated principals, S1 rotation/revoke/recovery, keys/normalizer/epochs; secret manager/remote state/locks/history/recovery | Required DA1-DA6/provider 6a/post-BFF 6b/production W8. Offline work can proceed from accepted synthetic interfaces; production admission cannot |
| G. Selected sources | Existing source/report paths unchanged; no new provider calls | OpenCritic -> IsThereAnyDeal -> Gamalytic, each method/legal/commercial/identity/attribution/cache/retention/export-delete/cost-quota/offline/approved-live | Minimum at least one complete new dimension; Preferred all three. Source/legal/security and Gate3; no silent fallback or labeling price/estimates as official sales |
| H. Hosting/managed PG/ops | Disposable task DB evidence only | Vendor/budget/region/TLS/roles/pools/migration owner; secrets/access/Host-CORS/egress; redacted monitoring/abuse/quota; encrypted backup/PITR/portable export/isolated restore; canonical parity/RPO/RTO/retention/drills/incidents/exit | Required selected hosting/recovery/ops scope, Gate3 and separate activation. Task DB is not production restore |
| I. Product/support/release | Automatic reports remain formative; Vite and Gate1 limitations retained | Seven families/evidence/limitations/necessary Steam manual actions; English UI/report, en/zh-Hans metadata, bilingual reviews; language is not geography; distinct loopback/hosted extension/store support acceptance | Minimum/Preferred/Post-v1.0 retained; formative Gate2, support/security Gate3, separate visibility Gate4, exact delivery Gate5 and executable Release Gate6 |

Main sequence: G17AK report-only -> G18A/G18B authentication HTTP -> G18C
owner-bound history HTTP -> protected generation/regeneration plus React
accounts/report composition -> report migration/lifecycle/data closure.
Actual Auth0, selected sources and hosting/recovery are separately approved
parallel owners. They converge at actual 6a/6b/W8, formative acceptance and
Gates2-6, followed by independent production activation.

The immediate successor must keep provider/model calls outside DB transactions,
validate owner at generation completion and handle publication failure. Pairing
and regeneration intents must never use a global shared owner. Logout, expiry
and account switches must prevent old report UI and in-flight results crossing
users. Mounting the anonymous filesystem application into the BFF is forbidden.

Gate1 remains Mixed/Narrow. Gate2 requires >=3 non-developers and >=4 games;
AI/developer participation does not count. Gate3 requires final security/legal/
browser/data/migration/restore/source/ops acceptance. Gate4 is independently
approved repository visibility. Gate5 binds exact main/tree/scope/version/
support/evidence/rollback. Gate6 requires a separate executable Release-qualified
contract. No necessary recovery or rotation becomes optional.

All inherited estimates are **historical pre-contraction / not recalculated /
not countdown**: Gross 34-61/41-72; Critical 14-24/16-27; Parallel 20-37/25-45;
Authentication 9-14/11-17; AuthDB-4 4-7 is included in Data 11-18; Data plus
PG/recovery 13-22 inclusive. Do not subtract one mechanically, double-count
inclusive work or open another estimate freeze.

Generic proof scheduled slices remain zero. Full L3/strict-P0 remain incomplete
without universally blocking offline work. G17AG final regression remains
OMITTED BY USER - NOT PASSED. Historical failures/quarantine/custody are not
rewritten, reread, restarted or assigned new retention clocks.

## 8. Delivery contract and stop

Local feature: codex/phase-6g-g18c-authenticated-report-history.
M title: `feat: compose authenticated PostgreSQL report history HTTP`.
M sole parent is exact B; this authority does not predict M's SHA/tree/push.
After required gates and fresh moved-main guards, clean primary main at B
receives --ff-only M and only
`git push --no-follow-tags origin refs/heads/main:refs/heads/main`.

Only after fresh task FETCH_HEAD/shared main/origin/main/direct/GitHub full M
identity, path/blob/mode, 0/0 and clean-state readback are S's two status files
written. S title: `docs: record Phase 6G-G18C push status`; sole parent actual M.
S records completed M/first readback without predicting itself or second push.
The second identical main-only push receives full actual S readback, linear
B -> M -> S, status-only S and local-only feature left at M. There is no third
recursive status commit, PR, feature push, tag, Release, asset or visibility work.

Protected infrastructure tree: da480614d66255311f5b31f908c68d699f9db336.
Protected v0.9 tag v0.9-provider-neutral-game-research: annotated object
3146118e5184a0ed50e0f26ab17e54443a47faa1; peeled target
6f0f503a7367d5b3b5ccaf8d12fa8e583872c005; Release ID 370723421.
Database head remains g17aj0013, 13 revisions/8 tables/107 columns/
36 indexes/32 policies/14 functions; actual catalog measurement is recorded
separately from this preserved historical inventory.

The bounded completion claim is:
"Authenticated report-history access is composed through the existing
PostgreSQL service and accepted in a synthetic-provider/task-PG scope."

Delivery was authorized, but no executable tag or Release contract was part of this slice.

Stop after delivery for independent G18C closure/readiness review. No protected
generation/regeneration, React accounts/report UI, real Auth0/browser 6b,
production restore or hosted deployment is delivered. No successor, AuthDB-4,
migration, real source, hosting or production activation starts automatically.
