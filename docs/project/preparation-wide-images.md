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
this record, backlog and compact handoff/ledger were the affected documents.

## October2 category compatibility follow-up

Starting pushed d49467fa065f7f898942fbec4d701a7524b6f4ec, following full
CI37023094782 and Live deployments of e65c210 and its d49467f status correction.
The author signed account A back in. Fresh spaced-Chinese search and selection
completed without service failure; the image was no longer black. It delivered
a264x352 cover, fully contained in the456x256.5 frame with a visible low-resolution
caption. No reports were generated/deleted; the visible inventory remained3/5.
Native1920x799 PNG signature/IHDR/chunks/visual review passed, SHA256
6a91bacb76d2f47fd1d64b5147215f81de33db31c59fba19d94cac57ffd0dacb.
The earlier screenshot clipped the top of the frame; keyboard scrolling produced
the complete replacement. This proves nonblack cover fallback, not wide key-art
selection. The public IGDB page still showed a1256x720 key-art image.

The same bounded metadata query now also expands the documented deprecated
artwork_type.name, supporting transitional records whose recognized category is
not supplied by image_type.name. Either explicit logo classification vetoes a
conflicting key-art label. Both expanded category objects retain strict validation;
unknown categories without a recognized companion remain omitted. No numeric
supplier enums or game-specific asset IDs are guessed. The exact current upstream
category combination is not captured, so its role in the live fallback remains
an inference to verify after deployment. All-black defense, original query/image
budgets and SC7 remain unchanged; no legacy-only request or retry is added.

Local81 focused image/preparation/Library cases, two-file Ruff/format and strict
mypy passed. The initial formatter found one wrapped call; its literal correction
passed. A prospective insertion was refused before write because its old span
remained. Read-only connector argument/path probes were corrected, with no change
to stored or remote state. Complete material CI and fresh wide-image readback
remain open. Local complete suites are NOT RERUN, CI-owned; no frontend, native
PDF or real200% acceptance is newly claimed by this backend-only follow-up.
Documentation review keeps the seven public entry points unchanged because the
workflow, source permissions and schema are unchanged; the primary record,
backlog and compact handoff/ledger hold the actual implementation/acceptance.

## October2 wide-image fallback follow-up

Starting pushed f6072981d1edc6f09565efa7f3d6798f24136f33. Full material CI
and deployment of the category compatibility change passed, but fresh account A
still received the nonblack264x352 portrait cover for Expedition33. The actual
upstream category combination remains unknown; no new provider request or raw
response capture was performed to guess it.

Preparation now selects one admitted artwork, otherwise one admitted wide
screenshot, otherwise the cover, from the existing bounded metadata response.
The screenshot retains its original kind and source caption. Exact game binding,
category/logo and all-black checks, byte/dimension limits, one-image preparation
budget, cache/claim behavior and token cleanup remain unchanged. A failed selected
image does not trigger another CDN request. Report/PDF and Library selection
defaults are unchanged. Invalid single-image policy combinations stop before
credentials. No schema, permission, account, report or quota change is required.

Local86 focused preparation/publication/Library cases and three-file Ruff/format
and strict mypy passed. New cases cover artwork/screenshot/cover/absent candidates,
CDN failure without retry, repeated preparation without refilling its claim and
invalid configuration before credentials. An initial interpreter probe used the
wrong distribution name; the corrected existing distribution/editable-install
preflight passed, with no dependency repair. Initial Ruff line lengths/formatting
were corrected with exact edits. A read-only guessed ledger path did not exist;
the actual indexed ledger was read. Complete local suites are NOT RERUN: material
backend/Linux+win32 typing/CLI CI owns them. No frontend/CSS changes or new real200%
claim. Fresh deployed wide-image acceptance remains open at this checkpoint.

The required public entry documents and their relocated guides were reviewed;
workflow, supplier and custody boundaries remain accurate. This primary record,
item25 backlog and the compact handoff/ledger hold the affected evidence.

### October2 hosted wide-image acceptance

Runtime material d0c28e5e5e231c65deacdf0965a8b5d237f87d44 passed complete
CI37050437628/job110982206708:10473 backend tests/two existing skips,
704-file Linux/win32 typing,910-file lint/format and both guarded CLI paths.
Frontend/extension were scope-skipped. Render deployments
 dep-davvug0jo6nc7394u4fg (material,1m53s) and
 dep-db0015mq1p3s73drlpf0 (status3c329802,1m38s) both reached Live.

After the author signed account A back in, a fresh unspaced Simplified search
returned the same Wikidata/IGDB Expedition33 identity. Selection kept completed
source statuses and showed its separate verification state. The preparation
image loaded as an actual1280x720 game screenshot in a456x256.5 CSS-pixel
contain frame, with a visible IGDB caption. The full nonblack scene is visible
without cropping or the earlier portrait-only fallback. All six source
associations were present; saved capacity remained3/5. No report was generated
or deleted, no model was called, and no extra source/debug fetch was performed.
This accepts item25's reported preparation-image case, not unrelated PDF or
Library policy and not every upstream game's media availability.

The same-tab native1920x799 PNG passed signature,13-byte IHDR, bounded149-chunk
inventory, terminal IEND and visual inspection;599506 bytes, SHA256
be0a882c2001245780aa14f292e24efd4df9e019cfdd1b86e993fe7be9a32401.
A separately verified JPEG was shown to the author; screenshots remain in the
external task evidence directory. One screenshot-save binding was absent and
one unscoped heading locator was ambiguous; neither changed product state.
The exact region-scoped keyboard action and direct evidence path resolved them.
A connector parameter probe and the relocated sample-guide path were corrected;
neither was a product failure or an acceptance pass. Real200% was not reverified
or required by this backend-only selection follow-up. Runtime suites were not
repeated for this Markdown evidence update; the above material CI remains owner.
Items24/26 accepted cases and all remaining26-item exits, including item14,
retain their actual status.
