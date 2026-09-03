# Phase 6G-G16T — Application-Session Rotation Critical-Path Decomposition and Exact Migration Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16T is an explicitly approved docs-only, planning-only
authentication/database architecture and security slice. It closes the exact
AuthDB-3B planning contract for application-session rotation. It creates no
Alembic revision, SQL function, Python record, gateway method, test, verifier
runtime, provider-neutral token service, FastAPI BFF behavior, Cookie mutation,
React account experience, tag, or Release.

The exact starting pushed `main` is
`ad074bcae195e8488c8caf320d38dd6e13952966`, title
`docs: record Phase 6G-G16S push status`, tree
`e4bae18b8ed09ec5141745fbe371a623edee305c`, with sole parent
`26833adfa1e56f255870e7d2dbbad8f3678f4fde`. That parent is the G16S
material commit, title `feat: add current-session lifecycle mutations`, tree
`7ba1d60a30e6c538194e215949a3014c3d5604a8`, with sole parent
`673de94ba7788114e8a0c33cbb16752d06169c49`.

Native fetch, `FETCH_HEAD`, local `main`, `origin/main`, direct remote, and the
GitHub connector agreed on the starting authority before editing. Local main
was zero ahead and zero behind. All registered worktrees were clean, the G16T
branch name was free locally and remotely, and moved-main did not trigger.

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release
`370723421`, title `v0.9 — Provider-Neutral Game Research`, remains published,
non-draft, non-prerelease, latest, and has zero custom assets. G16T changes none
of this fixed historical checkpoint.

The terminal result is **Outcome A — Freeze one in-place same-row
application-session rotation contract as AuthDB-3B, without requiring
provider-neutral service implementation first.** G16T is Closed when this
planning artifact is delivered. AuthDB-3B runtime becomes separately eligible
but remains unapproved, unimplemented, and not started.

## 2. Existing Codex task-worktree and Environment boundary

G16T uses the existing Codex-provided task worktree. No second or nested
worktree is created. The local-only branch is created directly from the exact
starting authority and is never pushed.

Before repository work, the exact current worktree contained
`backend/.venv`, its schema-2 completion marker, `frontend/node_modules`, and
`webextension/node_modules`. The marker's normalized-root hash and all six
manifest/lockfile hashes matched the current worktree; its single editable
`direct_url.json` resolved to this worktree's `backend` root. No Python or Node
command is required or run for this docs-only slice. No environment repair,
installation, configuration change, or dependency mutation belongs to G16T.

## 3. G16S closure review

The bounded G16S closure verdict is **Pass**.

Independently inspected current pushed source and commits prove:

- G16S material commit has the exact 29-path, 4,268-addition,
  240-deletion scope; its status commit changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md` with 174 additions and zero deletions;
- ancestry is linear and fixed v0.9 is unchanged;
- `g16r0009` is the sole child of `g16p0008`, with no branch or merge head;
- current inventory is exact 9/6/69/31/25/10, 26/8, 8/5/3/5/4, and 16/13;
- four provider-neutral touch/revocation records and two exact function-only
  gateway methods exist, while the auth unit of work is byte-identical to its
  predecessor;
- touch uses five-minute coalescing and a 12-hour idle refresh capped by
  absolute expiry;
- current revocation updates only `revoked_at` and
  `revocation_reason = 'user_logout'`;
- both functions use user row, shared session-set advisory lock, then session
  row, and append at most one operation-specific audit;
- both audit branches preserve non-null `provider_alias = 'auth0'`;
- policy delta is zero, touch adds one logical ACL group, and the two functions
  add two exact runtime EXECUTEs; and
- FastAPI, filesystem stores, frontend, WebExtension, and the 30/30 application
  surface remain unchanged and PostgreSQL-uncomposed.

Repository authority records that G16S ran Python 3.13.11 environment checks,
Ruff, strict mypy, focused and two full 2,658-test pytest runs, offline CLI,
Alembic SQL, PostgreSQL 18.6 with zero mandatory skips, and cleanup. G16T does
not rerun those historical gates and does not present them as new execution
evidence. External PostgreSQL state and prior cleanup are not independently
verifiable through the GitHub connector; only the pushed records and source are
available for those facts.

## 4. Relationship to G15, G16A, G16H, G16J, G16Q, G16R, and G16S

G15 remains the overall Bounded Hosted Research Workspace v1.0 and Model H
authority. G16A remains the PostgreSQL persistence, canonical-artifact,
filesystem-migration, recovery, and cutover authority. G16H remains the Auth0,
opaque-session, Cookie, CSRF, BFF, account-lifecycle, and React account-
experience authority. G16J remains the authentication-database decomposition
authority.

G16Q remains Closed and owns stable count-ten eviction plus the shared per-user
session-set lock domain. G16R remains Closed planning and owns the AuthDB-3A/3B/
3C split. G16S remains Closed runtime and owns the implemented, uncomposed
AuthDB-3A touch/revoke foundation at `g16r0009`.

G16T is subordinate to all of those authorities. It exacts only G16R's broad
AuthDB-3B direction. It does not supersede provider, hosted-product, report/
project persistence, filesystem migration, source portfolio, BFF, or runtime
decisions.

## 5. Current graph and inventory

The current immutable linear graph is:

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
```

Current exact inventory is:

| Inventory | Count |
| --- | ---: |
| revisions | 9 |
| business tables | 6 |
| columns | 69 |
| physical indexes | 31 |
| RLS policies | 25 |
| production functions | 10 |
| auth-function-owner ACL groups | 26 |
| auth-runtime EXECUTE signatures | 8 |
| capability roles | 8 |
| environment login classes | 5 |
| capability-role memberships | 3 |
| environment-login memberships | 5 |
| Engine/Session families | 4 |
| authorization failure categories | 16 |
| security-audit event names | 13 |

The six tables remain `gmi.users`, `gmi.external_identities`,
`gmi.application_sessions`, `gmi.oidc_authorization_attempts`,
`gmi.security_audit_events`, and `gmi.authentication_control_state`.

## 6. Why direct runtime implementation is rejected

The current repository has no exact AuthDB-3B migration, hardened function,
provider-neutral request/result surface, collision-lock ownership, audit branch,
downgrade guard, or real-PostgreSQL acceptance contract. Implementing first
would make security-sensitive choices inside code review, couple the database
to unfinished raw-token/Cookie services, and blur the function-only mutation
boundary with the pre-existing generic repository `rotate` method.

G16T therefore freezes all transaction, lock, audit, ACL, downgrade, privacy,
and acceptance decisions before any runtime is separately approved.

## 7. Candidate A/B/C/D comparison

| Candidate | Exact shape | Decision |
| --- | --- | --- |
| A — In-place same-row rotation | Keep one application-session UUID, replace only the digest and bounded rotation state, increment the counter, refresh last-seen/idle expiry, preserve absolute expiry and active identity, append one `session_rotated`, provide no grace, and let the first lawful commit win | Selected: smallest coherent AuthDB-3B transaction and compatible with G16Q/G16S identity and capacity semantics |
| B — Replacement-row rotation | Create a new session row, revoke the old row, allocate a new session UUID, establish replacement lineage, and atomically coordinate two rows plus capacity | Rejected: adds terminalization, capacity/eviction, session-list identity, lineage, and Cookie-replacement coupling |
| C — Provider-neutral service first | Implement raw-token generation, `s1` codec, HMAC keyring, and Cookie replacement before freezing database rotation | Rejected as ordering: the database contract needs validated old/new 32-byte digests, UUIDs, timestamps, safe metadata, and lock keys; service runtime remains a later composition prerequisite |
| D — Generic repository rotation authority | Invoke broad `ApplicationSessionRepository.rotate` through an authenticated repository/UoW | Rejected: it has caller-supplied counter/replay semantics and does not satisfy the purpose-specific hardened function-only auth mutation boundary |

## 8. Terminal Outcome A

The terminal decision is exactly:

**Outcome A — Freeze one in-place same-row application-session rotation
contract as AuthDB-3B, without requiring provider-neutral service
implementation first.**

Candidate A preserves same-session identity, current-session distinction,
active count, and G16Q capacity behavior. Candidate B expands the transaction
and identity model. Candidate C confuses database-planning inputs with future
service composition. Candidate D grants the generic repository authority that
the function-only authentication boundary deliberately withholds.

## 9. Selected AuthDB-3B scope

The selected future runtime candidate adds exactly:

- one linear revision `g16t0010` over `g16r0009`;
- one hardened function `gmi.rotate_application_session`;
- one request record, one result record, and one outcome alias;
- one exact `AuthPersistenceGateway.rotate_application_session` method;
- one `session_rotated` audit event name;
- one logical auth-function-owner rotation UPDATE grant group; and
- one auth-runtime EXECUTE signature.

It adds zero tables, columns, indexes, foreign keys, policies, roles, logins,
memberships, Engine/Session families, replacement sessions, grace states,
provider calls, BFF routes, or application composition.

## 10. Future `g16t0010` identity

The future revision identity is frozen exactly:

| Alembic field | Value |
| --- | --- |
| revision | `g16t0010` |
| down_revision | `g16r0009` |
| branch_labels | `None` |
| depends_on | `None` |

The future path is
`backend/alembic/versions/g16t0010_add_application_session_rotation.py`.
G16T does not create that file.

## 11. Future graph and exact inventory

The future target graph is:

```text
g16b0001 → g16c0002 → g16g0003 → g16i0004 → g16j0005
→ g16l0006 → g16n0007 → g16p0008 → g16r0009 → g16t0010
```

Future exact target inventory is:

| Inventory | Count |
| --- | ---: |
| revisions | 10 |
| business tables | 6 |
| columns | 69 |
| physical indexes | 31 |
| RLS policies | 25 |
| production functions | 11 |
| auth-function-owner ACL groups | 27 |
| auth-runtime EXECUTE signatures | 9 |
| capability roles | 8 |
| environment login classes | 5 |
| capability-role memberships | 3 |
| environment-login memberships | 5 |
| Engine/Session families | 4 |
| authorization failure categories | 16 |
| security-audit event names | 14 |

The structural delta is zero tables, columns, indexes, foreign keys, policies,
roles, logins, memberships, and Engine/Session families; plus one production
function, one audit event name, one logical ACL group, and one runtime EXECUTE.

## 12. In-place same-row model

Successful rotation mutates the existing row. It inserts no replacement row,
deletes no row, and revokes no row. The same row remains the single active
session before and after commit.

The future function receives two already-derived opaque digest values. It
compares the stored digest with the supplied old digest under the row lock and,
after all guards and collision checks pass, stores only the supplied new digest.
PostgreSQL derives no raw token, digest, key ID, or Cookie value.

## 13. Same-session identity and active-count preservation

Successful rotation preserves exactly:

```text
same session_id
same user_id
same created_at
same absolute_expires_at
same revoked_at = NULL
same revocation_reason = NULL
same active-session count
same row identity
```

The operation never invokes G16Q eviction, never creates an eleventh active
session, and never changes another session. Capacity remains the responsibility
of sign-in issuance, not rotation.

## 14. Provider-neutral Python request/result contract

The future exact alias is:

```python
type ApplicationSessionRotationOutcome = Literal[
    "rotated",
    "unavailable",
]
```

The future exact request is:

```python
@dataclass(frozen=True, slots=True)
class ApplicationSessionRotationRequest:
    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    new_session_token_hash: bytes = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    new_session_digest_lock_key: int = field(repr=False)
    safe_client_metadata: Mapping[str, _JsonSafeScalar] = field(repr=False)
    observed_at: datetime = field(repr=False)
    session_rotated_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)
```

The future exact result is:

```python
@dataclass(frozen=True, slots=True)
class ApplicationSessionRotationResult:
    outcome: ApplicationSessionRotationOutcome
    user_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    last_seen_at: datetime | None
    idle_expires_at: datetime | None
    absolute_expires_at: datetime | None
    rotation_counter: int | None
```

Request identifiers must be UUID instances. Both digest inputs must have exact
built-in `bytes` type, be exactly 32 bytes, be defensively copied, and differ.
Both lock keys must have exact `int` type, excluding `bool`, and fit signed
PostgreSQL bigint. `observed_at` must be timezone-aware and is normalized to
UTC. Safe client metadata reuses the current exact validator: the key allowlist
is `client_kind`, `browser_family`, and `operating_system_family`; nested
values, non-finite floats, unsupported families, non-browser client kind, and
UTF-8 JSON over 512 bytes are rejected. Every request field stays out of repr.
Result identifiers stay out of repr.

`rotated` requires non-null user/session/timestamps and a rotation counter in
`1..2147483647`. `unavailable` requires every nullable result field to be null.
The records contain no raw token, previous digest, new digest projection, key
ID, provider field, Cookie, CSRF value, SDK object, Session, or ORM row.

The future gateway adds exactly:

```python
def rotate_application_session(
    self,
    request: ApplicationSessionRotationRequest,
) -> ApplicationSessionRotationResult: ...
```

The generic `ApplicationSessionRepository.rotate` remains outside
authentication runtime authority. Current pre-auth resolver, authenticated
repositories, and auth unit of work remain byte-identical.

## 15. No expected-counter input decision

The future request and SQL signature have no caller-supplied
`expected_rotation_counter`. Current pre-auth projection does not expose the
counter. Old-digest proof plus the locked current row supplies exact
first-commit-wins compare-and-set authority. The counter remains server-owned
monotonic state and is returned only after successful rotation.

Removing expected-counter input avoids expansion of the pre-auth resolver,
projection, function signature, and public failure surface. The existing
generic repository counter contract is not reused.

## 16. Exact function signature/result

The future exact function is:

```sql
gmi.rotate_application_session(
    p_expected_user_id uuid,
    p_current_session_id uuid,
    p_current_session_token_hash bytea,
    p_new_session_token_hash bytea,
    p_user_session_set_lock_key bigint,
    p_new_session_digest_lock_key bigint,
    p_safe_client_metadata jsonb,
    p_observed_at timestamptz,
    p_session_rotated_event_id uuid,
    p_correlation_id uuid
)
RETURNS TABLE (
    outcome text,
    user_id uuid,
    session_id uuid,
    last_seen_at timestamptz,
    idle_expires_at timestamptz,
    absolute_expires_at timestamptz,
    rotation_counter integer
)
```

For every valid non-null invocation it returns exactly one row unless a frozen
SQLSTATE exception rolls back the transaction. The only result outcomes are
`rotated` and `unavailable`. No overload, alias, parallel rotation function, or
partial projection exists.

## 17. Input and metadata validation

Input-only SQL validation requires:

```text
old digest octet length = 32
new digest octet length = 32
old digest <> new digest
safe_client_metadata satisfies the exact bounded browser-metadata object
observed_at is finite
observed_at <= transaction_timestamp() + 5 minutes
```

Input-only rejection uses SQLSTATE `23514`, rolls back the complete
transaction, changes no digest or counter, and appends no audit. Metadata is
stored only from the already validated JSON object and is not echoed in public
errors or audit.

## 18. Current-session proof

After the user, session-set, and session locks, the function re-proves:

```text
expected user exists
user status = active
session exists
session.user_id = expected user
stored session_token_hash = supplied old digest
revoked_at IS NULL
idle_expires_at > observed_at
absolute_expires_at > observed_at
observed_at >= last_seen_at
rotation_counter >= 0
rotation_counter < 2147483647
```

Missing user, inactive user, missing or foreign session, wrong owner, wrong old
digest, revoked session, expired idle/absolute window, and backward time all
return the same generic unavailable row. Equality at idle or absolute expiry is
expired. Unavailable consumes no event ID or new digest and performs zero
mutation and zero audit.

## 19. Temporal and integer-limit rules

Successful rotation sets `last_seen_at = observed_at` and refreshes idle expiry
to the smaller of twelve hours from observation and the unchanged absolute
expiry. It never moves persisted time backward and never extends absolute
lifetime.

An observation over five minutes beyond transaction time is an input violation
with SQLSTATE `23514`. A current row at PostgreSQL integer maximum
`2147483647` fails closed with SQLSTATE `23514` and full rollback. The counter
never overflows, wraps, resets, or decrements.

## 20. Exact lock order

The future function reuses the exact G16Q/G16S per-user session-set lock domain.
PostgreSQL derives no lock key from a UUID or digest. The exact order is:

1. expected user row `SELECT ... FOR UPDATE`;
2. `pg_catalog.pg_advisory_xact_lock(p_user_session_set_lock_key)`;
3. exact current session row `SELECT ... FOR UPDATE`;
4. re-read lifecycle, ownership, old digest, time, and counter;
5. `pg_catalog.pg_advisory_xact_lock(p_new_session_digest_lock_key)`;
6. exact new-digest collision existence read;
7. event-ID advisory lock;
8. exact one-row update; and
9. exact one-row audit append.

The event lock key is the existing signed-bigint derivation from the first
64 UUID bits. A collision is checked before mutation.

## 21. New-digest collision ownership

The new-digest collision read does not lock a foreign collision row. The
provider-neutral service supplies the signed digest-domain lock key. That
advisory lock serializes compliant auth writers; the unique
session-token-hash constraint remains final integrity authority.

If any session already uses the proposed new digest, the function raises the
safe auth persistence conflict with SQLSTATE `23505`. The entire transaction
rolls back with zero mutation and zero audit. No result or error exposes the
collision owner, user, session, or digest.

Digest-lock-key global uniqueness is not authorization authority. A deliberate
lock-key collision permits only additional serialization and never cross-user
mutation.

## 22. Cross-user deadlock avoidance

The function never locks a foreign collision row after locking its own current
session. Such a lock would permit cross-user digest-swap cycles. Same-user
operations are already serialized by user row and session-set lock; cross-user
new-digest writers are serialized by the digest advisory domain and the unique
constraint.

This rule preserves no-foreign-mutation and no-oracle behavior. Cross-user
collision acceptance requires no deadlock and at most one lawful winner.

## 23. Exact mutation columns

Successful rotation updates exactly these five columns on the current row:

```text
session_token_hash = p_new_session_token_hash
last_seen_at = p_observed_at
idle_expires_at =
    least(p_observed_at + interval '12 hours', absolute_expires_at)
rotation_counter = rotation_counter + 1
safe_client_metadata = p_safe_client_metadata
```

It does not update `session_id`, `user_id`, `created_at`,
`absolute_expires_at`, `revoked_at`, or `revocation_reason`. It does not mutate
another session, user, external identity, authorization attempt, or
authentication-control row.

## 24. Idle refresh and absolute ceiling

Rotation always persists an activity timestamp because a successful digest
replacement is a write. There is no five-minute coalescing branch for rotation.
The exact idle value is:

```text
least(observed_at + 12 hours, absolute_expires_at)
```

Absolute expiry stays byte-for-byte and value-for-value unchanged. The result
returns the stored refreshed idle time and the unchanged absolute time.

## 25. Rotation-counter semantics

The stored counter is server-owned. A lawful success adds exactly one. A
generic unavailable call, input rejection, digest collision, event-ID
collision, or transaction failure adds zero. Concurrent callers with the same
old digest produce at most one increment. Repeating the committed old-digest
request produces no second increment.

## 26. Exact audit row and cardinality

Every successful rotation writes exactly one row:

```text
security_audit_event_id = p_session_rotated_event_id
occurred_at = p_observed_at
event_name = session_rotated
outcome = succeeded
reason_code = NULL
authorization_attempt_id = NULL
provider_alias = auth0
intent = NULL
correlation_id = p_correlation_id
subject_user_id = p_expected_user_id
external_identity_id = NULL
application_session_id = p_current_session_id
```

Unavailable and rejected calls write zero rows. Event-ID collision raises
SQLSTATE `23505` before mutation and rolls back the complete transaction. The
event contains no digest, raw token, key ID, Cookie, CSRF value, issuer,
provider subject, normalized email, safe metadata, IP, provider payload, free
text, SQL, connection data, or credential.

Current audit vocabulary has 13 names. The future vocabulary has 14 and adds
only `session_rotated`. It adds no reason code and no durable `logout` event.

## 27. Exact provider-alias preservation

`provider_alias` remains `TEXT NOT NULL`, SQLAlchemy remains non-null, and
`ck_security_audit_events_provider` remains exactly
`provider_alias = 'auth0'`. The future rotation INSERT supplies exact
`provider_alias = 'auth0'`.

The migration rebuilds only these five constraints:

1. `ck_security_audit_events_name`;
2. `ck_security_audit_events_reason`;
3. `ck_security_audit_events_intent`;
4. `ck_security_audit_events_attempt`; and
5. `ck_security_audit_events_subject_links`.

It does not drop, rebuild, rename, or weaken
`ck_security_audit_events_provider`. The `session_rotated` branch requires
`succeeded`, null reason/attempt/intent/external identity, non-null subject user
and application session, and exact `auth0`.

## 28. No-grace and replay semantics

There is no previous-token column, previous digest, grace interval, dual-token
acceptance, replacement row, rotation replay digest, authorization-attempt
linkage, durable replay reconstruction, or automatic repair.

The first lawful commit wins. The old digest becomes invalid immediately after
commit. A concurrent waiter or repeated request using that old digest returns
generic unavailable, returns no prior success, appends no second audit, and
does not increment again. A holder of the new raw token can later initiate a
new independently authorized rotation with the new digest; that transaction is
a new operation.

## 29. Lost-response behavior

The exact lost-response contract is:

```text
database commit succeeds
→ old Cookie/token is no longer valid
→ replacement Set-Cookie response is lost or cannot be applied
→ no grace and no database recovery replay
→ future BFF clears local state and requires fresh authentication
```

The database never stores the raw new token to repair delivery. Lost-response
recovery does not restore the old digest and does not create a second session.

## 30. Auth0/Cookie separation

The provider-neutral service will generate the raw token and derive the new
domain-separated HMAC digest. The FastAPI BFF will set the replacement Cookie
only after database commit. Raw-token generation, `s1` encoding, HMAC keyring,
key rotation, constant-time comparison, digest lock-key derivation, Cookie
construction, CSRF checks, and HTTP response behavior remain outside the future
database slice.

No Auth0/provider call occurs inside the rotation UoW. Rotation does not call,
notify, confirm with, or terminate a provider session.

## 31. Concurrency matrix

| Interaction | Exact terminal contract |
| --- | --- |
| rotation / rotation, same session and old digest | one commit wins; waiter sees changed digest and returns unavailable; one increment, one audit, no grace, no deadlock |
| rotation / touch | shared user/session-set serialization; touch-first rotation re-reads fresh lawful state; rotation-first touch with old digest is unavailable; no timestamp regression or duplicate audit |
| rotation / current revoke | rotation-first revoke with old digest is unavailable; revoke-first rotation sees terminal state and is unavailable; no contradictory combined mutation |
| rotation / sign-in issuance | shared session-set serialization; rotation changes no active count; sign-in retains G16Q maximum-ten and eviction behavior; no eleventh active session |
| rotation / count-ten eviction | commit order owns outcome; rotation can lawfully change last-seen ordering before victim selection; eviction-first can terminalize the target and make rotation unavailable; no second victim |
| rotation / rotation with same new digest | digest-domain lock and unique constraint permit at most one lawful winner; the other transaction rolls back generically |
| rotation / sign-in with same new digest | digest-domain lock and unique constraint permit at most one lawful writer; no foreign mutation or owner oracle |
| cross-user deliberate digest collision | no foreign-row lock, no cross-user mutation, no ownership disclosure, no deadlock |
| event-ID collision | SQLSTATE `23505`, full rollback, no digest/counter/metadata/time partial write, no audit |

Acceptance does not require a fixed winner when the contract guarantees only
serial commit-order outcomes. Retry, skip, timeout, and weakened assertions are
not correctness authority.

## 32. RLS preservation

Policy delta is exactly zero. All 25 policy names, commands, roles,
predicates, ENABLE RLS states, and FORCE RLS states remain exact. The new
function reuses existing auth-function-owner SELECT/UPDATE/INSERT policy paths
for users, application sessions, and security audits.

A required new policy is a scope-review failure. Auth runtime receives no direct
table access and no owner-context path.

## 33. ACL and EXECUTE delta

The future one logical ACL group is exactly:

```sql
GRANT UPDATE (
    session_token_hash,
    last_seen_at,
    idle_expires_at,
    rotation_counter,
    safe_client_metadata
)
ON TABLE gmi.application_sessions
TO gmi_auth_function_owner;
```

Earlier logical grants can already provide effective last-seen/idle privileges.
The future verifier must validate both the migration-authored 27-group manifest
and effective per-column privilege matrix, with no table-wide UPDATE, hidden
broad grant, grant option, or incompatible duplicate grant.

The function reuses these existing function-owner privileges and no broader
table authority:

```text
gmi.users SELECT
gmi.application_sessions SELECT
gmi.application_sessions UPDATE
gmi.security_audit_events SELECT
gmi.security_audit_events INSERT
```

Future ACL-group count is 27. Future auth-runtime EXECUTE count is 9.
`gmi_auth_runtime` gains only EXECUTE on the exact rotation signature. It gains
no direct SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER,
MAINTAIN, schema CREATE, owner-role SET path, BYPASSRLS, ownership, or grant
option.

## 34. SECURITY DEFINER hardening

The future function is exact `LANGUAGE plpgsql`, `VOLATILE`, `PARALLEL UNSAFE`,
`STRICT`, `SECURITY DEFINER`, and non-LEAKPROOF. Its owner is
`gmi_auth_function_owner`, sole runtime caller is `gmi_auth_runtime`, and fixed
search path is `pg_catalog, gmi, pg_temp`. PUBLIC EXECUTE is absent.

Every object reference is fully schema-qualified static SQL. There is no
dynamic SQL, overload, compatibility alias, `CREATE OR REPLACE FUNCTION`,
conditional DDL, provider SDK, raw-token logic, HMAC derivation, key-ID logic,
or Cookie behavior.

## 35. Upgrade preconditions/order

Before any DDL, future `g16t0010` proves exact version row `g16r0009`; catalog
9/6/69/31/25/10; ACL/EXECUTE 26/8; role/login/membership/Engine counts
8/5/3/5/4; 16 failure categories; 13 audit names; owners; ENABLE/FORCE RLS;
policy matrix; function signatures/flags/config/ACL; non-null exact provider
constraint; token-hash unique constraint; integer/nonnegative rotation-counter
constraint; new function/audit absence; no overload or unexpected grant; the
migration-login → schema-owner → auth-function-owner SET chain; version-table
authority; external dependency absence; and every immutable predecessor hash.

The exact ACCESS EXCLUSIVE table set and lexical order is:

```text
gmi.application_sessions
gmi.security_audit_events
gmi.users
```

The upgrade order is:

1. migration login validates graph, hashes, roles, and pre-lock catalog;
2. `SET LOCAL ROLE gmi_schema_owner`;
3. lock the three tables in the order above;
4. `SET LOCAL ROLE gmi_auth_function_owner`;
5. run FORCE-RLS-protected locked data guards;
6. return to `gmi_schema_owner`;
7. drop the exact five audit constraints in current canonical order;
8. add the target five constraints in the same order;
9. leave and revalidate the provider constraint;
10. issue the exact rotation column grant;
11. switch to `gmi_auth_function_owner`;
12. create the exact rotation function;
13. immediately revoke PUBLIC EXECUTE;
14. grant exact runtime EXECUTE;
15. return to `gmi_schema_owner`;
16. verify target catalog, owners, flags, RLS, ACL, EXECUTE, constraints, and counts;
17. reset to migration session role; and
18. let Alembic alone update the version row.

The migration uses no `IF EXISTS`, `IF NOT EXISTS`, `CASCADE`, dynamic SQL,
cleanup, normalization, trigger, table-wide UPDATE, default-privilege
broadening, or historical migration edit. Any failure rolls back the complete
migration transaction.

## 36. Downgrade and data preservation

The downgrade target is exact `g16r0009`. Before any destructive statement it
fails closed on any `session_rotated` audit row, unexpected function dependency,
overload, owner, ACL, config, runtime EXECUTE, column grant, catalog drift,
policy drift, RLS drift, constraint drift, or provider-constraint drift.

Changed digest, counter, timestamps, and safe metadata are representable by the
G16R schema and are preserved. Downgrade never deletes audit or session rows,
restores the old digest, retains a grace digest, decrements/resets the counter,
rewinds time, rewrites metadata, changes UUID, revokes a session, or clears/
creates a revocation reason. Lawful successful rotation always writes
`session_rotated`; ordinary successful history therefore blocks downgrade.
G16T approves no audit purge.

After all guards pass, downgrade:

1. revokes the exact runtime EXECUTE;
2. switches to function owner;
3. drops the exact function signature with `RESTRICT`;
4. returns to schema owner;
5. revokes the exact new rotation column grant;
6. restores the exact G16S effective column privilege matrix;
7. restores the exact G16S five audit constraints;
8. revalidates the unchanged provider constraint;
9. validates G16S 9/6/69/31/25/10;
10. validates G16S 26/8 ACL/EXECUTE;
11. resets to migration role; and
12. lets Alembic update the version row.

Exact re-upgrade is mandatory future acceptance.

## 37. Historical migration immutability

All nine current migration files remain immutable. The exact matrix is:

| Revision file | SHA-256 |
| --- | --- |
| `g16b0001_create_gmi_schema.py` | `980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a` |
| `g16c0002_create_account_identity_invitation_session_foundation.py` | `c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804` |
| `g16g0003_add_account_rls_and_preauth_resolvers.py` | `27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8` |
| `g16i0004_remove_dormant_invitation_surface.py` | `f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7` |
| `g16j0005_add_oidc_attempt_and_security_audit_foundation.py` | `f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f` |
| `g16l0006_add_verified_activation_and_first_session.py` | `d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564` |
| `g16n0007_add_existing_binding_sign_in_and_repeat_session.py` | `92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8` |
| `g16p0008_add_stable_session_eviction.py` | `b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c` |
| `g16r0009_add_current_session_touch_and_revocation.py` | `784694d9a59a721ea0d6d708b47d8ec2afc3942b39a17aa44a922dca73aa272d` |

The G16R hash was recomputed from the exact current pushed blob during G16T.
Future implementation adds one child and repairs no predecessor.

## 38. Future unit/static acceptance

Future runtime unit/static acceptance must prove exact revision fields, one
head, predecessor hashes, no structural/policy/role expansion, one function,
one event, exact alias/record/gateway field order, UUID/bytes/bigint/time/
metadata validation, private repr, exact typed SQL binds/results, no expected
counter, exact mutation allowlist, exact nine-step lock order, collision and
event rollback, audit shape, five-constraint rebuild, unchanged provider
constraint/mapping, 27/9 arithmetic, hardening, downgrade guards, no grace, and
safe error/output behavior.

The auth unit of work, pre-auth resolver, authenticated repositories, generic
repository, FastAPI app, frontend, WebExtension, dependencies, configuration,
and filesystem persistence must remain byte-identical unless a separately
approved runtime contract explicitly lists a bounded change.

## 39. Future real PostgreSQL acceptance

The future mandatory PostgreSQL matrix must cover:

- exact root/head/graph and 10/6/69/31/25/11, 27/9, 8/5/3/5/4, 16/14;
- exact function signature, result, owner, flags, search path, no overload,
  no PUBLIC EXECUTE, no direct runtime table access, and predecessor hashes;
- ordinary-user and operator-admin success with same UUID, exact new digest,
  old digest absent, counter +1 and monotonic repeat, exact last-seen, 12-hour
  idle ceiling, unchanged absolute expiry, exact metadata, one audit, exact
  `provider_alias = 'auth0'`, unchanged active count, and no other mutation;
- every generic unavailable lifecycle/owner/digest/time case plus malformed
  digest/metadata, digest equality, future-skew, and integer-ceiling rejection;
- existing/new/concurrent digest collision, rotation/sign-in collision,
  event-ID collision, full rollback, unique-constraint final authority, and no
  cross-user oracle;
- the complete concurrency matrix in section 31, waiter re-evaluation,
  deadlock absence, no retry requirement, no eleventh session, and no duplicate
  audit;
- immediate old-digest rejection, repeated-old unavailable, no replayed success,
  no second increment/audit, no previous digest, no replacement row, and lost-
  response reauthentication;
- FORCE RLS, exact policies/column grants, function-only runtime, no owner SET
  path/BYPASSRLS/table-wide update, search-path and temporary-object poisoning,
  dependency rejection, safe errors, and secret-safe output;
- empty → `g16r0009` → `g16t0010`, guarded downgrade, re-upgrade, head → base,
  base → head, historical invitation recreation/removal, G16M activation, G16O
  sign-in, G16Q eviction/replay, G16S touch/revoke, G16T rotation, downgrade
  rejection with rotation history, drift rejection, row preservation, and
  provider-constraint continuity; and
- exact application 30/30 no-connect preservation plus complete Session,
  worker, Engine, row, migration, role, database, container, volume, network,
  listener, image, and external task-root cleanup with mandatory skips zero.

These are future runtime requirements. G16T runs none of them.

## 40. Application 30/30 preservation

The current product remains the local Python modular monolith with local
FastAPI, React, optional loopback unpacked WebExtension, filesystem-backed
Automatic Report History and Project Records, browser-local Manual Intake,
seven selected-game report families, exactly 30 FastAPI method/path operations,
and exactly 30 health capabilities.

FastAPI constructs no PostgreSQL application Engine, auth Session family, or
auth UoW; opens no startup database connection; runs no migration; creates no
user; issues no browser session; sets no authentication Cookie; implements no
CSRF; and integrates no Auth0 application. G16T changes no runtime artifact.

## 41. AuthDB-3C and AuthDB-4 exclusions

AuthDB-3C remains future and owns owner-safe session summaries, current-session
marker, revoke-one-other, revoke-all including current, stable set locking,
newly-revoked count, `user_revoked_session`,
`user_revoked_all_sessions`, `all_sessions_revoked`, and Cookie clear.

AuthDB-4 remains future and owns provider lifecycle events, account disable/
restore, deletion requests, tombstones, deletion finalizer, operator controls,
registration pause/resume, audit retention/minimization, and password-reset
reaction. G16T approves none of these surfaces.

## 42. Provider-neutral/Auth0/BFF sequencing

Provider-neutral service work remains future: CSPRNG raw session token, `s1`
codec, domain-separated session HMAC, HMAC keyring and rotation, constant-time
comparison, digest lock-key derivation, and Cookie construction. Auth0 adapter,
FastAPI BFF, Cookie/CSRF, and React account/session UX follow separately
accepted database and service contracts.

Database planning does not wait for service implementation. A separately
approved database runtime can accept validated opaque inputs and still provides
no user-facing authentication.

## 43. Source-method parallelism

OpenCritic, IsThereAnyDeal, and Gamalytic method decisions remain independent
planning tracks under G15/G16A. G16T creates no source dependency and neither
blocks nor approves source runtime. Each source retains its own method,
commercial-use, attribution, retention, quota/cost, ownership, authentication,
persistence, and live-acceptance gates.

## 44. Privacy and safe output

Raw tokens, old/new digests, key IDs, Cookie/CSRF values, lock keys, provider
payloads, private identity data, generated identifiers, safe metadata, IP,
free text, SQL, roles, database URLs, credentials, and local paths never enter
audit rows, public errors, reports, URLs, React persistence, verifier summaries,
or delivery records. Request and result repr rules keep identifiers and opaque
inputs private.

Exact `provider_alias = 'auth0'` reveals only the selected revised-v1.0 provider
family. It is not evidence of provider network activity.

## 45. Docs-only verification

G16T verification is limited to native/direct/GitHub authority, clean-worktree
and branch ownership, Automatic Setup marker/root/hash proof, fixed-v0.9
preservation, G16S source/commit closure review, exact changed-path allowlist,
complete and staged diff review, `git diff --check`, UTF-8 without BOM, LF,
final newline, trailing whitespace, heading/fence/table/Mermaid/link topology,
exact path/title/candidate/outcome/revision/count/signature/field/mutation/lock/
audit/constraint/ACL/downgrade strings, current G16R SHA-256 recomputation,
zero runtime/config change, privacy checks, staged tree/blob equality, and no
binary/rename/delete/mode change.

Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, CLI, frontend,
WebExtension, browser, real Chrome, native download, Auth0, OIDC, OAuth, email,
live providers, hosted deployment, backup/restore/PITR, recovery, and Gate 2 are
**OMITTED — NOT PASSED**. G16S historical results are not G16T execution
evidence.

## 46. Delivery contract

G16T uses direct fast-forward documentation delivery:

```text
local-only branch codex/phase-6g-g16t-application-session-rotation-freeze
→ material commit "docs: freeze application-session rotation slice"
→ fresh moved-main guard
→ clean local main fast-forward
→ first main-only push and native/direct/GitHub read-back
→ exact PROJECT_HANDOFF.md and docs/history/milestone_history.md status correction
→ status commit "docs: record Phase 6G-G16T push status"
→ second main-only push and final reconciliation
```

There is no remote feature branch, PR, merge commit, rebase, force push, tag,
Release, asset, repository-metadata mutation, runtime implementation prompt, or
automatic start of AuthDB-3B runtime.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 47. Later G16U implementation relationship

[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements this exact closed planning contract at linear head `g16t0010`:
one hardened function-only same-row rotation, provider-neutral Python records,
one `session_rotated` audit, the exact ACL/EXECUTE delta, no grace or replay
reconstruction, guarded downgrade, PostgreSQL 18.6 acceptance, and no FastAPI
composition. G16T remains Closed planning. AuthDB-3C and AuthDB-4 remain future.

## 48. Later G16V AuthDB-3C planning relationship

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later closes the exact AuthDB-3C planning contract over implemented G16U head
`g16t0010`. G16T remains Closed and its rotation identity, digest, counter,
locking, audit, no-grace, and downgrade decisions remain unchanged. Future
`g16v0011` adds only planned safe owner-session inventory, authenticated access
narrowing, revoke-one-other, and revoke-all contracts. G16V creates no runtime;
AuthDB-4 and all service/BFF/browser composition remain future.

## 49. Later G16W AuthDB-3C implementation relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements G16V's exact persistence contract at `g16v0011`. G16T remains
Closed; rotation identity, digest, counter, shared locking, exact audit,
no-grace behavior, and downgrade semantics remain unchanged. Revoke-one and
revoke-all serialize in the same session-set domain without changing rotation.
AuthDB-4 and service/BFF/browser composition remain future.

## 50. Later G17F provider-neutral rotation-service contract

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) later freezes the
provider-neutral application-service composition over this unchanged rotation
request/result/gateway/UoW foundation. Generic `unavailable`, including the
backward-observation later-touch race, remains deliberately non-oracular and
maps to retained Cookie at service level. G17F changes no schema, migration,
function, policy, grant, persistence signature, counter, lock, audit, or no-
grace decision.

## 51. Later G17G application-service composition

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
composes the existing unchanged rotation request, result, gateway, and function-
only auth UoW exactly once. It adds no schema, migration, function, policy,
grant, table, index, column, counter, lock, audit, or verifier change. The
service validates exact persistence parity, explicitly rolls back exact generic
`unavailable`, and returns replacement material only after successful commit and
close. G16T's same-row identity, no-grace, locking, and single
`session_rotated` database-audit ownership remain authoritative.
