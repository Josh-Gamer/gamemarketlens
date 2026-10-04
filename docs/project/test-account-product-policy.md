# Eight designated test accounts and public-product policy

Status: implementation/evidence record; policy code, schema and all eight exact
account enrollments are adopted. Independent eligibility/accounting readback and
bounded hosted login/capacity acceptance passed October4. The later ten-game batch
and unrelated account/PDF refinements remain separate.
Starting pushed main: cb595bb2d7179c3cddb495b3f552c8d893e37c93.
This is the primary record for backlog item28. The user's current active Goal
supersedes only the earlier item28 wording that could be read as a capacity-only
exception. It does not replace identity, source, cost, custody or security rules.

## Approved behavior

Exactly eight user-designated, user-controlled identities receive indefinite test
qualification and exemption from every present and future public-product limit.
This includes saved-report capacity, generation counts, product usage allowances,
qualification deadlines, and feature/subscription tiers. A future product rule
must go through the same policy decision and default to exempt these accounts.
An exemption is not inferred from email domain, admin status, existing private
research membership, a browser flag, or an identity-provider metadata claim.

Three existing account bindings must be independently verified; five additional
accounts must be normally created, verified and bound. Real emails, issuer/subject
pairs and internal owner IDs remain outside public Git. The eight-place register
contains durable owner bindings and has no qualification expiry. Installing code
or a migration grants nobody access. A ninth identity must be rejected, including
after disabling one of the original eight; replacing an identity is separate scope.

Authentication, account state, session validation, CSRF, owner isolation, real
cost/usage accounting, source permissions, and supplier/service hard limits stay
mandatory. Public registration stays closed. Operational source permissions and
provider budgets do not become public-product entitlements merely because they
are represented as limits. Original reports, failure/unknown receipts and separate
raw/image custody are preserved. Legacy filesystem history remains independent.

## Implementation boundaries

A single typed public-product policy owns the exception, with strict validation
and ordinary-account behavior preserved. Runtime eligibility comes from the
authenticated owner's database register, never a client-provided flag. Operator
enrollment records exact verified identity binding; runtime roles cannot grant,
move, delete or extend membership. All eight slots are unique and permanent.

Current five-report publication/list guards must be integrated with the policy.
Unlimited saved capacity requires bounded, stable pagination rather than an
unbounded read of all artifact bytes. Preserve owner locking and final capacity
recheck, exact replay/conflict detection, immutable artifacts, noncascading
deletion, reconciliation and fail-closed unknown outcomes. Current access policy
is separate from historical report-retention metadata; no historical bytes or
hashes are rewritten. A later operator revocation restores ordinary creation
limits but preserves access to reports legitimately saved above five. The durable
register distinguishes that history from an ordinary account's anomalous overfull
state. Pagination does not authorize another owner's report.

Research qualification, product quotas and feature gates use the same policy.
Source safety, service concurrency, actual metering and provider hard bounds
remain independently enforced. Do not route security/operational checks through
an exemptible product rule.

## Required acceptance and status

Policy implementation, complete material CI and deployment are confirmed below.
The user supplied five designated addresses, created their identities through the
normal provider UI and completed email verification. All five VERIFIED states
were independently read back on October4 UTC. All five completed normal first
application bindings; exact-eight atomic enrollment and independent per-slot
eligibility readback passed05:59:22Z. Hosted ordinary login, unlimited capacity and
Research entry passed for the last new account after restoration. The earlier
empty-schema adoption remains below as a dated checkpoint.

Required proof includes all eight exact slots and ninth-owner rejection; grant
privileges; missing/disabled/mismatched identity denial; no expiry; several product
rule categories and a simulated future public rule; ordinary-account enforcement;
more than five saved reports, bounded pagination, last-slot/publication races,
owner isolation, original-report compatibility and unchanged accounting.
Use synthetic identities first, then the explicitly approved real accounts.
Record real bindings and per-account evidence privately. No live membership or
source permission is claimed from a synthetic test or documentation update.

## Execution record

- October3: item27 delivery and functional acceptance completed before this slice.
  Native pushed main and GitHub main reconciled at the starting SHA above; the
  assigned worktree was clean. Created codex/test-account-product-policy.
- Read-only analysis confirmed that the five-report guard also bounds repository
  list reads and their joined artifact bytes. The approved implementation therefore
  covers list/API/frontend changes as well as a central qualification policy.
- October3 local work: additive r11tp0040 and its finite catalog preserve SC10,
  all predecessor rows/functions and empty initial membership. Restricted-role
  migration and rollback passed. Reviewed catalog digest:
  `68afa0d657935b18ecfda37bae6c60b2126c3a05f6b616780782363c9f06d956`.
  Eight exact synthetic enrollments, ninth/rebinding rejection, role isolation,
  unchanged grant replay, append-only revocation, disabled/unverified/mismatched
  identity denial, real authenticated reads, no qualification expiry and
  expired/forged/cross-owner-session denial passed.
- PostgreSQL18.6 task `gmi-r6-c821d89f5b21`: saved twelve synthetic reports,
  read ordered5/5/2 pages and exact replay; deleting the cursor record preserved
  continuation. Revocation retained overfull history/read/delete/replay while
  refusing new reports. Ordinary five-limit and cross-owner rejection passed.
  Existing original artifact rows/bytes/hashes and metering rows were unchanged.
  No production SQL, real provider or model calls occurred. The register remains
  unadopted in production.
- Focused local feedback:183 policy/history/capacity cases,200 existing BFF and
  paid-capacity cases, then40 paging/projection cases passed (separate selections,
  not a complete suite). Full backend/dual-platform typing/CLI/frontend acceptance
  remains CI-owned and not yet run for this slice. Frontend integration, races
  and custody review were subsequently checked below; live acceptance stays open.
- Retained test failures: an expired-proof fixture initially left its idle
  deadline after its absolute deadline; corrected both before the passing session
  run. The first report scenario assumed4/0 starting reports, whereas predecessor
  fixtures actually contain5/1; independent SQL confirmed those counts. That run
  failed before any new publication; corrected fixture additions preserve the
  required12-report and ordinary-five acceptance. An initial focused pytest path
  used the integration directory for a unit module; no tests ran in that attempt.
  Initial formatting findings were corrected. Focused typing found one test
  transport imported through a module that did not re-export it; import ownership
  has been corrected; the focused eight-file typing check passed.
- Frontend integration now uses authoritative count metadata and five-item pages,
  with explicit continuation, partial-filter wording, older-report URLs and
  preserved overfull history after revocation. Focused typechecking passed.
  Initial route/library tests exceeded the unchanged five-second budget; scoped
  queries and reused controls removed avoidable DOM work. Intermediate locator
  and new transport-envelope fixture mistakes were corrected, and the affected
  twenty-test selection passed. A broader selection then passed129/132: one
  stale sample count and two account-UX failures remained. Investigation found
  component cancellation restarting the shared list request; owner-scoped
  coalescing now survives remounts while hard account changes still abort it.
  The corrected five-file selection passed91/91, including pagination,
  capacity, account boundaries and ITAD lifecycle; typechecking passed again.
  Full frontend CI remained NOT RUN at that checkpoint. The final browser work
  and conditional real-zoom classification are recorded below.

## Final local acceptance — October3 local / October4 UTC continuation

The operator-only enrollment helper requires exactly eight unique reviewed owner,
identity and issuer/subject bindings, a quiesced service, and one transaction.
A savepoint rolls back the whole batch even if a caller catches the failure and
commits. Each binding receives the existing indefinite private-research grant
and the separately catalogued product exception. The predecessor grant's receipt
still says five saved slots; current capacity uses the new policy. No old receipt,
report artifact, usage amount, outstanding hold or source allowance is reset.

The existing private-research implementation already removes the product-level
trial deadline, cumulative monetary cap and generation allowance. Enrollment
uses that existing path, while the common product-policy decision covers all six
named public rule categories and a newly introduced arbitrary product rule.
Feature/subscription gates are simulated acceptance categories, not claims that
new subscription products exist. Future public gates must use this same policy;
authentication, service concurrency and provider bounds stay outside it.

- Startup, password-provider, operator and discovery-recovery consumers admit the
  exact additive catalog while preserving the SC10 predecessor fingerprint.
  Three application roles pass startup; tampered RLS, table ACL, function search
  path, incomplete catalog and PUBLIC execution privileges are refused. Task
  `gmi-r6-7899ab5c0fdc` passed those consumer checks. A stale startup-test catalog
  bound initially failed three cases; corrected fixtures then passed67 focused
  startup/enrollment cases. This did not relax production catalog validation.
- `gmi-r6-c88a9029279a` proved actual PostgreSQL lock contention for two ordinary
  publications competing for their last slot and for grant-before-save,
  revoke-before-save and save-before-revoke. The resulting count and eligibility
  follow the committed owner-lock order.
- Final PostgreSQL18.6 task `gmi-r6-df40d596756b` exited0. It includes migration,
  transactional rollback, predecessor preservation, runtime-role grant denial,
  atomic eight-account enrollment, failed-eighth-binding rollback, exact eight
  and ninth rejection, authenticated policy/session isolation, twelve reports in
  pages5/5/2, replay/deletion/revocation and all publication/policy races. Six
  synthetic research operations settle123 units each; all738 units and their
  authenticated password-cost bindings remain recorded. An overlapping operation
  is refused by the unchanged service-concurrency guard. Old operation/binding
  rows and every unrelated table remain identical.
- Two failed task-PG attempts are retained: `gmi-r6-770c187ebf61` omitted the
  expected new password-cost bindings from its snapshot allowlist;
  `gmi-r6-4954f79995f1` expected zero instead of the schema's NULL spent amount
  for an unexecuted synthesis stage. Independent synthetic SQL established both
  causes. Assertions now require the six exact authenticated bindings and NULL
  only for the released unexecuted stage; production behavior was not relaxed.
- Final affected Ruff formatting/lint checks passed. Focused five-file mypy passed
  with a fresh cache under the verified external task root; an earlier pass had
  omitted that external-cache argument and is not the canonical cache evidence.
  Full local suites were NOT RERUN — CI-owned.
- The offline fixture uses real library/capacity components with an in-memory
  transport and twelve synthetic reports. Its initial out-of-order IDs correctly
  failed the strict wire guard; correcting fixture order resolved it. An attempted
  Vite start found5173 occupied and started no replacement server; the existing
  task server served this fixture. The initial wire-guard error and hot-reload
  createRoot warning remain historical evidence. Final fresh navigation had zero
  console warnings/errors and145 observed requests, all to127.0.0.1:5173;
  the complete CDP sample had no truncation. Viewport overrides were reset.
- Browser keyboard acceptance found final-page button removal losing focus.
  The correction focuses the first new matching report, or the filter if none
  match, only when the disappearing button held focus. Eight focused pagination
  tests and frontend typechecking passed. An unsupported Vitest CLI option was
  rejected before collection; the passing run used canonical defaults without
  worker/isolation/retry changes.
- In-app browser320/390/640 CSS-pixel reflow passed with English, Simplified and
  Traditional Chinese and light/dark themes. Checks include partial filtering,
  final-page focus with/without matches, older report detail, injected503 keeping
  old rows and requiring explicit retry, synthetic deletion with Cancel/Escape
  focus return, twelve-to-eleven count refresh, ordinary5/5 and revoked12/5.
  No actual report, user, source or model request was used. No global typography,
  layout scale, breakpoint, sticky navigation or dialog layout changed in item28;
  real Chrome200% is recommended, not mandatory under the conditional rule, and
  is NOT independently verified. Item27's separate zoom pass is not reused.
- External native PNG evidence is retained under task root
  `gml-account28-ui-344790fe-c0db-46d2-a739-3ce4a963a773`. Default viewport capture
  produced stale/clipped frames despite correct DOM bounds; those are excluded
  as final visual proof. Explicit CSS viewport clips produced native PNGs with
  checked signatures/chunks/dimensions and hashes:320 English
  `cf624238a62a46778fa739cdea03d4c5a662422a32ba8347f74b2d2db70ef32f`,390 Simplified
  `f23eee9554999f86b4fce802c5837c437a8b6c4937d8628f4eff02bbea26c27e`,640 Traditional
  `ab80408acca21aad18a53cf07095114f7d704b870b65cf5cb713f07a28bd2506`.
  These are responsive screenshots, not real-zoom or hosted acceptance.

## Material CI correction — October4 UTC

Material9dcaec2623c5c88c88143b4535111c1d429d8fcc was pushed through the approved
feature/fast-forward/main path. CI37166948344/job111331725378 passed lint and
complete typing, then failed ten migration-graph cases: their expected latest
revision/count still named r10jr0039/39. The other10900 backend cases passed;
two existing cases were skipped. CLI, frontend and extension gates did not run.
The correction adds r11tp0040 and its predecessor edge to those exact graph
assertions, advances the count to40 and preserves historical hash assertions.
All63 cases in the ten affected modules and their Ruff checks pass locally.
Corrected material CI must complete before acceptance; a backend-only push's
scope-skipped frontend/extension steps cannot close the earlier unrun gates.

At that pre-delivery checkpoint, private provisioning and all eight live checks
remained outstanding; no production migration, credential collection, account
creation, enrollment or new ten-game run had occurred. The dated continuation
below supersedes only account-creation/verification and delivery status.
Historical custody deadlines are neither deleted nor extended; synthetic test
outputs stay separate from retained real-provider data.

## Controlled activation continuation — October4 UTC

Corrected policy259156117a4d1cbcb682343f65092401211e2ebe passed full
CI37167758949/job111334663807:10910 backend/two existing skips,1051 frontend,
162 extension,761-file dual-platform typing, lint, CLI and all builds. Render
reported dep-db0qr0bm8hqs73dcribg live at01:37:34 UTC. Later status20ffa2b
also deployed; these observations do not constitute r11tp0040 adoption.

The five designated identities were created by the user, who entered and
submitted their passwords. Each received one verification-mail request. The user
completed email verification; each exact provider record now reads VERIFIED.
No verification flag was manually overridden. The private identity receipt stays
in the external task enrollment directory, outside Git. Application first
bindings and the independently reviewed three existing bindings are still needed.

The existing controlled sign_up backend flow lacked an ordinary UI entry while
public signup was disabled. Account help now offers **Activate a prepared
account** only to anonymous users after a strictly disabled public capability
response. Unknown/malformed capability offers neither this button nor a promise
of a button below. The action uses existing explicit same-origin authorization,
busy coalescing and final identity checks. It does not enable provider signup,
change the registration gate, create a research grant or bypass first-binding
rules. A late response cannot navigate after the account view has unmounted or
become status-only. Three-language copy explains subsequent ordinary sign-in.

Focused feedback passed18 signup cases and24 related account/navigation cases;
frontend typechecking passed. The first four-file run passed41/42: a test
incorrectly expected a native closed details descendant to be absent from DOM.
The corrected assertion checks actual invisibility and the closed details state;
all18 owning cases then passed, including after the unknown-capability copy fix.
The earlier root-directory npm probe failed because package.json is in frontend;
a corrected working-directory probe succeeded. No dependency repair occurred.
Complete local suites were NOT RERUN — CI-owned for this correction.

Offline browser acceptance covers English/Simplified/Traditional at320/390/640
CSS pixels, light/dark presentation, keyboard details/button entry and safe
failure focus on account-session-status. The initial fixture URL omitted /dist/
and rendered unavailable startup with no API requests; it was corrected.
A native summary AX role did not match the DOM locator, and the language select
was absent after responsive collapse; observed text and fixture navigation
resolved those checks. No production request was made. The initial long-lived
network sample was truncated; a fresh complete sample contained105 requests,
all to127.0.0.1:5173, with no truncation or console warning/error. Native PNG
captures have checked persisted signatures, IHDR/chunks/dimensions and hashes
in the private task receipt. Temporary viewport overrides are reset afterward.
Real Chrome200% is NOT RUN and not mandatory for this bounded help-button change;
no global type/layout scale, breakpoint, navigation or modal layout changed.

Reviewed AGENTS, handoff, README, architecture and identity/data, positioning,
walkthrough and sample navigation. Only the affected workflow guide changes;
other public scope, architecture and samples remain accurate. At this checkpoint,
production remained r10jr0039/SC10; public signup, report inventory, real usage and
source authority were unchanged. This is item28 work, not a new backlog item.

## October4 production empty-schema adoption

The activation entry's material CI37175162726 passed10910 backend/two existing
skips,1058 frontend,162 extension and complete typing/lint/CLI/build gates.
Materialb44bd35 and statusf0e8960 both deployed; the status CI37175992619 passed.
Fresh native HEAD/main/origin/main/FETCH_HEAD/direct remote and connector main
agreed atf0e8960c958c395b2d9d477fb53bcebbff53c790 before production work.

The user supplied fresh migration-role credentials privately for one30-minute
process. Preflight04:14:01.866309Z observed r10jr0039, three current private members,
registration false/version6 and three bound draft candidates. Those counts were
initially described too broadly as matched identities: subsequent private
comparison found the draft included a historical disabled account instead of
one current member. No account was enrolled. The next enrollment manifest must
use the independently reconciled current three members plus the five verified
new identities; the disabled account must remain excluded and unchanged.

Render confirmed Suspended before the additive migration. Commit returned at
04:16:18.059568Z; a separate connection at04:17:20.489177Z confirmed r11tp0040,
unchanged SC10, exact extension catalog
`68afa0d657935b18ecfda37bae6c60b2126c3a05f6b616780782363c9f06d956`, all predecessor
function digests and the selected account/identity/member/report/control/usage/
translation/recovery table digests. Both new tables were empty. Temporary
SELECT-only inspection policies were rolled back before catalog checks. No
registration toggle, account grant, source/model call or report mutation occurred.
The safe independent-readback receipt has SHA256
`5847e515e6d5077042df7330c84a5c86d0f233870390ced4fb2134cdee7c1c2e`.
The credential process closed at04:17:48.116508Z. Resumed Render deployment
`dep-db0t6r9srm7s7392or4g` used the unchangedf0e8960 source; startup completed
04:19:06 UTC and the platform reported Live04:19:15 UTC. The captured native JPEG
shows that result; it is not a PNG or a new UI/zoom acceptance. Normal first
bindings, exact-eight enrollment and live qualification acceptance were still open
at that migration checkpoint.

## Prepared-binding rehearsal and live handoff — October4 UTC

The corrected private manifest contains the three independently reconciled current
members and the five user-created, provider-verified identities. The historical
disabled identity and unrelated alternate-connection identity are excluded. No
identity list or credentials enter Git.

The external bounded helper uses the existing migration/operator roles, a
30-minute credential process, a single internal first-binding opening with a
ten-minute closure target, compare-and-set closure and independent closed-state
readback. Observed live closure timing is distinguished from that target below.
Provider self-service signup and the public UI signup capability remain disabled.
Enrollment requires all eight normal bindings, a closed gate, quiesced service
and one atomic operator transaction; original reports and actual usage remain.
Its reviewed SHA256 is
`6e21a077c500c4196b9a0e2f6c3996d925f2874e3e4be7b680b0253f46299ebe`.

The final restricted-role PostgreSQL18.6 rehearsal passed injected opening-failure
closure, wrong-version denial, already-closed reconciliation, replay denial,
exact-eight atomic enrollment/readback, unchanged finite catalog and unrelated
rows. It made no live source/model calls. The task container was stopped and
removed; synthetic fixture files and failures remain. Earlier attempts retained
an absent-container failure, an incorrectly expanded predecessor-member fixture,
and an operator version-table permission failure. The final helper leaves version
reads with the migration role and adds no operator privileges.

Fresh live credentials were received privately at04:54:02.583328Z. Preflight at
04:57:50.295506Z confirmed three exact active verified bindings, three existing
members, a closed registration gate and empty test register. The approved internal
first-binding opening returned at04:59:01.247774Z, version7; provider self-service
signup remained disabled. Independent inspection at05:05:21.438643Z still showed
three bindings and zero enrollments. The first new account was handed to the user
at its normal password page; the agent did not read or enter any password.

The first login was not completed within this opening. Automatic closure readback
at05:09:14.316793Z confirmed false/version8; the separately submitted close request
then confirmed already closed. Closure acknowledgement was13.069 seconds later
than ten minutes after opening acknowledgement; the exact SQL mutation timestamps
were not captured, so this is not proof of a strict ten-minute live-open bound.
Final inspection at05:10:43.032285Z confirmed three bindings, zero enrollments,
unchanged selected report/operation/control/translation/recovery digests and the
closed gate. The credential process closed at05:11:03.872230Z and exited.
No test qualification was granted, and the service was not suspended.
The user explicitly requested another attempt after closure. That retry used a
fresh process and a new bounded opening; the incomplete first attempt is retained.

Retry credentials arrived at05:13:11.494928Z; preflight05:14:13.362385Z again
confirmed the closed gate, three original members and empty register. The opening
returned05:15:42.045556Z, version9. The first new identity completed normal password
login; independent inspection05:17:48.917749Z confirmed four exact bindings and
zero enrollments. Its application logout completed. Starting the next activation
returned an unconfirmed-navigation error; a fresh account-page navigation restored
the ordinary password entry. The precise client failure cause remains unresolved.
A Render navigation observation timeout and a closed-details selector failure are
retained; neither was treated as a completed action or fixed by replaying a write.

The user forgot the second identity's password and completed the provider's normal
password reset. The agent observed Password Changed, but no second application
binding. The gate was closed with independent false/version10 readback at
05:24:49.262601Z. Final inspection05:25:48.357150Z confirmed four exact bindings,
zero enrollments and unchanged selected report/operation/control/translation/
recovery digests. Credentials closed05:26:07.713111Z; the process exited. No service
suspension, research grant, new report or model call occurred. The first new binding
was preserved for the next prepared process.

The third credential process was ready05:27:18.346290Z; preflight05:28:29.943812Z
confirmed four bindings, three original members and an empty register. The opening
returned05:30:00.978915Z, version11. The second new identity completed normal
password login, and independent inspection05:35:46.856187Z confirmed five bindings
and zero enrollments. The third identity entered a provider verification page;
it was initially described as extra login verification, but the subsequently
filtered provider events identify password-reset OTP requests instead. Wrong-password
failures occurred05:36:47.686Z and05:37:45.905Z; password change succeeded
05:38:31.615Z, followed by successful provider login05:38:49.273Z and authorization
code exchange05:38:49.672Z. The application callback displayed its generic401
failure page. This overlapped the explicit gate closure; the exact rejection cause
was not independently captured and no third new binding was accepted.

Explicit closure independently returned false/version12 at05:38:59.766462Z.
Inspection05:39:36.311440Z confirmed five exact bindings and zero enrollments;
selected preservation digests remained unchanged. Credentials closed05:40:01.512417Z
and both observed helper processes exited. No service suspension, enrollment,
report generation or model call occurred. The user explicitly requested reopening
and investigation of apparent password mismatches for the remaining new accounts.

Filtered provider events show wrong-password failures and subsequent successful
password-reset/login events for the second and third new identities. At this
checkpoint, the fourth and fifth showed successful signup/email verification only,
with no observed login failure. These records cannot reconstruct the original
password entry or distinguish a mistyped/recalled value from a provider defect.
The application authorization path redirects to the provider and contains no
password-entry or password-storage operation. No password was read, compared,
retained or entered by the agent. At that checkpoint, two new bindings were
preserved and the remaining binding/enrollment work was still open.

## October4 exact-eight enrollment and hosted acceptance

The fourth fresh credential process was ready05:45:21.305913Z; preflight
05:46:24.930322Z verified five existing bindings and an empty register. Provider
self-service signup and the public UI signup capability were independently closed.
The provider connection also had Use my own database disabled. The single internal
opening returned05:47:32.375791Z, version13. The third new account passed using its
newly reset password; inspection05:50:13.906857Z confirmed six exact bindings.
The fourth and fifth each completed one normal password login without a reset;
filtered provider events confirmed successful login/exchange at05:51:35/36Z and
05:54:11/12Z. No common registration password-storage defect was established;
original second/third password mismatch causes remain unknown.

Inspection05:55:07.451363Z confirmed all eight exact active, verified bindings and
zero enrollments. Explicit gate closure independently returned false/version14 at
05:55:51.062026Z. Render confirmed service suspension before the one atomic
operator enrollment, whose commit returned05:57:53.240719Z. Independent verification
05:59:22.562895Z confirmed eight enabled slots, eight private members, eight audit
events, exact binding eligibility, unchanged catalog, unchanged previous usage and
selected report/control/translation/recovery digests. The historical disabled and
unrelated alternate-connection identities remain outside the register. No provider
model/data collection was performed. Credential closure05:59:56.479614Z and helper
process exit were verified; no credential was retained.

Resumed Render deployment dep-db0umnlg1s2s73focjg0 used unchanged9fa6fb0 and reported
Deploy succeeded / Live, with application startup complete. The initial platform
panel lagged behind its live startup message; refresh confirmed the final status.
The browser appeared signed out after restoration; the exact cause was not
established. Fresh ordinary login of the last new account succeeded, and its
Library and Research pages both displayed unlimited saved-report capacity with
zero saved reports. No report was generated/deleted, and no search was submitted.
The twelve-report/page/race and ordinary-account proofs above remain synthetic;
this hosted check does not relabel them as a production over-five-report run.

Browser evidence is retained as native JPEGs outside Git, not claimed as PNG or
new real200% acceptance. A navigation observation timeout, a heading-locator
ambiguity and a collapsed management-navigation selector failure were resolved
by fresh state checks; none replayed a production write. The earlier activation
navigation error and restored-session sign-out remain known observations for the
item27 follow-up. This delivery changes records and current guides only; prior
material CI remains the runtime acceptance evidence, and no runtime suite was
rerun for these Markdown changes.

Current README, documentation index, architecture, positioning and report-workflow
guides now distinguish ordinary five-slot defaults from the exact-eight product
exception. Mandatory review retained AGENTS' explicitly dated earlier adoption,
the architecture/positioning/walkthrough compatibility redirects, and the relocated
legacy sample unchanged; none is new live acceptance. Handoff and ledger receive
only the compact delivery correction. Identity values and private receipts stay
outside Git; no provider boundary or runtime code changes in this record delivery.
