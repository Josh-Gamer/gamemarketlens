# Reader-facing research PDF projection — Phase 6G / R4–R6

Role: implementation and dated acceptance record for Web/PDF reading. The latest
reader hierarchy is described below; September/October original-file evidence
remains historical and does not substitute for current acceptance.

## November 22 saved-report appendix

In B’s 47-page Hollow Knight export, the claim index repeated the chapter for
each row, supplier metadata followed the quoted text, and the last two lines
of image rights occupied page 47. The linked v41 appendix groups claims by
chapter and puts the claim, fact and source references on one row. A direct
chapter citation, a translation original and evidence used by the analysis
keep their own entries. Other records are listed by source with access to
full saved Evidence. Exact provider fields remain in Evidence and the
standalone edition. The licence appears with image status and each asset
retains its source, use basis and hashes.

The English synthetic edition had 23 pages and ended with a complete image
attribution. Both Chinese synthetic editions had 19 pages. Their indexes and
evidence transitions were checked visually, including clickable destinations.
The real 47-page PDF supplied the reproduction. A fresh export of that same
saved report is needed to verify its new pagination.

## November 22 cited analysis in a chapter with no base observations

The primary account's saved November 4 Celeste PDF (v39, pages 24–25) described
three comparison games with seven supporting citations. Directly below those
comparisons, the base report's stock note said the entire chapter lacked evidence.
The Web reader and PDF v40 now qualify that note when a saved finding in the same
chapter has supporting references and the base chapter has no claims. Other
limitations keep their own wording. The original note remains available in Evidence.

Offline English, Simplified Chinese and Traditional Chinese samples show the
cited finding and its reference beside the qualified status. The Chrome reading
check covered the contents, keyboard travel to the source and back, and notes at
320, 390 and 640 CSS pixels in light and dark themes. All three rendered PDFs
showed the chapter note above the footer on page 8. The saved production v39
file supplied the reproduction. The three v40 files used fictional evidence.

## October 16 reader hierarchy and PDF v26

Scope: a coordinated Web/PDF reading pass on the saved report, with no new
research, source collection, schema, policy or account changes. Baseline pushed
main: d05ab341ab7ab88b82f284fc1a6dee72cc617ac8. The separate C drafts are excluded.

- Executive summaries lead with key findings, applicable conditions, priority
  and interpretation limits, then link to the owning analysis chapters. Original
  supporting observations remain reachable. Reports without strategic summary
  findings retain their original summary path.
- Detailed chapters separate analysis, labelled supporting/contrasting evidence
  and limits. Numbered citations open the same immutable evidence IDs. AI review
  notes are explicitly identified and placed in Web disclosures/PDF appendices,
  with return links, instead of competing with conclusions in every paragraph.
- Retained competitor profiles expose platform, genre and game-mode facts.
  Source-description matrices and selection reasons remain inspectable details.
  The synthesis prompt requires concrete target-relative similarities,
  differences, relevance and unknowns; it does not invent commercial competition.
  Improved live synthesis quality remains to be evaluated in the next approved
  normal-flow sample. Existing saved analyses are not rewritten.
- Price plots show measured zero-based values and UTC dates, with dots and
  connecting lines broken at missing observations. No interpolation, endpoint
  extension or availability claim is added. Exact observations remain available.
- Known retained critic aggregates display two decimals; original precision is
  preserved in evidence. Arbitrary numbers, IDs, prices and URLs are not rounded.
  Mixed-script PDF paragraphs retain one measured font. Line breaks use nearby
  CJK boundaries and keep closing punctuation with its preceding text.

Local verification: the eight-file publication/projection/BFF regression
passed; the six affected files passed again after closing a cover-number
formatting gap. Frontend affected-reader checks passed (66 cases); after the final
reader disclosure change, both owning files passed again (30 cases). The current
47-file strict typing check, affected Ruff/format checks and production frontend
build passed. Two additional PDF regressions confirm that reports with no
strategy or no selected strategic takeaways retain the original summary. Their
focused run passed. A further regression verifies two-decimal formatting on the
cover, analysis and AI notes without changing the retained wording. Final scoped
three-file typing and Ruff/format checks passed after line-length corrections.
The existing large-bundle warning remains. Material commit e23bbb1 was pushed
on October 16. Actual CI835 passed Ruff and complete typing, then reported
6 failed, 14632 passed and 2 skipped backend cases: five parameterized PDF
boundary cases still expected v25, and the prompt-integrity test retained the
previous synthesis digest. The correction updates those two exact expected
values; custody/session/cancellation assertions and prompt hash enforcement
remain intact. Both affected files pass locally (119 cases), with Ruff/format.
Frontend/extension steps were not reached in CI835. Commit 7a1d0fd corrected
those assertions. Its backend-only CI836 was cancelled in favor of one existing
full workflow dispatch, CI837, to cover the frontend gate not yet reached.
CI837 passed 14638 backend cases (2 skipped), complete typing, canonical CLI and
frontend typing. Frontend reported 6 failed / 1616 passed: the saved-reader test
still expected the now-collapsed source-description matrix to be immediately
visible. The correction checks its initial collapsed state, clicks its localized
disclosure, then retains the visible figure/table and exact export assertions.
All 17 owning-file cases and frontend typing pass locally. Runtime bytes and
browser/PDF evidence are unchanged. Corrected commit
7d07ef5d8af29906e2626a9fe65d23f8ab0e147f passed
[complete CI838](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38872026036)
at08:29:30Z: 14,638 backend tests (two skipped), 1,622 frontend tests,
162 extension tests, Linux/win32 typing, builds, static gates and offline CLI.
Original Render service srv-daj0dkm7bikc73aac6g0 automatically deployed that exact
commit as dep-db8u0rbbc2fs738sro2g, observed Live around08:33Z with readiness204.
The [subsequent A/B configuration window](competition-product-integration.md#formal-ab-activation-handoff--october-16-2026)
is a separate adopted change with final normal-flow confirmation still pending.

Retained failures: an initial new frontend test used a fixture without a
recommendation; it now uses the recommendation fixture. Three old PDF assertions
expected a source-description matrix in the chapter and now verify its exact
appendix destination. Display assertions were updated from one to two decimals.
A new wrap test's guessed character count was replaced by the intended complete
mixed-language phrase assertion. Strict typing found a reused loop variable and
string unpacking; both were corrected. Focused typing also required the existing
unit/integration helper search paths. None of these failures is counted as a pass.

Browser evidence: the user confirmed actual Chrome 100% on the local review tab.
The authorized saved Simplified Chinese Hollow Knight report and synthetic
English/Simplified/Traditional samples were inspected. Summary-to-detail,
numbered evidence/return focus and keyboard disclosures passed. Independent
320/390/640 CSS-pixel reflow passed without page overflow; a dark-theme profile
label contrast defect was corrected and independently read back on the final
dark-theme card. The user then set and explicitly confirmed actual Chrome 200%
on the same local tab/origin. Under that state, saved-report summary, critic
metrics, price axes, competitor profiles, numbered evidence/return focus and
keyboard disclosures passed; synthetic English/Simplified/Traditional summaries
and the gap-aware chart remained readable without page overflow (760 CSS px).
No console errors were observed. The first cross-navigation network cursor was
truncated; a fresh cursor around the fixture-controlled reopen was complete
and contained no network requests or failures. Fixture request counters confirmed
the saved strategy read. This does not establish hosted-network acceptance.

The local saved-report PDF is derived from the exact canonical digest and keeps
all source/claim/fact/review material; no private input is committed. Its final
58 pages were inspected as rendered contact sheets, with summary, critic,
comparison and price pages enlarged. No clipped content, missing glyph or overlap
was observed in that review. The 781605-byte local PDF has SHA-256
68a6da600a8d2993266f09305b50232390bf38cd28855d8d3cefbaed7396a1e7.
The final numeric-formatting correction produces identical bytes for this saved
sample at the same export time, so its visual evidence remains applicable. The
first comparison used the Python-object validator for JSON input and failed
before rendering; the corrected JSON validation and digest comparison passed.
This is a local exact-saved-data export, not a new hosted download or native
Acrobat interaction. Corrected CI/deployment passed as recorded above. The earlier
v25 default-Downloads evidence and native Save As/completion-event omissions
remain owned by the A/B integration record. The intermittent login-domain SSL
failure later reached a successful protected read, but its root cause is still
unknown; this presentation batch does not claim an authentication repair.

## Historical reader slices

September29 v6 acceptance is retained; v7 real-original structural/page review
passed October1 and the author accepted the exact-file reader check with
"I think there is no problem." The requested later web ChatGPT review remains
unobserved. Dates below are not refreshed production evidence.

## Authority and scope

Native fetch/FETCH_HEAD/HEAD/local main/origin/main/direct remote and GitHub
agreed at 81c65b4a02bb14b8b81ae2165252a7d4313c526e, tree
7bcf57f62772e9542db999a43fd0c835e8e58fc8, parent
2aa14416715b75512e49c10359405ef7e8bf6ed0. The assigned clean detached worktree
created local codex/r4-r6-reader-pdf. No remote feature, PR, tag or Release is
selected. Direct delivery remains gated by all required acceptance, fresh
authority reconciliation and actual material CI; none is inferred from an
older successful deployment.

Approved changes are the saved-joint reader projection, the affected Web
summary blocks, corresponding regressions/necessary existing verifier repairs,
and all evidenced current-document residuals. No research schema, canonical
integrity, source use, production configuration, credentials or live data/model/
image authority changes. The current physical r6sc0028, frozen gml-security-v1
and separately admitted visual catalog remain independent of a business SHA.

## Exact presentation supersession

The v6 projection supersedes only the old PDF requirement that every raw
claim.statement must occur verbatim in the main reading body. A validated
structured observation may become readable typed prose. It does not supersede
canonical claim/fact equality, typed-original/Markdown consistency, IDs,
classification, provenance, limitations or original byte/hash custody.

Strict JointReportExport validation still precedes projection. No brace/prefix
heuristic, arbitrary JSON parsing, new summary model, changed research conclusion
or invented evidence is introduced. Unsupported typed mappings show a limited
reader message with the existing IDs/locator and canonical/Evidence route.
Malformed or contradictory originals still fail closed. Natural prose containing
braces stays natural prose.

| Canonical owner | Reading projection | Exact location and mapping |
| --- | --- | --- |
| Ordinary observation/derived fact | Original natural-language text with original classification and player strata | Fact appendix; complete canonical claim index |
| OpenCritic entry | Outlet, full eligible excerpt, original score/format, normalized display, date, platforms, language and attribution limit | Typed fields, original URL and conversion-factor metadata in fact appendix; claim/fact/source links |
| Retained critic without eligible fact | Source metadata and explicit no-eligible-excerpt label, no invented claim/fact | Existing source link and exact retained metadata |
| OpenCritic aggregate | One-decimal display and unknown denominator/mixed-platform qualifications | Original exact metric fact; all metric claim mappings |
| ITAD offer | Dated shop/US/USD/Windows terms, two-decimal money, regular/cut/voucher/DRM/platform/time/expiry | Exact amounts and amountInt with unspecified scale, IDs/names/URL in fact appendix; quote claim/fact/source links |
| Agent opinion | Original prefix/text/classification and original selected fact set, once in its media chapter | Complete original claim index and selected fact links |
| Unselected evidence | Explicit retained/evidence-only status | Every original fact/source remains reachable, not promoted to a selected claim |

The original score format supplies the denominator label. score_base is a
conversion factor; a five-point score4 with factor20 is never described as4/20.
Metrics round only for display to one decimal, money to two; no score or discount
is recalculated. Missing values remain unknown. Fourteen chapter order/status/
limitations remain. Platform names are only source-listed, without asserting
independently verified release availability.

The claim index uses canonical order independent of consolidated body blocks.
Each claim retains its full ID/classification/chapter/fact/source mapping and
a chapter destination. Publication validation rejects dangling/colliding IDs,
broken claim/fact/source mappings and unknown block references. The renderer
requires every citation/chapter destination before saving. Complete text,
PDF byte/page/resource limits, font integrity and authorization fences remain.

Template: gamemarketlens-joint-a4-v6. Fonts/brand version remain unchanged.
Web changes are limited to ordinary claim/summary prose in JointReportResult
and the typed JointReaderClaim helper plus English/Chinese interface copy.
Structured JointCritic/JointPrices and the raw Evidence/JSON/Markdown owners
remain separate.

## Verification plan and observations

Local owners: publication model/reader/renderer, affected JointReportResult and
translations; focused publication/projection/BFF tests, reader/price/guidance
frontend tests, affected strict typing, actual isolated renderer, synthetic
task-PG and normal protected browser entry. Actual material CI owns complete
backend, Linux/win32 src/tests typing, applicable full frontend/extension suites,
builds and two formal offline CLI paths. No local complete-suite pass is claimed.

| Gate | September29 observation |
| --- | --- |
| Managed environment | Current worktree editable interpreter/import preflight and Setup/sibling dependencies passed; no manual installation or repair |
| Formatting/lint | Final Ruff check and format check passed for all11 changed Python files; initial line-wrap errors were corrected literally |
| Frontend typing/build | App TypeScript noEmit and canonical tsc-b/protected Vite build passed; existing977.60kB chunk warning retained |
| Backend focused | Initial41 cases:38 passed/3 failed. Same-original correction passed the3 affected cases; final pagination/BFF run32 passed. Resource/joint subset12 passed; final metadata-helper/pagination subset3 passed. Overlapping subsets are not added into a full-suite count |
| PDF failures and corrections | The first fixture generated a second canonical with different IDs; prepared/render now share the original bytes. Real first-version review later found Product positioning title on page4 and its first paragraph on page5. Final heading reserve230 and a boundary regression keep both on page5; all29 revised pages and all147 final synthetic pages were rechecked |
| Reader semantics | Five-point4/factor20, long metrics, exact money, no-fact entry, original opinion once with the original selected fact set, natural braces, invalid original rejection and closed references passed |
| Focused mypy | Earlier source-only subsets passed, then the affected-test run failed on duplicate qualified/unqualified integration-module identification; three test roots/diagnostic/explicit-module attempts did not resolve it. Moving the existing conditional metadata helper imports to the module's existing TYPE_CHECKING/runtime branches resolved it. Final strict affected production/test/helper subset7 passed; no ignore or relaxed typing |
| Frontend regressions | JointReaderClaim, PricePresentation and JointReportGuidance:3 files/8 tests passed with zero residual Vitest preflight; workers/isolation/retries unchanged |
| Task-PG first attempt |12 gates passed, then Joint use permission unavailable before PDF. Read-only task DB at07:02:32Z proved the synthetic use expired at06:00:00Z; no production DB was involved |
| Task-PG later attempts | Host-clock correction passed42 gates and emitted26 pages. A later run stopped after12 gates with manifest unavailable; cause remains unknown. Paired host/DB observation differed by0.006181s, not proof of causation. Both callers now use task-database clock; a pre-final run passed42 with25 pages |
| Task-PG final | After the final pagination/import corrections, fresh PG18.6 container gmi-r5-absence-e3dc5371380e passed42 gates, including actual_PG_BFF_PDF_post_render_required_observation_originals_cost_unchanged, and emitted27 pages. Its initial readiness probe saw startup/no response, then readiness succeeded. Exact task containers stopped/removed |
| Synthetic PDFs/Poppler | All6 final PDFs,147 pages, rendered as verified PNGs and visually inspected page by page. No overlap, clipping, missing glyph or stranded heading found. Earlier141-page acceptance identifies earlier bytes only |
| Real original conversion | Authorized exact four files matched expected lengths/hashes before/after. Strict JSON and separate Markdown bytes agreed. New private no-image r2:29 pages; all36 claims/46 facts/6 sources, original opinion once,300 internal link annotations; destinations validated;18 outlines verified |
| Browser | Normal protected synthetic entry, keyboard report opening, focus return after Evidence/Escape,320/390/640 CSS-pixel reflow, English/Chinese and light/dark samples passed. Raw Evidence retained full precision and mappings |
| Native download | Final normal-button Chrome PDF POST200 produced a new Known Folder download matching BFF bytes/hash. Final logout POST200 observed; tab closed during Checking session, so no new final Signed out UI claim. Earlier same-frontend sign-out UI acceptance remains separate. Synthetic bridge is not real-account/TLS acceptance |
| Native PDF reader | Browser file:// policy denial retained. Author explicitly confirmed final r2 pagination and TOC→chapter, Cxx→Claim index, Fxx→fact appendix jumps, after separate first-version acceptance. Native requirement met by that version-bound human confirmation; no agent-controlled Acrobat PDF observation claimed |
| Zoom/other surfaces | Bounded prose/helper change does not alter Web layout/fonts/density or trigger mandatory new real200%. Real200% remains NOT VERIFIED, never inferred from640 CSS pixels. Native Save As, second reader, new screen-reader and hosted extension Send acceptance were not run |
| Material CI/deployment | Complete backend, Linux/win32 typing, applicable full frontend/extension/build and two formal offline CLI paths are actual material CI owners, not local complete-suite claims. See handoff/ledger for resulting CI/Git evidence. Production deployment is NOT OBSERVED |

Initial material a94bcb3 was pushed by native FF/main-only. Actual CI36548451808/
job109340444210 passed729-file Ruff and both565-file strict typing targets, then
failed with9501 backend passes/one failure/two skips. The old price regression
selected blocks by an obsolete Offer: prefix and expected the previous appendix
sentence. The scoped correction selects exact offer fact references and checks
two shop blocks, country/observation labels, rounded money, full supplier precision,
amountInt fields and unchanged canonical bytes. Focused price/reader tests15,
Ruff and one-file strict typing passed. Two overlength test lines were wrapped;
an initial one-file mypy command omitted src from its explicit search roots and
reported167 import/Any errors before the corrected command passed. No ignore,
assertion weakening, runtime/PDF change or new rendering was needed. The failed
run's downstream CLI/frontend/extension/build steps were SKIPPED, not passed.
Corrected actual CI owns those remaining gates; existing workflow_dispatch selects
the full baseline when the test-only push itself selects backend-only acceptance.

Earlier pre-write preparations (UTF-8 transport/count/postcondition mismatches)
wrote nothing; corrected literal edits passed immediate byte readback and diff.
An incorrect host command cwd failed before task-PG launch and was corrected
to the exact owned interpreter. Initial wrong-language browser locator was
corrected from observed UI. A CDP capture included the outer app instead of the
page; it is excluded from evidence and removed from the task temp output.
Clipped captures are also excluded; the final native640 PNG used explicit
observed page coordinates and verified PNG bytes/dimensions/hash. No assertion,
guard, timeout, worker, retry, dependency or production contract was weakened.

Final synthetic resource observations: four isolated runs1.0794–1.195s,
maximum child peak102174720 bytes and parent increment847872 bytes, within the
unchanged limits. Real r2 took1.1448s, child93929472 bytes and parent increment
491520 bytes. These Windows observations are not a Linux performance SLA.
Final strict typing passed seven affected production/test/helper files after
the conditional-import correction. Earlier failed diagnostics remain retained.

## Final synthetic artifacts

The task-owned external temp directory is named
gml-reader-pdf-1d325535e9304d27a7288c6a3109dc86. Only invented data/artwork are
included. The table identifies final bytes after the pagination correction;
earlier outputs remain diagnostic history and are not final acceptance.

| Path relative to task temp | Pages | Bytes | SHA256 |
| --- | ---: | ---: | --- |
| final-pdfs-r2/rich-artwork.pdf |25|347206|c9a56be18881eb1e6b3ae9f3fc2196b3b97e2107630b72cd1249e582d7390bf8|
| final-pdfs-r2/partial-cover.pdf |20|253792|32e7b47e2da66142d64ebe7b41c37ccf1d116f6b60bd27b6b3e9140d81683c15|
| final-pdfs-r2/bilingual-no-image.pdf |25|279019|59939acf7327e06f7147271b9a066541012b224b3ddb9d4e5581bbaad8ff2476|
| final-pdfs-r2/reader-boundaries.pdf |25|279091|a41682ce57f755299acea771bf9d2c56d7afc94dcfdd00f864e60e8b859b83cd|
| task-pg-r2/c17/GameMarketLens-task-pg-synthetic.pdf |27|301409|da816a4eb385786bd9fb189955827ffce4fad831baa330a76bf4453e3433db85|
| browser-r2/expected-download.pdf |25|279025|053901e0f263d8398ff7dc1f817438ad9224268fc82f80de2ada128100a7ce13|

qa-r2/manifest.json retains PDF/page dimensions and hashes; all147 PNGs passed
signature/IHDR/dimension/decoder verification and were visually inspected in
four-page contact sheets. Exact original metrics and money remain readable in
the appendix. Task-PG opinion occurs once with its four selected facts; the
canonical claim index retains41 or46 claims in the applicable fixture.
Earlier qa-final141-page outputs remain diagnostic history, not these final bytes.

final-pdfs-r2/measurements.json retains isolated resource measurements.
task-pg-r2/gates.json retains42 actual task-database gates.
browser-r2/http-evidence.json and native-download-proof.json retain BFF and new
Known Folder evidence. The synthetic filename GameMarketLens-report-23a69132fdaa
(8).pdf was created09:01:16.4492848Z,279025 bytes with the matching053901e0 hash
above. Windows Downloads Known Folder was resolved before the exact new-file
check; earlier synthetic downloads were not overwritten.

browser/evidence-640-calibrated.png is native PNG640x900,82264 bytes,
SHA25660bbac138c269e2f013eee1e1b9974ed3900d206f2d707a7c4fa6f5fe6637367.
It is measured640 CSS-pixel content, not real200% evidence. The earlier duplicate
module diagnostic and narrower source-only typing success remain historical;
final seven-file typing was verified separately after the import correction.
Synthetic task-local outputs contain no real canonical inputs or private pages.

## Private inputs, outputs and custody

The author supplied the outside-Git private output directory and then authorized
checking the named download directory for the exact old inputs. A nonrecursive,
exact-report-filename check found all four; no unrelated private file was read.
Observed input lengths/hashes before and after conversion:

- JSON165526 bytes:6ce89de67ab933bd1105fe5ce16363a4b75aace4dc96db1aa14061a409e0a07f.
- Markdown32466 bytes:69a3f6bbb9b38761c6f8b019ba7b3608413a3b73675aeb5d3df292f18ab7494e.
- Old PDF(2),28 pages/718241 bytes:f6b0ba991d004cd7ae34c77e40edde2a5a1c4c6756cb3ceca8bd64c9403af621.
- Old PDF(3),28 pages/718202 bytes:2a473dcb1d986bfcf09cc79d875462a23101c38631bb2fd97a88179fe484470d.

All four exactly matched the supplied identities and remained unchanged. Strict
JointReportExport validation and the separate Markdown byte equality passed.
Original root report-39872cccfe7c retains generated_at
2026-09-26T09:53:20.923012+00:00. No image was extracted or readmitted.
Network/model guards accompanied the isolated no-image conversion: zero real
provider/model/image requests. Output directory was verified outside every
native Git worktree. Private contents, full paths, page images and receipts stay
outside Git/fixtures/CI/public samples; this record retains only identity metadata.

Final file GameMarketLens-report-39872cccfe7c-reader-v6-no-images-20260929-r2.pdf
is29 pages/360243 bytes, SHA256
604de85a8be47be337140539fff8a73381917931e4cd9275329d86227a44e065.
Exported2026-09-29T08:51:09.714429Z with template
gamemarketlens-joint-a4-v6 and unchanged brand/font versions. All36 saved claims,
46 retained facts and6 sources, original opinion once,300 internal link annotations;
destinations validated, and18 outlines checked; embedded images=0. All29 rendered pages were
visually inspected. Product positioning heading and first paragraph share page5.

The first29-page rendition (360387 bytes, SHA256
6f5ce10b46085646911682b31e4d07e74bdee8e2271c8125f10c423cda5399b0) was accepted by
the author for reading/three native jumps, but the agent's first16-page review
found the page4/5 orphan. It is superseded only as the final rendition.
The author then separately confirmed final r2 pagination and all three native
jump types. Version-bound private receipts preserve both confirmations.
This is author reading/layout and native-link acceptance, not nondeveloper
Gate2 value acceptance, general product acceptance or Release qualification.

The existing deadline remains October2T16:00:00Z or an earlier applicable limit;
a rendition/copy does not renew it. The exact c53071bf cache was independently
observed closed/both payloads NULL/zero bytes September29T04:40:24.963153Z under
its separate approval. Configuration/claims/deadline were unchanged and selector
removed. This slice does not change that production state, delete downloads/
WAL/backups, or settle independent unknown retained objects.

Deadline classification at the retained07:20:55Z checkpoint and final
September29 review is unchanged: Reviews/four September25 backup deadlines,
finite R5 September26 evidence, ITAD September27 receipts and September28
registration receipts are elapsed. Elapsed means disposition remains scoped;
it is not new deletion proof. GPT-6/old OC/new absent-observation mail receipts
retain September30T16:00:00Z; joint originals/new no-image rendition/visual
closure receipts retain October2T16:00:00Z or an earlier original limit; the
latest zero-allowance test identity retains October3T16:00:00Z. No retention was
extended or private object disposed. Earlier task-start wall time is not
reconstructed from these later checkpoints.

Independent unknown Reviews receipts, baseline.json/final-files.json and the
two distinct Neon operation groups remain unknown. Closed condition C is not
reopened. D1–D4 are not restored; security records, audit/cost ledgers and service
keys retain their distinct long-term contracts. All five image admissions stay
closed under their recorded evidence; no selector or private cache was read,
reopened or changed here.

## Current-document review

The review covered the current AGENTS and applicable contributor modules,
PROJECT_HANDOFF/PROJECT_PHASE_CONTEXT, root/backend/frontend/extension READMEs,
docs/product/project/contracts navigation and relevant architecture/operations
guides, runtime/source/responsibility/custody owners, and recent PDF/interface/
retirement/security/cache records. Historical detail was followed only where a
current claim depended on it; this is not an exhaustive archive rewrite.

Classification: A=current fact conflicts with later evidence; B=outdated active
next step; C=dated history; D=independent normative duty; E=unresolved observation.
The following are semantic dispositions, not just phrase-search matches.

| Residual group / location | Evidence owner and classification | Actual correction or retention reason |
| --- | --- | --- |
| [Source support, adopted image permission](../product/source-support.md) still described c53071bf as active until October2 | [Exact cleanup](saved-visual-cache-cleanup.md), A | Replaced only active-cache status with dated04:40:24.963153Z closed/both-NULL/zero bytes and selector removal; original deadline, claims, downloads/WAL/backups retained |
| [Responsibilities R5/Identity](responsibilities.md) conflated configured lifetime, actual issuance and long-use acceptance | [Entitlement/token record](r5-post-trial-entitlement-and-token-lifetime.md), A/E | States actual86400 issuance, not a full-day reuse test or current cumulative-usage read;24 token/3000 GET retained; inquiry and real A ZIP remain paused duties |
| [Responsibilities R4/Sources](responsibilities.md) needed a bounded saved joint/visual description | [Joint root](joint-live-acceptance.md), [visual receipt](saved-report-visual-live-acceptance.md), A/E | One controlled HK partial root plus dated real visual acceptance is retained; original Generate body/capture-enum evidence still missing, no retrospective repair or new collection |
| [Handoff preceding process-memory next steps](../../PROJECT_HANDOFF.md) still read as future implementation | [Durable cache](durable-saved-report-visual-cache.md), [cleanup](saved-visual-cache-cleanup.md), B/C | Marks those next steps historical and routes to completed private-cache/early-closure evidence; independent acceptance gaps survive |
| [Website redesign Legacy/MUI exception](gamemarketlens-website-redesign.md) and old CLI counts | [Frontend retirement](legacy-frontend-retirement.md), [backend retirement](legacy-backend-retirement.md), A/C/D | Historical MUI/Emotion and exclusive paths are explicitly retired; current16 operations/16 capabilities, separate held-data5/four and two formal offline CLI routes remain. Old seven-CLI/30-of30 results stay dated history, not present support |
| [Runtime baseline PDF and schema facts](runtime-baseline.md) | [Independent visual/security](security-contract-visual-automation.md), [cache](durable-saved-report-visual-cache.md), A/D | Records bounded29-page no-image v6 conversion/author acceptance separately from prior live visual evidence. Physical r6sc0028/frozen gml-security-v1 and independent visual catalog do not track a business-main SHA; no refreeze or ACL/RLS/function change |
| Automatic Web authorization/cache/manual retry and V2/required revalidation | [Security/visual](security-contract-visual-automation.md), [runtime](runtime-baseline.md), C/D/E | Same-version restart/cache evidence remains accepted; new-build live use remains unrun. V2/required600s/3000 GET/24 token/86400 issuance, qualified absence and last dated registration/research-closed/A1-of5/B-disabled facts are retained; no all-user reset or new production readback |
| [Original PDF raw-claim/body rule](gamemarketlens-research-pdf.md), old sole-next redesign, [interface preferences](gamemarketlens-interface-preferences.md) | This exact supersession plus later redesign/interface records, A/B/C/D | Only the raw structured claim verbatim reading-body rule is superseded. Redesign is delivered history; language/font/theme/navigation remain. Historical visual/200% results never supply v6 real acceptance |
| [Docs index](../README.md), [handoff](../../PROJECT_HANDOFF.md), [responsibilities](responsibilities.md) current v6 navigation | This sole slice record, A/E | Links identify completed bounded real-original/native acceptance; Git/CI status stays in handoff/ledger, without claiming broader Gate2 or Release acceptance |
| [Custody](custody.md): elapsed deadlines, two Neon groups, missing receipts and independent objects | Original exact-custody records, C/D/E | No rewriting dated observations as fresh deletes. Old condition-C operations and later four-backup operations retain distinct unknown terminal states. Reviews exact local receipt paths unresolved; D1–D4 no restore; baseline.json/final-files.json deadline unknown; long-term security/audit/ledger/key duties remain separate |

Seven workstreams, complete A–I and R1–R8 remain navigable. The A–I section is
explicitly the original G18F scope, so its dated component next steps were not
rewritten as current production facts. Current public guides already distinguish
local custody maintenance from retired generation and did not require a new
implementation claim. No extra business functionality or acceptance is created
by documentation edits.

All seven workstreams and R1–R8 persist. G17AH remains the sole34-row/DA authority;
G17AG amended-byte final regression remains OMITTED BY USER — NOT PASSED,
generic proof scheduled=0. DA/6a/6b/W8, public source rights, continuing cost/
unknown/abuse, real owner export/full closure/current recovery, browser/extension/
performance, applicable three-nondeveloper/four-game Gate2 and independent exact
Release remain open. Entitlement inquiry and real A owner ZIP are paused work,
not cancelled obligations. Personal OC/ITAD evidence is not public/commercial/
long-term acceptance. Gamalytic retains its Preferred route, without becoming
an extra hard gate for this slice.

## Acceptance completion and delivery ownership

The retained08:03Z checkpoint had native/GitHub agreement at the starting
81c65b4a02bb14b8b81ae2165252a7d4313c526e, tree
7bcf57f62772e9542db999a43fd0c835e8e58fc8, parent2aa1441, no unrelated MOVED MAIN,
clean primary main and this slice's uncommitted feature changes. At that point,
real inputs/native reader/final test typing were incomplete; no delivery existed.
Later author-supplied paths, strict four-input verification, corrected r2 visual
and human-native acceptance, and seven-file strict typing resolved those gates.
The handoff/ledger record actual material CI and direct main-only delivery;
this record does not predict a commit SHA or infer deployment from Git/CI.
The09:12:02Z custody check remained before the same September30/October2/October3
cutoffs; no expired object was reopened and no cutoff was extended.

Task-created browser tabs were closed and viewport override reset. Exact owned
publication-server processes and task-PG containers were stopped/removed and
absence checked. Valid samples/diagnostics remain outside Git. The mistaken
outer-app capture was excluded and removed. No unrelated tab/profile was changed.
An author-requested Acrobat capability check opened the app/file picker, but
cached-control/foreground errors and then user Esc stopped it before PDF opening;
no agent-native PDF acceptance resulted. The author subsequently said manual
verification had passed and withdrew any need to control Acrobat. No further
Acrobat action is part of completion.

Only the preceding September29 reader presentation and evidenced document
corrections are accepted by that completed slice. Engineering, unchanged-original
conversion, author reading, nondeveloper usefulness and Release remain distinct.
Its Git envelope does not authorize production operations, custody actions,
research/image windows, real owner ZIP or Release in the follow-up below.

## September30 cover navigation and metadata follow-up

Role: September30 implementation and diagnostic checkpoint. Real-original and
version-bound native-reader acceptance were **INCOMPLETE at that checkpoint**;
the October1 continuation below records their later completion and limits.
This is the sole follow-up record; handoff and ledger own the current summary.
The author explicitly required code, isolated synthetic checks and substantive
documentation first, then a stop if exact canonical inputs/output custody are
missing. Synthetic success does not authorize material delivery past that gate.

Starting and22:22:30Z readback authority agreed at pushed main
`9a48c50174837be6664260afede6f34395e931db`, tree
`7eb0909963defc5b095b171567d6118a801abfbd`, sole parent
`cde355785b1760d5ed1dcdc5a7fa8a9e372004dd`: native fetch, FETCH_HEAD,
assigned HEAD, main, origin/main, direct remote and GitHub canonical commit.
Main/origin ahead-behind0/0; ancestor check passed. The assigned clean detached
worktree created only `codex/pdf-cover-navigation-layout`; primary main stayed
clean, no branch contention or unrelated MOVED MAIN. At that checkpoint changes
were uncommitted; no FF, push, current material CI, status-correction commit,
remote feature, PR, tag or Release existed. Direct delivery was selected.

### Four corrections and acceptance boundaries

| Problem | Actual implementation or document correction | Verified scope / remaining gate |
| --- | --- | --- |
| Cover action reaches Claim index | Renderer has separate reading destinations on the complete block in the claim's owned section, bound after first-line pagination. Consolidated claims can share their actual complete block; incidental references elsewhere cannot supply the target. | Actual action rectangles and owned prose checked, including shared facts, typed merged claims and forced pagination. Cxx still reaches Claim index; Fxx/Sxx still reach fact/source; TOC reaches section. Real-original/native interaction pending. |
| Metadata overlap, omission and cover budget | Actual one/two/three-column widths,12pt side padding, fixed matching font measurement/drawing, two label rows and up to four value rows determine band/divider height. Longer values show a bounded continuation; every full label/value and full title are in Game profile. The visible release-verification qualification and complete-profile link remain. | Three/six platforms, three-to-four rows,0–3 fields, long bilingual labels/values/title, missing/Unknown and hero/cover/no-image pass. Cover scope and eligible metrics stay visible; compact metrics use the existing17pt value size when needed. No global body/font/brand/hero policy change. Real originals pending. |
| R4 historical response gap treated as current inventory or active rebuild | Responsibilities separates the missing historical Generate body/history_capture/enum from future separately authorized complete-response work. R2 routes historical SC1/SC2 to adopted SC3; current private access is separated from closed public access. | Documentation semantics reviewed against activated private access, Wikidata and current runtime owners. Later successful reports cannot reconstruct historical response bytes. No regeneration or production read performed. |
| Old300 measure called destinations | The two preceding v6 statements now read “300 internal link annotations; destinations validated.” | September30 terminology-only correction of September29 evidence. This does not claim300 unique destinations, a new recount or refreshed acceptance of the old HK PDF. |

Template is `gamemarketlens-joint-a4-v7`. Canonical report/fact/claim/source data,
stable reference IDs, original JSON/Markdown export semantics, image admission,
time/wait fixes, hash/expiry and worker/resource limits are unchanged. PDF budget
uses measured scope, metric and finding heights; an explicit Executive-summary
link remains when a complete cover finding cannot fit. It is not labelled
“Read complete finding.” No Web layout changed.

### Provided v6 files and missing real inputs

The two explicitly provided PDF files were read locally without alteration.
Hashes below were measured from actual bytes; page and annotation counts were
read structurally. Their canonical hashes printed inside the PDFs are expected
identities only, not proof that the missing canonical JSON bytes were acquired.

| Provided filename | Pages / bytes | Measured PDF SHA-256 | Internal / external / all annotations; top-level bookmarks |
| --- | --- | --- | --- |
| GameMarketLens-report-7161cd0995e7.pdf |31 /947161 |d93d115b77714c3860a9db39156f75112a9d1500c383e7cd493e2c0fe17fae7c |308 /50 /358;18 |
| GameMarketLens-report-f4e3fc495309.pdf |33 /980244 |3d9363c8e554f0912fcdaee2842a9b0c567642429619e57abe8254f4ee021e7f |297 /53 /350;18 |

The Wukong cover action resolves to physical page19 Claim index; Hades II to
page20 Claim index, reproducing the semantic defect. Exact expected canonical
SHA-256 values are Wukong
`d02dab0359f0147fdc8472684a45c6cfe5d761ace5883f70b29c7dd97d85a2c4`
and Hades II
`fe7f201b44eae7fd976a60c6f8b2fd8c1f7280aefa19fc76439dce1326ea5efc`.
Exact local JSON paths, an authorized private output directory outside Git and
the applicable output-retention decision were requested once and are missing.
No canonical or corresponding Markdown input was obtained/verified; no private
v7 PDF/page image was generated. No directory-wide private search, old custody
reopening, embedded private-image extraction or fallback live request occurred.
Native-reader help is deferred until the final exact real files exist; old v6
human acceptance is not v7 acceptance.

### Isolated synthetic final files

The final r2 files are under the task-owned Git-external temporary directory
`gml-cover-v7-fb749d58568f43c0baa4f35f709c5622/acceptance-v7-r2`.
All use v7 and have18 top-level bookmarks. Their retained `measurements.json`
records input identities, full export timestamps, bytes/hashes, link counts and
sampled memory. The first five use existing strict synthetic fixture projections
with explicit presentation-boundary metadata/title overrides; their recorded
canonical SHA identifies the base synthetic fixture, not a private original or
the post-projection override. The sixth uses the existing legal-maximum fixture.
Original synthetic images and isolated rendering make no real image requests.

| Final PDF stem | Pages / bytes | Internal / external / total annotations | PDF SHA-256 |
| --- | --- | --- | --- |
| three-platform-hero |25 /347624 |296 /38 /334 |0adc130f7a2103dd895630b8553669602f8e3ff8caec89b950254a6dd2fe2e3a |
| six-platform-cover |20 /254516 |242 /27 /269 |2058434efa15136e105d4539efd7ba31ce6362735265d827a866433a70cd13a4 |
| long-bilingual-no-image |25 /282919 |300 /37 /337 |03d56e27b7514e7eea2b59f1d3a07988cf5c98f219a09132a71b2b8827b71a13 |
| three-row-boundary |25 /279352 |296 /37 /333 |c95a5dca6b94e10acb8c5ed666623ee2c918ce9103d3cf7ffd63739b1e92bc24 |
| four-row-boundary |25 /279388 |296 /37 /333 |52cebd8ad56ce797844e31ed20d79968a7bff892b6f9c34f950d8795bbe8b7be |
| legal-maximum |93 /2839790 |411 /108 /519 |5a699f54f535853c1632bc9bbab7f3806e2e16e35f100bd80acdcacd44719ef3 |

Exports for the first five are September30T22:13:46.761245,
22:13:47.964308,22:13:48.930382,22:13:49.933377 and22:13:50.933347Z,
respectively. Legal-maximum retains its deterministic fixture export timestamp
September27T07:00:00Z; actual r2 generation was September30 around22:13:52Z.
Their base synthetic canonical hashes, in the same order, are:

- `7abd737c02eecd482c88b26eb60f0d552c5f3855ee9c5c3f51abe6b743774bd9`
- `269eb97273a8a40f4113fbe80501742ef7156af980529ce5ba64477416239909`
- `599e1f121d59c2a99c320fb56ac6cf37ebd15465e350e24f6260a075defdfd8e`
- `999cc7ce92d3a321555a82b2f80d2d396a5469e907d52858ac9ef2d7adbdc18b`
- `a0c7fc0ccd24e8759c3c09b9f5b9c2d68c9a4c7a94ba72943a5364e4220bab42`
- `d3582f72d8772711154f43e31a734a96e9b9ff6d144c641bfa95c702c4fc55d7`

All213 final pages were freshly rendered by native Poppler and visually inspected
in22 contact sheets; all six covers were additionally inspected at1600px.
Full-page review also covered the long profile, summary landing and source/
claim/fact appendix boundaries. No overlap, clipped required text or stranded
heading was observed within that inspection.241 PNGs (pages, contacts, covers)
passed signature/IHDR/decoded-dimension checks; the page PNG hash manifest is
retained. Final PDF lengths/hashes were checked again after rendering, and every
internal annotation resolves to an existing page and in-page vertical coordinate.
This structural check and image inspection are separate from unperformed native
reader interaction and missing real-original page acceptance.

The legal maximum retained300000 publication characters and existing image caps;
93 pages/2839790 bytes,2.3015s, child peak132227072 bytes,
parent peak191021056 and parent increment10870784. These are Windows10ms sampled
RSS observations, not a Linux SLA. No resource threshold or assertion was relaxed.

### Verification and retained failures

Final focused run: **89 passed** across unit cover/PDF/reader/pagination/prices/
assets/limits/projection and the standard HTTP BFF PDF integration file. The
HTTP path retains exact original JSON/Markdown bytes, ownership, no-store,
session guards and unchanged slots/costs. Strict win32 typing and Ruff check/
format passed for all five changed Python files. Worktree-local editable-install
and Setup/sibling dependency preflights passed before execution; no dependencies
were installed/repaired. Offline provider guards remained enabled.

Failures remain diagnostic history: the first three v6 regression cases failed
as expected; the first correction passed two but lacked a cover finding under
the expanded note budget. Combining the qualification/profile note and measured
spacing resolved it. The expanded62-case run had12 failures from a test's wrong
810pt page-height bound;841.8898pt physical extent corrected that check. Nine of
the12 long-input reruns then passed, with three requiring exclusion of running
page furniture from cross-page completeness extraction. A later67-case run had
one failure because the legitimate partial fixture uses the explicit summary
fallback; the test now verifies its real destination while the rich fixture still
requires a finding action. Typing found a reused PageObject/integer local; it was
renamed. Ruff format/line feedback was corrected by exact edits.

Initial r1 visual review exposed eligible metrics omitted on long metadata.
Measured compact cover metrics corrected that behavior, metric/qualification
presence assertions were added, and all six final PDFs were regenerated as r2
before the89-case final run and fresh image review. Earlier PDFs/page images are
retained only as diagnostics, not accepted final bytes. Preparation errors
(wrong distribution/test/config names, an unsupported synthetic theme, external
helper import context and a shell search glob) were bounded and corrected using
the existing environment; none initiated live work. Literal-edit old-span
postconditions also caught additions retaining an old prefix; full readback/diff
was checked and final spans were corrected. No fuzzy/apply-patch edits were used.

Not run: complete backend/Linux typing/offline CLI suites locally; they belong to
actual material CI after the missing acceptance gates. Current material CI does
not exist, and old green CI/docs CI does not count. Frontend/extension full suites,
Web320/390/640, real Chrome200%, screen reader and hosted Send were not triggered
by this backend-only PDF change. No task-PG migration or generic SC2-to-SC3/Auth0
rerun was performed: schema/PG/session owners are unchanged and the affected
standard HTTP PDF entry was tested. No native PDF interaction, real no-image
v7 conversion/page review or author usefulness acceptance is claimed. New-version
deployment is **NOT OBSERVED**; preceding95de3e2 Live evidence remains historical.

### Current-document and custody review

Changed AGENTS, handoff, runtime baseline, responsibilities R2/R4/seven-workstream
summary, source support, PDF owners, report workflow, docs index and the one
ledger entry. Current SC3/private access and the dated5-of-5 observation are
distinguished from old closed/A1-of5/SC1/SC2 checkpoints. Root/backend/frontend/
extension READMEs, architecture compatibility/current overview, positioning,
walkthrough, legacy offline sample route, activated access, Wikidata and custody
owners were reviewed without changes where their current scope or dated history
remains accurate. The old `docs/sample_report.md` path is absent; the actual
legacy sample is `docs/guides/legacy/sample_report.md`. This is an affected-entry
semantic review, not an assertion that the whole archive is stale-free; final
post-delivery public-authority audit remains part of the unexecuted Git envelope.

No change to r4pa0030/SC3/gml-security-v3-private, three exact members, no cutoff
or cumulative application cap, five shared root/child slots, manual report
retention, signup closed or30m idle/4h absolute sessions. Dual identity, source
failure isolation, game types/edition relationships, Wikidata contexts and strict
old-original compatibility remain. This agent made zero real provider/model/image
requests in this slice; it makes no claim about other private users' activity.

Fresh UTC start21:38:27Z and authority checkpoint22:22:30Z on September30 are
after the September25–September30T16:00Z finite deadlines. Expiry is not verified
deletion or extension. Old HK download/PDF/receipt October2T16:00Z-or-earlier and
October3T16:00Z objects retain their separate owners. New private output retention
is undecided; no such output exists and no unlimited retention was inferred.
Two Neon groups' unknown terminal states, missing Reviews receipts, unknown
baseline/final-files deadlines, deleted D1–D4 and long-lived security records
remain separate; no disposition, requery, restore or condition-C reopening.

Complete A–I, seven workstreams and R1–R8 remain; G17AH is sole34-row/DA,
G17AG amended-byte regression remains **OMITTED BY USER — NOT PASSED**,
generic proof scheduled=0. DA/6a/6b/W8, public source-use, cost/unknown/abuse,
real owner export/full closure/current recovery, notification-loss isolation,
browser/dependency/extension/performance, applicable3-nondeveloper/4-game Gate2
and independent Exact Release remain open. The September30 stop awaited exact
canonical inputs and authorized output/custody. The continuation below resolves
that input boundary; direct Git delivery still follows required acceptance.

### October1 real-original continuation

Role: exact original conversion, structural and rendered-page evidence. The
author supplied both downloaded JSON files, authorized a private Git-external
output directory and explicitly took responsibility for retention and cleanup.
No agent deadline, reminder, deletion or extension is requested or created;
this instruction concerns the new local outputs and does not rewrite independent
old custody objects. The files remain outside Git. Fresh continuation UTC began
2026-10-01T00:35:37Z. Native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote
and GitHub still agreed at9a48c50; main's tree/parent remain the values above.

The actual inputs `report-7161cd0995e7.json` (190038 bytes) and
`report-f4e3fc495309.json` (218962 bytes) matched the two expected full canonical
hashes above. Strict JointReportExport validation passed; their embedded outer/
report Markdown agrees. No separate downloaded Markdown file was supplied or
claimed verified. Both inputs were byte-identical after export and final checks.
No private original was copied into Git, transformed or regenerated by a model.

Final no-image files are in the approved directory's
`PDF-v7-20261001-7161-f4e3` child, with the following exact receipts:

| Report / final filename | Export UTC / pages / bytes | PDF SHA-256 | Internal / external / total annotations; bookmarks |
| --- | --- | --- | --- |
| Wukong / GameMarketLens-report-7161cd0995e7-v7-no-images.pdf |2026-10-01T00:38:43.920107Z /31 /398708 |a71cf5670ad456fa23021e2dcb747338dbcc07bd8d2e230b8d5177661626de9b |309 /47 /356;18 |
| Hades II / GameMarketLens-report-f4e3fc495309-v7-no-images.pdf |2026-10-01T00:38:47.644659Z /33 /445298 |494020d9e94808421a17e92ec410021cd702b35662ccd64dbe56b6d70d38047c |298 /50 /348;18 |

Both use `gamemarketlens-joint-a4-v7` and zero embedded game images. Wukong
retains38 claims/45 facts/five sources; Hades II retains35/47/six. All projected
body blocks, fact text, metadata, section limitations, IDs and claim mappings
were checked in extracted text, and each original analysis opinion occurs once.
Each internal destination resolves to an existing page/in-page coordinate.
Internal annotations increase by one in each file for the complete-metadata
route; external annotations decrease by three in these no-image editions.
Page counts remain31/33, but byte identity belongs only to the new hashes.

Wukong's actual “Read complete finding” rectangle resolves to its owned
Executive-summary block on physical page3, top695.7498. Its claim is
claim-c3d7ddb11261; the text under that anchor contains the complete finding.
Hades II uses the bounded “Read the complete Executive summary...” entry,
resolving to page3, top790.8898. The original approved request explicitly allows
a chapter entry when wording matches and the chapter contains complete findings:
all three saved highlights' complete owned blocks were verified on that page.
This entry is not labelled “Read complete finding.” Neither action reaches
Claim index. Actual C/F/S labelled rectangles checked: Wukong45/44/13,
Hades II42/42/13; each maps to its correct evidence ID. All14 TOC entries in each
file resolve to their correct chapter headings. Metadata glyph bounds remain
inside actual columns and backgrounds; full values remain in Game profile.

Retained diagnostic: the first private-file checker incorrectly required a
“Read complete finding” action in both files and stopped on Hades II's explicit
summary fallback after Wukong passed. The existing renderer and PDFs did not
change. The checker was corrected to enforce the separately allowed fallback's
actual rectangle, chapter heading and all complete owned highlights, while
still requiring actual finding actions where rendered; the final check passed.
The initial Wukong page set and Hades cover diagnostic remain diagnostic files.

Native Poppler freshly rendered all64 final pages at1100px, plus six contact
sheets and two1800px covers. All72 final PNGs passed signature/IHDR/decoded-size/
SHA-256 checks. Every page was visually inspected through the six contact sheets;
both covers, both complete-summary landings, profiles and source/claim/fact
appendix boundaries were also inspected enlarged. No overlap, clipped required
content or missing glyph was observed within that review. Final input/PDF hashes
were rechecked after rendering. Private receipts and PNG manifests remain beside
the PDFs, under the author's custody.

Only documentation changed after the previous89-case/five-file typing/Ruff
acceptance; those unchanged-code checks were not redundantly rerun. Real-file
projection, integrity, navigation, metadata and PNG checks above are additional.
No task-PG, live provider/model/image, login, production SQL, native download or
new original research ran. At this pre-delivery acceptance checkpoint, the new
deployment was NOT OBSERVED and commit/FF/push/material CI had not run. The
handoff/ledger own subsequent delivery results. Web/native200% and broader gates
retain the previously recorded applicability and omissions.

The tools cannot operate the native PDF reader. The exact-file interaction
request identified both final paths, page counts and hash prefixes, and asked
about cover layout, body entry, TOC and C/F/S jumps. On October1 UTC the author
answered "I think there is no problem" and asked that the final handoff explicitly
require another review after it is forwarded to web ChatGPT. This is user-assisted
acceptance of the two identified v7 files, not an agent-operated Acrobat check
or a separately recorded click-by-click observation. Old v6 acceptance is not
substituted. The pre-delivery reader gate is accepted on that user feedback;
the requested downstream recheck is a stated handoff obligation; web ChatGPT
has not yet been evidenced inspecting these files.

A pre-status-sync document review found one responsibilities introduction still
calling this follow-up's acceptance unclosed after the author's reply. The
bounded material document correction replaces that stale introduction with
dated original/user-assisted acceptance and the requested downstream recheck.
No runtime bytes or accepted PDFs changed; the original material CI remains the
runtime gate and document-only CI cannot replace it.
