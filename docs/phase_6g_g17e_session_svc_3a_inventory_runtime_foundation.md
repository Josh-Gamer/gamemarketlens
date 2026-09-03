# Phase 6G-G17E — SessionSvc-3A Owner-Safe Active-Session Inventory and Exactly-One Current Marker Runtime Foundation

## 1. Classification and starting authority

G17E is a bounded backend-only runtime slice. It implements only provider-neutral
SessionSvc-3A as an uncomposed application-service foundation. It does not create
a user-facing session list, authentication route, Cookie transport, OIDC/Auth0
integration, or current-application PostgreSQL composition.

Implementation started from GitHub pushed `main`
`15e6502565b7f49d5fa8a23279164f62b0e6de0c`, titled
`docs: record Phase 6G-G17D.1 push status`, with tree
`8bae83e72921b1253b1d0abdb0e26b5e587b7551` and sole parent
`be961bdd4ce34c7be91b8d0e3635bd0b3959a9a8`, as resolved by native Git and the
GitHub connector at preflight.
Local `main`, `origin/main`, `FETCH_HEAD`, direct remote, and GitHub agreed;
ahead/behind was `0/0`; every registered worktree was clean and operation-free.
The local feature branch is `codex/phase-6g-g17e-session-inventory`.

G17D and G17D.1 remain Closed docs-only authorities. G17D freezes Candidate B's
3A execution/result/privacy contract; G17D.1 corrects its Python allowlist from
five to six paths by adding the existing mutation-guard export-test owner. G17E
honors both authorities without reopening their decision-time bodies.

## 2. Exact material and Python boundary

The Python implementation changes exactly six paths: four existing and two new.

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/session_inventory.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/integration/test_current_session_service_postgresql.py
```

The material documentation boundary is this file plus `AGENTS.md`, both READMEs,
`docs/architecture.md`, G15, G16H, G16W, G16X, G16Y, G17D, and G17D.1: twelve
documentation paths and eighteen material paths total. No protected current-
session, token, CSRF, mutation-guard, persistence, migration, configuration,
dependency, API, frontend, or WebExtension source changes.

## 3. Public surface

The authentication package retains its original fourteen names and appends, in
this exact order:

```text
OwnSessionInventoryService
OwnSessionInventoryOutcome
OwnApplicationSessionSummary
OwnSessionInventoryResult
```

The resulting package surface has exactly eighteen ordered exports. Storage
records, UoW protocols, token/digest/proof types, trusted-origin internals,
mutation authorization material, and validation helpers remain private.

The public operation is:

```python
OwnSessionInventoryService.list_active_sessions(
    self,
    session_cookie: str | None,
    *,
    correlation_id: UUID,
) -> OwnSessionInventoryResult
```

`OwnSessionInventoryOutcome` is the closed literal set `available`, `anonymous`,
`invalid_session`, `account_unavailable`, `deletion_pending`, and
`service_unavailable`. `OwnApplicationSessionSummary` is frozen and slotted and
contains only `session_id`, four UTC timestamps, closed optional browser and OS
families, and `is_current`. Its session identifier is excluded from `repr`.
`OwnSessionInventoryResult` is frozen and slotted; its summary tuple is excluded
from `repr`.

Construction requires the exact `CurrentSessionService` type plus callable
owner-bound UoW factory and clock. It invokes no dependency, time, entropy,
environment, database, or network work and has the fixed representation
`OwnSessionInventoryService()`.

## 4. Resolution and closed result matrix

Caller values require exact `str | None` Cookie and exact `UUID` correlation
types. The service calls public `CurrentSessionService.resolve` exactly once and
revalidates the exact safe result/context type, closed outcome/Cookie pairing,
exact UUID/role fields, UTC-aware timestamps, and chronology.

Unauthenticated outcomes map without an inventory clock or UoW:

| Resolution | Cookie disposition | Sessions |
| --- | --- | --- |
| `anonymous` | `no_cookie_action` | empty |
| `invalid_session` | `clear_cookie` | empty |
| `account_unavailable` | `clear_cookie` | empty |
| `deletion_pending` | `clear_cookie` | empty |
| `service_unavailable` | `retain_cookie` | empty |

Only a valid authenticated resolution can return `available`, always with
`retain_cookie` and a nonempty tuple of one through ten summaries. Every
ordinary dependency, validation, race, or close failure returns
`service_unavailable` / `retain_cookie` / empty. `BaseException` is not swallowed.
Inventory inconsistency never clears the Cookie or publishes a partial list.

## 5. Owner-bound read and explicit rollback

After authenticated resolution, the service reads its independent inventory
clock exactly once and normalizes it to UTC. It calls the UoW factory once with
the resolved `user_id`, enters one authenticated UoW, verifies exact owner
identity, accesses `application_sessions` once, and calls
`list_active_summaries(user_id, observed_at=...)` once.

The raw returned value is retained without inspection inside the transaction.
The service explicitly calls `rollback()` once after a successful read, exits
and closes the UoW, and only then validates and projects the raw tuple. It never
calls `commit()`, a mutation port, an audit port, logging, or telemetry.

This effect boundary is deliberate: the delegated `CurrentSessionService`
resolution may still execute its previously accepted eligible touch, commit,
and audit. G17E changes none of that behavior. The G17E-owned inventory clock and
read add zero mutation, commit, or audit.

## 6. Post-close projection and concurrency interpretation

Post-close validation requires the exact storage summary type, an exact tuple of
one through ten unique sessions, exact UUIDs, UTC-normalized exact datetimes,
closed metadata families, and `created_at <= last_seen_at < idle_expires_at <=
absolute_expires_at`. Every row must be active at the independent observation;
`last_seen_at <= observed_at`, while both expiries are later than it.

The repository order is accepted only when already canonical and is never sorted
or repaired: `last_seen_at DESC`, then `created_at DESC`, then `UUID.int ASC`.
The service derives `is_current` only by equality with the resolved session ID
and requires exactly one match. The current row must preserve exact resolved
creation and absolute-expiry timestamps. Its last-seen value may advance only
from the resolved value through the inventory observation; its idle expiry may
advance only from the resolved value through its absolute expiry. This bounded
interpretation admits a lawful concurrent touch and fails closed on missing,
duplicate, revoked, expired, reordered, post-observation, or parity-breaking
state. There is no retry or second resolution.

## 7. Privacy and failure boundary

Errors and public representations are generic. Results, exceptions, stdout, and
stderr do not disclose Cookie/token/digest/proof material, user/session/
correlation identifiers, SQL, connection data, dependency exceptions, raw
metadata, or private storage objects. The new module contains no FastAPI,
Starlette, SQLAlchemy, Alembic, provider, network, environment, logging, audit,
cache, singleton, context-local, or thread-local behavior.

## 8. Acceptance evidence

The owning unit matrix covers the exact eighteen-name export surface, signatures,
records, closed families/result matrix, exact construction and input checks,
resolution mapping, one-resolution/clock/UoW/read call counts, explicit rollback,
post-close validation, canonical order, current-marker and timestamp parity,
ordinary failure closure, `BaseException` propagation, and privacy. The focused
authentication/persistence suite passed 596 tests.

Independent clean and exact canonical seven-variable-hostile full pytest each
passed 3,320 tests with the same nineteen known dependency/Alembic deprecation
warnings. `pip check`, Ruff format/lint over 270 files, and strict mypy over 270
source/test/tool files passed. Clean and hostile canonical Offline CLI each
passed seven paths and eight outputs with mock/fixture-only authority, active
outbound guards, zero provider calls, and full external-root cleanup.

Alembic remains one root, one `g16v0011` head, eleven linear revisions, and byte-
identical migration/verifier content; complete offline upgrade and downgrade SQL
passed. The unchanged PostgreSQL 18.6 foundation verifier passed every catalog,
security, lifecycle, downgrade/re-upgrade, and cleanup check with mandatory skips
zero. The extended SessionSvc integration passed SessionSvc-1/2A/2B preservation
and the 3A one/ten/over-limit, ordering, isolation, race, rollback, call-count,
audit, and privacy matrix with mandatory skips zero and cleanup.

## 9. Database and current-application preservation

Current database inventory remains exactly eleven revisions, six business
tables, 69 columns, 31 indexes, 25 policies, thirteen production functions,
27 auth function-owner ACL groups, and eleven auth-runtime EXECUTE signatures.
G17E creates no migration, table, column, index, policy, function, grant, role,
repository, or persistence mapping.

With `GMI_DATABASE_URL` absent and with a syntactically valid unreachable value,
the current FastAPI application remains exactly thirty method/path operations
and thirty health capabilities, with zero Engine construction, connection,
migration, authentication/session route, `SessionMutationGuard` construction,
or `OwnSessionInventoryService` construction. FastAPI does not import or compose
G17E. The shipped runtime remains filesystem-backed and PostgreSQL-uncomposed.
No browser Cookie is read, written, replaced, or cleared by current application.

## 10. Omitted gates and claim boundary

Frontend, WebExtension, browser session-list acceptance, real-Chrome 200%, native
download, Auth0/OIDC/email, live provider/source/model, penetration testing,
production security certification, hosted readiness, human-user validation,
deployment, backup/restore/PITR, and Gate 2 are **OMITTED — NOT PASSED**. They are
outside this backend-only slice, not silently inherited from historical work.

G17E does not implement SessionSvc-3B or 3C, private mutation-material runtime,
safe browser metadata runtime, OIDC Core, Auth0 adapter/configuration, AuthDB-4,
FastAPI BFF, Cookie transport, React account/session UX, report/project
PostgreSQL persistence, filesystem migration, selected sources, deployment/
recovery, or Gates 2–6.

## 11. Fixed v0.9 and delivery boundary

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom assets.

The authorized delivery is direct fast-forward only: local feature branch,
eighteen-path material commit, clean `main` fast-forward, first main-only push and
read-back, then an exact two-file pushed-status correction and second main-only
push/read-back. The feature branch remains local-only. No PR, remote feature
branch, merge commit, rebase, force push, tag, Release, asset, or repository-
metadata action belongs to G17E. Material/status identities and push success are
recorded only after those events.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 12. Later G17F SessionSvc-3B contract-freeze relationship

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) later plans rotation
after this inventory foundation without modifying or composing SessionSvc-3A.
G17E remains Pass and Closed, its exact 18-path material, 18-name export surface,
one public resolution, inventory clock, owner-bound read UoW, explicit rollback,
post-close validation, stable order, exactly-one current marker, and zero
inventory-owned mutation/commit/audit remain unchanged. G17G is reserved only;
SessionSvc-3B remains unapproved, unimplemented, and not started.

## 13. Later G17G SessionSvc-3B implementation relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
implements the separately approved rotation foundation without modifying or
composing SessionSvc-3A. G17E remains Pass and Closed; its exact source,
resolution, inventory-clock, read-UoW, explicit-rollback, post-close validation,
stable ordering, current-marker, and zero inventory-owned mutation/commit/audit
contracts remain unchanged. The package surface expands only by G17F's six
appended names to exact 24. Inventory has no access to the new proof, digest,
credential, auth UoW, or rotation service. SessionSvc-3C remains future.

## Later G17I relationship

G17I separately implements SessionSvc-3C without calling or changing
`OwnSessionInventoryService`. Inventory remains read-only, explicitly rolls back,
and exposes only its bounded summaries. Revocation uses an auth UoW and existing
mutation functions, never an inventory query or target lookup. G17E remains
Closed, accepted, uncomposed, and unchanged; its decision-time future statement
above remains historical.
