# Phase 6G-G17K — Provider-Neutral OIDC Authorization Transaction Initiation Runtime Foundation

Status: **Closed — implemented, accepted, uncomposed, not user-facing, zero
provider network**.

## 1. Classification and authority

G17K is the approved bounded backend-only implementation of G17J's exact first
OIDC Core runtime. Its starting pushed `main` authority was
`efad4a4e5ba148d8e48ad5efa7f06d38679f5330`; G17J's material and status ancestry
were independently revalidated before work began. G17K does not redesign the L3
dependency strategy, Candidate-D four-runtime decomposition, K2 wire, keyring
topology, retirement windows, types, state machine, or package-export boundary.

The material boundary is exactly 16 paths: six dependency/Python paths and ten
documentation/current-authority paths. The six are:

```text
backend/pyproject.toml
backend/src/game_market_intel/authentication/oidc_transaction.py
backend/src/game_market_intel/authentication/oidc_initiation.py
backend/tests/unit/test_oidc_transaction.py
backend/tests/unit/test_oidc_initiation.py
backend/tests/integration/test_oidc_authorization_initiation_postgresql.py
```

The ten documentation paths are `AGENTS.md`, `README.md`, `backend/README.md`,
`docs/architecture.md`, the G15, G16H, G16J, G16K, and G17J authorities, and this
document. This path is 70 repository-relative ASCII characters; its filename
component is 65 ASCII characters.

## 2. Dependency and Environment

`backend/pyproject.toml` adds exactly one direct runtime requirement:
`cryptography>=50.0.1,<51`. `httpx>=0.28,<1` is unchanged; PyJWT, Authlib,
joserfc, python-jose, direct cffi, optional extras, index configuration, and a
Python lockfile are absent. Official PyPI release, wheel, classifier, changelog,
and security-advisory evidence revalidated 50.0.1 as published, not yanked,
compatible with Python 3.12/3.13, available as a 64-bit Windows wheel, and above
the currently relevant fixed-version floors.

The client did not provide task-start or manifest-change automatic Setup-dispatch
evidence. The accepted hydration evidence is therefore **manual exact tracked-
Setup-body execution authorized for this one dependency-changing task**, not an
automatic client dispatch. An earlier over-broad wrapper run was rejected as
evidence after it crossed into tracked Cleanup and removed its products. The
subsequent exact-body execution created the task-local backend `.venv`, wrote a
valid root-bound schema-v2 completion marker whose pyproject hash matched the
modified manifest, and proved Python 3.13, exact editable-worktree resolution,
`cryptography` 50.0.1 in that `.venv`, successful `AESGCM` import, and `pip
check`. No direct `pip install`, venv creation, or npm hydration occurred outside
the tracked Setup body.

## 3. Transaction primitives

`OidcTransactionHmacKeyring` contains one active bundle and zero to two retiring
bundles. Each bundle has one eight-character ID and independent 32-byte
handle/state/nonce keys. `OidcPkceSealingKeyring` separately contains one active
AES-256-GCM key and zero to two decrypt-only retiring keys. Supplied aware times
are UTC-normalized; retiring material is valid only while
`retired_at <= observed_at < retired_at + 10 minutes`. Unknown, removed,
not-yet-retired, and expired IDs fail closed. Both keyrings are immutable,
slotted, defensively copy bytes, suppress secret repr, and read no clock.

Canonical base64url is ASCII, URL-safe, unpadded, whitespace-free, fixed-length,
and accepted only when canonical re-encoding is identical. The K2 transaction-
Cookie value is exactly:

```text
t1.<8-character bundle ID>.<43-character canonical raw-handle wire>
```

It has exactly two periods and 55 ASCII characters. Parsing owns only this value,
not an HTTP Cookie header or collection.

The handle, state, and nonce digests are HMAC-SHA-256 over the exact domains
`gmi.oidc.handle.v1`, `gmi.oidc.state.v1`, and `gmi.oidc.nonce.v1`, followed by
NUL and the respective 32 raw bytes. The implementation uses `hmac.digest` and
local `hmac.compare_digest`; database equality remains database-owned.

PKCE uses a 32-byte raw verifier, its 43-character canonical wire, and S256 over
the wire's ASCII bytes. AES-256-GCM seals the raw verifier under a fresh 12-byte
nonce. Its exact 61-byte envelope is one version byte `0x01`, 12 nonce bytes, 32
ciphertext bytes, and 16 tag bytes. Unsealing is only a shared future-callback
primitive; G17K performs no callback.

AAD is the 25-byte `gmi.oidc.pkce-envelope.v1` domain, NUL, exact attempt UUID
bytes, uint16-length-prefixed issuer and client UTF-8, and uint8-length-prefixed
sealing-key ID. Current maximum length is exactly 2366 bytes. Every ordinary
material/decrypt failure maps to `invalid OIDC transaction material` without
rejected values, IDs, wires, lengths, or dependency repr.

## 4. Initiation API and closed results

The direct-module service API is:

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

    def initiate(self, request: OidcInitiationRequest) -> OidcInitiationResult: ...
```

The constructor validates exact immutable dependencies and performs zero clock,
UUID, snapshot, entropy, cryptography, UoW, database, or network work. Provider
configuration contains only issuer, client identity, redirect URI, and exact
`("openid", "email")` scope. Requests contain an exact `sign_in`/`sign_up`
intent, a closed destination identifier, and correlation UUID.

`OidcAuthorizationRequestIntent` carries provider/client/redirect/intent,
`response_type="code"`, exact scope, state, nonce, PKCE challenge, and
`code_challenge_method="S256"`. `OidcTransactionCookieIntent` carries only the
K2 value and UTC expiry. `OidcInitiationOutcome` is a non-string Enum with only
`STARTED` and `SERVICE_UNAVAILABLE`. The exact result matrix requires both
private intents for `STARTED` and neither for `SERVICE_UNAVAILABLE`. Records are
frozen/slotted, require exact types, expose no serializer, and have constant
redacted repr. The October 10 administration amendment in G17J section 12.4 adds
the private internal attempt UUID after the original three result fields, solely
for exact challenge binding; it is absent from browser and provider outputs.
Errors are only `invalid OIDC initiation dependency` or `invalid OIDC initiation
input` and disclose no supplied value.

## 5. Execution and persistence behavior

One valid invocation validates the exact request, intent, destination syntax,
and allowlist before hidden work. It reads the clock once, UTC-normalizes it,
and calculates an exact eight-minute expiry. It then generates attempt and
authorization-started UUIDs, plus the self-registration-started UUID only for
sign-up. After those UUIDs and before entropy it snapshots the active HMAC bundle
and sealing key. It requests entropy in exact sizes 32, 32, 32, 32, and 12;
encodes the four wires; constructs K2 and PKCE challenge; calculates three HMACs;
builds AAD; and seals once. It preconstructs both results and both success intents
before creating one auth UoW, entering once, accessing its gateway once, calling
create once, committing once, and closing. `STARTED` is returned only after a
successful close.

Sign-in therefore uses one clock, two UUIDs, two snapshots, five entropy calls,
three HMACs, one PKCE SHA-256, one AES-GCM seal, one UoW/factory/entry/gateway/
create/commit, zero explicit success rollback, and zero retry/network. Sign-up
differs only by its third UUID.

The existing create call receives exactly the 15 keyword arguments: attempt ID,
handle digest, provider issuer, client identity, intent, state digest, nonce
digest, sealed verifier, sealing key ID, return destination, created time,
expiry, correlation ID, authorization-started event ID, and optional self-
registration-started event ID. Exact `OidcAuthorizationAttemptCreateResult`
type, attempt UUID, normalized created/expiry parity, and exact bool replay flag
are mandatory. Both fresh create and exact replay are lawful and return the same
already-preconstructed current-invocation intents. No material is regenerated
and no retry occurs. Divergent collision fails closed.

Before UoW entry, ordinary failures return unavailable without a UoW. Factory or
entry failure does likewise. Active precommit ordinary failure attempts exactly
one explicit rollback; rollback failure is suppressed into the same unavailable
result while close still runs. A commit attempt disables service-owned rollback:
commit failure or later close failure is durability-ambiguous and unavailable.
Only successful commit plus close returns started. Non-`Exception`
`BaseException` propagates at every boundary; existing context-manager cleanup
semantics remain in force.

## 6. Privacy, coupling, and preservation

Raw handle/state/nonce/verifier material, AES-GCM nonce, wire values, keys,
Cookie, challenge, digests, sealed verifier, event/correlation IDs, database URL,
SQL, and provider secrets never enter repr, errors, logs, added audit metadata,
telemetry, captured output, JSON, or frontend state. The service adds zero log,
audit, or telemetry; existing AuthDB-1 functions remain the sole audit owner.

`game_market_intel.authentication.__all__` remains exactly 28 ordered names,
owned by the existing five executable equality tests. G17K adds no sixth full
equality owner and exports none of its new names from the package root. Storage,
gateway/UoW, Alembic, canonical verifier, config, `.env.example`, API, Environment,
frontend, and WebExtension paths remain byte-identical. The database remains
`g16b0001` to `g16v0011`: 11 revisions, 6 business tables, 69 columns, 31
indexes, 25 policies, 13 production functions, 27 function-owner ACL groups, 11
runtime EXECUTE signatures, 8 capability roles, 5 environment login classes, 3
capability memberships, 5 environment-login memberships, 4 Engine/Session
families, 16 authorization-failure categories, and 15 audit names.

## 7. Acceptance

Ruff covers 294 Python/manifest targets and strict mypy covers 273 source/test
files. The two new unit owners contain 178 passing tests. The focused AuthDB/OIDC
group passes 373 tests and the session/OIDC preservation group passes 852. Clean
and exact seven-variable hostile full suites each collect and pass 3753 tests.
The clean run reports 19 known warnings: one Starlette/AnyIO deprecation and 18
Alembic configuration deprecations. The hostile run reports those 19 plus one
existing Pydantic unsupported-field warning. No skip, xfail, retry, worker
reduction, timeout widening, deletion, weakening, or provider call was
introduced.

Clean and hostile Offline CLI smoke each preserve 7 paths, 8 outputs, active
outbound guard, fixture/mock-only authority, and zero provider calls. FastAPI
with the database variable absent and with a syntactically valid unreachable URL
remains exactly 30 method/path operations and 30 health capabilities with zero
Engine construction, connection attempt, migration, OIDC-service construction,
or auth route.

Task-owned PostgreSQL 18.6 acceptance runs the unchanged canonical verifier, the
unchanged SessionSvc-1/2A/2B/3A/3B/3C integration, and the new initiation
integration with mandatory skips 0 and cleanup passed. The new owner covers
sign-in/sign-up rows and audits, durable field parity, raw-material absence,
exact replay, divergent collision, pre-/post-commit and close ambiguity,
concurrency, privacy, and complete task-resource cleanup. The linear Alembic
graph and all migration hashes remain unchanged.

Frontend, WebExtension, browser, real Chrome, native download, actual OIDC
redirect, actual transaction `Set-Cookie`, discovery/JWKS/token exchange, JWT
validation, Auth0, complete browser authentication/CSRF, and Gate 2 are all
**OMITTED — NOT PASSED**.

## 8. Delivery and remaining roadmap

G17K uses direct fast-forward delivery: one exact 16-path material commit, one
compact two-path status correction, and two `main`-only pushes. It creates no
remote feature branch, PR, tag, Release, asset, or repository-metadata change.
The fixed v0.9 annotated tag and published latest Release remain unchanged.
Delivery was authorized, but no executable tag or Release contract was part of
this slice.

OIDC Runtime 1 is implemented, accepted, uncomposed, not user-facing, and makes
zero provider-network calls. The remaining Candidate-D runtime families—
protocol/provider interaction, callback validation and consume, AuthDB-2
authentication handoff, and BFF transport/composition—remain future, separately
approved work. G17K does not deliver discovery, JWKS, JWT/JWS/JWK validation,
token exchange, callback, Auth0 adapter or tenant, actual Cookie/header transport,
React UX, AuthDB-4, report/project PostgreSQL, filesystem migration, selected-
source runtime, hosted deployment, Gate 2, tag, or Release action.

## 9. Later G17M Runtime-2A relationship

[G17M](phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md) later
implements and accepts G17L's separately approved Runtime-2A protocol-metadata
foundation. It consumes G17K's private authorization-request intent only through
strict revalidation and returns a typed endpoint/parameter intent; it does not
change G17K's K2, HMAC/PKCE, AuthDB-1 create, UoW, ambiguity, or private-intent
boundaries. Discovery/JWKS network capability remains uncomposed and was accepted
with MockTransport and zero live provider requests. No actual redirect, Cookie/
header transport, token exchange, JWT validation, callback, AuthDB-2 handoff,
Auth0 adapter, migration, dependency, or 30/30 application change is introduced.

## 10. Later G17N Runtime-2B relationship

[G17N](phase_6g_g17n_oidc_token_validation_runtime_foundation.md) later
implements and accepts G17L's Runtime-2B protocol work. It deliberately receives
only a validated authorization code and PKCE verifier, not G17K's transaction
HMAC key, K2 Cookie, nonce digest, or AuthDB attempt. It performs confidential
exchange and validates the returned ID token, including nonce shape but not
transaction binding. G17K's initiation wire, HMAC/PKCE sealing, AuthDB-1 create,
UoW, ambiguity, and private-intent contracts remain unchanged. Runtime 3 must
later consume the attempt, unseal PKCE, compare the nonce digest, and bind the
two foundations before any Runtime-4 account handoff.

## 11. Later G17P initiation/callback relationship

[G17P](phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md) later
implements and accepts that Runtime-3 binding. Runtime 1 still initiates and
stores the exact transaction; G17P decodes its Cookie/state, consumes that stored
attempt through current AuthDB-1, unseals the stored PKCE envelope, and performs
same-K2 nonce proof after one Runtime-2 exchange. G17K's source and acceptance
remain unchanged. No FastAPI/BFF route, actual Cookie/header transport, redirect,
Auth0 adapter, AuthDB-2 handoff, or application composition exists.

## 12. Later G17T A1 decoration relationship

[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later freezes A1 as a future Auth0-only decoration after the current generic
authorization result is produced. Sign-in prepends only the configured
connection; sign-up prepends connection, `screen_hint=signup`, and
`prompt=login`; the final eight Runtime-1 parameters remain byte-for-byte and
order-for-order unchanged. The decorator accepts no arbitrary provider map and
does not construct state, nonce, PKCE, or make network calls. This relationship
changes no G17K source or execution evidence; G17U remains reserved and no BFF
serializes the result today.
