# Private saved-report images across application restarts

Status: implementation and bounded offline evidence, observed September28,2026 UTC.
Production storage/configuration adoption requires the separately approved exact
execution table. This record supersedes only the process-memory limitation of
[automatic visuals](security-contract-visual-automation.md); its security contract,
prior real-image receipts, failures and closed permissions remain unchanged.

## Authority and scope

Started from native/GitHub verified1345753891723f45a53b0f8e2bd75d6c16816704,
tree8bca1f1a0f8edf4f1c44b2158b10aae1e3dc57ca, sole parent6690486, clean0/0.
The existing assigned worktree owns local feature codex/durable-saved-visuals.
Fresh fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub still agreed
before delivery. Delivery/CI/deployment readback belongs to the current handoff.
No PR, remote feature branch, tag, Release or manually triggered deployment.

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

No fresh production schema/cache/continuous display acceptance is claimed here.
The exact adoption table must separately authorize migration, current A/report
canonical read, new acquisition budget, selector adoption/restart proof, finite
private display retention and final closure/disposition. The original author-
accepted28-page real PDF and security/automatic-image production evidence remain
in their own dated records. Performance, public source-use, human feedback,
recovery, owner closure and exact Release duties remain independent. G17AH is the
sole34-row/DA authority; G17AG is OMITTED BY USER — NOT PASSED; generic proof
scheduled=0; DA/6a/6b/W8 and full R4/R5/R6 are not closed; v0.9 is unchanged.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
