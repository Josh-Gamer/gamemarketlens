# Phase 6G-G18B - OIDC Authentication HTTP Flow and Session Composition

## 1. Decision, authority and approval

2026-09-11. Explicitly approved bounded backend/security integration. This slice
composes accepted OIDC Runtime 1/2/3/4, the G17U Auth0 profile and G18A session
HTTP through an opt-in authentication-only application. It does not select a
hosted deployment or switch the ordinary product entry.

Incoming B is `60d13b0f958a5344972ea932c99da5e3de38cf6b`, titled
`docs: record Phase 6G-G18A push status`, tree
`c8e17473493b7cea02b78a17a5edccf87348770f`, sole parent
`941e5ce4d414fb107db6cbadd5668cc1b2c7b97b`. That G18A M is titled
`feat: compose BFF session HTTP transport and lifecycle`, tree
`30c7a70da5e332daad42b9f36b1e921edf6cc27c`, sole parent
`6363fa988853191b777d8c2b183317e463033eaf`.

Supplied independent G18A review: **Pass - bounded source/contract and delivery
review, with repository-recorded execution evidence accepted.** It inspected
GitHub objects, relevant HTTP/runtime/lifespan sources, test structure, OIDC
integration points and execution records. It did not rerun tests, DB or browser,
inspect local worktrees, recompute every execution hash or perform a complete
repository security audit. G18A pre-delivery prose remains its historical
snapshot; its S and Git objects carry subsequent delivery facts. The original
unchanged-command resubmission after the user's approval-mode change does not
prove the executor's root cause was repaired. Repository rules never override
tool/platform restrictions or authorize blind retries of started tests/DB work.

[G17AK](../reports/phase_6g_g17ak_v1_report_only_cutover.md) owns the ordinary report-only
product; [G17AH](../../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
owns current release dependencies, the sole 34-row disposition and DA1-DA6.
G17T A1/C1/S1/D2, G17J transaction material, G17P callback, G17Q/G17S handoff,
G15 tiers and G16A persistence/recovery boundaries remain authoritative.
Independent G18B closure/readiness review is **pending**.

## 2. Implemented surface and resource composition

| Application | Enabled operations | Disabled operations | Health capabilities |
| --- | ---: | ---: | --- |
| Ordinary api.app:app | 16 | Not a BFF mode | 16, unchanged |
| Explicit local legacy | 30 | Not a BFF mode | 30, unchanged |
| Explicit G18A session-only factory | 6 | 0 | None added |
| Explicit G18B authentication-only factory | 9 | 0 | None added |

New routes are POST `/api/v1/auth/sign-up`, POST `/api/v1/auth/sign-in`, and
GET `/api/v1/auth/callback`. The same app includes the existing session router:
GET `/api/v1/session`, GET `/api/v1/sessions`, POST `/api/v1/session/rotate`,
POST `/api/v1/auth/logout`, DELETE `/api/v1/sessions/{session_id}`, and
POST `/api/v1/sessions/revoke-all`. It mounts no session subapplication,
report/history/legacy router, health, docs, debug or seed route. These inventories
are not summed into a default 25/25 product.

Direct-module owners are `api.bff_auth_models`, `api.bff_auth_runtime`,
`api.bff_auth_http`, `api.bff_auth_app`, and `api.bff_auth_admission`.
`BffAuthenticationHttpConfig`, `BffAuthenticationRuntime`,
`build_bff_authentication_runtime`, `build_bff_authentication_router` and
`create_authentication_bff_app` form the explicit composition seam. The async
runtime builder executes inside the owning application loop. No new root export,
provider/framework replacement, dynamic policy registry or configuration file is
introduced. The ordered 28 authentication exports and five equality owners stay.

Config is strict, frozen and secret-free: disabled or auth0, canonical HTTPS
expected_origin, existing provider configuration and existing Auth0 profile.
Disabled defaults construct no runtime coordinator, adapter, keyring, database or
network resource and never evaluate the caller's factory. Missing enabled
configuration/factory fails startup. Browser/request/environment values cannot
choose mode. The only callback is expected_origin + `/api/v1/auth/callback`;
scopes are exactly openid/email; the only internal return destination is research,
mapped to `/`. Issuer and all endpoints must satisfy the explicit same-environment
origin allowlist; config/profile/client credential identities agree, and C1
policy derives from that same validated profile.

The builder receives explicit session/CSRF/transaction/PKCE/auth-mutation keys,
three UoW factories, wall/monotonic clocks, UUID/entropy callables, endpoint policy,
client credential and optional existing httpx transport. It constructs the real
five-service session runtime, initiation, one provider adapter, callback and
handoff services. Handoff and bootstrap share one session codec and UoW families;
initiation/callback share the same transaction keyring. No external authenticated
result, private Session, proof or digest is an HTTP dependency.

`bff_http_common` and `bff_http_resources` extract only bounded HTTP parsing,
Cookie helpers, owned waits and borrow/drain. G18A handlers retain their six
operations and transaction/result semantics. One borrowed runtime survives all
owned work. Shutdown rejects new borrows, drains dispatched work, then closes
adapter/cache/client; only afterward does the external resource context dispose
its Engines. Close failures remain failures. Startup performs no discovery.
Session routes use neither provider operations nor authentication rate buckets.

## 3. HTTP, authorization URL and Cookie contracts

October5 item29 narrowly supersedes the original empty-body and decoration
wording below: sign-in/sign-up admit the optional finite website `ui_locale`,
and Auth0 receives `ui_locales` after `connection`, before the unchanged
standard eight parameters. Existing recent-auth sign-in intent fields remain.
See [current login-language contract and evidence](../../project/auth0-login-languages.md).
All other framing, signed-intent, callback, cookie and security bounds remain.

The original initiation is query-free, parameter-free application/json and a strict empty JSON
object with optional JSON whitespace. G18A's bounds remain: 128 raw header fields,
32,768 header bytes, 8,192 Cookie bytes/128 pairs, 1,024 body bytes and a five-second
body deadline. Header multiplicity, framing, HTTPS/Host/exact target and method
overrides are checked before service work. Sec-Fetch-Site must be same-origin.
A present Origin must match; a Referer cannot rescue it. Only absent Origin may
use a valid same-origin Referer. No existing s1/c1 or mutation guard is required
for these pre-session endpoints.

After structural validation and local admission, provider preflight must succeed
with valid issuer/endpoints before a single worker initiation creates an attempt.
After definite commit and clean close, the exact returned authorization intent
is passed once to generic adaptation and then, with that same result/intent, to
the existing Auth0 profile decorator. The tuple of pairs is encoded with urlencode;
there is no invented .url property, reconstruction with different state, repair,
truncation, retry, alternate secret or failed-attempt deletion.

Sign-in uses connection plus the unchanged eight standard parameters. Sign-up
adds screen_hint=signup and prompt=login before those eight. Scope is openid email,
response_type code, PKCE S256. No audience/resource/offline_access/login_hint/
max_age/acr_values/organization/invitation or caller connection/return/email
parameter is admitted. Ordinary sign-in does not force fresh password; the
password-method C1 claim does not establish MFA or fresh step-up.

Success is 200 with `{data:{outcome:"authorization_started",authorization_url},
warnings:[],errors:[]}` and one transaction Set-Cookie. The validated HTTPS URL
is transient browser navigation material, ASCII at most 4,096 bytes. It must
never be logged or retained in analytics/browser storage. Future React needs a
same-origin POST followed by top-level window.location navigation, with no
cross-origin fetch/no-cors/CORS workaround. That browser behavior is not shipped.

`__Host-gmi_oidc_tx` is Secure, HttpOnly, Path=/, SameSite=Lax and has no Domain.
Its value and expiry come from the existing transaction intent: eight minutes.
Max-Age floors remaining lifetime at response assembly; Expires never extends it.
Expired credentials are not published. The browser has one transaction slot;
new successful initiation replaces it and does not promise independent multi-tab
login. A replaced/mismatched/expired callback cannot repair its Cookie.

Initiation structure failures are safe 400/413/408, origin failures 403,
admission 429, and service/provider/config/adaptation failures 503. Failure never
clears an existing application session. An undelivered durable attempt expires
under the original protocol; transport failure is not proof it was revoked.

## 4. Callback validation and publication

Callback is a top-level navigation: Sec-Fetch-Mode navigate, Sec-Fetch-Dest
document, Sec-Fetch-Site one of same-origin/same-site/cross-site/none. It is not
subject to the mutation same-origin rule. Fixed HTTPS/Host/path, no body,
Content-Type or override, bounded headers and strict Cookie multiplicity still
apply. Origin/Referer/fetch metadata are transport filters, never identity proof.

Raw ASCII query is at most 16,384 bytes and six pairs. Exactly one strict form
decode rejects invalid percent/UTF-8/control, duplicate decoded keys, empty
segments, bare keys and unknown keys. Code shape is state+code+optional iss;
error shape is state+error+optional description/URI/iss, mutually exclusive.
State retains the canonical 43-character wire contract, code the existing
1..4096 OAuth NQCHAR contract. Error is visible ASCII up to 128; description and
URI are limited to 1,024/2,048 UTF-8 bytes then discarded, never fetched or stored.
An optional iss must equal configured issuer; its absence does not waive ID-token
issuer validation. Unknown bounded errors use OTHER_PROVIDER_REJECTION. Real
Auth0 response shape remains a 6a gate.

Duplicate transaction or application Cookies are rejected even when equal.
HTTP/2 Cookie segmentation preserves order; credentials are never URL-decoded,
unquoted or repaired. Transport/query/typed request construction precedes
Runtime 3. Actual state, independent transaction Cookie, PKCE, nonce, issuer,
audience, signature, time, verified email and signed four-field C1 remain required.
Issuer+subject binding and the prohibition on email auto-link/merge remain.

One complete_callback runs. Only exact HANDOFF_READY with complete material
permits one worker complete_handoff using SafeBrowserClientMetadata(None,None).
Only exact SESSION_READY with a valid application credential and research return
publishes s1 after definite commit and clean close. The response is empty 303,
Location `/`, with independent raw Set-Cookie fields clearing tx and setting
`__Host-gmi_session`. The latter retains Secure/HttpOnly/Path=/SameSite=Lax,
no Domain and the original absolute session expiry.

Provider-error callbacks consume/record failure without token POST or Runtime 4.
Every known-target terminal callback clears tx and returns only `/`; admission
rejections retain safe 429/503 with tx clearing. Early ambiguous/wrong target
failures are safe 400/413 without cross-target Cookie changes. Failed callbacks
preserve the existing session and never revoke other sessions. Later pages must
use bootstrap to determine login state; no success/error/PII/query redirect is
invented. Response/header construction finishes before send. Failed assembly or
send after durable handoff does not prove rollback or authorize replay, new
session issuance, credential caching or compensating revocation.

## 5. Sync/async, admission and privacy

The sole changed authentication core owner is oidc_callback. Its direct-module
OidcCallbackSyncExecutor Protocol has generic async run(callable). Default callers
retain inline execution. The BFF explicitly injects the owned worker executor.
One entire consume step and each of the five terminal-failure branches execute
inside a worker; enter/SQL/commit-or-rollback/close stay on that thread. Async
provider discovery/JWKS/token exchange remains on the original application loop,
with no DB transaction open for that flow. Initiation and handoff likewise use
one complete worker call; no private Session crosses threads and no per-request
asyncio.run or new threadpool is introduced.

Ordering remains consume commit+clean close, one provider exchange, required
terminal failure or handoff, pre-auth rollback+close, then one activation/sign-in
mutation and definite commit+clean close before a credential. Consume unavailable
still commits; terminal-failure unavailable rolls back; Runtime 4 exact unavailable
commits; malformed/operational failures retain their original owner contracts.
Same-K2 nonce, PKCE seal/AAD, claim/normalizer epochs, durable replay, audit/locks,
session cap and stable eviction are unchanged. They are not generalized as
all failures rollback.

Cancellation before dispatch does zero work. After dispatch, owned tasks and
workers run through termination/cleanup before cancellation propagates or resource
shutdown continues. A cancelled/disconnected client may not receive a Cookie for
already durable work. No retry follows. Tests use events/barriers and thread
records, including loop progress during blocked DB work and slot retention.

The new fixed process-local limiter permits ten combined initiation admissions
per rolling 60 seconds, sixty callback admissions per rolling 60 seconds, and
four shared in-flight flows. Excess work receives immediate 429 without a queue.
Failures consume their admission; slots release only after owned completion.
Only bounded monotonic timestamps/counters are retained, with fail-closed clock
anomalies. No IP/identity/request retention, background reset or distributed
anti-abuse claim is added. Provider outage and these buckets cannot prevent
existing sessions from bootstrap/logout. Edge/distributed quotas and UX remain
actual deployment acceptance.

Application responses retain no-store/no-cache/nosniff/no-referrer and applicable
Vary, with no open CORS or Origin reflection. These application owners contain no
raw callback/authorization URL, code/state/token/secret/Cookie/email/subject
logging or exception-input echo. HTTPS ASGI clients and MockTransport establish
neither TLS deployment nor native browser SameSite/HttpOnly/6b. Upstream ASGI server
or reverse-proxy access logs are outside this evidence: deployment must disable
sensitive-URL logging or record only safe paths and closed outcomes.

## 6. Acceptance, failure and byte-binding record

Final acceptance runs used the exact current-worktree .venv/Scripts/python.exe,
with matching sys.executable, editable direct_url, import root and Setup schema-2
marker. No package/lock/Environment change, install, borrowed environment or
manual setup occurred. Child-only clean/synthetic-hostile environments came from
the unchanged canonical offline-isolation owner. Heavy gates ran serially; no
worker, retry, assertion, production/provider timeout or global test budget was
changed. Native fetch/direct remote/GitHub and clean primary all matched exact B.
Worktree inventory was 41 total, 38 Windows checked, the same three historical WSL
locations unverified, zero unrelated dirty Windows worktrees and zero locks.

| Final gate | Actual result |
| --- | --- |
| Backend-wide Ruff format/check | Passed; 363 Python files already formatted |
| Strict mypy src/tests plus canonical PG verifier | Passed; 339 source files |
| Focused OIDC/profile/callback/handoff/BFF/verifier preservation | 1,389 passed, one warning, 16.72 seconds |
| Full clean backend | 5,711 passed, 26 warnings, 248.51 seconds; launcher 251.28 seconds |
| Full synthetic-hostile backend | 5,711 passed, 25 warnings, 207.14 seconds; launcher 210.13 seconds |
| Canonical offline CLI | Seven paths, eight outputs, zero provider calls, outbound guard active |
| Canonical real PostgreSQL | PostgreSQL 18.6 / server_version_num 180006; all mandatory matrices passed, zero skips; 20 added authentication cases; launcher 39.62 seconds |
| Explicit current-session PostgreSQL entrypoint | Passed, cleanup and zero skips; launcher 6.61 seconds |
| Explicit initiation PostgreSQL entrypoint | Passed, cleanup and zero skips; launcher 4.50 seconds |
| Explicit callback PostgreSQL entrypoint | Passed, cleanup and zero skips; launcher 7.01 seconds |
| Explicit handoff PostgreSQL entrypoint | Passed, cleanup and zero skips; launcher 6.23 seconds |
| Fresh isolated application inventory/import | Default16/16, legacy30/30, session0/6 and auth0/9; no default BFF or authentication import |
| Protected bytes and scope | Exactly 23 material paths, 14 added/nine modified; 845 other tracked files byte-identical to B; UTF-8 without BOM and LF; git diff --check passed |

The four explicitly rerun owners are
`tests/integration/test_current_session_service_postgresql.py`,
`tests/integration/test_oidc_authorization_initiation_postgresql.py`,
`tests/integration/test_oidc_callback_orchestration_postgresql.py`, and
`tests/integration/test_oidc_authentication_handoff_postgresql.py`. They remain
unmodified, with their historical checkpoints, hashes and SQL/security assertions.
They execute their existing main entrypoints, not pytest-only collection.

Real PG used only the installed postgres:18.6 linux/amd64 image,
sha256:4ef4dbc939d61acea57712655ddb4b4ab27419c913f94cca0cd57cb3ea3c2280.
Each invocation received a fresh suffix, instance and ephemeral credentials,
loopback-only published port and tmpfs database storage. No image download, WSL/
Docker architecture change, old URL/.env or shared database was used. PG elapsed
figures include disposable-instance startup through verifier completion; cleanup
was confirmed afterward. All eight task-owned containers, including failed and
diagnostic runs, were removed with their ephemeral storage; the final label
inventory was empty. Synthetic pytest/mypy/CLI temporary outputs are retained at
fresh task-specific external paths under the proportional cleanup rule; no
unrelated temporary directory was removed.

Failures remain part of this record:

- The first G18A/callback preservation run had 198 passed and one failed static
  test: its old class/await inventory did not yet include the approved executor
  seam. Only that expectation was extended; the final preservation and full
  regressions passed. Early new HTTP integration ran ten cases, then 39 after
  durability/unknown-kid/concurrency additions; event-driven lifecycle passed 21.
- Early Ruff checks found import ordering/unused imports and line formatting.
  Mypy initially could not create its sandbox cache (confirmed PermissionError),
  then exposed duplicate test-module names, explicit re-export/literal typing,
  a redundant ignore, nested verifier class-name resolution and a tuple-length
  annotation. Bounded exact edits corrected these issues; no configuration,
  broad type-ignore, dependency or assertion weakening was used.
- The first canonical PG invocation failed safely after 38.37 seconds: the new
  fixture supplied a four-character transaction bundle ID, while the existing
  protocol requires exactly eight. The invalid/valid constructors were confirmed
  offline and the fixture was corrected; the production crypto contract stayed.
- The second PG invocation failed safely after 33.31 seconds at the new lifecycle
  observer. A separate fresh-state diagnostic (39.64 seconds) captured only
  exception type and source locations. It located the final assertion: the
  observer missed the real read-only UoW rollback performed internally during
  close. Existing source confirmed that behavior. Engine rollback observation
  was added, preserving the same transaction assertion, and the full canonical
  final run plus all four explicit entrypoints passed. No failed invocation was
  relabeled as Pass or blindly repeated to seek a green outcome.
- Native sandbox fetch/FETCH_HEAD permission and primary ownership checks, Docker
  pipe access and mypy cache access required the authorized execution surface.
  No safe.directory, ACL, ownership, proxy, DNS, Docker or Environment settings
  were changed. A metadata probe initially used the wrong distribution name;
  pyproject and installed distribution metadata resolved it without setup repair.
  rg was unavailable and subsequent discovery used native Git/file reads.
- Literal-edit guards stopped several batches at a nonunique or retained old
  anchor. One early insertion's post-readback guard found its unchanged anchor
  inside the intended new block; direct readback/diff confirmed a single correct
  insertion. Later pre-write checks prevented that shape. No fuzzy edit,
  whole-file reconstruction, partial duplicate block or unreviewed patch remained.

Final execution binding is the SHA-256 of an ASCII JSON object mapping each
following repository-relative path to its SHA-256, with sort_keys=True and
separators=(',', ':'). Its value is
`c71f0d16e0664d4259d80af39027302be2bf713b5218357c101c7a988c4d2200`.
Both full suites checked it before and after execution. Final production and
canonical-verifier bytes are those accepted by PostgreSQL; subsequent changes
are documentation only. Material delivery rechecks this binding.

| Bound Python path | SHA-256 |
| --- | --- |
| backend/src/game_market_intel/api/bff_auth_admission.py | 3047794b67de00a57594d54691eb302e09c377e412638c92ae333fe5fed3a516 |
| backend/src/game_market_intel/api/bff_auth_app.py | 4ed641abfbfb8cd3a36a36f68a25bac4b24182e30ef0c0eb7f7a42baa89455d9 |
| backend/src/game_market_intel/api/bff_auth_http.py | 006f91c118e1af8b8aa4ac1698703980abebe7e748e8a51bf8f4d24847c2544f |
| backend/src/game_market_intel/api/bff_auth_models.py | 16a1c4e2ca05dc70b3803b5539e5bd2640569fab98c4852ce6bf3b39f15b7a1d |
| backend/src/game_market_intel/api/bff_auth_runtime.py | 564ce5330e29a19e3e86fde3b5707c3450e0c0a792c93535866033f7f1b05ee7 |
| backend/src/game_market_intel/api/bff_http_common.py | f4854fc99c12c420092833efbfc84721c1efdd99c342ce2f4998287afd4f265d |
| backend/src/game_market_intel/api/bff_http_resources.py | 8da8db8136f116ff0a7a2730a0b0f86626e6e4a555f7524f7625d6d02418a5c9 |
| backend/src/game_market_intel/api/bff_session_app.py | 7d301d1c8763bdde8b862f6c01737142a4f261e8bb903f9b60ccbf80b7718f22 |
| backend/src/game_market_intel/api/bff_session_http.py | 80dfb4d8f8fc748a63e6034897686e0beb18e599aec14caedcf8d52bfbd44d1d |
| backend/src/game_market_intel/authentication/oidc_callback.py | 5778e36da818d4532cee4d4345cbc3a1251028882d23b25b29f5e75cbe613f86 |
| backend/tests/integration/test_bff_auth_api.py | fe9ba7585ba3f36b1d060b6321541b674e3ed8ecac6d503674877434a4b6da81 |
| backend/tests/unit/test_bff_auth_admission.py | 8132c01e1627382423aa02c28d4b913b1c7fecad699ebe89537cda159fdc43b7 |
| backend/tests/unit/test_bff_auth_http.py | b60436c0393579dffddb97aabaf2985b508e1b1e71f14a1185963e319ada424d |
| backend/tests/unit/test_bff_auth_models.py | cc99bd4c620840a6a33ff240a4b1d1935af341f3b8e3276320ea0f4babbbe875 |
| backend/tests/unit/test_bff_auth_runtime.py | 085d2c1bebcb833f4dffda868dba1f30ebc70132e058a920f40f857968faee6b |
| backend/tests/unit/test_bff_http_common.py | c39c33d9d625950902748bff217a89aa2d6775e8a0f5b25ce905bb41fc29b246 |
| backend/tests/unit/test_oidc_callback.py | bfede6a57ae3f209ef0eb3f9b7882794f1680720d273b6ac42d3e4b6472203fe |
| backend/tests/unit/test_postgresql_foundation_verifier.py | 00169c2e8e6294eee6c74c36d6086e9dfa38f70034580928963d697645d66625 |
| backend/tools/verification/postgresql_foundation.py | a25919ace83e126031ef1ecde1c78501ad94ef3b70af9859567c897a6b229ec8 |

All execution is local and synthetic. The exact affected existing test manifest
is tests/unit/test_oidc_callback.py and tests/unit/test_postgresql_foundation_verifier.py;
G18A tests and all four explicit PG owners retain their bytes and assertions.
The callback static boundary expectation adds only the permitted Protocol and
six executor awaits, preserving the one async provider exchange. New tests occupy
the five approved owners plus optional test_bff_http_common.py. The canonical
verifier owns the new matrix; no second repository runner exists.

The canonical matrix uses actual Runtime 1-4/G17U/G18A and role-specific UoWs,
with fresh synthetic credentials and only provider MockTransport. It begins with
zero users/sessions, then proves HTTP sign-up, durable attempt, signed callback,
activation, s1/bootstrap, existing-binding sign-in, CSRF/inventory/rotation/logout,
two-owner isolation, rejection/replay and twelve real commit/close fault cases.
Its actual added count is 20. Original G18A 15 fault cases and G17AI/G17AJ
225/112 matrices remain, including security/catalog/upgrade/downgrade/cleanup.
The catalog remains g17aj0013: 13 revisions, 8 tables, 107 columns, 36 indexes,
32 policies, 14 functions. Production/migration bytes and all database objects
are unchanged by G18B.

Frontend/WebExtension, native browser/200%/downloads, real Auth0/Resend/provider/
model/source requests, 6a/6b/W8, production restore, Gate2 and Release are
**OMITTED - NOT PASSED**. No account BFF is imported into the default filesystem
product and no protected report/PG composition or migration ships. Ordinary
Research a game / Recent reports remain; Advanced and Project PG stay retired.

## 7. Complete remaining-owner register

Minimum/Preferred/Post-v1.0 are not narrowed by this slice. Required rotation and
recovery are not optional. Each successor still requires its own explicit scope
approval and actual acceptance before activation.

| Owner | Accepted/current boundary | Remaining work and evidence |
| --- | --- | --- |
| A. Report History | G17AI/G17AJ internal owner-isolated foundation/publication accepted; product FS | Bind real owner/session, protect every report endpoint, wire service/PG, applicable FS cutover, and complete report creation/history/download/regeneration/delete end-to-end. |
| B. Legacy/custody | Manual/Custom/decisions/Projects excluded from hosted v1.0 | No Project PG/cloud continuity/exclusive migration scheduled; reinstatement needs validated need and approval. Actual held-data custody/export/delete obligations remain. |
| C. AuthDB-4/operator/lifecycle | Existing accepted auth/session foundations only | Separate M2M; authenticated events, dedupe/replay/order/reconciliation; operator MFA/fresh step-up/recovery/breaker; 30-day grace, restricted cancellation, revoke/finalize/tombstones/re-registration; account/identity/report/artifact cross-domain deletion; audit retention/minimization/purge; usage/quota/cost. No nonexistent Project adapter prerequisite. |
| D. Report migration/export-delete | No migration/cutover or cross-domain export/delete | Bootstrap owner; inventory/plan/stage/verify/activate/cutover; backup and copy-first preservation of IDs/bytes/hash/lineage; quarantine/idempotency/rollback/source preservation. Invent no v1 fields; old roots read-only, no infinite dual-write. Export status/completeness/expiry and backup-retention disclosures; no secure-erasure claim. |
| E. BFF/React | Explicit authentication nine-route component, separate from default product | Account/verification/recovery/session UX, complete report owner protection, config/secrets/real proxy/limits/readiness, real 6b and report data closure. Auth router beside anonymous FS reports is not secure hosted composition. |
| F. W3-W8/Auth0/email/custody | Synthetic protocol evidence; no actual provisioning | Actual owners and three environments; region/residency/reachability/plan/cost; permanent issuer/domain/callback/namespace/settings; restricted actual entry/readback; full Action bytes/hash/runtime/version/whole binding; Resend account/key/DNS/templates/delivery/outage; separated principals, S1 rotation/revoke/recovery; normalizer/key/mutation epochs; secret manager/remote state/locks/history; DA1-DA6, real provider 6a, post-BFF 6b and production W8. |
| G. Selected sources | Existing accepted source/report paths unchanged | OpenCritic then IsThereAnyDeal then Gamalytic: each method/legal/commercial/identity/attribution/cache/retention/export-delete/cost/quota/offline/approved-live gate. Minimum one complete new dimension, Preferred all three. No silent fallback or treating price/estimates as official sales. |
| H. Hosting/managed PG/ops | Task DB evidence, no hosting or production recovery | Vendor/budget/region/TLS/roles/pools/migration owner; secrets/access/Host-CORS/egress; redacted monitoring/abuse/quota; encrypted backup/PITR/portable export/isolated restore; canonical parity/RPO/RTO/retention/drills/incidents/exit. Disposable task DB is not production restore. |
| I. Product/support/release | Automatic reports remain formative | Seven families/evidence/limitations and required Steam manual actions; English UI/report, en/zh-Hans metadata and bilingual reviews; language is not geography. Separate loopback/hosted extension/store gates; preserve original Vite and Gate1 limitations. |

Route: G17AK report-only -> G18A session HTTP -> G18B OIDC+session HTTP -> separately
approved React accounts and protected report ownership composition -> report
migration/lifecycle/data closure. Actual Auth0, sources and hosting/recovery run
as separately approved parallel owners and converge at real 6a/6b/W8, formative
acceptance, Gates2-6 and independent activation.

Gate1 remains **Mixed/Narrow**. Gate2 requires at least three non-developers and
four games; AI/developer participation does not count. Gate3 requires final
security/legal/browser/data/migration/restore/source/ops acceptance. Gate4 is
independent visibility approval. Gate5 binds exact main/tree/scope/version/
support/evidence/rollback. Gate6 needs its own executable Release-qualified
contract. No rotation/recovery gate is silently removed.

All inherited estimates are **historical pre-contraction / not recalculated /
not countdown**: Gross 34-61/41-72; Critical 14-24/16-27; Parallel 20-37/25-45;
Authentication 9-14/11-17; AuthDB-4 4-7 included in Data 11-18; Data plus PG/recovery
13-22 inclusive. Do not subtract one mechanically, double count inclusive work,
or create another estimate freeze.

G17AH retains the sole 34-row/DA1-DA6 authority; generic proof scheduled slices
remain zero. Full L3/strict-P0 remain incomplete without universally blocking
offline development. G17AG's final full regression remains **OMITTED BY USER -
NOT PASSED**. Historical failures/quarantine/custody are not rewritten, reread,
restarted or given a new retention clock.

## 8. Delivery contract and stop

Local feature: codex/phase-6g-g18b-oidc-http. Material title:
`feat: compose OIDC authentication HTTP and session flows`, sole parent exact B.
This document records the pre-material implementation/acceptance snapshot.
Actual pushed M and first readback are subsequently recorded only by the two-file
S in PROJECT_HANDOFF.md and docs/history/milestone_history.md.

Required delivery is direct fast-forward with fresh native/direct/GitHub moved-main
guards, clean primary at B, material commit, ff-only main merge and the exact
`git push --no-follow-tags origin refs/heads/main:refs/heads/main`. After full M
identity/path/blob/mode/0-0 readback, S is titled
`docs: record Phase 6G-G18B push status`, parent actual M, then the same main-only
second push and full S readback. Feature remains local at M; no PR, feature push,
third recursive status commit, tag, Release, assets or visibility action occurs.

Protected infrastructure tree: da480614d66255311f5b31f908c68d699f9db336.
Protected v0.9 tag v0.9-provider-neutral-game-research has annotated object
3146118e5184a0ed50e0f26ab17e54443a47faa1, peeled target
6f0f503a7367d5b3b5ccaf8d12fa8e583872c005 and Release370723421.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

Stop after delivery for independent G18B closure/readiness review. No React,
report composition, AuthDB-4, migration, real Auth0, source, hosting or production
activation slice starts automatically.
