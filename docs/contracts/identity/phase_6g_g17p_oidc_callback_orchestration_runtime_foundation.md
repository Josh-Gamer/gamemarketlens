# Phase 6G-G17P — OIDC Callback Orchestration Runtime Foundation

## 1. Status, classification, and starting authority

Phase 6G-G17P is **implemented, accepted, uncomposed, and not user-facing**.
It implements provider-neutral OIDC Runtime 3 as a direct backend module. It is
provider-network capable only through an explicitly injected, already-created
Runtime-2 adapter. Mandatory acceptance used `httpx.MockTransport`, ephemeral
synthetic RSA, and zero live provider requests.

The starting pushed `main` authority was
`a0dd04054499b641eb807655fd8a1630efb475ac`, title
`docs: record Phase 6G-G17O push status`, tree
`8ddb6269c57d398965499b285dd824f0e073db50`, with sole parent
`05322716c697ed128866f59f91f87c94b2343fa6`. Native fetch, direct remote, and
GitHub read-back agreed before implementation. Fixed v0.9 remains unchanged:
annotated tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and latest published non-draft,
non-prerelease, zero-asset Release 370723421 titled
`v0.9 — Provider-Neutral Game Research`.

## 2. G17O closure

Independent G17O closure is **Pass**. Its exact Candidate A, T1, F1, consume,
PKCE, same-K2 nonce, private-handoff, and best-effort failure-recording contract
had no correction, hardening, or hidden blocking contradiction. G17O's
docs-only evidence remains historical. Every runtime and verification fact in
this document is new G17P execution evidence and is not a relabeling of G17O.

## 3. Exact material boundary

Material is exactly these 16 paths:

```text
AGENTS.md
README.md
backend/README.md
backend/src/game_market_intel/authentication/oidc_callback.py
backend/tests/integration/test_oidc_callback_orchestration_postgresql.py
backend/tests/unit/test_oidc_callback.py
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g16k_authentication_capability_oidc_attempt_and_minimal_security_audit_foundation.md
docs/phase_6g_g17j_oidc_core_first_runtime_contract_freeze.md
docs/phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md
docs/phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md
docs/phase_6g_g17n_oidc_token_validation_runtime_foundation.md
docs/phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md
docs/phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md
```

The four new files are the callback module, its unit owner, its independent
PostgreSQL integration owner, and this authority document. The Python contract
is exactly three new Python files and zero modifications to existing Python.
There is no rename, deletion, binary, mode, dependency, lock, Environment,
storage, migration, API, frontend, or WebExtension change.

## 4. Exact type surface

The direct module exposes exactly ten names:

```text
OidcProviderCallbackError
OidcAuthorizationCodeCallbackRequest
OidcProviderErrorCallbackRequest
OidcCallbackRequest
OidcCallbackOutcome
OidcTransactionCookieDisposition
OidcTransactionBoundIdentity
OidcCallbackHandoffMaterial
OidcCallbackResult
OidcCallbackOrchestrationService
```

The provider-error enum is ordered as access denied, interaction required,
login required, temporarily unavailable, server error, and other provider
rejection. Outcome is `handoff_ready` or `restart_required`; T1 is the sole
`clear_cookie` disposition. Frozen, slotted, redacted request, identity,
handoff, and result records retain their exact G17O field order. The service's
only public operation is async `complete_callback(request)`.

These names are intentionally absent from the authentication package root.
That package retains exactly 28 ordered exports and five full-equality owners;
G17P adds no sixth equality owner.

## 5. Constructor and provider seam

The keyword-only constructor dependency order is transaction HMAC keyring,
PKCE sealing keyring, auth UoW factory, provider adapter, wall clock, and UUID
factory. It requires the complete current concrete provider-protocol adapter in
private mode, checks that it is open and internally coherent, and captures only
issuer, client identity, and the adapter reference. It never accesses a client
secret and performs no discovery, HTTP, clock, UUID, key selection, database,
or other hidden construction work.

## 6. Pre-provider execution

Each callback revalidates its exact record, reads the wall clock once, decodes
the 55-character transaction Cookie once, and obtains one request-local K2
bundle. It strict-decodes state and derives one handle digest and one state
digest. One AuthDB-1 consume UoW then executes exactly once. No provider call or
`await` occurs inside that UoW.

## 7. Consume transaction

Exact consume `unavailable` is validated, committed, and closed because the
database may have terminalized and audited an expired or mismatched attempt.
A consumed projection is fully exact-type, issuer/client, intent, byte-length,
key-ID, destination, and time validated before commit. Only a successful commit
and close can release private material to the post-consume path.

Precommit failure rolls back best-effort. Commit-before, commit-after, and close
ambiguity all return the same restart result without a second consume, provider
call, audit attempt, retry, or resurrection.

## 8. Provider-error path

After successful consume, access denied, interaction required, login required,
and other provider rejection map to `provider_rejected`. Temporarily
unavailable and server error map to `provider_unavailable`. This branch performs
zero PKCE work, token exchange, nonce work, UserInfo, or retry, then uses the
independent terminal-failure transaction and returns restart with T1.

## 9. PKCE path

The code path rebuilds AAD from attempt UUID, provider issuer, client identity,
and sealing key ID. It makes one current-keyring unseal attempt against the
exact envelope and consume time, converts the 32-byte verifier to canonical
base64url, and creates one Runtime-2 exchange request. Missing, ineligible,
malformed, or authentication-failing sealing material maps to
`sealed_verifier_unavailable` with zero provider request.

## 10. Runtime 2 and F1

The service has exactly one `await` expression, whose target is the injected
adapter's `exchange_authorization_code`. It executes only after consume commit,
UoW close, and PKCE unseal. Available claims proceed to transaction binding;
provider unavailable, provider rejected, and token validation failure map to
their current database categories. Under F1, Runtime-2
`configuration_unavailable` maps to `provider_unavailable`. Contradictory or
unknown typed results fail closed. There is zero retry and zero UserInfo.

## 11. N2 nonce binding

Available claims are revalidated for exact class, issuer equality, bounded
subject, raw verified email, and canonical nonce. The nonce is decoded once,
digested once with the nonce key from the same request-local K2 bundle selected
during Cookie decoding, and compared once with `hmac.compare_digest`. Success
therefore crosses the N2 threshold from merely claim-valid to transaction-bound.

## 12. Success handoff

Success creates exactly `OidcTransactionBoundIdentity` and
`OidcCallbackHandoffMaterial`. They contain only issuer, subject, raw verified
email, attempt UUID, intent, bounded return destination, and correlation UUID.
The handoff is request-local and private. Runtime 3 does not normalize email,
look up an issuer-plus-subject binding, call AuthDB-2, mutate an account, issue
or revoke an application session, serialize a Cookie, or choose a redirect.

## 13. Terminal-failure transaction

Only a post-consume failure reads a second clock and UUID and opens one fresh
AuthDB-1 UoW. It records exact attempt, category, time, audit UUID, and
correlation UUID. Exact failed-new and failed-replay results commit; exact
unavailable and malformed results roll back. Precommit, commit-before,
commit-after, and close ambiguity are suppressed after their bounded
best-effort handling. They never change the selected restart response and never
cause a second failure record.

## 14. Concurrency, cancellation, and response loss

Real PostgreSQL row locks prove at most one durable consume winner and at most
one provider token exchange for identical code/code, code/provider-error, and
wrong-state/correct-state races. Losers receive no handoff. A duplicate after a
durable winner remains unavailable, and consume/cleanup racing terminates
without deadlock. Cancellation and response loss do not create automatic retry,
resurrection, a second consume, or a distributed transaction.

## 15. Privacy

The public result is deliberately a no-oracle surface: every non-success path is
the same redacted restart result and always directs T1. Raw Cookie, state,
nonce, PKCE verifier, authorization code, access/refresh/ID token, key material,
and client-secret value never enter result records, exceptions, logs,
telemetry, database plaintext, or acceptance output. Request, handoff, identity,
result, service, keyring, credential, and provider records have bounded redacted
representations. The module imports no FastAPI, Starlette, SQLAlchemy, Alembic,
HTTP client, socket, logging, or environment/configuration reader.

## 16. Unit acceptance

The new unit owner collected and passed **62 tests**. It owns exact direct-module
surface, enum/field order, redaction, lexical and method-entry revalidation,
constructor/protocol checks, consume validation and transaction ambiguity,
provider-error mapping, PKCE and retiring-key boundaries, all Runtime-2/F1
outcomes, same-K2 nonce binding, exact handoff, failure-UoW replay/ambiguity,
BaseException propagation, static imports/await count, privacy, package-root
absence, and equality-owner preservation.

The complete requested focused current-source suite collected and passed
**1,537 tests**, including those 62 new tests and all listed Runtime-1,
Runtime-2, AuthDB-1, package, and session owners.

## 17. Real PostgreSQL acceptance

The independent new integration owner passed against task-owned PostgreSQL
18.6 (`server_version_num` 180006), exact linear migration graph
`g16b0001` to `g16v0011`, and 11 revisions. It used real current AuthDB-1
functions/UoW, real transaction and PKCE keyrings, real initiation output and
sealed envelope, the current provider adapter, MockTransport, and ephemeral
synthetic RSA with zero live provider.

It passed sign-in/sign-up handoff, consume/failure audit parity, provider-error
zero-exchange behavior, unavailable/no-oracle cases, active/retiring/ineligible
K2 and sealing-key cases, unseal authentication failure, Runtime-2/F1 failures,
nonce mismatch, exact replay/divergent collisions, consume/terminal audit-event
collisions, and all required concurrency races. Application-session mutation
was zero, mandatory skips were zero, and Sessions, engines, rows, roles,
database, container, volume, listener, and task artifacts were cleaned.

## 18. Complete verification

The tracked Environment Setup completed in the isolated worktree. Python
3.13.11, the backend-local interpreter, editable worktree resolution, unchanged
project metadata, PyJWT 2.13.0, cryptography 50.0.1, and `pip check` passed.
Ruff format and lint passed 311 Python files; strict mypy passed 290 source/test
files.

Independent clean and exact-seven-variable-hostile full pytest each collected
and passed **4,243 tests**, with the same 19 existing Starlette/AnyIO and
Alembic deprecation warnings. Clean and hostile canonical Offline CLI each
passed seven paths, eight UTF-8/LF outputs, mock/fixture-only authority, active
outbound guard, zero provider calls, and complete caller-owned-root cleanup.

The nine unchanged Alembic/static owners passed 60 tests and retained one root,
one head, 11 linear revisions, unchanged `g16v0011`, bidirectional offline SQL,
and byte-identical migrations/verifier. The unchanged canonical PostgreSQL 18.6
foundation verifier passed its full lifecycle with mandatory skips zero and
complete cleanup. The unchanged G17K PostgreSQL initiation verifier also passed
with mandatory skips zero and complete cleanup. FastAPI absent-database and
syntactically valid unreachable-database preservation passed 2/2 at exact
30 method/path operations and 30 health capabilities with zero startup Engine,
connection, migration, Runtime-3 service, provider-adapter, or auth route.

Frontend, WebExtension, browser, real Chrome, actual redirect/Set-Cookie, live
provider/Auth0, deployment, backup/restore/PITR, and Gate 2 were
**OMITTED — NOT PASSED** because this uncomposed backend slice changes none of
those surfaces.

## 19. Current application and database preservation

The shipped application remains filesystem-backed at exact 30/30. PostgreSQL
remains `g16v0011` with 11 revisions, six business tables, 69 columns,
31 indexes, 25 policies, 13 functions, 27 auth function-owner ACL groups,
11 auth-runtime EXECUTE signatures, eight capability roles, five login classes,
and four Engine/Session families. Authentication remains 28 package exports and
five equality owners. No migration, storage, application-startup, route,
capability, schema, dependency, or lockfile changed.

## 20. Delivery

Delivery uses the required direct fast-forward path. The material identity is
the commit titled `feat: add OIDC callback orchestration service`; its exact SHA,
tree, parent, scope, statistics, first main-only push, and native/direct/GitHub
read-back are recorded in the compact status correction after that push. The
status correction is titled `docs: record Phase 6G-G17P push status`, changes
only `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`, and
intentionally cannot self-record its own future SHA. A second main-only push and
fresh reconciliation close delivery. No remote feature branch, PR, merge
commit, tag, Release, asset, latest-state, or repository-metadata action occurs.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 21. Later G17Q Runtime-4 contract relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
independently closes G17P as **Pass** and freezes Outcome B for the future
Runtime-4 handoff. G17R is reserved for verified-email normalization and
auth-mutation security primitives; G17S is reserved for pre-auth routing,
AuthDB-2 session issuance, and private application-session credential handoff.
Both remain unapproved, unimplemented, not started, and uncomposed.

G17Q changes no G17P source, service contract, provider seam, transaction
ordering, private handoff record, test result, or execution evidence. Runtime 3
remains implemented and accepted but uncomposed and not user-facing. No Auth0
adapter, FastAPI BFF route, transaction or application-session Cookie
transport, React account UX, or hosted composition is approved or shipped.

## 22. Later G17S Runtime-4B consumer relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later implements the direct consumer of only G17P's exact private
`OidcCallbackHandoffMaterial`. It revalidates the complete transaction-bound
record before hidden work and never receives a raw HTTP request, provider token,
transaction Cookie, or provider adapter. G17P's source, callback state machine,
MockTransport evidence, and historical execution results remain unchanged.

## 23. Later G17T Auth0 composition relationship

[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later freezes the future Auth0 profile and strict Action claim policy that will
be supplied before and inside the existing Runtime-3 provider exchange. The
profile decorates only the generic authorization result, while the claim policy
is consumed by the unchanged Runtime-2 validation invoked by G17P. Callback
consume/commit/close ordering, PKCE unseal, one exchange maximum, same-K2 nonce
binding, private handoff, terminal mapping, and Cookie disposition semantics do
not change. G17U is reserved only; no provider, route, Cookie, or application
composition exists.
