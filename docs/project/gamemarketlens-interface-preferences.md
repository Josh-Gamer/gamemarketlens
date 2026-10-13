# GameMarketLens interface preferences — implementation and acceptance

Role: historical interface decisions and bounded acceptance, September 28 and the later dated sections below. Current use is described by the [report workflow](../guides/report-workflow.md#interface-preferences); dated fonts, languages and selectors here are not a second current specification. This record owns retained layout evidence; linked ledger entries identify its historical deliveries.

This supplements the [R6 record](gamemarketlens-website-redesign.md), including its delivered GMI-copy correction. It does not supersede security, source, cost, retention, PDF or public-access contracts. Base: `e5a92f26a70d22a29f5ec4cdd31583982f851bb6`.

## Approved behavior

The [September29 v6 PDF/Web follow-up](reader-facing-research-pdf.md) changes
typed observation prose and display-only precision while retaining this language,
font, theme and navigation system. Original research is not translated or
rewritten. The real zoom and other results below belong to this dated interface
slice; they do not supply unperformed v6 acceptance. The later
[Traditional interface and real regional weights](traditional-interface-typography.md)
replace the two-language browser mapping and static Han weight implementation.
Its acceptance is separate; none of the dated results below prove that new slice.

- Initial UI follows the browser's first preferred language: Chinese uses simplified Chinese, all others English. Manual selection persists as a public preference. Language changes preserve routing, draft input, selected game, session, report and original exports, without replaying collection or model calls.
- Source Han Sans (思源黑体) supplies Han and CJK punctuation; existing Latin/numeric fonts remain. Chinese has separate sizing, weight, line height, tracking, paragraph spacing and wrapping. GameMarketLens remains English.
- Steam page supplementation explicitly requires an **English Steam product page**, independently of interface language.
- Report prose, evidence originals and canonical JSON/Markdown/PDF are not translated by this UI preference. Saved current joint reports retain PDF support with partial sources and no artwork.
- User-approved brand direction: adopt Plus Jakarta Sans 600 for the complete path wordmark, retain the cut G favicon and an original GML compact mark. The user retained the existing Latin body font; Source Sans 3 remains an unadopted comparison.
- User-approved side-thread relay: Light / Dark / System (default), separate persistence; only System responds to OS changes. Compact header uses GML, independent session status and a Menu. Its scrollable panel contains four destinations and direct language/theme choices. PDF remains light.
- Required acceptance: both languages and themes, desktop and 320/390/640 CSS-pixel reflow, keyboard/focus, true user-confirmed Chrome 200%, error/dialog/report states, original-data/request continuity. No viewport proxy counts as true zoom.

## Verification ownership

Local feedback: TypeScript; focused locale/theme/navigation and protected report continuity regressions, existing account/portal/report regressions; protected build and bundle bounds; glyph coverage; browser visual/interaction acceptance. Material main CI owns complete applicable frontend, extension and backend suites, both mypy targets and offline CLI. No live provider calls are authorized by these checks.

Local acceptance checkpoint (2026-09-28, before material Git delivery):

| Gate | Observed result |
| --- | --- |
| TypeScript and builds | Local and protected builds passed. Final protected bundle: 58 public files / 3,110,867 bytes; 13,361-byte descriptor SHA-256 `a043ec1b3881cdd18f2a90dcaed5577bc05e96749a0768210f2a1204fbecfc28`. Main JS 971,869 bytes, CSS 142,504. Existing >500 kB Vite advisory remains. Strict production loader passed. |
| Frontend focused feedback | Six files: 61 passed / 18.47s. Theme-menu correction: 15 passed / 6.26s. Final navigation: Account/preferences 24 passed; corrected App report-only owner 3 passed / 7.56s. Failed attempts below remain part of the record. |
| Backend feedback | PDF/price 32 passed / 20.21s; affected Ruff passed; focused mypy 11 files passed with command-scoped unit/integration helper discovery. Complete suites and both typing platforms are NOT RERUN locally — actual material CI owns them. |
| Translation/font closure | 1,313 catalog keys; 76-module main relative/dynamic-import scan found no missing literal UiText/useUiCopy keys. The two raw language-choice names remain intentional. Existing Latin files are unchanged; 36 Han WOFF subsets reproduce exactly and cover current interface glyphs. Browser platform-font inspection confirmed custom GML Han for Chinese. |
| Identity | Plus Jakarta Sans 600 complete wordmark converted to fixed paths; all 15 outputs reproduce exactly. Visible path bounds center against G in web, PDF, exports and Open Graph. Compact GML and cut-G favicon retain English identity. |
| Theme behavior | Explicit dark persists independently of language. In-page media emulation confirmed System changes light/dark and explicit Light ignores a dark OS preference. Emulation was removed; this is not an OS setting change. |

### Browser and accessibility acceptance

The final header order is **Research → Library → Methodology → language → Theme → Account → session status**. The three research destinations form one navigation group; Account remains independently described by status. Theme uses a stable SVG + localized Theme trigger and a checked, keyboard-operable three-choice Base UI menu. All six desktop controls share font size/weight: English 13.28px/400 and Chinese 13.76px/400. Status remains subordinate. Static contrast against the masthead: navigation/preferences 11.01:1, signed-out 7.03:1, signed-in 11.45:1 and unavailable 11.56:1.

Actual HTTPS/protected React + BFF + four separate task PostgreSQL fixtures were used; no production credentials or data providers were used. Home, Account, Methodology and signed-out Research/Library gates passed 320/390/640 CSS-pixel reflow in both languages across light/dark checks. Desktop 1440 and normal Chrome 1536 CSS were inspected; the final near-breakpoint request of 1241 reported 1242 CSS under Windows scaling and had no overflow. Final source-order change retained compact-menu behavior; 320/390/640 were checked again. No viewport size is represented as real zoom.

The user set and visibly confirmed Chrome **200%**, then the agent checked in-page layout, scrolling, keyboard, focus and dialog behavior. The first pass covered English/dark and Chinese/light report/Evidence, Account revocation confirmation (cancelled without revocation), Library and Methodology. Exact JSON view bytes, game input and selected report view survived language/theme changes. Escape returned focus to the original evidence or revocation control. The final navigation-order follow-up separately passed at a newly user-confirmed 200%: menu width/scroll width 423/423, height 318 with scrollable 651px content; Escape returned to Menu and Account selection focused its H1. Page client/scroll width was 760/760. The user restored **100%** after each completed pass. This is user-established zoom with agent in-page acceptance, not agent observation of browser chrome.

Both controlled browser consoles were clear of warnings/errors at completion. Eight final, visually reviewed native PNGs and their byte/CRC/dimension/hash inventory are in [the final screenshot manifest](../assets/r6-interface-preferences/manifest.json). Screenshots are actual synthetic builds, not production screenshots. Earlier cropped/tiled images, the stale Chinese 1241 capture (identical English bytes), and a timed-out final Account screenshot are excluded. No converted or stitched image is passed off as a native frame.

### Publication and native download

Structured prices on the website and PDF use two decimals, including USD 89.12 and regular USD 100.00. Canonical supplier precision, unscaled amountInt, source URLs, evidence, original claim prose and saved JSON/Markdown remain unchanged. This does not round other measurements or rewrite quoted/raw source text.

PDF template `gamemarketlens-joint-a4-v5` retains the original report language and light research edition. Three offline samples were rendered and all 60 pages visually reviewed:

| Synthetic edition | Pages / bytes | SHA-256 |
| --- | --- | --- |
| Rich artwork | 21 / 292,762 | `6144e0de95ceae4dea0ae6d4513114fda498bc930987d61c64c6066f3c14d5c4` |
| Partial coverage | 18 / 218,673 | `90d1291cc14124e2c8b16fdaa2219526c912da60edc11dc159b94552939a9a7a` |
| Bilingual evidence, no image | 21 / 224,576 | `5cbb17468f22c9e1ad64376d0f34b54ca78378bdaad9117859c333874db745bb` |

Measured child rendering was 1.65–2.03s, with maximum child peak RSS 126,914,560 bytes. These are the three Windows samples, not a repeated maximum-bound performance benchmark. Chapter hierarchy, typography, original evidence, coverage limits, links, price cards and wordmark alignment were inspected. PDF prose remains original; “bilingual” describes the synthetic evidence, not a translated PDF.

The actual Chrome/BFF no-image PDF download was correlated with a newly created file after resolving the Windows Downloads Known Folder and snapshotting existing matching filenames. Result: **22 pages / 235,733 bytes**, SHA-256 `b93bd2a1ee0299778acf2457277fca8b35b60eb02d8b14d77e234592e1cdcd03`; readable v5 A4 metadata, all-page text, branding, two-decimal prices and limitations checked, cover rendered and reviewed. Native Save As was not exercised. The automation download-event waiter timed out despite completed disk delivery; it is not claimed as an event pass.

Browser fixture 03 recorded exactly one explicit synthetic generation: 16 source requests / 2 model calls / 0 visual requests / 0 real provider calls, unchanged through preferences and PDF export. Fixture 04, used only for final navigation, recorded zero source/model/visual/real-provider calls. Synthetic logout completed before ending fixture 03. Earlier fixture 02's separate admitted generation remains its own evidence, not an automatic retry.

### Cleanup and documentation review

All four task HTTPS helpers exited; the four exactly labelled PostgreSQL containers were stopped. Synthetic volumes and bounded external evidence remain. Temporary Current User root `FB017C6F450B1B6037BD669C17BC1F147D341D77` and the exact task TLS private-key file were removed; trust absence was read back. Browser test tabs closed and IAB viewport/media overrides reset. This is task cleanup, not private-data erasure or custody disposition.

Changed guides: README, frontend README, docs index, architecture overview, report workflow, the current design brief, font/brand guides and this primary record; handoff/ledger own delivery status. A scoped documentation correction after the first material push replaced the brief's stale in-progress/v4 wording and recorded the approved September 28 decisions. It changes no runtime bytes or browser acceptance. AGENTS, compatibility architecture/positioning/walkthrough entries, maintained positioning and the sample classification/legacy mock were reviewed without rewriting their independent scope. The old `docs/sample_report.md` path is absent; its maintained sample owner is `docs/guides/legacy/sample_report.md`. Schema remains r5na0027, source/cost/security/five-slot/public-closure boundaries are unchanged. Material CI, normal deployment observations and final Git/status correction belong to the [current handoff](../../PROJECT_HANDOFF.md).

## Preserved failures and bounded corrections

- Initial static-plan preparation used an incorrect SteamCandidatePanel location after four valid file edits; corrected the path before proceeding. A later read-only planner stopped on an overlapping EnvelopeMessages insertion boundary; no write occurred.
- Three exact-edit postcondition failures arose because the new literal still contained the old literal (input import, coverage expression, UiValues insertion). Read-back matched the intended bytes; wider boundaries corrected the condition. Initial attempts are not recorded as passes. The helper now rejects that boundary before writing.
- Two Steam-copy PowerShell commands failed to parse around a curly apostrophe before changing the target. A catalog preparation command had the same pre-write problem. Literal here-string transport corrected it.
- Read-only tail planning stopped on an overlapping GameMatch boundary, then used the opening function body boundary.
- JointEvidence and ProfileEvidenceExplorer each encountered one explicit Windows mapped-file write error. Immediate read-back proved the respective pre-write bytes unchanged and native diff/HEAD/path were inspected. One identical retry after two seconds passed each time. Owning process and root cause remain unknown; no process or permission changes were made.
- A brand insertion was rejected before writing because new text contained old text; a wider boundary passed.
- TypeScript reported one nullable capacity count error. Rendering now requires a non-null ready count; the subsequent typecheck exited 0.
- Mistyped read-only source paths were resolved with file inventory; they are not product test failures.
- Initial focused run: 23 passed / 3 failed in three files (14.24s). One test expected a different Chinese particle; the expectation now matches the reviewed copy. A missing Json-to-JSON label was added. The navigation test found a real focus race: completion reset the navigation flag before Base UI restored focus, selecting the menu trigger instead of the destination. Final focus now resolves the destination directly, without a competing completion callback. The failed run is retained; corrected focused verification remains required.
- The first TLS-helper import was launched from the repository root and failed before certificate creation because the tools package lives under backend. Its corrected invocation uses backend as the working directory.

## Additional bounded corrections

- The first monolithic Han font exceeded the unchanged 65,536-byte bundle asset bound. It was replaced with 36 subsets; no loader limit was raised. Initial font reproduction differed only in the generated head timestamp; preserving the pinned upstream timestamp restored exact reproduction.
- Initial identity-generator Ruff findings and one Han long line were corrected. A later center-import boundary was rejected before writing and widened.
- One empty-string row deletion failed the helper's uniqueness postcondition. Immediate byte comparison proved exactly the intended deletion, and the full file diff was reviewed. The helper now rejects empty replacement boundaries.
- An accidentally local-profile build was rejected by the protected loader. An explicitly protected rebuild passed; the rejected probe is not acceptance.
- Two focused mypy attempts could not resolve test helper imports; explicitly including both unit and integration helper directories for that command passed without changing repository typing configuration.
- A browser server invocation used a PDF fixture name that argparse rejected before output/database mutation. The correct browser fixture then started.
- The earlier short synthetic title was outside the fixture's exact admitted scope and returned 503. The exact full title succeeded in a separately explicit generation; no live provider was involved.
- Read-only mistaken file paths and Windows wildcard searches were resolved from inventory. Invalid cropped/tiled native screenshots are retained as excluded evidence.
- The desktop theme's native select caused a label/value baseline mismatch and unused width for shorter modes. It is now a stable icon + Theme menu trigger, with the three modes and current checkmark inside the menu. Language, theme and destination controls share locale-specific font size, weight and line height; session status retains its separate hierarchy.

### Final bounded failures

- The final navigation regression initially found multiple implicit banner elements in the local report fixture: 26 passed / 1 failed (14.11s). The assertion now targets the header owning the main navigation, still verifies all destinations and exact control order, and the affected file passed 3/3. Account/preferences already passed 24/24.
- A process preflight initially matched its own PowerShell command text rather than Vitest. No test started. A Node-only command-line/ancestry inspection found zero task Vitest processes before the canonical run.
- A mistyped build-profile environment name produced a local build; the correct explicit protected profile was then built and admitted by the strict loader. No local descriptor was relabelled or served as protected.
- One 200% pointer radio action navigated unexpectedly; its cause is unknown and it is excluded as pointer acceptance. State was inspected and the scoped keyboard action passed. A menu locator later found no open menu after focus/lifecycle changes; fresh state and keyboard activation completed acceptance without forced clicks.
- Native download-event waiting timed out after 30s, although the UI, BFF PDF response and new disk bytes confirmed delivery. The first filesystem time comparison incorrectly parsed PowerShell's already converted DateTime; a typed comparison resolved it without another download.
- One final Account native screenshot timed out; a too-early Chinese breakpoint capture contained the preceding English frame. Both are excluded. The eight accepted PNGs were separately checked and reviewed.
- One documentation insertion boundary was rejected before writing because the new literal contained the old one. A wider reviewed boundary passed. A read of the retired sample path failed and was resolved through the maintained inventory.

- Final encoding review found CRLF in the explicitly generated Han font CSS. It was normalized to LF; byte read-back and an EOL-insensitive comparison confirmed no declaration change. The scoped encoding/path/key-material scan then passed all 138 files. The staged whitespace gate subsequently found one inherited trailing space in the upstream Plus Jakarta Sans license; removing that space preserved its complete wording and the staged gate passed.

## Material CI correction

Initial material `2296513`, CI36371587808/job108768914787, passed 733-file Ruff,
both 582-file typing targets, 9,783 backend cases (two existing skips, one warning,
302.15s) and seven offline CLI paths with zero provider calls. Complete frontend
finished with 1,321 passed / one failed across 87 files (1386.24s). Protected
build/loader and extension steps were skipped after the failure, not passed.
The failing GameMatchTechnicalPreviewWorkspace idle-state assertion still required
that the interface always remain English. The existing product help already
correctly separates header interface choice from English generated reports.
The test now requires both statements and retains input validation, fixed review
sampling, label association and zero-request assertions. No production bytes,
workers, timeouts, retries or CI classification changed. The owning file passed
25/25 locally (24.82s) after zero-residual Vitest/managed-Setup preflight; the
completed invocation left zero task Vitest processes. Corrected material full CI
is still required; the initial failed run remains history.

## Outstanding acceptance boundaries

Earlier R6 and brand-copy evidence applies to its exact trees. The original
G17AG amended-byte regression remains **OMITTED BY USER — NOT PASSED**.
Native Save As, live IGDB/PDF and broader public/human/source gates keep their
dated scope; later layout evidence below does not close them. Temporary proof
is retained outside Git. No tag or Release contract applies.

## October9 retention card and homepage note

Historical evidence consolidated from retention-concept-layout.md
([original bytes at 7f853b1b](https://github.com/Josh-Gamer/gamemarketlens/blob/7f853b1b5332f046cb17e4ebb0f8704907902322/docs/project/retention-concept-layout.md)).
This is a bounded presentation amendment, not new retention or research policy.

Scoped heading/paragraph margin resets reduced the Library card's effective
heading/body gap from28px to12px with16px padding (Simplified height127.81→95.81px).
A balanced-retention-text trial produced unnecessarily short lines and was
rejected; pretty wrapping retained width without a one-character tail.
The homepage concept note was shortened in all three languages to disclose
original fictional art for visual reference, with no research claims. It stays
in the desktop two-column heading, right aligned with the third illustration
(within .02px), one line at observed100% and two at200%; below760px it is left
aligned in the existing stacked layout. No nowrap, smaller font, forced break,
fixed height, Methodology-introduction or column/breakpoint change.

Final typecheck and38tests/four files passed in14.56s; earlier14-case iterations
do not replace final evidence. User-confirmed100%/200% in the same Chrome tab
was renewed after the final wrap/alignment/copy changes. EN/CN/TW, all18
page/language/320/390/640 cells and subsequent nine-cell homepage matrices
passed with full text, no overflow, working keyboard/menu focus and empty console.
Fixture traffic was session/confirmation/capacity/list/saved-image reads only.
Viewport overrides were reset. No live provider or generation ran.
Native PNG validation and external retained hashes:

| Final Simplified capture | Pixels | SHA256 |
| --- | --- | --- |
| Library100% | 1585x149 | 2f5e508bb20a6cb494a4a24a596b79f9ef7cff0d5bd55fcb78a9fd2262780c00 |
| Homepage100% | 1830x920 | 96ab690a7af5a2734bd36554faa4e19acdf6c79bf3cdb69415b65ed005c34ad9 |
| Homepage200% | 1806x328 | c332139b42ed300910c6e0718e8e254e4db2f4f352b81f184b67ccf7e9963d71 |

Preserved preparation failures: wrong Python distribution-name probe; two
rejected exact-edit anchors; Vite's unrelated old finite-risk fixture importing
removed StrategyResearch (not accepted); absent desktop-language locator in
compact200% menu and ineffective pointer menu action (keyboard passed).
OS scaling was initially mistaken for page zoom in a crop; two narrow crops
omitted the heading;160/195px viewport attempts and a kicker-as-paragraph
geometry probe were excluded. Corrected full-area captures and measured
geometry supplied acceptance; no environment repair or test weakening occurred.

Material c7f06402, from base6df2d55f, passed CI37992412034:12411 backend/two skips,
1421 frontend,162 extension and applicable typing/static/build/CLI. Render
Auto-Deploy dep-db4louek1f9s7386sdcg was Live21:29:51 UTC October9; hosted
homepage/card readback passed. Intermittent connector/browser reads recovered;
an optional heading-key scroll failed while independent geometry succeeded.
SC23/source/fee/two-slot/USD7 hosting boundaries were unchanged at that date.
This presentation slice ran no PDF/native download, DB migration or live
generation acceptance. Ordinary-account/data-exit/recovery/Release duties remain.

## October1 Methodology Chinese introduction

Historical evidence merged from methodology-chinese-wrap.md; see
[original record](https://github.com/Josh-Gamer/gamemarketlens/blob/53b3ea4c730e23a617fd4844225f22dee5524a91/docs/project/methodology-chinese-wrap.md).
This was a paragraph-only change at base e453af4a927624ad5ababd444570581dc8aa1a0e:
43em→46em and balanced wrapping removed a Chinese orphan tail. Wording, fonts,
English and other pages were unchanged; no forced break/nowrap. It is not a
current selector specification: later Methodology decisions supersede that
styling; it supplies no translation or Traditional-Chinese acceptance.

Typecheck passed. Synthetic actual-app320/390/640 reflow had scroll/client
widths305/375/625. Desktop1825 override reported1826, with772.8px paragraph and
one28.55px line. Keyboard heading/menu/Escape/contents navigation and English
wrapping passed. Reload observed149 requests/no failures and no new console
errors; the earlier02:11 fixture-import error remained historical. Viewport reset;
no live research, accounts or download actions. Full local suites/builds were
NOT RERUN; no CSS-mirroring test was added. Real200% was NOT VERIFIED and was not
a conditional trigger for this paragraph-only change; narrow reflow is not zoom.

The first unclipped screenshot suffered compositor scaling/clipping. Final
explicit CSS clips passed native PNG signature/IHDR/chunk bounds/SHA checks and
visual review; desktop proof was shared. Retained external hashes (author-owned
retention): desktop773ef3827b70f63df0753fb6b6885368170f8841aaa46173b3ab704267e03bb6;
320px0d6630bf301e0a0cc73928111e5962fffde458a42e8dd8bd9b90b5f6673325f1;
390pxa37b796b74fe72f18c58fafc7452fa85223fcd6e9a5ebf62900b105088480aef;
640px2346693633914e0050365a32394d79995f64f77b426cabf13afc04808f40523f.
The [dated ledger](../history/milestone_history.md#october1--methodology-chinese-introduction-wrapping)
owns e47ffb4/CI36817825827 and deployment evidence. No tag/Release was specified.

## October9 search form clarity

Historical evidence merged from research-search-clarity.md; see
[original record](https://github.com/Josh-Gamer/gamemarketlens/blob/53b3ea4c730e23a617fd4844225f22dee5524a91/docs/project/research-search-clarity.md).
Base03430ef3 was reconciled before the approved codex/research-search-clarity
slice. The form's global78ch cap caused610/693px copy widths in a1212px container.
Scoped helper/disclosure rules removed that cap; mobile flow, fonts, report
prose and the restored Methodology introduction stayed unchanged.

The user approved removing Platform, Region and Release/edition fields: they
were IGDB ranking hints, not strict filters or price-region controls. The ordinary
form sends title/language without fabricated hints and suggests complete names
or known aliases in EN/CN/TW. Optional API fields/validation remain compatible;
explicit selection, ID/edition verification and source exclusions retain authority.
Changed owners were GameResearchWorkspace/styles, two dictionaries, two UI tests
and the workflow guide. No backend/schema/dependency/provider/fee/scheduler/slot
change or generation was involved; SC23 described that dated adoption.

Five focused frontend files passed64 tests in43.24s and typecheck passed after
managed Setup/Node24.21.0 and zero-Vitest preflight (two existing Vite servers).
Coverage: input guards, three languages/nine name-language combinations, title-only
payload, selection/joint-source guards and optional wire validation. Complete
suites/builds were CI-owned; no assertions/workers/timeouts/isolation were weakened.

User-confirmed100% and200% in one Chrome tab passed trilingual actual-component
checks; nine320/390/640 cells had no overflow/clipped controls. Keyboard order,
empty Enter/no search, result focus, cancellation ignoring a late result, explicit
reselection/preparation and Clear→Search passed. No Generate. Synthetic transport
was session/reports/search/prepare only;155 loopback/data requests were observed,
but the truncated CDP buffer is not complete network proof. Console was empty,
viewport reset and user zoom left unchanged.

Final native PNGs passed signature/IHDR/chunk/hash and visual checks. Initial
200% crops used unscaled coordinates and are excluded; corrected clips used
observed zoom without conversion/stitching. Accepted Simplified200%:
1820x898,112575 bytes,
1433d289344a4156a9e7300fe7c8219de313a818e1f72f2d46da5d148d284244.
Artifacts stay outside Git. A substring-count edit postcondition failed because
.actions also occurred in .form > .actions; full diff/context confirmed intended
bytes without rewriting. A Performance API probe was unavailable; supported CDP
provided the bounded observation above. Neither failure is product acceptance.

Only the workflow guide needed a public-document change; other entry/sample/
architecture/positioning boundaries were retained. PDF/download/database gates
were NOT RERUN. The [dated ledger](../history/milestone_history.md#october9-utc--search-form-clarity)
owns material0a3a782e, full CI37988297356/job114015714600 and hosted readback.
Its historical fixed status-correction workflow is superseded by the current
documentation policy. This slice closes neither A–D nor ordinary-account,
data-exit/recovery, public-use or Release duties; no PR/tag/Release was created.
