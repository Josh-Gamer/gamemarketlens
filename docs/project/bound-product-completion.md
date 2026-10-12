# Bound product completion after password-check expiry

Role: adopted repair and dated implementation evidence, October 12, 2026.
SC30/r1bc0061 was adopted in the separately approved window recorded below.
This record owns the completion failure; [reader validation](library-reader-language.md)
retains its original failed live request and otherwise completed delivery.
Earlier preparation and pending statements are historical checkpoints; the
October12 adoption receipt supersedes only their Git/CI/deployment/schema status.
Paid end-to-end follow-up remains pending.

## Scope and evidence

Actual pushed baseline fb514c55f33ef99c375d84e6c31ccd7114d5eee8 was verified
with native Git and the GitHub connector. The approved worktree is
dependency-security-repair, branch codex/competition-product-integration.
Unfinished B integration drafts are retained and excluded from this slice.

The CN translation request 9739ffaa-17da-4aea-9be7-31d9c1fffa72 started
08:07:59.168595Z. Its one OpenAI create completed at 08:08:30.290564Z;
recording the completion failed and the application returned 503. Original
SC29 isolated reproduction preserved baseline200/expired-observation503.
This was two synthetic creates, zero live provider calls. The safe SQL
exception was P0002, Password safety verification unavailable.

Read-only production metadata then showed an observed password check valid
until 08:08:25.374830Z. The next check started at 08:08:30.688190Z, after the
failed completion record. The final receipt therefore crossed the ten-minute
cache expiry by about five seconds. This corroborates the reproduced cause;
it is not evidence of an OpenAI generation failure. The model input already
excluded matching-language comments.

Automatic recovery at 08:09:30Z settled USD0.001498425 and released this
request's slot and reserve. The old saved translation remains readable.
Independent historical holds remain; no manual recovery or read acknowledgement
was performed. The original live failure is not rewritten as a successful run.

## Repair boundary

Dispatch and publication still require fresh identity and product authority.
Ordinary lawful completion must not depend on identity-provider availability,
as required by the R5 independent revalidation contract. Refreshing Auth0 before
every settlement would violate that boundary and is not the selected repair.

SC30/r1bc0061 adds one narrowly scoped authenticated-runtime function,
record_bound_daily_product. It uses the original session/digest/policy and
the immutable product, model-operation, request, stage and frozen cost-policy
bindings. It records an already-observed invocation or copies an exact settled
global fee into its daily journal, within the same owning transaction. It grants
no dispatch, report publication, result fabrication, quota change or account
authority. Duplicate receipt and same-amount settlement remain idempotent.
Closed attempts retain late-invocation and recovery fences. The predecessor
SC29 implementation remains available during deployment transition.

Diagnostics expose only finite owned failure labels, never SQL, provider bodies
or credentials. The user also approved the timestamp display work in this same
material submission; its separate verification boundary follows below.

## Verification ownership and bounded plan

Local Windows owns exact interpreter/Setup, affected formatting/lint/type checks,
focused unit regressions, and isolated PostgreSQL18.6 migration, rollback,
privilege and application-path checks. Full backend and both typing targets,
canonical offline CLI and CI-selected gates belong to the actual material CI.
No complete local suite is planned to duplicate CI. This combined frontend/backend
submission requires actual full frontend CI in addition to backend gates.
Timestamp browser/PDF checks cover the changed display projections; unchanged
native download transport is retained at its previously recorded scope.

Focused unit owners: database_failure_diagnostics, translation_diagnostics,
daily_product and application capability/catalog admission. The isolated
translation_completion_pg verifier preserves the SC29 failure and tests SC30
expiry, publication protection, exact bindings, idempotence, atomic rollback
and daily/global accounting. Initial preparation failures are retained below.

Live follow-up, after compatible deployment and separately approved adoption:
at most four product requests in one 30-minute diagnostic window: one CN
retranslation, one Traditional translation, one different game's full English
research, and one targeted retry only if a newly diagnosed/corrected failure
requires it. Before starting, freeze each request's applicable cost bound and
their total. No blind retries, parameter relaxation or unrelated generation.
The user's multiple-call approval applies; production schema/privilege adoption
still follows its separate concrete approval boundary.

## Preparation failures and current disposition

- Initial interpreter distribution-name probe was corrected before execution.
- First isolated setup selected the wrong report family; no product acceptance
  was claimed. Its task container was stopped.
- SC29 reproduction then demonstrated200/503 with the original failure retained.
- Literal edit count mismatch and an orchestration syntax error caused no write;
  subsequent edits used fresh exact context.
- Read-only path/glob preparation misses were corrected; they were not product
  tests and did not establish a runtime failure.
- Initial SC30 migration/rollback/ACL checks passed. Its application baseline
  failed503 because SQL timestamp JSON used +00:00 whereas subsequent Python
  serialization used Z, correctly tripping immutable-evidence protection.
  Corrected new-function serialization preserves the existing trigger; the
  failed run remains retained and its fingerprint is superseded, not adopted.

- Corrected SC30 baseline and expired-observation application cases passed200.
  Identity-outage completion settled both ledgers and refused new publication.
  The subsequent old-revision read failed because the fixture restored its wire
  before the recorded uncertain identity request's deadline expired. Recovery
  now waits for that finite recorded fence without deleting evidence or creating
  a synthetic fresh observation; this failed run remains retained.

- The four application cases subsequently returned200/200/503/401 as expected.
  The denied-read assertion initially assumed RLS must throw; its correct
  rejection was an empty row set. The assertion now requires zero visible rows
  or the existing explicit denial, never accepts a returned record.
- The added five-stage root/strategy/translation flow passed with expiry at
  every completion and matched global/daily spend. A new atomic-rollback probe
  then omitted the global command's required exact binding/policy arguments;
  the existing guard rejected it. The probe now supplies those frozen values;
  no production guard or assertion was relaxed.

## Isolated completion acceptance

The final isolated PostgreSQL18.6 run (task967e16939abc) passed migration,
transaction rollback, unchanged retained data, complete metadata and exact ACL
checks. SC30/r1bc0061 fingerprint is
`1c45484f3dcbc407d183cdf9e1e79443a22dbe5b42f0460e1fce23749dc0b866`:
96 tables,743 columns,1427 constraints,199 indexes,238 policies,179 functions.
One function is added, no tables or triggers. The task-labelled container was
stopped after acceptance; local evidence remains outside Git.

All five ordinary pipeline stages (root extraction/synthesis, two strategic
stages and translation) completed with the password check expired at each
receipt. Exact global/daily spend matched. Four translation paths returned
200/200/503/401 for baseline/expired check/identity outage/revoked session;
the last two settled incurred fees but refused new publication. The earlier
saved revision remained readable after the existing uncertain-identity fence.
Two concurrent receipt replays made no extra writes; ten wrong bindings were
rejected without changes; injected daily failure rolled back the global fee
transaction. Revoked ownership exposed zero protected rows. Nine synthetic
model creates, zero live calls. Closed-attempt late receipts retain unit-level
coverage; this verifier does not claim a new native closed-late scenario.
Focused completion units passed143 tests; affected Ruff and eight-file typing
passed. Ten migration-graph test owners were advanced to the61-revision head;
all63 focused cases and their Ruff checks passed. Historical migration/hash
assertions remain unchanged. Full material CI remains the complete suite owner.

## Timestamp display and preserved precision

Library saved/generated dates already follow device time zone and UI language;
the delete-confirmation date now uses the same projection. Report body, source
collection, source drawers, strategic scope and figure notes use explicit UTC
with seconds. PDF strategic dates reuse the existing UTC-minute formatter.
Supplier date-only values remain date-only; unknown-zone values are not assigned
a fabricated zone. Exact timestamp attributes/tooltips, original source notes,
canonical data and figure/analysis hashes stay unchanged. No sorting, quota reset,
identity/session expiry, source freshness or stored timestamp is changed.

Local feedback: frontend typecheck passed. Initial focused frontend checks
passed70 tests. The additional owner run passed63/64; its only failure expected
the retired raw ISO display in an ITAD quote. The corrected assertion requires
the new UTC display and exact original datetime/title; that failed case passed
on its own. The unchanged22 cases were not rerun. Three-language strategic PDF
and nine reader-publication tests passed at their final respective versions.
The first strategic PDF failure found raw figure-scope timing and drove its
correction. A subsequent overly broad assertion included the exact-original
notes appendix; it now checks the explicit owned observed/retrieved labels and
figure scopes and independently requires the original timestamp and unchanged
reader JSON. Original failures remain, not relabelled as passes.

Focused publication typing initially lacked imported integration-test roots;
adding the actual unit and integration test roots to the child-only MYPYPATH
resolved all three missing-import errors. Two-file strict typing and Ruff passed.
No dependency or shared config changed. Poppler-rendered English/TW evidence
and CN figure pages were inspected: readable UTC, no clipping or overlap, raw
source payloads still exact. No new native download was needed for unchanged
transport; this is renderer verification, not a new hosted/native-download pass.

User established100% on the same Chrome time-review tab. Agent inspection found
English, CN and TW Library dates with GMT-4 and seconds, raw microseconds in
attributes; all three report languages retained UTC source/figure times.
The initial old visibility fixture lacked a language provider, so it was replaced
within the same tab by the existing stable-loading fixture. No fixture source was
changed. The latter uses real product components and blocked synthetic transport.
A restricted DOM probe could not read Intl; timezone claims use the rendered
GMT-4 fields and existing explicit-zone/DST unit tests, not that failed probe.
The user then independently confirmed200% on this same tab. EN/CN/TW source
and figure dates remained UTC; Library dates remained local with the exact raw
attributes. The source drawer and delete confirmation displayed the intended
UTC/local distinction; the confirmation was cancelled without deleting anything.
Light/dark and keyboard focus were checked. At actual320/390/640 CSS-pixel
viewports, Library details and reader figure times wrapped without horizontal
overflow, clipping or overlap. Temporary viewport overrides were reset. The
first viewport probe was halved by existing200% zoom and was not accepted as320;
subsequent checks used measured window.innerWidth. Two stale text locators were
corrected from fresh DOM without changing the fixture. No warning/error console
entries were returned from the final fixture. Git and actual CI remain pending.

## Production adoption checklist — requires separate approval

One maximum30-minute window, after compatible material CI and Live deployment:

1. Independently verify deployed commit, SC29/r6an0060 fingerprint, exact current
   runtime principals/ACLs, PITR availability, original admission and immutable
   report/session/fee/audit inventory. Require no active dispatch, products,
   source turns, model occupancy or recovery work. Existing historical risk is
   preserved; do not clear it to satisfy quiescence.
2. Temporarily close existing admission and suspend the one application service.
   Keep the recorded original policy, two slots and USD7 plan. Recheck quiescence.
3. Execute only r6an0060-to-r1bc0061 atomically through the existing migration
   principal. The migration uses3-second lock/10-second statement bounds, adds
   record_bound_daily_product(uuid,uuid,text,text,uuid,text,jsonb,bigint), grants
   EXECUTE only to gmi_authenticated_runtime, and advances four existing password
   helper version checks plus the security-contract marker. Schema-owner CREATE
   is transaction-local and revoked before completion. No data/policy rewrite.
4. Independently read back the revision, full frozen fingerprint, function owner,
   SECURITY DEFINER/search_path and ACL. Compare saved data/session/fee/audit
   inventory; verify principal admission through compatible application code.
5. Restore service and exact original admission, verify readiness and owner report
   reads. Stop on any mismatch. No model request or paid generation in migration.

Before commit, any failure rolls back; restore the original SC29 service/admission
only after independent confirmation. After commit, retain SC30-compatible code
and forward repair; do not deploy a predecessor that rejects SC30 or perform the
prohibited destructive downgrade. Keep admission closed on an unsafe unresolved
post-commit failure. Record the failure and ask before reopening a failed window.

AGENTS/handoff and the maintained README, architecture, workflow, positioning
and sample guide were reviewed. The retired docs/sample_report.md resolves through
the sample guide to its legacy owner. Only the affected current workflow and
identity architecture change; public limits and historical evidence stay intact.
At the preparation checkpoint, Git/CI, production adoption and paid follow-up
were not yet passed. The following dated receipt supersedes those states only
where explicitly verified. B drafts remain excluded and unfinished.

## October12 SC30 adoption receipt

The user approved one maximum30-minute production window, without generation.
Native fetch/FETCH_HEAD, local main/origin/main, direct remote and the GitHub
connector agreed on41783d53ffc0f2510afa46e8e8942a75c6dcfe97. Its only changes
since material90a40ed3 were the compact handoff/ledger correction. Full material
CI38233744863/job114759211179 passed13153 backend/two existing skips,1566
frontend,162 extension, dual1107-file typing and required static/build/CLI gates;
docs CI38235612589 passed with business suites correctly omitted. Compatible
code was already Live before the window. No full local suite was repeated.

Before production, the external six-phase controller was rehearsed on isolated
PostgreSQL18.6. All phases passed with96 table inventories unchanged; its task
container was stopped. The existing B drafts were fingerprinted and remained
unchanged through every production phase. Local interpreter-name and rendered
connection-text preparation errors were corrected before any database connection;
no credential was printed or saved. The controller's SHA256 is
`5a0e4e75d089b6f71e66d88163da52415d8c460b9e15d9863431a8fcddf119ea`.
Seven-day Neon PITR availability was observed; no snapshot was created.

The window started10:33:45Z. Preflight passed10:35:15Z, admission closed10:36:39Z,
Render was suspended, and drained-state checks passed10:38:56Z. Atomic migration
committed10:42:05Z. Independent readback through two connections passed10:44:58Z:
SC30/r1bc0061/gml-security-v30-bound-completion, the frozen fingerprint above,
all96 pre-existing table counts/digests preserved, exact definer/search_path,
EXECUTE only for the authenticated runtime, and no PUBLIC/other-runtime grant.
The original10-minute password observation lifetime and all new-dispatch,
publication, protected-read, session, recovery and audit checks remain unchanged.

Render resume dep-db6bkqvlot8c739jo320 on41783d53 was observed Live; readiness
returned204. Exact original enabled admission was independently restored/read
back10:50:52Z, and the window closed10:51:02Z, within18 minutes. V3, two slots,
controlled revision1, daily UTC5/8/USD10, automatic/manual recovery, account grants,
exemptions, public-registration closure and USD7 remain. Preflight spent340307795
and held531144000 usd_nano were preserved through the suspended migration checks;
historical holds were not cleared. Private connection variables were cleared
from the browser-control process after the final phase.

Hosted10:52-10:53Z reads confirmed the existing main-account session and one
Resident Evil Requiem report. Report list, original report, strategy status,
translation and presentation requests returned200. The saved CN version,14-section
body, artwork and PDF-ready action remained available; its previous failed
translation notice correctly remained. No retry, translation, new report, quota
change, acknowledgement, deletion or manual fee recovery was submitted.
The first post-resume tab observation was a transient session-check/research
view, not accepted as report proof; the Library-to-reader path supplied the
successful protected read evidence. No console warning/error was observed.

External phase receipts and native-PNG deployment evidence are retained in the
task's SC30 adoption temporary directory; they contain no connection secrets.
The deployment PNG SHA256 is
`fc1ba6e7ff9e53489f1966dfa72bb2250b7f2f226432bea9b7f85f458b0b7fe2`.
This adoption supersedes SC29 as the current schema and the unadopted-SC30 status.
It does not relabel the original503, prove a new paid completion, recover missing
historical evidence or complete B integration. The bounded paid follow-up above
and the overall Goal remain open. These receipt-only documentation changes reuse
existing runtime/browser acceptance; new full suites, zoom and PDF checks are
intentionally omitted, not passed. Actual docs CI owns this receipt delivery.
