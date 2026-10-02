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
retention contracts remain accurate. The separate item26 recovery/hardening
and item14 translation work remain open.
