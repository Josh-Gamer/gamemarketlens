# Phase 6G-G16R — Current-Session Touch, Idle-Expiry Refresh, and Current-Session Revocation Critical-Path Decomposition and Exact First-Migration Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16R is an explicitly approved docs-only, planning-only authentication/
database architecture and security slice. It closes one critical-path
decomposition and freezes one exact future migration contract. It creates no
Alembic revision, SQL function, Python record, gateway method, test, verifier
change, configuration, database object, runtime composition, provider call,
Cookie, CSRF behavior, route, UI, deployment, tag, or Release.

The exact starting pushed main is
`0d33821abbcd16cae5ed4c980e07b25df6cd68a4`, title
`docs: record Phase 6G-G16Q push status`, tree
`2cced18a90db357ef2a22a9a542c84873ab29fc5`, with sole parent
`c155d133269034a3007bde5f111252e21cd27e1c`. That parent is the G16Q
material commit, title `feat: add stable session eviction`, tree
`deb343004459c4c6a74ea0e642c03ff9a8f1de34`, with sole parent
`f832bd7a6180926b36e38ce919a25aaf36885263`.

Native Git, direct remote read, and the GitHub connector agreed on main before
editing. Local main was zero ahead and zero behind; every registered worktree
was clean; the task branch did not exist locally or remotely. The fixed
annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release
`370723421`, title `v0.9 — Provider-Neutral Game Research`, remains
published, non-draft, non-prerelease, latest, and asset-free.

Repository source, migrations, tests, verifier, and current authority documents
are the primary design evidence. No new external mechanism research was needed
for this slice. PostgreSQL, SQLAlchemy, and Alembic links already recorded by
G16J and G16P remain mechanism references; the names, signatures, time windows,
lock keys, audit vocabulary, counts, and downgrade rules below are repository
design decisions.

The terminal result is **Outcome B — Split AuthDB-3 into three bounded database
slices and freeze the exact first slice.** G16R is Closed when this planning
artifact is delivered. Every runtime item below remains future, unimplemented,
unapproved, and not started.

[G16R.1](phase_6g_g16r_1_security_audit_provider_alias_contract_correction_and_authdb_3a_runtime_readiness_alignment.md)
later corrects only the two future audit rows' `provider_alias` value to exact
`auth0`. It preserves this Closed decomposition, current head `g16p0008`,
future `g16r0009`, every inventory value, and the no-runtime boundary.

## 2. G16Q closure review

G16Q revalidation is **Pass**. Current source proves:

- the linear head is `g16p0008`;
- G16Q implements the exact G16P in-place sign-in evolution;
- count-ten stable least-recently-seen eviction uses the shared per-user
  session-set lock, deterministic ordering, one victim, exact revocation, and
  one `session_evicted` audit row;
- historical G16O and G16Q replay shapes remain distinct and supported;
- all predecessor revisions are immutable;
- downgrade and re-upgrade are guarded and representable;
- the verifier's current catalog, security, lifecycle, concurrency, and cleanup
  contracts agree with the implementation; and
- PostgreSQL remains uncomposed from FastAPI.

G16R does not rerun or reclaim G16Q's PostgreSQL 18.6, pytest, Ruff, mypy,
Alembic, Docker, CLI, frontend, browser, WebExtension, or live-provider
acceptance. Those are historical G16Q evidence only.

## 3. Relationship to G15, G16A, G16H, G16J, and G16Q

G15 remains the overall Bounded Hosted Research Workspace v1.0 and Model H
authority. G16A remains the PostgreSQL persistence, canonical-artifact,
filesystem-migration, recovery, and cutover authority. G16H remains the Auth0,
public verified-email registration, opaque Cookie, CSRF, account-lifecycle,
BFF, and React account-experience architecture authority. G16J remains the
four-part AuthDB decomposition authority. G16Q remains the implemented,
uncomposed stable-session-eviction foundation and current database head.

G16R is subordinate to all five. It refines only AuthDB-3, selects 3A, and
freezes its first future revision contract. It does not change the provider,
operating model, token codec, report/project persistence, filesystem migration,
source portfolio, application composition, or current runtime.

## 4. Current g16p0008 graph and exact inventory

The current immutable linear graph is:

    g16b0001
    → g16c0002
    → g16g0003
    → g16i0004
    → g16j0005
    → g16l0006
    → g16n0007
    → g16p0008

Current exact inventory is 8 revisions, 6 business tables, 69 columns, 31
physical indexes, 25 RLS policies, 8 production functions, 25
auth-function-owner ACL groups, 6 auth-runtime EXECUTE signatures, 8 capability
roles, 5 environment login classes, 3 capability-role memberships, 5
environment-login memberships, 4 Engine/Session families, 16 authorization
failure categories, and 11 security-audit event names.

## 5. Why direct complete AuthDB-3 implementation is rejected

A complete AuthDB-3 mega-slice would combine request activity, idle refresh,
token replacement, single-row revocation, owner-wide set mutation, a read model,
audit evolution, ACL changes, migration lifecycle, and downgrade preservation.
Those operations have different user stories, mutation sets, audit
cardinalities, concurrency owners, and failure boundaries. Combining them would
make review, rollback, security acceptance, and future application composition
needlessly coupled.

## 6. Candidate A, B, and C comparison

| Candidate | Shape | Decision |
| --- | --- | --- |
| A | One complete AuthDB-3 mega-slice | Rejected: mixes three mutation/read models and their rollback boundaries. |
| B | Split by user story and mutation risk | Selected: each slice has one transaction owner, lock order, audit cardinality, and acceptance boundary. |
| C | Provider-neutral session/CSRF service first | Rejected as ordering: database functions require only validated UUIDs, one 32-byte digest, UTC time, bounded event IDs, and a signed lock key. |

The provider-neutral token codec, HMAC keyring, CSRF checks, and BFF sequencing
remain prerequisites for application composition, not prerequisites for this
database-contract freeze.

## 7. Terminal Outcome B

The terminal outcome is exactly:

**Outcome B — Split AuthDB-3 into three bounded database slices and freeze the exact first slice.**

Only AuthDB-3A is selected. G16R assigns neither a revision identity nor an
implementation phase number to AuthDB-3B or AuthDB-3C and approves no runtime.

## 8. Exact three-slice decomposition

1. **AuthDB-3A — Current-Session Touch, Idle-Expiry Refresh, and
   Current-Session Revocation.**
2. **AuthDB-3B — Application-Session Rotation.**
3. **AuthDB-3C — Own-Session Inventory, Revoke-One-Other, and Revoke-All.**

The slices share the existing per-user session-set lock domain, but each owns a
separate future contract and acceptance boundary.

## 9. Selected AuthDB-3A first runtime candidate

The only selected future candidate adds:

- `gmi.touch_current_application_session`;
- `gmi.revoke_current_application_session`;
- `session_touched` and `session_revoked`;
- closed `user_logout` revocation reason support;
- one logical touch UPDATE grant group; and
- two auth-runtime EXECUTE signatures.

It adds no schema structure, policy, role, login, membership, Engine family,
provider behavior, Cookie behavior, route, or application composition.

## 10. Future g16r0009 identity and future graph

The first future AuthDB-3A revision identity is frozen exactly:

| Alembic field | Value |
| --- | --- |
| revision | `g16r0009` |
| down_revision | `g16p0008` |
| branch_labels | `None` |
| depends_on | `None` |

The future graph is:

    g16b0001 → g16c0002 → g16g0003 → g16i0004
    → g16j0005 → g16l0006 → g16n0007 → g16p0008
    → g16r0009

No revision file is created in G16R.

## 11. Exact future inventory and delta

The future head sanity checks are exactly 9 revisions, 6 business tables, 69
columns, 31 physical indexes, 25 RLS policies, 10 production functions, 26
auth-function-owner ACL groups, 8 auth-runtime EXECUTE signatures, 8 capability
roles, 5 environment login classes, 3 capability-role memberships, 5
environment-login memberships, 4 Engine/Session families, 16 authorization
failure categories, and 13 security-audit event names.

The structural delta is zero tables, columns, indexes, policies, roles, logins,
memberships, and Engine/Session families; plus two functions, two audit names,
one logical touch ACL group, and two EXECUTEs. The logical touch group is
`UPDATE (last_seen_at, idle_expires_at)` on
`gmi.application_sessions`. Because G16Q already grants
`UPDATE (last_seen_at, revoked_at, revocation_reason)` as the predecessor
column privilege set, the future verifier must validate the effective column
matrix as well as the migration-authored 26-group manifest. Downgrade removes
the two-column touch grant and then explicitly restores the predecessor
`UPDATE (last_seen_at)` privilege before validating the G16Q matrix.

## 12. Current-session proof boundary

Both functions require and re-prove:

- expected user UUID;
- current session UUID;
- exact defensive-copied 32-byte session digest;
- active user status;
- exact session ownership; and
- active session state at the supplied observed time.

Active remains `revoked_at IS NULL`, `idle_expires_at > p_observed_at`,
and `absolute_expires_at > p_observed_at`. Equality at either expiry is
expired. Missing, foreign, wrong-digest, wrong-owner, expired, revoked, and
inactive states produce the same generic unavailable projection. A pre-auth
projection is routing evidence only and never mutation authority.

The Python boundary rejects non-UUID identifiers, non-bytes or non-32-byte
digests, non-signed-bigint lock keys, and naive/non-finite timestamps before a
Session exists. It normalizes an aware timestamp to UTC. The database rejects a
non-finite observed time or a time later than
`transaction_timestamp() + INTERVAL '5 minutes'` with SQLSTATE `23514`;
this five-minute upper skew allowance is the exact future-time rule. After the
row is proven and locked, `p_observed_at < stored last_seen_at` returns the
same unavailable row and performs no write. Thus persisted time never moves
backward and state-dependent rejection creates no oracle.

## 13. Pre-auth, auth, and authenticated UoW sequencing

The future service order is exact:

1. The BFF strictly decodes the `s1` Cookie and its provider-neutral HMAC
   keyring derives the 32-byte digest.
2. A pre-auth read-only UoW calls the existing application-session resolver.
3. The service validates session/user lifecycle and obtains a trusted current
   user UUID.
4. For state-changing requests, CSRF, Origin/Referer, and Fetch Metadata checks
   complete before any touch.
5. One short auth function-only UoW performs touch or current revoke.
6. Only after a successful touch commit may an authenticated UoW begin and set
   transaction-local owner context.

Logout needs no authenticated workspace UoW. No provider, Auth0, email, or
network call is inside a database transaction. Cookie set/clear stays in the
future FastAPI BFF.

## 14. Shared user-session-set lock domain

Both functions accept `p_user_session_set_lock_key bigint`, derived by the
future provider-neutral service from the trusted user UUID using the same
domain and algorithm used by G16Q sign-in/eviction. PostgreSQL does not derive
the key. Holding this transaction advisory lock serializes touch, issuance,
capacity victim selection, current revoke, and later rotation/revoke-all for
one user. A waiter re-reads state after acquiring the lock. Correctness uses no
randomness, `SKIP LOCKED`, or application retry.

## 15. Exact lock order

After input-only validation, each future function uses:

1. exact target user row `SELECT ... FOR UPDATE`;
2. `pg_catalog.pg_advisory_xact_lock(p_user_session_set_lock_key)`;
3. exact target session row `SELECT ... FOR UPDATE`;
4. re-read and validate user, owner, digest, lifecycle, and observed time;
5. only when an audit will be written, derive the signed bigint from the first
   64 UUID bits, acquire the event-ID advisory lock, and reject an existing
   audit ID with SQLSTATE `23505`;
6. exact mutation; and
7. audit append.

This is compatible with G16Q's user-row-before-session-set-before-session-row
relative order and introduces no reverse lock. Touch/touch serializes and the
waiter coalesces or persists from fresh state. Touch/eviction serializes before
victim selection. Touch/revoke makes the first terminal commit win and the
waiter re-evaluate. Revoke/issuance and revoke/eviction serialize on the same
user set. Event collisions roll back the mutation. No retry is required for
correctness or allowed to weaken these guarantees.

## 16. Touch request, result, and function contract

The exact future PostgreSQL signature is:

    gmi.touch_current_application_session(
        p_expected_user_id uuid,
        p_current_session_id uuid,
        p_current_session_token_hash bytea,
        p_user_session_set_lock_key bigint,
        p_observed_at timestamptz,
        p_session_touched_event_id uuid,
        p_correlation_id uuid
    )
    RETURNS TABLE (
        outcome text,
        user_id uuid,
        session_id uuid,
        last_seen_at timestamptz,
        idle_expires_at timestamptz,
        timestamps_updated boolean
    )

For every valid non-null invocation it returns exactly one row. Outcome is
`available` or `unavailable`. Available is complete; it returns user,
session, persisted last-seen, persisted idle expiry, and whether this call
updated timestamps. Unavailable has null user/session/timestamps and
`timestamps_updated = false`.

The exact Python types are:

- `CurrentApplicationSessionTouchOutcome = Literal["available", "unavailable"]`;
- frozen/slotted `CurrentApplicationSessionTouchRequest`, fields in order:
  `expected_user_id: UUID`, `current_session_id: UUID`,
  `current_session_token_hash: bytes`,
  `user_session_set_lock_key: int`, `observed_at: datetime`,
  `session_touched_event_id: UUID`, `correlation_id: UUID`;
- frozen/slotted `CurrentApplicationSessionTouchResult`, fields in order:
  `outcome: CurrentApplicationSessionTouchOutcome`,
  `user_id: UUID | None`, `session_id: UUID | None`,
  `last_seen_at: datetime | None`,
  `idle_expires_at: datetime | None`,
  `timestamps_updated: bool`.

Every request field uses `repr=False`; result identifiers use
`repr=False`. The gateway method is exactly:

    def touch_current_application_session(
        self,
        request: CurrentApplicationSessionTouchRequest,
    ) -> CurrentApplicationSessionTouchResult: ...

Its sole SQL is the following typed, fully-qualified static statement:

    SELECT * FROM gmi.touch_current_application_session(
        :p_expected_user_id,
        :p_current_session_id,
        :p_current_session_token_hash,
        :p_user_session_set_lock_key,
        :p_observed_at,
        :p_session_touched_event_id,
        :p_correlation_id
    )

It declares the exact result columns above and requires exactly one row.

## 17. Five-minute coalescing

After proof and locks:

- if `p_observed_at < stored_last_seen_at + INTERVAL '5 minutes'`, return
  available with `timestamps_updated = false`, the stored timestamps, no
  session write, and no audit;
- if `p_observed_at >= stored_last_seen_at + INTERVAL '5 minutes'`, perform
  one persisted touch and return available with
  `timestamps_updated = true`.

The exact boundary is inclusive for persistence. Event-ID collision authority
is consulted only on the persisted branch. A coalesced call does not consume
or reserve its event UUID.

## 18. Idle-expiry refresh and absolute ceiling

A persisted touch updates only:

    last_seen_at = p_observed_at
    idle_expires_at =
        LEAST(p_observed_at + INTERVAL '12 hours', absolute_expires_at)

Absolute expiry is never extended. The function does not modify the token hash,
created time, absolute expiry, revocation fields, rotation counter, safe client
metadata, user row, or any other session. A coalesced result returns stored
times, never a non-persisted effective time.

## 19. Touch failure, idempotency, and concurrency

Unavailable touch is one generic zero-write/zero-audit result. Malformed
input-only conditions use the bounded validation error before mutation.
Duplicate lawful calls derive state idempotency from the locked row and
five-minute window; there is no replay digest, attempt linkage, replay column,
or second durable replay protocol. A persisted call writes exactly one
`session_touched` row; coalesced and unavailable calls write zero.

## 20. Current revoke request, result, and function contract

The exact future PostgreSQL signature is:

    gmi.revoke_current_application_session(
        p_expected_user_id uuid,
        p_current_session_id uuid,
        p_current_session_token_hash bytea,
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

For each valid non-null call it returns exactly one row. Outcome is
`revoked` or `unavailable`. Revoked is complete and has reason
`user_logout`; unavailable has four null projection fields.

The exact Python types are:

- `CurrentApplicationSessionRevocationOutcome = Literal["revoked", "unavailable"]`;
- frozen/slotted `CurrentApplicationSessionRevocationRequest`, fields in
  order: `expected_user_id: UUID`, `current_session_id: UUID`,
  `current_session_token_hash: bytes`,
  `user_session_set_lock_key: int`, `observed_at: datetime`,
  `session_revoked_event_id: UUID`, `correlation_id: UUID`;
- frozen/slotted `CurrentApplicationSessionRevocationResult`, fields in
  order: `outcome: CurrentApplicationSessionRevocationOutcome`,
  `user_id: UUID | None`, `session_id: UUID | None`,
  `revoked_at: datetime | None`,
  `revocation_reason: str | None`.

Request fields and result identifiers use `repr=False`. The gateway method is
exactly:

    def revoke_current_application_session(
        self,
        request: CurrentApplicationSessionRevocationRequest,
    ) -> CurrentApplicationSessionRevocationResult: ...

Its sole SQL is the following typed, fully-qualified static statement:

    SELECT * FROM gmi.revoke_current_application_session(
        :p_expected_user_id,
        :p_current_session_id,
        :p_current_session_token_hash,
        :p_user_session_set_lock_key,
        :p_observed_at,
        :p_session_revoked_event_id,
        :p_correlation_id
    )

It declares the exact result columns above and requires exactly one row.

The first lawful call updates only `revoked_at = p_observed_at` and
`revocation_reason = 'user_logout'`, then appends exactly one
`session_revoked` event. It deletes no row and changes no token, expiry,
last-seen, rotation, metadata, or other session. Already-terminal and all other
unavailable states are indistinguishable, zero-write, and zero-audit.

## 21. Local logout and Auth0 separation

This transaction is local GMI current-session revocation. The future BFF maps
both revoked and generic unavailable database results to idempotent logout
success and clears its Cookie. It may separately initiate Auth0 logout only
outside the database transaction. Auth0 failure never restores or rolls back a
committed local revocation. The database writes no duplicate `logout` event;
`logout` remains delivery-level action vocabulary.

## 22. Revocation reason vocabulary

The accepted AuthDB-3A auth-runtime reasons are exactly
`session_capacity_eviction` and `user_logout`. Callers cannot provide a
free-form reason. `user_revoked_session` and
`user_revoked_all_sessions` belong to AuthDB-3C. Provider, operator, account,
and lifecycle reasons belong to AuthDB-4.

## 23. Audit row shapes and cardinality

`session_touched` is a succeeded event with null authorization attempt,
current subject user/session, null external identity, provider alias exactly
`auth0`, **null intent**, null reason code, the exact correlation UUID, and
`occurred_at = p_observed_at`. It is emitted only after a persisted touch.

`session_revoked` is a succeeded event with null authorization attempt,
current subject user/session, null external identity, provider alias exactly
`auth0`, **null intent**, reason `user_logout`, the exact correlation UUID, and
`occurred_at = revoked_at`.

Neither event contains a token, digest, key ID, metadata, IP, email, issuer,
subject, provider payload, free text, or SQL. Cardinality is: persisted touch 1;
coalesced touch 0; unavailable touch 0; first current revoke 1; repeat revoke 0;
unavailable revoke 0. The future service owns one correlation UUID per bounded
request and a distinct operation-specific event UUID; PostgreSQL derives
neither. The future migration aligns exactly the five existing constraints
`ck_security_audit_events_name`, `ck_security_audit_events_reason`,
`ck_security_audit_events_intent`, `ck_security_audit_events_attempt`,
and `ck_security_audit_events_subject_links`. Each static INSERT supplies exact
`auth0`. The `provider_alias TEXT NOT NULL` column, ORM non-null mapping, and
unchanged `ck_security_audit_events_provider` constraint
`provider_alias = 'auth0'` represent both rows without schema expansion. The
provider constraint is not dropped, rebuilt, or changed. Every
G16K/G16M/G16O/G16Q row remains unchanged.

For these local events, `auth0` identifies the revised-v1.0 single managed
identity-provider family bound to the application session and account context.
It does not state that touch or revocation called Auth0, came from Auth0, or was
confirmed, accepted, or observed by Auth0. The GMI PostgreSQL transaction owns
the local mutation and audit append.

## 24. RLS and policy preservation

Policy delta is zero. The current 25-policy matrix already provides
purpose-specific `gmi_auth_function_owner` SELECT and UPDATE coverage on
application sessions and users, with FORCE RLS retained. The existing
column-limited user UPDATE privilege is sufficient for the user-row lock and
does not authorize a user mutation in either new function.
The future migration must prove those exact policies and expressions before
creating functions. A required new policy is a scope-review failure, not an
implicit addition.

## 25. ACL and EXECUTE delta

The function owner is `gmi_auth_function_owner`; caller is
`gmi_auth_runtime`. The touch mutation adds the exact logical column grant
`UPDATE (last_seen_at, idle_expires_at) ON gmi.application_sessions`.
Current revoke reuses G16Q's exact
`UPDATE (revoked_at, revocation_reason)` coverage and adds no duplicate
revocation grant. Two exact
function signatures gain EXECUTE for `gmi_auth_runtime`. No table-wide UPDATE,
ALL, INSERT, DELETE, TRUNCATE, grant option, or runtime table privilege is
allowed.

## 26. SECURITY DEFINER hardening

Both functions are owned by `gmi_auth_function_owner`, `LANGUAGE plpgsql`,
`VOLATILE`, `PARALLEL UNSAFE`, `STRICT`, non-LEAKPROOF,
`SECURITY DEFINER`, and fixed to
`search_path = pg_catalog, gmi, pg_temp`. Every object reference is fully
schema-qualified static SQL. There is no dynamic SQL, overload, compatibility
function, PUBLIC EXECUTE, direct auth-runtime table access, owner-role SET path,
BYPASSRLS, or table ownership. Default PUBLIC EXECUTE is revoked in the same
transaction before runtime EXECUTE is granted.

## 27. Future Python records, gateway, and UoW

All four exact records validate UUID instances, make a defensive exact-32-byte
digest copy, normalize aware time to UTC, validate the signed-bigint lock key,
hide private fields from repr, and enforce complete success/empty unavailable
results. They contain no provider SDK, raw token, Cookie, CSRF value, or key
material.

`AuthPersistenceGateway` adds exactly
`touch_current_application_session` and
`revoke_current_application_session`. The PostgreSQL gateway uses only the
two frozen typed static SELECTs, validates exact keys/types/outcomes, translates
database errors safely, and exposes no arbitrary SQL, direct DML, Session, or
ORM row. `PostgresqlAuthPersistenceUnitOfWork` remains byte-identical: one
auth Session, one explicit transaction, gateway-only access, explicit
commit/rollback, clean-exit rollback, terminal non-reuse, no owner context, and
no network/provider call.

Generic repository `rotate` and `revoke` methods are not BFF/AuthDB-3A
authority. Owner-scoped session inventory remains AuthDB-3C. AuthDB-3A requires
no generic repository or authenticated-facade change.

## 28. Upgrade preconditions and order

Future `g16r0009` must fail before DDL unless it proves: version
`g16p0008`; exact 8/6/69/31/25/8 catalog and 25/6 ACL/EXECUTE; exact
8/5/3/5/4 role/login/membership/Engine counts; 16 failure categories; 11 audit
names; object owners; FORCE RLS; function signatures/owners/config/ACL; absence
of the two new functions, events, and reason; exact migration-login →
schema-owner → auth-function-owner SET chain; version-table ownership and
privilege; all eight predecessor migration hashes, including G16Q SHA-256
`b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c`;
required dependency absence; no overload; and no unexpected grant.

The exact immutable predecessor file-hash matrix is:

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

The exact ACCESS EXCLUSIVE table set is
`gmi.application_sessions`, `gmi.security_audit_events`, and
`gmi.users`, locked in that lexical order. The exact role and mutation order
is:

1. migration login validates graph, roles, immutable hashes, and pre-lock
   catalog;
2. `SET LOCAL ROLE gmi_schema_owner`;
3. lock the three tables in lexical order;
4. `SET LOCAL ROLE gmi_auth_function_owner` and perform post-lock row/data
   guards through FORCE RLS;
5. set back to `gmi_schema_owner`, drop the five audit constraints in
   exact order name → reason → intent → attempt → subject-links, add them in
   that same order with the two new event branches, leave
   `ck_security_audit_events_provider` and `provider_alias TEXT NOT NULL`
   unchanged, require exact `auth0` in both static event INSERTs, and issue the
   exact touch column grant;
6. switch to `gmi_auth_function_owner`, create touch then revoke, revoke
   PUBLIC EXECUTE immediately after each create, then grant both exact runtime
   EXECUTEs;
7. return to `gmi_schema_owner` and validate every target catalog,
   constraint, owner, flag, policy, ACL, and function postcondition; and
8. reset to the migration session role so Alembic alone updates its version
   row.

There is no `CREATE OR REPLACE FUNCTION`, conditional DDL, `IF EXISTS`,
`IF NOT EXISTS`, `CASCADE`, dynamic SQL, data cleanup, normalization, or
silent rewrite.

## 29. Downgrade and data preservation

Downgrade to G16Q fails closed if any `session_touched` or
`session_revoked` audit exists, any application session has
`revocation_reason = 'user_logout'`, either function has an unexpected
dependency or overload, or catalog/owner/RLS/ACL/constraint state drifted.

Lawful touched timestamps are representable by G16Q and remain unchanged;
downgrade never rewinds them. It deletes no audit or session, un-revokes no
session, clears no reason, rewrites no event, fabricates no historical
compatibility, and uses no CASCADE.

After guards pass it revokes both new EXECUTEs, drops the two functions with
`RESTRICT` under their owner, revokes the exact two-column touch grant,
restores predecessor `UPDATE (last_seen_at)`, restores the exact G16Q audit
constraints, validates 8/6/69/31/25/8 and 25/6, returns to the migration role,
and lets Alembic update the version. All representable business fields are
preserved and exact re-upgrade is supported. The provider column remains
`TEXT NOT NULL`, its ORM mapping remains non-null, and
`ck_security_audit_events_provider` remains exactly
`provider_alias = 'auth0'` throughout downgrade and re-upgrade.

## 30. Historical migration immutability

The eight existing revision files and hashes are immutable. G16R changes none.
Future `g16r0009` is a new linear child and may not repair history by editing
G16B–G16Q.

## 31. Future real PostgreSQL acceptance

The future runtime slice must pass PostgreSQL 18 acceptance with mandatory skips
zero:

- exact root/head and every catalog, ACL, role, login, membership, Engine,
  signature, owner, flag, search-path, mapping, hash, PUBLIC, and direct-access
  assertion;
- touch below, at, and above five minutes; stored-time coalesced return; exact
  two-column update; 12-hour refresh with absolute ceiling; every lifecycle,
  owner, digest, missing, backward-time, and five-minute future-skew case; exact
  audit cardinality; exact `provider_alias = 'auth0'` on every
  `session_touched` row; zero unrelated mutation;
- first revoke, exact two-column mutation, `user_logout`, exact audit,
  exact `provider_alias = 'auth0'` on every `session_revoked` row, repeat
  zero-write, generic unavailable equivalence, no delete, and no
  unrelated/other-session mutation;
- touch/touch, touch/revoke, touch/G16Q eviction, revoke/issuance,
  revoke/G16Q eviction, waiter re-evaluation, event collision, deadlock
  absence, and no-retry correctness;
- RLS/ACL, function-only runtime, no PUBLIC/owner/BYPASSRLS, search-path and
  temporary-object poisoning, unchanged non-null provider mapping and exact
  provider constraint, safe errors, and secret-safe output;
- empty→head, head→guarded G16Q, G16Q→head, head→base, base→head, historical
  invitation lifecycle, G16M activation, G16O sign-in/hard cap, G16Q
  eviction/replay, G16R touch/revoke, downgrade guards, and dependency
  rejection;
- exact application 30/30, no FastAPI PostgreSQL import/composition, absent
  database startup no-connect, and unchanged filesystem stores; and
- complete Session/worker/Engine/synthetic-row/migration/role/database/
  listener/container/volume/task-image cleanup, with cleanup failure fatal.

G16R does not run or claim any of this future acceptance.

## 32. Current application 30/30 preservation

The current product remains filesystem-backed at exactly 30 FastAPI method/path
operations and 30 health capabilities. Startup imports no PostgreSQL
composition and opens no database connection. Automatic Report History and
Project Records remain unchanged. No current login, logout, Cookie, CSRF,
session-touch, session-revocation, Auth0, or hosted behavior is added.

## 33. AuthDB-3B and AuthDB-3C deferral

AuthDB-3B owns in-place token-hash replacement on the same session UUID, old
digest proof, new digest, rotation-counter increment, first-commit-wins, no
grace or previous-token acceptance, no active-count change, G16Q compatibility,
one `session_rotated` audit, and keeping raw token generation, HMAC, key ID,
and Cookie outside PostgreSQL.

AuthDB-3C owns an owner-safe session-summary read model, a service-derived
current-session marker, no hash/token/key ID, stable active ordering capped at
ten, revoke-one-other with no current-session target, no foreign/missing/
terminal oracle, revoke-all including current, stable set locking, exact newly
revoked count, aggregate `all_sessions_revoked` audit, future reasons
`user_revoked_session` and `user_revoked_all_sessions`, and BFF Cookie
clear.

Neither deferred slice has a revision identity, final implementation phase
number, runtime approval, or implementation start.

## 34. AuthDB-4, provider-neutral, Auth0, and BFF sequencing

AuthDB-4 retains provider lifecycle, account disable/delete, deletion
requests/tombstones/finalizer, operator controls, registration pause/resume,
audit retention/minimization, and provider/password-recovery reaction.
Provider-neutral token/HMAC/CSRF services follow accepted database contracts;
the Auth0 adapter follows provider-neutral services; FastAPI BFF composition
follows both; React account/session UX follows the BFF. G16R pulls none of those
reasons, events, or runtime behaviors forward.

## 35. Source-method parallelism preservation

OpenCritic, IsThereAnyDeal, and Gamalytic method decisions remain independent
planning tracks under G15/G16A. G16R creates no provider dependency and neither
blocks nor approves source runtime work. Any selected source still requires its
own method, commercial-use, attribution, retention, quota/cost, ownership,
authentication, persistence, and live-acceptance gates.

## 36. Privacy and safe output

Raw session tokens, token digests, key IDs, Cookie/CSRF values, provider
payloads, private identity material, SQL, connection data, roles, and database
details never enter public errors, audit payloads, reports, URLs, React
persistence, or verifier output. Database unavailable results contain only the
closed outcome and nullable safe projection. The BFF owns the final public
idempotent logout response.

The bounded audit value `provider_alias = 'auth0'` is retained because current
relational and mapping authority requires it. It reveals only the selected
revised-v1.0 provider family; it contains no issuer, subject, tenant, email,
token, digest, Cookie, CSRF value, provider payload, request metadata, IP,
free-form text, SQL, connection value, or credential. It is not evidence of
provider network activity.

## 37. Docs-only verification results

G16R verification is limited to native Git authority/read-back, clean-worktree
and branch checks, required-source inspection, migration/hash/count
recalculation, Markdown/static consistency, exact-string checks, changed-path
allowlists, whitespace/diff checks, and runtime-file absence checks.

The following are **OMITTED — NOT PASSED** for G16R: pytest, Ruff, mypy,
Alembic execution, PostgreSQL 18, Docker, CLI, frontend, WebExtension, browser,
Chrome, Auth0, and live-provider gates. Historical G16Q evidence is not
presented as G16R execution.

## 38. Delivery contract

G16R uses direct fast-forward delivery:

    local branch codex/phase-6g-g16r-current-session-lifecycle-freeze
    → material commit "docs: freeze current-session lifecycle slice"
    → fresh moved-main guard
    → fast-forward local main in the primary worktree
    → push main only
    → native Git and GitHub read-back
    → exact two-file pushed-status correction
    → commit "docs: record Phase 6G-G16R push status"
    → second main-only push and final reconciliation

There is no PR, remote feature branch, merge commit, tag, Release, asset, or
repository-setting change.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 39. Later G16R.1 provider-alias correction

[G16R.1](phase_6g_g16r_1_security_audit_provider_alias_contract_correction_and_authdb_3a_runtime_readiness_alignment.md)
later records that this document's original null-provider wording contradicted
current `provider_alias TEXT NOT NULL`, the non-null ORM mapping, G16J's exact
`auth0` authority, and `ck_security_audit_events_provider`. G16R.1 corrects only
the future `session_touched` and `session_revoked` row value and related privacy,
migration, downgrade, and verifier wording. G16R remains Closed planning;
current head remains `g16p0008`; future `g16r0009` and both functions remain
absent. AuthDB-3A runtime becomes eligible after the correction but remains
separately unapproved, unimplemented, and not started.

## 40. Later G16S implementation relationship

[G16S](phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md)
later implements this Closed planning contract as corrected by G16R.1. Linear
head `g16r0009` now contains the two exact function-only touch/revoke operations,
the 13-name audit vocabulary with exact `auth0`, one logical touch ACL delta,
two EXECUTE grants, zero policy delta, and guarded downgrade. G16R remains
Closed planning; AuthDB-3B and AuthDB-3C remain deferred and unimplemented.

## 41. Later G16T AuthDB-3B exact planning relationship

[G16T](phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later closes the exact AuthDB-3B planning contract with Outcome A. It freezes
future `g16t0010` over implemented `g16r0009` for one in-place same-row
rotation with unchanged session UUID/active count, old/new digest proof, no
expected-counter input, no grace, exact lock/audit/ACL/downgrade semantics, and
future PostgreSQL acceptance. G16R remains Closed; AuthDB-3A remains implemented
by G16S; AuthDB-3C remains deferred. G16T creates no runtime.

## 42. Later G16U AuthDB-3B implementation relationship

[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements G16T's exact AuthDB-3B contract at `g16t0010`. G16R remains
Closed planning: AuthDB-3A is implemented by G16S, AuthDB-3B is implemented by
G16U, and AuthDB-3C remains deferred. Rotation shares the per-user session-set
lock with touch/revoke but adds no service, route, Cookie, or provider runtime.

## 43. Later G16V AuthDB-3C exact planning relationship

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later closes the exact AuthDB-3C planning contract with Outcome A. AuthDB-3A
remains implemented by G16S, AuthDB-3B remains implemented by G16U, and G16V
freezes future `g16v0011` for a safe owner-session summary plus two function-
only own-session revocation mutations under separate read and mutation
transaction owners. G16R remains Closed. G16V creates no runtime; AuthDB-4,
provider-neutral services, Auth0, BFF, Cookie/CSRF, and React UX remain future.

## 44. Later G16W AuthDB-3C implementation relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements G16V's exact 3C persistence contract at `g16v0011`. AuthDB-3A,
3B, and 3C persistence foundations are now implemented by G16S, G16U, and G16W
respectively. G16R remains Closed planning. The current-marker service,
provider-neutral services, Auth0, BFF, Cookie/CSRF, React UX, and AuthDB-4 remain
future.

## Later G17I relationship

G17I separately composes G16S's existing current-session revocation persistence
operation behind G17C/G17H guard and service contracts. It performs one
authorization-material execution, one actor/session-set-lock derivation, one
event UUID, and one auth UoW, returning success only after commit and close.
G16R remains Closed planning and its database semantics are unchanged; G17I adds
no migration or API composition.
