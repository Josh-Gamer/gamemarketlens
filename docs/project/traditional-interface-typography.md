# Traditional interface and real regional Han weights

Role: implementation evidence and the narrowly adopted font-admission amendment.
Observation date: 2026-10-01. Base: `8b9657fc045dc7d1058402fe70f8b03b268e82fc`.
This is the approved Traditional UI / real-weight slice within the continuing UX
task. Delivery and current CI status belong to the handoff; this record does not
claim production adoption.

## Behavior and scope

The UI adds a static, reviewed Traditional Chinese catalog with the same 1,372
case-sensitive keys and placeholders as Simplified. It uses Taiwan-oriented UI
terms (帳戶、登入、介面、資料、儲存、擴充功能). Native script names remain recognizable
in both desktop selection and compact navigation. Explicit saved preferences win;
the first browser preference maps Hans to Simplified, Hant/TW/HK/MO to Traditional,
other Chinese to Simplified, and other languages to English. Storage failures
retain usable in-memory selection. Only marked application copy is translated;
interpolated game/source values and saved report originals remain unchanged.

Source Han Sans CN and TW 2.005 variable sources provide regional glyphs and actual
400–700 outlines. The approved hierarchy is body400, buttons/small headings500,
section headings600 and page headings700. At600 the variable font interpolates
real outlines; a platform font name may use its nearest named instance and is
not alone proof of weight. Offline outline tests distinguish all four values.
The old static Medium500 declaration for500–900 did not supply real600/700.
Synthetic weights are disabled. Existing Latin fonts and path wordmark remain.

The pinned source cmaps retain 30,831 CN and20,668 TW non-ASCII codepoints across
34 WOFF shards. This is complete regional-source coverage, not all Unicode.
ASCII uses existing Latin faces; explicit OS fallback remains for glyphs outside
these sources or failed downloads. Current catalog characters prioritize the
first shard (CN726 / TW731), but never define total coverage. First shards are
212,816 /238,244 bytes; all34 total17,868,152 bytes. Unicode ranges prevent an
automatic full-pack download. See [provenance and reproduction](../../frontend/src/assets/fonts/README.md).

This supersedes the two-language browser mapping, static Han weight/coverage and
Chinese header400 assumptions in the [September28 interface record](gamemarketlens-interface-preferences.md).
Its dated evidence remains historical. PDF fonts, report translation, metadata
language, source budgets, immutable originals, identity/session guards, public
admission and retention are not changed by this slice.

## Finite font admission

The author's complete regional-font request requires a larger finite font graph.
Only this named class receives the amendment:
`assets/gml-han-(cn|tw)-vf-NN-HASH.woff`, with the existing safe filename/hash rules.

| Bound | Limit |
| --- | --- |
| Whole admitted graph | 24 MiB |
| Named regional Han fonts, combined | 18 MiB |
| Each named regional Han WOFF | 1 MiB |
| All other graph members, combined | 8 MiB |
| Ordinary WOFF | 65,536 bytes |
| General member / descriptor / count | unchanged: 2 MiB /64 KiB /64 files |

This narrowly supersedes G18H's8MiB whole-graph bound and the ordinary WOFF size
only for that named class. Frontend descriptors and backend admission enforce
matching limits before asset-content reads. Safe paths, MIME/header validation,
exact content hashes, complete reachable import graph, protected profile, CSP,
public-file allowlist and immutable delivery remain. Excessive ordinary/misnamed
fonts do not inherit the regional allowance. The500kB JS warning is unchanged.

## Verification and limits

Changed owners: interface language/context/navigation, regional CSS/assets and
their build/backend admission. Focused commands cover InterfacePreferences,
TraditionalChinese, App.reportOnly, regionalFontBudget/webBundle and backend
regional fonts/web brand/web bundle.

- Initial focused frontend: four files /57 assertions passed. The later localized
  accessible-name correction passed InterfacePreferences + App.reportOnly:25.
- Backend focused:81 passed; final regenerated font pack:6 passed, including exact
  source coverage, hashes, disjoint shards, actual outlines and admission failures.
- Focused strict mypy:3 files passed. Ruff lint and four-file format check passed.
- Protected TypeScript/Vite build passed. Strict backend loading accepted the
  emitted graph:56 files /19,328,411 bytes, including34 regional and two Latin
  WOFF assets. Main JS is1,139.85kB /340.67kB gzip; the unchanged500kB warning
  remains and item16 optimization is not claimed.
- Local synthetic browser checks covered EN/CN/TW, light/dark,320/390/640 CSS widths,
  desktop1440, preserved draft on UI language change, navigation focus and Escape
  return from menu/deletion confirmation. No deletion or report generation ran.
  The mock transport forbids real fetch. Browser platform-font readback confirmed
  custom CN/TW faces, with computed400/500/600/700 and separate real-outline proof.
  Final-byte rechecks retained the entered draft, cycled Tab/Shift-Tab inside the
  Traditional menu and returned focus after Escape from menu/confirmation.
  Native PNGs were read back with signature/IHDR/chunk bounds, dimensions and
  SHA-256 checked: CN320 `10143705697e`, TW menu390 `6f5f5efa7eb4`, TW dialog640
  `3ff29ead6388`, Chrome CN Methodology1920x799 `ee9b32fdb014`. The last pixel
  size is screenshot size, not evidence of browser zoom. Final console checks
  contained no new warnings/errors. Fresh Chrome Methodology loaded two CN
  shards (00 and18), not the full34-file regional pack.
- Real Chrome200%: the author first set a different page, then explicitly
  corrected and confirmed the exact local Methodology tab. Under that
  user-established state the agent completed in-page CN/TW/EN, light/dark,
 760px content-width reflow, menu scroll, Tab/Shift-Tab focus cycling and Escape
  return, Methodology anchors, research inputs/draft preservation, library
  confirmation scroll/cancellation, and the synthetic checking-session boundary.
  No page horizontal overflow or inaccessible dialog control was observed.
  Console was clean; resources were loopback-only, with no HTTP failures.
  Native1920x799 PNGs: TW menu `20943074921c`, TW claims `91a0d8b0859a`,
  TW research `c91f19c4df05`, CN confirmation `59794b9fc277`.
  Browser chrome was confirmed by the user, not independently observed by the
  agent. Viewport/DPR values are supporting measurements only; no agent zoom
  change or reset occurred. One CSS-clip capture at200% cropped the viewport
  incorrectly and is excluded; un-clipped native PNGs replaced that proof.
- Full backend, Linux/win32 typing, full frontend/extension and guarded CLI gates
  are NOT RERUN locally; actual material CI owns them. No new live provider/model,
  PDF download, credential or production operation was performed.

Preserved failed/intermediate attempts: the first Traditional conversion used a
case-insensitive dictionary and collapsed17 keys; an ordinal dictionary corrected
it before acceptance. A fontTools deep-copy attempt shared a lazy gvar closure and
failed with a missing glyph; reopening serialized bounded font bytes per shard
corrected it. Initial Ruff length/format failures and two missing third-party
typing markers were corrected without weakening tests. In-progress HMR showed
undefined old translation bindings and missing-not-yet-generated CSS; clean reload
after the final implementation had no new console errors. Two captures with clip
origin0 on scrolled documents contained blank regions and are excluded from
visual evidence; capture coordinates now use the actual CSS page offset. Temporary
synthetic artifacts are retained. Exact-edit guard rejections occurred before
writes; corrected bounded spans were checked and read back. A pre-closure docs
review found the frontend guide still stated the old whole-graph8MiB budget;
a same-slice material correction aligns that already affected guide with the
implemented bounded regional-font amendment. It changes no executable bytes;
CI classification and actual required checks remain authoritative.

## Remaining approved work

Traditional search/item15 remains separate: exact BCP47 propagation and Chinese
classification need widening; both IGDB ranking implementations incorrectly search
for the language tag inside localized-title text. Interface choice must not change
the fixed review sampling strata or market/currency.

Item16 was explicitly authorized by the user through the side-thread relay:
reduce actual initial JS using private-workspace and shared-reader lazy boundaries,
separate basic transport/session validation from report validation, then load UI
catalogs on demand. The read-only baseline at e47ffb49 measured initial JS
1,003,285 bytes /296,037 gzip and one43,554-byte /11,561 gzip dynamic reader entry.
Those graph estimates are not additive savings promises. This slice still imports
both Chinese catalogs statically and does not claim the optimization completed.
Do not replace strict validation, raise the warning threshold, reset private
state on navigation, or repeat provider/model calls as a performance shortcut.

Edition/base research, preparation artwork, Steam access/age preflight, item11
readability and locale-aligned AI-translated reports/PDF remain open. The user
accepted the old v7 PDFs provisionally and requested a second check by the web
ChatGPT conversation in the final handoff. The user owns local artifact retention.
