# Phase 6G-G18A — BFF Session HTTP Transport and Lifecycle Composition

Date: 2026-09-11; work began on 2026-09-10. Explicitly approved bounded backend
and security integration. Independent G18A closure/readiness review remains
pending. This record precedes material Git delivery; it does not predict its
own commit, status commit or push outcome.

Existing session services now have a bounded reusable HTTP transport and
real-PG integration evidence; ordinary product authentication and hosted
activation remain incomplete.

## 1. Authority, scope and environment

Starting pushed main B is `6363fa988853191b777d8c2b183317e463033eaf`,
`docs: record Phase 6G-G17AK push status`, tree
`d95f2dd153e613453a49e1d9480f56663a73e291`, sole parent
`dd60f5f86df1070010d6175035d255d82586446b`.
That G17AK material parent is
`feat: focus v1.0 on automatic reports and retire legacy surfaces`,
tree `f8585ca5d44c2ca64803a23178743f0b1ff84519`, sole parent
`0a85dfcc19d0f41e7ca5c74eff07de42a83b56df`.
Fresh task FETCH_HEAD, shared main/origin/main, direct remote and GitHub
connector agreed on B. Primary main remained clean at B. Actual enumeration
found 40 worktrees: 37 Windows worktrees, including this approved dirty task
and 36 clean others, with no lock files; exactly the three historical WSL
exceptions remain unverified. No ownership/safe.directory change was made.

The supplied G17AK review is **Pass — bounded source/contract and delivery
review, with repository-recorded execution evidence and the stated
browser-evidence limitation retained**. It is supplied evidence, not this
slice rerunning G17AK tests, DB, browser, 39 code hashes or a whole-repository
security audit. Its approved extra scope, DEV guard correction and cost-first/
case-local test-budget rules remain accepted.

[G17AK](../reports/phase_6g_g17ak_v1_report_only_cutover.md) owns the report-only product;
[G17AH](../../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
retains release-critical scheduling, the sole 34-row disposition and DA1–DA6.
[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md) and
[G16H](../../phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
retain applicable authentication/security contracts. G18 is the prospective
hosted application-composition family after G17AK; this first slice is G18A,
not G17AL. Historical identifiers are not renamed. A correction to G17AK may
still use G17AK.1. No future G18B/C/D contract or file is created.

Automatic Setup marker, dependency directories, exact worktree Python
executable, editable direct_url, import root and site-packages authority were
verified. Ordinary Python always used this worktree's absolute
`backend/.venv/Scripts/python.exe`; no install, environment rebuild, dependency
or lock change occurred. Windows test/cache work used fresh task temp directories
and UTF-8 subprocess transport. Heavy gates ran serially with unchanged workers,
pools, assertions and production/provider timeouts.

During the earlier opaque pre-execution rejection, the user separately approved
a bounded AGENTS resubmission rule. Its retained change permits only identical,
already-approved, demonstrably unstarted local actions under explicit limits;
it excludes credentials, live providers, DB/infrastructure, installation,
deletion, Git delivery and external writes and never overrides tool safeguards.
This subsequent governance authorization is separate from G18A's original
relationship-only AGENTS allowance. After the user selected Approve for me,
the original denied file-creation command succeeded unchanged. Success does
not establish that the suspected executor classifier defect was fixed.
Normal approval-mediated execution also resolved command-runner sandbox
limitations; no persistent proxy, ACL, safe.directory or security setting was
changed by the agent.

## 2. Exact material manifest

| Action | Path |
| --- | --- |
| Add | backend/src/game_market_intel/api/bff_session_models.py |
| Add | backend/src/game_market_intel/api/bff_session_runtime.py |
| Add | backend/src/game_market_intel/api/bff_session_http.py |
| Add | backend/src/game_market_intel/api/bff_session_app.py |
| Modify | backend/src/game_market_intel/authentication/mutation_guard.py |
| Add | backend/tests/unit/test_bff_session_models.py |
| Add | backend/tests/unit/test_bff_session_runtime.py |
| Add | backend/tests/unit/test_bff_session_http.py |
| Add | backend/tests/integration/test_bff_session_api.py |
| Modify | backend/tests/unit/test_session_mutation_guard.py |
| Modify | backend/tools/verification/postgresql_foundation.py |
| Modify | backend/tests/unit/test_postgresql_foundation_verifier.py |
| Add | docs/phase_6g_g18a_bff_session_http.md |
| Modify | AGENTS.md |
| Modify | backend/README.md |
| Modify | docs/architecture.md |

Material M is limited to these 16 paths. Only PROJECT_HANDOFF.md and
docs/history/milestone_history.md belong to the later status S. No extra
import-boundary test owner required modification.

All 13 migrations, mappings/grants/functions/RLS, report publication records/
ports/repository/service, five existing equality owners, authentication's
ordered 28 root exports, current/legacy app composition, frontend/WebExtension,
dependencies/configuration/Environment/CI, infrastructure/proof and old
authorities remain unchanged. Protected infrastructure tree remains
`da480614d66255311f5b31f908c68d699f9db336`. No real data or private evidence
was read, migrated or deleted.

## 3. Composition and operation inventory

| Surface | Operations | Health capabilities | Activation |
| --- | --- | --- | --- |
| Default api.app:app | 16 | 16 | Existing filesystem product; no session component or startup PG |
| Explicit local legacy factory | 30 | 30 | Local workbench only |
| Explicit session-only factory, disabled | 0 | No health route | Default; no resource factory/IO |
| Explicit session-only factory, auth0 | Exactly 6 below | No health route | Explicit canonical HTTPS origin and resource factory |

`create_session_bff_app` disables docs/redoc/OpenAPI and slash redirects.
It creates no default enabled module app, report/Project/legacy mounts, login,
callback, health placeholder, seed or debug endpoint. Missing enabled
configuration fails startup; it cannot silently become an anonymous report app.

`build_bff_session_runtime` accepts only explicit codec, CSRF keyring,
pre-auth/auth/authenticated UoW factories, clock, UUID factory and origin.
It constructs one CurrentSessionService shared by bootstrap, mutation guard
and inventory, plus the accepted rotation and revocation services. Requests
cannot choose mode, owner or keyring. No environment/config reader, raw
Session/proof accessor, UA parser or synthetic production branch is introduced.

| Method and route | One public service operation | Successful projection / Cookie |
| --- | --- | --- |
| GET /api/v1/session | SessionCsrfBootstrapService.bootstrap | Same resolution supplies summary and c1; no renewal |
| GET /api/v1/sessions | OwnSessionInventoryService.list_active_sessions | Ordered own summaries; no renewal |
| POST /api/v1/session/rotate | CurrentSessionRotationService.rotate_current_session | New safe summary/c1; one replacement s1 Set-Cookie |
| POST /api/v1/auth/logout | OwnSessionRevocationService.revoke_current_session | Completed local logout; clear |
| DELETE /api/v1/sessions/{session_id} | OwnSessionRevocationService.revoke_other_session | Completed own-other revoke; retain current Cookie |
| POST /api/v1/sessions/revoke-all | OwnSessionRevocationService.revoke_all_sessions | Completed all-own revoke including current; clear |

Session and CSRF bootstrap are deliberately merged; no /session/csrf route or
second resolution is added. Other-session UUIDs must be canonical lowercase,
hyphenated UUIDs. GET accepts no body, Content-Type or query. Every mutation,
including DELETE, requires parameter-free application/json and precisely an
empty JSON object with legal JSON whitespace. Extra/duplicate keys, arrays,
scalars, null, BOM, invalid UTF-8 and NaN/Infinity are rejected.

## 4. Input and response boundaries

The slice fixes its own transport budgets: 128 raw header fields, 32,768 total
header name/value bytes, 8,192 Cookie bytes across fields, 128 Cookie pairs,
1,024 request body bytes, a five-second whole-body deadline, and 16,384 public
JSON response bytes. These are new HTTP limits, not historical standards or
changes to service/provider timeouts. Excess input is rejected, never truncated.

The raw ASGI header list preserves duplicates. Duplicate non-Cookie headers
are conservatively rejected; security headers cannot be merged into an accepted
value. HTTP/2 Cookie segments retain field order; multiple HTTP/1.x Cookie
fields are rejected. Duplicate __Host-gmi_session keys are rejected even when
identical. Missing means None; empty/invalid singleton values reach the
existing session decision. No URL/base64 decoding, token repair or unquoting
creates a valid credential.

HTTPS and the canonical Host/port are required. Client Forwarded headers do
not establish trust. Sec-Fetch-Site must be exactly same-origin; a present
Origin must match and cannot be rescued by Referer. Only absent Origin permits
valid same-origin Referer fallback. Bootstrap and inventory share this rule.
Authorization, queries, method overrides, conflicting framing, unsupported
Transfer-Encoding/Content-Encoding and ambiguous Content-Length are rejected.
Actual body length must match a supplied Content-Length. Non-ASCII and
noncanonical targets are rejected before body/service work.

`http_origin_matches` and `SessionMutationGuard.preflight_metadata` are the
only authentication-core additions, both direct-module public bool-only
checks over existing parsers/_preflight_passes. They resolve no session, read
no keyring and call no clock/UUID/DB. Pure preflight is not authorization.
After raw metadata and preflight, the bounded body check precedes the single
service invocation; the service still performs its original guard/CSRF/session
authorization. Server-generated correlation UUIDs cannot be caller-selected.

The closed data/warnings/errors envelope exposes only selected session IDs,
created/last-seen/idle/absolute timestamps, admitted c1 and existing safe
browser/OS families. Inventory retains 1..10 rows, exact order and exactly one
current marker. Rotation supplies nullable browser/OS metadata and the existing
service retains its fixed browser client-kind marker. No owner UUID, subject,
raw UA/IP, s1, key/digest/proof, SQL/URL or exception input enters JSON.

October4 item27 amendment: authenticated bootstrap and rotation may additionally
return nullable account_email from the current owner's single verified external
identity, after transaction-bound session authorization is rechecked. Missing,
unverified or ambiguous identity yields null; foreign-owner data is rejected.
A session revoked between resolution and projection yields401 and clears the
cookie. Existing no-store/private response headers remain mandatory. Anonymous
responses and login inventory expose no email. This author-approved display
exception permits no email logging, extra identity identifiers or Management API
access, and changes no schema or authentication grant.

| Outcome | HTTP and Cookie action |
| --- | --- |
| Bootstrap authenticated | 200 summary/c1; retain |
| Bootstrap anonymous | 200 false/null/null; no action |
| Bootstrap invalid/account unavailable/deletion pending | Indistinguishable 200 anonymous; original clear action |
| Bootstrap service unavailable | 503 safe error; retain |
| Other operation anonymous/invalid/account unavailable/deletion pending | Unified 401; original Cookie disposition |
| Rejected | 403; original retain action |
| Service unavailable, inapplicable or invalid result | Safe 503; retain |
| Reauthentication required | 401; clear |
| Rotated | 200; new c1 and exactly one replacement Cookie |
| Current/all revoked | 200 completed; clear |
| Other revoked | 200 completed; retain |

Missing/foreign/expired/concurrently changed other targets keep the existing
uniform 503 behavior; they do not disclose a separate 404 or pretend success.
Selecting the current session as an other target retains the original rejection.

Every JSON/error response includes no-store, no-cache, nosniff, no-referrer and
Vary: Cookie, Origin. No CORS opening, Origin reflection, redirect, provider
logout, OIDC transaction Cookie or SessionMiddleware is added.
Replacement __Host-gmi_session is Secure, HttpOnly, Path=/, SameSite=Lax,
without Domain. Max-Age floors remaining absolute lifetime after service
completion; Expires does not exceed absolute expiry. Clearing uses the same
attributes plus Max-Age=0 and a past Expires. Bootstrap/touch/inventory never
renew the Cookie. Full JSON and headers are validated before response send.
A known successful rotation followed by local projection failure yields
reauthentication and clearing, with no credential or repeat rotation.
A send failure proves neither rollback nor client receipt.

## 5. Threads, transactions and lifespan

One complete synchronous service call runs in the installed framework's worker
threadpool after asynchronous bounded input reading. Each UoW enters, operates,
commits/rolls back and closes in one worker. BFF does not wrap another transaction
or directly operate the service UoW. No new pool or worker setting is introduced.

Pre-auth read-only rollback/close, each touch/rotation/revocation transaction
contract, commit uncertainty and post-commit close distinctions remain with
their accepted services. Credential publication requires definite commit and
clean close. Current/all revoke and other revoke retain different failure
actions rather than a universal cleanup rule.

An explicit lifespan resource context owns resource creation/disposal. Router
borrows its runtime; no cross-request Session is retained. Startup and resource
exit failures cannot be reported as successful startup/shutdown. Quiescence
waits for started service work before the external resource owner closes it.
Cancellation before service dispatch performs no service IO; cancellation
after dispatch waits for worker termination/cleanup, without abandoning a DB
worker, assuming rollback or automatically retrying unknown delivery.

## 6. Acceptance and retained failures

All required final serial gates passed on the final Python bytes:

| Gate | Final result |
| --- | --- |
| Ruff format / check | 350 files formatted; all lint checks passed |
| Strict mypy | 326 files passed, including the canonical PG verifier |
| Focused six-owner acceptance | 438 passed, 1 warning, 7.85 seconds |
| Full clean configuration | 5,547 passed, 25 warnings, 222.57 seconds |
| Full synthetic-hostile configuration | 5,547 passed, 26 warnings, 340.89 seconds |
| Canonical offline CLI | Seven paths, eight outputs, zero provider calls, outbound guard active |
| Canonical PostgreSQL 18.6 | Passed in 57.08 seconds; 15 HTTP fault cases and all retained mandatory matrices |
| Default/legacy isolation | Default 16/16, explicit legacy 30/30, retired fourteen safe 404 and no side effects, no default DB startup |
| Default fresh-process import isolation | Zero BFF-session or authentication modules imported |

The final PG run retains all 225 report-history and 112 publication negative
cases. Existing Starlette/AnyIO, Alembic configuration and optional Pydantic
warnings remain warnings, not failed gates. Full-run harness elapsed times
were 226.24 seconds clean and 345.05 seconds synthetic-hostile. No worker,
assertion, retry, production timeout or verifier precondition was weakened.

The canonical PostgreSQL stage uses real CurrentSession/CSRF/Inventory/Rotation/
Revocation services with real pre-auth/auth/authenticated role families. It
covers two owners and multiple sessions, exact bootstrap/inventory counts,
rotation/old-token rejection/new-token and CSRF binding, cross-owner/missing
other-target uniform rejection, own-other revoke, local logout/revoke-all,
worker/UoW termination and pool context clearing. Fifteen fault cases execute
real DML with before-commit, after-durability commit and post-close failures for
touch, rotation, logout, other and all revoke. HTTP dispositions and actual
database durability are both checked; raw credential disclosure is forbidden.
Original catalog, report publication, concurrency, migration/downgrade and
cleanup matrices remain mandatory. Final database inventory is unchanged:
g17aj0013, 13 revisions, 8 tables, 107 columns, 36 indexes, 32 policies and
14 production functions; mandatory skips are zero.

The installed postgres:18.6 image was used without download, with fresh
task-owned database/admin suffixes, ephemeral synthetic credentials, loopback-only
ports and tmpfs storage. Canonical schema/role cleanup and identity-checked
container removal completed. No existing database, URL, .env, provider or
business account was used. The test-only launcher called the existing canonical
entrypoint; no second repository runner was introduced.

Retained development failures: earlier response repr/envelope/lazy-route
fixtures were corrected; the first resumed focused run had 395 passes and four
rotation failures from a fixture incorrectly expecting empty client metadata.
The correct existing browser-kind assertion yielded 399 passes. Initial static
checks found formatting, unused imports, inaccurate test response types and
annotations; these were corrected without weakening assertions. A later
432-pass/one-failure run exposed the expected closed-category tuple missing the
new bounded verifier failure category; the tuple was extended literally.
A discovered non-ASCII DELETE target classification was fixed to 400 before
body/service work, with an added test. Exact-edit anchor/postcondition failures
stopped locally and were read back before correction; no fuzzy replacement or
blind partial-write replay occurred. The earlier opaque tool rejection remains
a pre-execution event, distinct from test failures. No failed run is called Pass.

Direct ASGI acceptance now additionally covers projection failure before send,
known-rotation clearing, cancellation before service with zero UoWs, event-loop
progress while a real service waits at its UoW boundary, worker completion before
lifespan resource exit, and send failure after commit with exactly one rotation.
The extra HTTP integration run passed all 36 cases. No production/service or
canonical-PG-verifier byte changed when these five additional cases were added.

An initial final-gate pass ran 5,542 tests under each clean/hostile environment
before those extra cases. The first CLI attempt failed its output-root GUID
precondition before any CLI child ran; the launcher basename was corrected
without changing verifier rules. Final full regressions include the extra cases.

The final twelve-Python-file binding is
`146cfc01e0daf26a1bd3cd5a442558ffcc096a181a4f3cfb765094f388933f86`.
It is SHA-256 over the sorted-key, compact JSON mapping of the manifest's twelve
Python relative paths to each file's SHA-256, followed by LF. Final Git staging
rechecks this binding. Canonical PG acceptance uses the final production and
verifier bytes; later test-only additions do not alter that execution.
Four unchanged explicit PG integration entrypoints are **OMITTED — NOT RERUN**;
their recorded G17AJ
acceptance is reused, not upgraded into new execution. Pure-preflight additions
preserve existing service decisions and ordered authentication exports.
Frontend/WebExtension, full browser/200%/download and real 6b are
**OMITTED — NOT PASSED** in G18A. In-process HTTPS TestClient/Cookie-jar tests
do not prove native-browser TLS/HttpOnly/SameSite; raw HTTP/2 scope tests do not
prove a deployed HTTP/2 server. ASGI framing checks are not complete proxy
request-smuggling acceptance. No real Auth0/Resend/provider, 6a/6b/W8,
production restore, Gate2 or Release was executed.

## 7. Complete remaining v1.0 owner register

G15 Minimum/Preferred/Post-v1.0 tiers and G16A canonical-artifact/data-recovery
authority remain; this slice does not reduce them.

| Owner | Current state | Hard dependency | Next deliverable | Acceptance | Tier | Blocking gate |
| --- | --- | --- | --- | --- | --- | --- |
| A. Report History / APP-DATA | G17AI/G17AJ internal PG capability; product FS | Real owner/session and report wiring; applicable migration | Protected report composition | Per-user latest-five, bytes/hash, immutable lineage, replay/conflict/delete/reconciliation and full report end-to-end | Minimum | Real binding and applicable migration/cutover before activation |
| B. Legacy / custody | Manual/Custom/Structured Review/decisions/Projects remain local legacy | Validated new need plus approval to reinstate | No scheduled Project PG/cloud/exclusive migration | Preserve actual held-data custody/export/delete responsibility | Not selected hosted v1.0; no automatic post-v1 commitment | New scope approval; never a Report PG prerequisite |
| C. AuthDB-4/operator/lifecycle | Remaining account-security/data lifecycle unimplemented | Separate least-privilege lifecycle M2M and operator/event contracts | Bounded lifecycle/operator implementation | Authenticity/dedupe/replay/order/reconciliation; operator MFA/fresh step-up/recovery/breaker; 30-day grace/restricted cancel/revoke/finalize/tombstones/reregistration; account/identity/report/artifact deletion; audit minimization/retention/purge, usage/quota/cost | Minimum | Actual lifecycle principal and cross-domain convergence; no fictitious Project-table adapter |
| D. Report migration/export/delete | No import/cutover | Bootstrap owner, report persistence/lifecycle, backup plan; no Project dependency | Inventory → plan → stage → verify → activate → cutover | Backup/copy-first, stable IDs/bytes/hash/lineage, quarantine/idempotency/rollback/source preservation; no v1 field invention/in-place rewrite; read-only old report roots, no infinite dual-write; export completeness/status/expiry and backup retention disclosure, no secure erase | Minimum | Actual migration/export-delete/rollback acceptance |
| E. BFF/React / APP | This session HTTP component only | Accepted SessionSvc/OIDC Runtime1–4/G17U/Action interfaces and explicit synthetic settings | OIDC signup/signin initiation, callback/transaction Cookie; then React account/session/recovery and protected report ownership | Resource/config/adapter/cache lifecycle/readiness/pre-session abuse, exact transactions, Cookie/CSRF/origin/session/recovery and real browser 6b | Minimum | Offline may precede W8; actual 6a/6b/W8 required before production |
| F. W3–W8/Auth0/email/custody | Offline profile/Action/scaffold; actual convergence incomplete | Named business/legal/security/billing owners and approved real operations | Three environments, region/residency/reachability/plan/cost, permanent issuer/domain/origin/callback/namespace/settings; restricted entry/readback | Action whole bytes/hash/runtime/version/ordered binding; Resend account/key/DNS/templates/delivery/outage; separated principals, S1 rotation/revoke/recovery, normalizer/key/mutation-epoch; secret manager/remote state/locks/history/recovery and DA1–DA6 | Minimum | Provider 6a, production W8 and post-BFF 6b; S3/SSE-KMS/use_lockfile remains leading candidate only |
| G. Selected sources / Source | Conditional targets remain | Per-source method/legal/commercial/identity approval | OpenCritic → IsThereAnyDeal → Gamalytic packets | Attribution/cache/retention/export-delete/cost/quota/exit; offline and approved live evidence; no silent substitution, default critic full text or price/estimate-as-sales claim | Minimum >=1 full new dimension; Preferred all three | Each source's actual gates |
| H. Hosting/managed PG/ops | No hosted runtime or production restore | Vendor/region/budget/TLS/roles/pools/migration owner/security | Hosting/custody/monitoring/recovery packet | Secrets/access/Host-CORS/egress; redacted monitoring/abuse/quota; encrypted backup/PITR/isolated restore/portable export; canonical parity/RPO/RTO/retention/drills/incidents/exit | Minimum | Actual managed PG and operations/restore acceptance; task DB is not production recovery |
| I. Product/support/release | Report-only local surface; real-user and release gates remain | Integrated candidate and independent users | Formative, support/candidate/release evidence | Seven families/evidence/limitations/necessary Steam manual actions; English UI/report, en/zh-Hans metadata, bilingual reviews; language is not geography; loopback/hosted extension/store support gates; retained Vite/Gate1 limits | Minimum applicable support; other targets separately gated | Gates2–6 and separately authorized production activation |

Sequence: G17AK report-only → G18 session HTTP / OIDC BFF / React / report
ownership → report migration/lifecycle/data closure. Actual Auth0, selected
sources and hosting/recovery can progress on separately approved parallel tracks;
they converge at actual 6a/6b/W8, formative, Gates2–6 and separate activation.
A full BFF must close anonymous-report and filesystem-global-history bypasses
before composition. Simply mounting this session router beside the unauthenticated
report app is not a secure hosted cutover.

Gate1 remains Mixed/Narrow. Gate2 requires at least three non-developers and four
games; AI/developers do not count. Gate3 assesses the final candidate's security,
legal, browser, data/migration/restore, source and operations evidence. Gate4 is
independent repository visibility approval. Gate5 binds exact main/tree/scope/
version/support/evidence/rollback/limitations. Gate6 needs a separately executable
Release-qualified contract. Email auto-link/merge remains prohibited; necessary
rotation/recovery remains Minimum.

All estimates are **historical pre-contraction / not recalculated / not
countdown**: Gross Minimum34–61 / Preferred41–72; Critical14–24 /16–27;
Parallel20–37 /25–45; Authentication9–14 /11–17; AuthDB-4 4–7 included within
Data11–18; Data+PG/recovery13–22 inclusive. No mechanical subtraction or new
estimate freeze follows. Generic proof scheduled slices remain zero.
Incomplete FullL3/Proof-P1/P2/strict-P0 is not a universal offline-work blocker.
G17AG's **OMITTED BY USER — NOT PASSED**, old failures/quarantine/private-retention
dispositions and proof README/SourceMap bytes remain unchanged; old evidence was
not reopened, re-timed or cleaned.

## 8. Delivery and stop boundary

Authorized path: B → material M → first main-only push/readback → status S →
second main-only push/readback. No PR or feature-branch push. Material title:
`feat: compose BFF session HTTP transport and lifecycle`; sole parent B.
Status title: `docs: record Phase 6G-G18A push status`; sole parent actual M
and only the two status paths. S records completed M/first-readback facts,
not its own future SHA or second push. Feature remains at M; no recursive
third status commit. Actual delivered identities belong to the later status
record and final readback.

The existing v0.9-provider-neutral-game-research annotated object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and Release370723421 are
read-only protected; no assets/metadata/visibility changes.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

Stop after delivery for independent G18A closure/readiness review. No automatic
OIDC HTTP, React, report composition, AuthDB-4, migration, real Auth0, source or
hosting slice follows. Advanced stays retired and Project PG is not restored.
No production account, ordinary sign-in, React account UI, browser 6b or
deployment is claimed.
