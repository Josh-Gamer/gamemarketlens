# Phase 6G-G16V — Own-Session Inventory, Revoke-One-Other, and Revoke-All Critical-Path Decomposition and Exact Migration Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16V is the approved docs-only, planning-only, authentication/database-
architecture and security slice that closes the exact AuthDB-3C contract. It is
an owner-safe session-management boundary freeze, an exact future-migration
contract freeze, and a zero-runtime repository delivery.

The exact starting pushed `main` is commit
`5f2acdcf4c16d391bb801b8bf3461d6e0e9f9bd1`, title
`docs: record Phase 6G-G16U.1 push status`, tree
`16410ef4fd09dcba15d44a1d354e6126fd16f68e`, with sole parent
`2ca577eb042c71f98be265ea521b4e7262f81cec`. Fresh native fetch,
`FETCH_HEAD`, local `main`, `origin/main`, direct remote `main`, and GitHub
read-back agreed at this commit with zero ahead and zero behind. Pushed `main`
had not moved.

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`
remains titled `v0.9 — Provider-Neutral Game Research`, published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G16V changes no tag,
Release, asset, or repository metadata.

## 2. Existing Codex task-worktree and Environment boundary

G16V uses the existing Codex-provided task worktree. No second, nested, parallel,
or temporary worktree is created. All 17 registered worktrees were clean before
branch creation, the primary `main` worktree was clean, and the local branch
`codex/phase-6g-g16v-own-session-management-freeze` was created directly at the
starting commit.

The current worktree contains the backend virtual environment, its schema-v2
completion marker, and both Node dependency directories. Read-only PowerShell
proof confirmed that the marker's normalized-root hash, six manifest/lockfile
hashes, Python major/minor value, editable flag, and editable backend root all
belong to this exact worktree. G16V invokes no Python or Node command and performs
no dependency installation, environment repair, or Environment configuration
change.

## 3. G16U and G16U.1 closure review

The bounded review result is **Pass** for G16U and **Pass** for G16U.1.

G16U material commit `97ede98a031bbeb4218f8576a215237d51a5a695`, title
`feat: add application-session rotation`, tree
`11dc138dd9c338607fd4a1bc54aa31900cf92ff0`, has sole parent
`50cdd9ed98af105678848bc26202ed19736af70b` and retains its exact 31-path,
4,101-addition, 219-deletion scope. G16U status commit
`d907abb394ef81bce23d33e7f26de678a7605a38` has that material commit as its
sole parent and changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`.

G16U.1 material commit `2ca577eb042c71f98be265ea521b4e7262f81cec`, title
`docs: correct G16U starting authority tree`, tree
`27a93381fdbb54ed6bfac99e9774964a78f0577a`, has sole parent the G16U status
commit and changes exactly three paths with 224 additions and 1 deletion. The
starting G16U commit `50cdd9ed…` has canonical tree
`b96a89510f8e687e4441eb6707a6c6a6fb5ef315`, title
`docs: record Phase 6G-G16T push status`, and sole parent
`c1cc1bd0a9b082efa8d5c038cff5aca70da1db64`. G16U.1 status commit is the G16V
starting commit and changes only the handoff and milestone history.

Current source, migration, tests, verifier structure, graph, records, gateway,
unit-of-work separation, provider alias, and 30/30 no-composition boundary were
independently inspected. Historical G16U execution is repository-recorded and
was not rerun in G16V. Prior PostgreSQL 18.6 execution, 2,696-test execution,
mandatory-skip result, and external cleanup are not independently verifiable
through the GitHub connector and are not G16V execution evidence.

Current head remains exact `g16t0010` with the 10/6/69/31/25/11, 27/9,
8/5/3/5/4, and 16/14 inventories. Rotation request/result records and the typed
gateway operation exist; the auth UoW retains its G16U transaction contract.
Rotation remains same-row and same-session, has no old-digest grace, and writes
exact `session_rotated` with `provider_alias = 'auth0'`. FastAPI still has no
PostgreSQL composition and the application remains exact 30/30.

## 4. Relationship to prior authorities

G15 retains the Model-H hosted-workspace and conditional-source portfolio
direction. G16A retains canonical-artifact, filesystem migration, cutover,
backup, recovery, and deployment architecture. G16H retains Auth0 selection,
opaque-token, Cookie/CSRF, provider lifecycle, BFF, and account UX sequencing.
G16J retains the AuthDB-1 through AuthDB-4 decomposition.

G16Q owns count-ten capacity and stable eviction. G16R owns the AuthDB-3A/3B/3C
decomposition. G16S implements AuthDB-3A current-session touch and local current-
session revocation. G16T closes the exact AuthDB-3B rotation plan. G16U
implements that rotation contract, and G16U.1 corrects only its recorded starting
tree. G16V changes no predecessor decision-time body or implemented behavior.

## 5. Current graph and inventory

The current linear graph is:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
→ g16l0006
→ g16n0007
→ g16p0008
→ g16r0009
→ g16t0010
```

Current exact inventory is 10 revisions, 6 business tables, 69 columns, 31
physical indexes, 25 RLS policies, 11 production functions, 27 auth-function-
owner ACL groups, 9 auth-runtime EXECUTE signatures, 8 capability roles, 5
environment login classes, 3 capability-role memberships, 5 environment-login
memberships, 4 Engine/Session families, 16 authorization failure categories,
and 14 security-audit event names.

The six tables are `gmi.users`, `gmi.external_identities`,
`gmi.application_sessions`, `gmi.oidc_authorization_attempts`,
`gmi.security_audit_events`, and `gmi.authentication_control_state`.

The SHA-256 of the immutable current-head migration
`backend/alembic/versions/g16t0010_add_application_session_rotation.py` is
`6379f6ee0872766089be3cfa3a871827a2b03deb9bdeec5ff2949063405591f1`.

## 6. Current authenticated-session exposure problem

The current authenticated session protocol and facade expose
`list_for_user() -> tuple[ApplicationSessionRecord, ...]`, `rotate()`, and
`revoke()`. `ApplicationSessionRecord` contains the session-token hash and other
internal lifecycle state. The concrete authenticated facade delegates to the
broad repository and currently relies on broad authenticated-runtime session
SELECT plus column UPDATE privileges.

That surface is wider than a browser-facing authenticated service requires and
conflicts with the function-only mutation authority established by G16S and
G16U. AuthDB-3C therefore narrows authenticated reads to a dedicated safe
projection and keeps session mutations exclusively in the auth function gateway.

## 7. Candidate comparison

| Candidate | Exact shape | Result |
| --- | --- | --- |
| A — one coherent owner-session management contract | one owner-safe active-session projection, one service-derived current marker, one revoke-one-other function, one revoke-all function, one future migration, one authenticated direct-access narrowing, and one unified audit/reason/locking/downgrade contract | selected |
| B — split inventory and mutations | safe list first, then mutation functions under separate migration and security authorities | rejected because projection, target, active-state, reason, and no-oracle semantics could drift |
| C — function-only session-list projection | one additional `SECURITY DEFINER` list function and one additional auth-runtime EXECUTE | rejected because the existing owner-context plus RLS path is the correct read authority |
| D — provider-neutral service or BFF first | token codec, current-session service, CSRF, routes, then database planning | rejected because service composition is not a prerequisite for freezing the database contract |

## 8. Terminal Outcome A

**Outcome A — Freeze one coherent AuthDB-3C owner-session management contract,
while preserving separate read and mutation transaction owners.**

List, revoke-one, and revoke-all form one user story: inspect and manage the
active sessions belonging to the authenticated account. Target UUID semantics,
the current marker, active predicate, ordering, no-oracle behavior, direct-access
narrowing, reasons, and audits therefore share one authority. The shared
authority does not combine their transactions: reads use the authenticated
owner-context UoW, while mutations use the auth function-only UoW.

## 9. Selected AuthDB-3C scope

The exact selected scope is:

- one owner-safe active-session summary record and query;
- one current marker derived by a later service from the trusted current UUID;
- removal of broad authenticated session records and mutation methods;
- authenticated-runtime direct privilege narrowing;
- one revoke-one-other mutation contract;
- one revoke-all-active-sessions mutation contract, including current;
- exact reason, audit, RLS, ACL, EXECUTE, lock, upgrade, downgrade, and
  PostgreSQL acceptance contracts.

G16V creates none of these runtime artifacts.

## 10. Future `g16v0011` identity

The exact future migration identity is:

```python
revision = "g16v0011"
down_revision = "g16t0010"
branch_labels = None
depends_on = None
```

The exact future path is
`backend/alembic/versions/g16v0011_add_own_session_inventory_and_revocation.py`.
No file at that path exists in G16V.

## 11. Future graph and inventory

The exact future graph is:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
→ g16l0006
→ g16n0007
→ g16p0008
→ g16r0009
→ g16t0010
→ g16v0011
```

Future target inventory is 11 revisions, 6 business tables, 69 columns, 31
physical indexes, 25 RLS policies, 13 production functions, 27 auth-function-
owner ACL groups, 11 auth-runtime EXECUTE signatures, 8 capability roles, 5
environment login classes, 3 capability-role memberships, 5 environment-login
memberships, 4 Engine/Session families, 16 authorization failure categories,
and 15 security-audit event names.

The structural delta is zero tables, columns, indexes, foreign keys, policies,
roles, logins, memberships, and Engine/Session families; two production
functions; one audit event name; zero auth-function-owner ACL groups; and two
auth-runtime EXECUTE signatures.

## 12. Safe session-summary record

The exact future aliases are:

```python
type ApplicationSessionBrowserFamily = Literal[
    "chrome",
    "edge",
    "firefox",
    "safari",
    "other",
]

type ApplicationSessionOperatingSystemFamily = Literal[
    "windows",
    "macos",
    "linux",
    "ios",
    "android",
    "other",
]
```

The exact future record is:

```python
@dataclass(frozen=True, slots=True)
class AuthenticatedApplicationSessionSummary:
    session_id: UUID = field(repr=False)
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    browser_family: ApplicationSessionBrowserFamily | None
    operating_system_family: ApplicationSessionOperatingSystemFamily | None
```

It is an authenticated owner-safe persistence projection. It contains no user
UUID, token, token hash, key ID, counter, revocation time, reason, raw metadata,
provider identity, email, IP address, raw user-agent, or current marker.

## 13. Safe metadata projection

The query extracts only `client_kind`, `browser_family`, and
`operating_system_family` from `safe_client_metadata`. `client_kind` must be
exact `browser`. Browser and operating-system families must be members of the
closed aliases or null. The repository returns no raw JSON object and logs no
query or result.

Invalid metadata causes safe `PersistenceValidationError`; it is not normalized,
truncated, or replaced with a guessed family.

## 14. Active predicate and stable ordering

The exact active predicate at normalized aware UTC `observed_at` is:

```text
revoked_at IS NULL
idle_expires_at > observed_at
absolute_expires_at > observed_at
```

Equality at idle or absolute expiry is expired. The stable ordering is
`last_seen_at DESC`, `created_at DESC`, then `session_id ASC`. The public result
contains 0 through 10 rows. The query uses `LIMIT 11` only as an invariant probe;
an eleventh active row fails closed and is never silently truncated.

## 15. Current marker derivation

A later service compares the trusted current-session UUID with every returned
summary UUID. The trusted current UUID must occur exactly once in the active
summary set; otherwise the service fails closed and repeats current-session
validation.

The current marker is never accepted from a client, stored in PostgreSQL, added
to the repository query, placed in a Cookie, or written to audit. G16V implements
no current-marker service.

## 16. Authenticated repository narrowing

Future `AuthenticatedApplicationSessionRepository` exposes exactly:

```python
def list_active_summaries(
    self,
    user_id: UUID,
    *,
    observed_at: datetime,
) -> tuple[AuthenticatedApplicationSessionSummary, ...]: ...
```

It accepts no caller-controlled limit. The protocol and concrete facade remove
`list_for_user` returning `ApplicationSessionRecord`, `rotate`, and `revoke`.
The broad internal `ApplicationSessionRepository` and
`PostgresqlApplicationSessionRepository` remain unchanged and are not BFF
authentication authorities.

The authenticated facade exposes no full session record, session-token hash,
generic mutation method, SQLAlchemy Session, or ORM row. Owner mismatch returns
an empty tuple and performs no foreign query.

## 17. Exact summary query

The future `PostgresqlAuthenticatedApplicationSessionRepository` owns its
`owner_user_id`, SQLAlchemy Session, and active guard and executes this dedicated
typed projection:

```sql
SELECT
    session_row.session_id,
    session_row.created_at,
    session_row.last_seen_at,
    session_row.idle_expires_at,
    session_row.absolute_expires_at,
    session_row.safe_client_metadata ->> 'client_kind' AS client_kind,
    session_row.safe_client_metadata ->> 'browser_family' AS browser_family,
    session_row.safe_client_metadata
        ->> 'operating_system_family' AS operating_system_family
FROM gmi.application_sessions AS session_row
JOIN gmi.users AS owning_user
  ON owning_user.user_id = session_row.user_id
WHERE session_row.user_id = :owner_user_id
  AND owning_user.user_id = :owner_user_id
  AND owning_user.status = 'active'
  AND session_row.revoked_at IS NULL
  AND session_row.idle_expires_at > :observed_at
  AND session_row.absolute_expires_at > :observed_at
ORDER BY
    session_row.last_seen_at DESC,
    session_row.created_at DESC,
    session_row.session_id ASC
LIMIT 11
```

The active guard runs before Session use. Transaction-local owner context,
explicit UUID predicates, and RLS all remain mandatory. Every timestamp must be
aware UTC; `created_at <= last_seen_at <= observed_at` and
`idle_expires_at <= absolute_expires_at` must hold. The read uses no `FOR UPDATE`,
mutation, touch, rotation, audit, or broad-repository full-row delegation.

## 18. Authenticated-runtime privilege narrowing

Future `g16v0011` removes `gmi_authenticated_runtime` table-level SELECT and its
column UPDATE grants on `session_token_hash`, `last_seen_at`, `idle_expires_at`,
`revoked_at`, `revocation_reason`, `rotation_counter`, and
`safe_client_metadata`.

The exact future direct grant is:

```sql
GRANT SELECT (
    session_id,
    user_id,
    created_at,
    last_seen_at,
    idle_expires_at,
    absolute_expires_at,
    revoked_at,
    safe_client_metadata
)
ON TABLE gmi.application_sessions
TO gmi_authenticated_runtime;
```

The role has no table-level SELECT; SELECT on `session_token_hash`,
`rotation_counter`, or `revocation_reason`; UPDATE on any session column; INSERT;
DELETE; TRUNCATE; REFERENCES; TRIGGER; MAINTAIN; or grant option.

`rls_application_sessions_authenticated_select_own` remains the owner-isolation
policy. `rls_application_sessions_authenticated_update_own` remains in the
25-policy inventory but supplies no mutation authority after direct UPDATE is
removed. Policy presence is not privilege presence.

## 19. Read versus mutation transaction owners

List sequencing is: pre-auth current-session validation; later optional G16S
touch orchestration; authenticated UoW; `SET LOCAL app.current_user_id`; explicit
owner predicate plus RLS; `list_active_summaries`; then read-transaction commit
or rollback.

Mutation sequencing is: strict Cookie decode and digest derivation; pre-auth
current-session resolution; user/session lifecycle validation; rate and abuse
policy; complete CSRF, Origin/Referer, and Fetch Metadata validation; short auth
function-only UoW; one hardened mutation function; commit; then later HTTP and
Cookie handling.

No provider, Auth0, email, or network call occurs inside a database transaction.
Cookie clearing belongs to the later BFF.

## 20. Revoke-one Python contract

The exact future alias and records are:

```python
type OtherApplicationSessionRevocationOutcome = Literal[
    "revoked",
    "unavailable",
]

@dataclass(frozen=True, slots=True)
class OtherApplicationSessionRevocationRequest:
    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    target_session_id: UUID = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    observed_at: datetime = field(repr=False)
    session_revoked_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)

@dataclass(frozen=True, slots=True)
class OtherApplicationSessionRevocationResult:
    outcome: OtherApplicationSessionRevocationOutcome
    user_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    revoked_at: datetime | None
    revocation_reason: str | None
```

`revoked` requires non-null user/session UUIDs, an aware UTC revocation time,
and exact reason `user_revoked_session`. `unavailable` requires every nullable
field to be null. A target UUID equal to the current UUID returns generic
`unavailable`, with zero mutation and zero audit; it is not converted to logout.

## 21. Revoke-all Python contract

The exact future alias and records are:

```python
type AllApplicationSessionsRevocationOutcome = Literal[
    "revoked",
    "unavailable",
]

@dataclass(frozen=True, slots=True)
class AllApplicationSessionsRevocationRequest:
    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    observed_at: datetime = field(repr=False)
    all_sessions_revoked_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)

@dataclass(frozen=True, slots=True)
class AllApplicationSessionsRevocationResult:
    outcome: AllApplicationSessionsRevocationOutcome
    user_id: UUID | None = field(repr=False)
    revoked_at: datetime | None
    revoked_count: int | None
```

`revoked` requires a non-null user UUID, aware UTC revocation time, and exact
built-in integer count in 1 through 10; bool is rejected. `unavailable` requires
all nullable fields to be null.

Both request families require exact UUID types, exact built-in 32-byte digest
with defensive copy, exact signed-bigint lock key with bool rejected, and aware
UTC-normalized time. Private fields remain absent from `repr`. They carry no raw
token, Cookie, CSRF value, provider SDK, Session, or ORM row.

The gateway adds exactly:

```python
def revoke_one_other_own_application_session(
    self,
    request: OtherApplicationSessionRevocationRequest,
) -> OtherApplicationSessionRevocationResult: ...

def revoke_all_application_sessions(
    self,
    request: AllApplicationSessionsRevocationRequest,
) -> AllApplicationSessionsRevocationResult: ...
```

The existing auth UoW transaction lifecycle remains byte-identical.

## 22. Function signatures

The exact future revoke-one function is:

```sql
gmi.revoke_one_other_own_application_session(
    p_expected_user_id uuid,
    p_current_session_id uuid,
    p_current_session_token_hash bytea,
    p_target_session_id uuid,
    p_user_session_set_lock_key bigint,
    p_observed_at timestamptz,
    p_session_revoked_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    user_id uuid,
    session_id uuid,
    revoked_at timestamptz,
    revocation_reason text
)
```

The exact future revoke-all function is:

```sql
gmi.revoke_all_application_sessions(
    p_expected_user_id uuid,
    p_current_session_id uuid,
    p_current_session_token_hash bytea,
    p_user_session_set_lock_key bigint,
    p_observed_at timestamptz,
    p_all_sessions_revoked_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    user_id uuid,
    revoked_at timestamptz,
    revoked_count integer
)
```

Both are `LANGUAGE plpgsql`, `VOLATILE`, `PARALLEL UNSAFE`, `STRICT`,
`SECURITY DEFINER`, non-LEAKPROOF, owned by `gmi_auth_function_owner`, and fixed
to `search_path = pg_catalog, gmi, pg_temp`. PUBLIC EXECUTE is absent and the
sole runtime caller is `gmi_auth_runtime`. There is no overload, compatibility
alias, helper function, replacement form, dynamic SQL, caller-supplied reason,
provider SDK, raw token, HMAC derivation, or Cookie behavior.

## 23. Common actor-session proof

Both functions first validate digest length 32, finite observation time, and
`observed_at <= transaction_timestamp() + interval '5 minutes'`. Input violation
raises SQLSTATE `23514`, rolls back completely, and writes no mutation or audit.

After the exact user row and per-user session-set lock, both functions re-prove:

- the expected user exists and is active;
- the current session exists and belongs to that user;
- stored digest equals the supplied current digest;
- current `revoked_at IS NULL`;
- current idle and absolute expiries are later than `observed_at`;
- `observed_at >= current last_seen_at`.

Missing, foreign, inactive, wrong-digest, revoked, expired, or backward-time actor
state returns the same generic `unavailable` row.

## 24. Future-time and active-count guards

After actor proof, any own session with `created_at > observed_at` or
`last_seen_at > observed_at` raises SQLSTATE `23514` and rolls back. This guard
does not inspect or lock another user's rows.

Revoke-all validates that the locked active set contains current and has exact
count 1 through 10. A count above 10 raises SQLSTATE `23514`, with complete
rollback, zero mutation, and zero audit.

## 25. Revoke-one owner-safe target locking

The exact lock order is:

1. exact expected user row `FOR UPDATE`;
2. per-user session-set advisory lock;
3. exact current actor session row using current session UUID plus expected user;
4. actor proof and own future-time guard;
5. exact target row using target UUID plus expected user plus target not current;
6. target lifecycle proof;
7. event-ID advisory lock;
8. exact target update;
9. exact audit append.

The target owner predicate is part of the query before `FOR UPDATE`. A foreign
target row is not locked. Missing, foreign, current, revoked, idle-expired, or
absolute-expired targets all return generic `unavailable` without an owner or
lifecycle oracle.

## 26. Revoke-one exact mutation

Success updates only the selected target row:

```text
revoked_at = observed_at
revocation_reason = user_revoked_session
```

It does not change token hash, creation time, last-seen time, idle expiry,
absolute expiry, counter, metadata, actor session, another session, user,
identity, or authorization attempt. It deletes no row. The result returns the
target UUID and exact reason. First lawful success writes one audit; repeat and
unavailable paths write none.

## 27. Revoke-all stable set locking

The exact lock order is:

1. exact expected user row `FOR UPDATE`;
2. per-user session-set advisory lock;
3. exact current actor session row using current session UUID plus expected user;
4. actor proof and own future-time guard;
5. all active own session rows locked in `session_id ASC` order;
6. current presence and exact count 1 through 10 validation;
7. event-ID advisory lock;
8. update all locked active rows;
9. append one aggregate audit.

The stable set includes current. It excludes already revoked, idle-expired,
absolute-expired, and foreign sessions.

## 28. Revoke-all exact mutation and count

Every locked active row receives:

```text
revoked_at = observed_at
revocation_reason = user_revoked_all_sessions
```

The result returns the exact newly revoked count. One successful call writes one
aggregate `all_sessions_revoked` audit, not one `session_revoked` audit per row.
Repeating with the old current digest returns generic `unavailable`, changes
nothing, and increments no count. A later BFF treats HTTP delivery as idempotent
and clears the Cookie after commit; the database does not treat a revoked digest
as durable replay authority.

## 29. Reason vocabulary

The exact future reason mapping is:

```text
session_revoked:
  user_logout
  user_revoked_session

all_sessions_revoked:
  user_revoked_all_sessions
```

No caller supplies these values. The application-session lexical/state column
constraint remains unchanged; the hardened functions and audit constraints own
the closed new reason authority.

## 30. Audit rows and cardinality

Revoke-one writes:

```text
event_name = session_revoked
outcome = succeeded
reason_code = user_revoked_session
authorization_attempt_id = NULL
provider_alias = auth0
intent = NULL
subject_user_id = expected user
external_identity_id = NULL
application_session_id = target session
correlation_id = request correlation
occurred_at = revoked_at
```

Revoke-all writes:

```text
event_name = all_sessions_revoked
outcome = succeeded
reason_code = user_revoked_all_sessions
authorization_attempt_id = NULL
provider_alias = auth0
intent = NULL
subject_user_id = expected user
external_identity_id = NULL
application_session_id = NULL
correlation_id = request correlation
occurred_at = revoked_at
```

Cardinality is one `session_revoked` for first revoke-one success, zero for its
unavailable/repeat paths, one `all_sessions_revoked` for first revoke-all
success, and zero for its unavailable/repeat paths. Aggregate audit stores no
count or session UUID list.

Audit contains no token, digest, key ID, Cookie, CSRF value, email, issuer,
provider subject, metadata, IP address, user-agent, session list, free text, SQL,
database URL, or credential.

## 31. Provider-alias preservation

`provider_alias` remains `TEXT NOT NULL` with exact value `auth0` for both new
mutation audit shapes. The value is compatibility metadata for the selected
identity-provider family; it does not imply a network call or provider-authored
event. `ck_security_audit_events_provider` remains unchanged.

## 32. Security-audit constraints

Future `g16v0011` rebuilds only these five constraints in canonical order:

```text
ck_security_audit_events_name
ck_security_audit_events_reason
ck_security_audit_events_intent
ck_security_audit_events_attempt
ck_security_audit_events_subject_links
```

It does not rebuild the provider constraint. `session_revoked` requires subject
user and application session, with null external identity.
`all_sessions_revoked` requires subject user, null external identity, and null
application session. No audit column, index, JSON payload, relationship, logout
event, or per-session bulk audit is added.

## 33. Concurrency matrix

- Same-target revoke-one calls serialize; one commit wins, the waiter re-reads
  terminal state and returns unavailable, with one mutation and one audit.
- Revoke-one and revoke-all serialize on the shared set lock. Revoke-one first
  reduces the later revoke-all count; revoke-all first makes revoke-one
  unavailable. No row is revoked twice.
- Two revoke-all calls serialize; one revokes 1 through 10 rows and writes one
  aggregate audit, while the waiter returns unavailable.
- Revoke-one targeting another session and current touch serialize without
  mutating current or regressing timestamps.
- Rotation of a target from its browser and revoke-one from another browser
  serialize. Rotation first can be followed by UUID-targeted revocation;
  revocation first makes rotation unavailable.
- Revoke-all and touch/rotation use commit-order semantics. Revoke-all first
  terminalizes the set; touch/rotation first can commit before the later set
  revocation.
- Mutation, sign-in, and G16Q eviction share the set lock. Active count stays at
  or below 10, stable eviction selects no second victim, and no unrelated user
  changes.
- List uses MVCC and no row locks. It returns one committed snapshot before or
  after a concurrent mutation, never a partial revoke-all state. No strong
  linearizable-list claim is made.
- Event-ID collision raises SQLSTATE `23505` and rolls back mutation and audit.
- Cross-user target handling locks and changes no foreign row, reveals no
  lifecycle detail, and creates no cross-user deadlock.

Correctness does not depend on retry, skip, timeout, or weakened assertion.

## 34. RLS preservation

Policy delta is zero. All 25 current policies, ENABLE/FORCE-RLS state, commands,
roles, and predicates remain exact. Mutation functions reuse current auth-
function-owner policy paths. The safe list uses authenticated owner context,
explicit owner predicates, and RLS as independent controls.

## 35. ACL and EXECUTE delta

The existing auth-function-owner grants already supply users SELECT,
application-sessions SELECT, column UPDATE on `revoked_at` and
`revocation_reason`, and security-audit SELECT/INSERT. No new logical ACL group
is required; the target count remains 27.

`gmi_auth_runtime` gains EXECUTE on exactly the two new function signatures, for
a target total of 11. It gains no direct table privilege, schema CREATE,
owner-role SET path, BYPASSRLS, table ownership, or grant option. Function owner
is exactly `gmi_auth_function_owner`; runtime caller is exactly
`gmi_auth_runtime`; PUBLIC EXECUTE remains absent.

Authenticated-runtime safe SELECT narrowing and auth-runtime function EXECUTEs
belong to different roles and are recorded separately.

## 36. SECURITY DEFINER hardening

Both functions are created under the exact owner role after locked data guards.
Their fixed search path begins with `pg_catalog`, includes `gmi`, and places
`pg_temp` last. Fully qualified persistent objects, static SQL, immediate PUBLIC
EXECUTE revocation, exact runtime EXECUTE, no dynamic SQL, no overload, and no
unexpected dependency are mandatory. Search-path and temporary-object poisoning
must not change behavior.

## 37. Upgrade preconditions and order

Before DDL or grant change, future upgrade proves `g16t0010`; exact
10/6/69/31/25/11 catalog; exact 27/9 ACL/EXECUTE counts; exact 8/5/3/5/4 role,
login, membership, and Engine counts; 16 failure categories; 14 audit names;
owners; FORCE RLS; policy definitions; current function signatures, flags,
configuration, and ACL; provider column and constraint; current authenticated
session grants; absence of the two new functions, new event, new reasons, and
overloads; migration-login role transitions; version-table authority; external-
dependency absence; and immutable predecessor hashes including the exact
`g16t0010` SHA-256.

ACCESS EXCLUSIVE locks are taken on `gmi.application_sessions`,
`gmi.security_audit_events`, then `gmi.users` in that lexical order. Upgrade then:

1. validates graph, hashes, roles, grants, and catalog as migration login;
2. sets local role `gmi_schema_owner`;
3. locks the three tables in exact order;
4. sets local role `gmi_auth_function_owner`;
5. runs FORCE-RLS-protected locked data guards;
6. returns to `gmi_schema_owner`;
7. drops the five audit constraints in canonical order;
8. adds the five target constraints in the same order;
9. leaves and revalidates the provider constraint;
10. revokes authenticated-runtime table-level session SELECT;
11. revokes its exact current session UPDATE columns;
12. grants its exact safe-summary SELECT columns;
13. sets local role `gmi_auth_function_owner`;
14. creates revoke-one;
15. immediately revokes PUBLIC EXECUTE on revoke-one;
16. creates revoke-all;
17. immediately revokes PUBLIC EXECUTE on revoke-all;
18. grants exact two auth-runtime EXECUTEs;
19. returns to `gmi_schema_owner`;
20. validates target catalog, grants, owners, flags, RLS, constraints, and counts;
21. resets to migration session role;
22. leaves the version-row update solely to Alembic.

`CREATE OR REPLACE FUNCTION`, `IF EXISTS`, `IF NOT EXISTS`, `CASCADE`, dynamic
SQL, data cleanup, normalization, silent rewrite, trigger, index, policy, broad
runtime privilege, and historical migration modification are prohibited.
Failure rolls back the complete migration transaction.

## 38. Downgrade and data preservation

Downgrade target is `g16t0010`. Before destructive statements or grant
restoration, downgrade fails closed on any `all_sessions_revoked` audit; any
`session_revoked` audit with `user_revoked_session`; any session reason
`user_revoked_session` or `user_revoked_all_sessions`; dependency, overload,
owner, ACL, configuration, runtime EXECUTE, authenticated-runtime grant, catalog,
policy, RLS, audit-constraint, or provider-constraint drift.

Successful AuthDB-3C mutation history blocks downgrade. No audit or session is
deleted; no session is un-revoked; no reason, timestamp, token, metadata, or
counter is rewritten; no silent archive or fabricated predecessor state is
permitted. Audit purge is outside G16V.

When all guards pass, downgrade revokes the two EXECUTEs; switches to function
owner; drops the two functions with `RESTRICT`; returns to schema owner; revokes
safe-summary SELECT columns; restores G16U table-level session SELECT and exact
authenticated UPDATE columns; restores G16U five audit constraints; revalidates
the provider constraint; validates exact 10/6/69/31/25/11 and 27/9 inventories;
resets role; and leaves the version-row update solely to Alembic. Summary reads
create no durable downgrade marker. Exact re-upgrade is mandatory acceptance.

## 39. Historical migration immutability

All ten current migration files remain byte-identical in G16V. The future
revision validates predecessor hashes but never edits a predecessor. The exact
current `g16t0010` SHA-256 frozen in section 5 is the immediate predecessor
authority.

## 40. Future unit/static acceptance

Future unit/static coverage must prove exact safe-summary fields, aliases,
frozen/slots/private representation, UTC and metadata validation, dedicated
ordered query, owner predicate, RLS context, active filtering, limit-11 probe,
0-through-10 results, greater-than-10 failure, foreign-owner empty result, no
full-record delegation, and absence of authenticated mutation methods.

It must also prove exact mutation record fields and validation, defensive digest
copy, signed-bigint and bool handling, result completeness, fixed reasons,
1-through-10 count, private representation, exact gateway SQL/bind/result order,
one-row rule, malformed projection rejection, safe error translation, active
guard, no direct DML or sensitive logging, unchanged authenticated transaction
semantics apart from session-repository construction, byte-identical auth UoW,
exact migration identity/signatures/hardening/locks/audits/grants/downgrade
guards, and no data rewrite.

## 41. Future real PostgreSQL acceptance

The repository-owned PostgreSQL 18.6 verifier must run with zero mandatory skips
and prove exact 11/6/69/31/25/13, 27/11, 8/5/3/5/4, and 16/15 inventories;
function owners, flags, search paths, ACLs, absence of overload and PUBLIC
EXECUTE; authenticated safe SELECT; denial of authenticated mutation and
sensitive-column SELECT; provider constraint; mapping parity; and predecessor
hashes.

Behavior coverage includes ordinary and operator-admin summary reads; zero, one,
and ten active sessions; stable ties; revoked/expired/equality exclusions;
invalid time/metadata and greater-than-ten failures; cross-user emptiness;
current-marker compatibility; revoke-one success and every unavailable actor or
target state; no foreign lock or unrelated mutation; revoke-all current-only,
multiple, ten, count, stable locking, exclusions, aggregate audit, repeat, and
rollback; the complete concurrency matrix; privilege boundaries; poisoning and
dependency rejection; safe errors; and secret-safe output.

Lifecycle coverage is `empty → g16t0010 → g16v0011`, guarded downgrade to
`g16t0010`, re-upgrade, `g16v0011 → base`, and `base → g16v0011`, including
historical invitation, activation, sign-in, eviction/replay, touch/current
revoke, rotation, AuthDB-3C operations, downgrade rejection with new history,
drift rejection, row preservation, and provider continuity. Cleanup closes all
Sessions and workers, disposes Engines, removes synthetic state and task-owned
database infrastructure, returns migrations as required, and treats cleanup
failure as hard failure.

These are future runtime gates. G16V runs none of them.

## 42. Application 30/30 preservation

The current shipped product remains the local Python modular monolith, local
FastAPI, local React, optional loopback unpacked Chrome/Edge WebExtension,
filesystem-backed Automatic Report History and Project Records, one browser-
local Manual Intake draft, seven selected-game report families, exactly 30
FastAPI method/path operations, and exactly 30 health capabilities.

FastAPI constructs no PostgreSQL Engine, auth Session family, authenticated
Session family, or auth UoW; opens no database connection at startup; runs no
migration; creates no user; issues no browser session; and implements no
authentication Cookie, CSRF, or Auth0 application. G16V changes no runtime path.

## 43. AuthDB-4 exclusions

AuthDB-4 remains future and owns provider-event receipts and reactions, password-
reset/session-revocation reactions, account disable/restore, account deletion
requests and tombstones, deletion finalization, operator controls, registration
pause/resume, and audit retention/minimization. AuthDB-3C user functions are not
substitutes for provider, operator, or deletion atomic lifecycle functions.

## 44. Provider-neutral/Auth0/BFF sequencing

Raw session-token CSPRNG, `s1` codec, session HMAC keyring, constant-time digest
comparison, current-session proof orchestration, CSRF codec/bootstrap, and BFF
Cookie handling remain future provider-neutral services. Auth0 adapter, FastAPI
BFF, and React account/session UX remain future. G16V creates no provider tenant,
application, connection, callback, route, Cookie behavior, or network request.

## 45. Source-method parallelism

Independent planning for OpenCritic, IsThereAnyDeal, and Gamalytic can continue
on its own source-method track. G16V changes no source provider, acquisition,
retention, evidence, report, or live-provider authority.

## 46. Privacy and safe output

The safe summary minimizes owner-visible device information and omits secrets,
identity details, revocation internals, and raw metadata. Mutation results expose
only bounded outcome fields. Audit remains count-free for revoke-all and contains
no session list or secret material. Database functions accept derived digest,
UUID, timestamp, event, and lock inputs only; raw tokens and HTTP security state
never cross the persistence boundary.

G16V reads no `.env`, database URL, credential, Cookie, token, private key,
provider dashboard, secret manager, or repository-external private evidence. It
creates no external artifact and records no machine-specific path or endpoint.

## 47. Docs-only verification

G16V verification is limited to native/direct/GitHub authority; fixed-v0.9;
worktree, branch, and Automatic Setup proof; G16U/G16U.1 closure inspection;
exact changed-path allowlists; complete and staged diff review;
`git diff --check`; UTF-8 without BOM; LF and final LF; no trailing whitespace; heading,
fence, Markdown-table, Mermaid, and relative-link topology; exact title/path,
candidate/outcome, revision, inventory, record, query, method, function, reason,
audit, lock, RLS, ACL, EXECUTE, upgrade, and downgrade strings; `g16t0010`
SHA-256 recomputation; no runtime/migration/test/verifier/configuration change;
privacy and current-runtime claim review; Gate-1 and fixed-v0.9 preservation;
staged tree/blob equality; and no binary, rename, delete, or mode change.

Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, CLI, frontend,
WebExtension, browser/real Chrome, native download, Auth0/OIDC/OAuth/email, live
providers, hosted deployment, backup/restore/PITR, and Gate 2 are
**OMITTED — NOT PASSED**.

## 48. Delivery contract

G16V uses direct fast-forward documentation delivery:

```text
existing Codex task worktree
→ local-only branch codex/phase-6g-g16v-own-session-management-freeze
→ material commit "docs: freeze own-session management slice"
→ fresh moved-main guard
→ clean primary main fast-forward
→ first main-only push and native/direct/GitHub read-back
→ exact PROJECT_HANDOFF.md and docs/history/milestone_history.md correction
→ status commit "docs: record Phase 6G-G16V push status"
→ second main-only push and final reconciliation
```

There is no remote feature branch, pull request, merge commit, rebase, force
push, tag, Release, asset, repository-metadata mutation, runtime implementation,
future runtime prompt, AuthDB-4 start, or final runtime phase number.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 49. Later G16W implementation relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
implements this exact AuthDB-3C contract at linear head `g16v0011`. The owner-
safe active-session summary, authenticated protocol and direct-privilege
narrowing, two function-only mutations, exact audit evolution, lock/concurrency
semantics, guarded downgrade, PostgreSQL 18.6 verifier, and zero-skip cleanup are
now implemented and uncomposed. G16V remains Closed planning. The current-marker
service, provider-neutral token service, Auth0/BFF/Cookie/CSRF/React account UX,
FastAPI PostgreSQL composition, and AuthDB-4 remain future; the current product
stays filesystem-backed 30/30.

## Later G17I relationship

G17I separately composes G16V/G16W's already implemented revoke-one-other and
revoke-all persistence contracts behind the G17H application-service boundary.
Target-current rejection occurs only after valid authorization and before lock,
UUID, or UoW work; all database target failures remain indistinguishable. Revoke-
all validates an internal count of one through ten while exposing no count.
G16V remains Closed planning; no catalog, migration, verifier, or 30/30 product
surface changes.
