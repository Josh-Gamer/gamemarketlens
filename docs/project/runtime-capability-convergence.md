# Bounded runtime capability convergence

Role: implementation and dated offline acceptance evidence, October12,2026 UTC.
This is the primary record for the user's approved old-runtime convergence slice.
Original delivery, actual CI and hosted readback remain in the
[frozen pre-maintenance handoff](https://github.com/Josh-Gamer/game-market-intelligence-agent/blob/d3cc257bff10f7d4f8006391519650565f45e564/PROJECT_HANDOFF.md).
This record's October 12 schema/profile counts describe that checkpoint, not a
new production observation.
This slice does not complete the continuing A-D Goal.

## Baseline, supported environments and decision

Fresh native fetch/FETCH_HEAD/main/origin/main/direct remote and the GitHub
connector agreed on c23f502765322646d1a76289f0ba1536ecc9d3b7 before edits.
The clean assigned worktree created codex/runtime-capability-convergence.
The adopted environment is SC29/r6an0060, with V3 sessions, two execution slots,
USD7 Render and controlled policy revision1. The preceding management acceptance
is complete; its production database window is closed.

Production being SC29 does not establish that every older runtime is retired.
The current local-development guide explicitly describes SC25 with management
disabled. Exact database admission still supports 15 legacy revision identities
and 29 security profiles; offline fixtures exercise earlier configurations.
The filesystem-only local application remains separate. This slice therefore
converges duplicated application composition decisions without reducing database
admission, changing a historical SQL catalog or inventing a supported-version floor.

| Candidate | Version and current caller | Decision and reason | Exit condition / rollback impact |
| --- | --- | --- | --- |
| Repeated source, model, session and management capability sets | g17aj0013 through SC29; BffApplicationResources.history | Replace with one explicit immutable composition registry after principal-specific database admission. Remove SC15+ to SC14 and security-profile to r5na0027 temporary identity rewrites. | Completed within this slice; exact profile identity remains available to principal/profile equality checks. Prior compatible binary remains a rollback target. |
| SourceAcquisitionGate and legacy lock/wait branch | Earlier unscheduled fixtures; bff_trial_runtime, bff_trial_identity and joint_game_evidence; SC23+ resources inject DurableSourceScheduler | Retain facade and fallback. Actual callers remain; source gating is not proven dead code. SC25 and SC29 isolation checks assert scheduled mode. | Retire only after explicit supported-environment inventory and replacement coverage for every legacy caller. Deleting now would break existing admitted/tested configurations. |
| Principal, password and catalog admission lists | bff_application_database, password consumers, security_contract and product/cost catalogs | Retain. They validate distinct exact SQL/privilege catalogs, not just UI composition. A shared capability table cannot replace them. | A separate supported-floor decision and preserved empty-database/rollback/recovery proofs are required before narrowing. |
| SC20 and earlier cost/recovery paths | Historical migrations, catalog checks and recovery adapters | Retain where continued use cannot be disproved. No SC20 production re-adoption is planned or required. | Remove only proven obsolete runtime portions after caller/environment and compatible-code rollback evidence; unknown fee custody remains independently required. |
| Old reports, sessions, audit and fee records | Historical readers and recovery owners across schema generations | Unchanged; independent lifecycle. | Neither successful migration nor this refactor authorizes deletion or weaker reads. |

No production latency conclusion is inferred from static lock names or old timeout
constants. No source scheduler, provider limit, queue, fee, session, daily allowance,
permission or notification acknowledgement behavior is changed.

## October 13 maintenance recheck — analysis only

The initial recheck used pushed d3cc257b, then 7f853b1b. The following
candidate-level review uses pushed 6855680f7f99555f08bdc5035e71a9d6ef5bd145;
SC30 remains the adopted baseline. It supplements the earlier analysis without
repeating the composition refactor or narrowing support. The
[deployment record](deployment-documentation-maintenance.md) owns platform and
resource observations. Confidence below concerns the retention decision, not
production execution frequency or an exhaustive proof about every module.

### Unscheduled source gate and discovery lock

- **Scope and environment:** [SourceAcquisitionGate.acquire/identity](../../backend/src/game_market_intel/services/source_acquisition.py)
  and the unscheduled branches in [trial runtime](../../backend/src/game_market_intel/api/bff_trial_runtime.py)
  and [identity transport](../../backend/src/game_market_intel/api/bff_trial_identity.py).
  Pre-SC23 catalogs/fixtures use the lock; current scheduled composition injects
  DurableSourceScheduler. acquire() explicitly rejects scheduled mode.
- **Entry points:** BffApplicationResources.history selects the gate after
  admission; trial search calls identity() only for unscheduled mode. Identity
  transport selects a provider lock in scheduled mode and a request lock otherwise.
  [Competition source turns](../../backend/src/game_market_intel/services/competition_source_turns.py)
  require scheduled mode; that dormant B foundation is not production traffic.
- **Distinct test purpose:** [source gate tests](../../backend/tests/unit/test_source_acquisition.py)
  prove cancellation, identity failure/deadline and exact lease ownership,
  including that an old lease cannot release the next owner's lock.
  [Competition turn tests](../../backend/tests/unit/test_competition_source_turns.py)
  cover the separate scheduled adapter.
- **Decision:** retain, high confidence from direct branches and executable
  fixtures. No production frequency trace or complete external-constructor
  inventory was collected; the old lock is not proof of current global
  serialization. Exit requires an approved supported-floor change, replacement
  of unscheduled callers/fixtures and predecessor recovery coverage. Deleting
  it now removes distinct supported behavior and weakens rollback confidence.

### Earlier composition profiles and exact database catalogs

- **Scope and environment:** [_STEPS/application_capabilities](../../backend/src/game_market_intel/api/bff_application_capabilities.py),
  [database admission](../../backend/src/game_market_intel/api/bff_application_database.py)
  and [security profiles](../../backend/src/game_market_intel/storage/postgresql/security_contract.py).
  The registry spans g17aj0013 through SC30; the
  [local guide](../guides/local-development.md) still supports SC25 with
  management disabled. Composition deduplication is already complete.
- **Entry points:** configured BFF resource construction calls principal-specific
  metadata/catalog admission before capability selection. SQL catalog registries
  and migration/compatibility verifiers are additional entry points; counting
  ordinary imports cannot establish a safe minimum schema.
- **Distinct test purpose:** [capability tests](../../backend/tests/unit/test_bff_application_capabilities.py)
  resolve all 45 exact admitted identities and reject unknown/revision-only
  identities without granting successor capabilities.
  [database tests](../../backend/tests/unit/test_bff_application_database.py)
  reject metadata, privilege, interface and membership drift. These protect
  separate responsibilities; replacing admission with a capability flag is unsafe.
- **Decision:** retain, high confidence in those distinct responsibilities.
  This is not evidence that all predecessors are deployed today; current
  installation counts and every external rollback consumer remain unknown.
  Exit needs explicit environment retirement plus empty-database, principal,
  recovery and compatible-binary rollback proofs. No migration/catalog is
  deleted and SC30 adoption does not authorize a database downgrade.

### Frozen cost-policy branches and automatic recovery

- **Scope and environment:** [ResearchCostPolicy.usage_cost](../../backend/src/game_market_intel/research_reports/cost_policy.py)
  retains legacy usage interpretation alongside calibrated models;
  [check_response](../../backend/src/game_market_intel/research_reports/automatic_model_recovery.py)
  evaluates the immutable policy carried by RecoveryLease. SC14/SC20 catalog
  ancestry does not make those readers obsolete on an SC30 database.
- **Entry points:** [resource composition](../../backend/src/game_market_intel/api/bff_application_resources.py)
  owns AutomaticModelRecovery when the admitted capability is enabled, with
  PostgresqlRecoveryStore and an injected lookup factory. Durable claims and
  post-commit wakeups reach the reader without a new generation request.
- **Distinct test purpose:** [response verification tests](../../backend/tests/unit/test_automatic_model_recovery.py)
  include test_frozen_legacy_and_calibrated_policies_keep_their_own_bounds;
  [worker tests](../../backend/tests/unit/test_automatic_recovery_worker.py)
  prevent replay after an unconfirmed claim/failed finish and retain unknown
  outcomes. [Lifecycle tests](../../backend/tests/unit/test_automatic_recovery_lifecycle.py)
  prove no idle provider client and closure before the database.
- **Decision:** retain, high confidence that immutable old-policy interpretation
  is required; no live inventory was read to establish how many such records
  remain. Exit requires custody-aware evidence that recovery/read/rollback
  consumers no longer need a specific branch, independently of schema age.
  Removing it could reprice historical usage, strand unknown fees or change
  recovery semantics. No provider lookup or production settlement was performed.

### Explicit-root local maintenance API and CLI

- **Scope and environment:** [create_local_data_app](../../backend/src/game_market_intel/api/local_data_app.py)
  and [CLI projects list/show/delete](../../backend/src/game_market_intel/cli.py).
  These maintain retained filesystem records after retirement of the old React
  workbench; they are not mounted by the protected production application.
- **Entry points:** the documented factory accepts an explicit storage root or
  GMI_PROJECT_STORAGE_ROOT; CLI subcommands require --project-storage-root.
  Factory/CLI selection and registered local routes remain entry points even
  without a default-application import. The [legacy guide](../guides/legacy/README.md)
  restricts this maintenance surface to loopback and explicit retained roots.
- **Distinct test purpose:** [API tests](../../backend/tests/integration/test_backend_project_records_api.py)
  cover exactly five operations, unconfigured-root refusal, older records without
  input-review metadata, safe display and deletion limited to owned records.
  [CLI tests](../../backend/tests/integration/test_cli_local_persistence_contract.py)
  cover equivalent reference-only maintenance and actionable, path-safe errors.
- **Decision:** retain, high confidence from documented reachable interfaces and
  compatibility tests. External scripts and remaining user-owned roots were not
  inventoried; no private data was read. Exit requires separately approved
  retirement and a replacement for read/delete duties. Removal now breaks those
  duties and may force use of an old binary just to manage historical records.

**Bounded conclusion:** none of these four candidates has sufficient evidence
for deletion. Old report/session formats, image custody and audit records retain
their independent contracts; they were not exhaustively audited here.
[API grouping advice](../architecture/overview.md#api-grouping-recommendation)
owns the separate import/cycle/tooling proposal. This analysis changes no code,
database object, support floor or production configuration. Referenced tests
explain the coverage being retained; their presence is not new live acceptance.

<a id="october-14-old-mode-exit--approved-implementation-in-progress"></a>
## October 14 old-mode retirement

Approved scope: retire eight controlled startup profiles while retaining joint
production research, current local-page APIs and CLI/shared services. Baseline
pushed main was 86f4e674bc51fa513a299dcd3ebf395735aa5d78; native fetch,
FETCH_HEAD/main, gamemarketlens/main, direct remote and GitHub agreed.
The [B delivery record](competition-product-integration.md#reader-delivery-and-activation-inventory)
owns the preceding code/CI/Render evidence. This slice precedes A/B production
adoption and does not repeat earlier capability-registry consolidation.

**Checkpoint:** implementation, focused/isolated acceptance and corrected material
CI/Render delivery are complete at 35518fb74924cdecd3ff4d54eef79d15b743bf54.
The first material failure remains recorded below. No production configuration,
database, account, source collection or model call is included.

### Removed and retained owners

| Retired startup modes | Removed exclusive implementation |
| --- | --- |
| search_only, igdb_only | Fixed R3 activation parsing, admission and source-specific Render ingress |
| metadata_search, metadata_selected | Metadata startup parser and fixed-selection branches |
| steam_store_selected, steam_feedback_selected | Steam startup parser and exclusive controlled selections |
| itad_price_selected, opencritic_selected | Dedicated BFF configuration/runtime composition and fixed-source execution |

Seven source modules were removed: api/bff_itad_config.py,
api/bff_opencritic_config.py, api/bff_opencritic_runtime.py, and the four
research_reports/{metadata,steam,itad,opencritic}_configuration.py modules.
Caller review found their consumers confined to these retired profiles, except
for stale-key rejection, which now belongs to controlled_modes.py.

Six exclusive PostgreSQL drivers were removed: r3_postgresql,
metadata_research_postgresql, steam_store_research_postgresql, itad_postgresql,
itad_saved_parent_postgresql and opencritic_postgresql. Five exclusive profile
test files were removed; mixed files retain independent source parsing,
identity/citation, custody, session, cost and publication assertions under
current joint or generic fixtures. Dated results are historical, not rerun.
[Predecessor code and commands](https://github.com/Josh-Gamer/gamemarketlens/tree/86f4e674bc51fa513a299dcd3ebf395735aa5d78/backend)
remain available through Git; no runtime archive was created.

The shared opencritic_pg_flow module remains: GENERATE/RUN, issue, ledger,
configure and values_for have current joint, competition, private-access and
password-revalidation callers. Only its retired exercise was removed;
values_for now receives an explicit current mode. Provider key readers,
sources, service-layer reports and immutable historical cost policies remain.

Current controlled profiles are closed, joint_trial and joint_selected.
joint_selected is constructed for current admitted selections by
BffTrialResearch.controlled_for_selection; it is not an obsolete single-source
mode. Generic/local composition remains separately supported when controlled
configuration is absent. All eight old values and all twelve old setting names
are explicitly rejected before private values or provider clients are read.
There is no fallback to unrestricted or joint research. Disabled BFF composition
still ignores inactive configuration, as before.

The retained local caller is concrete: main.tsx selects App; its /research route
mounts lazy/ResearchEntry and GameResearchWorkspace in
GameMatchTechnicalPreviewWorkspace.tsx. Current actions use reportWorkflow and
api.ts for local IGDB, Wikidata, combined and Steam endpoints in api/app.py.
The [local development guide](../guides/local-development.md) still supports
this FastAPI/Vite flow. This is current-page reachability, not just old tests.
CLI commands invoke shared service functions directly, not those HTTP endpoints.
Keeping these supported interfaces does not require keeping old hosted profiles.

Historical formats/descriptors, migrations, sessions, fees/recovery and audit
retain separate lifecycles. New test_retired_report_reading verifies exact old
ITAD/critic JSON and Markdown after resource reconstruction, owner isolation
and closed-generation refusal. It does not authorize historical regeneration.
Current joint continuations and explicit Steam supplements remain supported.

### Evidence sufficiency and independent protection

Insufficient evidence means **no usable substantive evidence**. Source count,
an ordinary source failure, or missing information in individual sections cannot
by themselves reject the whole report. Verified identity alone is not
substantive evidence. The retained joint orchestration owns all cases:

| Offline case | Required and observed behavior |
| --- | --- |
| One ordinary source fails | Other valid sources remain; partial report saves with explicit failed-source outcome and coverage gap |
| Only one substantive source remains | Limited report saves with fourteen sections, including explicit insufficient-evidence sections |
| All sources fail | No generation-model dispatch, successful saved report or full-success count |
| Only valid identity fields remain | identity_only outcome; no generation-model dispatch, successful saved report or full-success count |

The six-stream unit matrix checks each substantive stream alone and each
ordinary failure independently. Identity, application permission, session,
unknown dispatch and fee hard stops remain distinct. Auxiliary provider failures
follow their existing private-joint exclusion policy; they do not widen
application permissions.

joint_fault_custody adds the missing protected HTTP/accounting boundary on fresh
SC32 PostgreSQL, with canonical socket isolation and fictional source/model
transports. Its four cases verify reservations, slots, source turns, model queue,
actual synthetic fees, successful-report counters, saved artifacts and cross-owner
404. Both successful cases settle five model stages; both empty-evidence cases
have zero model dispatch/spend, no saved report and no full-success increment.
Final receipt: %TEMP%/gml-retired-modes-faults-20261014-4/joint-fault-custody.json,
SHA-256 e85e96632fa861276a7be820940d7c03d8c0c3fcbee136d272bf608ca87beb97.

Failed/intermediate fixture runs are retained, not relabelled: run1 hit the
unchanged three-requests/minute guard; the fixture now waits for that window.
Run2 passed but its identity-only case used an obsolete IGDB game_type shape,
so it proved invalid-response handling, not identity-only sufficiency.
The unit fixture and PG fixture now use the valid taxonomy and assert the exact
identity_only reason. Run3 exposed missing cross-source identity bindings in the
fixture; run4 retains verified external IDs while stripping substantive facts.
No production guard was relaxed. Related synthetic logs/containers are retained
for diagnosis; these are not provider responses or production data.

### Compatibility, recovery and remaining delivery

October14 read-only inspection of original Render service
srv-daj0dkm7bikc73aac6g0 confirmed joint_trial and absence of the twelve stale
setting names. Only the non-secret mode value was revealed and hidden again.
This does not inventory unknown external checkouts. An external user of an old
startup profile must remain on the prior compatible binary or migrate explicitly.

Before A/B adoption, recovery is the already-live
cab60f176035533ed05cd857ab41d5acf216f6f4 binary with unchanged joint_trial on
SC30. It already contains SC31/SC32 compatibility. After a future migration,
recheck exact catalog/binary compatibility; do not downgrade the database.
Revert only this slice's code through the normal branch/CI path if needed.

All 554 focused configuration, admission, resources, joint source and continuation
tests pass. The earlier 126-test local/API/service selection and historical read
checks pass. Full B protected SC32 pipeline acceptance passes for successful and
translation-failure products, saved reopening, PDF, no redispatch and owner
isolation (%TEMP%/gml-retired-modes-b-pipeline-20261014). Seven changed Markdown
files have no missing paths or newly broken anchors. Ruff and formatting pass;
complete local mypy src/tests passed before the final assertion-only additions.
Full current material CI owns the complete backend, both typing platforms and
canonical CLI gate. Current password-revalidation compatibility passes all 39
gates on task PostgreSQL, including root/PDF publication, expired observation
refresh, Steam supplement saving, unchanged originals, replay refusal, ordinary
session continuity, provider failures and exact restricted-principal checks.
Receipt: %TEMP%/gml-retired-modes-session-20261014-5/gates.json.

Earlier shared-fixture failures are preserved in the numbered temp logs:
removing the old profile exposed an inherited historical model default; the
mock lacked the current background flag and then asserted its obsolete false
value; a supplement still expected an IGDB URL instead of its bound Steam URL.
values_for now explicitly selects LUNA_MODEL and the offline wire asserts the
current request/address contract. No runtime model or validation rule changed.

The complementary C17 root/child suite exposed fixed September retention dates
and SDK construction incompatible with canonical offline guards. Its active
synthetic scopes now use the current test timestamp and reuse the existing
no-SDK response facade, preserving request/usage assertions and socket guards.
All 33 C17 gates now pass, including root/child publication, supplement,
concurrent admission, actual synthetic session expiry, unknown-usage refusal,
revoke/rotation ordering and catalog-drift rollback. The verifier reported zero
real source/model calls and zero production SQL. Receipt:
%TEMP%/gml-retired-modes-c17-20261014-4/evidence.json; catalog SHA-256
05f6079bb2059a6482be1876b828aab0e511afd16cf5d2e9aa1cddd755e485dc.
The original expired fixtures and blocked SDK attempts remain failed evidence,
not production failures or live calls. Task PostgreSQL containers are stopped.

The first material CI run38512499659/job115683956317 passed formatting, lint
and both complete typing targets; backend pytest reported 13,586 passed, two
skipped and one failure. The retained local Store cancellation test still read
gate.config.ends_at after its obsolete controlled-mode fixture had been removed.
The correction tests the actual retained pairing lifecycle: active cancellation
succeeds, expiry refuses it, and either path plus rejected resubmission performs
no provider/model/fee work or save. It does not restore an old runtime mode.
All 43 affected Store/continuation cases, Ruff and complete local src/tests typing
pass. An initial test-only mypy selection lacked its source/peer discovery roots;
the canonical src/tests invocation resolves those preparation errors without
suppression. CLI and downstream CI steps were skipped after the failed run and
are not passed for that failed run.

Corrected material 35518fb74924cdecd3ff4d54eef79d15b743bf54 passed
[CI run38513910964/job115688303894](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38513910964):
Ruff/format, complete Linux/win32 typing, 13,588 backend tests (two skipped),
canonical offline CLI and the required final assertion. Unchanged frontend and
extension suites were skipped by the backend-only classifier, not newly passed.
Original Render service srv-daj0dkm7bikc73aac6g0 automatically deployed that exact
SHA as dep-db7gpgm0tbcc73brv5mg; Live was observed around05:03UTC on October14.
The public /health/ready returned204 at2026-10-14T05:03:25.5613755Z. No manual
deployment or configuration write was used.

Frontend files are unchanged. Reuse B's recorded reader, keyboard, real zoom,
narrow-screen and PDF evidence; no new browser layout claim is made. GitHub
Deployment display was not investigated. Continue the separately bounded A/B
uniform-policy implementation and adoption. Retirement does not complete the
original Goal.

## Original implementation and verification ownership

The earlier registry admits only explicitly named composition profiles; unknown successors,
near matches and Alembic-only identifiers cannot inherit capabilities. Database
metadata, fingerprints, least-privilege checks and exact administration profile
equality still run independently. Returned capability sets are immutable.
A lifecycle test double now returns its actual documented admitted-profile type
instead of None; existing ownership assertions remain.

Changed owners are bff_application_capabilities, bff_application_resources and
their two unit-test files. Local feedback owns four-file Ruff, five-file focused
typing, acquisition/cleanup and adjacent startup/source tests. Actual material CI
owns full backend, both complete typing platforms, static checks and guarded CLI.
Unchanged frontend/extension suites and builds follow the actual CI classifier.

## Offline evidence

- Initial adjacent selection: 115 passed (12.35s), covering resource/database
  admission, password startup, joint lifecycle, ITAD projection and source gating.
- New focused capability/lifecycle selection: 28 passed (1.30s). After correcting
  a test import, the affected resource owner passed again: 22 tests (0.96s).
- Four changed Python files pass Ruff check/format. Five focused source/test files
  pass mypy; this is not the complete CI typing gate.
- A bounded AST comparison executed only the prior composition-selection body
  from native Git c23f5027 against the new registry. All 44 profiles matched all
  14 resource flags plus password-policy/revalidation and management/notification
  capabilities. No database/provider input was used. The retained
  composition-parity.json SHA256 is
  43b17f652faf3795fefe425755dedbde9e98a748c928501cfec791b1420d4623.
- Fresh isolated PostgreSQL18.6 SC25/SC26 acceptance passed via the existing
  administration_identity_pg --compatibility verifier: empty-database bootstrap,
  predecessor/rollback startup, scheduled source graph, early-management refusal,
  broad/duplicate principal refusal, late failure, reverse-order exactly-once
  disposal and preservation of existing data.
  administration-compatibility-result.json SHA256:
  6aa0a4819add74cc1dc47857e46e67766059cf51b18161f43dba8c33eb9d8408.
- A second fresh isolated database passed the existing
  administration_notifications_pg --mode runtime verifier: SC28/SC29 migration,
  exact rollback, eight admitted principals, management enabled/disabled startup,
  scheduled sources, batch receipt replay, administrator isolation, unchanged
  business rows, eight prohibited SQL checks and six metadata-drift refusals.
  notification-result.json SHA256:
  fa56949b4c42afbab2ffc114e6db4ff303f4584ed3a32fc42331b5a118713add.
- Both verifiers used their canonical provider-isolated child environments and
  reported zero live provider calls. Task containers gmi-r6-192cc07a2f7b and
  gmi-r6-5d80376f660e are stopped. Evidence remains in the external temp directory
  gml-runtime-convergence-e529709487484923827de09fab600429.
- Retained local failures: two overlong Python lines, final-newline/format feedback,
  and one strict test import export error. Each received a literal scoped correction
  followed by the relevant passing gate; no assertion, worker or timeout was relaxed.
- Material b7681165 actual CI38201847950 failed one backend case after 13,133
  passes and two skips: the worker-ownership fixture set a private recovery flag
  before admission, which capability composition correctly recalculated. The
  corrected fixture supplies its test-owned capability at the composition seam;
  creation, reverse disposal and zero-provider-call assertions remain unchanged.
  This was not a production capability or database-admission change. CLI was
  skipped after that failure and was not passed. The failed run remains retained.
- The correction passed all35 lifecycle/resource/capability tests, Ruff check and
  format, and focused strict typing of five files. A new89-character test line
  was wrapped; a root-directory typing invocation omitted the backend source
  configuration and reported eight import-untyped errors. The corrected invocation
  from backend with the changed source/test owners passed without suppression.
  The correction changes only the fixture and this evidence; fresh complete
  backend, both typing targets and CLI remain owned by corrected material CI.

No new browser layout or download is introduced. The previous actual100%/200%,
keyboard and reflow evidence is reused only for unchanged UI bytes. Affected hosted
read-only acceptance after deployment checks startup, account/report availability
and management access without changing read markers or generating a report.
Complete local backend/dual typing/CLI are NOT RERUN - CI-owned. No new paid
three-account generation, real source/image fetch, password reset or production
database operation is part of this slice.

## Delivery and failure recovery

Deliver only after the local gates above, reviewed fixed material commit, native
Git reconciliation and actual required CI. Existing Render main auto-deployment
must not precede CI. SC29 needs no new migration or configuration. Prior observed
Live26a83361 (runtime-identical to notifications material9eb5d61c) and c23f5027
already accept the adopted SC29 catalog; this slice does not mutate that catalog.

After CI, independently read Render's selected commit and Live status, then perform
the affected hosted reads. If startup/deployment fails, retain diagnostics and stop
new rollout actions; restore the known compatible application binary through the
existing authorized deployment path, without downgrading SC29 or releasing unknown
fees. An unobserved automatic deploy is not a successful deploy. Newly required
production configuration or database work would need its own concrete authorized
scope rather than reuse of the closed notification migration window.
