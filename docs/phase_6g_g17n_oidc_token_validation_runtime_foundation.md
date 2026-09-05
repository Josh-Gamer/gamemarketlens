# Phase 6G-G17N — Provider-Neutral OIDC Confidential Token Exchange, JWK/JWS/RS256, and ID-Token Validation Runtime Foundation

Status: **Closed — implemented and, as corrected by G17N.1, accepted, uncomposed,
not user-facing,
provider-network capable only when explicitly composed, and accepted with
MockTransport and ephemeral synthetic RSA keys with zero live provider
requests**.

## 1. Classification and starting authority

Phase 6G-G17N is the separately approved bounded backend-only implementation of
[G17L](phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md) Runtime 2B. It
extends the provider-neutral [G17M](phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md)
adapter with confidential authorization-code exchange, strict compact-JWS and
local RSA-key processing, fixed-RS256 verification, bounded claim validation,
and a pure provider-extension policy seam. It does not compose Runtime 2 into the
application and does not implement Runtime 3 callback orchestration or Runtime 4
authentication handoff.

The starting pushed `main` was commit
`591ec9d51eb9a2218a6428afe87b89f4a34b921a`, title
`docs: record Phase 6G-G17M push status`, tree
`cc022070965158151b99a96ad6d9403acacccabb`, and sole parent G17M material
`4529f6413735a8078b00f88787b32275a51e96dc`. Native fetch, local `main`,
`origin/main`, direct remote, and GitHub agreed before implementation with
ahead/behind `0/0`. Every registered worktree was clean and operation-free, and
the future G17N files, local/remote G17N branch, parallel implementation, and
associated pull request were absent.

G17M material remains commit `4529f6413735a8078b00f88787b32275a51e96dc`,
tree `93be8ce0d4e77abc97c5c9b2741bba513ff69b83`, sole parent
`bac0b7a0d8ae920da706a612a2516784d0f1f6e8`, with 21 paths and `5030/0`.
Its status commit is the starting commit above, with exactly
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` and `196/1`.

Independent source and authority inspection closes G17M as Pass: no correction,
hardening, or hidden blocking contradiction is required. G17M's recorded
`305`-Ruff-file, `284`-mypy-file, focused, `3969`-clean, and `3969`-hostile
results remain historical G17M execution evidence and were not represented as
new preimplementation execution. Runtime-2A preservation is executed separately
for G17N below.

## 2. Exact material boundary

The material commit changes exactly 17 paths: these six dependency/Python paths
and the eleven documentation/current-authority paths that follow.

```text
backend/pyproject.toml
backend/src/game_market_intel/authentication/oidc_provider.py
backend/src/game_market_intel/authentication/oidc_jwt.py
backend/tests/unit/test_oidc_provider.py
backend/tests/unit/test_oidc_jwt.py
backend/tests/integration/test_oidc_protocol_adapter.py
```

```text
AGENTS.md
README.md
backend/README.md
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g17j_oidc_core_first_runtime_contract_freeze.md
docs/phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md
docs/phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md
docs/phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md
docs/phase_6g_g17n_oidc_token_validation_runtime_foundation.md
```

This document's repository-relative path is exactly 62 ASCII characters and its
filename component is exactly 57. `PROJECT_HANDOFF.md` and milestone history are
reserved for the post-first-push status correction. Project positioning,
storage, PostgreSQL, Alembic, verifier, configuration, `.env.example`, API,
Environment configuration, frontend, WebExtension, data, asset, and lockfile
paths remain byte-identical.

## 3. Dependency and Environment authority

The sole direct dependency delta is `PyJWT>=2.13.0,<3`; no optional crypto
extra, explicit idna dependency, Authlib, joserfc, python-jose, index setting, or
Python lockfile is introduced. Existing `cryptography>=50.0.1,<51` remains the
RSA implementation authority.

Official primary sources were rechecked on 2026-09-04. The
[PyPI 2.13.0 metadata](https://pypi.org/pypi/PyJWT/2.13.0/json) records a
non-yanked 2.13.0 release requiring Python 3.9 or newer. The
[PyJWT 2.13.0 release notes](https://github.com/jpadilla/pyjwt/releases/tag/2.13.0)
record the relevant algorithm-confusion and key-validation security fixes. The
[PyJWT API reference](https://pyjwt.readthedocs.io/en/stable/api.html) documents
`decode_complete`, explicit algorithms, and decode options. These claims support
the 2.13.0 security floor and the exact API used here; they do not claim live
provider compatibility.

The repository-owned `.codex/environments/environment.toml` remained the sole
hydration authority. Manifest change did not trigger automatic hydration in the
client, so its exact tracked Setup body was executed manually and completed with
hash `f856f48a247e179afff8e1ff23e50b5e03505a280803a622133d80ea3ad5a245`.
The task-local Python is 3.13.11. Editable project metadata reports
`pyjwt<3,>=2.13.0`; installed PyJWT is 2.13.0 and `jwt` resolves inside this
worktree's `backend/.venv`. Cryptography is 50.0.1, editable project imports
resolve to this task root, and `pip check` reports no broken requirements.

## 4. Direct-module records and policy seam

`OidcTokenClientCredential` is frozen, slotted, repr-suppressed, and retains an
exact 1..255-byte UTF-8 client identity without surrounding/control whitespace
and an exact 1..4096-byte UTF-8 client secret without control or surrogate
characters. It performs no normalization or trimming; spaces and non-ASCII
secret characters survive until independent form encoding. Its representation
and every error are value-redacted.

`OidcAuthorizationCodeExchangeRequest` retains only an exact 1..4096-character
ASCII OAuth NQCHAR authorization code and a canonical 43-character unpadded
base64url PKCE verifier decoding to 32 bytes. Wrong construction or wrong method
input raises only `invalid OIDC token exchange input` before clock, cache,
discovery, HTTP, PyJWT, or policy work.

`OidcValidatedIdTokenClaims` is a frozen/slotted/redacted four-field projection
in exact order: issuer, subject, verified email, and nonce. Construction
revalidates the bounded issuer, 255-ASCII subject, conservative E2 raw email, and
canonical 32-byte nonce wire. It means signature/claim/policy valid, not
transaction-bound, normalized, or ready for account mutation.

`OidcTokenExchangeResult` has exact field order `outcome`, `validated_claims`.
Only `AVAILABLE` carries an exact validated claims object; provider unavailable,
provider rejected, token-validation failed, and configuration unavailable carry
no payload. It has no serializer or HTTP/framework behavior.

`OidcProviderClaimPolicy` accepts one synchronous callable and calls it zero
times during construction. Validation receives only a recursively deep-frozen
strict payload, calls the callable exactly once, accepts only exact built-in
`True`, treats exact `False` as token rejection, and treats a non-Boolean or
ordinary `Exception` as value-redacted configuration failure. Non-`Exception`
`BaseException` values propagate. Its representation is exactly
`OidcProviderClaimPolicy()`.

All five public Runtime-2B names remain direct-module-only.

## 5. Provider façade and confidential exchange

`OidcProviderProtocolAdapter` retains both lawful modes. Runtime-2A metadata mode
injects neither credential nor policy. Runtime-2B full-protocol mode requires an
exact credential/policy pair whose client identity equals the immutable provider
configuration. Every new dependency is validated before the owned HTTP client is
constructed. Construction performs no clock, network, request, token, PyJWT, or
policy call. Both runtimes share the exact same `OidcHttpClient`, Cookie-isolating
transport, metadata cache, clocks, and idempotent close lifecycle.

`exchange_authorization_code` validates its exact request first. Closed or
metadata-only adapters return configuration unavailable without hidden work.
A lawful exchange performs one discovery cache lookup and captures one immutable
metadata snapshot. That same snapshot supplies the token endpoint, issuer, and
JWKS URI; key selection does not perform another discovery lookup and accepts no
caller endpoint, metadata, issuer, audience, JWK, key ID, algorithm, credential,
or header.

The confidential Basic value is built by form-encoding client identity and
secret separately as UTF-8, joining the two encoded strings with one colon,
encoding that ASCII value with standard Base64, and prefixing `Basic `. The
header has no folding/CR/LF and is at most 16,384 ASCII bytes. The secret is not
a request-body field.

Exactly one POST is sent to the captured token endpoint with resource `TOKEN`.
Headers are ordered `Accept`, `Accept-Encoding: identity`, current repository
OIDC `User-Agent`, form `Content-Type`, and private `Authorization`. Form fields
are ordered `grant_type=authorization_code`, `code`, configured `redirect_uri`,
and `code_verifier`. There is no exchange retry, redirect following, UserInfo,
refresh flow, ambient credential, or second client.

The HTTP mapping is closed: low-level provider failure, 408, 429, and 5xx become
provider unavailable; low-level policy failure, 401/404/405, and 3xx become
configuration unavailable. A strict status-400 OAuth error maps
`invalid_client` to configuration unavailable and every other valid error to
provider rejected. Other strict 4xx responses are provider rejected. Status 200
must pass the success shape; 1xx, other 2xx, and other statuses are token-
validation failures. A success/error JSON body requires `application/json` with
only optional UTF-8 charset; a wrong or missing content type is configuration
unavailable and strict UTF-8/JSON failure is token-validation failure.

OAuth error parsing requires bounded ASCII NQSCHAR `error`, bounded optional
description, and a bounded absolute HTTPS optional URI without userinfo or
fragment; success members are forbidden. No provider error value or body enters
a result. Success requires bounded private access token, case-insensitive Bearer
type, and compact ID token. Optional expiry, scope, and refresh token are bounded
and strictly typed; error members are forbidden and bounded unknown members may
be ignored. Access/refresh tokens, authorization code, verifier, raw ID token,
signature, Basic value, response object, and provider text are not retained or
returned.

## 6. Strict compact JWS and local RSA key

`oidc_jwt.py` first requires an exact ASCII compact string of at most 32,768
bytes with exactly three nonempty components. Header/payload/signature encoded
limits are 4,096/24,576/1,366 characters; decoded header/payload/signature limits
are 3,072/18,432/1,024 bytes and signature must be nonempty. Every component is
canonical unpadded base64url with no whitespace, padding, wrong alphabet, or
alternative encoding.

Decoded header and payload use only the existing bounded unique-member strict
JSON parser. The protected header allowlist is exactly `alg`, `kid`, and optional
`typ`. Algorithm is exactly `RS256`; key ID is 1..128 visible ASCII characters;
type is absent or exactly `JWT`. Algorithm confusion, `none`, critical or b64
extensions, embedded/remote keys, X.509 material, nested JWTs, detached or
unencoded payloads, JWE fields, and unknown members fail before key selection.

The selected exact `ValidatedOidcJwk` is revalidated: matching key ID, odd
2,048..8,192-bit modulus, and odd exponent 3..4,294,967,295 with Boolean
rejection. Signature length must equal modulus length before PyJWT. One
`cryptography` `RSAPublicNumbers(e, n).public_key()` call constructs the key;
failure is configuration unavailable. No raw token JWK, URL, algorithm, or
caller key can influence this operation.

The corrected 1,366-character segment carries exactly 1,024 signature bytes:
ceil(1,024 * 8 / 6) = 1,366. The maximum component sum is 4,096 + 24,576 +
1,366 + two separators = 30,040, still below the unchanged 32,768-byte compact
cap. Signature length must continue to equal ceil(modulus bit length / 8), so
the full admitted 8,192-bit boundary now reaches key construction and PyJWT
through the production compact parser.

## 7. J1 verification and parser authority

Exactly one `jwt.decode_complete` call receives the same compact ASCII bytes,
the constructed cryptography public key, and `algorithms=["RS256"]`. Its options
are exactly signature verification true; exp/iat/nbf/aud/iss/sub/jti automatic
verification false; minimum key length enforced; and an empty required list. No
audience, issuer, leeway, unverified-header call, disabled-signature parse,
`PyJWK`, or `PyJWKClient` path exists.

After signature success, PyJWT must return exactly header, payload, and built-in
bytes signature. Each is recursively compared with the strict preparse, with
exact type equality so `True` cannot equal `1` and `False` cannot equal `0`.
Strict repository parsing remains semantic authority; PyJWT supplies the fixed-
algorithm cryptographic verification. Any differential is token-validation
failure.

## 8. Claim validation and provider-policy ordering

The claim-validation clock is one separate injected wall-clock read after key
selection. It must return an exact aware `datetime`, is normalized to UTC, and
produces one integer second in `0..253402300799`; malformed clock behavior is
configuration unavailable.

The validated issuer is byte-for-byte equal to captured discovery issuer.
Audience is exactly the configured client identity or a one-element exact list
containing it; optional `azp` must equal that same identity. Required `exp` and
`iat`, and optional `nbf`/`auth_time`, are exact non-Boolean integer NumericDate
values in range. The boundaries are `now < exp + 60`,
`now - 300 <= iat <= now + 60`, and optional `nbf`/`auth_time <= now + 60`.

Subject is exact, case-sensitive, untrimmed 1..255 ASCII without controls. E2
email is an unnormalized 1..254-byte UTF-8 value with exactly one ASCII `@`,
nonempty parts, local/domain maxima 64/253 bytes, and no controls, surrogate, or
Unicode whitespace. `email_verified` is exact built-in `True`. Nonce is retained
only after its 43-character canonical wire decodes to 32 bytes; no expected
nonce, HMAC key, or digest comparison enters Runtime 2B.

Optional `amr` is an exact unique list of 1..8 exact ASCII strings of 1..64
characters without controls. Runtime 2B infers no MFA conclusion and retains
neither `auth_time` nor `amr`. Present `at_hash` and `c_hash` are exact canonical
22-character wires decoding to 16 bytes and are compared in constant time with
the leftmost 128 bits of SHA-256 over the private ASCII access token and
authorization code respectively.

Only after compact parsing, key selection/construction, signature/parser parity,
all standard claims, nonce shape, optional ordinary claims, and optional hashes
pass is the strict payload deep-frozen and sent once to the provider policy. Only
then is the four-field claims result constructed. Runtime 2B publishes no
intermediate success.

## 9. Failure taxonomy, call counts, and privacy

Discovery or JWKS transport failure maps provider unavailable; malformed or
policy-invalid discovery/JWKS maps configuration unavailable. Unknown key ID
receives at most one forced refresh and then token-validation failure if still
absent. Provider-key or RSA-construction failure maps configuration unavailable.
Compact, signature, PyJWT, parser differential, claim, hash, and policy-False
failures map token-validation failure. Policy implementation and malformed-clock
failures map configuration unavailable. Ordinary failures close to the nearest
frozen outcome, while non-`Exception` `BaseException` remains uncaught.

A successful exchange has one public-input validation, discovery lookup,
metadata snapshot, token POST, token-response parse, compact preparse, ordinary
JWKS lookup, claim-clock read, RSA construction, PyJWT call, policy call, and
available result. Unknown-key refresh is zero or one. Every path has zero token
retry, redirect, UserInfo, AuthDB/UoW/PostgreSQL work, audit, log, telemetry,
application-session token, callback consume, and nonce-digest comparison.

All records, adapter representations, exceptions, and outcomes are value-free.
Tests use reserved/example identities, generated in-memory keys, synthetic
tokens, and MockTransport. No `.env`, credential, database URL, real Cookie,
real provider token, live response, checked-in private key, or private G14
evidence was read or recorded.

## 10. Package, persistence, and application preservation

The authentication package root remains byte-identical at exactly 28 ordered
exports. Exactly the same five existing test owners compare that full ordered
list; no sixth equality owner is added. Runtime-1 modules and all storage,
gateway/UoW, PostgreSQL, Alembic, verifier, config, `.env.example`, API,
Environment, frontend, and WebExtension code remain byte-identical.

G17N adds zero table, column, index, constraint, policy, role, grant, function,
audit event, failure category, Engine/Session family, migration, database
connection, provider configuration, Auth0 namespace, production issuer, or
production client secret. Application startup does not construct the protocol
adapter, credential, policy, or exchange request. The shipped application
remains filesystem-backed with exactly 30 FastAPI method/path operations and 30
health capabilities.

## 11. Acceptance evidence

Environment Setup and import metadata are recorded in Section 3. `pip check`
passes. Ruff format and lint cover exactly 308 files. Strict mypy covers exactly
287 source/test files.

The new JWT unit owner passes 123 tests, the modified provider owner passes 74,
and the new MockTransport integration owner passes 33. The combined Runtime-2B
owner group passes 230. Runtime-2A preservation passes 195; Runtime-1
preservation passes 178; package/session preservation passes 674; and relevant
persistence/static preservation passes 188 with one known Starlette/AnyIO
deprecation warning. The final Runtime-2 security group passes 1,277.

Independent clean and exact-seven-variable hostile full pytest runs each collect
and pass 4,178 tests. Each reports the same 19 known deprecation warnings: one
Starlette/AnyIO alias warning and 18 Alembic path-separator warnings. No skip,
xfail, retry, worker reduction, timeout widening, assertion weakening, test
deletion, marker exclusion, live provider call, or non-MockTransport OIDC request
was introduced.

Clean and hostile canonical Offline CLI smoke each pass seven paths and eight
inspected UTF-8/LF output files with fixture/mock-only authority, active outbound
guard, and zero provider calls. Both repository-external GUID roots were removed
and proved absent. Absent-database and syntactically valid unreachable-database
FastAPI acceptance passes two tests at exact 30/30 with zero Engine construction,
connection, migration, protocol-adapter/token-exchange construction, or auth
route.

Nine Alembic static/bidirectional-offline-SQL owners pass 60 tests with the same
18 known Alembic warnings. The graph and all migration/verifier bytes remain
unchanged: one `g16b0001` root, one `g16v0011` head, and 11 linear revisions.
Historical accepted PostgreSQL evidence remains history, not a G17N run.

```text
PostgreSQL — OMITTED / NOT PASSED
frontend — OMITTED / NOT PASSED
WebExtension — OMITTED / NOT PASSED
browser — OMITTED / NOT PASSED
real Chrome — OMITTED / NOT PASSED
native download — OMITTED / NOT PASSED
actual OIDC redirect — OMITTED / NOT PASSED
actual Set-Cookie — OMITTED / NOT PASSED
live discovery/JWKS/token exchange — OMITTED / NOT PASSED
actual Auth0 ID-token — OMITTED / NOT PASSED
callback/nonce binding — OMITTED / NOT PASSED
Auth0 — OMITTED / NOT PASSED
Gate 2 — OMITTED / NOT PASSED
```

MockTransport and ephemeral synthetic-RSA acceptance is not live-provider,
DNS-rebinding, hosted-egress, Auth0-tenant, production-security, hosted-readiness,
or human-usability certification.

## 12. Delivery and fixed release authority

G17N uses direct fast-forward delivery: one exact 17-path material commit, one
later compact two-path status correction, and two `main`-only pushes. It creates
no remote feature branch, pull request, merge commit, tag, Release, asset, or
repository-metadata change. The status correction alone records the material
object identities and actual push/read-back result.

The fixed v0.9 authority remains annotated tag
`v0.9-provider-neutral-game-research`, tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest Release
370723421, title `v0.9 — Provider-Neutral Game Research`, draft false,
prerelease false, and zero custom assets. G17N is not Release-qualified.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 13. Current boundary and next-decision boundary

OIDC Runtime 1 remains implemented, accepted, uncomposed, not user-facing, and
zero-provider-network. Runtime 2A remains implemented, accepted, uncomposed, and
not user-facing. Runtime 2B is implemented and accepted here but remains
uncomposed and not user-facing; it is provider-network capable only when a future
explicit caller supplies immutable configuration, credential, policy, clocks,
and transport. Mandatory acceptance used MockTransport and synthetic RSA only
and made zero live provider requests.

Runtime 3 and Runtime 4 remain unimplemented. The current shipped application is
filesystem-backed at 30/30 with no browser authentication, actual OIDC Cookie,
auth route, OIDC composition, callback, transaction-bound identity, Auth0, or
PostgreSQL startup composition.

The provider-neutral OIDC Runtime-2 protocol-adapter family is now implemented
and uncomposed. Provider-neutral OIDC callback orchestration, AuthDB-1 attempt
consumption, PKCE unsealing, nonce-digest binding, and terminal-failure recording
exact-contract planning may become eligible under separate review and approval;
no successor phase number is assigned here. Runtime 4 authentication handoff
remains downstream. Auth0 adapter and AuthDB-4 planning, Report/Project
PostgreSQL planning, selected-source method planning, and hosted-operations
planning may proceed under their own separate approvals. Gate 2 remains
mandatory, unapproved, and not started.

No callback orchestration, AuthDB-1 consume/failure composition, PKCE-unseal
or nonce-digest binding orchestration, AuthDB-2 activation/sign-in handoff,
email normalization/idna, Auth0 adapter or provisioning, FastAPI BFF, actual
redirect/Cookie/header transport, React account/session UX, AuthDB-4,
report/project PostgreSQL, filesystem migration, selected-source runtime,
hosted deployment, Gate 2, tag, or Release action was authorized by
Phase 6G-G17N.

## 14. Later G17N.1 correction relationship

An independent post-delivery review classified G17N as **Valid Fail** with a
blocking provider-neutral correctness issue. Correction and bounded hardening
were required because the G17M material tree was transcribed incorrectly and the
original 1,024-character / 768-byte signature wire could not represent the full
2,048..8,192-bit JWK range that G17N admitted. The implementation failed closed;
no signature-verification bypass existed, but the admitted-range/capability
contract was false and an otherwise supported configuration produced a
misleading token-validation failure. Runtime 3 had not been implemented, and the
filesystem-backed 30/30 application was not exposed to this uncomposed runtime.

[G17N.1](phase_6g_g17n_1_oidc_runtime_2b_rsa_signature_wire_and_repository_authority_identity_alignment.md)
selects S1: widen only the signature wire to 1,366 encoded characters / 1,024
decoded bytes while preserving the 8,192-bit JWK maximum and 32,768-byte total
cap. It also corrects the current G17M material tree to
`93be8ce0d4e77abc97c5c9b2741bba513ff69b83`. The actual G17N material/status
commits, ancestry, 17-path material scope, statistics, and historical execution
evidence remain unchanged. Those historical counts remain G17N evidence and are
not represented as G17N.1 execution.

G17N.1 separately proves exact 1,024-byte / 1,366-character parser acceptance,
1,025-byte / 1,367-character rejection, and one real ephemeral 8,192-bit RS256
full-protocol MockTransport exchange. Only after that acceptance does the
composite current Runtime-2B foundation become corrected, accepted, uncomposed,
and not user-facing. G17N.1 makes zero live provider requests and adds no Runtime
3, Runtime 4, Auth0, BFF, Cookie, route, or frontend behavior.

## 15. Later G17O Runtime-3 relationship

[G17O](phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md)
independently closes G17N.1 as Pass and freezes one future provider-neutral
Runtime-3 callback service. Only after exact AuthDB-1 consume commit and close
does the code branch unseal PKCE and invoke this unchanged Runtime-2 adapter at
most once. F1 maps `CONFIGURATION_UNAVAILABLE` to the existing
`provider_unavailable` terminal category; the other four outcomes retain their
exact mapping. An `AVAILABLE` result becomes transaction-bound only after
same-K2 nonce-digest proof.

G17O changes no G17N source, dependency, test, execution fact, or provider
boundary. Runtime 2B remains corrected, accepted, uncomposed, and not
user-facing. The provider-error callback branch performs zero Runtime-2
exchange, Runtime 4 still owns raw-email normalization and AuthDB-2 handoff, and
G17P is reserved but not approved or implemented.

## 16. Later G17P transaction-binding relationship

[G17P](phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md) later
implements and accepts the downstream Runtime-3 caller without changing G17N or
G17N.1 evidence. It invokes the current Runtime-2 adapter once at most only
after consume commit/close and PKCE unseal, then strict-decodes the validated
nonce, derives its digest with the same request-local K2 bundle, and compares in
constant time. Runtime 2 remains claim-valid; Runtime 3 supplies transaction
binding and a private handoff. Both remain uncomposed and not user-facing, with
no Runtime-4, Auth0, BFF, route, Cookie, or session issuance.

## 17. Later G17T Auth0 claim-policy relationship

[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later freezes C1 as a future strict `OidcProviderClaimPolicy` over one signed
ID-token Action attestation. It requires exactly four keys: schema version one,
the configured connection ID, strategy `auth0`, and exact true password-method
presence. It does not duplicate current signature, issuer, audience/`azp`, time,
nonce, email, verification, or hash validation. Missing/malformed/wrong claims
remain `token_validation_failed`, policy construction/operation remains
`configuration_unavailable`, and provider Action denial remains
`provider_rejected`; no outcome is added. G17N/G17N.1 source and execution
evidence remain unchanged, and G17U is only reserved.
