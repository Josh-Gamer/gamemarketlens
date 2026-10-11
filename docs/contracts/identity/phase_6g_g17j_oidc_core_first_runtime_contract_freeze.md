# Phase 6G-G17J — Provider-Neutral OIDC Core Decomposition, Transaction-Key Rotation Alignment, Dependency Strategy, and Exact First Runtime Contract Freeze

## 1. Purpose, status, and classification

Phase 6G-G17J is **Closed** as a documentation-only and planning-only authority.
It closes G17I as Pass, selects the provider-neutral OIDC Core decomposition,
selects the dependency strategy, resolves the transaction-HMAC rotation
contradiction left by G16H's decision-time contract, and freezes exactly one
future first runtime capability. It does not approve or implement that runtime.

This phase is exactly:

- docs-only and planning-only;
- an authentication/OIDC security exact-contract freeze;
- a dependency-strategy decision without dependency installation;
- a transaction-key-rotation alignment without key creation or rotation; and
- a future source, test, dependency, and acceptance boundary.

It implements no Python runtime, dependency, migration, provider request, Auth0
configuration, BFF composition, Cookie serialization, frontend behavior, or
current application edge. The next runtime phase name is reserved, not approved.

## 2. Starting repository authority

The authoritative starting pushed `main` is:

| Field | Exact value |
| --- | --- |
| commit | `4fa2ae825a66d7e74ba8727603ff06addec48118` |
| title | `docs: record Phase 6G-G17I push status` |
| tree | `924068094b2ed6d8e24f391ea877e6bb736765d4` |
| sole parent | `273c6c9e2b05f73a0c6bf6ab5c9872f7149e5fbc` |

Native fetch, local `main`, `origin/main`, direct remote `main`, and an
independent GitHub read agreed at that commit before the task worktree was
created. Ahead/behind was `0/0`; all registered worktrees were clean,
operation-free, and neither locked nor prunable. The G17J document, local and
remote G17J branch, associated pull request, intended runtime paths, and unknown
parallel G17J/OIDC work were absent. The isolated task branch started directly
at the commit above with ahead/behind `0/0`.

The fixed v0.9 authority was also unchanged:

| Field | Exact value |
| --- | --- |
| annotated tag | `v0.9-provider-neutral-game-research` |
| tag object | `3146118e5184a0ed50e0f26ab17e54443a47faa1` |
| peeled target | `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005` |
| GitHub Release ID | `370723421` |
| title | `v0.9 — Provider-Neutral Game Research` |
| state | published, not prerelease, latest |
| custom assets | `0` |

G17J does not move or recreate that tag and does not change the Release.

## 3. G17I closure

The independent G17J review closes G17I with this exact verdict:

| Question | Verdict |
| --- | --- |
| G17I closure | **Pass** |
| correction required | **No** |
| hardening required | **No** |
| hidden blocking contradiction | **No** |

The review confirmed the G17I material/status identity, the 29-path material
scope with 3,572 additions and 5 deletions, the two-path status scope with 231
additions and no deletions, the exact 28-name authentication package surface,
the five package-export owners, three result matrices, one private guard-material
call, the temporal prerequisite, lock-before-UUID ordering, target-current
rejection before lock/UUID, generic unavailable/no-oracle behavior, operation-specific
post-commit handling, success only after close, and zero retry/provider/network/
service-owned audit/log behavior.

The following results remain **historical G17I execution evidence, not
independently rerun in G17J**: Ruff over 289 files, mypy over 268 files, 1,013
focused tests, 674 revocation/guard/export tests, 3,575 clean full-suite tests,
3,575 hostile-environment full-suite tests, zero mandatory PostgreSQL-foundation
skips, and zero mandatory SessionSvc-integration skips. G17J runs no Python gate.

This closure is not a correction to G17I. The HMAC-rotation alignment in this
document corrects a separate G16H planning ambiguity.

## 4. Current product and authentication inventory

### 4.1 Shipped application

The current shipped application remains a local Python modular monolith with
local FastAPI, React, the optional loopback unpacked Chrome/Edge WebExtension,
filesystem Automatic Report History, filesystem Project Records, and a
browser-local Manual Intake draft. Its inventory remains exactly 30 FastAPI
method/path operations and 30 health capabilities.

It has no browser authentication, authentication Cookie, OIDC transaction
Cookie, authorization-initiation route, callback route, Auth0 composition,
provider logout, PostgreSQL startup composition, or PostgreSQL-backed report or
project persistence.

### 4.2 Implemented, accepted, and uncomposed foundations

| Foundation | Current status |
| --- | --- |
| AuthDB-1 | attempt create, consume, terminal failure recording, and cleanup implemented and accepted; uncomposed |
| AuthDB-2A/2B | verified absent-binding activation and existing-binding sign-in/session issuance implemented and accepted; uncomposed |
| AuthDB-3A/3B/3C | proof/touch, rotation, and revocation persistence implemented and accepted; uncomposed |
| SessionSvc-1/2A/2B/3A/3B/3C | current-session proof, CSRF bootstrap, mutation guard, inventory, rotation, and revocation implemented and accepted; uncomposed |

AuthDB-1 persists only digests, the sealed verifier and its key ID, safe attempt
metadata, and audit rows. It exposes one create operation, one terminal consume
operation, one terminal failure operation, and bounded cleanup; no provider
network or account/session mutation belongs to that transaction family.

AuthDB-2 currently provides the database mutations needed for verified absent-
binding activation and existing-binding sign-in, including current hard-cap and
stable eviction behavior. None of those foundations is reachable from the
current application.

### 4.3 Descriptive and unimplemented

The provider-neutral OIDC Core is architecture-selected but unimplemented and
not user-facing. The Auth0 Customer Identity Cloud adapter remains a selected
direction but is unconfigured and unimplemented. The FastAPI BFF remains
unimplemented.

The selected target remains **Bounded Hosted Research Workspace v1.0** under
**Model H — Privately Hosted Individual-Account v1.0**: public verified-email
self-registration, private owner-isolated workspaces, Auth0, a FastAPI BFF,
opaque application sessions, session-bound CSRF, and PostgreSQL primary
persistence. This is a target, not shipped capability.

### 4.4 Current dependency facts

The backend manifest currently has `httpx>=0.28,<1`. It has no direct
`cryptography`, `PyJWT`, `Authlib`, `joserfc`, or `python-jose` dependency. No
backend Python lockfile exists. The JavaScript package lockfiles do not supply a
Python OIDC dependency. Current configuration and `.env.example` expose no OIDC
runtime configuration.

## 5. Official-source review

All external facts below were retrieved on **2026-09-03** from official primary
sources. This date is evidence time, not an instruction to install anything.

| Authority | Fact used by G17J |
| --- | --- |
| [cryptography PyPI](https://pypi.org/project/cryptography/) | stable `50.0.1`; Python `>=3.9` except 3.9.0/3.9.1; Python 3.12 and 3.13 classifiers; Apache-2.0 OR BSD-3-Clause; CPython runtime dependency `cffi>=2.0.0` |
| [cryptography changelog](https://cryptography.io/en/latest/changelog/) | `50.0.1` is the current stable family; `50.0.0` contains the relevant CVE-2026-69247 fix; `51.0.0` is unreleased |
| [cryptography installation](https://cryptography.io/en/latest/installation/) | supported 64-bit Windows wheels bundle the required native cryptographic libraries; 32-bit Windows is no longer supported in the selected family |
| [cryptography source tree](https://github.com/pyca/cryptography/tree/50.0.1/src/cryptography) | distribution contains the PEP 561 `py.typed` marker |
| [cryptography advisories](https://github.com/pyca/cryptography/security/advisories) | relevant published advisories reviewed; floors at 46.0.7, 49.0, and 50.0.0 are below selected `50.0.1` |
| [PyJWT PyPI](https://pypi.org/project/PyJWT/) | stable `2.13.0`; Python `>=3.9`; Python 3.12 and 3.13 classifiers; MIT; pure-Python wheel; `typing_extensions` only below Python 3.11 and `cryptography>=3.4.0` for the optional crypto extra |
| [PyJWT changelog](https://pyjwt.readthedocs.io/en/stable/changelog.html) | `2.13.0` contains the current JWK/algorithm-confusion, URI, and unencoded-payload security fixes |
| [PyJWT installation](https://pyjwt.readthedocs.io/en/stable/installation.html) | asymmetric algorithms require `cryptography`; GMI will express both later direct dependencies instead of relying on an extra to hide ownership |
| [PyJWT source tree](https://github.com/jpadilla/pyjwt/tree/2.13.0/jwt) | distribution contains the PEP 561 `py.typed` marker |
| [PyJWT advisories](https://github.com/jpadilla/pyjwt/security/advisories) | relevant 2.13.0-patched JWK/algorithm-confusion and denial-of-service advisories reviewed |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) | issuer, audience, nonce, signature, and ID-token validation authority |
| [OpenID Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html) | discovery issuer and endpoint metadata authority |
| [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) | 43-character base64url verifier and `S256` challenge authority |
| [RFC 7515](https://www.rfc-editor.org/rfc/rfc7515) and [RFC 7517](https://www.rfc-editor.org/rfc/rfc7517) | JWS and JWK protocol authority |
| [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725) | caller-configured algorithm policy; never trust token-header algorithm selection |
| [Auth0 Authorization Code Flow](https://auth0.com/docs/get-started/authentication-and-authorization-flow/authorization-code-flow) | future confidential web/BFF flow direction |

No reviewed advisory establishes a higher floor than the selected candidates;
the selected releases support the repository's Python 3.12/3.13 targets and
64-bit Windows. Therefore `OIDC DEPENDENCY AUTHORITY CHANGED` is not triggered.

## 6. Dependency candidates and selected strategy

| Candidate | Shape | Decision |
| --- | --- | --- |
| L1 | standard library plus repository-implemented AES/JWK/JWS/JWT | reject: reinvents security-critical algorithms and parsing |
| L2 | `cryptography` only plus repository-implemented generic JWT validation | reject: sound AES primitive, unsafe and excessive JWT ownership |
| L3 | existing `httpx` + explicit `cryptography` + explicit `PyJWT` + narrowly typed repository orchestration | **select** |
| L4 | Authlib-wide OIDC defaults as sole GMI policy authority | reject: the broad framework defaults would obscure the exact GMI issuer/algorithm/audience/network policy |
| L5 | generic `joserfc` or `python-jose` stack | reject for this bounded contract; `python-jose` is explicitly excluded and neither alternative reduces GMI's required orchestration ownership |

The selected exact staged candidate bounds are:

```text
first initiation runtime:
cryptography>=50.0.1,<51

later provider/JWT runtime:
PyJWT>=2.13.0,<3
+ the existing cryptography and httpx dependencies
```

Runtime 1 needs only AES-GCM from `cryptography`; it has zero network and no
JWT. Runtime 2 may later add PyJWT. A future dependency change must repeat the
security-floor and compatibility review instead of treating these bounds as an
evergreen instruction.

GMI rejects manual AES, RSA/ECDSA, JWK-to-key conversion, generic JOSE algorithm
dispatch, and generic JWT verification; PyJWKClient-owned network fetching;
automatic algorithm choice from untrusted token headers; Authlib-wide defaults
as the sole policy authority; and `python-jose`. Use of `secrets` or injected
`token_bytes`, SHA-256, HMAC-SHA-256, `hmac.compare_digest`, and strict base64url
wrappers from the Python standard library is not manual implementation of the
underlying cryptographic algorithms.

## 7. Provider-neutral OIDC Core decomposition

| Candidate | Boundary | Decision |
| --- | --- | --- |
| A | one all-in-one initiation/provider/callback/account runtime | reject: joins network, AuthDB-1, and AuthDB-2 lifecycles |
| B | standalone crypto primitives before any capability | reject: produces unused security machinery without an independently testable product capability |
| C | two broad runtimes, initiation plus callback/provider/handoff | reject: callback still crosses provider network and account/session mutation |
| D | exactly four bounded provider-neutral runtimes | **select** |
| E | defer all Core work until Auth0/BFF composition | reject: makes the provider/framework edge the protocol-policy owner |

Candidate D is frozen:

1. **Authorization Transaction Initiation** owns handle/state/nonce security,
   PKCE verifier/challenge, AES-GCM sealing, AuthDB-1 attempt creation, an
   authorization-request intent, a transaction-Cookie intent, and zero network.
2. **Provider-Neutral OIDC Protocol Adapter** owns discovery, bounded JWKS cache,
   authorization-request adaptation, code exchange, JWK/JWS verification,
   ID-token claim validation, and minimal verified-identity projection.
3. **Callback Orchestration** owns typed callback input, transaction-Cookie
   decode, handle/state digesting, AuthDB-1 consume, verifier unseal, provider
   invocation, terminal failure recording, and verified handoff material. It
   performs no account/session mutation.
4. **Authentication Handoff** owns issuer+subject pre-auth lookup, intent/
   identity routing, absent-binding activation, existing-binding sign-in,
   application-session token/digest generation, AuthDB-2 mutation, and a private
   application-session credential intent.

The hard dependency chain is Runtime 1 → Runtime 3, Runtime 2 → Runtime 3, and
Runtime 3 → Runtime 4. Auth0 adapter planning can refine Runtime 2 after the
provider-neutral interfaces; AuthDB-4, report/project PostgreSQL, selected-source
method, and hosted-operations planning may proceed in parallel.

## 8. Transaction-HMAC rotation alignment

### 8.1 Contradiction being resolved

G16H historically required active plus retiring OIDC sealing/HMAC keys, while
its transaction Cookie carried only a raw 32-byte opaque handle and AuthDB-1 has
no handle/state/nonce HMAC key-ID column. AuthDB-1 consume accepts exactly one
handle digest and one state digest. That grouped statement was not an executable
zero-downtime transaction-HMAC rotation contract.

### 8.2 K1–K4 comparison

| Candidate | Exact consequence | Decision |
| --- | --- | --- |
| K1 | preserve 43-character raw-handle Cookie and use three single-active HMAC keys; planned rotation pauses initiation, waits exactly 10 minutes (8-minute attempt lifetime + 2-minute rollout/clock margin), rotates all three together, then resumes | safe but operationally disruptive; not selected |
| K2 | versioned Cookie selects one public bundle ID containing three independent HMAC keys; one digest set and one database consume | **selected**: bounded zero-downtime rotation without schema change |
| K3 | persist HMAC key IDs in AuthDB-1 | reject for Runtime 1: requires migration, fields, function signatures, gateway, and verifier changes |
| K4 | try each active/retiring key through repeated consume calls | reject: multiple DB calls, timing/audit variation, race ambiguity, expanded oracle, and unclear call bound |

The two-minute margin above is an explicit operational allowance for clock and
configuration propagation. It is not copied from the later ID-token clock-skew
policy.

### 8.3 Selected K2 wire and key topology

The transaction-Cookie value is exactly:

```text
t1.<bundle_key_id>.<base64url-no-padding(raw_32_byte_handle)>
```

The version literal is exactly ASCII `t1`. `bundle_key_id` is exactly eight
ASCII characters matching `[A-Za-z0-9_-]{8}`. The handle component is exactly
43 canonical ASCII base64url characters. There are exactly two ASCII periods,
so the complete value is exactly **55 ASCII characters**:
`2 + 1 + 8 + 1 + 43 = 55`. Whitespace, padding, extra components, non-ASCII,
noncanonical re-encoding, unknown versions, and unknown/removed IDs fail closed
before any database call.

`OidcTransactionHmacKeyring` contains exactly one active bundle and zero to two
retiring bundles. Every bundle has a unique non-secret eight-character ID and
three independent exact 32-byte secret keys:

- handle HMAC key;
- state HMAC key; and
- nonce HMAC key.

No key bytes may be equal within a bundle. IDs are never reused for different
key material. Key material is defensively copied into immutable internal bytes;
caller-owned mutable buffers are forbidden. Initiation issues only with the active bundle. Runtime 3 will
strictly decode the Cookie, select exactly one active/retiring bundle, calculate
one handle digest and one state digest, and make exactly one consume call.

For planned rotation, a new bundle is first loaded across the callback fleet,
then atomically designated active; the previous active bundle becomes retiring.
Every bundle displaced by that activation remains verify-only until exactly
`activation_at + 10 minutes`, consisting of the authoritative eight-minute
attempt lifetime plus the explicit two-minute rollout/clock margin. It is
removed at that deadline, not earlier or later. A maximum of two retiring
bundles permits one bounded overlapping rollout/rollback without unbounded
acceptance. If the fleet cannot meet that propagation contract, initiation must
pause rather than extending the window. Emergency removal is immediate and
intentionally invalidates affected outstanding attempts.

This K2 contract is the later exact correction/alignment authority for G16H's
grouped OIDC sealing/HMAC row. It makes no G16H decision-time claim false: the
raw handle remains opaque; state, nonce, verifier, issuer, client, and return
destination remain absent from the Cookie; and the key ID remains non-secret.
It does change the future Cookie from raw-only to an exact versioned envelope.

## 9. PKCE sealing-key contract

PKCE sealing is a separate key family and rotation contract. It is never bundled
with transaction HMAC keys.

| Property | Exact contract |
| --- | --- |
| algorithm | AES-256-GCM through `cryptography` |
| key | exact built-in `bytes`, 32 bytes |
| plaintext | exact raw 32-byte PKCE-verifier entropy, defensively copied |
| nonce | exact fresh 12 random bytes per initiation |
| authentication tag | 16 bytes |
| envelope | one version byte + 12-byte nonce + 32-byte ciphertext + 16-byte tag |
| version byte | exact integer `1` encoded as one byte |
| total | `1 + 12 + 32 + 16 = 61` bytes |

The current AuthDB-1 and gateway contract already requires exactly that 61-byte
envelope, so no storage, migration, or gateway change is needed.

`OidcPkceSealingKeyring` contains one active sealing key and zero to two retiring
keys. IDs are unique ASCII strings matching `[A-Za-z0-9_-]{1,16}`. The active
key issues and decrypts; retiring keys decrypt only; removed or unknown IDs fail
closed. A planned displaced key is retained through exactly
`activation_at + 10 minutes`, the same independently justified eight-minute
attempt lifetime plus two-minute rollout/clock margin, then removed. Terminal
or 24-hour-retained attempt rows do not authorize later verifier recovery: once
an attempt is consumed or failed, the verifier is not resumable. Emergency
removal immediately invalidates affected outstanding attempts.

## 10. Canonical AAD

AES-GCM additional authenticated data is exactly this byte sequence:

```text
ASCII("gmi.oidc.pkce-envelope.v1")
|| 0x00
|| authorization_attempt_id as 16 UUID bytes in network order
|| uint16-be(provider_issuer UTF-8 byte length)
|| provider_issuer UTF-8 bytes
|| uint16-be(client_identity UTF-8 byte length)
|| client_identity UTF-8 bytes
|| uint8(sealing_key_id ASCII byte length)
|| sealing_key_id ASCII bytes
```

The domain is exactly 25 ASCII bytes. Current bounds are issuer `1..2048` UTF-8
bytes, client identity `1..255` UTF-8 bytes, and key ID `1..16` ASCII bytes.
They fit their selected prefixes. The maximum AAD is exactly **2,366 bytes**:
`25 + 1 + 16 + 2 + 2048 + 2 + 255 + 1 + 16`. Encoding validates byte length,
not code-point count. UUID and all byte inputs are defensively copied before
seal/unseal. There is no JSON or delimiter-only alternative.

Tamper, wrong key, wrong AAD, invalid length/version, and AES-GCM authentication
failure map to one value-free internal `sealed_verifier_unavailable` class for
the future callback boundary and to the generic `service_unavailable` result if
an initiation-time seal fails. No exception text or cryptographic value crosses
the public boundary.

## 11. First future runtime capability

The first future runtime is exactly **Provider-Neutral OIDC Authorization
Transaction Initiation Foundation**. The name **Phase 6G-G17K — Provider-Neutral
OIDC Authorization Transaction Initiation Runtime Foundation** is reserved only.
G17J neither approves nor starts it.

Runtime 1 owns a strict ordinary request, handle/state/nonce generation,
transaction-HMAC digests, PKCE verifier/challenge, PKCE-verifier sealing,
AuthDB-1 attempt creation, an authorization-request intent, a transaction-Cookie
intent, a closed result, and an exact UoW state machine. It has zero network.

It does not own discovery, JWKS, JWT/JWS/JWK, token exchange, an Auth0 client
secret, callback parsing or consumption, failure recording, identity resolution,
AuthDB-2, application-session token generation, FastAPI routes, Cookie
serialization, React, or provider-specific authorization parameters.

## 12. Exact names, types, and construction

All names below are direct-module-only and remain absent from
`game_market_intel.authentication.__all__`.

### 12.1 Service

```python
class OidcAuthorizationInitiationService:
    def __init__(
        self,
        *,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        uuid_factory: Callable[[], UUID],
        entropy_source: Callable[[int], bytes],
        clock: Callable[[], datetime],
        transaction_hmac_keyring: OidcTransactionHmacKeyring,
        pkce_sealing_keyring: OidcPkceSealingKeyring,
        provider_configuration: OidcInitiationProviderConfiguration,
        return_destinations: frozenset[str],
    ) -> None: ...

    def initiate(
        self,
        request: OidcInitiationRequest,
    ) -> OidcInitiationResult: ...
```

All constructor parameters are keyword-only. Constructor misuse or invalid
immutable dependency material raises exactly one value-free
`ValueError("invalid OIDC initiation dependency")` before a usable service
exists. It performs no clock, entropy, UUID, HMAC, seal, UoW, or database call.
Per-invocation key snapshots or injected dependencies that become invalid after
construction map to the value-free unavailable result before UoW entry.

The entropy source is exactly `Callable[[int], bytes]` and must return exact
built-in `bytes`, not a subclass, of the requested length. The clock is exactly
`Callable[[], datetime]`; each invocation reads it once, rejects a naive value,
and normalizes an aware value to UTC. UUID factory values must be exact UUIDs.
The allowlist is an exact built-in `frozenset` of valid closed identifiers.

### 12.2 Immutable provider configuration

`OidcInitiationProviderConfiguration` has this field order:

1. `provider_issuer: str`
2. `client_identity: str`
3. `redirect_uri: str`
4. `scope: tuple[str, ...]`

The exact ordinary scope tuple is `("openid", "email")`. The record contains
only immutable non-secret identifiers. It excludes client secret, authorization
endpoint, arbitrary caller issuer/redirect/connection/screen hint, network
client, and framework request/response. The authorization endpoint belongs only
to Runtime 2 discovery and adaptation.

### 12.3 Request

`OidcInitiationRequest` has exactly this field order:

1. `intent: str` — exact built-in `"sign_in"` or `"sign_up"`;
2. `return_destination: str` — exact built-in closed identifier, never a URL;
3. `correlation_id: UUID` — exact UUID.

`operator_step_up` is not accepted. Wrong request type, a subclass in place of
an exact public type, unsupported intent, malformed return destination, a URL,
or a destination absent from the allowlist raises exactly
`ValueError("invalid OIDC initiation input")` before clock, entropy, UUID, HMAC,
seal, UoW, or database work. Invalid internal caller input is therefore an
exception, not a rejected result. A valid request followed by an internal
ordinary `Exception` maps to the closed unavailable result.

### 12.4 Result family

`OidcInitiationOutcome` is an exact non-string `Enum` with two members:

```text
STARTED = "started"
SERVICE_UNAVAILABLE = "service_unavailable"
```

`OidcInitiationResult` has exactly this field order:

1. `outcome: OidcInitiationOutcome`
2. `authorization_request_intent: OidcAuthorizationRequestIntent | None`
3. `transaction_cookie_intent: OidcTransactionCookieIntent | None`
4. `authorization_attempt_id: UUID | None = None` (October 10 administration amendment)

The fourth field is a private internal binding for the protected administration
challenge. Successful initiation supplies its exact persisted nonzero attempt
UUID; unavailable results cannot carry one. Older internally constructed results
may omit it, but cannot initiate an administration challenge. It is never added
to authorization parameters, Cookie material, browser JSON, logs or repr. This
amends only the prior three-field internal result shape; the existing two-intent
matrix, immutability and all wire/privacy constraints remain unchanged.

The complete matrix is:

| Outcome | authorization request | transaction Cookie |
| --- | --- | --- |
| `STARTED` | exact intent present | exact intent present |
| `SERVICE_UNAVAILABLE` | `None` | `None` |

There is no third outcome. Commit/close ambiguity is unavailable with no
intents, no retry, and no material reconstruction. A durable orphan attempt may
expire and be cleaned by existing AuthDB-1 retention.

### 12.5 Record mechanics and representation

The request, result, provider configuration, two intents, and any public keyring
records are frozen and slotted. Their validators require exact field types and
reject string subclasses. Every security-bearing record has an explicit
constant class-name-only `repr`, such as `<OidcInitiationRequest redacted>`;
no field value, dependency representation, memory address, or nested value is
shown. There is no `as_dict`, `model_dump`, serializer, framework base class, or
default JSON representation.

## 13. Wire and primitive contract

### 13.1 Entropy and base64url

| Value | Raw entropy | Wire |
| --- | --- | --- |
| handle | 32 bytes | 43 canonical base64url ASCII characters inside the K2 Cookie envelope |
| state | 32 bytes | 43 canonical base64url ASCII characters |
| nonce | 32 bytes | 43 canonical base64url ASCII characters |
| PKCE verifier | 32 bytes | 43 canonical base64url ASCII characters |
| AES-GCM nonce | 12 bytes | stored raw inside the sealed envelope |

Canonical base64url uses only the URL-safe alphabet, has no padding or
whitespace, is ASCII-only, decodes to the exact required byte length, and must
equal its canonical re-encoding.

PKCE is exactly:

```text
verifier = BASE64URL-NOPAD(raw 32-byte verifier)
challenge = BASE64URL-NOPAD(SHA-256(ASCII(verifier)))
code_challenge_method = S256
```

### 13.2 Transaction HMACs

Each digest is exactly:

```text
HMAC-SHA256(
    independent_exact_32_byte_key,
    ASCII(domain) || 0x00 || raw_exact_32_byte_value,
)
```

The domains remain:

```text
gmi.oidc.handle.v1
gmi.oidc.state.v1
gmi.oidc.nonce.v1
```

Handle, state, and nonce keys must be distinct even though one public K2 ID
selects the three-key bundle. Local equality uses `hmac.compare_digest` after
strict shape validation. Indexed database equality is not described as
constant-time.

## 14. Authorization-request intent

`OidcAuthorizationRequestIntent` is direct-module-only, frozen, slotted, and
repr-suppressed. Its exact field order is:

1. `provider_issuer: str`
2. `client_identity: str`
3. `redirect_uri: str`
4. `intent: str`
5. `response_type: str`
6. `scope: tuple[str, ...]`
7. `state: str`
8. `nonce: str`
9. `code_challenge: str`
10. `code_challenge_method: str`

The exact ordinary constants are `response_type="code"`,
`scope=("openid", "email")`, and `code_challenge_method="S256"`. Runtime 2
receives this typed trusted intent and resolves the authorization endpoint from
validated discovery. No caller supplies raw state, nonce, verifier, challenge,
scope, response type, issuer, client, redirect URI, or arbitrary protocol
parameter.

The provider-neutral intent contains no `screen_hint`, connection, organization,
invitation, provider prompt/error dialect, or other Auth0-only parameter. A
future Auth0 adapter derives any approved provider-specific parameter from the
trusted ordinary intent and immutable adapter configuration.

## 15. Transaction-Cookie intent

`OidcTransactionCookieIntent` is direct-module-only, frozen, slotted, and
repr-suppressed. Its exact field order is:

1. `cookie_value: str` — the exact 55-character K2 wire;
2. `expires_at: datetime` — the exact UTC attempt expiry.

The future BFF owns an immutable Cookie constant family and actual `Set-Cookie`
serialization. It must use:

```text
name: __Host-gmi_oidc_tx
Secure
HttpOnly
Path=/
no Domain
SameSite=Lax
Max-Age=480
host-only
```

The intent deliberately carries `expires_at`, not a caller-variable Max-Age;
the BFF uses the fixed 480-second policy and may derive an RFC-compliant Expires
value without inferring security semantics. Cookie name and flags remain BFF
constants, not fields in the private intent.

State, nonce, verifier, challenge, return destination, issuer, client identity,
email, provider token, and authorization code never enter the Cookie.

## 16. Exact initiation execution order

One valid invocation has this deterministic order:

1. validate the exact request type;
2. validate ordinary intent and closed return destination;
3. read the clock exactly once;
4. normalize the observed time to UTC;
5. derive `expires_at = observed_at + exactly 8 minutes`;
6. generate the attempt UUID;
7. generate the `authorization_started` event UUID;
8. for `sign_up` only, generate the `self_registration_started` event UUID;
9. request 32 handle bytes;
10. request 32 state bytes;
11. request 32 nonce bytes;
12. request 32 PKCE-verifier bytes;
13. request the 12-byte AES-GCM nonce;
14. encode all canonical wire values;
15. compute the PKCE challenge;
16. compute handle, state, and nonce HMAC digests in that order;
17. build the canonical AAD;
18. seal the raw PKCE verifier exactly once;
19. construct the exact AuthDB-1 create inputs;
20. preconstruct lawful success/failure results and both success intents;
21. create one auth UoW;
22. enter that UoW once;
23. access its gateway once;
24. call `create_oidc_authorization_attempt` once;
25. validate exact result type and replay parity;
26. commit once on exact success;
27. exit and close;
28. release the started result only after successful close.

Nothing fallible is constructed after commit. The active K2 bundle and active
sealing key are snapshotted before entropy so one invocation cannot mix a
mid-call rotation. All generated material is request-local and never regenerated
after replay.

## 17. Exact call counts

| Operation | Successful maximum |
| --- | ---: |
| clock | 1 |
| entropy | 5: `32, 32, 32, 32, 12` in the frozen order |
| HMAC-SHA256 | 3 |
| SHA-256 PKCE challenge | 1 |
| AES-GCM seal | 1 |
| UUID, `sign_in` | 2: attempt, authorization-started |
| UUID, `sign_up` | 3: attempt, authorization-started, self-registration-started |
| auth UoW factory/entry | 1/1 |
| gateway property | 1 |
| create call | 1 |
| commit | 1 |
| explicit rollback | 0 |
| retry/provider/network/service-owned audit/log/telemetry | 0 |

An exact database-unavailable path performs the same bounded preparation, one
UoW, one gateway access, one create call, one explicit rollback after active
entry, zero commit, and zero retry. Every path performs zero discovery, JWKS,
JWT, token exchange, callback consumption, AuthDB-2 mutation, application-
session token generation, FastAPI, Cookie serialization, React, or service-owned
log/audit/telemetry work.

## 18. AuthDB-1 create and replay parity

Runtime 1 passes exactly these existing inputs, in existing gateway order:

1. `authorization_attempt_id`
2. `handle_digest`
3. `provider_issuer`
4. `client_identity`
5. `intent`
6. `state_digest`
7. `nonce_digest`
8. `sealed_pkce_verifier`
9. `sealing_key_id`
10. `return_destination`
11. `created_at`
12. `expires_at`
13. `correlation_id`
14. `authorization_started_event_id`
15. `self_registration_started_event_id`

For `sign_in`, the final input is `None`. For `sign_up`, it is the one exact UUID
generated at execution step 8.

The current create gateway has no explicit unavailable result shape: it returns
`OidcAuthorizationAttemptCreateResult` or raises a translated ordinary
exception. Runtime 1 must not invent a storage outcome.

The returned value must have exact type
`OidcAuthorizationAttemptCreateResult`; exact attempt UUID, created time, and
expiry parity; and `type(replayed) is bool`. `replayed is False` and
`replayed is True` are both accepted only when every returned identity/time field
matches the current invocation. A replay never regenerates or reseals material
and never calls create again. Collision/divergent replay, a subclass, or parity
mismatch is generic unavailable.

## 19. UoW and failure state machine

### 19.1 Before UoW

After a valid request, clock/UUID/entropy failure, wrong entropy type or length,
encoding/HMAC/PKCE/AAD/seal failure, key snapshot failure, or internal result/
intent construction failure returns `SERVICE_UNAVAILABLE`, no intents, zero UoW,
and zero retry.

### 19.2 Factory, entry, gateway, create, and validation

Factory or entry failure returns unavailable with no retry; no nonexistent UoW
is rolled back. Once entry succeeds, an ordinary pre-commit `Exception` from
gateway access, create, or result/parity validation causes exactly one explicit
`rollback()` while active. Context exit then closes without a second rollback.
If rollback or close also fails, the result remains unavailable and value-free.

### 19.3 Commit and close

- Commit raises: durability is ambiguous; return unavailable after close, expose
  no intent, perform no second rollback after the commit attempt, and do not
  retry.
- Commit succeeds and close raises: the attempt is durable, but return
  unavailable with no intent. The orphan attempt expires and is cleaned later;
  raw material is not reconstructed.
- Commit and close both succeed: and only then, return `STARTED` with both exact
  intents.

No `KeyboardInterrupt`, `SystemExit`, `GeneratorExit`, or other non-`Exception`
`BaseException` is caught. Context-manager cleanup still follows the UoW
protocol, and the `BaseException` propagates.

## 20. Privacy and lifetime

Raw handle, state, nonce, PKCE verifier, AES-GCM nonce, authorization-request
intent, and transaction-Cookie intent are request-local only. Only handle/state/
nonce digests, sealed verifier, sealing key ID, and safe non-secret attempt
metadata become durable.

No repr, error, log, audit, telemetry, public JSON, React state, database URL, or
test diagnostic may reveal raw handle/state/nonce/verifier, sealed verifier,
HMAC/sealing keys, digests, authorization code, provider token, client secret,
email, subject, event UUID, correlation UUID, private local path, or dependency
repr. Future BFF code may receive the two success intents only in process memory.
No intent is serializable by default.

## 21. Future G17K path and package boundary

The exact future dependency/Python allowlist is six paths: one existing manifest
plus five new source/test paths.

```text
backend/pyproject.toml
backend/src/game_market_intel/authentication/oidc_transaction.py
backend/src/game_market_intel/authentication/oidc_initiation.py
backend/tests/unit/test_oidc_transaction.py
backend/tests/unit/test_oidc_initiation.py
backend/tests/integration/test_oidc_authorization_initiation_postgresql.py
```

The integration name is deliberately capability-specific. The broader
`test_oidc_auth_service_postgresql.py` is rejected because it would invite later
provider network, callback, and AuthDB-2 handoff ownership into one file.

The following remain protected from G17K:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/unit/test_session_rotation.py
backend/tests/unit/test_session_revocation.py
backend/src/game_market_intel/storage/auth.py
backend/src/game_market_intel/storage/pre_auth.py
backend/src/game_market_intel/storage/unit_of_work.py
backend/src/game_market_intel/storage/postgresql/**
backend/alembic/**
backend/src/game_market_intel/config.py
backend/.env.example
.codex/environments/environment.toml
backend/src/game_market_intel/api/**
frontend/**
webextension/**
```

The authentication package root remains exactly 28 names. The five current
package-export owners remain unchanged. These nine new names stay absent from
the package root:

```text
OidcAuthorizationInitiationService
OidcInitiationRequest
OidcInitiationOutcome
OidcInitiationResult
OidcAuthorizationRequestIntent
OidcTransactionCookieIntent
OidcTransactionHmacKeyring
OidcPkceSealingKeyring
OidcInitiationProviderConfiguration
```

No keyring, raw intent, or transaction record is exported for symmetry.

## 22. Future acceptance ownership

### 22.1 Unit owners

`test_oidc_transaction.py` owns canonical base64url matrices, K2 version/ID/wire
length, HMAC domains and independent keys, local constant-time comparison,
unknown/removed IDs, bundle and sealing-key active/retiring behavior, AES-GCM
envelope length, exact AAD bytes and maximum, defensive copies, RFC 7636 vectors,
and tamper/wrong-key/wrong-AAD failure privacy.

`test_oidc_initiation.py` owns exact record field order, frozen/slots/repr,
request validation ordering, ordinary-intent and destination rejection, entropy
type/length/order/count, clock/expiry, UUID counts, result matrix, authorization
and Cookie intents, exact AuthDB-1 call/parity/replay, UoW rollback/commit/close
ambiguity, zero retry, BaseException propagation, privacy, zero prohibited
coupling, and package-root absence.

### 22.2 Real PostgreSQL owner

`test_oidc_authorization_initiation_postgresql.py` owns sign-in and sign-up
attempt creation, exact eight-minute expiry, stored digests/envelope/
`sealing_key_id`, raw
material absence, started audits, exact replay and divergent collision, database
unavailable, commit-before/after ambiguity, close-after-commit, orphan-attempt
behavior, concurrency, one create call, mandatory skips zero, and complete
cleanup. It owns no provider network.

The canonical PostgreSQL foundation verifier and SessionSvc integration owner
remain unchanged.

## 23. Downstream Runtime 2–4 boundaries

### 23.1 Runtime 2 — Provider-Neutral OIDC Protocol Adapter

Runtime 2 will use existing `httpx`, later PyJWT, and `cryptography` behind a
repository-owned typed interface and strict HTTP policy. It owns discovery,
JWKS, code exchange, RS256/JWK/JWS/claim validation, and a minimal verified
identity. Provider network stays outside every database transaction. Token
exchange has no automatic retry. Unknown `kid` permits at most one bounded JWKS
refresh. PyJWKClient never owns network fetching. Issuer, algorithm, and audience
are exact configured policy; access and refresh tokens are discarded; UserInfo
is excluded unless separately approved.

### 23.2 Runtime 3 — Callback Orchestration

Runtime 3 consumes state/attempt in AuthDB-1 before provider token exchange,
commits and closes that UoW, then unseals PKCE and invokes Runtime 2 outside the
database transaction. A consumed attempt is never restored. A separate one-shot
failure-record UoW runs when required; its failure does not alter the safe public
result. Runtime 3 produces only verified handoff material and never mutates
accounts or sessions.

### 23.3 Runtime 4 — Authentication Handoff

Runtime 4 performs issuer+subject pre-auth lookup, uses one coordinator to route
to operation-specific activation or sign-in services, generates the application-
session token/digest, performs AuthDB-2 mutation, and returns a private credential
intent. It is provider-neutral and is not part of the Auth0 adapter.

The current downstream intent matrix is directionally fixed by AuthDB-2 database
authorities but still requires a later AuthSvc exact-contract review for the
coordinator, public outcome, and complete no-oracle behavior:

| Intent and identity state | Direction |
| --- | --- |
| sign-up + absent binding | activation |
| sign-up + existing active binding | do not silently sign in |
| sign-in + existing active binding | existing-binding sign-in |
| sign-in + absent binding | do not silently create an account |
| email collision | generic unavailable |
| registration paused | block absent-binding activation, not lawful existing-user sign-in |
| operator step-up | outside the ordinary matrix |

## 24. Callback, Auth0, BFF, and operator boundaries

The preserved future sequence is:

```text
BFF strict callback projection
→ transaction Cookie strict decode
→ handle/state digests
→ AuthDB-1 consume UoW
→ commit and close
→ PKCE unseal
→ provider exchange outside DB
→ ID-token validation
→ safe failure-record UoW when required
→ verified identity handoff
→ pre-auth issuer+subject lookup
→ AuthDB-2 activation or sign-in
→ application-session credential intent
→ BFF Cookie serialization
```

State/attempt consume occurs before the provider call. Provider network inside a
database transaction is forbidden. Consumed attempts never become unconsumed;
there is no distributed transaction claim.

The provider-neutral Core owns transaction security, protocol parameters, a
typed provider interface, verified identity, and AuthDB coordination, never raw
HTTP framework types. The Auth0 adapter owns Auth0 issuer/application settings,
exact client authentication, Universal Login parameters such as `screen_hint`,
allowed connection evidence, Auth0 errors, provider logout/end-session, offline
adapter tests, and later tenant/live acceptance. The BFF owns raw query parsing,
duplicate rejection, code/error discriminated union, raw Cookie selection,
Cookie/header serialization, 303 redirects, cache/referrer/security headers,
route/middleware composition, and secret loading.

Core accepts no Starlette Request, FastAPI Response, raw query/header/Cookie
collection, or arbitrary URL. No Auth0 tenant or application is configured here.

`operator_step_up` is not accepted by Runtime 1. It remains a separate AuthDB-4/
BFF follow-on that may reuse common transaction/provider primitives without
weakening forced reauthentication, fresh `auth_time`, operator-role binding,
no ordinary activation, bounded evidence lifetime, and operator audit requirements.
The October 10 user-approved [G16E section 20 amendment](phase_6g_g16e_transaction_scoped_ownership_context_database_role_grant_pre_auth_resolution.md#20-operatoradmin-and-backuprestore-paths)
supersedes the former mandatory `amr` containing `mfa` prerequisite for the current
management centre. Password-only verified reauthentication is permitted; MFA
remains optional. The other transaction and authorization conditions remain.

## 25. Roadmap and Gates

Current state is AuthDB-1/2/3 and SessionSvc-1 through 3C implemented, accepted,
uncomposed, and not user-facing. G17J is the OIDC decomposition, dependency,
key-rotation, and first-contract documentation freeze.

The sequential authentication path remains:

```text
future G17K Runtime 1
→ Runtime 2 provider protocol
→ Runtime 3 callback
→ Runtime 4 authentication handoff
→ Auth0 adapter/configuration/live acceptance
→ FastAPI BFF
→ React account/session UX
```

Parallel tracks remain AuthDB-4 planning/runtime, Report History PostgreSQL,
Project Records PostgreSQL, usage/cost/quota/abuse, selected-source method work,
and hosted-operations architecture. Late convergence still requires OIDC +
Auth0 + SessionSvc/AuthDB + keys/config; report/project PostgreSQL + filesystem
migration; AuthDB-4 + all owned domains; at least one accepted selected source;
and deployment + backup/restore/PITR. Only then can internal formative testing
advance through Gates 2, 3, 4, 5, and 6.

G17J does not materially reduce any Gate:

- Gate 1 remains Mixed/Narrow, accepted with retained bounded limitations, and
  Closed. Private G14 evidence remains repository-external, private, unaccessed,
  and retained until v1.0 publication.
- Gate 2 remains mandatory, unapproved, and not started; it still requires at
  least three non-developer participants and at least four games across them.
- Gate 3 remains future technical/security/accessibility/recovery acceptance.
- Gate 4 remains a future explicit public-or-private repository decision.
- Gate 5 remains blocked.
- Gate 6 has no approved action.

## 26. Documentation delivery boundary and verification

The smallest material allowlist is exactly:

```text
AGENTS.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g17j_oidc_core_first_runtime_contract_freeze.md
```

`AGENTS.md` registers the current planning authority. G16H receives only a
bounded later-authority relationship preserving its historical decision-time
text. This document carries the exact freeze. Public/runtime overview documents
need no change because shipped behavior remains unchanged.

The new repository-relative path has exactly 61 ASCII characters and its
filename component exactly 56. Documentation acceptance covers exact path
allowlist, status/diff review, `git diff --check`, UTF-8 without BOM, LF, final
newline, trailing whitespace, headings, fences, tables, Mermaid syntax where
present, relative links, official-link classification, retrieval-date and
claim/source mapping, current/future language, phase numbers, dependency bounds,
K1–K4 consistency, wire/envelope/entropy/UUID/call/path arithmetic, package
exports, unresolved markers, secret/private-path scan, binary/mode/rename/delete
review, and staged/worktree blob equality.

Python, pip, Ruff, mypy, pytest, Alembic, PostgreSQL, Docker, CLI, frontend,
WebExtension, browser, Auth0, OIDC/provider, native download, and Gate 2 are
**OMITTED — NOT PASSED**.

## 27. Hard non-goals

G17J does not implement or configure `cryptography`, PyJWT,
`oidc_transaction.py`, `oidc_initiation.py`, any OIDC keyring, PKCE sealing, the
initiation service, AuthDB-1 composition, discovery, JWKS, exchange, JWT
validation, callback, AuthDB-2 handoff, an Auth0 adapter/tenant/application,
FastAPI routes, Cookie transport, React UX, AuthDB-4, report/project PostgreSQL,
filesystem migration, selected-source runtime, deployment, Gate 2, a tag, or a
Release. It reads no `.env`, credential, database URL, secret key, real Cookie,
provider token, Auth0 dashboard, or private G14 evidence.

## 28. Exact next eligible action

**Phase 6G-G17K — Provider-Neutral OIDC Authorization Transaction Initiation
Runtime Foundation may become eligible for separate review and approval.**

G17J does not generate its implementation prompt and does not start it. Auth0
adapter planning remains downstream of provider-neutral contracts. AuthDB-4,
Report/Project PostgreSQL, selected-source method, and hosted-operations planning
may proceed in parallel.

## 29. Later G17K implementation relationship

[G17K](phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md)
later receives separate approval and implements this exact first-runtime
contract. The L3 dependency choice, Candidate-D four-runtime decomposition, K2
wire, transaction-HMAC bundle, ten-minute retiring windows, separate PKCE
sealing keyring, 61-byte envelope, canonical AAD, APIs, result matrix, execution
order, call counts, AuthDB-1 parity, six dependency/Python paths, and package-root
non-export policy remain unchanged. G17K is accepted but uncomposed and not
user-facing; the remaining protocol/provider, callback-validation, AuthDB-2
handoff, and BFF transport runtimes remain future and separately approved.

## 30. Later G17L Runtime-2 relationship

[G17L](phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md) later closes
G17K as Pass and exactizes this document's single Runtime-2 family as two future
implementation slices. G17M is reserved for strict HTTP/JSON, discovery,
JWKS/cache, and authorization adaptation; G17N is reserved for PyJWT,
confidential token exchange, JWK/JWS/signature, and ID-token claim validation.
G17L selects J1 strict preparse plus documented PyJWT `decode_complete` and deep
exact comparison, N2 nonce staging, and E2 raw-email staging. It also corrects
the OIDC `sub` bound to 1..255 case-sensitive ASCII characters and freezes the
v1 trusted-audience allowlist as exactly the configured client identity. These
are later exact authorities rather than rewrites of G17J's decision-time text.
Neither G17M nor G17N is approved or implemented by G17L.

## 31. Later G17M Runtime-2A implementation relationship

[G17M](phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md) later
receives separate approval and implements G17L Runtime 2A without changing this
document's four-runtime decomposition. It adds strict bounded JSON, a fixed
Cookie-isolated HTTPX lifecycle, exact-origin discovery, validator-aware
discovery/JWKS caches, bounded RSA key selection, typed authorization adaptation,
and a provider-neutral façade. The runtime remains direct-module-only,
uncomposed, and not user-facing; MockTransport acceptance makes zero live
provider requests. It adds no dependency and does not implement G17L Runtime 2B,
callback binding, AuthDB-2 handoff, BFF transport, or Auth0 provisioning.

## 32. Later G17N Runtime-2B implementation relationship

[G17N](phase_6g_g17n_oidc_token_validation_runtime_foundation.md) later
receives separate approval and completes the second half of G17L's Runtime-2
family without changing this document's four-runtime decomposition. The bounded
PyJWT dependency, confidential token POST, strict compact-JWS preprocessing,
validated local RSA key, one fixed-RS256 verification, exact parser differential,
bounded claims/hashes, and pure provider policy are accepted offline. G17N does
not implement Runtime 3 callback consume/nonce-digest binding, Runtime 4 AuthDB-2
handoff, FastAPI/Cookie transport, or Auth0 provisioning. Runtime 1 and Runtime 2
remain separate uncomposed backend foundations.

## 33. Later G17O Runtime-3 exact-contract relationship

[G17O](phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md) later
exactizes this document's Runtime-3 decomposition without changing the
four-runtime topology. Candidate A selects one future callback service and one
typed code/error request family. Its one consume transaction validates the full
private projection and commits/closes before post-consume work; exact unavailable
also commits. The code branch performs one PKCE unseal, at most one Runtime-2
exchange, F1 failure mapping, and same-bundle N2 nonce proof. The provider-error
branch performs zero exchange. T1 always directs transaction-Cookie clearing,
and one independent best-effort UoW records post-consume terminal failure.

The successful two-record handoff remains private and raw-email-bearing;
Runtime 4 retains normalization, lookup, AuthDB-2 mutation, and session
issuance. G17P is reserved only and remains unapproved, unimplemented, and not
started. G17O adds no runtime, provider, database, BFF, route, Cookie, or
current 30/30 application edge.

## 34. Later G17P Runtime-3 implementation relationship

[G17P](phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md) later
implements and accepts Runtime 3 against this document's four-runtime
decomposition. Runtime 1 and Runtime 2 remain their independent implemented and
uncomposed foundations; Runtime 3 now binds them through unchanged AuthDB-1,
one post-commit PKCE unseal, at most one Runtime-2 exchange, same-K2 nonce proof,
and private handoff. Runtime 4 remains future and still owns normalization,
binding lookup, AuthDB-2, and session issuance. No current FastAPI, BFF, route,
Cookie, redirect, Auth0, or user-facing edge exists.

## 35. Later G17Q Runtime-4 decomposition relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later closes G17P as Pass and freezes Outcome B for the remaining Runtime-4
node in this document's four-runtime topology. Reserved G17R first owns pure
verified-email normalization and auth-mutation security primitives; reserved
G17S then owns pre-auth routing, one AuthDB-2 session mutation, and private
application-session credential handoff. Both remain unapproved, unimplemented,
unstarted, and uncomposed. No current FastAPI, Auth0, BFF, Cookie, redirect, or
user-facing edge is added.

## 36. Later G17R Runtime-4A implementation relationship

[G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later implements and accepts only Outcome B's pure Runtime-4A normalizer and
auth-mutation security primitives. They remain uncomposed and not user-facing;
Runtime 3 still hands private request-local material only to a future caller.
G17S remains reserved for future pre-auth routing, AuthDB-2 session mutation,
and credential handoff. Auth0, FastAPI BFF, Cookie/redirect transport and React
account UX remain future.

## 37. Later G17S Runtime-4B implementation relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later implements and accepts Runtime-4B. The four provider-neutral OIDC runtime
foundations are now implemented: Runtime 1 initiation, Runtime 2 protocol and
token validation, Runtime 3 callback orchestration, and Runtime 4 through G17R
normalization/security plus G17S pre-auth/AuthDB-2 handoff. All remain
uncomposed and not user-facing. Auth0/provider composition, FastAPI BFF,
redirect/Cookie/CSRF transport, and React account UX remain future.

## 38. Later G17T provider-composition relationship

[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later closes G17S as Pass and freezes only the provider-specific Auth0 layer
above this document's four implemented and accepted provider-neutral runtimes.
P1 reuses their current initiation, discovery, authorization, token/JWKS,
callback, and handoff boundaries; no new protocol stack or library is selected.
G17U is reserved for a three-path direct-module profile, while tenant/live and
the separate BFF contract remain later. No Runtime 1–4 source, execution
evidence, package export, database, route, Cookie, or current 30/30 edge changes.
