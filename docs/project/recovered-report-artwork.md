# Recovered report artwork and short notes

Status: October12, 2026 implementation and bounded verification record.
Current Git/CI/deployment status is in [the handoff](../../PROJECT_HANDOFF.md).
This record supersedes only the newly found recovered-result Web-image omission
and the three short-note width rules; prior failures and independent acceptance
remain. The unfinished B integration is excluded.

## Diagnosis and scope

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
