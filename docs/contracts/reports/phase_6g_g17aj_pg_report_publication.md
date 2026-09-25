# Phase 6G-G17AJ - Owner-Bound PostgreSQL Report History Repository and Atomic Publication

## 1. Specific approval, baseline and evidence boundary

The user explicitly approved this finite backend/database implementation and
direct fast-forward B -> M -> S delivery with two main-only pushes. This authority
records the internal capability; it does not approve adjacent implementation.

Verified starting pushed main B:

- SHA: a731bf639f132b3171ed6fa5bef57a5acc64266f
- Title: docs: record Phase 6G-G17AI push status
- Tree: 1ca013a1de38a843b3a50886009d281a681128d7
- Sole parent / G17AI M: 15b85bc891b214dea479df6d45e0cfe4e47286dc
- G17AI M tree: b20c032ca3228b12b98a7e4989afc55bf92c97df
- G17AI M parent: 28227df5955d1f9659b489a0c0c62240fe498513
- Starting AGENTS blob: a4dfd954da6cd3538de5698b89a6de36ed851fe2
- G17AI authority blob: 3820e95abf8a61712f0567f942eeb9a2571e610c
- Protected infrastructure tree: da480614d66255311f5b31f908c68d699f9db336
- Local feature: codex/phase-6g-g17aj-pg-report-publication

The supplied independent G17AI review was "Pass — bounded source/contract review,
with repository-recorded execution evidence accepted." It checked GitHub identity,
relevant mappings/migration and key verifier/acceptance paths and found no required
G17AI.1 prerequisite. It did not rerun tests/DB, inspect local worktrees or private
evidence, or audit the whole repository. This is supplied independent review,
not this task's executed acceptance.

[G15](../../phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
retains Model H and all product tiers.
[G16A](../../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
retains persistence, canonical artifacts, migration and recovery authority.
[G17AH](../../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
remains the unique release-critical/34-row disposition and DA1-DA6 authority.
[G17AI](phase_6g_g17ai_pg_report_history_foundation.md) remains the unchanged
schema foundation and historical acceptance record.

Native HTTPS fetch, task-local FETCH_HEAD, shared main/origin/main, direct remote
and GitHub connector agreed on B's complete identity and 0/0. Preflight found
38 worktrees: 35 Windows clean and the same three historical WSL statuses
unverified. No new exception, lock or operation conflict was accepted.
Setup marker schema2, all six input hashes, worktree-root binding, dependency
directories, current-worktree Python3.13.11/editable/import health and pip check
passed. No installation, dependency/Environment/proxy change or gh use occurred.

## 2. Finite interfaces and ownership

New immutable frozen/slots records live in storage/report_history_records.py.
PreparedAutomaticReportPublication contains primitives and canonical bytes,
not a caller-selected owner, saved_at, root/generation or parent snapshot.
Result/detail/summary/reconciliation/regeneration records have safe reprs;
mutable JSON models do not escape as persistence authority.

storage/report_history_ports.py defines the five-method
AuthenticatedAutomaticReportRepository: stage_publication, stage_user_delete,
list_active, read_active and read_reconciliation_state. Its narrow UoW extension
adds automatic_reports without changing the existing base protocol.
The PostgreSQL authenticated UoW creates the repository with its existing one
Session and trusted owner. Entry/terminal/exit invalidate both property access
and saved repository references. Pre-auth/auth/operator families, factory topology
and the original explicit commit/rollback/exit contracts remain unchanged.

OwnedAutomaticReportHistoryService(uow_factory, clock=...) owns publish, list,
read, delete, read_regeneration_context and reconcile_publication. The UUID is
supplied by trusted future composition, not accepted as authentication evidence.
The repository exposes no public Session/Engine/SQL/transaction escape hatch
and does not own commit, rollback, connection or lifecycle.

Pure report_history_validation deep-copies and revalidates the complete existing
save request before factory creation, then reuses the existing public normalizer,
canonical JSON serializer, descriptors and pure lineage/snapshot models.
It validates strict UTF-8, exact canonical bytes, SHA256/count/media, public and
outer versions, safe projections, research identity, operation/family, descriptor,
scope and lineage. Bounds remain 1 MiB per artifact and 262144 bytes combined
JSONB projections. Real NUL text is rejected without rejecting a literal escape.
The filesystem adapter/service, public models/normalizers, provider contracts,
G17AI mappings and all twelve historical migration bytes remain untouched.

## 3. Atomic publication, latest-five, lineage and reads

Every mutation first locks the same active users row through the owner-lock
function. Missing/inactive owner is a bounded unavailable outcome. The lock
serializes save/delete/retention/parent mutations and account-state changes for
one owner; different owners can progress independently.

Target lookup precedes parent lookup. An active exact match replays its original
saved_at without changing order, artifacts or retention. Divergent same-ID or
retired target conflicts; retired identities never resurrect. New publication
writes one metadata row and exactly markdown plus JSON artifacts. It reads a
bounded six candidates ordered saved_at DESC, C-collation report_id ASC. Existing
corruption or more than five active rows fails closed. If the candidate itself
falls outside the newest five, the whole transaction rolls back. Otherwise the
sixth report loses both artifacts and becomes a minimal retention_evicted
tombstone in that same transaction. Delete uses the identical owner lock and
retires only the selected active report; absent/already-retired is a no-op.

Initial lineage roots at itself with generation zero. A child needs an active
validated metadata-v2 parent with exact operation/family/descriptor/scope and a
valid active or minimal-tombstone root. The repository derives root, generation
and immutable parent snapshot; the cap is 1000000. Combined full/partial source
availability may vary within the same scope. Parent/root retirement leaves
children readable; exact target replay does not require an active parent.
Pre-existing v1 reports remain readable/deletable but cannot supply regeneration
context or a new parent. This slice executes no source/model regeneration.

Read and list use one bounded Core SELECT with LEFT JOIN artifacts. This provides
a single PostgreSQL statement snapshot, avoids the ORM identity map and detects
missing artifacts instead of hiding them through an inner join. Returned bytes
are the validated stored originals. Cross-owner same-ID records remain isolated.

## 4. Exact migration and guarantee boundaries

The only new revision is g17aj0013, sole child of g17ai0012, with no dependencies
or branches. Its literal predecessor SHA256 map freezes all twelve old files.
The migration adds no table, column, index, role, trigger, default or extension.

lock_automatic_report_owner(p_owner_user_id uuid) returns boolean. It is
PL/pgSQL VOLATILE, PARALLEL UNSAFE, CALLED ON NULL INPUT, SECURITY DEFINER,
owned by gmi_auth_function_owner, with search_path=pg_catalog,gmi,pg_temp.
NULL, missing/empty/malformed owner context, wrong owner and missing/inactive
account return false. A matching active/nondeleted users row is SELECT FOR UPDATE;
no users column is mutated. Only gmi_authenticated_runtime receives non-grantable
EXECUTE. PUBLIC and the other runtime families do not. Creation/revocation/grant
occur in one migration transaction with no externally committed PUBLIC window.
The accepted function-body SHA256 is
522b61d2c7380342b5cb43e51e38de15f2130c3a8e9e42fb000aa97dcd4241c6.

The authenticated runtime receives UPDATE on exactly research_object_title,
research_object_metadata, refinement_note, parent_snapshot,
regeneration_descriptor, source_summary, section_status_summary, provider_summary,
safe_operation_metadata, retention_metadata, lifecycle_state, retired_at and
retirement_reason. The new automatic_reports_authenticated_retire policy permits
only this owner's active -> user_deleted/retention_evicted transition. Existing
shape constraints require payload clearing; immutable IDs/scope/times/root/
generation and artifact UPDATE remain unavailable. No report privileges are
added to the function owner. Old grants/policies/production function bodies retain
their historical semantics.

The migration checks executor/revision before role switching, then checks
schema/object authority and exact catalog under the schema owner while holding
exclusive report-table locks. Downgrade removes only this function, thirteen
column grants and policy, preserving active rows, children, tombstones, bytes
and hashes. Re-upgrade restores the contract; g17ai0012 nonempty downgrade still
refuses. There is no CASCADE, silent create/replace or repair path.

Measured head: 13 linear revisions, 8 business tables, 107 columns, 36 indexes,
32 policies, 14 functions; 27 existing auth-function ACL groups and 11 auth-runtime
EXECUTE signatures remain. SQL/RLS enforces shape and role/owner filtering.
The trusted repository enforces exactly-two completeness, canonical parity,
replay, retention and lineage. A principal with arbitrary SQL and arbitrary owner
GUC control is not authenticated or completely sandboxed by this design.
Future BFF must derive the owner from verified application-session authority.

## 5. Commit/close outcomes and explicit reconciliation

Operation failure before commit explicitly rolls back, with safe existing error
translation. Any commit exception becomes AutomaticReportCommitUncertainError:
a later rollback/close cannot prove the commit did not happen. A successful commit
followed by close failure becomes AutomaticReportPostCommitCloseError.
Only commit plus clean close returns committed=True, including replay/no-op.
Reads explicitly roll back and close before returning.

Explicit reconciliation opens a new read-only UoW using the original prepared
intent: complete active exact match -> present_exact; complete active divergence
-> present_conflict; absent/retired -> indeterminate. Corruption and unavailable
database remain bounded failures. present_exact proves current durable readback,
not historical original-call success. Absence might follow a successful commit
and later legitimate retirement. No automatic retry, second publication, ID
replacement, provider request, artifact repair or retention mutation occurs.

Real-DB test-only wrappers separately throw before delegate commit, after a real
commit and after a successful commit/close. Readback verifies exact/conflict/
absent/retired/unavailable outcomes and no additional writes. Production fault
flags or a second generic verifier were not added.

## 6. Executed acceptance, failures and byte binding

All commands used the absolute current-worktree backend interpreter and ran from
backend/. Focused, mypy, clean and hostile attempts had distinct fresh children
under a verified GUID-scoped external temp root; UTF-8/readback/cleanup probes
passed. Heavy gates were serial. No workers, pools, timeouts or retries changed.

| Gate / actual entry | Result |
| --- | --- |
| New pure/service/repository/migration tests plus foundation/verifier/model and eight affected migration owners | 194 passed; 25 existing deprecation warnings |
| -m ruff format --check . / -m ruff check . | 338 files formatted; all checks passed |
| -m mypy src tests tools/verification/postgresql_foundation.py, external --cache-dir | No issues in 314 source files |
| Full -m pytest, clean provider configuration | 5204 passed; 25 warnings; 213.29 seconds |
| Full -m pytest, checked-in seven-value synthetic-hostile configuration | 5204 passed; 25 warnings; 203.19 seconds |
| -m tools.verification.offline_cli_smoke --output-root, fresh external GUID root | 7 CLI paths; 8 outputs; mock/fixture only; zero provider calls; outbound guard active |
| Full Alembic offline upgrade head / downgrade head:base | 343768 / 158290 UTF-8 bytes; 13 linear revisions; all twelve old files byte-equal to B |
| Canonical tools.verification.postgresql_foundation.main([]) | Actual PG18.6/180006; all matrices passed; original SQL225 and independent publication112 negative cases |
| Explicit test_current_session_service_postgresql.main([]) | SessionSvc-1/2A/2B/3A/3B/3C passed |
| Explicit test_oidc_authorization_initiation_postgresql.main([]) | Creation, replay, ambiguity, concurrency and privacy passed |
| Explicit test_oidc_callback_orchestration_postgresql.main([]) | Callback, errors, keys, replay, concurrency, MockTransport/zero live requests passed |
| Explicit test_oidc_authentication_handoff_postgresql.main([]) | Actual Runtime-3 MockTransport to Runtime-4 lifecycle/replay/races/transactions/privacy passed; zero Runtime-4 provider calls |
| Application preservation in focused/full gates | 30 method/path operations and 30 health capabilities; valid unreachable DB setting constructs no Engine/connection; existing filesystem API/history preserved |
| Native scope, encoding, hashes and file diffs | 31 approved material paths; 10 added/21 modified; UTF-8 LF without BOM; no protected/nonmaterial blob or mode changes |

All mandatory skips were zero. Final canonical object/schema/role cleanup and
all four integration cleanups passed; every task container was identity-checked
and removed, and no g17aj-labelled container remained. Each PG entry used a new
qualified database/admin suffix and fresh ephemeral synthetic credentials in
the installed postgres:18.6 image, loopback-only port and tmpfs storage. No image
download, existing DB/URL/.env, real account or production data was used.
The test-only provisioning wrapper called existing canonical entrypoints;
no second repository runner or harness was introduced.

Real acceptance includes explicit distinct-connection user-row lock waits,
same-owner different/exact/conflicting saves, different-owner progress,
save/delete, parent-delete/child-publish in both orders, account-state waiting,
retention of parent/root tombstones, read/list snapshots interleaved with deletion,
all staged DML failure rollback boundaries, genuine commit/close ambiguity and
read-only reconciliation, UoW terminal/context/pool behavior, and populated
g17aj -> g17ai -> g17aj preservation. Catalog checks bind exact function body,
owner/signature/hardening/ACL, all thirteen column grants and the retirement
policy. Existing SQL/shape/downgrade acceptance remains a separate matrix.

The 25 warnings are existing Starlette/AnyIO and Alembic path-separator
deprecations; dependencies/configuration were not changed. Full offline SQL
SHA256: upgrade d8b491055949b517fc169498bbdfdc49ecee13bee13c71196f56cf567419ee8e;
downgrade 17a2a14f30294c4e9827cbe1b931eddd017809b2e4a652a11017554f7d03b002.

Development failures are retained as failures. Initial static checks found type
annotations and formatting issues in this slice, repaired by exact literal edits.
A new boundary test initially attempted mutation of frozen Pydantic fixtures;
model_copy repaired the fixture without weakening the pre-factory assertion.
The first real migration failed with SQLSTATE42501: the executor lacked schema
USAGE while a new authority check resolved gmi objects. A bounded diagnostic
attempt confirmed this; executor/version and schema-owner checks were separated,
without granting more access. Two later lineage fixture failures distinguished
invalid descriptor/public revision input from a valid divergent scope; separate
validation and repository-conflict cases now cover both. Each failed PG instance
was disposed; canonical cleanup failure on the initial incomplete migration was
not relabeled passed. Canonical cleanup passed on the repaired implementation.
The first full clean suite had 5203 passed and one failure: a static forbidden-DDL
token assertion also matched an ungrouped PL/pgSQL IF EXISTS predicate.
Explicit boolean parentheses preserve SQL semantics and the unchanged assertion.
Final acceptance below binds the resulting migration bytes.

Several command-construction/search issues produced no valid check: PowerShell
wildcard/path searches, pre-write helper anchor guards and truncated read output.
Earlier insertion readbacks detected retained old anchor text; exact expected
bytes and full per-file diffs were inspected, and the helper now rejects that
construction before a write. These do not count as accepted gates. No test
assertion, skip, timeout, worker, pool, retry or configuration was weakened.
External per-attempt logs/caches contain task-owned synthetic evidence and are
retained; no private/provider credential or machine path becomes repository
authority. No new errno22 edit retry was used.

Frontend/browser/200%/native download, real-provider/Auth0 proof and production
restore are OMITTED — NOT PASSED for this backend slice. Their future applicable
release obligations remain. G17AG's historical final full regression remains
OMITTED BY USER — NOT PASSED; it is not a security Pass or future waiver.

Final source-byte binding (SHA256; paths are relative to the repository):

| Owner | SHA256 |
| --- | --- |
| backend/alembic/versions/g17aj0013_add_report_publication_permissions.py | 7bfecb767a6040fa5e1c9dffb0d86d7ff0e7a44a9df0893797649e520d93a90e |
| backend/src/game_market_intel/research_reports/report_history_validation.py | 47b70994c219b0aed3daa2d6071d381b938f94911d635f30a8b6984e9867662f |
| backend/src/game_market_intel/services/owned_report_history.py | c267eb4d64696aae4344e5402eb3b4f0c3202200024297f5182a37bfaaed0bc1 |
| backend/src/game_market_intel/storage/postgresql/__init__.py | f3f9195945a10b71315d8e0e756193d8d404f35bd808fac8fc1a8eb97ab17c4a |
| backend/src/game_market_intel/storage/postgresql/report_history_repositories.py | 1cde7e364187e8c4302724eb3b2696f7bd5464e3a17ebdb53db8ea0482be9ccd |
| backend/src/game_market_intel/storage/postgresql/unit_of_work.py | 3b7735935cb5bb2cd1a7bfe8c9f944f53263480f60fadb17c79b5aacee30d04a |
| backend/src/game_market_intel/storage/report_history_ports.py | 23bc3a605ad34fc061e40f15bcda282dac7e99436cfe1546d535b7598e1bed9c |
| backend/src/game_market_intel/storage/report_history_records.py | c588619003f29e04e59b133e3ab19b6e6623affad9fc4a573c837dae9100b3e4 |
| backend/tests/unit/test_owned_report_history.py | 3e8b08fc9b305bf9a5a10c4dc4a6e844109c26fd56316c638fa04f9c2dd9bac7 |
| backend/tests/unit/test_postgresql_report_history_repositories.py | a438e716ff0173f87bc3902a6193b86887ba50e18b1cc4d0d38dde0489fa4082 |
| backend/tests/unit/test_postgresql_report_publication_migration.py | 93ff1de69473ca0bde960711490fa178ca0d043a04c44dbaa4fe9650837a6056 |
| backend/tools/verification/postgresql_foundation.py | 066c9a42e52dbb8c1b1f0dd3339a7745c7cd854a3c7e45476bb9337c688ab04b |

The complete 27-file Python hash inventory was rechecked before material commit.
All twelve predecessor bytes, G17AI mappings and every nonmaterial tracked blob/
mode remain equal to B. Documentation alignment does not alter the accepted
runtime/test/migration bytes. Actual M/tree and first-push facts are recorded only
in the subsequent two-file status correction; this file does not predict itself.

## 7. Complete remaining-work owner register

G17AH Sections 5-8 retain the sole 34-row disposition and release responsibilities.
The register below records applicable product work; it does not duplicate or
replace that matrix. Forbidden/deferred is not passed.

| Owner | Current state | Hard dependency | Next deliverable | Acceptance | Tier | Parallel eligibility | Blocking gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A. Report History | G17AJ internal repository/publication delivered; complete product open | Independent closure, real owner/session binding and accepted migration plan | Existing service/BFF composition and filesystem migration/cutover | Owner/session integration, canonical continuity, cutover/rollback/export-delete | Minimum | Offline composition may proceed independently of tenant under approval | Accepted application/migration integration before activation |
| B. Project Records | Filesystem continuity retained | Owner model and exact persistence contract | Projects/input references/runs/ordered relations/decision contexts | Model/version/projection parity, isolation, rollback, safe errors | Minimum | Parallel bounded data work | Explicit implementation and migration acceptance |
| C. AuthDB-4/operator/lifecycle | Not delivered here | Separate lifecycle contract and least-privilege M2M | Provider events, operator and account-deletion convergence | Authenticity/dedupe/replay/out-of-order, step-up and deletion recovery | Minimum | Parallel auth/data work | Actual lifecycle principal and cross-domain convergence |
| D. Filesystem migration/export/delete | No inventory or cutover | Accepted repositories, bootstrap owner and backup plan | Inventory -> plan -> stage -> verify -> activate -> cutover | IDs/bytes/hash/lineage, idempotency, quarantine and rollback rehearsal | Minimum | Planning can parallel repository work | Accepted migration/export/delete before activation |
| E. BFF/React | Accepted interfaces; current application uncomposed | Synthetic settings and accepted contracts for offline work | Offline BFF then React, followed by actual-target integration | Cookie/CSRF/session/outage/abuse plus browser/accessibility/download | Minimum | Offline work may precede W8 | Actual target/6a/6b and production W8 |
| F. W3-W8/Auth0/email/Action/custody | Restricted profile selected; actual convergence incomplete | Real business/legal/security/billing owners | Three environments, actual configuration/readback and 6a | DA1-DA6, custody/recovery and zero-user permanent-issuer readiness | Minimum | Parallel real-target readiness work | W8 gates production activation/accounts |
| G. Sources | Conditional selected portfolio; no new source runtime here | Per-source method/legal/commercial/identity decisions | OpenCritic -> IsThereAnyDeal -> Gamalytic bounded dimensions | Attribution/retention/export-delete/cost/quota/exit/offline/approved-live | Minimum one complete accepted new dimension; Preferred three | Separate source packets may parallel platform work | Each source's actual acceptance, no silent substitution |
| H. Hosting/recovery | No hosted deployment or production restore | Vendor/account/runtime/region/budget and managed PG | Security/limits/observability then backup/PITR/isolated restore | Canonical parity, RPO/RTO, retention, drills, incidents and exit | Minimum | Parallel environment/recovery preparation | Actual hosted recovery acceptance |
| I. Product/support/release | Local 30/30 retained; release incomplete | Included accounts/data/sources/actual auth/recovery/support | Formative work then Gates 2-6 | Real participants, candidate security, distribution and exact Release evidence | Minimum; existing Preferred/Post-v1.0 boundaries retained | Product preparation can parallel implementation | Separate production activation and executable Release contract |

G17AJ implements A's candidate validation before opening a transaction; metadata plus
exactly two artifacts in one atomic publication; a narrowly authorized owner
retention lock; saved_at DESC/report_id ASC latest-five; immutable same-scope
lineage; removal of retired artifacts and minimal tombstones; exact replay and
conflict handling; owner-safe reads of canonical download bytes, deletion and
regeneration context; save/delete/parent-child races; and ambiguous-commit readback.
Actual regeneration and existing service/BFF composition remain future work.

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

- G17AI foundation -> G17AJ repository/publication/latest-five/lineage ->
  Project PG plus lifecycle -> filesystem migration/cutover/rollback/export-delete ->
  authenticated application composition.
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


## 9. Delivery contract and stop boundary

Material M has sole parent B and exact title
`feat: add owner-bound report history atomic publication`.
M contains only the approved material owners; PROJECT_HANDOFF.md and the milestone
ledger are excluded until successful first-push readback. Direct fast-forward
uses only `git push --no-follow-tags origin refs/heads/main:refs/heads/main`.
Fresh fetch/task FETCH_HEAD/shared refs/direct remote/GitHub must agree on M.

Only then may S update exactly PROJECT_HANDOFF.md and
docs/history/milestone_history.md with known M/first-push facts, title
`docs: record Phase 6G-G17AJ push status` and sole parent M. Its identity and
second push are not predicted. Second readback establishes actual B -> M -> S,
0/0 and clean task/primary; the local-only feature remains M. No PR/remote
feature/third recursive status commit is selected.

Fixed v0.9 annotated object3146118e5184a0ed50e0f26ab17e54443a47faa1,
peeled6f0f503a7367d5b3b5ccaf8d12fa8e583872c005 and Release370723421 are protected.
Delivery was authorized, but no executable tag or Release contract was part of
this slice.

The current user product remains filesystem-backed at exactly 30 operations and
30 health capabilities, with no startup Engine/connection/migration or HTTP/React
PostgreSQL composition. This completes only the approved internal foundation.
Independent G17AJ closure/readiness review remains subsequent work. Stop here;
Project Records, lifecycle, filesystem migration, BFF/React, Auth0, sources,
hosting and production activation require their own approved work.
