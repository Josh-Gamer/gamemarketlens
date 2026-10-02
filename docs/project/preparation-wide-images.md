# Wide preparation artwork (item25)

Role: implementation evidence and bounded acceptance. Observed October2,2026.
Starting pushed authority72433ed4adcc54740b7b7fed6b1cb18a2983c580.
The author requested the preparation image use the report's wide presentation.

Only preparation-scoped CSS changes: the desktop image column grows to40%,
the image and loading/missing frame use16:9, and the source caption is visible.
Contain preserves every part of artwork and portrait fallback covers. Portrait
sources retain side padding inside the wide frame. The existing640px stacking
breakpoint, centered brand SVG, image admission, TTL, requests and Library tiles
are unchanged. This supersedes the square preparation presentation in the
[earlier item25 record](steam-identity-completion.md), not its security or data limits.

## Local acceptance

The task-owned loopback fixture imports the actual ResearchPreparation,
GameVisual, localization and styles, substituting only synthetic image data and
availability. No account, provider, model or saved-report operations occur.
English/Simplified/Traditional checks passed at320/390/640 CSS pixels for wide,
loading and unavailable states; the actual641-requested/642-observed boundary,
900 and1280 widths also had no page overflow. Keyboard Enter expanded and
collapsed identity details; Tab reached the generation action with a visible
focus outline, and Enter activated the synthetic action. Missing artwork left
that action enabled. Console warnings/errors were empty. Portrait fallback
retained all four edges. The loading SVG was48px on narrow views and72px at1280,
with center offsets below0.001px.

The initial native screenshot was clipped by differing compositor/CSS dimensions.
It was replaced using an explicit same-tab CDP clip; no image conversion or
stitching. Final PNG signature, IHDR, bounded chunks, dimensions and SHA256 passed:
desktop1280x900,0e84fac702e339fab6e6922499bffe46f67197ddf9f58b42fdb8ef7ea5d1d521;
mobile320x900,f9f35a06c0fd224b25180e9f330f36cd66cb1fc18b577a438a653aa4ad46f8cd.
Visual review confirmed full edges, caption, wrapping and no overlap.
Evidence and fixture remain in the external task-owned temporary directory;
temporary viewport overrides were reset.

Real Chrome200% was NOT independently verified; this scoped image-fit change
does not trigger the conditional real-zoom requirement. No new implementation-
mirroring unit test was added for CSS. Full applicable automated checks belong
to actual material CI; deployment and real-account preparation readback remain
open. Existing report/Library image and account acceptance are not refreshed.

Documentation review updated the backlog, image navigation and compact delivery
entries. Runtime baseline, source support, public access, image permission and
retention contracts remain accurate. Item26 recovery/hardening and item14
translation retain their separate open requirements.

## October2 black-image correction

This extends item25 to shared image selection/validation, superseding only the
CSS-only scope of the initial slice. Starting pushed authority
5e76df3f8f9d38e653d18f7b62f2bacc10dc104e; all image custody limits remain.

After the query-spacing fix, real account A selected Expedition33/IGDB305152.
The preparation frame measured456x256.5 CSS pixels with contain and a loaded
1870x1080 JPEG; the user independently confirmed it appeared entirely black.
Reading the already-loaded browser resource (no additional source request)
confirmed all RGB channel extrema were(0,0),32452 bytes,SHA256
0f83a99004731cadbdc179f86228f5fd7ee8bb8ff61340309148eddb1cc09f10.
The image and native screenshot remain in the external task evidence directory.
Wide geometry passed; real-image acceptance did not.

The public [IGDB media page](https://www.igdb.com/games/clair-obscur-expedition-33#media)
listed three standalone logos and two key-art images. The old selector used only
size and ID, making logos eligible as artwork. The black-logo aspect ratio
matches the delivered black image; exact prior asset identity is not proven.
[IGDB's current schema](https://api-docs.igdb.com/#image-type) supports expanded
image_type.name; artwork_type is deprecated. These public observations do not
constitute new report evidence or a provider-response capture.

The existing single metadata query now requests artwork image_type.name.
Recognized key art ranks before concept art, then historical unclassified art;
standalone logos and unknown explicit categories are excluded. Category records
retain strict bounded validation. Cover preference/fallback, exact game ID,
geometry and three-image publication/one-image preparation caps remain. A decoded
all-zero RGB image is rejected, including when redisplaying cached bytes. Dark
but nonblank pictures remain valid. No alternate CDN fetch or retry follows a
failed decode. Existing cache contents/receipts are not deleted or rewritten.

Local feedback:69 focused image/preparation/Library regressions and9 existing
invalid-image/metadata cases passed. Two-file Ruff/format and strict typing
passed. Initial lint found three long new-test lines and formatting differences;
exact edits corrected these. Focused mypy initially missed three sibling test
imports; adding both existing unit/integration directories to that command's
MYPYPATH resolved its invocation scope, with no dependency/config changes.
Prospective edits were rejected before writing because their old span remained;
unambiguous replacements were then checked. Read-only guessed paths and the
default3s browser-resource read failed; corrected paths and one20s read succeeded.
No failed observation was recorded as acceptance.

Complete backend/typing/CLI gates are CI-owned; frontend/extension and full
local suites are not rerun for this backend-only selection change. Deployment
and fresh same-game hosted image acceptance are pending at this checkpoint.
No schema, access, credentials, quota, evidence or report-slot changes occur.
The7 entry-document review found unchanged public workflow/supplier boundaries;
only this primary record, backlog and compact handoff/ledger need updates.
