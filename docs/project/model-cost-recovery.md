# Model cost recovery and precise execution failures

Role: implementation/evidence record, October 6, 2026 UTC.
Repository repair, controlled production recovery and bounded authenticated
browser acceptance complete.
This user-prioritized repair interrupts B; the A–D Goal remains paused.
Starting pushed main: `2cd3f4bc638fd0ac52167316fde19f540f078544`.
Worktree: `sekiro-source-binding`; branch: `codex/translation-cost-recovery`.
The separately authorized original Setup in this worktree is retained; no
dependency, toolchain, environment configuration or installation changed.

## Incident and boundaries

The existing report completed and was saved. A subsequent translation timed out
at about 30 seconds after dispatch, with unknown usage and no response ID in the
application receipt. Its full reservation and execution slot were correctly held,
but there was no bounded operator reconciliation path. With global maximum one,
this also blocked new research. The old UI collapsed that condition into
RESEARCH_COST_UNAVAILABLE, which did not explain the required recovery.

Read-only production observation at 2026-10-06T07:17:45.215315Z:
translation attempt `b54115e2-4e00-4574-a0be-e90449c02522` was uncertain,
slot_released=false, settled=null, reserved=287076000 usd_nano; owner/global
active=1/max=1. Both cumulative monetary limits were unlimited. Diagnostic
`1df21fb8-a17f-4c17-8aa1-692db42d9506` is the later admission rejection;
`e2575226-4dd9-4c5c-b66c-e7b97ea01499` is the failed translation request.
Report retention and the five saved root/child slots are independent controls.

The separately authorized two-GET OpenAI read completed at 09:12:57 and 09:12:59Z
on October6. Stored response
`resp_04e1b12c698119c4006ac49bf504ec87d0a1f5b678fc425cd0` was completed:
3730 input, zero cache-read, 3727 cache-write, 3363 output, 7093 total and 751
reasoning tokens. Its one input item contains 34 zh-CN translation units.
Only minimal metadata and digests were retained; neither raw input nor output.
The two-call budget is exhausted and the encrypted key handoff was removed.

Exact original-report binding was initially unverified. The provider instructions
match; the raw format digest does not equal the current SDK-generated format.
No normalized format equality is claimed. The first authorized production
readonly original check returned ProgrammingError, rolled back and
removed its encrypted URL handoff; it captured neither SQLSTATE nor failing
statement. Local PostgreSQL executes the joined query, but this does not prove
the production role's permissions. Review found that the helper directly called
the restricted version marker instead of using the repository metadata reader.
That is a helper defect and plausible cause, not a verified production diagnosis.

A corrected external helper reads permission metadata first, uses the existing
metadata reader, records stage/SQLSTATE without connection details, and has no
SET ROLE, permission or data mutation. Its three exact preflight queries and
metadata reader passed in the isolated task PostgreSQL. A first local probe
asserted AST traversal order incorrectly; query results were 7/1/1 and the
corrected order-independent assertion passed. With separately renewed one-read
authority and a fresh owner URL, the corrected production transaction succeeded
at09:39:10.975794Z. Existing gmi_portfolio_owner can read the seven scoped objects
and bypass RLS, but cannot execute the marker; no permission or role was changed.
Exact SC12 catalog admission, original byte/hash validation, all34 protected unit
digests and unique dispatch binding passed. Original187960 bytes has SHA
73466f454dc9151e5f1af465861c3969f6fc23eb7e9d1a33c81b6facdaa578d3.
The frozen policy yields2147675 usd_nano; this is reviewed internal accounting,
not a fetched provider invoice. The transaction was readonly and rolled back;
its encrypted URL handoff was removed. No raw original text was saved.

At the 09:39Z readonly snapshot, the attempt was uncertain/slot_released=false,
held287076000, owner/global active1/max1 and both controls enabled. Reviewed
prior-state digest:
7832a9d35bcc077b07378872cef1c09a52932d88586f4b57ebadc3d168dfdfda.
Original/input binding review:
c9638ba69df196e6d8932778ab1f89f99055a7574e34e93b5095c65022b0aef0.
That read made no settlement, release, refund, retry or production write.

Production was SC12/r6vc0042 at that observation. The separately authorized
SC13/SC14 adoption and exact recovery are recorded below. No model creation,
account reset, report deletion, monitoring, source grant or new strategic
execution authority is included in this record.

## Implemented repair

- Website requests create one stored background response. The existing one-use
  dispatch still commits first. A canonical request digest, operation/stage
  metadata and X-Client-Request-Id correlate logs even before a response ID.
  An early returned response ID is observed before polling.
- At most 60 GETs of that same ID, two seconds apart within a 180-second budget;
  each real GET uses at most the remaining budget or 30 seconds. No POST retry,
  model fallback or zero-cost settlement. Network/provider/process failure can
  still occur; unknowns remain held for operator review.
- SC14/r4mr0044 adds append-only minimal recovery evidence and operator-only
  inspect/reconcile functions. Exact prior-state digest, frozen policy, terminal
  response, raw integer usage, independent binding review, pricing and reserve
  bounds are checked. Close admission first. Reconcile once; identical replay
  returns the same receipt; changed review or reused response is rejected.
- Translation, ordinary research and strategic attempts share guarded recovery.
  Owner/global held, spent and active counters change atomically. Failed output
  is not published; existing report bytes are preserved. No age-based release.
- Authenticated availability returns only available, busy, recovery_required,
  disabled or unavailable. A global hold never reveals another owner's task.
  Protected HTTP and EN/简/繁 UI distinguish those reasons with diagnostic ID
  and the appropriate next action.

Exact SC14 catalog fingerprint:
`c9ebe45c65abc566719ffbf1cf4ebb3c42bfc73647e2887b63685b7c1ad6079f`.
One recovery table, 12 columns, 25 constraints, two indexes, two policies and
three functions. App has no direct recovery-table grant. Existing app, password,
operator and revalidation profiles remain exact; old SC12 still composes.
SC13 installation alone grants no strategic plan and must not activate A.

This supersedes only the website provider's synchronous-response/no-background
transport statement in the original durable-cost record. Its committed permits,
unknown reservation, no automatic re-creation, cost/source/privacy boundaries and
historical failures remain. The existing frozen pricing snapshot is unchanged.

## Verification ownership and retained failures

Local: exact editable-worktree Python/Setup preflight, changed-file Ruff and
focused typing/unit tests, fresh isolated PostgreSQL18.6 migration/RLS/operator
and counter acceptance, actual React error presentation in three languages.
Material CI: complete offline backend, both typing targets, canonical guarded
CLI, complete frontend suite/typecheck/build and applicable extension checks.
No PDF renderer or report content/schema changes; new PDF acceptance is not
claimed or required for this error-copy repair. Real200% has no mandatory trigger;
small-width checks are not real zoom.

Task artifacts are outside the repository in
`%TEMP%/gml-model-recovery-68cbaf89-e811-48b4-983f-4ede00bf9ff4`.
Original readonly incident evidence is separately in
`%TEMP%/gml-research-cost-diagnosis-20261006`.
No private original input or full provider output is committed.

Retained execution history:
- Focused cost-provider/request-diagnostic run: 33 passed.
- First transport/diagnostic/Luna run: 137 passed, five stale expectations failed
  after background/correlation changes. Expected values were explicitly corrected;
  substantive assertions were retained.
- Corrected transport/diagnostic/Luna/migration inventory run: 155 passed.
- Initial focused mypy: one test imported SyntheticModel via a non-exporting
  module; corrected to its defining test module. The final focused run passed.
- Fresh PG1: profile checks passed; fixture identity mismatch prevented commands.
  PG2: missing synthetic cost-control fixture. Both fixture errors corrected.
- PG3: actual SQL operator ambiguity in output-token detail validation failed;
  explicit parentheses corrected it. Failed transaction/evidence retained.
- Fresh catalog3 and PG4 passed the fingerprint above, migration rollback and
  existing rows, restricted profiles, three task kinds, once-only settlement,
  stale/bad evidence rejection, original preservation and permission tampering.
- Later owner/global parity, frozen-pricing vectors and shared-reason assertions
  are additional test changes; PG4 is not a pass of those newer bytes.
- Literal-edit guard/preflight rejections made no write. One postcondition count
  failed because the correct replacement also existed elsewhere; immediate
  unique-context readback verified the intended edit without replay.
- Initial changed-file Ruff found formatting/line-length defects in new tests;
  exact edits corrected them. Final 41-file changed/new check and format passed.
  No formatter or assertions bypass.
- A test-only mypy command without its source owners classified editable-package
  imports as untyped. Including the owners exposed one actual non-exported time
  attribute reference; a string-targeted monkeypatch corrected it. Four-file
  focused strict typing then passed; raw-wire cases were rerun.

Material CI37438925009/job112187541168 on d91db838 failed three parameterized
metadata-bound assertions: the test still expected LIMIT53 after SC14 added one
recovery table (actual LIMIT54).11608 passed/two existing skips in358.71 seconds;
later CLI/frontend/extension steps were skipped, not passed. The exact inventory
assertion is corrected to54; permissions, read-only and bounded-query assertions
remain. The owning test file passed all59 cases after correction; its Ruff check
and format passed. Correction push CI37440374747 passed its backend scope; it did
not run the omitted frontend/extension gates. Full workflow-dispatch CI37441025226
on exact correction2f49813 passed all required steps:11611 backend tests/two
existing skips, both849-file mypy targets, Ruff, both guarded CLI paths,
1257 frontend tests/typecheck/protected build and production loader, plus162
extension tests/typecheck/build. No live provider request was part of CI.

Final local acceptance (October6):
- PG5 passed all three recovery kinds, exact catalog/profile/rollback checks,
  owner/global parity, busy/disabled/shared recovery reasons, and three independent
  SQL/Python frozen-pricing vectors (including the 272000-token boundary).
  Fresh labelled container gmi-r6-b9be46013395, PostgreSQL18.6; output full-pg-5.
- Additional HTTP/transport cases:10 passed; eight migration-inventory files:50
  passed; raw SDK-shaped background/header/uncoerced-usage cases:2 passed.
  Earlier unchanged-byte passes remain; no complete local suite is claimed.
- Focused strict mypy: nine files, zero errors. Frontend typecheck passed;
  bffWire28 and TraditionalChinese2 tests passed with canonical defaults.
  A first command also named a nonexistent InterfaceLanguage test and collected
  only bffWire; the actual TraditionalChinese file was then run separately.
- Actual React search→selection→verification→generation rejected the injected
  recovery condition with a diagnostic ID and actionable EN/简/繁 text.
  This is a transport fixture, not a production or full-server acceptance claim.
  Protected HTTP and task-PG acceptance above cover their separate boundaries.
- All nine language/320,390,640 CSS-pixel combinations had page and alert widths
  within the viewport. Keyboard search, selection, Generate and following Steam
  disclosure remained reachable; error did not move focus or resubmit.
  The first immediate resize loop returned stale sizes; only the later observed
  nine exact widths are accepted. Real200% was not performed or substituted.
- A fixture initially sent the message catalog array instead of its string and
  correctly failed the envelope guard. Fixed to the exact allowed string.
  Its live HMR emitted createRoot duplication once; a fresh unchanged-byte page
  completed the busy condition with no console warning/error. No remote provider
  or account/database IO exists in this browser fixture.
- A --help probe used repository root instead of backend and failed before
  verifier execution; the actual native command ran from backend and passed.
  Uppercase CSS text and a guessed Traditional button caused two locator
  timeouts; DOM readback corrected the locators without repeating submissions.

Actual JPEG signatures were verified before viewing/saving (no PNG claim):
| Sample | SHA-256 |
| --- | --- |
| error-en-640.jpg | f3b2bbdfc8d3f94674080f78870844f819de05729d8cdd27d971293439ca68f0 |
| error-zh-CN-320.jpg | 6728ee75b9310ba1ab3feca0c41fa6e9a06c36f024b8eef5a3299670b1f38255 |
| error-zh-TW-390.jpg | de097449e6e2fa4217b9085471ca944e1636acd7b3ee9ec10953d6a8d6ac5304 |

Samples and ui-reflow.json remain in the external task root. Material CI and Git
follow-through belong to the handoff/ledger; the subsequent production recovery
has its own bounded acceptance below.
Complete local backend/frontend/CLI suites are NOT RERUN — CI-owned.
No PDF, real200%, live model, source or public-account acceptance is claimed.

## Controlled production recovery sequence

1. Verify fresh pushed main, exact deployed material and current SC12 state.
2. Obtain the exact existing stored response through separately scoped read
   authority (no model POST). Verify original request binding, project/model/tier,
   terminal status and every usage field; retain only reviewed minimal evidence.
3. Prepare current pre-migration custody/readback and restricted SC12→SC13→SC14
   migration. Zero new strategic plans or admission grants. Close model admission
   and the affected translation control before exact-state reconciliation.
4. Reconcile the one reviewed attempt through the operator function in one
   transaction. Read back audit, spent/held/active counters and unchanged reports.
5. Restore only the prior authorized admission settings. Verify protected
   availability without generating another paid report. Report actual recovery,
   not merely deployed code. Fresh role credentials/window and production
   authorization are required; no historical credentials/window are inherited.

## October6 controlled production adoption

The user separately authorized one at-most-30-minute recovery, with fresh owner,
migration and operator URLs. The execution window was09:50:09–10:20:09Z; the
credential process exited successfully before its deadline. The three encrypted
handoffs were deleted after loading stdin; no old credential/window was reused.
Final external helper production_recover_once.py SHA-256:
f287e7800e6a4ca74743cf313280a8a89d40a372f1d1f24829e802940fa77c4a.

Neon showed the exact production branch br-square-heart-armkku0s in project
spring-water-72485860 with a six-hour history window and an available09:50Z
restore point, before mutation. No snapshot, restore, retention change or purchase
was made. This confirms then-current PITR availability, not a completed restore
rehearsal or the broader backup/recovery acceptance.

The final adapter rehearsal used the existing isolated task PostgreSQL. Its first
operator probe failed on the deliberately ungranted physical version table.
The corrected adapter reads operator-visible contract metadata; owner/migration
independently check physical version and the same endpoint. No permission was
added. Exact profile/catalog and control-off/on rollback checks passed with all53
table digests unchanged; the task container was stopped again.

Fresh pushed main was bdf4d43. Render service srv-daj0dkm7bikc73aac6g0 was
explicitly suspended, with Suspended observed before the write permit. The
production owner read47 table digests at10:02:37.407985Z. The existing migration
role adopted SC12→SC13→SC14 in one transaction; independent readback verified the
exact SC14 fingerprint above, all47 existing table digests unchanged and six new
tables empty. The five strategic tables remain empty: no A plan or activation.

One operator transaction closed both admission controls, rechecked the exact
prior state, reconciled only the named translation and restored the prior
settings. Receipt time10:04:30.936872Z; independent owner readback completed at
10:04:51.370342Z:

| Verified result | Value |
| --- | --- |
| Schema / security identity | r4mr0044 / gml-security-v14-model-recovery |
| Recovery audit receipts for the attempt | Exactly1 |
| Attempt state | failed_after_settlement; slot_released=true |
| Settled amount | 2147675 usd_nano, using the frozen reviewed usage policy |
| Released reservation | 287076000 usd_nano |
| Global spent / held / active | 233938545 / 0 / 0 |
| Owner spent / held / active | 230688395 / 0 / 0 |
| Global and owner maximum concurrency | 1, unchanged |
| Admission controls | Both restored to their prior enabled state |
| Original report | Same187960 bytes and SHA above |
| Other retained data | All unaffected table digests preserved |

No recovered translation output was published and no retry/generation was made.
Render was resumed; deploy dep-db2cg57lk1mc73au0lfg on bdf4d43 showed Deploy
succeeded / Live, with displayed duration1m27s. The normal website/login page
loaded. At the recovery checkpoint, authenticated acceptance awaited normal
login; the browser session was not bypassed.

The user subsequently authorized browser-saved credentials for task login.
October6 around11:04–11:08Z, a fresh normal login succeeded through browser
autofill without reading or exporting the password. The older pending login
returned the generic sign-in failure; expiry is consistent with the elapsed
time, but its exact server reason was not verified. The fresh flow succeeded.

Protected Research loaded with six saved reports and unlimited saved capacity.
Library opened and identified the exact original report-7e05657b93bf by its
visible lineage. The original Sekiro report reopened with all14 section headings,
no alert and the explicit previous-translation-failed notice. Evidence and
limitations navigation moved its heading into the viewport. No search, Generate,
translation retry, deletion or PDF download was submitted. This verifies
protected read/reopen/navigation, not a new paid execution or translation.

The standard browser screenshot interface produced a verified JPEG,
restored-report-evidence.jpg, SHA
32548d335b5fc0f2f5aab3bfb9d0ba730ccd70ac77bb04be8939bd92f2d46529.
An earlier direct CDP JPEG capture timed out after20 seconds; the screenshot
failure is retained and is not an application availability failure.

The restored-login.jpg JPEG has SHA
fe823a74faf6c132818bb53c926566747891546fc50d4bf51fe069de9df887cc.
PITR and Suspended screenshot attempts timed out; their observed DOM states are
retained, with no screenshot claim. A login screenshot request using
fromSurface=false was rejected; the supported true capture then succeeded.

Execution and financial holds still share existing concurrency accounting.
This recovery does not establish that future uncertain work cannot block another
owner; durable separation and bounded multiuser capacity remain the next work.

## Deferred user priorities

After bounded recovery acceptance, investigate the inherited edition/base
Steam title guard: diagnostic636dc873-5e7e-4860-8406-0c2f983a927a, AppID814380,
IGDB365281/version_parent76882 versus base76882; current reconciliation excludes
the inherited path. Preserve true wrong-AppID/DLC/edition/conflict rejection.

Then implement the separately requested durable multiuser scheduling and cost
work for two to three researchers, with cost as a priority. Separate execution,
provider terminal/unknown state and financial reconciliation. Unknown remote work
must still consume bounded risk capacity; elapsed time alone cannot release it.
Use durable bounded fair queueing, deduplication, leases/restart recovery and
renewed authorization/source checks at admission and execution. Evaluate per-owner
one active/one waiting, global two then three active, a bounded queue and separate
PDF concurrency as candidates, not adopted production settings. Prove synthetic
cross-owner progress alongside uncertain work without duplicate generation,
settlement, wrong release or permission bypass.

Measure idle polling, heartbeat, health/status requests and connection pools
against Neon sleep/wake, restart reliability and monthly cost. The side review
reported the user's temporary Neon range change to0.25–1CU; this is not this
task's fresh capacity or actual-sleep acceptance. Keep the five-minute idle
preference pending verification. Start with existing Render capacity and measure
before recommending workers or upgrades. Pricing must count actual model requests
and runtime agents. Production scaling/pooling/migrations/load/credentials,
monitoring and purchases remain separately bounded.
Neither follow-up resumes B or completes the paused A–D Goal.
