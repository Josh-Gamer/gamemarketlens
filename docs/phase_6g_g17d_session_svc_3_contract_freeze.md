# Phase 6G-G17D — SessionSvc-3 Inventory, Rotation, Revocation, Private Mutation Material, and Safe Client Metadata Contract Freeze

## 1. Classification and starting authority

G17D is an approved docs-only implementation and planning-only authentication-
service architecture slice. It decomposes SessionSvc-3, freezes the exact first
future SessionSvc-3A runtime contract, reserves Phase 6G-G17E without approving
it, and records bounded private mutation-material and safe browser metadata
directions for later SessionSvc-3B/3C planning.

The reconciled starting pushed `main` is
`ca3a195d4d29b7e590b14918d7330f48c8b53a44`, titled
`docs: record Phase 6G-G17C push status`, with tree
`1a72cf33bd06d8224ff1f3232dc6dcd4abf6d298` and sole parent G17C material
`652e12b604612cc6cc8113ec345ca19f5f0eddfe`. Native Git, the direct HTTPS
remote, and GitHub agreed before documentation work. The local/tracking
relationship was `0/0`; every registered worktree was clean and free of an
in-progress Git operation; the G17D branch, authority path, G17E module/test
paths, remote branch, and associated pull request were absent.

G17D changes documentation authority only. It creates no Python, test,
migration, verifier, database, configuration, dependency, API, frontend, or
WebExtension artifact and performs no runtime, browser, provider, or deployment
work.

### G17D.1 later path-authority correction

[G17D.1](phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md) supersedes
only Section 7's five-path allowlist, three-existing/two-new arithmetic, and
sixth-path stop condition, together with Section 15's incomplete existing
export-test ownership. The corrected future G17E authority is six Python source/
test paths—four existing and two new—and includes
`backend/tests/unit/test_session_mutation_guard.py` as the additional existing
export-test owner. All other G17D decisions remain unchanged. The original G17D
material identity, 12-path `890/0` scope, and decision-time record below remain
truthful history rather than being rewritten as though G17D originally froze six
paths.

## 2. G17C closure preservation

G17C revalidation is **Pass** and G17C remains **Closed**. No correction or
hardening slice is required. SessionSvc-2B remains implemented, accepted,
uncomposed, and not user-facing.

G17C material is exact commit
`652e12b604612cc6cc8113ec345ca19f5f0eddfe`, title
`feat: add session mutation guard`, tree
`da6340c5f81260bc525679dd39d50d8bfcfdba10`, sole parent
`cc41e8dd1e8fe474248315ee1c6c1500cb481c08`, with 16 changed paths and
`2443` additions / `5` deletions. The authentication package retains its exact
fourteen-name order. `mutation_guard.py` implements the frozen metadata-first
guard while `_CurrentSessionProofResolution`, `_CurrentApplicationSessionProof`,
session digest, raw session material, and `_SessionBoundCsrfTokenCodec` remain
private. Current FastAPI imports and constructs no guard, session service, or
PostgreSQL composition.

The repository-recorded G17C execution evidence—236 guard unit tests, 578
focused tests, 3191 clean and 3191 hostile full tests, Ruff, strict mypy,
offline CLI, the PostgreSQL 18.6 foundation verifier, and G17C PostgreSQL
integration—was not rerun by G17D and is not G17D execution evidence.

## 3. Governing relationships

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
continues to govern Bounded Hosted Research Workspace v1.0, Model H, selected
source ordering, deployment direction, and Gates. [G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
continues to govern the future Auth0/OIDC, Cookie/CSRF, BFF, and browser account
lifecycle. [G16X](phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md)
continues to govern the provider-neutral session-service decomposition.

[G16Z](phase_6g_g16z_session_svc_2_contract_freeze.md),
[G17A](phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md),
[G17B](phase_6g_g17b_session_svc_2b_contract_freeze.md), and
[G17C](phase_6g_g17c_session_mutation_guard_runtime_foundation.md) retain their
decision-time and implementation authority. SessionSvc-2A and SessionSvc-2B
remain implemented and uncomposed; G17D plans SessionSvc-3 without modifying
those runtimes.

The persistence foundations in G16R/S, G16T/U, and G16V/W/W.1 remain unchanged.
They supply current-session touch/revocation, same-row rotation, owner-safe
inventory, revoke-one-other, revoke-all, stable ordering, lock order, and
function hardening. G17D adds only a future application-service contract over
those existing uncomposed ports.

## 4. Current application and unresolved SessionSvc-3 inventory

The shipped application remains filesystem-backed, PostgreSQL-uncomposed, and
exactly 30 FastAPI method/path operations with 30 health capabilities. It has no
browser authentication, authentication Cookie, FastAPI CSRF endpoint,
account/session route, SessionSvc-3, Auth0, or OIDC behavior.

AuthDB-1/2/3, SessionSvc-1, SessionSvc-2A, and SessionSvc-2B are implemented but
uncomposed. Before G17D, SessionSvc-3 still lacked an exact owner-safe inventory
service, current-marker rule, rotation application-service boundary,
revocation-family boundary, private digest handoff, safe browser metadata owner,
Cookie-intent matrix, and independent unit/PostgreSQL acceptance ownership.

## 5. Candidate comparison and selected decomposition

| Candidate | Runtime shape | Decision |
| --- | --- | --- |
| A — one broad SessionSvc-3 runtime | inventory, rotation, logout, revoke-one, and revoke-all in one slice | rejected: read and mutation transaction owners, fresh-secret handling, Cookie outcomes, and race models are materially different |
| B — three bounded runtimes | 3A inventory/current marker; 3B rotation/replacement intent; 3C revocation family | **selected** |
| C — two runtimes | inventory first, then every mutation in one broad mutation slice | rejected: rotation alone owns fresh token/digest/c1 material and response-loss risk |
| D — four-plus mutation micro-slices | split each individual revoke operation into its own runtime after inventory/rotation | rejected: the revoke family shares one private digest seam, auth UoW, lock domain, audit identity, fail-safe validation, and Cookie policy family |
| E — defer until OIDC/Auth0/BFF | postpone application-service contracts until transport/provider composition | rejected: it would leave future BFF composition to invent security-critical transaction and secret boundaries |

Candidate B best preserves read UoW versus auth mutation UoW separation, fresh-
secret and private-digest ownership, different Cookie dispositions, different
concurrency/race models, independent unit/PostgreSQL acceptance, and future BFF
misuse resistance.

The exact selected slices are:

1. **SessionSvc-3A — Owner-Safe Active-Session Inventory and Exactly-One
   Current Marker**.
2. **SessionSvc-3B — Current-Session Rotation and Replacement-Cookie Intent**.
3. **SessionSvc-3C — Logout, Revoke-One-Other, and Revoke-All Orchestration**.

## 6. Exact first future runtime and phase reservation

The exact first future runtime is **SessionSvc-3A — Owner-Safe Active-Session
Inventory and Exactly-One Current Marker Runtime Foundation**. The Chinese name
is **SessionSvc-3A — 所有者安全的活动会话清单与唯一当前会话标记运行时基础**.

`Phase 6G-G17E` is reserved only for that future runtime. G17E is not approved,
implemented, or started. G17D creates no G17E source/test artifact and assigns
no final phase number to SessionSvc-3B or SessionSvc-3C.

SessionSvc-3A owns only:

- one current-session resolution through public `CurrentSessionService.resolve`;
- one owner-bound active-session summary read;
- exactly-one current-marker derivation;
- one safe public session-inventory projection; and
- one closed outcome and Cookie disposition.

It owns no mutation guard, c1 verification, digest, rotation, revocation, fresh
token, Cookie serialization, `Set-Cookie`, BFF header, Auth0, or OIDC behavior.

## 7. Exact future G17E path contract

Future G17E may change exactly these Python source/test paths:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/session_inventory.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_inventory.py
backend/tests/integration/test_current_session_service_postgresql.py
```

The arithmetic is exact: three existing files modified, two new files created,
five total Python source/test paths. A safe implementation need for a sixth
Python path is a stop requiring separate review.

The following must remain byte-identical in future G17E:

```text
backend/src/game_market_intel/authentication/session_security.py
backend/src/game_market_intel/authentication/current_session.py
backend/src/game_market_intel/authentication/csrf.py
backend/src/game_market_intel/authentication/mutation_guard.py
backend/src/game_market_intel/storage/**
backend/src/game_market_intel/api/**
backend/src/game_market_intel/config.py
backend/.env.example
backend/pyproject.toml
all dependency/lock files
.codex/environments/environment.toml
backend/tools/verification/postgresql_foundation.py
backend/alembic/**
frontend/**
webextension/**
```

## 8. Exact future package exports

Future G17E preserves the current fourteen names in exact order and appends the
following four names:

1. `ApplicationSessionTokenCodec`
2. `SessionHmacKeyring`
3. `CurrentSessionService`
4. `CurrentSessionOutcome`
5. `CookieDisposition`
6. `SafeAuthenticatedSessionContext`
7. `CurrentSessionResolution`
8. `CsrfHmacKeyring`
9. `SessionCsrfBootstrapService`
10. `SessionCsrfBootstrapResult`
11. `SessionMutationGuard`
12. `SessionMutationOutcome`
13. `SessionMutationRequestMetadata`
14. `SessionMutationAuthorizationResult`
15. `OwnSessionInventoryService`
16. `OwnSessionInventoryOutcome`
17. `OwnApplicationSessionSummary`
18. `OwnSessionInventoryResult`

No private proof, digest, raw token, c1 codec, internal timestamp, persistence
record, or private mutation material becomes a package export.

## 9. Exact future public records

The outcome alias is exact:

```python
type OwnSessionInventoryOutcome = Literal[
    "available",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]
```

The public summary has exact field order:

```python
@dataclass(frozen=True, slots=True)
class OwnApplicationSessionSummary:
    session_id: UUID = field(repr=False)
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    browser_family: ApplicationSessionBrowserFamily | None
    operating_system_family: ApplicationSessionOperatingSystemFamily | None
    is_current: bool
```

Each summary requires an exact UUID; aware UTC timestamps satisfying
`created_at <= last_seen_at < idle_expires_at <= absolute_expires_at`; an exact
closed browser family or `None`; an exact closed operating-system family or
`None`; and an exact `bool` current marker. It is frozen and slotted, suppresses
the session UUID from repr, and owns no serializer or persistence method.

The public result has exact field order:

```python
@dataclass(frozen=True, slots=True)
class OwnSessionInventoryResult:
    outcome: OwnSessionInventoryOutcome
    cookie_disposition: CookieDisposition
    sessions: tuple[OwnApplicationSessionSummary, ...] = field(repr=False)
```

Its lawful matrix is exact:

| Outcome | Cookie disposition | Sessions |
| --- | --- | --- |
| `available` | `retain_cookie` | exact tuple of 1–10 lawful summaries |
| `anonymous` | `no_cookie_action` | empty tuple |
| `invalid_session` | `clear_cookie` | empty tuple |
| `account_unavailable` | `clear_cookie` | empty tuple |
| `deletion_pending` | `clear_cookie` | empty tuple |
| `service_unavailable` | `retain_cookie` | empty tuple |

An `available` tuple has unique session IDs, exactly one `is_current`, and the
unchanged repository order. Every other combination raises one generic,
privacy-safe `ValueError`.

## 10. Exact future service surface and construction

The public service signature is exact:

```python
class OwnSessionInventoryService:
    def __init__(
        self,
        current_session_service: CurrentSessionService,
        *,
        authenticated_uow_factory: Callable[
            [UUID],
            AuthenticatedPersistenceUnitOfWork,
        ],
        clock: Callable[[], datetime],
    ) -> None: ...

    def __repr__(self) -> str:
        return "OwnSessionInventoryService()"

    def list_active_sessions(
        self,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> OwnSessionInventoryResult: ...
```

Construction requires `type(current_session_service) is CurrentSessionService`
and callable UoW/clock dependencies. It invokes no dependency, clock, database,
environment, or network and exposes only the fixed safe representation.

Calls require an exact `str` or `None` Cookie value and an exact UUID
correlation ID. Caller type failure raises one generic `ValueError` before any
dependency work.

## 11. Exact execution and UoW terminal order

Future SessionSvc-3A executes in this exact order:

```text
validate exact caller inputs
-> call CurrentSessionService.resolve exactly once
-> validate exact CurrentSessionResolution
-> map a non-authenticated outcome immediately
-> read the inventory-service clock exactly once
-> validate and normalize one aware-UTC observed_at
-> call authenticated_uow_factory(context.user_id) exactly once
-> enter one AuthenticatedPersistenceUnitOfWork
-> verify uow.owner_user_id == context.user_id
-> call list_active_summaries(context.user_id, observed_at=observed_at) exactly once
-> explicitly rollback the successful read transaction exactly once
-> exit and close the UoW
-> independently validate tuple, records, order, timestamps, and current marker
-> project exact public summaries
-> return available
```

The explicit successful-read terminal action is `rollback`, not `commit`. A
successful repository call is rolled back before UoW exit even when the returned
value will later fail independent service validation. Entry, owner, repository,
rollback, exit, or validation failures close as `service_unavailable` with
`retain_cookie` and an empty tuple. The UoW still owns cleanup. There is no
commit, retry, second UoW, or second resolution. Non-`Exception`
`BaseException` values propagate.

Non-authenticated current-session results cause zero inventory clock reads,
zero authenticated UoW factory calls, and zero repository calls. The
authenticated maximum is one public resolve, one inventory clock read, one
authenticated UoW, one summary read, one explicit rollback, and zero commits.

SessionSvc-3A never calls `SessionMutationGuard`,
`CurrentSessionService._resolve_with_proof`, a digest derivation, c1 verification,
or an auth function-only UoW.

## 12. Independent inventory observation time

`OwnSessionInventoryService` owns one independent `observed_at`. It is read only
after public current-session resolution returns `authenticated` and before the
authenticated UoW factory is called. The exact same normalized UTC value is used
for the repository `observed_at`, active-row validation, future-timestamp
validation, and current-row validation.

`context.last_seen_at` is not request observation time because it may be a five-
minute-coalesced persisted timestamp. A second current-session call, private
current-service timestamp expansion, repository wall clock, database `now()`,
or multiple service clock reads is forbidden.

Clock failure, naive time, invalid offset, overflow, or UTC-normalization failure
returns `service_unavailable`, retains the Cookie, publishes no sessions, and
performs zero authenticated UoW work.

## 13. Inventory, order, and current-marker invariants

After the read UoW is closed, the service independently requires:

- an exact tuple with length `1..10`;
- every item to be exactly `AuthenticatedApplicationSessionSummary`;
- unique exact UUIDs;
- every item active at the inventory `observed_at`;
- no future `last_seen_at`;
- lawful aware-UTC timestamp shapes;
- exact closed browser and operating-system families or `None`;
- unchanged repository ordering; and
- exactly one row whose `session_id == context.session_id`.

The exact repository order is `last_seen_at DESC`, `created_at DESC`, then
`session_id ASC`. Future service-side validation uses UUID integer/16-byte
ascending order compatible with PostgreSQL UUID ascending order; it never
reorders the tuple. The current marker is never accepted from a client, stored
in PostgreSQL, or supplied by the repository; only the service derives it from
the trusted current-session context.

Zero or multiple current matches fail closed as `service_unavailable`, retain
the Cookie, and publish no inventory. The current row additionally requires:

```text
summary.created_at == context.created_at
summary.absolute_expires_at == context.absolute_expires_at
summary.last_seen_at >= context.last_seen_at
summary.last_seen_at <= inventory observed_at
summary.idle_expires_at >= context.idle_expires_at
summary.idle_expires_at <= summary.absolute_expires_at
```

This allows a lawful concurrent later touch or rotation without permitting
timestamp regression. If the current session is revoked or expires between
resolution and inventory, its row may disappear; the result is
`service_unavailable` / `retain_cookie` / empty sessions. There is no second
resolution and no inventory without one current marker.

## 14. Privacy and failure boundary

The public summary may contain only opaque session UUID, creation/last-seen/
idle-expiry/absolute-expiry timestamps, closed browser family, closed operating-
system family, and `is_current`.

It never contains user UUID/role/status, token hash, raw token/session bytes,
key ID, proof, digest, rotation counter, revocation state/reason, `client_kind`,
raw User-Agent, IP address, complete safe-client metadata, provider identity,
email, correlation UUID, or database information. Public/service repr, generic
errors, and test output expose no session UUID or dependency detail.

SessionSvc-3A performs no persistence mutation, commit, audit/log event,
provider/network call, or direct SQL. Ordinary dependency or invariant failures
map to one generic `service_unavailable` result; `BaseException` propagates.

## 15. Future G17E unit acceptance

`backend/tests/unit/test_session_inventory.py` owns exhaustive 3A unit
acceptance: exact eighteen-name exports and private-name absence; exact record
fields; frozen/slotted/repr behavior; every lawful/unlawful result combination;
constructor type/laziness; caller validation; every current-session mapping; one
resolve and post-auth clock maximum; one UoW/factory/repository maximum; explicit
successful-read rollback; zero commit; owner mismatch; 0/1/10/11 boundaries;
duplicate IDs; stable ordering; future/expired timestamps; zero/two current
markers; current timestamp regression and lawful concurrent advance; closed
browser/OS families; ordinary dependency failure; `BaseException` propagation;
and privacy-safe repr/error/output.

`backend/tests/unit/test_session_security.py` updates the exact package export
assertion from 14 to 18 without weakening private-name absence checks.

## 16. Future G17E real PostgreSQL acceptance

`backend/tests/integration/test_current_session_service_postgresql.py` remains
the sole live-database owner. Future acceptance proves one valid selected Cookie
resolves/touches once; one owner-context authenticated UoW; one summary query;
exactly one current marker; stable order; 1..10 sessions; A/B owner isolation;
RLS plus explicit owner predicate; no client-provided current UUID; safe session
UUID projection; no token/digest/raw metadata publication; concurrent current
touch compatibility; concurrent revoke/expiry fail-closed behavior; owner
mismatch fail closed; zero commits; explicit read rollback/cleanup; and
`mandatory skips: 0`.

G17E creates no second database harness, verifier, migration, role, grant,
policy, function, or table. It must preserve clean/hostile full tests, Ruff,
strict mypy, clean/hostile offline CLI, Alembic byte parity, the unchanged
PostgreSQL foundation verifier, 30/30 no-connect behavior, zero provider calls,
zero dependency/config/API/frontend/WebExtension delta, and cleanup. These are
future G17E gates, not G17D execution results.

## 17. Future private mutation-material direction

Future SessionSvc-3B/3C planning may extend the guard with this same-package
private record direction:

```python
@dataclass(frozen=True, slots=True, repr=False)
class _SessionMutationAuthorizationMaterial:
    authorization: SessionMutationAuthorizationResult
    current_session_digest: bytes | None = field(repr=False)
    observed_at: datetime | None = field(repr=False)
```

The future private guard method direction is:

```python
SessionMutationGuard._authorize_with_mutation_material(
    request: SessionMutationRequestMetadata,
) -> _SessionMutationAuthorizationMaterial
```

For `authorized`, the public authorization is authorized with its safe context,
the digest is a defensively copied exact 32 bytes, and `observed_at` is the exact
aware-UTC guard observation time. Every non-authorized outcome carries `None`
for digest and observation time.

The record never carries raw session bytes/Cookie, key ID, full proof, c1 token,
CSRF key, database UoW, or callback. It uses no cache, `ContextVar`, thread-local,
or process-global material. It does not permit BFF-provided authorization
booleans or caller-provided authenticated contexts.

Public `SessionMutationGuard.authorize()` remains unchanged. A future
implementation has one authoritative guard execution path:

```text
public authorize()
-> invokes the private material-producing path exactly once
-> discards private material
-> returns only public authorization

future SessionSvc-3B/3C
-> invokes the private material-producing path exactly once
-> does not call public authorize() first
```

G17B's statement that SessionSvc-3 invokes `authorize()` is prospectively
clarified to mean that SessionSvc-3 invokes the same guard-owned authoritative
authorization path and may consume only a same-package private material result.
This is not a G17C defect, hardening slice, or public API widening. Proof and
digest remain private and there is no duplicate current-session resolution.

## 18. Future safe browser metadata ownership

Future transport/BFF composition collects and classifies bounded browser
information into one provider-neutral typed `SafeBrowserClientMetadata` record.
Its intended fields are only:

```text
browser_family:
chrome | edge | firefox | safari | other | None

operating_system_family:
windows | macos | linux | ios | android | other | None
```

Future SessionSvc-3B validates that exact typed record, constructs the existing
database `safe_client_metadata` mapping, sets `client_kind = "browser"`, and
passes no raw transport value to persistence. The mapping has only
`client_kind`, optional `browser_family`, and optional
`operating_system_family`; all present values are strings and the mapping stays
within the existing 512-byte PostgreSQL-text boundary.

Raw User-Agent, IP address, provider-specific request objects, old inventory
summaries, unknown stored metadata, and fixed placeholders do not cross into the
lifecycle service. G17D freezes no User-Agent parser, Client Hints policy, raw-
header contract, exact 3B public API/path, or 3B phase number. It does not modify
`ApplicationSessionRotationRequest`, the `gmi.rotate_application_session`
signature, schema, migration, or database function.

## 19. Descriptive SessionSvc-3B boundary

Future 3B owns one authorized current-session rotation and this responsibility
graph:

```text
guard private material -> current digest + safe context + one guard observed_at
ApplicationSessionTokenCodec -> one fresh wire token + raw secret + new digest
session-security helpers -> user-session-set lock + new-digest lock
SessionSvc-3B -> safe metadata validation + audit UUID + correlation binding
              -> one auth UoW + one rotation call + result validation
              -> replacement Cookie/c1 intent assembly
private CSRF codec -> replacement c1 bound to the new raw session secret
future BFF -> actual Set-Cookie only after committed success
future React -> replacement c1 only; never Cookie/proof/digest/raw token
```

Rotation preserves the same session row, session UUID, user UUID, `created_at`,
and absolute expiry while producing a new digest, new `last_seen_at`, new idle
expiry, incremented rotation counter, and no old-token grace. Pre-commit failure
discards generated replacement token/c1 and produces no replacement intent.
After commit only a safe replacement intent may cross to BFF. Response loss
after commit remains a future 3B exact-contract problem and may require
reauthentication; G17D does not claim it is solved.

## 20. Descriptive SessionSvc-3C boundary

Future 3C remains one bounded revocation family because logout/current revoke,
revoke-one-other, and revoke-all share private current digest, user-session-set
locking, one auth function-only UoW per operation, audit UUID ownership, closed
fail-safe result validation, and Cookie disposition policy. It creates no fresh
token, digest, c1, or safe-client metadata.

Logout receives `SessionMutationRequestMetadata`, owns the guard dependency,
uses one private mutation-material result, and calls
`revoke_current_application_session` once. Local database revocation remains
separate from future Auth0 logout navigation. A successful/local terminal result
produces clear-Cookie intent; exact unavailable/idempotency/commit-failure
mapping remains future 3C contract work.

Revoke-one-other accepts one explicit target UUID, requires it to differ from
the current UUID, performs one guard authorization and one auth UoW/function
call, retains the current Cookie, and exposes no target existence/ownership
oracle beyond a closed result.

Revoke-all includes the current session, performs one guard authorization, one
auth UoW, and one `revoke_all_application_sessions` call with no iterative
service loop. Success clears the Cookie and the validated revoked count remains
`1..10`.

## 21. Current database preservation

G17D leaves the database exactly unchanged:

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

No database object, migration, role, grant, policy, function, signature,
privilege, connection, or composition changes in this slice.

## 22. OIDC, AuthDB-4, data, source, and operations sequencing

The immediate session sequence is:

```text
G17C Closed
-> G17D contract freeze
-> reserved future G17E SessionSvc-3A
-> separately planned SessionSvc-3B
-> separately planned SessionSvc-3C
```

The following may proceed as separately gated parallel planning: OIDC Core,
AuthDB-4 decomposition, Report History PostgreSQL, Project Records PostgreSQL,
selected-source methods, and hosted operations.

Final BFF account/session composition requires convergence of SessionSvc-2B,
the relevant SessionSvc-3 runtimes, OIDC Core, Auth0 adapter/configuration, and
database Engine/Session/UoW composition. G17D adds no such edge.

The selected source order remains OpenCritic, IsThereAnyDeal, then Gamalytic.
No source method, runtime, legal, commercial, or live-acceptance conclusion is
changed.

## 23. Full v1.0 dependency graph and stage table

```mermaid
flowchart TD
    G17C["G17C Closed"] --> G17D["G17D SessionSvc-3 freeze"]
    G17D --> G17E["G17E reserved: SessionSvc-3A"]
    G17E --> S3B["later SessionSvc-3B rotation"]
    S3B --> S3C["later SessionSvc-3C revocations"]
    G17C --> SVC["session services: 2B + relevant 3A/3B/3C"]
    S3C --> SVC
    OIDC["OIDC Core"] --> AUTH0["Auth0 adapter/config/live acceptance"]
    AUTH0 --> CONVERGE["BFF convergence"]
    DBCOMP["database Engine/Session/UoW composition"] --> CONVERGE
    SVC --> CONVERGE
    DB4["AuthDB-4 planning/runtime"] --> FORMATIVE["final formative testing"]
    REPORT["Report + Project PostgreSQL"] --> MIGRATE["filesystem migration"]
    SOURCES["selected-source methods/runtimes/live acceptance"] --> FORMATIVE
    OPS["hosted operations"] --> RECOVERY["backup/PITR/restore"]
    CONVERGE --> BFF["FastAPI BFF + Cookie + CSRF"]
    BFF --> UX["React account/session UX"]
    UX --> FORMATIVE
    MIGRATE --> FORMATIVE
    RECOVERY --> FORMATIVE
    FORMATIVE --> G2["Gate 2"]
    G2 --> G3["Gate 3"]
    G3 --> G4["Gate 4"]
    G4 --> G5["Gate 5"]
    G5 --> G6["Gate 6"]
```

| Stage | State after G17D |
| --- | --- |
| G17C / SessionSvc-2B | implemented, accepted, uncomposed, Closed |
| G17D | docs-only contract freeze; zero runtime/database change |
| G17E / SessionSvc-3A | reserved, exact-planned, unapproved, unimplemented, not started |
| SessionSvc-3B/3C | descriptive future boundaries; separately gated |
| OIDC/Auth0 and AuthDB-4 | parallel future work; not composed |
| report/project persistence and migration | parallel future work |
| selected sources and hosted operations | separately gated future work |
| FastAPI BFF and React UX | require convergence; future |
| final formative testing | after lifecycle/data/source/deployment convergence |

Gate 1 remains **Mixed / Narrow**, accepted with retained bounded limitations,
and Closed. Gate 2 remains mandatory, unapproved, and not started. Gate 3 is not
started. Gate 4 remains the repository-visibility decision and is not started.
Gate 5 remains blocked. Gate 6 is not approved. Deferred/post-v1.0 work is not
promoted into minimum v1.0.

## 24. Documentation material boundary

The exact G17D material allowlist is twelve Markdown paths:

```text
AGENTS.md
README.md
backend/README.md
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
docs/phase_6g_g16z_session_svc_2_contract_freeze.md
docs/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md
docs/phase_6g_g17b_session_svc_2b_contract_freeze.md
docs/phase_6g_g17c_session_mutation_guard_runtime_foundation.md
docs/phase_6g_g17d_session_svc_3_contract_freeze.md
```

`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` are excluded from
material and may change only in the compact two-file status correction after a
successful first push and complete read-back. A thirteenth material path
requires a stop and separate scope review.

## 25. Verification boundary

G17D executes only native/direct/GitHub authority checks and proportional
documentation/static validation: exact scope and diff review; staged/worktree
blob equality; `git diff --check`; strict UTF-8 without BOM; LF/final-newline/
trailing-whitespace checks; heading, fence, table, inline-code, Mermaid, and
relative-link structure; historical-path integrity; compact G16Z links;
phase/status terminology; SHA/tree/parent and inventory arithmetic; 14-to-18
export and 3-existing/2-new path arithmetic; matrices/call counts; private/public
boundaries; path portability; fixed-v0.9 identity; no secret/private local path;
no future-success preclaim; and no runtime/configuration/dependency delta.

Environment Setup, `pip check`, Ruff, mypy, pytest, Offline CLI, Alembic
execution, PostgreSQL, Docker, frontend, WebExtension, browser, real Chrome,
native download, OIDC/Auth0/email, live provider/source/model, penetration
testing, deployment, backup/restore/PITR, and Gate 2 are
**OMITTED — NOT PASSED**. Historical G17C runtime evidence is not reused as
G17D evidence.

## 26. Fixed v0.9 preservation

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G17D does not move
or modify it.

## 27. Delivery boundary

The authorized path is direct fast-forward delivery from local-only branch
`codex/phase-6g-g17d-session-svc-3-contract-freeze`: one twelve-path docs-only
material commit, fresh moved-main guard, fast-forward of local `main`, first
main-only push and native/direct/GitHub read-back, then one exact two-file
compact status correction and second main-only push/read-back. The feature
branch remains local-only.

No pull request, remote feature branch, merge commit, rebase, squash,
cherry-pick, force push, tag, Release, asset, repository metadata, visibility,
ruleset, or branch-protection action belongs to G17D. This material authority
records no future material/status commit identity or pre-delivery push success.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 28. Explicit non-goals and next boundary

G17D does not implement or approve G17E/SessionSvc-3A, implement 3B/3C, change
the guard/current-session/CSRF/token runtime, create a safe metadata record,
modify persistence or database contracts, compose FastAPI, parse/serialize a
Cookie, provision Auth0, perform OIDC/email/provider requests, build React UX,
migrate report/project data, add selected-source runtime, deploy, or advance any
Gate.

After a truthful G17D closure, G17E may be eligible for separate user approval.
No G17E implementation prompt is created by this slice.

## 29. Later G17D.1 correction and G17E implementation relationship

[G17D.1](phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md) later
corrected only the 3A Python allowlist to four existing paths plus two new paths.
[G17E](phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md) then
implements and accepts Candidate B exactly within that corrected six-path
authority. The public signatures, result matrix, one-resolution/one-clock/one-
read sequence, explicit successful-read rollback, post-close validation, stable
storage order, exactly-one current marker, timestamp parity, and privacy
contracts frozen here remain authoritative. G17D itself remains a Closed docs-
only slice; its historical non-approval language describes its decision time.
SessionSvc-3B/3C, private mutation-material runtime, and safe browser metadata
runtime remain future.

## 30. Later G17F SessionSvc-3B exact-contract relationship

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) exactizes only this
document's previously descriptive SessionSvc-3B boundary. G17D Candidate B's
3A/3B/3C decomposition is unchanged. G17F selects one future bounded 3B runtime,
reserves G17G without approval, and freezes the private material, safe metadata,
fresh credential, K2 Cookie action, generic-unavailable retain, temporal,
transaction, close, and response-loss contracts. G17E remains Closed; 3C stays
separately gated.

## 31. Later G17G SessionSvc-3B implementation relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
implements exactly Candidate B's SessionSvc-3B segment across the frozen nine
Python paths and 24-name package surface. It adds safe browser metadata, one
private guard handoff, fresh `s1`/digest and replacement `c1`, and one existing
function-only rotation transaction. It remains uncomposed and not user-facing.
G17D and G17E remain Closed without correction, while SessionSvc-3C and its
logout/current, revoke-one-other, and revoke-all services remain future and
separately gated.

## 32. Later G17H SessionSvc-3C exact-contract relationship

[G17H](phase_6g_g17h_session_revocation_contract_freeze.md) later exactizes this
document's descriptive SessionSvc-3C boundary and preserves Candidate B's
3A/3B/3C decomposition. Within 3C, it selects one bounded three-operation
runtime: one future `OwnSessionRevocationService`, one private guard execution,
one temporal prerequisite, one lock/event/UoW pattern, three operation-specific
results, generic unavailable/no-oracle mapping, and operation-specific commit/
close semantics. The future allowlist is eight Python paths; the package moves
from 24 to 28 exports with five executable export owners; the existing
PostgreSQL integration owner remains. G17I is reserved only and unapproved.
G17H implements no runtime, database, API, Cookie/CSRF transport, OIDC/Auth0,
frontend, or application-composition edge.

## Later G17I relationship

G17I separately implements G17H's SessionSvc-3C contract inside G17D's frozen
SessionSvc-3 family. The exact eight-Python-path boundary, 28 package exports,
five executable export owners, and existing PostgreSQL integration owner are now
realized and accepted. G17D remains Closed planning; G17I adds no route, browser
transport, provider execution, migration, or application composition.
