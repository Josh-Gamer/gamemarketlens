# Phase 6G-G16X — Provider-Neutral Session Security, Current-Session Proof, Session Bootstrap, and CSRF Critical-Path Decomposition and Exact First-Runtime Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16X is an explicitly approved docs-only, planning-only
authentication/security architecture slice. It performs critical-path
decomposition and freezes one exact future runtime contract. It creates zero
production runtime, database migration, PostgreSQL execution, provider
execution, FastAPI composition, Cookie mutation, frontend implementation, or
deployment behavior.

The verified starting pushed `main` is exact commit
`28cb85267e33b06c054f4227c970bc7394fe5724`, title
`docs: record Phase 6G-G16W.1 push status`, tree
`15a922f8425243ad2ff61fa0c859dea9adadfe86`, with sole parent
`a5f0303f5d2e04452bcd42273f7af0543f96edcc`. Native fetch, direct remote, and
GitHub branch read-back agree on that identity with zero/zero ahead/behind. All
registered worktrees are clean, the exact G16X feature-branch name was free
locally and remotely, and no moved-main condition existed before branch
creation.

Authority remains ordered as pushed `main`, `AGENTS.md`,
`PROJECT_HANDOFF.md`, current planning and implementation subjects, production
source and migrations, tests and verifier, then public architecture and
historical records. Planning does not become current runtime without a
separately approved implementation slice.

## 2. G16W.1 closure review

The bounded G16W.1 closure verdict is **Pass**. Its material commit is
`a5f0303f5d2e04452bcd42273f7af0543f96edcc`, title
`docs: align G16W session-management authority`, tree
`ba5e3b4490d3b1ecfc074235771cc5040379fc11`, sole parent
`d45b60ec5b00ad64b4ce7e3caacbd8a4352baff6`. It changes exactly three paths
with 261 additions and 21 deletions. Its status commit is the starting commit
above and changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` with 132 additions and one deletion.

The linear source and authority now agree on the implemented contract:

```text
actor mutation lock order:
expected user row FOR UPDATE
→ per-user session-set advisory transaction lock
→ current actor session row FOR UPDATE

session-summary display order:
last_seen_at DESC
→ created_at DESC
→ session_id ASC

revoke-all active-row lock order:
session_id ASC

function hardening:
LANGUAGE plpgsql
VOLATILE
PARALLEL UNSAFE
STRICT
SECURITY DEFINER
non-LEAKPROOF
owner gmi_auth_function_owner
search_path pg_catalog, gmi, pg_temp
PUBLIC EXECUTE absent
```

G16W runtime remains **Pass and Closed**. The AuthDB-3 persistence/database
family remains **Closed**, current database head remains `g16v0011`, and the
current application remains filesystem-backed and PostgreSQL-uncomposed at 30
operations and 30 health capabilities. Historical G16W runtime gates were not
rerun or reclaimed as G16X evidence.

## 3. Relationship to governing authorities

- G15 remains overall Bounded Hosted Research Workspace v1.0 and Model H
  authority.
- G16A remains PostgreSQL persistence, canonical-artifact, and filesystem-
  migration architecture authority.
- G16H remains governing authority for Auth0 selection, opaque-token,
  Cookie/CSRF, account-lifecycle, BFF, and React sequencing.
- G16J remains the broad AuthDB-1 through AuthDB-4 decomposition authority.
- G16S, G16U, and G16W implement the uncomposed AuthDB-3A, AuthDB-3B, and
  AuthDB-3C persistence contracts.
- G16W.1 remains the exact documentation correction for G16W lock order and
  function hardening.

G16X decomposes only the broad provider-neutral session-service node. It does
not rewrite any decision-time history or make AuthDB-4, OIDC, Auth0, BFF,
Cookie, CSRF, or React behavior current.

## 4. Current shipped application versus implemented foundation

The current shipped application is still the local Python modular monolith,
local FastAPI, React, optional loopback unpacked Chrome/Edge WebExtension,
filesystem-backed Automatic Report History and Project Records, one browser-
local Manual Intake draft, seven selected-game report families, 30 FastAPI
method/path operations, and 30 health capabilities.

Current FastAPI imports no provider-neutral session service, constructs no
PostgreSQL Engine or security Session-family bundle, opens no PostgreSQL
connection, runs no Alembic migration, decodes no authentication Cookie,
issues no application-session token, implements no CSRF, exposes no account or
session route, and calls no Auth0 endpoint.

The implemented but uncomposed database authority remains exact root
`g16b0001`, head `g16v0011`, 11 revisions, 6 business tables, 69 columns, 31
indexes, 25 RLS policies, 13 production functions, 27 auth-function-owner ACL
groups, 11 auth-runtime EXECUTE signatures, 8 capability roles, 5 environment
login classes, 3 capability-role memberships, 5 environment-login
memberships, 4 Engine/Session families, 16 authorization-failure categories,
and 15 security-audit event names.

## 5. Current unresolved provider-neutral service gap

AuthDB-3 closure does not provide browser authentication. Production source
contains persistence projections, function-only mutation gateways, and
transaction owners, but no `authentication` package and no application-
session codec, session HMAC keyring, raw-token issuer, digest owner, stable
advisory-key derivation, current-session proof orchestration, safe session
context, CSRF core, or session-lifecycle application service.

The unresolved critical path is therefore a service boundary above existing
persistence and below future HTTP/provider composition. It must own secret-
bearing mechanics and database orchestration without placing either inside
FastAPI, storage adapters, SQLAlchemy mappings, React, the WebExtension, or
`config.py` global side effects.

## 6. Candidate A/B/C/D/E comparison

| Candidate | Boundary | Decision | Reason |
| --- | --- | --- | --- |
| A — one broad authentication-service slice | token, proof, CSRF, OIDC, lifecycle, Cookie and BFF together | Rejected | multiple transaction owners, secret classes, request policies, and delivery surfaces prevent one independently reviewable boundary |
| B — split provider-neutral session services | three bounded service candidates | Selected | establishes proof before mutation guard and lifecycle exposure while preserving independent acceptance |
| C — OIDC Core first | state, nonce, PKCE, discovery, JWKS and token validation | Rejected as immediate ordering | an OIDC callback cannot safely complete application-session bootstrap before provider-neutral token and current-proof ownership exists |
| D — AuthDB-4 first | provider events, operator controls and deletion persistence | Not required before SessionSvc-1 planning | AuthDB-4 exact docs-only planning may proceed independently; its runtime is outside G16X |
| E — direct FastAPI BFF composition | routes, Cookie, middleware and inventory delta | Rejected | provider-neutral token, proof, and CSRF contracts do not yet exist |

## 7. Terminal Outcome B

**Outcome B — Split provider-neutral session work into three bounded runtime
candidates and freeze SessionSvc-1 as the exact first future runtime contract.**

SessionSvc-1 receives an exact future contract only. SessionSvc-2 and
SessionSvc-3 receive bounded successor definitions but no final implementation
phase number, implementation approval, runtime, or started status.

## 8. Exact three-slice service decomposition

```text
SessionSvc-1:
Opaque Application-Session Token, Keyring, Current-Session Proof,
Touch, and Safe Session Context Foundation

SessionSvc-2:
Session-Bound CSRF Token and Same-Origin Mutation Guard

SessionSvc-3:
Own-Session Inventory/Current Marker, Rotation, Logout,
Revoke-One, and Revoke-All Application Orchestration
```

SessionSvc-1 proves one current application session and returns a closed safe
result. SessionSvc-2 consumes an already-proved request-scoped session secret
inside the trusted package boundary to validate state-changing requests.
SessionSvc-3 consumes the trusted context and SessionSvc-2 mutation decision to
expose existing persistence safely to later BFF composition.

## 9. Selected SessionSvc-1 first runtime candidate

SessionSvc-1 is first because every future browser-session bootstrap, CSRF
binding, current marker, rotation, logout, and own-session mutation depends on
one authoritative mapping from an untrusted opaque Cookie value to a validated,
touched, safe current-session context. It can be implemented and accepted with
offline fakes plus existing persistence protocols, without provider calls,
FastAPI routes, Alembic changes, frontend changes, or a new dependency.

The future runtime candidate remains unapproved, unimplemented, and not
started. G16X freezes its contract but grants no runtime authority.

## 10. Future module ownership and exact planned paths

The future SessionSvc-1 implementation boundary is exactly:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/session_security.py
backend/src/game_market_intel/authentication/current_session.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_current_session_service.py
backend/tests/integration/test_current_session_service_postgresql.py
```

`session_security.py` owns token parsing/issuance, immutable keyring validation,
digest derivation, stable advisory-key derivation, and secret-bearing internal
records. `current_session.py` owns UoW-factory protocols, lifecycle validation,
touch orchestration, safe context, closed outcomes, and Cookie disposition.
The package root exports only safe context/result types and the service entry
points. Secret-bearing records are module-private and absent from package
`__all__`.

The future public names are exactly `ApplicationSessionTokenCodec`,
`SessionHmacKeyring`, `CurrentSessionService`, `CurrentSessionOutcome`,
`CookieDisposition`, `SafeAuthenticatedSessionContext`, and
`CurrentSessionResolution`. The future internal records are exactly
`_SessionHmacKeyRecord`, `_DecodedApplicationSessionToken`,
`_IssuedApplicationSessionToken`, and `_CurrentApplicationSessionProof`.

The logic must not move into `api/app.py`, `storage/auth.py`, storage adapters,
SQLAlchemy mappings, React, the WebExtension, or `config.py`. Existing
`storage/auth.py` remains the persistence-function gateway contract.

## 11. `s1` token wire contract

The exact wire contract is:

```text
s1.<key_id>.<base64url-no-padding(32 random bytes)>
```

| Element | Exact contract |
| --- | --- |
| Version | literal case-sensitive `s1` |
| Key ID | `[A-Za-z0-9_-]{1,16}`, case-sensitive |
| Entropy | exactly 32 bytes from the operating-system CSPRNG; 256 bits |
| Encoding | canonical RFC 4648 URL-safe alphabet, no padding |
| Encoded payload | exactly 43 encoded characters |
| Total length | 48–63 ASCII characters |
| Components | exactly three, separated by exactly two literal periods |
| Rejection | whitespace, Unicode/confusables, padding, alternate alphabet, empty/extra components, wrong decoded length, or noncanonical re-encoding |

Production generation uses `secrets.token_bytes(32)` behind an injected
zero-argument entropy callable. Tests inject deterministic bytes; production
has no deterministic fallback. Decode adds only the internally required
padding, uses strict alphabet validation, requires exactly 32 decoded bytes,
re-encodes, and requires byte-for-byte equality with the supplied 43-character
payload.

Raw tokens must never enter PostgreSQL, URLs, React state, the DOM,
`localStorage`, `sessionStorage`, IndexedDB, reports, history, Project Records,
audit, logs, errors, traces, or representations.

## 12. Session HMAC keyring

`_SessionHmacKeyRecord` is a frozen/slotted internal dataclass with exact field
order:

```text
key_id: str
key_bytes: bytes  # repr suppressed, defensively copied, exactly 32 bytes
state: Literal["active", "retiring"]
retired_at: datetime | None
```

The constructor requires a valid unique case-sensitive key ID, exact 32-byte
secret, `retired_at is None` for active, and aware-UTC `retired_at` for
retiring. `SessionHmacKeyring` requires exactly one active key and zero to two retiring keys,
rejects duplicate IDs, exposes no key collection, and has a secret-free
representation. Composition must never reuse a key ID.

Issuance selects only the active key. Verification selects the exact decoded
key ID. An active key verifies. A retiring key never issues and verifies only
when:

```text
retired_at <= observed_at < retired_at + 31 days
```

At exact `retired_at + 31 days` it no longer verifies. Unknown, removed,
future-retirement, or expired keys fail closed. The service-owned injectable
aware-UTC clock is read exactly once per top-level operation and passes the
same `observed_at` through key selection and every persistence call.

G16X selects no environment-variable name, secret-manager vendor, key value,
credential-loading mechanism, or global singleton.

## 13. Digest derivation and constant-time boundary

The exact application-session digest is:

```text
HMAC-SHA-256(
    session_hmac_key,
    ASCII("gmi.application-session.v1")
    || 0x00
    || raw_32_session_bytes
)
```

The output is exactly 32 bytes. New issuance uses the active key. Verification
uses the key selected by the decoded `key_id` and computes the digest before
opening a pre-auth UoW. Raw random bytes never enter PostgreSQL.

Local secret-byte comparison uses `hmac.compare_digest`. This plan makes no
constant-time claim for PostgreSQL `bytea = bytea`. Digests, key material, and
raw session bytes remain absent from safe errors, logs, and representations.

## 14. Advisory-lock-key derivation

The selected provider-neutral derivation is unkeyed, domain-separated SHA-256,
stable across processes and instances, and independent of session HMAC-key
rotation.

| Lock purpose | Exact ASCII domain | Exact input |
| --- | --- | --- |
| User session set | `gmi.advisory.user-session-set.v1` | `UUID.bytes`, exactly 16 bytes |
| Session digest | `gmi.advisory.session-digest.v1` | session digest, exactly 32 bytes |

Both use:

```text
message = ASCII(domain) || 0x00 || exact_input_bytes
digest = SHA-256(message)
key = first 8 digest bytes interpreted as big-endian signed two's-complement
```

The result is in PostgreSQL signed `bigint` range
`-9223372036854775808` through `9223372036854775807`. Exact projection tests
must cover both signed conversion endpoints, and fixed domain/input vectors
must prove cross-process equality.

Advisory keys are serialization aids, not authentication or authorization.
Collisions may reduce concurrency but must not affect correctness: every
database function still re-proves the exact user UUID, session UUID, and/or
32-byte digest under row and predicate checks. Global advisory-key uniqueness
is not a correctness premise. Session HMAC-key rotation does not change either
advisory-key domain.

## 15. Secret-bearing versus safe records

`_DecodedApplicationSessionToken` has exact field order `key_id`,
`raw_session_bytes`. `_IssuedApplicationSessionToken` has exact field order
`wire_token`, `key_id`, `raw_session_bytes`, `session_digest`.
`_CurrentApplicationSessionProof` has exact field order `key_id`,
`raw_session_bytes`, `session_digest`, `context`.

All three are frozen/slotted, suppress every field from `repr`, defensively
copy byte fields, validate exact lengths, are absent from package exports, are
not serializable by default, and remain request-scoped. The proof is retained
only while a future trusted same-package CSRF guard needs it and is released
after orchestration.

`SafeAuthenticatedSessionContext` is a frozen/slotted exported dataclass with
exact field order:

```text
user_id: UUID
user_role: Literal["user", "operator_admin"]
session_id: UUID
created_at: datetime
last_seen_at: datetime
idle_expires_at: datetime
absolute_expires_at: datetime
```

It contains no raw token, random bytes, digest, HMAC/CSRF key, CSRF token,
provider token, email, issuer, subject, or raw client metadata. UUID fields are
suppressed from its default representation; timestamps and closed role are
safe internal values, not an HTTP schema.

## 16. Current-session resolution and lifecycle validation

`CurrentSessionService.resolve()` owns this exact order:

```text
read one aware-UTC observed_at from the injected clock
→ accept missing or one untrusted Cookie string
→ missing Cookie returns anonymous with zero database lookup
→ strict s1 decode
→ select active/retiring verification key
→ compute the exact 32-byte session digest
→ open one pre-auth read-only UoW
→ resolve_application_session(digest)
→ close/rollback the pre-auth UoW
→ independently validate projection shape and lifecycle
→ derive the user-session-set advisory lock key
→ open one auth function-only UoW
→ call touch_current_application_session once
→ explicitly commit only a valid available result
→ close the auth UoW
→ construct the safe authenticated context
```

The service accepts only a string or absence; duplicate-Cookie selection and
HTTP parsing remain later BFF responsibilities. Malformed/unknown-key inputs
perform zero database queries.

Independent projection validation requires UUID identifiers; aware-UTC
timestamps; role `user` or `operator_admin`; closed user status; null
`revoked_at`; `idle_expires_at > observed_at`;
`absolute_expires_at > observed_at`; `created_at <= last_seen_at <= observed_at`;
`idle_expires_at <= absolute_expires_at`; `user_updated_at <= observed_at`;
`user_deleted_at is None` for `active`, `disabled`, and `deletion_pending`; and
non-null aware-UTC `user_deleted_at <= observed_at` for `deleted`.

| State | Result before touch |
| --- | --- |
| active user and active session | eligible for touch |
| disabled or deleted user | account unavailable |
| deletion-pending user | ordinary workspace unavailable; separate cancellation flow |
| missing, revoked, idle-expired, or absolute-expired session | invalid session |
| invalid projection or impossible timestamps | service unavailable |

The pre-auth projection is lookup data only. The service establishes the
trusted authenticated context. It never reuses a Session across UoWs, nests
UoWs, sets `app.current_user_id`, performs direct table DML, calls a broad
session repository mutation, retries silently, or falls back to anonymous on a
database failure. No provider or other network call occurs inside any UoW.

## 17. Touch orchestration and transaction boundaries

The service reuses the existing exact function-only contract
`touch_current_application_session`. It constructs one
`CurrentApplicationSessionTouchRequest` with expected user UUID, current
session UUID, exact digest, derived user-session-set lock key, the single
service-owned `observed_at`, a fresh operation-specific audit UUID, and the
request correlation UUID.

Exactly one auth UoW and one function call are permitted. There is no retry,
direct DML, provider call, or authenticated owner-context UoW.

| Touch result | Transaction and service behavior |
| --- | --- |
| `available`, `timestamps_updated is True` | validate, commit, use returned persisted timestamps |
| `available`, `timestamps_updated is False` | validate, commit lawful coalesced result, use returned stored timestamps |
| `unavailable` | explicit rollback, return terminal invalid-session outcome |
| persistence unavailable | rollback/close, return service-unavailable outcome |
| invalid shape or impossible state | rollback, fail closed as service unavailable |

The available result must match pre-auth `user_id` and `session_id`; contain
aware-UTC `last_seen_at` and `idle_expires_at`; preserve the independently
validated absolute expiry; and introduce no timestamp regression. Commit or
rollback makes the UoW terminal; uncommitted exit rolls back; a terminal UoW is
never reused.

## 18. Closed outcomes and Cookie disposition

The exact closed literals are:

```text
CurrentSessionOutcome:
anonymous
authenticated
invalid_session
account_unavailable
deletion_pending
service_unavailable

CookieDisposition:
no_cookie_action
retain_cookie
clear_cookie
```

`CurrentSessionResolution` is frozen/slotted with exact field order `outcome`,
`cookie_disposition`, `context`. Only `authenticated` may carry a complete
safe context; every other outcome requires `context is None`.

| Condition | Outcome | Cookie disposition |
| --- | --- | --- |
| missing Cookie | `anonymous` | `no_cookie_action` |
| malformed token | `invalid_session` | `clear_cookie` |
| unknown/removed/expired retiring key | `invalid_session` | `clear_cookie` |
| absent, revoked, idle-expired, or absolute-expired session | `invalid_session` | `clear_cookie` |
| disabled or deleted account | `account_unavailable` | `clear_cookie` |
| deletion-pending ordinary session | `deletion_pending` | `clear_cookie` |
| valid touched session | `authenticated` | `retain_cookie` |
| syntactically valid token with persistence unavailable | `service_unavailable` | `retain_cookie` |
| internal projection/result integrity failure | `service_unavailable` | `retain_cookie` |

The provider-neutral service returns no HTTP response. Status codes,
`Set-Cookie` serialization, JSON envelopes, and actual Cookie mutation remain
future BFF composition.

## 19. Error, privacy, and observability boundary

The future service uses closed results for expected untrusted-input and account
states, a secret-free configuration validation error at construction, and one
secret-free internal service failure category for impossible/persistence
states. It does not design free-text security logs.

No error, representation, log, audit, or planned public result may expose a raw
Cookie/token, random bytes, digest, HMAC key, unnecessary key ID, user/session
UUID in a generic external error, database URL, role/login name, SQL, SQL
parameters, constraint name, stack trace, or private path. Safe internal
observability is limited to closed category, correlation UUID, bounded
operation label, and Cookie disposition.

## 20. SessionSvc-2 CSRF contract

SessionSvc-2 is future, unapproved, unimplemented, and not started. Its exact
token is:

```text
c1.<key_id>.<base64url-no-padding(32-byte HMAC)>
```

It uses a separate CSRF HMAC key family with one active key, zero to two
retiring keys, exact 32-byte secrets, unique `[A-Za-z0-9_-]{1,16}` IDs, no
issuance from retiring keys, and the same strict `< retired_at + 31 days`
verification ceiling. Unknown, removed, future-retirement, and expired keys
fail closed.

The exact HMAC is:

```text
HMAC-SHA-256(
    csrf_hmac_key,
    ASCII("gmi.csrf.v1")
    || 0x00
    || raw_32_session_bytes
)
```

Validation strictly decodes canonical `c1`, selects the exact key ID,
recomputes from the already-proved raw session secret, and compares the exact
32-byte values with `hmac.compare_digest`. The token is returned only after a
valid session proof, lives only in React process memory, is never a Cookie or
persistent value, is replaced after rotation, and expires with its bound
session/key. The exact request header is `X-GMI-CSRF`.

The provider-neutral mutation metadata record contains HTTP method, canonical
expected hosted origin, Origin value/absence, Referer value/absence,
Sec-Fetch-Site value/absence, parsed media type, CSRF header value/absence, and
valid current-session proof. It imports neither FastAPI nor Starlette Request.

Safe methods are `GET`, `HEAD`, and `OPTIONS`; `TRACE` is disabled. Protected
methods are `POST`, `PUT`, `PATCH`, and `DELETE`. An authenticated mutation
requires valid current proof and session-bound CSRF; exact hosted Origin when
present; exact-origin Referer fallback only when Origin is absent;
`Sec-Fetch-Site: same-origin`; and parsed media type `application/json`.
Missing/cross-site Fetch Metadata, `text/plain`, form, multipart, and other
simple-content mutations fail closed. Auth initiation, callback, and provider
webhooks require later specialized contracts rather than silent exceptions.
SameSite remains defense in depth, not the sole CSRF control.

The exact closed CSRF result is `allowed`, `rejected`, or
`service_unavailable`. The exact coarse internal reason vocabulary is `none`,
`missing_session`, `method_rejected`, `origin_rejected`,
`fetch_metadata_rejected`, `media_type_rejected`, `csrf_rejected`, and
`dependency_unavailable`. External mapping must not expose token, key, or
validation-state distinctions. HTTP mapping remains future BFF work.

## 21. SessionSvc-3 lifecycle-orchestration boundary

SessionSvc-3 is future, unapproved, unimplemented, and not started. It owns:

- owner-safe active-session summaries;
- exactly one current marker derived from the trusted current session UUID;
- same-row current-session rotation after fresh token generation;
- local logout/current-session revocation;
- revoke one other own active session;
- revoke all own active sessions including current; and
- Cookie replacement/clear intent for later BFF use.

Safe summary reads use an authenticated owner-context UoW. Mutations use an
auth function-only UoW. The current marker is never accepted from a client, and
a lawful list must contain exactly one current match. Rotation retains the row
and UUID, changes only to a freshly generated digest, and has no old-token
grace. Local GMI logout is authoritative and returns clear intent even if a
later Auth0 logout fails. Revoke-one targets another own active session;
revoke-all includes current and returns clear intent.

HTTP exposure of every SessionSvc-3 mutation depends on SessionSvc-2 CSRF and
later BFF composition. Recent-auth evidence, operator step-up, restricted
deletion-cancellation sessions, and AuthDB-4 are separate.

## 22. OIDC/Auth0/AuthDB-4/BFF sequencing

```mermaid
flowchart TD
    DB["AuthDB-1/2/3 persistence<br/>implemented / uncomposed"] --> X["G16X contract<br/>planning only"]
    X --> S1["SessionSvc-1 runtime<br/>future / unimplemented"]
    S1 --> S2["SessionSvc-2 CSRF<br/>future / unimplemented"]
    S2 --> OIDC["OIDC Core<br/>future / unimplemented"]
    OIDC --> AUTH0["Auth0 adapter/configuration<br/>future / unconfigured"]
    AUTH0 --> BFF["FastAPI BFF<br/>future / uncomposed"]
    BFF --> REACT["React account/session UX<br/>future / unimplemented"]
    S2 --> S3["SessionSvc-3 lifecycle orchestration<br/>future / unimplemented"]
    S3 --> BFF
    A4["AuthDB-4 exact planning/runtime<br/>separate future track"] -. "may plan in parallel" .-> S1
```

AuthDB-4 exact docs-only planning may proceed in parallel with provider-neutral
service planning or runtime. Provider-event authenticity, operator fresh-MFA
evidence, account-deletion recent-auth evidence, restricted cancellation
sessions, and cross-domain deletion remain outside SessionSvc-1. No provider
network call may enter a pre-auth, auth-function, or authenticated owner UoW.

SessionSvc-3 may follow SessionSvc-2 independently of OIDC Core, but no mutation
may be HTTP-exposed before CSRF and BFF composition. OIDC Core remains blocked
from completing application-session bootstrap until SessionSvc-1 runtime exists.
Direct FastAPI composition remains blocked until the provider-neutral proof and
CSRF contracts are implemented and accepted.

## 23. Dependency and configuration boundary

SessionSvc-1 uses only Python standard-library `base64`, `hashlib`, `hmac`,
`secrets`, `dataclasses`, `datetime`, `typing`, and `uuid`, plus current
internal persistence protocols and persistence errors. The exact future
contract has zero new third-party dependency, dependency-file change,
lockfile change, AppSettings change, environment-variable name, secret-manager
integration, configuration side effect, or global mutable singleton.

Deployment composition later supplies key material, clocks, entropy, UUID
factories, and UoW factories. G16X selects no credential source or vendor.

## 24. Future unit and integration acceptance matrix

These are future mandatory gates, not G16X execution results.

### 24.1 Token codec

- exact 32-byte generation and deterministic injected entropy;
- canonical 43-character base64url payload;
- minimum and maximum key IDs;
- invalid version, missing/extra component, padding, alternate alphabet, empty
  component, Unicode/confusable, whitespace, wrong decoded length, and
  noncanonical re-encoding rejection; and
- secret-free representation and error behavior.

### 24.2 Keyring

- one active with zero, one, and two retiring keys;
- rejection of no active, two active, more than two retiring, duplicate/invalid
  IDs, and wrong key lengths;
- active issuance and active/retiring verification;
- exact 31-day boundary, unknown/removed key, safe representation, defensive
  copies, and one clock read.

### 24.3 Digest and advisory keys

- exact HMAC domain bytes, zero separator, and 32-byte digest;
- distinct raw session bytes produce distinct test digests and no raw-token
  storage projection;
- exact advisory domains, UUID/digest encodings, first-eight-byte projection,
  signed-bigint endpoints, and stable cross-process vectors;
- session-key rotation does not change advisory keys; and
- collision does not replace exact row proof.

### 24.4 Current proof

- missing Cookie is zero-query anonymous;
- malformed Cookie and unknown key are zero-query clear;
- absent, revoked, idle-boundary, and absolute-boundary sessions;
- active ordinary user and `operator_admin`;
- disabled, deletion-pending, deleted, invalid projection, future/regressing
  timestamps, and database unavailable;
- pre-auth cleanup, no nested UoW, and no network in a transaction.

### 24.5 Touch

- coalesced and updated available results;
- unavailable race, ID mismatch, timestamp mismatch, storage unavailable, and
  event-ID conflict;
- explicit commit, explicit rollback, uncommitted-exit rollback, and terminal
  UoW non-reuse; and
- one observed time, one touch call, no retry, and no direct SQL/table mutation.

### 24.6 Safe output and privacy

- no token, raw random bytes, digest, key bytes, database URL, SQL, private path,
  or secret-bearing representation;
- only closed outcomes; and
- exact Cookie disposition mapping.

### 24.7 Integration and preservation

- focused fake-backed unit tests;
- existing storage/UoW regression;
- real PostgreSQL resolve-to-touch integration;
- clean and hostile full pytest, Ruff, and strict mypy;
- 30/30 no-connect current-application preservation;
- zero provider calls, FastAPI route delta, Alembic revision delta, dependency
  delta, and cleanup residue.

## 25. Current database and application preservation

G16X adds no table, column, index, policy, function, role, grant, migration,
source, test, verifier, production Python, dependency, configuration, endpoint,
health capability, frontend, or WebExtension change. Database head remains
`g16v0011`. The application remains filesystem-backed and PostgreSQL-uncomposed
with 30 operations and 30 health capabilities.

SessionSvc-1 is not implemented. CSRF is not implemented. No Cookie is issued,
replaced, or cleared. Auth0 is not configured. The BFF is not composed. Current
authentication is not available.

## 26. Source-method parallelism

OpenCritic, IsThereAnyDeal, and Gamalytic method work remains independently
gated and may proceed on its own planning track. It cannot consume this plan as
authentication runtime evidence and must not place provider calls inside a
session-service transaction. G16X makes zero game/source/model provider request.

## 27. Full v1.0 roadmap relationship

G16X advances only the provider-neutral session-service architecture beneath
the selected hosted target. AuthDB-4, OIDC Core, Auth0 adapter/provisioning,
FastAPI BFF, React account/session UX, Automatic Report History PostgreSQL,
Project Records PostgreSQL, filesystem migration, selected-source runtime,
deployment, backup/restore/PITR, and Gates 2–6 remain separately gated.

The current shipped local product and fixed v0.9 Release remain valid, separate
authority. The planned hosted graph adds no edge to the current application
graph.

## 28. Explicit non-goals

G16X does not implement SessionSvc-1, SessionSvc-2, SessionSvc-3, token codec,
keyring, digest code, advisory-key code, current proof, touch orchestration,
CSRF, OIDC, Auth0, AuthDB-4, provider-event handling, account deletion,
operator controls, BFF, Cookie mutation, React account UX, report/project
PostgreSQL, filesystem migration, sources, deployment, backup/restore/PITR, or
Gate 2.

It creates no implementation prompt for a successor and does not approve or
start one.

## 29. Official primary sources and claim method

All sources in this table were retrieved on **2026-09-02**. Mechanism facts are
distinguished from repository decisions and inferences. Product-specific
domains, names, counts, outcomes, paths, decomposition, key-retirement window,
and service ordering are repository design decisions.

| Official primary source | Classification | Bounded use |
| --- | --- | --- |
| [Python `secrets`](https://docs.python.org/3/library/secrets.html) | Standard-library mechanism fact | OS-backed cryptographic randomness and explicit `token_bytes(32)` |
| [Python `hmac`](https://docs.python.org/3/library/hmac.html) | Standard-library mechanism fact | HMAC API and timing-resistant `hmac.compare_digest` |
| [Python `base64`](https://docs.python.org/3/library/base64.html) | Standard-library mechanism fact | URL-safe alphabet and strict decode building blocks |
| [Python `hashlib`](https://docs.python.org/3/library/hashlib.html) | Standard-library mechanism fact | SHA-256 primitive |
| [RFC 4648](https://datatracker.ietf.org/doc/rfc4648/) | Standards mechanism fact | base64url alphabet, padding, and canonical-encoding basis |
| [RFC 2104](https://datatracker.ietf.org/doc/rfc2104/) | Standards mechanism fact | HMAC construction; GMI domains are repository decisions |
| [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) | Government guidance | server-issued session secret, protected transport, termination and timeout guidance |
| [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) | Primary security guidance | opaque session identifiers, renewal, Cookie defenses, and secret handling |
| [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) | Primary security guidance | synchronizer/custom-header, Origin/Referer, Fetch Metadata, and layered-CSRF guidance |
| [IETF HTTP State Management draft 22](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/) | Dated work-in-progress observation | current Cookie/SameSite/HttpOnly/Secure mechanism vocabulary; no shipped Cookie claim |
| [W3C Fetch Metadata](https://www.w3.org/TR/fetch-metadata/) | Web-platform mechanism fact | `Sec-Fetch-Site` origin relationship; GMI fail-closed policy is a repository decision |
| [PostgreSQL 18 advisory-lock functions](https://www.postgresql.org/docs/18/functions-admin.html#FUNCTIONS-ADVISORY-LOCKS) | Database mechanism fact | application-defined signed-bigint keys and transaction-scoped lock lifetime |
| [PostgreSQL 18 explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html#ADVISORY-LOCKS) | Database mechanism fact | advisory semantics; exact SHA-256 projection is a repository decision |
| [SQLAlchemy 2.0 transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) | Library mechanism fact | explicit Session transaction and context-manager behavior |

Inference from the official sources: a provider-neutral, request-scoped service
can use standard-library primitives and existing explicit UoWs without a new
dependency, while defense in depth requires CSRF controls beyond SameSite.
This inference does not claim that an unimplemented GMI service is secure or
accepted.

## 30. Verification boundary

G16X execution is limited to authority reconciliation, read-only source audit,
exact seven-path material scope, complete unstaged/staged review, staged/
worktree blob equality, `git diff --check`, encoding/newline/whitespace checks,
heading/fence/table/inline-code/Mermaid/link checks, official-source audit,
terminology and placeholder checks, privacy checks, and binary/rename/delete/
mode/runtime preservation.

The following are **OMITTED — NOT PASSED** for G16X: Python environment
execution, Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, CLI,
frontend, WebExtension, browser, real Chrome, native download,
Auth0/OIDC/OAuth/email, live provider, penetration testing, deployment,
backup/restore/PITR, and Gate 2. Historical G16W/G16W.1 evidence is not G16X
execution.

## 31. Fixed v0.9 preservation and delivery boundary

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag
object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`
remains titled `v0.9 — Provider-Neutral Game Research`, published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets.

The only authorized delivery path is direct fast-forward from local-only branch
`codex/phase-6g-g16x-session-security-contract-freeze`, with main-only pushes.
There is no pull request, merge commit, rebase, squash, cherry-pick onto main,
force push, remote feature branch, tag, Release, asset, or repository-metadata
action. The material commit is limited to the seven approved authority paths;
only after successful first push and read-back may the compact status correction
change `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 32. Later G16Y SessionSvc-1 implementation relationship

[G16Y](phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md)
later implements only SessionSvc-1 under this document's Outcome B and exact
first-runtime contract. The implementation adds the strict token/keyring/
digest/advisory-key/current-proof/touch/safe-context foundation and remains
uncomposed from the current application. SessionSvc-2 and SessionSvc-3 remain
future, unapproved, unimplemented, and not started. This later relationship does
not rewrite any G16X decision-time body or its six frozen implementation paths
and seven public names.

## 33. Later G16Z SessionSvc-2 decomposition relationship

[G16Z](phase_6g_g16z_session_svc_2_contract_freeze.md)
later preserves this document's governing Outcome B and further splits only
SessionSvc-2. G16Y already implemented and closed SessionSvc-1. G16Z freezes
future SessionSvc-2A private proof handoff plus session-bound CSRF bootstrap as
the exact first future runtime candidate, with future SessionSvc-2B same-origin
JSON mutation guarding as its bounded successor. Both remain unapproved,
unimplemented, and not started; SessionSvc-3 remains future. This relationship
does not change G16X's decision-time body or expose the private proof publicly.

## 34. Later G17A SessionSvc-2A implementation relationship

[G17A](phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
later implements and accepts only SessionSvc-2A under G16X's governing Outcome
B. SessionSvc-1 and SessionSvc-2A are implemented but uncomposed; SessionSvc-2B
same-origin mutation guarding and SessionSvc-3 lifecycle orchestration remain
future. The private proof remains nonpublic, and this later implementation does
not rewrite G16X's decision-time decomposition.

## 35. Later G17B SessionSvc-2B contract-freeze relationship

[G17B](phase_6g_g17b_session_svc_2b_contract_freeze.md) later preserves G16X's
governing Outcome B and freezes the exact second SessionSvc-2 sub-slice as one
future provider-neutral guard. The existing proof resolution and c1 codec remain
private; no proof, raw session material, framework request, storage surface, or
database object is added. G17B is docs-only, so SessionSvc-2B runtime,
SessionSvc-3, and FastAPI/Cookie/browser composition remain future.

## 36. Later G17C SessionSvc-2B implementation relationship

[G17C](phase_6g_g17c_session_mutation_guard_runtime_foundation.md) later
implements and accepts the exact second SessionSvc-2 sub-slice under G16X's
governing Outcome B. SessionSvc-1, SessionSvc-2A, and SessionSvc-2B are now
implemented but remain uncomposed and not user-facing. The trusted-origin
record, current-session proof, and c1 codec stay private, and no database,
configuration, FastAPI, Cookie, frontend, or WebExtension edge is added.
SessionSvc-3 and complete browser CSRF protection remain future; this later
relationship does not rewrite G16X's decision-time decomposition.

## 37. Later G17D SessionSvc-3 contract-freeze relationship

[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md) later preserves G16X's
governing Outcome B and decomposes only the remaining SessionSvc-3 node into 3A
inventory/current marker, 3B rotation/replacement intent, and 3C revocation
orchestration. [G17D.1](phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md)
later corrects only the exact 3A future path contract to six paths—four existing
plus two new—while G17E remains reserved, unapproved, and unimplemented. A
future guard-owned private material path may serve 3B/3C without exposing proof/
digest or performing a second current-session resolution. SessionSvc-1/2A/2B
remain implemented and uncomposed; no G16X decision-time body or private-proof
boundary is rewritten.

## 38. Later G17E SessionSvc-3A implementation relationship

[G17E](phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md) later
implements only the corrected 3A inventory/current-marker contract. It consumes
public `CurrentSessionService.resolve` exactly once and never accesses the
private proof, digest, token codec, CSRF codec, or mutation material. Its owner-
bound read uses an independent clock, explicit successful-read rollback, and
post-close safe projection. G17E leaves SessionSvc-1/2A/2B behavior intact and
uncomposed, adds no FastAPI/Cookie/browser edge, and does not rewrite G16X's
decision-time Outcome B or private-proof boundary. SessionSvc-3B/3C remain
future.

## 39. Later G17F SessionSvc-3B contract-freeze relationship

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) later freezes
SessionSvc-3B after the implemented SessionSvc-2A/2B and SessionSvc-3A
foundations. One same-package private guard material path preserves proof and
digest confidentiality while T2 proves exact codec identity and C1 keeps new-c1
issuance guard-owned. The future bounded runtime remains unapproved and adds no
BFF, browser Cookie transport, OIDC/Auth0, database, or current FastAPI edge.

## 40. Later G17G SessionSvc-3B runtime relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
implements the same-package private handoff exactly as frozen: public
`authorize()` delegates once and remains compatible, while the rotation service
consumes one private digest/observation result without a second resolution. T2
proves exact codec-object identity through the guard and C1 keeps replacement-
`c1` issuance guard-owned from the exact new proof. Proof, digest, raw token,
parser, lock helpers, and persistence types remain private. SessionSvc-3B is
accepted but uncomposed; SessionSvc-3C, BFF, browser Cookie transport, and
OIDC/Auth0 remain future.

## Later G17I relationship

G17I separately implements SessionSvc-3C and consumes the same single private
guard-material path used by rotation. Revocation receives only the already-
resolved safe context, defensive current digest, and normalized observation; it
does not issue a token, digest, or replacement C1 and performs no second decode,
resolution, touch, clock, or verifier call. All proof and persistence types
remain private. BFF, browser transport, OIDC/Auth0, and application composition
remain future.
