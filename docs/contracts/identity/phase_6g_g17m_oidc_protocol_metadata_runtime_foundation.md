# Phase 6G-G17M — Provider-Neutral OIDC Strict HTTP, Discovery, JWKS Cache, and Authorization Adaptation Runtime Foundation

Status: **Closed — implemented, accepted, uncomposed, not user-facing, provider-
network capable only when explicitly composed, and accepted with MockTransport
only with zero live provider requests**.

## 1. Classification and starting authority

Phase 6G-G17M is the separately approved bounded backend-only implementation of
[G17L](phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md) Runtime 2A. It
implements strict JSON, one bounded Cookie-isolated HTTP client, discovery and
JWKS validation/caching, typed authorization adaptation, and one provider-
neutral façade. It does not implement Runtime 2B, Runtime 3, Runtime 4, or any
user-facing composition.

The starting pushed `main` was commit
`bac0b7a0d8ae920da706a612a2516784d0f1f6e8`, title
`docs: record Phase 6G-G17L push status`, tree
`24ef2a258033a8b2ba761461299080d235f87099`, and sole parent G17L material
`d1cbfe5c64e9052bfba0c111527d55daad980d6d`. Native fetch, local `main`,
`origin/main`, direct remote, and GitHub agreed with ahead/behind `0/0` before
the task worktree was created. All 39 then-registered worktrees were clean and
operation-free; the future paths, local/remote branch, parallel implementation,
and associated pull request were absent.

G17L's material remains commit
`d1cbfe5c64e9052bfba0c111527d55daad980d6d`, title
`docs: freeze provider-neutral OIDC protocol adapter contract`, tree
`3895d3d60dad757349c55f1d9b3c69f74cec764c`, sole parent
`7bfcaa99d7a1f5abad8a68c96973a763240614b6`, with four paths and `772/0`.
Its status commit remains the starting commit above, with two paths and `161/0`.
G17L closes Pass and its exact Runtime-2A contract is revalidated without
redesign.

## 2. Exact material boundary and dependencies

The material boundary is exactly 21 paths: these 11 new Python paths plus the
10 documentation/current-authority paths named below.

```text
backend/src/game_market_intel/authentication/oidc_json.py
backend/src/game_market_intel/authentication/oidc_http.py
backend/src/game_market_intel/authentication/oidc_discovery.py
backend/src/game_market_intel/authentication/oidc_authorization.py
backend/src/game_market_intel/authentication/oidc_provider.py
backend/tests/unit/test_oidc_json.py
backend/tests/unit/test_oidc_http.py
backend/tests/unit/test_oidc_discovery.py
backend/tests/unit/test_oidc_authorization.py
backend/tests/unit/test_oidc_provider.py
backend/tests/integration/test_oidc_protocol_metadata_adapter.py
```

The documentation paths are `AGENTS.md`, `README.md`, `backend/README.md`,
`docs/architecture.md`, the G15, G16H, G17J, G17K, and G17L authorities, and
this document. This path is exactly 63 repository-relative ASCII characters;
its filename component is exactly 58 ASCII characters.

`backend/pyproject.toml` remains byte-identical. Existing
`httpx>=0.28,<1` and `cryptography>=50.0.1,<51` are reused; PyJWT, idna,
Authlib, joserfc, python-jose, optional extras, index configuration, and a Python
lockfile are not added or changed.

## 3. Strict bounded JSON

`oidc_json.py` owns one standard-library parser for every Runtime-2 JSON
document. It accepts only exact `bytes`, rejects a UTF-8 BOM, invalid UTF-8,
duplicate object names, non-finite constants/numbers, trailing input, and a
non-object root, and publishes only value-free `invalid OIDC JSON` failures.

The root is depth one; maximum depth is 16, total nodes 2,048, object members or
array items 128, each key/string 16,384 UTF-8 bytes, and each numeric source 128
characters. Validation is iterative after bounded parser callbacks. Deep freeze
copies objects to mapping proxies and arrays to tuples. Recursive equality
requires exact types and values, so Boolean/integer coercion is impossible.
Representations and failure text expose no document, URI, key, token, Cookie,
or credential material.

## 4. HTTP lifecycle and Cookie isolation

`oidc_http.py` defines the direct-module `OidcHttpResource`,
`OidcHttpRequest`, `OidcHttpResponseHeaders`, `OidcHttpResponse`,
`OidcHttpOutcome`, `OidcHttpResult`, and `OidcHttpClient` APIs. Records are
frozen, slotted, defensive-copying where required, matrix-validated, and
redacted.

The H2 wrapper builds raw `httpx.Request` objects and calls `AsyncClient.send`
with streaming enabled. Its client uses `trust_env=False`, redirects disabled,
retries zero, verified TLS, HTTP/1.1 enabled, HTTP/2 disabled, connect/read/write/
pool timeouts `3/5/5/1` seconds, an outer ten-second operation deadline, pool
limits `10/5`, and keep-alive expiry 30 seconds. The fixed user agent is
`GameMarketIntelligenceAgent-OIDC/0.1`.

HC1+HC4 is implemented below the client Cookie jar. The transport decorator
rejects every outbound `Cookie` header and removes every inbound `Set-Cookie`
field before HTTPX can extract it, including simultaneous responses. Request
records cannot express Cookie. Tests prove the concurrent case through
`httpx.MockTransport`; no real provider is contacted.

Only absent or `identity` content encoding is accepted. Bodies are consumed by
raw chunks and capped at 65,536 bytes for discovery, 262,144 for JWKS, and
65,536 for token responses. Only the exact selected content/cache validators are
projected. Redirect responses other than cache `304` reject, ordinary transport
failures collapse safely, and close is idempotent with a value-free close error.

## 5. Endpoint and discovery validation

`OidcEndpointOriginPolicy` is an immutable set of one to four canonical exact
HTTPS origins. Origins require lower-case ASCII registered names and reject
userinfo, fragments, IP literals, `localhost`, `.local`, noncanonical ports or
paths, controls, and backslash ambiguity. Every issuer and discovered endpoint
is checked against that policy. This is G17L's S1 application boundary; hosted
egress denial remains a separate future operating control.

G17M deliberately performs no DNS precheck and claims no DNS pinning,
DNS-rebinding certification, hosted-egress certification, production SSRF
certification, or live-provider compatibility. TLS hostname verification is
owned by the configured HTTP stack.

Discovery uses `/.well-known/openid-configuration`, requires HTTP 200 and the
bounded JSON content type, and requires byte-exact configured/discovered issuer
equality. It validates the authorization, token, and JWKS endpoints; code flow;
supported subject types; RS256; and, when advertised, client-secret-basic,
`openid`, and S256 support. Array sizes, uniqueness, URI sizes, and query policy
remain bounded. The resulting metadata record contains only validated issuer,
authorization endpoint, token endpoint, and JWKS URI.

## 6. Cache clocks, validators, and concurrency

Caller-supplied aware-UTC wall and finite monotonic clocks remain distinct.
Wall time evaluates canonical HTTP `Date`/`Expires`; monotonic time owns cache
deadlines. Freshness follows bounded cache-control/age/date/expires inputs, uses
a five-minute fallback when no explicit freshness exists, and caps every stored
lifetime at six hours. `no-store` stores nothing. `no-cache` and
`must-revalidate` require validation and never authorize stale use.

Discovery and JWKS retain at most one valid ETag or Last-Modified validator and
send only one conditional validator. A valid 304 may refresh an existing entry
without a body; a 304 without an entry or with an invalid validator/cache shape
fails closed. A 304 cannot replace the prior content type. Ordinary failures,
invalid documents, expired entries, and close never return stale data.

Each resource has a cancellation-safe single-flight task. Waiter cancellation
does not cancel shared work; close cancels and drains outstanding work. Forced
JWKS refresh joins equivalent in-flight work while preventing an observed
unknown-key set from suppressing the required refresh.

## 7. JWKS and RSA key policy

JWKS accepts one to 16 bounded key objects, rejects duplicate present `kid`
values, private RSA members, remote key URLs, malformed metadata, and documents
without a usable key. Only local RSA signing keys compatible with RS256 and
verification are selectable. A syntactically valid RSA key without `kid` is
validated but remains unselectable.

`n` and `e` are strict unpadded canonical base64url unsigned integers with no
leading zero. The modulus must be odd and 2,048..8,192 bits. The exponent must
be odd and 3..4,294,967,295. G17M parses and selects key material only; it does
not create a cryptography/PyJWT key, verify a signature, validate a claim, or
fetch any URL named by key metadata.

An unknown valid `kid` receives exactly one forced JWKS refresh. A match returns
one immutable `ValidatedOidcJwk`; absence after refresh returns token-validation
failure without revealing provider documents.

## 8. Authorization adaptation

`oidc_authorization.py` implements G17L A2 as pure direct-module records and
`_adapt_authorization_request`. It validates the Runtime-1 initiation intent and
validated metadata again, requires issuer equality, and strictly parses at most
eight existing provider query pairs. Malformed escapes, separators, duplicates,
controls, oversized names/values, and conflicts with reserved OIDC names fail
closed.

The typed redirect intent retains the query-free authorization endpoint and an
ordered tuple containing zero to eight provider pairs followed by exactly eight
standard pairs: `response_type=code`, client identity, redirect URI,
`scope=openid email`, state, nonce, code challenge, and
`code_challenge_method=S256`. The total is 8..16 pairs and a serialization probe
must remain ASCII and at most 4,096 characters. Runtime 2A returns neither a
final URL nor a 303 response or header.

## 9. Provider façade and failure taxonomy

`oidc_provider.py` publishes the direct-module `OidcProtocolOutcome`,
`OidcDiscoveryPreflightResult`, `OidcJwkSelectionResult`, and
`OidcProviderProtocolAdapter` APIs. Construction takes exact immutable provider
configuration, origin policy, wall clock, monotonic clock, and an optional
transport. It creates no clock, configuration reader, network request, AuthDB
gateway, unit of work, log, audit, or telemetry side effect.

The façade exposes discovery preflight, pure authorization adaptation, signing-
key selection, asynchronous context management, and idempotent close. Its closed
outcomes are `available`, `provider_unavailable`, `provider_rejected`,
`token_validation_failed`, and `configuration_unavailable`; the result matrices
prevent payloads on failures. All operations after close fail safely without
hidden work. Ordinary dependency exceptions collapse to value-free outcomes;
non-`Exception` `BaseException` values preserve cancellation/control flow.

## 10. Package, persistence, and privacy preservation

The five new runtime modules are imported directly only. The authentication
package root remains byte-identical with exactly 28 ordered exports, exactly the
five existing full equality owners, and no sixth owner. Runtime 1 transaction/
initiation modules and tests are byte-identical.

Storage, AuthDB gateways/unit-of-work, SQLAlchemy, Alembic, canonical verifier,
configuration, `.env.example`, API, Environment configuration, frontend, and
WebExtension paths remain byte-identical. No production issuer, origin, client,
endpoint, DNS, proxy, credential, or provider configuration is added. Synthetic
tests inject immutable configuration and MockTransport directly. No `.env`,
credential, private G14 evidence, client secret, real Cookie, provider token, or
live provider response was read or recorded.

## 11. Acceptance evidence

The repository Environment Setup authority produced a schema-v2 completion
marker bound to this exact task root and the unchanged pyproject hash. Python
3.13.11, the backend-local interpreter, task-root editable distribution, and
task-local HTTPX/cryptography resolution were verified; `pip check` passed.

Ruff format and lint cover exactly 305 targets. Strict mypy covers exactly 284
source/test files. New Runtime-2A tests pass 207 unit tests plus nine
MockTransport integration tests, 216 total. Runtime-1/OIDC preservation passes
178; package/session preservation passes 674; relevant persistence/static
preservation passes 188 with the known Starlette/AnyIO warning; and the final
Runtime-2A security group passes 1,068 with no warning.

Independent clean and exact-seven-variable hostile full pytest runs each
collect and pass 3,969 tests. Clean reports 19 known warnings: one Starlette/
AnyIO deprecation and 18 Alembic configuration deprecations. Hostile reports
those plus one existing Pydantic unsupported-field warning. No skip, xfail,
retry, worker reduction, timeout widening, assertion weakening, deletion,
exclusion, live provider call, or non-MockTransport Runtime-2 request was used.

Clean and hostile canonical Offline CLI smoke each pass seven paths and eight
inspected UTF-8/no-BOM/LF output files with fixture/mock-only authority, active
outbound guard, and zero provider calls; both external GUID roots were removed.
FastAPI no-composition/unreachable-database acceptance passes 2 tests and keeps
exactly 30 method/path operations and 30 health capabilities with zero Engine
construction, connection, migration, protocol-adapter construction, or auth
route.

Nine Alembic static/bidirectional-offline-SQL owners pass 60 tests with 18 known
configuration warnings. They retain one base, one `g16v0011` head, root
`g16b0001`, 11 linear revisions, and unchanged migration hashes and SQL.
PostgreSQL was deliberately not started because Runtime 2A requires no database.

## 12. Explicit omissions

```text
PostgreSQL — OMITTED / NOT PASSED
frontend — OMITTED / NOT PASSED
WebExtension — OMITTED / NOT PASSED
browser — OMITTED / NOT PASSED
real Chrome — OMITTED / NOT PASSED
native download — OMITTED / NOT PASSED
actual OIDC redirect — OMITTED / NOT PASSED
actual Set-Cookie — OMITTED / NOT PASSED
live discovery/JWKS — OMITTED / NOT PASSED
token exchange — OMITTED / NOT PASSED
JWT validation — OMITTED / NOT PASSED
Auth0 — OMITTED / NOT PASSED
Gate 2 — OMITTED / NOT PASSED
```

MockTransport acceptance is not live-provider, DNS-rebinding, hosted-egress,
production-SSRF, production-security, or human-usability certification.

## 13. Delivery and fixed release authority

G17M uses direct fast-forward delivery: one exact 21-path material commit, one
later compact two-path status correction, and two `main`-only pushes. It creates
no remote feature branch, pull request, merge commit, tag, Release, asset, or
repository-metadata change. The status correction alone records the material
object identities and actual push/read-back result.

The fixed v0.9 authority remains annotated tag
`v0.9-provider-neutral-game-research`, tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest Release
370723421, title `v0.9 — Provider-Neutral Game Research`, draft false,
prerelease false, and zero assets. G17M is not Release-qualified.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 14. Current product boundary and next action

OIDC Runtime 1 remains implemented, accepted, uncomposed, not user-facing, and
zero-provider-network. Runtime 2A is implemented and accepted here but remains
uncomposed and not user-facing; it becomes provider-network capable only when a
future explicit composition supplies it, while mandatory acceptance performed
zero live provider requests. Runtime 2B remains exactly planned by G17L and
unimplemented.

The shipped application remains filesystem-backed at exactly 30 FastAPI
operations and 30 health capabilities. It has no browser authentication, actual
OIDC Cookie, auth route, discovery/JWKS composition, token exchange, JWT/JWS/JWK
signature or claim validation, Auth0 adapter/provisioning, or PostgreSQL startup
composition.

**Phase 6G-G17N — Provider-Neutral OIDC Confidential Token Exchange,
JWK/JWS/RS256, and ID-Token Validation Runtime Foundation may become eligible
for separate review and approval.**

Runtime 3 callback and Runtime 4 authentication handoff remain downstream.
Auth0 adapter planning may proceed under separate approval. AuthDB-4,
Report/Project PostgreSQL, selected-source method, and hosted-operations planning
may proceed in parallel under separate approvals. G17M does not generate a G17N
implementation prompt and does not start G17N.

No PyJWT/idna/dependency change, confidential token exchange, JWT/JWS/JWK
signature or claim validation, callback, AuthDB-1 consume/failure composition,
AuthDB-2 authentication handoff, Auth0 adapter or provisioning, FastAPI BFF,
actual redirect/Cookie/header transport, React account/session UX, AuthDB-4,
report/project PostgreSQL, filesystem migration, selected-source runtime,
hosted deployment, Gate 2, tag, or Release action was authorized by
Phase 6G-G17M.

## 15. Later G17N Runtime-2B implementation relationship

[G17N](phase_6g_g17n_oidc_token_validation_runtime_foundation.md) later
receives separate approval and extends this same façade with the exact G17L
Runtime-2B pair of confidential credential and provider policy. Metadata-only
construction and all Runtime-2A public behavior remain compatible. Full-protocol
exchange reuses the exact owned HTTP client and one discovery snapshot, performs
one token POST, strict-parses the result and compact JWS, selects a validated JWK
through the existing cache/refresh path, and completes one fixed-RS256 PyJWT
verification plus bounded claims/hash/policy validation. G17N acceptance uses
MockTransport and ephemeral local RSA keys and makes zero live provider calls.
The combined Runtime-2 foundation remains uncomposed and adds no route, actual
redirect/Cookie/header transport, callback consume, nonce-digest binding, AuthDB
handoff, Auth0 provisioning, database change, or 30/30 application edge.

## 16. Later G17T issuer-family relationship

[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later freezes I1: production must establish its custom-domain issuer before the
first production account, because issuer plus subject is durable identity
authority. Discovery issuer and authorization/token/JWKS endpoints must remain
within one consistent domain family for each environment; canonical and custom
families are never mixed in one flow. This does not change G17M metadata source,
MockTransport evidence, cache behavior, or outcomes. The exact domain and live
issuer proof remain unresolved production-readiness gates; G17U and tenant
convergence are not implemented here.
