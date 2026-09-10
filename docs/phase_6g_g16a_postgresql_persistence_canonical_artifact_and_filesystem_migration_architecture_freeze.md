# Phase 6G-G16A — PostgreSQL Persistence, Canonical Artifact, and Filesystem Migration Architecture Freeze

## 1. Classification and authority

Phase 6G-G16A is an approved docs-only, planning-only database-and-migration
architecture governance slice subordinate to the [Phase 6G-G15 product and
operating-model authority](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md).
G15 remains the current overall revised-v1.0 authority and continues to select
**Bounded Hosted Research Workspace v1.0** under **Model H — Privately Hosted
Individual-Account v1.0**. G16A is the current authority only for PostgreSQL
persistence, canonical artifacts, repository and transaction boundaries,
filesystem migration, database verification, and database recovery.

**2026-09-10 G17AK supersession:** the selected hosted product contains only
accounts and automatic-report workflows. Project logical schemas, repositories,
continuity and Project-only migration below are retained legacy/future reference,
not Minimum, scheduled implementation or predecessors of BFF, report migration
or release. The original Project G17AK proposal was withdrawn before implementation.
[G17AK](phase_6g_g17ak_v1_report_only_cutover.md) retains all applicable canonical
report, ownership, transaction, export/delete and recovery controls. Actual held
legacy data still needs a custody disposition; no inventory or cutover runs here.

This document freezes selected future architecture. It creates no database,
connection, package, SQLAlchemy model, Alembic environment or revision,
repository adapter, importer, authentication behavior, provider integration,
hosted deployment, API operation, health capability, public schema, report
contract, or runtime persistence change. The shipped product remains the local,
filesystem-backed 30-operation/30-health-capability runtime. Gate 2 remains
mandatory, not approved, and not started.

## 2. G15 relationship and roadmap correction

G15 correctly states that provider-method work may proceed in parallel with
authentication and database planning, but its original dependency diagram placed
provider-method decisions after the authentication foundation. That was a
non-runtime planning-diagram inconsistency. G16A corrects it prospectively without
changing G15's selected product, operating model, authentication direction,
PostgreSQL direction, source portfolio, gates, or non-goals.

The corrected authority distinguishes three boundaries:

- auth/security architecture, PostgreSQL/migration architecture, and provider-
  method decisions are independently eligible planning tracks from G15;
- provider-method decisions do not depend on authentication implementation; and
- a provider runtime requires its accepted method plus bounded database and
  authentication foundations, including user ownership, secrets, quota/cost,
  and persistence contracts.

G16A closes only the PostgreSQL/migration architecture node after delivery. It
implements no database runtime.

## 3. Current persistence baseline

The current runtime has three independent persistence owners:

| Current domain | Current owner | Current boundary |
| --- | --- | --- |
| Automatic Report History | `AutomaticReportHistoryService` → `AutomaticReportHistoryStorage` | Explicit report-history filesystem root |
| Project Records | `ProjectPersistenceService` → `LocalJsonStorage` | Independent Project Records filesystem root |
| Manual Intake draft | React browser state | One same-origin `localStorage` value |

Automatic Report History currently owns immutable public Markdown bytes,
immutable canonical public JSON bytes, strict result metadata, manifest and
artifact hashes, metadata-v1 readability, metadata-v2/lineage-v2 new-save
authority, root/parent/generation continuity, global latest-five active records,
idempotent replay/conflict handling, transaction reconciliation, and cleanup-
pending behavior.

Project Records currently own `ProjectManifest`, `InputReference`, `RunRecord`,
safe analysis trace, input-review metadata, and the optional bounded
`ResultSnapshot` plus `DecisionRecord` continuity bundle. They do not retain raw
uploads or a full generated report snapshot. The Manual Intake draft remains
browser-local and is not a Project Record.

These filesystem adapters remain the current runtime and future read-only
migration-source adapters until separately approved runtime slices replace their
composition. Nothing in G16A reinterprets them as PostgreSQL-backed.

## 4. Selected PostgreSQL architecture

The revised-v1.0 persistence direction is frozen as follows:

| Concern | Selected direction |
| --- | --- |
| Primary database | PostgreSQL |
| Application access | Synchronous SQLAlchemy 2.x ORM/Core boundary |
| Driver | psycopg 3 synchronous driver |
| Schema migration | Alembic |
| Application schema | Dedicated `gmi` schema |
| Transaction model | Explicit unit of work over one SQLAlchemy `Session` |
| Tenant isolation | Mandatory per-user predicates plus PostgreSQL RLS defense in depth |
| Canonical report artifacts | PostgreSQL `BYTEA` |
| Structured metadata | Relational columns and bounded `JSONB` |
| Existing local adapters | Current runtime and read-only migration-source readers |
| Integration semantics | Real PostgreSQL; SQLite is not an acceptance substitute |

The synchronous service/application architecture is retained. G16A does not
select async SQLAlchemy, `asyncpg`, SQLite for production or database-integration
acceptance, object storage for revised-v1.0 report artifacts, database triggers
for domain publication logic, PostgreSQL native enum types, automatic startup
migration, or a filesystem/PostgreSQL dual-write runtime.

## 5. Module ownership, repository ports, and unit of work

The selected future module ownership is conceptual; these files and directories
do not exist because of G16A:

| Future location | Ownership |
| --- | --- |
| `backend/src/game_market_intel/storage/ports.py` | Repository protocols and persistence result contracts |
| `backend/src/game_market_intel/storage/unit_of_work.py` | Transaction-scoped repository ownership and commit/rollback boundary |
| `backend/src/game_market_intel/storage/postgresql/` | SQLAlchemy mappings, PostgreSQL repositories, session factory, RLS context, database-error translation, and integrity validation |
| `backend/alembic.ini` and `backend/alembic/` | Schema-only and explicitly reviewed data-migration revisions |
| `services/report_history.py` | Automatic-report normalization, publication eligibility, lineage, and history-use-case authority |
| `services/projects.py` | Project Records request normalization, continuity validation, and use-case authority |
| FastAPI routes | Strict delivery mapping only; no direct SQL or ORM ownership |

A future composition root injects repositories and a unit of work. ORM rows do
not become public API or domain models, and Active Record is not selected.

The conceptual repository ports are:

- `AutomaticReportHistoryRepository`: explicit-owner `save`, `list`, `read`,
  regeneration-descriptor/context read, `delete`, and integrity/reconciliation
  check;
- `ProjectRecordRepository`: explicit-owner project creation, completed-bundle
  creation, project listing/read, run-decision-context read, and deletion;
- `AccountRepository`, `ExternalIdentityRepository`,
  `ApplicationSessionRepository`, and `InvitationRepository`: durable account,
  identity, session, and invitation state only;
- `MigrationBatchRepository`: staged import batch and item lifecycle;
- `ProviderUsageRepository`: bounded provider usage metadata; and
- `AuditEventRepository`: safe security and lifecycle events.

Every user-owned repository operation requires an internal `owner_user_id`.
Repositories do not decide report eligibility, public schema validity, fact or
claim correctness, source trust, regeneration scope, retention wording, OIDC
protocol flow, cookie construction, CSRF policy, password handling, email
delivery, or authorization-policy prose.

`PersistenceUnitOfWork` owns one SQLAlchemy `Session`. Repositories never commit
independently; the service/use-case boundary chooses commit or rollback; every
exception rolls back; and adapter errors are translated before crossing the
storage boundary. No SQL statement or parameter may enter a public error. A unit
of work never spans a provider, model, browser, or other network call.

## 6. Schema conventions

The selected logical conventions are:

| Concern | Convention |
| --- | --- |
| New infrastructure identifiers | PostgreSQL `UUID` |
| Existing public/storage identifiers | `TEXT` with explicit pattern/check constraints |
| Timestamps | `TIMESTAMPTZ`, projected by the application as UTC |
| Canonical artifact bytes | `BYTEA` |
| Artifact SHA-256 | Lowercase 64-character hexadecimal `TEXT` |
| Session/invitation token hashes | `BYTEA`; raw token never persisted |
| Bounded structured metadata | `JSONB` |
| Status/type values | `TEXT` plus named `CHECK` constraints |
| Constraint/index names | Deterministic SQLAlchemy/Alembic naming convention |
| Business timestamps | Application supplied unless explicitly database-owned |

Database-generated public report, project, and run IDs are not selected.
PostgreSQL native enum types are not selected so provider, report, and status
values remain migration-manageable.

The database must not store raw Steam reviews, reviewer identity, raw provider
responses, raw model payloads, prompt content, credentials, API keys, database
passwords, OIDC access or refresh tokens, cookie values, plaintext session or
invitation tokens, private filesystem paths, browser capsules, or full uploads.

## 7. Logical relational model

This section is a logical architecture contract, not executable DDL. All
owner-scoped foreign keys and uniqueness rules include the owner identity so a
relationship cannot cross users.

### Account and session foundation

| Table | Required logical fields | Keys and invariants |
| --- | --- | --- |
| `gmi.users` | `user_id UUID`, `role TEXT`, `status TEXT`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`, nullable `deleted_at TIMESTAMPTZ` | `user_id` primary key; role is `user` or `operator_admin`; status is `active`, `disabled`, `deletion_pending`, or `deleted`; no password hash |
| `gmi.external_identities` | `external_identity_id UUID`, `user_id UUID`, `issuer TEXT`, `subject TEXT`, nullable `normalized_email TEXT`, `email_verified BOOLEAN`, `created_at TIMESTAMPTZ`, `last_seen_at TIMESTAMPTZ` | Primary key on `external_identity_id`; foreign key to the owning user; unique `(issuer, subject)`; email is a provider snapshot, not identity authority |
| `gmi.invitations` | `invitation_id UUID`, `invited_email TEXT`, unique `token_hash BYTEA`, `created_at TIMESTAMPTZ`, `expires_at TIMESTAMPTZ`, nullable `consumed_at TIMESTAMPTZ`, nullable `consumed_by_user_id UUID`, nullable `revoked_at TIMESTAMPTZ` | Primary key on `invitation_id`; raw token never stored; consumed-user relationship is explicit and owner-safe |
| `gmi.application_sessions` | `session_id UUID`, `user_id UUID`, unique `session_token_hash BYTEA`, `created_at TIMESTAMPTZ`, `last_seen_at TIMESTAMPTZ`, `idle_expires_at TIMESTAMPTZ`, `absolute_expires_at TIMESTAMPTZ`, nullable `revoked_at TIMESTAMPTZ`, nullable `revocation_reason TEXT`, `rotation_counter INTEGER`, `safe_client_metadata JSONB` | Primary key on `session_id`; owner foreign key; raw token never stored; no persistent OIDC access or refresh token selected |

If persistent OIDC tokens are later required, encrypted-secret storage needs a
separate decision.

### Project Records — legacy/future reference, not selected for hosted v1.0

| Table | Required logical fields | Keys and invariants |
| --- | --- | --- |
| `gmi.projects` | `owner_user_id UUID`, `project_id TEXT`, `manifest_version`, `title`, `created_at`, `updated_at`, bounded `context JSONB`, nullable `import_batch_id`, `activation_state` | Owner-scoped identity `(owner_user_id, project_id)`; activation distinguishes staged from visible records |
| `gmi.project_input_references` | `owner_user_id`, `project_id`, `reference_id`, `ordinal`, `kind`, `display_label`, bounded storage-internal reference, bounded safe `metadata JSONB` | Owner-scoped project/reference identity and ordering; reference remains validated relative metadata, never a server path or object-store locator |
| `gmi.project_runs` | `owner_user_id`, `project_id`, `run_id`, `run_version`, `created_at`, `provider_mode`, `public_json_schema_version`, `safe_analysis_trace JSONB`, nullable `input_review_metadata JSONB`, nullable `import_batch_id` | Owner-scoped run identity and owner-scoped project foreign key |
| `gmi.project_run_input_references` | `owner_user_id`, `project_id`, `run_id`, `reference_id`, `ordinal` | Owner-scoped foreign keys preserve the existing ordered run-to-input-reference relationship |
| `gmi.project_decision_contexts` | `owner_user_id`, `project_id`, `run_id`, snapshot identity/version, decision identity/version, validated `snapshot JSONB`, validated `decision JSONB`, source-payload SHA-256 values, `created_at` | At most the currently allowed bounded continuity bundle; owner-scoped run relationship; no raw upload or full generated report snapshot |

### Automatic reports

| Table | Required logical fields | Keys and invariants |
| --- | --- | --- |
| `gmi.automatic_reports` | `owner_user_id`, `report_id`, `operation`, `report_family`, `saved_at`, `generated_at`, `public_schema_version`, `report_contract_version`, nullable `outer_schema_version`, `research_object_id`, `research_object_title`, `research_object_metadata JSONB`, `metadata_version`, `lineage_version`, `root_report_id`, nullable `parent_report_id`, `generation_number`, `refinement_kind`, nullable `refinement_note`, `scope_sha256`, nullable `parent_snapshot JSONB`, nullable `regeneration_descriptor JSONB`, `source_summary JSONB`, `section_status_summary JSONB`, `provider_summary JSONB`, `safe_operation_metadata JSONB`, `retention_metadata JSONB`, `lifecycle_state`, nullable `retired_at`, nullable `retirement_reason`, nullable `import_batch_id`, `activation_state` | Owner-scoped `(owner_user_id, report_id)` identity; root/parent references are owner-scoped; lifecycle is `active`, `user_deleted`, or `retention_evicted`; staged data is not ordinarily visible |
| `gmi.automatic_report_artifacts` | `owner_user_id`, `report_id`, `artifact_kind`, `media_type`, `content BYTEA`, `byte_count`, `sha256`, `created_at` | Unique `(owner_user_id, report_id, artifact_kind)`; exactly one `markdown` and one `json` artifact for each active report; owner-scoped report foreign key |

Each canonical artifact is non-empty and at most 1,048,576 bytes. The application
checks `byte_count == len(content)`, SHA-256 parity, strict UTF-8 for both kinds,
canonical Markdown shape, public-contract JSON parsing, and exact two-artifact
completeness.

### Migration and safe operations

| Table | Required logical fields | Keys and invariants |
| --- | --- | --- |
| `gmi.migration_batches` | `migration_batch_id UUID`, `owner_user_id UUID`, `source_kind`, `inventory_sha256`, `source_record_count`, `status`, `created_at`, nullable `verified_at`, nullable `activated_at`, nullable `rolled_back_at`, nullable safe failure summary | Status is `planned`, `staging`, `verified`, `activated`, `failed`, or `rolled_back`; source root path is never stored |
| `gmi.migration_items` | `migration_batch_id`, `owner_user_id`, `source_kind`, `source_record_id`, `source_payload_sha256`, nullable `target_record_id`, `status`, nullable safe reason code | Owner-scoped batch relationship; status is `pending`, `staged`, `verified`, `quarantined`, `activated`, or `rolled_back`; no raw payload or path |
| `gmi.provider_usage_events` | `event_id UUID`, `owner_user_id UUID`, `operation`, `provider_family`, `call_count`, nullable safe cost/quota units, `occurred_at`, request correlation ID, safe `metadata JSONB` | Append-only safe usage metadata; no request/response content or credential |
| `gmi.audit_events` | `audit_event_id UUID`, `occurred_at`, `event_type`, nullable `actor_user_id`, nullable `subject_user_id`, request correlation ID, safe `metadata JSONB` | Append-oriented security/lifecycle metadata; no report text, raw evidence, tokens, keys, paths, or SQL parameters |

## 8. Canonical automatic-report artifact authority

**Canonical Markdown and canonical public JSON bytes are the durable report
authority.** Relational and JSONB values are validated indexes, safe summaries,
relationship metadata, and rebuildable query projections. They must never
silently recreate or replace canonical bytes.

A future publication validates the public result before opening a transaction,
locks the owner's retention boundary, inserts one report row and exactly two
artifact rows, validates owner-scoped lineage and scope, enforces per-user
latest-five active retention, retires the exact oldest excess row, removes that
row's artifact bytes, retains its minimal lineage tombstone, and commits
atomically. Provider and model calls complete before that transaction.

A failed transaction exposes no report, partial artifact set, lineage child, or
retention eviction. Reads return the exact stored bytes, never ORM- or JSONB-
reconstructed JSON, and defensively check artifact presence, byte count, hash,
media type, applicable public contract, owner, and active lifecycle.

For revised v1.0 there are no separate relational Source Record, Fact, or Claim
tables. The complete Source Record → Fact → Claim graph remains inside canonical
public JSON, with only bounded report-level summaries in PostgreSQL. This avoids
a competing evidence authority.

## 9. Lineage, retention, deletion, and idempotency

Initial lineage has a null parent, `root_report_id == report_id`, generation zero,
and `refinement_kind == initial`. A same-scope child requires a parent, inherits
the root, uses parent generation plus one, retains the same owner, operation,
family, and scope hash, and includes a validated parent snapshot. A child remains
readable after its parent is deleted or evicted, so the minimal report/lineage row
survives individual retirement while artifact bytes do not.

The selected hosted policy is the latest five active eligible reports **per
user**, replacing the current global policy only in future hosted composition.
Publication locks the owning user row `FOR UPDATE`, inserts the candidate, orders
active reports by `saved_at` descending and `report_id` ascending as the
deterministic tie-breaker, retains the first five, and retires excess oldest rows
within the same transaction. No hidden cross-user retention exists.

User deletion changes an active report to `user_deleted`, records retirement
metadata, removes canonical artifacts, and retains a minimal lineage tombstone.
Retention eviction uses `retention_evicted`. Retired reports are not listable,
reopenable, downloadable, or regenerable.

For the same owner and report ID, exact metadata plus exact artifact bytes and
hashes are an idempotent replay. Any difference is a conflict; overwrite is
forbidden.

Metadata compatibility remains:

- metadata-v1 records are readable, downloadable, and deletable but not eligible
  for same-scope regeneration;
- metadata-v2/lineage-v2 is new-save authority and requires the regeneration
  descriptor and scope hash; and
- metadata-v1 is never rewritten in place.

Legacy/future Project deletion may transactionally remove input references,
runs, run/input relationships, decision contexts and the project row, then append
a safe audit event; this is not a selected hosted v1.0 adapter. The later
account-deletion runtime must revoke sessions first, remove user-owned canonical
artifacts and report/account data, reconcile identities and applicable lifecycle
records, retain or anonymize only policy-approved safe audit records, disclose
backup retention and make no secure-erase guarantee. Actual held legacy data
retains explicit custody/export/delete responsibility after inventory; it does
not require nonexistent hosted Project tables. G16A implements neither deletion
runtime.

## 10. Project Records persistence — unscheduled legacy reference

The historical PostgreSQL target preserves current `ProjectManifest`, `InputReference`, and
`RunRecord` meanings, safe analysis trace, input-review metadata, ordered input
relationships, stable IDs, version checks, and safe storage errors. The optional
continuity record remains the existing bounded snapshot/decision pair only.

Normalized relational and JSONB projections must equal the validated current
models during migration verification. Missing snapshot or decision values are not
invented. Raw uploads, complete normalized input datasets outside the allowed
continuity projection, full public JSON exports, rendered report snapshots,
private paths, and source payloads remain excluded.

## 11. Account and session persistence foundation

The logical account tables support the managed OIDC-compatible direction selected
by G15 but do not implement authentication. The managed identity provider owns
primary credentials, so `gmi.users` stores no password hash. Issuer plus subject
is the external identity authority; normalized email is only a verified/unverified
provider snapshot.

Invitation and application-session tokens are persisted only as hashes. Sessions
have idle and absolute expiry, rotation, revocation, and bounded safe client
metadata. Account/session repositories do not own OIDC flow, cookie attributes,
CSRF policy, email delivery, or authorization policy.

## 12. Transactions, concurrency, RLS, and database roles

Ordinary bounded transactions use PostgreSQL `READ COMMITTED` unless later
evidence establishes a stronger requirement. Explicit row locks are required for
per-user latest-five publication, account lifecycle mutation, migration activation,
and other ownership-critical competing writes.

No transaction spans provider/model/network work, rendering, or unbounded user
interaction. There is no automatic retry after an unknown transaction outcome,
no silent serialization retry, and no write after ambiguous commit without a
read-back.

Future concurrency acceptance must cover same-user simultaneous saves,
different-user simultaneous saves, exact replay, divergent conflict, save versus
delete, parent/child creation, retention eviction, migration activation, cross-
user access, and session rotation/revocation.

Defense-in-depth RLS is selected for hosted user-owned tables. Future request flow
authenticates the user in the FastAPI BFF, opens a transaction, sets a transaction-
local application user context equivalent to `app.current_user_id`, executes an
owner-scoped repository query, and ends the transaction so the context disappears.
Application `owner_user_id` predicates remain mandatory; RLS is not a replacement
for authorization tests.

Database roles are separated:

- the runtime role is `NOBYPASSRLS`, least-privilege, and has no DDL;
- the migration role performs controlled schema migration and is not used by
  application requests; and
- the backup/restore role is separately controlled and is not used by application
  requests.

Operator/admin actions use explicit purpose-limited service methods and safe audit
events. The ordinary runtime role never receives blanket `BYPASSRLS`.

[Phase 6G-G16E](phase_6g_g16e_transaction_scoped_ownership_context_database_role_grant_pre_auth_resolution_and_row_level_security_architecture_freeze.md)
is now the exact subordinate authority for role topology, transaction-local
context, pre-auth functions, per-table RLS, Alembic versus deployment/IaC
ownership, managed-PostgreSQL portability, and the real-database security test
matrix. G16A's broad selection of explicit owner predicates plus RLS, a
`NOBYPASSRLS` runtime, separate migration and backup roles, and short transactions
remains unchanged. G16E is planning only and implements none of those controls.

[Phase 6G-G16G](phase_6g_g16g_four_table_row_level_security_pre_auth_projection_functions_and_cross_user_security_acceptance.md)
is the later implemented runtime-slice-2 authority under G16E. Together with
G16F/G16F.1 runtime slice 1, it implements the account-table role/context/pool,
ownership/grant, four-table ENABLE/FORCE RLS, nine-policy, three-pre-auth-function,
concrete resolver/read-only UoW, and real cross-user/concurrency security
foundations. It does not implement authentication, FastAPI composition, report or
Project Records PostgreSQL persistence, filesystem migration, recovery, or
deployment, so G16A's remaining contracts are unchanged.

[Phase 6G-G16F.1](phase_6g_g16f_1_migration_executor_function_owner_role_transition_and_schema_privilege_feasibility_correction.md)
prospectively corrects the migration-feasibility detail without changing this
document's canonical-artifact, filesystem-migration, backup, or recovery
contracts. Deployment/IaC must grant environment-database `CREATE` without grant
option to `gmi_schema_owner`. A future database-local migration may grant exact
schema `USAGE, CREATE` without grant option to the dedicated function owners.
The migration session needs an explicit `SET TRUE` chain from its login through
`gmi_schema_owner` to each function owner and must create a function while that
owner role is current.

For a future upgrade from `g16c0002`, exact existing `gmi` schema and four-table
ownership is inspected before any transfer. Transfer is permitted only when the
migration session currently owns the exact known object and has a valid `SET`
chain to `gmi_schema_owner`. An unexpected owner is a stop condition: there is no
superuser fallback, broad ownership rewrite, or cascading ownership rewrite.
G16F.1 itself implements no production transfer or migration revision. G16G
later implements the bounded exact-object transition in `g16g0003`, rejects mixed
or unexpected ownership, and preserves ownership across asymmetric downgrade.

## 13. Alembic and schema evolution

The target has one Alembic environment and exactly one linear head at every
accepted delivery. Migrations use deterministic constraint naming, are reviewed in
Git, and become the only schema-change path after the database foundation ships.

Production application startup never runs `alembic upgrade`, `CREATE TABLE`,
`ALTER TABLE`, or automatic `metadata.create_all`. Deployment applies migrations
as a separate controlled step with a role distinct from application runtime.

Schema evolution uses expand/backfill/contract:

1. expand with backward-compatible schema;
2. backfill through a bounded, resumable, observable data migration;
3. cut application reads/writes over to the accepted schema; and
4. contract old structure only in a later separately accepted migration.

A destructive schema change requires backup, restore proof, compatibility and
rollback plans, and separate approval. Alembic downgrade is a production rollback
only when the revision is explicitly reversible, no incompatible write occurred,
and the rollback was tested. Otherwise use a forward corrective migration or an
approved restore/PITR runbook. Application rollback never automatically downgrades
the database.

## 14. Filesystem migration state machine

Migration is an explicit administrator/CLI process, not a public API or startup
side effect. The selected state machine is:

```text
inventory
→ plan
→ stage
→ verify
→ activate
→ cutover
```

Quarantine is available for unsupported or invalid items, rollback is available
before activation, and restore/PITR governs unsafe post-activation state.

| State | Required behavior |
| --- | --- |
| Inventory | Read explicitly approved Report History roots strictly read-only; inventory supported bundles, versions, lineage, hashes, byte counts, IDs and cleanup-pending/corrupt/unsupported state; produce a deterministic canonical manifest and SHA-256; persist only digest, counts and safe identities. A separate custody inventory may identify held legacy data without requiring Project PG. |
| Plan | Require one explicitly supplied bootstrap `user_id`; never infer ownership from filesystem user, folders, Git identity, email, provider account, or browser profile |
| Stage | Import under one `migration_batch_id`; keep staged rows invisible; transact per report bundle; exact replay is idempotent; same-ID/different-content conflict stops the batch |
| Verify | Check report counts, stable IDs, versions, exact Markdown/JSON bytes and hashes, lineage, regeneration eligibility, per-user ordering, owner isolation, and prohibited-payload absence |
| Activate | In one transaction make the verified batch ordinarily visible; staged, failed, and rolled-back rows remain hidden |
| Cutover | Disable filesystem writes, take a fresh backup, repeat inventory/delta checks, complete final stage/verify/activate, switch hosted composition to PostgreSQL, and retain old roots read-only |
| Rollback | Before activation remove staged rows and mark the batch rolled back while leaving source roots unchanged; after activation allow automatic rollback only when planned/tested and no post-activation user mutation occurred, otherwise restore/PITR or forward-correct |

No source-root path is stored or logged. There is no indefinite dual-read or dual-
write and no silent filesystem fallback when PostgreSQL is unavailable. Old roots
are not deleted during the first accepted cutover.

Automatic Report History imports only fully valid/reconciled active bundles and
preserves IDs, canonical bytes, timestamps, metadata-v1/v2, lineage-v1/v2,
root/parent/generation, scope hash, v2 regeneration descriptor, and active order.
Cleanup-pending, corrupt, and unsupported bundles are reconciled or quarantined.

Project import is not selected or scheduled. Its retained historical reference
preserves project/run IDs, versions, context, ordered input references, safe trace,
input-review metadata and explicit decision-continuity opt-in if ever approved.
The Manual Intake `localStorage` draft is excluded: there is no browser-profile
discovery, automatic account association, or silent server upload.

## 15. Development, CI, production, and test strategy

Future local development uses one repository-documented real PostgreSQL service,
separate developer databases per worktree/task as needed, and migrations from an
empty database to head. The database secret is backend-only and SQLite is not a
substitute. G16A selects neither Docker, an exact cloud vendor, nor a PostgreSQL
major/patch; the first implementation slice must select and pin one supported
PostgreSQL major for development/CI compatibility.

CI uses an ephemeral real PostgreSQL instance per job, with isolated databases or
schemas for parallel workers. Database-relevant acceptance must cover empty-to-
head upgrade, one-head state, repository CRUD, rollback, concurrency, RLS owner
isolation, retention, lineage, staged migration/activation/rollback, filesystem
import, and backup/restore compatibility. Unit fakes remain acceptable only where
database semantics are irrelevant; repository, transaction, migration, locking,
RLS, and concurrency tests require real PostgreSQL.

The production direction is managed PostgreSQL, private network access, TLS
hostname/certificate verification, a bounded connection pool, least-privilege
runtime and separate migration roles, provider-managed encrypted storage, backup,
and PITR. No exact vendor is selected.

A future hosted backend may name its backend-only connection setting
`GMI_DATABASE_URL`. Missing or invalid configuration fails startup safely with no
filesystem fallback, and the complete value is never printed. G16A changes no
sample environment or configuration file.

## 16. Backup, restore, PITR, rollback, and observability

Hosted acceptance requires automated encrypted backup, PITR, periodic portable
logical export, documented retention/RPO/RTO, an isolated restore environment, a
restore runbook, and application/schema compatibility checks.

A restore drill verifies the Alembic revision/head; users and ownership; intentional
session invalidation; project, run, and decision-continuity counts and
relationships; report counts; exact Markdown/JSON bytes and hashes; lineage;
per-user latest five; deleted/evicted tombstones; RLS isolation; and migration-
batch state. Backup success without a completed restore drill is not release
acceptance. Code rollback and database rollback remain separate decisions.

Safe future metrics may cover pool utilization, connection acquisition latency,
transaction duration, safe-operation query latency, deadlock/serialization counts,
migration duration/item counts, publication success/failure, retention evictions,
artifact integrity failures, authorization/RLS denials, and backup/restore status.

Logs and public errors exclude SQL parameters containing user data, report
Markdown/JSON, Project Record content, raw source/provider/review/model/browser
material, tokens, credentials, the database connection value, and filesystem
roots. Safe errors expose only a bounded category, request correlation ID, and
retryability when known; they omit SQL, unnecessary constraint/table detail,
stack traces, and paths.

## 17. Corrected dependency graph and implementation decomposition

```mermaid
flowchart TD
    G15["G15 planning rebaseline"]
    G16A["G16A PostgreSQL architecture<br/>closed planning"]
    G16B["G16B workspace and empty schema<br/>implemented"]
    G16C["G16C four account tables<br/>implemented"]
    G16D["G16D repositories and UoW<br/>implemented"]
    G16E["G16E ownership and RLS<br/>closed planning freeze"]
    DB1["Future database-security slice 1<br/>not approved / not implemented"]
    DB2["Future database-security slice 2<br/>not approved / not implemented"]
    AUTHPLAN["Auth-provider and session planning"]
    AUTHDBPLAN["G16J AuthDB decomposition<br/>closed planning / no runtime"]
    AUTHDB1["AuthDB-1 attempt/audit foundation<br/>not approved / not implemented"]
    METHODS["Provider-method planning"]
    AUTH["Authentication runtime<br/>not implemented"]
    REPORTS["Automatic Report History PostgreSQL<br/>not implemented"]
    PROJECTS["Project PG — not selected / unscheduled<br/>legacy reference only"]
    MIGRATION["Report History migration<br/>not implemented"]
    RECOVERY["Backup / restore / PITR<br/>not implemented"]
    SOURCES["Provider runtimes<br/>not implemented"]
    HOST["Future hosted deployment<br/>not implemented"]
    FORMATIVE["Future formative internal usability<br/>not started"]
    GATE2["Future formal Gate 2<br/>not approved / not started"]
    GATE3["Future Gate 3<br/>not started"]
    GATE4["Future Gate 4<br/>not started"]
    GATE5["Future Gate 5<br/>not started"]
    GATE6["Future Gate 6<br/>not started"]

    G15 --> G16A
    G16A --> G16B
    G16B --> G16C
    G16C --> G16D
    G16D --> G16E
    G16E --> DB1
    DB1 --> DB2

    G15 --> AUTHPLAN
    G16E --> AUTHPLAN
    AUTHPLAN --> AUTHDBPLAN
    AUTHDBPLAN --> AUTHDB1
    G15 --> METHODS
    G16E --> METHODS

    DB2 --> AUTHDB1
    AUTHDB1 --> AUTH
    AUTH --> REPORTS
    REPORTS --> MIGRATION
    MIGRATION --> RECOVERY

    METHODS --> SOURCES
    DB2 --> SOURCES
    AUTH --> SOURCES

    RECOVERY --> HOST
    AUTH --> HOST
    SOURCES --> HOST

    HOST --> FORMATIVE
    FORMATIVE --> GATE2
    GATE2 --> GATE3
    GATE3 --> GATE4
    GATE4 --> GATE5
    GATE5 --> GATE6
```

G16A remains the broad PostgreSQL persistence and migration authority. G16B
through G16D have delivered the workspace, four-table relational, and repository/
unit-of-work foundations. G16E is the selected subordinate planning freeze for
role topology, transaction-local context, pre-auth functions, per-table RLS,
Alembic/IaC ownership, and security acceptance. Its two future runtime slices are
not approved and not implemented. Auth-provider and provider-method planning
remain independently eligible parallel tracks.

The roadmap now distinguishes delivered foundations from unapproved work:

1. G16B workspace, SQLAlchemy Session, Alembic, and empty-schema foundation —
   delivered;
2. G16C account/identity/invitation/session relational foundation — delivered;
3. G16D persistence records, repositories, adapters, and explicit UoW — delivered;
4. G16E transaction-local ownership, roles/grants, pre-auth, and RLS architecture —
   closed planning authority;
5. G16F/G16F.1 runtime slice 1 and G16G runtime slice 2 — delivered;
6. authentication runtime integration;
7. Automatic Report History PostgreSQL repository and per-user latest-five;
8. Project Records PostgreSQL repository — not selected for hosted v1.0 and
   unscheduled under G17AK; no dependency on this item for subsequent work;
9. filesystem inventory/stage/verify/activate importer and parity rehearsal;
10. backup/restore/PITR acceptance;
11. provider runtimes after their separate method decisions; and
12. hosted deployment integration.

No future phase numbers are assigned. Each future database implementation slice
must remain bounded and must not combine all tables, all repositories, filesystem
migration, authentication, three providers, and deployment.

### Prospective current-state cross-reference: G16I

[G16I](phase_6g_g16i_dormant_invitation_table_persistence_and_pre_auth_surface_removal.md)
later removes the empty dormant invitation surface from current head through
`g16i0004`. G16A's canonical persistence, migration, ownership, artifact,
filesystem transition, backup, recovery, and cutover principles remain unchanged.
The linear history remains reversible: immutable `g16c0002` and `g16g0003`
retain their historical invitation DDL, and downgrade recreates that exact state.

### Subordinate authentication-database contract: G16J

[G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the closed planning-only authority for AuthDB-1 through AuthDB-4 and the exact
future `g16j0005` contract. It is subordinate to G16A for persistence, migration,
ownership, recovery, and cutover principles, and to G16H for provider, public-
registration, opaque-session, Cookie/CSRF, and lifecycle decisions. AuthDB-1 is
limited to two attempt/audit tables, four functions, two roles, a separate auth
Session family, a function-only UoW, six new policies, exact grants, empty-only
downgrade, and real-PostgreSQL acceptance. It is not approved, implemented, or
started and is not a report/Project Records persistence cutover. G16A's report,
project, filesystem, backup, recovery, source, and deployment tracks are
unchanged.

## 18. Compatibility, privacy, and explicit non-goals

G16A preserves the current public API, schemas, report families, evidence graph,
source/fact/claim contracts, history metadata compatibility, Project Records
models, filesystem behavior, and exact 30/30 inventory. Current local adapters
remain current runtime. G16A does not change G13 or G14.2 and does not change any
G15 product, authentication, source, scope, gate, or non-goal decision outside the
prospective roadmap-diagram correction.

This slice does not create or connect to PostgreSQL; add SQLAlchemy, psycopg, or
Alembic dependencies; create models, ports, unit of work, adapters, migrations, or
importers; change a service constructor; implement RLS, auth, accounts, sessions,
or providers; access credentials; run live providers/models/browsers; execute a
database or migration; start Gate 2; deploy; or create a tag or GitHub Release.

The architecture deliberately excludes raw provider/review/model/browser payloads,
credentials, private paths, and full uploads from persistence, migration records,
usage metadata, audit events, logs, and public errors.

## 19. Verification boundary

G16A requires proportional Markdown/static verification only: exact changed-path
scope, complete diff review, staged/worktree equality, headings, balanced fences,
tables, Mermaid syntax and node/edge consistency, links, strict UTF-8 without BOM,
LF/final newline/trailing-whitespace checks, privacy/secret/path scans, authority
consistency, and `git diff --check`.

Ruff, mypy, pytest, offline CLI acceptance, frontend checks/build, WebExtension
checks/build, browser/Chrome/native-download acceptance, PostgreSQL startup or
connection, SQLAlchemy import, Alembic or filesystem migration execution,
backup/restore/PITR, authentication/RLS/deployment testing, and live OpenCritic,
IsThereAnyDeal, Gamalytic, other provider, or model execution are **OMITTED — NOT
PASSED** because this is a planning-only slice.

## 20. Delivery

This subject is delivered only through the approved direct fast-forward docs-only
path with four material Markdown paths and a later compact two-file pushed-status
correction. It is not Release-qualified and changes no runtime artifact.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## Later G16K implementation relationship

[G16K](phase_6g_g16k_authentication_capability_oidc_attempt_and_minimal_security_audit_foundation.md)
later implements the separately approved AuthDB-1 boundary at `g16j0005`. It
remains uncomposed and does not change G16A's canonical-artifact or filesystem-
migration decisions, nor does it provide user-facing authentication.

## Later G16L subordinate migration-contract relationship

[G16L](phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the subordinate planning-only authority for a possible linear `g16l0006`
child of current `g16j0005`. It freezes only the AuthDB-2A activation/first-
session boundary and leaves existing-binding/repeat issuance descriptive. No
migration is created, and G16A's report/project canonical-artifact, filesystem-
migration, cutover, backup, and recovery authority is unchanged.

## Later G16M subordinate implementation relationship

[G16M](phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
later implements only the G16L AuthDB-2A `g16l0006` database/persistence
foundation. It leaves G16A's report/project canonical artifacts, filesystem
migration, cutover, backup/restore/PITR, and deployment contracts unchanged.
The current application remains filesystem-backed 30/30 and AuthDB-2B remains
unapproved and unimplemented.

## Later G16N subordinate migration-contract relationship

[G16N](phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the subordinate planning-only authority for a possible linear `g16n0007`
child of current `g16l0006`. It freezes existing-binding sign-in, repeat
application-session issuance, and the hard ten-active-session maximum without
eviction; eviction remains a separately approved descriptive follow-on. G16N
creates no migration and leaves G16A's report/project canonical artifacts,
filesystem migration, cutover, backup/restore/PITR, and deployment contracts
unchanged. The current application remains filesystem-backed 30/30.

## Later G16O subordinate implementation relationship

[G16O](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements the exact G16N `g16n0007` hard-cap, no-eviction child as an
uncomposed database/persistence foundation. It leaves G16A's report/project
canonical artifacts, filesystem migration, cutover, backup/restore/PITR, and
deployment contracts unchanged. The current application remains filesystem-
backed 30/30; stable least-recently-seen eviction remains unapproved.

## Later G16P subordinate migration-contract relationship

[G16P](phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition_and_exact_migration_contract_freeze.md)
is the subordinate planning-only authority for future linear child `g16p0008`
over implemented `g16n0007`. It freezes in-place stable least-recently-seen
count-ten eviction, exact revocation/audit/replay/ACL semantics, preserve-
compatible downgrade guards, and a future PostgreSQL 18.6 verifier contract.
G16P creates no migration or runtime. It leaves G16A's report/project canonical
artifacts, filesystem migration, cutover, backup/restore/PITR, and deployment
contracts unchanged; current head remains `g16n0007` and the current application
remains filesystem-backed 30/30.

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements `g16p0008` without changing G16A's canonical-artifact,
filesystem-migration, cutover, recovery, or deployment decisions. The
implementation remains uncomposed and the application remains filesystem-backed
30/30.

## Later G16R subordinate migration-contract relationship

[G16R](phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the subordinate planning-only authority for future linear child
`g16r0009` over implemented `g16p0008`. It freezes a zero-structural-
expansion AuthDB-3A contract with two function-only auth mutations, exact
locking/audit/ACL semantics, fail-closed downgrade guards, and future PostgreSQL
18 acceptance. It leaves G16A's report/project artifacts, filesystem migration,
cutover, backup/restore/PITR, and deployment contracts unchanged. No revision or
runtime is created; the application remains filesystem-backed 30/30.

## Later G16S current-session lifecycle implementation relationship

[G16S](phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md)
later advances the implemented database-security foundation to `g16r0009` with
two function-only current-session mutations. It does not compose application
persistence, migrate filesystem artifacts, change canonical-artifact authority,
or alter G16A's cutover, backup, recovery, and deployment gates.

## Later G16T subordinate rotation-contract relationship

[G16T](phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later freezes only future linear child `g16t0010` over implemented
`g16r0009`: in-place same-row session rotation, exact old/new digest and lock
contract, one audit/ACL/EXECUTE delta, no grace, and guarded downgrade. It
creates no revision or runtime and leaves G16A's canonical-artifact,
filesystem-migration, cutover, backup/restore/PITR, and deployment authority
unchanged. The application remains filesystem-backed 30/30.

## Later G16U subordinate rotation implementation relationship

[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements that exact contract at linear head `g16t0010`. It adds one
uncomposed function-only same-row rotation operation and changes no canonical-
artifact, filesystem-migration, cutover, backup/restore/PITR, deployment, or
FastAPI composition authority. The application remains filesystem-backed 30/30.

## Later G16V subordinate owner-session contract relationship

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later freezes future linear child `g16v0011` as the exact AuthDB-3C owner-
session management contract: a safe authenticated read projection, narrower
authenticated session grants, and two function-only revocation mutations. It
creates no revision or runtime and changes no canonical-artifact, filesystem-
migration, cutover, backup/restore/PITR, deployment, or FastAPI composition
authority. Current head remains `g16t0010` and the application remains
filesystem-backed 30/30.

## Later G16W subordinate owner-session implementation relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements the G16V contract at linear head `g16v0011`. Its safe summary,
authenticated privilege narrowing, and two function-only revocations remain an
uncomposed PostgreSQL foundation. G16A's canonical-artifact, filesystem-
migration, cutover, backup/restore/PITR, deployment, and FastAPI-composition
authority is unchanged; the current application remains filesystem-backed
30/30.
