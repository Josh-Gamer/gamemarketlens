# Phase 6G-G17H — SessionSvc-3C Logout, Revoke-One-Other, and Revoke-All Orchestration Contract Freeze

## 1. Purpose, status, and classification

Phase 6G-G17H freezes the exact provider-neutral application-service contract
for **SessionSvc-3C — Logout, Revoke-One-Other, and Revoke-All Orchestration**.
Its Chinese name is **SessionSvc-3C 登出、撤销一个其他会话与撤销全部会话编排合同冻结**.

This slice is documentation-only, planning-only, an authentication/session-
service exact-contract freeze, and repository documentation delivery. It
implements zero Python runtime, zero database migration, zero provider
execution, and zero application composition. It approves no SessionSvc-3C
runtime. The exact future runtime may receive separate review and approval only
after this authority is truthfully delivered.

The terminal planning decision is **Candidate A — one docs freeze followed by
one bounded three-operation SessionSvc-3C runtime**. The future runtime is
reserved by phase number as G17I only; G17I is not approved, implemented, or
started by G17H.

## 2. Starting repository authority

G17H independently resolved current pushed GitHub `main` before creating its
task worktree:

| Field | Exact value |
| --- | --- |
| commit | `4a9deef11415b4d7691c54f972b7e074780f7c02` |
| title | `docs: record Phase 6G-G17G push status` |
| tree | `2ac9c9a60cc88544c8d7c940dda68eeb8c0f850b` |
| sole parent | `0527c79228d02a6a09b754efdd9357eca4e9e3e2` |

Fresh `FETCH_HEAD`, clean local `main`, `origin/main`, direct remote `main`, and
the GitHub connector agreed on that identity with ahead/behind `0/0`. All
registered worktrees were clean and operation-free; no registration was locked
or prunable; branch ownership did not conflict. GitHub exposed only remote
branch `main`, and the G17G material had no associated pull request.

The exact G17G material is commit
`0527c79228d02a6a09b754efdd9357eca4e9e3e2`, title
`feat: add current-session rotation service`, tree
`8fb9a153d2f34e333a60faee57c72486fdf4452a`, sole parent
`92d468069db09605fa83bf57c379e063d840e184`, with 25 paths, 3,740 additions,
and 26 deletions. Its pushed-status child changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`, with 288 additions and zero deletions.

Repository authority remains pushed `main`, then `AGENTS.md`, then
`PROJECT_HANDOFF.md`, then the historical milestone ledger, then current
subject authorities and source/tests for their domains. The historical ledger
does not override current source or subject authority.

## 3. G17G closure review

The carried G17G closure is **Mixed / non-blocking**. Independent current-source
and current-test review found no blocking runtime contradiction. A standalone
G17G correction slice is not required, and a G17G hardening slice is not
required.

The sole current non-blocking issue is the module docstring in
`backend/tests/integration/test_current_session_service_postgresql.py`. It still
describes `SessionSvc-1 through 3A`, while the file now accepts SessionSvc-3B
rotation. This is non-authoritative integration-owner description drift. It
must be corrected during the next lawful modification of that same file, must
not trigger a standalone correction slice, and is not changed by docs-only
G17H.

## 4. Current SessionSvc-3C foundations

The governing service authorities are [G17C](phase_6g_g17c_session_mutation_guard_runtime_foundation.md),
[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md),
[G17F](phase_6g_g17f_session_rotation_contract_freeze.md), and
[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md). The current
database lifecycle authorities are [G16S](phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md),
[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md),
[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md),
and its [G16W.1 alignment](phase_6g_g16w_1_own_session_lock_order_and_function_hardening_authority_documentation_alignment.md).

Current source supplies every seam required by this contract without a
predecessor, persistence, or database change:

- `SessionMutationGuard._authorize_with_mutation_material` already provides the
  one authoritative guard execution;
- `_SessionMutationAuthorizationMaterial` already carries authorization, an
  exact copied 32-byte current-session digest, and one aware normalized UTC
  guard observation on authorized paths, with digest/observation absent on
  every non-authorized path;
- `CookieDisposition` already provides `no_cookie_action`, `retain_cookie`, and
  `clear_cookie`;
- `_derive_user_session_set_advisory_lock_key` already provides deterministic
  exact-UUID actor lock derivation;
- the current/other/all request, result, outcome, gateway, auth-UoW, and
  PostgreSQL auth-UoW contracts already exist;
- `g16r0009` owns current-session revocation and `user_logout` audit semantics;
- `g16v0011` owns revoke-one-other, revoke-all, no-oracle behavior, active-set
  locking, exact counts, and their audit semantics.

The three database foundations are implemented, accepted, and uncomposed. No
current source requires an added guard field, a storage change, a new migration,
direct SQL, or another dependency for SessionSvc-3C.

## 5. Candidate A–E comparison

| Candidate | Exact shape | Decision |
| --- | --- | --- |
| A — one bounded revocation runtime | one docs freeze, then one service owning current revoke, revoke-one-other, and revoke-all | **selected** |
| B — current-affecting plus other-target split | current revoke and revoke-all together; revoke-one-other separately | rejected: it duplicates the guard, temporal, lock, event, auth-UoW, gateway, unavailable, and zero-retry framework |
| C — three per-operation runtimes | one runtime per operation | rejected: transaction differences are bounded branches, not separate service foundations |
| D — shared result/Cookie primitive first | introduce another preliminary primitive slice | rejected: `CookieDisposition` and operation-specific result types already express the required boundary |
| E — defer to BFF/Auth0 | let later transport/provider composition define revocation | rejected: it would leave transaction, Cookie, no-oracle, and ambiguity semantics to transport |

Candidate A is coherent because all three methods share one guard/private-
material path, temporal validator, user-session-set lock helper, event-UUID
pattern, auth-UoW pattern, `AuthPersistenceGateway` family, generic unavailable/
no-oracle model, and zero-retry boundary. They differ in success Cookie behavior,
commit-ambiguity Cookie behavior, and operation-specific persistence-result
validation. Those differences are explicit branches inside one bounded service;
they do not justify separate runtimes. API symmetry must never collapse their
different postcommit semantics into one false uniform result.

## 6. Future service ownership

The future module owns exactly one public service:

```python
class OwnSessionRevocationService:
    def __init__(
        self,
        mutation_guard: SessionMutationGuard,
        *,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        uuid_factory: Callable[[], UUID],
    ) -> None:
        ...

    def revoke_current_session(
        self,
        request: SessionMutationRequestMetadata,
    ) -> CurrentSessionRevocationResult:
        ...

    def revoke_other_session(
        self,
        request: SessionMutationRequestMetadata,
        *,
        target_session_id: UUID,
    ) -> OtherSessionRevocationResult:
        ...

    def revoke_all_sessions(
        self,
        request: SessionMutationRequestMetadata,
    ) -> AllSessionsRevocationResult:
        ...
```

No additional dependency is frozen. The service must not accept a caller-
created authenticated context, current digest, observation time, user UUID,
current-session UUID, authorization boolean, proof, current marker, database
result, raw Cookie header collection, provider logout request, Auth0 client,
OIDC adapter, or network client.

Construction requires the exact `SessionMutationGuard` class and callable UoW
and UUID factories without invoking either factory. The safe representation is
exactly `OwnSessionRevocationService()` and exposes no dependency representation.

`target_session_id` is keyword-only and must be the exact built-in `UUID` type.
Its exact type is validated before the guard call. Equality with the trusted
current-session UUID is checked only after authorization. Invalid public call
types fail with one generic safe validation error before hidden work; they do
not produce an existence oracle.

## 7. Public result taxonomy

The future direct module freezes three operation-specific public results with
exact field order `outcome`, then `cookie_disposition`:

```python
@dataclass(frozen=True, slots=True)
class CurrentSessionRevocationResult:
    outcome: CurrentSessionRevocationOutcome
    cookie_disposition: CookieDisposition


@dataclass(frozen=True, slots=True)
class OtherSessionRevocationResult:
    outcome: OtherSessionRevocationOutcome
    cookie_disposition: CookieDisposition


@dataclass(frozen=True, slots=True)
class AllSessionsRevocationResult:
    outcome: AllSessionsRevocationOutcome
    cookie_disposition: CookieDisposition
```

The results contain no `SafeAuthenticatedSessionContext`, user UUID, current-
session UUID, target-session UUID, revoked count, digest, observation time,
event UUID, correlation UUID, persistence result, or provider-logout intent.

The direct-module-only outcome families are exact:

```python
type CurrentSessionRevocationOutcome = Literal[
    "not_applicable",
    "revoked",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
    "reauthentication_required",
]

type OtherSessionRevocationOutcome = Literal[
    "not_applicable",
    "revoked",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]

type AllSessionsRevocationOutcome = Literal[
    "not_applicable",
    "revoked",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
    "reauthentication_required",
]
```

Success remains literal `revoked`; operation identity comes from the method and
result type. G17H does not create `logged_out`, `other_session_revoked`,
`revocation_state_uncertain`, or `logout_state_uncertain`. The selected outcome/
Cookie matrices safely represent every current ambiguity.

The lawful public matrix is exact:

| Outcome | Current | Other | All |
| --- | --- | --- | --- |
| `not_applicable` | `no_cookie_action` | `no_cookie_action` | `no_cookie_action` |
| `revoked` | `clear_cookie` | `retain_cookie` | `clear_cookie` |
| `rejected` | `no_cookie_action` or `retain_cookie` | `no_cookie_action` or `retain_cookie` | `no_cookie_action` or `retain_cookie` |
| `anonymous` | `no_cookie_action` | `no_cookie_action` | `no_cookie_action` |
| `invalid_session` | `clear_cookie` | `clear_cookie` | `clear_cookie` |
| `account_unavailable` | `clear_cookie` | `clear_cookie` | `clear_cookie` |
| `deletion_pending` | `clear_cookie` | `clear_cookie` | `clear_cookie` |
| `service_unavailable` | `retain_cookie` | `retain_cookie` | `retain_cookie` |
| `reauthentication_required` | `clear_cookie` | not a member | `clear_cookie` |

Exact built-in string values and only their lawful pair are accepted by each
frozen result record.

## 8. CookieDisposition R1 decision

| Option | Shape | Decision |
| --- | --- | --- |
| R1 | reuse `CookieDisposition` | **selected** |
| R2 | add equivalent `SessionRevocationCookieAction` | rejected duplicate alias |
| R3 | generalize `CurrentSessionRotationCookieAction` | rejected because replacement remains rotation-local |
| R4 | omit Cookie data and let BFF infer it | rejected because outcomes alone do not encode mutation Cookie safety |

SessionSvc-3C never replaces a Cookie. The guard already speaks
`CookieDisposition`, operation-specific result types remove ambiguity, and the
future BFF must not infer mutation Cookie behavior from an outcome alone.

`CurrentSessionRotationCookieAction` remains rotation-local, including its
`replace_cookie` member. It is not renamed, generalized, or reused for
revocation.

## 9. One authoritative mutation-guard path

Every method calls exactly once:

```python
SessionMutationGuard._authorize_with_mutation_material(request)
```

No method calls public `authorize()` first, resolves the current session again,
decodes the Cookie again, touches again, reads another guard clock, verifies old
`c1` again, issues a token, or issues replacement `c1`.

The existing private material is sufficient as-is: authorized paths contain a
safe authenticated context, an exact defensively copied 32-byte digest, and one
aware normalized UTC `observed_at`; non-authorized paths contain neither digest
nor observation. Any future implementation discovery that another field is
required is a predecessor-contract stop, not authority to widen
`mutation_guard.py`.

## 10. Exact guard mapping

| Guard result | Service result |
| --- | --- |
| `not_applicable / no_cookie_action` | `not_applicable / no_cookie_action` |
| `rejected / no_cookie_action` | `rejected / no_cookie_action` |
| `rejected / retain_cookie` | `rejected / retain_cookie` |
| `anonymous / no_cookie_action` | `anonymous / no_cookie_action` |
| `invalid_session / clear_cookie` | `invalid_session / clear_cookie` |
| `account_unavailable / clear_cookie` | `account_unavailable / clear_cookie` |
| `deletion_pending / clear_cookie` | `deletion_pending / clear_cookie` |
| `service_unavailable / retain_cookie` | `service_unavailable / retain_cookie` |
| `authorized / retain_cookie` | continue |

Every non-authorized path performs zero lock derivations, UUID calls, UoW
constructions, gateway accesses, persistence calls, mutation-data creation, and
public-context projection. `not_applicable` remains explicit.

## 11. Shared temporal prerequisite

After successful authorization and before lock derivation, event UUID generation,
or UoW construction, every method validates exactly:

```text
context.created_at
<= context.last_seen_at
<= guard observed_at
< context.idle_expires_at
<= context.absolute_expires_at
```

All values must be exact aware datetimes normalized to UTC. Failure returns
`service_unavailable / retain_cookie`, publishes no context, and performs zero
lock, UUID, or UoW work. The service does not read a second clock, re-resolve,
or convert the failure to known `invalid_session`.

## 12. Current-session revoke contract

`revoke_current_session` calls exactly
`AuthPersistenceGateway.revoke_current_application_session` with one exact
`CurrentApplicationSessionRevocationRequest`:

| Request field | Service-owned value |
| --- | --- |
| `expected_user_id` | authorized `context.user_id` |
| `current_session_id` | authorized `context.session_id` |
| `current_session_token_hash` | private mutation-material digest |
| `user_session_set_lock_key` | one `_derive_user_session_set_advisory_lock_key(context.user_id)` |
| `observed_at` | private mutation-material observation |
| `session_revoked_event_id` | one `uuid_factory` result |
| `correlation_id` | `request.correlation_id` |

Success requires exact `CurrentApplicationSessionRevocationResult`, outcome
`revoked`, matching user and current session UUIDs, `revoked_at` equal to the
guard observation, and reason `user_logout`. Public success is
`revoked / clear_cookie` with no context.

Exact persistence `unavailable` explicitly rolls back and maps to
`service_unavailable / retain_cookie`, with no second resolution and no retry.
A current session already revoked by a concurrent transaction remains generic
unavailable; it is not falsely mapped to logout success.

## 13. Revoke-one-other contract

`revoke_other_session` validates `type(target_session_id) is UUID` before the
guard. Only after authorization does it compare the target with the trusted
`context.session_id`. Exact equality returns `rejected / retain_cookie` and
performs zero lock, UUID, UoW, gateway, or database work. The service does not
turn the request into current logout, query target existence, call inventory,
resolve the target, or explain target existence.

The service calls exactly
`AuthPersistenceGateway.revoke_one_other_own_application_session` with one exact
`OtherApplicationSessionRevocationRequest`:

| Request field | Service-owned value |
| --- | --- |
| `expected_user_id` | authorized `context.user_id` |
| `current_session_id` | authorized `context.session_id` |
| `current_session_token_hash` | private mutation-material digest |
| `target_session_id` | exact supplied target UUID |
| `user_session_set_lock_key` | one `_derive_user_session_set_advisory_lock_key(context.user_id)` |
| `observed_at` | private mutation-material observation |
| `session_revoked_event_id` | one `uuid_factory` result |
| `correlation_id` | `request.correlation_id` |

Success requires exact `OtherApplicationSessionRevocationResult`, outcome
`revoked`, matching current user, returned session equal to the supplied target,
`revoked_at` equal to the guard observation, and reason
`user_revoked_session`. Public success is `revoked / retain_cookie`; it does not
repeat the target UUID because the caller already knows the target.

Generic unavailable hides missing, foreign, current, expired, already-revoked,
actor-mismatch, digest-mismatch, stale-observation, and concurrent-mutation
states. It returns `service_unavailable / retain_cookie`, no oracle, and no
retry.

## 14. Revoke-all contract

`revoke_all_sessions` calls exactly
`AuthPersistenceGateway.revoke_all_application_sessions` with one exact
`AllApplicationSessionsRevocationRequest`:

| Request field | Service-owned value |
| --- | --- |
| `expected_user_id` | authorized `context.user_id` |
| `current_session_id` | authorized `context.session_id` |
| `current_session_token_hash` | private mutation-material digest |
| `user_session_set_lock_key` | one `_derive_user_session_set_advisory_lock_key(context.user_id)` |
| `observed_at` | private mutation-material observation |
| `all_sessions_revoked_event_id` | one `uuid_factory` result |
| `correlation_id` | `request.correlation_id` |

Current database authority requires the active own set to include the current
session, an exact integer `revoked_count` from 1 through 10, and one aggregate
`all_sessions_revoked` audit. Success requires exact
`AllApplicationSessionsRevocationResult`, outcome `revoked`, matching current
user, `revoked_at` equal to the guard observation, exact built-in integer count,
and `1 <= revoked_count <= 10`.

Public success is `revoked / clear_cookie` with no authenticated context and no
public count. The count is persistence-parity and acceptance data, not required
user-facing service data. No partial session list or partial count is returned.

## 15. Exact common execution order

Every future method follows this order:

1. validate the exact request type;
2. validate the target UUID exact type when applicable;
3. call the private guard material path exactly once;
4. validate the exact private-material class and shape;
5. immediately map a non-authorized result;
6. validate exact context, digest, and observation values;
7. complete temporal validation;
8. complete operation-specific semantic validation;
9. derive the user-session-set advisory lock exactly once;
10. generate the operation event UUID exactly once;
11. construct the exact persistence request;
12. preconstruct every lawful public result object needed for the path;
13. create one auth UoW;
14. enter one auth UoW;
15. access the gateway exactly once;
16. call the exact persistence operation exactly once;
17. validate exact persistence class, outcome, shape, and parity;
18. on exact unavailable, roll back exactly once and do not commit; on exact
    success, commit exactly once;
19. exit and close the UoW;
20. return only after successful close.

Lock derivation precedes event UUID generation. The lock helper is deterministic
actor validation, so a lock-derivation failure consumes no event UUID and the
call ledger remains stable and testable. The database lock itself is still
acquired only inside the persistence function.

## 16. Exact call counts

A successful path permits at most one private guard path, current-session
resolution, Cookie decode, current-session touch, guard clock, old-`c1`
verification, user-session-set lock derivation, operation event UUID, auth UoW,
gateway property access, exact revocation function call, and commit; it performs
zero explicit rollback and zero retry.

An exact generic-unavailable path performs the same bounded pre-UoW preparation,
one UoW, one gateway call, one rollback, zero commit, and zero retry.

Every path performs zero entropy calls, token issues, new digests, replacement
`c1` issues, second current-session resolutions, second Cookie decodes, second
touches, second clocks, second UoWs, provider/network calls, direct SQL/DML, and
service-owned audit/log/telemetry. A failure before successful UoW entry invents
no rollback. An ordinary failure after successful entry must leave exactly one
lawful rollback through the UoW lifecycle when transaction state permits it.

## 17. Persistence parity and generic unavailable

The service accepts only exact current persistence result classes. A success
result must satisfy every operation-specific identity, time, reason, and count
parity rule before commit. A malformed class, unknown outcome, partially filled
unavailable result, mismatched user/session, mismatched observation time,
mismatched reason, Boolean-as-count, out-of-range count, or any extra success
shape is an ordinary precommit failure.

Exact unavailable is deliberately generic. It exposes no lifecycle cause,
target existence, ownership, race winner, current/other distinction from the
database, or partial success. It is never retried automatically.

## 18. Operation-specific transaction failure matrix

### 18.1 Precommit ordinary failure

Malformed private material, temporal failure, internal semantic failure other
than the explicit target-equals-current rejection, lock derivation failure, UUID
failure, request/result construction failure, UoW factory failure, UoW entry
failure, gateway access failure, malformed persistence result, and success-parity
failure map to `service_unavailable / retain_cookie`, no public mutation data,
no commit, and zero retry.

If no UoW entered, no rollback is invented. If an active UoW exists and its
transaction state permits deterministic rollback, exactly one lawful UoW
rollback completes the failed attempt.

### 18.2 Exact persistence unavailable

All operations roll back exactly once, do not attempt commit, and return
`service_unavailable / retain_cookie` with no success fields.

### 18.3 Commit raises

| Operation | Public result | Reasoning |
| --- | --- | --- |
| current revoke | `reauthentication_required / clear_cookie` | current revocation may already be durable |
| revoke-one-other | `service_unavailable / retain_cookie` | current session was not the mutation target; target state is uncertain |
| revoke-all | `reauthentication_required / clear_cookie` | current revocation may already be durable |

No method retries, and no public uncertain-state outcome is introduced solely
to describe database durability ambiguity.

### 18.4 Commit succeeded and UoW close failed

The database mutation is known durable, but public success is not published
because the service success boundary includes successful close. Current revoke
and revoke-all return `reauthentication_required / clear_cookie`; revoke-one-
other returns `service_unavailable / retain_cookie`.

### 18.5 Commit and close succeeded

Only then may current revoke return `revoked / clear_cookie`, revoke-one-other
return `revoked / retain_cookie`, and revoke-all return
`revoked / clear_cookie`.

### 18.6 BaseException

The service catches ordinary `Exception` only. `KeyboardInterrupt`, `SystemExit`,
`GeneratorExit`, and every other `BaseException` outside `Exception` propagate.

## 19. HTTP response-loss boundary

HTTP delivery is outside SessionSvc-3C success durability.

- After local current-revoke success with a lost response, the database session
  remains revoked. The browser may retain its old Cookie; the next ordinary
  request resolves invalid and the future BFF clears it. There is no session
  resurrection or raw-token recovery.
- Revoke-all success plus response loss uses the same current-Cookie recovery
  model.
- After revoke-one-other success with a lost response, the target may already be
  revoked while the current Cookie remains valid. Future UI refreshes inventory;
  the service does not automatically retry.

## 20. Provider logout ownership

Ownership is exact:

| Layer | Responsibility |
| --- | --- |
| SessionSvc-3C | local PostgreSQL-backed application-session revocation only |
| FastAPI BFF | HTTP Cookie clearing, response/redirect, and provider-logout orchestration |
| provider-neutral OIDC service | provider end-session/logout protocol ownership |
| Auth0 adapter | Auth0-specific logout/end-session configuration and provider call |

Local application-session revocation commits before provider logout. Provider
logout occurs outside the PostgreSQL transaction, and its failure never restores
the local session. SessionSvc-3C returns zero provider-logout intents, provider
requests, Auth0 objects, or OIDC tokens. Local logout does not imply termination
of every Auth0/browser SSO session.

## 21. Privacy and no-oracle boundary

The future service must not expose through public result, repr, error, log,
audit, or telemetry any raw application-session Cookie, raw token bytes, current
digest, private mutation material, private proof, `c1`, session key, CSRF key,
key ID, correlation UUID, event UUID, database URL, SQL, provider token,
provider subject, raw browser metadata, dependency repr, or private filesystem
path.

Public results also omit user UUID, current-session UUID, target UUID, and
revoked count unless a later separately approved product requirement reopens
that projection decision. There is no target-existence oracle. Existing database
functions remain sole owners of `session_revoked` and `all_sessions_revoked`
audits; the application service adds zero audit, log, or telemetry.

## 22. Future exact Python allowlist

The separately approved future G17I runtime may change exactly eight Python
source/test paths: six existing and two new.

Existing modified:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/unit/test_session_rotation.py
backend/tests/integration/test_current_session_service_postgresql.py
```

New:

```text
backend/src/game_market_intel/authentication/session_revocation.py
backend/tests/unit/test_session_revocation.py
```

The integration file's stale module docstring must be corrected in that lawful
future modification to exactly:

```python
"""Explicit PostgreSQL acceptance for uncomposed SessionSvc-1 through 3C."""
```

The future runtime protects as unchanged:

```text
backend/src/game_market_intel/authentication/mutation_guard.py
backend/src/game_market_intel/authentication/current_session.py
backend/src/game_market_intel/authentication/session_security.py
backend/src/game_market_intel/authentication/csrf.py
backend/src/game_market_intel/authentication/session_inventory.py
backend/src/game_market_intel/authentication/session_rotation.py
backend/src/game_market_intel/authentication/session_client_metadata.py
backend/src/game_market_intel/storage/auth.py
backend/src/game_market_intel/storage/unit_of_work.py
backend/src/game_market_intel/storage/postgresql/auth_gateway.py
backend/src/game_market_intel/storage/postgresql/unit_of_work.py
backend/alembic/**
backend/src/game_market_intel/api/**
backend/src/game_market_intel/config.py
backend/.env.example
backend/pyproject.toml
dependency/lock files
frontend/**
webextension/**
```

Discovery that any protected path is necessary invalidates this allowlist and
requires a stop and separate review; it is not authority to expand G17I.

## 23. Future package exports

Current `game_market_intel.authentication.__all__` is exactly 24 ordered names.
The future exact 28-name order is:

```text
1. ApplicationSessionTokenCodec
2. SessionHmacKeyring
3. CurrentSessionService
4. CurrentSessionOutcome
5. CookieDisposition
6. SafeAuthenticatedSessionContext
7. CurrentSessionResolution
8. CsrfHmacKeyring
9. SessionCsrfBootstrapService
10. SessionCsrfBootstrapResult
11. SessionMutationGuard
12. SessionMutationOutcome
13. SessionMutationRequestMetadata
14. SessionMutationAuthorizationResult
15. OwnSessionInventoryService
16. OwnSessionInventoryOutcome
17. OwnApplicationSessionSummary
18. OwnSessionInventoryResult
19. SafeBrowserClientMetadata
20. CurrentSessionRotationService
21. CurrentSessionRotationOutcome
22. CurrentSessionRotationCookieAction
23. SessionCredentialReplacementIntent
24. CurrentSessionRotationResult
25. OwnSessionRevocationService
26. CurrentSessionRevocationResult
27. OtherSessionRevocationResult
28. AllSessionsRevocationResult
```

Only names 25 through 28 are append-only additions. Future total is exactly 28.
The three outcome aliases, private validators,
transaction/result helpers, and all persistence request/result/outcome types
remain direct-module-only.

The package root keeps absent `_SessionMutationAuthorizationMaterial`,
`_CurrentSessionProofResolution`, `_CurrentApplicationSessionProof`,
`_IssuedApplicationSessionToken`, `_DecodedApplicationSessionToken`,
`_SessionBoundCsrfTokenCodec`, `_TrustedOrigin`, raw parsers, digest helpers,
lock helpers, persistence gateway, and UoW. No name is exposed merely for
symmetry.

## 24. Future export-test ownership

Repository-wide current search finds exactly four executable ordered-equality
owners of `authentication.__all__`:

```text
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/unit/test_session_rotation.py
```

All four must move from exact 24 to exact 28 when the future exports ship. New
`backend/tests/unit/test_session_revocation.py` must also assert the full exact
28-name ordered surface. The future executable owner total is exactly five.

## 25. Future unit acceptance ownership

`backend/tests/unit/test_session_revocation.py` owns records/results/outcome
matrices; constructor validation and fixed safe service repr; request and target
exact types; target validation before guard; one private guard call and every
guard mapping; authorized-material and temporal validation; target-equals-
current rejection; lock-before-event order and exact lock/UUID counts;
persistence request parity and all three success parities; generic unavailable
and explicit rollback; malformed result and parity failures; every ordinary
precommit failure; per-operation commit ambiguity and postcommit close failure;
no retry; no second resolution/touch/clock/old-`c1`; zero token/entropy/
replacement-`c1`; privacy; `BaseException` propagation; and package exports.

## 26. Future PostgreSQL integration ownership

G17H selects **A — extend the current explicit owner** over a revocation-specific
script, a prerequisite shared-infrastructure refactor, or a second complete
harness. The owner remains
`backend/tests/integration/test_current_session_service_postgresql.py` because
it already owns shared database provisioning and SessionSvc acceptance through
3B; extending it avoids duplicated migration, role, and database setup.

The future matrix must cover current-revoke success, old Cookie/session invalid
after commit, one `user_logout` audit, and repeat/current-unavailable; revoke-
one-other success, current validity, target invalidity/inventory disappearance,
local current-target rejection, missing/foreign/expired/already-revoked no-
oracle cases, and one `user_revoked_session` audit; revoke-all success, current
inclusion, internally exact count 1..10, all active own sessions revoked, one
aggregate audit, and current invalidity.

It must also cover generic unavailable; same-user current-vs-current, current-
vs-one, current-vs-all, one-vs-all, all-vs-all, rotation-vs-current, rotation-
vs-one, and rotation-vs-all concurrency; touch/sign-in/eviction interaction;
stale observations; UUID/event collisions; commit ambiguity; postcommit close
failure; one guard execution; mandatory skips zero; and complete cleanup.
G17H executes no PostgreSQL acceptance.

## 27. Current shipped application preservation

The shipped product remains the local Python modular monolith, local FastAPI,
React, optional loopback unpacked Chrome/Edge WebExtension, filesystem Automatic
Report History, filesystem Project Records, browser-local Manual Intake draft,
exactly 30 FastAPI operations, and exactly 30 health capabilities.

It still has no browser authentication, authentication Cookie, FastAPI CSRF
endpoint, session-resolution endpoint, session-inventory endpoint, rotation
endpoint, logout endpoint, revoke-one/revoke-all endpoint, Auth0/OIDC
composition, PostgreSQL startup connection, or PostgreSQL-backed report/project
persistence. Future selected v1.0 targets are not shipped capability.

## 28. Implemented-but-uncomposed classifications

AuthDB-1 and AuthDB-2A/2B are implemented, accepted, and uncomposed. AuthDB-
3A/3B/3C database foundations are implemented, accepted, and uncomposed.
SessionSvc-1, SessionSvc-2A, SessionSvc-2B, SessionSvc-3A, and SessionSvc-3B are
implemented, accepted, and uncomposed.

After G17H, SessionSvc-3C is exact-planned, unapproved for runtime,
unimplemented, not started, and not user-facing. Existing database functions do
not make the application service implemented.

## 29. Roadmap and parallel work

The authentication/session line is exact:

```text
G17G Closed
→ G17H exact SessionSvc-3C freeze
→ future G17I bounded SessionSvc-3C runtime
```

G17I is reserved by number only. Provider-neutral OIDC Core, AuthDB-4,
Automatic Report History PostgreSQL, Project Records PostgreSQL, selected-source
methods, and hosted-operations architecture remain eligible for separately
gated parallel planning.

Convergence remains SessionSvc stack plus OIDC Core plus Auth0 adapter plus
PostgreSQL/key composition into FastAPI BFF, then React account/session UX.
Report/Project PostgreSQL plus filesystem migration, AuthDB-4 plus all owned data
domains, at least one accepted selected source, and deployment plus backup/
restore/PITR are the other late convergence requirements. Only then may internal
formative testing lead to Gate 2, Gate 3, Gate 4, Gate 5, and Gate 6. Gate 2 and
Gate 5 remain blocked.

## 30. Selected revised-v1.0 target

The selected target remains **Bounded Hosted Research Workspace v1.0** under
**Model H — Privately Hosted Individual-Account v1.0**: public verified-email
self-registration into a private owner-isolated individual workspace; Auth0
Customer Identity Cloud; FastAPI BFF; opaque server-side application sessions;
session-bound CSRF; same-origin mutation enforcement; PostgreSQL primary
persistence; and server-owned provider/model credentials.

The minimum still excludes invitation signup, organizations, teams, shared
workspaces, billing/subscriptions, account linking, account merge, social-login
expansion, enterprise SSO, and ordinary-user mandatory MFA. Invitations are not
reintroduced.

## 31. Gates 1–6 preservation

- **Gate 1** remains **Mixed / Narrow — accepted with retained bounded
  limitations; Closed**, never an unqualified Pass. Private G14 evidence remains
  repository-external, private, not accessed by G17H, and retained until v1.0
  publication.
- **Gate 2** remains mandatory, unapproved, and not started. Its minimum is at
  least three non-developer participants and at least four games across
  participants. Developer or Codex proxy evidence does not count.
- **Gate 3** remains future only.
- **Gate 4** retains an explicit future repository-visibility choice of public
  or private. Private owner-isolated user workspaces do not decide GitHub
  repository visibility.
- **Gate 5** remains blocked.
- **Gate 6** receives no action.

## 32. Selected-source preservation

The conditional selected order remains OpenCritic, IsThereAnyDeal, then
Gamalytic. All are unimplemented. Minimum credible v1.0 requires at least one
selected source to independently pass method, commercial/legal, runtime,
offline-acceptance, and live-acceptance gates; all three remain preferred.
G17H implements no source method or runtime and performs no provider research.

## 33. Fixed v0.9 preservation

Fixed v0.9 remains exact:

| Field | Exact value |
| --- | --- |
| annotated tag | `v0.9-provider-neutral-game-research` |
| tag object | `3146118e5184a0ed50e0f26ab17e54443a47faa1` |
| peeled target | `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005` |
| GitHub Release ID | `370723421` |
| title | `v0.9 — Provider-Neutral Game Research` |
| draft / prerelease / latest | `false / false / true` |
| custom assets | `0` |

G17H does not move or recreate the tag, modify the Release, upload an asset,
change latest state, or change repository metadata.

## 34. Path portability

The new repository-relative ASCII path is
`docs/phase_6g_g17h_session_revocation_contract_freeze.md`. Its exact relative
length is 56 ASCII characters and its filename component is 51 ASCII characters,
within the prospective limits of 120 and 100.

The retained G17A.1 evidence is bounded: one repository-external absolute
worktree root of exactly 80 UTF-16 code units accepted command-scoped
`core.longpaths=false`, and the maximum tested full tracked path was 253 units.
This does not certify arbitrary roots, every tool, every operating system, or a
universal long-path policy.

## 35. Exact G17H documentation material boundary

The material commit may change exactly these ten Markdown paths:

```text
AGENTS.md
README.md
backend/README.md
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g17d_session_svc_3_contract_freeze.md
docs/phase_6g_g17f_session_rotation_contract_freeze.md
docs/phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md
docs/phase_6g_g17h_session_revocation_contract_freeze.md
```

This is the smallest internally complete alignment set: stable contributor
authority, public/backend/architecture surfaces, governing v1.0/OIDC authorities,
the SessionSvc-3 decomposition and 3B decision/runtime predecessors, and the new
subject authority. `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`
are excluded from material and reserved for the exact post-first-push status
correction. No Python, test, configuration, database, API, frontend, or
WebExtension path belongs to G17H material.

## 36. Docs-only verification boundary

G17H executes only documentation/static checks: exact path allowlist; Git
status; complete diff review; `git diff --check`; strict UTF-8 without BOM; LF
endings; final newline; no trailing whitespace; heading hierarchy; balanced
Markdown fences; table structure; Mermaid sanity where present; relative-link
existence; absolute external-link classification; current/future language;
phase-number and SessionSvc naming; Cookie/outcome matrices; export-count and
path arithmetic; banned-placeholder, secret/path/private-data scans; binary/
mode/rename/delete review; and staged/worktree blob equality.

Python, pip, Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, Offline
CLI, frontend, WebExtension, browser, Chrome, native download, provider/model/
source requests, and Auth0/OIDC are **OMITTED — NOT PASSED**. No automatic
formatter may rewrite unrelated documentation.

## 37. Hard non-goals

G17H does not implement SessionSvc-3C runtime, `OwnSessionRevocationService`,
`session_revocation.py`, `test_session_revocation.py`, or changes to
`mutation_guard.py`, `session_rotation.py`, `session_inventory.py`,
`session_security.py`, `current_session.py`, `csrf.py`,
`session_client_metadata.py`, storage/auth gateway/UoW, migration, RLS, SQL,
database function, database grant, FastAPI auth/session routes, Cookie transport,
CSRF transport, OIDC Core, Auth0 adapter/provisioning, React account/session UX,
report/project PostgreSQL, filesystem migration, account export, cross-domain
deletion executor, source runtime, deployment, Gate 2, tag, or Release.

It reads no `.env`, secret, database URL, Cookie, application-session key, CSRF
key, or provider dashboard, and it performs no OIDC, provider logout, email,
provider, model, or source request.

## 38. Delivery boundary

G17H uses direct fast-forward delivery from local-only branch
`codex/phase-6g-g17h-session-revocation-contract-freeze`: one exact ten-
Markdown-path material commit, fresh moved-main guard, fast-forward of clean
local `main`, first main-only push/read-back, then one exact two-file compact
status correction and second main-only push/read-back. The feature branch is
never pushed. No PR, merge commit, rebase, squash, cherry-pick, force push, tag,
Release, asset, or repository-metadata action belongs to this slice.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 39. Exact next eligible action

After truthful G17H closure, **Phase 6G-G17I — SessionSvc-3C bounded runtime may
now become eligible for a separate review and approval.** G17H does not create
its implementation prompt and does not start it.

OIDC Core planning, AuthDB-4 planning, Report/Project PostgreSQL planning,
selected-source method planning, and hosted-operations planning may proceed in
parallel under separate approvals.

No SessionSvc-3C runtime, OIDC/Auth0/AuthDB-4/BFF/React implementation, database
migration, provider execution, Gate 2, tag, or Release action is authorized by
Phase 6G-G17H.

## 43. Later G17I implementation relationship

G17H remains the Closed exact-contract planning authority. Its decision-time
statements that G17I was reserved, unapproved, unimplemented, and unstarted are
historical and remain unchanged above. Phase 6G-G17I was separately approved and
implemented this frozen contract as `OwnSessionRevocationService` with exact
current, one-other, and all-session methods, three bounded public results, one
private guard-material execution, lock-before-UUID preparation, no-oracle target
handling, and operation-specific commit/close ambiguity.

G17I uses the exact eight-Python-path boundary, advances the package from 24 to
28 ordered exports with exactly five equality owners, and extends the existing
PostgreSQL integration owner through SessionSvc-3C. It changes no storage
contract or adapter, migration, database catalog, API, configuration, dependency,
frontend, WebExtension, browser transport, or provider edge. G17I is implemented,
accepted, uncomposed, and not user-facing; the current application remains
filesystem-backed 30/30.
