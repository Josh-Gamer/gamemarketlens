# Phase 6G-G16P — Stable Least-Recently-Seen Session Eviction Critical-Path Decomposition and Exact Migration Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16P is an explicitly approved docs-only and planning-only closure,
decomposition, and exact future-migration contract freeze. It reviews the G16O
closure, selects the one canonical future eviction architecture, and makes that
architecture literal enough for a separately approved runtime slice. It creates
no migration, Python, test, verifier, configuration, provider, FastAPI, frontend,
WebExtension, PostgreSQL object, role, database, cluster, or runtime behavior.

The exact starting GitHub `main` authority is commit
`39d2ebc1eb9760396b5bbbbedd9c786dd0c54e10`, title
`docs: record Phase 6G-G16O push status`, tree
`65a22b39a8926707ab73e3e9b4233e789a226756`, with sole parent
`b6fb31e42b2e16807d67ddc677c5a41d2be710ac`. Native `FETCH_HEAD`, local
`main`, `origin/main`, direct remote `main`, and GitHub branch/commit reads
agreed at that commit; ahead/behind was `0/0`, all eight previously registered
worktrees were clean, and no locked, prunable, dirty, or branch-ownership
conflict existed. The isolated G16P worktree and local-only branch were then
created at that exact commit. Pushed `main` had not moved.

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release 370723421 remains
titled `v0.9 — Provider-Neutral Game Research`, published, non-draft,
non-prerelease, latest, and without custom uploaded assets.

Repository source, migrations, tests, and verifier are the primary design
evidence. Mechanism research was retrieved on **2026-08-31** from these official
primary authorities:

| Authority | Frozen use |
| --- | --- |
| [PostgreSQL 18 explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html) and [`SELECT`](https://www.postgresql.org/docs/18/sql-select.html) | transaction advisory locks, row locks, deterministic ordered selection, and concurrency boundaries |
| [PostgreSQL 18 row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html) and [`CREATE POLICY`](https://www.postgresql.org/docs/18/sql-createpolicy.html) | preservation of the 25 FORCE-RLS policies and UPDATE-policy behavior |
| [PostgreSQL 18 privileges](https://www.postgresql.org/docs/18/ddl-priv.html), [`GRANT`](https://www.postgresql.org/docs/18/sql-grant.html), and [`UPDATE`](https://www.postgresql.org/docs/18/sql-update.html) | the exact two-column revocation UPDATE privilege and no broader grant |
| [PostgreSQL 18 `CREATE FUNCTION`](https://www.postgresql.org/docs/18/sql-createfunction.html) | same type-signature identity, argument-name restriction, definer hardening, fixed search path, and drop/recreate requirement |
| [PostgreSQL 18 constraints](https://www.postgresql.org/docs/18/ddl-constraints.html) and [`CREATE INDEX`](https://www.postgresql.org/docs/18/sql-createindex.html) | preserved checks, uniqueness, and unchanged physical-index inventory |
| [PostgreSQL 18 dependency tracking](https://www.postgresql.org/docs/18/ddl-depend.html) | `RESTRICT` replacement/downgrade and external-dependency rejection |
| [SQLAlchemy 2.0 Session transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) | one explicit caller-owned auth UoW transaction |
| [Alembic operations](https://alembic.sqlalchemy.org/en/latest/ops.html) | one linear transactional revision and exact upgrade/downgrade lifecycle |

PostgreSQL does not permit renaming an already named input parameter with
`CREATE OR REPLACE FUNCTION`. The future migration therefore drops the existing
exact signature with `RESTRICT` and recreates that same name and input-type list
with the neutral input name. This is one in-place product mutation path with a
zero-net function-signature delta, not an overload or parallel function. The
database object OID is not preserved or treated as authority; dependencies must
be absent before replacement.

## 2. G16O closure review

**G16O closure verdict: Pass.**

The material commit is exactly
`b6fb31e42b2e16807d67ddc677c5a41d2be710ac`, title
`feat: add existing-binding session issuance`, tree
`5a2a07b373e27206445fb9052ccf45ae71b73f8e`, sole parent
`dd59d659138beba2bb975cabd65f356186260355`, with 31 changed paths,
3,856 additions, and 99 deletions. The G16O status commit is the G16P starting
commit and changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`, with 201 additions and zero deletions.

Current migration, production, test, verifier, authority, and Git evidence agree
on all closure points:

1. Alembic ancestry is the single linear `g16n0007` head over `g16l0006`.
2. Exact inventory is 7/6/69/31/25/8 revisions/tables/columns/indexes/policies/
   functions, 24 auth-function-owner ACL groups, six auth-runtime EXECUTE
   signatures, and unchanged 8/5/3/5/4 role/login/membership/Engine counts.
3. `ExistingBindingSignInSessionRequest` and its result are provider-neutral,
   frozen, slotted, UTC-normalized, defensive, and secret-safe.
4. The gateway calls one schema-qualified static function and performs no table
   DML or arbitrary SQL.
5. The auth UoW production file is unchanged by G16O and retains explicit
   caller-owned commit/rollback behavior.
6. Success refreshes only the verified normalized-email snapshot,
   `email_verified`, and identity `last_seen_at`, then issues one repeat session.
7. Active counts 0–9 issue once; active count 10 or greater commits generic
   `session_capacity_reached`, issues no session, and updates no identity.
8. Exact v1 success and local-failure replay, two-row success audit, one-row
   failure audit, and divergence-to-`23505` are present.
9. The policy delta is zero and all 25 policies remain enabled and forced.
10. No session UPDATE/DELETE, victim selection, capacity revocation reason,
    `session_evicted` event, or eviction replay branch exists.
11. FastAPI imports no auth PostgreSQL composition and remains filesystem-backed
    at exactly 30 method/path operations and 30 health capabilities.
12. The six predecessor migration SHA-256 values remain exact:
    `980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a`,
    `c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804`,
    `27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8`,
    `f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7`,
    `f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f`,
    and `d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564`.
13. Current `g16n0007` has SHA-256
    `92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8`.
14. Fixed v0.9 native and GitHub tag/Release authority is unchanged.

No production, migration, RLS, grant, hard-cap, replay, audit, or verifier
contradiction was found. Historical G16O runtime and PostgreSQL results remain
G16O closure evidence; G16P does not rerun or recharacterize them as new results.

## 3. Relationship to G15 and G16A–G16O

[G15](../../phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the Model H and conditional selected-source authority.
[G16A](../../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the canonical-artifact, report/project persistence, filesystem migration,
cutover, backup, and recovery authority. G16B–G16G and G16I–G16K retain their
implemented or historical security-foundation boundaries.
[G16H](../../phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
retains Auth0, public verified-email registration, opaque-session, Cookie/CSRF,
lifecycle, and BFF architecture. G16J and G16L retain their decision-time
decomposition history. G16M retains implemented AuthDB-2A evidence. G16N retains
the hard-cap/eviction split and exact `g16n0007` planning contract.
[G16O](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
retains the implemented, uncomposed hard-cap foundation and its acceptance
evidence.

G16P owns only the exact future stable least-recently-seen eviction evolution
over G16O. It does not revise G16O runtime, assign a final implementation phase
number, approve implementation, or move touch/rotation/logout/manual revocation
from AuthDB-3 or provider/account/operator/audit-retention work from AuthDB-4.

## 4. Current `g16n0007` inventory

The current graph remains:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
→ g16l0006
→ g16n0007
```

| Inventory | Current exact value |
| --- | ---: |
| Revisions | 7 |
| Business tables | 6 |
| Business-table columns | 69 |
| Physical indexes | 31 |
| FORCE-RLS policies | 25 |
| Production functions | 8 |
| Auth-function-owner ACL groups | 24 |
| Auth-runtime EXECUTE signatures | 6 |
| Capability roles / environment logins | 8 / 5 |
| Capability / environment-login memberships | 3 / 5 |
| Engine/Session families | 4 |
| Authorization failure categories | 16 |
| Security-audit event names | 10 |

Current sign-in issues one session at counts 0–9 and commits
`session_capacity_reached` at count 10 or greater. Current eviction surface is
absent: no victim, session update, revocation reason, eviction event, replay
branch, verifier matrix, or implemented future revision exists.

## 5. Why direct eviction implementation is not yet approved

Automatic capacity eviction is a destructive state transition even though it
improves at-capacity sign-in. It requires stable victim ownership, an exact
revocation reason and timestamp, a third success audit row, v1/v2 replay
compatibility, a neutral terminal event-ID contract, one new column-ACL group,
dependency-safe function replacement, downgrade guards that preserve durable
state, and new real-concurrency acceptance. Those decisions are now frozen, but
none is runtime-approved by this planning slice.

The implementation candidate remains eligible only after separate explicit
approval. G16P creates no `g16p0008` file and executes no database gate.

## 6. Candidate A/B/C comparison

| Candidate | Shape | Compatibility and safety result | Decision |
| --- | --- | --- | --- |
| Candidate A — in-place evolution | replace the body and input name of the existing exact signature; one gateway method and one sign-in path | preserves one canonical mutation path, hard-cap serialization, historical replay, result shape, and zero-net function signatures; requires guarded drop/recreate because PostgreSQL cannot rename the input through `OR REPLACE` | Selected |
| Candidate B — second eviction-capable function | add `gmi.sign_in_existing_binding_and_issue_application_session_with_eviction` and a second gateway method | leaves the hard-cap-only path callable, duplicates validation/locking/replay, creates composition ambiguity, and expands EXECUTE surface | Rejected |
| Candidate C — defer to AuthDB-3 | combine capacity behavior with later touch/rotation/logout/manual session lifecycle | unnecessary because eviction can be one bounded sign-in transaction under the existing session-set lock; delays a self-contained capacity behavior and mixes ownership boundaries | Rejected |

Candidate A is feasible only through exact dependency guards and transactional
drop/recreate. No parallel function, overload, second gateway method, AuthDB-3
dependency, or fallback architecture is authorized.

## 7. Selected terminal outcome

**Outcome A — Freeze exact in-place eviction evolution.**

G16P is **Closed** as planning/decomposition and exact-contract authority after
successful documentation delivery. Stable least-recently-seen eviction runtime
remains unapproved, unimplemented, and not started. It has no final
implementation phase number and no implementation prompt is generated here.

## 8. Future revision identity and graph

The exact future revision identity is frozen as:

```text
revision: g16p0008
down_revision: g16n0007
branch_labels: None
depends_on: None
```

No revision file exists in G16P. A separately approved implementation must use
this linear graph:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
→ g16l0006
→ g16n0007
→ g16p0008
```

## 9. Exact future inventory

| Inventory | `g16p0008` exact target | Delta from current |
| --- | ---: | ---: |
| Revisions | 8 | +1 |
| Business tables | 6 | 0 |
| Business-table columns | 69 | 0 |
| Physical indexes | 31 | 0 |
| FORCE-RLS policies | 25 | 0 |
| Production functions | 8 | 0 net |
| Auth-function-owner ACL groups | 25 | +1 |
| Auth-runtime EXECUTE signatures | 6 | 0 net |
| Capability roles / environment logins | 8 / 5 | 0 / 0 |
| Capability / environment-login memberships | 3 / 5 | 0 / 0 |
| Engine/Session families | 4 | 0 |
| Authorization failure categories | 16 | 0 |
| Security-audit event names | 11 | +1 |

The migration creates no table, column, index, policy, role, login, membership,
Engine family, overload, or parallel production function. It replaces one
function under the same canonical name and 18-input type signature.

## 10. In-place function identity

The only sign-in mutation function remains:

```text
gmi.sign_in_existing_binding_and_issue_application_session
```

Its exact input-type signature remains:

```text
uuid,
text,
text,
bigint,
bigint,
bigint,
bigint,
uuid,
uuid,
uuid,
bytea,
bytea,
jsonb,
timestamptz,
uuid,
uuid,
uuid,
uuid
```

Its ten output columns remain, in order:

```text
outcome
authorization_attempt_id
user_id
external_identity_id
session_id
signed_in_at
session_created_at
idle_expires_at
absolute_expires_at
replayed
```

The function remains PL/pgSQL, `VOLATILE`, `PARALLEL UNSAFE`, `STRICT`,
`SECURITY DEFINER`, non-`LEAKPROOF`, static SQL only, and fixed to
`search_path = pg_catalog, gmi, pg_temp`. Its owner remains
`gmi_auth_function_owner`; PUBLIC EXECUTE remains absent and sole runtime
execution remains `gmi_auth_runtime`. It calls no other production function.

## 11. Neutral terminal event-ID ownership

The current final event input and request field are renamed without changing
their position or type:

```text
p_login_failed_event_id → p_terminal_event_id
login_failed_event_id   → terminal_event_id
```

The neutral ID has exactly three modes:

| Transaction result | Ownership of `terminal_event_id` |
| --- | --- |
| ordinary success below capacity | bound into the v2 replay digest and collision contract; no terminal-event audit row uses it |
| expected local failure | owns the sole `login_failed` audit row |
| count-ten eviction success | owns the sole `session_evicted` audit row |

The other two event inputs remain `login_succeeded_event_id` and
`session_issued_event_id`. All three UUIDs remain pairwise distinct, receive
transaction advisory locks in sorted lock-key order, and participate in the
audit-ID collision read before mutation. The rename is an internal uncomposed
source evolution, not a public FastAPI change.

## 12. Replay v1/v2 compatibility

The current G16O replay domain remains
`gmi.auth.sign-in-session-replay.v1` for every historical row.

New attempts use replay domain:

```text
gmi.auth.sign-in-session-replay.v2
```

New capacity mode is:

```text
stable-lrs-eviction-v1
```

The future provider-neutral service computes HMAC-SHA-256 over domain ASCII plus
`0x00`, followed by each field as an unsigned four-byte big-endian length and
the exact bytes below, preserving G16O order except for the neutral event name
and new capacity literal:

```text
authorization attempt UUID: 16 network-order bytes
attempt provider issuer: UTF-8
provider subject: UTF-8
normalized email: UTF-8
identity/email/user-session-set/session-digest lock keys: signed 8-byte big-endian
expected external-identity UUID: 16 network-order bytes
expected user UUID: 16 network-order bytes
new session UUID: 16 network-order bytes
session token hash: 32 bytes
safe metadata: UTF-8 JSON with lexically sorted keys, no insignificant spaces,
  ensure_ascii=false, allow_nan=false
observed time: signed 8-byte big-endian UTC microseconds since Unix epoch
login-succeeded/session-issued/terminal event UUIDs: 16 bytes each
correlation UUID: 16 bytes
active-session maximum: unsigned 4-byte big-endian integer 10
capacity mode: UTF-8 literal stable-lrs-eviction-v1
```

PostgreSQL treats the stored 32-byte replay digest as opaque. It never derives
HMAC material. At upgrade, the migration rejects any nonterminal `sign_in`
attempt that is either unexpired or already consumed: no active unconsumed
attempt may cross the boundary, and no consumed-pending attempt may cross it.
Expired, unconsumed, nonterminal historical attempts remain unavailable through
the ordinary deadline checks and do not authorize v1 work.

Terminal G16O rows remain durable and replayable without digest re-derivation:

- a historical two-audit success uses its stored v1 digest and session linkage;
- a historical `login_failed` local failure uses its stored v1 digest and event;
- a historical `session_capacity_reached` failure uses its stored v1 digest and
  `login_failed` event.

The replacement function detects terminal state from durable attempt/session/
audit rows and validates the caller-supplied opaque digest. It never newly emits
`session_capacity_reached`; that category remains in the 16-value allowlist only
for historical G16O state and exact replay.

## 13. Active-session predicate

The sole predicate remains exact:

```sql
revoked_at IS NULL
AND idle_expires_at > p_observed_at
AND absolute_expires_at > p_observed_at
```

Equality at either expiry is expired. Expired-unrevoked and already revoked rows
are not counted, selected, or rewritten. A future-dated `created_at` or
`last_seen_at` remains rollback-only validation failure. Rotation counter and
account lifecycle are not part of this predicate.

## 14. Count 0–9 behavior

With zero through nine active rows after locks and validation, the function:

1. selects no victim and updates no existing session;
2. performs the existing successful identity snapshot update;
3. inserts exactly one requested session;
4. completes the attempt with the new session linkage and v2 digest;
5. appends `login_succeeded` then `session_issued`;
6. returns the unchanged issued-session projection with `replayed=false`.

The final active count is one through ten. `terminal_event_id` creates no audit
row, and no `session_evicted` row exists for that attempt.

## 15. Count 10 eviction behavior

With exactly ten active rows after all active rows are locked in frozen order,
the function:

1. designates the first locked active row as the sole victim;
2. completes all proposed-session and event-ID collision checks;
3. updates exactly that victim's two revocation columns;
4. performs the existing successful identity snapshot update;
5. inserts exactly one requested session;
6. completes the attempt with the new session linkage and v2 digest;
7. appends `login_succeeded`, `session_issued`, then `session_evicted`;
8. returns only the unchanged new-session projection with `replayed=false`.

The final active count is exactly ten. No eleventh active session can commit.

## 16. Count greater than 10 fail-closed behavior

With more than ten active rows, the function raises rollback-only validation
failure using SQLSTATE `23514`. It selects no victim, updates no session or
identity, inserts no session or audit row, and neither completes nor fails the
attempt. It does not emit `session_capacity_reached`. The caller must correct the
invalid database state through a separately authorized path and retry with the
still-pending attempt only if its deadline and inputs remain valid.

## 17. Stable victim selection

All active rows are locked and ordered exactly by:

```text
last_seen_at ASC
created_at ASC
session_id ASC
```

At count ten the first row in that exact order is the victim. The UUID is the
deterministic final tie-breaker. There is no victim below ten or above ten. A
session committed by an earlier serialized request may lawfully be the victim
when it is first under this order.

The victim is chosen only after the user-session-set advisory lock and ordered
row locks are held. If a preceding transaction revoked the previously first row,
the waiting transaction re-evaluates the active set after the lock and does not
use stale victim state. If the resulting count is nine it issues without a
second eviction; if the count is ten it selects the then-current first active
row.

No user-selected victim, random tie-breaker, `SKIP LOCKED`, `DELETE`, rotation,
token/hash update, last-seen update, expiry update, or new-session victim choice
is permitted.

## 18. Exact revocation mutation

The sole victim update is:

```text
revoked_at = p_observed_at
revocation_reason = session_capacity_eviction
```

The exact closed reason string is `session_capacity_eviction`. The new requested
session is inserted only after this update. No global revocation-reason allowlist
is introduced; the exact function is the authority for this value. Every other
session column and every nonvictim row remains unchanged.

## 19. `session_evicted` audit event

The one new event name is:

```text
session_evicted
```

Its exact row contract is:

| Column | Exact value |
| --- | --- |
| `security_audit_event_id` | `p_terminal_event_id` |
| `occurred_at` | `p_observed_at` |
| `event_name` | `session_evicted` |
| `outcome` | `succeeded` |
| `reason_code` | `session_capacity_eviction` |
| `authorization_attempt_id` | required current attempt |
| `provider_alias` | `auth0` under the preserved current contract |
| `intent` | `sign_in` |
| `correlation_id` | required current correlation UUID |
| `subject_user_id` | required owning user |
| `external_identity_id` | null |
| `application_session_id` | required victim session UUID |

The event identifies exactly one victim without adding an audit column, index,
foreign key, or JSONB field. It contains no issued-session victim ambiguity.

The future migration rebuilds exactly these constraint groups:

```text
ck_security_audit_events_name
ck_security_audit_events_reason
ck_security_audit_events_intent
ck_security_audit_events_attempt
ck_security_audit_events_subject_links
```

The exact name allowlist is the existing ten events plus `session_evicted`:

```text
oidc_authorization_started
self_registration_started
oidc_authorization_consumed
oidc_callback_failed
self_registration_completed
account_activated
session_issued
self_registration_failed
login_succeeded
login_failed
session_evicted
```

All existing G16M/G16O name/reason/intent/attempt/linkage combinations remain
valid. The new reason and subject-link branches admit only the row shape above.

## 20. Audit cardinality

| Outcome | Exact rows for the attempt |
| --- | --- |
| success below capacity | `login_succeeded`, `session_issued` — exactly 2 |
| success at count ten | `login_succeeded`, `session_issued`, `session_evicted` — exactly 3 |
| expected local failure | `login_failed` — exactly 1 |
| count greater than ten validation failure | exactly 0 new rows |

No audit row contains email, issuer, subject, raw token, token hash, replay
digest, lock key, safe metadata, IP, provider payload, free-form error, or SQL.
Audit retention/minimization remains AuthDB-4 work.

## 21. Exact success replay

For a new no-eviction success, replay requires the same v2 opaque digest,
completed attempt, identity/email snapshot, issued session, times, correlation,
`login_succeeded`, and `session_issued`; it also requires no `session_evicted`
row for the attempt and no audit row using `terminal_event_id`. It writes zero
rows and returns the original session projection with `replayed=true`.

For a new eviction success, replay requires the same v2 opaque digest, completed
attempt, new session, times, correlation, two ordinary success events, and the
same `session_evicted` event. The victim UUID is recovered from that event and
must identify one session whose `revoked_at` equals the original observed time
and whose reason equals `session_capacity_eviction`.

Eviction replay performs no second eviction, inserts no second session, updates
no identity or session, appends no audit, and returns the original new-session
projection with `replayed=true`. The victim UUID is never returned.

## 22. Historical replay compatibility

The replacement function continues exact replay of all terminal G16O forms:

1. historical two-audit success with no eviction event;
2. historical `login_failed` local failure;
3. historical `session_capacity_reached` local failure.

Historical rows use their stored v1 opaque digest. No v2 derivation, eviction
marker, or reason rewrite is required. New calls never produce the historical
capacity terminal form.

Any digest, attempt linkage, issued session, victim, audit cardinality, audit
event ID, event payload, time, correlation, identity snapshot, or metadata
divergence raises SQLSTATE `23505` and rolls back completely. After attempt
cleanup, replay is unavailable and a new authorization attempt is required.

## 23. Failure-category compatibility

The exact 16-value database allowlist is unchanged:

```text
expired
state_mismatch
callback_rejected
provider_unavailable
provider_rejected
token_validation_failed
sealed_verifier_unavailable
registration_paused
activation_intent_rejected
identity_conflict
normalized_email_conflict
account_unavailable
session_issuance_conflict
sign_in_intent_rejected
identity_not_found
session_capacity_reached
```

The existing committed sign-in failures remain exact except that
`session_capacity_reached` is historical-only. Expected local failure still
uses `terminal_event_id` for one `login_failed` row. Malformed input/state,
count greater than ten, future-dated state, divergent replay, uniqueness races,
event-ID collision, and unexpected database errors remain rollback-only.

## 24. Locking and concurrency

The exact acquisition order through active-session locking remains:

```text
authorization attempt row
identity advisory key
email advisory key
identity rows ordered by external_identity_id
user rows ordered by user_id
user-session-set advisory key
all active session rows ordered by last_seen_at, created_at, session_id
```

At count ten, the first locked active row becomes the victim. The function then
continues in this exact order:

```text
session-digest advisory key
proposed session UUID/hash collision rows ordered by session_id
three event-ID advisory locks in sorted lock-key order
audit event-ID collision reads
victim two-column update when count is ten
identity snapshot update
new session insert
attempt completion
audit append in semantic order
```

The current owning-user row plus the user-session-set advisory lock serialize
same-user capacity decisions; uniqueness and row constraints remain final
correctness boundaries when a trusted caller supplies a colliding advisory key.
Every later session-lifecycle mutation that can alter the active set must honor
the same user/session lock hierarchy, but AuthDB-3 is not implemented here.

Future real-PostgreSQL concurrency acceptance must include count-nine and
count-ten same-user pairs; two sequential evictions with final count ten; stable
timestamp/UUID ties; a victim revoked by the preceding transaction; terminal
event-ID collision; session UUID/hash collision; synthetic advisory-key
collision; no duplicate victim audit; no second eviction on replay; and
all-or-none rollback.

## 25. RLS preservation

Policy delta is exactly zero. All 25 current policies remain enabled and forced
with exact names, commands, roles, `USING`, and `WITH CHECK` expressions.
The existing application-session SELECT/UPDATE policy path remains the row-level
authority for the definer. Runtime and PUBLIC receive no direct table access,
ownership path, policy, or BYPASSRLS capability.

## 26. ACL delta

Current auth-function-owner ACL groups are 24. Add exactly one group:

```sql
GRANT UPDATE (revoked_at, revocation_reason)
ON TABLE gmi.application_sessions
TO gmi_auth_function_owner;
```

Future total is 25. Existing SELECT grants already cover the columns required to
find and validate the victim. No DELETE, table-wide UPDATE, table ALL, grant
option, default privilege, token/hash UPDATE, expiry UPDATE, last-seen UPDATE,
rotation UPDATE, audit UPDATE/DELETE, or control-state access is added.

Auth runtime retains EXECUTE on the same canonical type signature. Its count
remains six because the old grant is revoked before drop and the exact same
signature is granted after recreation. No direct auth-runtime table privilege or
second signature exists.

## 27. Future Python surface

The separately approved implementation changes exactly this provider-neutral
field and SQL bind name:

```text
ExistingBindingSignInSessionRequest.login_failed_event_id
→ ExistingBindingSignInSessionRequest.terminal_event_id

p_login_failed_event_id
→ p_terminal_event_id
```

The request remains frozen, slotted, UTC-aware, defensive, immutable, and
secret-safe. Unchanged surfaces are:

```text
ExistingBindingSignInSessionResult
ExistingBindingSignInSessionOutcome
AuthPersistenceGateway method name
PostgresqlAuthPersistenceGateway method name
auth UoW protocol and lifecycle
function name
18 input types
10 result fields
the other five auth gateway methods
```

No victim UUID, eviction count, capacity count, reason, or new outcome is added
to the result.

## 28. Migration preconditions and upgrade order

Future `g16p0008` fails closed unless the current version is exactly
`g16n0007` and catalogs reproduce 7/6/69/31/25/8, 24/6, and 8/5/3/5/4. It also
verifies exact table/schema/function ownership, six-table FORCE-RLS, 25 policies,
current function name/signature/input names/output names/body/configuration/ACL,
the five exact audit constraints, current hard-cap source contract, no overload,
no dependency, no role drift, no policy drift, no direct auth-runtime table
privilege, no `session_evicted`, no `session_capacity_eviction`, no revocation
column ACL group, coherent historical sign-in attempts/audit, at most ten active
sessions per user at transaction time, and the seven exact migration hashes
through `g16n0007`.

The protocol-transition guard rejects every `sign_in` attempt with null terminal
state that is unexpired or consumed. A consumed attempt with neither
`completed_at` nor `failed_at` is rejected regardless of its expiry. The guard is
repeated after the six table locks.

Exact upgrade order is:

```text
verify exact g16n0007
→ SET LOCAL ROLE gmi_schema_owner
→ ACCESS EXCLUSIVE lock six tables in lexical order
→ repeat catalog, data, dependency, and protocol-transition guards
→ replace the five audit constraints
→ grant application-session revocation-column UPDATE ACL
→ revoke old exact function EXECUTE from gmi_auth_runtime
→ drop old exact function with RESTRICT
→ SET LOCAL ROLE gmi_auth_function_owner
→ recreate the same name/type signature with neutral terminal input and eviction body
→ revoke PUBLIC EXECUTE
→ grant exact auth-runtime EXECUTE
→ SET LOCAL ROLE gmi_schema_owner
→ verify exact target catalogs, constraints, ACLs, function metadata/body/configuration
→ RESET ROLE
→ return for Alembic version-row update
```

The six lexical table locks are `application_sessions`,
`authentication_control_state`, `external_identities`,
`oidc_authorization_attempts`, `security_audit_events`, and `users`. The
migration performs no row mutation, cleanup, or conditional DDL and creates no
table, column, index, policy, role, login, membership, or overload.

## 29. Downgrade and data preservation

`g16n0007` represents ordinary repeat sessions, identity snapshots, v1
historical terminal rows, and new v2 no-eviction successes/failures because the
digest is opaque and their durable rows satisfy the G16O shape. It cannot
represent eviction audit or capacity-revocation semantics.

Downgrade rejects the whole transaction if any of these exists:

```text
session_evicted audit row
application session with revocation_reason = session_capacity_eviction
nonterminal sign_in attempt that is unexpired or consumed under the new boundary
external dependency on the replacement function or any rebuilt constraint
catalog, owner, ACL, policy, role, membership, function, or signature drift
```

It may preserve new no-eviction sign-in successes, ordinary login failures,
historical G16O capacity failures, repeat sessions, and identity snapshot updates
only when all rows validate under exact `g16n0007` constraints and function
replay semantics.

Successful downgrade order is:

```text
verify exact g16p0008
→ SET LOCAL ROLE gmi_schema_owner
→ ACCESS EXCLUSIVE lock six tables in lexical order
→ repeat compatibility and dependency guards
→ revoke current exact function EXECUTE
→ drop current exact function with RESTRICT
→ revoke UPDATE (revoked_at, revocation_reason) ACL group
→ restore exact G16O five audit constraints
→ SET LOCAL ROLE gmi_auth_function_owner
→ recreate exact G16O function body and p_login_failed_event_id input name
→ revoke PUBLIC EXECUTE
→ restore exact auth-runtime EXECUTE
→ SET LOCAL ROLE gmi_schema_owner
→ verify exact g16n0007 catalogs, constraints, function, and 24/6 counts
→ RESET ROLE
→ return for Alembic version-row update
```

Downgrade never deletes or truncates audit/session rows, un-revokes a session,
rewrites a reason/email/digest, archives state, uses `CASCADE`, applies
conditional DDL, or silently loses data. Every guard or dependency failure rolls
back the entire downgrade.

## 30. Historical migration immutability

`g16b0001`, `g16c0002`, `g16g0003`, `g16i0004`, `g16j0005`, `g16l0006`, and
`g16n0007` remain byte-identical. `g16p0008` must be a new linear file only after
separate implementation approval. Historical invitation downgrade/recreation
remains verifiable and no invitation table, function, resolver, policy, port, or
repository returns to current head.

## 31. Real PostgreSQL verifier matrix

A future implementation requires PostgreSQL 18.6
(`server_version_num=180006`) and `mandatory_skips=0`. The canonical verifier
must prove at least:

- root `g16b0001`, head `g16p0008`, eight revisions, and exact
  6/69/31/25/8 table/column/index/policy/function catalogs;
- 25 auth-function-owner ACL groups, six auth-runtime EXECUTEs, unchanged
  8/5/3/5/4, no PUBLIC EXECUTE, no overload, and no direct auth-runtime table
  access;
- same function input-type signature, neutral seventeenth input name, ten output
  fields, exact owner/configuration/body, static SQL, and search-path poisoning
  resistance;
- count 0–9 issuance without eviction, count-ten exact victim eviction plus
  issuance, count-greater-than-ten rollback, and final active count ten;
- exact victim order, timestamp, reason, no DELETE, no unrelated session update,
  and exact new session row;
- two-audit non-eviction success, three-audit eviction success, one-audit local
  failure, and the full `session_evicted` constraint rejection/acceptance matrix;
- v2 no-eviction replay, v2 eviction replay without second eviction, historical
  v1 success replay, historical local-failure replay, and historical capacity-
  failure replay;
- same-user count-nine and count-ten concurrency, two sequential evictions,
  stable ties, preceding-transaction victim revocation, terminal-event-ID and
  victim/session collision, synthetic advisory collision, no duplicate victim
  audit, and all-or-none rollback;
- downgrade success without eviction markers; downgrade rejection with an
  eviction audit, with a capacity-revocation reason, with a protocol-transition
  attempt, and with an external dependency; exact re-upgrade and full historical
  lifecycle;
- safe bounded output and complete row/object/role/Engine/database/container/
  listener cleanup.

SQLite, mocks, static SQL, or historical G16O output cannot substitute for this
future gate.

## 32. Privacy and safe output

Public records, errors, verifier summaries, documentation, and delivery reports
must not expose provider issuer/subject, normalized email, raw token, token hash,
replay digest, lock key, safe metadata, fixture UUID, SQL, database URL,
credential, role suffix, host, port, PID, container identifier, or machine-
specific private path. Expected local failure remains generic unavailable.
Eviction success exposes no victim through the function result; the exact victim
exists only in the protected audit/session rows.

## 33. AuthDB-3/4 and composition exclusions

The future selected eviction slice excludes session touch or idle extension,
periodic or sensitive-action rotation, logout, revoke current, list own sessions,
revoke one other own session, revoke all own sessions, user-selected victims,
manual session management, provider lifecycle events, deletion/export,
tombstones, operator controls, registration controls, audit retention/purge,
rate limiting, transactional email, Auth0 networking, OIDC/JWKS/token validation,
HMAC/AES/session-token implementation, Cookie/CSRF, FastAPI routes, React UX,
report/project PostgreSQL persistence, filesystem migration, deployment,
backup/restore/PITR, selected-source runtime, and Gate 2.

AuthDB-3 retains ordinary application-session lifecycle operations. AuthDB-4
retains provider/account/operator/audit-retention behavior. Even after future
eviction implementation, the database foundation remains uncomposed and not
hosted-traffic-ready.

## 34. Current-application and roadmap preservation

Current Alembic head remains `g16n0007`; future `g16p0008` is planning only.
The current FastAPI application remains PostgreSQL-disconnected and filesystem-
backed with exactly 30 operations and 30 health capabilities. It has no
authentication route, Auth0 adapter, OIDC network flow, Cookie/CSRF, account
middleware, React account UX, or application-session composition.

Automatic Report History and Project Records PostgreSQL persistence, filesystem
inventory/stage/verify/activate migration, recovery, hosted deployment, and the
conditional OpenCritic/IsThereAnyDeal/Gamalytic tracks retain G16A/G15 ownership.
Gates 2–6 remain not started. Fixed v0.9 remains unchanged.

## 35. Verification boundary

G16P verification is documentation/static only: exact nine-path material
allowlist; unstaged/staged diff and blob equality; `git diff --check`; strict
UTF-8 without BOM; LF; final newline; trailing whitespace; heading/fence/table/
inline-code consistency; Mermaid node/edge consistency; relative links; official
primary-source domains and retrieval date; current-versus-historical language;
current/future inventory arithmetic; function name/type signature; neutral
terminal event ownership; v1/v2 replay; victim order; 0–9/10/>10 behavior;
audit/revocation; policy/ACL; migration/downgrade/verifier; AuthDB-2B versus
AuthDB-3/4 separation; invitation absence; runtime-status wording; privacy;
file-mode/binary/rename/delete scope; and Git authority.

The independent consistency matrix must prove one canonical function and gateway
path; no parallel function; one neutral event ID with three-way ownership; exact
v1/v2 terminal compatibility; one victim order and active predicate; exact count
branches; eleven event names; sixteen failure categories; zero policy delta;
25 future ACL groups; linear future graph; and unchanged current `g16n0007` plus
filesystem 30/30.

Ruff, mypy, pytest, offline CLI, Alembic execution, PostgreSQL, Docker, frontend
typecheck/Vitest/build, WebExtension tests/build, browser/real Chrome/native
download, Auth0/OIDC/email, live game/source/model providers, penetration
testing, deployment, backup/restore/PITR, and Gate 2 are **OMITTED — NOT PASSED**.

## 36. Delivery

The approved delivery path is one local-only feature branch and isolated
worktree, one docs material commit, direct fast-forward into local `main`, first
`main`-only push and native/direct/GitHub material reconciliation, then a compact
two-file status correction and second `main`-only push followed by final
reconciliation. The material allowlist is exactly the nine approved documentation
paths; the status correction is exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` after the first push.

No feature branch push, pull request, merge commit, force push, migration,
runtime implementation, tag, Release, asset, or repository-metadata action
belongs to G16P.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 39. G16Q implementation relationship

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements this exact Closed planning contract at linear head `g16p0008`.
The stable-LRS victim, neutral terminal event, v1/v2 replay,
`session_evicted`, two-column revocation and one ACL-group delta are implemented
as an uncomposed foundation. G16P remains decision-time authority. AuthDB-3 is
unapproved, unimplemented and not started.

## 40. Later G17Q Runtime-4 caller relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later freezes all new Runtime-4 sign-in requests to this document's replay-v2
field order, `stable-lrs-eviction-v1`, active maximum ten, and neutral terminal
event. Future G17R owns the dedicated-key canonical v2 replay builder and lock
builders; future G17S owns pre-auth routing and one call through the existing
AuthDB-2 gateway. R1 covers absent binding without account creation and S1
keeps existing-binding sign-up on activation. G17Q creates no migration,
function, gateway, UoW, or runtime evidence and does not rewrite G16P's
decision-time planning.

## 41. Later G17R sign-in-v2 implementation relationship

[G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later implements the dedicated-key sign-in-v2 replay builder and the user-
session-set/session-digest lock builders. The builder hardcodes maximum ten and
`stable-lrs-eviction-v1`; it frames every raw canonical field exactly once with
an unsigned four-byte big-endian length and never double-prefixes text, bytes, or
JSON. Historical replay-v1 remains historical. G17S later implements the
caller; no migration, eviction function, gateway, UoW, or database evidence
changes.

## 42. Later G17S current sign-in-caller implementation relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later implements the uncomposed provider-neutral caller using exactly sign-in
replay v2, `stable-lrs-eviction-v1`, maximum ten, and one call to the current
eviction-capable function. Real PostgreSQL acceptance covers deterministic
count-ten victim revocation, count preservation, exact replay, and concurrency.
G16P's planning history and the `g16p0008` migration remain unchanged.
