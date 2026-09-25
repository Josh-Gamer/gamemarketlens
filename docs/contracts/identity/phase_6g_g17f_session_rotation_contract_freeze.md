# Phase 6G-G17F — SessionSvc-3B Current-Session Rotation, Private Mutation Material, Safe Browser Metadata, and Replacement Credential Intent Contract Freeze

## 1. Classification and exact starting authority

Phase 6G-G17F is an approved docs-only implementation and planning-only
authentication/session architecture slice. It freezes the exact future
SessionSvc-3B contract, reserves but does not approve Phase 6G-G17G, and changes
no Python, test, migration, verifier, configuration, dependency, API, frontend,
or WebExtension artifact.

The exact starting pushed `main` is
`6e92d72c3e034511b4f212c702b31f77602f78a5`, titled
`docs: record Phase 6G-G17E push status`, with tree
`4b398e44ac7fd7ba39d7654a19c3d4721896b9e8` and sole parent G17E material
`027a6005163006aa83c7eb29a5e8172c215bb6d5`. Fresh native fetch,
`FETCH_HEAD`, local `main`, `origin/main`, the direct HTTPS remote, and GitHub
agreed at preflight; local/tracking ahead/behind was `0/0`. Every registered
worktree was clean and free of an in-progress Git operation. The approved G17F
branch, remote branch, associated pull request, authority path, three future
runtime paths, and four future private guard symbols were absent before the
local-only branch and independent worktree were created.

G17F is zero-runtime and zero-test implementation. It does not execute or
inherit runtime gates, alter the database, compose authentication into FastAPI,
or deliver a browser Cookie.

## 2. G17E closure preservation

The bounded G17E verdict is **Pass**, and G17E remains **Closed**. No G17E
correction or hardening slice is required. SessionSvc-3A is implemented,
accepted, uncomposed, not user-facing, and unchanged by G17F.

The exact G17E identities are:

```text
material  027a6005163006aa83c7eb29a5e8172c215bb6d5
title     feat: add own-session inventory service
tree      3dacd7f955dc9ee31df0ece340a2071252cfc882
parent    15e6502565b7f49d5fa8a23279164f62b0e6de0c

status    6e92d72c3e034511b4f212c702b31f77602f78a5
title     docs: record Phase 6G-G17E push status
tree      4b398e44ac7fd7ba39d7654a19c3d4721896b9e8
parent    027a6005163006aa83c7eb29a5e8172c215bb6d5
```

The material has exactly 18 paths and `2753` additions / `31` deletions:

```text
AGENTS.md
README.md
backend/README.md
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/session_inventory.py
backend/tests/integration/test_current_session_service_postgresql.py
backend/tests/unit/test_session_inventory.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_security.py
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md
docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
docs/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md
docs/phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md
docs/phase_6g_g17d_session_svc_3_contract_freeze.md
docs/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md
```

The package retains exactly 18 ordered public names. Each inventory operation
calls public `CurrentSessionService.resolve` once, reads one independent
inventory clock, enters one owner-bound read UoW, calls
`list_active_summaries` once, explicitly rolls a successful read back, closes,
then validates stable order and exactly one current marker. It owns zero
mutation, commit, or audit. CurrentSessionService may still perform its existing
touch. The application remains uncomposed at 30/30.

G17E's recorded Ruff, mypy, pytest, CLI, Alembic, PostgreSQL, and cleanup results
are repository-recorded G17E execution evidence. G17F does not rerun or claim
them as G17F evidence.

## 3. Governing relationships and source-coherence review

G15 remains the Bounded Hosted Research Workspace v1.0 and Model H authority.
G16A retains PostgreSQL, canonical-artifact, migration, and recovery ownership.
G16H retains Auth0, opaque Cookie, CSRF, lifecycle, and BFF architecture. G16J
retains AuthDB decomposition. G16T/G16U retain the exact in-place rotation
request, result, function-only gateway, UoW, lock, audit, no-grace, and generic-
unavailable persistence foundation. G16X through G17C retain the provider-
neutral token, proof, CSRF, and mutation-guard foundations. G17D/G17D.1 retain
Candidate B's 3A/3B/3C decomposition. G17E retains implemented 3A.

Current source provides every seam needed by the selected contract without a
protected-path change:

- `ApplicationSessionTokenCodec.issue()` returns one private issued-token
  record containing canonical wire token, key ID, raw secret, and digest;
- session security already owns private proof and both advisory-lock helpers;
- `SessionMutationGuard` owns the exact CurrentSessionService and existing
  private c1 codec needed for identity checking and replacement-c1 issuance;
- the rotation request/result, gateway method, SQL function, and auth UoW
  already exist and remain unchanged; and
- the SQL function deliberately returns one generic `unavailable` for multiple
  indistinguishable lifecycle, digest, identity, and time-race states.

No blocking contradiction was found. G17F does not reinterpret a historical
runtime result or silently repair production code.

## 4. Candidate decision and G17G reservation

G17F selects **Candidate A — one docs freeze, then one bounded SessionSvc-3B
runtime**.

The single future runtime owns, as one atomic use case:

```text
one guard-owned private mutation-material path
one shared SafeBrowserClientMetadata value object
one fresh application-session token
one new session digest
two advisory lock keys
one replacement c1
one auth function-only UoW
one rotate_application_session call
one replacement credential intent
one closed rotation result
```

The private seam has no independent consumer value. Credential generation and
database rotation form one atomic use case: a fresh secret must never become
durable before the same bounded service owns the mutation and its safe delivery
intent. BFF and Auth0 are not provider-neutral service prerequisites. The one
exact runtime remains independently unit- and PostgreSQL-testable.

The following alternatives are rejected:

- implementing the private guard seam as a standalone runtime;
- implementing speculative credential primitives as a standalone runtime;
- separating credential generation from PostgreSQL rotation across runtimes;
  and
- deferring the provider-neutral service until OIDC, Auth0, or BFF composition.

**Phase 6G-G17G** is reserved only as the future single bounded SessionSvc-3B
runtime number. G17F does not approve, start, or implement G17G.

## 5. Exact future G17G Python path contract

Future G17G may change exactly these nine Python source/test paths:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/mutation_guard.py
backend/src/game_market_intel/authentication/session_client_metadata.py
backend/src/game_market_intel/authentication/session_rotation.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/unit/test_session_rotation.py
backend/tests/integration/test_current_session_service_postgresql.py
```

The exact existing modified paths are:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/mutation_guard.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/integration/test_current_session_service_postgresql.py
```

The exact newly created paths are:

```text
backend/src/game_market_intel/authentication/session_client_metadata.py
backend/src/game_market_intel/authentication/session_rotation.py
backend/tests/unit/test_session_rotation.py
```

Arithmetic is exact: six existing modified plus three new equals nine total
Python source/test paths. A future need for a tenth Python path is
`STOP — SESSION SVC 3B PATH EXPANSION REQUIRED`.

Future G17G keeps exactly these paths and families byte-identical:

```text
backend/src/game_market_intel/authentication/current_session.py
backend/src/game_market_intel/authentication/session_security.py
backend/src/game_market_intel/authentication/csrf.py
backend/src/game_market_intel/authentication/session_inventory.py

backend/tests/unit/test_current_session_service.py
backend/tests/unit/test_session_csrf.py
backend/tests/unit/test_postgresql_auth_gateway.py
backend/tests/unit/test_auth_persistence_contracts.py

backend/src/game_market_intel/storage/**
backend/alembic/**
backend/tools/verification/postgresql_foundation.py
backend/src/game_market_intel/api/**
backend/src/game_market_intel/config.py
backend/.env.example
backend/pyproject.toml
all dependency and lock files
.codex/environments/environment.toml
frontend/**
webextension/**
```

If a safe implementation needs to change any protected path, it requires the
same stop.

## 6. Exact future package exports

The current 18 names remain unchanged and ordered:

```text
ApplicationSessionTokenCodec
SessionHmacKeyring
CurrentSessionService
CurrentSessionOutcome
CookieDisposition
SafeAuthenticatedSessionContext
CurrentSessionResolution
CsrfHmacKeyring
SessionCsrfBootstrapService
SessionCsrfBootstrapResult
SessionMutationGuard
SessionMutationOutcome
SessionMutationRequestMetadata
SessionMutationAuthorizationResult
OwnSessionInventoryService
OwnSessionInventoryOutcome
OwnApplicationSessionSummary
OwnSessionInventoryResult
```

Future G17G appends exactly:

```text
SafeBrowserClientMetadata
CurrentSessionRotationService
CurrentSessionRotationOutcome
CurrentSessionRotationCookieAction
SessionCredentialReplacementIntent
CurrentSessionRotationResult
```

Arithmetic is exact: 18 existing plus 6 appended equals 24 ordered exports.
`__all__` remains literal, unconditional, and ordered. Persistence request,
result, and UoW types are not re-exported.

The package root must not expose `_SessionMutationAuthorizationMaterial`,
`_CurrentSessionProofResolution`, `_CurrentApplicationSessionProof`,
`_IssuedApplicationSessionToken`, `_DecodedApplicationSessionToken`,
`_SessionBoundCsrfTokenCodec`, `_TrustedOrigin`, private s1/c1 parsers,
advisory-lock helpers, `ApplicationSessionRotationRequest`,
`ApplicationSessionRotationResult`, `AuthPersistenceUnitOfWork`,
`SafeClientMetadata`, or module-private validators/mappers.

## 7. Shared safe browser metadata contract

The future module is
`backend/src/game_market_intel/authentication/session_client_metadata.py`. Its
exact public record is:

```python
from dataclasses import dataclass

from game_market_intel.storage.account_records import (
    ApplicationSessionBrowserFamily,
    ApplicationSessionOperatingSystemFamily,
)


@dataclass(frozen=True, slots=True)
class SafeBrowserClientMetadata:
    browser_family: ApplicationSessionBrowserFamily | None
    operating_system_family: ApplicationSessionOperatingSystemFamily | None

    def __post_init__(self) -> None: ...
```

`browser_family` is `None` or an exact built-in `str` in `chrome`, `edge`,
`firefox`, `safari`, `other`. `operating_system_family` is `None` or an exact
built-in `str` in `windows`, `macos`, `linux`, `ios`, `android`, `other`.

One generic secret-free `ValueError` rejects a `str` subclass, case variant,
empty value, alias, unknown family, mapping, raw User-Agent, Client Hints, IP
address, provider object, or free-form value. Closed family labels may appear in
the ordinary dataclass repr because they are neither credentials nor unique
identifiers.

The module has no HTTP/header/User-Agent/Client-Hints parser, framework/provider
import, environment read, network call, or persistence operation. It is shared
because the same semantic value may later serve verified first-session
activation, existing-binding sign-in, rotation, and BFF composition. Those
integrations are not approved here.

## 8. Private mutation-material contract

Future `mutation_guard.py` adds exactly one new private record:

```python
@dataclass(frozen=True, slots=True, repr=False)
class _SessionMutationAuthorizationMaterial:
    authorization: SessionMutationAuthorizationResult
    current_session_digest: bytes | None = field(repr=False)
    observed_at: datetime | None = field(repr=False)

    def __post_init__(self) -> None: ...

    def __repr__(self) -> str:
        return "_SessionMutationAuthorizationMaterial()"
```

When `authorization.outcome == "authorized"`, authorization has an exact
`SafeAuthenticatedSessionContext`, the digest is exact built-in 32-byte `bytes`
and defensively copied, and `observed_at` is an exact aware `datetime` normalized
to UTC. Every other outcome requires both private values to be `None`.

The record never carries a raw Cookie, raw session bytes, session key ID, full
proof, c1 token, CSRF key, UoW, or callback. It is request-local and has no
cache, `ContextVar`, thread-local, or global owner.

Future `SessionMutationGuard` adds exactly these private methods:

```python
def _authorize_with_mutation_material(
    self,
    request: SessionMutationRequestMetadata,
) -> _SessionMutationAuthorizationMaterial: ...

def _uses_session_token_codec(
    self,
    token_codec: ApplicationSessionTokenCodec,
) -> bool: ...

def _issue_replacement_csrf_token(
    self,
    proof: _CurrentApplicationSessionProof,
) -> str: ...
```

Public `authorize()` keeps its byte-compatible signature, invokes the private
material path exactly once, discards digest/time, and returns the exact public
authorization. Rotation invokes the private path once and does not call public
`authorize()` first. All shipped G17C request-policy, call-count, Cookie,
privacy, ordinary-Exception, and `BaseException` behavior remains unchanged.

```python
def authorize(
    self,
    request: SessionMutationRequestMetadata,
) -> SessionMutationAuthorizationResult: ...
```

## 9. T2 token-codec authority and C1 replacement-c1 authority

G17F freezes **T2 — exact constructor-time codec identity validation**.
`_uses_session_token_codec()` accepts only exact
`ApplicationSessionTokenCodec`, performs one pure exact-object-identity
comparison, returns exact `bool`, and performs zero parsing, clock, entropy,
database, or network work. It exposes no CurrentSessionService private object,
key, or key ID. Two separately constructed codecs are rejected even if their
visible configuration appears equivalent. Rotation must not traverse
`guard._current_session_service._token_codec` itself.

G17F freezes **C1 — guard-owned private replacement-c1 issuance**.
`_issue_replacement_csrf_token()` requires an exact
`_CurrentApplicationSessionProof`, uses the guard-owned existing
`_SessionBoundCsrfTokenCodec`, issues exactly one canonical c1, and performs no
current-session resolution, guard-clock read, verification, or codec/key
exposure. Invalid proof or ordinary issuance failure raises one generic private-
boundary `ValueError` without original detail. Rotation maps ordinary issuance
failure as a pre-commit service failure. No `csrf.py` change is required.

## 10. Rotation public aliases and replacement intent

The future outcome is exact:

```python
type CurrentSessionRotationOutcome = Literal[
    "not_applicable",
    "rotated",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
    "reauthentication_required",
]
```

The K2 rotation-specific Cookie action is exact:

```python
type CurrentSessionRotationCookieAction = Literal[
    "no_cookie_action",
    "retain_cookie",
    "clear_cookie",
    "replace_cookie",
]
```

Historical/current `CookieDisposition` is unchanged.

The public Python application-service replacement intent is:

```python
@dataclass(frozen=True, slots=True, repr=False)
class SessionCredentialReplacementIntent:
    session_cookie_value: str = field(repr=False)
    csrf_token: str = field(repr=False)

    def __post_init__(self) -> None: ...

    def __repr__(self) -> str:
        return "SessionCredentialReplacementIntent()"
```

Both fields require exact built-in `str` and canonical s1/c1 wire syntax. The
implementation reuses the existing same-package private s1 and c1 syntax
parsers under unambiguous private aliases; it does not duplicate regex or
base64 logic. The record proves syntax only.

The cryptographic binding of replacement c1 to new s1 is instead the service-
construction invariant:

```text
one exact issued-token private record
→ one exact new private proof
→ guard-owned c1 issuer
```

The intent excludes Cookie name/flags/Domain/Path/SameSite/Max-Age/Expires/
Priority, HTTP status or headers, Set-Cookie text, user/session/correlation
UUIDs, digest/raw bytes, key IDs, and provider data. It is not a public JSON
schema or generic serializer target. A future BFF may use the session value
only for the HttpOnly `Set-Cookie` header and project only c1 into a no-store
body; React must never receive the session Cookie value. No BFF implementation
is approved.

## 11. Rotation result and exact matrix

The future result is:

```python
@dataclass(frozen=True, slots=True)
class CurrentSessionRotationResult:
    outcome: CurrentSessionRotationOutcome
    cookie_action: CurrentSessionRotationCookieAction
    context: SafeAuthenticatedSessionContext | None = field(repr=False)
    replacement_intent: SessionCredentialReplacementIntent | None = field(
        repr=False
    )

    def __post_init__(self) -> None: ...
```

The lawful matrix is exact:

| Outcome | Cookie action | Context | Replacement intent |
| --- | --- | --- | --- |
| `not_applicable` | `no_cookie_action` | none | none |
| `rotated` | `replace_cookie` | exact safe rotated context | exact intent |
| `rejected` | `no_cookie_action` | none | none |
| `rejected` | `retain_cookie` | none | none |
| `anonymous` | `no_cookie_action` | none | none |
| `invalid_session` | `clear_cookie` | none | none |
| `account_unavailable` | `clear_cookie` | none | none |
| `deletion_pending` | `clear_cookie` | none | none |
| `service_unavailable` | `retain_cookie` | none | none |
| `reauthentication_required` | `clear_cookie` | none | none |

Every other combination raises one generic `ValueError`. In particular,
`rotated` requires both context and intent; denied/failure results carry neither;
service unavailable never clears; and reauthentication required always clears.
The rotation counter is not public result state.

## 12. Public rotation service contract

The future service is exact:

```python
class CurrentSessionRotationService:
    def __init__(
        self,
        mutation_guard: SessionMutationGuard,
        *,
        token_codec: ApplicationSessionTokenCodec,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        uuid_factory: Callable[[], UUID],
    ) -> None: ...

    def __repr__(self) -> str:
        return "CurrentSessionRotationService()"

    def rotate_current_session(
        self,
        request: SessionMutationRequestMetadata,
        *,
        client_metadata: SafeBrowserClientMetadata,
    ) -> CurrentSessionRotationResult: ...
```

Construction requires `type(mutation_guard) is SessionMutationGuard`,
`type(token_codec) is ApplicationSessionTokenCodec`, and callable factories. It
performs exactly one pure
`mutation_guard._uses_session_token_codec(token_codec)` authority check, which
must return exact `True`. It performs zero clock, entropy, UUID, database/UoW,
environment, network, token, or c1 work. Mismatch raises one generic secret-free
`ValueError`.

The operation requires `type(request) is SessionMutationRequestMetadata` and
`type(client_metadata) is SafeBrowserClientMetadata` before guard work. A
caller-object type failure raises one generic `ValueError`. It never accepts
caller-created context, digest, observation time, authorization boolean,
current session UUID, raw User-Agent, IP address, arbitrary metadata mapping,
or database result.

## 13. Guard-result mapping and no-oracle correction

Future rotation maps exactly:

| Guard outcome/action | Rotation result |
| --- | --- |
| `not_applicable / no_cookie_action` | `not_applicable / no_cookie_action` |
| `authorized / retain_cookie` | continue |
| `rejected / no_cookie_action` | `rejected / no_cookie_action` |
| `rejected / retain_cookie` | `rejected / retain_cookie` |
| `anonymous / no_cookie_action` | `anonymous / no_cookie_action` |
| `invalid_session / clear_cookie` | `invalid_session / clear_cookie` |
| `account_unavailable / clear_cookie` | `account_unavailable / clear_cookie` |
| `deletion_pending / clear_cookie` | `deletion_pending / clear_cookie` |
| `service_unavailable / retain_cookie` | `service_unavailable / retain_cookie` |

Every non-authorized mapping has no context or replacement intent and performs
zero event UUID, entropy, token, c1, or auth-UoW work. `not_applicable` remains
explicit.

A guard-classified `invalid_session` is known terminal for this request and maps
to `invalid_session / clear_cookie`. By contrast, the existing database rotation
function's generic `unavailable` intentionally conflates account/session absence
or mismatch, digest mismatch, revoked/expired state, and
`p_observed_at < current_session.last_seen_at`. The last state can be a benign
later concurrent touch while the selected Cookie remains valid.

Therefore a gateway generic unavailable maps only to:

```text
service_unavailable
retain_cookie
no context
no replacement intent
no retry
no second resolution
```

This preserves clear-on-known-terminal and retain-on-generic-or-temporally-
ambiguous semantics, prevents an existence/lifecycle oracle, and lets the next
request naturally re-resolve the selected Cookie.

## 14. Authorized material and temporal prerequisite

After exactly one authorized private guard result, the service validates an
exact `SessionMutationAuthorizationResult` with authorized/retain pairing and an
exact safe context; exact copied 32-byte digest; and exact aware UTC-normalized
guard observation.

Before UUID, entropy, credentials, or UoW work, it requires the complete
relationship:

```text
context.created_at
<= context.last_seen_at
<= guard observed_at
< context.idle_expires_at
<= context.absolute_expires_at
```

This preserves `last_seen_at < idle_expires_at <= absolute_expires_at` while
binding the guard's observation to the context. Failure maps to
`service_unavailable / retain_cookie` with no context or intent and zero event
UUID, credential generation, or auth UoW. It is not automatically
`invalid_session`, because a lawful concurrent touch may have made the safe
context stale.

## 15. Safe metadata mapping

One exact `SafeBrowserClientMetadata` becomes one internal mapping with
`client_kind = "browser"`; `browser_family` and
`operating_system_family` appear only when non-null. The exact allowed keys are
those three names, with exact-string values and no extra key.

Only that mapping enters the existing `ApplicationSessionRotationRequest`,
which retains final 512-byte/storage validation. No raw transport/header object
crosses the boundary.

## 16. Exact future execution order

Future SessionSvc-3B executes exactly:

```text
validate exact request/client_metadata objects
→ construct and validate bounded safe-client metadata mapping
→ call guard._authorize_with_mutation_material exactly once
→ immediately map every non-authorized outcome
→ validate exact authorized context/digest/observed_at
→ validate created/last-seen/observed/idle/absolute temporal relationship
→ call uuid_factory exactly once for session_rotated event ID
→ require exact UUID
→ call ApplicationSessionTokenCodec.issue exactly once
→ validate exact _IssuedApplicationSessionToken
→ validate canonical s1 and exact key/raw/digest shapes
→ require new digest differs from current digest
→ derive user-session-set advisory lock exactly once
→ derive new-session-digest advisory lock exactly once
→ calculate expected idle expiry as min(observed_at + 12h, absolute expiry)
→ construct exact predicted rotated SafeAuthenticatedSessionContext
→ construct exact private _CurrentApplicationSessionProof for new credential
→ call guard._issue_replacement_csrf_token exactly once
→ validate canonical c1 through existing private syntax parser
→ construct exact SessionCredentialReplacementIntent
→ construct exact ApplicationSessionRotationRequest
→ preconstruct exact success, precommit-failure and postcommit-reauth results
→ call auth_uow_factory exactly once
→ enter one AuthPersistenceUnitOfWork
→ access gateway exactly once
→ call rotate_application_session exactly once
→ handle exact unavailable or rotated result
→ commit exactly once only after a fully validated rotated result
→ exit and close UoW
→ return only after successful close
```

No avoidable fallible token, c1, context, intent, or public-result construction
may remain after commit.

## 17. Fresh credential, locks, proof, and predicted context

One issue call yields an exact private `_IssuedApplicationSessionToken` with
canonical s1 wire token, issued key ID, exact copied 32-byte raw session bytes,
and exact copied 32-byte new digest. The new digest must differ from the current
digest.

The predicted rotated context preserves user ID, role, session ID, creation
time, and absolute expiry. It sets:

```text
last_seen_at = guard observed_at
idle_expires_at = min(guard observed_at + 12 hours, absolute_expires_at)
```

It requires `last_seen_at < idle_expires_at <= absolute_expires_at`. There is no
service-side expected rotation counter; the locked database row is authoritative.

The new private proof contains only the issued key ID, raw session bytes, new
digest, and predicted context. It is request-local and used only for one guard-
owned replacement-c1 issue. The user-session-set lock and new-digest lock are
derived once through the existing private helpers.

## 18. Persistence request and result validation

The exact existing `ApplicationSessionRotationRequest` receives:

```text
expected_user_id = authorized context.user_id
current_session_id = authorized context.session_id
current_session_token_hash = private current digest
new_session_token_hash = issued new digest
user_session_set_lock_key = derived current-user lock
new_session_digest_lock_key = derived new-digest lock
safe_client_metadata = exact mapped metadata
observed_at = guard observed_at
session_rotated_event_id = exact generated UUID
correlation_id = request.correlation_id
```

The service calls `uow.gateway.rotate_application_session(rotation_request)`
exactly once.

An exact rotated result must carry the authorized user/session IDs, guard
observation as last-seen, predicted idle expiry, unchanged absolute expiry, and
an exact built-in integer counter in `1..2147483647`. The counter is validation-
only. Only then may commit occur once.

An exact generic unavailable result is fully empty. The service explicitly
rolls back once, exits/closes, then returns service unavailable with retained
Cookie and no context/intent. It never converts the generic result to known
invalidity or reauthentication and never performs a second resolution.

## 19. Commit, rollback, close, and failure state machine

The service internally tracks `commit_attempted` and `commit_succeeded` without
public exposure.

### 19.1 Failure before commit attempt

Guard/material, temporal, UUID, entropy/token, lock, metadata/request/result,
c1, UoW factory/entry/gateway, malformed result, and rotated-result invariant
failures return `service_unavailable / retain_cookie` with no context or intent.
If an active UoW lacks a terminal action, its normal exceptional exit owns
rollback. The service does not issue a second manual rollback.

### 19.2 Explicit generic unavailable

The service calls rollback exactly once, leaves both flags false, closes, and
returns `service_unavailable / retain_cookie`.

### 19.3 Commit call raises

The current UoW attempts its own rollback but cannot prove whether a remote
commit became durable. The service sets `commit_attempted = true`,
`commit_succeeded = false`, performs no retry or second rollback, and returns
`reauthentication_required / clear_cookie` with no context or intent after UoW
exit handling.

### 19.4 Commit returns and close fails

The database is known to contain only the new digest, but replacement delivery
cannot safely be assumed. The service keeps both flags true and returns
`reauthentication_required / clear_cookie` with no context or intent.

### 19.5 Commit and close succeed

Only fully successful commit and close return `rotated / replace_cookie` with
the exact preconstructed predicted context and replacement intent.

Ordinary failures are closed as above. Non-`Exception` `BaseException` values
propagate. No ordinary fallible public construction remains after commit.

## 20. HTTP response-loss boundary

Service completion is distinct from HTTP delivery. Even after a successful
service return, a future BFF response may be lost. G17F preserves no old-token
grace, previous-digest column, server-side raw-token recovery, rotation replay
record, or retry with the old Cookie.

If the browser does not receive the new Cookie, fresh authentication may be
required. If the browser receives the new HttpOnly Cookie but loses only the
response-body c1, a later separately composed CSRF-bootstrap endpoint may issue
a fresh c1 from the new valid Cookie. This is not a SessionSvc-3B delivery
guarantee and authorizes no BFF work.

## 21. Exact call-count contract

The authorized successful maximum is:

```text
1 private guard authorization/material call
1 underlying current-session resolution
1 guard clock
1 old-c1 verification
1 event UUID factory call
1 token entropy call
1 token issue
1 user-session-set lock derivation
1 new-digest lock derivation
1 private new proof
1 replacement-c1 issue
1 auth UoW
1 gateway property access
1 rotation gateway call
1 commit
0 explicit rollback
```

Generic gateway unavailable has the same pre-UoW credential preparation, one
auth UoW, one gateway call, one explicit rollback, and zero commit. Every non-
authorized guard result performs zero event UUID, token entropy/issue, new c1,
or auth UoW.

Every path performs zero second current-session resolution, second Cookie
decode, second touch, second guard clock, retry, provider/network call, direct
SQL/DML, or service-owned audit/log.

## 22. Privacy and secret lifetime

Current digest, new wire token, new raw bytes, new digest, new-digest lock,
private proof, replacement c1, and replacement intent are request-scoped. Only
the new digest may become durable, through the existing rotation function.

All other secret-bearing values are repr-suppressed, absent from errors/logs/
audit/database/report/history/project data, discarded on failure, not cached,
and never stored in `ContextVar`, thread-local, or global state. Database and
audit never receive raw session token/bytes, c1, CSRF HMAC, keys, Cookie header,
User-Agent, or IP address. The only rotation audit remains database-owned
`session_rotated`.

## 23. Future unit acceptance ownership

Future `test_session_mutation_guard.py` owns the private material record matrix
and defensive copy, public-authorize compatibility, one authoritative guard
path, no duplicate resolution/clock/c1 verification, exact codec identity,
equivalent-looking codec rejection, guard-owned new-c1 issuance, private-name
absence, ordinary-Exception closure, `BaseException` propagation, and privacy.

Future new `backend/tests/unit/test_session_rotation.py` owns exact signatures
and fields; metadata families; intent syntax; result matrix; repr/privacy;
constructor types/identity/laziness; input-before-guard ordering; every guard
mapping; complete temporal relationship; UUID/entropy/token/c1 call counts;
issued-record and digest validation; lock/context/metadata/request parity; exact
UoW/gateway order; generic-unavailable retain behavior including later touch;
known-invalid clear behavior; rotated result/counter boundaries; precommit
failures; explicit rollback; commit ambiguity; postcommit close failure; no
fallible postcommit construction; `BaseException` propagation; no retry/second
resolution/touch; and captured-output privacy.

The three current ordered-export owners—`test_session_security.py`,
`test_session_mutation_guard.py`, and `test_session_inventory.py`—must update
from exact 18 to exact 24 names. The new rotation owner independently asserts
the exact 24-name list, producing four executable export owners. Equality must
remain ordered exact-list equality, never set/subset/contains/length-only.

## 24. Future real PostgreSQL acceptance ownership

`backend/tests/integration/test_current_session_service_postgresql.py` remains
the sole full live-database owner. G17G creates no second harness.

Future acceptance covers one valid old Cookie/c1 and successful same-row
rotation; preserved identity/creation/absolute fields; one new digest; immediate
old-digest rejection; new s1 resolving the same UUID; new c1 verifying against
new raw secret; exactly one `session_rotated`; one auth UoW/commit; zero second
resolution/touch; later-lawful-touch generic unavailable retaining the Cookie;
same-session concurrency with at most one success and no terminal claim by the
loser, after which the next normal resolution determines whether the old Cookie
is invalid; new-digest/event collisions; counter ceiling; lifecycle and malformed-
result failures; rollback; controlled commit ambiguity and postcommit-close
failure; no grace or secret persistence/audit; mandatory skips zero; and full
cleanup.

No migration, role, grant, policy, function, table, column, index, or verifier
change belongs to G17G. These are future gates, not G17F execution results.

## 25. Current database and application preservation

G17F changes documentation only. The current database remains:

| Inventory | Current value |
| --- | ---: |
| root | `g16b0001` |
| head | `g16v0011` |
| revisions | 11 |
| business tables | 6 |
| columns | 69 |
| indexes | 31 |
| RLS policies | 25 |
| production functions | 13 |
| auth-function-owner ACL groups | 27 |
| auth-runtime EXECUTE signatures | 11 |
| capability roles | 8 |
| environment login classes | 5 |
| capability-role memberships | 3 |
| environment-login memberships | 5 |
| Engine/Session families | 4 |
| authorization failure categories | 16 |
| security-audit event names | 15 |

The application remains filesystem-backed and PostgreSQL-uncomposed at exactly
30 FastAPI method/path operations and 30 health capabilities. It has no browser
authentication, authentication Cookie, session-inventory or rotation route,
FastAPI CSRF route, or Auth0/OIDC composition.

AuthDB-1/2/3 and SessionSvc-1/2A/2B/3A are implemented but uncomposed.
SessionSvc-3B, its private mutation material, safe metadata, replacement intent,
K2 action/result, and G17G are exact-planned but unimplemented. SessionSvc-3C,
OIDC Core, Auth0, AuthDB-4, BFF, React, report/project PostgreSQL, filesystem
migration, selected sources, operations, recovery, and Gates 2–6 remain future.

## 26. Sequencing and v1.0 roadmap

The immediate sequence is:

```text
G17E Closed
→ G17F exact SessionSvc-3B contract freeze
→ future G17G bounded SessionSvc-3B runtime
→ later SessionSvc-3C exact planning/runtime
```

```mermaid
flowchart TD
    E["G17E SessionSvc-3A<br/>Closed / implemented / uncomposed"] --> F["G17F SessionSvc-3B contract<br/>docs-only freeze"]
    F --> G["G17G SessionSvc-3B runtime<br/>reserved / unapproved"]
    G --> C["SessionSvc-3C<br/>future planning/runtime"]
    G --> CONVERGE["Account/session BFF convergence"]
    C --> CONVERGE
    OIDC["OIDC Core + Auth0<br/>parallel future"] --> CONVERGE
    DB["Engine/Session/UoW + key loading<br/>parallel future"] --> CONVERGE
    CONVERGE --> BFF["FastAPI BFF + React session UX<br/>future"]
    DB4["AuthDB-4 lifecycle<br/>future"] --> GATE2["Gate 2<br/>mandatory / unapproved"]
    DATA["Report/Project PostgreSQL + migration<br/>future"] --> GATE2
    SOURCES["Accepted selected source<br/>future"] --> GATE2
    OPS["Deployment + backup/restore/PITR<br/>future"] --> GATE2
    BFF --> GATE2
```

OIDC Core, Auth0 adapter/configuration/live acceptance, AuthDB-4, Report History
PostgreSQL, Project Records PostgreSQL, filesystem migration, selected-source
methods/runtimes, and hosted operations may proceed only as separately gated
parallel work.

Before account/session BFF composition, SessionSvc-2B, 3A, 3B, required 3C
operations, OIDC Core, Auth0 adapter/configuration, database Engine/Session/UoW
composition, and session/CSRF/OIDC key loading must converge. Before Gate 2,
BFF, React session UX, AuthDB-4, both data stores, migration, export/deletion,
one accepted selected source, hosted deployment, recovery, abuse controls, and
final formative testing must converge.

Gate 1 remains Mixed / Narrow and Closed. Gate 2 is mandatory, unapproved, and
not started. Gate 3 is not started. Gate 4 remains the unstarted repository-
visibility decision. Gate 5 is blocked. Gate 6 is not approved. Source order
remains OpenCritic, IsThereAnyDeal, then Gamalytic.

## 27. Exact documentation material boundary

The G17F material commit may change exactly these 14 Markdown paths:

```text
AGENTS.md
README.md
backend/README.md
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration_contract_freeze.md
docs/phase_6g_g16u_application_session_rotation_runtime_foundation.md
docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
docs/phase_6g_g17b_session_svc_2b_contract_freeze.md
docs/phase_6g_g17c_session_mutation_guard_runtime_foundation.md
docs/phase_6g_g17d_session_svc_3_contract_freeze.md
docs/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md
docs/phase_6g_g17f_session_rotation_contract_freeze.md
```

`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` are excluded from
material and reserved for one exact two-file post-first-push status correction.
A fifteenth material path requires
`STOP — G17F MATERIAL SCOPE EXPANSION REQUIRED`.

## 28. Verification boundary

G17F executes only authority/Git checks and proportional documentation/static
acceptance: exact scope and complete diff review; staged/worktree equality;
`git diff --check`; strict UTF-8 without BOM; LF/final-newline/trailing-
whitespace checks; heading/fence/table/inline-code/Mermaid/link checks; path
portability; commit/tree/parent and G17E identity; 9-path and 6+3 arithmetic;
18+6=24 exports and four owner mapping; private/public consistency; outcome/
Cookie/temporal/call-count/transaction-state consistency; no-oracle and G16H
Cookie consistency; historical preservation; no runtime/configuration/API delta;
no future-success preclaim; privacy scan; fixed-v0.9 read-back; and no binary,
rename, delete, or mode surprise.

The following are **OMITTED — NOT PASSED**: Environment Setup including
Automatic Setup, `pip check`,
Ruff, mypy, pytest, Offline CLI, Alembic execution, PostgreSQL, Docker, frontend,
WebExtension, browser, real Chrome, native download, OIDC/Auth0/email, live
provider/source/model, penetration testing, deployment, backup/restore/PITR,
and Gate 2.

## 29. Fixed v0.9 preservation

Annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom assets. G17F does not move or modify
it.

## 30. Delivery boundary

The authorized delivery is direct fast-forward only from local-only branch
`codex/phase-6g-g17f-session-rotation-contract-freeze`: one exact 14-Markdown-
path material commit, a fresh moved-main guard, fast-forward of clean local
`main`, first main-only push/read-back, then one exact two-file compact status
correction and second main-only push/read-back. The feature branch is never
pushed.

Material identity, first-push success, status identity, and final delivery
success are recorded only after those events. No PR, remote feature branch,
merge commit, rebase, squash, cherry-pick, force push, tag, Release, asset,
repository metadata, visibility, ruleset, or branch-protection action belongs to
G17F.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 31. Explicit non-goals and next boundary

G17F does not implement G17G, SessionSvc-3B/3C, any private guard seam, metadata
or rotation module, token/c1 issuer change, database object, test, verifier,
FastAPI/BFF route, Cookie/header parsing or serialization, React UX, OIDC/Auth0,
AuthDB-4, report/project database persistence, migration, source runtime,
deployment, or Gate 2. It reads no credential, Cookie, database URL, application-
session key, CSRF key, provider dashboard, or private external evidence.

After truthful G17F closure, G17G may become eligible for separate user
approval. G17F creates no successor implementation prompt and grants no runtime
approval.

## 32. Later G17G implementation relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
receives separate explicit approval and implements this exact contract without a
G17F correction. The nine-Python-path and 24-export surfaces, T2 exact codec
identity, C1 guard-owned replacement `c1`, safe browser metadata, private
material, complete temporal prerequisite, generic-unavailable retained Cookie,
precommit/postcommit state machine, and HTTP response-loss boundary are all
honored. SessionSvc-3B is implemented, accepted, uncomposed, and not user-facing.
FastAPI exposes no rotation route, no replacement credential crosses HTTP, and
SessionSvc-3C, OIDC/Auth0/AuthDB-4, BFF/Cookie transport, and React remain
future. G17F remains Closed as the decision-time exact-contract authority.

## 33. Later G17H SessionSvc-3C exact-contract relationship

[G17H](phase_6g_g17h_session_revocation_contract_freeze.md) later freezes the
separate revocation family without changing G17F's rotation-local token,
replacement-`c1`, metadata, `CurrentSessionRotationCookieAction`, replacement
intent, or transaction state machine. SessionSvc-3C reuses the implemented
private guard material and complete temporal prerequisite but performs zero
entropy, token, digest, or replacement-`c1` work. It reuses
`CookieDisposition`, keeps three operation-specific result families, and
distinguishes current/all from one-other commit/close ambiguity. G17I is reserved
but unapproved. G17F remains Closed; G17H is docs-only and creates no current-
application edge.

## Later G17I relationship

G17I separately implements the three G17H revocation operations while preserving
G17F/G17G rotation. `CurrentSessionRotationCookieAction` remains rotation-local;
revocation reuses only `CookieDisposition`. Both services share one private guard-
material path and actor-lock authority, but neither calls the other's public
method. Token issuance, entropy, new digest, and replacement C1 remain rotation-
only. G17F remains Closed planning.
