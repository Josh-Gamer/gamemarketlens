# Saved-report visual delivery — production wiring and bounded acceptance

Status: implementation and dated offline evidence, September28,2026. Production
visual schema/configuration, original-A access, real IGDB images and production
PDF acceptance are **not yet executed**. This record does not grant live authority.
The author approved this repository slice, isolated synthetic PostgreSQL, exact
tracked Windows Setup in both workspaces, and temporary localhost root import/removal.

## Scope and authority

The assigned saved-report-visual-delivery worktree began clean at pushed main
`b37903f09c7631873b786f039c063728e5cfb12d`, tree
`a497047632f2077ce802356fcc62f6dfbb7f2d69`, sole parent
`a491f021d38376ada77a066c641cfad01524bdfb`. Native fetch/FETCH_HEAD, local
main/origin/main, direct remote and GitHub agreed; main/origin was0/0. Only the
local feature `codex/saved-report-visual-delivery` is used. Current material CI,
main-only delivery and normal deployment observations belong to the rolling
[handoff](../../PROJECT_HANDOFF.md); this baseline is not a permanent current SHA.

Baseline full CI36374028010/job108776070871 used c27ca7c; docs CI36377607796/
job108786549014 used b37903f. The archived configuration deployment source was
efd270b, deploy dep-dasujsvpn0mc73a54oa0, Node24.21.0, research-closed startup
2026-09-28T04:17:16.975721Z. Documentation head, tested material and configuration
deployment source are separate layers. None is new live-image evidence.

No new research, Generate, model, report slot, source refresh, production SQL,
registration, recovery mail, owner ZIP, entitlement investigation or manual
cloud deployment occurred. Existing site/identity/languages/themes/Node/PDFv5
remain. Existing PDF image-purpose permission is retained; this is not supplier
commercial/public-gallery permission. No PR, remote feature, tag or Release.

## The actual gap and its owners

| Path | Existing owner | Narrow addition |
| --- | --- | --- |
| Standard Render/protected configuration | Ordinary factories; presentation inputs defaulted to None | Closed typed `GMI_BFF_SAVED_REPORT_VISUAL` and lazy IGDB key snapshot |
| Resource composition | Existing protected BFF, authenticated persistence and key owner | Standard resource assembly; configured catalog check; no production Python injection |
| Exact authorization | Session/CSRF/owner/canonical and bounded VisualAdmission | Durable, separate Web/PDF claims tied to one adopted document and current session proof |
| Preparation | Existing IgdbPresentationAssets and safe image validation | Claim committed before key lookup; each dispatch/release checks admission and deadline |
| Consumers | PDF engine/v5; WebPresentation only serves safe bytes | Explicit CSRF POST Web preparation and independent PDF preparation; private receipt and cutoff |
| Close | Owned application resources, private Blob clearing | Monotonic durable close; cancel active preparation; request-local image release and Blob expiry |

The earlier factories were an injection boundary, not an environment switch.
`WebPresentation` still reads no credential and makes no request. Standard
closed-mode startup does not construct research clients or read IGDB secrets.
The standard render/web snapshots defer the two existing IGDB fields without
copying their values. Default/disabled visual configuration has no catalog or
image client/credential lookup. Malformed configuration fails closed.

### Closed configuration and durable extension

The UTF-8 JSON configuration is at most2048 bytes, scalar-only, exactly13 fields,
with duplicate/unknown keys rejected:

| Field | Required contract |
| --- | --- |
| version | `saved-report-visual-v1` |
| admission_id / owner_user_id | Canonical UUIDs; reliable current identity binding |
| report_id / canonical_sha256 / game_id | Exact saved report, server-read JSON SHA-256 and positive IGDB ID |
| starts_at / ends_at | Fixed second-precision UTC; positive interval at most one hour |
| web_preparations / pdf_preparations | Each0 or1, at least one enabled; independently consumed |
| bytes_per_preparation |8388608 |
| delivery / use_basis | `private-owner`; explicit nonempty purpose at most500 characters |

Absent or literal `disabled` closes the environment selector. No URL, module,
issuer, arbitrary factory, account name or client-supplied owner/hash is accepted.
Keys reuse the existing deferred IGDB owner; they are read only after exact
session/report/canonical admission and committed consumption.

The process-local `_used` flag is **not** a durable total. The separate visual
extension adds only `gmi.saved_report_visual_admissions` and two SECURITY DEFINER
functions: operator `configure_saved_report_visual(text,jsonb)` and authenticated
`saved_report_visual_command(jsonb,text,uuid,boolean)`. The table has forced RLS,
no app direct access and no reset/reopen/delete operation. Unique owner/report
prevents a different admission UUID replenishing either allowance. Claims bind
use, request claim, session, credential digest and policy. Failure after commit,
concurrency, configuration reread and process recreation cannot replenish them.
Report deletion does not delete the receipt. These are presentation receipts,
not inherited research grants, cost operations or canonical report data.

`install_visual_schema(connection)` is an explicit operator-controlled forward
transaction, never startup: exact base r5na0027, statement5s/lock1s, one table,
two functions, narrowly scoped function/table grants and one RLS policy. Temporary
function-owner schema CREATE is revoked in the same transaction. Existing base
functions/grants and the Alembic revision are unchanged. Independent bounded
catalog fingerprint is
`45f82d311e2368f57d24967f83efcf27eb47eb3bd085254c7f5b20bef66076f7`.
Configured startup requires the exact catalog; install does not adopt a grant.
**Production installation/adoption still requires the consolidated live approval.**

An initial Alembic0028 experiment exposed the existing security-contract/head
coupling and was abandoned before delivery; no old revision was faked and no
security assertion/whitelist was weakened. The author queued a separate, subsequent
security-contract/Alembic-head decoupling slice, preserving catalog/ACL/RLS checks
and any consumed visual receipts when a formal migration later adopts this extension.

### Request and release limits

Web now uses POST `{}` with current CSRF/same-origin checks; GET does not prepare.
Startup, Library/report initial view, hover, language/theme and React remount do
not contact image providers. Both orderings have separate finite preparations.
The current button disables after one attempt per mount; durable receipts remain
authoritative across mounts/instances. A503/unknown result is never replayed.

Each preparation retains one exact-game metadata POST, at most32 candidates,
one artwork/cover/screenshot each and at most three fixed-host CDN GETs. Limits:
3MiB/image,8MiB total,4096 per dimension,2.1MP/image, JPEG/PNG only, metadata-stripping
re-encoding. Shared preparation deadline20s includes admission time before first
HTTP; metadata timeout at most8s and ordinary calls4s clipped to remaining time.
No dispatch starts after the deadline. Durable queries use1s statement/250ms lock
limits; underlying existing authentication/connection infrastructure keeps its
own bounds, so this is not a new end-to-end wall-time SLA. No transaction is held
across supplier HTTP or PDF rendering. PDF retains its24s preparation boundary,
12s killable render process,192MiB/16MiB/240-page limits and process reaping.

Twitch token/validate/revoke have distinct counts; cleanup gets its independent4s.
Token uncertainty/revoke failure remains unknown, without another signing/revoke
loop. Credentials never go to CDN. No retry, alternate source, arbitrary URL,
unknown redirect, HTML/animation/SVG or larger-image exception is introduced.
Official references reviewed: [IGDB images](https://api-docs.igdb.com/#images),
[artwork](https://api-docs.igdb.com/#artwork), [cover](https://api-docs.igdb.com/#cover),
[screenshot](https://api-docs.igdb.com/#screenshot),
[Twitch revocation](https://dev.twitch.tv/docs/authentication/revoke-tokens/).

Final release rechecks current session/credential/cutoff/owner, active report and
canonical bytes; image release also checks the durable admission. Three no-store
headers remain. Request-local safe bytes are cleared on completion; no server
media inventory/cache is introduced. Browser Blob expires at the supplied cutoff
or clears at hard401/logout/account change. Already delivered/downloaded copies
cannot be remotely erased. Closing is followed by ordinary logout, not a claim
that server closure reaches private files already saved.

Receipts carry game/asset/image/type/size/pixels/time, received/safe byte lengths
and SHA-256, source URL, cleanup and individual request counts, plus exact delivered
response length/hash. The bounded private response header excludes credentials,
owner, report text and purpose wording. PDF preserves purpose/provenance. Images
are presentation, not a new evidence stream or coverage improvement.

## Offline acceptance and retained failures

All providers were MockTransport; all accounts/reports/PG databases were synthetic.
`tools.verification.saved_visual_pg` uses normal `create_protected_app(values)`;
only external HTTP is mocked, not BffApplicationFactories or production issuers.
The task PostgreSQL extension and original base catalog were checked separately.

- Standard entry: nine missing/disabled/unadopted/expired/future/wrong-owner/report/
  hash/game cases made zero image key reads and zero image requests. Legal startup,
  GET and missing-CSRF attempts also made zero requests.
- Both Web→PDF and PDF→Web returned three safe images; concurrent Web gave200/404
  with one consumption. Reclick/rebuild did not reread keys or dispatch again.
  Original JSON/Markdown and research-ledger snapshots were unchanged.
- Separate cover-only, empty,404, timeout and malformed metadata cases passed for
  both uses without retry/refill. Cover stays vertical; empty retains full text.
- Focused backend270 passed; expanded entry/snapshot compatibility143 passed;
  final publication/configuration73 passed. Focused frontend17 passed, typecheck,
  protected build/loader and extension build passed. Actual material CI owns full
  applicable suites; these local runs are not a substitute.
- Component/HTTP integration preserves final session/credential/cutoff/deletion,
  canonical and hard401 boundaries; these cases are distinct from the PG matrix,
  not a claim that every failure was repeated through every browser.

First material d8d05ba CI36395846010/job108841913838 failed:23 backend failures,
9787 passes/two skips,309.77s. Ruff and both-platform full mypy passed; later
CLI/frontend/extension steps were skipped. Seven failures retained the old GET/
closed-route inventory, two still required IGDB keys in closed startup, and13
source-observer unit cases manually composed a legacy graph without explicit
synthetic keys. The remaining null-signup case found a real snapshot defect:
present null was discarded as absence. The correction preserves present invalid
values for the strict loader, keeps every denial assertion, gives only observer
tests explicit synthetic source settings, and avoids a duplicate closed startup
receipt in that manually composed graph. All242 focused affected/adjacent cases,
ten-file Ruff and mypy passed. This is a corrected tree, not a retry of the failed
job. The frontend workspace guide now documents its changed private POST/expiry
contract; full applicable material CI is still required.

Other retained failed attempts: an initial CLI isolation wrapper blocked Windows
TestClient socketpair (22 failures/20 errors,228 passes); the normal repository
conftest route corrected that harness error. Initial extension SQL `%ROWTYPE`
met driver formatting and rolled back; bound SQL fixed it. An initial PG combined
run passed positive/negative cases then hit nested asyncio in its failure-case
helper; the five failures were corrected and run separately. Initial duplicate
mypy module invocation, exact-edit/format precondition stops, and a wrong frontend
profile variable were corrected without weakening tests or adding retries.
The wrong-profile build is excluded from acceptance.

### Actual local browser and PDF inspection

Normal protected HTTPS BFF with task PG/mock HTTP was exercised in IAB and a
separate Chrome session, with distinct synthetic reports/admissions. No live
owner or supplier was contacted. IAB showed explicit loading, real320/390/640
CSS-pixel reflow and keyboard focus; English/Chinese and Light/Dark/System were
checked without image refetch. Desktop Chrome showed the hero, title, wordmark,
spacing and readable contrast. The Chrome image was already present at observation;
its click initiator was not independently instrumented. Do not infer automatic
prefetch from that observation; explicit/no-startup behavior has separate tests.

Each browser made one Web and one PDF preparation: per browser two token,
two validate, two metadata, six CDN and two revoke requests, all mocked. Chrome's
one explicit PDF POST returned359466 bytes; the newly created file in the resolved
Windows Downloads Known Folder had the same length and SHA-256
`395be80fef9c37bac1ce6139cbafbc05b1e9c7bbc4fd152ce3adee1e910549ee`.
The final PDF has21 pages, selectable text on all21,18 outline entries and203 link
annotations. Every page was rendered with Poppler and actually viewed, including
media/prices, last chapters, provenance and source appendix. The previous22-page
sample exposed an orphan final disclaimer; compacting six provenance label/value
rows removed it without changing canonical content or template v5 identity.
Cover-only and no-image front pages were also rendered and inspected.

IAB download acknowledgement did not create a matching file and is **not** disk
proof; its timed-out download wait was not repeated. A stitched IAB screenshot
contained repeated tiles and is excluded. Native Save As, extension reload/hosted
Send and a new real200% pass are NOT RUN; CSS640 is not200%. A second PDF-reader
open was policy-blocked for file URLs; no alternative access method was attempted.
Link/bookmark presence is structural verification, not a claimed native-reader
click. Both ordinary logouts were observed; Chrome signed-out UI and Blob count0
were independently checked. Browser console warning/error collection was empty.
Shutdown completed but retained Windows Proactor reset callbacks (`WinError10054`).

Temporary localhost trust thumbprint
`EFDCED4CD312E0B49910664D8D253AF174F85069` was imported with explicit author approval,
then independently absent from CurrentUser Root at08:01:58Z. An initial key cleanup
used the wrong expected basename and stopped after trust removal; directory readback
resolved the exact task key, removed and verified absent at08:02:17Z. No unrelated
certificate was changed; root private key was never persisted. All five exact
current-task PG containers were stopped after ID/task-label checks; synthetic
volumes and failure evidence remain. Browser-task admissions are closed. This
makes no claim to erase unrelated or historical retained objects.

The accepted protected bundle is58 files/3,111,546 bytes, main JS972,548 bytes.
Raw dist also contains non-public build metadata and is a different count.
Prior baseline58/3,110,867/main971,869 and prior CI971,865 remain separate builds.
The Vite advisory and original-main equivalent performance comparison remain open;
no compression or performance improvement is claimed. Windows synthetic timings
are not Linux production SLA. Setup used the author's exact-body execution approval,
not UI automatic-Setup proof. Exact esbuild0.28.1 lifecycle permission was added
in both npm manifests; lockfiles, Node and global npm configuration did not change.

## Live gate, custody and next work

The preferred object remains original A's `report-39872cccfe7c`, joint Hollow Knight,
IGDB14593/Steam367520/OpenCritic4002. No current owner UUID or current canonical has
yet been read. Reference JSON165526 bytes/SHA
`6ce89de67ab933bd1105fe5ce16363a4b75aace4dc96db1aa14061a409e0a07f` and Markdown32466/SHA
`69a3f6bbb9b38761c6f8b019ba7b3608413a3b73675aeb5d3df292f18ab7494e` are historical
references, not fabricated fresh validation. Missing/deleted/changed object stops
that object; no restore/Generate/transfer to a test account.

Before production: one consolidated approval must cover exact visual extension
installation, one adopted document/close, service/origin, reliable A binding,
secure credential reuse/input, fixed at-most60-minute window, Web1/PDF1,
Twitch token/validate/revoke at most2 each, metadata2/CDN6/16MiB, normal login/logout,
finite security/dynamic GET budgets, exact private receipt destination and closure.
Shared existing secrets must not be removed. No research/global/signup opening.
Normal security/session/audit writes are distinguished from the separately approved
visual SQL. No live request budget is inherited from the daily security allowance.

Production real-image chain, truthful game imagery, production PDF disk/all-page
acceptance and author aesthetic satisfaction remain separate unaccepted layers.
Offline success and no-image fallback cannot substitute for them. New private
joint derivatives/receipts must end no later than2026-10-02T16:00:00Z, subject to
any earlier applicable limit; passed deadlines require specific disposition.
At September28 08:02Z, September25/26/27 deadlines are reached, not proof of deletion;
September28/30 and October2/3 16:00Z deadlines remain future. [Custody](custody.md)
retains both Neon batches/four unknown terminal outcomes, Reviews receipt unknown,
D1–D4 prohibition, unknown baseline/final-files expiry and independent long-lived
DB security records. None was reopened, scanned, deleted or extended.

After this slice's delivery/acceptance/cleanup, the author queued security-contract/
Alembic-head decoupling, then automatic authorized image-cache display and automatic
first/cache-miss permission requests. The latter also includes a manual retry button
after refusal/failure, with reasons and fresh server authorization. It cannot reset
consumed budgets, silently widen/renew permission or retry in the background. These
are subsequent slices, not implemented or production-authorized by this record.

Full R4/R5/R6 and public release remain open. Original Hollow Knight technical
bounded PASS/coverage PARTIAL/content LIMITED/raw-response INCOMPLETE are unchanged.
A rereading A's report is not3 nondevelopers/4 games. Preserve A–I/seven workstreams/
R1–R8, G17AH sole34-row/DA, G17AG **OMITTED BY USER — NOT PASSED**, DA/6a/6b/W8,
generic proof scheduled=0, fixed v0.9, owner export/recovery and exact Release duties.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
