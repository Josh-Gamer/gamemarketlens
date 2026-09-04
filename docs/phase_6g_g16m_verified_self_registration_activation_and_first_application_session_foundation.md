# Phase 6G-G16M — Verified Self-Registration Activation and First Application Session Foundation

## 1. Classification and starting authority

G16M is the explicitly approved AuthDB-2A backend/database-security runtime
slice. It starts from pushed `main` commit
`c227c5ee2fcd49a4d19aed49b3060dd2cb8078ee`, tree
`7ea70d63a72109a5edbd2851dc308ecfb5344f17`, and linear Alembic head
`g16j0005`. It is an implemented but uncomposed foundation.

## 2. Relationship to G15 and G16A–G16L

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the Model H operating-model authority. [G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
remains the persistence and migration architecture authority. G16B–G16K remain
immutable implementation and planning predecessors. [G16L](phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
remains the Closed exact AuthDB-2A planning contract; G16M implements only its
first sub-slice.

## 3. Exact implemented AuthDB-2A boundary

G16M accepts an already verified, provider-neutral activation request and
atomically creates one active user, one external identity, one initial
application session, completion linkage on the consumed OIDC attempt, and the
required security-audit events. It also commits bounded local activation
failures and supports durable exact replay.

## 4. Current-application preservation

The current FastAPI application does not import or compose this foundation. It
constructs no PostgreSQL Engine, Session, gateway, or unit of work, runs no
migration at startup, and remains filesystem-backed with exactly 30 operations
and 30 health capabilities. Automatic Report History, Project Records, Manual
Intake, frontend, WebExtension, public schemas, and provider behavior are
unchanged.

## 5. Revision identity and graph

The single head is `g16l0006`, whose sole predecessor is `g16j0005`:

```text
g16b0001 → g16c0002 → g16g0003 → g16i0004 → g16j0005 → g16l0006
```

The historical five revisions are byte-identical to their pushed authority.

## 6. Future/current inventory

At the current PostgreSQL head `g16l0006` the exact inventory is six revisions,
six domain tables, 65 columns, 30 indexes, 25 FORCE-RLS policies, and seven
production functions. The stable inventory remains eight capability roles, five
environment-login classes, three capability-role memberships, five environment-
login memberships, and four Engine/Session families. None of this changes the
current application inventory of 30/30.

## 7. Provider-neutral request/result contracts

`VerifiedSelfRegistrationActivationRequest` and
`VerifiedSelfRegistrationActivationResult` are frozen, slotted, immutable
records with exact field order, UTC-aware timestamps, fixed-length opaque digest
validation, defensive immutable client metadata, and secret-safe
representations. The request contains no provider SDK, token, authorization
code, PKCE verifier, Cookie, CSRF value, or cryptographic implementation.

## 8. Private mapping delta

Private SQLAlchemy mappings add `AuthenticationControlStateRow`, four activation
linkage columns on `OidcAuthorizationAttemptRow`, and three subject linkage
columns on `SecurityAuditEventRow`. Existing public application and report models
are unchanged.

## 9. Registration-control singleton

`gmi.authentication_control_state` contains exactly one row with
`singleton_id = 1`, registration enablement, monotonic version, creation/change
timestamps, optional actor, and optional bounded reason. Constraints enforce the
singleton identity, version, timestamp order, and coherent change metadata.

## 10. External-identity and normalized-email constraints

The head adds exact unique constraints for one external identity per user and at
most one external identity for each equal non-null normalized email. Issuer/
subject uniqueness remains authoritative. Lexical checks require the normalized
email and provider subject to be trimmed, non-empty, and within their bounded
mapping lengths.

## 11. User creation

An eligible activation inserts one `role = 'user'`, `status = 'active'` user
whose creation and update timestamps equal the observed activation time. Exact
primary/unique constraints remain final collision boundaries.

## 12. Initial application session

The same transaction inserts one initial session with the caller-supplied opaque
32-byte token hash, rotation counter zero, safe JSON object metadata, a 12-hour
idle expiry, and a 30-day absolute expiry. G16M does not issue or rotate browser
cookies or enforce the future ten-session maximum.

## 13. Attempt completion and durable replay

Successful activation completes the consumed `sign_up` attempt and stores
the activated user, external identity, application session, and exact 32-byte
replay digest. A matching replay returns the stored result with `replayed =
true`; a different digest for that completed attempt fails closed as a
persistence conflict.

## 14. Local failure categories

The 13-value attempt failure allowlist adds
`activation_intent_rejected`, `registration_paused`, `identity_conflict`,
`normalized_email_conflict`, `account_unavailable`, and
`session_issuance_conflict`. These expected business outcomes commit the attempt
failure plus one `self_registration_failed` audit event without creating a user,
identity, or session. Malformed or late requests remain rollback-only validation
failures.

## 15. Security-audit expansion

Audit rows gain nullable subject-user, external-identity, and application-session
linkage. The exact new events are `self_registration_completed`,
`account_activated`, `session_issued`, and `self_registration_failed`; event,
outcome, linkage, and reason checks reject incoherent combinations. G16M does not
implement audit purge.

## 16. Function-only gateway

`PostgresqlAuthPersistenceGateway` invokes one static, schema-qualified
`SELECT * FROM gmi.activate_verified_self_registered_account(...)` statement
with exactly 18 bound inputs and validates the exact 10-column result. It issues
no table DML and safely translates validation, conflict, and database failures.

## 17. Auth UoW preservation

The existing auth unit of work and auth Session family are byte-identical. The
caller retains explicit transaction ownership: explicit commit persists,
rollback or exception rolls back, and an uncommitted clean exit rolls back.

## 18. Activation function signature

The sole new function is the non-overloaded
`gmi.activate_verified_self_registered_account(uuid,text,text,bigint,bigint,bigint,uuid,uuid,uuid,bytea,bytea,jsonb,timestamptz,uuid,uuid,uuid,uuid,uuid)`.
It returns outcome, attempt/user/identity/session identifiers, activation and
session timestamps, expiries, and replay status.

## 19. Success transaction

One eligible call locks the attempt and control singleton, establishes advisory
serialization, validates all stored and supplied facts, inserts user, identity,
session, and three success audit rows, completes the attempt, and returns the
canonical stored projection. All five mutation groups commit or roll back
together.

## 20. Local-failure transaction

Expected intent, control, identity, normalized-email, account-state, and session
conflicts update only the locked attempt and insert one safe failure audit row.
The function returns `outcome = 'unavailable'`; it never exposes which existing
record caused a privacy-sensitive collision.

## 21. Locking and concurrency

The function uses transaction-scoped advisory locks plus row/table constraint
boundaries. Real concurrent acceptance covers identical attempt replay,
same-email, same-subject, same-session-digest, intentionally identical advisory
keys for unrelated requests, proposed identifier collisions, and a registration
pause transition. Unique and primary constraints remain final correctness
boundaries.

## 22. RLS policy matrix

Eleven new `gmi_auth_function_owner` policies cover SELECT/INSERT/UPDATE on
users, external identities, and application sessions plus SELECT/UPDATE on the
registration-control singleton. Together with the fourteen historical policies,
the exact head contains 25 enabled and forced policies. Update policies expose
only the lock-only column boundary granted by the migration.

## 23. ACL and SECURITY DEFINER hardening

The migration creates no role or login. It grants exact column-level privileges
to the existing auth function owner, grants only function EXECUTE to
`gmi_auth_runtime`, revokes PUBLIC EXECUTE, fixes ownership, uses `STRICT`,
`VOLATILE`, `PARALLEL UNSAFE`, and a trusted fixed search path, and exposes no
direct auth-runtime table access.

## 24. Upgrade preconditions/order

Upgrade fails closed unless the exact `g16j0005` schema, ownership, roles,
memberships, functions, grants, empty target activation state, and immutable
historical migration hashes are present. It then validates capability authority,
creates/changes relational objects, installs RLS and ACLs, creates/hardens the
function, and validates the exact final catalog before Alembic advances the
version row.

## 25. Untouched-state-only downgrade

Downgrade to `g16j0005` is permitted only when the singleton is unchanged, all
new attempt and audit linkage is absent, no G16M event or local failure category
exists, no dependent object exists, and the exact current head catalog is
present. Any successful activation, committed local failure, control change, or
external dependency rejects the whole downgrade transaction. No `CASCADE` or
conditional DDL is used.

## 26. Historical migration immutability

The SHA-256 hashes of `g16b0001`, `g16c0002`, `g16g0003`, `g16i0004`, and
`g16j0005` remain exactly their pushed values. G16M neither rewrites history nor
creates a branch or merge revision.

## 27. Real PostgreSQL acceptance

The canonical verifier passed on task-owned PostgreSQL 18.6
(`server_version_num = 180006`) with the exact 6/65/30/25/7 catalog, all stable
role/login/membership/Engine-family counts, the full historical and G16M
behavioral matrix, `mandatory skips: 0`, downgrade/re-upgrade acceptance, and
complete cleanup.

## 28. Privacy and safe output

The verifier reads only `GMI_TEST_DATABASE_URL`, emits bounded version, count,
and pass/fail fields, and maps failures to closed safe categories. It does not
print URLs, passwords, tokens, digests, UUIDs, subjects, normalized emails,
metadata, local paths, SQL text, exception text, role suffixes, or database
names.

## 29. Cleanup

Real acceptance uses an exclusive task-owned database and task-scoped roles.
Success and failure paths remove verification rows and objects, restore
bootstrap privileges, dispose all four role-specific runtimes, remove task roles,
and verify cleanup. Task-created container/image cleanup is an external delivery
step, not repository authority.

## 30. AuthDB-2B/3/4 exclusions

Existing-binding sign-in, repeat issuance, the ten-session maximum and eviction,
session renewal/rotation/revocation composition, BFF routes, Cookies, CSRF,
account lifecycle, abuse controls, operator mutations, and report/project
PostgreSQL persistence remain outside G16M. AuthDB-2B remains descriptive,
unapproved, unimplemented, and without a final phase number; AuthDB-3/4 remain
future.

## 31. Provider-neutral/Auth0/BFF sequencing

Future provider-neutral services must verify Auth0 material and produce the
opaque inputs before calling this foundation. Later BFF composition may use that
service and a separately approved application-session boundary. G16M performs no
Auth0 network call and does not make hosted signup usable.

## 32. Compatibility and non-goals

No dependency, lockfile, configuration, provider SDK, crypto library, API route,
health capability, frontend, WebExtension, public schema, filesystem record, or
source/model behavior changes. The fixed v0.9 tag and Release remain unchanged.

## 33. Verification results

Repository Environment Setup and `pip check` passed. Ruff format/lint passed 262
Python files; strict mypy passed 246 source/test files; and the focused G16M,
historical-migration, role, UoW, config, offline-contract, and 30/30 inventory
suite passed 147 tests. Independent clean and exact seven-variable-hostile full
pytest each passed 2,577 tests. Clean and hostile canonical offline CLI each
passed seven paths/eight outputs with mock/fixture authority, outbound guard
active, and zero provider calls. Alembic heads/history and bidirectional offline
SQL, immutable predecessor hashes, mapping no-drift, absent/unreachable database
no-connect startup, and exact 30/30 preservation passed. The canonical
PostgreSQL 18.6 verifier passed the exact 6/65/30/25/7 inventory, all behavioral
matrices, mandatory skips zero, and cleanup. Frontend, WebExtension, browser,
live-provider, Auth0, hosted, and managed-PostgreSQL gates are `OMITTED — NOT
PASSED` because they are outside this slice.

## 34. Delivery

The approved path is one local-only feature branch, one material commit, direct
fast-forward into local `main`, first push and reconciliation, then the compact
two-file status correction and second push. No pull request, merge commit, force
push, tag, Release, asset, or repository-metadata change belongs to G16M.

## 35. Later G16N planning relationship

[G16N](phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later closes the planning-only decomposition of G16M's AuthDB-2B exclusion. It
freezes future linear child `g16n0007` for existing-binding sign-in, repeat
application-session issuance, and a hard maximum of ten active sessions without
eviction. Eviction remains a descriptive, separately approved follow-on without
a revision or final phase number. G16M's implemented `g16l0006` foundation and
verification results remain unchanged; G16N creates no migration or runtime.

## 36. Later G16O implementation relationship

[G16O](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements exactly G16N's hard-cap first sub-slice as child `g16n0007`,
preserving G16M's activation function, gateway behavior, historical migration,
and acceptance evidence. G16O adds existing-binding sign-in and repeat issuance
without eviction but remains uncomposed; the current application stays
filesystem-backed 30/30. Stable least-recently-seen eviction remains unapproved.

## 37. Later G16Q implementation relationship

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later evolves only G16O's count-ten sign-in behavior at `g16p0008`, preserving
G16M's activation function, migration and evidence. No activation, provider,
BFF or current-application composition changes.

## 38. Later G17Q Runtime-4 activation relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later preserves G16M's implemented activation function and exact activation
replay-v1 field ownership while freezing its future provider-neutral caller.
G17R would supply the normalized-email collision key plus dedicated keyed lock
and replay primitives. G17Q exactizes the unimplemented caller encoding to
unsigned 32-bit text/bytes lengths while preserving the v1 domain and field
order; the database still treats the digest as opaque. G17S would route sign-up
through the unchanged activation function, validate exact result parity, commit
database-owned success or local-unavailable state, and publish a private
credential intent
only after definite commit and close. This later relationship changes no
G16M migration, function, persistence contract, runtime evidence, or current
filesystem-backed 30/30 composition.

## 39. Later G17R activation replay implementation relationship

[G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later implements the dedicated-key activation-v1 replay digest as a pure
direct-module helper. Fixed UUID/lock/time fields remain raw; each variable text,
normalized-email, session-digest, or canonical safe-metadata JSON field receives
exactly one unsigned 32-bit byte-length prefix. This is variable-only framing,
not sign-in-v2 every-field framing, and performs no double prefix. The existing
activation database function, gateway, UoW, migration and historical evidence
are unchanged; G17S later implements the exact caller.

## 40. Later G17S activation-caller implementation relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later implements the uncomposed application caller of G16M's existing
activation function. It uses one activation-v1 replay digest, passes only the
session digest to persistence, commits exact activated/unavailable outcomes, and
publishes a private credential intent only after activated commit and UoW close.
No `g16l0006` migration, function, gateway, UoW, or historical evidence changes.
