# Phase 6G-G17I — SessionSvc-3C Logout, Revoke-One-Other, and Revoke-All Runtime Foundation

## 1. Classification and starting authority

Phase 6G-G17I is an approved bounded backend-only runtime implementation. It
implements the provider-neutral, uncomposed SessionSvc-3C application-service
foundation frozen by G17H. It also owns unit acceptance, explicit real-
PostgreSQL 18.6 integration acceptance, current-authority alignment, and direct
fast-forward Git delivery.

The implementation started from pushed `main`
`6fd869b0f1b8e83aa52d3166e8696756ae555f9b`, whose tree is
`ace9588e1c77440f0eb050c694c53f9dbab4c233` and whose sole parent is the G17H
material commit `46aa08f9e2dd64192266ceb9089fe9ffe9c2cda7`. Native Git, direct
remote read, and GitHub read-back agreed before the task worktree was created.
The fixed v0.9 tag and Release were also revalidated and remain outside this
slice.

G17H remains the Closed exact-contract planning authority. Its decision-time
statement that G17I was reserved, unapproved, unimplemented, and unstarted is
historical and is not rewritten. G17I separately implements that frozen
contract. G17G remains Closed, implemented, accepted, uncomposed, and not user-
facing; its recorded `Mixed / non-blocking` verdict remains historical. G17I
resolves its sole carried integration-owner description drift by advancing that
owner through SessionSvc-3C.

## 2. Exact material boundary

The material change is exactly 29 paths: eight Python source/test paths and 21
documentation/current-authority paths. Every other Python path, all storage and
PostgreSQL adapters, all Alembic revisions, API/configuration/dependency files,
frontend, and WebExtension remain protected.

The eight Python paths are:

1. `backend/src/game_market_intel/authentication/__init__.py`
2. `backend/src/game_market_intel/authentication/session_revocation.py`
3. `backend/tests/unit/test_session_security.py`
4. `backend/tests/unit/test_session_mutation_guard.py`
5. `backend/tests/unit/test_session_inventory.py`
6. `backend/tests/unit/test_session_rotation.py`
7. `backend/tests/unit/test_session_revocation.py`
8. `backend/tests/integration/test_current_session_service_postgresql.py`

The 21 documentation paths are:

1. `AGENTS.md`
2. `README.md`
3. `backend/README.md`
4. `docs/architecture.md`
5. `docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md`
6. `docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md`
7. `docs/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md`
8. `docs/phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md`
9. `docs/phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md`
10. `docs/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md`
11. `docs/phase_6g_g16w_1_own_session_lock_order_and_function_hardening_authority_documentation_alignment.md`
12. `docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md`
13. `docs/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md`
14. `docs/phase_6g_g17b_session_svc_2b_contract_freeze.md`
15. `docs/phase_6g_g17c_session_mutation_guard_runtime_foundation.md`
16. `docs/phase_6g_g17d_session_svc_3_contract_freeze.md`
17. `docs/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md`
18. `docs/phase_6g_g17f_session_rotation_contract_freeze.md`
19. `docs/phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md`
20. `docs/phase_6g_g17h_session_revocation_contract_freeze.md`
21. `docs/phase_6g_g17i_session_revocation_runtime_foundation.md`

The new authority path has repository-relative ASCII length 59 and filename-
component ASCII length 54, satisfying the prospective 120/100 rule.

## 3. Public service and result surface

`OwnSessionRevocationService` is a provider-neutral application service with
the exact public methods:

```python
def revoke_current_session(
    self,
    request: SessionMutationRequestMetadata,
) -> CurrentSessionRevocationResult: ...

def revoke_other_session(
    self,
    request: SessionMutationRequestMetadata,
    *,
    target_session_id: UUID,
) -> OtherSessionRevocationResult: ...

def revoke_all_sessions(
    self,
    request: SessionMutationRequestMetadata,
) -> AllSessionsRevocationResult: ...
```

Construction requires an exact `SessionMutationGuard`, a callable auth-UoW
factory, and a callable UUID factory. Construction is lazy and performs no
guard, clock, UUID, UoW, database, or network work. The exact service repr is
`OwnSessionRevocationService()` and does not expose dependency reprs.

The three public frozen, slotted, value-validated results are:

- `CurrentSessionRevocationResult`;
- `OtherSessionRevocationResult`; and
- `AllSessionsRevocationResult`.

Each exposes only `outcome` followed by `cookie_disposition`, using the existing
`CookieDisposition` family. Current and all success clear the Cookie; one-other
success retains it. Current/all allow `reauthentication_required / clear_cookie`
for postcommit ambiguity. One-other has no reauthentication outcome and maps
the same ambiguity to `service_unavailable / retain_cookie`. All result values
must be exact built-in strings and invalid values raise one value-free error.

The direct-module-only aliases `CurrentSessionRevocationOutcome`,
`OtherSessionRevocationOutcome`, and `AllSessionsRevocationOutcome` are not
package-root exports. G17G's `CurrentSessionRotationCookieAction` remains
unchanged and rotation-local.

The authentication package root is exactly 28 ordered names: the prior 24,
followed only by `OwnSessionRevocationService`,
`CurrentSessionRevocationResult`, `OtherSessionRevocationResult`, and
`AllSessionsRevocationResult`. Ordered equality has exactly five executable
owners: the four prior security/guard/inventory/rotation owners plus the new
revocation unit owner.

## 4. One guard execution and trusted preparation

Each public method validates exact public input types and calls
`SessionMutationGuard._authorize_with_mutation_material` exactly once. It never
calls public `authorize()` first and performs no second current-session
resolution, Cookie decode, touch, guard clock, or old-C1 verification.

Non-authorized material must have no context, digest, or observation and maps
the guard's exact lawful outcome/Cookie pair without persistence work. Unknown,
wrong-class, contradictory, or malformed material fails closed to
`service_unavailable / retain_cookie`.

Authorized material independently proves an exact safe context, a defensively
copied 32-byte current digest, exact UUID identities, an allowed role, and exact
aware datetimes normalized to UTC. The complete relation is:

```text
created_at <= last_seen_at <= observed_at
observed_at < idle_expires_at <= absolute_expires_at
```

No second clock is read. Malformed or stale private material is not
reinterpreted as a known invalid session. The actor's user-session-set advisory
lock is derived exactly once before one exact event UUID is generated.

## 5. Operation contracts

### 5.1 Revoke current

Current revoke composes exactly one
`CurrentApplicationSessionRevocationRequest` and one existing
`revoke_current_application_session` gateway call. It proves returned user,
current session, normalized revocation time, and exact `user_logout` reason.
Success is `revoked / clear_cookie`. Exact database unavailable and every
ordinary precommit failure are generic `service_unavailable / retain_cookie`.
The public result exposes no identity, digest, time, event, or provider intent.

### 5.2 Revoke one other own session

One-other validates an exact target UUID before guard execution. Only after
authorized-material and temporal validation, target equal to the actor's
current session returns `rejected / retain_cookie` with no lock, UUID, UoW, or
database work. It is never remapped to current revoke.

For another target it composes exactly one
`OtherApplicationSessionRevocationRequest` and one existing
`revoke_one_other_own_application_session` call. Success proves actor ownership,
the supplied target, normalized time, and `user_revoked_session`, then returns
`revoked / retain_cookie`. Missing, foreign, current, expired, already revoked,
stale, and concurrent target states disclose no target fact and remain the same
generic unavailable result.

### 5.3 Revoke all own sessions

All revoke composes exactly one `AllApplicationSessionsRevocationRequest` and
one existing `revoke_all_application_sessions` call. Success proves the actor,
normalized time, and an exact non-Boolean integer count from one through ten,
then returns `revoked / clear_cookie`. The current session is part of the
database active set. The public result exposes no count or partial list.

## 6. Transaction and failure state machine

Every operation preconstructs its public terminal results, creates at most one
auth UoW, enters it once, accesses its gateway once, invokes one exact
persistence method, and validates exact class, outcome, empty-unavailable shape,
and success parity before commit.

Exact unavailable causes one explicit rollback, no commit, no retry, and
`service_unavailable / retain_cookie`; an ordinary rollback error does not
change that closed result. An ordinary failure before commit is the same generic
precommit failure and relies on the active UoW's existing lifecycle when one was
entered. No second UoW or service-owned retry exists.

Any commit exception is durability-ambiguous. Current and all return
`reauthentication_required / clear_cookie`; one-other returns
`service_unavailable / retain_cookie`. There is no rollback after a commit
attempt. Successful commit followed by close failure uses the same operation-
specific postcommit result. Public success is returned only after both commit
and close succeed. Non-`Exception` `BaseException` values propagate at guard,
lock, UUID, UoW, gateway, rollback, commit, and close boundaries.

HTTP response loss is later transport ownership: this uncomposed service
provides the bounded semantic result but sends no response or Cookie. Provider
logout is also separate later BFF/OIDC/Auth0 ownership and never participates in
or reverses the local PostgreSQL transaction.

## 7. Privacy, coupling, and non-goals

The service imports no FastAPI, Starlette, SQLAlchemy, Alembic, environment
reader, logger, HTTP client, socket, Auth0/provider module, or frontend
serializer. It owns no SQL, database adapter, audit, log, telemetry, token
issuance, entropy, new digest, replacement C1, inventory call, or inter-method
delegation. Existing PostgreSQL functions remain the sole audit owners.

Public values, reprs, value-free errors, captured output, and test diagnostics
contain no raw Cookie/token, digest, private material/proof, C1, key, UUID,
database URL, SQL, provider identifier, client metadata, dependency repr, or
private local path. One-other is deliberately a no-oracle contract.

## 8. Acceptance evidence

The worktree-local repository Environment uses supported Python 3.13, a backend-
local interpreter, an editable import resolving to the task worktree, current
dependency/lock hashes, and a successful `pip check`.

Material acceptance is:

- Ruff format/check: 289 Python files, passed;
- strict mypy: 268 source/test files, passed;
- required focused suite: 1,013 passed with one known Starlette/AnyIO
  deprecation warning;
- final revocation/guard/export group: 674 passed with no warning;
- independent clean full pytest: 3,575 passed with 19 known warnings;
- independent exact-seven-variable hostile full pytest: 3,575 passed with 19
  known warnings and no provider call;
- clean and hostile canonical Offline CLI smoke: each passed seven paths, eight
  outputs, fixture/mock-only authority, active outbound guard, and zero provider
  calls;
- nine Alembic static/bidirectional-offline-SQL owners: 60 passed with 18 known
  Alembic deprecation warnings;
- canonical PostgreSQL foundation verifier on task-owned PostgreSQL 18.6:
  mandatory skips zero and cleanup passed; and
- extended current-session integration owner through
  `SessionSvc-1/2A/2B/3A/3B/3C`: revocation orchestration, no-oracle and
  transaction ambiguity, and bounded concurrency passed with mandatory skips
  zero and cleanup passed.

The PostgreSQL acceptance covers real current/one/all mutations and audit,
invalidated current tokens, retained current actor for one-other, target-current
short-circuit, missing/foreign/expired/revoked target indistinguishability,
malformed projections, event collisions, commit-before/after and close-after-
commit ambiguity, interaction with touch/sign-in/eviction/stale/revoked/expired
lifecycle states, and bounded rotation/revocation concurrency without retry,
deadlock, partial audit, or duplicate event.

## 9. Preserved database and application

No migration or schema/catalog capability changed. The database remains one
`g16b0001` root, one `g16v0011` head, 11 linear revisions, six business tables,
69 columns, 31 indexes, 25 policies, 13 production functions, 27 auth-function-
owner ACL groups, 11 auth-runtime execute signatures, eight capability roles,
five environment login classes, three capability-role memberships, five
environment-login memberships, four Engine/Session families, 16 authorization
failure categories, and 15 security-audit event names. All Alembic files and
the canonical verifier remain byte-identical.

With `GMI_DATABASE_URL` absent and, separately, syntactically valid but
unreachable, the current FastAPI composition constructs no PostgreSQL Engine,
opens no connection, runs no migration, and constructs no authentication or
session service. It remains filesystem-backed with exactly 30 FastAPI method/
path operations and 30 health capabilities. There is no logout, inventory,
rotation, revoke-one, revoke-all, authentication Cookie, or CSRF transport edge.

Frontend typecheck/Vitest/build, WebExtension typecheck/tests/build, browser
acceptance, real Chrome, native download, browser Cookie clearing, and complete
browser authentication/CSRF are deliberately omitted, not passed. Provider,
OIDC, and Auth0 execution are also omitted and not part of SessionSvc-3C.

## 10. Fixed v0.9 and delivery

The annotated tag `v0.9-provider-neutral-game-research` remains object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release 370723421 remains
`v0.9 — Provider-Neutral Game Research`, published, non-prerelease, latest, and
without custom assets.

G17I uses direct fast-forward delivery: one local-only feature branch and task
worktree, material commit `feat: add own-session revocation service`, fast-
forward of clean local `main`, push of `main`, native/direct/GitHub read-back,
then the bounded two-path status correction and second push. There is no remote
feature branch, pull request, merge commit, squash, rebase, cherry-pick, force
push, tag, or Release action.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 11. Verdict and remaining roadmap

G17I is implemented, accepted, uncomposed, and not user-facing. SessionSvc-
1/2A/2B/3A/3B/3C now all exist as provider-neutral foundations with no current
application composition. This verdict does not claim browser logout, Cookie
clearing, FastAPI authentication, Auth0 logout, complete CSRF protection,
hosted readiness, production security certification, or human usability
validation.

Remaining work requires separate approval and includes BFF/session API and
Cookie/CSRF transport composition, managed Auth0/OIDC integration and provider
logout, React account/session UX, PostgreSQL application composition,
report/project persistence and filesystem migration, selected-source runtime,
hosted deployment and recovery, Gate 2, and any Release-qualified delivery.

No FastAPI route, Cookie/header transport, Auth0/provider logout execution,
React UX, database migration, adjacent authentication phase, report/project
PostgreSQL path, filesystem migration, selected-source runtime, hosted
deployment, Gate 2, tag, or Release action is implemented by Phase 6G-G17I.
