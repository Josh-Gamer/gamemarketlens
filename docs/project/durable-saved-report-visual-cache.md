# Private saved-report images across application restarts

Status: delivered implementation, offline acceptance and bounded production
adoption/restart acceptance, observed September28–29,2026 UTC. The author's exact
production table was approved; the September29 window and results are below.
This record supersedes only the process-memory limitation of
[automatic visuals](security-contract-visual-automation.md); its security contract,
prior real-image receipts, failures and closed permissions remain unchanged.

## Later report-custody amendment

The October14 user-approved [report-custody change](competition-product-integration.md#policy-lifetime-and-report-custody)
supersedes the internal 30-day ceiling only for newly admitted v3 images after
SC34 adoption. Its implementation/database acceptance status is maintained there.
Existing v1/v2 records, acquisition limits, revocation, cleanup and audit retain
their original rules; this historical receipt does not renew old data.

## Authority and scope

Started from native/GitHub verified1345753891723f45a53b0f8e2bd75d6c16816704,
tree8bca1f1a0f8edf4f1c44b2158b10aae1e3dc57ca, sole parent6690486, clean0/0.
The existing assigned worktree owns local feature codex/durable-saved-visuals.
Fresh fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub still agreed
before delivery. Delivery/CI/deployment readback belongs to the current handoff.
No PR, remote feature branch, tag or Release. Offline delivery caused only normal
checksPass Auto-Deploy; the later exact table authorized configuration adoption
and one same-version service restart, recorded separately below.

The author requested private bytes that survive deployments/restarts. This
extends the existing independent visual admission, not the research ledger or
a general media platform. No new CDN, object storage, queue, supplier, model,
report slot, fee, Node change or dependency installation. No production account,
database connection, credential or provider was used for the offline work.

## Standard entry and exact permission

| Boundary | Implemented behavior |
| --- | --- |
| Configuration | Existing GMI_BFF_SAVED_REPORT_VISUAL accepts closed v1 or explicit v2 documents; v2 adds exactly display_ends_at |
| Resource owner | Normal create_protected_app and BffApplicationResources admit the exact visual catalog and own delivery/expiry resources; no production factories injection |
| Acquisition | Existing exact owner/report/canonical SHA/game/use binding, one Web and one PDF claim at most; starts_at/ends_at still span at most one hour |
| Storage | Three columns added to the existing forced-RLS visual table: display_ends_at, web_cache, pdf_cache; separate immutable payload for each authorized use |
| Release | Current authenticated owner/session/credential, active canonical report, exact configuration and display cutoff checked again; historical acquisition session does not prevent the same owner logging in again |
| Consumers | Existing private BFF presentation POST and PDF POST; same-origin/CSRF, late authorization, no-store headers and PDF subprocess bounds retained |
| Closure | Explicit operator close clears both payloads without resetting claims; report deletion closes its matching admissions in the same transaction; cutoff denies all release |

v1 stays thirteen fields with its original finite RAM cache. v2 has fourteen:
version=saved-report-visual-v2; admission_id; owner_user_id; report_id;
canonical_sha256; game_id; starts_at; ends_at; web_preparations;
pdf_preparations; bytes_per_preparation=8388608; delivery=private-owner;
use_basis; display_ends_at. Existing exact scalar, UUID, identifier, maximum2048
UTF-8 bytes and duplicate/unknown-field rejection remain. The display cutoff
must be at or after acquisition ends and within30 days of starts. This is a
code ceiling, not30-day permission or extension of any retained object's deadline.

The release lease is separately typed; it does not expand VisualAdmission's
one-hour network window. Each browser response expires by the earlier of one
hour or display_ends_at. Login, report opening, remount and manual retry can read
an already approved v2 cache, without image credential reads or HTTP dispatch.
Cache miss can only consume the original unused claim inside acquisition time.
Corruption fails closed; failure, concurrent requests, cache loss, configuration
reload and process reconstruction cannot replenish an already consumed claim.
A successful claim followed by crash or uncertain persistence can leave no
image; it never silently retries the provider or resets the claim.

## Narrow database adoption

The explicit upgrade_visual_cache_schema function is never run at startup.
It requires frozen gml-security-v1 and exact prior visual catalog948ad132…,
takes a bounded exclusive lock and refuses any unclosed visual admission.
It adds the three columns, extends the existing operator configure function,
and adds three narrowly scoped definer functions:

- saved_report_visual_cache: current authenticated load/check/one-time store.
- expire_saved_report_visual_cache: exact UUID, only already expired/closed bytes.
- delete_saved_report_visual_cache: only the current owner's exact report.

PUBLIC execution is revoked; authenticated runtime receives only these bounded
commands, with no direct table access. Existing role owners, forced RLS and fixed
search paths are retained. Temporary function-owner CREATE is revoked in the
same transaction. No role creation, blanket grants, research permission, schema
downgrade, receipt reset or Alembic change. r6sc0028 and security fingerprint
95ae87e2b713ba8a48d891b3a12be3204e2815f24c76af22f714077dc5a84b2d remain unchanged.

The new independent visual fingerprint is
2354ec8e95c6ed3525e588d64dfb87a19698657d95e52826ea72c7d44e83f664:
one table/eleven columns/eighteen constraints/five functions/no triggers.
Inventory bounds add exactly the three columns/functions; the complete security
catalog is still checked. Closed startup remains compatible with the admitted
older visual catalogs; selecting v2 requires this new exact catalog.

## Payload and retention

The payload is a bounded non-executable binary envelope: fixed GMLIMG02 marker,
a four-byte metadata length, at most12288 metadata bytes, then safe JPEG bytes.
No pickle, arbitrary URL download, browser token or secret is stored. At most
three unique kinds,3 MiB/image and8 MiB image bytes/use; envelope cap8400908
bytes/use, at most16801816 bytes for both uses plus ordinary row/DB overhead.

Every release validates exact provenance fields, game/use basis, acquisition
timestamp, fixed IGDB size/URL, image digest/length and bounded safe decoding.
Existing JPEG/PNG input,4096 per dimension/2.1 MP, request/time/candidate limits
and independent Twitch cleanup remain. Received and safe byte provenance is
preserved, not relabelled as newly acquired research evidence.

A single exact-admission one-shot timer attempts to null expired payloads, using
one-second statement/250ms lock bounds and existing finite connection limits.
Expired v2 startup attempts the same exact cleanup. It has no retry, queue,
provider access or credential lookup. Shutdown cancels future cleanup and retains
unexpired durable bytes. SQL release always denies expired data even when no
application is running. If the app is down or the DB attempt fails, physical
purge remains unknown until an exact cleanup/readback succeeds; the log contains
only a fixed sanitized outcome. Nulling is not secure erasure of WAL/backups or
downloaded files. Removing the selector alone must not be called physical purge;
explicit close/readback is required when ending the storage permission.

The earlier Hollow Knight derived copies retain2026-10-02T16:00:00Z or any
earlier applicable limit. No existing private image or old helper was restored.
New production adoption must explicitly name its fixed display/custody cutoff.
Long-lived admission/security receipts remain distinct from short-lived bytes.

## Offline acceptance

Final focused group:207 tests passed, covering new configuration/codec/expiry,
existing cache/admission/catalog/resources/report-history, private PDF and BFF
HTTP behavior. Changed-source strict win32 typing passed21 files; affected Ruff
lint/format passed19 files. Earlier overlapping41/56/115 feedback groups are not
summed. Complete applicable backend/frontend/extension acceptance belongs to the
actual material CI; no duplicate local full suite or weakened classifier.

tools/verification/durable_visual_pg.py used fresh task-owned PostgreSQL18.6,
normal protected app configuration and MockTransport providers/identity. It
tested both Web→PDF and PDF→Web for two synthetic owners. Concurrent first Web
requests consumed once. After the real PostgreSQL clock crossed acquisition
expiry, a reconstructed app and fresh same-owner login released both caches with
identical provenance/digests, requests={}, cleanup=not_requested and zero extra
image-key reads. Each owner's two preparations used only token/validate/revoke2,
metadata2/CDN6, image-key reads4. All three runtime principals passed admission.

The same accepted run covered malformed stored bytes→503 without private output,
missing bytes→404 without reacquisition, wrong owner→404, report deletion clearing
both payloads/closing permission, early-expiry refusal and expired-cache removal.
Canonical JSON/Markdown and the research ledger remained unchanged. Final close
readbacks showed closed=true/both payloads NULL with both claims preserved.

The local HTTP-only UI bridge used the actual React report component and normal
protected app backed by a separate task PG. It is not production TLS/cookie
evidence. Reconstructing the application and logging in again produced real
decoded1600×900 synthetic artwork: first receipt cache_reused=false; next true,
requests={}, metadata count1/key reads2 unchanged. EN/zh-CN and Light/Dark/System
changes added no provider request; keyboard focus and actual320/390/640 CSS-pixel
reflow were inspected. Initial viewport API settings did not change innerWidth;
CDP metrics and DOM measurements supplied the accepted widths. Windows raster
scaling produced discarded full-height capture artifacts; accepted native PNG
is a bounded640-CSS-pixel viewport clip,800×625 raster,66571 bytes,
SHA2560562190a5f9dbb1e9815ffd095856c5cbbb85c3c6606da97fee6900f9b4a264e.
The fixture's unsupported account-action status was not account-flow acceptance;
browser warning/error logs were empty. No new real200%, native Save As, extension
reload or production browser-download claim.

A post-acquisition cached PDF response was359439 bytes, SHA256
d6f0b5216307d56d6a3ba9894750431f4fa6ac89c669f334af1bd8a1f017bb7f.
All21 A4 pages were rendered with existing Poppler, PNG geometry/bytes checked and
actually viewed, including last chapters, sources, bilingual text and provenance.
Current v5 marks/fonts/layout remained readable without observed overflow.
This synthetic document is not a fresh Hollow Knight delivery or author approval.

Task HTTP/Vite processes ended. Windows process interruption did not execute the
bridge's graceful close: a direct synthetic DB read found the admission open.
An exact operator close then returned true and readback proved closed/both
payloads NULL before stopping that task container. No production cleanup is
inferred from this. Earlier failed task containers are also stopped; no broad
Downloads/Temp/storage scan or unrelated deletion was performed.

## Retained failures and exclusions

Offline development found schema-owner permission on the runtime revision probe
(fixed by passing the independently verified frozen contract), a PL/pgSQL CASE
parenthesization error, the exact application inventory needing three additional
columns, and a nested asyncio.run in the synthetic fixture. Each was corrected
before the successful task PG proof; no provider retries or global timeout raise.
Initial unit inventory assertions still expected60 rather than63 function rows;
updated exact-count expectations passed. A dependency-name metadata probe,
focused mypy import context, relative changed-file lint paths and synthetic psql
role-name probe were corrected; none was installation repair or production work.
A literal-edit helper's JavaScript replacement cache mishandled SQL dollar text;
disk edits were literal, fresh readback restored the helper's in-memory source.
Initial Ruff line lengths were fixed without changing SQL function bytes.
Failures remain evidence, not passes.

## September29 approved production adoption and acceptance

Fresh native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub
agreed at8ac472e6bbf4905c121a14f8f9724558f2b05c8d before production and final
documentation; tree27ee49c75fa9a1b2d5abcc3aad981ba196c90abf, sole parentf0c2545,
clean0/0. No unrelated MOVED MAIN. Runtime source remainsf0c254531511db5b9529ccb202883d041326ee8c;
complete material CI36495525746/job109174090915 passed9450 backend/two skips,
693 frontend,129 extension, both561-file typing targets,722-file Ruff,
two formal offline CLI paths and builds/loader. Docs CI36497271974 at8ac472e
passed with19 runtime steps skipped. Documentation does not refresh that runtime.

The author approved the exact table and then only refreshed its expired time
item. The fixed window was2026-09-29T02:57:40Z–03:57:40Z, without rolling extension.
Private cache/display/new-copy custody ends2026-10-02T16:00:00Z or an earlier
applicable limit. The successful admission is intentionally retained until that
cutoff; the failure-only close/removal contingency was not invoked.

| Approved item | Actual bounded result |
| --- | --- |
| Identity/site | Original A, normal login/MFA once; gamemarketlens.com; Render srv-daj0dkm7bikc73aac6g0; current report ownership verified |
| Exact object | report-39872cccfe7c, joint_game_evidence; Hollow Knight IGDB14593/Steam367520/OpenCritic4002; Library1/5 |
| Selector | GMI_BFF_SAVED_REPORT_VISUAL v2, fourteen fields; exact A UUID held only privately; admission c53071bf-2059-4158-838e-e5b049049093; server canonical SHA below; Web1/PDF1;8388608 bytes/use; private-owner |
| Purpose | Author-approved private Web display and local PDF embedding; bounded durable-cache acceptance; no public homepage/share-library right |
| Configuration | One Save and deploy; existing shared IGDB credentials reused without reading values; one same-source Restart service; no research/global/signup enable |
| Provider cap/result | Two independent preparations; token/validate/revoke2 each, exact metadata2, CDN6; both Twitch cleanups confirmed; no retry or replacement preparation |
| Image transfer |559246 received bytes,660894 safe bytes total; each preparation279623 received/330447 safe, below3 MiB/image and8 MiB/use |
| Application cap/result | Presentation POST3 of4 allowed:404/200/200; PDF POST2 of2:200/200; observed dynamic GET11 of24; static/font requests counted separately |
| Session writes | One normal empty revocation-intent POST and one current-session logout POST; no user action revoked other sessions; normal session/audit/revalidation writes are not manual SQL |
| Auth0 task budget | Management GET at most6/token POST at most2 authorized; exact task HTTP counts were not independently read back and are not claimed verified |
| Research/fees | No Generate/model/research-source dispatch, new report or positive research allowance; new paid fee USD0; no broad production ledger before/after-count claim |
| Success disposition | Exact PG private bytes and selector retained to fixed display cutoff; both claims consumed; normal logout and RAM-input release completed |

The deduplicated dynamic GET trace contains session2, capabilities2, capacity1,
report-list2 and detail4, total11. One additional final detail request exceeded
the browser command's3-second observation wait but completed200; its existing
response was read without another request. Earlier observer batches were
truncated and some app-consumed bodies were unavailable, so this is the retained
observed request count, not a complete Auth0/edge accounting assertion.

Fresh migration/operator values were entered into a local non-echo RAM-only
window. Two read-only preflights failed with sanitized OperationalError after
6.535/6.338 seconds (15/20-second connection caps); no SQL write occurred.
The first helper used sslrootcert=system while local default CA-file probes
returned no cafile/capath. A corrected fresh helper used the already installed
certifi bundle with sslmode=verify-full and channel_binding=require. No proxy,
firewall, system trust, TLS downgrade or dependency installation was used.
The broad initial error cannot prove a specific TLS cause; successful corrected
verification does not turn those failures into passes. Original RAM input was
released only after corrected preflight succeeded, as the author requested.

Corrected preflight passed03:02:15Z. Exact visual upgrade committed03:03:08Z;
readback03:03:56Z proved the new catalog and no admission. Configure committed
03:07:32Z; readback03:09:45Z proved the exact open permission with both claims
unused and both payloads NULL. Physical r6sc0028 and frozen gml-security-v1
95ae87e2… remained unchanged; only the independently admitted visual catalog
became2354ec8e… described above. No production Alembic revision change, broad
grant, research receipt reset or canonical write.

Configuration deployment dep-datingek1f9s738e7g00 used sourcef0c2545,
Environment updated, started03:08:49Z,30.7 seconds, Live observed; closed startup
03:09:15.770088Z, bootbadb337ba02c4257bedeb875fbc111a8. A specific-commit
dialog warned it would disable Auto-Deploy and was canceled before submission.
The approved Restart service action instead retained source/Auto-Deploy,
producing closed startup03:13:46.970014Z, boot32d8d9e2f1e7448d8b0be13eb224c3df.
Render records a service restart, not a second build/deploy ID. Thus actual live
evidence is one configuration deployment and reuse across a fresh same-version
instance; separate new-build deployment reuse is supported by PG/standard-entry
reconstruction evidence, not asserted as another live event.

Both pre-restart03:12:16Z and final03:25:35Z database readbacks matched:
closed=false, web_used=true/pdf_used=true, exact configuration/window unchanged;
each envelope332161 bytes. Web SHA256
5ecc6cc8c328750026d1c8ec614d3a5adcf81cd46c468420db0d0f048244abd1;
PDF SHA25667595aa318514f045ac8d94cccf165027176a5fc77c7ea51c468ab6ef2a2c88b.
The new instance returned cache_reused=true, consumed=false, requests={},
cleanup=not_requested for both uses. No new IGDB/Twitch/CDN requests occurred.

## Real artwork, canonical and downloaded PDFs

Both independent preparations selected the same bounded exact-game assets:

| Kind / asset / image | Requested size / actual pixels | Received / safe bytes | Safe SHA256 |
| --- | --- | --- | --- |
| Artwork294893 / ar6bjh |1080p /1920×942 |163491 /193075 |9fc40857672bd56f77eef14ce6dd8e270b245a6cc31d15f3dc1f480b51e39369 |
| Cover533941 / cobfzp |cover_big /264×352 |20316 /24299 |19e5e0a0fecc5db02e2d4375290ecea771b3d4b6ddd77b017ea106e45c8c3cac |
| Screenshot42705 / p3svrq6ewzxnn7p1a3v9 |720p /1280×720 |95816 /113073 |c7e861269e03ff84d344c261c6816126a7ee99669b28e2625f886aebb66244fd |

Source URLs are the fixed images.igdb.com/igdb/image/upload paths for the listed
t_1080p, t_cover_big and t_720p image IDs with .jpg. The private receipts and PDF
provenance retain exact timestamps, received digests, safe digests and use basis.
PDF acquisition was03:11:07.875244–03:11:08.159202Z; later cached export preserves
those timestamps. Artwork is the horizontal hero; screenshot is explicitly
labelled. Cover remains a qualified candidate, not an invented landscape crop.

Real Web artwork decoded1920×942. Both first and post-restart displayed JPEG
bytes were192124, SHA256e7b5937cbce625d52fa011302e77147573eb0c5c08c4a6d27948f4e04ae9f1b0.
The post-restart digest was independently computed from the existing DOM Blob,
without another external request. Actual EN/zh-CN and Light/Dark/Follow system
views were inspected; crop, contrast and title remained readable without
horizontal overflow. Theme/language changes added no image POST. Original EN/
Follow system preferences were restored. Native PNG signature/IHDR/chunk CRC and
decode checks passed for both saved browser captures and all56 rendered pages.

The current canonical detail before and after restart retained JSON165526 bytes,
SHA2566ce89de67ab933bd1105fe5ce16363a4b75aace4dc96db1aa14061a409e0a07f;
Markdown32466 bytes,
SHA25669a3f6bbb9b38761c6f8b019ba7b3608413a3b73675aeb5d3df292f18ab7494e.
Generated2026-09-26T09:53:20.923012Z, saved09:53:35.328286Z, root/generation0,
fourteen chapters and partial coverage were unchanged. No extra original-file
download was needed. Historical prices remain dated; presentation images add no
evidence stream, research operation or coverage.

Windows Downloads Known Folder was resolved before observing exactly two new
files with the report basename. They were not uploaded or copied into Git:

| Actual PDF | Bytes | SHA256 | Response-to-disk evidence |
| --- | --- | --- | --- |
| Before restart |718241 |f6b0ba991d004cd7ae34c77e40edde2a5a1c4c6756cb3ceca8bd64c9403af621 | Actual captured response bytes, server receipt and new disk file all matched |
| After restart |718202 |2a473dcb1d986bfcf09cc79d875462a23101c38631bb2fd97a88179fe484470d | Server response receipt and new disk file matched; independent raw CDP body capture unavailable |

Both are28 A4 pages, template gamemarketlens-joint-a4-v5, with extractable text on
every page,18 top-level outline items and229 link annotations. All56 rendered
pages were actually viewed with Poppler; real hero/screenshot, price/media,
chapters13/14, English/Chinese glyphs, source appendix and provenance were
checked. No observed clipping/overflow or missing glyphs. Pages2–27 were pixel
identical; page1 changes the cache disclosure to Private saved game images;
page28 also changes export time to03:17:24.003150Z while asset acquisition times
stay fixed. Dense saved JSON-form claims, full-precision critic values and sparse
limitation/source pages remain existing presentation/content characteristics;
this slice did not rewrite canonical prose or redesign v5.

The source retains all three origin no-store headers. Browser edge evidence
showed Cache-Control:no-store, CDN-Cache-Control:no-store and Pragma:no-cache;
Cloudflare-CDN-Cache-Control was not exposed there, so three edge no-store
headers are not claimed. Browser-observed PDF durations were5480ms initially and
3590ms cached; these include request/network work and are not a Linux render SLA.
Native Save As, fresh real200%, another native reader, manual text selection/
link activation and extension reload were not repeated. Structural links/text
are not relabelled as those native interactions. No extra PDF/provider request
was made to compensate for the second missing raw-response capture.

## Final disposition and remaining boundaries

Normal current-application logout returned200; Signed out, zero Blob images and
no private report region were observed. It does not revoke the Auth0 provider
session or claim to empty a server M2M cache. Both preparation-specific Twitch
revokes were confirmed separately. Corrected RAM input process released
credentials and exited03:26:10Z; the original helper had already exited03:02:48Z.
No long-lived shared IGDB secret was deleted. At the03:26Z checkpoint the
successful admission/selector/cache were intentionally retained to the fixed
October2 cutoff, with consumed claims preventing any new acquisition. The later
[exact cleanup/readback follow-up](saved-visual-cache-cleanup.md) records the
author's superseding early-termination approval: one close committed04:39:58Z,
independent04:40:24Z readback proved closed/both NULL/0 bytes with unchanged claims.
That receipt supersedes only the prior retained-cache disposition; the restart,
image/PDF evidence and independent local-copy custody remain historical facts.
Downloaded copies cannot be remotely recalled.

The two new PDFs,56 page renders, two native Web captures and bounded receipts/
selector are held only in the author-approved private locations through that
cutoff or an earlier applicable limit. They are not public repository artifacts.
No broad old Downloads/Temp/browser-storage scan or cleanup occurred. September25,
26,27 and28 retention deadlines have passed as of this observation; expiry is
not deletion. September30, October2 and October3 retain their original16:00Z
limits; the test identity deadline is not deletion authority. The two batches/
four Neon results, closed condition C, unlocated Reviews receipt, D1–D4,
unknown baseline/final-files deadlines and long-lived DB security records keep
their separate custody rules.

Synthetic acceptance, production path/restart reuse, image authenticity and
all-page PDF visual inspection passed within the stated limits. The author's
earlier explicit satisfaction applies to the prior delivered visual result;
no new aesthetic approval is invented for these two cache-proof PDFs.
Performance, public source-use, human feedback, recovery, owner closure and exact
Release duties remain independent. G17AH is the sole34-row/DA authority;
G17AG is OMITTED BY USER — NOT PASSED; generic proof scheduled=0;
DA/6a/6b/W8 and full R4/R5/R6 are not closed; v0.9 is unchanged.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
