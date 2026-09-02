# Phase 6G-G16Z — Provider-Neutral SessionSvc-2 Private Current-Session Proof Handoff, Session-Bound CSRF, and Same-Origin Mutation-Guard Critical-Path Decomposition and Exact First-Runtime Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16Z is an approved, planning-only, docs-only authentication/security
architecture slice. It creates zero production runtime, database migration,
PostgreSQL execution, FastAPI composition, Cookie serialization, CSRF runtime,
frontend or WebExtension implementation, and provider execution. It closes only
the SessionSvc-2 critical-path decomposition and exact first-future-runtime
contract.

The verified starting pushed `main` is commit
`29b556d6eab18aed4fb4f0eb463dd8f74e2b8a3d`, titled
`docs: record Phase 6G-G16Y push status`, with tree
`f1eee425f9b3e2325992e0f225dc26f93cca58aa` and sole parent
`6bddbc1e1731951fc4c1da5219e6239707228584`. The latter is the G16Y material
commit, titled `feat: add provider-neutral session security`, with tree
`a359c274f361e58d73f628086912d5480f973495` and sole parent
`69722bf589e8f64c5befb183bbaa59e83e75db22`.

GitHub pushed `main`, this repository's contributor contract, current handoff,
G15, G16H, G16J, G16X, G16Y, closed AuthDB-3 authorities, current source and
tests, and then public/architecture/history documents remain the authority
order. Historical records do not grant new implementation approval.

### G16Z.1 later path-authority correction

[G16Z.1](phase_6g_g16z_1_session_svc_2a_future_path_allowlist_and_existing_export_test_alignment_correction.md)
later corrects only this document's exact future SessionSvc-2A Python-path
allowlist and existing/new file arithmetic. Before that correction, Section 10
omitted the existing `backend/tests/unit/test_session_security.py` even though
its exact ordered package-export assertion must evolve from the current seven
names to G16Z's future ten names during a separately approved SessionSvc-2A
runtime. The current runtime and its seven-name test are correct today.

G16Z Outcome B, the 2A/2B decomposition, security design, public/private API
contract, fixed vector, acceptance matrix, sequencing, closure, and zero-runtime
delivery remain unchanged.

## 2. G16Y closure review

The G16Y closure verdict is **Pass**. Its material commit is a linear 15-path
change with 3,363 additions and 3 deletions. Its pushed-status commit is a
linear two-path change with 180 additions and no deletions. No merge commit,
associated pull request, remote feature branch, or unexpected delivery commit
belongs to that slice.

The current `game_market_intel.authentication` package contains exactly
`__init__.py`, `session_security.py`, and `current_session.py`. Its exact public
export order is `ApplicationSessionTokenCodec`, `SessionHmacKeyring`,
`CurrentSessionService`, `CurrentSessionOutcome`, `CookieDisposition`,
`SafeAuthenticatedSessionContext`, and `CurrentSessionResolution`. It has no
CSRF, mutation-guard, Cookie, or BFF module.

Current source implements a strict canonical `s1` token; one active and zero to
two retiring 32-byte HMAC keys; the 31-day retiring verification boundary; the
`gmi.application-session.v1` digest domain; exact advisory-key domains and
signed-bigint derivation; and repr-safe private records. It owns no
configuration, environment, provider, or database composition.

`CurrentSessionService.resolve()` takes one clock reading, strictly decodes and
digests the token, completes one pre-auth read-only unit of work, independently
validates lifecycle state, performs one auth function-only touch unit of work,
and commits or rolls back before returning only a safe context. It performs no
direct DML, nested unit of work, network call, retry, FastAPI import, Cookie
serialization, or CSRF operation.

`_CurrentApplicationSessionProof` is private, absent from package exports,
`CurrentSessionResolution`, and `SafeAuthenticatedSessionContext`. It is created
only after a valid touch, then released before the public resolution returns. It
is neither cached nor persisted. That discard is the intentional G16Y boundary,
not a defect.

G16Y's tests, PostgreSQL 18.6 acceptance, zero mandatory skips, and cleanup are
repository-recorded historical evidence reported by Codex but not rerun in
G16Z. No runtime result is claimed by this planning slice.

## 3. Relationship to G15/G16H/G16X/G16Y/AuthDB-3

G15 remains the revised-v1.0 product and operating-model authority. G16H remains
the Auth0, OIDC, opaque-session Cookie, CSRF, lifecycle, BFF, and account-policy
architecture authority. G16J remains the AuthDB decomposition authority.
AuthDB-3 is Closed at current database head `g16v0011`.

G16X Outcome B remains the governing provider-neutral service split. G16Y later
implemented and closed only SessionSvc-1. G16Z further decomposes only the G16X
SessionSvc-2 node; it neither reopens G16Y nor changes AuthDB-3. AuthDB-4 remains
a separate, parallel, unapproved planning track.

## 4. Current shipped application versus implemented foundations

The current shipped application is a local Python modular monolith with local
FastAPI and React, an optional loopback unpacked Chrome/Edge WebExtension,
filesystem-backed Automatic Report History and Project Records, one
browser-local Manual Intake draft, and seven selected-game report families. It
has exactly 30 FastAPI operations and 30 health capabilities.

AuthDB-1/2/3 persistence at `g16v0011` and the SessionSvc-1 token, keyring,
current-proof, touch, and safe-context foundation are implemented but
uncomposed, not user-facing, not browser authentication, not a Cookie
implementation, not CSRF, not Auth0/OIDC, and not a FastAPI BFF.

The selected future target remains Bounded Hosted Research Workspace v1.0 under
Model H — Privately Hosted Individual-Account v1.0, with public verified-email
self-registration, private owner-isolated workspaces, Auth0 Customer Identity
Cloud, a FastAPI BFF, opaque server-side application sessions, PostgreSQL
primary persistence, and server-owned provider/model credentials.

## 5. Current private-proof and SessionSvc-2 gap

G16Y correctly releases its request-scoped private proof before returning a
safe public resolution. SessionSvc-2 needs a future same-package private handoff
so CSRF derivation can consume the already-proved raw session secret without
adding raw bytes to the safe context, adding proof to the public resolution,
exporting the proof, returning it to FastAPI, caching it, placing it in a
context variable or thread-local, separately re-decoding a Cookie, or repeating
the pre-auth/touch transaction.

The gap has two distinct security vocabularies: secret-bearing proof and HMAC
bootstrap correctness, and HTTP-adjacent browser request-policy correctness.
G16Z freezes the former first and leaves the latter as a bounded successor.

## 6. Candidate A/B/C/D/E comparison

| Candidate | Scope | Decision | Reason |
| --- | --- | --- | --- |
| A | One combined SessionSvc-2 runtime | Decomposed; rejected as the immediate first runtime | It combines proof/HMAC ownership with HTTP-adjacent policy and two distinct acceptance vocabularies. |
| B | Split SessionSvc-2 into 2A and 2B | Selected | It makes the private seam independently reviewable before request-policy composition. |
| C | Public proof or raw session bytes | Rejected | It widens the secret-bearing boundary and violates the safe public projection. |
| D | Direct FastAPI CSRF/BFF implementation | Rejected | It would invent HTTP composition before the provider-neutral proof and CSRF core exists. |
| E | OIDC Core or SessionSvc-3 first | Not selected as the immediate next runtime | Browser bootstrap still needs CSRF bootstrap, and mutations must not be exposed without the guard. |

Candidate A is not permanently rejected; it is decomposed. OIDC and AuthDB-4
planning may still proceed on separate tracks. Candidate C's examples—public
proof fields, raw-session context fields, exported proof, a public
`resolve_with_proof`, or delivery-layer secret return—remain expressly
forbidden.

## 7. Terminal Outcome B

**Outcome B — Split SessionSvc-2 into two bounded runtime candidates and freeze
SessionSvc-2A as the exact first future runtime contract.**

SessionSvc-2A is **Private Current-Session Proof Handoff and Session-Bound CSRF
Token Bootstrap Core**. SessionSvc-2B is **Same-Origin JSON Mutation
Authorization Guard**. Both have no final implementation phase number, remain
unapproved, unimplemented, and not started.

Their Chinese descriptive names are **私有当前会话证明交接与会话绑定 CSRF
令牌引导核心** and **同源 JSON 变更授权防护**, respectively.

## 8. SessionSvc-2A / SessionSvc-2B decomposition

SessionSvc-2A owns the private proof-bearing result inside the authentication
package, public `CurrentSessionService.resolve()` compatibility, a separate CSRF
HMAC keyring, a strict private `c1` codec, proof-bound issue/verify, a safe
bootstrap service/result, unit acceptance, and extension of the existing
explicit PostgreSQL bootstrap acceptance.

SessionSvc-2B will own method classification, same-origin policy, Origin,
Referer fallback, Fetch Metadata, parsed media-type enforcement, proof-bound
`c1` verification, and a closed mutation decision. It will not own raw HTTP
collection, Cookie parsing, route mapping, or FastAPI composition.

## 9. Selected SessionSvc-2A first runtime candidate

SessionSvc-2A is the exact first future runtime candidate after G16Z. It is not
approved, implemented, or started. It owns no Origin/Referer/Fetch Metadata
policy, HTTP method or content-type classification, request parsing, FastAPI
dependency or route, Cookie serialization, React, OIDC, Auth0, or SessionSvc-3
behavior.

## 10. Exact future paths

The exact future SessionSvc-2A production/test paths are:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/current_session.py
backend/src/game_market_intel/authentication/csrf.py
backend/tests/unit/test_current_session_service.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_csrf.py
backend/tests/integration/test_current_session_service_postgresql.py
```

The future runtime modifies exactly five existing files:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/current_session.py
backend/tests/unit/test_current_session_service.py
backend/tests/unit/test_session_security.py
backend/tests/integration/test_current_session_service_postgresql.py
```

It creates exactly two new files:

```text
backend/src/game_market_intel/authentication/csrf.py
backend/tests/unit/test_session_csrf.py
```

These are exactly seven future Python source/test paths. It creates no other
Python file. The existing explicit PostgreSQL integration script must be
extended rather than duplicating its task cluster, bootstrap, and cleanup
machinery. No `mutation_guard.py`, `cookie.py`, `bff.py`, `middleware.py`,
`origin.py`, `request.py`, verifier, Alembic, configuration, or dependency file
belongs to 2A.

The separately approved future 2A runtime must update the expected package
export value inside the existing
`test_package_exports_are_exact_ordered_and_secret_minimized` test. It must
retain ordered exact-list equality, retain the original seven names and their
order, append the three G16Z public names in their frozen order, preserve the
existing private-name absence checks, and extend those checks for
`_CurrentSessionProofResolution`, `_CurrentApplicationSessionProof`,
`_CsrfHmacKeyRecord`, `_SessionBoundCsrfTokenCodec`, and `_DecodedCsrfToken` as
appropriate. Deletion, skipping, subset checks, and unordered comparisons do
not satisfy the future contract. G16Z.1 itself changes no test.

## 11. Future package exports and private names

The current seven exports retain their exact order; 2A appends three names:

```python
__all__ = [
    "ApplicationSessionTokenCodec",
    "SessionHmacKeyring",
    "CurrentSessionService",
    "CurrentSessionOutcome",
    "CookieDisposition",
    "SafeAuthenticatedSessionContext",
    "CurrentSessionResolution",
    "CsrfHmacKeyring",
    "SessionCsrfBootstrapService",
    "SessionCsrfBootstrapResult",
]
```

The exact new private names are `_CsrfHmacKeyRecord`,
`_SessionBoundCsrfTokenCodec`, `_DecodedCsrfToken`, and
`_CurrentSessionProofResolution`. Existing
`_CurrentApplicationSessionProof` remains private. None enters `__all__`; the
`c1` codec remains package-private. No public `CsrfToken`,
`CurrentSessionProof`, `RawSessionSecret`, `resolve_with_proof`,
`SessionMutationGuard`, or `AuthenticationMiddleware` is selected.

## 12. Private current-session proof handoff

Future 2A adds this exact module-private record and method:

```python
@dataclass(frozen=True, slots=True)
class _CurrentSessionProofResolution:
    resolution: CurrentSessionResolution
    proof: _CurrentApplicationSessionProof | None = field(repr=False)

def _resolve_with_proof(
    self,
    session_cookie: str | None,
    *,
    correlation_id: UUID,
) -> _CurrentSessionProofResolution: ...
```

An authenticated resolution has one exact `_CurrentApplicationSessionProof`;
its context is or equals `resolution.context`, including identical IDs, role,
and timestamps. Every other outcome has `proof is None`. The proof field is
repr-suppressed; the record is request-scoped, private, has no serialization
method, and is never cached, persisted, globally stored, or placed in a
thread-local/context variable.

Only `SessionCsrfBootstrapService` may call the private method from another
module in the same `authentication` package. No second pre-auth read, touch, or
proof reconstruction is permitted.

## 13. Public resolve compatibility

The public signature remains exact:

```python
class CurrentSessionService:
    def resolve(
        self,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> CurrentSessionResolution: ...
```

Future `resolve()` delegates once to `_resolve_with_proof()` and returns only
`proof_resolution.resolution`; the local wrapper and proof fall out of scope.
All existing one-clock, pre-auth-exit, auth-touch, commit/rollback, outcome,
Cookie-disposition, and safe-context behavior remains byte-semantically
equivalent. No proof property or public proof-returning method is added.

## 14. CSRF HMAC keyring

The exact future public constructor is:

```python
class CsrfHmacKeyring:
    def __init__(
        self,
        *,
        active_key_id: str,
        active_key_bytes: bytes,
        retiring_keys: tuple[tuple[str, bytes, datetime], ...] = (),
    ) -> None: ...
```

This is a separate family from `SessionHmacKeyring`; it cannot accept, wrap, or
reuse that instance. It has exactly one active key and zero to two retiring
keys; unique case-sensitive IDs matching `[A-Za-z0-9_-]{1,16}`; exact `bytes`
type; exactly 32 bytes per key; and defensive copies. It retains no mutable
caller collection and exposes no key collection, material accessor,
serialization, environment/secret-manager loader, or global singleton.

The active key issues and verifies and has no retirement timestamp. Retiring
keys never issue, require an aware-UTC timestamp, and verify only when
`retired_at <= observed_at < retired_at + 31 days`. Exact day 31, pre-retirement,
unknown, removed, expired, naive-datetime, overflow, and invalid configuration
cases fail closed. The safe repr is exactly `CsrfHmacKeyring()` and reveals no
ID, key, timestamp, count, or dependency repr. Cross-deployment ID non-reuse and
independent key generation remain deployment responsibilities; G16Z selects no
environment variable, vendor, or key value.

## 15. c1 wire-token contract

The exact wire form is:

```text
c1.<key_id>.<base64url-no-padding(32-byte HMAC)>
```

`c1` is literal and case-sensitive. The key ID is case-sensitive and matches
`[A-Za-z0-9_-]{1,16}`. The payload is canonical RFC 4648 base64url without
padding, exactly 43 ASCII characters. The whole exact `str` is ASCII-only, has
exactly three components and two literal periods, contains no whitespace or
Unicode/confusable substitution, and is 48–63 ASCII characters.

Issuance requires the exact private proof, uses only
`proof.raw_session_bytes`, selects only the active CSRF key, uses no entropy or
clock, and is deterministic for the same secret and key. Verification strictly
parses canonical `c1`, selects an active or eligible retiring key, requires a
caller-supplied aware-UTC `observed_at`, recomputes from proof bytes, compares
the exact 32-byte HMAC with `hmac.compare_digest`, and returns only `bool`.
Malformed, unknown, removed, pre-retirement, and expired cases expose the same
`False` result.

## 16. gmi.csrf.v1 HMAC contract

The repository-defined HMAC is exact:

```text
HMAC-SHA-256(
    csrf_hmac_key,
    ASCII("gmi.csrf.v1")
    || 0x00
    || raw_32_session_bytes
)
```

Its output is exactly 32 bytes. The domain, delimiter, and session binding are
repository decisions. The CSRF token is not an application-session bearer
token, establishes no authentication, replaces no current-session proof, and
is returned only after a valid proof. Session rotation requires a new token;
CSRF-key rotation may change the token while the application session remains.

## 17. Exact fixed vector

Future tests must store these values as literals rather than calculating the
expected value through the implementation under test:

```text
raw session bytes (hex):
000102030405060708090a0b0c0d0e0f
101112131415161718191a1b1c1d1e1f

CSRF key:
0x02 repeated 32 times

key ID:
csrf_1

HMAC digest hex:
521b048d493a0bbcb14d34d2fc90997d1d49d3d1b39fc99c3ea4038530a5f5ea

canonical payload:
UhsEjUk6C7yxTTTS_JCZfR1J09Gzn8mcPqQDhTCl9eo

canonical token:
c1.csrf_1.UhsEjUk6C7yxTTTS_JCZfR1J09Gzn8mcPqQDhTCl9eo

exact token length:
53
```

Python execution is prohibited in G16Z. The literal is planning authority and
runtime-vector execution is **OMITTED — NOT PASSED**.

## 18. Private c1 records

The exact private records are:

```python
@dataclass(frozen=True, slots=True)
class _CsrfHmacKeyRecord:
    key_id: str = field(repr=False)
    key_bytes: bytes = field(repr=False)
    state: Literal["active", "retiring"] = field(repr=False)
    retired_at: datetime | None = field(repr=False)

@dataclass(frozen=True, slots=True)
class _DecodedCsrfToken:
    key_id: str = field(repr=False)
    csrf_hmac: bytes = field(repr=False)
```

Both validate exact field types and lengths, normalize aware timestamps to UTC,
defensively copy bytes, suppress every field from repr, remain module-private
and outside `__all__`, and have no JSON, mapping, model-dump, persistence, or
logging method. No `_IssuedCsrfToken` record is selected; issue returns one
canonical string only inside the trusted package flow.

## 19. SessionCsrfBootstrapService

The exact future public API is:

```python
class SessionCsrfBootstrapService:
    def __init__(
        self,
        current_session_service: CurrentSessionService,
        *,
        csrf_keyring: CsrfHmacKeyring,
    ) -> None: ...

    def bootstrap(
        self,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> SessionCsrfBootstrapResult: ...
```

Dependencies are exact types, are not invoked at construction, and cause no
database connection, clock read, UUID generation, environment read, or network
call. The safe repr is `SessionCsrfBootstrapService()`.

Bootstrap validates caller types, invokes
`CurrentSessionService._resolve_with_proof()` exactly once, preserves any
non-authenticated resolution with no token, requires one exact proof for an
authenticated result, issues one canonical `c1` using the active CSRF key,
releases the proof, and returns only the safe result. It performs no additional
clock call, UUID generation, unit of work, touch, query, or network call.

## 20. SessionCsrfBootstrapResult and failure mapping

The exact future result is:

```python
@dataclass(frozen=True, slots=True)
class SessionCsrfBootstrapResult:
    session_resolution: CurrentSessionResolution
    csrf_token: str | None = field(repr=False)
```

Authenticated means a canonical `c1` token and complete safe context. Every
other outcome means no token. The safe result repr never includes the token.
Its exact safe direction is `SessionCsrfBootstrapResult(...)`.
Unexpected proof/result invariant or issuance failure after a valid session
maps to `CurrentSessionResolution(outcome="service_unavailable",
cookie_disposition="retain_cookie", context=None)` plus `csrf_token=None`, with
no original exception exposed.

Ordinary mappings remain exact: anonymous / `no_cookie_action`; invalid session,
account unavailable, and deletion pending / `clear_cookie`; service unavailable
/ `retain_cookie`; all with no CSRF token. The service does not construct HTTP,
choose status, set cache headers, read Cookie headers, select duplicate Cookies,
serialize `Set-Cookie`, clear a browser Cookie, parse origin metadata, inspect
media type, or authorize a mutation.

## 21. Secret/privacy/repr boundary

A `c1` value may be delivered only by a later no-store BFF response and must
remain React process-memory-only. It must never be a Cookie or enter
localStorage, sessionStorage, IndexedDB, PostgreSQL, report/history data,
Project Records, logs, errors, audit events, or repr output. Raw session bytes,
CSRF key material, decoded HMACs, key IDs in keyring repr, proof, and dependency
reprs remain private.

SessionSvc-2A alone is not complete CSRF protection. Complete enforcement
requires accepted SessionSvc-2B request guarding plus FastAPI BFF composition.

## 22. Future unit acceptance matrix

Future 2A acceptance must cover:

- public resolve compatibility; exact private result; proof/context parity;
  non-authenticated proof absence; repr/export privacy; one clock, one pre-auth
  unit of work, one auth unit of work, no repeated touch or cache;
- one active and zero/one/two retiring keys; invalid counts, IDs, key types and
  lengths; duplicate IDs; active issue/verify; retiring verify-only;
  pre-retirement and exact 31-day rejection; defensive copies; safe repr and
  separate keyring types;
- the exact fixed vector; key-ID limits; bad version/components/padding/alphabet,
  length, Unicode, whitespace, controls and noncanonical encoding;
  `hmac.compare_digest`; active/retiring verification; indistinguishable false
  results; no persistence, environment, or network;
- every current-session outcome; invariant mismatch; codec failure; exactly one
  current-service call; no extra clock/unit of work/UUID; token repr suppression;
  safe-context and Cookie-disposition preservation.

These gates are frozen, not executed by G16Z.

## 23. Future PostgreSQL acceptance and current verifier preservation

The existing explicit SessionSvc-1 PostgreSQL acceptance is the future owner.
It must prove that a valid stored session yields one touch, one private proof,
and one `c1` token, while raw session bytes, the token, and the CSRF HMAC key
never enter PostgreSQL. Invalid, revoked, expired, account, touch-unavailable,
collision, and storage-failure states yield no token. Mandatory skips must be
zero and cleanup must pass. Ordinary pytest remains database-free.

The existing PostgreSQL foundation verifier remains byte-identical. Future 2A
adds zero revision, table, column, index, policy, function, role, grant,
persistence protocol/adapter/unit-of-work, dependency/configuration, FastAPI
operation/health capability, frontend, or WebExtension delta. These are future
acceptance gates, not G16Z passes.

## 24. SessionSvc-2B successor boundary

SessionSvc-2B, **Same-Origin JSON Mutation Authorization Guard**, remains
unapproved, unimplemented, not started, and without a final phase number. It
will consume one private current-session proof, one supplied `c1` token, one
CSRF-key verification time, and provider-neutral request metadata. It must not
import FastAPI or Starlette `Request`.

The metadata includes at least method, trusted expected hosted origin, Origin or
absence, Referer or absence, `Sec-Fetch-Site` or absence, parsed media type,
`X-GMI-CSRF` or absence, selected application-session Cookie value or absence,
and correlation UUID. Exact public API names, origin parser, canonical
host/port rules, duplicate-header contract, and safe-method behavior remain its
own later exact-contract responsibility.

## 25. Origin/Referer/Fetch Metadata/content-type responsibility split

2B owns safe methods `GET`, `HEAD`, and `OPTIONS`; disabled `TRACE`; protected
`POST`, `PUT`, `PATCH`, and `DELETE`; exact same-origin Origin when present;
exact-origin Referer fallback only when Origin is absent; `Sec-Fetch-Site`
exactly `same-origin`; parsed media type exactly `application/json`; valid
current proof; valid proof-bound `c1`; and a closed decision.

It rejects missing/cross-site Fetch Metadata, `Origin: null`, foreign Origin,
foreign or missing fallback Referer, missing Origin and Referer, `text/plain`,
form, multipart or other simple mutation content, unknown methods, `TRACE`, and
missing/invalid `c1`.

The later BFF owns raw header collection, duplicate detection, Cookie parsing,
selection of exactly one `__Host-gmi_session`, body-size handling, HTTP status
and envelope mapping, response headers, `Set-Cookie`, and route composition. 2A
claims none of these controls exist.

## 26. SessionSvc-3/OIDC/Auth0/AuthDB-4/BFF sequencing

The dependency sequence is:

```text
AuthDB-1/2/3 persistence
→ G16Y SessionSvc-1
→ G16Z planning
→ future SessionSvc-2A
→ future SessionSvc-2B
```

After accepted 2A, 2B exact planning/runtime and OIDC Core exact planning may
proceed as separate tracks. SessionSvc-3 may be planned after G16Z and
implemented after private proof ownership is stable, but no HTTP mutation may
be exposed before 2B and the BFF.

FastAPI BFF authentication composition remains blocked until 2B, OIDC Core,
Auth0 adapter/configuration, and approved database pool/unit-of-work composition
are accepted. AuthDB-4 exact planning may continue in parallel, is not required
for 2A, and is not implemented by G16Z. Provider network calls remain forbidden
inside pre-auth, auth-function, and authenticated-owner units of work.

## 27. Dependency/configuration/database/API preservation

G16Z changes documentation only. Database head remains `g16v0011`: 11
revisions, 6 business tables, 69 columns, 31 indexes, 25 policies, 13 production
functions, 27 logical auth-function-owner ACL groups, and 11 auth-runtime
EXECUTE signatures. Authentication/storage Python, tests, integration scripts,
verifier, migrations, configuration, `.env.example`, `pyproject.toml`, API,
frontend, and WebExtension remain unchanged. FastAPI remains exactly 30
operations and 30 health capabilities and stays filesystem-backed and
PostgreSQL-uncomposed.

The preserved inventory is also stated without product-label shorthand:
`30 operations` and `30 health capabilities`.

## 28. Source-method parallelism

The official-source review and repository-source review may proceed in parallel
because neither mutates runtime. Official sources establish mechanisms and
guidance; repository source establishes existing ownership and constraints. A
repository decision does not become an external fact, and external guidance
does not silently select repository API names, paths, windows, or sequencing.

Public official sources were retrieved on **2026-09-02**:

| Source | Classification | Supported use |
| --- | --- | --- |
| [Python `hmac`](https://docs.python.org/3/library/hmac.html) | Library mechanism | HMAC-SHA-256 availability and `hmac.compare_digest` for verification comparisons. |
| [Python `base64`](https://docs.python.org/3/library/base64.html) | Library mechanism | URL-safe base64 alphabet and strict decoding facilities. |
| [RFC 2104](https://www.rfc-editor.org/rfc/rfc2104.html) | Standard mechanism | HMAC construction. |
| [RFC 4648](https://www.rfc-editor.org/rfc/rfc4648.html) | Standard mechanism | Base64url alphabet, canonical encoding, and context-dependent padding omission. |
| [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) | Security guidance | Session-dependent signed tokens, custom headers, Origin/Referer checks, Fetch Metadata, and rejecting simple mutation content types. |
| [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) | Security guidance | Server-side session meaning and protection of session identifiers. |
| [RFC 6454](https://www.rfc-editor.org/rfc/rfc6454.html) | Standard mechanism | Web origin as scheme, host, and port and the Origin header model. |
| [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) | Current HTTP semantics standard | Safe method semantics and Referer field semantics. |
| [W3C Fetch Metadata Request Headers](https://www.w3.org/TR/fetch-metadata/) | Web standard | `Sec-Fetch-Site` request-context values. |
| [HTTP State Management Mechanism draft](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html) | Dated work in progress | Current Cookie, SameSite, Secure, HttpOnly, and `__Host-` direction; not a final standard claim. |

The `c1` prefix, `gmi.csrf.v1` domain, 31-day window, 2A/2B split, type names,
paths, result mapping, fixed vector, and sequence are repository decisions. The
choice to combine signed session binding with same-origin/browser metadata
defenses is an explicit repository inference from layered official guidance;
none of those sources mandates this exact product decomposition.

## 29. Full v1.0 roadmap relationship

SessionSvc-2A, SessionSvc-2B, SessionSvc-3, OIDC Core, Auth0 adapter and tenant
configuration, AuthDB-4, FastAPI BFF, React account/session UX, report/project
PostgreSQL, filesystem migration, selected-source runtime, deployment/recovery,
and Gates 2–6 remain future. G16Z narrows one security critical path without
expanding the current product promise or changing G15's source portfolio,
operating model, or gates.

## 30. Explicit non-goals

G16Z does not implement private proof handoff, `c1`, a CSRF keyring, bootstrap,
mutation guard, origin/referrer parser, Fetch Metadata or content-type
enforcement, SessionSvc-3, OIDC, Auth0, BFF, authentication middleware, Cookie
mutation, React UX, AuthDB-4, provider receipts, operator controls, account
deletion, report/project PostgreSQL, filesystem migration, selected-source
runtime, deployment, recovery, or Gate 2.

It does not choose environment names, secret-manager products, deployment keys,
Origin normalization shortcuts, SessionSvc-2B API names, or a successor phase
number. It does not approve or start any future runtime and must not generate a
successor implementation prompt.

## 31. Verification boundary

Executed G16Z gates are documentation/static only: exact material scope and Git
diff review; staged/worktree equality; whitespace/diff checks; strict UTF-8
without BOM, LF, final newline, headings, fences, tables, inline code, Mermaid,
relative/official links, terminology, literal vector, privacy, and runtime-
preservation scans.

The following are **OMITTED — NOT PASSED**: Automatic Setup, Python environment
execution, `pip check`, Ruff, mypy, pytest, Alembic execution, PostgreSQL,
Docker, CLI, frontend, WebExtension, browser, real Chrome, native download,
SessionSvc-2A runtime and vector execution, SessionSvc-2B runtime, SessionSvc-3
runtime, OIDC, Auth0, OAuth, email, live provider, penetration testing,
deployment, backup/restore/PITR, and Gate 2. Historical G16Y evidence was not
rerun and is not G16Z execution.

Gate 1 remains Mixed / Narrow and Closed. Gate 2 remains mandatory, unapproved,
and not started.

## 32. Fixed v0.9 preservation

Annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`,
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G16Z does not move
the tag or change that Release.

## 33. Delivery boundary

The authorized path is direct fast-forward delivery from local-only branch
`codex/phase-6g-g16z-csrf-contract-freeze`: material commit, fresh moved-main
guard, fast-forward of local `main`, first main-only push and read-back, then an
exact two-file compact status correction and second main-only push. The feature
branch remains local-only.

No pull request, remote feature branch, merge commit, rebase, squash,
cherry-pick onto `main`, force push, tag, Release, asset, repository metadata,
visibility, ruleset, or branch-protection action belongs to this slice. Commit
identities and push/read-back claims are recorded only after those events in the
status correction.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 31. Later G17A implementation relationship

[G17A](phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
later implements and accepts exactly SessionSvc-2A. G16Z's Outcome B remains
governing: the private proof handoff and session-bound CSRF bootstrap are now
implemented but uncomposed, while SessionSvc-2B same-origin JSON mutation
guarding remains future. G17A does not rewrite this document's decision-time
contract or widen it into browser delivery or request enforcement.

## 32. Later G17B SessionSvc-2B contract-freeze relationship

[G17B](phase_6g_g17b_session_svc_2b_contract_freeze.md) later selects Outcome A
for G16Z's bounded successor and freezes one exact future provider-neutral
`mutation_guard.py` contract. It resolves final public names, private trusted
origin, parser policy, metadata-first ordering, call counts, outcomes, Cookie
dispositions, privacy, five-path scope, and acceptance ownership. G17A.1's
material commit remains a truthful byte-identical `R100` rename; this later
append changes only the current compact-path document after that event. G17B
implements no runtime, test, database, configuration, API, or browser behavior.

## 33. Later G17C SessionSvc-2B implementation relationship

[G17C](phase_6g_g17c_session_mutation_guard_runtime_foundation.md) later
implements and accepts exactly G17B's bounded successor under G16Z's governing
Outcome B. The proof handoff and c1 bootstrap from SessionSvc-2A and the
same-origin mutation guard from SessionSvc-2B are now implemented but remain
uncomposed. No browser Cookie, route, BFF request edge, or complete browser CSRF
protection is added. SessionSvc-3 remains future, and G16Z's decision-time body
and frozen 2A/2B decomposition remain unchanged.

## 34. Later G17D SessionSvc-3 contract-freeze relationship

[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md) later plans the separate
SessionSvc-3 node without modifying SessionSvc-2A or SessionSvc-2B. Both 2A and
2B remain implemented and uncomposed. G17D freezes 3A inventory/current-marker
as the exact first future contract, reserves unapproved G17E, and leaves 3B/3C
as descriptive future boundaries. It adds no browser Cookie, route, BFF request
edge, runtime, or complete browser CSRF behavior; G16Z's decision-time split is
unchanged.
