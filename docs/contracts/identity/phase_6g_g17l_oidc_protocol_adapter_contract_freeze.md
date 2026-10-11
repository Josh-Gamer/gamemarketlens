# Phase 6G-G17L — Provider-Neutral OIDC Runtime 2A/2B Protocol Adapter Exact Contract Freeze

## 1. Purpose, classification, and starting authority

Phase 6G-G17L is an explicitly approved **docs-only, planning-only** slice. It
freezes the exact protocol boundary for one provider-neutral OIDC Runtime-2
family and divides delivery into two future bounded implementation slices. It
implements no runtime and grants no approval to either slice.

The starting pushed `main` authority is commit
`7bfcaa99d7a1f5abad8a68c96973a763240614b6`, title
`docs: record Phase 6G-G17K push status`, tree
`fe4e7cf3e67eeb4e4f8e17c0271e4f1bcfae2d4f`, and sole parent
`ee8940faf248664d3fd261c941722b3135e2366c`. Native fetch, local `main`,
`origin/main`, direct remote read, and GitHub read-back agreed before work.

The fixed v0.9 authority remains tag `v0.9-provider-neutral-game-research`, tag
object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest Release
370723421, title `v0.9 — Provider-Neutral Game Research`, with draft false,
prerelease false, and zero assets. G17L does not alter it.

## 2. G17K closure and evidence boundary

G17K closes **Pass**. Correction required: **No**. Hardening required: **No**.
Hidden blocking contradiction: **No**. Its material commit is
`ee8940faf248664d3fd261c941722b3135e2366c`, title
`feat: add OIDC authorization initiation service`, tree
`c48de2e28c9f02762dbe6084dad0f69863a93556`, parent
`efad4a4e5ba148d8e48ad5efa7f06d38679f5330`, with 16 paths, 4,111 additions,
and zero deletions. The later status commit has exactly two paths, 215
additions, and zero deletions.

The accepted closure includes the cryptography-only dependency addition, K2
wire and transaction-HMAC bundle, distinct PKCE sealing keyring, 61-byte sealed
envelope, 2,366-byte maximum canonical AAD, initiation records/service/results,
execution order, AuthDB-1 create parity, unit-of-work state machine, exactly 28
package-root exports with five ordered-equality owners, and zero provider
network.

Repository-recorded execution evidence is historical G17K evidence and was not
independently rerun in G17L: Ruff 294 files; mypy 273 files; 178 new OIDC unit
tests; 373 focused AuthDB/OIDC tests; 852 SessionSvc/OIDC preservation tests;
3,753 clean full tests; 3,753 hostile full tests; and zero mandatory skips for
the PostgreSQL foundation, SessionSvc integration, and OIDC initiation
integration. G17L runs no Python, runtime, or database gate.

## 3. Current-state classification

The shipped application remains the filesystem-backed local FastAPI/React
application with the optional loopback unpacked Chrome/Edge WebExtension,
exactly 30 FastAPI operations, and exactly 30 health capabilities. It has no
browser authentication, authentication Cookie, OIDC transaction Cookie,
authorization redirect, callback route, discovery, JWKS, token exchange, JWT
validation, Auth0 composition, PostgreSQL startup composition, or
PostgreSQL-backed report/project persistence.

AuthDB-1/2/3, SessionSvc-1 through 3C, and OIDC Runtime 1 are implemented,
accepted, uncomposed, and not user-facing. Runtime 1 performs zero provider
network. Runtime 2A, Runtime 2B, Runtime 3, Runtime 4, the Auth0 adapter, FastAPI
BFF, and React account/session UX remain unimplemented.

## 4. Runtime-2 decomposition and reservations

One Runtime-2 family will be delivered through two bounded implementation
slices. An all-in-one material slice, a general HTTP security framework before
OIDC, Auth0-specific ownership of provider-neutral security, and deferral of
protocol security until the BFF are rejected.

Runtime 2A owns OIDC-specific strict JSON, the strict HTTPX wrapper, discovery
fetch and validation, endpoint-origin policy, validated discovery cache, JWKS
fetch/validation/cache, and standard authorization adaptation. It contains no
PyJWT and no token exchange.

Runtime 2B adds the PyJWT dependency, confidential authorization-code exchange,
strict token success/error handling, compact-JWS preprocessing, validated
JWK-to-key conversion, fixed-RS256 signature verification, ID-token claim
validation, `at_hash`/`c_hash`, and the private signed-and-claim-valid
projection.

Phase 6G-G17M is reserved for Runtime 2A. Phase 6G-G17N is reserved for Runtime
2B. These are reservations only: both exact allowlists are freezable, a G17M
implementation prompt may become appropriate after G17L, G17N is not
appropriate before 2A, and neither runtime is approved here. Auth0 adapter
planning may proceed in parallel after G17L under separate approval.

## 5. Official primary-source review

All sources below were retrieved on 2026-09-03. They are public primary or
official project/provider sources; no authenticated provider request or
dashboard access occurred.

| Authority | Contract claims supported |
| --- | --- |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) | Code-flow ID tokens, audience/`azp`, `sub`, nonce, hash claims, and ID-token validation |
| [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html) | Well-known construction, metadata members, issuer equality, and token-auth default |
| [OAuth 2.0](https://www.rfc-editor.org/rfc/rfc6749.html) and [PKCE](https://www.rfc-editor.org/rfc/rfc7636.html) | Authorization-code exchange, Basic encoding, form bodies, and S256 |
| [OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700.html) | Redirect, token, PKCE, replay, and endpoint security posture |
| [JWT](https://www.rfc-editor.org/rfc/rfc7519.html), [JWS](https://www.rfc-editor.org/rfc/rfc7515.html), [JWK](https://www.rfc-editor.org/rfc/rfc7517.html), and [JWA](https://www.rfc-editor.org/rfc/rfc7518.html) | Compact JWS, claims, key representation, Base64urlUInt, RS256, and hash algorithms |
| [JWT BCP](https://www.rfc-editor.org/rfc/rfc8725.html) and [RFC 7797](https://www.rfc-editor.org/rfc/rfc7797.html) | Algorithm pinning, parser differentials, explicit typing posture, and rejection of unencoded payloads |
| [JSON](https://www.rfc-editor.org/rfc/rfc8259.html) | UTF-8, object-name uniqueness interoperability, grammar, and numeric concerns |
| [HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110.html) and [HTTP caching](https://www.rfc-editor.org/rfc/rfc9111.html) | Status, representation metadata, freshness, validators, age, and 304 handling |
| [URI syntax](https://www.rfc-editor.org/rfc/rfc3986.html) | URI components, authority, userinfo, host, port, query, and fragment |
| [HTTPX clients](https://www.python-httpx.org/advanced/clients/), [async](https://www.python-httpx.org/async/), [transports](https://www.python-httpx.org/advanced/transports/), [timeouts](https://www.python-httpx.org/advanced/timeouts/), [limits](https://www.python-httpx.org/advanced/resource-limits/), and [API](https://www.python-httpx.org/api/) | Client Cookie persistence, explicit requests, streaming, injected transports, lifecycle, timeout, and pool controls |
| [PyJWT 2.13.0 metadata](https://pypi.org/project/PyJWT/), [API](https://pyjwt.readthedocs.io/en/stable/api.html), [changelog](https://pyjwt.readthedocs.io/en/stable/changelog.html), and [security advisories](https://github.com/jpadilla/pyjwt/security/advisories) | Published/non-yanked floor, Python support, documented `decode_complete`, algorithm pinning, options, and advisory review |
| [cryptography RSA](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/rsa/) | `RSAPublicNumbers`, exponent/modulus construction, and public-key validation |
| [Auth0 custom claims](https://auth0.com/docs/secure/tokens/json-web-tokens/create-custom-claims), [post-login event](https://auth0.com/docs/customize/actions/explore-triggers/signup-and-login-triggers/login-trigger/post-login-event-object), and [JWKS](https://auth0.com/docs/secure/tokens/json-web-tokens/json-web-key-sets) | Namespaced signed custom claims, post-login connection evidence, issuer key publication, and rotation context |

No SEO blog, generic tutorial, popularity ranking, unofficial forum claim, or
model-memory assertion is authority for a current version or advisory.

## 6. HTTP wrapper and lifecycle

Runtime 2A selects **H2**, a narrow repository-owned asynchronous HTTPX wrapper.
It accepts an injected `httpx.AsyncBaseTransport` or narrow transport factory so
tests can use `MockTransport`; production composition later supplies the real
transport. Constructors perform no network and read no environment variable or
credential.

The wrapper owns one long-lived composition/lifespan client and explicit async
close. It creates no per-request or implicit global client. Configuration is
exactly `trust_env=False`, `follow_redirects=False`, `http1=True`, `http2=False`,
mandatory TLS verification, no `verify=False`, no implicit proxy, zero HTTP
retries, and zero token-exchange retries. Timeouts are connect 3 seconds, read 5,
write 5, pool 1, with a 10-second whole-operation deadline. Limits are 10 total
connections, 5 keep-alive connections, and 30-second keep-alive expiry.

## 7. Cookie isolation and bounded response reads

The selected strategy combines **HC1 and HC4**. Every call builds an explicit
raw `httpx.Request` and uses `AsyncClient.send(stream=True)`, bypassing
client-level Cookie merging. A small repository-owned async transport decorator
rejects any outbound `Cookie` header and strips every response `Set-Cookie`
header before the response reaches AsyncClient Cookie extraction. The wrapper
never returns an HTTPX response or raw headers and closes every response in
`finally`.

The shared client jar therefore remains empty without concurrent shared-jar
mutation. Concurrent responses carrying different `Set-Cookie` fields cannot
persist either value or place either value on a later request. No provider
Cookie is returned, persisted, reused, logged, represented, or included in an
error. `cookies={}` alone is explicitly insufficient.

Every request sends `Accept-Encoding: identity`. Only absent or exact
`identity` response `Content-Encoding` is accepted; gzip, deflate, br, zstd,
multiple values, and unknown encodings fail before body read. Reads use
`aiter_raw()` with caps of 64 KiB for discovery, 256 KiB for JWKS, and 64 KiB
for token success or error. Overflow stops reading, closes the response, returns
a value-free failure, and performs no partial JSON parse.

## 8. URI, endpoint-origin, and SSRF contract

Runtime 2A selects **S1**: immutable exact origin allowlisting, TLS hostname
verification, and a separately enforced hosted egress deny for loopback,
private, link-local, and metadata destinations. The application owns exact
origin policy; deployment owns network egress. It makes no DNS-pinning claim.
S2 resolver pinning is not selected. S3, a pre-resolution check followed by an
ordinary URL request, is rejected because DNS rebinding creates a TOCTOU gap.

The configured issuer and every accepted endpoint are at most 2,048 UTF-8 bytes,
absolute HTTPS URIs with an ASCII registered-name host, no IP literal, no
userinfo, no fragment, and no `localhost` or `.local` host. Runtime 2 performs no
direct IDNA conversion. The canonical origin tuple is scheme `https`, lowercase
ASCII DNS host, and effective port; only exact immutable configured origins are
trusted. An explicit nondefault port must be allowlisted. Discovery cannot add
an origin, and no token or JWK can supply an endpoint. Redirects and discovered
unconfigured origins are rejected.

`MockTransport` acceptance proves only application URI/origin policy. It is not
live-provider, DNS-rebinding, hosted-egress, or production SSRF certification.

## 9. Strict JSON authority

One OIDC-specific bounded parser owns discovery, JWKS, token success, OAuth
error, JWT protected-header, and JWT payload JSON. It uses standard-library
`json.loads`, `object_pairs_hook`, `parse_constant`, bounded source-aware
`parse_int`/`parse_float`, and a postwalk for depth, node, member, and exact-type
limits.

Generic ceilings are depth 16, 2,048 total nodes, 128 members per object, 128
members per array, 16 KiB UTF-8 per string, and 128 source characters per
number. Tighter document limits still apply. Invalid UTF-8, BOM, duplicate
names, NaN, positive or negative Infinity, trailing non-whitespace, unexpected
top-level type, overlong numbers, and any bound excess are rejected. Errors are
value-free and do not reveal a member name or body value. `response.json()`,
`jwt.get_unverified_header()`, and an unverified PyJWT payload are never parser
authority.

## 10. Discovery metadata

The well-known URL is the configured issuer with exactly one terminal slash
removed, followed by `/.well-known/openid-configuration`; an issuer path is
retained and the configured issuer is never normalized into an equivalent URI.
The request is GET. A body response requires status 200, `application/json` with
only optional `charset=utf-8`, strict UTF-8, at most 64 KiB, and a top-level
object. Returned `issuer` must byte-for-byte equal the configured issuer.

Required members are `issuer`, `authorization_endpoint`, `token_endpoint`,
`jwks_uri`, `response_types_supported`, `subject_types_supported`, and
`id_token_signing_alg_values_supported`. Response types must contain exact
`code`; subject types must be a nonempty bounded unique array containing only
`public` or `pairwise`; ID-token algorithms must contain exact `RS256`.

Optional `token_endpoint_auth_methods_supported`, when absent, defaults to
`client_secret_basic`; when present it must include that exact value. Optional
`scopes_supported` must include `openid`; optional
`code_challenge_methods_supported` must include `S256`; optional
`claims_supported` is advisory. Unknown bounded members cannot expand origins,
algorithms, authentication methods, scopes, claims, or provider parameters.
All discovered endpoints pass section 8 independently.

## 11. Cache clocks, freshness, validators, and 304

The exact immutable cache record names are `ValidatedOidcDiscoveryMetadata` and
`ValidatedOidcJwks`. Aware UTC wall time interprets HTTP dates and later
NumericDate claims; monotonic time owns cache deadlines, refresh age, and
single-flight waits. A deadline is never based solely on mutable wall time.

Maximum provider-derived TTL is 6 hours. When all explicit freshness is absent,
fallback TTL is 5 minutes. Malformed or duplicated explicit freshness makes the
response uncacheable and immediately revalidated; it does not trigger fallback.
`no-store` is not stored. `no-cache` requires successful revalidation.
`must-revalidate` forbids stale use. `max-age` overrides `Expires`; `Age` reduces
remaining freshness. There is no stale-if-error, post-expiry known-key use, or
background-refresh requirement. V1 has one immutable configured issuer and no
speculative LRU.

Cache-control parsing accepts one decimal or quoted-decimal `max-age` from 0 to
2^31-1. HTTP dates are strict IMF-fixdate. Freshness follows RFC 9111:
`apparent_age=max(0,response_wall-Date)`, response delay is monotonic response
minus request, corrected age value is `Age+delay`, corrected initial age is the
maximum of those values, current age adds monotonic resident time, and remaining
freshness is capped at 6 hours before becoming a monotonic deadline.

ETag is a bounded opaque validator sent only to the original exact URI/origin;
`If-None-Match` is preferred. `Last-Modified` is fallback only when ETag is
absent. Cache-Control is at most 4,096 ASCII bytes; ETag is one syntactically
valid entity-tag at most 1,024 raw bytes; Age is one decimal integer in
0..2^31-1; Date, Expires, and Last-Modified are each one strict IMF-fixdate.
Duplicate singleton cache fields are malformed. A 304 is valid only with an
existing validated representation and an empty body. It merges only
Cache-Control, Age, Date, Expires, ETag, and Last-Modified fields, retains the
prior validated semantic document, and recomputes freshness. A 304 cannot create
a representation.

## 12. Single-flight and concurrency

Discovery and JWKS caches are async-safe and isolated per configured issuer.
Miss/expiry callers share one ordinary refresh; unknown-`kid` callers share at
most one forced JWKS refresh. The shared operation is a cache-owned task awaited
through `asyncio.shield`, so cancelling one waiter does not cancel it. Wrapper
close cancels and awaits owned tasks. Every wait is bounded by the same
10-second operation deadline; exceptions clear flight state.

There is one ordinary refresh and at most one forced unknown-key refresh, no
repeated loop, and no stale use after failure. Different issuers never share
documents, keys, validators, locks, or flights.

## 13. JWKS and RSA policy

JWKS is a strict top-level object with a `keys` array. Body size is at most 256
KiB; the array has 1..16 entries; each JWK has at most 32 members; `kid` is
1..128 ASCII characters; `x5c` has 0..4 entries, each at most 16 KiB.

An accepted RS256 verification key has `kty` exact `RSA`, a bounded nonempty
`kid`, `use` absent or exact `sig`, `key_ops` absent or exactly `["verify"]`,
`alg` absent or exact `RS256`, and canonical unpadded Base64urlUInt `n` and `e`.
Private members `d`, `p`, `q`, `dp`, `dq`, `qi`, and `oth` reject the key set.
`jku`, `x5u`, an embedded-key URL, and certificate URLs are never fetched.
`x5c`, `x5t`, and `x5t#S256` are bounded metadata, not trust anchors.

A duplicate nonempty `kid` makes the entire JWKS unusable. A key without `kid`
is unselectable. Unsupported non-RSA keys are bounded-ignore after counting
toward every JSON/JWKS limit. Modulus encoding is minimal with no leading zero;
the value is positive, odd, and 2,048..8,192 bits. The 8,192-bit ceiling bounds
CPU/memory while covering ordinary 2,048-, 3,072-, 4,096-, and 8,192-bit RSA
keys; it is a local resource policy, not a provider or protocol claim. Exponent
encoding is canonical, and its integer is odd and in 3..2^32-1.

Only after policy validation does Runtime 2B construct a cryptography key with
`RSAPublicNumbers(e, n).public_key()`. Unknown `kid` triggers exactly one forced
refresh. Still unknown after success is `token_validation_failed`; refresh
transport failure is `provider_unavailable`.

## 14. PyJWT dependency and parser authority

Future Runtime 2B adds exactly `PyJWT>=2.13.0,<3`; G17L changes no dependency.
Official metadata showed 2.13.0 published on 2026-05-21, not yanked, with a pure
Python universal wheel, Python 3.12/3.13 support, `py.typed`, and the `crypto`
extra's `cryptography>=3.4.0` compatibility. The official advisory inventory
showed no requirement for a higher floor. Runtime 2 uses no direct `idna`,
PyJWKClient, or PyJWT-owned network.

The selected parser strategy is **J1** because top-level
`jwt.decode_complete` is documented for the pinned major family, whereas the
lower PyJWS surface is under-documented. The repository first canonical-decodes
and strictly parses the exact protected-header and payload bytes, rejecting
duplicates and forbidden shapes. It then passes the same compact token as ASCII
bytes, the already policy-validated cryptography RSA public key, and
`algorithms=["RS256"]` to `jwt.decode_complete`.

Options are `verify_signature=True`, `verify_exp=False`, `verify_iat=False`,
`verify_nbf=False`, `verify_aud=False`, `verify_iss=False`, `verify_sub=False`,
`verify_jti=False`, `enforce_minimum_key_length=True`, and an empty `require`.
No PyJWT audience, issuer, subject, or leeway becomes trust
authority. The returned header and payload are recursively compared to strict
parses with exact types and values, so `True` and `1` differ. Signature bytes
must also match the canonical decoded third segment. Only after signature
success and exact comparison are repository semantic checks applied. J3/J4 and
ordinary Python equality are rejected.

## 15. Compact JWS and protected header

An ID token is at most 32,768 ASCII bytes with exactly three nonempty components
and two periods, no whitespace, and canonical unpadded base64url. Header,
payload, and signature segments are respectively 1..4,096, 1..24,576, and
1..1,366 characters; decoded header JSON is at most 3,072 bytes, payload JSON is
at most 18,432 bytes, and the decoded signature is 1..1,024 bytes. The maximum
component sum is 4,096 + 24,576 + 1,366 + two separators = 30,040 ASCII bytes,
which remains below the unchanged 32,768-byte compact-token cap and carries the
complete 8,192-bit / 1,024-byte RSA signature boundary.

The protected header requires `alg` exact `RS256` and `kid` an exact built-in
1..128-character ASCII string. `typ` is absent or exact `JWT`. `crit`, `b64`,
`jku`, `x5u`, `jwk`, `x5c`, `zip`, `cty`, duplicate members, and any unknown
security-sensitive parameter are rejected. No detached or unencoded payload is
supported; header-selected HS, PS, ES, or `none` is impossible.

Future hostile acceptance owns duplicate `alg`, `kid`, `iss`, `aud`, `exp`, and
`email_verified`; `b64=false`; `crit`; remote or embedded keys; algorithm
confusion; oversized segments; and noncanonical base64url. It must prove fixed
RS256, no network during verification, duplicate rejection before trust, exact
original signing input, and no unnoticed parser differential.

## 16. Issuer, audience, `azp`, and NumericDate

Issuer is exact and byte-for-byte equal to the configured issuer. The immutable
v1 trusted-audience allowlist is exactly `{client_identity}` and is configured
outside the token. `aud` is either an exact built-in string equal to that value
or an exact array of length one containing it. The general parser may bound an
audience array to 1..8 unique exact strings, but this profile rejects every
additional audience. A token can never expand trust. Optional `azp`, including
for the single audience, must be an exact string equal to `client_identity`;
multi-audience tokens are rejected before `azp` can authorize them.

One aware-UTC wall-clock read produces an integer Unix second for the complete
validation. NumericDate values are exact built-in integers in
0..253402300799; booleans, floats, and numeric strings are rejected. `exp` is
required and `now < exp + 60`. `iat` is required and
`now - 300 <= iat <= now + 60`. Optional `nbf` must be at most `now + 60`.

## 17. Subject, email, and ordinary optional claims

OIDC `sub` is an exact built-in string, case-sensitive, 1..255 ASCII
characters, with no NUL, C0, C1, or DEL controls, normalization, trimming, or
case folding. Non-ASCII or longer input is `token_validation_failed`. This
later exact protocol rule supersedes a prior descriptive 1..512-Unicode
candidate; broader PostgreSQL capacity does not weaken it.

Runtime 2B selects **E2**, a broader Unicode pre-normalization raw-email
envelope for Runtime 4. The value is an exact built-in string with 1..254 total
UTF-8 bytes, exactly one ASCII `@`, nonempty local/domain parts, local part at
most 64 raw UTF-8 bytes, and domain at most 253 raw UTF-8 bytes. It rejects NUL,
C0, C1, DEL, surrogates, every Unicode whitespace character, and leading or
trailing whitespace. It performs no normalization or IDNA conversion and does
not claim full RFC addr-spec validation. `email_verified` is exact built-in bool
and exactly `True`. Email is private evidence, never the stable identity key.

Optional `auth_time` is an exact nonnegative integer, bool rejected, no later
than `now + 60`, and is not retained. Optional `amr` is a unique array of 1..8
exact nonempty ASCII strings, each at most 64 characters and without controls;
it is not retained and ordinary flow infers no MFA. Unknown claims are
bounded-ignore only after strict parse and cannot change trust.

## 18. N2 staged identity and projections

Runtime 2B selects **N2**. It validates signature, issuer, audience/`azp`, time,
subject, raw email, `email_verified`, and nonce shape, then returns only a
private **signature-verified and claim-valid** projection. Its exact record is
`OidcValidatedIdTokenClaims`, with fields `issuer`, `subject`, `verified_email`,
and `nonce`. The nonce is an exact canonical unpadded base64url string of 43
ASCII characters; Runtime 2 does not receive transaction HMAC keys or an
expected digest.

Runtime 3 later strict-decodes nonce to 32 bytes, selects the K2 bundle recovered
from the transaction Cookie, derives the nonce digest, and constant-time
compares it with the consumed AuthDB-1 `nonce_digest`. Only then is the private
`OidcTransactionBoundIdentity` transaction-bound. Runtime 4 later applies NFC
local-part handling plus its frozen UTS46/IDNA domain/collision policy and makes
the value safe for authentication handoff. Identity completion therefore occurs
only after Runtime 4, not in Runtime 2.

Both records are direct-module-only, frozen, slotted, repr-suppressed,
nonserializable, and exact-type validated. They never contain a raw ID/access/
refresh token, authorization code, JWK, signature, client secret, provider body,
or HTTP response. Ordinary `auth_time` and `amr` are checked but not retained.
Operator step-up remains a separate forced-reauthentication, fresh-`auth_time`,
operator-binding, audited profile. The October 10 user-approved
[G16E section 20 amendment](phase_6g_g16e_transaction_scoped_ownership_context_database_role_grant_pre_auth_resolution.md#20-operatoradmin-and-backuprestore-paths)
removes mandatory `mfa` evidence for the current management centre. Its bounded,
validated optional AMR projection may pass through the private signed-claim and
nonce-bound records; it is not a role or authorization requirement and is not
persisted as raw provider material. Historical Runtime 2B projection limits above
retain their original acceptance scope. Fresh `auth_time`, exact challenge,
identity/session/grant binding and audit remain required.

## 19. `at_hash` and `c_hash`

Runtime 2B selects **X1: validate if present**. Each claim is an exact built-in
canonical unpadded base64url string of 22 ASCII characters. For RS256, it hashes
the exact ASCII access token or authorization code with SHA-256, takes the
left-most 128 bits, base64url-encodes without padding, and compares in constant
time. A present mismatch or invalid form is `token_validation_failed`. Neither
claim is retained. Absence is lawful for a token-endpoint code-flow ID token
unless a later provider profile explicitly requires it.

## 20. Authorization adaptation and ordering

Runtime 2A selects **A2**, a direct-module-only typed standard authorization
redirect intent. It contains the validated authorization endpoint and exact
ordered parameter tuples: `response_type`, `client_id`, `redirect_uri`,
`scope`, `state`, `nonce`, `code_challenge`, and `code_challenge_method`.
Values come only from immutable configuration and the Runtime-1 intent.

An endpoint query may preserve at most eight unique, strictly form-decoded,
nonreserved provider pairs. Duplicate names, malformed encoding, or any
conflict with the eight reserved standard names rejects adaptation. The final
pair count is at most 16 and the encoded URI at most 4,096 ASCII characters. No
caller supplies arbitrary pairs. Runtime 2A creates no 303, `Location`, browser
response, or transaction `Set-Cookie`; the BFF owns final encoding and headers.

Future BFF order is validated discovery/cache preflight, Runtime-1 initiation
and AuthDB-1 creation, pure standard adaptation, bounded Auth0 adaptation,
transaction-Cookie serialization, then 303. This is discovery-before-initiation.
Prewarming is optional. A later adaptation/response failure delivers no Cookie
or redirect; the attempt is an orphan owned by existing eight-minute expiry and
cleanup, with no reconstruction or automatic retry.

## 21. Confidential token exchange

Runtime 2B selects **C1**, closed `client_secret_basic`. The private credential
is frozen, slotted, repr-suppressed, nonserializable, exact-typed, and supplied
only by trusted composition. Client ID and secret are independently encoded as
`application/x-www-form-urlencoded`, joined by one colon, UTF-8 encoded, then
standard Base64 encoded for `Authorization: Basic <value>`. Raw unencoded values
are never joined; the BFF does not construct this header.

Exactly one POST goes to the validated token endpoint with
`Content-Type: application/x-www-form-urlencoded`, `Accept: application/json`,
and `Accept-Encoding: identity`. Form fields, in order, are
`grant_type=authorization_code`, `code`, `redirect_uri`, and `code_verifier`.
The secret is absent from the form. Redirect and retry counts are zero, and all
provider network is outside database transactions. Timeout or response loss may
mean code consumption; recovery requires a new authorization attempt.

Authorization code is 1..4,096 ASCII NQCHAR and private. Success requires an
access token of 1..8,192 ASCII NQCHAR, token type exact built-in string at most
32 characters and case-insensitively `Bearer`, and an ID token satisfying the
32,768-byte compact cap. Optional refresh token is 1..8,192 ASCII NQCHAR.
Optional `expires_in` is exact int 0..2^31-1, bool rejected. Optional `scope` is
at most 2,048 ASCII characters and a valid space-delimited set of nonempty
unique OAuth scope tokens.

## 22. Token success, OAuth error, and disposal

Token responses use strict JSON and a 64 KiB cap. Success and OAuth error shapes
are mutually exclusive. OAuth error requires a bounded exact `error`; optional
`error_description` is bounded private text and optional `error_uri` is bounded
HTTPS. Provider text never becomes public or logged.

| HTTP outcome | Private result |
| --- | --- |
| 200 with exact success shape | Continue validation; `available` only after all checks |
| 200 malformed, 1xx, or other 2xx | `token_validation_failed` |
| 400 with valid `invalid_client` OAuth error | `configuration_unavailable` |
| 400 with another valid OAuth error, including `invalid_grant` | `provider_rejected` |
| 400 malformed error | `token_validation_failed` |
| 401 | `configuration_unavailable` |
| 408, 429, or 5xx | `provider_unavailable` |
| 3xx, 404, or 405 | `configuration_unavailable` |
| Other 4xx | `provider_rejected` |

Access and refresh tokens live only long enough for shape checks and applicable
`at_hash` validation, then are discarded. They are never persisted, returned,
logged, audited, telemetered, placed in repr/errors, sent to UserInfo, or used in
a refresh flow. `offline_access` is not requested.

## 23. UserInfo and Auth0 extension boundary

UserInfo is excluded: required identity evidence is in the ID token, access
tokens need not be retained, and another provider request/sub-comparison/scope
surface is avoided. Future use requires a new exact contract.

The selected Auth0 direction is **P1**: a controlled Post-Login Action emits a
signed, namespaced, versioned custom claim containing connection/method evidence.
Runtime 2B provides one injected provider-neutral pure
`OidcProviderClaimPolicy` validator. It is called only after signature and all
standard claims validate, receives the strict deep-frozen payload, and returns
only pass/fail. It cannot change issuer, audience, algorithm, subject, email,
nonce, or time policy; no raw extension map survives in the four-field standard
projection.

A later Auth0 adapter owns the exact namespace, claim name, versioned schema,
and allowed connection values. This document does not invent those values.
Inference from a `sub` prefix, UserInfo, Management API, or omission of evidence
is rejected. Provider-neutral code contains no Auth0 namespace or connection
name. The BFF alone owns raw request/query/Cookie parsing, final URI encoding,
303/`Location`, and `Set-Cookie` attributes; it owns no cryptographic or claim
trust decision.

## 24. Failure taxonomy and privacy

The closed private outcome family is `available`, `provider_unavailable`,
`provider_rejected`, `token_validation_failed`, and
`configuration_unavailable`.

- DNS/connect/TLS/pool/read/write timeout, 408/429/5xx, or forced-refresh
  transport failure is `provider_unavailable`.
- Redirect, wrong content type, prohibited encoding, overflow, failed cache
  revalidation, discovery issuer mismatch, endpoint-origin failure, malformed
  discovery/JWKS, duplicate key ID, invalid JWK policy, 401/404/405, or invalid
  client configuration is `configuration_unavailable`.
- A valid OAuth rejection, including `invalid_grant`, is `provider_rejected`;
  raw provider text is discarded.
- Invalid UTF-8/JSON in token/JWT material, malformed token error/success,
  unknown key after one successful refresh, compact/signature/parser mismatch,
  issuer/audience/`azp`/time/subject/email/nonce/hash failure, or missing required
  token members is `token_validation_failed`.
- Only a fully validated staged projection returns `available`.

Runtime 2 performs zero AuthDB calls, UoWs, PostgreSQL operations, audits,
application logs, or telemetry emissions. Results expose no endpoint, issuer,
key ID, claim name, provider error text, token, secret, or response value.
Runtime 3 later maps private outcomes to existing AuthDB-1 failure categories.

## 25. Exact future Runtime-2A allowlist

Runtime 2A is an exact 11-created-path candidate with no modified path and no
dependency change:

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

`oidc_provider.py` is the direct-module façade after 2A. Unit owners cover strict
JSON; wrapper construction/lifecycle; proxy/TLS/redirect/Cookie behavior;
encoding and caps; discovery/issuer/metadata/origin; cache/304/single-flight;
JWKS/key policy/unknown-key refresh; authorization adaptation; `BaseException`;
privacy; and package-root absence. The integration owner exercises complete
discovery/JWKS/cache/adaptation with injected `MockTransport` and zero external
network.

## 26. Exact future Runtime-2B allowlist

Runtime 2B is an exact six-path candidate. Created paths are:

```text
backend/src/game_market_intel/authentication/oidc_jwt.py
backend/tests/unit/test_oidc_jwt.py
backend/tests/integration/test_oidc_protocol_adapter.py
```

Modified paths are:

```text
backend/pyproject.toml
backend/src/game_market_intel/authentication/oidc_provider.py
backend/tests/unit/test_oidc_provider.py
```

The dependency path adds only `PyJWT>=2.13.0,<3`. The extended provider façade
owns exchange and staged output; `oidc_jwt.py` owns compact/JWK/signature/claim
mechanics. Unit owners cover dependency/fixed algorithm, parser authority,
compact/header/JWK/signature, audience/`azp`, time, subject/email, optional
claims, hashes, Basic/form exchange, response/disposal, N2, failures,
`BaseException`, privacy, and package-root absence. The integration owner uses
`MockTransport` and a synthetic ephemeral RSA key to exercise token exchange,
JWKS, JWT, and staged claims with zero external network.

Both slices protect `authentication/__init__.py`, `oidc_transaction.py`,
`oidc_initiation.py`, every SessionSvc module, all five export owners,
`storage/**`, `alembic/**`, configuration and Environment files, API, frontend,
and WebExtension. An implementation need to change `oidc_transaction.py` would
be an N2 boundary contradiction and a stop, not silent expansion.

## 27. Fixture, package, and acceptance boundaries

Tests generate ephemeral RSA private keys and derive synthetic public JWKS.
Small JSON cases use bounded in-module builders/constants. No broad fixture tree,
checked-in private key, real Auth0 tenant, real issuer/client/email/token/secret,
or reusable bearer snapshot is approved.

`game_market_intel.authentication.__all__` remains exactly 28 names. Runtime-2
records, services, caches, credentials, claims, and intents remain
direct-module-only. The five existing complete ordered-equality owners remain
unchanged, and Runtime-2 tests may assert only their own package-root absence;
they must not add a sixth full owner.

Neither slice needs real PostgreSQL, an AuthDB UoW, or live Auth0 acceptance.
Mock transport does not certify DNS rebinding, egress, or production SSRF.

## 28. Complete unresolved v1.0 inventory

“Minimum” means necessary for the selected v1.0 promise; “conditional” remains
subject to the named external or product decision; “preferred” improves the
selected promise without being its current critical path; “post-v1.0” is not a
v1.0 prerequisite.

| Issue | Current status | Governing authority | Hard dependencies | Class | Next decision | Required acceptance evidence | Can proceed in parallel? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Runtime 2A | Exact-planned, unapproved, unimplemented | G17L | G17K, official protocol/HTTP contracts | Minimum | Separately approve G17M | Unit plus zero-network metadata integration and privacy checks | Yes, after G17L |
| Runtime 2B | Exact-planned, unapproved, unimplemented | G17L | Accepted 2A, PyJWT floor | Minimum | Separately approve G17N after 2A | Unit plus synthetic-RSA zero-network protocol integration | No, not before 2A |
| Runtime 3 callback | Descriptive, unimplemented | G17J/G17L | Runtime 2B, AuthDB-1, Runtime 1 | Minimum | Freeze callback/consume/failure contract | Replay, orphan, error, commit/close, and privacy acceptance | After 2B |
| Nonce binding | N2 owner frozen, unimplemented | G17L | Runtime 3, K2 bundle, consumed attempt | Minimum | Include exact Runtime-3 compare contract | Digest parity, constant-time mismatch, wrong-bundle, replay tests | After 2B |
| Runtime 4 email normalization/handoff | Descriptive E2 input, unimplemented | G16H/G17L | Transaction-bound identity, AuthDB-2 | Minimum | Freeze NFC/UTS46/IDNA/collision and handoff | Unicode/collision/activation/sign-in/session integration | After Runtime 3 |
| Auth0 custom connection evidence | P1 direction; exact schema deferred | G16H/G17L | Standard claim validation and Auth0 Action design | Minimum | Freeze namespace/schema/allowed values | Synthetic signed-claim cases and provider-config review | Yes, planning after G17L |
| Auth0 adapter/provisioning/live acceptance | Selected provider, not configured | G15/G16H/G17L | Completed Runtime 2-4 contracts | Minimum | Separately approve adapter and tenant work | Official config read-back, safe live happy/hostile cases, key rotation | Planning yes; implementation later |
| FastAPI BFF | Unimplemented | G16H/G17L | Runtime 1-4, Auth0 adapter, Cookie/CSRF policy | Minimum | Freeze exact routes, headers, Cookie, CSRF sequencing | Route, browser transport, failure, security, accessibility tests | After protocol contracts |
| React account/session UX | Unimplemented | G15/G16H | BFF and SessionSvc | Minimum | Freeze UX states and accessibility | Browser flows, accessibility, no-oracle and recovery acceptance | After BFF contract |
| AuthDB-4A | Planning track not approved | G16H/G17J | Operator scope decision | Conditional | Decompose operator-role foundation | Real PostgreSQL cross-user/role acceptance | Yes |
| AuthDB-4B | Not planned exactly | Future AuthDB-4 authority | AuthDB-4A | Conditional | Freeze operator step-up persistence | Function-only/RLS/replay evidence | After 4A |
| AuthDB-4C | Not planned exactly | Future AuthDB-4 authority | 4A/4B and OIDC primitives | Conditional | Freeze forced reauth/MFA binding | Fresh `auth_time`, exact `amr`, role binding, audit | In parallel after prerequisites |
| AuthDB-4D | Not planned exactly | Future AuthDB-4 authority | Owned-domain inventory | Conditional | Freeze operator mutation/audit surface | Cross-domain authorization and immutable audit evidence | After ownership inventory |
| AuthDB-4E | Not planned exactly | Future AuthDB-4 authority | 4A-4D | Conditional | Freeze recovery and lifecycle closure | Downgrade/re-upgrade, pool, concurrency, recovery | After 4A-4D |
| Report History PostgreSQL | Filesystem-backed | G16A/G15 | Account ownership and canonical artifact model | Minimum | Approve repository/UoW migration slice | Parity, RLS, lineage, restart, migration evidence | Yes |
| Project Records PostgreSQL | Filesystem-backed | G16A/G15 | Account ownership and canonical records | Minimum | Approve repository/UoW migration slice | Parity, RLS, continuity, restart, migration evidence | Yes |
| Usage/cost/quota | Not implemented | G15 | Account ownership and provider accounting | Minimum | Freeze metrics, limits, and enforcement owner | Deterministic accounting, concurrency, no-oracle tests | Yes |
| Abuse/rate limiting | Architecture direction only | G16H/G15 | BFF identity and hosted topology | Minimum | Freeze dimensions, thresholds, and failure behavior | Load, bypass, fairness, privacy, recovery evidence | Yes, planning |
| Filesystem migration | Not started | G16A/G15 | Report and Project PostgreSQL | Minimum | Freeze resumable exact migration | Backup, idempotence, reconciliation, rollback/read-back | Planning yes; runtime later |
| Account export | Not implemented | G16H/G15 | All owned-domain PostgreSQL stores | Minimum | Freeze scope, format, privacy, expiry | Complete-domain fixtures, authorization, deletion, audit | Planning yes |
| Cross-domain deletion | Not implemented | G16H/G15 | Every owned domain and retention rules | Minimum | Freeze dependency graph and tombstone policy | Transaction/retry/partial-failure/retention acceptance | Planning yes |
| Backup/restore/PITR | Not implemented | G15/G16A | Hosted PostgreSQL and deployment | Minimum | Select service and measurable RPO/RTO | Restore drill, PITR drill, integrity and ownership checks | Planning yes |
| OpenCritic | Conditional source, unimplemented | G15 | Method/license/access decision | Conditional | Decide admissible method | Source-specific quality, provenance, cost, legal acceptance | Yes |
| IsThereAnyDeal | Conditional source, unimplemented | G15 | Method/license/access decision | Conditional | Decide admissible method | Source-specific quality, provenance, cost, legal acceptance | Yes |
| Gamalytic | Conditional source, unimplemented | G15 | Method/license/access decision | Conditional | Decide admissible method | Source-specific quality, provenance, cost, legal acceptance | Yes |
| Hosting/deployment/secrets/observability/recovery | Architecture target, not composed | G15/G16H | Auth, PostgreSQL, sources, operational choices | Minimum | Freeze deploy topology and runbooks | Deploy, secret rotation, telemetry privacy, rollback/recovery drills | Planning yes |
| Hosted WebExtension decision | Local loopback extension only | G15 | Hosted BFF and threat model | Preferred | Choose omit, retain, or redesign | Origin/auth/update/privacy/browser acceptance | Yes, decision work |
| Gate 2 | Mandatory, unapproved, not started | G15 and milestone history | Formative-ready integrated product | Minimum | Approve participant plan | At least 3 non-developers and 4 games across participants | No, after readiness |
| Gate 3 | Future | G15 | Gate 2 findings and integrated runtime | Minimum | Freeze technical/security/accessibility/recovery matrix | Passing matrix and resolved blockers | After Gate 2 |
| Gate 4 | Explicit public/private decision pending | G15 | Gate 3 and repository-risk review | Minimum | Choose public or private | Decision record and secret/license/history audit | After Gate 3 |
| Gate 5 | Blocked | G15 | Gates 2-4 and release readiness | Minimum | Define launch acceptance when unblocked | End-to-end product/ops evidence | No |
| Gate 6 | No approved action | G15 | Gate 5 and executable Release contract | Post-v1.0 until approved | Supply exact tag/Release contract | Native and GitHub release read-back | No |

## 29. Roadmap and Gate preservation

The sequential path is:

```text
OIDC Runtime 1 implemented/accepted/uncomposed
→ G17L Runtime-2A/2B exact contract freeze
→ future G17M Runtime 2A
→ future G17N Runtime 2B
→ Runtime 3 callback/consume/unseal/nonce binding
→ Runtime 4 normalization/identity resolution/activation/sign-in/session handoff
→ Auth0 adapter/configuration/Action/live acceptance
→ FastAPI BFF
→ React account/session UX
```

AuthDB-4, Report History PostgreSQL, Project Records PostgreSQL,
usage/cost/quota/abuse, selected-source method work, and hosted-operations
planning may proceed in parallel under separate approval. Late convergence still
requires OIDC + Auth0 + SessionSvc/AuthDB + keys/config; Report/Project
PostgreSQL + filesystem migration; AuthDB-4 + every owned domain; at least one
accepted selected source; and deployment + backup/restore/PITR. Only then does
internal formative testing lead through Gates 2, 3, 4, 5, and 6.

Gate 1 remains Mixed/Narrow, accepted with retained bounded limitations and
Closed. Private G14 evidence remains repository-external, private, unaccessed,
and retained until v1.0 publication. Gate 2 remains mandatory, unapproved, and
not started, requiring at least three non-developer participants and at least
four games across them. Gate 3 remains future technical/security/accessibility/
recovery acceptance. Gate 4 remains an explicit public-or-private repository
decision. Gate 5 remains blocked. Gate 6 has no approved action.

## 30. Documentation material and verification boundary

The smallest material allowlist is exactly:

```text
AGENTS.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g17j_oidc_core_first_runtime_contract_freeze.md
docs/phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md
```

The new repository-relative path is exactly 59 ASCII characters and its filename
component exactly 54. G16H/G17J receive only bounded later-authority sections;
their historical decision-time text is not rewritten. Public/runtime overview
documents do not change because shipped behavior does not change.

Docs-only acceptance owns exact allowlist and status; complete diff;
`git diff --check`; strict UTF-8 without BOM; LF and final newline; zero trailing
whitespace; heading hierarchy; balanced fences; tables; Mermaid where present;
relative links; official-link classification, retrieval date, and claim/source
mapping; current/future, Runtime-2A/2B, subject/audience, Cookie, SSRF/DNS,
parser, hash, and path consistency; package-export preservation; placeholder and
secret/private-path scan; binary/mode/rename/delete review; and staged/worktree
blob equality.

Automatic Setup, Python, pip, Ruff, mypy, pytest, Alembic, PostgreSQL, Docker,
CLI, frontend, WebExtension, browser/real Chrome, provider/Auth0/OIDC requests,
native download, and Gate 2 are omitted and not passed.

## 31. Hard non-goals

G17L creates none of the six future `oidc_*.py` modules and no test, dependency,
configuration, migration, API, frontend, or WebExtension artifact. It does not
add PyJWT or idna; hydrate dependencies; perform HTTP, discovery, JWKS, caching,
authorization adaptation, token exchange, JWT validation, nonce binding, or
email normalization; consume/fail AuthDB-1 or hand off to AuthDB-2; create an
Auth0 Action/tenant/application; build BFF/Cookie/header/React behavior; start
AuthDB-4, Report/Project PostgreSQL, filesystem migration, a selected-source
runtime, deployment, Gate 2, a tag, or a Release.

The slice reads no `.env`, credential, database URL, client secret, secret key,
real Cookie, provider token, Auth0 dashboard, or private G14 evidence.

## 32. Exact next eligible action

**Phase 6G-G17M — Provider-Neutral OIDC Strict HTTP, Discovery, JWKS Cache, and
Authorization Adaptation Runtime Foundation may become eligible for separate
review and approval.**

G17N Runtime 2B remains reserved but is not approved. Runtime 3 and Runtime 4
remain downstream. Auth0 adapter planning may proceed under a separate approval
after G17L. AuthDB-4, Report/Project PostgreSQL, selected-source method, and
hosted-operations planning may proceed in parallel under separate approvals.
G17L neither generates a G17M implementation prompt nor starts G17M or G17N.

## 33. Later G17M Runtime-2A implementation relationship

[G17M](phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md) later
receives separate approval and implements this document's exact Runtime-2A
slice. Strict JSON, the H2 HTTP lifecycle, HC1+HC4 Cookie isolation, S1 exact
origins, discovery/JWKS validation and caching, validator/304/single-flight
rules, bounded RSA selection with unknown-key refresh, A2 typed authorization
adaptation, and the provider façade are accepted without a dependency change.
The runtime is uncomposed, not user-facing, and network-capable only when
explicitly composed; mandatory acceptance uses MockTransport only and makes zero
live provider requests. G17N Runtime 2B remains exactly planned here but
unimplemented and separately approved. Runtime 3 callback, Runtime 4 handoff,
Auth0 provisioning, BFF transport, and the shipped filesystem-backed 30/30
application remain unchanged.

## 34. Later G17N Runtime-2B implementation relationship

[G17N](phase_6g_g17n_oidc_token_validation_runtime_foundation.md) later
receives separate approval and implements this document's exact Runtime-2B
slice. The implementation preserves C1 `client_secret_basic`, J1 strict parser
authority plus one PyJWT `decode_complete` differential, fixed RS256, the exact
trusted audience, 255-ASCII subject, E2 raw verified email, N2 nonce staging,
X1 optional hash validation, and P1 pure provider-policy seam. It reuses the
single G17M HTTP/cache lifecycle and captured metadata, remains uncomposed and
not user-facing, and passes zero-live-network MockTransport/ephemeral-RSA
acceptance. Runtime 3 callback consume and nonce-digest binding, Runtime 4 account
handoff, Auth0 provisioning, BFF/Cookie transport, and the shipped filesystem-
backed 30/30 application remain unchanged.

## 35. Later G17N.1 Runtime-2B correction relationship

[G17N.1](phase_6g_g17n_1_oidc_runtime_2b_rsa_signature_wire_and_repository_authority_identity.md)
later receives separate approval and corrects one inconsistent Runtime-2B wire
bound. The original 1,024-character / 768-byte signature bound admitted JWK
metadata through 8,192 bits but could represent signatures only through 6,144
bits. G17N.1 supersedes only that bound with 1..1,366 encoded characters and
1..1,024 decoded bytes, so the existing 2,048..8,192-bit admission is
representable through the production compact parser.

The correction preserves the 32,768-byte total compact cap, canonical strict
parsing, RS256-only algorithm policy, JWK admission range, claims, dependency,
provider, and application boundaries. It adds no Runtime 3, provider capability,
route, or user-facing behavior. Historical Git retains the original wording;
this section records the later correction rather than silently reinterpreting
G17L.

## 36. Later G17O Runtime-3 relationship

[G17O](phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md) later
closes G17N.1 as Pass and freezes the downstream Runtime-3 contract. Runtime 3
consumes/commits/closes before one optional Runtime-2 exchange, maps all five
Runtime-2 outcomes under F1, and performs N2 transaction binding by decoding the
validated nonce and comparing its digest with the AuthDB-1 projection using the
same K2 bundle selected at callback start. Runtime 2 remains claim-valid rather
than transaction-bound and is unchanged.

The provider-error branch performs zero exchange, T1 directs Cookie clearing on
every terminal result, and success produces private raw-email handoff material
for a later Runtime 4. G17O changes no Runtime-2 source, dependency, execution
evidence, provider capability, or current application behavior. G17P is
reserved but not approved or implemented.

## 37. Later G17P Runtime-3 implementation relationship

[G17P](phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md) later
implements and accepts the Runtime-3 caller. After exact AuthDB-1 consume commit
and UoW close, and after one PKCE unseal, it calls the unchanged Runtime-2
adapter exactly once at most. F1 maps configuration unavailable to the existing
provider-unavailable category; N2 uses the same K2 nonce key to bind available
claims. G17P does not change G17L or G17N/G17N.1 source or execution evidence,
and adds no retry, UserInfo, live provider, BFF, route, Cookie, or application
composition.

## 38. Later G17T Auth0 profile relationship

[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later selects P1: one thin Auth0 profile reuses this contract's current generic
discovery, authorization, confidential token exchange, JWKS, RS256, and provider
claim-policy seams. It adds no parallel Auth0 HTTP/JWT stack, SDK, Authlib
dependency, UserInfo, refresh-token path, new public outcome, or generic-source
modification. G17U is reserved for exactly one new direct module plus its unit
and MockTransport owners; it and all tenant/BFF work remain unapproved.
