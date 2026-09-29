# GameMarketLens whole-site and brand redesign — Phase 6G / R6

Role: implementation and acceptance snapshot for the author-approved September
27, 2026 R6 slice, prepared before material CI and delivery. Later Git/CI/deployment
outcomes belong to the compact current handoff. This record does not infer public
acceptance or author aesthetic approval. The design decision entry remains
[the brand brief](frontend-brand-brief.md).

## Authority and boundaries

Fresh native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub
agreed on 963ecfab07e8ceda7fad16452d485caa2ccceb63, tree
b1c13d59248c2c724fb757cf576ebadd9ad15381, sole parent
882e66dc4c78d4700789ec62e888cb47b51a5cec. Assigned detached worktree was clean,
main/origin ahead/behind 0/0; the conflict-free local feature is
codex/gamemarketlens-r6-redesign. Final moved-main and delivery checks remain.

The author explicitly adopted the supplied R6 document as execution instructions,
superseding earlier unexecuted website prompts. React/TypeScript/Vite remain;
Tailwind, shadcn/ui Base UI source components, Lucide and original GameMarketLens
components replaced the main site's MUI presentation across supported protected
report families. The then-retained local Legacy/MUI exception is historical:
[frontend retirement](legacy-frontend-retirement.md) removed that UI and
MUI/Emotion, and [backend retirement](legacy-backend-retirement.md) removed
exclusive old generation/capture paths. Old data/read-delete/custody survive.
Logo entered scope, superseding the brief's independent-commission statement.
The [reader-facing v6 follow-up](reader-facing-research-pdf.md) changes only the
affected PDF/Web prose and retains this design; its acceptance is separate.
No model/provider, schema, source permission, quota, session-policy, production
SQL, real identity or live research authority is added.

## Page / state / owner / migration / acceptance map

| Page and states | Business owner retained | Old presentation | New presentation | Verification owner |
| --- | --- | --- | --- | --- |
| Overview, closed, loading | App / stable AccountSessionProvider | MUI shell; state navigation | Original editorial brand composition, declarative URL navigation | App, profile, deep-link HTTP, browser |
| Search / exact candidate / conflict | GameResearchWorkspace / reportWorkflow | MUI panels and native form | Search-led identity layout; game visual/fallback; explicit selection | Identity, IME, keyboard, no implicit lookup |
| Preparation / running / failure / unknown | JointReportWorkspace and existing family workspaces | Generic panels | Identity, sources, admission, one Generate | Dispatch, capacity, source/cost, browser |
| Report / 14 sections / originals / PDF | JointReportResult and original family results | Panels and hand-written tabs | Hero, readable chapters, source-aware media/pricing, export toolbar | Original bytes, all families, PDF, focus |
| Evidence / unclaimed facts | JointEvidence / canonical projection | Long flat view | Local filters and cited-fact drawer with focus return | Every fact/claim/source, no new request |
| Library 0 / 1 / 5 / deletion | RecentReportsWorkspace | Side-by-side history panels | Designed empty state, report rows, lineage and confirmation | Capacity, owner, delete/cancel, late replies |
| Account / soft check / 401 / 409 / unknown | AccountSession / PrivateSessionGate | MUI controls/dialogs | Account page and Base UI confirmation | Epoch, hidden/inert, portal, intent once per epoch |
| C17 / unavailable / pairing / receipt / saved | Original candidates/supplement/bridge | Form panel | Distinct optional supplement steps | Exact identity, expiry, received versus saved |
| Methodology / limitations | Existing source/report contracts | No dedicated page | Plain-language product guide | Source semantics and accessible navigation |
| Brand / static / callback / PDF / extension | webBundle, loader/cache, publication, extension wire | GMI icon plus PDF wordmark | Original master and exact admitted exports | MIME/hash/closure/cache/CSP, micro sizes, PDF pages |

## Initial observations

Managed Setup schema-2 marker, six manifest digests, own Python executable,
editable direct_url, source imports and site directories passed. Both Node
dependency trees exist. Node 22.20.0, npm 10.9.3, React 19.2.7, TypeScript 5.9.3,
Vite 7.3.6 and Vitest 4.1.10 were observed. The author then explicitly approved
upgrading and aligning the system and current general Node toolchain to the latest
LTS. nvm-windows installed and selected Node 24.21.0 / npm 11.19.0; a fresh process,
executable metadata, OpenJS Authenticode signature and official SHA-256 agreed.
The first post-switch version output was 24.19.0; its cause is unknown. Subsequent
fresh-process output consistently reports 24.21.0. The executable SHA-256 is
ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32.

The proposed .nvmrc, frontend/extension engines, frontend CI and Render build pin
24.21.0. The existing Auth0 Action parity test deliberately retains its provider
Node 22 contract; no deployed Action, IaC runtime, claim or login permission is
changed. Historical version observations remain historical. React Router 8.4.0
and React 19.2.7 are compatible with the new general toolchain.

After explicit manifest/lockfile changes, the exact TOML-parsed Windows Setup
command body completed in this worktree. It rebuilt the managed Python environment
and hydrated both Node workspaces, preserved tracked diffs, and published the
schema-2 marker. Own editable Python authority and all six digests were checked
again. This is exact-body evidence, not independent lifecycle-UI dispatch evidence.
The npm install-scripts warning for esbuild was retained; no script approval policy
was changed. The installed esbuild executable reported 0.28.1 and the subsequent
protected build passed. Foundation-component typecheck also passed.

The first partially integrated protected build passed: main JS 881.59 kB, main
CSS 57.10 kB, Library JS 37.92 kB and CSS 3.26 kB. Three original synthetic SVG
scenes are separately hashed assets (1.66 / 2.02 / 2.33 kB). The 500 kB advisory
remains visible. Main-site MUI removal and final chunk review are still pending.

Original protected production build passed with the existing >500 kB advisory:
main JS 795.84 kB; Library JS 37.92 kB; main CSS 38.23 kB; Library CSS 3.26 kB.
Exact before/after inventories and final measurements remain to be recorded.

The existing App keeps research mounted through hidden, lazily visits history,
and resets navigation on hard epoch. AccountSessionBoundary owns lifecycle and
confirmation; PrivateSessionGate keeps measured geometry only during soft checks.
JointReportResult guards asynchronous original/PDF reads. These responsibilities
must survive the new routing and portal presentation.

## Reference inspection — September 27, 2026

Steam Hollow Knight store: desktop 1440 CSS px and narrow 390 CSS px captures.
Media beside concise facts, metadata/tags and differentiated long content inform
game headers and report summaries. Store transactions, community modules and
supplier content are not copied. First desktop capture repeated compositor tiles;
an explicit same-tab PNG clip corrected it. This is a reference, not product proof.

SteamDB app 730 charts: navigation initially timed out but the same tab subsequently
loaded. Actual visible page includes a high-precision-chart HTTP 403 notice and
limited/sign-in-gated chart data. No bypass or login was attempted. Compact fact
rows, left research navigation, aligned metrics and detail grouping inform the
report contents/evidence structure. Player/price curves and observed site numbers
are not product data. Product screenshots and PDF reference inspection remain.

## Working verification record — September 27, 2026

The actual protected loader accepted the 18-member build (928,257 bytes), including
self-hosted licensed fonts, the closed brand manifest and original SVG scenes.
Main JS was 721,525 bytes (205.84 kB gzip), CSS 62,174 bytes (13.05 kB gzip),
Library JS 39,720 bytes and CSS 4,802 bytes. The chunk-size advisory remains.
The focused static loader/brand/HTTP group passed 132 tests in 6.95 seconds.
Five changed backend static/test modules passed Ruff lint and format checks.
These observations precede subsequent profile-reader and spacing edits.

The first Library/static run passed 38 tests and failed one precise-date display
assertion. Exact saved/generated UTC timestamps were restored in expanded metadata.
The next focused Library/history/profile run passed 53 and failed seven assertions
around the intentionally replaced inline inspector, TOC labels and report headings.
Library (10) and historical profiles (3) passed. The new modal assertions preserve
claim/source contents, focus return, single drawer, hidden background and guarded
late results. The next profile-only run passed 46 and failed its old page-scroll
expectation; the modal now explicitly keeps report scroll while focusing its title.
The corrected profile regression passed all 47 tests in 14.73 seconds. The protected build then passed the Rollup main-entry module guard against MUI/Emotion; main JS was 729.14 kB and CSS 65.69 kB before the subsequent image bridge. No failure was retried
unchanged or relabelled as passed. Literal-edit precondition failures made no writes;
one prior deletion postcondition rejected an empty replacement after writing the
intended bytes, which were immediately read back and reviewed.

The author explicitly approved installing current-user test root fingerprint
48151943D318FE8AF3245AC6747CA4B4909027A9 until acceptance cleanup. Its expiry is
September 28 at 13:17:46Z. The real Chrome synthetic flow used the actual HTTPS BFF,
owned task PostgreSQL, signed mock OIDC, two mock model calls and bounded mock source
requests; no real provider call occurred. A synthetic joint report was saved (1/5),
with 14 chapters and 36 facts. Earlier drawer Escape/focus-return and initial Cancel
focus checks passed on that intermediate build only. Final acceptance remains open.

The author independently confirmed Chrome menu zoom 100%. A 1440-pixel test render
surface remained visible as a right-side black area in the wider native window.
Both browser viewport reset and CDP device-metrics reset were applied; zoom readback
was 1 but the compositor still reported the old bounds. Window restore/maximize was
requested because native window controls are unavailable. A fresh temporary tab
was blocked by Chrome (ERR_BLOCKED_BY_CLIENT), was not bypassed, and was closed.
The author subsequently confirmed that cancelling the Chrome debugging connection removed the black area. The original tab is left disconnected. A separate fresh review tab reports inner/outer width1536, document/scroll width1521 and DPR1.25 without viewport emulation. Capacity/action and Steam manual-input spacing are corrected. The actual full-width research screenshot is JPEG (54,206 bytes), not PNG; a separate native PNG request timed out at3s and is not accepted as evidence. Real200% is still unaccepted.

The independent saved-joint Web image bridge serves only validated bytes under an exact owner/game/canonical-hash/window capability. Default admission is absent; an explicit UI action is required. It constructs no provider client, inherits no PDF/research grant, and never accepts a client-supplied source URL. Blob URLs are revoked on hard invalidation, report change and unmount. Seventeen protected HTTP cases passed in3.31s; fourteen client/image cases plus eleven existing PDF transport cases passed in9.49s. Ruff checks and frontend typecheck passed. A partial mypy command reported sixteen unresolved test-fixture imports and one dict-inference error; the latter was corrected with an explicit type, while canonical typing validation remains open.

Author clarification: every successfully saved current joint report supports PDF export, with complete or partial coverage and with or without artwork. Missing sources, insufficient evidence and limitations remain visible. IGDB embedding in PDF is explicitly authorized as a purpose, while actual fetching retains exact scope, request, cost and safety constraints. Deleted legacy report families require no new PDF implementation. Current R6 PDF work preserves full saved claim statements and aligns cover, page furniture and provenance with the original R6 mark.

## Additional working evidence — September 27–28, 2026

The current-joint PDF group passed 31 tests, including successful partial/no-image
HTTP export, immutable originals, full saved claim text and renderer bounds.
Three PDF editions (artwork, partial cover, bilingual no-image) produced 60 pages;
every page was rendered by Poppler and visually reviewed. These are synthetic
coverage samples, not three independently researched games. The bridge/runtime/
route group passed 33 tests; source-only typing passed seven changed source files.

The first route/account group passed 15 and failed 5 (four obsolete account-disclosure
assertions and a Library focus regression). Routing-aware assertions and production
focus return were corrected; the next focused group passed 15, including three new
initial deep-link/owner-change cases. The separate session-boundary seven passed
in the first run. Callback branding passed 33 tests; its one Ruff line-length error
was corrected without changing rendered bytes and lint now passes.

The author requested game-related background patterns. Two original static SVGs
combine isometric level platforms, paths and pixel nodes; together they are 2,870
bytes. Light paper margins and dark hero/footer furniture use separately graded
contrast. No provider call, remote image, script or animation is added. Desktop
width 1536 and independent 320/390/640 CSS-pixel checks had no horizontal overflow.
Native PNG captures were verified by signature; the final research screenshot is
263,002 bytes, SHA256 850d710ed09b26e6a1fd41ae29c27092915a1a1951441767223c0f2d1f6e4a3f.
A capture made immediately after resizing showed stale compositor contents; a
subsequent settled capture was checked against the actual Research DOM. Temporary
device metrics were cleared and that test tab closed. The original black-area tab
remains disconnected. IAB rejected the local certificate; no warning was bypassed.

One restart used an unintended local-profile build; the protected loader correctly
rejected it. The corrected protected build was admitted (20 members, 947,181 bytes).
The verification launcher now checks bundle admission before task database setup.
Subsequent protected builds retain the MUI/Emotion guard and 500 kB chunk advisory.

The author explicitly confirmed Chrome menu 200% before in-page acceptance.
Supporting measurements were inner 768, outer 1536, DPR 2.5 and document/scroll 760;
these measurements are not independent zoom proof. Research search, Steam
candidate confirmation, generation and report reopening worked. Evidence Escape
returned focus to its citation, and delete Cancel received initial focus and
returned focus to its opener. The deletion was cancelled. The 200% check discovered
that the portal's content-box outer size exceeded a short viewport. Border-box was
added to the dialog itself. On the corrected protected build, the 200% delete and
session-revocation dialogs fit the 347 CSS-pixel-high viewport (top 16, bottom
331.6). Cancel received initial focus; Tab reached the confirmation control and
Escape returned focus to the opener. Neither destructive action was submitted.
Report tab keyboard switching, local stream filtering, Methodology and Account
also reflowed without horizontal overflow. Deep-scroll screenshot attempts timed
out; one blank JPEG was explicitly rejected. A valid homepage JPEG was inspected.
The author then confirmed restoring Chrome menu zoom to 100%.

A saved synthetic current joint report exported a 22-page, zero-image PDF through
Chrome into the resolved Windows Downloads Known Folder. Bytes 113,438;
SHA256 788a67a7835636fc1a76deb61fadcf2bc86d44c5ad01d2e414e0b04c17980df9.
The private presentation request returned 404 and PDF returned 200 with all three
no-store headers. Branding appears on every page; limitations and insufficient
sections remain. Download-event automation timed out and reset the browser tool;
new file bytes and the HTTP receipt independently establish disk delivery. No
second download was attempted. Source/model counts remained 16 synthetic requests/
2 synthetic model calls, real provider calls 0. Native Save As is not established.
All 22 downloaded PDF pages were subsequently rendered with Poppler and visually
inspected, including source appendix and final publication page. No clipping or
blank page was observed. Saved synthetic source statements retain their original
content, including JSON-like statements; the publication does not rewrite them.

A later saved report's canonical Markdown and JSON also downloaded through Chrome
into the resolved Known Folder. Markdown: 21,971 bytes, SHA256
bd44b42f343fbe5750331fb33dba944ad1cd0912595623d6e9adc8b1151ff94f;
JSON: 114,785 bytes, SHA256
a83823b3b52a379044b9ee0cdc85b2d3405ab6b58329c121b8c07898c1a689b3.
The downloaded JSON contains all fourteen sections and its Markdown projection
matches the separate Markdown file byte for byte. This is disk-delivery evidence,
not native Save As evidence.

The portable brand generator reproduces 35 assets plus their inventory exactly,
using the managed pinned dependencies and repository font, with no network access.
It only writes a new repository-external directory. The asset usage guide records
clear space, micro sizes, colors, typography, background treatment and installation
boundaries. History metadata now collapses behind an explicit disclosure so the
report reading view has less administrative material before it; exact metadata
remains available. Route announcements now identify Library/report views correctly.

Extension branding and visible destination/status copy are aligned. Typecheck,
all 129 tests and both formal/acceptance builds passed. Permissions, exact origins,
wire identifiers and explicit-send semantics remain unchanged; no extension was
installed or reloaded. Research step 03 now follows successful joint completion;
IME confirmation Enter remains local. The focused research/history group passed 36
and failed 2 obsolete presentation expectations; both corrected cases passed the
focused rerun. This is not a new full-suite pass. Literal-edit precondition
failures made no writes. Full material CI remains pending.

The author requested consolidated account controls, visible header sign-in state,
and an original scrolling home game ribbon. Account carries a compact state label;
controls live on its page and the stray left border is removed. Ordinary foreground
checks keep the status/focus target mounted outside layout without internal trigger
messages. Private content still immediately hides/inerts. Unavailable has one
explanation and a right-aligned retry, wrapping on narrow screens. Explicit retry
retains its geometry while busy. No auth, renewal, permission or polling rule changes.

The 1.89 kB original SVG ribbon repeats in 80 seconds, pauses by keyboard button,
pointer hover and offscreen state, and stops under reduced motion. Native Chrome
verified keyboard Enter pause and reduced-motion suppression; the override was
cleared. The latest protected desktop failure/retry check measured a stable 77.5
CSS-pixel notice through a delayed request; it disappeared after confirmation.
The duplicate message was absent and the Account border was 0px. A 390px check
found a header overflow from the new status label; narrow navigation was corrected
to equal columns with complete text. Corrected native widths 320/390/640/1024/1440
had equal document/scroll widths. At 320, logo and status retained a 9px gap.

The preceding task-PG run filled five slots with synthetic UI-generated joint
reports; generation disabled at 5/5 and no deletion was submitted. Owner B saw 0/5,
and a direct A report route stayed unavailable with no report-detail request between
B sign-in and subsequent logout. Return to Library and the branded cancelled-login
401 worked. Final counts: 80 synthetic source requests, 10 synthetic model calls,
real provider calls 0. Stale Library capacity on reentry was corrected by refreshing
on entry. A focused run passed 12 and failed one short route wait; awaiting actual
destination completion with a local 3-second query budget corrected it. The next
four-file group passed 30. Header-state tests passed 9; quiet-check/session tests
passed 24; unavailable/retry plus boundary passed 17 in 10.71 seconds. Existing
private visibility, geometry, focus and single-flight assertions remain.

Protected TypeScript/build passed with the MUI/Emotion exclusion guard and retained
500 kB advisory. The prior main assets were 735.18 kB JS (209.31 gzip), 69.49 kB
CSS (14.64 gzip), plus separate Library chunk. These are focused local results.
Three fictional browser scopes use UI-saved originals and exact-hash visual grants.
First launch failed before serving: strict Python validation rejected JSON lists
for tuple fields. Strict JSON validation corrected all three scopes; the next
protected server started. Literal-edit preconditions rejected retained-old-text
insertions before writes; corrected boundaries preserve prior content.

The author then requested a separate Account link with plain state text beside it.
The focused Account/routes group passed 12 tests in 9.49 seconds. Account now shares
navigation default, hover, active and focus rules. Its redundant 0.75rem left margin
was removed. Actual desktop gaps between all four links are 4.8px; defaults have
transparent backgrounds, 0px borders and the same color. Protected build passed:
735,265-byte main JS, 69.62 kB CSS. One mistaken environment name produced a local
build, not protected evidence; the explicit protected rebuild passed. That local
bundle was never served. After explicit user confirmation of Chrome menu 200%,
the final header passed at 768 CSS pixels: all three link gaps 4.8px, document
client/scroll width 760, status separate and no overlap. Research/Library/
Methodology had no horizontal overflow. The sensitive dialog fit the 319px-high
viewport with internal scrolling; Tab reached confirmation and Escape returned
focus to its trigger. Console warnings/errors were empty. The user then confirmed
restoration to 100%. No viewport proxy is presented as real zoom proof.

Native sample 11 loaded artwork, but its PDF had no image: the verifier consumed
one-use asset preparation for the web view. This remains a failed artwork
expectation. Web and PDF now have separate bounded preparations of the same exact
owner/original grant, at most five synthetic calls each. Sample 12 then completed
Clockwork Orchard search, manual Steam confirmation, generation, save and reopening.
Native JSON: 114,795 bytes, SHA256
a89acd630adb11eb5bd9ecbbeb5b64ff62ae8e77d73880ec8475b3ec28edd4ea.
Native artwork PDF: 181,169 bytes, SHA256
970d940f9d472f41f20cef4e4af03487b0aa8c9c2fa5699675284fc89a74fc8b,
22 pages, artwork plus mask on its first page. Direct reload retained fourteen
sections and loaded no image before the explicit action. C17 reached waiting for
explicit send and was cancelled; no extension send occurred.

Native sample 13 saved/reopened Harbour of Paper with Wikidata missing/upstream
unavailable and partial OpenCritic evidence. JSON: 96,163 bytes, SHA256
9516687e812a0f76ab32b053af67f6b1ce67868c2d656b226ed32e01eb3b776a.
PDF: 124,030 bytes, SHA256
3be3e6c2a50c5592c67a4146529f79ada95cae8472f0fb5d19ba905387bf48e4,
18 pages, one cover image, all fourteen sections and missing/insufficient limits.

Native sample 14 saved/reopened a bilingual long-title game with no images and no
ITAD offers. An initial query outside its exact admitted title/language failed
safely with research_cost_unavailable; correcting the query to the configured
identity succeeded without changing permission. JSON: 104,226 bytes, SHA256
289d80806533fddfc689202d010fccb4efb76b90443170aff76b27d8ec417cf6.
PDF: 109,818 bytes, SHA256
28ead734cde4a1e50b0694820230777d5977720b9d3c965d9bf3633846a212cd,
20 pages, zero images. The complete bilingual title wraps, and absent prices and
source/section limitations remain. An exact raw-text phrase check first failed
at a PDF line break; inspection confirmed the complete title and whitespace-
normalized checking passed. This is a verification-query correction.

Every page of the three successful native PDFs was rendered with Poppler and
visually inspected (60 pages total); no clipping or blank page was observed.
Each run used 16 synthetic source requests and two model calls; the image cases
used ten visual calls each, and no-image used zero. Real provider calls were zero.
All three sessions signed out normally and servers exited 0. PDF/presentation
responses retained all three no-store headers. Disk readback used the resolved
Windows Downloads Known Folder; native Save As is not established.

A single cold-cache local HTTPS homepage observation measured DCL 180.5ms,
load 306.5ms and FCP 260ms; this is not a production SLA. Main JS was 735,265 bytes
and CSS 69,727 before final Account simplification. The preserved old bundle
inventory has 795,835-byte main JS; equivalent old browser timing was not captured.
A foreground-tab automation attempt observed both documents hidden and is NOT a
tab-return pass. Its temporary network latency was cleared and helper tab closed.

The author requested the website game pattern in PDF. Template v4 uses fixed
ReportLab vectors, pale clipped page margins and stronger no-artwork cover
geometry, with no new image/provider request. Initial import ordering and long
lines failed Ruff; exact corrections passed lint/format. PDF unit tests passed
26 in 9.31 seconds. Three local re-renders of the actual saved synthetic originals
retained their canonical hashes, source/section limitations and 22/18/20 page
counts. All 60 pages were inspected with Poppler; no overlap, clipping or blank
page was observed. Original native downloads remain unchanged. A fresh task-PG/HTTPS run then saved
and reopened report-e90e1069d8ab through the actual UI. Native PDF is 127,551 bytes,
SHA256 79973bed9fc8030e4928f51ca7a0c81baa887daf5a6eff6b193df8a2a2aed973;
canonical JSON is 104,226 bytes, SHA256
6b6a3ddb18556fd0e26bb61571413d86f6963d42dbf3ba92cc754c7f1d29bd76.
The downloaded PDF has 20 pages, zero images and v4 metadata; reproduction from
that original and export timestamp matched every byte. Its rendered cover was
inspected. PDF POST returned 200 with all three no-store headers. Counts remained
16 synthetic source/two model/zero visual/zero real calls after export.

A refreshed native fetch, FETCH_HEAD/main/origin/main/direct remote and GitHub
connector still agreed on the initial authority at 18:03Z on September 27.
PNG screenshot attempts without a settled explicit clip timed out; a viewport
(non-surface) request was unsupported. A bounded same-tab explicit clip produced
valid 1920x799 PNG with verified signature/IHDR/chunks/hash. Failed captures are
not accepted frames, and no JPEG was converted into PNG evidence.

## Final local acceptance snapshot — September 27, 2026

The PDF-pattern HTTP group passed 5 tests in 12.18s; focused publication typing
passed 3 source files. These supplement the 26 PDF unit cases and 60-page visual
review above. Fresh-auth navigation returned to a distinct confirmation dialog;
Cancel had initial focus and cancellation submitted no revocation. The author
confirmed the actual Chrome tab favicon shows the new teal cut-aperture G. This
is user-observed browser chrome, not an automated favicon screenshot.

Final run 16 reached five saved reports through five explicit UI generations.
At 5/5 Generate was disabled; all five originals remained. Counts were 80
synthetic source requests, 10 synthetic model calls, zero visual and zero real
provider calls. An exact-text wait failed at 4/5 because the UI adds the correct
one-space-left sentence; fresh DOM established the successful save before the
fifth action. No generation was repeated to resolve that locator mismatch.

A real second tab signed out the shared session. The first tab's private report
and Evidence controls disappeared and its URL became /research. Owner B had 0/5;
A's exact report URL displayed unavailable without exposing the original. Both
accounts were signed out through the normal confirmation flow. Final 390px home
and report checks had client/scroll width 375; 320/640 evidence checks had 305/625
respectively with no horizontal overflow. The 320px drawer scrolled internally;
Escape returned focus to Inspect evidence. Temporary metrics were cleared and
the helper tab closed. Browser console warning/error collection was empty.

Two foreground-switch attempts observed both documents hidden: they are NOT
native foreground-return passes. Cross-tab sign-out above is separate evidence.
A final offline-emulation attempt did not produce an unavailable state; it was
cleared and is NOT a new unavailable pass. Earlier explicit unavailable/retry
native evidence and focused tests remain. Mouse-command timeouts were retained;
a fresh DOM plus keyboard interaction recovered navigation without repeating a
mutation. A late revocation-intent read returned 403 and was shown as unavailable
action; no automatic revocation occurred. Normal sign-out then returned 200.
The first repeated interpreter preflight used the wrong distribution name;
reading pyproject.toml and checking its actual name passed the existing editable
installation. No dependency repair or environment mutation was performed.

## Visual review and screenshot index

Two independent review dimensions were applied to the actual application:

| Page | Product structure review | Detail review and correction |
| --- | --- | --- |
| Home | One research entry, illustrated game atmosphere, clear eligibility boundary | Original worlds, margin motifs and pausable ribbon; separate status, matching navigation defaults and equal gaps; 390px becomes a vertical composition |
| Search / preparation | Search is distinct from model work; exact identity precedes one Generate | Removed competing intro cards; separated capacity tools; aligned Steam input/action; long bilingual identity wraps |
| Report | Reading hero, chapter navigation, differentiated criticism/pricing, explicit limits | Opaque reading surface, tabular metrics, rounded display values with canonical precision retained; missing prices stay a complete section |
| Evidence | Every retained fact is searchable, including unclaimed facts | Local stream filters and a single source/fact/claim drawer; 320px internal scrolling and Escape focus return |
| Library | 0/1/5 states, explicit open/delete and lineage | Report rows replace generic card repetition; exact timestamps behind disclosure; no image still has a purposeful identity block |
| Account / errors | One Account destination; state is separate from controls | Removed duplicate permanent strip and left border; quiet routine checks; one retry explanation; 200% dialog border-box and internal scrolling |
| C17 | Optional supplement remains separate from Generate and persistence | Manual identity and explicit waiting/sending/received/saved wording retained; no extension is required for an ordinary report |
| PDF / brand | Same original identity on web, callback, publication and extension assets | 16/24/32/48 comparison, no-image cover, restrained vector margins and all-page inspection; no text overlap |

Reference mapping: Steam's game-media/facts organization informed the report
hero and preparation identity. SteamDB's compact navigation and aligned data
informed chapter contents, source coverage and critic/price layouts. Original
fictional illustrations carry atmosphere but are explicitly not supplier art or
research. Neither reference's marks, transaction flow nor numerical data was copied.

The author-supplied [earlier R6 research screen](../assets/r6/earlier-r6-research-author.png)
and [final search](../assets/r6/search.jpg) show this task's spacing/hierarchy
correction. This is NOT a main-baseline comparison. A true pre-redesign browser
capture was not obtained; original-main bundle measurements were retained.
All final images below came after production-code freeze, from the real protected
application with synthetic identities/sources. Images retain their actual format;
[the manifest](../assets/r6/manifest.json) records signature-validated dimensions,
lengths and hashes. PNG chunks/CRC/IHDR were checked; no JPEG conversion occurred.
No real account/report, credential, unrelated tab or private provider input is shown.

| Required view | Actual frame |
| --- | --- |
| Home desktop / mobile | [Desktop](../assets/r6/home-desktop.jpg), [390px full page](../assets/r6/home-mobile.jpg) |
| Search / confirmation / preparation / running | [Search](../assets/r6/search.jpg), [Steam confirmation](../assets/r6/steam-confirmation.jpg), [Preparation](../assets/r6/preparation.jpg), [Running](../assets/r6/research-running.jpg) |
| Report hero / critics / prices / final chapters | [Hero PNG](../assets/r6/report-hero-clip.png), [Critic metrics](../assets/r6/critic-metrics.jpg), [Missing prices](../assets/r6/pricing-missing.jpg), [Chapters 13–14](../assets/r6/last-chapters.jpg) |
| Evidence / drawer | [Filters](../assets/r6/evidence-filters.jpg), [Drawer](../assets/r6/evidence-drawer.jpg), [320px drawer](../assets/r6/evidence-drawer-320.jpg) |
| Library empty / full | [0/5](../assets/r6/library-empty.jpg), [5/5 full page](../assets/r6/library-full-page.jpg) |
| Account / sensitive confirmation | [Account](../assets/r6/account-desktop.jpg), [Fresh sign-in required](../assets/r6/sensitive-fresh-required.jpg), [Return confirmation](../assets/r6/sensitive-return-confirm.jpg) |
| C17 / closed / other owner | [Waiting for explicit Send](../assets/r6/c17-waiting.jpg), [Registration closed](../assets/r6/registration-closed.jpg), [Signed out](../assets/r6/signed-out.jpg), [Other owner](../assets/r6/other-owner.jpg) |
| Favicon and brand directions | [Original brand board](../../frontend/brand/comparison-board.png), [exports and exact-size inventory](../../frontend/brand/README.md); actual favicon confirmed by the author |

Remaining visual qualifications: report limitations are intentionally dense; saved
synthetic model statements can contain JSON-like text and were not rewritten for
appearance. Explicit cancelled-session feedback can remain until the next check.
The original-main same-size screenshot and a valid automated native foreground
switch observation are absent. Author aesthetic approval remains unclaimed.

## Migration, build and verification ownership

The protected main entry no longer imports MUI/Emotion or AppThemeProvider.
A Rollup resolved-module guard rejects either library in the main graph; source
search hits in that build guard are literal checks, not runtime imports. New
buttons/dialogs adapt shadcn Base UI source conventions; custom surface/input,
SiteFrame, preparation, report headers, source coverage, evidence explorers and
Library rows use GameMarketLens styles. The router preserves the original
AccountSession, PrivateSessionGate, transport and workflow owners. Research
remains mounted while hidden; Library stays lazy; hard epochs clear private URLs.

Historical September27 inventory, superseded by frontend retirement:
MUI/Emotion was then installed for opt-in local Legacy only:
AnalysisExamplesWorkspace, AdvancedToolsWorkspace, CompletedResultPanel,
CustomAnalysisWorkspace, ExamplesAndDemosWorkspace,
ExactIgdbCompatibilityWorkspace, GameIdentityDiagnostics, GameIdentityPanel,
LegacyWorkbenchApp, ManualIntakeBatchEntryPanels, ManualIntakeCandidateCards,
ManualIntakeWorkspace, ProgressiveGameIdentityPanel, SavedWorkWorkspace,
SteamNewsSourceCandidatePanel, StructuredResultReview and theme/AppThemeProvider.
Associated Legacy tests/theme files also remained at that checkpoint; the
exclusive files and entry/theme/reset were subsequently retired. Tailwind
Preflight is not imported; main reset/type rules remain scoped to .gml-root and
.gml-dialog. Current material CI covers the retained compatibility and rejected
retired routes, not continued support for this historical Legacy inventory.

| Asset | Original protected build bytes | Final protected build bytes |
| --- | ---: | ---: |
| Main JS | 795835 | 735265 |
| Main CSS | 38231 | 69622 |
| Lazy Library JS | 37920 | 39861 |
| Lazy Library CSS | 3258 | 4802 |

Main JS is 7.61% smaller; the added CSS covers the full visual system. The final
21-member bundle remains within existing file/count/total limits. Self-hosted
fonts, eight fixed public aliases and hashed SVG assets are included in reference
closure. Private image/PDF requests preserve no-store and exact owner/scope
checks; public hashed immutable caching is separate. Strict CSP has no external
font or added unsafe-eval authority. The >500kB Vite advisory remains unresolved;
no unsupported performance score is claimed. The earlier single cold-cache local
FCP 260ms is observational and has no equivalent original-main browser baseline.

| Acceptance concern | Current evidence / complete gate owner |
| --- | --- |
| Anonymous/closed/normal, 0/1/5, bilingual title | Native final frames and saved task-PG originals above; Account/routes and capacity tests |
| Explicit search/identity/Generate, full/partial/insufficient | Native three admitted fictional scopes; source/model counters; profile regression 47 passed |
| Failure/unknown/no automatic cost replay | JointReportWorkspace, accountErrorSemantics, bffTransport and settlement regressions; full matrix in material CI |
| Save/reopen/14 chapters/Evidence/PDF/originals | Three native PDF/JSON cases, separate Markdown byte match, native v4 PDF deterministic byte match |
| Delete/cancel, owner isolation | Native cancel/focus and owner B rejection; destructive confirmation endpoint tests, no real deletion |
| 401/409/403/429/503, fresh return, expired portals | Native cross-tab hard reset, fresh return/cancel and denied intent; focused Account/boundary tests; complete status/expiry cases in CI |
| Late replies, StrictMode, navigation/deep links | New App.routes tests, image late-reply tests, native direct reload and cross-tab sign-out; complete back/forward/shared suite in CI |
| C17 wrong/expired/received versus saved | Native manual confirmation/wait/cancel; JointSteamSupplementPanel, jointSteamSupplement and steamCandidates cases; extension 129 tests passed |
| No images / bounded imagery / malformed images | Native two image cases plus no-image case; bridge HTTP 17 and client 14 passed; strict PDF safe-image cases |
| Private caching / 404 / callback / static closure | HTTP static/brand 132, bridge/runtime/routes 33 and callback 33 passed; native no-store receipts |
| Keyboard / focus / reflow / real 200% | Native final 320/390/640 and author-established 200%; user restored 100%; keyboard drawer/dialog focus verified |
| Brand / favicon / PDF | 35 byte-reproduced assets, dimensions/MIME/closure tests, author-confirmed tab favicon, rendered PDFs |
| Complete backend/types/CLI/frontend/loader | NOT RERUN locally — actual material CI owns these gates; no older green CI is substituted |

The focused results above do not become a complete test pass until the actual
material run succeeds. Full extension typecheck/tests/formal and harness builds
already passed locally because its branding changed. Native extension reload,
hosted Send, external Auth0 logo/email-template installation, live IGDB acquisition,
production account/PDF actions and Native Save As were NOT RUN and are not claimed.
The R6 asset package does not grant those external operations.

## Documentation and retained responsibility review

AGENTS, handoff, root/backend/frontend/extension READMEs, architecture, positioning,
walkthrough, sample guidance, runtime baseline and responsibilities were reviewed.
The removed docs/sample_report.md path resolves to the maintained legacy sample;
its historical mock contract and compatibility redirect pages need no rewrite.
Affected current guides now describe the actual routes, stack, immutable exports
and independently admitted visuals. This primary record owns detailed failures;
handoff/ledger receive only compact delivery status.

Fresh UTC classification at 2026-09-27T18:41:10Z: original September25,26,27 16:00Z
custody deadlines are reached; September28,30 and October02,03 16:00Z deadlines
remain future. Expiry is not deletion or extension. Both independent Neon groups
retain unknown terminal states; Reviews receipt location remains unresolved;
policy-blocked directories are not bypassed; D1–D4 remain deleted and baseline/
final-files deadlines remain independently unknown. No private original was read,
copied, disposed or retained under a new period for this redesign.

## Material delivery gates

Initial material21f3b9f was pushed by direct FF on September27 18:44Z. Actual
CI36341770202/job108683130044 failed at complete mypy: five typed-dataclass
argument errors in test_bff_report_presentation.py:190. The test's generic
object-valued keyword dictionary lost VisualAdmission field types. Correction
uses explicitly typed invalid VisualAdmission instances and retains every
parameter, owner/hash/window/permission/image assertion and production byte.
The first focused mypy command selected only the integration file, omitting the
repository src/test discovery roots; it produced142 import/Any errors and did
not constitute a source regression or an environment repair. Correct canonical
local win32 mypy src tests passed all580 files; Ruff check/format and the same17
HTTP/admission tests passed (1.97s). Full corrected material CI remains required,
including frontend-all and extension; skipped steps are never passes.

Correction f823aa2 CI36342319968/job108684680548 passed typing but failed nine
backend cases: six older inventory tests still expected counts before the one
GET /api/v1/reports/{report_id}/presentation operation. The full result was9768
passed, nine failed, two existing skips in281.51s. Corrections retain exact counts,
assert the added GET explicitly and preserve factory-zero-evaluation, optional
route differences and disabled-mode checks. The six affected files passed312
local cases in13.22s plus Ruff format/check. Queued full dispatch36342372766 was
cancelled after this deterministic failure became known, not counted as a pass.
No runtime policy, test worker, assertion scope or classifier was weakened.

Correction fadaf61 backend-only CI36342954811/job108686476828 passed9777
backend/two existing skips, both580-file typing targets,729-file Ruff and all
seven offline CLI paths. Its frontend/extension steps were SKIPPED. Full dispatch
CI36343031166/job108687942268 then passed those backend gates but failed23 of
1305 frontend tests (76 files passed, nine failed). Build/loader/extension did
not run after this failure. Twenty-two cases retained replaced brand copy,
homepage-as-research assumptions, removed navigation buttons or inline-evidence
structure. One real regression issued two history refreshes when returning from
a saved reader through Research to Library. Clearing the old reader identity
in the activation effect now leaves exactly one reentry refresh; the existing
request-count assertion remains two total list calls, not relaxed to three.

Tests now navigate through the actual Research/Library/Account links. Evidence
checks use the portaled drawer, verify focus return and identical evidence after
an assisted-generation failure, and require immediate private-drawer removal on
session checking with explicit reopening after confirmation. All original hard
invalidation, no replay, request-count and source limits remain. The first local
nine-file run passed101 and failed eight because three boundary-wrapped fixtures
queried navigation before asynchronous authentication mounted App. Waiting for
the actual accessible link corrected those fixtures. The other six files passed
52 cases unchanged; the corrected three plus Library and URL-navigation owners
passed70 cases (five files,18.67s). Per-worktree process preflights found zero
Vitest invocations before each launch. Workers/isolation/retries/budgets and the
classifier are unchanged. Protected production typecheck/build passed; its main
bundle remains735265 bytes and the lazy Library chunk is39878 bytes. Existing
Vite >500kB advisory remains. Complete corrected material CI is still required.

Cleanup on September27 19:03Z: all13 exact task-labeled R6 PostgreSQL containers
stopped with exit0; synthetic volumes/evidence remain. Final HTTPS server exited0,
task tab closed, metrics/network overrides cleared, and task TLS private key was
removed without reading it. PowerShell root-certificate removal could not display
the Windows root-store confirmation; certutil opened that confirmation. Following
the author's acknowledgement, certutil exited0 and CurrentUser Root absence was
verified for48151943D318FE8AF3245AC6747CA4B4909027A9. Public certificate receipts
remain; no private production object or unrelated container was cleaned.

Local implementation, three vertical samples, final screenshot inventory, native
PDF v4 and real-200% acceptance are recorded above with their exact limitations.
At this snapshot material CI, native/connector final delivery reconciliation and
normal checksPass deployment readback have not yet run. Current handoff records
their subsequent actual outcomes. No screenshot or historical green check is
substituted for these gates. Author visual approval and wider R6 human/game
acceptance remain distinct from this implementation.

Schema r5na0027, V2 30m/4h, sensitive 300s, required 600s, security 3000GET/24token,
8 in flight/1s permits, actual 86400s token observation, source/cost settlement,
ten families, combined IGDB+Wikidata, joint14, C17, five slots/no eviction, and
closed research/signup remain their existing adopted contracts. No custody is
extended or disposed. A–I/seven workstreams/R1–R8 remain; G17AH is sole34-row/DA;
G17AG amended-byte regression is OMITTED BY USER — NOT PASSED; generic proof
scheduled=0; this slice has no executable tag or Release specification.

## R6 follow-up — public brand copy, September 28, 2026

Role: bounded implementation/acceptance addendum. The author explicitly approved
cleaning residual GMI interface wording after the mobile Account screenshot.
Fresh native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub
agreed on7bca87e2e69a2dacf885e1aca3481a8cff2efd4a, tree
5b85a36d765c33ebb7b763af6da3f6abaf2afb6d, parent1113dd5. The existing clean
codex/gamemarketlens-r6-redesign worktree/branch is reused.

Account help had retained old copy, and PublicSignup still asserted that copy.
Five frontend owners now use GameMarketLens for account/verification/activation/
recovery help, Steam handoff instructions, report disclosures and joint receipt/
expiry messages. Four extension owners align target/permission/pairing errors
and offline diagnostic display wording. The report-workflow guide names the
actual receipt label. Only display strings change. Account regression assertions
cover both open and closed signup help and reject the standalone old brand.
Bridge protocol names, origin allowlists, CSRF headers, environment/package names,
canonical reuse-note validation and fixtures, immutable saved originals, local
Legacy identity and historical records remain unchanged. No blanket substitution
was applied to report data or engineering identifiers.

Local verification owners: PublicSignup, JointSteamSupplementPanel,
SteamBrowserHandoffWorkspace, AutomaticReportRegenerationWorkspace and
steamBrowserHandoffResult passed40 tests/five files in16.10s. Extension bridge,
readiness, offline diagnostics, chromium adapter and hosted-target tests passed60
cases/five files in2.47s. Process preflights found zero worktree Vitest processes;
canonical worker/isolation/retry settings remain unchanged. Protected frontend
and extension typechecks/builds passed. Main JS is735415 bytes and lazy Library
JS39889 bytes; CSS remains69622/4802 bytes. The >500kB advisory remains. Complete applicable
suites are NOT RERUN locally — CI-owned. Fresh material CI and normal deployment
readback are pending at this pre-commit snapshot; their completed outcomes belong
to the compact current handoff.

Preparation evidence: the first authority probe used an incorrect distribution
name and failed without changing the environment. After reading pyproject,
interpreter/editable/import/site checks passed. An extra all-six-digest assertion
then detected the Setup marker's older backend README digest; native diff showed
only the already-delivered R6 prose update. All five dependency manifests match,
the schema-2 marker and both dependency trees exist, and no install/repair or
marker rewrite occurred. One edit-helper new-fragment uniqueness check matched
the same assertion in two intended test branches after writing. Immediate full
diff and unique surrounding-context checks confirmed the exact intended bytes;
no repeated write or product-test retry was used.

This copy-only addendum changes no CSS, typography, layout, breakpoint, navigation,
interaction or dialog. It does not trigger a new mandatory real200% gate under
browser-and-temp-verification; the earlier user-established R6 zoom evidence is
historical, not a new pass. Native extension reload/Send and private report flows
are NOT RERUN. No production login, source/model call, registration/research
opening, schema migration, Node/configuration change or retained-object disposal
is authorized by these wording changes. The prior R6 human/visual/production
limits, including Render Node-version synchronization, remain open.
