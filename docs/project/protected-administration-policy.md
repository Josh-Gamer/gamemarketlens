# Protected administration and public-account policy

Role: in-progress implementation and bounded acceptance record.
Base: a60b0e6ac48cdc8e89cd7ad11efc69082f02ab13; branch
codex/protected-administration. Observation date: October10, 2026.
This continues the existing Goal after SC25/V3 adoption. October11 SC26 and the
designated main-account grant are adopted as recorded below. Hosted management
acceptance remains incomplete; public policy and registration remain closed.

## Approved scope and parameter decision

Implement the protected in-app management centre and remaining public-account
policy from the current Goal sections 5–6 and the approved strategic amendment.
Administration binds internal user plus external issuer/subject identity, separately from
long-term entitlement. The October 10 user amendment removes mandatory MFA for
administrator accounts and supersedes that condition in G16E section 20.
Purpose-bound fresh reauthentication, dedicated operator connections, stable
identity/session/grant binding and audit still apply. An email match or unrelated
login is insufficient. Password-only verified reauthentication may pass; existing
optional MFA is not disabled and no MFA enrolment/tenant Action is required.

October10 user approval fixes public-five-stage-2026-10-10-v1 for offline
configuration/acceptance: five complete successful reports, eight dispatched
product attempts and10000000000 usd_nano per UTC day. Three distinct products
with dispatched, still-unverified fees in one hour trigger a finite three-hour
personal cooldown. Reopening/export/replay are not new attempts; internal stages
belong to one product. Independent translation/strategy use an attempt without
creating a new report count. Designated long-term accounts remain exempt from
personal restrictions; shared source/model/security/platform protections remain.

The existing frozen complete five-stage reservation is1203188000 usd_nano;
eight such envelopes total9625504000, below the approved10000000000. These
are protective bounds, not typical bills, a current price quote, or authority
for future6/8/10-stage plans. A new plan requires recalculation and approval.
No production daily policy is activated by importing this configuration.

## Implementation boundaries

- Preserve SC25/V3 startup until an explicitly tested successor is adopted.
- Separate observation, day-allowance adjustment and exceptional manual recovery
  capabilities. Bind reauthentication assurance to exact session, identity and
  grant revision; sensitive changes need fresh assurance within five minutes.
  Server and database enforce authority without requiring an MFA method.
- Allowance preview uses exact current-day usage and revision. Changes must not
  erase consumption/reservations or alter global fee protection. Persistence must
  atomically record reason, before/after, actor, idempotent receipt and notification.
- Cooldown uses distinct product closures and verified dispatch, not per-stage
  isolation rows or read timestamps. Resolving actual fees removes the applicable
  trigger; elapsed cooldown never deletes unresolved monetary liability.
- Minimized incidents separate acknowledgement, account recovery and fee recovery.
  Do not expose report bodies, prompts, source text or credentials.

## Verification ownership and current state

Local focused ownership: domain permission/allowance/cooldown regressions,
affected daily-product persistence tests, lint/format/typing, and isolated
database migration/permission/locking/idempotency acceptance. Browser ownership:
three languages, keyboard/focus, actual100%/200%,320/390/640, direct-route refusal,
account switch/revocation and safe clearing. Actual material CI owns the complete
applicable backend/frontend/extension/build/type suites. Integrated administration,
final successor migration/startup, browser and delivery gates remain pending;
the component checks below do not establish integrated product acceptance.

October10 local evidence so far:

- 73 focused permission/allowance/public-policy/daily-product assertions passed;
 the expanded public-policy owner passed12 assertions after freezing literal
 approved costs and binding them to the current runtime factory in its test.
- 190 signed-ID-token/nonce-bound callback assertions passed after preserving
 the validated optional AMR tuple. The earlier 351 MFA/profile checks are
 historical pre-amendment results; their password-only rejection is superseded.
 After the user amendment, 361 access/reauthentication/profile checks passed:
 absent AMR, password-only and MFA-bearing valid handoffs may pass, while stale,
 wrong-purpose/account/session/grant and revoked authority still refuse access.
 Three-language requests preserve OAuth binding and max_age=0 without requesting
 acr_values. No live provider or production configuration change occurred.
- The isolated PostgreSQL18.6 component run a0977507-efc7-41b4-a3ca-30a1dd62e613
 passed transactional rollback, unchanged SC25 catalog/prior data,9 backfill rows,
 SQL/domain equivalence,12 permission denials across six request principals,
 cross-owner read/write progress, verified-fee early recovery, finite expiry and
 no timer reset on reread/late evidence. This is the personal-risk component,
 not final migration or application UoW acceptance. Its exact task container
 gmi-r6-a0977507efc7 is stopped and retained. No production/provider call occurred.
- Earlier component attempt843b1460-a296-4358-9995-a0aac47be835 stopped before
 candidate DDL with "Private research predecessor is ambiguous": the expected
 literal omitted SC20's resolved_at predicates. Reading the exact isolated
 predecessor and correcting those two predicates resolved the identified cause
 in the new component run; the failed gmi-r6-843b1460a296 container is also
 stopped and retained.
- Initial Ruff format checks failed; exact formatting corrections passed.
 Latest affected MFA/OIDC/profile/public-policy eight-file lint and format passed.
 An exact-edit helper incorrectly rejected an empty-replacement postcondition
 after the intended import deletion had succeeded. Independent strict UTF8,
 no-BOM/LF/final-LF and old-import absence checks confirmed the intended bytes;
 no second deletion or restoration occurred. Literal insertion precondition
 rejections made no writes and were corrected by unique surrounding anchors.

The pre-amendment Auth0 MFA reference remains historical research, not a current
prerequisite. Reauthentication uses the existing verified OIDC auth_time and
max_age=0 request. A finite server challenge binds the current grant, session,
OIDC attempt and purpose and is consumed atomically with its assurance. iat
cannot substitute for auth_time. The SQL draft additionally rejects reuse with a
new request ID, preserves finite challenge expiry, and avoids foreign keys that
would block the existing temporary OIDC cleanup. Native identity-component SQL
and grant-revocation races passed the bounded runs recorded below; protected
routes, final successor integration and browser acceptance remain pending.

- Administration component attempt caff7fc9-ac28-4a1c-8108-198baf49d462 failed
  before candidate DDL with SQLSTATE 42501. The migration principal cannot invoke
  the runtime security marker. The installer now uses the existing complete SC25
  catalog admission instead of widening privileges. The failed task container is
  stopped and retained.
- Corrected component run a069de3a-4bcd-4f79-a27f-97b9eec83a93 passed rollback,
  predecessor preservation, initially empty grants, forced RLS, 48 refusals across
  six request principals, password-only reauthentication, exact identity/session/
  grant binding, audit atomicity/replay and temporary OIDC cleanup. Synthetic
  299/300/301-second boundaries preserve the five-minute sensitive-action rule.
  Native pg_blocking_pids observed same-owner revocation waiting in the expected
  order while an independent owner progressed. This is component evidence, not
  a production grant, a controlled grant-management API or elapsed-time testing.
- Run 18cced9d-f1a7-46e9-a24a-1ad792cbaaa0 additionally exercised the typed operator
  adapter through real isolated transactions, challenge/completion replay and
  alternating owner contexts with connection-local proof cleanup. It passed the
  same component checks. All three administration task containers are stopped
  and retained; PostgreSQL was 18.6. Production SQL and live provider calls: zero.
- The affected access/reauthentication/typed-adapter suite passed 64 tests;
  four-file focused typing and affected Ruff checks passed. This does not replace
  final migration, application route, browser, material CI or delivery gates.
- The protected HTTP identity bridge and optional auth/report route composition
  use the existing session/CSRF and signed OIDC pipeline. The internal initiation
  result now carries the exact persisted attempt ID; it is repr-suppressed and
  never exposed on the wire. G17J/G17K document that narrow internal amendment.
  Three-language password-only callbacks publish a new cookie only after the
  administrator challenge completes; a revoked grant does not publish it.
- Initial initiation regression: 193 passed, one failed because the prior exact
  result-field assertion omitted the newly specified internal attempt ID. The
  corrected assertion also checks invalid IDs, outcome binding and redaction.
  The next HTTP/initiation run retained four failures: an anonymous POST without
  CSRF was expected to return 401 instead of the existing preflight 403, and three
  locale cases expected absent AMR to be None rather than the validated empty
  tuple. No production security check was changed to satisfy these tests.
  Focused correction passed 18 HTTP cases; adding explicit anonymous GET 401
  coverage and the real bridge owner passed 29 cases (gml-admin-routes-a19d7f4b).
  The earlier failed results remain part of this record.
- Configuration freezes an explicit, disabled-by-default operator URL, independent
  of ordinary/auth/password principals and bound to the same database. Enabling
  administration still requires password security. No MFA flag is required and
  public signup is unchanged. Configuration plus affected application/history
  runtime tests passed 170 cases (gml-admin-config-1e2da470); six-file Ruff checks
  passed. Focused typing passed seven HTTP/auth files and five configuration
  files after correcting a test ignore location and resolving the actual shared
  integration fixture during type checking. Prior type/format failures were
  preparation/annotation issues, not ignored runtime failures.
- Controlled grant/revocation now uses a migration-only interface, separate from
  browser operator capabilities. It binds the exact user/external identity and
  issuer/subject digests, expected revision, closed reason and request ID.
  Principal-bound append-only receipts preserve before/after values; a replay
  returns its historical receipt without reinstating revoked permissions.
  Ordinary request principals cannot invoke the function or edit its audit.
- Native run 1734040b-316e-4b95-808b-08374b684050 passed controlled grant/rollback,
  six-principal grant denials, 54 identity/table denials, exact binding and
  revocation races. Review then aligned role changes with the existing user
  lifecycle updated_at field and added unchanged-business-data assertions.
  Final component run f5207e30-a289-4053-81f5-1efcf8ccb854 passed those checks and
  proved that other accounts, sessions, reports, usage and fees remain unchanged.
  Both PostgreSQL18.6 task containers are stopped and retained. No production
  grants, SQL, provider calls or public parameters were adopted.
- Five-file Ruff lint/format passed after one import-group and two formatting
  corrections. An exact-edit helper rejected an empty replacement's readback
  count after deleting the obsolete fixture grant function; immediate full
  readback/diff confirmed the intended deletion, and its call was then replaced
  with the controlled interface. No failed native gate was retried unchanged.
- Allowance component now has exact UTC-day/usage/policy/revision preview,
  an atomic append-only receipt plus owner notification, and actor-bound replay.
  Password-only sensitive assurance remains sufficient; ordinary reads retain
  the session assurance. No action rewrites usage, fees, sessions or reports.
- Native allowance run e31cdc94-9eb7-4f16-a58e-4af6d4794d18 failed when the
  function owner's SELECT FOR SHARE could not see the policy-control row.
  Read-only diagnosis confirmed SELECT saw it but locking SELECT returned zero:
  the RLS UPDATE visibility was missing. The correction grants only singleton
  locking visibility with WITH CHECK(false); a native negative test proves even
  a no-op control UPDATE remains forbidden.
- Corrected native run 1718c8dd-822a-4271-81fb-a13cdbff8657 passed allowance
  preview/CAS, commitment floors, stale usage/policy/assurance refusal, atomic
  audit/notification rollback, replay and opposing-owner lock ordering observed
  through pg_blocking_pids. It also passed 72 request-principal identity/table
  denials and the integrated grant/identity checks. Both task containers are
  stopped and retained. PostgreSQL18.6; production SQL/provider calls: zero.
- Focused allowance/adapter/projection regression passed 44 tests. Seven-file
  Ruff lint/format and four-file source typing passed. An incorrectly scoped
  mypy invocation explicitly included verification tools (outside the CI
  src/tests typing gate), traversed their historical untyped helpers and failed
  with 2,113 diagnostics in 109 files. That failure is retained, not reported as
  a passing tools typing gate; the corrected source scope uses unchanged strict
  settings. Full applicable CI typing remains pending.
- Owner/day allowance reads now feed the product repository snapshot and fresh
  reservation in the same owner-locked transaction. Only an exactly admitted
  administration profile selects this path; predecessor SC21-SC25 keep their
  existing query, and an adopted read failure never falls back to base limits.
  The catalog proof carries its verified profile within the same transaction
  and is invalidated on rollback, without caching permission or allowance data.
- Native component run b58a85f5-556e-4923-9337-6803f030314c passed 90 management
  identity/table/internal-function denials and 11 owner-read denials, actual
  repository snapshot/reservation, duplicate-request accounting and day/policy
  expiry. The test substituted only the not-yet-final SC26 catalog admission
  result; actual runtime roles, session proofs, RLS, owner locks, SQL and journal
  arithmetic ran on PostgreSQL18.6. It is NOT final SC26/catalog/UoW acceptance.
  Synthetic usage was restored and all request mutations rolled back; the task
  container is stopped and retained. No model invocation or production SQL.
- Owned allowance and affected transaction/publication admission unit tests:
  37 passed. Thirteen-file focused source/test typing passed after correcting a
  test-only invocation that omitted the source package root and produced 34
  import-untyped diagnostics. Strict typing/configuration was not weakened.
  A line-length failure and formatter findings were corrected by exact edits;
  affected Ruff checks passed. Full material CI remains pending.
- Owner allowance notices now have bounded keyset pagination, minimal historical
  before/after limits and UTC expiry, plus an idempotent acknowledgement. Ordinary
  authenticated connections use only owner-scoped functions; operator/other
  request families and unbound, foreign or revoked sessions cannot use them.
  Reads do not renew sessions or allowances; acknowledgement changes only its
  timestamp and never marks account/fee recovery.
- Native run 0b067a04-cf77-465d-ad06-a56c19a3219e passed 18 notice permission
  denials, repeated read without writes, exact two-page traversal of 61 synthetic
  notices, expired historical notices, same-result acknowledgement replay and
  unchanged allowances, audit receipts, sessions, usage, reports and fees.
  The component also retained its 90 management denials, 11 owned allowance
  denials, controlled grants and lock-order acceptance. PostgreSQL18.6; the
  labelled task container is stopped and retained. No production/provider call.
  This remains component evidence, not final SC26/catalog/application acceptance.
- Notice projections/adapter regression passed 29 tests. Nine-file source/test
  typing and seven-file Ruff lint/format passed. The first test run had a
  deprecated instance model_fields warning; class-level access corrected it and
  the final run passed without warnings. Initial formatting and three line-length
  failures were corrected with literal edits; their failed checks are retained.
  A literal insertion helper rejected a containment precondition before writing;
  the insertion was then narrowed with the adjacent import anchor.
- Protected allowance HTTP now supports bounded read, current-state preview and
  atomic change proposals. Real session/CSRF services bind the acting account;
  browser-supplied state is only a CAS proposal, never authority. Permission,
  stale-state and persistence failures retain distinct closed responses, preserve
  a valid login and do not retry. Reads leave session activity unchanged.
- Focused HTTP/identity regression passed 70 tests, including password-only
  login, ordinary-account denial, revoked sessions, malformed/oversized inputs,
  stale day/policy/usage and safe persistence failures. Operator persistence is
  synthetic in these HTTP tests; native end-to-end HTTP acceptance remains open.
  Five-file Ruff lint/format and twelve-file focused typing passed. Initial Ruff
  line-length/unused-import/format failures were corrected by exact edits.
  The first focused mypy run rejected a test's indirect non-exported auth fixture
  import; importing that fixture from its actual owner resolved the error without
  changing strict settings. No live provider or production database was called.
- Native allowance HTTP bridge passed on PostgreSQL18.6 in task
  b8ddba36-6480-4382-bb4e-56d60af6a6a9. Real application session/CSRF resolution
  reached the dedicated operator adapter and native SQL: read/preview, injected
  notification-write failure with full transaction rollback, one committed
  change plus identical replay, stale preview, actor-bound replay rejection and
  ordinary-account rejection passed. Independent stored receipt parsing matched
  every preview field; sessions, reports, usage and fees were unchanged.
  Existing synthetic sessions temporarily received codec cookie bindings, restored
  afterward. This tests native HTTP integration, not provider login or final
  production application pool/catalog admission. Provider and production calls: 0.
- The first native HTTP attempt (9be64f4e-cc0f-4da2-88f1-ef5c9313d9fb) failed
  before requests because the fixture supplied a 14-character OIDC transaction
  HMAC bundle ID where the constructor requires exactly eight. A no-database
  constructor probe reproduced rejection and acceptance; the fixture now uses
  adminh01. The next attempt (c4cd996b-ed3a-41aa-b9b1-06c5cd245b94) reached final
  receipt readback but compared raw PostgreSQL UTC +00:00 with normalized HTTP Z.
  Readback confirmed the representation difference. Full typed receipt comparison
  corrected that assertion without removing any field or boundary check.
  Both failures remain retained; all three labelled containers are stopped.
  Failure diagnostics now retain at most five exception categories and frame
  locations, without arguments, SQL inputs, frame locals or connection values.
  Initial new-verifier Ruff import, long-line and format checks were corrected
  by exact edits; lint/format subsequently passed. A containment precondition
  rejected one insertion before writing; a narrower literal anchor was used.
- Owner-notice HTTP now uses real session/CSRF authorization and the ordinary
  authenticated SQL family, without admin authority or a client-supplied owner.
  Bounded reads, exact cursors, idempotent read markers, local failures and passive
  session handling passed 40 focused tests. Together with shared authentication,
  history and administrator routes, the affected seven-file regression passed
  189 tests; nine-file strict typing and affected lint/format passed.
  The first notice test used a five-hour jump against its twelve-hour synthetic
  idle policy; changing the fixture to its exact stored expiry corrected the
  assertion. A shared-route regression then rejected unexpected notification
  routes in a legacy non-password configuration. Registration is now gated by
  the existing password profile; absent stores remain closed with 404. The old
  exact route assertion is unchanged, and both profile cases are tested.
- Native notice HTTP passed in labelled PostgreSQL18.6 task
  1d0f3c6b-571e-4296-94ed-651a026ab7a4: ordinary-owner read/cursor/acknowledgement,
  repeat idempotency, foreign/missing same refusal and independent stored-marker
  readback. Read-only requests left all rows unchanged; acknowledgement changed
  only its notice marker, with no allowance, fee, session or report change.
  The existing allowance HTTP rollback/receipt and no-mandatory-MFA identity
  checks also passed in this run. The result JSON was independently read and the
  exact task-labelled container stopped. Provider and production calls: zero.
  This still excludes final catalog/application-pool and browser acceptance.
  Initial verifier format findings were corrected with exact edits. One exact
  insertion was rejected by the containment precondition before any write;
  narrowing its import anchor completed the authorized edit.
- The web administration connection now has its own function-only capability,
  gmi_administration_runtime; it does not inherit the broader maintenance
  operator role. Metadata admission rejects extra memberships, SET/ADMIN options,
  privileged role flags, table/column/view/sequence access, DDL, extra callable
  functions and onward grant rights. The installer requires a separately
  provisioned role; it never creates a login or grants an application user access.
- PostgreSQL18.6 task 36964afe-d579-4687-b8b5-ae2146d902c0 passed 23 injected
  principal faults, eight prohibited SQL operations and eight other principal
  family refusals. Grant rollback and the real session/CSRF/allowance/notice HTTP
  chain passed using this narrow connection. Audit/notice atomic rollback,
  replay, isolation and no-mandatory-MFA checks remained intact. The independent
  result was read and the task-labelled container stopped. No production/provider
  call occurred. This is principal and native HTTP evidence, not final catalog,
  application lifespan or production permission adoption.
- The affected configuration regression passed31 tests; four-file focused typing
  and six-file Ruff lint/format passed. Initial new-verifier line-length and
  formatting findings were corrected with literal edits. Complete material CI
  remains pending; its full suites were not duplicated locally.
- October 10 incident projection now appends only allowlisted metadata from
  product closure, execution isolation, bounded verification and cost receipts.
  Bound stages merge under one product; legacy operations retain their own key.
  Remote-status resolution is explicitly not fee settlement. No private inputs,
  response identifiers, report bodies or provider observations enter this log.
- PostgreSQL18.6 task 8a805136-8236-4ae4-a215-90b30d1d0532 passed component
  installation/rollback, product merge, legacy isolation, minimal recovery
  timeline, acknowledgement replay/conflict/rollback and new-event unread
  preservation. A second administrator created its first read watermark while
  target-owner, cost-control and incident-update locks remained held. This is
  lock independence under a finite guard, not a production latency measurement.
  Acknowledgement changed neither money nor execution. Four internal incident
  SQL attempts and108 combined runtime permission attempts were denied.
  Existing narrow-principal faults and no-mandatory-MFA identity/HTTP checks
  remained passing. Independent result readback completed; the exact labelled
  container was stopped and retained. Production/provider calls were zero.
- Three source files passed focused typing; affected five-file lint and
  four-file formatting passed after literal import/line-layout corrections.
  No product-test failure preceded the passing native incident run. The
  synthetic journal/receipt inserts test projection and privacy, not real
  provider reconciliation or complete product execution.
- Incident list, revision-bounded timeline and personal acknowledgement now use
  protected HTTP routes, real session/CSRF checks and the function-only web
  connection. Ten-item immutable creation cursors and fixed through-revisions
  prevent updated incidents moving across pages or silently omitting history.
  Closed typed facts reject private fields; responses retain the existing16KiB
  limit. Reads are passive and do not renew sessions or acknowledge incidents.
- The affected seven-file unit/integration regression passed166 tests without
  warnings. Twelve-file focused typing and affected lint/format passed.
  An initial Pydantic alias warning was removed by using the nonzero UUID
  validator without a field-only repr option. No provider calls occurred.
- PostgreSQL18.6 task5fbd1021-bc1d-4a95-88f1-8f9041bdfe25 passed real protected
  HTTP list/timeline/acknowledgement:25 distinct incidents, complete fixed-revision
  pagination while a new event appends, personal acknowledgement/replay and a
  still-unread new revision. Ordinary users could neither inspect nor acknowledge
  existing or missing incidents. Independent readback confirmed only the caller's
  read marker and audit changed; fees, execution, reports and sessions remained
  unchanged. Reads completed with target execution/fee/incident locks held.
  This is lock independence, not Render performance evidence.
  Existing password-only reauthentication,120 combined runtime permission
  denials,23 narrow-principal fault cases, allowance and owner-notice HTTP checks
  also passed. The result was independently read and the labelled container
  stopped and retained. Production SQL and live provider calls were zero.
- Two failed native attempts remain retained. Task
  c6eb5520-3929-4d82-8ede-1055c7f265ba stopped at principal admission: removing
  every space from PostgreSQL type signatures corrupted timestamp with time zone.
  Normalizing only comma separators fixed the comparison without broadening the
  callable-function allowlist. Task56bdc5d5-f214-4399-85c2-e49135082434 then stopped
  with23505 during pagination fixture setup: it tried to bind additional research
  operations to a product that already had that operation kind. The real unique
  constraint correctly refused it. Pagination now uses explicitly synthetic
  journal revisions, retaining the existing source-trigger and privacy checks;
  this is not evidence of real recovery or extra product executions. A bounded
  rollback probe confirmed revision22 then restored revision8 before the corrected
  native run. Both failed containers are stopped, with their evidence retained.
  Literal-edit containment checks also refused insertions before writing; narrower
  exact anchors completed those edits without replacing whole files.
- Incident-bound current execution and fee records now have a passive protected
  HTTP projection. Research, translation and strategy keep queue state, released
  slot, remote status, actual fees and remaining reservations separate. Missing
  records remain unknown; a completed remote response or released execution slot
  does not imply settled fees. Only minimal allowlisted columns are granted;
  provider response IDs, binding payloads and report text are excluded.
- The affected four-file regression passed69 tests; focused typing passed12 files
  and lint/format passed11 files. Initial typing commands omitted shared test
  helpers and then named an integration helper under unit; the corrected explicit
  file set passed. Local Ruff line-layout failures were corrected exactly.
- PostgreSQL18.6 task79e881b3-3da0-4b91-9f40-5186567e440b passed the new three-family
  projection through the dedicated web principal, including real session/CSRF
  guards, missing-incident refusal, ordinary-account and mismatched-CSRF refusal,
  unchanged database snapshots, excluded private markers and reads while all
  target execution/fee/incident rows were locked. The finite three-second guard
  proves lock independence in this fixture, not Render latency or capacity.
  The existing identity, password-only sensitive reauthentication, allowance,
  notification, incident timeline,126 runtime denials and23 principal fault cases
  passed together. Result readback SHA256:
  f994278867286d7a80365e783c6d8a846eba1ccfe83bb83a0ad4f7a55de46ab0.
  Its exact labelled container is stopped and retained; production/provider calls
  were zero. The result remains component acceptance, not final migration/UI.
- Four preceding failed native runs are preserved:
  5bc5e067-95da-417d-8465-d1613e9ee367 nested the canonical fixture's event loop;
  2732956f-2e56-48c6-b2b6-4571630cc112 used random publication IDs instead of that
  fixture's exact run/manifest binding;
  56160e52-5cd3-47c8-b4c1-041ca0b1e8fc inserted cost rows before a queue permit;
  a3d88a84-6609-4538-84d0-0aaf1e7e442e retained the ordinary cookie while checking
  a missing incident with the administrator's CSRF value.
  The latter two were correct guard refusals, not production security defects.
  A local preparation probe still failed after adding finite control rows; the
  exact PostgreSQL cause was the missing queue permit, not those control rows.
  Creating sequential ready permits with matching transaction proof then passed
  a bounded fixture-only probe without disabling any trigger. A separate guarded
  missing-ID probe returned P0001 with no writes before the corrected full run.
  The HTTP fixture now explicitly checks mismatched-CSRF refusal and restores the
  administrator cookie/CSRF before expecting409. All four failed containers are
  stopped and retained. These corrections do not erase the original failures.
- Incident-bound admission facts now have a passive protected HTTP projection:
  current account/platform budgets, queue counts, UTC usage, active policy,
  allowance revision and distinct short/legacy/public cooldowns. Missing records
  remain null, exemptions do not release unknown fees, and the projection never
  authorizes model dispatch. Only minimal allowlisted columns are readable.
- The affected three-file regression passed61 tests; focused typing passed15
  files and affected lint/format passed. PostgreSQL18.6 task
  2daa7ebf-1ff4-4bf1-8cb3-1728111886e8 passed real protected HTTP and the dedicated
  function-only principal, including unchanged database snapshots, correct
  public/legacy cooldown basis, allowance/usage distinction, ordinary-account,
  missing-incident and mismatched-CSRF refusals. Reads completed with account,
  global control, fee, queue and incident row locks held. This finite local
  lock-independence proof does not establish Render performance or capacity.
  Password-only sensitive reauthentication,138 runtime denials,23 principal
  fault cases and the preceding incident/allowance checks also passed.
  Independent result SHA256:
  e8a5547e8f13e751c74d6cf78c3baa791d4e29f5ebc1cd40fb918b383999a25d.
  Its exact labelled container is stopped and retained; production SQL and live
  provider calls were zero. Final application/catalog/UI acceptance remains open.
- Failed native task62f4c47b-9da9-48b1-b531-d9c32f5d0f8f remains retained and
  stopped. Its fixture inserted a risk isolation and then changed its timestamp;
  the incident source-idempotency guard correctly rejected changed facts under
  the same source key with P0001. Creating synthetic records once at their intended
  timestamps fixed the fixture; no runtime guard was relaxed. The corrected
  native run above followed this diagnosis, preserving the original failure.
- Historical incident backfill now projects existing minimal journals in the
  enclosing migration transaction. Stored event times are preserved; current
  recovery-job state is explicitly a backfill observation, not an invented
  historical transition. Finished checks exclude private payloads and unfinished
  checks. Replays add no records; temporary SELECT policies and append authority
  are removed before commit.
- October10 PostgreSQL18.6 taskd9f02989-ba88-47fc-aa89-25a9abb796cd passed the
  restricted-principal rollback/commit, two incidents with ten events, original
  data preservation, typed readback, replay and late-status-without-settlement
  checks. Independent result SHA256:
  21521f6d83f19cbfe6a7c931f15541af5621c05b2e266b45531986f6909352a4.
  Task4341f3eb-c8fc-4357-a39f-3b5048b2a4b9 then passed the affected guarded HTTP,
  password-only sensitive reauthentication,138 runtime denials and23 principal
  faults with the backfill installer present. Both labelled containers are
  stopped and retained; production SQL and provider calls were zero.
- The affected incident/HTTP regression passed47 tests, seven-file focused
  typing and six-file lint/format passed. Initial lint import/line-length
  failures were corrected by exact edits. Initial typing omitted the shared
  integration helper, then incorrectly named it under unit; adding its actual
  integration path resolved those command-scope failures without code changes.
  These component checks do not establish final migration or UI acceptance.
- October10 13:02 UTC: passive per-incident attention now derives a persistent
  pending-fee milestone at24h and repeated-failure priority for three distinct
  incident subjects within1h. Source occurrence dates, not backfill insertion
  dates, own those boundaries. Product stages still merge into one incident.
  These presentation rules do not change admission, cooling or fee policy.
  Separate per-administrator priority markers preserve new-history unread state;
  acknowledgement writes only its markers and idempotent audit receipt.
- PostgreSQL18.6 task9264d989-1ef7-4499-82fa-b34f79a908fd passed the new priority
  boundary, missing-ledger, deduplication, personal acknowledgement, rollback,
  replay and held-target-lock checks. Existing guarded HTTP, password-only
  reauthentication,162 runtime denials and23 principal faults also passed.
  Independent result SHA256:
  cb1dc79c63f3f2c5bbd2fb9f475706ea3275d03e65c2b748b87b1da0aed5e827.
  Its labelled container is stopped and retained. No production/provider call ran.
  New attention itself was checked through guarded SQL with the dedicated web
  principal; its HTTP/UI and aggregate unread integration are not yet accepted.
- Focused attention/reauthentication/configuration regression passed79 tests;
  five-file typing and eight-file lint/format passed. Initial lint reported three
  long lines and formatter reported four files; exact formatting corrections
  resolved them without semantic changes. This turn repeated the incorrect
  distribution-name preflight lookup; reading pyproject.toml and using its actual
  distribution name corrected the probe. No dependencies were installed.

## October11 attention HTTP and aggregate unread acceptance

- Per-incident attention HTTP passed taskc818d6b9-19b4-4f9c-9576-d5989b181dc9:
  actual isolated session/CSRF/dedicated-principal reads, concurrent acknowledgement
  replay/conflict, personal unread markers and unchanged fees/execution/sessions.
  Independent result SHA256:
  8f6bc6ddbd56fcacf475ee6da14195e97ca188336c39f99f90554c1e8c4104cb.
  Its container is stopped and retained. Focused HTTP regression passed84 tests;
  six-file typing and seven-file lint/format passed. Initial typing omitted the
  integration helper and its explicit fixture re-exports; correcting that scope
  and exports resolved18 errors. Initial lint/format failures were corrected.
- Aggregate unread now uses one guarded set query over journal revisions and
  time-derived priority, independent of the newest incident page. The response
  contains only observation time and a boolean. Single-incident attention shares
  the same rule implementation. No per-item ledger query loop, fee settlement,
  execution write, model call or session renewal is introduced. Read failures
  return503 rather than an invented false/empty state.
- PostgreSQL18.6 task5524469f-c570-4e90-a239-f069d729c7a6 passed empty/fully-read
  false, an old priority outside the first page, new revision after acknowledgement,
  personal guarded HTTP, ordinary-account refusal and held-target-lock reads.
  Existing attention/allowance/admission/identity checks also passed, including174
  runtime permission denials and23 dedicated-principal fault cases. Independent
  result SHA256:
  b1ff1a59a5573ef98af2badbcaaf815d42ffd41956163431ce382ea2c9e76490.
  Its exact labelled container is stopped and retained. Production SQL and live
  provider calls were zero. This bounded synthetic check is not whole-history
  load/capacity or Render latency evidence; the existing statement deadline remains.
- Original failed tasksdd0ccfdc-410e-4e69-9b12-630a4f37a471 and
  d8bcf037-7bbd-4537-b3d4-6c6cd272f47c are stopped and retained. The first fixture
  duplicated a product/research stage and was correctly refused by23505; the
  correction adds the distinct translation stage. The second used an old SQL
  session proof during a temporary HTTP-cookie binding and was correctly refused
  by42501; read/acknowledgement now stay on the HTTP path. Runtime constraints and
  authorization were not relaxed. The corrected run does not erase either failure.
- Aggregate-focused regression passed102 tests; seven-file typing and twelve-file
  lint/format passed. Initial lint found seven issues and three formatting files;
  exact corrections resolved them. The later fixture correction had one89-character
  line, corrected before its successful lint/format and native run.

## October11 manual verification request preparation

- Added a disabled-by-default manual-response-review-v1 candidate for an explicit
  review of one exact incident/operation/stage with released execution and held
  fees. It requires a saved response, exhausted/ended automatic recovery, fresh
  sensitive authority, a reason and a current preview digest. The candidate bounds
  are four lifetime requests per stage, at least one hour apart; they do not reset
  automatic checks, release reservations or activate production GET authority.
- A guarded preview excludes provider IDs/private bindings. The digest includes
  those bindings so changed data cannot reuse an old preview. Request, immutable
  audit receipt and pending check commit atomically. Exact actor/input replay
  returns the same receipt; conflicting input and expired/revoked authority refuse.
  The request lifetime cannot exceed the existing five-minute reauthentication
  window or its session/password-proof deadline.
- Focused domain/adapter regression passed46 tests and four-file typing passed.
  Eight-file lint/format passed after literal corrections. Original lint found
  eight issues/six formatting files; typing found two incorrectly broad constant
  annotations. The annotation correction had one long line, subsequently fixed.
  A prewrite literal guard refused an import edit; its corrected unique anchor
  resolved the resulting transient missing-import lint failure. No gate was waived.
- PostgreSQL18.6 taskfa2d7bd0-1281-48a1-bd2f-5827d5983ee7 passed migration rollback,
  current binding CAS, concurrent first submission/replay, six direct-table
  permission denials and seven actual SQL refusal boundaries. Observed blocking
  proved global-before-owner order, with owner rows obtainable while waiting.
  Snapshot comparisons confirmed rollback and unchanged fees, slots and sources.
  Independent result SHA256:
  42ba054b0c03619f236600900267a36d55758a062103710f0f0cb35d07c4f9f3.
  Its exact labelled container is stopped and retained. No live provider or
  production operation occurred.
- Failed tasks69a0e176-52e6-4911-a023-98a37da0a8c2 and
  13023d35-023f-4061-b7aa-09f88d86e9be are stopped and retained. The first boundary
  helper sent JSON UUID/date strings to strict Python-object validation; a pure
  synthetic probe reproduced the four type errors. It now uses strict JSON
  validation, matching the adapter. The second missing-response fixture retained
  its old observation/status and was correctly refused by23514; all three fields
  now represent a coherent unknown response. Database constraints remain unchanged.
  These corrected tests do not erase either original failure.
- This acceptance covers preparation only. Finite provider dispatch, single-flight
  coordination with automatic checks, verified settlement, HTTP/UI and final
  catalog/pool integration still require implementation and acceptance.

After administration reaches its safe delivery point, implement the user's
October11 approved signed-out account card adjustment: a600–680px left-aligned
card, clearer login heading/description, the button below with24px separation,
and the registration hint inside as secondary text; retain responsive full width.

## October11 manual verification execution component

- A committed manual lease now permits at most one bounded response GET. Replayed
  requests, lost claim acknowledgement and unknown settlement commits cannot
  redispatch it. Passive status reads never call a provider. Private response and
  request binding metadata stay on the server; browser status is a typed receipt
  and a finite outcome. Translation must have its frozen stage budget before claim
  commit. No database transaction remains open across provider IO.
- Manual and automatic claims share the existing global accounting lock and one
  verification flight. Manual checks do not restart the automatic four-attempt /
  24-hour schedule. Settlement reuses exact bound-usage validation, rechecks current
  identity/grant/session/freshness, preserves unknown liabilities and never releases
  an already released model slot twice. The manual policy remains disabled by
  default and requires separate production activation authority.
- PostgreSQL18.6 taskb073879b-ae94-46a6-9651-9ce288f2f316 passed request rollback,
  seven refusal boundaries, six runtime table denials, concurrent claims, shared
  flight in both directions, revocation/binding changes during GET, unknown and
  expired-result preservation, positive bound settlement and exact replay.
  Independent result SHA256:
  9051f44ac060bb0e43c10a2e2e644fbfbb3f4fc659853e2654575608222a6360.
  The fixture made one synthetic lookup, zero live provider calls and zero
  production operations. Its exact labelled container is stopped and retained.
- Original failed tasks remain retained and stopped:
  0ee48749-8b71-42af-883e-7ceb2bd3d7d5 used a pre-dispatch failure fixture with a
  dispatch timestamp and was correctly refused by23514; a rolled-back probe
  identified report_translation_attempts_check2 before correcting the fixture.
  4c7203ee-fc33-4a0a-b63d-8ef3b16ddaba exposed42702: the claim's state variable
  shadowed the job column; the query now explicitly qualifies that column.
  cae4df95-e9b7-4a60-8bf0-f15610de3353 used a policy without translation_output;
  a pure synthetic probe reproduced terminal_usage_missing and the corrected
  policy produced terminal_usage with100usd_nano. The new pre-commit stage check
  additionally rejects this invalid policy before a GET. No assertion was weakened.
- Focused domain/adapter/automatic regression initially passed85 tests; the final
  changed adapter and stage cases passed34, including the new rejection. Seven-file
  typing passed on final bytes. Nine-file implementation lint/format, both new
  native helpers and the changed boundary helper passed. Initial implementation
  lint found14 issues; native-helper lint found seven; literal corrections resolved
  them. An earlier exact-edit post-write count check failed because the new assertion
  already appeared elsewhere; immediate full diff inspection confirmed the intended
  edit, and unique-context formatting restored verified postconditions. Other
  containment guards stopped before writes. No dependency repair occurred.

Manual-recovery HTTP integration and its dedicated web-principal acceptance are
recorded below. Final catalog admission/application-owned pool, administration /
notification UI, aggregate badge presentation and final SC26 migration remain open. Candidate configuration is not production activation;
component transports and data remain synthetic. Full material CI, browser and Git
delivery are not established by these component results.

Environment preflight initially used the incorrect distribution name
game-market-intel and failed metadata lookup. Correcting only the probe to the
existing project name game-market-intelligence-agent verified the exact worktree
Python, editable backend path, Setup marker and sibling dependencies. No install,
dependency repair or environment configuration change occurred.

Production database/config/permissions and dedicated principal adoption still
need a concrete tested checklist and applicable authority. Mandatory Auth0 MFA
configuration is outside the revised implementation and acceptance.
Existing production windows are closed. Two execution slots, Render USD7,
public registration closure and historic unknown fees are preserved.

## October11 manual verification HTTP and dedicated principal

- Guarded preview/status/check routes now use current server-derived identity,
  session, capability, CSRF and origin checks. Only explicit check creates a
  provider client; passive reads and denied/unconfigured operations do not.
  Public payloads exclude provider identifiers and private binding evidence.
  A cancelled HTTP request drains its owned worker through settlement before
  closing the client; replay/status cannot repeat the committed lookup.
- The dedicated administration login now receives only the sixteen exact
  operator-facing functions and two claim/finish functions. Ordinary runtime
  retains no administration privilege. Fresh principal admission still rejects
  direct table/sequence/DDL, foreign functions, broad inheritance and grant options.
- Focused HTTP regression passed80 tests. Eight-file typing passed after including
  the actual integration-test dependency in the invocation; the initial narrower
  invocation lacked that module locator and failed. Seven implementation/test and
  six native-helper files passed lint/format after exact corrections; initial
  lint/format failures and their finite fixes are retained, not waived.
- PostgreSQL18.6 task72582a0f-e308-4da5-9d4a-d8f14f008949 passed the existing manual
  boundary/settlement checks plus real session/CSRF HTTP, client cancellation,
  exact replay, ordinary/other-actor refusal and unchanged unknown fees/sessions.
  Dedicated-principal checks rejected23 malformed principals, eight non-web SQL
  operations and eight other-principal families; grant rollback passed.
  Independent result SHA256:
  d447467aeec6e0725c16858af673e5ce73a860b67c3d6d1d5fef5d7dabe441df.
  Its labelled container is stopped and retained. The HTTP helper made one
  synthetic lookup; live provider calls and production SQL were zero.
- The first HTTP native task8149d1e8-3ef5-4f54-ae18-ac03407c60e0 failed23505 while
  its second fixture attempted to insert the existing accounting singleton.
  It is stopped and retained. Explicit fixture reuse now verifies the existing
  cost/risk controls and exact canonical report before skipping their duplicate
  inserts; each new operation is still separately inserted and constrained.
  No runtime constraint or assertion was weakened. The changed fixture helpers
  passed lint/format before the corrected native run.
- This HTTP evidence is component acceptance. The SC26 catalog result follows;
  application pool, UI, production adoption and complete Git/CI remain pending.

## October11 SC26 migration and complete catalog

- Added r6am0057 / gml-security-v26-administration as an atomic SC25 successor.
  A separately provisioned restricted administration capability must exist first;
  the migration creates no login or administrator binding. It installs the
  reviewed components and exact web grants, leaves manual checks disabled and
  public parameters unactivated, and preserves all prior data.
- The full frozen projection includes91 tables,714 columns,1365 constraints,
  189 indexes,227 policies,163 functions and20 non-internal trigger definitions.
  Bounded queries include overflow sentinels. Schema ACL and unexpected types /
  relations are covered. Unlike inherited partial projections, added permissions
  and triggers cannot fall beyond their old limits. The expected fingerprint is
  2b923030d5614a1af19e02ac0ede98cda940da57dabb18ed3a609b62598114ea.
  Four existing password-policy helper bodies advance only their marker guards;
  their permissions and policy/session data remain unchanged.
- PostgreSQL18.6 taska672b8ab-bbb1-4216-844f-4940709f8333 independently matched that
  fingerprint and passed missing-role, open/active-work refusal, complete rollback,
  predecessor-data preservation, disabled-policy/empty-grant checks and metadata
  readback through seven existing principal families. Fourteen deliberately
  changed RLS/columns/constraints/indexes/policies/triggers/privileges/functions /
  types/relations/schema permissions were rejected and rolled back.
  Independent result SHA256:
  c6d0b470af57d0ca06dbedbae1646e55732740f7cd79ce7b9559e9683faceea5.
  Its labelled container is stopped and retained. Production SQL/provider calls0.
- Original taskb6ca864d-12fd-4eb6-97c2-5f26d3a00720 completed migration/readback but
  stopped in fault injection: the synthetic index named nonexistent updated_at
  on administration_grants, producing42703. The fixture now indexes its existing
  user_id column. No runtime code, fingerprint or refusal assertion was relaxed.
  The original container is stopped and retained; its overall gate remains failed.
- Three-file production typing and five-file lint/format passed. Initial catalog
  formatting and native-helper long-line/format failures were corrected literally.
  This establishes migration/catalog semantics only. Application integration
  is recorded below; UI/browser, Git/CI and adoption remain pending.

## October11 final SC26 application and product integration

- Exact frozen SC26 metadata now admits the existing application, password,
  operator, cost, product and saved-image consumers. SC25 remains supported.
  The management engine is separately acquired, admitted and owned; aliasing an
  existing pool, broad authority or enabling management before migration fails
  closed. Ordinary SC26 accounts receive only their own allowance notifications.
  Manual-response clients are created lazily after an explicit authorized check.
- Focused startup/catalog/configuration regression passed128 tests; typing of17
  affected implementation modules and their lint/format checks passed. Initial
  long-line/format findings were corrected with exact edits.
- Native task2adc9a84-e546-4b1a-8b32-85147c97a42e passed SC25 startup, rollback,
  final SC26 research graph and management-disabled/enabled startup. Duplicate
  pools, broad principals and a late resource failure were refused; every acquired
  pool closed exactly once in reverse order. Passive provider clients0. Result
  SHA256:6aa0a4819add74cc1dc47857e46e67766059cf51b18161f43dba8c33eb9d8408.
- Original compatibility taskdbbb2e83-c558-4feb-9dd2-c23b0cd4350a failed because
  its test expected the outer protected-app wrapper from a directly invoked
  history resource owner. The actual early-migration refusal was correct. The
  test now checks each exact exception type/message at that boundary. The
  original failure remains retained, not passed.
- Native task9fce47d8-0baf-4624-b52e-abc0b857e193 passed final SC26 owner product
  transactions without the historical component catalog substitution. It covered
  allowance reservation, replay, UTC-day/policy expiry,11 permission refusals,
  notification paging/read/acknowledgement with18 permission refusals, concurrent
  owner locking, unchanged consumption/reservations, and atomic notice failure.
  Actual session/CSRF HTTP used the separately admitted restricted web login;
  changed metadata was independently read back after the run. HTTP duplicate /
  other-actor changes, stale preview and foreign/missing notices were refused.
  Result SHA256:20235a03f815cbd084b4b35bf4119281d29609b7d5207a313acc378acab46436.
- Both successful task containers and the failed compatibility container are
  stopped and retained. Public policy activation was synthetic and confined to
  the product task database. Production SQL, live provider and model calls0.
  Four native helper files passed lint/format; original import-order/line-length
  findings were corrected. These results do not replace UI, material CI, Git
  delivery, production principal/binding adoption or public-parameter approval.

## October11 account selector and final browser integration

- Account allowances now start with an explicit email/reference search and a
  paginated active-account list, independent of incident details. The directory
  shows only the verified email, internal reference and long-term exemption.
  Queries are bounded, literal and keyset-paged at20 rows. Unverified addresses
  are neither shown nor searched. The actor must have adjustment capability;
  reads remain passive, and preview/commit retain fresh sign-in, current binding,
  usage floors, atomic audit/notice and exact request replay.
- Selecting a row automatically reads that account's allowance. Switching clears
  its editor and returns focus to search. Unknown write responses retain the same
  request and prevent switching until resolved. Preview focuses its heading;
  returning to edit focuses the preserved report total. The isolated browser
  fixture now owns separate allowance and receipt maps per account/request.
- The directory adds one function to the still-unshipped SC26 candidate:
  91 tables,714 columns,1365 constraints,189 indexes,227 policies,164 functions
  and20 triggers. The frozen fingerprint is now
  f9d14f3e5b33007b99da8dd16f3d627f1060fed57d73388b21db6f2f9447c3b1.
  This supersedes only the earlier candidate163-function fingerprint above.
  Production remains SC25; the earlier component receipts remain historical.
  Capture task642cc66a-ef3d-49f9-aee0-1141d6b0290d prepared the fingerprint
  through the actual installer and was explicitly not acceptance.
- Final native product taskb77d81fb-4757-4ea1-ad7b-504a8f6464c3 passed
  20+3 account pagination, cursor/no-overlap, literal case-insensitive search,
  exact reference, unverified/disabled/deleted exclusion, seven refusals and
  passive stale-assurance reads without data changes. Existing owner locking,
  usage/fee preservation, replay, atomic notification and restricted-principal
  HTTP checks also passed. Result SHA256:
  9a6af2ab29e8c15bef64575698907e4d4152517489c4f41085a65a690a476351.
- Final catalog taskfa669579-0371-4090-a410-6b0f31d9ca1b passed exact rollback,
  predecessor-data preservation, migration refusal boundaries, seven-principal
  metadata readback and14 drift refusals against the new frozen fingerprint.
  Result SHA256:
  0d2d48fd165152dcf442e759b23d509a8a737b2aaee8f2b3c397553bd9cc2fb5.
  Compatibility taskb8e2e785-d432-4247-9400-b9556cdc3425 passed SC25/SC26
  startup, rollback, management disabled/enabled, ordinary notifications,
  duplicate/broad-pool refusal and exactly-once reverse resource disposal.
  Result SHA256:
  6aa0a4819add74cc1dc47857e46e67766059cf51b18161f43dba8c33eb9d8408.
  All four task containers are stopped and retained; PostgreSQL18.6,
  production operations and live source/model/provider calls0.
- Selector/domain HTTP regression passed64 tests. Frontend final account and
  allowance tests passed17 (08:23 UTC); typecheck passed. Earlier7 selector
  tests and16 selector/allowance tests passed before pagination/focus additions.
  Fourteen-file affected backend typing passed after including the actual
  integration authentication fixture; the first invocation omitted its module
  locator (three diagnostics), and the second named a nonexistent unit path.
  Both preparation failures remain failures, not a waived typing gate.
- Retained frontend failures were bounded fixture issues: the initial19-case
  run had three App route failures when new optional access reads consumed the
  sequenced fake responses. Explicit optional-extension transport corrected
  those routes and later account boundary/UX failures. Reauthentication tests
  first lacked HTMLElement, then location.protocol in a synthetic window;
  the corrected proxy retained real browser constructors and location.
  No production security assertion, worker, timeout or retry was relaxed.
  The initial22-case selector run had21 passes and one assertion incorrectly
  counting the independent incident summary as a detail read; its corrected
  matcher still forbids incident read/state/admission/timeline work on selection.
- Other focused frontend results retained:48 allowance/page/access/snapshot
  tests;6 manual-recovery tests;18 account boundary/UX;9 reauthentication;
  33 language/preferences/reauthentication;15 incident acknowledgement/menu.
  Affected protected-web/brand integration passed57. Initial import-order,
  line-length, wrong UUID import and format findings were corrected literally.
  Vite's first fixture launch traversed unrelated retired imports; its exact
  owned process was stopped, then a dedicated no-env/config fixture server ran.
- User separately confirmed the same management tab at100% and200%. English,
  simplified and traditional Chinese search/selection passed, with selected
  identity, quota preview, usage/reservations and explicit confirmation visible.
  200% keyboard inspection found lost preview focus; the corrected final bytes
  passed preview/edit focus and preserved draft checks plus the added regression.
  Real zoom was not inferred from page dimensions.
- Additional measured320/390/640 CSS-pixel reflow showed no horizontal document
  overflow or clipped management inputs/buttons/references. The first viewport
  override combined with200% to produce160 CSS pixels; it is preparation only,
  not the320 result. Actual innerWidth was checked after correction. Temporary
  viewport and reduced-motion overrides were reset; reduced-motion button
  transitions measured0.00001s. Light/dark and visible keyboard focus checked.
- Browser synthetic write-response loss kept the selected account locked;
  exact replay returned the saved receipt and unchanged six-report allowance,
  while the other account retained five. Local directory503 showed a local
  read-only retry; restoring the fixture removed the failure. Expired freshness
  left reads available but withheld adjustment. Authority refusal cleared all
  directory/incident details while retaining normal login, and account
  invalidation cleared private management content. Mark-read changed neither
  fees nor admission; disabled manual verification remained non-executable.
  An early read-failure toggle covered only admission/notices; directory failure
  was added explicitly before that acceptance. Two browser locator timeouts
  were resolved from fresh visible state, not classified as product failures.

- Supplemental synthetic browser checks confirmed manual verification preserves
  a transport-unavailable result and its full USD0.287076 reservation. Account
  allowance notices marked read without changing the recorded before/after
  values. Neither action dispatched research or a provider request.
- Material b6a1fe62 was fast-forward pushed. Actual push CI38125334202 failed
  complete Linux mypy with five diagnostics in test_bff_administration_identity:
  an append expression used as a value and four unchecked optional projections.
  Explicit non-null assertions and a typed capture callback correct the tests
  without relaxing security assertions or changing runtime behavior. The focused
  11 tests, lint/format and six-file typing then passed. The first focused typing
  invocation omitted a source-root input (30 import/untyped diagnostics); adding
  the actual identity implementation resolved that invocation boundary.
  Original CI backend/frontend/extension/build gates were skipped, not passed.
- Corrected material393022fd passed complete typing, but push CI38125737042
  reported19 failed,12,974 passed and two skipped backend tests. Seven failures
  expected the old six-field OIDC projection; ten pinned the predecessor graph
  head; one misclassified SC26 as an allowance-free predecessor; one retained
  the old password-candidate route inventory. Runtime guards were unchanged.
  Correction preserves exact field/route/linear-graph and predecessor hashes,
  asserts absent/present authentication methods against each synthetic token,
  and retains strict SC26 allowance-read refusal. The queued full dispatch
  CI38125832135 was cancelled after this failure, not reported as acceptance.
  Initial focused feedback passed218/220; two newly added expectations wrongly
  assumed both token fixtures omit authentication methods and both router modes
  include owner notices. Source inspection corrected those two expectations;
  the affected63 tests then passed. Fourteen changed test files passed Ruff
  check/format. Unchanged successful focused files were not rerun. Complete
  corrected material CI remains the final regression gate.
- Backend-only correction8e082711 passed push CI38126593887:12,992 backend
  tests/two retained skips,1081-file Linux/win32 typing,1441-file static checks
  and guarded offline CLI. Frontend/extension were skipped by scope, not passed.
  Exact-version full dispatch38126803009 passed those backend gates and frontend
  typing, then failed14 of1523 frontend tests (1509 passed). Ten foreground
  continuity cases consumed a game-search response with the new optional
  administration read; three login-language and one absent-history case retained
  pre-extension request inventories. Three affected legacy fixtures now explicitly
  use the existing disabled-extension transport. Their original session, privacy,
  no-replay and business-call assertions remain; dedicated access/notice tests
  still exercise those reads. Five focused files passed59 tests. Initial typing
  rejected an unbounded mock parameter; its explicit fetch signature and URL
  normalization passed typing and the affected two cases. Runtime, layout,
  timeouts, assertions, workers and retries were unchanged. The failed full CI
  skipped build/extension gates and remains failed; corrected material CI is due.

These are offline and isolated-database results, not Auth0/production activation
or Render performance evidence. Complete material CI, native Git delivery,
production principal/binding/configuration adoption and online readback remain
open. Full local suites were NOT RERUN - CI-owned. The later signed-out login-card
visual change remains outside this management implementation.

## Finite management build inventory

October11 implementation amendment: the separately lazy administration page
adds one public JS file to the prior64-file presentation graph. Exact594d CI
38128270291 passed12,992 backend tests/two existing skips,1,523 frontend tests
and static/typing/offline-CLI gates, then failed the build descriptor's file
count check. The local protected build reproduced that same failure with
55 hashed assets, index.html and nine exact stable files:65 in total. Extension
and production-loader CI steps were skipped, not passed.

Only G18H's file-count bound advances from64 to65 in both the build descriptor
and production loader. This is the minimum inventory for the added lazy page,
not a bypass of admission or a general size-budget increase. All existing
per-file, total, ordinary/font, descriptor-size, profile, path, hash, dependency
closure and CSP checks remain. Frontend/backend boundary fixtures admit64/65
reachable members and reject66; pre-existing hostile cases remain unchanged.
No component loading, UI layout, workflow, assertion, worker or retry changes.

Focused backend bundle/HTTP suites passed117 tests and static checks; frontend
bundle/font owners passed38. Typecheck/protected build and the actual Windows
production loader passed:65 files,19,721,177 total bytes, largest1,149,391 bytes,
with a distinct lazy administration JS member. The existing500kB warning is
retained. Corrected material CI remains required; this is not deployment proof.
Unchanged native database and actual browser evidence above are retained.

## SC26 management production adoption checklist

Role: proposed execution checklist, not an adoption receipt. Resolve and pin the
corrected material successor of594d3861 from the current handoff and its complete
successful CI before execution; prior failed CIs remain recorded above. The
existing service must first be observed healthy on SC25 with administration disabled. Migration
and credential reuse retain standing authority; new database permissions,
administrator grants and Render settings require the specific approval below.

1. Confirm the existing Neon project/database, applicable PITR window and Render
   service srv-daj0dkm7bikc73aac6g0. Read SC25/r5si0056, V3 issuance, current
   admission, two-slot/risk/fee settings and queue/source/recovery occupation.
   Resolve only the designated main account through its active internal user
   and exact external identity; compare issuer/subject hashes with its verified
   login binding. Email is a lookup hint, never the grant criterion. Retain
   minimal identity references and digests, not credentials or report contents.
2. Separately approve provision of NOLOGIN gmi_administration_runtime and one
   dedicated LOGIN gmi_portfolio_administration in the same existing database.
   Both have no superuser, role/database creation, replication or RLS bypass.
   The login inherits only that runtime role with SET FALSE / ADMIN FALSE.
   It owns no objects and receives no table/column/sequence access, schema or
   database CREATE, onward grants, or broad operator membership. If either name
   already exists, stop for exact comparison rather than alter unrelated access.
   Secret handling stays in the authorized memory/hidden-input channel.
3. Close research admission through the existing operator interface, drain and
   suspend the service. Active execution, queue/source work or a recovery lease
   blocks migration. Preserve all fee holds and data. In one migration-role
   transaction run only r5si0056 to r6am0057 through the verified Alembic entry,
   with the installer's 3s lock and 10s statement bounds. Verify the final
   3a78a19fc3e49c9a9d1d987c2f430710aa3f0eaf4c305585f9282d68440d6537
   fingerprint before commit and independently read it back afterward. This
   corrected fingerprint includes the already adopted read_saved_report_image
   function; an existing definition must match its separate frozen catalog.
   Deploy the corrected SC25-compatible code before this corrected SC26 adoption.
   Previously created inert roles may be reused only after exact attribute and
   membership comparison; do not recreate or broaden them.
4. Independently admit the new login against the complete SC26 catalog and exact
   19-function interface. Under separate authority, call only
   configure_administration_grant(uuid,uuid,uuid,text,text,integer,text[],text)
   for the designated stable main-account binding, expected revision0, reason
   initial and capabilities adjust_allowance/manual_recovery/observe. Use one
   recorded request UUID and read back its audit/receipt and revision. No other
   account receives a grant and long-term membership is unchanged.
5. Publish only GMI_BFF_ADMINISTRATION_MODE=candidate and the dedicated
   GMI_BFF_ADMINISTRATION_DATABASE_URL in the existing Render service. The URL
   uses the same host/database as ordinary application pools, a different login,
   TLS and connect_timeout=5. Do not enable this configuration before SC26 and
   principal admission. Preserve V3, existing password/session settings, the
   USD7 plan, two slots and all shared source/cost settings.
6. Keep daily public policy inactive and public registration closed. The manual
   response-review control also stays disabled; a capability grant alone does
   not enable provider GETs. No production allowance adjustment, model request,
   manual fee settlement or synthetic user is part of this adoption. Enabling
   public limits or manual response checks is a separate bounded decision.
7. After healthy restart, restore exactly the original admission. Check the
   designated account's menu placement, protected management reads, bounded
   account search/selection, preserved fees/slots and accurate disabled-policy/
   exempt-account messages. Existing ordinary-account direct access must refuse
   and existing reports must reopen through read-only paths. A real allowance
   mutation is not needed to re-prove the isolated atomic/replay acceptance.
8. Before SQL commit, rollback on any failure and independently confirm SC25
   before restoring compatible service/settings/admission. After SC26 commit,
   retain compatible code and schema; disable management/remove its two settings
   to restore ordinary service if necessary. Do not run a schema downgrade.
   A committed grant is revoked only through the audited configure interface,
   with its current revision and a new recorded request UUID; never erase audit
   history. Preserve new roles inert if cleanup would require unapproved changes.
   Stop on mismatch or failure, record the completed boundary and safe service
   state; never silently repeat a failed production attempt.

## October11 failed production adoption and saved-image catalog correction

Implementation evidence; supersedes only the earlier SC26 fingerprint and
incomplete predecessor fixture. The failed attempt and its original diagnostics
remain failures, not successful migration evidence.

- The authorized10:10:25-10:40:25UTC attempt created the two restricted roles,
  closed admission and suspended the service. The migration raised the bounded
  FoundationVerificationError wrapper and rolled back. No grant or Render
  administration setting was applied. Independent10:38:15 readback confirmed
  SC25/V3, original admission, two slots and unchanged333353720 spent /
  531144000 held usd_nano. The new roles have no gmi function capability and
  remain inert. Resume deploy dep-db5mcdnlk1mc73agkf80 became Live; readiness204.
- The first role-boundary hypothesis was not supported: the isolated old sequence
  succeeded, failing that diagnostic's expectation. Both databases have a
  SELECT(version_num) column grant despite lacking whole-table SELECT. This
  failed diagnostic and container716a43921a03 are retained.
- Read-only production metadata comparison found exactly one extra function
  relative to the synthetic SC25 predecessor: the previously approved
  read_saved_report_image(uuid,text,text,integer,text,boolean). All shared
  function and other catalog-row digests matched. No report body was read.
  Adding this exact function to isolated SC26 reproduces rejection by the old
  full-catalog fingerprint. The original production wrapper did not retain its
  inner error, so additional original causes cannot be retrospectively excluded.
- SC26 now verifies the existing image capability or installs it atomically when
  absent, then covers165 functions in its complete frozen projection. It never
  removes or rewrites an existing image function to satisfy admission. Its new
  hash is3a78a19fc3e49c9a9d1d987c2f430710aa3f0eaf4c305585f9282d68440d6537.
  Statement10s / lock3s bounds, permissions, fees and public-off controls remain.
- Focused66 unit cases, two-file typing and four-file lint/format passed. The new
  native check initially failed42501 at its own to_regprocedure assertion after
  the successful absent-image rollback. The assertion now explicitly assumes
  the schema-owner role; containerb2556d25a95a and the failure are retained.
  Native catalog task0736f715db3a passed both absent/adopted image migration
  paths, rollback/data preservation, seven-principal readback,16 SC26 mutations
  and two pre-existing image mutations. Its final hash matches the corrected
  fingerprint. Fresh compatibility task50426bab09e3 passed SC25 startup and
  rollback, SC26 ordinary/management startup, early enablement and broad/duplicate
  pool refusal, all affected consumers, exact disposal and zero provider calls.
  Self-review confirmed the image definition/ACL stays separately frozen and
  the full catalog still rejects drift. Unchanged UI/100%/200% proof is retained;
  no visual or user-flow change occurred. Complete local suites are NOT RERUN -
  CI-owned. Public architecture/workflow/sample documents have no new behavior
  to amend; the legacy sample remains under docs/guides/legacy/sample_report.md.
  Actual CI and corrected production adoption are still pending.
- The user authorized migration after the fix. A fresh bounded window starts
  only after native rehearsal, Git/actual CI and compatible Render deployment;
  do not revive the ended window. Reuse approved memory credentials and exactly
  matching inert roles. Preserve safe inner exception types/SQLSTATE/locations
  in the helper, excluding arguments, raw SQL, credentials and report content.

## October11 bounded SC26 adoption and confirmation-order correction

Dated implementation evidence. This supersedes only the earlier pending
corrected adoption, not the failed first window or unfinished hosted acceptance.

- Corrected material8cddcc72 is FF-pushed. Actual CI38134230798/job114454696042
  passed12,995 backend cases/two pre-existing skips, dual1081-file typing,
  1442-file static gates and guarded offline CLI. Frontend/extension/build gates
  were skipped by backend-only classification; unchanged prior full CI and
  browser evidence keep their scope. Compatible auto-deploy
  dep-db5mv2ek1f9s73eh88lg was Live/readiness204 before SQL adoption.
- The renewed11:18:02-11:48:02UTC window verified Neon PITR7days, an idle SC25,
  stable designated identity and the exact existing restricted roles. The
  freshly rehearsed helper rejected unopened windows and retained bounded
  exception types/SQLSTATE without private arguments.
- Admission closed11:20:51Z and service suspension was observed. Atomic
  r6am0057/SC26 committed11:25:22.317855Z. Independent11:26:52.323224Z catalog,
  ACL, prior-data hashes and dedicated-login19-function readback passed. The
  complete fingerprint is
  3a78a19fc3e49c9a9d1d987c2f430710aa3f0eaf4c305585f9282d68440d6537.
- The designated main-account grant alone advanced revision0 to1 with observe,
  adjust_allowance and manual_recovery. Helper grant/readback completed
  11:28:30.234091Z; the database receipt timestamp is11:28:43.539724Z. Preserve
  that clock difference rather than altering either timestamp. Only the two
  approved Render management keys were saved and independently reloaded. The
  dedicated URL uses postgresql+psycopg, verify-full and connect_timeout5; five
  ordinary pool destinations matched, with a distinct management principal.
- Resume dep-db5n7f2jnfac73b2n0qg became Live on8cddcc72; readiness returned204.
  Original admission was restored and independently read11:37:01.267619Z:
  two slots, spent333353720/held531144000 usd_nano unchanged. Public daily policy,
  registration and manual provider checks remain off. No model generation,
  allowance mutation, fee settlement, plan change or schema downgrade ran.
- Hosted acceptance FAILED: an old pre-suspension login transaction failed its
  callback; a fresh normal login using Chrome saved credentials succeeded.
  Session and optional confirmation reads returned200. Management access
  returned200 but its following summary returned403 and removed the menu entry.
  The response-body diagnostic was unavailable and is not claimed as evidence.
  SQL mutations stopped; the window closed11:41:03Z with ordinary service and
  original admission restored. No blind repeat or false acceptance was recorded.
- Source tracing found that summary/account/incident SQL requires purpose-bound
  management assurance, while the frontend requested it immediately after an
  access projection with reauthenticated=false. Existing frontend fixtures
  incorrectly served protected data in that state. The correction defers
  protected reads, keeps the confirmed menu entry and displays explicit sign-in
  confirmation for both observe-only and broader administrators. After assurance,
  normal reads resume. Actual403 still clears management data, and401 retains
  session invalidation. No server/SQL privilege or reauthentication guard changed.
- Local43 focused frontend tests and TypeScript passed. New cases cover ordinary
  login without protected reads, observe-only confirmation, post-confirmation
  summary loading and discarding a late prior summary. The browser fixture now
  refuses unconfirmed protected reads. Complete local suites are NOT RERUN -
  actual material CI-owned. English/Simplified/Traditional confirmation at the
  same user-confirmed200% and320/390/640 CSS-pixel reflow passed, including focus,
  no horizontal overflow and no protected reads before confirmation. Temporary
  viewport overrides were cleared. Native200% PNG SHA256 is
  e7ccf7e73be7a43f02644bba9ddc4f3edb154f16fec0bf0c4164359f0dfa2e83.
  The user is operating remotely and explicitly allowed this fix to reuse the
  prior management100% layout evidence without changing CSS. Final new-copy
  actual100% verification is DEFERRED - NOT PASSED; this one-slice exception does
  not waive security, other browser gates or future actual-zoom requirements.
  Corrected material CI/deployment/hosted readback remain pending.
- During Render inspection, an existing connection value was inadvertently
  emitted in tool output. It was immediately hidden; no value was copied into
  repository documents or retained evidence files. This is an actual disclosure
  in the task transcript; no credential rotation is claimed.

## October11 UTC actual100% confirmation supplement

At13:37-13:46UTC the user returned and explicitly confirmed100% on the same
loopback acceptance tab. English/Simplified/Traditional final confirmation
copy passed at1536 CSS px desktop width: no horizontal overflow, clipping,
overlap or lost keyboard focus. No zoom or viewport emulation was applied.
The offline fixture's assurance change made only session/access reads, with
no further summary/account/incident read before confirmation; no production
mutation or real login was requested. Console warning/error list was empty.
Original JPEG supplement SHA256:
77959638b85a6d4e93506cce33d7dd1558c06ea85f2552f0d10c65bcf8a53537.
This closes only the final new-copy100% deferral above. Existing200%/reflow,
material CI and hosted evidence retain their dates and scopes; earlier failures
and the credential incident remain. The signed-out card has its separate
[implementation and acceptance record](gamemarketlens-interface-preferences.md#october11-signed-out-account-card).
