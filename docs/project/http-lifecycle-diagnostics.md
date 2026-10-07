# HTTP lifecycle evidence for TLS investigation

Role: bounded implementation and verification evidence, observed October7,2026.
This extends request diagnostics; it does not establish the TLS failure's cause
or complete three-account acceptance. Git/CI/adoption status belongs to the
[current handoff](../../PROJECT_HANDOFF.md).

## Observed gap and scope

Attempt08's C request had a browser SSL protocol error while its application
trace eventually recorded status200, response_sent and disconnect_observed=true.
The old receipt had no separate disconnect/ASGI-send timestamps or Render
request reference. Those missing observations cannot be recovered retrospectively.
The retained minimal preflight identifies the same Render instance rtvks,
start12:15:43.981533Z and finish12:16:43.125544Z (59144ms). The separate browser
clock's51704ms duration is not an exact cross-clock interval.

The [image contention repair](visual-read-contention.md) independently shortens
database lock duration. It neither explains nor fixes a TLS protocol failure.
The October7 read-only check still showed901a756/dep-db34vd3rjlhs7384l76g Live;
there was no newer build or skipped event visible. GitHub material
CI37641859111/job112862629816 was independently successful. Read-only settings
confirmed main, empty root, checksPass and exactly the five documentation
exclusions. bdb6667 includes backend changes and no deploy-skip commit phrase.
Git credentials identify the existing account. After user-completed GitHub
sudo-mode verification, the existing Render installation explicitly included
Josh-Gamer/game-market-intelligence-agent and had checks/actions/status/deployment
permissions; it was not suspended. Missing repository access was not observed.
No configuration, permission, manual deployment or credential was changed.
The missing automatic trigger's cause remains unknown.

## Runtime observation

The existing protected /api/v1/ ASGI middleware records these finite events using
its existing request UUID, UTC and monotonic elapsed milliseconds:

| Event | Observation boundary |
| --- | --- |
| request_started | Receives a bounded, optional Render-reference hash |
| http_send_started | Immediately before awaiting response-start, final-body or final-trailers send |
| http_send_returned | That exact awaited ASGI milestone returned |
| http_send_failed | Send raised; finite message kind and cancelled/os_error/other only |
| http_disconnect_observed | First disconnect message actually returned to the application |
| request_finished | Separates ASGI completion, application cancellation and unknown browser delivery |

Successful intermediate streaming chunks are not logged, so log volume does not
grow with body chunk count. A conventional response adds four milestone lines.
Exceptions, including cancellation, propagate unchanged; no synthetic response,
extra receive/polling, timeout, retry, cancellation policy or body read is added.
Disconnect observation occurs only when the underlying application calls receive;
absence of that observation is not proof of a connected client.

The legacy response_sent label remains compatible, with explicit
asgi_send_complete and browser_delivery=unknown fields. Promised trailers must
finish before ASGI completion. An exception after completed sends remains an
exception while retaining that completed-send fact. A surrounding error handler's
response outside this middleware is not observed by it.

[ASGI's HTTP specification](https://asgi.readthedocs.io/en/latest/specs/www.html)
defines send/receive boundaries, including optional trailers and disconnect
behavior. An ASGI return is not a browser acknowledgement. Even a fully completed
application trace cannot prove TLS/edge/proxy/client delivery.

[Render's logging documentation](https://render.com/docs/logging) identifies
Rndr-Id on both upstream request and downstream response. This implementation
stores SHA256 of exactly one1..128-byte printable non-space ASCII header value;
absent, duplicate or malformed values receive finite states without the value.
The hint is untrusted, not proof of its issuer, authentication or permission.
It is not reflected in application responses. Authorized future correlation can
hash the independently observed browser header bytes and compare digests.
No raw header, cookie, payload, query, exception text or private report is logged.
Render instance/deploy/resource evidence still comes from platform observations.

## Verification and retained limits

Changed owner: API request observation plus its diagnostic regression tests.
Local focus: HTTP lifecycle, existing request/translation/visual/provider/
research diagnostics and protected report translation integration.107 tests pass;
eight-target strict typing and five-file Ruff/format pass. The existing synthetic
network/provider barriers remain active. Cases include actual task cancellation
during blocked send, send errors at start/chunk/final body, partial streams,
trailer completion, late exceptions, concurrent context isolation, unchanged
401/response bytes, repeated disconnects and bounded/hash-only edge hints.
Zero and200 intermediate chunks produce the same six transport receipt lines.

Initial format check failed on the new test's layout; exact edits corrected it.
The first five-target typing command could not resolve three existing test-helper
imports. Including their three explicit source files corrected target discovery;
no assertion, source behavior, dependency or typing rule was relaxed. Both failed
logs and successful corrections remain in the external task attachment folder
http-lifecycle. An ambiguous import exact-edit was rejected before any write.

Complete backend, dual-platform typing and guarded CLI are actual material-CI
gates, not duplicated locally. Frontend/extension, task-PG, native browser200%
and multilingual/PDF appearance are not rerun: no UI, database, report content,
export, schema or provider contract changes. HTTP synthetic tests are not browser
or TLS acceptance. SC18, max2, Render USD7, private admission and old liabilities
remain unchanged. No live source/model/image call or production migration ran.

The remaining TLS investigation must correlate an authorized browser observation,
the new ASGI trace and Render deployment/instance/health/resource evidence.
Privacy-stripped local NetLog and controlled network comparisons need their
applicable authority; none were captured or executed by this slice. A no-model
timed diagnostic endpoint is not added here. A fresh paid three-account window
cannot be inferred from prior closed attempts or these offline checks.
