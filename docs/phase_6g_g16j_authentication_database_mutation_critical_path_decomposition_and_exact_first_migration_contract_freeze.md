# Phase 6G-G16J — Authentication Database Mutation Critical-Path Decomposition and Exact First-Migration Contract Freeze

## 1. Classification and starting authority

Phase 6G-G16J is an explicitly approved docs-only, planning-only authentication-
database architecture, security, and migration-contract freeze. It is not a
runtime, migration, provider, deployment, or acceptance implementation. Successful
delivery closes G16J planning; the first runtime candidate remains eligible only
after separate explicit approval and is not implemented or started here.

The exact starting GitHub `main` authority is commit
`9b01486caea269ba3a243b725bf78f68088bb3b3`, title
`docs: record Phase 6G-G16I push status`, tree
`d5749088d045677b82670e22159ea8c9301e3de4`, with sole parent
`5a8acb757bd5201ec7e36765149296d11ed0eaea`. Native `FETCH_HEAD`, local
`main`, `origin/main`, direct remote `main`, and GitHub commit metadata agreed;
local `main` was 0 ahead and 0 behind, every accessible registered worktree was
clean, and no branch ownership conflict existed. The fixed annotated v0.9 tag,
tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest GitHub
Release 370723421 remain immutable.

Repository source, migrations, tests, and verifier are primary design evidence.
Mechanism research was retrieved on **2026-08-29** from primary authorities only:

| Authority | Mechanism used | Evidence class |
| --- | --- | --- |
| [PostgreSQL 18 `CREATE FUNCTION`](https://www.postgresql.org/docs/18/sql-createfunction.html) | `SECURITY DEFINER`, safe `search_path`, `PUBLIC EXECUTE` revocation | PostgreSQL behavior |
| [PostgreSQL 18 row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html) and [`ALTER TABLE`](https://www.postgresql.org/docs/18/sql-altertable.html) | policy application and FORCE RLS | PostgreSQL behavior |
| [PostgreSQL 18 privileges](https://www.postgresql.org/docs/18/ddl-priv.html), [`GRANT`](https://www.postgresql.org/docs/18/sql-grant.html), and [role attributes](https://www.postgresql.org/docs/18/role-attributes.html) | exact object grants, membership options, NOLOGIN/NOBYPASSRLS roles | PostgreSQL behavior |
| [PostgreSQL 18 explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html) and [`SELECT`](https://www.postgresql.org/docs/18/sql-select.html) | row locking, deterministic bounded cleanup | PostgreSQL behavior |
| [PostgreSQL 18 dependency tracking](https://www.postgresql.org/docs/18/ddl-depend.html) and [`DROP FUNCTION`](https://www.postgresql.org/docs/18/sql-dropfunction.html) | `RESTRICT` dependency rejection and transactional rollback | PostgreSQL behavior |
| [SQLAlchemy 2.0 Session basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html) and [transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) | explicit transaction and Session cleanup boundary | Library behavior |
| [Alembic operation reference](https://alembic.sqlalchemy.org/en/latest/ops.html) | future revision lifecycle | Library behavior |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) | nonce and issuer/client validation context | Protocol requirement |
| [OAuth 2.0 Security BCP / RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) | transaction binding, redirect and PKCE security | Protocol requirement |
| [PKCE / RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html) | 32 random octets and canonical 43-character base64url verifier | Protocol requirement |
| [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final) | AES-GCM IV, ciphertext and authentication-tag envelope | Cryptographic standard |

The concrete table shapes, names, retention windows, role split, function
signatures, replay behavior, and migration sequence below are repository design
choices. Ordinary PostgreSQL `bytea = bytea` is not specified as constant-time;
the no-oracle boundary in section 15 is an explicit design inference from the
database and protocol authorities.

## 2. Relationship to G15 and G16A–G16I

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the overall **Bounded Hosted Research Workspace v1.0** and **Model H —
Privately Hosted Individual-Account v1.0** authority. [G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the broad PostgreSQL persistence, canonical-artifact, filesystem-
migration, recovery, and cutover authority. G16B–G16D remain implemented
workspace, relational, repository, and UoW foundations. G16E remains the
transaction ownership/RLS planning authority; G16F/G16F.1 and G16G remain the
implemented capability-role, Session-family, migration-feasibility, RLS, and
pre-auth foundations. [G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
continues to own the Auth0, public verified-email registration, opaque-session,
Cookie/CSRF, account lifecycle, and BFF decisions. [G16I](phase_6g_g16i_dormant_invitation_table_persistence_and_pre_auth_surface_removal.md)
owns the invitation-free current head.

G16J is the unique direct planning authority for the four-part authentication-
database critical path and the exact AuthDB-1 contract. It does not supersede
G16H outside that database decomposition, does not reopen G15 or G16A, and does
not reinterpret G16B–G16I implementation evidence as work executed in G16J.

## 3. G16I closure and invitation-free current head

The current linear PostgreSQL graph is:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
```

`g16i0004` is the current head with four revisions, three business tables
(`gmi.users`, `gmi.external_identities`, and `gmi.application_sessions`), eight
RLS policies, and two pre-auth functions. `gmi.invitations`, its policy and
function, and every current Python invitation record/port/repository/UoW/resolver
surface are absent. Public verified-email registration is invitation-free.
Immutable historical `g16c0002` and `g16g0003` retain their delivered invitation
DDL, and deliberate downgrade remains reconstructible; that historical property
does not restore invitation-based signup or current capability.

## 4. Why direct broad G16H implementation is rejected

G16H sections 35–36 intentionally recorded a broad future inventory. Directly
implementing it would combine two capability roles, another environment login,
another Engine/pool and Session family, an auth UoW, eight conceptual tables,
account/session/lifecycle/operator functions, unnamed attempt mutation, provider
receipts, deletion/tombstones, rate limiting, transactional email, operator
controls, and application composition dependencies. That scope cannot provide a
small reviewable migration, a unique rollback boundary, or one security
acceptance matrix. G16J therefore rejects a broad Candidate A and requires four
ordered runtime candidates.

## 5. Selected AuthDB-1 through AuthDB-4 decomposition

| Candidate | Exact future responsibility | Explicit boundary |
| --- | --- | --- |
| **AuthDB-1 — Authentication Capability, OIDC Attempt, and Minimal Security-Audit Foundation** | auth roles/membership; separate auth Engine/pool and typed Session family; function-only auth UoW; authorization-attempt persistence; minimal append-only audit; create/consume/failure/cleanup functions; exact migration and real-PostgreSQL acceptance | no Auth0 networking, FastAPI, Cookie/CSRF, account/session mutation, lifecycle/provider/operator surface, report/project persistence, or deployment |
| **AuthDB-2 — Verified Account Activation and Initial Session Issuance** | registration control state; verified issuer+subject/email activation; existing-binding sign-in; first user/identity/session atomic creation; initial session issuance; successful attempt completion; registration recheck; activation/session audit | excluded from AuthDB-1; separately approved migration/runtime required |
| **AuthDB-3 — Application Session Lifecycle Mutation** | touch/rotate/revoke current; list own; revoke one other own; revoke all own; idle/absolute expiry behavior; session lifecycle audit | excluded from AuthDB-1; separately approved migration/runtime required |
| **AuthDB-4 — Provider Events, Account Lifecycle, and Operator Controls** | provider receipts/events; deletion requests/tombstones; export/deletion coordination; finalization; account/registration operator controls; audit retention/minimization | abuse-rate-limit and transactional-email persistence require separate selection; excluded from AuthDB-1 |

These labels are descriptive candidates, not final phase numbers. None has
implementation approval from G16J.

## 6. Exact AuthDB-1 boundary

AuthDB-1 may add exactly:

- two stable capability roles: `gmi_auth_runtime` and
  `gmi_auth_function_owner`;
- one environment login class, `auth`, whose concrete login name and credential
  stay deployment-owned;
- one separate auth Engine/pool and typed Session factory;
- one function-only auth gateway/UoW family;
- two business tables: `gmi.oidc_authorization_attempts` and
  `gmi.security_audit_events`;
- four production functions named in section 21; and
- six RLS policies named in section 20.

The exact contracted head inventory after AuthDB-1 is **five business tables,
fourteen RLS policies, six production functions, eight stable NOLOGIN capability
roles, five environment login classes, three capability-role membership edges,
five environment-login membership edges, and eight total membership edges**.
The real verifier creates thirteen task roles: eight capability roles plus five
environment logins. Existing three tables, eight policies, two functions, their
owners, grants, and semantics remain unchanged.

AuthDB-1 must not add `authentication_control_state`, `provider_event_receipts`,
`account_deletion_requests`, `deleted_identity_tombstones`,
`abuse_rate_limit_buckets`, `transactional_email_attempts`, report tables,
Project Records tables, migration/import tables, source/provider tables, account
activation, session mutation, provider calls, application routes, Cookie/CSRF,
background jobs, or deployment composition. It does not reintroduce invitation
storage or behavior.

## 7. Future `g16j0005` revision identity and graph

The future AuthDB-1 Alembic identity is exact:

```text
revision: g16j0005
down_revision: g16i0004
```

The future graph is linear and contains no branch or merge:

```text
g16b0001
→ g16c0002
→ g16g0003
→ g16i0004
→ g16j0005
```

This document creates no revision file. `g16j0005` is a frozen future contract,
not the current database head or capability.

## 8. Stable auth roles and environment login membership

Both new capability roles have exactly these attributes:

| Role | LOGIN | SUPERUSER | CREATEDB | CREATEROLE | REPLICATION | BYPASSRLS |
| --- | --- | --- | --- | --- | --- | --- |
| `gmi_auth_runtime` | false | false | false | false | false | false |
| `gmi_auth_function_owner` | false | false | false | false | false | false |

The role-to-role edge is exact and may not be reversed:

```sql
GRANT gmi_auth_function_owner
TO gmi_schema_owner
WITH INHERIT FALSE, SET TRUE, ADMIN FALSE;
```

Together with the existing pre-auth-owner and operator-owner edges, this is the
third capability-role membership. The existing environment migration login keeps
its `gmi_schema_owner` membership with `INHERIT FALSE, SET TRUE, ADMIN FALSE`, so
its migration Session can follow the existing migration-login → schema-owner →
auth-function-owner SET chain. The future database-local grant is
`USAGE, CREATE ON SCHEMA gmi TO gmi_auth_function_owner` without grant option.

The fifth environment login class is exact:

| Login class | Granted role | INHERIT | SET | ADMIN |
| --- | --- | --- | --- | --- |
| `auth` | `gmi_auth_runtime` | true | false | false |

The login is distinct from authenticated, pre-auth, operator, and migration
logins; has a separate credential and Engine/pool; has no owner-role SET path and
no direct table privilege. Its concrete role name, credential and database URL
are deployment/IaC values and never repository authority. Capability roles gain
no implicit authority beyond the exact membership, object ownership, schema,
table/column, policy, and function grants frozen below.

## 9. Auth Engine/pool and Session-family separation

The future Python names are exact:

- `AuthPostgresqlSessionFactory`, a frozen typed wrapper around one SQLAlchemy
  `sessionmaker[Session]` bound to the auth Engine;
- `PostgresqlSecuritySessionFactories.auth`, extending the existing security
  Session-family bundle; and
- `create_postgresql_security_session_factories(authenticated_engine, pre_auth_engine, auth_engine, operator_engine)`,
  whose four Engine object
  identities must be pairwise distinct.

Construction performs no connection and follows the existing `autoflush=False`,
`expire_on_commit=False` factory convention. The caller owns Engine creation,
pool disposal, credential sourcing and lifecycle. There is no global Engine,
Session or factory. The auth Engine may not be the authenticated, pre-auth or
operator Engine and may not share their connection pool. Safe `repr`, log,
exception, verifier and report output exposes the family label only; it never
contains a complete database URL, credential, host, port or concrete login name.
The current FastAPI application imports or constructs none of these future
objects.

## 10. Function-only auth UoW

The future protocol/class names are exact:

- `AuthPersistenceGateway`;
- `AuthPersistenceUnitOfWork`;
- `PostgresqlAuthPersistenceGateway`; and
- `PostgresqlAuthPersistenceUnitOfWork`.

The PostgreSQL UoW has the existing `new → active → closed` terminal state
machine. Entry creates one auth Session and explicitly begins one top-level
transaction. It exposes only `AuthPersistenceGateway`; it exposes no Session,
ORM row, table repository, arbitrary SQL, owner context setter, or provider
adapter. `commit()` and `rollback()` are explicit owners of transaction outcome,
terminal, and not reusable. Nested UoWs are rejected.

A clean context exit with an active uncommitted transaction rolls it back. A body
exception is preserved after best-effort rollback and close; rollback/close
cleanup errors do not replace that body exception. Without a body exception, a
rollback error replaces a commit error, and a close error is raised only when no
earlier cleanup failure exists. Every exit closes the Session, clears the gateway
and Session references, and marks the UoW closed even when cleanup fails. These
priorities match the implemented authenticated/pre-auth lifecycle convention but
do not reinterpret either existing UoW as auth mutation.

No provider/network call may occur while an auth transaction is open. In
particular, `consume_oidc_authorization_attempt` must commit before a token-
endpoint request starts. Provider failure is recorded later in a new auth UoW.

## 11. `oidc_authorization_attempts` exact relational contract

`gmi.oidc_authorization_attempts` has exactly these seventeen columns in this
order. It has no database-generated UUID, timestamp, status, trigger or default.
The BFF supplies every UUID and timestamp.

| Ordinal | Column | PostgreSQL type | Null | Exact meaning |
| --- | --- | --- | --- | --- |
| 1 | `authorization_attempt_id` | `UUID` | no | BFF-generated attempt identity and primary key |
| 2 | `handle_digest` | `BYTEA` | no | domain-separated HMAC digest of the opaque transaction handle; exactly 32 bytes |
| 3 | `provider_issuer` | `TEXT` | no | exact configured issuer selected by BFF; 1–2048 UTF-8 bytes, trimmed, no control character |
| 4 | `client_identity` | `TEXT` | no | exact configured OIDC client identity; 1–255 UTF-8 bytes, trimmed, no control character |
| 5 | `intent` | `TEXT` | no | exactly `sign_in`, `sign_up`, or `operator_step_up` |
| 6 | `state_digest` | `BYTEA` | no | domain-separated HMAC digest of state; exactly 32 bytes |
| 7 | `nonce_digest` | `BYTEA` | no | domain-separated HMAC digest of nonce; exactly 32 bytes |
| 8 | `sealed_pkce_verifier` | `BYTEA` | no | exact 61-byte version-1 AES-256-GCM envelope from section 12 |
| 9 | `sealing_key_id` | `TEXT` | no | immutable ASCII key identifier matching `[A-Za-z0-9_-]{1,16}` |
| 10 | `return_destination` | `TEXT` | no | compiled same-origin destination identifier matching `[a-z][a-z0-9_]{0,63}`; never a URL |
| 11 | `created_at` | `TIMESTAMPTZ` | no | finite BFF-observed creation instant |
| 12 | `expires_at` | `TIMESTAMPTZ` | no | finite instant exactly `created_at + INTERVAL '8 minutes'` |
| 13 | `consumed_at` | `TIMESTAMPTZ` | yes | finite first valid callback-consume instant |
| 14 | `completed_at` | `TIMESTAMPTZ` | yes | finite future AuthDB-2 successful activation/sign-in completion instant |
| 15 | `failed_at` | `TIMESTAMPTZ` | yes | finite terminal failure instant |
| 16 | `failure_category` | `TEXT` | yes | one closed failure category from section 19, present exactly when `failed_at` is present |
| 17 | `correlation_id` | `UUID` | no | BFF-generated correlation identity for the create transaction |

The two additional terminal columns `completed_at` and `failed_at` are necessary
refinements of G16H's minimum inventory. `consumed_at` means the one-time callback
material was checked out before code exchange; it does not mean provider exchange
or account activation succeeded. Separate completion and failure instants make
that distinction explicit and make one-hour successful versus 24-hour failed
retention mechanically verifiable. AuthDB-1 never writes `completed_at`; AuthDB-2
must extend the exact column grant and state transition before it can do so.

The exact constraints are:

| Name | Definition |
| --- | --- |
| `pk_oidc_authorization_attempts` | primary key (`authorization_attempt_id`) |
| `uq_oidc_authorization_attempts_handle_digest` | unique (`handle_digest`) |
| `uq_oidc_authorization_attempts_state_digest` | unique (`state_digest`) |
| `uq_oidc_authorization_attempts_nonce_digest` | unique (`nonce_digest`) |
| `ck_oidc_authorization_attempts_handle_digest_32` | `octet_length(handle_digest) = 32` |
| `ck_oidc_authorization_attempts_state_digest_32` | `octet_length(state_digest) = 32` |
| `ck_oidc_authorization_attempts_nonce_digest_32` | `octet_length(nonce_digest) = 32` |
| `ck_oidc_authorization_attempts_issuer` | `octet_length(provider_issuer) BETWEEN 1 AND 2048`, value equals `btrim(value)`, and value contains no POSIX control character |
| `ck_oidc_authorization_attempts_client` | `octet_length(client_identity) BETWEEN 1 AND 255`, value equals `btrim(value)`, and value contains no POSIX control character |
| `ck_oidc_authorization_attempts_intent` | value in (`sign_in`, `sign_up`, `operator_step_up`) |
| `ck_oidc_authorization_attempts_envelope` | `octet_length(sealed_pkce_verifier) = 61 AND get_byte(sealed_pkce_verifier, 0) = 1` |
| `ck_oidc_authorization_attempts_key_id` | value matches `[A-Za-z0-9_-]{1,16}` |
| `ck_oidc_authorization_attempts_return_destination` | value matches `[a-z][a-z0-9_]{0,63}` |
| `ck_oidc_authorization_attempts_time` | all supplied timestamps are finite; expiry equals creation plus eight minutes; every non-null terminal timestamp is at or after creation |
| `ck_oidc_authorization_attempts_failure_pair` | `failed_at` and `failure_category` are either both null or both non-null |
| `ck_oidc_authorization_attempts_terminal_exclusive` | `completed_at` and `failed_at` cannot both be non-null; completion requires consumption |
| `ck_oidc_authorization_attempts_failure_category` | null or exactly one of the seven categories in section 19 |

The exact additional indexes are:

| Name | Definition |
| --- | --- |
| `uq_oidc_authorization_attempts_envelope_nonce` | unique (`sealing_key_id`, `substring(sealed_pkce_verifier FROM 2 FOR 12)`) |
| `ix_oidc_authorization_attempts_active_expiry` | (`expires_at`, `authorization_attempt_id`) where all three terminal timestamps are null |
| `ix_oidc_authorization_attempts_consumed_pending` | (`consumed_at`, `authorization_attempt_id`) where consumed is non-null and completed/failed are null |
| `ix_oidc_authorization_attempts_completed` | (`completed_at`, `authorization_attempt_id`) where completed is non-null |
| `ix_oidc_authorization_attempts_failed` | (`failed_at`, `authorization_attempt_id`) where failed is non-null |
| `ix_oidc_authorization_attempts_correlation` | (`correlation_id`, `authorization_attempt_id`) |

Together with the primary-key and three unique-constraint indexes, the table has
ten physical indexes. It is owned by `gmi_schema_owner`, has ENABLE and FORCE RLS,
and is visible only through the policies and grants in sections 20–21.

Issuer and client acceptance have two layers: the BFF must select byte-for-byte
values from deployment configuration before calling the function, while the
database enforces the frozen lexical and byte bounds. AuthDB-1 intentionally adds
no configuration/control table. Raw handle, state, nonce, verifier, authorization
code, provider token, email or provider error has no column. ORM mappings remain
future private adapter details and must not expose row `repr`. Database errors,
logs, reports and verifier output use safe categories only and never emit a row,
digest, envelope, issuer, client identity, UUID or SQL text.

## 12. Sealed PKCE-verifier representation

The BFF generates 32 cryptographically random raw bytes. Their canonical PKCE
verifier is RFC 7636 base64url without padding: exactly 43 ASCII characters,
matching `[A-Za-z0-9_-]{43}`, with strict decode-to-32-bytes and encode-round-trip
validation. The BFF encrypts the raw 32 bytes, not the 43-character ASCII value,
with AES-256-GCM.

`sealed_pkce_verifier` is one opaque 61-byte `BYTEA` envelope:

| Byte indexes | Length | Value |
| --- | --- | --- |
| 0 | 1 | version byte `0x01` |
| 1–12 | 12 | independently random 96-bit GCM nonce |
| 13–44 | 32 | ciphertext of the 32 raw verifier bytes |
| 45–60 | 16 | 128-bit GCM authentication tag |

The unique envelope-nonce index in section 11 prevents reuse of the same 96-bit
nonce with one `sealing_key_id`. Associated authenticated data is this exact byte
sequence:

```text
ASCII "gmi.oidc.pkce-envelope.v1"
|| 0x00
|| authorization_attempt_id as 16 UUID bytes in network order
|| uint16be(provider_issuer UTF-8 byte length)
|| provider_issuer UTF-8 bytes
|| uint16be(client_identity UTF-8 byte length)
|| client_identity UTF-8 bytes
|| uint8(sealing_key_id ASCII byte length)
|| sealing_key_id ASCII bytes
```

An unknown, retired, malformed, wrong-version, noncanonical or authentication-
failed envelope produces only `sealed_verifier_unavailable`; there is no version,
key or tag oracle and no key guessing. An active or retiring key remains available
for every unexpired attempt it issued; emergency removal intentionally invalidates
those attempts. After successful decryption, the provider-neutral service
base64url-encodes the recovered 32 bytes without padding and verifies the exact
43-character canonical round trip before token exchange. The key, raw bytes and
canonical verifier never enter PostgreSQL, audit, log, error, `repr`, test report
or verifier output.

## 13. OIDC attempt state machine

State is derived from timestamps; there is no mutable status column.

| State | Predicate | Allowed next transition |
| --- | --- | --- |
| `active` | consumed/completed/failed all null | valid consume → `consumed_pending`; expiry or state mismatch → `failed_preconsume`; cleanup only after 24 hours beyond expiry |
| `consumed_pending` | consumed non-null; completed/failed null | AuthDB-2 completion → `completed`; record safe failure → `failed_postconsume`; cleanup after 24 hours |
| `completed` | consumed/completed non-null; failed null | cleanup after one hour; no AuthDB-1 mutation |
| `failed_preconsume` | consumed null; failed/category non-null | cleanup after 24 hours; no retry |
| `failed_postconsume` | consumed/failed/category non-null; completed null | exact failure replay only; cleanup after 24 hours |

Missing attempts have no state. A consumed, completed or failed attempt never
returns a second successful consume. Exact create replay is idempotent; exact
failure replay is idempotent; consume replay is deliberately never successful.
Divergent create or failure replay is a generic conflict. Future AuthDB-2 may set
`completed_at` only while holding the row lock on `consumed_pending`, in the same
transaction as verified activation/sign-in and its audit append.

The exact transition owners are
`gmi.create_oidc_authorization_attempt` for creation,
`gmi.consume_oidc_authorization_attempt` for active consume or pre-consume
failure, `gmi.record_oidc_authorization_attempt_failure` for post-consume failure,
and `gmi.cleanup_oidc_authorization_attempts` for terminal retention deletion.
No other AuthDB-1 function changes the state machine.

## 14. Create-attempt function contract

The signature and result are exact:

```text
gmi.create_oidc_authorization_attempt(
    p_authorization_attempt_id UUID,
    p_handle_digest BYTEA,
    p_provider_issuer TEXT,
    p_client_identity TEXT,
    p_intent TEXT,
    p_state_digest BYTEA,
    p_nonce_digest BYTEA,
    p_sealed_pkce_verifier BYTEA,
    p_sealing_key_id TEXT,
    p_return_destination TEXT,
    p_created_at TIMESTAMPTZ,
    p_expires_at TIMESTAMPTZ,
    p_correlation_id UUID,
    p_authorization_started_event_id UUID,
    p_self_registration_started_event_id UUID
)
RETURNS TABLE (
    authorization_attempt_id UUID,
    created_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    replayed BOOLEAN
)
```

The function is `CALLED ON NULL INPUT` only because
`p_self_registration_started_event_id` must be non-null exactly for `sign_up` and
null for the other intents; every other input must be non-null. It validates all
types, bounds, canonical envelope shape, eight-minute expiry, intent, event-ID
condition and internal collisions before mutation. One transaction inserts the
attempt and audit rows.

Every intent writes one `oidc_authorization_started`/`started` event. `sign_up`
also writes one `self_registration_started`/`started` event because it is both an
OIDC authorization and a public-registration attempt; `sign_in` and
`operator_step_up` do not write the self-registration event. This keeps generic
authorization volume comparable while making public registration explicit.

An exact replay requires equality of all thirteen persisted creation inputs and
the exact previously committed audit event identifiers/payloads. It returns the
same bounded projection with `replayed=true` and writes nothing. Any collision on
attempt ID, handle/state/nonce digest, envelope nonce, or audit event ID with
divergent content fails as the repository's generic conflict category with SQLSTATE
`23505`; it reveals no colliding field or row. The function performs no provider
request, account/session creation, registration-enabled decision or table
projection, and returns no digest or sealed material.

## 15. Consume-attempt function contract

The signature and result are exact:

```text
gmi.consume_oidc_authorization_attempt(
    p_handle_digest BYTEA,
    p_state_digest BYTEA,
    p_observed_at TIMESTAMPTZ,
    p_audit_event_id UUID,
    p_correlation_id UUID
)
RETURNS TABLE (
    outcome TEXT,
    authorization_attempt_id UUID,
    provider_issuer TEXT,
    client_identity TEXT,
    intent TEXT,
    nonce_digest BYTEA,
    sealed_pkce_verifier BYTEA,
    sealing_key_id TEXT,
    return_destination TEXT,
    created_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    consumed_at TIMESTAMPTZ
)
```

The function is strict. It validates two exact 32-byte digests and a finite
observed time, performs the unique indexed handle lookup, and locks the found row
with `SELECT ... FOR UPDATE`. A valid active row requires
`p_observed_at < expires_at`, `p_observed_at >= created_at`, and exact
state-digest equality. It
sets `consumed_at` once, appends
`oidc_authorization_consumed` atomically, and returns exactly one private row with
`outcome=consumed` plus the listed projection. The projection may contain the
nonce digest and sealed envelope/key ID needed by the provider-neutral service;
it never contains handle/state digest, raw state/nonce/verifier, code, token,
email or audit payload.

Expired or state-mismatched active rows are locked and atomically changed to
`failed_preconsume`, with category `expired` or `state_mismatch` and one
`oidc_callback_failed` event. Missing, previously consumed, completed or failed
rows are not mutated and append only a generic `oidc_callback_failed` event with
reason `callback_rejected`; a missing row has null attempt ID and intent. Every
non-success path returns exactly one row with `outcome=unavailable` and every
other result column null. An exact retry of an already committed audit event also
returns unavailable without another write. It never replays a successful private
projection.

Concurrent valid consumers serialize on the row. The first transaction to commit
wins; every other consumer observes the committed `consumed_at` and receives the
generic unavailable result. The UoW must commit and close before any token-
endpoint call.

The BFF derives handle/state digests with domain-separated keyed HMAC and performs
strict canonical decode before calling PostgreSQL. PostgreSQL uses its ordinary
indexed `BYTEA` equality; neither PostgreSQL documentation nor this contract
claims that equality is constant-time. A random 256-bit HMAC result makes partial
input probing infeasible, and the function collapses missing, mismatch, replay and
terminal outcomes into one bounded result. When two digest buffers are compared
in application memory, the provider-neutral service must use a constant-time
primitive. This exact application/database split corrects G16H's earlier broad
“constant-time digest comparison” wording while preserving its no-oracle goal.

## 16. Failure-recording function contract

The signature and result are exact:

```text
gmi.record_oidc_authorization_attempt_failure(
    p_authorization_attempt_id UUID,
    p_failure_category TEXT,
    p_observed_at TIMESTAMPTZ,
    p_audit_event_id UUID,
    p_correlation_id UUID
)
RETURNS TABLE (
    outcome TEXT,
    failed_at TIMESTAMPTZ,
    replayed BOOLEAN
)
```

The function is strict, locks by attempt UUID with `SELECT ... FOR UPDATE`, and
accepts only `callback_rejected`, `provider_unavailable`, `provider_rejected`,
`token_validation_failed`, or `sealed_verifier_unavailable`. `expired` and
`state_mismatch` are consume-owned pre-exchange outcomes and cannot be supplied.
Only `consumed_pending` may transition: the function sets `failed_at` and category,
requires finite `p_observed_at >= consumed_at`, appends the exact
`oidc_callback_failed` audit row in the same transaction, and returns
`outcome=failed`, the safe time and `replayed=false`.

Exact replay requires the same attempt, category, observed time, audit event ID,
correlation ID and resulting audit payload; it writes nothing and returns the
same safe result with `replayed=true`. A different category, time, audit identity
or correlation against an existing failed attempt is a generic SQLSTATE `23505`
conflict. Missing, active, completed, or otherwise terminal rows return the
generic `outcome=unavailable`, null time and `replayed=false`. Raw provider
errors, stack traces, SQL, token/code/state/nonce/verifier/email and response body
are never accepted, stored or returned.

## 17. Retention and cleanup ownership

AuthDB-1 includes one cleanup function so retention can be enforced without
granting direct DELETE or a broad table surface:

```text
gmi.cleanup_oidc_authorization_attempts(
    p_observed_at TIMESTAMPTZ,
    p_max_rows INTEGER
)
RETURNS TABLE (deleted_count INTEGER)
```

It is strict, requires finite observed time and `p_max_rows BETWEEN 1 AND 500`,
and deletes at most that count. Eligibility is exact:

- `completed_at <= p_observed_at - INTERVAL '1 hour'`;
- `failed_at <= p_observed_at - INTERVAL '24 hours'`;
- `consumed_pending` with `consumed_at <= p_observed_at - INTERVAL '24 hours'`;
  or
- still-active but expired with
  `expires_at <= p_observed_at - INTERVAL '24 hours'`.

The candidate query orders by the applicable eligibility timestamp and then
`authorization_attempt_id`, locks only that bounded set with
`FOR UPDATE SKIP LOCKED`, and deletes exactly those rows. It never deletes an unexpired active
attempt. Its sole EXECUTE caller is `gmi_auth_runtime`; there is no operator or
direct-table cleanup path and no background worker in AuthDB-1.

Successful attempt retention becomes reachable only after AuthDB-2 writes
`completed_at`; the one-hour rule is already represented and verified here so
that later composition cannot choose a different window. Failed, consumed-
pending and expired rows have 24-hour bounds. Audit rows are not deleted by this
function and have no AuthDB-1 purge function. AuthDB-4 must add exact audit
retention/minimization ownership before the authentication BFF is composed or
accepts traffic. Thus AuthDB-1 is safe only as an uncomposed foundation and does
not claim that audit retention is running.

## 18. Minimal security-audit table contract

`gmi.security_audit_events` is minimal, append-only and contains exactly nine
columns in this order:

| Ordinal | Column | PostgreSQL type | Null | Exact meaning |
| --- | --- | --- | --- | --- |
| 1 | `security_audit_event_id` | `UUID` | no | BFF-generated primary key |
| 2 | `occurred_at` | `TIMESTAMPTZ` | no | finite BFF-observed event instant |
| 3 | `event_name` | `TEXT` | no | exact initial event allowlist from section 19 |
| 4 | `outcome` | `TEXT` | no | exact initial outcome allowlist from section 19 |
| 5 | `reason_code` | `TEXT` | yes | exact closed failure reason or null under section 19 |
| 6 | `authorization_attempt_id` | `UUID` | yes | safe attempt UUID; null only when no row could be resolved |
| 7 | `provider_alias` | `TEXT` | no | exactly `auth0`; never issuer or tenant detail |
| 8 | `intent` | `TEXT` | yes | exact attempt intent, or null when no attempt was resolved |
| 9 | `correlation_id` | `UUID` | no | mandatory request/transaction correlation identity |

There is no JSONB, actor, subject, user, session, email, IP, provider issuer,
client, raw provider response, header, token, digest, Cookie, code, state, nonce,
PKCE verifier or arbitrary metadata column. There is no foreign key to attempts,
users or sessions: audit can survive bounded attempt cleanup and future account
deletion without blocking either. AuthDB-2/3/4 may add explicit columns,
constraints and event names only through later migrations.

The exact constraints are:

| Name | Definition |
| --- | --- |
| `pk_security_audit_events` | primary key (`security_audit_event_id`) |
| `ck_security_audit_events_time` | `occurred_at` is finite |
| `ck_security_audit_events_name` | event name in the four-name allowlist |
| `ck_security_audit_events_outcome` | outcome in (`started`, `consumed`, `rejected`, `unavailable`) |
| `ck_security_audit_events_reason` | event/outcome/reason mapping is exactly section 19 |
| `ck_security_audit_events_provider` | `provider_alias = 'auth0'` |
| `ck_security_audit_events_intent` | null or one of the three attempt intents; non-null for started/consumed events and `self_registration_started` requires `sign_up` |
| `ck_security_audit_events_attempt` | attempt ID is non-null for started/consumed events; failure permits null only with `callback_rejected` |

The exact additional indexes are:

- `ix_security_audit_events_occurred(occurred_at, security_audit_event_id)`;
- `ix_security_audit_events_correlation(correlation_id, occurred_at, security_audit_event_id)`;
- partial `ix_security_audit_events_attempt(authorization_attempt_id, occurred_at, security_audit_event_id)` where attempt ID is non-null; and
- `ix_security_audit_events_name(event_name, occurred_at, security_audit_event_id)`.

With the primary key the table has five physical indexes. It is owned by
`gmi_schema_owner`, has ENABLE/FORCE RLS, and permits no UPDATE or DELETE in
AuthDB-1.

AuthDB-1 immediately writes only the four events below. AuthDB-2 must expand for
activation, existing-binding sign-in, initial session and successful completion;
AuthDB-3 for session lifecycle; AuthDB-4 for provider/account/operator lifecycle,
retention and deletion minimization. AuthDB-1 does not implement a 365-day audit
retention guarantee, owner-facing projection, operator UI or deletion
minimization.

## 19. Exact initial event/outcome/reason allowlists

The initial event names and valid combinations are exact:

| Event name | Outcome | Reason | Attempt/intent rule |
| --- | --- | --- | --- |
| `oidc_authorization_started` | `started` | null | attempt and intent required |
| `self_registration_started` | `started` | null | attempt required; intent exactly `sign_up` |
| `oidc_authorization_consumed` | `consumed` | null | attempt and intent required |
| `oidc_callback_failed` | `rejected` | `expired`, `state_mismatch`, `callback_rejected`, `provider_rejected`, or `token_validation_failed` | attempt/intent required except `callback_rejected` may represent missing attempt |
| `oidc_callback_failed` | `unavailable` | `provider_unavailable` or `sealed_verifier_unavailable` | attempt and intent required |

The seven failure categories are therefore exactly `expired`, `state_mismatch`,
`callback_rejected`, `provider_unavailable`, `provider_rejected`,
`token_validation_failed`, and `sealed_verifier_unavailable`. No free-form reason
is accepted. `provider_alias` is exactly `auth0`; issuer never enters audit.
`correlation_id` is mandatory. The attempt UUID is the only audit object
identifier and is never included in verifier output. Later event expansion must
be explicit; none of G16H's account/session/lifecycle/operator event family is
silently accepted by AuthDB-1.

## 20. RLS policy matrix

Both new tables are owned by `gmi_schema_owner` and have
`ENABLE ROW LEVEL SECURITY` plus `FORCE ROW LEVEL SECURITY`.
`gmi_schema_owner` receives no
ordinary-row policy. All six new policies are PERMISSIVE, apply only to
`gmi_auth_function_owner`, and contain no request identity or public role:

| Policy name | Table | Command | Role | `USING` | `WITH CHECK` |
| --- | --- | --- | --- | --- | --- |
| `rls_oidc_authorization_attempts_auth_function_select` | `gmi.oidc_authorization_attempts` | SELECT | `gmi_auth_function_owner` | `true` | n/a |
| `rls_oidc_authorization_attempts_auth_function_insert` | `gmi.oidc_authorization_attempts` | INSERT | `gmi_auth_function_owner` | n/a | `true` |
| `rls_oidc_authorization_attempts_auth_function_update` | `gmi.oidc_authorization_attempts` | UPDATE | `gmi_auth_function_owner` | `true` | `true` |
| `rls_oidc_authorization_attempts_auth_function_delete` | `gmi.oidc_authorization_attempts` | DELETE | `gmi_auth_function_owner` | `true` | n/a |
| `rls_security_audit_events_auth_function_select` | `gmi.security_audit_events` | SELECT | `gmi_auth_function_owner` | `true` | n/a |
| `rls_security_audit_events_auth_function_insert` | `gmi.security_audit_events` | INSERT | `gmi_auth_function_owner` | n/a | `true` |

FORCE RLS makes the non-table-owner function role traverse these policies.
No policy is granted to `PUBLIC`, `gmi_auth_runtime`, authenticated, pre-auth,
operator, migration login, or another capability role. Existing eight policies
remain byte-for-byte and semantically unchanged; six new plus eight existing
equals the exact fourteen-policy head.

Function-to-policy use is exact:

| Function | Attempt policies | Audit policies |
| --- | --- | --- |
| `gmi.create_oidc_authorization_attempt` | select, insert | select, insert |
| `gmi.consume_oidc_authorization_attempt` | select, update | select, insert |
| `gmi.record_oidc_authorization_attempt_failure` | select, update | select, insert |
| `gmi.cleanup_oidc_authorization_attempts` | select, delete | none |

## 21. Table/column/function grant matrix

The direct schema grant delta is exact:

| Grantee | Schema `gmi` privilege | Grant option |
| --- | --- | --- |
| `gmi_auth_runtime` | USAGE | false |
| `gmi_auth_function_owner` | USAGE, CREATE | false |

Existing schema grants remain unchanged. `PUBLIC` receives no `gmi` schema
privilege. The exact new table/column ACLs are:

| Grantee | Object | Exact privilege | Exact columns |
| --- | --- | --- | --- |
| `gmi_auth_function_owner` | `gmi.oidc_authorization_attempts` | SELECT | all seventeen columns |
| `gmi_auth_function_owner` | `gmi.oidc_authorization_attempts` | INSERT | `authorization_attempt_id`, `handle_digest`, `provider_issuer`, `client_identity`, `intent`, `state_digest`, `nonce_digest`, `sealed_pkce_verifier`, `sealing_key_id`, `return_destination`, `created_at`, `expires_at`, `correlation_id` |
| `gmi_auth_function_owner` | `gmi.oidc_authorization_attempts` | UPDATE | `consumed_at`, `failed_at`, `failure_category` |
| `gmi_auth_function_owner` | `gmi.oidc_authorization_attempts` | DELETE | table-level DELETE, required only by bounded cleanup |
| `gmi_auth_function_owner` | `gmi.security_audit_events` | SELECT | all nine columns, required for exact replay validation |
| `gmi_auth_function_owner` | `gmi.security_audit_events` | INSERT | all nine columns |

There is no AuthDB-1 UPDATE grant on `completed_at`; AuthDB-2 must add it in its
own migration. `gmi_auth_function_owner` has no audit UPDATE/DELETE and no broad
table `ALL`. `gmi_auth_runtime` has no direct SELECT, INSERT, UPDATE, DELETE,
TRUNCATE, REFERENCES, TRIGGER or MAINTAIN on either table, no schema CREATE, and
no grant option. Neither new role receives sequence privileges because the
tables have no sequence-backed column.

`gmi_auth_function_owner` owns exactly these four new functions and the count of
production functions becomes six:

| Function signature identity | Owner | EXECUTE grantee | Grant option |
| --- | --- | --- | --- |
| `gmi.create_oidc_authorization_attempt(UUID, BYTEA, TEXT, TEXT, TEXT, BYTEA, BYTEA, BYTEA, TEXT, TEXT, TIMESTAMPTZ, TIMESTAMPTZ, UUID, UUID, UUID)` | `gmi_auth_function_owner` | `gmi_auth_runtime` | false |
| `gmi.consume_oidc_authorization_attempt(BYTEA, BYTEA, TIMESTAMPTZ, UUID, UUID)` | `gmi_auth_function_owner` | `gmi_auth_runtime` | false |
| `gmi.record_oidc_authorization_attempt_failure(UUID, TEXT, TIMESTAMPTZ, UUID, UUID)` | `gmi_auth_function_owner` | `gmi_auth_runtime` | false |
| `gmi.cleanup_oidc_authorization_attempts(TIMESTAMPTZ, INTEGER)` | `gmi_auth_function_owner` | `gmi_auth_runtime` | false |

`PUBLIC EXECUTE` is absent. There is no overload and no execute grant to another
runtime or login. Owner-inherent authority is not converted into a grant.

## 22. SECURITY DEFINER hardening

All four functions are fully `gmi`-qualified at definition and call sites,
written as static PL/pgSQL, `VOLATILE`, `PARALLEL UNSAFE`, `SECURITY DEFINER`, and
non-LEAKPROOF. Create is `CALLED ON NULL INPUT`; consume, failure and cleanup are
`STRICT`. Every definition fixes `search_path = pg_catalog, gmi, pg_temp`, with
`pg_temp` last, and every application relation/function reference in a body is
schema-qualified. Bodies use no dynamic SQL.

Within the same migration transaction that creates each function, the migration
revokes `EXECUTE` from `PUBLIC`, grants EXECUTE on the exact signature only to
`gmi_auth_runtime` without grant option, and verifies owner, argument types,
return shape, language, volatility, parallel safety, strictness, security-
definer, non-leakproof state, configuration, ACL and absence of overloads. No
`SECURITY INVOKER`, BYPASSRLS, table-owner request execution, public policy,
public execute, `CASCADE`, or broad default-privilege alteration is allowed.

## 23. Migration preconditions and ordering

The future `g16j0005` migration is transaction-bound and fails closed before DDL
unless every precondition is exact:

1. `public.gmi_alembic_version` exists, is owned by the environment migration
   login (`SESSION_USER`), contains exactly one row `g16i0004`, and grants
   `gmi_schema_owner` only SELECT/INSERT/UPDATE/DELETE without grant option.
2. `gmi` is owned by `gmi_schema_owner`; the three current business tables are
   owned by `gmi_schema_owner`, have ENABLE/FORCE RLS, and have exactly the current
   eight policies. The two current pre-auth functions have their exact
   signatures, owners, definitions, configuration and ACLs.
3. Exactly the eight stable capability roles exist with NOLOGIN, NOSUPERUSER,
   NOCREATEDB, NOCREATEROLE, NOREPLICATION and NOBYPASSRLS. Exactly five
   environment logins exist with safe LOGIN attributes.
4. The capability-role membership set is exactly the existing pre-auth-owner and
   operator-owner grants plus auth-function-owner → schema-owner, all with
   `INHERIT FALSE, SET TRUE, ADMIN FALSE`. The environment-login membership set
   is exactly authenticated → authenticated-runtime, pre-auth → pre-auth-runtime,
   operator → operator-runtime, auth → auth-runtime (all
   `INHERIT TRUE, SET FALSE, ADMIN FALSE`), and migration → schema-owner
   (`INHERIT FALSE, SET TRUE, ADMIN FALSE`).
5. `SESSION_USER` and `CURRENT_USER` both equal the migration login at entry. The
   migration login can `SET ROLE gmi_schema_owner`; that role can `SET ROLE`
   each of the three function owners and cannot inherit them. No request login
   has an owner-role SET path.
6. The migration login has CONNECT; the auth login has CONNECT but no database
   CREATE or TEMP; `gmi_schema_owner` has database CREATE without grant option;
   `gmi_auth_function_owner` does not yet have broader database authority. No new
   auth role receives database CREATE/TEMP.
7. The new table, constraint, index, policy and function names/signatures are all
   absent; no unexpected overload, same-name object, owner, grant or dependency
   exists; current schema/table/function ACLs exactly match `g16i0004` plus the
   deployment-provisioned role/membership preconditions.
8. Historical migration files `g16b0001`, `g16c0002`, `g16g0003`, and
   `g16i0004` match their repository hashes byte-for-byte.

Drift is an error; the migration does not normalize, recreate, rename, re-own,
over-grant or use `IF EXISTS`/`IF NOT EXISTS` to hide it.

The upgrade order is exact:

```text
begin as environment migration login
→ verify every precondition and current catalogs
→ SET ROLE gmi_schema_owner
→ grant exact schema USAGE/CREATE deltas and revoke no existing grant
→ create gmi.oidc_authorization_attempts then gmi.security_audit_events, with all exact constraints and indexes
→ verify gmi_schema_owner table ownership
→ revoke PUBLIC/new-role table privileges and grant exact function-owner columns/DELETE
→ ENABLE then FORCE RLS on each new table
→ create the six exact policies
→ SET ROLE gmi_auth_function_owner through the schema-owner membership
→ create gmi.create_oidc_authorization_attempt, gmi.consume_oidc_authorization_attempt, gmi.record_oidc_authorization_attempt_failure, then gmi.cleanup_oidc_authorization_attempts
→ revoke PUBLIC EXECUTE and grant exact auth-runtime EXECUTE after each creation
→ SET ROLE gmi_schema_owner and verify the complete catalogs/counts/ACLs
→ RESET ROLE to the environment migration login
→ verify version-table DML authority and return so Alembic updates the row to g16j0005
```

Any failure rolls back the whole transaction, including tables, grants, policies
and functions. The migration leaves `CURRENT_USER = SESSION_USER` before Alembic
version-table mutation.

## 24. Empty-only downgrade and dependency rejection

Downgrade is permitted only when both new tables contain zero rows. The migration
starts from exact `g16j0005`, validates the complete head, follows migration-login
→ schema-owner → auth-function-owner, and evaluates both emptiness predicates
through the function-owner RLS policies before any destructive statement. If
either table has one row, the transaction aborts; version remains `g16j0005`, and
all data, tables, functions, policies and grants remain intact. There is no
truncate, row delete, archive fallback or `CASCADE`.

For two empty tables, the order is exact:

```text
revoke exact runtime EXECUTE grants
→ SET ROLE gmi_auth_function_owner
→ drop four exact function signatures with RESTRICT
→ SET ROLE gmi_schema_owner
→ revoke exact table/column grants
→ drop six exact policies
→ drop gmi.security_audit_events with RESTRICT
→ drop gmi.oidc_authorization_attempts with RESTRICT
→ revoke gmi_auth_runtime schema USAGE
→ revoke gmi_auth_function_owner schema USAGE, CREATE
→ verify exact g16i0004 catalogs and unchanged current grants
→ RESET ROLE to the migration login
→ return so Alembic updates the version row to g16i0004
```

Deployment-owned auth roles, login and membership remain provisioned but have no
schema/table/function authority after downgrade; their later removal is IaC
cleanup, not migration DDL. Every drop uses `RESTRICT`. An external dependency,
unexpected overload, owner or ACL mismatch rejects downgrade and transactionally
restores every revoked grant and dropped object. Acceptance must prove both
nonempty rejection with row preservation and external-dependency rejection with
full rollback.

## 25. Historical migration immutability

`g16b0001`, `g16c0002`, `g16g0003`, and `g16i0004` remain byte-identical.
AuthDB-1 may only add a new linear `g16j0005` file after separate runtime
approval. Historical invitation construction/removal, downgrade recreation,
ownership, grants, policies, pre-auth functions and version-table behavior are
not rewritten. A full-history downgrade may deliberately reconstruct historical
invitation DDL at `g16g0003`; that is migration compatibility, not current signup
capability.

## 26. Real PostgreSQL verifier matrix

AuthDB-1 runtime delivery requires one mandatory verifier against PostgreSQL
18.6 with a major-18 gate. It uses only a task-owned cluster, database, five
environment logins and eight capability roles. Docker may supply verification
infrastructure but is not a product/runtime dependency. Every Engine and Session
is caller-owned and disposed/closed; task rows, roles, database, cluster listener,
and any task container/volume are removed. Mandatory skips equal zero.

The acceptance matrix is exact:

| Area | Required proof |
| --- | --- |
| Lineage/catalog | empty → `g16i0004` → `g16j0005`; root/head/count; `gmi.oidc_authorization_attempts` and `gmi.security_audit_events` produce five total tables; fourteen policies; six functions; exact constraint/index/owner/ACL catalogs; no branch/merge/overload |
| Roles/membership | eight safe capability roles; five safe login classes; three capability and five environment memberships; exact SET chain; no request owner path |
| Pools/Session | four pairwise-distinct Engine identities; typed auth factory; no-connect construction; separate auth pool; caller cleanup |
| UoW surface | function-only gateway; no Session/ORM/repository/arbitrary SQL; explicit begin/commit/rollback; terminal/no nested; cleanup error priority |
| Direct access | auth runtime schema use and four EXECUTEs only; every direct table operation and prohibited privilege rejected |
| FORCE RLS | auth function owner succeeds only through six exact policies; table owner has no request policy; disabling/extra policy rejected |
| Create | create success; two-event sign-up and one-event other intents; exact replay; divergent attempt/digest/envelope/audit collision generic conflict; atomic rollback |
| Consume | valid one-time consume; commit before simulated exchange; concurrent first-commit-wins; exact consume replay unavailable; expired/state/handle mismatch generic; no private projection on failure |
| Failure | accepted post-consume category; exact replay; divergent failure conflict; invalid state/category unavailable; audit atomicity |
| Retention | completed one-hour, failed/consumed-pending/expired 24-hour boundaries; 1/500 limits; stable ordering; active protection; concurrent cleanup safety |
| Hardening | exact `gmi.create_oidc_authorization_attempt`, `gmi.consume_oidc_authorization_attempt`, `gmi.record_oidc_authorization_attempt_failure`, and `gmi.cleanup_oidc_authorization_attempts` owner/signature/return/language/volatility/parallel/strictness/definer/leakproof/search-path/ACL; PUBLIC absence; search-path poisoning resistance; missing/extra overload rejection |
| Downgrade | empty-only success; either-table nonempty rejection with row preservation; external dependency rejection with full rollback; exact `g16i0004`; re-upgrade |
| History/mapping | full-history downgrade to base and base-to-head; historical hashes; private `OidcAuthorizationAttemptModel` and `SecurityAuditEventModel` metadata parity; models absent from public gateway/repr |
| Safety/cleanup | safe closed exceptions/output; Sessions and Engines closed/disposed; rows, roles, database, listener and optional container/volume removed |

Successful machine-readable output contains only these fields and values:

```text
status=passed
postgresql_major=18
postgresql_version_gate=passed
revision_root=g16b0001
revision_head=g16j0005
revision_count=5
business_table_count=5
policy_count=14
function_count=6
capability_role_count=8
environment_login_class_count=5
capability_membership_count=3
environment_membership_count=5
engine_identity_count=4
upgrade=passed
security=passed
replay_concurrency=passed
retention=passed
downgrade_reupgrade=passed
history=passed
cleanup=passed
mandatory_skips=0
```

Human success output may present the same closed field names and counts only. It
must not emit a database URL, credential, host, port, PID, concrete login role
name, UUID, issuer, client identity, digest, sealed verifier, failure-row content,
SQL, filesystem path or container name. Failures expose only a closed verifier
category and leave cleanup diagnostics free of private values.

## 27. Current application and 30/30 preservation

The shipped application remains a local Python modular monolith with local
FastAPI, React, the optional loopback unpacked Chrome/Edge WebExtension,
filesystem-backed Automatic Report History, filesystem-backed Project Records,
one browser-local Manual Intake draft, seven selected-game report families,
exactly 30 FastAPI method/path operations, and exactly 30 health capabilities.

Current FastAPI constructs no PostgreSQL application composition, opens no
PostgreSQL connection at startup, runs no Alembic migration at startup, creates no
user, issues no application session, sets no authentication Cookie, implements no
CSRF and integrates no Auth0 application. G16J changes no runtime graph, public
schema, provider/analyzer, report family, health capability, operation, dependency
or configuration.

## 28. AuthDB-2/3/4 deferred contracts

AuthDB-2 exclusively owns the future `authentication_control_state` table,
verified issuer+subject/email activation, existing-binding sign-in, first
user/external-identity/application-session atomic creation, initial opaque session
issuance, successful-attempt `completed_at`, registration-pause recheck, and
activation/session audit. AuthDB-1 has no INSERT/UPDATE authority for users,
identities or sessions and no `completed_at` update grant.

AuthDB-3 exclusively owns touch/rotate/revoke-current, list-own,
revoke-one-other-own, revoke-all-own, idle/absolute expiry behavior and the
session-lifecycle audit expansion. AuthDB-1 does not alter the current
application-session table, policies, functions or Python surface.

AuthDB-4 exclusively owns `provider_event_receipts`,
`account_deletion_requests`, `deleted_identity_tombstones`, provider lifecycle,
export/deletion coordination, final account deletion, account-status and
registration-enabled operator functions, operator MFA-bound mutation, and audit
retention/minimization. `abuse_rate_limit_buckets` and
`transactional_email_attempts` enter AuthDB-4 only after separate product and
retention selection. AuthDB-1 creates none of these objects and makes no lifecycle
or operator capability claim.

## 29. Provider-neutral services/Auth0/BFF sequencing

The required order is AuthDB-1 → AuthDB-2 → AuthDB-3 → AuthDB-4 → provider-
neutral auth/session services → Auth0 adapter → FastAPI BFF composition → React
account/session experience → hosted security acceptance. Each arrow is a
separately approved boundary, not approval granted by this plan.

Provider-neutral services own cryptographic generation/canonicalization, exact
configured issuer/client/redirect/return-destination selection, constant-time
application-memory comparison, sealed-verifier cryptography, session/CSRF codecs
and provider-neutral protocols. The Auth0 adapter owns discovery, JWKS, code
exchange, ID-token validation, verified-email interpretation and provider event
verification. BFF composition owns routes, transaction/session Cookies, CSRF,
middleware, rate controls, concrete database URLs and Engine lifecycles. No
provider call occurs inside a database transaction, and an AuthDB-1 consume
transaction must commit before code exchange.

## 30. Report persistence/source/deployment parallel tracks

Automatic Report History PostgreSQL persistence, Project Records PostgreSQL
persistence, filesystem inventory/stage/verify/activate migration, backup/
restore/PITR, and hosted deployment retain G16A ownership and remain unimplemented.
OpenCritic, IsThereAnyDeal, and Gamalytic method/runtime tracks remain independent,
conditional selected-source work under G15. Provider-method planning may proceed
in parallel; provider runtime still requires its own method, licensing,
attribution, retention, quota/cost, ownership and live-acceptance gates. G16J
makes no game, model, source, Auth0 or email request.

## 31. Gate 2–6 roadmap effect

G16J closes one planning prerequisite and replaces one broad authentication-
database node with four bounded candidates. It does not start or pass a product
gate. Gate 2 remains mandatory, unapproved and not started after authentication,
database, source, migration, deployment and formative work. Gates 3, 4, 5 and 6
remain not started. Repository visibility remains a Gate-4 decision. The fixed
v0.9 checkpoint remains unchanged.

```mermaid
flowchart TD
    G16H["G16H provider/auth architecture<br/>planning Closed"] --> G16J["G16J database decomposition<br/>planning Closed"]
    G16J --> A1["AuthDB-1<br/>unapproved / unimplemented"]
    A1 --> A2["AuthDB-2<br/>unapproved / unimplemented"]
    A2 --> A3["AuthDB-3<br/>unapproved / unimplemented"]
    A3 --> A4["AuthDB-4<br/>unapproved / unimplemented"]
    A4 --> AUTH["Auth services, Auth0, BFF and React<br/>future / unimplemented"]
    AUTH --> HOST["Hosted formative acceptance<br/>not started"]
    HOST --> GATE2["Gate 2<br/>not approved / not started"]
    GATE2 --> GATE3["Gate 3<br/>not started"]
    GATE3 --> GATE4["Gate 4<br/>not started"]
    GATE4 --> GATE5["Gate 5<br/>not started"]
    GATE5 --> GATE6["Gate 6<br/>not started"]
    SOURCES["Selected-source tracks<br/>parallel / separately gated"] -. "join before hosted acceptance" .-> HOST
    PERSIST["Report/project persistence, migration, recovery<br/>parallel dependencies"] -. "join before hosted acceptance" .-> HOST
```

## 32. Compatibility, privacy and non-goals

G16J preserves Model H, invitation-free public verified-email registration,
issuer+subject identity binding, opaque server-side sessions, Cookie/CSRF
direction, existing report/evidence schemas, seven report families, filesystem
semantics, 30/30 inventory, fixed v0.9 authority, and all historical migration
behavior. The first-slice schema stores only keyed digests and an authenticated
envelope, never raw transaction secrets. Audit is explicit-column, minimal and
free of generic JSON, email, IP, subject, token and request payloads.

This slice creates or modifies no Python, SQL migration, test, fixture, frontend,
WebExtension, dependency, lockfile, Environment or configuration file. It creates
no PostgreSQL database/role/grant/function/policy, Auth0/Resend resource, tenant,
application, account, credential, provider flow, browser flow, runtime route,
Cookie, CSRF service, report/project database persistence, filesystem importer,
source runtime, deployment, PR, tag or Release. It reads no `.env`, secret,
credential, Cookie, private key, provider dashboard or repository-external G14
private archive.

## 33. Verification boundary

G16J requires proportional Markdown/static/Git verification: exact seven-path
material allowlist; complete unstaged/staged diff review; staged/worktree blob
equality; `git diff --check`; strict UTF-8 without BOM; LF and final newline; no
trailing whitespace; heading hierarchy; balanced fences; Markdown table
integrity; Mermaid static consistency and unique node/edge checks; relative and
official link review; current-versus-historical invitation wording; authority
hierarchy; exact table/function/role/policy/membership/count recomputation;
AuthDB-1/2/3/4 scope separation; no invitation reintroduction; no Model-L/G13
current regression; no runtime-implemented wording; privacy/secret/path scan; and
text-mode/file-mode/binary/runtime-path review.

The independent consistency matrix must prove:

- each first-slice table is identical across dictionary, RLS, grants, migration,
  downgrade and verifier sections;
- each first-slice function is identical across signature, owner, grant, policy,
  state, retention and verifier sections;
- role membership direction and all counts are arithmetically reproducible;
- AuthDB-2/3/4 objects and functions do not enter AuthDB-1;
- `g16j0005` is one linear child of `g16i0004`; and
- planning language cannot change the current filesystem-backed 30/30 inventory.

The following G16J gates are **OMITTED — NOT PASSED**: Ruff; mypy; pytest;
offline CLI; frontend typecheck; Vitest; frontend build; WebExtension tests/build;
browser acceptance; real Chrome; native download; PostgreSQL; Alembic execution;
Docker; Auth0/OIDC; email; provider/model/source calls; penetration testing;
deployment; backup/restore/PITR; and Gate 2. Historical G16B–G16I results are not
reported as G16J execution.

## 34. Delivery

The authorized delivery is direct fast-forward only:

```text
exact pushed-main preflight
→ isolated task worktree and local-only feature branch
→ exact seven-path material commit
→ moved-main guard
→ fast-forward local main
→ first push of main only
→ native/direct/GitHub reconciliation
→ compact two-path pushed-status correction
→ second push of main only
→ final native/direct/GitHub reconciliation
```

The material title is `docs: freeze first authentication database slice`; the
status title is `docs: record Phase 6G-G16J push status`. The feature branch is
not pushed. No PR, merge commit, force push, tag, Release or repository-metadata
action is part of G16J. When both pushes and final reconciliation succeed, G16J
planning/decomposition is **Closed**. AuthDB-1 remains eligible only after
separate explicit approval, with no final phase number, no generated runtime
prompt, and no implementation started.

## 35. Later G16K implementation relationship

[G16K](phase_6g_g16k_authentication_capability_oidc_attempt_and_minimal_security_audit_foundation.md)
later implements AuthDB-1 exactly at the frozen `g16j0005` identity. G16J
remains Closed planning authority and every decision-time statement above remains
historical. G16K does not implement or approve AuthDB-2, AuthDB-3, or AuthDB-4;
those slices remain unapproved and not started.

## 36. Later G16L AuthDB-2 refinement

[G16L](phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later selects Outcome B and supersedes only G16J's broad descriptive AuthDB-2
grouping. It freezes future `g16l0006` for absent-binding verified self-
registration, one user/identity/first-session transaction, attempt completion,
and bounded audit. Existing-binding sign-in, repeat issuance, the ten-session
maximum, and eviction remain a descriptive unapproved second sub-slice. Current
head remains `g16j0005`; no AuthDB-2 runtime is implemented or started.

## 37. Later G16M AuthDB-2A implementation

[G16M](phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
later implements only G16L's exact first sub-slice as linear child `g16l0006`.
G16J remains Closed historical decomposition authority and its AuthDB-1 decision-
time statements remain unchanged. G16M is uncomposed and does not approve or
implement AuthDB-2B, AuthDB-3/4, provider services, Auth0, or the FastAPI BFF.

## 38. Later G16N AuthDB-2B refinement

[G16N](phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later selects Outcome B and supersedes only the broad descriptive AuthDB-2B
grouping. It freezes future `g16n0007` for existing-binding sign-in, repeat
application-session issuance, and a hard maximum of ten active sessions with no
eviction. Eviction remains a descriptive, unapproved follow-on without a
revision or final phase number. Current head remains `g16l0006`; G16N creates no
runtime and does not alter G16J's decision-time AuthDB-1 authority.

## 39. Later G16O AuthDB-2B implementation

[G16O](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements only G16N's first AuthDB-2B sub-slice as linear child
`g16n0007`: existing-binding sign-in, repeat application-session issuance, and a
hard ten-active-session cap without eviction. G16J remains Closed historical
decomposition authority. G16O remains uncomposed and does not approve or
implement eviction, AuthDB-3/4, provider services, Auth0, or the FastAPI BFF.

## 40. Later G16Q eviction implementation

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later evolves only G16O's count-ten behavior in place at `g16p0008`. G16J's
AuthDB-1 authority remains unchanged; AuthDB-3/4, providers and application
composition remain outside G16Q.

## 41. Later G16R AuthDB-3 decomposition

[G16R](phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later refines G16J's broad AuthDB-3 node into 3A current-session touch/revoke, 3B
rotation, and 3C own-session inventory/set revocation. It freezes only future
`g16r0009` for 3A and approves no implementation. G16J's AuthDB-1 authority
and G16H's provider/BFF authority remain unchanged; current head is
`g16p0008`.

## 42. Later G16R.1 provider-alias correction

[G16R.1](phase_6g_g16r_1_security_audit_provider_alias_contract_correction_and_authdb_3a_runtime_readiness_alignment.md)
later corrects G16R's two future session-lifecycle audit rows to preserve this
document's exact `provider_alias = 'auth0'` authority. It does not rewrite
G16J's decision-time body, AuthDB-1 design, or runtime evidence. The provider
column remains `TEXT NOT NULL`, the provider constraint remains unchanged, and
no G16R.1 runtime or migration exists.

## 43. Later G16S AuthDB-3A implementation

[G16S](phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md)
later implements G16R/G16R.1's corrected AuthDB-3A contract at `g16r0009` as
two function-only current-session mutations. G16J's AuthDB-1 authority and
decomposition remain unchanged. G16S adds no provider adapter, BFF, Cookie,
CSRF, route, React account UX, or FastAPI PostgreSQL composition; AuthDB-3B,
AuthDB-3C, and AuthDB-4 remain unapproved and unimplemented.

## 44. Later G16T AuthDB-3B exact contract

[G16T](phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later exacts G16J/G16R's broad rotation node. It freezes future linear child
`g16t0010` and one hardened function-only in-place rotation contract with no
expected-counter input, no replacement row, no grace, one `session_rotated`
audit, one ACL group, and one runtime EXECUTE. G16J's AuthDB-1 design and broad
decomposition remain unchanged. G16T creates no runtime, provider service,
Auth0/BFF/Cookie/CSRF behavior, or application composition; current head remains
`g16r0009` and AuthDB-3C/4 remain future.

## 45. Later G16U AuthDB-3B implementation

[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements G16T's exact contract at `g16t0010` as an uncomposed
function-only same-row rotation foundation. G16J's AuthDB-1 decisions and broad
decomposition remain unchanged. G16U adds no provider service,
Auth0/BFF/Cookie/CSRF behavior, or application composition; AuthDB-3C and
AuthDB-4 remain future.

## 46. Later G16V AuthDB-3C exact contract

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later exacts G16J/G16R's broad AuthDB-3C node. It freezes future linear child
`g16v0011`, one safe authenticated owner-context session projection, service-
derived current marking, authenticated facade and grant narrowing, and two
hardened function-only revocation mutations. G16J's AuthDB-1 decisions and broad
decomposition remain unchanged. G16V creates no runtime, provider service,
Auth0/BFF/Cookie/CSRF behavior, or application composition; current head remains
`g16t0010` and AuthDB-4 remains future.

## 47. Later G16W AuthDB-3C implementation

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements the exact G16V contract at `g16v0011`: one restricted
authenticated summary repository and two hardened auth-function mutations.
G16J's AuthDB-1 decisions and decomposition remain unchanged. The current-marker
service, Auth0/BFF/Cookie/CSRF behavior, application composition, and AuthDB-4
remain future; the current product stays filesystem-backed 30/30.

## 48. Later G16X provider-neutral service decomposition

[G16X](phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md)
later records that AuthDB-1, AuthDB-2, and AuthDB-3 are implemented but
uncomposed persistence/database foundations, while AuthDB-4 remains without an
exact planning contract. G16X selects Outcome B for a separate provider-neutral
service family and freezes only SessionSvc-1's exact future token/keyring/
digest/advisory-key/current-proof/touch/safe-context contract. SessionSvc-2 and
SessionSvc-3 remain unapproved future boundaries. Provider-neutral service
planning or runtime may proceed in parallel with a separately approved AuthDB-4
planning track; neither makes AuthDB-4 planned or implemented. G16X creates no
migration, provider, Auth0/BFF/Cookie/CSRF behavior, route, application
composition, or current authentication capability. Database head remains
`g16v0011` and the current product stays filesystem-backed 30/30.

## 49. Later G16Y SessionSvc-1 implementation

[G16Y](phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md)
later implements only the G16X SessionSvc-1 provider-neutral runtime foundation
over existing pre-auth read-only and auth function-only UoWs. AuthDB-3
persistence/database work remains Closed at `g16v0011`. G16Y composes no
PostgreSQL object into FastAPI and changes no migration, persistence contract,
role, grant, function, or schema. AuthDB-4 remains future and unstarted.

## 50. Later G16Z SessionSvc-2 planning

[G16Z](phase_6g_g16z_session_svc_2_contract_freeze.md)
later freezes only a provider-neutral service contract: future SessionSvc-2A
private proof handoff and CSRF bootstrap first, then future SessionSvc-2B request
guarding. AuthDB-3 remains Closed at `g16v0011`; G16Y and G16Z implement no
AuthDB-4 artifact. Service work and a separately approved AuthDB-4 planning
track may proceed in parallel, but neither makes AuthDB-4 planned or implemented.
No database, migration, FastAPI, Cookie, or browser-authentication behavior is
added by G16Z.

## 51. Later G17A SessionSvc-2A implementation

[G17A](phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
later implements only the provider-neutral SessionSvc-2A service foundation.
AuthDB-3 remains Closed at `g16v0011`; G17A adds no database object, migration,
role, grant, function, repository, unit-of-work contract, or FastAPI PostgreSQL
composition. AuthDB-4 remains future and unstarted.

## 52. Later G17K AuthDB-1 application-service composition

[G17K](phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md)
later reuses, without changing, the exact AuthDB-1 authorization-attempt create
contract implemented from this freeze. One provider-neutral initiation service
passes the existing 15 keyword arguments once, accepts only exact create-result
identity/time parity for both create and replay, commits once, and returns
private intents only after close succeeds. Divergence and ordinary persistence
failure remain generic unavailable outcomes with no retry. G17K adds no table,
column, constraint, policy, role, grant, function, audit name, failure category,
migration, gateway contract, or AuthDB-2 composition.
