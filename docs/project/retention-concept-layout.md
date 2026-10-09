# Retention card and homepage note layout

Status: October9 implementation and bounded offline browser evidence.
Scope: the author's approved two-area layout correction and subsequent request
to align the homepage note with the right edge of the illustration grid and
then shorten all three languages for a natural desktop single line.
This does not close the continuing Goal or its entry-fairness/A–D work.

## Cause and correction

The Library retention card combined its12px grid gap with a16px heading
bottom margin, giving28px between heading and body; the paragraph's bottom
margin added another16px of empty space. Scoped margin resets retain16px card
padding and produce12px heading/body spacing. The Simplified desktop card
measured95.81px high instead of127.81px under the same page conditions.

The retention paragraph uses pretty wrapping. An intermediate balanced trial
split a nearly full line into two unnecessarily short lines; it was rejected.
The final rule retains available width and avoids the observed single-character
Chinese tail. It does not change retention, deletion or backup wording.

The homepage's concept-art note uses the author-approved concise wording:
original fictional game art for visual reference, with no research claims.
English/Simplified/Traditional each occupy one line at the observed100% desktop
width, without nowrap or smaller text. Balanced wrapping and right text alignment
remain in the existing desktop two-column heading. Its right edge matches the third
illustration (within0.02CSSpx in the measured desktop view). At the existing
760px breakpoint, it returns to left alignment with the existing stacked layout.
Fonts, column proportions, bottom alignment, breakpoints, Methodology introduction
and all other paragraphs remain unchanged. No forced line breaks or fixed height.

## Verification and scope

Owners: RecentReportsWorkspace.module.css, styles/site-frame.css, the concept
paragraph in PublicPages and its two Chinese dictionary entries.
The current worktree's Setup schema2 marker, local Python and both Node trees
exist. Corrected exact editable metadata/import checks passed; Node24.21.0 and
package scripts were verified. No dependency installation or repair occurred.

Local typecheck passed on the final tree. Final focused command:
`npm run test -- --run src/RecentReportsWorkspace.test.tsx src/App.routes.test.tsx src/InterfacePreferences.test.tsx src/i18n/TraditionalChinese.test.ts`.
All38tests/four files passed in14.56s, including dictionary parity and UI language
behavior. Earlier14test passes in10.91s/12.03s covered preceding style iterations;
they do not replace final evidence. Full backend/frontend/extension/build gates
are NOT RERUN locally — CI-owned; actual results belong in the handoff/ledger.
No assertions, workers, timeout, retries or isolation were changed.

The author explicitly confirmed100% and200% in the same Chrome test tab,
including final rechecks after the card wrap, homepage alignment and concise
copy changes. Final copy is single-line at100%, two lines at200%; both preserve
all disclaimer meanings.
The agent then checked English/Simplified/Traditional in the real application
components through the existing synthetic, no-external-fetch fixture.
Final desktop and200% views preserve complete text, with no page overflow.
All18 page/language/320/390/640CSSpx cells passed; the final homepage alignment
and final concise copy each passed their nine-cell matrix with left alignment. Temporary viewport overrides
were reset. Keyboard navigation, menu Enter/Escape and focus return worked;
console warnings/errors were empty. Fixture calls were session/confirmation,
capacity/list and saved-image reads only. No generation or live provider ran.

Native PNG signature, IHDR, bounded chunks and SHA256 were verified before review.
Screenshots and geometry stay in the external task directory; no private report
or production screenshot enters Git. Representative final Simplified images:
- Library100%,1585x149: `2f5e508bb20a6cb494a4a24a596b79f9ef7cff0d5bd55fcb78a9fd2262780c00`.
- Homepage100% full section,1830x920: `96ab690a7af5a2734bd36554faa4e19acdf6c79bf3cdb69415b65ed005c34ad9`.
- Homepage200%,1806x328: `c332139b42ed300910c6e0718e8e254e4db2f4f352b81f184b67ccf7e9963d71`.

## Preserved preparation failures

The first Python probe queried the import name as a distribution name.
pyproject and existing dist-info proved the correct distribution; the corrected
preflight passed without changing the environment. Two exact-edit insertion
prechecks rejected their own still-contained anchors before writing; expanded
boundary anchors completed the intended edits with exact readback.

Vite's broad scan found an unrelated old finite-risk fixture importing a removed
StrategyResearch export. The requested fixture compiled its actual imports and
rendered after one reload. That unrelated fixture is not claimed as accepted.
A desktop-language locator did not exist in the compact200% menu; fresh DOM
and the actual radio controls resolved it. A pointer menu action had no effect;
keyboard activation succeeded. These are retained tool/fixture issues, not
product test passes.

The initial PNG crop used OS scaling as page zoom and captured the wrong area.
Corrected desktop/200% captures use actual page zoom. Two attempted narrow-card
crops omitted the heading and are excluded; geometry and final full-area
desktop/200% captures supply acceptance. Initial viewport calibration produced
160/195CSSpx; those are excluded from the required320/390/640 matrix.
An early concept geometry probe selected its kicker; the corrected direct-child
paragraph probe and screenshots own final layout evidence.

## Delivery and documentation

Fresh native fetch/FETCH_HEAD, local main/origin/main, direct remote and connector
agreed on6df2d55f before this change. Direct FF delivery uses
codex/retention-concept-spacing; material CI, hosted adoption and the compact
two-file status correction are recorded only after observation.
No PR, tag or Release is implied.

AGENTS, handoff, public README, architecture/positioning/walkthrough entries and
the relocated sample guide were reviewed. Only this primary record and compact
handoff/ledger status need changes: no product/data/API/export contract changed.
SC23, source permissions, fees, two model slots and the USD7 hosting plan remain.
PDF/native-download, database migration and live generation are unchanged and
NOT RUN for this presentation-only slice. Ordinary-account/data-exit/recovery and Release
duties remain open under their existing owners.
