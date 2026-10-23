# Recovered report artwork and short notes

Status: October23, 2026 SC42 adoption and the two-report Web/PDF backfill have
reached a safe checkpoint: saved images, normal reopen, actual PDF files and
independent conservation readback passed. The October22 diagnosis and October12
acceptance below retain their dates and limits.
Current Git/CI/deployment status is in [the handoff](../../PROJECT_HANDOFF.md).
No image acquisition, claim reset, renewal or production mutation was made in
the October22 diagnosis. A/B and capacity adoption retain their independent evidence.

## Missing A-account artwork — October22 diagnosis

At pushed main255e149d (runtime8b5af92b, SC41), read-only production transactions
inspected only two active saved originals and their image metadata:

| Saved report | Saved UTC | Verified IGDB identity | Image admissions, including closed | Web/PDF cache |
| --- | --- | --- | --- | --- |
| report-bcf64c31f284, Expedition33 | October21 06:42:43.338893 | 305152, canonical_igdb | 0 | absent / absent |
| report-e4b612fa3956, Jedi:Survivor | October19 19:43:17.429896 | 201156, canonical_igdb | 0 | absent / absent |

Both originals retain substantive IGDB evidence. The same owner has one other
saved-image row, so the absence is not inferred from an empty/RLS-filtered table.
At22:55:42UTC, membership, trial and account were enabled/active. Separate reads
found one unrevoked eligible manifest for201156 and twelve for305152. These
counts are identity provenance, not extra acquisition allowances. No credentials,
claim proofs, raw report bodies or supplier responses were exported.

The existing acquisition path commits configuration and claim before obtaining
credentials or dispatching a supplier request. Expiry clears cache bytes but
retains admissions/claims. Thus there is no durable evidence that either report
reached acquisition admission. The evidence does not establish that the source
had no suitable image, that downloading failed, or that downloaded bytes failed
to save. Failure before admission and a request never being sent remain distinct
historical possibilities.

Bounded Render searches cover October21 06:35–07:05UTC and October19
19:35–20:05UTC. Visible events include saved-only cache misses/404 and a positive
cache-hit/200 control. They omit report identity, so timing alone cannot bind a
particular request to either report. A report-ID search found no match; this is
not proof that no HTTP request occurred. Original browser navigation/abort state
is unavailable. Partial analysis, Alt+Tab and local proxy are not assigned causes.
Sanitized evidence is retained in the task-owned external directory
`gml-missing-artwork-h7vUuD` (metadata, identity, eligibility and bounded logs).

The implementation gap is separate: the queued report operation saves text,
analysis and language but never prepares artwork. `PrivateGameVisual` supplies
first acquisition only from a new-result flag or the October12 in-memory recovery
intent. Reload/new-tab/ordinary Library entry cannot restore that intent and use
saved-only reads. Moreover, disconnect/unmount currently cancels an acquisition
that did start. A persisted report therefore does not prove persisted images.
The October12 fix covered a same-tab recovered-result link, not durable delivery.

## Bounded durable-artwork repair proposal

Implementation and offline acceptance approved on October22. On October23 the
user also authorized production migration and first artwork preparation for the
two existing reports below, and granted standing approval for necessary production
migrations in this conversation. Do not request the same migration authority again.
Exact changes, offline checks, compatibility, bounded execution, fresh preflight,
independent readback and recovery remain required. This does not authorize model
calls, quota resets, expired-permission renewal or unrelated configuration changes.
SC42 adoption and the bounded two-report backfill are recorded in the receipt below.
The bounded scope:

- Reuse the existing report worker after validated original publication, before
  optional analysis/language can fail. Prepare each original Web/PDF allowance
  at most once and retain the exact owner, report digest and IGDB identity.
  Report text remains readable if images cannot finish. No model call, new
  product attempt or complete-success rule changes. No image budget increases.
- Preserve every existing claim, expiry, revocation, session check and saved
  byte contract. Worker image dispatch/store must additionally validate the
  live task lease/fence and original binding; application cancellation checks
  alone are insufficient. No arbitrary retained-image cutoff is introduced.
- Proposed SC41 successor: two nullable bounded outcome columns on the existing
  image-admission table; no new table or login role. Add three restricted
  functions: owner-only status read, terminal attempt-outcome recording, and an
  internal task/original guard. Update `private_report_visual`,
  `saved_report_visual_command` and `saved_report_visual_cache` to apply that
  guard and preserve request/claim binding. Keep existing public signatures and
  grants; only the new status/record interfaces need runtime EXECUTE. Catalog,
  strict version admission, migration and ACL tests must change together.
- Status derives from stored admission/claim/cache/outcome, never a browser timer.
  Distinguish not started, preparing, ready, no suitable image, fetch failure,
  persistence failure, expired/revoked and uncertain outcome. A consumed historical
  claim without a terminal receipt remains unknown. A failed status write cannot
  be presented as a proven fetch/save failure.
- Ordinary reopen remains read-only. Offer an explicit first-preparation action
  only for an eligible unconsumed original allowance. Duplicate submission and
  a lost response query the same stored state. An accepted bounded preparation
  may finish saving after HTTP disconnect; logout, revocation, task fence loss,
  process shutdown and the existing deadline still stop unsafe work. Consumed,
  expired or ambiguous claims cannot be reset/retried through this action.
- Offline acceptance: new/partial report, no first-page visit, refresh/disconnect,
  saved reopen, parallel duplicate, lease loss/restart, revoke/account switch,
  failed fetch/store and unknown commit. Independently read claim/cache/status;
  verify Web/PDF use separation, no redispatch and unchanged report/count/fees.
  Cover trilingual reader messages, keyboard, narrow reflow and actual zoom.

The approved successor is SC42/r6da0073/gml-security-v42-durable-artwork. Its
three new functions are `require_saved_artwork_original` (internal),
`read_saved_artwork_status` and `record_saved_artwork_outcome` (existing runtime
EXECUTE); existing visual signatures/grants remain. In addition to the three
visual function bodies, four password/session helper version guards and
`security_contract_version` advance: eight existing functions replaced in total,
without a new grant on them. Freeze and independently verify the exact
function/ACL catalog before production. Compatible code must
pass actual CI and reach Live before the authorized atomic migration. No new
login role, direct runtime table privilege or source/model budget is introduced.
SC42 adoption and normal two-report Web/PDF readback passed within the scope below.

The migration window is bounded to30 minutes after exact CI/Live and fresh
preflight. It closes queue acceptance/claiming and research admission, confirms
all work drained, suspends the existing service, migrates atomically and reads
back through independent connections before restoring the original controls.
No queue/model/PDF/source limit or formal A/B policy changes. Queue/cost closure
alone does not disable browser artwork preparation; service suspension is the
write barrier. On failure before commit the transaction rolls back. Unknown or
failed post-commit verification keeps the service suspended until exact catalog
and conserved-data checks pass or compatible code is available. SC42/receipts
are never downgraded or erased. Service resumption is a separate observed action,
followed by health and normal reader/backfill verification.
The external executor passed28 offline guard cases and50 read-only queries on
the retained synthetic SC42 database. Three absent synthetic controls were
explicitly tagged only by its test adapter; production preflight rejects missing
rows. Those query checks are not a rehearsal of production control writes.
Credentials remain in the separate memory broker. The reviewed operations were
registered only after the exact material CI/Live version was frozen.

For the two existing reports, no prior allocation exists to renew or reset. Fresh
normal first preparation is technically eligible at the observed time, subject
to fresh session, unchanged originals and source permission checks at dispatch.
The approved backfill envelope is one Web plus one PDF preparation per report:
four preparations, at most28 HTTP requests total (each: token1, validate1,
IGDB metadata1, CDN≤3, revoke1), image bytes≤8MiB per preparation. Zero model calls,
no report regeneration, no paid subscription or fee-cap increase; proceed only
under existing zero-extra-source-fee conditions. This is a request ceiling, not
predicted usage or proof of source-image availability. The existing20-second
acquisition and separate4-second cleanup bounds remain. The October23 approval
covers migration and this exact first-preparation scope; do not request it again.
The four preparations and final normal Web/PDF readback passed as recorded below.
An existing consumed, expired or revoked claim still cannot be reset or renewed.

## SC42 production adoption — October23

Material1cdba323 passed actual CI874/run39932019959:15816 backend tests passed,
2 skipped;1767 frontend tests in142 files and162 extension tests in15 files
passed. Both complete typing targets, guarded offline CLI and production builds
passed. Auto-deploy dep-dbdiq6u417fc738lm3u0 reached Live on that exact commit;
startup09:48:33UTC confirmed the durable queue worker. No CI rerun or manual
deployment was needed.

The approved09:55:05–10:25:05UTC window closed research/queue admission and
claiming, independently confirmed no active work, and suspended the service.
SC41/r6hr0072 advanced atomically to SC42/r6da0073. Independent10:01:29UTC
readback passed compact catalog
ac2bcaf5f52367f52e6fdc93a010bf1b86cbc2dc4f987f52ed4ac0437cec2ac7
and visual catalog36f361807dfe5ddbea28e53cd01ff688ff2643d715deb6c2a3fb6609d441b4b3.
All21 ledger inventories,114 reports,63 derived artifacts,90 visual records,
target originals, accounts, usage and policies were preserved. Spent cost stayed
579225415usd_nano; held risk and active counts remained zero. Migration took150.256s.

Independent10:03:56UTC restoration returned research admission and queue
accepting/claiming to true at revision8, preserving all original limits.
Resumed deployment dep-dbdj2l9srm7s73bu2cjg reached Live on1cdba323; worker startup
10:06:42UTC and readiness204/no-store passed. The migration window is safely
closed. Product6/model-permit3,20 nonterminal tasks/1800s wait, PDF16s/one render/
AS192MiB/CPU15s/24s total, USD2 shared risk and A/B revision12 remain unchanged.
The historical risk closure and unknown actual cost were preserved.

Independent10:06:26UTC and fresh10:54:21UTC pre-backfill reads passed SC42
status and conservation checks: both originals/private bindings were valid,
with no target image admissions or claims. After normal saved-credential A login,
each report used exactly one Web and one PDF first-preparation action.

Independent11:01:00UTC readback passed: two new admissions, four claims and four
ready outcomes/cache hashes; total visual admissions90->92. Expedition33 stores
346738 bytes per use and Jedi:Survivor223095. Both originals, all untargeted image
records, reports, product/success counts, fee records, policies and shared source
ledgers were conserved. No model call, report regeneration, quota reset or old
permission renewal ran. New saved artwork has no display expiry and follows
manual report deletion; the separate finite acquisition windows are unchanged.

Both hosted readers and Library covers decoded264x352. Survivor passed a browser
reload; Expedition33 passed normal Library reopen. Reopening remained saved-only,
with no additional claims. Both actual Simplified Chinese PDFs downloaded directly
to the resolved Windows Downloads folder, without a native Save As handoff:

| Report | Pages / bytes | PDF SHA-256 |
| --- | --- | --- |
| Expedition33 | 58 / 1209121 | c2620a592f0f272a089d5bd5714d5a10d6cf342930505ffb45746f69bb40697f |
| Jedi:Survivor | 50 / 973498 | 47f07f544bc8e95aaa6664929fcfb067f25e41f989b6b6661275f9880cb7ba82 |

Each PDF embeds the264x352 cover on page1 and two1280x720 screenshots on page6.
Fourteen rendered pages (each1/2/5/6/7 and final two) passed image placement,
adjacent-page and source/permission-caption checks. The low-resolution cover is
visibly soft: Web labels it, while PDF lists exact dimensions in the appendix
without a matching low-resolution badge. This is not a full new content audit.
Local file timestamps and database outcome timestamps use different host clocks;
neither is used alone to infer dispatch ordering.

Backfill/storage and normal Web/PDF acceptance reached their bounded checkpoint.
No real new research, production worker crash, live disconnect during acquisition
or new B-account isolation run was performed; their existing offline/earlier
evidence retains its stated scope. Historical first-trigger causes remain unknown.
Illustrative hosted JPEGs are in gml-artwork-live-z4vFUs; actual PDF inventories,
14 native PNG renders and visual-review.json are in
gml-artwork-production-pdf-c2deb2e18467. Evidence is retained outside Git.

External receipt directory: gml-artwork-access-6fc5ae8f3fa4. Executor guards28
and readback guards31 passed offline before use; the latter's previously unrun
SQL now passed the no-image production read. A displayed-UTC concern was corrected:
original JSON was already UTC, while PowerShell converted its display to local
time. Explicit aware-time normalization is defensive, not a production bug fix.
The Render recovery screenshot is native JPEG, correctly named; two CDP PNG
attempts were unavailable during a paused-document response. It is illustrative,
not additional native-PNG UI acceptance. Earlier required native-PNG/zoom evidence
retains its separate completed scope.

## October23 local acceptance and retained failures

This is implementation evidence, not production adoption. New SC42 status and
claim guards are paired with saved-only Web/PDF readers and the existing worker's
new and resumed original checkpoints. Four resume-adapter cases verify that
unused Web/PDF work runs without repeating extraction, models, publication or
product attempts; a consumed Web claim is not reused. Real process-kill/restart
acceptance for this successor remains distinct from those adapter checks.

Focused results retained so far: 84 outcome/cache/job cases; 32 worker/outcome
cases; 12 ASGI cases; 71 image/PDF compatibility cases; 69 migration-graph cases;
44 frontend cases in three files and typecheck. The later keyboard regression
first reproduced a removed status button, then passed all19 owning-file cases:
while rechecking after failure the same disabled button stays mounted, retaining
focus and preventing duplicate requests. Complete backend, strict src/tests
Linux/win32 typing, frontend suite/build and CLI remain actual-material-CI gates.
An incorrectly scoped test-only mypy probe omitted src and produced import errors;
it is not a passed gate or evidence of product type debt. The correctly scoped
check then found19 missing/imprecise test annotations in four new files. Exact
annotations and a typed Web/PDF tuple corrected those without weakening rules;
all11 affected owners pass focused typing. The new process-input owner separately
passes typing and six no-database process/input-authority cases, including real
Windows child termination. Full typing remains CI-owned. The new GET/POST artwork
routes also required exact inventory updates in eight existing test owners:
the stale counts first failed, then all11 selected cases and focused typing passed.
Explicit artwork-route assertions were added; original permission checks remain.
The legacy visual-catalog test connection also lacked the new read-only version
query: its seven failures were reproduced, then the connection seam was corrected
without changing production admission. All18 historical and exact-SC42 marker/hash
cases, focused typing and lint pass; similar/future markers do not gain SC42 access.

The real isolated PDF engine rendered12 synthetic saved reports (English,
Simplified and Traditional; saved/not-started/fetch-failed/preparing), 26 pages
each. Twenty-four affected cover/provenance PNGs were visually inspected with
verified signatures, dimensions and hashes. No clipping, overlap or missing
glyphs was observed. The provenance note now separates applicable image custody
from export; export does not extend permission or recover unsaved artwork.
The receipt directory is `gml-durable-artwork-pdf-678f33fd95c4` under Windows Temp.
These are local render proofs with a mocked database boundary, not hosted files,
real image collection or a new whole-report interior/capacity acceptance.

Native connected Chrome used one loopback extensionless artwork-review page.
The user independently confirmed100% and then200%. Three-language statuses,
light/dark appearance, keyboard and saved reopen were checked. At100% the
inner/client/scroll widths were1536/1521/1521; at200%768/760/760. Nine responsive
language/width combinations measured320/390/640 CSSpx, with client=scroll
305/375/625 and no overflowing artwork controls. Those overrides were reset
before200%; they are not substituted for browser zoom. Focus outlines measured
2.4px and2.8px respectively. A held synthetic preparation completed after the
report component closed; reopening read saved state without another preparation.
Web and PDF each dispatched once in that scenario. Failed status reads stayed
uncertain and readable; consumed/expired/revoked states offered no new claim.
No warning/error console entries or external provider requests were observed.
Screenshots, state matrices and hashes are in `gml-artwork-browser-BkNbX4` under
Windows Temp. The fixture unmount/remount is not an actual process restart.

The independent PostgreSQL verifier retains failed batches separately: an
operator SET ROLE was rejected because the command requires its real login;
the helper now uses the existing isolated operator engine. A subsequent task
network was incorrectly internal and lacked a host port; it failed before
bootstrap and was removed after stopping its owned container. The next native
worker admission assertion failed without preserving its reason. Exact code
reconstruction found catalog-only setup leaves daily policy unconfigured; the
selected owner also had at least nine saved originals. The corrected fixture
uses a finite rollback-only daily policy and the existing non-exempt second
owner with spare capacity, preserving the five-report limit. Rejections now
retain their safe JSON. No production guard, timeout or assertion was relaxed.
The corrected native batch `gml-artwork-final-abdaa046ae37` passed all13 grouped
assertions: successor rollback/Alembic/startup, real worker fences and lease
expiry, once-only parallel claims, cache/outcome atomicity, cross-owner/ACL denial
and independent report/count/fee preservation. Saved Web/PDF each had123390 bytes,
separately hashed and bound to their original claims before revocation cleanup.
Full/compact catalog SHA256 values are
a2068df277dc2a96b339a07490d32f35f361e71eb182589cf1cd6531ab4bf008 and
ac2bcaf5f52367f52e6fdc93a010bf1b86cbc2dc4f987f52ed4ac0437cec2ac7.
The independent worker probes use real database expiry but simulated transfer;
the targeted process-loss proof below closes that additional gap. Logs and stopped
containers remain; empty owned networks are retired. No production write or
source/model call occurred. Final Python lint passed63 changed files; five
format-only issues were corrected with identical before/after AST and their
owning checks passed. The final frontend typecheck also passed.

The later `gml-artwork-final-fc9f194fc45d` process-loss check stopped at a PID
identity assertion after a committed claim. Its Windows launch handle and the
actual interpreter reported different PIDs; this failure is retained and is not
process-restart acceptance. The corrected helper owns the actual interpreter
through a native Windows handle and retains launcher/interpreter identities.
A targeted continuation first stopped before claiming because its synthetic
password-safety observation had expired; session and image permission remained
valid. Normal mocked revalidation refreshed only that safety observation,
preserving the recorded password-reset value, old request and complete session.
The subsequent actual-client proof passed: one committed Web claim survived
forced interpreter termination (exit73); a fresh process (exit0) read unknown
and refused another Web claim, while unused PDF remained available. The complete
post-preparation snapshot preserved all other rows, reports, counts and fees.
Evidence is retained under the same batch in
`targeted-process-recheck/safety-rechecked-process`; no historical bootstrap was
repeated and no consumed claim was reset. This is actual image-client process
loss, not a whole-BFF-worker/container restart. The stopped container and failed
receipts remain, and its exact empty labelled network was removed.

October23 read-only Actions inspection found3,318 repository workflow minutes
and568 job runs for the current month; that is usage, not a readback of remaining
paid/free allowance. Recent complete runs871/872 took24m23s/21m20s; the latest
document-only873 took14s. This batch retains one coherent main delivery and the
existing full CI/checksPass gates; no workflow or paid-budget change is proposed.

## October12 diagnosis and scope

The two highlighted report areas inherited the general paragraph maximum of78ch.
The download explanation occupied568px of a684px identity column; the language
and supplement notes occupied693px of a1244px reader at the observed desktop
width. A scoped `gml-report-note` now uses its containing width and natural,
pretty wrapping. Long-form report paragraphs retain78ch. No text, stored
timestamp, PDF, translation or research content changes.

Celeste's October12 completed research was opened through product-status recovery.
The saved header always selected saved-only artwork, bypassing the first Web
acquisition even though the normal new-report header would have attempted it.
The11:11:28-29Z diagnostic returned404/image_not_saved/cache_load, not a missing
IGDB identity. Read-only database observations found web_claimed=false, web_bytes=0,
pdf_claimed=true and572422 PDF image bytes. Its native PDF visibly had artwork.
The original admission ran11:19:17-12:19:17Z. These are dated observations,
not a new permission, renewed claim or proof that the existing Web image is fixed.

## Implementation boundaries

The actual same-tab, primary/keyboard Open saved report link prepares one
memory-only intent after an authenticated product result confirms completed or
partial research with both extraction and synthesis complete. The exact report
header may consume it once, after the normal account lease, scheduler and epoch
checks. The existing presentation-attempt ledger prevents duplicate dispatch
under StrictMode, remount, repeated opening and uncertain responses.

The server still owns exact report/original/owner/permission binding and the
original finite unused Web claim. The client creates no claim, bypass, renewal,
new lease or additional image budget. Translation-only, strategy-only,
unobserved, running and failed results cannot prepare acquisition. Modified/new-tab
clicks do not transfer the intent. It is not placed in URL, history or the opaque
request journal; identity invalidation clears it.

Ordinary Library/report opens and image retries remain saved-only. A failed
initial response never initiates another acquisition, even on double click.
Compact thumbnails cannot consume the hero intent. Research, model calls, fees,
execution slots, report contents and custody are unchanged. No backend, schema,
migration, production configuration or supplier permission is added.

This repairs the path for a recovered new result while its original acquisition
is still permitted. It does not backfill every old saved report. Existing Celeste
Web artwork was NOT restored during this local verification; any later restoration
must be separately observed through an authorized path. The PDF and readable
saved report remain available.

## Local regression and retained failure

The dependency-security-repair worktree on codex/competition-product-integration
was reconciled with actual pushed main f4fb8982550af6da767af70fd3d7850bb2491deb.
Its existing Setup, worktree Python authority and sibling dependencies were
verified; no dependency install or environment repair ran. Existing B drafts
remain outside the slice.

Focused frontend checks passed:

- `npm test -- --run src/recoveredReportArtwork.test.tsx src/researchProductRequests.test.ts src/ResearchProductRecovery.test.tsx src/savedImageRecovery.test.tsx src/privatePresentation.test.tsx`:73 tests in5 files.
- `npm test -- --run src/reportLanguageVersions.test.ts src/ReportLanguagePanel.test.tsx src/JointReportWorkspace.test.tsx src/JointReportGuidance.test.tsx`:36 tests in4 files.
- Final `npm run typecheck`: passed, including the changed shared fixture helper.
- Scoped complete diffs, UTF-8/no-BOM/LF checks and `git diff --check` form the material review.

The first focused run failed3 new integration cases: the synthetic image expiry
header contained milliseconds, rejected by the existing whole-second transport
validator. Correcting only that fixture header made the same selection pass.
No production validator, assertion, worker, isolation, timeout or retry was relaxed.

Complete offline backend, frontend/extension, both typing targets, build and
guarded CLI gates are NOT RERUN locally: actual material CI owns them. No new
task-PostgreSQL or native PDF download gate ran because their implementations and
contracts are unchanged. Earlier SC30 and native PDF proofs keep their original
scope. No real generation or model call was made for this repair.

## Native Chrome acceptance

The user independently confirmed100% then200% in the same Chrome
GML report repair tab on127.0.0.1:19785. The existing stable-loading fixture gained
an explicit recoveryArtwork review mode; synthetic transports prohibit external
fetch and allow only one synthetic initial hero claim. All acceptance here is
offline synthetic evidence, not a production Celeste restoration.

At100%, page inner/client/scroll widths were1536/1521/1521. The download note
used684px; language/supplement notes used1180px of the1244px padded reader.
English, Simplified and Traditional Chinese showed natural wrapping without
clipping or overlap. Keyboard focus had a visible2.4px outline.

At200%, inner/client/scroll widths were768/760/760. The download note used377px
and lower notes653px; all three languages reflowed without horizontal overflow.
Keyboard focus remained visible (2.8px); light and dark appearances were checked.

Responsive override measurements were independently read as320/390/640 CSSpx:
client=scroll312/382/632 respectively. Nine language/width combinations passed;
notes used242/312/543px and wrapped naturally. An initial override probe produced
160 actual CSSpx under200%; it was corrected using measured scale and is not
counted as320px or an alternative to real200%. Temporary viewport overrides
were reset afterward.

The real synthetic UI workflow searched, selected and submitted once, recovered
a completed product through a failed response, and opened its saved result using
keyboard Enter. Exactly one initialHero decoded1200x675. Reopening used savedHero.
A simulated image-read failure left report/PDF controls readable; keyboard Retry
read saved bytes and returned focus to the image group. Before identity switching,
the trace contained one initialHero, four savedHero and one productPost.
Hard identity switching cleared the private image/report and recovery state.
Final console warning/error inspection was empty.

## Native PNG evidence

Temporary local evidence directory: `gml-report-repair-pRrXGh` in the Windows
temporary folder. Captures used Chrome's native PNG output; each signature,
IHDR dimensions and SHA-256 was checked. Synthetic image assets are marked by
the fixture; none is presented as Celeste's actual image.

| File | Dimensions | SHA-256 |
| --- | --- | --- |
| cn-desktop.png | 1920x799 | 81d4fce21192d46996de914d78dde2d4e3f73c23e57c5e736477850347448bc2 |
| en-desktop.png | 1920x799 | b5938fcfa8bdd561b233c32e149b9b85bc7e60e4136383b1600107263f500bd7 |
| tw-desktop-notes.png | 1920x799 | 1effe0b1f5f05cd2e0b577092042007483193da9d368754219354e4d525ae34c |
| recovered-artwork-desktop.png | 1920x799 | d645341caae29b9c50f9490056fab0fc1521123b872171468242a2c5a470da14 |
| cn-200-notes.png | 1920x799 | df91a35036525e8f9c180bcc21e0b76eab285b123c0efd8402d32296a3f9e3d2 |
| en-200-header.png | 1920x799 | 8498b995f98a1947d23959238faf637f3a518d052f8fc1aea9c248a0346fb797 |
| tw-200-notes.png | 1920x799 | 2702978026cc71724b27ed68bc5b457d7dca8d433dfd9188253f3fbaf50d9be1 |
| tw-200-dark.png | 1920x799 | ec34b980b81181002a66fdceab88503143d1a8feab767ed1d575e5858ce57839 |
| tw-reflow-320.png | 640x1700 | 5781cf02b6d4650515441427a82aa779c2465b6d9f0ccb6995e93d963ef2661e |
| tw-reflow-390.png | 780x1700 | cb6b9652ad67b0ea62409446264da3b14161da7f3f3e1ad84b1dceb1373c2b29 |
| tw-reflow-640.png | 1280x1700 | 0f67ef8fb6cfb73d41659f7fb9597bcfe33a86be1a1915f94e42fb00ce8b72d8 |

## Documentation and delivery ownership

The workflow guide and saved-image recovery record describe the precise changed
route. AGENTS, README, architecture/positioning compatibility entries and their
maintained guides, the walkthrough route and relocated legacy sample were
reviewed without unrelated edits: product positioning, backend, providers,
report schema and PDF ownership are unchanged. The handoff and one ledger entry
own delivery status; no PR, tag or Release is required.

SC30/r1bc0061/gml-security-v30-bound-completion, V3 sessions, two execution slots,
daily policy, USD7 service, public-registration closure and independent custody
constraints remain. Existing-origin check-gated auto-deployment is the normal
delivery path. No failed production window is reopened. The overall Goal and
unfinished B integration remain active after this bounded repair.

## October12 authorized Celeste replacement

After the old image window expired, the user explicitly approved one replacement
research and deletion of the old report. The bounded follow-up opened at
12:29:15.942Z with a12:59:15.942Z deadline and closed at12:37:46.594Z. It used
the existing main account on the Live2859c59d application with unchanged SC30,
configuration, provider permissions and budgets. No later call is authorized by
this receipt. The known recovered-result omission is fixed; this does not promise
that future supplier, network or permission failures can never prevent artwork.

Celeste was freshly matched to IGDB26226; all six source identities matched and
the preparation image decoded1920x1080. One English research was submitted at
12:30:15.391Z, with no additional language, retry or second research. It produced
report-c744115d4a86, generated12:30:50Z and saved12:31:20Z; the saved English
revision is108f3c96-17fb-4fd5-a226-6cc817b9fdaf. The result has14 sections and
partial coverage, not a claim of complete evidence across all providers.

The normal new-result image response returned200 and decoded1920x1080. A Library
reopen independently returned200 for the saved report, strategy, English version,
saved hero and saved thumbnail. The reader visibly displayed the Celeste artwork;
the Library showed the new cover. This live run exercised the normal new-result
path. The recovered-result branch's one-attempt proof remains the earlier
synthetic test, not a falsely claimed live reproduction.

The old report report-5ae5adfb1cd0 remained available until the new saved read
passed. Its exact title, ID and07:07:50 GMT-4 saved time were presented in the
product's irreversible-deletion dialog. The user then confirmed deletion at
action time. One normal UI deletion succeeded; an independent Library refresh
showed exactly two reports: new Celeste and unchanged Resident Evil Requiem
report-a0a2779e9f76. The old report was removed, not restored or overwritten.
Existing downloads and independent backups were not deleted; fee/audit/deletion
records retain their existing custody rules.

No new PDF export, quota adjustment, manual settlement, event acknowledgement,
database write outside normal product operations, migration or configuration
change was made. The admin UI was readable but exposes incident records rather
than this successful request's full fee ledger. A bounded Render search by the
new report ID found no matching log. Exact incremental fees and slot-ledger
values were NOT independently re-read in this follow-up, and no zero-cost,
settled-fee or zero-slot claim is made. Earlier fee observations keep their dates
and scope. Complete business suites were not rerun for this receipt-only change;
the preceding material CI remains its runtime verification owner.

Native Chrome PNG evidence is retained in the same temporary directory above:
new-celeste-saved.png,1920x799, SHA256
86c93da5119b15f9167d7ef9c94e706bb2244c492795990ecbea6cb6871b2899;
celeste-replacement-library.png,1920x799, SHA256
20e4e760c720c23085d1db623d056938d1dc89da5130446fadfefcd0ec5004ef.
The first saved-reader capture still painted the preceding Library transition;
it was rejected and replaced after a fresh visible-page check. Final PNG
signature, dimensions, chunk boundaries and IEND were verified. No new layout
or zoom change was made; earlier100%/200% acceptance is not relabeled as a new run.
