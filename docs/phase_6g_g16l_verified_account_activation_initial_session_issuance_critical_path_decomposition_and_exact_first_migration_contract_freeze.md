# Phase 6G-G16L — Verified Account Activation and Initial Session Issuance Critical-Path Decomposition and Exact First-Migration Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16L is an explicitly approved docs-only and planning-only
authentication-database architecture, security, decomposition, and exact future-
migration contract freeze. It creates no migration, Python, SQL, verifier, test,
configuration, provider, BFF, React, or deployment runtime artifact. Successful
delivery closes G16L planning only; the selected runtime candidate remains
eligible only after separate explicit approval.

The exact starting GitHub `main` authority is commit
`867f82b25745e740569d1affe8b4b90cf2d52f8f`, title
`docs: record Phase 6G-G16K push status`, tree
`712363e8314fedde703eb6007fdc7629bb5ee62d`, with sole parent
`2419521b7a1fe2e2988cc233d45b8cc07578dbe4`. Native `FETCH_HEAD`, local
`main`, `origin/main`, direct remote `main`, and GitHub branch/commit reads
agreed; local `main` was 0 ahead and 0 behind, every accessible registered
worktree was clean, and no branch ownership, locked, or prunable conflict
existed. The fixed annotated v0.9 tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest GitHub
Release 370723421 remain unchanged.

Repository source, migrations, tests, and verifier are primary design evidence.
Mechanism research was retrieved on **2026-08-30** from primary authorities:

| Authority | Mechanism used |
| --- | --- |
| [PostgreSQL 18 advisory-lock functions](https://www.postgresql.org/docs/18/functions-admin.html) and [explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html) | transaction-scoped application locks and row-lock ordering |
| [PostgreSQL 18 `SELECT`](https://www.postgresql.org/docs/18/sql-select.html) and [`CREATE POLICY`](https://www.postgresql.org/docs/18/sql-createpolicy.html) | locking-clause privileges and RLS command coverage |
| [PostgreSQL 18 constraints](https://www.postgresql.org/docs/18/ddl-constraints.html) and [`CREATE INDEX`](https://www.postgresql.org/docs/18/sql-createindex.html) | unique constraints, null semantics, and final collision boundaries |
| [PostgreSQL 18 `CREATE FUNCTION`](https://www.postgresql.org/docs/18/sql-createfunction.html) | `SECURITY DEFINER`, safe `search_path`, strictness, and same-transaction `PUBLIC` revocation |
| [PostgreSQL 18 privileges](https://www.postgresql.org/docs/18/ddl-priv.html) and [`GRANT`](https://www.postgresql.org/docs/18/sql-grant.html) | exact schema, column, and function privileges |
| [PostgreSQL 18 dependency tracking](https://www.postgresql.org/docs/18/ddl-depend.html) | `RESTRICT` downgrade and dependency rejection |
| [PostgreSQL 18 JSON types](https://www.postgresql.org/docs/18/datatype-json.html) | `JSONB` object equality/storage behavior and closed metadata validation |
| [SQLAlchemy 2.0 Session transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) | one explicit auth UoW transaction |
| [Alembic operations](https://alembic.sqlalchemy.org/en/latest/ops.html) | future revision ordering and transactional DDL |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) | validated issuer/subject and verified-email input boundary |
| [OAuth 2.0 Security BCP / RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) | authorization transaction binding and provider/network separation |

Concrete names, schemas, counts, safe outcomes, key encodings, and retention
choices below are repository design decisions, not claims that PostgreSQL or an
external standard selects this product shape.

## 2. G16K closure review

**G16K closure verdict: Pass with non-blocking documentation alignment.**

The G16K material commit is exactly
`2419521b7a1fe2e2988cc233d45b8cc07578dbe4`, title
`feat: add OIDC attempt persistence foundation`, tree
`bbdd45c78500f7ff30d680d711e4ba692d1ab62b`, sole parent
`8a766be9a2d92bcea599f86a910a2e1d34864329`, with 30 changed paths,
5,064 additions, and 120 deletions. The status commit changes only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`, with 107 additions
and zero deletions.

The implementation and verifier agree on the linear `g16j0005` head, shared
five-table metadata, fourteen policies, six production functions, eight safe
capability roles, five login classes, three capability and five environment
membership edges, four pairwise-distinct Engine/Session families, and the
function-only auth gateway/UoW. FastAPI has no PostgreSQL auth composition; no
AuthDB-2 table or function exists; predecessor migration bytes are unchanged;
the application remains filesystem-backed at 30 operations/30 capabilities; and
fixed v0.9 authority agrees natively and through GitHub.

The only alignment need is clearly historical G16H/G16J decision-time wording
and diagrams that still describe AuthDB-1 as future before their explicit later-
G16K relationship sections. No production, migration, RLS, grant, role, or
current-authority contradiction was found. G16K remains **Closed**.

## 3. Relationship to G15 and G16A–G16K

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the Model H and selected-source authority. [G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the persistence, canonical-artifact, filesystem-migration, recovery, and
cutover authority. G16B–G16G and G16I–G16K retain their implemented or historical
boundaries; G16H retains Auth0/public-registration/Cookie/CSRF/lifecycle
architecture; G16J retains AuthDB-1 planning history; G16K remains the implemented
but uncomposed AuthDB-1 foundation.

G16L is the unique direct authority for splitting AuthDB-2, selecting the first
sub-slice, and freezing its exact future `g16l0006` contract. It supersedes only
G16J's broad descriptive AuthDB-2 grouping. It approves no implementation and
does not change current head or application composition.

## 4. Current `g16j0005` inventory

The current graph is exact:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
```

| Inventory | Current exact value |
| --- | --- |
| Revisions | 5 |
| Business tables | 5: `users`, `external_identities`, `application_sessions`, `oidc_authorization_attempts`, `security_audit_events` in `gmi` |
| Total mapped table columns | 51 |
| Physical indexes including primary/unique constraint indexes | 24 |
| RLS policies | 14 |
| Production functions | 6 |
| Capability roles / login classes | 8 / 5 |
| Capability / environment memberships | 3 / 5 |
| Engine/Session families | 4 |

The four AuthDB-1 functions are
`gmi.create_oidc_authorization_attempt`,
`gmi.consume_oidc_authorization_attempt`,
`gmi.record_oidc_authorization_attempt_failure`, and
`gmi.cleanup_oidc_authorization_attempts`; the two other production functions are
the existing pre-auth identity and session resolvers.

`gmi.authentication_control_state`,
`gmi.activate_verified_self_registered_account`, and
`gmi.issue_application_session` are absent. AuthDB-1 can set consume/failure
state but cannot update `completed_at` or create users, identities, or sessions.

## 5. Why direct implementation is not yet approved

This document resolves the database contract, but runtime delivery still needs a
separately approved migration/Python/test/verifier slice. It must prove real
PostgreSQL concurrency, RLS/ACL behavior, downgrade, and exact result validation.
No planning statement substitutes for that evidence. Auth0/provider validation,
HMAC inputs, raw session-token generation, and BFF Cookie mutation remain later
service/composition work, so even a future passing implementation is an
uncomposed foundation and is not traffic-ready.

## 6. Candidate A/B/C comparison

| Candidate | Coherence | Main risk | Decision |
| --- | --- | --- | --- |
| A — one complete AuthDB-2 | One broad label but two materially different transactions | combines first activation with existing-binding sign-in, repeat issuance, email refresh, ten-session maximum, eviction, and their concurrency/audit/downgrade matrices | Rejected as too broad |
| B — two bounded sub-slices | 2A closes absent-binding activation through its first session; 2B later owns existing-binding/repeat behavior | 2A cannot be composed for hosted traffic until 2B and later controls exist | Selected |
| C — infrastructure-only pre-slice | Easy schema review | creates no complete user story and leaves activation/session ownership unresolved | Rejected because a vertical 2A contract is feasible |

## 7. Selected terminal outcome

**Outcome B — Split AuthDB-2 and freeze the exact first sub-slice.**

G16L is **Closed** as planning/decomposition and exact-contract authority after
successful delivery. AuthDB-2A is only a descriptive runtime candidate and has
no final implementation phase number. AuthDB-2B remains descriptive, unapproved,
unimplemented, and without a revision identity.

## 8. Selected first runtime candidate

The selected first candidate is **AuthDB-2A — Verified Self-Registration
Activation and First Application Session**. It starts after provider-neutral
validation and atomically does exactly one of these:

- for one consumed-pending `sign_up` attempt with absent issuer+subject and an
  unused verified normalized email, create one active ordinary user, one external
  identity, one initial application session, complete the attempt, and append
  the exact success audit set; or
- commit one bounded local activation failure on the same attempt with no
  user/identity/session row.

The transaction contains no provider/network call, cannot leave a partial
user/identity/session set, requires no FastAPI/BFF to understand, remains
uncomposed, and is independently testable on PostgreSQL 18.6.

## 9. Future revision identity and graph

The first candidate's future identity is frozen as:

```text
revision: g16l0006
down_revision: g16j0005
branch_labels: None
depends_on: None
```

It is not the current head and no revision file exists in G16L. Future runtime
implementation must use `g16l0006` even if its delivery phase has another name.

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
→ g16l0006
```

The exact future inventory is six revisions, six business tables, 65 total
business-table columns, 30 physical indexes, 25 policies, seven production
functions, eight capability roles, five login classes, three capability
memberships, five environment memberships, and four Engine/Session families.
The delta is one table, fourteen columns, six physical indexes, eleven policies,
one function, zero roles/logins/memberships/Engine families.

## 10. Exact selected boundary

AuthDB-2A adds exactly:

- one seven-column `gmi.authentication_control_state` singleton table;
- four appended activation-linkage/replay columns on
  `gmi.oidc_authorization_attempts`;
- three appended object-ID columns on `gmi.security_audit_events`;
- two unique constraints and three lexical constraints on
  `gmi.external_identities`;
- three partial audit indexes; one control primary-key index; and two unique-
  constraint indexes, for six new physical indexes;
- eleven auth-function-owner policies;
- one function, `gmi.activate_verified_self_registered_account`; and
- the provider-neutral request/result, gateway method, private mappings, and
  package exports in section 26.

It does not add `gmi.issue_application_session`, account/session lifecycle,
operator mutation, provider/network logic, cryptography, routes, Cookie/CSRF,
React, report/project persistence, deployment, or another role/pool.

## 11. Registration-control contract

`gmi.authentication_control_state` has exactly these columns in order:

| Ordinal | Column | Type | Null | Contract |
| --- | --- | --- | --- | --- |
| 1 | `singleton_id` | `SMALLINT` | no | primary key and exactly `1` |
| 2 | `registration_enabled` | `BOOLEAN` | no | default `true`; activation read only |
| 3 | `version` | `BIGINT` | no | default `1`; at least `1` |
| 4 | `created_at` | `TIMESTAMPTZ` | no | finite migration seed time |
| 5 | `changed_at` | `TIMESTAMPTZ` | no | finite and not before creation |
| 6 | `changed_by` | `UUID` | yes | no foreign key; null in seed |
| 7 | `change_reason` | `TEXT` | yes | null in seed; otherwise trimmed, control-free, 1–120 UTF-8 bytes |

Exact constraints are `pk_authentication_control_state`,
`ck_authentication_control_state_singleton`,
`ck_authentication_control_state_version`,
`ck_authentication_control_state_time`, and
`ck_authentication_control_state_change`. The change constraint requires the
seed shape `(version=1, changed_by/reason null, created_at=changed_at)` or a
future changed shape `(version>1, changed_by/reason non-null)`.

The migration inserts exactly one row `(1, true, 1, T, T, null, null)` with one
transaction timestamp `T`; runtime never creates the seed. The table is owned by
`gmi_schema_owner`, ENABLE/FORCE RLS, and has only its primary-key index.
AuthDB-2A takes the fixed two-key transaction advisory lock
`pg_advisory_xact_lock(1196247297, 1)` before reading the row. A future
`set_registration_enabled` must take the same lock, but no such function or
operator mutation exists here.

## 12. External-identity and email invariants

Two nondeferrable unique constraints are added:

- `uq_external_identities_user_id UNIQUE (user_id)`, applying equally to
  ordinary and operator users; and
- `uq_external_identities_normalized_email` is a NULLS DISTINCT unique constraint
  on `normalized_email`; it allows multiple null legacy snapshots but at most one
  equal non-null normalized email.

The existing issuer+subject unique constraint remains the sole identity binding.
The exact new checks are `ck_external_identities_issuer_auth_lexical`,
`ck_external_identities_subject_auth_lexical`, and
`ck_external_identities_normalized_email_auth_lexical`. They require issuer to
be trimmed/control-free and 1–2048 UTF-8 bytes; subject to be trimmed/control-
free and 1–512 UTF-8 bytes; and normalized email to be trimmed/control-free,
3–320 UTF-8 bytes, contain exactly one `@`, have nonempty local/domain
components, and have a lowercase ASCII letters/digits/dot/hyphen domain without
leading/trailing dot or adjacent dots. Application
code remains responsible for G16H NFC/local-part case-fold and UTS-46/IDNA
normalization and must supply the already normalized value; PostgreSQL does not
implement Unicode normalization or infer equivalence.

Migration scans fail closed on any existing duplicate or lexical violation.
There is no cleanup, merge, winning row, rewrite, or email-based linking. First
activation writes `email_verified=true`, `created_at=last_seen_at=observed_at`.
AuthDB-2A never updates an existing email snapshot or `last_seen_at`; those
existing-binding responsibilities belong to 2B. A same subject with any email,
or the same email with another subject, fails generically. Absence of a deleted-
identity tombstone makes 2A uncomposed and not traffic-ready; it is an explicit
future AuthDB-4 seam, not an invitation to relink.

## 13. User creation contract

The caller supplies `p_user_id`; PostgreSQL supplies no UUID default. A successful
first activation inserts exactly:

```text
user_id = p_user_id
role = user
status = active
created_at = p_observed_at
updated_at = p_observed_at
deleted_at = null
```

Replay recovers the linked user ID and requires the same activation replay
digest. A divergent user ID is a generic conflict. An existing proposed user ID
is never returned, adopted, or linked. Self-registration can never create
`operator_admin`. It creates no organization, team, billing, workspace, report,
Project Record, or filesystem side effect.

## 14. Activation versus existing-sign-in ownership

`gmi.activate_verified_self_registered_account` is **absent-identity,
`sign_up`-only**. Pre-auth resolution is a routing hint, never mutation authority;
the function locks the attempt and rechecks issuer+subject, email, and user state.
`sign_up` against an existing active binding commits `identity_conflict`, not a
sign-in. The same binding owned by a disabled, deletion-pending, or deleted user
commits `account_unavailable`. `sign_in` or `operator_step_up` passed to the
activation function commits `activation_intent_rejected`.

`gmi.issue_application_session` is not created in `g16l0006`. AuthDB-2B will own
lawful existing issuer+subject binding, active-user revalidation, repeat sign-in,
email snapshot refresh/collision, and repeat session issuance. When registration
is paused, 2A rejects every absent-binding activation; future 2B may continue
active existing-binding sign-in only under its own frozen contract. There is no
invitation lookup and no email-based association.

## 15. Initial/repeat session contract

The caller supplies one `p_session_id` and one exact 32-byte
`p_session_token_hash`; no raw token enters PostgreSQL. On success the function
inserts exactly:

```text
user_id = p_user_id
created_at = last_seen_at = p_observed_at
idle_expires_at = p_observed_at + interval '12 hours'
absolute_expires_at = p_observed_at + interval '30 days'
revoked_at = null
revocation_reason = null
rotation_counter = 0
```

PostgreSQL derives both expiry values and requires finite `p_observed_at`.
`safe_client_metadata` is a JSONB object of at most 512 bytes in PostgreSQL text
form, with no extra keys: required `client_kind='browser'`; optional
`browser_family` in `chrome|edge|firefox|safari|other`; optional
`operating_system_family` in `windows|macos|linux|ios|android|other`. No version,
raw user agent, IP, geography, fingerprint, provider value, or arbitrary nesting
is accepted.

Exactly one first session is created. A session-ID/token-hash collision is a
generic persistence conflict unless detected before insert under the session
logical lock, in which case it commits the generic
`session_issuance_conflict` local failure. No Cookie is created. Repeat issuance
is excluded.

## 16. Active-session maximum and eviction ownership

AuthDB-2A creates a new user and therefore cannot exceed one session. It defines
no active-session maximum, eviction query, expired-row revocation, current-
session concept, or old-session update.

AuthDB-2B exclusively owns the future maximum of ten active sessions, the exact
active predicate, stable least-recently-seen ordering and UUID tie-breaker,
bounded pre-insert eviction, concurrent repeat issuance, and eviction audit.
Until 2B and later lifecycle/retention work exist, 2A must not be composed for
hosted traffic.

## 17. Authorization-attempt completion and durable replay

Four columns are appended to `gmi.oidc_authorization_attempts`, in this order:

| Ordinal | Column | Type | Null | Meaning |
| --- | --- | --- | --- | --- |
| 18 | `activation_user_id` | `UUID` | yes | successful linked user; no FK |
| 19 | `activation_external_identity_id` | `UUID` | yes | successful linked identity; no FK |
| 20 | `activation_session_id` | `UUID` | yes | successful linked first session; no FK |
| 21 | `activation_replay_digest` | `BYTEA` | yes | exact 32-byte caller-supplied opaque replay digest |

`ck_oidc_authorization_attempts_activation_replay_digest_32` enforces the byte
length. `ck_oidc_authorization_attempts_activation_linkage` requires all four
non-null for `completed_at`, only the replay digest non-null for one of the six
2A local failure categories, and all four null for every AuthDB-1 state/category.
No linkage column has a foreign key, so attempt cleanup/account lifecycle remain
independent.

Only a locked `consumed_pending` `sign_up` attempt may complete. On success,
`completed_at=p_observed_at`, the three object IDs and replay digest are written
in the same transaction as user/identity/session/audit rows. Observed time is
finite, at least `consumed_at`, and no later than `consumed_at + 10 minutes`;
provider/network work must already be complete before the UoW starts.

The caller derives `activation_replay_digest` outside PostgreSQL as HMAC-SHA-256
over domain `gmi.auth.activation-replay.v1`, a NUL separator, and a length-
delimited canonical encoding of every other function input, including lock keys,
closed JSON metadata, event IDs, and correlation ID. UUIDs use 16 network-order
bytes, text uses UTF-8 with unsigned 16-bit big-endian lengths, signed integers
use 64-bit two's-complement big-endian, timestamps use signed UTC Unix
microseconds, and JSON uses the exact closed keys in lexical order with no
whitespace. PostgreSQL treats the digest as opaque and only checks length/equality.

Exact success replay requires the same digest, linked rows, completion time, and
three success audit rows and returns the same projection with `replayed=true`.
Exact local-failure replay requires the same digest and failure audit row and
returns generic `unavailable` with `replayed=true`. Divergent replay is SQLSTATE
`23505`. One attempt can never issue a second session. Cleanup may remove the
attempt one hour after completion; after removal no replay projection exists and
a new validated OIDC attempt is required.

## 18. Local failure categories and safe outcomes

The attempt `failure_category` check expands from seven to exactly thirteen
values by adding:

```text
registration_paused
activation_intent_rejected
identity_conflict
normalized_email_conflict
account_unavailable
session_issuance_conflict
```

The activation function owns these six categories and writes `failed_at`, the
replay digest, and one `self_registration_failed` audit row atomically. It does
not alter the five categories accepted by
`record_oidc_authorization_attempt_failure`; existing AuthDB-1 behavior remains
compatible. A first local failure returns only `outcome=unavailable` and
`replayed=false`; exact failure replay returns the same generic outcome and
`replayed=true`. No category, issuer, subject, email, UUID, digest, row, constraint,
or SQL text is returned to a request caller.

Input/shape/time rejection uses safe SQLSTATE `23514`. Divergent replay, random
UUID/digest/event collision, or a uniqueness race uses safe SQLSTATE `23505` and
rolls back every 2A write; the attempt remains consumed-pending and may be retried
with lawful fresh collision inputs until existing 24-hour cleanup. Expected local
business failures commit their terminal attempt/audit but no account/session row.
Unexpected exceptions roll back all mutation and audit together.

## 19. Security-audit schema/event expansion

Three nullable UUID columns are appended to `gmi.security_audit_events`, in
order: `subject_user_id`, `external_identity_id`, and
`application_session_id`. They have no foreign keys. Existing AuthDB-1 rows keep
all three null. Three partial indexes are added:

```text
ix_security_audit_events_subject_user
    (subject_user_id, occurred_at, security_audit_event_id)
ix_security_audit_events_external_identity
    (external_identity_id, occurred_at, security_audit_event_id)
ix_security_audit_events_application_session
    (application_session_id, occurred_at, security_audit_event_id)
```

The four exact new event names are:

| Event | Outcome | Reason | Required object columns |
| --- | --- | --- | --- |
| `self_registration_completed` | `succeeded` | null | attempt, `sign_up`, user, identity, session, correlation |
| `account_activated` | `succeeded` | null | attempt, `sign_up`, user, identity; session null |
| `session_issued` | `succeeded` | null | attempt, `sign_up`, user, session; identity null |
| `self_registration_failed` | `rejected` | one exact 2A local category | attempt, `sign_up`; all three object columns null |

Existing four event names and combinations remain valid. Rebuilt checks keep
provider alias exactly `auth0`, add `succeeded` to the outcome allowlist, enforce
the exact event/reason/intent/attempt/object matrix, and permit no email, issuer,
subject, token, digest, metadata, provider payload, IP, or free JSON. Caller owns
all event UUIDs. Event-ID advisory locks and primary-key uniqueness define replay
and collision. AuthDB-2A adds no audit purge; composed authentication may not
accept traffic until later work owns exact audit retention/minimization.

The exact rebuilt constraints are `ck_security_audit_events_name`,
`ck_security_audit_events_outcome`, `ck_security_audit_events_reason`,
`ck_security_audit_events_intent`, and `ck_security_audit_events_attempt`; the
exact new object-presence constraint is
`ck_security_audit_events_subject_links`. The attempt failure allowlist rebuilds
only `ck_oidc_authorization_attempts_failure_category`; other G16J attempt checks
remain unchanged.

## 20. RLS policy matrix

Existing fourteen policies remain exact. Eleven PERMISSIVE policies are added,
all only for `gmi_auth_function_owner`:

| Policy | Table | Command | `USING` | `WITH CHECK` |
| --- | --- | --- | --- | --- |
| `rls_users_auth_function_select` | `users` | SELECT | `true` | n/a |
| `rls_users_auth_function_insert` | `users` | INSERT | n/a | `true` |
| `rls_users_auth_function_update` | `users` | UPDATE | `true` | `true` |
| `rls_external_identities_auth_function_select` | `external_identities` | SELECT | `true` | n/a |
| `rls_external_identities_auth_function_insert` | `external_identities` | INSERT | n/a | `true` |
| `rls_external_identities_auth_function_update` | `external_identities` | UPDATE | `true` | `true` |
| `rls_application_sessions_auth_function_select` | `application_sessions` | SELECT | `true` | n/a |
| `rls_application_sessions_auth_function_insert` | `application_sessions` | INSERT | n/a | `true` |
| `rls_application_sessions_auth_function_update` | `application_sessions` | UPDATE | `true` | `true` |
| `rls_authentication_control_state_auth_function_select` | `authentication_control_state` | SELECT | `true` | n/a |
| `rls_authentication_control_state_auth_function_update` | `authentication_control_state` | UPDATE | `true` | `true` |

The four UPDATE policies and one-column UPDATE grants exist only because
PostgreSQL applies UPDATE policy/privilege requirements to `SELECT FOR UPDATE`/
`FOR SHARE`; the activation body performs no UPDATE on users, identities,
sessions, or control state. It updates only the already-authorized attempt
columns. The function also uses the existing attempt SELECT/UPDATE and audit
SELECT/INSERT policies. No policy names `gmi_auth_runtime`, `PUBLIC`, another
request role, or a public identity. Every affected table remains FORCE RLS and
owned by `gmi_schema_owner`; the function owner is not a table owner and has no
`BYPASSRLS`.

## 21. Table/column/function grants

`gmi_auth_runtime` retains schema USAGE and receives EXECUTE on the one new exact
signature only. It receives no table/column privilege, schema CREATE, grant
option, or owner SET path. `PUBLIC EXECUTE` is absent.

The current six auth-function-owner table/column ACL entries remain. Exactly
fifteen entries are added, making 21 such entries at future head:

| Object | New exact grants to `gmi_auth_function_owner` |
| --- | --- |
| `oidc_authorization_attempts` | SELECT on four appended columns; UPDATE on `completed_at` plus the four appended columns |
| `security_audit_events` | SELECT and INSERT on the three appended columns |
| `users` | SELECT and INSERT on all six columns; UPDATE only `updated_at` for row locking |
| `external_identities` | SELECT and INSERT on all eight columns; UPDATE only `last_seen_at` for row locking |
| `application_sessions` | SELECT and INSERT on all eleven columns; UPDATE only `last_seen_at` for row locking |
| `authentication_control_state` | SELECT on all seven columns; UPDATE only `version` for row locking |

There is no account/session DELETE, audit UPDATE/DELETE, control-state mutation
statement, broad table `ALL`, sequence privilege, or grant option. Existing
AuthDB-1 signatures and EXECUTE grants are unchanged. Future function count is
seven and future auth-runtime EXECUTE signature count is five.

## 22. Function signatures and hardening

The only new production signature is exact:

```text
gmi.activate_verified_self_registered_account(
    p_authorization_attempt_id UUID,
    p_provider_subject TEXT,
    p_normalized_email TEXT,
    p_identity_lock_key BIGINT,
    p_email_lock_key BIGINT,
    p_session_lock_key BIGINT,
    p_user_id UUID,
    p_external_identity_id UUID,
    p_session_id UUID,
    p_session_token_hash BYTEA,
    p_activation_replay_digest BYTEA,
    p_safe_client_metadata JSONB,
    p_observed_at TIMESTAMPTZ,
    p_self_registration_completed_event_id UUID,
    p_account_activated_event_id UUID,
    p_session_issued_event_id UUID,
    p_self_registration_failed_event_id UUID,
    p_correlation_id UUID
)
RETURNS TABLE (
    outcome TEXT,
    authorization_attempt_id UUID,
    user_id UUID,
    external_identity_id UUID,
    session_id UUID,
    activated_at TIMESTAMPTZ,
    session_created_at TIMESTAMPTZ,
    idle_expires_at TIMESTAMPTZ,
    absolute_expires_at TIMESTAMPTZ,
    replayed BOOLEAN
)
```

The function is `STRICT`; every argument is non-null. `activated` returns all
IDs/times and replay state. `unavailable` returns null for every ID/time;
`replayed` is false on first local failure and true only on exact failure replay.
There is no eviction count because repeat issuance is excluded.

It is static PL/pgSQL, `VOLATILE`, `PARALLEL UNSAFE`, `SECURITY DEFINER`, non-
LEAKPROOF, and fixes `search_path = pg_catalog, gmi, pg_temp` with `pg_temp` last.
All application objects/operators are safely qualified, there is no dynamic SQL
or overload, and creation/revocation/grant occur in one transaction. The owner is
`gmi_auth_function_owner`; sole EXECUTE grantee is `gmi_auth_runtime` without
grant option. `gmi.issue_application_session` remains absent.

## 23. Locking and concurrency

The function's exact acquisition order is:

1. attempt row by UUID `FOR UPDATE`;
2. fixed two-key transaction advisory lock `(1196247297, 1)`, then the control
   singleton `FOR SHARE` and exact enabled/version read;
3. caller-supplied identity one-key transaction advisory lock;
4. caller-supplied normalized-email one-key transaction advisory lock;
5. existing issuer+subject identity row `FOR UPDATE`, if present;
6. existing normalized-email identity row `FOR UPDATE`, if distinct/present;
7. existing owning/proposed user rows ordered by UUID `FOR UPDATE`, if present;
8. caller-supplied session-digest one-key advisory lock, then existing session
   ID/digest rows ordered by session UUID `FOR UPDATE`, if present;
9. the four event-ID advisory locks, using the signed first eight network-order
   UUID bytes, sorted ascending; then plain audit-row equality reads; and
10. inserts, attempt terminal update, and audit append.

Each logical lock key is the signed big-endian interpretation of the first eight
bytes of HMAC-SHA-256. Domains are exactly
`gmi.auth.lock.identity.v1`, `gmi.auth.lock.normalized-email.v1`, and
`gmi.auth.lock.session-digest.v1`, followed by NUL and the same length-delimited
canonical UTF-8/byte value used by the function. Values at or above `2^63` are
represented by subtracting `2^64`. The provider-neutral caller derives keys;
PostgreSQL does not call `hashtext`/`hashtextextended`. Stability therefore does
not depend on a PostgreSQL upgrade. A 64-bit advisory collision only adds
serialization; issuer+subject, normalized-email, user, session-ID/token-hash,
and audit-ID constraints remain final correctness boundaries. The two-key control
lock space does not overlap the one-key space.

Concurrent same-subject activations serialize on identity; same-email/different-
subject activations serialize on email; same-subject/different-email returns
identity conflict; same-attempt calls serialize on the attempt row; concurrent
session digest issuance serializes before the unique boundary. Registration
pause either owns the fixed lock first and is observed, or waits until an already-
locked activation commits. Audit/session/random-ID collisions are generic and
never leak the object. Any unexpected error rolls back user, identity, session,
attempt completion, and all audit rows together.

## 24. Migration preconditions and upgrade order

Future `g16l0006` fails closed unless all are exact: one version row
`g16j0005`; the five current tables/51 columns/24 indexes; fourteen policies;
six functions with exact owner/signature/body configuration/ACL; five FORCE-RLS
schema-owner tables; eight safe capability roles; five safe logins; exact 3/5
memberships and SET paths; exact schema/database/version-table grants; no new
object/name/signature/overload/dependency; and no catalog drift.

It verifies these SHA-256 migration bytes:

```text
g16b0001 980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a
g16c0002 c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804
g16g0003 27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8
g16i0004 f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7
g16j0005 f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f
```

After acquiring ACCESS EXCLUSIVE locks on the five tables in lexical name order,
it repeats the data/catalog checks: no non-null `completed_at`; no duplicate
identity user or non-null normalized email; all existing identity lexical values
pass the new checks; current audit rows match AuthDB-1; all appended columns,
new events/categories, control table, indexes, policies, constraints, and function
are absent.

Exact upgrade order is:

```text
begin as migration login and verify
→ SET LOCAL ROLE gmi_schema_owner
→ lock current tables and repeat data/catalog preconditions
→ create and seed authentication_control_state
→ add identity constraints, attempt/audit columns and constraints, audit indexes
→ replace only the exact audit and attempt allowlist/linkage constraints
→ grant exact columns
→ ENABLE/FORCE RLS on control and create eleven policies
→ SET LOCAL ROLE gmi_auth_function_owner
→ create activate_verified_self_registered_account
→ revoke PUBLIC EXECUTE and grant exact auth-runtime EXECUTE
→ SET LOCAL ROLE gmi_schema_owner and verify 6/65/30/25/7 inventory and ACLs
→ SET LOCAL ROLE NONE and return for Alembic version update
```

The migration creates/alters no login role, credential, environment membership,
or Engine. It performs no normalization, merge, cleanup, deletion, email rewrite,
`IF EXISTS`, `IF NOT EXISTS`, `CASCADE`, `REASSIGN OWNED`, `DROP OWNED`, or
superuser fallback. Any failure rolls back the entire revision.

## 25. Downgrade and data preservation

Option 2 is selected: downgrade is allowed only for an exact untouched control
seed, null activation columns, no completed attempt, no 2A failure category, no
2A event, and null new audit object columns. This is the only lossless path to
`g16j0005`. Any successful activation or committed local activation failure
rejects downgrade; data is never deleted, rewritten, archived, or silently lost.

Users, external identities, sessions, AuthDB-1 attempt/audit rows, and all
AuthDB-1 terminal state are preserved. Unique constraints may be removed without
changing qualifying rows. The untouched migration-owned control seed is the only
row dropped; re-upgrade creates a fresh exact enabled/version-1 seed and never
claims to preserve its non-business timestamp. A changed version/value/actor/
reason rejects downgrade.

Downgrade starts from exact `g16l0006`, validates head, and locks all six tables
in lexical name order ACCESS EXCLUSIVE. Through the auth-function-owner RLS path
it performs the state guards and verifies no external dependency. It then
revokes the new EXECUTE, drops the exact function with `RESTRICT`, revokes the
fifteen new ACL entries, drops eleven policies, drops the exact new/rebuilt audit
and attempt constraints, recreates the exact G16J audit/attempt constraints,
drops the three audit indexes and seven appended columns with `RESTRICT`, drops
the two unique and three lexical identity constraints with `RESTRICT`, and drops
the control table with `RESTRICT`. It verifies exact
`g16j0005`, resets role, and returns for the version update. Any guard, dependency,
owner, ACL, or catalog mismatch rolls back the transaction. Re-upgrade must pass
the same preconditions and recreate the exact future head.

## 26. Future Python surface

The first runtime candidate adds exact provider-neutral records
`VerifiedSelfRegistrationActivationRequest` and
`VerifiedSelfRegistrationActivationResult` in `storage/auth.py` and one
`AuthPersistenceGateway.activate_verified_self_registered_account(...)` method.
`PostgresqlAuthPersistenceGateway` adds one fully qualified, statically bound
statement with exact ordered arguments/returns and one-row/key/type validation.
`PostgresqlAuthPersistenceUnitOfWork` remains the same function-only transaction
owner and exposes no Session, ORM row, repository, or arbitrary SQL.

Private mapping deltas are one `AuthenticationControlStateRow`, four appended
attempt fields, three appended audit fields/indexes/checks, and the external-
identity constraints. PostgreSQL package exports add only the safe records,
constants, mapping, and existing gateway/UoW surface. Current four AuthDB-1
methods remain source/behavior compatible.

Records normalize aware timestamps to UTC; defensively copy bytes and JSON;
reject booleans as integers, nonfinite numbers, extra metadata keys, wrong row
shape, and unknown outcomes; and suppress subject, email, token hash, replay
digest, lock keys, and metadata from `repr`. There is no provider SDK, crypto,
FastAPI, Cookie, or Session exposure.

## 27. Real PostgreSQL verification matrix

Future implementation requires PostgreSQL 18.6, a major-18 gate, and mandatory
skips zero. It must prove:

- root `g16b0001`, head `g16l0006`, six revisions, six tables, 65 columns, 30
  physical indexes, 25 policies, seven functions, and preserved 8/5/3/5/4
  role/login/membership/Engine counts;
- exact owners, columns, constraints, indexes, policies, ACLs, function metadata,
  no overload, no `PUBLIC EXECUTE`, FORCE-RLS traversal, and search-path poisoning
  resistance;
- four distinct Engine families, function-only auth runtime, and every direct
  auth-runtime table operation rejected;
- enabled/paused control, first activation, exact success/failure replay,
  divergent replay, exact attempt completion, three-row atomic creation, four
  new success/failure event rules, and rollback all-or-none;
- same-subject, same-email, different-binding, same-attempt, session digest,
  UUID, event-ID, registration-pause, and advisory-collision concurrency;
- active success only, with disabled/deletion-pending/deleted existing binding
  generic; absent `sign_in` and excluded `operator_step_up` generic;
- no existing-binding session issuance, repeat issuance, maximum/eviction, or
  provider/network call in the transaction;
- exact downgrade success on untouched state; rejection with every activation,
  local failure, control mutation, new audit/linkage value, or external
  dependency; row preservation, transactional rollback, and re-upgrade;
- complete historical base/head lifecycle, predecessor hashes, safe output,
  Session/Engine/role/database/listener cleanup, and `mandatory_skips=0`.

SQLite, mocks, static SQL, or historical G16K output cannot replace this gate.

## 28. Privacy and safe output

Database functions, records, exceptions, logs, verifier summaries, and final
reports expose no issuer, subject, normalized email, session token/hash, replay
digest, advisory key, safe metadata, UUID fixture, row, constraint detail, SQL,
database URL, credential, concrete login, host, port, PID, container, or private
path. Success results are the bounded function table in section 22; failures map
to generic unavailable/validation/conflict classes. Audit contains only explicit
safe UUID relationships and closed names/outcomes/reasons.

## 29. AuthDB-2 remainder and AuthDB-3/4 exclusions

AuthDB-2B remains descriptive and unapproved: **Existing-Binding Sign-In and
Repeat Application-Session Issuance**. It owns lawful issuer+subject sign-in,
active-user checks, verified-email snapshot update/collision, `last_seen_at`, a
new `gmi.issue_application_session`, ten-session maximum, active predicate,
least-recently-seen eviction, repeat-session audit, and concurrent issuance. It
has no revision identity here.

AuthDB-3 retains touch, rotation, logout/revoke current, list own, revoke one
other own, revoke all own, and lifecycle audit. AuthDB-4 retains provider event
receipts, tombstones, deletion/export, finalization, account status,
`set_registration_enabled`, operator MFA mutation, audit retention/minimization,
and any separately selected rate-limit/email-attempt persistence. No first-slice
function or table silently absorbs those responsibilities.

## 30. Provider-neutral/Auth0/BFF sequencing

Required sequencing is AuthDB-2A implementation → AuthDB-2B → AuthDB-3 →
AuthDB-4 → provider-neutral auth/session services → Auth0 adapter → FastAPI BFF
composition → React account experience → hosted acceptance. Each arrow needs
separate approval.

Provider-neutral services own lock/replay HMAC derivation, state/nonce/PKCE,
AES-GCM open/seal, email normalization, raw session-token generation and HMAC,
CSRF/session codecs. Auth0 owns discovery, JWKS, code exchange, ID-token issuer/
audience/azp/nonce/email-verified validation. BFF owns routes, Cookies,
middleware, UoW sequencing, concrete credentials, and network lifecycle. No
provider/network call occurs while an auth UoW is open.

## 31. Current-application preservation

Current head remains `g16j0005`. FastAPI imports no PostgreSQL composition,
opens no database connection or migration at startup, has no auth route, creates
no user/session, and sets no Cookie/CSRF. The shipped application remains the
filesystem-backed 30-operation/30-capability local product. G16L changes no
operation, health capability, schema runtime, dependency, provider, report,
frontend, or extension artifact.

## 32. Gate/source/persistence roadmap preservation

Automatic Report History and Project Records PostgreSQL persistence, filesystem
inventory/stage/verify/activate migration, backup/restore/PITR, and deployment
retain G16A ownership. OpenCritic, IsThereAnyDeal, and Gamalytic remain conditional
G15 source tracks with separate gates. Gates 2–6 remain not started. Fixed v0.9
remains unchanged.

## 33. Verification boundary

G16L runs only proportional documentation/static/Git gates: exact nine-path
material allowlist; complete unstaged/staged diff review; staged/worktree blob
equality; `git diff --check`; strict UTF-8 without BOM; LF/final newline/trailing
whitespace; heading/fence/table/inline-code/Mermaid consistency; relative links;
official-primary-source domains and 2026-08-30 retrieval date; current/historical
wording; object/count/signature/policy/grant/migration/downgrade/verifier
arithmetic; AuthDB-2A/2B/3/4 separation; invitation absence; no implemented
runtime wording; privacy/path/secret; and text/file-mode/binary scope.

Ruff, mypy, pytest, offline CLI, Alembic execution, PostgreSQL, Docker, frontend,
WebExtension, browser/real Chrome/native download, Auth0/OIDC/email, live game/
source/model providers, penetration testing, deployment, backup/restore/PITR,
and Gate 2 are **OMITTED — NOT PASSED**. Historical G16K results are closure
evidence, not G16L execution.

## 34. Delivery

G16L uses direct fast-forward documentation delivery: one material commit on a
local-only feature branch, fast-forward into `main`, one `main`-only push,
native/direct/GitHub reconciliation, one compact two-path status correction, a
second `main`-only push, and final reconciliation. The material title is
`docs: freeze verified activation database slice`; the status title is
`docs: record Phase 6G-G16L push status`.

No feature branch is pushed. No PR, merge commit, force push, tag, Release,
asset, or repository-metadata action occurs. No implementation prompt is
generated. Delivery was authorized, but no executable tag or Release contract
was part of this slice.

## 35. Later G16M implementation relationship

[G16M](phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
later implements this document's exact AuthDB-2A contract at the frozen
`g16l0006` identity. G16L remains Closed planning/decomposition authority and its
decision-time planning-only statements remain historical. G16M remains an
uncomposed database/persistence foundation: the current application stays
filesystem-backed 30/30, while existing-binding sign-in, repeat issuance, the
ten-session maximum, eviction, and all AuthDB-2B runtime remain descriptive,
unapproved, unimplemented, and without a final phase number.

## 36. Later G16N AuthDB-2B refinement

[G16N](phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later selects Outcome B for G16L's descriptive second sub-slice. Future linear
child `g16n0007` is frozen for existing-binding sign-in, repeat application-
session issuance, and a hard maximum of ten active sessions without eviction.
Eviction remains a separate descriptive, unapproved follow-on without a revision
or final phase number. G16L's decision-time planning statements remain historical;
G16N creates no runtime, and current head remains implemented `g16l0006`.

## 37. Later G16O AuthDB-2B implementation

[G16O](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements exactly G16N's hard-cap first sub-slice as linear child
`g16n0007`. G16L remains the Closed AuthDB-2A planning authority and G16M's
`g16l0006` evidence remains historical and unchanged. The resulting foundation
is still uncomposed: the current application remains filesystem-backed 30/30,
and stable least-recently-seen eviction remains unapproved and unimplemented.

## 38. Later G16Q eviction implementation

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements the frozen count-ten evolution at `g16p0008`. G16L's AuthDB-2A
planning and G16M evidence remain historical and unchanged; the foundation is
still uncomposed and the application remains filesystem-backed 30/30.

## 39. Later G17Q Runtime-4 activation-caller relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later freezes the future Runtime-4 caller around this document's exact
activation replay-v1 domain and field order. Future G17R privately owns the
dedicated HMAC epoch, identity/email/session lock derivation, and canonical
activation replay encoding. G17Q exactizes the still-unimplemented caller's
text/bytes framing to unsigned 32-bit lengths while preserving the v1 domain
and field order; PostgreSQL continues to treat the digest as opaque. Future
G17S constructs the complete current
`VerifiedSelfRegistrationActivationRequest`, calls the existing AuthDB-2
function exactly once, validates its exact result, and commits both exact
success/replay and exact local-unavailable/replay states. G17Q changes no
`g16l0006` migration, signature, runtime evidence, gateway, UoW, or database
authority.

## 40. Later G17R activation replay-builder relationship

[G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later implements the pure `gmi.auth.activation-replay.v1` builder without
changing this planning authority or `g16l0006`. The current caller framing uses
raw fixed-width UUID, signed-int64, and timestamp fields; only variable text,
32-byte digest, normalized-email, and canonical safe-metadata JSON values receive
one unsigned four-byte big-endian length. There is no outer frame around fixed
fields and no historical unsigned-16-bit candidate. G17S later implements this
caller without changing the database authority.

## 41. Later G17S activation-caller implementation relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later implements the exact provider-neutral activation caller. Every `sign_up`
route, including S1 existing binding, constructs one current
`VerifiedSelfRegistrationActivationRequest`, uses the accepted activation-v1
builder, and calls the existing activation function exactly once. Exact success
and unavailable results commit; malformed projections roll back. The migration,
function, gateway, UoW, and G16L decision-time evidence remain unchanged.
