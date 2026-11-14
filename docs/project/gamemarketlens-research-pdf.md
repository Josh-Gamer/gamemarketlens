# GameMarketLens branded research PDF — Phase 6G / R4–R6

Role: dated implementation and acceptance record for the author-approved
2026-09-27 PDF slice. Later whole-site/interface revisions and separately approved
live image/cache evidence retain their own dates and limits in the linked records.
The [September29 reader-facing v6 record](reader-facing-research-pdf.md) supersedes
only the requirement to print every raw structured claim verbatim in the reading
body. Complete semantic content, original byte/hash and strict canonical
integrity, classifications, evidence mappings and saved limitations remain
mandatory. The linked slice separately records September29 unchanged-original,
29-page no-image conversion and author reading/native-link acceptance. This history
and the earlier image aesthetic approval do not establish those v6 observations.
The [September30 cover follow-up](reader-facing-research-pdf.md#september30-cover-navigation-and-metadata-follow-up)
uses presentation template v7 for body-reading destinations and bounded metadata;
its original/native acceptance remains separate from every historical PDF.
The [October1 v8 export follow-up](report-export-filenames-screenshots.md) adds
game-named files and prioritizes multiple distinct screenshots within the same
three-image budget, superseding only the earlier one-image-per-role selection.

## Authority and scope

Initial native fetch/FETCH_HEAD/local main/origin/main/direct remote and GitHub
agreed on `69fd984c88587665dc7a8f711f565689dacb9069`, tree
`1effec9739850c32913568d9044463d3189a4019`, sole parent
`72c2523973226afdeb1a94058281b44c6dbd1ed7`. Assigned clean detached worktree
created the sole local `codex/gamemarketlens-research-pdf` branch. An intermediate
fresh native fetch and direct remote still agreed. Delivery/end checks remain.
Prior accepted material `f56d5ce163179f67a2d46b6fb590545086e9bda8`, material CI
36264347916 and status CI 36279695446 are historical acceptance, not this slice.

GameMarketLens and https://gamemarketlens.com are adopted for public publication.
Engineering identifiers, canonical schemas, report families and security
configuration retain their names. At this historical checkpoint, the
[brand brief](frontend-brand-brief.md) selected the whole-site redesign next;
the later [delivered redesign](gamemarketlens-website-redesign.md) and
[interface preferences](gamemarketlens-interface-preferences.md) own that work.
It is not an outstanding instruction to rebuild the site.

## Reference learning and design

The three author-supplied private PDFs were rendered and their actual first/only
pages inspected: Atomic Heart (540 × 1332 pt), Hogwarts Legacy (540 × 2324 pt),
and Goose Goose Duck (540 × 1218 pt). Borrowed ideas: strong hero image and title,
compact metadata band, independent nutshell, clear section hierarchy, evidence
blocks and breathing space. A4 pagination replaces the references’ long canvas.
No reference screenshots, internal findings, email addresses, Ubisoft/CMK/BPM
marks, internal-use labels, extracted artwork or fonts enter this repository.

The controlled `publication/brand-tokens.json` defines navy, cyan, paper, neutral
body, restrained warning and three game accents. The first template uses a
wordmark, a masked artwork hero or proportionate portrait cover, an executive
brief, contents, fourteen ordered chapters and sources/evidence appendix.
Body is selectable vector text with 11 pt reading text and 8.5–9 pt captions.
No market score, invented chart or additional LLM summary is introduced.

| Private reference / inspected page | Applied information-design idea |
| --- | --- |
| Atomic Heart / 1 | Hero/title contrast and compact game-information band |
| Hogwarts Legacy / 1 | Distinct nutshell and strong section hierarchy |
| Goose Goose Duck / 1 | Short evidence blocks and deliberate whitespace |

The independent A4 template uses licensed fonts and original synthetic test art.
It copies none of the reference assets, internal data or organizational marks.

## Implementation boundaries

One ReportLab 5.0.1 / Pillow 12.3.0 engine consumes a closed deterministic
publication projection of strict saved joint canonical bytes. JSON/Markdown
renderers and historical schemas are unchanged. Other families retain original
downloads; their PDF response is explicitly unsupported. Full claims and saved
limitations remain. Highlights are selected complete saved findings with links;
no clipped half-claim is substituted for a qualification. Source/fact/claim
markers link to the appendix, including facts not selected into claims.
Hosted PDFs with a validated protected Evidence link show an exactly shared
retained source passage once, with local links in both directions. Source,
time, scope and qualifications remain visible; differing evidence stays separate.
Repeated technical fingerprints remain available in saved Evidence and original
exports. Standalone PDFs retain the full inline form. This presentation does not
alter saved bytes or reduce the reading font size.

Embedded fonts are renamed GMLText and GMLDisplay derivatives of official
Noto Sans SC 2.004 under OFL-1.1. The checked-in license/manifest records source
commit, source digest, derived digests and font version. FontTools 4.66.0 built
the static regular CJK and Latin semibold instances. Fonts load from controlled
package resources and are integrity checked; no per-export font network call.

The new operation is POST `/api/v1/reports/{report_id}/pdf`, empty JSON body,
existing same-origin/CSRF and session controls. The owner’s canonical bytes are
reread server-side, rendered outside DB transactions, then session/account/
credential/policy and owned original bytes are rechecked before release. A
removed report or lost authorization never becomes a no-image success. Response
is `application/pdf`, exact Content-Length, safe GameMarketLens filename and all
three existing no-store cache headers. No public share/cache URL is introduced.

One immediate process-wide render lease; no queue. A separate killable worker
has a 12-second render deadline, 192 MiB process memory cap (Windows Job Object;
Linux RLIMIT_AS), Linux CPU cap, 1 MiB canonical input, 300000 publication
characters, 240 pages and 16 MiB PDF output. These are enforced ceilings, not a
promise that every combination succeeds on Render. The measured final Windows
maximum is recorded below; it is not a Linux production SLA.
Cancellation/timeout kills and reaps the child. No model usage, report slot or
cost operation is added; CPU and optional image traffic still consume resources.

The frontend uses existing account epoch/download ownership. PDF is the primary
saved-joint action; JSON/Markdown remain in advanced downloads. Pending, failed
and download-requested states are distinct from verified filesystem saving.
Logout/invalidation/unmount cancels work and revokes temporary Blob URLs. A
legally saved local file cannot be revoked remotely.

## Presentation image adapter

Default is no admission, no credential lookup, no client construction, no probe.
An explicit one-use capability binds owner, exact canonical hash, exact game ID,
UTC window (at most one hour) and separately confirmed display/embedding/
distribution basis. It never inherits research grants or changes coverage.

Actual MockTransport wiring uses one exact-game metadata request, at most 32
candidates and three selected images. Artwork / portrait cover / screenshot
roles request official 1080p / cover_big / 720p variants. Byte limits: 3 MiB per
image, 8 MiB aggregate; decoded limits: 4096 per dimension, 2.1 million pixels.
The initial six-million-pixel ceiling was tightened after the combined maximum
failed in the bounded worker; no extra memory or service tier was authorized.
Actual decoded format, dimensions/aspect and pixels are checked. JPEG/PNG only;
animation, SVG, HTML, decompression bombs, arbitrary URLs and redirects fail.
Re-encoding removes EXIF. CDN clients receive neither API credentials nor cookies.
Twitch token, validate and revoke are counted separately from metadata/CDN.
There are no retries, alternate suppliers, remote templates or image-to-model use.

Asset provenance records game/type/id/image_id, requested size, actual dimensions,
fetch time, received and safe-byte digests, public source URL and use basis.
IGDB is not asserted to own all image copyright. Bytes are temporary; later
exports may differ. Reproduction depends on canonical hash, template/font version,
export metadata and retained exact asset bytes, not a promise of future retrieval.
At this historical checkpoint, image-purpose permission and live acquisition had not been confirmed/executed. The later R6 author clarification explicitly confirms IGDB embedding in PDF as an approved purpose; see the [current brand brief](frontend-brand-brief.md). Actual live acquisition retains its separate exact scope, request, cost and safety constraints; it is not implied by that purpose approval. Public supplier documentation is
https://api-docs.igdb.com/#images (and artwork/cover/screenshot sections).

## Acceptance log and first failures

- Exact managed Windows Setup ran after dependency declarations; own editable
  installation and schema-2 success marker passed. No manual pip repair or sibling
  venv was used. No Python lock existed in this repository.
- Initial three renderer samples: rich artwork, partial portrait cover and
  bilingual no-image. Every page of all 53 initial pages was rasterized with
  Poppler and visually inspected. PNG signatures/IHDR/chunks were verified.
  Found and corrected opaque hero mask, isolated headings/source links and
  overlong metric-card layout. Later inspection removed repeated contents-page
  metrics, moved source outcomes into the evidence appendix and kept fact/source
  links together. Final sample page inspection is recorded below.
- First content test failed because extracted page furniture interrupted a
  complete limitation across pages. Coordinate-filtered body extraction retains
  the exact full-limitation assertion; the revised 26 PDF tests passed.
- First HTTP fixture failed before endpoint execution because its run/manifest
  IDs and prepared-candidate type were inconsistent. A repeated attempt after an
  edit precondition stopped also failed. Corrected fixture: four protected HTTP
  cases passed, including post-render revocation, deletion and credential change.
- First frontend focused run: 82 passed / 4 failed. Three old owner files passed;
  new failures were cross-realm byte comparison and a fixture routing session
  revalidation to its PDF response. Corrected byte comparison and path routing.
  Next run: 10 passed / 1 failed because the busy fixture used fields forbidden by
  the closed error envelope. Corrected it to the actual `{code}` shape; all 11
  new frontend tests passed. No assertion, retry or timeout was weakened.
- Frontend TypeScript build check passed. Focused Python typing found untyped
  psutil (explicit import-untyped annotation added) and a subset test-module
  discovery collision; complete actual CI typing remains required.
- Docker preparation initially found the local daemon stopped. Starting the
  existing Docker Desktop succeeded; existing postgres:18.6 image was found.
  The dedicated task-PG verifier then passed all 42 gates, including actual
  BFF PDF export, required independent re-observation after rendering, unchanged
  originals/cost state and all retained R5/C17 gates. No production SQL ran.
- Exact private JSON/Markdown inputs matched author digests and lengths before
  reading (165526 / 32466 bytes). Strict canonical decoding passed. The first
  publication projection found a retained critic record without an eligible
  fact (KeyError for ordinal 8). The adapter now preserves the retained outlet,
  score and link without fabricating a fact/excerpt. The regression and strict
  private projection passed, with both exact original hashes/lengths unchanged.
  No private PDF was created; a private derivative location was not confirmed.

Additional first failures and corrections:

- Windows venv Python is a launcher with a worker descendant. Initial timeout
  cleanup left the descendant; the implementation now kills only its owned PID
  tree, reaps it and verifies no remaining child. Timeout and cancellation passed.
- Initial resource observation sampled only the launcher and reported about
  4 MiB; that result is invalid and retained. The corrected observer samples the
  complete child process tree at 10 ms intervals.
- The three-image HTTP test initially used an IGDB14593 fixture against a saved
  synthetic IGDB1950 report. The exact-ID refusal was correct; aligning the
  synthetic fixture made actual metadata/three-CDN/BFF PDF acceptance pass.
- The loopback browser bridge first omitted the mutation Content-Type (403),
  then sent it on GET (400). Restricting it to JSON POST fixed the fixture.
  Neither attempt contacted production or weakened the real transport checks.
- Maximum-input fixture construction first violated claim-ID and limitation
  bounds; strict validation rejected both. High-entropy 6 MP images also exceeded
  safe re-encoded bytes. After correcting the synthetic input, the 6 MP x3/full
  report combination still failed closed in the 192 MiB worker. The adopted
  2.1 MP x3 ceiling completed; no CPU/memory budget was increased.
- A new text-limit test exposed Pydantic wrapping the limit exception. Giving
  the explicit publication-limit exception its own runtime-error path preserves
  `pdf_limit`/422 rather than an ambiguous general failure. The focused limit
  and HTTP rerun passed all nine cases; the preceding run had 49 passes/one fail.
- Ruff initially reported new-file line/import formatting; exact edits resolved
  it. A production typing pass found a nullable critic snippet concatenation;
  explicit fallback fixed it. Both failed checks remain history, not ignored.
- Native Windows Computer Use ended because it could not confidently determine
  the current browser URL. Native Save As is NOT RUN/policy-stopped. The resumed
  task used the connected Chrome integration for the explicitly identified local
  URL. The author first set production zoom; that did not count. The author then
  explicitly set and confirmed 200% on the local synthetic acceptance page.

## Measured acceptance and artifact index

Synthetic sources and original geometric test images are invented; the test
images are dedicated CC0-1.0. Nothing from the private references is distributed.
Run from the managed backend environment:

```text
python -m tools.verification.publication_samples --output <new absolute task directory>
python -m tools.verification.publication_limits --output <new absolute task directory>
```

The commands use the same actual isolated renderer as the BFF. On Windows use
only this worktree's exact approved interpreter, as required by AGENTS. Generated
PDFs/previews remain outside Git; artifact links are in the task delivery.
The earlier v1 Final-v5 set comprises 56 pages (20/16/20), superseded visually
by the v2 samples below. Every v1 page was Poppler-rendered, PNG
byte/chunk-verified and visually inspected, including media/price, last chapters
and all source pages. No clipping, overlapping, missing CJK or orphan source
labels remained visible. Final renderer/limit focused rerun passed31 cases.
A second PDF viewer was not used; visual satisfaction remains the author’s.

| Final synthetic sample | Pages | PDF bytes | Render seconds | Child-tree peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Rich evidence + landscape artwork | 20 | 159441 | 2.0244 | 126681088 |
| Partial evidence + portrait cover | 16 | 108245 | 2.0282 | 119640064 |
| English / Simplified Chinese + no image | 20 | 96700 | 1.7620 | 114171904 |
| Strict maximum canonical + three maximum-pixel images | 88 | 2250077 | 3.0543 | 164216832 |

The maximum case strictly validates a synthetic canonical with 64 claims and
300000 presentation characters. Insignificant JSON whitespace exercises the
independent exact 1048576-byte input ceiling. Three images are each2100000
pixels, safe bytes818725/817860/818315; this is not saturation of the independent
8 MiB compressed-byte ceiling. Output/page/byte/pixel overflow rejects complete
publication instead of returning a truncated success. Parent peak180408320 bytes,
render increment11448320 bytes. Measurements are Windows local, sampled RSS,
not Linux virtual-memory equivalence, 0.5-CPU timing or a Render512MiB SLA.

Actual protected HTTP acceptance covers saved reopen, current owner isolation,
post-render revocation/deletion/credential change, original bytes, three no-store
headers and default no-network. Actual MockTransport covers three selected image
roles, bounded requests, failures and refusals. Duplicate render immediately
returns409; session reading remains available while the render lease is held,
and no DB transaction is held for rendering. Actual task-PG separately exercises
required independent observation, original hashes, cost/source/model state and
settle/close compatibility. Limits, timeout and cancellation include real child
process exit rather than cancellation of an await alone.

Frontend acceptance: 75 existing owner/workspace cases and all11 new PDF cases
passed, with strict response/magic/size/header guards, duplicate click, invalidation,
Blob cleanup, delayed replies and explicit failures. TypeScript passed. Full
applicable suites/build/loading belong to actual material CI, not duplicate local
full runs. No classifier, retry, worker setting or assertion was weakened.

Chrome performed actual BFF -> saved canonical -> PDF -> Blob download -> Windows
Known Folder disk readback. The browser state correctly says download requested.
At08:29:29Z the final disk file was96709 bytes/20 pages and exactly matched the
BFF response, SHA-256 `f24a2f7b824e08db6a654a227d2e3fed69ac1738c6e865c46f3c9b3e0bfcefc4`.
Both private original lengths/digests and strict14-section projection were
rechecked unchanged at the same checkpoint. Native Save As is separate and unrun.
The first final evidence read used the artifact root instead of the actual
external task root and failed with file-not-found; the corrected exact-path
readback succeeded. One final Chrome PNG capture exceeded the default3-second
CDP timeout; a bounded10-second capture succeeded without changing the page.
The local bridge is synthetic HTTP with actual React/BFF and mocked account/storage;
it is not production TLS/cookie/live-auth acceptance. The author set and visibly
confirmed real Chrome200%; the agent checked in-page keyboard/focus, focus return,
layout, critical download, dialog cancel and console/network under that state.
320/390/640 CSS-pixel checks used a separate in-app browser and restored its
viewport override. These CSS checks do not substitute for real200%; Chrome
zoom was left unchanged. Initial narrow PNG captures cropped the device-scaled
surface despite correct CSS bounds. Explicit CSS viewport clips at the observed
1.25 device ratio produced complete native PNGs (400/488/800 pixels for
320/390/640 CSS widths); signatures, IHDR/chunk CRCs and hashes passed. Every
complete view was inspected. An attempted non-surface capture returned app chrome
and is excluded. Normal synthetic logout completed; the exact owned loopback
server and dedicated PG container were stopped, with PG inspected as exited.
No files were cleaned. A document exact-edit precondition correctly stopped an
insertion retaining the entire old span; a revised literal span succeeded.

Production PDF/login, live IGDB acquisition, real source/model Generate, private
PDF preview and manual deploy are NOT RUN. No current approval window, key access
or expanded image rights is inferred. The production default remains no-image;
real-image adoption cannot be claimed from synthetic transport. Author visual
satisfaction remains separate from visual inspection and code-test success.
At material preparation, actual CI and normal deployment readback had not run.
The current handoff and single ledger entry own their subsequent exact results.
Full local backend/typing/CLI/frontend/extension suites were NOT RERUN — CI-owned.
Ruff format/check passed715 files. Existing compatibility entry documents and
the relocated legacy sample were reviewed without change; their scope is intact.
README and current positioning were aligned with the adopted brand/PDF/next-site
direction. No repository-wide rename or historical-evidence rewrite occurred.

## Material CI correction and concurrent maximum check

Initial material ae49215 was delivered by direct FF/main push. Actual CI
36306689815/job108584618014 failed complete Linux typing with seven errors:
Windows-only constant narrowing, synthetic artwork variable types, pypdf object
narrowing and an optional test runtime. Dependency install and Ruff passed;
backend/CLI/frontend/build/extension were SKIPPED, not accepted. The scoped
correction preserves runtime behavior and adds explicit test-object assertions.
Full remaining acceptance belongs to the corrected material CI; no unchanged
failed-job retry, classifier edit or relaxed assertion is used.

A separate maximum-render concurrency observation completed88 pages/2250081
bytes in2.6229s, child RSS166735872 bytes. While the actual maximum isolated
renderer was running, synthetic ASGI BFF session GET and owned-report GET
returned200 in0.0018/0.0109s; another PDF POST returned409 in0.0284s. This is
Windows local BFF/resource evidence, not a production SLA or production download.
Its first fixture setup failed by nesting asyncio.run; moving setup before the
outer event loop corrected the helper without changing production code.

Corrected-material CI36307034106 passed complete typing, then found ten stale
route-inventory assertions (9730 passed,2 skipped). Their expected operation
counts now include the single authorized PDF POST and explicitly verify its
method/path; exact-set, disabled-factory and machine-route delta assertions
remain. The full dispatch36307080070 was queued before this failure became
known; it is retained as evidence, not represented as a corrected-code run.

## Author-directed v2 editorial revision

The author found v1 too plain and selected larger key art and stronger cover
impact. The original write and two permitted identical resubmissions after2/5s
were rejected before process start with only `blocked by policy`. Read-only
checks confirmed unchanged renderer digests and an absent helper. One further
explicit author-requested identical attempt was also rejected. These failures
remain history; no alternate interpreter, encoding or split bypassed them.

After the author changed the managed permission context and requested another
attempt, the default runner failed before launch with `setup refresh had errors`.
The tool's formal `require_escalated` approval path then approved both the narrow
read-only check and original scoped edit command. Actual renderer/model edits
succeeded. This supersedes the earlier current NOT IMPLEMENTED disposition;
it does not remove those failed attempts or assert author aesthetic approval.

Template `gamemarketlens-joint-a4-v2` now has a350pt navy hero, proportionate
artwork/portrait placement, a bounded image mask protecting the title zone,
large game title, compact metadata, selected complete findings and measured
metric cards. Full-width numbered chapter bars, two-column contents and light
body metric panels extend the hierarchy through the report. All research text
remains vector/selectable. Only the small gradient mask and supplied images
are raster assets. Fonts, source semantics, safety budgets and originals are
unchanged; no new artwork provider or image-generation call was used.

Initial v2 cover preparation failed closed when scope text reached a second
page. Measured card/summary spacing fixed it. Actual page inspection then found
vertical mask seams and metric-caption overlap; one bounded alpha image and
measured card heights removed both. A stopped exact-edit precondition left one
intermediate sample iteration unchanged; it is not a final acceptance result.
The subsequent inspection moved the title away from the image focus and clipped
decorative circles to the hero. Media and pricing cards now repeat the exact
stored metric/amount and qualifications in their respective chapters.

The final `editorial-v2-final` samples total57 pages. All57 were rendered with
Poppler, PNG signature/IHDR/chunk CRC/hash verified and visually inspected,
including media/pricing, last chapters and source/provenance pages. No visible
clipping, overlap, missing CJK, unexpected blank page or isolated heading was
found. Source continuation pages may contain less text; facts are not cut to
fill space. The second independent PDF reader remains NOT RUN.

| Current v2 synthetic sample | Pages | PDF bytes | Render seconds | Child-tree peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Rich evidence + landscape artwork |20|169486|1.8081|130281472|
| Partial evidence + portrait cover |17|114581|1.6709|119390208|
| English / Simplified Chinese + no image |20|101729|1.6188|113684480|
| Strict maximum canonical + three maximum-pixel images |88|2262962|2.7500|151326720|

The v2 maximum has1048576 canonical bytes,300000 publication characters and
three2100000-pixel images (818725/817860/818315 safe bytes). Parent peak180547584,
render increment10203136 bytes. Its PDF SHA-256 is
`e19cf1e1bc819adf473a22c7762ecf0d40bfdfd5da8181c1d9d2dea41e4b36bf`.
These are Windows local10ms process-tree RSS observations, not Linux production
capacity/SLA evidence. Earlier actual concurrent session/read/409 acceptance
remains applicable to the unchanged process lease and BFF implementation.

Final v2 focused verification passed36 cases:26 PDF/content/image/process,
5 limits and5 protected HTTP/resource cases. Ruff format/check and focused
Linux-target typing passed. Separate271-character English and171-character
Chinese title probes retained the entire title on page1. No frontend, transport,
authentication, storage, worker limit or asset-adapter byte changed in v2.

Actual full CI36307817850/job108588822998 on a5725fd passed9740 backend tests
(two existing skips), both572-file typing targets, seven offline CLI paths,
1284 frontend tests, frontend build/production loader,129 extension tests and
extension typing/build. Push CI36307610827 also passed its applicable backend
selection. The full dispatch36307080070 retained the same ten stale route
failures as36307034106; it was not a corrected run. V2 actual material CI is
separately recorded in the compact handoff after its own delivery.

A v2 Chrome repeat could not start: the integration first exited with
`setup refresh had errors`; after its documented reset, the trusted Node process
exited twice (one tool-requested retry). No local server was started for this
repeat, no browser state was read, and no alternate automation route was used.
At that interrupted checkpoint, v2 browser-to-disk repetition was NOT RUN;
the earlier v1 disk/keyboard/user-confirmed200%/320/390/640 acceptance covered
the unchanged UI/download transport. Exact deployment was also unverified;
public readiness alone cannot identify deployed code. The resumed observations
below supersede only those two unfinished dispositions. Native Save As retains
its independent NOT RUN disposition.

At this v2 checkpoint, the subsequent outcome was the full GameMarketLens
site redesign, since delivered in its own record. The three v2 PDFs and previews
were submitted for the author's judgement; their tests did not establish
aesthetic approval. Later visual acceptance is separately dated and bounded.
Owner ZIP and the exact Auth0 entitlement inquiry remain paused obligations,
not implied work for this PDF history.

## Resumed v2 disk and deployment acceptance — September27

The author authorized completing the two interrupted checks and restarted the
app. Fresh native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub
agreed on f2318d3, tree5f13429, sole parent93fdd0d; both delivery worktrees were
clean, ahead/behind0/0. No unrelated main movement occurred. The same assigned
worktree, managed editable environment and unchanged React bundle were used.

The restart ended the first resume bridge before any PDF POST. A fresh task
output and preflighted127.0.0.1:39281 bridge then served the actual protected BFF
and saved synthetic canonical. The original Chrome tab retained the author's
explicitly established200% setting; the agent did not alter it. In-page viewport
768/scroll width760 is supporting reflow evidence, not independent zoom proof.
Saved detail opened, one PDF POST returned200, and UI progressed through disabled
Preparing to download-requested. Windows Downloads Known Folder was resolved;
a before/after comparison identified exactly one new matching file at11:24:58Z.
Its101733 bytes and SHA-256
`e0f9dcb3c221d6dca7d42f9eb691a81133f06e5bb083f6e6662efd34e7c494e3`
exactly match the actual BFF response. The file has20 pages,18 bookmarks and
25783 extracted text characters, including v2 template identity and the last
two chapters. Its Poppler-rendered cover passed PNG signature/IHDR/chunk-CRC/
hash and visual inspection. No image admission was active, so this actual HTTP
path correctly used the branded no-image edition. The separate three57-page
samples retain their actual mocked image-path and full-page visual acceptance.

The synthetic session then signed out through the confirmation dialog; logout
POST200 and Signed out were observed. The exact owned listener28172/launcher
14824 were stopped, port39281 absence verified. No production login, report
read/download, IGDB/Twitch/Auth0 credential request, model or Generate occurred.
Task outputs were retained; no cleanup or retention extension was performed.

The existing authenticated Render session showed material
`93fdd0d217d3c71cf83335634ca2b1e7193e5215` as Live, deployment
`dep-dasedsbl550s7396mpj0`, trigger Auto-Deploy, duration1m24s,0.5 CPU/512 MB.
No manual deploy/restart/configuration action was performed. At
2026-09-27T11:27:50.3739237Z, the source-confirmed `/health/ready` GET returned
204/zero bytes/Cache-Control:no-store. The dashboard proves exact deployed
material; readiness proves only that narrow endpoint. Closed-admission/schema
facts remain their separately dated authority; no production SQL was reread.

Preserved continuation failures: before restart, CUA initialization and a
separate native-tool initialization both failed during sandbox setup, before
UI actions. An incorrect distribution-name preflight was corrected from
pyproject; the actual editable-install checks passed without dependency repair.
A null environment setter left variable names present; its guard stopped launch,
then explicit process-local removal verified all seven provider names absent.
After restart, two same-URL tabs required exact-ID selection; the old Render tab
was gone, so its exact service URL was reopened. CDP PNG capture timed out at3s
and once at15s; no browser screenshot is claimed. One Render accessibility-name
selector timed out; visible DOM link hrefs supplied the full commit/deploy IDs.
A mistaken `/readyz` probe returned404; the source-confirmed route above passed.
These are retained failed probes, not erased test history or extra retries to
obtain green tests. Native Save As and a second independent PDF reader remain
NOT RUN. Author aesthetic approval remains unconfirmed.

This continuation changes only Markdown evidence. Runtime suites were NOT
RERUN; final v2 material CI and unchanged frontend/extension full CI above retain
their exact scopes. Actual docs-only CI and compact status follow-through are
recorded in the handoff/ledger. Real image use/private derivation/production PDF
still require their specific execution authority; the whole-site redesign
remains the sole next implementation outcome in the existing brief.

## Custody and retained responsibilities

Private reference renderings stay only in the task’s private external temporary root.
Synthetic PDFs and previews may be delivered from its artifact directory; no
reference content or private report is a public fixture. Private derived files
require the author-confirmed location and expire no later than
2026-10-02T16:00:00Z. The original account identity’s 2026-10-03 deadline is not
permission to revoke it. No existing custody expiry is extended or cleaned up.
Reviews receipt location remains unknown; blocked directories are not bypassed;
D1–D4 are not restored. Long-lived security records keep their own custody.

Production schema r5na0027, V2, required600 seconds, 3000 GET/24 token, sensitive
callback/account outcomes, single Render worker/cache/readiness, GPT-6/two-stage
fees and closed research/global/signup configuration are preserved. PDF does not
close post-trial entitlements, public source-use, cost/abuse, real owner export/
full closure, backup/PITR/restore or human acceptance. G17AH remains sole34-row/DA;
G17AG amended-byte regression remains **OMITTED BY USER — NOT PASSED**;
DA/6a/6b/W8 are not wholly closed, generic proof scheduled=0, v0.9 unchanged.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
