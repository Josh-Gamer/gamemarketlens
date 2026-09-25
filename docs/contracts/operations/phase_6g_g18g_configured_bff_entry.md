# Phase 6G-G18G - Configured Protected BFF Application Entry and Owned Resource Composition

## Authority and bounded scope

Successor relationship: [G18H same-origin Web delivery](phase_6g_g18h_protected_web_delivery.md)
uses this API-only entry and its resource owner unchanged, adding build-bound
public static delivery in a separate factory. It owns separate acceptance and
delivery evidence. The G18G execution records below remain historical.

2026-09-12. B is pushed main `52b94a34390ab57329046cd80edb204f0258bec9`,
title `docs: record Phase 6G-G18F.2 push status`, tree
`152e1e297da4e92fc80d4f9d96fc81033b13e87a`, sole parent
`cbfb8849e50437b94eec7111e0b6098162fcd26e`. Native fresh fetch, task FETCH_HEAD,
shared main/origin/main, direct remote and GitHub agreed before edits. The
assigned task worktree and primary checkout were clean and 0/0. The local
feature was created at B. Exact Setup marker schema/root/support hashes,
worktree-owned Python 3.13, editable import/distribution identity and dependency
health were verified; no Setup, dependency, lock or Environment change occurred.

The supplied G18F.2 closure is accepted as **Pass - bounded source/contract and
remote-delivery review, accepting repository-recorded execution evidence**.
It did not rerun prior tests/browser/PG, recheck local cleanup, inspect private
material or complete whole-product/security/production acceptance. No G18F.3
is needed. Its historical execution and omissions retain their original scope.

This slice supplies an explicit configuration-to-existing-BFF startup chain.
It changes no business route, wire DTO, report family, source method, schema,
migration, grant, React/extension behavior or default local surface.
[Handoff](../../../PROJECT_HANDOFF.md) and [history](../../history/milestone_history.md)
own actual material/status identities and completed delivery readback.

### Exact material manifest

The pre-edit manifest had 16 paths. The separate database-admission owner was
identified before implementation to keep role/catalog checks out of resource
lifetime code. Documentation review then found two current blanket statements
that login/PG composition was future; the manifest was explicitly expanded to
18 paths before those two narrow corrections. This is necessary current-state
alignment, not a new implementation responsibility.

| Path | Action | Responsibility / verification |
| --- | --- | --- |
| `backend/src/game_market_intel/api/bff_application_config.py` | Add | Finite loader, typed bindings and five keyrings; config unit matrix |
| `backend/src/game_market_intel/api/bff_application_database.py` | Add | Read-only login/catalog admission; negative unit matrix and actual PG |
| `backend/src/game_market_intel/api/bff_application_resources.py` | Add | Existing builders and resource ownership; lifetime/failure tests and actual PG |
| `backend/src/game_market_intel/api/protected_app.py` | Add | Thin formal factory; route/import/Uvicorn/lifespan tests |
| `backend/tests/unit/test_bff_application_config.py` | Add | Synthetic complete/missing/invalid/retiring/epoch/canary inputs |
| `backend/tests/unit/test_bff_application_database.py` | Add | Read-only catalog, roles, signatures, collation, excess/missing grants/objects |
| `backend/tests/unit/test_bff_application_resources.py` | Add | Acquisition failure, exact close ownership/order, two apps, SDK ambient gate |
| `backend/tests/integration/test_protected_app.py` | Add | Original inventories, no-IO disabled/import, cancellation drain, installed launcher |
| `docs/phase_6g_g18g_configured_bff_entry.md` | Add | This bounded authority and evidence record |
| `backend/conftest.py` | Modify | Collection-early removal of the new namespace alongside existing provider keys |
| `backend/tools/verification/postgresql_foundation.py` | Modify | Actual configured entry through the existing seven-family canonical matrix |
| `backend/tests/unit/test_postgresql_foundation_verifier.py` | Modify | Separate configured-stage safe summary fields |
| `AGENTS.md` | Modify | Current bounded-entry pointer; stable rules retained |
| `backend/README.md` | Modify | Explicit launcher/configuration/lifetime contract |
| `README.md` | Modify | Default local, explicit protected and actual hosted target distinctions |
| `docs/architecture.md` | Modify | Actual composition ownership and remaining deployment boundary |
| `docs/project-positioning.md` | Modify | One current target paragraph corrected |
| `docs/demo_walkthrough.md` | Modify | One current local/protected paragraph corrected |

M contains these 18 paths only (9 added / 9 modified). S contains only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`. No infrastructure,
migration, CI, Environment, dependency, frontend, extension or historical proof
file is modified. The seven mandatory review documents were inspected; the
canonical offline schema-3c.3 sample remains correct and unchanged. Historical
checkpoint statements retain their temporal boundaries.

## Configuration contract

Source owner: [bounded loader](../../../backend/src/game_market_intel/api/bff_application_config.py).
`create_protected_app(inputs=None)` reads only the finite names below from its
process environment. Passing any explicit mapping, including an empty mapping,
uses that mapping alone. It never enumerates a mapping to discover additional
configuration, reads a dotenv file or imports the old module-level app.
Missing mode or literal `disabled` reads no further configuration and acquires
no resources. Literal `auth0` requires all remaining 21 fields. Unknown, blank,
wrong-type or malformed values fail closed; no partial enabled fallback exists.

Limits below apply to both Unicode character count and strict UTF-8 byte count.
Enabled values must be exact strings, nonblank, without C0/C1 controls. Secret
values are validated without silently stripping or logging them. Unlisted names
are not aliases or extension hooks.

| Exact name | Limit | Value / downstream owner |
| --- | ---: | --- |
| `GMI_BFF_MODE` | 8 | Missing/disabled or auth0 only |
| `GMI_BFF_EXPECTED_ORIGIN` | 2048 | Existing exact HTTPS BFF origin |
| `GMI_BFF_ISSUER` | 2048 | Existing OIDC issuer configuration |
| `GMI_BFF_CLIENT_ID` | 255 | Login client binding shared by OIDC and Auth0 profile |
| `GMI_BFF_CALLBACK_URI` | 2070 | Existing same-origin callback binding |
| `GMI_BFF_CONNECTION_ID` | 128 | Restricted Auth0 database connection ID |
| `GMI_BFF_CONNECTION_NAME` | 36 | Restricted Auth0 connection name |
| `GMI_BFF_C1_CLAIM` | 2048 | Existing namespaced c1 claim contract |
| `GMI_BFF_OIDC_ORIGINS` | 8192 | JSON array, 1-4 distinct HTTPS endpoint origins, includes issuer origin |
| `GMI_BFF_LOGIN_CLIENT_SECRET` | 4096 | Secret; existing OidcTokenClientCredential |
| `GMI_BFF_SESSION_KEYS` | 8192 | Secret JSON; SessionHmacKeyring |
| `GMI_BFF_CSRF_KEYS` | 8192 | Secret JSON; CsrfHmacKeyring |
| `GMI_BFF_TRANSACTION_KEYS` | 8192 | Secret JSON; OidcTransactionHmacKeyring |
| `GMI_BFF_PKCE_KEYS` | 8192 | Secret JSON; OidcPkceSealingKeyring |
| `GMI_BFF_AUTH_MUTATION_KEYS` | 8192 | Secret JSON; AuthMutationHmacKeyring |
| `GMI_BFF_AUTHENTICATED_DATABASE_URL` | 4096 | Secret; authenticated login/Engine/pool/Session family |
| `GMI_BFF_PREAUTH_DATABASE_URL` | 4096 | Secret; pre-auth login/Engine/pool/Session family |
| `GMI_BFF_AUTH_DATABASE_URL` | 4096 | Secret; auth login/Engine/pool/Session family |
| `GMI_BFF_IGDB_CLIENT_ID` | 255 | Explicit existing IGDB identity/source credential |
| `GMI_BFF_IGDB_CLIENT_SECRET` | 4096 | Secret; same explicit IGDB credential |
| `GMI_BFF_OPENAI_API_KEY` | 4096 | Secret; existing narrow report model client |
| `GMI_BFF_REPORT_MODEL` | 255 | Explicit existing automatic-report model selector |

The actual typed `BffAuthenticationHttpConfig`, initiation configuration,
restricted Auth0 profile and endpoint policy enforce their existing binding
rules. Scope remains exactly openid/email. HTTP/profile cross-field failures
report the allowlisted origin group; database cross-field failures report the
authenticated-URL group. Errors expose neither the rejected value nor nested
validator details: `BFF configuration invalid: <allowlisted field>.`

Database URLs use `postgresql+psycopg`, a nonempty host/password, bounded
identifier login/database names, one identical host/effective port/database and
three different login names. Multi-host/socket/extra-option forms and obvious
admin/owner/operator identities are rejected. Only explicit `sslmode`
(disable/require/verify-ca/verify-full) and exact `connect_timeout=5` are allowed;
repeated query values are rejected. The actual connected role must additionally
pass startup admission. Synthetic task PG uses disable; this does not choose a
production TLS policy. The old `GMI_DATABASE_URL` supplies none of these roles.

### Five distinct externally retained keyrings

All long-term key bytes must be externally supplied. Production composition
creates request/session entropy through the existing builders, never startup
replacement signing/sealing keys. JSON rejects duplicate/extra/missing fields,
non-string scalar values, NaN/Infinity, invalid UTF-8, nesting beyond four and
more than 128 decoded containers/value items. Arrays contain at most two retired
keys/bundles/epochs. Every key is exactly 32 decoded bytes, represented by exactly
43 canonical unpadded base64url characters. Timestamps are real UTC dates in
`YYYY-MM-DDTHH:MM:SSZ` or canonical six-digit nonzero-microsecond form; offsets,
naive dates and noncanonical encodings are rejected.

These shapes describe field names, not usable credentials:

| Field | Exact JSON topology | Retained typed semantics |
| --- | --- | --- |
| SESSION_KEYS | active {key_id,key}; retiring [{key_id,key,retired_at}] | Session active/retiring verification, original 31-day retirement window |
| CSRF_KEYS | active {key_id,key}; retiring [{key_id,key,retired_at}] | Independent CSRF signing/verification, original 31-day retirement window |
| TRANSACTION_KEYS | active {bundle_key_id,handle_key,state_key,nonce_key}; retiring [same fields plus retired_at] | Separate handle/state/nonce keys, 8-character bundle IDs, original 10-minute retirement window |
| PKCE_KEYS | active {key_id,key}; retiring [{key_id,key,retired_at}] | Independent sealing/decryption, original 10-minute retirement window |
| AUTH_MUTATION_KEYS | current {key_id,key,effective_from}; historical [same fields plus effective_until] | Ordered, nonempty, contiguous historical epochs ending at current start; original epoch selection |

Each existing typed constructor remains authoritative for ID/key uniqueness and
time semantics; transaction bundles preserve distinct handle/state/nonce keys.
Mutation epochs are not coerced into the retiring-key model. Restart acceptance
reuses the same external material and PG records, without exporting keys into
a phase document or generating a production default.

### Research settings and SDK boundary

Composition validates an explicit `AppSettings` instance without invoking
BaseSettings ambient/environment sources. Both provider selections are OpenAI;
the report model and credentials are explicit, ordinary-analysis model is None,
and filesystem roots/database fallback are None. Existing research builders own
report behavior. Actual sources remain the existing IGDB, Wikidata, Steam Store
and Steam User Reviews clients, not fixture business services in production.

Installed SDK source was inspected. The model client supplies explicit key,
empty admin/organization/project/webhook options, fixed official base URL,
existing timeout 30 seconds/retries 0 and `DefaultHttpxClient(trust_env=False)`.
It rejects the presence of `OPENAI_CUSTOM_HEADERS` or `OPENAI_LOG` without
reading their values, because those ambient SDK surfaces cannot silently become
application configuration. Constructor failure closes the acquired HTTP client.
This is no live-model or provider-admission evidence.

## Construction, admission and resource ownership

[Formal entry](../../../backend/src/game_market_intel/api/protected_app.py) only loads
configuration and connects [owned resources](../../../backend/src/game_market_intel/api/bff_application_resources.py)
to the existing `create_report_bff_app` runtime factories. Module import creates
no engine/client, reads no dotenv and generates no key. Acquisition happens in
the existing `BffHttpResources` lifespan.

1. Create and register disposal of the authenticated Engine, read-only admit it;
   repeat for distinct pre-auth and auth Engines. No shared Engine is accepted.
2. Wrap the three Session factories with the existing authenticated/pre-auth/auth
   types and exact corresponding PostgreSQL UoWs. Only authenticated UoW receives
   the explicit owner context.
3. Build `build_report_history_bff_runtime`, which reuses the existing
   authentication/session runtime and OIDC adapter. Supply typed keyrings,
   clocks, UUID/request entropy, endpoint policy and login credential explicitly.
4. Acquire existing IGDB, Wikidata identity/profile, Steam and review transports
   and the model client. Build `GameIdentityMatchService` and existing source
   services, then `build_direct_research_runtime`.
5. Build `build_report_continuation_runtime` over that exact direct runtime.

[Database admission](../../../backend/src/game_market_intel/api/bff_application_database.py)
uses ten statements per Engine: read-only transaction, local five-second
statement timeout, then bounded catalog/privilege reads. It checks actual
database/session-user/current-user, safe login/capability flags, the one exact
INHERIT/no-SET/no-ADMIN membership and no capability chain; schema ownership and
usage without create; eight expected forced-RLS tables; no direct pre-auth/auth
table privileges or login-specific excess table/column privileges; 107 exact
column names/types/nullability/collations; and 14 functions with exact input/
result signatures, security-definer ownership and category-specific execution.
The report-owner lock is owned by the existing auth function owner. C collation
remains part of the report-ID comparison. Missing, extra or incompatible
admission objects fail closed with `BFF database admission failed.`

These are startup compatibility/capability-separation checks, not full function
body, policy definition, deployment ACL, migration-head or recovery acceptance.
Runtime executes no DDL, Alembic, role provisioning, invitation, bootstrap seed
or operator fallback. Existing canonical PG verification remains mandatory.

Acquired close hooks are registered immediately and run in reverse order.
Existing per-call source HTTP clients retain their own context-manager lifetime;
injected retained clients provide close/aclose. OIDC transport ownership also
covers failure before its adapter is built. Runtime closure is idempotent.
Partial acquisition closes only acquired resources. Every close is attempted
after a close failure, which remains a failure; cleanup does not replace an
earlier primary failure with success. Logs use fixed resource categories.

The existing HTTP admission gates quiesce and drain actual in-flight work before
resources close. `await_owned` and `await_worker` preserve worker settlement
under cancellation; engines are not disposed while a UoW/request still owns
them. Application owners, direct admissions and continuation registries are
per instance. Closing one app leaves another usable. Process-memory intents
are intentionally absent after restart and execute fails closed; retained keys
do not turn them into durable intents.

## Entry and preserved delivery surfaces

See the [backend launcher recipe](../../../backend/README.md#configured-protected-bff-entry).
The installed Uvicorn 0.52.4 target is
`game_market_intel.api.protected_app:create_protected_app`, with factory,
lifespan on, workers 1, no reload, no access log, no proxy-header trust and info
logging. The controlled supervisor must not introduce implicit UVICORN
environment-file/reload/logging overrides. No dotenv argument, debug/docs,
anonymous app mount or health route is added. The controlled-child test parses
the installed CLI flags, runs actual disabled Uvicorn startup/request/shutdown,
and proves incomplete enabled configuration fails during factory loading.

| Surface | Preserved result |
| --- | --- |
| Default local api.app | 16 operations / 16 health capabilities, filesystem |
| Explicit local legacy | 30 operations / 30 capabilities |
| Existing session/auth factories | Disabled 0; enabled 6 / 9 respectively |
| Existing report BFF factory stages | Disabled 0; enabled 13 / 19 / 25 |
| New configured protected factory | Disabled 0 without resource IO; complete enabled exactly the existing 25 |

These inventories are separate contracts, not an additive product operation
count. Plain loopback HTTP startup is a process smoke/internal binding only.
Enabled browser use still requires actual HTTPS, same-origin protected React
hosting and callback routing with the original Secure-cookie/Origin checks.
No certificate trust, TLS/proxy hosting or production admission is selected.
One worker is this slice's verified process scope; readiness/liveness,
distributed quota/admission, rolling/restart routing and upstream callback logs
remain open application/deployment responsibilities.

## Verification and failure record

All Python tools used the exact assigned worktree interpreter from the backend
cwd. Heavy suites ran serially after task-process preflight, with fresh
worktree-external task basetemps/caches. Controlled children copied only needed
OS variables, proving provider-key absence without reading old values. Hostile
acceptance injected the seven existing synthetic provider settings plus all 22
new BFF names; collection-early isolation removed them before tests. Existing
network/model guards and all substantive assertions remain.

| Required gate | Final observed result |
| --- | --- |
| Whole-backend Ruff check and format --check | Passed; 402 files formatted |
| Full mypy src tests | Passed; 376 source files |
| Config/database/resources/formal-entry plus verifier-summary focused tests | Passed, including installed Uvicorn controlled children |
| Existing BFF/auth/report-history preservation selection | 2440 passed / 4075 deselected, 167.51 seconds; the full suites below cover the remainder |
| Final clean full backend pytest | 6528 passed, 1 existing warning, 342.41 seconds; exit 0 |
| Final synthetic-hostile full backend pytest | 6528 passed, 1 existing warning, 312.08 seconds; exit 0 |
| Canonical offline CLI verifier | Passed: 7 paths, 8 output files, 0 provider calls, outbound guard active; exit 0, 13.8 seconds |
| No-argument canonical PostgreSQL verifier | Exit 0, mandatory skips 0, all foundation/security/upgrade-downgrade-reupgrade/role/database cleanup gates passed; 80.13 seconds |

The exact backend commands were worktree-Python `-m ruff check .`,
`-m ruff format --check .`, `-m mypy src tests --cache-dir <fresh-task-cache>`,
`-m pytest` with fresh basetemps for clean and hostile environments,
`-m tools.verification.offline_cli_smoke --output-root <fresh-task-output>`
and `-m tools.verification.postgresql_foundation`. The affected selection was
`-m pytest tests/unit tests/integration -k "bff or auth or report_history or protected_app"`.
Focused configuration/resource/entry tests and the verifier-summary unit file
were also run explicitly. No worker/retry/global timeout, production timeout,
assertion, schema or security gate was weakened.

### Actual configured PostgreSQL acceptance

An already-installed PostgreSQL 18.6 image supplied an exclusive task container,
random loopback host port, task database and credentials held only in memory.
Existing canonical preparation owned migration/role fixtures; the application
did not execute those operations. The exact task container was removed after
every attempt. No image installation, shared database or real provider was used.

Final inventory: server 180006; root `g16b0001`, head `g17aj0013`; 13 revisions,
8 tables, 107 columns, 36 indexes, 32 policies and 14 functions. Original four
foundation Engine families, five environment-login contracts and all ACL/RLS/
lifecycle/transaction/cleanup requirements passed.

| Canonical stage | Cases / result | Synthetic source / model calls |
| --- | --- | --- |
| History negative matrix | 225 passed | Not a source/model stage |
| Publication negative matrix | 112 passed | Not a source/model stage |
| Historical BFF session / auth / history | 15 / 20 / 29 passed | Separately retained historical stages |
| Historical direct research | 25 passed | 24 / 22 |
| Historical continuation | 27 passed | 58 / 58 |
| New configured application | 30 passed | 154 / 58 |

The configured stage calls the real formal factory and actual resource owner.
Only OIDC, source transport responses and model responses are synthetic.
The instrumentation observes actual owner/Engine/UoW construction and disposal;
fault-injection UoW wrappers delegate to the real Session, repositories and SQL.
They do not replace BFF authentication, identity/source services, report
builders, canonical publication, owner RLS or history with fake business logic.

The same existing seven-family matrix traverses actual signup/callback/session
for two owners and multiple sessions, aggregate identity search, direct report
generation/publication, owner history/detail/exact artifacts, same-scope
regeneration and applicable browser continuation, and delete/shutdown.
It retains latest-five, v1 reads/v2 regeneration, all five capture outcomes,
exact bytes/SHA256, cross-owner and cross-session denial, parent races and closed
failure. In-process HTTPS ASGI is not real browser/TLS/actual-provider 6b.

A second actual configured lifespan reuses external key inputs and the same PG
data after the first owner closes. Its existing session remains accepted;
an intent from the previous registry is absent and execution returns 409
without a new model call. Each app closes its own model once and its own three
Engines once, only after active work settles; registries/owner references clear.
The configured source count includes actual source-service transport calls and
must not be added mechanically to older counts or converted into completion.

### Preserved development failures and repairs

- Initial resources test: 17 passed / 1 failed because the test client used
  HTTP while the explicit protected configuration required HTTPS. The test
  origin was corrected; production origin/Cookie checks were retained.
- Initial focused composition run: 138 passed / 1 failed because the historical
  session factory test received an authentication config instead of its existing
  session config type. The fixture was corrected; the next focused run passed 139.
- Expanded keyring run: 212 passed / 1 failed because test-only retiring-key
  selectors passed the observation time positionally. Existing keyword-only
  `observed_at` calls were restored; the final expanded focused run passed.
- Early mypy found a redundant cast, an invalid test Pool inspection, untyped
  dialect construction and brittle lifespan-wrapper introspection. The cast
  was removed, tests now measure actual owned disposal, admission uses the
  actual Engine dialect, and canonical instrumentation observes construction
  directly. One later check's completion output was unavailable and was excluded;
  a fresh-cache full check provided the recorded pass.
- The first offline CLI invocation exited 1 after 1.75 seconds because its
  output-directory basename lacked the canonical verifier's required GUID.
  The directory remained absent, and validation preceded any CLI child or output.
  A fresh GUID-scoped task output root corrected the launcher precondition;
  neither the verifier nor its guards changed.
- Ruff identified local formatting and one 89-character embedded child-script
  import. Exact edits corrected them; final whole-backend check/format passed.
- First canonical PG attempt failed after 79.41 seconds in the BFF verification
  stage. Bounded diagnostics (93.03 seconds) identified a test observer's
  incorrect FastAPI merged-lifespan closure assumption; it was replaced by an
  observer that still constructs the actual production resource owner.
- Subsequent PG diagnosis (81.13 seconds), followed by a schema-only diagnostic
  (80.68 seconds), found that SQLAlchemy renders report-ID types with C collation
  while PostgreSQL format_type returns just text. Admission now compares type
  and actual collation separately, preserving rather than dropping that check.
- A further diagnostic (81.83 seconds) showed the existing owner-lock function
  belongs to `gmi_auth_function_owner`, not the schema owner. The expected owner
  was aligned with the actual unchanged migration/canonical contract.
- The 86.63-second diagnostic reached restart but exposed a fixture's global
  OIDC close latch. Close accounting now belongs to each synthetic transport
  instance, still rejecting double close and close with active work.
- All these failed/diagnostic PG attempts were excluded as acceptance, retained
  their observed failure, and removed their exact task container. The final
  no-argument canonical 80.13-second exit-0 run above used the corrected bytes.

The existing Starlette/AnyIO BlockingPortal deprecation warning remained visible.
It did not fail the gates and was not hidden or repaired outside this slice.
Assertions were not retried and no timeout was increased.
A read-only documentation-check script initially omitted digits from its field-name
pattern and therefore missed C1. Including digits proved exact parity for all 22
names and limits; the application and configuration table required no correction.

Initial restricted native HTTPS Git execution failed on its remote connection;
allowlisted Process/User/Machine generic proxy and Git-specific transport/
SSH variables were unset, and Git proxy queries at each configuration origin
returned no matching entries. DNS was a separate synthetic-address observation,
not proof of the failing transport cause; no effective proxy endpoint appeared
in the Git error. The same approved native Git read succeeded through the
platform's authorized escalated execution path, without a proxy override.
Restricted primary-checkout ownership inspection likewise used authorized
native execution without a safe.directory change. A restricted process-inventory
read was denied access and the supported widened read supplied task-only
preflight. These excluded environment incidents were not repository defects or
passed gates. No Windows, Git, repository, proxy, DNS, Clash or Environment
setting persisted, and no provider/live-source authority followed from them.

### Omissions and cleanup boundary

Frontend full Vitest/build, WebExtension production build, extension Send,
real Chrome 200%, native downloads/Save As and browser TLS trust are
**NOT RERUN**, as explicitly scoped by the user. They are not new passes or
permanent waivers. Actual Auth0/Resend/6a/6b/W8, live sources/model, production
backup/PITR/restore, human Gate 2 and Release were not executed or passed.

Task containers were removed and controlled Uvicorn children shut down their
owned loopback sockets. No browser, certificate or real secret was acquired.
Only exactly attributed task temporaries may be cleaned; prior proof material,
downloads, private evidence, user data and other worktrees are untouched.
Remaining product obligations below are not test blockers waived by this slice.

## Final source bindings

These raw UTF-8/LF source bytes bind the final tests and implementation. The
production entry/configuration/database/resource files and canonical verifier
were unchanged after the final actual-PG pass; subsequent test-only corrections
were covered by the final focused and complete suites. Material Git readback
also checks all documentation blobs/modes. Existing reused builders, source
algorithms, security owners and infrastructure remain at B.

| Repository path | Git blob | SHA256 |
| --- | --- | --- |
| `backend/src/game_market_intel/api/bff_application_config.py` | `5fb206bb18dbd001a45b2fd3f4f64eac8ece6fe2` | `ea239800ff62a529b4cdb4276e34997e1e779d0fc48d7bbfb49d3bb5ee7820e0` |
| `backend/src/game_market_intel/api/bff_application_database.py` | `a378e6d4a277c50d3df28e601a47b67fa20ce675` | `359a7e0c87968ae9cf496410b388c314643b49741e3ee72fa4a0ddc100da9adf` |
| `backend/src/game_market_intel/api/bff_application_resources.py` | `eafe423aa0c77c551083e724c83819915b35824c` | `3c513ea4e8bc9fd2f92c5dd1a977cd3d4d77f0c045aecfba4f10f11d7aa389c8` |
| `backend/src/game_market_intel/api/protected_app.py` | `e7633cb55ca2476f3e08077d0661f01a9e50addd` | `22cd08c0b279ccee63ec920e02241032288323969f42ca36b6b67af233a643c7` |
| `backend/tests/unit/test_bff_application_config.py` | `9f97c1d2aba3bc368f85086d56feb8b4b49e9ce1` | `6d235d99acfcbf6fbd98ef52b0440e099cd9a92d8fd5672edaeb9b6b6715c8f7` |
| `backend/tests/unit/test_bff_application_database.py` | `5d16439827dbaa481f288005481d37a1ffbfcd64` | `caf0ffa689d71892084df25521ee634a90dec3c4e199f74240ecce60821ebdcc` |
| `backend/tests/unit/test_bff_application_resources.py` | `aa4d10a7714869ab6ca067778f008f99bc84ca75` | `e413e2a45665ce9ae2b960e89d473bc46f6a23e35777f5d0136701036b7d4489` |
| `backend/tests/integration/test_protected_app.py` | `cb3e318cb3b220da7a38b02039297c7afb7e7fa5` | `142fc32154ff7861d5a57143e96268c9db589e5e1ec764155ebd59ca76ea0ef5` |
| `backend/conftest.py` | `ba4ec10ffd3bdb046b11769c3ff32a23a3c2640c` | `280579ea023460a7ba5cc321ca0721566995a9cd7b3b64c457dc3b53a15213a4` |
| `backend/tools/verification/postgresql_foundation.py` | `77e1c6158340223e9216a19f9a8c11816fde8550` | `80d75c958445738b180e45b180f6b3efa4f388ad77d038336aacb78c83f50508` |
| `backend/tests/unit/test_postgresql_foundation_verifier.py` | `3bf723d7cb466ef6d83786fa55b2e5f825499cd5` | `e0b3f3f5faf1a23c0a83fa9cdcab76efd0e0c3e9a173344db083fcc1e96f5ec3` |

## Retained product, deployment and Release boundaries

G17AK remains the default report-only authority. G17AH remains the sole current
34-row/DA authority; G15/G16A and the applicable G16H/G18A-F contracts remain.
Only E's implemented loader/factory/lifetime portion advances in this slice.

| Area | Responsibility retained after G18G |
| --- | --- |
| A - Reports | Seven families, explicit game/Steam selection, evidence/limitations, current versus saved, five capture outcomes, latest-five, exact artifacts and lineage remain; actual target/hosted support, complete E2E and information value still require acceptance. |
| B - Legacy and custody | Advanced/Manual/Custom/StructuredReview/Project stay excluded from hosted. ProjectPG and dedicated cloud migration are unscheduled; old code/tests/formats and actual held-data custody/export/delete remain. Restoration needs validated demand and new approval, with no v1.1 promise. |
| C - AuthDB-4/operator/lifecycle | Distinct least-privilege M2M, authentic/deduplicated/replay-safe/out-of-order event convergence and cross-domain unknown/partial handling; operator enrollment/MFA/fresh step-up/recovery and registration breaker; request/30-day grace/restricted cancellation/revoke/finalize/tombstone/reregistration; minimized audit retention/purge and usage/quota/cost/abuse. Ordinary login is not fresh step-up; no nonexistent hosted-Project adapter is added. |
| D - Migration/export-delete | Explicit bootstrap owner; inventory -> plan -> stage -> verify -> activate -> cutover; backup-before-import/copy-first; stable IDs/canonical bytes/hash/lineage/v1; idempotency/quarantine/staged invisibility; read-only old roots without indefinite dual fallback; rollback rehearsal/source retention; complete account export/status/expiry and backup-retention deletion disclosure. Two artifacts are not account export; no secure erase or dependency on ProjectPG. |
| E - Application configuration | Implemented finite loader, formal factory, three-family admission/composition and owned lifespan are boundedly accepted. Actual settings/secret delivery/custody, TLS/proxy/same-origin React hosting, readiness/liveness/effective quota-abuse, upstream callback logs, production routing/restart/rolling release and actual 6b remain. Startup is not an entire DA gate. |
| F - W3-W8/Auth0/Resend/custody | Actual owners/environments/region/residency/reachability/plan/cost/permanent domains/issuer/origin/callback/namespace/IDs/security settings; restricted W4/W5; Action full bytes/profile/hash/runtime/version/ordered binding/rollback; selected Resend whole-object external ownership with actual domain/key/DNS/English OTP/reset/mail failure/recovery still unaccepted; distinct login/provisioning/lifecycle principals; S1 quiesce/drain/rotation/canary/revoke/recovery and secrets/state/locks/history/backups/plans custody; actual provider-only 6a, W8, 6b and DA1-6. S3/SSE-KMS/use_lockfile remain candidates. |
| G - Sources | OpenCritic -> IsThereAnyDeal -> Gamalytic, each with independent method/legal/commercial/identity/platform/edition/country/attribution/cache/retention/export-delete/cost/quota/exit/bounded-model/partial/offline/live/version evidence. Minimum requires one complete accepted new dimension; Preferred three. No default full-text crawling or silent substitution; price is not sales and estimates are not official data. |
| H - Hosting/recovery | Actual vendor/runtime/region/budget, managed PG/TLS/roles/pools, secrets/observability/alerts/audit/quota/abuse, encrypted backup/PITR/portable export/isolated restore/canonical parity, RPO/RTO/retention/runbooks/drills/incidents/owners/provider exit. Task PG cannot prove production restore; queue/object storage require actual need and separate selection. |
| I - Product/support/Release | Real formative/report usefulness, evidence/limitations and account/recovery/export-delete/grace understanding, actual support/accessibility/200%/downloads, separate loopback-unpacked/hosted-extension/browser-store acceptance, human Gate 2 and final-candidate Gates 3-6. |

The G17AH IDs remain A1-A2, B1-B2, C1-C6, D1-D5, E1-E3, F1-F7, G1-G5,
H1-H4, preserving actual reachability, Minimum controls, evidence limits,
owners/gates/reopen conditions. Generic proof scheduled slices = 0.
Full L3/Proof-P1/P2/strict-P0 internal observations remain incomplete.
Forbidden/deferred is not Passed; reachable Minimum duties cannot be deferred
as a group. G17AG final full regression remains **OMITTED BY USER - NOT PASSED**.
Its prior failed/quarantine/non-reusable, API null/engine{}, serial corrections,
platform restrictions and private custody are unchanged; no old private
evidence was accessed or retention/secure-erasure status recalculated.

DA1 actual deployment allowlist/single writer; DA2 real secrets/state custody;
DA3 actual complete configuration/Action readback; DA4 effective failure/
recovery; DA5 actual auth/application/operator/lifecycle security; and DA6
production operations/backup/PITR/restore remain whole gates. This entry closes
none of those whole gates.

The accepted sequence remains G17AK -> G18A-E -> G18F -> G18F.1 -> G18F.2 ->
G18G configured backend entry -> independent closure/readiness -> actual
configuration/auth plus lifecycle/migration/export-delete, accepted sources,
hosting/recovery/support -> formative/Gates 2-6 -> separately approved
production activation. Parallel planning eligibility for W3/restricted W4-W5/
provider-only 6a, AuthDB-4, source method/runtime and hosting/recovery is not
authority to implement them now. Offline implementation need not wait for
Full L3/W8; actual 6b needs implemented BFF/React and an accepted actual target.
W8 remains production admission; ProjectPG is no report-migration/Release
prerequisite.

Gate 1 stays G14.2 Mixed/Narrow. Gate 2 requires at least three non-developers
and four games in total; AI/developer proxies do not qualify. Gate 3 covers
final-candidate security/legal/source/browser/data/migration/rollback/backup/
PITR/restore/operations. Gate 4 is independent repository visibility.
Gate 5 binds exact main/tree/scope/versions/support/evidence/rollback.
Gate 6 needs its own complete executable Release-qualified tag/Release contract.

Minimum accounts/security/operator/lifecycle/data/migration/export-delete/
grace/quota/abuse/restore and at least one new source dimension are not reduced.
Preferred three sources, separately approved provider logout and maturity
beyond Minimum remain; a Preferred hosted-extension label does not waive
seven-family hosted-support claims. Post-v1 or separately approved teams/orgs/
billing/federation/offline-sync/bilingual UI-report/general crawling/browser
store are excluded. Email auto-link/merge remains Forbidden.

Historical estimates remain Gross 34-61/41-72; Critical 14-24/16-27;
Parallel 20-37/25-45; Authentication 9-14/11-17; AuthDB-4 4-7 included in
Data 11-18; Data plus managed-PG/recovery 13-22 inclusive. These are historical
pre-contraction estimates, not recalculated or a remaining-work countdown.
No mechanical slice subtraction, AuthDB-4 double-count, completion percentage,
saved-days claim or estimate freeze is introduced.

## Delivery and stop boundary

Direct B -> M -> S only. M's sole parent is B and contains exactly the material
manifest, after all required gates. Main fast-forwards to M, then uses
`git push --no-follow-tags origin refs/heads/main:refs/heads/main`.
Fresh task FETCH_HEAD/shared main/origin/main/direct remote/GitHub SHA/title/
tree/sole-parent, material blobs/modes and task/primary bytes, clean/0/0
readback must precede S. S records actual M and first readback, changes only the
two status documents and does not predict its own identity or second push.
S's sole parent is M; the same main-only push and final readback follow.
The local feature stays at M. No third status recursion, PR, remote feature,
tag or Release is part of this path.

Moved main, unrelated dirty state, failed mandatory verification, non-fast-
forward/rejected push, inconsistent authority, login/MFA/permission/policy
blockers, scope expansion, unknown effects or private-data risk stop delivery.
After delivery, stop at independent G18G closure/readiness review. No G18H,
actual-provider setup, AuthDB-4, migration, new sources, hosting or production
activation starts automatically.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
