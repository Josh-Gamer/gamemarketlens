# Phase 6G-G17AI - Owner-Isolated PostgreSQL Automatic Report History Foundation

## 1. Approval, authority and evidence boundary

The user explicitly approved this bounded backend/database implementation slice.
This is not a docs-only freeze, Auth0 proof expansion, or a complete PostgreSQL
Report History launch. The starting pushed main is B:

- SHA: 28227df5955d1f9659b489a0c0c62240fe498513
- Title: docs: record Phase 6G-G17AH push status
- Tree: 70d5e76a35dfd75f60c60c13db5d7facbc2eeebe
- Sole parent: cb0e97ba0b1b1de2ad605b77637d894e1443160e
- G17AH authority blob: a4af7476e1485e997d8d0468b7ef025c4e31bd0a
- Local feature: codex/phase-6g-g17ai-pg-report-history-foundation

The supplied independent G17AH review accepted its docs-only delivery/rebaseline
closure and found Report History foundation ready for specific implementation
approval. It did not rerun tests/static/native/DB checks, inspect local worktrees,
rehash private evidence, or audit the whole repository. It is supplied review
evidence, not acceptance executed by this coding agent.

[G15](../../phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
owns Model H and product tiers.
[G16A](../../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
owns canonical artifacts, PostgreSQL, repository/UoW, migration, retention and
recovery.
[G17AH](../../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
remains the unique current release-critical, restricted Auth0 profile, 34-row
disposition and DA1-DA6 authority. This slice's explicit implementation prompt
fixes the finite schema and delivery contract; G17AH did not contain executable
DDL for these new objects.

The user additionally approved two contributor-rule changes during execution:
explicit UTF-8 transport for UTF-8 child-tool pipes, and bounded retries for an
authorized Windows errno 22 text write only when immediate readback proves the
existing file entirely unchanged. These narrowly extend AGENTS.md beyond the
original short current-relationship update. Unknown causes stay unknown;
partial/unreadable files, access denials, policy rejections and other unknown
write failures remain stop conditions. The existing three-attempt 2/5/10-second
limit and cross-continuation attempt accounting remain.

## 2. Finite implementation and unchanged application boundary

The new adapter-private AutomaticReportRow and AutomaticReportArtifactRow live
in storage/postgresql/report_history_models.py. They inherit PostgresqlBase and
register with the existing POSTGRESQL_METADATA through the PostgreSQL package.
They introduce no second metadata/Base, import-time connection, filesystem or
service import, ORM relationship/cascade, repository, port, facade or Session
escape hatch. Existing export order is preserved with two additional private
Row exports; authentication's 28 ordered exports remain unchanged.

The only new linear revision is g17ai0012, with down_revision g16v0011, no branch
labels and no dependencies. Its file is
backend/alembic/versions/g17ai0012_add_automatic_report_history_foundation.py.
The old eleven migration bytes are independently hashed from B and frozen in
the new migration and unit owner. No old revision is edited.

The application remains filesystem-backed at its existing 30 operations and
30 health capabilities. AutomaticReportHistoryService(storage_root, ...) and
the current filesystem storage/public models/API/React remain unchanged.
No PostgreSQL-backed constructor, configuration switch, Engine creation,
startup migration, service dependency injection or BFF composition is added.
A user cannot yet save, reopen, download, delete or regenerate a report through
this PostgreSQL foundation.

No provider/model/network collection, Auth0/Resend/Terraform resources, production
database, deployment, Project Records persistence, filesystem migration,
AuthDB-4/operator/account deletion, new source runtime, tag or Release is in
scope.

## 3. Exact storage contract

Both new relations are ordinary persistent tables in gmi. All IDs, timestamps
and state are explicit caller inputs. There are no Python column defaults,
server defaults/on-update values, generated/identity columns, sequences, native
enums, triggers, views, functions, extensions or partitions in the migration.

### automatic_reports: 30 columns in mapping/DDL order

| Column | SQL type | Nullable |
| --- | --- | --- |
| owner_user_id | UUID | No |
| report_id | TEXT COLLATE "C" | No |
| operation | TEXT | No |
| report_family | TEXT | No |
| saved_at | TIMESTAMPTZ | No |
| generated_at | TIMESTAMPTZ | No |
| public_schema_version | TEXT | No |
| report_contract_version | TEXT | No |
| outer_schema_version | TEXT | Yes |
| research_object_id | TEXT | No |
| research_object_title | TEXT | Yes |
| research_object_metadata | JSONB | Yes |
| metadata_version | SMALLINT | No |
| lineage_version | SMALLINT | No |
| root_report_id | TEXT COLLATE "C" | No |
| parent_report_id | TEXT COLLATE "C" | Yes |
| generation_number | INTEGER | No |
| refinement_kind | TEXT | No |
| refinement_note | TEXT | Yes |
| scope_sha256 | TEXT | No |
| parent_snapshot | JSONB | Yes |
| regeneration_descriptor | JSONB | Yes |
| source_summary | JSONB | Yes |
| section_status_summary | JSONB | Yes |
| provider_summary | JSONB | Yes |
| safe_operation_metadata | JSONB | Yes |
| retention_metadata | JSONB | Yes |
| lifecycle_state | TEXT | No |
| retired_at | TIMESTAMPTZ | Yes |
| retirement_reason | TEXT | Yes |

The primary key is pk_automatic_reports(owner_user_id, report_id).
fk_automatic_reports_owner_user_id_users references users(user_id).
fk_automatic_reports_owner_root_report and
fk_automatic_reports_owner_parent_report reference the same table's composite
owner/report key. All FKs use immediate, NOT DEFERRABLE, MATCH SIMPLE and default
NO ACTION semantics, without cascade. There is no global report_id unique key
or report_id-only foreign key.

Exactly three secondary indexes are selected:

- ix_automatic_reports_owner_active_order: owner_user_id, saved_at DESC,
  report_id ASC; partial predicate lifecycle_state = 'active'.
- ix_automatic_reports_owner_root: owner_user_id, root_report_id.
- ix_automatic_reports_owner_parent: owner_user_id, parent_report_id;
  partial predicate parent_report_id IS NOT NULL.

The 26 report CHECK names use ck_automatic_reports_ plus these exact suffixes:
report_id, operation_family, public_contract, metadata_lineage_versions,
research_object_id, research_object_title, root_report_id, parent_report_id,
generation_number, refinement_kind, refinement_note, scope_sha256, timestamps,
lineage_shape, lifecycle_shape, active_projection, retired_projection,
projection_bytes, and the eight JSONB column names each followed by _shape.

Report/root/non-null parent IDs have exact length 19 and pattern
^report-[0-9a-f]{12}$. Research-object IDs have exact length 17 and pattern
^game-[0-9a-f]{12}$. Scope SHA-256 has length 64 and lowercase-hex shape.
Non-null title length is 1..200; note length is 1..500; generation is
0..1,000,000. Text is not stripped, truncated or re-encoded to pass constraints.

| Operation | Report family |
| --- | --- |
| research_report_igdb_game_profile_run | igdb_game_profile |
| research_report_wikidata_game_profile_run | wikidata_game_profile |
| research_report_igdb_wikidata_game_profile_run | igdb_wikidata_game_profile |
| research_report_igdb_steam_store_profile_run | igdb_steam_store_profile |
| research_report_igdb_steam_store_browser_page_run | igdb_steam_store_browser_profile |
| research_report_igdb_steam_store_player_feedback_run | igdb_steam_player_feedback |
| research_report_igdb_steam_store_player_feedback_browser_page_run | igdb_steam_player_feedback_browser |

These are exact pairs. Public schema is automatic_research_report_v1 and report
contract is general_game_report_v1. The combined operation requires non-null
selected_igdb_wikidata_research_report_v1; the other six require SQL NULL.
Metadata/lineage versions are paired (1,1) or (2,2). No schema3c.3 is migrated.

All non-null timestamps must be finite; retired_at must be >= saved_at.
TIMESTAMPTZ does not preserve or validate an input's original UTC offset.
Application/verifier inputs and normalized readback use UTC. No
generated_at <= saved_at relationship is imposed.

Every non-null JSONB value has its selected top-level type and serialized
projection size <=262144 bytes. source_summary is an array of 1..12 elements;
the other seven are objects. Type-dependent array functions are CASE-guarded.
The sum of all eight COALESCE(octet_length(column::text), 0) values is <=262144.
JSONB(none_as_null=True) maps Python None to SQL NULL; JSON null is rejected.
This storage-projection bound neither changes the canonical 1MiB artifact bound
nor measures the old filesystem metadata file's original bytes.

Initial lineage requires self root, no parent, generation zero and no snapshot.
Rerun lineage requires a distinct non-null parent, distinct root, generation
>=1 and an object snapshot while active. A bounded initial note remains legal.
Active rows require title, all six ordinary safe projections, no retirement
values, and an object regeneration descriptor only for metadata-v2.
Metadata-v1 does not acquire a descriptor or regeneration intent.

A user_deleted or retention_evicted row requires a finite retired_at and the
same non-null retirement_reason. Title, note and all eight JSONB projections
must be SQL NULL. Owner/public IDs, operation/family, versions, business times,
lineage scalars, scope digest and retirement scalars remain. These are minimal
tombstone shapes, not an implemented retirement service.

### automatic_report_artifacts: eight columns

| Column | SQL type | Nullable |
| --- | --- | --- |
| owner_user_id | UUID | No |
| report_id | TEXT COLLATE "C" | No |
| artifact_kind | TEXT | No |
| media_type | TEXT | No |
| content | BYTEA | No |
| byte_count | INTEGER | No |
| sha256 | TEXT | No |
| created_at | TIMESTAMPTZ | No |

pk_automatic_report_artifacts is (owner_user_id, report_id, artifact_kind).
fk_automatic_report_artifacts_owner_report references the composite report key
with the same immediate/default FK semantics. No secondary index is added.

The seven ck_automatic_report_artifacts_ suffixes are report_id, kind,
media_type, content_bounds, byte_count, sha256 and created_at. Markdown pairs
with text/markdown; charset=utf-8, and JSON pairs with application/json.
Content length is 1..1048576 bytes; byte_count has that bound and equals actual
octet length. SHA-256 is lowercase-hex shape only. created_at is finite.

## 4. Ownership, grants, policies and downgrade

Both tables are owned by gmi_schema_owner. Only gmi_authenticated_runtime gains
SELECT, INSERT and DELETE. No UPDATE, TRUNCATE, REFERENCES, TRIGGER, ownership,
grant option, DDL or BYPASSRLS is granted. PUBLIC, pre-auth/auth/operator runtime
and function-owner roles gain no new table access. Existing eight roles, five
login classes, four Engine/Session families and account/auth privileges remain.

ENABLE and FORCE RLS apply to both tables. Each has exactly three PERMISSIVE
command-specific policies for gmi_authenticated_runtime, with names
<table>_authenticated_select, _insert and _delete. SELECT/DELETE use USING;
INSERT uses WITH CHECK. The exact expression is owner_user_id =
NULLIF(pg_catalog.current_setting('app.current_user_id', true), '')::uuid.
No UPDATE policy exists; UPDATE rejection is privilege denial.

RLS provides owner isolation, not active-lifecycle filtering or an arbitrary-SQL
sandbox. Future repositories need explicit owner predicates and active filtering.
Trusted request code can set the custom GUC and must not expose SQL/Session/GUC
control to ordinary callers. Composite owner-safe references and safe error
translation prevent foreign-key checks becoming an owner-existence oracle.

Upgrade checks migration authority, schema ownership, existing grants/default
privileges and target absence. It uses transactional DDL, creates no seed data,
does not silently repair unexpected ownership, and never uses IF NOT EXISTS.

Downgrade is empty-only. The controlled migration owner verifies ownership and
takes ACCESS EXCLUSIVE locks on reports then artifacts. On these two locked
tables only, NO FORCE permits a complete owner emptiness check while ENABLE RLS
remains on. FORCE is restored before either refusal or DROP. Any report,
artifact or minimal tombstone rejects downgrade with a fixed safe error and
transaction rollback. Empty removal drops artifacts then reports with RESTRICT.
There is no row_security=off bypass, runtime-principal check, CASCADE, automatic
clearing, or superuser fallback. Production downgrade is not authorized here.

## 5. Validation ownership and limits

SQL owns the explicit scalar/nullable/shape/size/local-lineage constraints,
composite keys, privileges and RLS. It checks only digest shape, not digest
equality or canonical-public-contract validity.

The existing pure normalization and canonical serializer construct synthetic
candidates before the verifier's transactions. Verifier-only validation checks
strict UTF-8, exact Markdown/public JSON bytes, byte counts/media/SHA-256,
safe projections, candidate/descriptor agreement, versions and UTC readback.
The PG retention projection is explicitly a target-contract fixture; inserting
it does not execute per-user retention or relabel the filesystem model.

The canonical verifier uses the existing typed authenticated Session factory,
explicit begin/context/commit/rollback/close, and existing pool/security/lifecycle
mechanisms. It does not access UoW._session for report work and adds no public
SQL interface. Existing authenticated UoW tests retain their own semantics.

A tested transaction containing one report and two artifacts proves that
verification path's transaction capability. This slice does not establish a
database-wide exactly-two invariant, immutable publication API, artifact-to-
active-lifecycle enforcement, latest-five, exact-replay repository, parent
generation/scope/family consistency, acyclic ancestry, snapshot semantic truth,
or save/delete/parent-child publication race handling. These remain follow-on
repository/publication responsibilities. Exports must read stored canonical
bytes; JSONB/ORM projections never replace them.

## 6. Actual execution and acceptance record

### Execution preflight and tool versions

Native Git re-established HTTPS origin authority at B using fresh FETCH_HEAD,
local main, fetched origin/main and direct remote main, independently matched
by GitHub main/commit readback. Ahead/behind was 0/0. The allocated feature,
revision, migration and authority names had no competing local/remote branch
or PR. Re-enumeration found 37 registered worktrees: 34 Windows worktrees,
with only this task's approved changes and the actual main-owning primary clean,
and three narrowly excepted historical WSL worktrees still unverified. No
operation/lock/branch-ownership conflict was found. No safe.directory, ownership,
ACL, Git transport configuration or Environment change was made.

The existing automatic Setup schema-2 completion marker, this worktree's
backend/.venv and both frontend/webextension node_modules were verified before
Python/Node execution. All six marker input hashes matched before material
README edits. The first interpreter/editable/import preflight resolved solely
to this worktree; pip check found no broken requirements. No manual dependency
installation or dependency/configuration/lockfile change occurred.

All Python commands below used the absolute current-worktree
backend/.venv/Scripts/python.exe, never another worktree or system interpreter.
Versions were Python 3.13.11, Ruff 0.16.6, mypy 1.20.2, pytest 8.4.2,
SQLAlchemy 2.0.52, psycopg 3.3.5 and Alembic 1.19.2.
Installed Docker client/server 29.7.2 and Docker Desktop 4.88.1 supplied the
already-installed postgres:18.6 image with --pull=never. The version-only check
returned PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2).

Every real-PG run used a fresh task-owned synthetic cluster, new suffix and
short-lived generated credentials, loopback-only published access and tmpfs
storage. No existing business database, .env, old URL/credential, shared stable
roles, tool/image download, daemon/security/network policy or production
configuration was used. Existing gmi_g16w database/admin guards were retained;
the four explicit integration entries retained their own original guards.

### Final command and catalog acceptance

The following are actual executed gates; command prefixes denote the verified
absolute interpreter above. External output/cache/basetemp roots were freshly
task-owned. Top-level heavy suites were serial; canonical workers, pools,
timeouts, retries and business assertions were unchanged.

| Gate / actual entry | Exit / measured result |
| --- | --- |
| Focused pytest: new report model owner, foundation, foundation verifier and eight allowed migration unit owners | 0; 113 passed, 22 existing deprecation warnings |
| -m ruff format --check . | 0; 329 files already formatted |
| -m ruff check . | 0; all checks passed |
| -m mypy src tests tools/verification/postgresql_foundation.py, external --cache-dir | 0; no issues in 306 source files |
| -m pytest, final clean canonical child environment | 0; 5123 passed, 22 warnings, 207.73 seconds |
| -m pytest, final synthetic-hostile canonical child environment | 0; 5123 passed, 23 warnings, 219.15 seconds |
| -m tools.verification.offline_cli_smoke --output-root <fresh GUID root> | 0; seven CLI paths, eight outputs, mock/fixture only, zero provider calls, outbound guard active |
| Alembic graph and full offline upgrade/downgrade SQL | 0; one root/head, 12 linear revisions; upgrade 332467 bytes and downgrade 145884 bytes; all eleven predecessors byte-identical to B |
| -m tools.verification.postgresql_foundation | 0; PostgreSQL 18.6 / 180006, all applicable matrices passed, 225 report rejection cases, mandatory skips 0, cleanup passed |
| tests/integration/test_current_session_service_postgresql.py | 0; SessionSvc-1/2A/2B/3A/3B/3C matrix, mandatory skips 0, cleanup passed |
| tests/integration/test_oidc_authorization_initiation_postgresql.py | 0; creation/replay/ambiguity/concurrency/privacy, mandatory skips 0, cleanup passed |
| tests/integration/test_oidc_callback_orchestration_postgresql.py | 0; callback/error/key/replay/concurrency/privacy, MockTransport and zero live requests, mandatory skips 0, cleanup passed |
| tests/integration/test_oidc_authentication_handoff_postgresql.py | 0; Runtime-3 MockTransport to Runtime-4 lifecycle/replay/races/transactions/privacy, zero Runtime-4 provider calls, mandatory skips 0, cleanup passed |
| Current application preservation in focused/full suites | Exact 30 operations/30 capabilities; valid unreachable DB setting constructs no Engine/connection; filesystem history API retained |
| Native file/scope/readback and protected-byte checks | Exact authorized material owners, no old migration or protected application/auth/source/infrastructure/dependency blob changes; no mode changes |

The final measured catalog is root g16b0001, sole head g17ai0012, twelve linear
revisions, eight business tables, 107 columns, 36 indexes, 31 policies and
thirteen production functions. Auth function-owner ACL groups remain 27,
auth-runtime EXECUTE signatures 11, capability roles eight, environment login
classes five, and Engine/Session families four. The authentication root remains
28 ordered exports and its five equality owners are unchanged.

The report matrix executed 225 rejection cases across database and pure
validation boundaries. Exact columns/types/collations/nullability/defaults,
PK/FK/CHECK/index definitions and shared mapping parity passed independently of
the exact ownership/ACL/RLS catalog checks. PostgreSQL 18 NOT NULL catalog
entries are distinguished from named PK/FK/CHECK constraints; column nullability
remains exact. A short-lived verifier-only temporary relation lets PostgreSQL
parse expected CHECK definitions before exact catalog comparison, and is dropped
immediately. No production view/function/trigger/sequence is added.

Both owners can use the same public report ID with locally attached artifacts.
Same-owner duplicate report/kind and cross-owner insert/attachment fail;
missing/empty/wrong contexts return no rows, malformed contexts fail closed,
and SELECT/DELETE predicates were exercised against populated tables. UPDATE
fails for privilege denial, without an UPDATE RLS policy. Non-owner GRANT may
return PostgreSQL's warning/no-op; independent exact ACL readback proves no
grant occurred. DDL, TRUNCATE and role escalation are denied. Other runtime
families have no new access; schema-owner FORCE behavior remains restrictive.
Cross-owner versus nonexistent FK targets produce the same safe translation.

Seven operation/family pairs each round-tripped metadata-v1 and metadata-v2,
including the combined outer wrapper and non-ASCII UTF-8. Pure normalization,
strict contracts and canonical serialization ran before transactions. After
commit and close, new connections returned exact Markdown/JSON bytes, hashes,
byte counts, media types, UTC timestamps and safe projections. Exports were
not reconstructed from JSONB. A 1 MiB storage artifact succeeded; 1 MiB plus one
byte failed. JSON null, nullable/required branches, wrong types, source-array
bounds, total/per-projection bytes and tombstone shapes were exercised.
Hash mismatch, invalid UTF-8/public JSON, Markdown disagreement and candidate/
projection/descriptor disagreement were rejected by actual verifier validation.

Explicit and exception-exit rollback after report insertion and after the first
artifact left no rows. Another connection saw no partial/uncommitted bundle;
after commit it saw the complete tested bundle. Commit, rollback and exception
cleared transaction-local context; A/B reuse of the same physical pooled
connection passed. Existing authenticated UoW/context/lifecycle tests also ran.

Empty downgrade to g16v0011 and re-upgrade passed. Complete bundle, report-only,
minimal tombstone and other-owner content each rejected downgrade under empty
and other-owner contexts. Fresh connections confirmed head, table/constraint/
ACL/policy/ENABLE/FORCE state, rows, canonical bytes and hashes unchanged.
Unexpected ownership and external dependency were safely refused. Historical
invitation creation/removal was exercised only at its original checkpoints;
the full twelve-revision lifecycle and cleanup passed.

### Compatibility owners and unchanged assertions

Actual C-group changes were all twelve allowed owners, for current-head
compatibility only:

- test_postgresql_security_migration.py: g16v0011 -> g17ai0012 current head; 11 -> 12 count;
  append the new revision to the exact full graph set.
- test_postgresql_invitation_removal_migration.py,
  test_postgresql_current_session_lifecycle_migration.py,
  test_postgresql_application_session_rotation_migration.py and
  test_postgresql_own_session_management_migration.py: update current head and prepend only
  g17ai0012 to the exact full graph list.
- test_postgresql_verified_activation_migration.py,
  test_postgresql_existing_binding_sign_in_migration.py and
  test_postgresql_session_eviction_migration.py:
  update current head and 11 -> 12 full graph count.
- test_current_session_service_postgresql.py,
  test_oidc_authorization_initiation_postgresql.py,
  test_oidc_callback_orchestration_postgresql.py and
  test_oidc_authentication_handoff_postgresql.py: current head/count and exact
  corresponding success label only. Their execution entries were actually run.

All historical revision identities/hashes, deliberate old checkpoint ranges,
SQL function bodies/ACL expectations, failure outcomes, transaction contracts,
timeouts, worker/retry/skip settings and business safety assertions remain.
The core foundation test now requires eight tables/eight mappers/107 columns
and exact AST import boundaries. It allows only the adapter-private report
mapping while continuing to prohibit filesystem/domain report storage, services
and API imports; no-invitation exports and no-PG startup checks remain.

### Failures, repairs, omissions and custody

The initial execution stopped on Windows OSError errno 22 opening an authorized
existing test owner for writing. Immediate readback proved all pre-write bytes
unchanged; no database or commit/merge/push existed. The user explicitly requested
continuation, then additionally approved bounded future retry permission and
the UTF-8 subprocess transport rule. The same authorized edit later succeeded.
The original errno-22 cause remains unknown; successful retry is not proof of
contention. The new rule cannot prevent recurrence and does not authorize
partial-file repair, access/policy bypass or test/verifier/native/provider retry.

Other development failures were retained and corrected before acceptance:
Windows literal-glob/missing-path read locators; authoring NameError/JavaScript
syntax/precondition/postcondition guard failures; one incorrect distribution
name in a resumed interpreter check; Windows CP936 subprocess input causing
Ruff's invalid-UTF-8 refusal; format/import/type errors; and two focused
assertions that mishandled multiline index SQL and used a safe-summary field
containing a forbidden privacy substring. Exact literal edits, explicit UTF-8
pipes, correct package identity, typed SQLAlchemy handling and precise
assertions fixed these without changing dependencies or weakening privacy.
A final new test assertion needed a formatting-only correction.

The first offline CLI invocation used an output leaf without a GUID and was
rejected before creating outputs. Source inspection identified its exact guard;
a fresh correctly named GUID root passed the unchanged canonical entry.

Four development real-PG runs failed, each with outcome reconciliation and
disposal before the next fresh instance:
1. Migration permission error: the target-object lookup ran before SET LOCAL
   ROLE. Move only that lookup after the controlled owner transition, retaining
   the pre-transition role guard; a regression assertion freezes this order.
2. Catalog mismatch: PostgreSQL 18 reports native NOT NULL constraints in
   pg_constraint. Preserve exact column nullability and compare named constraints
   by the appropriate types. This run's error cleanup also encountered the new
   migration's superuser refusal; empty report/artifact tables and the exact
   head were read back before disposing the task cluster. Failure cleanup now
   retains the controlled migration Engine until downgrade completes.
3. A NULL owner failed RLS before NOT NULL. The dedicated case now requires
   SQLSTATE 42501; other schema negatives still require their original
   integrity classes. Database and role cleanup succeeded.
4. Empty-downgrade inventory accidentally included the historical invitation
   column manifest. Replace it with the exact six-table g16v0011 inventory.
   Cleanup now recognizes both report tables absent at that checkpoint instead
   of masking the original failure with DML against absent tables.

The subsequent complete matrix passed, and the final uninstrumented canonical
entry binds acceptance to the final verifier/migration bytes. Earlier full clean
and hostile suites also passed 5123 each; after these material repairs both
complete suites were rerun against the final implementation. No unexplained test
or database outcome was blindly retried. Existing Starlette/Alembic deprecation and Pydantic field-attribute warnings
were not fixed outside scope.

All task Sessions/Engines and owned processes ended. Final canonical and all
four explicit integration runs independently read back no gmi schema and no
non-admin task roles after verifier cleanup; disposable containers were stopped
and confirmed absent, and ephemeral credentials discarded. Development failure
clusters were likewise disposed; the one in-cluster cleanup failure above is
not relabeled passed. Nonessential external test/cache/offline outputs and safe
diagnostic logs are retained. Old G17U/G17W and proof user-owned/waived roots were
not read, rehashed, reset or cleaned.

Frontend/webextension/full-browser/Chrome/Edge/200%/native-download gates,
dedicated Auth0 proof unittest/native/Terraform/real-provider work, hosted
deployment/production restore, real tenant/DA1-DA6/6a/6b/W8 and release gates
were OMITTED — NOT PASSED in this slice. Their applicable future responsibilities
remain. No broad repository security audit, private-evidence rehash or production
recovery claim is made. Redundant combined final-static batches and recursive
deletion of nonessential temporary roots were omitted proportionally; required
schema/security/privacy/integrity, native Git and actual database cleanup gates
were retained.

The final acceptance binds these SHA-256 source bytes:

| Owner | SHA-256 |
| --- | --- |
| Adapter-private report mappings | 9f25755cd9d9cab0ad247b912aa57d88b4aeb95edb95ff7a4d1ef495910017e5 |
| g17ai0012 migration | e67565cce76c2ddb8ef2039baf6f9f2065f1d2ec85b18f67ea288b59ae586511 |
| Canonical PostgreSQL verifier | e45fb339bdf2d6aa95f76db2b0f6733cf77a8801847d04c802ebb1caf9fb14ce |
| New model/migration unit owner | 82dd384e94aedfee8189967909e23ebd35f96f003d38a1e52fccaf863cea6769 |

Offline upgrade SQL SHA-256:
5889902923a7d22b90c4520175902a7405ead3ebf962beb83cb3d2d8eef2d729.
Offline downgrade SQL SHA-256:
5029c3ce93a13ea2163624e81a9006b6bb12a910c2162806e45e90d4e9000b0d.
These generated SQL files contain schema definitions only and remain external.

## 7. Complete remaining-work owner register

G17AH Sections 5-8 retain the sole 34-row disposition and release responsibilities.
The register below records applicable product work; it does not duplicate or
replace that matrix. Forbidden/deferred is not passed.

| Owner | Current state | Hard dependency | Next deliverable | Acceptance | Tier | Parallel eligibility | Blocking gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A. Report History | This finite storage foundation; complete product open | Accepted schema and specific next-slice approval | Typed owner-bound port/repository/UoW and atomic publication | Canonical, ownership, transaction and concurrency matrix | Minimum | Can proceed independently of real tenant | Repository/publication acceptance before composition |
| B. Project Records | Filesystem continuity retained | Owner model and exact persistence contract | Projects/input references/runs/ordered relations/decision contexts | Model/version/projection parity, isolation, rollback, safe errors | Minimum | Parallel bounded data work | Explicit implementation and migration acceptance |
| C. AuthDB-4/operator/lifecycle | Not delivered here | Separate lifecycle contract and least-privilege M2M | Provider events, operator and account-deletion convergence | Authenticity/dedupe/replay/out-of-order, step-up and deletion recovery | Minimum | Parallel auth/data work | Actual lifecycle principal and cross-domain convergence |
| D. Filesystem migration/export/delete | No inventory or cutover | Accepted repositories, bootstrap owner and backup plan | Inventory -> plan -> stage -> verify -> activate -> cutover | IDs/bytes/hash/lineage, idempotency, quarantine and rollback rehearsal | Minimum | Planning can parallel repository work | Accepted migration/export/delete before activation |
| E. BFF/React | Accepted interfaces; current application uncomposed | Synthetic settings and accepted contracts for offline work | Offline BFF then React, followed by actual-target integration | Cookie/CSRF/session/outage/abuse plus browser/accessibility/download | Minimum | Offline work may precede W8 | Actual target/6a/6b and production W8 |
| F. W3-W8/Auth0/email/Action/custody | Restricted profile selected; actual convergence incomplete | Real business/legal/security/billing owners | Three environments, actual configuration/readback and 6a | DA1-DA6, custody/recovery and zero-user permanent-issuer readiness | Minimum | Parallel real-target readiness work | W8 gates production activation/accounts |
| G. Sources | Conditional selected portfolio; no new source runtime here | Per-source method/legal/commercial/identity decisions | OpenCritic -> IsThereAnyDeal -> Gamalytic bounded dimensions | Attribution/retention/export-delete/cost/quota/exit/offline/approved-live | Minimum one complete accepted new dimension; Preferred three | Separate source packets may parallel platform work | Each source's actual acceptance, no silent substitution |
| H. Hosting/recovery | No hosted deployment or production restore | Vendor/account/runtime/region/budget and managed PG | Security/limits/observability then backup/PITR/isolated restore | Canonical parity, RPO/RTO, retention, drills, incidents and exit | Minimum | Parallel environment/recovery preparation | Actual hosted recovery acceptance |
| I. Product/support/release | Local 30/30 retained; release incomplete | Included accounts/data/sources/actual auth/recovery/support | Formative work then Gates 2-6 | Real participants, candidate security, distribution and exact Release evidence | Minimum; existing Preferred/Post-v1.0 boundaries retained | Product preparation can parallel implementation | Separate production activation and executable Release contract |

A includes candidate validation before opening a transaction; metadata plus
exactly two artifacts in one atomic publication; a narrowly authorized owner
retention lock; saved_at DESC/report_id ASC latest-five; immutable same-scope
lineage; removal of retired artifacts and minimal tombstones; exact replay and
conflict handling; owner-safe read/download/delete/regeneration; save/delete/
parent-child races; and ambiguous-commit readback. Service/BFF composition follows.

B remains metadata-only by default with explicit opt-in continuity. It does not
retain raw uploads/full reports or become general project management.

C includes independent least-privilege lifecycle M2M; block/unblock/export/delete
reconciliation; operator enrollment/MFA/fresh step-up/recovery/registration
breaker; 30-day grace and restricted cancellation; revoke/finalization/tombstones/
reregistration; Auth0/report/project/artifact deletion convergence; minimized
audit retention/purge; usage/quota/cost. No public operator signup, support
impersonation or routine private-report browsing is selected.

D is copy-first with backups, explicit bootstrap ownership, no invented fields
or v1 rewrite, read-only old roots and no indefinite dual-read/write. First
accepted cutover retains the source. Browser drafts never silently sync.
Owner-safe export needs scope/status/completeness/expiry and backup-retention
disclosure; deletion is not a secure-erase claim.

E retains exact BFF routes/config/lifespan/four Session families, credential/
Cookie publication only after definite commit and clean close, CSRF/same-origin/
session/revoke/outage/abuse/health, and React signup/signin/verification/reset/
recovery/session/grace UX. Real integration follows actual target/6a; real 6b
follows BFF/React. Chrome/Edge/accessibility/200%/native download remain required
at their relevant gates. 39/39 is not frozen; current inventory remains 30/30.

F retains region/residency/reachability/plan/cost; permanent issuer/domain/origin/
callbacks/namespace; actual IDs/security settings/TTL/SSO/OTP/reset; restricted
actual-path admission; full resource/computed-field/Action bytes/hash/runtime/
version/ordered-binding readback; Resend whole-object external ownership with
DNS/templates/mail-outage acceptance still incomplete; independent login,
provisioning and lifecycle principals; S1 rotation/revoke/recovery; normalizer/
key/mutation-epoch/cross-worker consistency; secret manager/remote state/locks/
history/restore. All DA1-DA6 and 6a/6b duties remain. S3 + SSE-KMS + native
use_lockfile remains a leading candidate, not an accepted deployment.

G preserves each selected source's distinct identity and commercial meaning.
OpenCritic does not imply full-text crawling. ITAD price/history is not sales.
Gamalytic estimates are not official sales.

H retains managed-PG TLS/pools/roles/migration owner; secrets/access/Host-CORS/
egress; redacted observability/alerts/abuse/quota; encrypted backup/PITR/portable
export/isolated restore. Disposable task DB acceptance does not replace
production recovery or authorize deployment.

I preserves G12.1-G12.5, seven families, explicit game selection, Custom
Preview-before-Run and decision continuity. Candidate metadata is not accepted
evidence. UI/report language remains English; metadata en/zh-Hans and reviews
English plus Simplified Chinese are supported boundaries, not nationality,
geography or representativeness claims. Loopback unpacked, hosted extension and
store distribution remain separate. All-family hosted support requires actual
browser-assisted adaptation acceptance; unsupported families cannot silently
disappear. Gate1 Mixed/Narrow, the Vite advisory and other existing bounded
limitations remain. Closed jsdom/Browserslist maintenance is not reopened.

Generic proof expansion has zero scheduled slices. Original 34 responsibilities,
incomplete Full L3/Proof-P1/P2/strict-P0 internal observation, historical failures,
failed grants/quarantine and G17AG final full regression
OMITTED BY USER — NOT PASSED retain their existing meaning. A concrete reachable
product risk, the five-part reopening justification and new approval are needed
to reopen proof work; an incomplete row alone does not select another proof slice.

## 8. Parallel roadmap, gates and historical estimates

The retained parallel lines are:

- Report PG foundation -> repository/publication/latest-five/lineage ->
  Project PG / migration / export-delete / composition.
- Accepted auth/session/OIDC/profile/Action interfaces -> offline BFF -> React ->
  actual-target 6b.
- W3 plus restricted actual-path admission -> W4 configuration -> W5 readback ->
  W6/W7 provider-only 6a -> W8 permanent-issuer zero-user production readiness.
- AuthDB-4/operator/lifecycle -> actual lifecycle M2M ->
  grace/revoke/finalize/audit/quota -> cross-domain convergence.
- Per-source method/legal -> bounded runtime/offline/explicitly approved live.
- Hosting/managedPG/secrets -> actual security/limits/observability ->
  backup/PITR/isolated restore/drills.

Included accounts, accepted data/migration/lifecycle, accepted source dimensions,
actual Auth0/6a/6b, W8 and hosted recovery/support converge before formative work
and Gates 2 through 6, then separately authorized production activation.

Gate1 remains Mixed/Narrow accepted with limitations. Gate2 is mandatory and
unexecuted: at least three non-developer participants and four games total;
AI/developer proxies do not count. Gate3 covers the final candidate's security,
dependencies/licences/vulnerabilities, auth/Cookie/CSRF/origin/RLS/operator/
cross-user behavior, browser/accessibility/200%/native download, migration/
rollback/export-delete/backup/PITR/restore/canonical parity, source legal/live/
cost/quota and operations. Gate4 is an independent repository-visibility decision.
Gate5 binds exact main/tree, scope/support/versions, evidence/artifact hashes,
upgrade/migration/rollback/limitations and Release proposal. Gate6 needs a
separate Release-qualified executable tag/Release contract.

Minimum/Preferred/Post-v1.0 scope is not reduced. Optional provider logout,
extra maturity and hosted extension keep their original tiers; required
rotation/recovery is not optional. Teams, billing, federation, general crawling,
bilingual UI and store distribution remain Post-v1.0 or separately gated.
Email auto-link/merge remains forbidden.

| Historical estimate / not recalculated | Minimum | Preferred / relation |
| --- | --- | --- |
| Gross | 34-61 | 41-72 |
| Critical | 14-24 | 16-27 |
| Parallel | 20-37 | 25-45 |
| Authentication | 9-14 | 11-17 |
| AuthDB-4 | 4-7 | Included in Data |
| Data | 11-18 | Inclusive of AuthDB-4 |
| Data plus managed PG/recovery | 13-22 | Inclusive, not additional |

Do not mechanically subtract proof estimates, count M/S or test methods/SQL
revisions as separate product slices, or open another estimate-only freeze.
This slice closes only its accepted foundation when its required gates pass.

## 9. Delivery and stop boundary

Delivery is direct fast-forward only: local feature -> material M -> actual
primary main --ff-only -> first main-only push/readback -> two-file status S ->
second main-only push/final readback. M's sole parent must be B. S records only
the completed first push facts in PROJECT_HANDOFF.md and milestone_history.md.
The local feature remains at M; no feature push or PR is created.

The slice is not Release-qualified. Fixed v0.9 identity and Release metadata are
read-only. No visibility, description, topics, homepage, licence or assets change.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

Independent G17AI closure/readiness review remains subsequent work. Do not
automatically start repository/publication, AuthDB-4, Auth0/BFF/hosting, generic
proof or v1.0 release.
