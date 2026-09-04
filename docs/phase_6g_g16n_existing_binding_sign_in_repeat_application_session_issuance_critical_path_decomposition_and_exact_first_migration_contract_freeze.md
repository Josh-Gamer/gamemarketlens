# Phase 6G-G16N — Existing-Binding Sign-In and Repeat Application-Session Issuance Critical-Path Decomposition and Exact First-Migration Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16N is an explicitly approved docs-only and planning-only
authentication-database decomposition, security, and exact future-migration
contract freeze. It creates no migration, Python, SQL, verifier, test,
configuration, provider, BFF, React, or deployment runtime artifact. Successful
delivery closes G16N planning only; the selected runtime candidate remains
eligible only after separate explicit approval and receives no final
implementation phase number here.

The exact starting GitHub `main` authority is commit
`4973df3db261903a0d6fcaecc9bafddf7accd27a`, title
`docs: record Phase 6G-G16M push status`, tree
`0151fa1b0265eb85b1724efa70460c50d2918f43`, with sole parent
`9553f5d74cde38785cb72fc9ed832a525b3ac8a4`. Native `FETCH_HEAD`, local
`main`, `origin/main`, direct remote `main`, and GitHub branch/commit reads
agreed; local `main` was 0 ahead and 0 behind, every accessible registered
worktree was clean, and no branch-ownership, locked, or prunable conflict
existed. The fixed annotated v0.9 tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest GitHub
Release 370723421 titled `v0.9 — Provider-Neutral Game Research` remain
unchanged. The Release is non-draft, non-prerelease, and latest, with zero custom
uploaded assets.

Repository source, migrations, tests, and verifier are primary design evidence.
Mechanism research was retrieved on **2026-08-30** from primary authorities:

| Authority | Mechanism used |
| --- | --- |
| [PostgreSQL 18 explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html) and [`SELECT`](https://www.postgresql.org/docs/18/sql-select.html) | transaction advisory locks, row locks, stable lock order, and locking-clause privileges |
| [PostgreSQL 18 row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html) and [`CREATE POLICY`](https://www.postgresql.org/docs/18/sql-createpolicy.html) | existing FORCE-RLS command coverage |
| [PostgreSQL 18 constraints](https://www.postgresql.org/docs/18/ddl-constraints.html) and [`CREATE INDEX`](https://www.postgresql.org/docs/18/sql-createindex.html) | uniqueness boundaries and the active-session access path |
| [PostgreSQL 18 privileges](https://www.postgresql.org/docs/18/ddl-priv.html) and [`GRANT`](https://www.postgresql.org/docs/18/sql-grant.html) | exact column and function privileges |
| [PostgreSQL 18 `CREATE FUNCTION`](https://www.postgresql.org/docs/18/sql-createfunction.html) | definer hardening, fixed search path, and exact execution authority |
| [PostgreSQL 18 dependency tracking](https://www.postgresql.org/docs/18/ddl-depend.html) | `RESTRICT` downgrade and external-dependency rejection |
| [PostgreSQL 18 JSON types](https://www.postgresql.org/docs/18/datatype-json.html) | closed metadata equality and size validation |
| [SQLAlchemy 2.0 Session transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) | one explicit auth UoW transaction |
| [Alembic operations](https://alembic.sqlalchemy.org/en/latest/ops.html) | linear transactional revision lifecycle |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) | already validated issuer, subject, and verified-email inputs |
| [OAuth 2.0 Security BCP / RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) | authorization-transaction binding and provider/network separation |

Concrete names, counts, encodings, failure categories, audit events, and
retention choices below are repository design decisions.

## 2. G16M closure review

**G16M closure verdict: Pass with non-blocking documentation/comment
alignment.**

The material commit is exactly
`9553f5d74cde38785cb72fc9ed832a525b3ac8a4`, title
`feat: add verified self-registration activation`, tree
`7debeb9202b1e2f8d4cfd4d42a196fb45e80e16b`, sole parent
`c227c5ee2fcd49a4d19aed49b3060dd2cb8078ee`, with 27 changed paths,
4,306 additions, and 110 deletions. The status commit changes only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`, with 149 additions
and zero deletions.

The implementation, tests, and verifier agree on linear head `g16l0006`, six
revisions, six tables, 65 columns, 30 physical indexes, 25 FORCE-RLS policies,
seven production functions, one registration-control singleton, provider-neutral
activation records, a function-only gateway, byte-preserved auth UoW, durable
success/local-failure replay, exact ACL/definer hardening, and the absence of
`gmi.issue_application_session`. The five predecessor migration hashes remain
exact, and `g16l0006` has SHA-256
`d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564`.
FastAPI has exactly 30 method/path operations and 30 health capabilities, imports
no PostgreSQL composition, and opens no database at startup. Fixed v0.9 agrees
natively and through GitHub.

The non-blocking alignment is documentation wording corrected by this slice and
two non-authoritative Python module docstrings recorded for later lawful code
work. Those two module-docstring drifts were later resolved by G16O. No
production, migration, RLS, grant, replay, or verifier defect was found. G16M
remains **Closed**.

## 3. Relationship to G15 and G16A–G16M

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the Model H and selected-source authority. [G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the persistence, canonical-artifact, filesystem-migration, recovery, and
cutover authority. G16B–G16G and G16I–G16K retain their implemented or historical
boundaries. [G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
retains Auth0, public verified-email registration, opaque-session, Cookie/CSRF,
and lifecycle architecture. [G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
retains the four-part AuthDB planning history. [G16L](phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
retains the exact AuthDB-2A planning contract, and [G16M](phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
retains its implemented but uncomposed runtime evidence.

G16N uniquely supersedes the broad descriptive AuthDB-2B remainder with the
hard-cap/eviction decomposition and exact first runtime contract below. It
approves no implementation and changes neither current database head nor current
application composition.

## 4. Current `g16l0006` inventory

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
→ g16l0006
```

| Inventory | Current exact value |
| --- | --- |
| Revisions | 6 |
| Business tables | 6 |
| Total business-table columns | 65 |
| Physical indexes | 30 |
| FORCE-RLS policies | 25 |
| Production functions | 7 |
| Capability roles / environment login classes | 8 / 5 |
| Capability / environment-login memberships | 3 / 5 |
| Engine/Session families | 4 |
| Auth-function-owner ACL groups | 21 |
| Auth-runtime EXECUTE signatures | 5 |

The seven functions are the two pre-auth resolvers, four AuthDB-1 attempt
functions, and `gmi.activate_verified_self_registered_account`.
Existing-binding sign-in, repeat-session issuance, maximum enforcement, and
eviction are absent.

## 5. Current non-blocking wording/comment alignment

G16M's implemented inventory is current database-head inventory, its consumed
authorization intent is exactly `sign_up`, and normalized-email uniqueness means
**at most one external identity for each equal non-null normalized email**.
`auth_gateway.py` still describes an “AuthDB-1 surface” and `auth_models.py`
still describes “AuthDB-1 mappings” although each contains G16M additions. These
module docstrings are non-authoritative drift; G16N does not modify Python. A
future runtime slice that lawfully changes those paths must use current
authentication-persistence/foundation wording. Those two exact module-docstring
drifts were later resolved by G16O without changing this decision-time record.

## 6. Why direct AuthDB-2B implementation is not yet approved

Existing-binding sign-in and repeat issuance form one atomic user story, but
automatic eviction adds a distinct destructive state transition, revocation
reason, audit event, stable victim selection, and concurrency matrix. Combining
both before a hard-cap boundary is independently accepted would enlarge the
first runtime slice and make downgrade and replay harder to review. This document
therefore freezes a complete fail-closed hard-cap transaction and leaves eviction
as a separately approved capacity-experience improvement.

No planning statement substitutes for a future PostgreSQL 18.6 zero-skip gate.
Auth0 validation, raw token generation, HMAC implementation, FastAPI, Cookie/
CSRF, and React remain outside the database slice.

## 7. Candidate A/B/C comparison

| Candidate | Atomic behavior | Risk | Decision |
| --- | --- | --- | --- |
| A — complete AuthDB-2B | sign-in, email refresh, issuance, cap, eviction, replay, and all audit in one slice | victim revocation and its downgrade/concurrency surface enlarge the first closure | Rejected |
| B — hard cap, then eviction | first slice completes sign-in and issuance while never exceeding ten; second slice only improves at-capacity behavior | capacity returns generic unavailable until later improvement | Selected |
| C — infrastructure-only pre-slice | linkage, audit, or index changes without a session outcome | no independently useful transaction and no behavioral closure | Rejected |

## 8. Selected terminal outcome

**Outcome B — Split AuthDB-2B and freeze the exact hard-cap first sub-slice.**

G16N is **Closed** as planning/decomposition and exact-contract authority after
successful documentation delivery. The selected runtime candidate is
descriptive, unapproved, unimplemented, and not started. The eviction remainder
has no revision identity or final implementation phase number.

## 9. Selected first runtime candidate

The selected candidate is **Existing-Binding Sign-In and Repeat Application-
Session Issuance with a Hard Ten-Session Cap**. Starting from already completed
provider-neutral ID-token validation, one auth UoW calls one database function
that atomically:

- locks and validates one consumed-pending `sign_in` attempt;
- revalidates the exact issuer+subject binding and active owning user;
- collision-checks and updates the verified normalized-email snapshot and
  identity `last_seen_at`;
- counts the exact active-session predicate under one per-user session-set lock;
- inserts one fresh session only when the count is below ten;
- completes the attempt and appends the exact success audit set; or
- commits one bounded generic local failure with no identity/session mutation.

It performs no provider/network call, never issues a second session on exact
replay, never creates an account or identity, and never produces an eleventh
active session. It remains uncomposed and not hosted-traffic-ready.

## 10. Future revision identity and graph

```text
revision: g16n0007
down_revision: g16l0006
branch_labels: None
depends_on: None
```

No file is created in G16N. Every future implementation of this selected
candidate must use `g16n0007`, independent of its later phase number.

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
→ g16l0006
→ g16n0007
```

The exact future inventory is seven revisions, six tables, 69 columns, 31
physical indexes, 25 policies, eight production functions, 24 auth-function-
owner ACL groups, six auth-runtime EXECUTE signatures, and unchanged 8/5/3/5/4
role/login/capability-membership/environment-membership/Engine-family counts.
The delta is four columns, one index, zero policies, one function, three ACL
groups, one EXECUTE signature, and zero tables/roles/logins/memberships/Engine
families.

## 11. Exact selected boundary

`g16n0007` adds exactly:

- four nullable sign-in completion/replay columns on
  `gmi.oidc_authorization_attempts`;
- one partial active-session ordering index;
- three attempt failure categories;
- two audit event names and a sign-in extension of `session_issued`;
- one exact definer function;
- three auth-function-owner column ACL groups; and
- one provider-neutral request/result and gateway method plus private mapping
  and package-export deltas.

It adds no table, role, login, membership, pool, Session family, policy,
registration-control read, eviction update, revocation reason, provider call,
cryptography, route, Cookie, CSRF, or frontend artifact.

## 12. Existing-binding eligibility and intent

Only `intent = 'sign_in'` is eligible. `sign_up` remains owned by G16M and
`operator_step_up` remains future operator/MFA work. A consumed-pending attempt
has non-null `consumed_at`, null `completed_at`, and null `failed_at`; completion
time remains within the inclusive interval from `consumed_at` through
`consumed_at + INTERVAL '10 minutes'`.

Provider issuer is read from the locked attempt. Provider subject is a caller-
supplied value from completed provider-neutral validation. Pre-auth resolution is
only a routing hint: the function locks and rechecks issuer+subject, expected
external-identity ID, expected user ID, and ownership. An absent or mismatched
binding commits `identity_not_found` and returns generic unavailable. No email
lookup can create, link, reassign, merge, or recover an account. No invitation is
consulted.

Registration pause is not read. A lawful active existing binding may sign in
while registration is paused; pause continues to govern absent-binding G16M
activation only.

## 13. User role and lifecycle eligibility

The owning user must have `status = 'active'`. `disabled`,
`deletion_pending`, and `deleted` each commit `account_unavailable` with the same
generic outward result. Both `role = 'user'` and `role = 'operator_admin'` may
perform basic sign-in. An operator session produced here carries no step-up
evidence and cannot authorize later sensitive operator behavior.

The function does not update `users.updated_at`, status, role, or `deleted_at`;
does not cancel deletion; and performs no provider-lifecycle or operator
mutation.

## 14. Verified-email snapshot behavior

The caller supplies one already normalized, provider-validated current email
whose `email_verified` claim was exactly true before the UoW opened. PostgreSQL
does not normalize it. After identity, email, and user-session locks are held,
the function checks the unique non-null normalized-email owner. The stored
`email_verified` value is a prior snapshot, not an eligibility oracle; false is
lawfully replaced by the newly validated true value.

- Equal current email: success still executes the exact identity update below.
- Changed email with no other owner: success updates the snapshot.
- Null legacy snapshot with no other owner: success establishes the snapshot.
- Equal email owned by another identity: commit `normalized_email_conflict`,
  mutate no identity or session, and return generic unavailable.

The success update is exact:

```text
normalized_email = p_normalized_email
email_verified = true
last_seen_at = p_observed_at
```

If the stored identity `last_seen_at` is later than `p_observed_at`, the call
rolls back rather than moving time backward; otherwise even equal values execute
the exact update. Exact replay performs no update. The function never returns or
audits email, issuer, or subject and never changes `user_id` or creates a second
identity. Deleted-identity tombstones remain AuthDB-4 work.

## 15. Repeat application-session contract

The caller supplies a new session UUID and exact 32-byte token hash; raw token
material never enters PostgreSQL. Success inserts the G16M-compatible row:

```text
session_id = p_session_id
user_id = locked identity owner
session_token_hash = p_session_token_hash
created_at = p_observed_at
last_seen_at = p_observed_at
idle_expires_at = p_observed_at + INTERVAL '12 hours'
absolute_expires_at = p_observed_at + INTERVAL '30 days'
revoked_at = null
revocation_reason = null
rotation_counter = 0
safe_client_metadata = p_safe_client_metadata
```

Metadata uses the closed G16M shape and its 512-byte PostgreSQL-text boundary:
required `client_kind='browser'`; optional `browser_family` and
`operating_system_family` from the existing closed sets; no extra key or
non-string value. The function does not refresh, rotate, revoke, touch, adopt,
or extend any existing session and creates no Cookie.

An existing proposed session UUID or token hash detected under the session-
digest lock commits `session_issuance_conflict`. A final primary/unique race is
a generic SQLSTATE conflict and rolls back the whole call; retry requires the
still-pending attempt and fresh collision-free opaque inputs within its deadline.

## 16. Active-session predicate

The sole active predicate at observed time is:

```sql
revoked_at IS NULL
AND idle_expires_at > p_observed_at
AND absolute_expires_at > p_observed_at
```

Equality at either expiry is expired. Expired-but-unrevoked and revoked rows are
excluded and not rewritten. Rotation state does not affect activity. User
lifecycle is validated separately before this predicate. A row with
`created_at > p_observed_at` or `last_seen_at > p_observed_at` is malformed for
this transaction and produces rollback-only validation failure; it is never
silently excluded to create capacity.

The exact new index is:

```sql
CREATE INDEX ix_application_sessions_user_active_order
ON gmi.application_sessions (user_id, last_seen_at, created_at, session_id)
WHERE revoked_at IS NULL;
```

The locked owning-user row and per-user advisory lock jointly serialize the
count; the owning-user row is the database-enforced boundary even if a trusted
caller supplies a wrong advisory key. Index behavior is not a correctness
boundary. Constraints and the final insertion remain collision boundaries.

## 17. Ten-session maximum

The hard maximum is exactly ten active sessions per user and is not
configuration, BFF, or user preference.

```text
active count < 10 → insert exactly one session
active count >= 10 → insert no session and commit generic capacity failure
```

The function takes the per-user session-set lock before locking and counting all
active rows. Active rows are locked in
`last_seen_at ASC, created_at ASC, session_id ASC` order. This order is frozen
for concurrency and future compatibility; no victim is selected in this slice.
The final active count can increase only from 0–9 to 1–10.

## 18. Capacity-versus-eviction ownership

At count ten or greater the function commits `session_capacity_reached`, one
`login_failed` audit row, and the sign-in replay digest. It does not update the
identity, issue a session, expose the count, or evict/revoke/delete any row.
Exact replay returns the same generic unavailable projection without another
audit row.

Stable least-recently-seen eviction is deferred. A later separately approved
slice may replace capacity failure with exactly one automatic revocation using
the frozen `last_seen_at`, `created_at`, `session_id` ordering, a closed
revocation reason, and eviction audit. That remainder has no revision or phase
number here and may improve capacity UX only; it may not repair or weaken the
hard cap.

## 19. Attempt linkage strategy

**Option 2 — Add separate sign-in linkage** is selected. Existing G16M
`activation_*` columns, function behavior, replay, and historical meaning remain
unchanged. The appended columns are exact and ordered:

| Ordinal | Column | Type | Null |
| --- | --- | --- | --- |
| 22 | `sign_in_user_id` | `UUID` | yes |
| 23 | `sign_in_external_identity_id` | `UUID` | yes |
| 24 | `sign_in_session_id` | `UUID` | yes |
| 25 | `sign_in_replay_digest` | `BYTEA` | yes |

`ck_oidc_authorization_attempts_sign_in_replay_digest_32` requires null or
exactly 32 bytes. The old activation-linkage check is replaced by
`ck_oidc_authorization_attempts_completion_linkage`, which permits exactly one
of these shapes:

1. completed `sign_up`: all four activation fields non-null; all sign-in fields
   null;
2. completed `sign_in`: all four sign-in fields non-null; all activation fields
   null;
3. G16M local failure: only activation replay digest non-null;
4. selected sign-in local failure: only sign-in replay digest non-null; or
5. every other non-completed state: all eight fields null.

Shared categories `account_unavailable`, `normalized_email_conflict`, and
`session_issuance_conflict` use activation linkage only with `intent='sign_up'`
and sign-in linkage only with `intent='sign_in'`. Unique
`activation_intent_rejected`/`registration_paused`/`identity_conflict` and
`sign_in_intent_rejected`/`identity_not_found`/`session_capacity_reached`
remove every remaining ambiguity. No foreign key is added.

## 20. Durable exact replay

The replay-digest domain is exactly
`gmi.auth.sign-in-session-replay.v1`. Provider-neutral service code computes one
HMAC-SHA-256 digest over domain ASCII plus `0x00`, followed by each field below
as unsigned four-byte big-endian length and exact value bytes:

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
login-succeeded/session-issued/login-failed event UUIDs: 16 bytes each
correlation UUID: 16 bytes
active-session maximum: unsigned 4-byte big-endian integer 10
capacity mode: UTF-8 literal hard-cap-no-eviction-v1
```

The function treats the digest as opaque but verifies the durable attempt,
identity, user, session, email snapshot, two success audit rows, and exact return
projection before a successful replay. Same digest and identical inputs return
the stored result with `replayed=true`. Different digest, identifiers, observed
time, audit IDs, or durable state is a generic conflict. Replay never updates
identity `last_seen_at`, changes email, inserts a session, or appends audit.

One attempt can link to one session. AuthDB-1 cleanup may remove a successful
completed attempt after one hour and a committed local-failure attempt after 24
hours; after either removal there is no replay recovery from audit. The caller
must create and consume a new attempt.

## 21. Failure categories and safe outcomes

The current 13-value allowlist adds exactly three values, producing 16:

```text
sign_in_intent_rejected
identity_not_found
session_capacity_reached
```

The selected sign-in local-failure set is exactly six values:

```text
sign_in_intent_rejected
identity_not_found
account_unavailable
normalized_email_conflict
session_issuance_conflict
session_capacity_reached
```

Each commits `failed_at=p_observed_at`, its internal category, the sign-in replay
digest, and one `login_failed` event. The function returns only
`outcome='unavailable'`, null identifiers/timestamps, and the replay flag. It
does not reveal existence, role, lifecycle state, email ownership, session count,
or collision object.

Malformed text/bytes/time/metadata, late completion, unexpected catalog/data
state, divergent replay, random UUID race, token-hash race, and audit-ID conflict
are rollback-only validation or conflict errors. A rollback leaves the consumed
attempt pending and retriable with lawful inputs until the ten-minute completion
deadline; it never commits partial identity/session/audit state.

## 22. Security-audit events

Two event names are added: `login_succeeded` and `login_failed`.
`session_issued` is extended from `sign_up` to `sign_up|sign_in`; no
`repeat_session_issued`, `session_limit_reached`, or `session_evicted` event is
added.

| Event | Outcome/reason | Intent | Attempt/user/identity/session links | Caller event ID |
| --- | --- | --- | --- | --- |
| `login_succeeded` | `succeeded` / null | `sign_in` | all four non-null | `p_login_succeeded_event_id` |
| `session_issued` | `succeeded` / null | `sign_in` | attempt, user, session non-null; identity null | `p_session_issued_event_id` |
| `login_failed` | `rejected` / one selected failure | `sign_in` | attempt only; subject links null | `p_login_failed_event_id` |

Success inserts the first two rows; local failure inserts only the third. Exact
replay proves complete row equality. All three events require the caller's exact
non-null `p_correlation_id`. Subject-link columns intentionally remain without
foreign keys, so future account lifecycle can preserve audit independently of
account and attempt retention. Audit contains no email, issuer, subject, token/
hash, digest, metadata, IP, provider payload, or generic JSONB. Audit retention/
minimization remains AuthDB-4; FastAPI authentication traffic may not be composed
before that later boundary is accepted.

## 23. Function signature and result

The sole new function is exact:

```text
gmi.sign_in_existing_binding_and_issue_application_session(
    p_authorization_attempt_id UUID,
    p_provider_subject TEXT,
    p_normalized_email TEXT,
    p_identity_lock_key BIGINT,
    p_email_lock_key BIGINT,
    p_user_session_set_lock_key BIGINT,
    p_session_digest_lock_key BIGINT,
    p_expected_external_identity_id UUID,
    p_expected_user_id UUID,
    p_session_id UUID,
    p_session_token_hash BYTEA,
    p_sign_in_replay_digest BYTEA,
    p_safe_client_metadata JSONB,
    p_observed_at TIMESTAMPTZ,
    p_login_succeeded_event_id UUID,
    p_session_issued_event_id UUID,
    p_login_failed_event_id UUID,
    p_correlation_id UUID
)
RETURNS TABLE (
    outcome TEXT,
    authorization_attempt_id UUID,
    user_id UUID,
    external_identity_id UUID,
    session_id UUID,
    signed_in_at TIMESTAMPTZ,
    session_created_at TIMESTAMPTZ,
    idle_expires_at TIMESTAMPTZ,
    absolute_expires_at TIMESTAMPTZ,
    replayed BOOLEAN
)
```

It is `PL/pgSQL`, `VOLATILE`, `PARALLEL UNSAFE`, `STRICT`, `SECURITY DEFINER`,
non-LEAKPROOF, static SQL only, and fixes
`search_path = pg_catalog, gmi, pg_temp` with `pg_temp` last. It has no overload,
calls no other production function, and is the only transaction owner beneath
one explicit auth UoW. `PUBLIC EXECUTE` is revoked in the creation transaction;
sole EXECUTE grantee is `gmi_auth_runtime` without grant option.

First success returns `outcome='issued'`, all four IDs, `signed_in_at` and
`session_created_at` equal to `p_observed_at`, the stored expiry times, and
`replayed=false`. Exact success replay returns the same IDs/times with
`replayed=true`. First generic local failure returns `outcome='unavailable'`,
null for every ID/time, and `replayed=false`; its exact replay changes only
`replayed` to true. No capacity count, category, email value, or eviction
projection is returned.

## 24. Locking and concurrency

The exact acquisition order is:

1. authorization-attempt row by UUID `FOR UPDATE`;
2. caller identity advisory lock;
3. caller normalized-email advisory lock;
4. issuer+subject identity row and any distinct email-owner identity row by
   identity UUID order `FOR UPDATE`;
5. expected and owning user rows in UUID order `FOR UPDATE`;
6. caller per-user session-set advisory lock;
7. all active session rows in `last_seen_at`, `created_at`, `session_id` order
   `FOR UPDATE` and exact count;
8. caller session-digest advisory lock;
9. any proposed session-ID/token-hash rows in session UUID order `FOR UPDATE`;
10. the three caller event-ID advisory locks in signed-key order, followed by
    exact audit-row collision reads; and
11. identity update, session insert, attempt terminal update, and audit append.

The registration-control singleton is not read or locked.

Each caller advisory key is the signed big-endian interpretation of the first
eight bytes of HMAC-SHA-256 over domain ASCII, `0x00`, then length-prefixed
canonical value bytes. Domains and values are exact:

| Domain | Canonical value |
| --- | --- |
| `gmi.auth.lock.identity.v1` | issuer UTF-8 then subject UTF-8 |
| `gmi.auth.lock.normalized-email.v1` | normalized-email UTF-8 |
| `gmi.auth.lock.user-session-set.v1` | owning user UUID 16 bytes |
| `gmi.auth.lock.session-digest.v1` | session token hash 32 bytes |

Values at or above `2^63` subtract `2^64`. Locks are one-key, transaction scoped,
caller derived, and acquired in the listed domain order. Event locks use the
signed first eight network-order UUID bytes and sorted acquisition. A synthetic
64-bit collision adds serialization only; row values and primary/unique
constraints remain final boundaries.

Same-attempt calls serialize on the attempt. Same issuer+subject serializes on
identity; same email serializes on email; same user serializes capacity under the
session-set lock; same digest serializes before insertion. Same/random session ID
and event-ID races resolve at exact constraints after ordered reads. Every
unexpected failure rolls back identity, session, attempt, and audit together.

## 25. RLS policy matrix

Policy delta is zero; all 25 policies remain byte-for-byte named and semantically
unchanged. The existing auth-function-owner policies already cover:

| Table | Required commands |
| --- | --- |
| `users` | SELECT and lock-only UPDATE authority |
| `external_identities` | SELECT and UPDATE |
| `application_sessions` | SELECT, INSERT, and lock-only UPDATE authority |
| `oidc_authorization_attempts` | SELECT and UPDATE |
| `security_audit_events` | SELECT and INSERT |
| `authentication_control_state` | no access by the new function |

Only `gmi_auth_function_owner` appears in these auth-mutation policies.
`gmi_auth_runtime` and `PUBLIC` have no table policy, direct table grant, owner
path, or `BYPASSRLS`. Every table remains owned by `gmi_schema_owner` with FORCE
RLS; the function owner is not a table owner. Existing authenticated, pre-auth,
and operator request authority does not change.

## 26. Table/column/function grants

Current 21 auth-function-owner ACL groups remain. Exactly three groups are added:

| Object | Exact delta |
| --- | --- |
| `oidc_authorization_attempts` | SELECT on the four `sign_in_*` columns |
| `oidc_authorization_attempts` | UPDATE on the four `sign_in_*` columns; historical `completed_at` UPDATE remains |
| `external_identities` | UPDATE on `normalized_email`, `email_verified`; historical `last_seen_at` UPDATE remains |

The final verifier counts 24 exact object/privilege/column-set ACL groups. There
is no table `ALL`, grant option, account/session DELETE, audit UPDATE/DELETE,
control-state access, schema CREATE for a request role, or direct auth-runtime
table privilege. Current activation and four AuthDB-1 function grants remain
unchanged. Sole new runtime privilege is EXECUTE on the exact new signature,
making six auth-runtime EXECUTE signatures. `PUBLIC EXECUTE` remains absent.

## 27. Migration preconditions and upgrade order

Future `g16n0007` fails closed unless all of these are exact:

- one Alembic version row equal to `g16l0006`;
- six current tables, 65 columns, 30 indexes, 25 policies, and seven functions;
- exact owners, FORCE-RLS state, constraints, policies, ACLs, function metadata,
  signatures, bodies, and no overload;
- unchanged 8/5/3/5 role/login/membership counts and four Engine families;
- no direct auth-runtime table privilege or `PUBLIC EXECUTE`;
- current audit and attempt allowlists/linkage, with all new names, columns,
  index, function, categories, and events absent; and
- exact migration hashes through `g16l0006`, including the G16M hash in section
  2.

After acquiring ACCESS EXCLUSIVE locks on all six tables in lexical order, the
migration repeats catalog/data checks. It permits coherent historical G16M
success/local-failure rows, requires every completed attempt to be a valid
`sign_up` activation, rejects malformed linkage/audit, rejects any user with
more than ten sessions satisfying the active predicate at one transaction
timestamp, and rejects future-dated created/last-seen session state at that
timestamp. It performs no cleanup, normalization, merge, deletion, or rewrite.

Exact order is:

```text
begin as migration login and verify
→ SET LOCAL ROLE gmi_schema_owner
→ lock application_sessions, authentication_control_state,
  external_identities, oidc_authorization_attempts, security_audit_events,
  users in lexical order and repeat preconditions
→ add four sign-in columns and the active-order index
→ replace exact attempt failure/linkage constraints
→ replace exact audit name/reason/intent/attempt/subject-links constraints
→ grant three exact ACL groups
→ SET LOCAL ROLE gmi_auth_function_owner
→ create the exact sign-in/session function
→ revoke PUBLIC EXECUTE and grant exact auth-runtime EXECUTE
→ SET LOCAL ROLE gmi_schema_owner and verify 7/6/69/31/25/8 plus ACLs
→ SET LOCAL ROLE NONE and return for Alembic version update
```

No role/login DDL, policy DDL, data cleanup, `IF EXISTS`, `IF NOT EXISTS`,
`CASCADE`, superuser fallback, `REASSIGN OWNED`, or `DROP OWNED` is permitted.

## 28. Downgrade and data preservation

Option 1 — untouched-state-only — cannot distinguish a compatible repeat session
or email snapshot from a row created or updated by another lawful G16L actor; it
would either over-reject unrelated data or guess provenance. Option 2 — preserve
compatible rows while rejecting every unrepresentable G16N marker — is selected.
Down revision `g16l0006` can legally represent repeat application-session rows
and updated identity `normalized_email`, `email_verified`, and `last_seen_at`;
downgrade preserves those values byte-for-byte and never tries to infer or
reverse their origin.

Downgrade rejects while any incompatible G16N state exists:

- any non-null `sign_in_*` field;
- any of the three new failure categories;
- any `login_succeeded` or `login_failed` audit row;
- any `session_issued` row with `intent='sign_in'`; or
- any external dependency on the new function, columns, index, or constraints.

No row, event, email update, or session is deleted, rewritten, archived, or
rolled back to make downgrade pass. Audit cleanup is not implemented here; while
incompatible audit remains, downgrade correctly rejects.

Downgrade verifies exact `g16n0007`, takes the same six ACCESS EXCLUSIVE locks in
lexical order, and evaluates guards through the auth-function-owner RLS path. It
then revokes new EXECUTE, drops the exact function with `RESTRICT`, revokes the
three ACL groups, drops the active-order index with `RESTRICT`, restores exact
G16L audit and attempt constraints/allowlists, drops the four sign-in columns
with `RESTRICT`, verifies exact 6/65/30/25/7 `g16l0006`, resets role, and returns
for the version update. Any guard, dependency, owner, ACL, or catalog mismatch
rolls back all DDL and grants. Re-upgrade must reproduce the exact future head.

## 29. Future provider-neutral Python surface

Future code adds exact frozen, slotted records
`ExistingBindingSignInSessionRequest` and
`ExistingBindingSignInSessionResult` in `storage/auth.py`, the exact outcome type
`ExistingBindingSignInSessionOutcome = Literal["issued", "unavailable"]`, plus one
`AuthPersistenceGateway.sign_in_existing_binding_and_issue_application_session`
method. Request field order exactly matches the 18 function arguments in section
23; result field order exactly matches its ten return fields.

`PostgresqlAuthPersistenceGateway` adds one fully qualified static statement,
exact typed binds/columns, one-row enforcement, and strict outcome/key/type
validation. Private mappings add the four attempt columns, replacement
constraints, active-order index, and audit allowlist changes. PostgreSQL package
exports add only the two records, the outcome type, and
`EXISTING_BINDING_SIGN_IN_FAILURE_CATEGORIES`; the existing
`OIDC_AUTHORIZATION_FAILURE_CATEGORIES` expands from 13 to 16. Existing row,
gateway, and UoW exports remain source compatible.

Records require aware UTC timestamps; defensively copy opaque bytes and metadata;
reject booleans as integers, nonfinite values, extra metadata keys, wrong row
shape, and unknown outcomes; and suppress subject, email, hashes, replay digest,
lock keys, metadata, and private UUIDs from `repr`. The existing five gateway
methods remain source compatible. The UoW stays function-only and exposes no
Session, ORM row, provider SDK, crypto, FastAPI, or arbitrary SQL.

## 30. Real PostgreSQL verifier matrix

Future implementation requires PostgreSQL 18.6, exact major-18 acceptance, and
mandatory skips zero. It must prove:

- root `g16b0001`, head `g16n0007`, seven revisions, six tables, 69 columns, 31
  indexes, 25 policies, eight functions, 24 ACL groups, six auth EXECUTEs, and
  preserved 8/5/3/5/4 role/login/membership/Engine counts;
- exact owners, FORCE RLS, constraints, index, policies, grants, function
  metadata/body/signature, no overload, no `PUBLIC EXECUTE`, no direct auth-
  runtime table access, and search-path poisoning resistance;
- existing-binding success for ordinary and operator users; active-only
  eligibility; disabled/deletion-pending/deleted, absent/mismatched binding,
  `sign_up`, and `operator_step_up` rejection; registration-paused sign-in
  success; unchanged, changed, null, and colliding email snapshots; and exact
  identity `last_seen_at` update;
- one repeat session, 12-hour idle and 30-day absolute expiry, closed metadata,
  UUID/hash collision boundaries, exact success/local-failure replay, divergent
  replay, and no second session on retry;
- same attempt, identity, email, user-session set, session digest, session ID,
  event ID, and synthetic advisory-collision concurrency;
- the sole active predicate, equality-at-expiry, future-dated-state rejection,
  stable active-row lock order, count 0/9/10/>10 behavior, no eleventh active
  session, generic capacity result, and zero eviction/revocation/update;
- exact two-row success and one-row failure audit, safe output, all-or-none
  rollback, and no provider/network call;
- preserve-compatible downgrade success, every incompatible-state and external-
  dependency rejection, row preservation, transaction rollback, re-upgrade, and
  the full historical lifecycle; and
- complete task row/object/role/Engine/database/listener cleanup with
  `mandatory_skips=0`.

SQLite, mocks, static SQL, or G16M historical output cannot replace this future
gate.

## 31. Privacy and safe output

Functions, records, errors, verifier summaries, logs, and reports expose no
issuer, subject, normalized email, token/hash, replay digest, advisory key,
metadata, UUID fixture, SQL, database URL, credential, role suffix, host, port,
PID, container, or private path. Success exposes only the bounded result in
section 23; every expected failure is generic unavailable. Audit is explicit-
column, closed-name, and free of provider payload or generic metadata.

## 32. AuthDB-3/4 and service/BFF exclusions

AuthDB-3 retains touch, five-minute coalescing, rotation, logout/revoke current,
list own, revoke one other own, revoke all own, and lifecycle audit. AuthDB-4
retains provider receipts/events, deleted-identity tombstones, deletion/export,
account-status mutation, `set_registration_enabled`, operator MFA mutation,
audit retention/minimization, and any separately selected rate-limit or email-
attempt persistence.

Provider-neutral services retain HMAC/lock/replay derivation, email
normalization, state/nonce/PKCE, AES-GCM, raw session-token generation and token/
CSRF codecs. Auth0 retains discovery, JWKS, code exchange, ID-token validation,
and verified-email interpretation. FastAPI BFF retains routes, Cookies, CSRF,
middleware, concrete credentials, and composition. React retains account/session
UX. None enters `g16n0007`.

## 33. Current-application and roadmap preservation

Current head remains `g16l0006`; the future graph is planning only. FastAPI
remains disconnected from PostgreSQL and filesystem-backed at exactly 30
operations/30 capabilities. No auth route, startup database connection, Cookie,
CSRF, Auth0 adapter, or React account UX exists.

Automatic Report History and Project Records PostgreSQL persistence, filesystem
inventory/stage/verify/activate migration, backup/restore/PITR, deployment, and
the conditional OpenCritic/IsThereAnyDeal/Gamalytic tracks retain G16A/G15
ownership. Gates 2–6 remain not started. Fixed v0.9 remains unchanged.

## 34. Verification boundary

G16N runs proportional documentation/static/Git verification only: exact
ten-path material allowlist; complete unstaged/staged diff; staged/worktree blob
equality; `git diff --check`; strict UTF-8 without BOM; LF/final newline/trailing
whitespace; heading/fence/table/inline-code/Mermaid consistency; relative links;
official-primary-source domains and 2026-08-30 retrieval date; current/historical
wording; G16M corrections; object/count/signature/linkage/capacity/policy/grant/
migration/downgrade/verifier arithmetic; AuthDB-2B/3/4 separation; no invitation;
no runtime-implemented claim; privacy/path/secret; and text/file-mode/binary/
rename/delete scope.

The independent consistency matrix proves one transaction owner; identical
attempt linkage across schema/function/replay/downgrade/verifier; one active
predicate and maximum; eviction excluded everywhere; 16 failure categories and
10 event names; exact 7/6/69/31/25/8 and 24/6 ACL/EXECUTE counts; one linear
future child; and unchanged current `g16l0006` plus filesystem 30/30.

Ruff, mypy, pytest, offline CLI, Alembic execution, PostgreSQL, Docker, frontend
typecheck/Vitest/build, WebExtension tests/build, browser/real Chrome/native
download, Auth0/OIDC/email, live game/source/model providers, penetration
testing, deployment, backup/restore/PITR, and Gate 2 are **OMITTED — NOT
PASSED**. Historical G16M results are closure evidence, not G16N execution.

## 35. Delivery

G16N uses direct fast-forward documentation delivery: one material commit on a
local-only feature branch, fast-forward into `main`, first `main`-only push,
native/direct/GitHub reconciliation, compact two-path status correction, second
`main`-only push, and final reconciliation. Material title is
`docs: freeze existing-binding session slice`; status title is
`docs: record Phase 6G-G16N push status`.

No feature branch is pushed. No PR, merge commit, force push, tag, Release,
asset, or repository-metadata action occurs. No implementation prompt is
generated. Delivery was authorized, but no executable tag or Release contract
was part of this slice.

## 36. Later G16O implementation relationship

[G16O](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements exactly the frozen hard-cap first sub-slice as linear child
`g16n0007`. G16N remains the Closed exact planning authority and its
decision-time planning-only and module-docstring drift records remain historical;
G16O records both docstring drifts as resolved. The implemented audit migration
order is aligned to the exact constraint list: name, reason, intent, attempt,
subject-links. Stable least-recently-seen eviction remains descriptive,
unapproved, unimplemented, not started, and without a revision or final phase
number. The current application remains filesystem-backed 30/30.

## 37. Later G16P planning relationship

[G16P](phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later closes the separately approved planning-only eviction decomposition. It
preserves G16N's decision-time hard-cap/eviction split and selects future
`g16p0008` as an in-place evolution of G16O's canonical sign-in signature rather
than a parallel function or AuthDB-3 deferral. The future contract freezes one
stable count-ten victim, `session_capacity_eviction`, `session_evicted`, neutral
terminal-event ownership, v1/v2 replay compatibility, zero policy delta, one ACL
group, exact downgrade guards, and PostgreSQL 18.6 acceptance. G16P creates no
migration or runtime, assigns no final implementation phase number, and leaves
current `g16n0007` plus the filesystem-backed 30/30 application unchanged.

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements G16P's exact in-place count-ten evolution at `g16p0008`.
G16N's decision-time hard-cap split and G16O historical behavior remain
authoritative for their time; G16Q changes only the later count-ten behavior.

## 38. Later G17Q Runtime-4 sign-in-caller relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later freezes new Runtime-4 calls to the current sign-in replay-v2 domain and
`stable-lrs-eviction-v1` capacity mode with active maximum ten. It preserves
this document's historical replay-v1 planning and does not rewrite it. G17Q
selects R1 so absent-binding sign-in still invokes the sign-in function with
fresh opaque expected IDs and receives generic `identity_not_found`; S1 keeps
existing-binding sign-up on the activation function. Future G17R owns keyed
locks/replay encoding and future G17S owns one exact function call. No
migration, gateway, UoW, function, or evidence changes here.

## 39. Later G17R sign-in replay-builder relationship

[G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later implements the pure `gmi.auth.sign-in-session-replay.v2` builder for new
Runtime-4 calls. It preserves this document's historical v1 behavior while
hardcoding maximum ten and `stable-lrs-eviction-v1`. After the v2 domain and NUL,
every raw canonical field receives exactly one unsigned four-byte big-endian
length; text, digest, and JSON are not double-prefixed. G17S later implements
the one-AuthDB-2-mutation caller.

## 40. Later G17S sign-in-caller implementation relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later implements one current sign-in call for every `sign_in` route. R1 absent
binding uses fresh opaque expected IDs; existing binding uses the validated
projection IDs. Both use sign-in replay v2, maximum ten, and
`stable-lrs-eviction-v1`. This later caller does not rewrite G16N's historical
sign-in-v1 or hard-cap decision-time behavior.
