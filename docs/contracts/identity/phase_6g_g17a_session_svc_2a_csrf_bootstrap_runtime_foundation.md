# Phase 6G-G17A — SessionSvc-2A Private Current-Session Proof Handoff and Session-Bound CSRF Token Bootstrap Runtime Foundation

## 1. Classification and starting authority

G17A is an approved backend-only runtime foundation. It starts from pushed
`main` commit `7d249a1a82773ec370f89a32252c13fda7ba3938`, after G16Z and G16Z.1 closed the
planning and path-contract work. This slice implements only SessionSvc-2A and
does not compose it into the current application.

## 2. G16Z and G16Z.1 closure review

The closure review passed. G16Z's Outcome B remains governing, and G16Z.1's
corrected seven-Python-path allowlist is exact: five existing files are modified
and two new files are created. The exact ordered package-export assertion in
`test_session_security.py` is updated from seven to ten names without weakening
any private-name absence assertion. G16Z and G16Z.1 remain Closed.

## 3. Relationship to G15/G16H/G16X/G16Y/G16Z/G16Z.1

G17A advances only the prospective provider-neutral service roadmap under G15
and G16H. G16Y SessionSvc-1 remains Pass and Closed; G17A adds the same-package
private proof handoff without changing its public resolution behavior. G16X's
service decomposition and G16Z's Outcome B remain authoritative. G16Z.1 owns the
corrected path arithmetic. None of the decision-time Model H, source portfolio,
deployment, Gate, Auth0/OIDC, BFF, Cookie, or lifecycle decisions are rewritten.

## 4. Exact material boundary

The material change is limited to these 19 paths:

```text
AGENTS.md
README.md
backend/README.md
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/current_session.py
backend/src/game_market_intel/authentication/csrf.py
backend/tests/unit/test_current_session_service.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_csrf.py
backend/tests/integration/test_current_session_service_postgresql.py
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md
docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
docs/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md
docs/phase_6g_g16z_session_svc_2_private_current_session_proof_handoff_session_bound_csrf_and_same_origin_mutation_guard_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
docs/phase_6g_g16z_1_session_svc_2a_future_path_allowlist_and_existing_export_test_alignment_correction.md
docs/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md
```

## 5. Current application preservation

The current application remains filesystem-backed and PostgreSQL-uncomposed at
exactly 30 FastAPI method/path operations and 30 health capabilities. Startup
constructs no CSRF keyring or bootstrap service, reads no CSRF key, constructs
no PostgreSQL Engine, opens no database connection, and runs no migration. There
is no `/api/v1/session`, `/api/v1/session/csrf`, or `/api/v1/auth/*` route.

## 6. Authentication package inventory

`game_market_intel.authentication` now contains exactly the retained
`__init__.py`, `session_security.py`, and `current_session.py` plus new `csrf.py`.
The new module is standard-library and same-package only and owns no singleton,
configuration loader, dependency injection, persistence, or web framework edge.

## 7. Exact ten public exports

The exact ordered package exports are:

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
```

All private proof, key-record, codec, and decoded-token types remain absent from
the package root.

## 8. Private current-session proof handoff

Frozen slotted `_CurrentSessionProofResolution` carries one exact public
resolution and a repr-suppressed private proof. Authenticated results require an
exact `_CurrentApplicationSessionProof` whose context equals the public context;
all non-authenticated outcomes require `proof=None`.

## 9. Public resolve compatibility

`CurrentSessionService.resolve()` delegates exactly once to private
`_resolve_with_proof()` and returns only its existing public resolution object.
The existing outcome, Cookie disposition, context, call-count, transaction,
failure-mapping, and safe-representation contract remains byte-semantic
compatible. The public method releases no proof or secret material.

## 10. CSRF HMAC keyring

`CsrfHmacKeyring` is frozen, slotted, immutable, repr-safe, and distinct from the
session-token keyring. It requires exactly one active 32-byte key and accepts
zero to two distinct retiring 32-byte keys. Key IDs use the exact bounded
ASCII base64url alphabet. A retiring key verifies only from its retirement time
up to, but not including, 31 days. Its exact safe representation is
`CsrfHmacKeyring()`.

## 11. Private c1 codec

Private `_SessionBoundCsrfTokenCodec` issues and verifies only canonical
`c1.<key-id>.<43-character-base64url>` tokens. Parsing is strict: exact segment
count, ASCII alphabet, key-ID bound, payload length, padding-free canonical
round trip, and 32 decoded bytes. Verification uses the referenced active or
eligible retiring key and constant-time digest comparison.

## 12. gmi.csrf.v1 HMAC

The exact derivation is HMAC-SHA-256 over:

```text
gmi.csrf.v1 || 0x00 || 32 raw application-session bytes
```

The CSRF key is separate from session-token keys. Issuance adds no entropy,
clock read, UUID generation, database work, provider call, or network call.

## 13. Fixed vector

For raw session bytes `00` through `1f`, CSRF key `02` repeated 32 times, and key
ID `csrf_1`, the fixed independent vector is:

```text
digest: 521b048d493a0bbcb14d34d2fc90997d1d49d3d1b39fc99c3ea4038530a5f5ea
payload: UhsEjUk6C7yxTTTS_JCZfR1J09Gzn8mcPqQDhTCl9eo
token: c1.csrf_1.UhsEjUk6C7yxTTTS_JCZfR1J09Gzn8mcPqQDhTCl9eo
token length: 53
```

## 14. SessionCsrfBootstrapResult

The public result is frozen and slotted. Its session resolution must be an exact
`CurrentSessionResolution`; authenticated outcomes require one structurally
canonical exact-string `c1` token, while every other outcome requires no token.
The token is excluded from representation, and the result retains no proof,
raw session bytes, HMAC bytes, serializer, or persistence method.

## 15. SessionCsrfBootstrapService

The service accepts exact `CurrentSessionService` and `CsrfHmacKeyring` types and
constructs one private codec without invoking dependencies. `bootstrap()` first
validates exact caller input, invokes `_resolve_with_proof()` exactly once,
preserves an ordinary non-authenticated resolution object, and issues exactly
one `c1` token only for a valid authenticated proof/context pair. Its exact safe
representation is `SessionCsrfBootstrapService()`.

## 16. Failure mapping

Invalid caller input raises the exact generic input `ValueError` before any
service or persistence call. Unexpected ordinary exceptions, invalid private
results, proof mismatch, and issuance failure map closed to
`service_unavailable` / `retain_cookie` / no context / no CSRF token. Original
exception text is not exposed. `KeyboardInterrupt`, `SystemExit`,
`GeneratorExit`, and other `BaseException` subclasses are not caught.

## 17. Privacy and repr boundary

Key bytes, key IDs, raw session bytes, session digests, CSRF HMAC bytes, `c1`
tokens, private proofs, and user/session UUIDs are absent from public root
exports, representations, errors, and verifier output. The runtime reads no
environment or import-time clock/entropy and performs no import-time database or
network work. Real-database acceptance also proves that raw session and CSRF
material is absent from persisted values and audit rows.

## 18. Unit acceptance

Unit acceptance covers exact keyring bounds, retirement edges, strict parsing,
issue/verify behavior, fixed-vector equality, session binding, safe result and
service contracts, closed failures, public-resolution compatibility, private
export absence, no import-time side effect, call counts, and secret-safe output.
The required 12-file focused matrix passed 459 tests with three expected
Alembic warnings.

## 19. Real PostgreSQL acceptance

The explicit SessionSvc-1/2A acceptance passed on task-owned PostgreSQL 18.6 at
head `g16v0011`. It covers the retained token/digest and resolve/touch matrix,
one exact bootstrap call, the fixed vector, pre-auth/auth call and audit bounds,
lifecycle failures, race and collision behavior, rollback, database-material
absence, and safe output. Mandatory skips were zero and cleanup passed.

## 20. Existing verifier and migration preservation

The unchanged foundation verifier passed its full PostgreSQL 18.6 matrix with
mandatory skips zero and cleanup passed. Alembic remains one `g16b0001` root,
one `g16v0011` head, and 11 revisions. Offline upgrade and downgrade remained
7,530 and 3,302 lines. All 13 Alembic files match their starting blobs; G17A
adds no revision or changed migration byte.

## 21. Dependency/configuration preservation

G17A changes no dependency, lockfile, environment contract, `.env.example`,
configuration module, database URL contract, persistence port/adapter/UoW,
role/grant/function/schema, API module, frontend, or WebExtension file. CSRF key
loading and application composition remain future work.

## 22. SessionSvc-2B exclusion

Origin with Referer fallback, Fetch Metadata, exact JSON media-type enforcement,
`X-GMI-CSRF` request validation, same-origin mutation policy, replay semantics,
and browser CSRF enforcement remain future SessionSvc-2B work. SameSite remains
defense in depth and is not a substitute for that future guard.

## 23. SessionSvc-3/OIDC/Auth0/AuthDB-4/BFF sequencing

SessionSvc-3 inventory/current-marker, rotation, logout, and own-session
orchestration remain future. OIDC Core, Auth0 tenant/adapter/configuration,
AuthDB-4, Cookie transport, FastAPI BFF composition, and React account/session UX
remain future and unimplemented. No provider or hosted-service action occurred.

## 24. Verification results

- Environment: repository Environment Setup authority passed with worktree-local
  Python 3.13.11, exact editable root/imports, unchanged manifest/lock hashes,
  and clean `pip check`.
- Ruff: format and lint passed over exactly 280 visible files.
- strict mypy: `src tests` passed over exactly 259 Python files.
- focused pytest: 459 passed.
- independent clean full pytest: 2,955 passed with 18 known Alembic warnings.
- independent exact-seven-variable-hostile full pytest: 2,955 passed with the
  same 18 known Alembic warnings.
- clean and hostile offline CLI: each passed 7 paths, 8 output files,
  mock/fixture-only authority, zero provider calls, and active outbound guard.
- Alembic: exact 1 root / 1 head / 11 revisions, `g16v0011`, full offline
  upgrade/downgrade, and unchanged bytes passed.
- current application: absent and valid-unreachable database settings each
  preserved exact 30/30 with zero Engine constructions and connections.
- PostgreSQL: the unchanged foundation verifier and extended SessionSvc-1/2A
  acceptance passed on 18.6 with zero mandatory skips and cleanup.
- cleanup: both pytest roots, both CLI roots, the PostgreSQL container and named
  volume, task roles/schema/data, Engines, and task database environment value
  were removed.

Frontend, WebExtension, browser/real-Chrome, native-download, live-provider,
penetration, managed-hosting, backup/PITR, and Gate-2 gates are omitted—not
passed—because their production surfaces are outside this backend-only slice.

## 25. Current closure state

SessionSvc-1 and SessionSvc-2A are implemented, accepted, and uncomposed.
SessionSvc-2B and SessionSvc-3 remain future. The current shipped application
remains filesystem-backed, PostgreSQL-uncomposed, and exact 30/30 with no
authentication Cookie, delivered `c1` token, FastAPI CSRF endpoint, or complete
browser authentication/CSRF behavior.

## 26. Fixed v0.9 preservation

The fixed annotated tag `v0.9-provider-neutral-game-research` and published
GitHub Release `v0.9 — Provider-Neutral Game Research` are outside this slice.
The material scope changes no tag, Release, asset, repository metadata,
visibility, ruleset, or branch protection.

## 27. Delivery boundary

Delivery uses the approved direct fast-forward path: local feature branch,
material commit, fresh moved-main guard, fast-forward of local `main`, first
main-only push and read-back, then an exact two-file compact status correction
and second main-only push. The feature branch remains local-only.

No pull request, remote feature branch, merge commit, rebase, squash,
cherry-pick, force push, tag, Release, asset, or successor implementation belongs
to this slice. Commit identities and push/read-back facts are recorded only in
the compact status correction after they exist.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 28. Later G17A.1 authority-path relationship

[G17A.1](../reports/phase_6g_g17a_1_g16z_path_portability_correction.md) later changes
only G16Z's current repository pathname to
`phase_6g_g16z_session_svc_2_contract_freeze.md`. The G16Z content and blob stay
unchanged; the former pathname in Section 4 remains the truthful exact path
changed by G17A's material commit. Current authority links use the compact path,
while G16Z, G16Z.1, and G17A closure and runtime results remain unchanged.

## 29. Later G17B SessionSvc-2B contract-freeze relationship

[G17B](phase_6g_g17b_session_svc_2b_contract_freeze.md) later closes the
remaining 2B planning questions and freezes one future provider-neutral mutation
guard. It reuses G17A's same-package private proof resolution and private c1
codec without changing either source file or exposing either seam. G17A remains
Closed and uncomposed; G17B is docs-only, and SessionSvc-2B runtime, BFF/Cookie
transport, routes, and browser enforcement remain unapproved and unimplemented.

## 30. Later G17C SessionSvc-2B implementation relationship

[G17C](phase_6g_g17c_session_mutation_guard_runtime_foundation.md) later
implements and accepts the exact G17B guard while reusing G17A's private proof
resolution and private c1 codec without changing either protected source file.
G17A remains Closed and uncomposed. SessionSvc-1, SessionSvc-2A, and
SessionSvc-2B are backend foundations only; FastAPI/Cookie/browser composition,
complete browser CSRF protection, and SessionSvc-3 remain future.

## 31. Later G17D SessionSvc-3 contract-freeze relationship

[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md) later plans SessionSvc-3
without modifying the SessionSvc-2A or SessionSvc-2B runtimes. Both remain
implemented and uncomposed. The exact future 3A inventory/current-marker
contract uses only public `CurrentSessionService.resolve`; it does not consume
G17A's private proof or c1 seam. Future 3B/3C may consume one guard-owned private
material result, but proof/digest remain nonpublic and G17A remains Closed and
unchanged.
