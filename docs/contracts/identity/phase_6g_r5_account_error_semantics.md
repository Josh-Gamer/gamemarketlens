# Phase 6G — R5: Account Error Semantics and Safe Callback Failure Pages

## October11 bounded password-error increment

The [callback password recovery record](../../project/callback-password-recovery.md)
supersedes only this document's universal generic503/English/root-link presentation
for verified password-check failures. The handoff adds
PASSWORD_EVIDENCE_UNAVAILABLE and PASSWORD_VERIFICATION_UNAVAILABLE after the
existing three outcomes, both with no credential and no destination. Typed pages
keep503 and use fixed English/Simplified/Traditional copy with a relative /login
action. Definite denial, invalid callbacks, generic failures and every security,
cookie, privacy and transaction boundary below remain. Earlier dated observations
are unchanged; this is not a database or account-policy adoption.

## September25 authority and bounded delivery

Approved September25,2026 from pushed main
84e1be9b912b5c334ef89c5f8ff19f3a1b96729f,
tree4dfe3aabb57b715583367f34be2f5fd7e9350a0c,
sole parentb488a84279177a41227af166fe1c01871179692e.
Native fetch/FETCH_HEAD/local main/origin/main/direct remote and GitHub agreed;
the assigned worktree was clean and started at that commit. The selected branch
is codex/phase-6g-r5-account-error-semantics, direct fast-forward/main-only delivery.
Actual delivery, CI and deployment observations are recorded in PROJECT_HANDOFF.md
and docs/history/milestone_history.md after the material push.

This implements the remaining bounded error portion of the
[account semantics contract](phase_6g_r5_account_semantics_contract.md). The author
separately approved the identified minimal migration after the actual SQL owner
was found to collapse definite owner denial and dependency failure. The initial
scope excluded production SQL; the separately approved September25 continuation
below authorizes only the exact forward adoption and necessary verification.
No route, flag, secret, provider configuration, account lifecycle transition,
public registration or support service is added. No PR, remote feature branch,
tag or Release is selected.

## September25 continuation — production migration approved

After code delivery, the author asked whether production should move from
r5pt0024 to r5ae0025 and explicitly approved that move if needed. It is needed
to close the actual concurrent-owner denial classification gap. This supersedes
the initial production-SQL prohibition only for that exact forward migration and
its necessary bounded target/catalog/security preflight and post-commit readback.
It grants no live authentication, Management API, account change, policy/budget
adoption, new backup, restore, credential disclosure or deployment-setting change.
The production operation must wait for corrected complete CI and compatible Live
code. Execution evidence remains NOT RUN at this approval checkpoint.

Initial material0fc6f545b0dbbef81501c9385e6c502e81d37543 reached main. Actual
CI36132971751/job108064275147 passed Ruff and549-file Linux/win32 typing, then
failed24 stale303 expectations in controlled-activation/public-signup tests;
9501 backend cases passed and two existing cases skipped. CLI/frontend/build/
extension were skipped, not passed. The correction changes three assertion sites
to401 HTML/no Location and preserves no-binding/no-session/token-count checks.
Affected two-file local acceptance passed66 cases. No production runtime change
or retry/skip/timeout relaxation is involved. Correction12e03dd1ec0ae4967447febe12732c0af6f8eef9
reached main with the same production bytes. Push CI36134383765/job108068832602
passed9,525 backend cases/two existing skips,549-file Linux/win32 typing and all
seven offline CLI paths/eight outputs with zero provider calls. Its unchanged
backend-only classifier skipped frontend/extension. Existing workflow_dispatch
36134476283 was therefore started on the same exact SHA for the complete required
baseline; no classifier, test retry or deployment setting was changed.

That complete run passed backend/typing/CLI, but frontend finished with1,251
passes and three stale401 expectations in reportWorkflow.test.tsx and
JointReportWorkspace.test.tsx (76 passing files/two failing files,856.68s).
Protected builds/loader/extension were skipped, not passed. The correction keeps
current401 anonymous with explicit Sign in, null session/intent, private workspace
removal and no saved-artifact delivery; late old401 isolation remains unchanged.
The affected58-case local run passed. Typecheck then rejected a Testing Library
option borrowed from a different API; removing that unsupported option preserves
exact string matching. The changed owning file and typecheck are reverified.
Production bytes remain unchanged. The existing classifier selects full frontend
and extension for this two-test-file correction. Commit
4dd9435a44390714bec763f5daf7f363eb0b607c reached main through the same direct
fast-forward path. Complete push CI36137458412/job108078864693 passed:671-file
Ruff,549-file Linux and win32 typing,9,525 backend cases/two existing skips
(321.39s), seven CLI paths/eight outputs/zero provider calls, frontend typecheck
and all1,254 cases across78 files (1266.14s), protected build/production loader,
and extension typecheck/129 cases across14 files/build. The final required-step
audit confirmed every selected gate actually succeeded. There was no second
dispatch, classifier change, retry or timeout adjustment. Production bytes and
the approved migration remained identical to initial material0fc6f545.

### Production preflight checkpoint

The existing Neon project/production branch/endpoint/database match the approved
performance record. Console read-only SQL confirmed PostgreSQL18.6/r5pt0024; the
console owner had no SET access to migration/schema/function owners, so that
surface performed no migration. A new task-local masked input window accepted
fresh author-supplied migration/operator direct URLs without accessing earlier-task
helpers, old credentials or .env. The initial host allowlist incorrectly omitted Neon c-4:
two input submissions were rejected locally before connection. After the author
provided the hostname alone, the exact endpoint was pinned. One subsequent
read-only attempt returned only OperationalError; its specific cause was not
retained and is not asserted. A fresh window with an explicit trusted CA bundle
and bounded error categories then passed at2026-09-25T12:46:02.518108Z.

That preflight verified the complete r5pt0024 fingerprint
0fad2debbd347ed506d18d40f199132bdb9243833df254ed4cde6dd12d386f85,
strict verify-full/channel-binding TLS, exact database/login identities,
receiver4/checker5 function-only permissions, required V2/application3000/24/8
and no independent checks in flight. Inputs are cleared from the UI; only this
fresh task process holds its connection state until completion or its bounded
expiry. No production migration had run at that preflight checkpoint;
compatible Live code and complete CI were prerequisites.

### Production adoption and bounded anonymous observation

After complete CI success, checksPass automatically deployed
4dd9435a44390714bec763f5daf7f363eb0b607c as dep-dar7b00ae00c73e6uld0.
Render showed Auto-Deploy, startup complete at13:23:27Z, service Live at13:23:34Z,
and Deploy succeeded/Live. The prior instance completed application shutdown and
finished its server process at13:24:33Z. No manual deploy/restart or setting changed.
Direct remote main and GitHub still matched4dd9435 before migration.

The single approved forward transaction committed at2026-09-25T13:26:54.155537Z;
a new read-only connection verified completion at13:27:19.458864Z. Production is
now r5ae0025 with the full expected dbf73b9d…9c12cd fingerprint recorded below.
Only claim_password_revalidation, complete_password_revalidation and
confirm_password_revalidation changed prosrc. Their metadata, all other catalog
objects, triggers, grants/RLS and receiver4/checker5 surfaces matched. The exact
policy/usage snapshots were unchanged, including active V2 and required
application3000/24/eight-in-flight policy. No provider calls or account changes
occurred. The operation neither created a backup nor exercised downgrade/restore.
No replay was needed. The fresh masked-input process disposed its engines and
exited; its two task-owned processes were verified absent. No URL/password was
written to a task file or tool output; physical erasure of OS/provider/tool history
or clipboard contents is not claimed.

Exactly two independent requests without Cookie/Authorization followed, with no
redirect following or retry: /health/ready at13:27:45.675156Z returned204 and zero
bytes; empty-query /api/v1/auth/callback at13:27:52.304801Z returned401 and371-byte
HTML exactly matching the fixed renderer, SHA256
5aa9000af001513737a75c76ea6daddc32a714f02eaa32e46ee60114d7f24a26.
Both returned Cache-Control and CDN-Cache-Control no-store, CF-Cache-Status DYNAMIC
and no Age. Cloudflare-CDN-Cache-Control was not forwarded, so no downstream
third-header claim is made. Callback CSP was default-src/base-uri/frame-ancestors/
form-action 'none'; Set-Cookie presence was recorded without copying its value.
The local owner tests establish transaction-cookie clearing and no application
cookie issuance. These two observations do not prove real OIDC success, production
503 injection or the complete CDN error matrix. The four recovery-session task
tabs were closed. Public helper code and credential-free status/HTTP summaries
remain in task temp directories; earlier private artifacts were not accessed.

## Material manifest and verification owners

| Area | Existing owners reused and changed |
| --- | --- |
| Callback/provider/handoff | authentication/oidc_callback.py, oidc_provider.py, oidc_handoff.py |
| HTTP and resource composition | api/bff_auth_http.py, bff_http_common.py, bff_session_http.py; bff_application_database.py and bff_application_resources.py admit the new exact catalog |
| Typed storage result | storage/postgresql/auth_gateway.py and password_revalidation_gateway.py |
| Additive schema and catalog admission | alembic/versions/r5ae0025_account_error_semantics.py; password_revalidation_catalog.py, password_recovery_catalog.py, account_disablement.py, account_disablement_catalog.py, research_cost_catalog.py, report_family_catalog.py, account_export.py; account_export_projection.py |
| React | accountSession.ts, AccountSessionBoundary.tsx, bffTransport.ts, bffWire.ts; no second state machine |
| Focused regression | existing callback/handoff/provider/BFF/cache/catalog and ten migration-head tests; new integration/test_account_error_semantics.py, test_account_error_outages.py; accountSession.test.ts and accountErrorSemantics.test.tsx |
| Local acceptance | tools/verification/account_error_postgresql.py, account_error_cases.py, account_error_browser.py; existing frontend/tools/r5-account-smoke.tsx |
| Documentation | this record, account semantics contract, README, architecture, demo walkthrough, handoff and milestone history |

The delivered implementation plus two test corrections spans59 files:23 production,
25 tests,4 verification tools and7 documents. Backend owner paths in the table are
relative to backend/src/game_market_intel; tests, tools and migrations are identified
separately. Frontend owners are under frontend/src. Existing
web_cache, readiness, protocol adapter, session/intent owners, report/history/joint/
C17 cleanup and transaction/cost/publication owners retain their production bytes.
AGENTS, positioning, sample report and source matrix were reviewed by relevant
scope and need no behavior change: product purpose, sources and report schemas
are unchanged. F.1/F.2, R4 account UX, joint/C17, G16H lifecycle and G17AH obligations
remain separate authorities, not new whole-project passes.

## Failure propagation and visible behavior

The existing callback and handoff result enums retain success and definite denial
and add SERVICE_UNAVAILABLE. Invalid transaction/state/issuer/nonce and finite
provider denial produce denial. Discovery/JWKS/token dependency failure, missing
configuration, internal DTO/executor faults and storage/resource failures produce
unavailability. Provider invalid_client maps to configuration unavailable;
server_error/temporarily_unavailable map to provider unavailable only after the
original transaction/state binding and finite error decoder. Untrusted description,
URL, CRLF and long text cannot select or enter page content.

Known missing/nonactive bindings deny before spending independent provider budget.
SQL sign-in denial and SessionAuthorizationRequired stay denial. Failed audit
recording cannot replace the original category. Commit uncertainty or failed
post-commit credential assembly returns unavailable, without a second session,
exchange, attempt consumption or compensating deletion.

The BFF maps definite denial to fixed401 HTML and unavailability to fixed503 HTML.
Success retains303 to the safe root and application-cookie issuance only after
the existing committed handoff. The error page has fixed title, bounded English
copy and one relative Return to GMI link. It has no external assets, inline script,
refresh, provider link, support claim, identity or internal reason. CSP remains
default-src 'none', with base-uri/frame-ancestors/form-action 'none'.

Target/host/raw path, framing, Fetch metadata, cookies, query bound and body checks
precede runtime borrowing. Empty query or absent transaction returns401 with zero
runtime/DB/provider work. An owned resource-borrow failure returns503 without
another borrow. Existing400/403/405/413/429 admission boundaries remain. Only an
owned target may clear the transaction cookie; callback failure neither issues
an application cookie nor unconditionally revokes an existing ordinary session.

| React event | Result |
| --- | --- |
| Bootstrap200 authenticated=false | Anonymous, Sign in to continue |
| Current protected401 | Hard private-state/intent/lease cleanup, explicit Sign in |
| Current403 | Generic unavailable action, no owner/target disclosure |
| Sensitive409/reauthentication_required | Preserve ordinary session, exact purpose/target, fresh authentication then explicit confirmation |
| 503 or uncertain mutation | Unavailable/uncertain explanation, explicit status inspection, no automatic replay |
| 429 | Generic bounded limit message; no provider-text-derived wait or automatic request |

F.1 soft confirmation and F.2 submitted-request settlement still apply. A stale
request cannot invalidate a new session. Hard invalidation destroys old drafts,
pairings and pending bytes; a new session cannot restore them. Account-state
denials use the same public401 body and root action. This establishes controllable
output/call-count parity, not constant-time Auth0/network behavior. B remains
disabled / disable_preserve_data, with retained identity/data; no re-enable,
email linking, default credit, deletion or full closure occurred.

## Approved migration and production compatibility

r5ae0025 follows unchanged r5pt0024. It changes only the existing
claim_password_revalidation, complete_password_revalidation and
confirm_password_revalidation bodies: their inactive/missing owner branch raises
the closed SQLSTATE GM401 rather than the shared unavailable/false result.
The gateway decodes psycopg.Error.sqlstate exactly; arbitrary exception messages
containing GM401 do not become denial. No persistent grant, role, table, policy,
RLS, trigger, budget or session deadline changes. Temporary function-owner CREATE
is revoked inside the migration. Downgrade refuses; a separately reviewed forward
repair is required.

The PostgreSQL18.6 catalog digest is
dbf73b9dc5f80c17478b437f6f2a2a9b8fd88a8597671cc51b870c13eb9c12cd.
The marker selects a candidate version but never replaces full fingerprint and
permission verification. All five principals admit both exact predecessor and
new catalog. The operator V2/capacity adoption commands retain their original
predecessor restrictions; this slice does not adopt another policy.

The code continues to admit the exact r5pt0024 predecessor for compatibility;
its ambiguous concurrent owner-denial result remains conservatively unavailable.
Production adopted r5ae0025 in the separately approved operation above, closing
that SQL classification gap with the typed GM401 signal. Synthetic acceptance
covers the actual denial/race behavior; production verification covers migration,
exact catalog and unchanged permissions/policy/usage, not a live account-denial
test. Startup does not run migrations and no new enable flag is introduced.

## Cache, readiness and performance preservation

The shared PRIVATE_CACHE_HEADERS owner supplies Cache-Control, CDN-Cache-Control
and Cloudflare-CDN-Cache-Control: no-store. Standalone renderers and the actual
outer protected graph accept401/403/409/429/503/303 with duplicate/case-conflicting
public cache headers removed. Conditional private requests remain their actual
status, never304; request headers and filename suffixes confer no public marker.

Only the unchanged trusted static-owner marker, hashed public asset, successful
GET/HEAD200 and no Set-Cookie admit public,max-age=31536000,immutable. Readiness
GET/HEAD204 and startup/shutdown503 remain unchanged, with no per-probe DB/Auth0
work. Dependency failure may coexist with readiness204. Common static files,
USD7/month0.5CPU/512MB single instance/worker, pools5+5/timeout30, application25s/
platform30s drain, checksPass, five filters, Auto Sync No and sync:false are
preserved archived facts, not newly queried configuration.

## Local acceptance and preserved failures

- Focused backend aggregate: 1,310 passed in36.27s across18 files; subsequent
  actual protocol/resource-outage integration file:13 passed in0.59s.
  These include existing success-cookie/attempt/commit-unknown regressions,
  the full cache matrix extended with409, strict catalog and migration heads.
- Current strict Windows mypy src/tests:549 files, zero errors. Changed Python
  Ruff check and format check:41 files passed. Frontend typecheck passed.
  Complete backend/Linux+win32 typing/CLI/full frontend/build/loader and extension
  acceptance belongs to actual material CI, not a duplicate local full run.
- Frontend new semantic tests:9 passed; wire tests28 passed in the final focused
  pair. The preceding five-file run had67 passed and one429 wire-allowlist
  failure, corrected by the subsequent pair. Existing account/session/409
  confirmation tests passed. Groups overlap and are not summed as a new suite.
- Task-owned PostgreSQL18.6:23 named gates passed. Exact r5pt predecessor admission,
  only-three-body migration diff, all-five-principal new admission, V2 required
  30m/4h and600s/3000GET/24token/eight-in-flight policy, inactive/pending/deleted/
  unknown denial, expired unavailable observation, failure during owner change,
  both observed lock orders for claim/complete/confirm and source/cost-reserve/
  dispatch/publication passed. Actual pg_blocking_pids proves ordering. Authorized
  dispatch can settle/close after disablement; unknown usage is not refunded.
  Provider HTTP is injected offline. No production SQL or provider call occurred.
- Actual in-app localhost browser: actual callback router/HTML and React App/
  AccountSession components, synthetic account transport. Observed401/503,
  relative Return→Sign in→Retry, refresh from503 to401 without another borrow,
  malicious query non-reflection, Back returning anonymous,320/390/640 layouts,
  confirmation Cancel/focus return,409 fresh-auth instruction, uncertain503
  followed by one explicit inventory read,401 clearing a synthetic private draft
  and a new session not restoring it. No Generate or automatic mutation replay.
  Callback log:401, fixture303,503,401,401; one deliberate failing resource borrow,
  zero DB/provider. Every recorded response had all three no-store headers.
  The fixture maps its exact loopback Host to a synthetic configured ingress;
  this is not production TLS/Host acceptance or native200% qualification.
  Vite's disabled development WebSocket warning and omitted fixture brand asset
  are local-fixture limitations, not callback/provider errors.

Failures remain part of the record: initial backend expectations assumed303 or
collapsed denial (136 failures/1025 passes), then one old-origin expectation and
five new fixture cases exposed incorrect test setup (query below the actual
16384-byte bound and prevalidation expectations). They were corrected without
weakening ingress or assertions; later aggregate passed. The new outage fixture
initially had one wrong configured Host and12 passes; corrected13 passed.
Frontend initially exposed stale401 expectations, duplicate status regions and
the missing429 decoder entry; production fixes and affected reruns passed.

PG discovery passed, then four acceptance attempts failed on synthetic setup:
missing mock token scope, an absolute-deadline assertion anchored to creation
instead of auth_time, missing cost global policy and missing V2 business proof.
The final fixture uses real proofs/guards and passed23 gates. No retry/skip or
weakened deadline/worker policy was added. Type feedback included a state literal
and misplaced ignore; both fixed. One file-only mypy invocation had invalid
import context and is excluded; complete549-file check passed. Browser startup
first rejected a numeric production origin; task-only ingress mapping corrected
the verifier without relaxing production validation. Exact-edit postcondition
failures made no writes. Formatter feedback was corrected by literal hunks.

All six task PostgreSQL containers were stopped (tmpfs clusters cleared);
container metadata and synthetic gate/catalog summaries remain in task temp
directories. Task frontend/backend processes and browser tab were closed;
viewport override was reset. No user browser or private artifact was changed.
Real Auth0 success, production503 injection, all-error CDN behavior, native200%,
extension installation/Steam Send and paid report execution are NOT RUN.

## Custody and remaining obligations

At2026-09-25T13:27Z, the deadlines below had not yet arrived. Final delivery time
belongs to the handoff. No earlier-task receipt, backup, .env, browser cookie/storage
or private report was accessed. Only fresh author-entered credentials served the
bounded migration; their task process is closed. No backup, retention extension
or deletion was created. Reviews two roots/receipts
and all recorded pre-migration backups, including br-fancy-frog-ar13u4m1 and
br-quiet-morning-arz1h52x, retain September25 16:00Z. R5 finite private evidence
retains September26 16:00Z; ITAD parent/child September27 16:00Z; registration mail
September28 16:00Z; GPT-6/OpenCritic roots/receipts September30 16:00Z.
Earlier disposition remains unknown where unverified; expiry never implies
deletion or extension. Long-term service/M2M/receiver/checker secrets and DB
security records do not inherit these short deadlines. D1–D4 remain closed,
baseline/final-files TTL unknown, four earlier Neon condition-C operations closed.
The previous credential incident/rotation facts remain; no claim erases log copies.

Post-trial Auth0 mail/OTP/recovery rights and actual token expires_in remain
unknown. Required independent checks are adopted, but complete production
notification-loss isolation is NOT RUN and no15-minute worst-case guarantee is
established.100 stale checks cannot complete in10 seconds at one GET/second.
Windows synthetic timing is not a Linux production SLA.

A–I remain: sources/report quality; sustained research/cost/abuse; identity/mail/
sessions/support; data rights/full closure/recovery; configuration/deployment/
rollback; reliability/resources; browser/dependencies/downloads/extension;
exclusions and adopted minimum duties; human value/Release. R1 ledger, R2 current
schema, R3 history, R4 joint/C17 code and R5 production adoption remain accepted
within their bounds. Joint schema is installed through the current chain, but
research/global are closed and joint live quality/public source-use are open.
Export/full closure/restore/support/trial rights remain open.

Preserve single Generate, old family/combined meanings, joint14 sections, C17
formal/advanced-local entries, server-held author keys/no BYOK, five slots/no
auto-eviction, no default research credit, legacy local/opt-in, ProjectPG unscheduled.
R6 joins seven workstreams and3 nondevelopers/4 games; R7 needs exact independent
Release authority; R8 is bounded maintenance. Synthetic acceptance substitutes
for none of those human goals. G17AH remains sole34-row/DA authority; DA/6a/6b/W8
are not wholly closed. G17AG amended-byte regression remains
OMITTED BY USER — NOT PASSED; generic proof scheduled=0; existing v0.9 is preserved.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
