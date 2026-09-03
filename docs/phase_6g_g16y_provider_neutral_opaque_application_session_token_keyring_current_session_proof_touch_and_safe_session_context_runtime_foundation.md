# Phase 6G-G16Y — Provider-Neutral Opaque Application-Session Token, HMAC Keyring, Current-Session Proof, Touch, and Safe Session Context Runtime Foundation

## 1. Classification and starting authority

Phase 6G-G16Y is an approved, bounded backend runtime-foundation slice. It
implements only SessionSvc-1 from the closed G16X Outcome B decomposition. The
verified starting authority was pushed `main` commit
`69722bf589e8f64c5befb183bbaa59e83e75db22`, whose sole parent is the G16X
material commit `7d8cbc5a456d31038cba70ee3b7384ce406f78a4`.

This slice is runtime/material, but deliberately uncomposed. It adds no current
application route, Cookie handling, CSRF handling, provider call, database
composition, dependency, configuration, schema, migration, or frontend surface.

## 2. G16X closure review

The G16X closure review passed. Its status and material commits, exact seven-path
material scope, six frozen implementation paths, seven public names, Outcome B,
and later-slice boundaries agreed with current persistence contracts. No
material contradiction or planning correction was found.

## 3. Relationship to G15/G16H/G16J/G16X and AuthDB-3

G15 remains the product/operating-model planning authority. G16H still governs
the selected future Auth0/OIDC, opaque Cookie, CSRF, and BFF architecture. G16J
remains historical AuthDB-1 planning authority. G16X governs the three-slice
service decomposition and exact SessionSvc-1 contract implemented here.

AuthDB-3 persistence/database work is Closed and implemented but uncomposed at
`g16v0011`. G16Y consumes only its existing pre-auth read-only and auth
function-only ports. It does not reopen or alter AuthDB-3 and does not begin
AuthDB-4.

## 4. Exact material boundary

The material change is limited to the approved 15 paths: three production
authentication files, three corresponding test files, this authority, and the
eight approved current-status/architecture documents. Existing persistence
records, ports, adapters, UoWs, Alembic files, verifiers, configuration,
dependency manifests, FastAPI, frontend, and WebExtension remain unchanged.

## 5. Current application preservation

The current application remains filesystem-backed and PostgreSQL-uncomposed.
FastAPI still has exactly 30 method/path operations and 30 health capabilities,
constructs no PostgreSQL Engine or Session, opens no database connection, and
does not import or instantiate the new authentication package. There is no
current browser authentication, authentication Cookie, CSRF, or session route.

## 6. Package and export inventory

`game_market_intel.authentication` contains only:

- `__init__.py`
- `session_security.py`
- `current_session.py`

Its exact `__all__` is:

1. `ApplicationSessionTokenCodec`
2. `SessionHmacKeyring`
3. `CurrentSessionService`
4. `CurrentSessionOutcome`
5. `CookieDisposition`
6. `SafeAuthenticatedSessionContext`
7. `CurrentSessionResolution`

## 7. Public API signatures

The public constructors and methods are the exact G16X signatures:

```python
SessionHmacKeyring(
    *,
    active_key_id: str,
    active_key_bytes: bytes,
    retiring_keys: tuple[tuple[str, bytes, datetime], ...] = (),
)

ApplicationSessionTokenCodec(
    keyring: SessionHmacKeyring,
    *,
    entropy: Callable[[], bytes] | None = None,
)
ApplicationSessionTokenCodec.issue()
ApplicationSessionTokenCodec.decode_and_digest(token, *, observed_at)

CurrentSessionService(
    token_codec: ApplicationSessionTokenCodec,
    *,
    pre_auth_uow_factory,
    auth_uow_factory,
    clock,
    uuid_factory,
)
CurrentSessionService.resolve(session_cookie, *, correlation_id)
```

Construction validates exact types/callability without invoking dependencies,
opening a connection, reading a clock, or generating entropy.

## 8. s1 wire-token contract

The exact wire shape is
`s1.<key_id>.<base64url-no-padding(32 random bytes)>`. Version and alphabet are
case-sensitive; key IDs are 1–16 ASCII URL-safe characters; the canonical
payload is 43 ASCII characters; and total length is 48–63 characters. Parsing
requires exactly two periods, strict URL-safe base64, one internal padding byte,
exactly 32 decoded bytes, and constant-time comparison with canonical
re-encoding. Malformed or unverifiable inputs return only `None`.

Issuance selects only the active key, invokes injected entropy exactly once or
uses `secrets.token_bytes(32)`, requires exact 32-byte `bytes`, defensively
copies it, and returns the private issued record.

## 9. HMAC keyring and retirement boundary

The immutable keyring owns exactly one active record and zero to two retiring
records, with unique case-sensitive IDs and exact 32-byte copied key material.
It exposes no public key material, collection, serialization, mutation,
rotation, environment loader, or secret-manager loader. Its representation is
exactly secret-free.

The active key issues and verifies. A retiring key verifies only for
`retired_at <= observed_at < retired_at + 31 days`; the exact 31-day boundary,
pre-retirement observation, invalid time, unknown key, and removed key fail
closed. Cross-deployment key-ID history remains a future deployment/secret-
manager responsibility.

## 10. Session digest

The persistence value is the exact 32-byte result of:

```text
HMAC-SHA-256(
  session_hmac_key,
  ASCII("gmi.application-session.v1") || 0x00 || raw_32_session_bytes
)
```

It is derived before the pre-auth UoW opens. Raw token bytes never enter SQL,
persistence records, audit, logs, errors, URLs, or schemas. Local secret-byte
comparisons use `hmac.compare_digest`; no claim is made about PostgreSQL
`bytea` comparison timing.

## 11. Advisory-lock-key derivation and fixed vectors

The two private helpers hash their exact domain, one NUL byte, and UUID bytes or
session-digest bytes, then interpret the first eight SHA-256 bytes as signed
big-endian PostgreSQL `bigint`. They consume no HMAC key ID, key bytes, keyring
state, or retirement state. They are serialization aids, not authentication,
authorization, evidence, or globally unique identifiers.

Unit acceptance fixes the canonical bytes `00` through `1f`, payload
`AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8`, 52-character `key_1` token,
digest `55c15be99eaf6027160b7fc41e501abd11c2f3efb989aeffeebf2dc2894b03f4`,
both UUID vectors, both digest vectors, and both signed projection endpoints.

## 12. Secret-bearing records

The exact private frozen/slotted dataclasses are
`_SessionHmacKeyRecord`, `_DecodedApplicationSessionToken`,
`_IssuedApplicationSessionToken`, and `_CurrentApplicationSessionProof`. Every
secret-bearing field is excluded from representation; byte fields are exact-
length validated and defensively copied. The records have no JSON, dictionary,
persistence, or logging method, remain outside `__all__`, and create no global
cache. Python secure erase or zeroization is not claimed.

## 13. Safe session context

`SafeAuthenticatedSessionContext` contains only the two hidden UUIDs, the closed
`user`/`operator_admin` role, and four normalized aware-UTC lifecycle timestamps.
It enforces `created_at <= last_seen_at < idle_expires_at <=
absolute_expires_at`. It contains no status, digest, token, key, provider
identity, email, metadata, network, or CSRF data and is not an HTTP schema.

## 14. Current-session resolution order

After exact caller-input validation, resolution reads one clock value, handles
missing Cookie intent, strictly decodes and digests, completes one pre-auth
read-only UoW, independently validates/classifies its projection, derives the
user-session-set lock, generates one event UUID, completes one auth function-
only touch UoW, constructs a request-scoped current proof, discards it, and
publishes only the safe resolution.

Malformed/unverifiable tokens make no database or UUID call. Pre-auth and auth
UoWs never overlap. Ordinary dependency or persistence failure becomes only
`service_unavailable`; `BaseException` is not caught.

## 15. Projection/lifecycle validation

Stored lookup data is not treated as authentication. Exact UUID, role, status,
aware-UTC timestamp, deletion-state, and time-order invariants are revalidated.
Classification order is disabled/deleted, deletion-pending, revoked, idle-
expired, absolute-expired, then touch-eligible active. Expiry equality is
expired. Impossible shapes fail safely as service unavailable, while valid
closed lifecycle states never call touch.

## 16. Touch orchestration

One eligible projection creates the exact existing
`CurrentApplicationSessionTouchRequest` and invokes only
`AuthPersistenceGateway.touch_current_application_session` through one fresh
auth UoW. The service validates returned identity, timestamps, the five-minute
coalescing envelope, the 12-hour idle refresh, and the absolute ceiling before
exactly one commit. `unavailable` receives exactly one explicit rollback and
maps to invalid session; rollback/commit/result failure maps to service
unavailable. There is no direct DML, repository call, retry, or nested UoW.

## 17. Outcomes and Cookie disposition

The closed mapping is:

| Outcome | Cookie disposition | Context |
| --- | --- | --- |
| `anonymous` | `no_cookie_action` | none |
| `authenticated` | `retain_cookie` | complete safe context |
| `invalid_session` | `clear_cookie` | none |
| `account_unavailable` | `clear_cookie` | none |
| `deletion_pending` | `clear_cookie` | none |
| `service_unavailable` | `retain_cookie` | none |

`CookieDisposition` is future-BFF intent only. G16Y does not read Cookie
headers, choose duplicate values, create responses, serialize attributes, set
or clear a browser Cookie, choose an HTTP status, or create an API envelope.

## 18. Error/privacy/repr boundary

Caller contract violations use generic secret-free `ValueError`; runtime
failures collapse to closed safe outcomes. Keyring, codec, and service
representations disclose no key ID, bytes, token, digest, timestamps,
dependencies, records, or counts. No production output contains token material,
digest, key, database URL, credential, provider identity, email, SQL, UUID, or
private local path.

## 19. Unit acceptance

The two new unit modules cover package exports, signatures, construction,
entropy, strict wire parsing, keyring retirement, digest/fixed vectors, private
records, safe representations, resolution ordering, projection/lifecycle
classification, touch commit/rollback/coalescing, result invariants, dependency
failures, and Cookie disposition. The complete focused persistence/security
matrix passed 368 tests without a live database.

## 20. Real PostgreSQL acceptance

The explicit, non-pytest-collected integration script runs only when invoked as
a script with `GMI_TEST_DATABASE_URL`. On a fresh task-owned PostgreSQL 18.6
container it proved `g16v0011`, token/digest separation, ordinary and operator
resolution/touch, persisted touch/audit, five-minute coalescing, 12-hour idle
refresh, the absolute ceiling, all lifecycle classifications, concurrent
unavailable, collision rollback, result-mismatch rollback, direct-DML denial,
safe output, zero mandatory skips, internal cleanup, and external container/
anonymous-volume cleanup.

## 21. Existing verifier and migration preservation

The unchanged foundation verifier passed its complete PostgreSQL 18.6 matrix:
six domain tables, 69 columns, 31 indexes, 25 FORCE-RLS policies, 13 functions,
all capability-role/ACL/Session-family contracts, all eleven migrations,
cross-user and concurrency isolation, downgrade/re-upgrade, zero mandatory
skips, and cleanup. Alembic remains one root (`g16b0001`), one head
(`g16v0011`), and exactly 11 revisions. Full offline upgrade and
`g16v0011:base` downgrade passed; all migration bytes remain unchanged.

## 22. Dependency/configuration preservation

Environment Setup resolved Python 3.13.11 in the worktree-local backend virtual
environment, the exact editable repository root/imports, and unchanged
manifest/lock hashes. `pip check` reported no broken requirements. No manifest,
lockfile, `.env.example`, configuration module, environment contract, or
dependency changed. Keyring/configuration loading remains future composition.

## 23. SessionSvc-2 and SessionSvc-3 exclusions

SessionSvc-2 session-bound CSRF and same-origin mutation guards remain
unapproved, unimplemented, and not started. SessionSvc-3 inventory/current-
marker, rotation, logout, revoke-one, revoke-all, and wider lifecycle
orchestration remain unapproved, unimplemented, and not started.

## 24. OIDC/Auth0/AuthDB-4/BFF sequencing

OIDC Core, Auth0 adapter/configuration, AuthDB-4, FastAPI BFF, authentication
Cookie attributes, CSRF transport, and React account/session UX remain future.
This foundation performs no provider/network operation and creates no current
application edge. The G16X dependency order and parallel AuthDB-4 planning
boundary remain unchanged.

## 25. Verification results

- Environment: Python 3.13.11, worktree-local `.venv`, editable-root/import and
  manifest/lock authority passed; `pip check` passed.
- Ruff: format and lint passed over 278 files.
- strict mypy: `src tests` passed over 257 files.
- focused pytest: 368 passed.
- independent clean full pytest: 2,872 passed; 18 known Alembic deprecation
  warnings.
- independent exact-seven-variable-hostile full pytest: 2,872 passed; 18 known
  Alembic deprecation warnings.
- clean and hostile offline CLI: each passed 7 paths, 8 outputs, mock/fixture
  only, zero provider calls, outbound guard active; both external roots cleaned.
- Alembic: one root, one head, 11 revisions, head `g16v0011`; 7,530-line offline
  upgrade capture and 3,302-line offline downgrade capture passed; migration
  bytes unchanged.
- 30/30 no-connect: 2/2 passed; current FastAPI constructs no Engine and opens
  no database connection under missing or valid-unreachable configuration.
- unchanged PostgreSQL foundation verifier: PostgreSQL 18.6, zero mandatory
  skips, cleanup passed, external task infrastructure cleaned.
- SessionSvc-1 PostgreSQL acceptance: PostgreSQL 18.6, zero mandatory skips,
  cleanup passed, external task infrastructure cleaned.
- static/privacy/material checks passed against the final staged bytes.

Frontend, frontend Vitest/build, WebExtension, browser/real-Chrome, native-
download, SessionSvc-2, SessionSvc-3, OIDC/Auth0/OAuth/email, live provider,
penetration, hosted deployment, managed production PostgreSQL, backup/restore/
PITR, and Gate 2 acceptance are **OMITTED — NOT PASSED**.

## 26. Current closure state

G16X is Closed. G16Y and SessionSvc-1 are implemented, accepted, uncomposed, and
not user-facing. AuthDB-3 persistence/database work remains Closed. SessionSvc-2
and SessionSvc-3 remain future and unstarted. The database head remains
`g16v0011`; the current application remains filesystem-backed,
PostgreSQL-uncomposed, and exact 30/30.

## 27. Fixed v0.9 preservation

Annotated tag `v0.9-provider-neutral-game-research` remains unchanged at peeled
commit `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. Its published non-prerelease
GitHub Release remains latest with zero assets. G16Y creates no tag, Release,
asset, or repository-metadata change.

## 28. Delivery boundary

The approved path is direct fast-forward delivery: local feature branch,
material commit, fast-forward into `main`, first main-only push and read-back,
then an exact two-file compact status correction and second main-only push. The
feature branch remains local-only. No PR, merge commit, rebase, force push, tag,
Release, asset, or metadata action belongs to this slice. Commit identities and
push/read-back claims are intentionally recorded only after those events in the
status correction.

## 29. Later G16Z planning relationship

[G16Z](phase_6g_g16z_session_svc_2_contract_freeze.md)
later closes planning only for the SessionSvc-2 critical path. G16Y remains Pass
and Closed. Its release of the request-scoped private proof before public
`resolve()` returns was intentional, not a runtime defect. G16Z freezes a future
same-package private handoff for SessionSvc-2A without changing G16Y behavior,
public exports, or safe result types. SessionSvc-2A and SessionSvc-2B remain
unapproved, unimplemented, and not started; no current CSRF, Cookie, BFF, or
browser-authentication capability is added.

## 30. Later G17A SessionSvc-2A implementation relationship

[G17A](phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
later adds the private same-package proof handoff required by SessionSvc-2A
without changing public `CurrentSessionService.resolve()` or any safe public
resolution. G16Y remains Pass and Closed, and its accepted SessionSvc-1 token,
resolution, touch, database-interaction, failure-mapping, and privacy behavior
is preserved. G17A's new bootstrap remains uncomposed.

## 31. Later G17E SessionSvc-3A implementation relationship

[G17E](phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md) later
implements an uncomposed inventory caller over the unchanged public
`CurrentSessionService.resolve()`. Each operation resolves exactly once. That
delegated resolution may execute G16Y's existing eligible touch, commit, and
audit before returning safe context; G17E does not relabel those effects as
inventory effects. Only after an authenticated result does G17E read its own
independent clock and open one owner-bound read UoW, which it explicitly rolls
back. It adds zero inventory-owned mutation, commit, or audit and preserves all
G16Y token, digest, touch, failure-mapping, and privacy contracts.

## 32. Later G17G SessionSvc-3B runtime relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later reuses
the exact existing `ApplicationSessionTokenCodec` instance and the private
issued-token, proof, and advisory-lock helpers without changing
`session_security.py`. One private guard authorization provides the already-
resolved current digest and observation, so rotation performs no second Cookie
decode, resolution, touch, or clock read. The new proof and raw secret remain
request-local and private; only the new digest reaches the unchanged database
function. G16Y remains Closed and all public SessionSvc-1 behavior is preserved.

## Later G17I relationship

G17I separately reuses G16Y's safe authenticated-session context and opaque
current digest through G17C's private guard material. The revocation service
validates exact types and the complete created/last-seen/observed/idle/absolute
temporal relation without another clock or resolution. No raw token, proof,
digest, key, or C1 is exposed or regenerated. G16Y remains Closed and unchanged.
