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

The initial recheck used pushed d3cc257b; the final maintenance review repeated
only the affected call-site check at 7f853b1b, with SC30 still the adopted baseline.
It does not repeat the completed composition refactor, narrow accepted profiles
or delete code. The [deployment maintenance record](deployment-documentation-maintenance.md)
owns the new shutdown/environment observations and test results.

- SourceAcquisitionGate still has direct callers in trial identity/runtime,
  joint transport/evidence and the newly delivered competition collection/turn
  adapters. Scheduled provider turns and the legacy lock are mutually exclusive:
  acquire() rejects scheduled mode. The old lock is not evidence that current
  scheduled collection is globally serialized.
- BffApplicationResources selects admitted capabilities before injecting the
  durable scheduler. Unscheduled predecessor fixtures and explicit local paths
  still need the fallback. Before retiring it, enumerate supported fixtures and
  public constructors, replace all callers, and prove predecessor-code recovery.
- The centralized composition registry and exact database/privilege catalogs
  have different duties. Catalog registration, migration tools and configured
  application construction are entry points beyond direct imports; grep alone
  cannot establish a safe minimum runtime version.
- The local-data API and CLI remain reachable through explicit-root entry
  points. Historical readers, sessions, unknown fees, image custody and audits
  have independent retention/recovery lifecycles. No deletion candidate in
  these groups has sufficient evidence for removal in this batch.

SC30 does not imply permission to remove older catalogs or downgrade the
database during rollback. Keep current compatible code rollback and each
retained-data contract; investigate a specific obsolete branch only with its
caller, supported-environment, exit-condition and recovery proof.

## Original implementation and verification ownership

The registry admits only explicitly named composition profiles; unknown successors,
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
