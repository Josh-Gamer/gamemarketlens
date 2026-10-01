# Game-named PDF downloads and bounded screenshots

Status: implementation and bounded local acceptance, October1,2026. This is the
primary record for approved items10 and12. The [issuer record](auth0-account-domain-migration.md#october1-production-adoption)
separately owns the completed live login-domain migration. Readability,
edition/base research, preparation artwork, Steam preflight, Traditional UI and
AI-translated report variants are continuing work, not acceptance in this slice.

## Behavior

PDF downloads use the sanitized game, actual report language and original UTC
generation date, for example GameMarketLens-Clockwork Orchard-English-2026-09-24.pdf.
This follows the author's October1 correction removing the internal ID from the
visible filename. The ID remains inside the report and in the compatibility-only
ASCII response fallback; UTF-8 filename* and the browser download attribute use
the readable name. The client accepts both rolling deployments while rejecting
paths or a mismatched fallback ID. Current reports default to English; interface
or search language cannot claim a translated report. Simplified/Traditional
labels are supported by the helper but await actual report translation.
Names retain English, Simplified and Traditional characters, normalize Unicode,
drop control/direction/path characters, and cap the title at64 code points.
Canonical JSON/Markdown names and bytes do not change.

Template v8 preserves v7 cover/body/evidence navigation. Within the existing
three-image ceiling, new admitted preparations prefer one artwork/cover hero
and two distinct screenshots; a spare portrait cover is used when screenshots
are missing. Screenshot-only games may supply up to three. Repeated image IDs
are not newly fetched. Every admitted screenshot is rendered with a numbered
caption and complete existing provenance. Images remain presentation assets,
not source evidence. Missing/blocked images retain the full text PDF.

There is no increased request, byte, pixel, time or source allowance. Exact
owner/game/canonical binding, image admission, isolated decoding, cache expiry
and post-render session checks remain. Existing private bundles remain readable;
valid old caches are not forcibly refreshed to obtain more screenshots.

## Verification and limitations

Changed owners: publication selection/cache/renderer/naming, protected PDF
header, React download naming/transport, and their focused tests.
Local feedback covered13 backend naming cases,8 screenshot cases and existing
asset/PDF/private-cache/protected-route regressions. Initial focused execution
had one failure: its screenshot fixture admitted IGDB14593 while the report
was IGDB1950, correctly yielding no images. Matching the explicit fixture game
ID fixed it; all8 affected cases then passed. No assertion or admission weakened.

Frontend47 cases across naming/download/private-cache owners passed; after
correcting a test mock's unknown instance type, the12 affected download cases
passed again and TypeScript passed. Focused strict mypy passed8 roots. Ruff
and format checks passed the changed publication/test owners. Initial format,
line-wrap and mock typing diagnostics are retained as corrected failures.
Complete backend, Linux/win32 typing, selected frontend/extension suites and
protected builds remain actual material-CI gates; they were not duplicated
locally. The isolated browser-fixture build passed with its large-chunk warning.

Two offline original synthetic samples use mocked HTTP and attested network/
model guards: two-screenshot26 pages/420886 bytes/SHA256
59c4670799095b4262ee6032f0cf53c4a074adb2da41ab47582fe7a1c7f0c094;
no-image25 pages/279337 bytes/SHA256
cae97ac2f214c6e56e99c09c9d16e23aabc0d5e288e2921085f4f2798daf2b20.
Native Poppler rendered all51 pages; PNG signature/IHDR/decoded-size/hash
checks passed. Six contact sheets were inspected, with the two-screenshot
page enlarged: no new overlap, missing body, clipping or image failure observed.
Earlier31/33-page private v7 files and their requested downstream web ChatGPT
recheck remain separate; these synthetic files are not replacements.

Real Chrome used the existing loopback synthetic React/BFF bridge on port8011.
The actual download created the game-named file in the resolved Windows Downloads
Known Folder at04:20:58Z:279378 bytes, SHA256
689add5679b23708c859eb430f2b9a5f561ada1d0705fd4238856ce1a9989bb4.
Its hash matched the actual protected PDF response, HTTP200; session/list/detail
also returned200. This proves native browser download, not native Save As or
production-cookie acceptance. No live provider/model request, real report
generation/deletion, or new private-input copy was performed for PDF acceptance.
Browser layouts and fonts were unchanged; responsive/real200% and native desktop
reader interaction were not rerun for filename-only React changes.

After the author approved removing the ID, the filename correction passed22
backend naming/protected-route cases,35 frontend naming/download cases,
TypeScript, strict mypy on4 changed roots, Ruff and formatting. One overlong
test line was corrected before the final lint pass. Date validation, UTC rollover,
three actual-language labels and compatibility with old responses were covered.
The rebuilt synthetic Chrome bridge downloaded
GameMarketLens-Clockwork Orchard-English-2026-09-24.pdf at04:38:16Z on October1
to the independently resolved Downloads Known Folder:279352 bytes/SHA256
b4a85477d241af52e9d322f9879a704b11793cde88b7a0e8bbc6dd47b61e55f8.
These newly created bytes exactly matched the protected HTTP200 response.
The September24 date is the original generation date, not the October1 download.
No PDF layout changed in this correction; the51-page render evidence above remains
applicable. Full corrected-material CI remains required before final delivery.

The author manages retention of the new PDFs/page images; no automatic cleanup
or disposal is claimed. Task verification files remain outside Git. Documentation
review followed the current relocated guides: old docs/sample_report.md routes
through samples-and-screenshots to the retained legacy sample. AGENTS, README,
architecture, positioning and walkthrough retain independent product/privacy
constraints; only affected download and runtime facts are updated.
