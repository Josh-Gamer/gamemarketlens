# Report extension reads and attempt10 network evidence

Role: implementation and bounded verification evidence observed October7,2026.
Baseline2651dd6a3fbd6b460b34a0c8c2cd7e94e696338a; branch
codex/report-extension-read-snapshots. The [handoff](../../PROJECT_HANDOFF.md)
owns delivery, actual CI and deployment status. This record grants no live window.

## November 21 saved strategy first read

On the hosted v37 build, B's first Library open of the saved Celeste report
previously reached the browser's 30-second strategy deadline and left PDF
unavailable. A read-only reload recovered the analysis and enabled the export.
For the two original diagnostic IDs, Render logged HTTP 200 and completed the
application sends at 10.276 seconds (strategy) and 2.788 seconds (image status).
Neither request recorded application cancellation. Browser phase events for
those IDs were unavailable. The point at which the browser lost its deadline
remains unknown. On a later Library open and reload, Render completed strategy
sends at 8.714 and 10.415 seconds. Chrome received their headers at 9.134 and
15.055 seconds and finished their bodies another 0.172 and 0.293 seconds later.

The GET read an entire saved strategy twice. Only the original report bytes
from the first read were used. It now pins those bytes with the owner's active
report read, reconfirms the session and validates the complete current strategy
once before release. The final original, version binding, referenced reports,
custody and no-store response checks still apply. Four content-free timing
markers distinguish the original read, session recheck, validated read and
release. Execution retains its pre-dispatch validation and reconciliation.

Six alternating pairs on the same synthetic report returned byte-identical
responses. Median handler time went from 29.46 to 19.63 ms with in-memory
storage and synthetic authentication. The two original regression failures
and paired timings are retained under `saved-strategy-reopen-20261121`.
Production database and network latency require a separate hosted observation.

## Attempt10: saved results, unsuccessful browser acceptance

The separately approved three-account attempt used the primary account, original
third test account and fourth test account, one English Sekiro report each,
existing sources/artwork and a USD3 model ceiling. The finite window started
17:59:48.840Z and closed18:14:26.909Z. It is NOT ACCEPTED and was not retried.

All three browser generation requests failed with ERR_SSL_PROTOCOL_ERROR after
about55-57 seconds. Server lifecycle evidence instead shows all nine model stages
completed and all three roots plus English presentations saved. The application
finished200 responses at18:06:16.085262Z,18:06:29.811651Z and18:06:36.728564Z;
disconnect was observed, application cancellation was false, and ASGI send
completed. This establishes server publication, not successful browser delivery.

Library counts advanced10->11,4->5,6->7. All three saved reports reopened with
14 chapters and Evidence45/44/44. Known root usage totals USD0.009280425; unread
language usage is excluded, so this is not the complete bill. Full three-report
worst-case reservation was USD2.459268. Actual queue counters/FIFO were not read
in this run; saved results alone do not close fairness/capacity acceptance.

Detail artwork returned503 for all three. One correlated server request,
dab97321-7c4a-4fd2-a63e-6fa1aca7a445, explicitly classified its image failure as
database lock_unavailable at18:12:51.286765Z, without browser disconnect. Concurrent
translation/strategy reads still validated canonical originals inside their
owner-locked transaction. The exact production lock holder was not observed.

## Scoped NetLog finding

The user supplied two stopped NetLog files under a local Desktop logs directory.
Only gamemarketlens.com target generation requests and their associated connection,
proxy and TLS events were extracted. Raw logs were not uploaded, committed,
rewritten or copied; unrelated URLs, credentials, headers and bodies were excluded
from retained extracts. Stop was user-confirmed, not independently UI-observed.

Two Chrome requests and one Edge request first completed TLS1.3, then recorded
SSL_READ_ERROR/net_error-107, error_lib16, error_reason139, ssl_error1 and HTTP/2
connection closure. Current [BoringSSL constants](https://boringssl.googlesource.com/boringssl/+/refs/heads/main/include/openssl/ssl.h)
name139 DECRYPTION_FAILED_OR_BAD_RECORD_MAC; the later194 shutdown-write error is
PROTOCOL_IS_SHUTDOWN. These are not evidence of an untrusted certificate.

The browser reports direct:// while TCP uses198.18.0.1 ->198.18.0.66:443.
The user explicitly confirmed system proxy OFF and TUN ON for this capture.
Browser-level direct therefore does not establish a physical direct route; see
the [Mihomo fake-IP documentation](https://wiki.metacubex.one/config/dns/).
The virtual route is observed, but the responsible hop or TLS corruption cause
is unknown. This was NOT a system-proxy-only acceptance. No proxy, TUN, DNS,
certificate or TLS verification setting was changed. A comparative paid run
requires another explicit finite window and observed network mode.

## Correction and preserved boundaries

Translation legacy/initial/language/revision readers and strategy reads now capture
bounded request-local bytes and receipts under the existing authorization lock.
They explicitly roll back and close before canonical, translation source-binding,
strategy graph/figure and original-hash validation. Failed capture or cleanup
releases no validated result. Every subject still uses an owned active original.

Finite shallow routing hints only choose receipts/owned report snapshots; they
do not replace complete artifact validation. Owner, report, language, revision,
attempt and receipt consistency remain. Older completed translations remain
readable after newer failures. No Session, deferred query or global cache escapes
the read transaction; a snapshot grants no subsequent write or execution authority.
Existing mutation, command reauthorization, fee, publication and image guards remain.

No schema/SQL/permission/configuration/dependency/timeout/slot or response-schema
change. SC18, max2, Render USD7, private membership, closed public signup, old
unknown liabilities and immutable JSON/Markdown remain. No production SQL or live
provider/model/image call was made by these repairs and offline verifiers. The
subsequent UI correction below narrows when existing image reads are dispatched.

## Verification

The exact worktree interpreter/editable install, schema2 Setup marker and both
sibling dependency directories passed preflight. This reuses the earlier
user-authorized manual exact Setup, not new automatic Setup acceptance.

- 108 focused unit/protected API regressions passed, including cleanup failures,
 three languages, saved revision binding, tamper rejection and old revision reads.
- Six focused strict typing targets and eight Python Ruff/format targets passed.
- Restricted PostgreSQL18.6/SC18: strategy, initial translation, selected language
 and revision-history reads each returned200 while a same-owner cached image
 returned200 during deliberately paused canonical validation. Independent
 exclusive owner AND session lock acquisition proved their transactions ended.
- Existing Library overlap, six single-report lock checks, eight parallel/delayed
 cached images, revocation denial/regrant reuse, owner/namespace isolation and
 unchanged claims/cache/original bytes passed. New image requests during probes=0.
- Deliberately held account/image admission share locks still returned bounded503;
 actual competing writes are not eliminated. Injected coordination is not measured
 production parsing cost. One local four-image run took1689ms, not a benchmark.
- Separate fresh restricted SC13 strategy HTTP/PDF acceptance passed saved analysis,
 CSRF, duplicate rejection, exact PDF digest and comparator retirement/custody.
- Separate fresh restricted SC11 language acceptance passed saved EN/CN/TW revisions,
 legacy retention, retranslation/retry, failed replacement/history, owner separation,
 concurrent/unknown guards and unchanged report slots.

Complete backend, dual-platform typing and guarded CLI are actual-material-CI
owned, NOT RERUN locally. Unchanged frontend/extension, native browser200%,
downloads and three-language visual PDF checks are NOT RERUN. Synthetic protected
PDF checks are not production/browser visual acceptance. Hosted image readback
and a clean three-account run remain separate gates.

## Material adoption and failed hosted readback

Backend material d500d765c0b5ce60321053e9accba0ea79a11eb4 was fast-forwarded and
pushed with native/connector agreement. Actual CI37671926531/job112965565906
passed11909 backend tests with two existing skips,901-file Linux/win32 typing,
1171-file Ruff/format and two guarded CLI paths. Frontend/extension scope-skipped.
Render Auto-Deploy dep-db39itm0tbcc7399uh1g independently showed d500d76 Live
at19:15:06.909Z.

Concurrent read-only reopening was NOT ACCEPTED: original bodies loaded and
A/B heroes decoded, but C's hero503 again classified database lock_unavailable
(request a77f5928-38fd-4b0f-b8c7-c22bbaa120d0). A translation503 preceded its inner
service diagnostic; B strategy also returned503. A's exact failing stage is
unknown. No report/translation/strategy execution was submitted. Existing image
reads do not constitute a new paid three-account generation window.

## Hidden Library thumbnail correction

The report route kept the hidden Library list mounted and every row enabled
its thumbnail request, dispatching unrelated saved-row images alongside current
report/translation/strategy reads. A new StrictMode deep-link regression
reproduced one thumbnail where zero was required.

Rows now receive explicit visibility from the workspace/route. Deep links cannot
dispatch Library thumbnails before or after detail loading. Visible Library and
legacy combined-list views keep normal artwork behavior. Deactivation aborts
pending work and revokes object URLs. Returning cannot automatically replay an
interrupted unknown attempt. Eligibility, attribution, authorization and cached
byte bounds are unchanged.

Four focused frontend files passed22 tests; typecheck and protected production
build passed with the existing large-chunk warning. A new original synthetic
fixture uses actual App/Library/report components and injected offline transport,
explicitly not production BFF/TLS. Real Chrome observed zero deep-link thumbnails,
one after Library navigation, keyboard reopening, Evidence open/Escape/focus
return and no console errors. Actual320/390/640 viewports had document widths
305/375/625 with no horizontal overflow. JPEGs were visually inspected and their
signatures/hashes checked; temporary viewport overrides were reset.

Two CDP JPEG captures timed out at3s/15s; normal tab captures succeeded.
Real Chrome200% was not independently verified; this lifecycle-only change
does not alter typography/layout or trigger the conditional real-zoom gate.
Formal three-language PDFs were not rerun.

The first lifecycle test assumed exactly one session read and failed under
StrictMode (21passed/1failed). Its corrected invariant is no non-session requests
while hidden; existing session protections remain. The baseline failure, failed
run and corrected22-pass run are retained separately. Hosted success after this
correction awaits actual material CI/deployment and saved-report readback.

## Attempt11: changed-node generation success, Library reads partial

The user retained system proxy OFF/TUN ON and changed their node. Node identity
and physical routing were not inspected; no new NetLog was captured. The approved
USD3/30-minute window ran20:04:57.975Z-20:15:02.381Z, October7. Main dc770ea and
runtime3c62c5d were independently verified. No configuration, certificate, plan,
membership or production SQL changed.

All three accounts completed one search/preparation, six matched identities and
English selection. Initial generation reached Steam Store's normal age gate
without model dispatch; each selected the available-sources continuation once.
Store content remained missing; Reviews remained independent. No generation or
model failure was retried.

The three continued requests were submitted together at20:10:28.369Z client time.
Browser monotonic durations were57.172/84.825/76.928 seconds for A/original third/
fourth, all200. Server durations were56.856/84.418/76.597 seconds, ASGI sending
completed, disconnect/cancellation false. Client/server absolute clocks were not
synchronized and must not be subtracted to infer network delay. All nine model
stages completed, observed poll counts4-8, no SSL_PROTOCOL_ERROR. Successful
bounded-reader ERR_ABORTED after validated200 responses is not a generation failure.

Library counts advanced11->12,5->6,7->8. Actual Library navigation and concurrent
reopening loaded all originals, English versions and1920px heroes; Evidence
opened and PDF buttons enabled. Downloads/formal three-language PDFs were NOT RUN.

| Account | Saved report | English revision |
| --- | --- | --- |
| A | report-812ea60bee5e | 97a2468c-f076-496f-af26-0d330c0bd9e2 |
| Original third | report-2b87cbc12d68 | ebbaf118-02b7-421d-807f-de7bce45a01f |
| Fourth | report-cce8ead86504 | 0e7d71c4-8275-454d-987d-eb6ad406bb7c |

Full read-surface acceptance is NOT PASSED: entering visible Library caused four
thumbnail presentation503s (one B, three C). Request
a36c491a-98cc-43f3-88c0-a04c332183af classified visual configuration database
lock_unavailable after3082ms. Three failures preceded inner visual diagnostics;
their exact stage/lock holder remain unknown. No thumbnails were retried. Later
successful detail heroes do not erase these failures. Visible Library still
dispatches its permitted row images concurrently; hidden suppression does not
bound that burst.

The changed-node sample establishes three-account generation/save/reopen success
with two execution slots and the USD7 service, not sustained capacity, full FIFO
acceptance, clean Library artwork or proof that the old node solely caused TLS
failures. Provider stage timing is retained; queue counters were not queried.
Worst-case combined reservation USD2.459268 was below approval. Actual billed
token cost was not read; reservation is not reported as spending.

External live-attempt11 contains scoped metadata, content-free diagnostics,
version identifiers and inspected JPEG proof, with a complete evidence manifest.
No raw headers, credentials, report bodies or unrelated traffic enter Git.

| Evidence | SHA256 |
| --- | --- |
| network.json | 18cd6ac6ffbdafacabb955e7e5d4ce1efcc0717a47c6b3d058ee9345d1a5de39 |
| server-diagnostics.json | 1c7c618006fd7e669ce667b0a34dc62a3592bc99eb94065e788be636a352477a |
| read-failures.json | ea0cfbc19cdb45f122d84978890d612c66f4cdbd63c6fa9478a2411b155ae056 |
| reopened.json | a2ef70898010ff509e5830845ce3914ad74b6f84feb885e77c5766cc5cc84b6c |
| gmltest3-saved.jpg | 22044af83c32d1217356bca78cd54f53dc69ccf1ed309b5bad58dbdcc91a0e65 |

This evidence-only continuation changes Markdown, not runtime. Runtime suites
are NOT RERUN. One concurrent Escape action timed out after all three dialogs
had closed; fresh DOM verified closure, with no business action replayed.

## Preserved earlier failures and reproducibility

The first new unit run had28 passed and two setup/teardown errors: pytest used
a1MiB parameter as its automatic test ID, exceeding the Windows environment
variable limit. Explicit short IDs fixed the harness; the oversized-payload
assertion remains and passed. The large original log is retained externally.
Two exact task output-reader processes were stopped only after verifying no test
child remained; no test execution was terminated or silently retried.

Initial preflight used an incorrect package distribution name and was corrected
from pyproject without environment repair. Missing-path/Windows wildcard reads,
ambiguous literal-edit guards and one pre-execution JavaScript syntax error
made no repository write. Initial format failures were fixed by checked literal
edits. Assertions, worker settings and retry policy were not weakened.

Reproduce the SC18 overlap using
backend/tools/verification/visual_read_contention_pg.py --candidate with a fresh
labelled task container and external output. The new
report_extension_contention.py probe supplements existing authorization/cache
tests. strategy_pg.py --http and report_language_versions_pg.py independently
exercise stored payloads. All run with finite guarded offline child budgets.
All three task containers were stopped after exact name/label verification;
their data and logs remain retained.

Stable external artifacts: report-extension-read-snapshots and live-attempt10
under this conversation's attachment root. live-attempt10/evidence-manifest.json
pins scoped requests, lifecycle correlation, reopening and NetLog extracts;
no private report bodies or raw network logs enter Git.

| Evidence | SHA256 |
| --- | --- |
| regression.log | c1f7a5139844afb877e403023e0b386f329051c481e44afaef3ca74c32c43f9d |
| native/contention.json | d47d17837ceb83effad32e94185ddf07ae43a1696a5286a42fb43e9f854c6d50 |
| native.log | f537b26b668dbf2f97a3d8249bb977206bc053d1d3c7e06591df1f4943c6dab3 |
| strategy-http.log | a61f852f30c6e10b96396dc2659c4778e3580d1ef32ff33b1879058c4a579e22 |

The approved Goal remains incomplete: clean original-third-account concurrency,
finite automatic risk disposition, cost calibration, loading/footer, protected
admin and unified-report A-D remain. B integration stays deferred; E is separate.
