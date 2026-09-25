# Phase 6G — R5.1: Render Paid-Instance Performance Optimization

## Authority and baseline

The author approved this independent slice after the R5 public-test capacity
implementation was delivered and reconciled at d4b44ca. Capacity material154152e
passed CI36079234143; its17 PG gates passed. Production r5pc0023/application
coverage and3000/24 were adopted under separate approval at2026-09-25T06:06:27Z.
Two-user login/list/logout acceptance used2 GET,1 token and2 authorizations.
Capacity delivery closed atd558135; registration and research remain closed.

This slice targets the existing USD7/month,0.5CPU,512MB,one-instance service.
No additional paid plan, service, disk or instance. Code, configuration, tests,
documentation and Git are authorized; production performance adoption requires
one final exact section7 confirmation. Since main uses checksPass, hold the
performance main push until that production confirmation rather than silently
causing an automatic deployment. Local commits are allowed meanwhile.

Native Render baseline on2026-09-25 approximately05:20-05:36 UTC:

| Item | Observed baseline |
| --- | --- |
| Service | srv-daj0dkm7bikc73aac6g0, Oregon, gamemarketlens.com |
| Plan / instances | 0.5c-512mb,USD7/month,0.5CPU,512MB,manual1 |
| Live source | 154152e / dep-daqscqavcj2c739pnvg0 |
| Blueprint | exs-dairu8p5efls73en668g,Sync paused; initialization mode disabled |
| Deployment | main/checksPass,existing five document exclusions; no pre-deploy hook |
| Application | workers1,reloadfalse,request drain25s; platform default30s |
| Database engines | each pool5 + overflow5,wait30s,pre-ping,recycle1800s |
| Health / maintenance | TCP,maintenance disabled |
| Edge caching | None,after the explicit restoration described below |
| Metrics limits | CPU/memory graphs available; response percentiles require Pro,not purchased |
| Security | required compensation,600s freshness; login/session/research/signup boundaries preserved |

The author's first settings authorization preceded the independent slice request.
Common static files was saved at approximately05:29 UTC. Existing code still
marked all public files no-store; no benefit was claimed. At05:33 UTC the author
required complete header coverage or restoration. Because authenticated download
and redirect coverage was incomplete, None was saved and read back. That is the
current setting. No further production save/restart/Blueprint sync is authorized
before this slice's final table. Local cache/plan checkpoint5440eb3 was isolated;
86ace65 reapplies it on this slice after capacity closure.

## Measurement and adoption rules

Compare one and two actual processes using identical synthetic identities,
reports, workload, provider delays and cache state. Measure throughput,latency
P50/P95,CPU,peak memory,failures/timeouts,pool waits,total DB connections and
mock token acquisition. Bound resources where supported and state differences
from Linux Render and remote Neon. External provider/model/network calls remain
blocked; only the explicitly owned local PostgreSQL fixture may be used.

Use normal accesses,simultaneous sign-in,600s observation expiry and real worker
replacement. Verify cross-process same-user coalescing,revocation,rate and durable
budget accounting. Keep24 tokens/day. Do not raise pool limits without measured
pool queuing and demonstrated DB headroom. Measure connection acquisition,
query/lock waits and wake-up separately; local PG cannot establish Neon wake-up.
Include new/old deployment overlap when calculating connection demand.

Only admitted content-hashed public assets may be cached. Shell,stable-name
assets,session/auth/private reports,downloads,redirects and errors must have
explicit safe policies. Inspect CDN-Cache-Control precedence and actual response
headers. Verify user isolation,new-build/old-page behavior and rollback. Native
anonymous evidence cannot claim successful authenticated production coverage.

Review graceful shutdown against request/cleanup duration,finite HTTP readiness
without provider traffic,and paid private ingress. Preserve exact host,session,
CSRF,TLS and check-gated deployment. Never sync the old initialization Blueprint.
Every adopted setting must have an exact rollback value and measured rationale.

## Execution status

Local preparation only. Six-file cache/plan checkpoint passed563 focused tests
before isolation; it has not passed the complete performance acceptance or been
pushed/deployed. Existing complete capacity CI is not performance acceptance.
Docker Desktop was initially stopped; starting the existing installation restored
the existing PostgreSQL18.6 image. No software/dependency installation occurred.

## Local implementation and measured decisions — September 25, 2026

This section records local acceptance only. Production still runs capacity
material154152e with r5pc0023 and Cache Profile None. The performance branch
has not been pushed to main or adopted. The two saved local checkpoints were
rebased as bff3d6e (cache/plan) and a4d442d (baseline) onto d558135.

### Cold-start risk and bounded correction

The first matched experiment preserved a real failure: one worker passed, but
two cold application processes completed only4/8 local sign-ins. The existing
global token permit interval was10 seconds, equal to the entire10-second check
deadline. A second worker without an in-memory token could not wait for its
permit and still finish the check. This also matters during old/new instance
overlap, even when the chosen steady configuration remains one worker.

The author explicitly asked to resolve that risk. Additive revision r5pt0024,
after r5pc0023, changes token permit spacing to one second. It preserves the
24-token/day hard cap,3000 GET/day,one GET/second,eight admitted checks,required
true,600-second fixed observation lifetime and every session/security boundary.
It changes only permit_password_revalidation and the revision literals in
adopt_password_revalidation/expand_password_revalidation. Existing roles,
function ownership/signatures/ACLs,table constraints,counters,policy receipts,
coverage and registration state are unchanged. Metadata only selects one of
two finite complete catalog fingerprints; a marker never bypasses catalog
admission. Old r5pc0023 remains admitted for code-first deployment.

The frozen new complete fingerprint is
0fad2debbd347ed506d18d40f199132bdb9243833df254ed4cde6dd12d386f85.
The local PG18.6 acceptance verified all29 tables,292 columns,74 indexes,
91 policies,55 functions,497 constraint records and triggers, plus runtime,
receiver/checker admission and idempotent operator replay. Exactly three
function bodies differ. A migration-role downgrade to r5pc0023 restored the
complete prior fingerprint be048630a780d5da09682ed4732fcaad0c493c199b79fb5fd24027b25f778299;
re-upgrade restored the new fingerprint. Both preserved policy and used budgets.
Rollback is an exact inverse, not a stale database restore.

Separate real-PG cases verified one-second no-charge waits,non-reusable permits,
no refund after connection loss,70/90% token flags,and rejection at24. No Auth0
load or production database load was used. Auth0's current official
[Free public limits](https://auth0.com/docs/troubleshoot/customer-support/operational-policies/rate-limit-policy/rate-limit-configurations/free-public)
list30 token requests/second,300 Authentication requests/minute and2 Management
requests/second. Our application limits remain lower; these published limits
are not a performance or availability guarantee.

### Matched one/two-worker results

The reproducible tools are render_performance_postgresql.py,
render_performance_worker.py and render_performance_windows.py. Four serial
trials used order1,2,2,1. Each trial ran the complete configured application,
five real SQLAlchemy engines,100 synthetic bound users,a local PostgreSQL18.6
database,and MockTransport with50ms latency and an86400-second token.
The normal workload used eight active client operations and two batches of160
empty report-list requests; local sign-in used eight verified synthetic OIDC
claims and the real existing-binding/session-issuance owner.

Windows Job Objects capped the aggregate application process group at0.5 CPU
and512MiB committed memory. The eight-logical-CPU host used625/10000 CPU rate.
Windows virtual-environment launcher children are included in job accounting.
The database,load generator and instrumentation ran outside this job. This is
not Linux cgroup/RSS equivalence,remote Neon latency,Auth0 interactive login,
JWT-validation cost,Render TLS/proxy/CDN cost,or realistic large report content.
Resource caps were installed before heavy application imports.

| Metric, four normal batches per configuration | One worker | Two workers |
| --- | --- | --- |
| Throughput range / arithmetic mean, requests/s | 10.60–10.91 /10.76 | 10.06–10.61 /10.24 |
| Service P50 range | 636–658ms | 644–675ms |
| Service P95 range | 1080–1094ms | 1094–1119ms |
| Aggregate peak committed memory, all scenarios | 146.52MiB | 288.23MiB |
| Normal mean CPU | approximately0.50–0.53 core | approximately0.50–0.52 core |
| Unexpected failures / timeouts after correction | 0 /0 | 0 /0 |
| Mock tokens per cold start with expired observations | 1 | 2 |
| Maximum observed DB connections, including fixture/admin | 36 | 48 |

Percentiles use the empirical lower quantile. Service time excludes the
load-generator semaphore queue; its separate160-request burst P95 was roughly
14–15 seconds. The initial failed baseline recorded queue-inclusive latency
only,so that value is not compared to corrected service latency. Four batches
are enough to reject an evidenced benefit from doubling workers here,not to
claim statistical significance or a production SLA.

Across1588 measured requests,1540 succeeded and48 intentionally returned401
(revoked session) or503 (upstream429/exhaustion); there were zero timeouts or
unexpected failures. Both two-worker cold trials completed8/8 in approximately
7.77/7.86 seconds; actual process replacement followed by expired-cache access
completed8/8 in approximately7.79/7.67 seconds. Sixteen same-owner expired
requests shared one GET across processes. Distinct-owner reads remained globally
spaced; fresh observations survived process replacement without token/GET I/O.
A logout on one process was honored by both. Upstream429 did not retry, and
exhausted daily budgets produced zero upstream calls. The original4/8 failure
and all excluded environment/test incidents remain recorded.

**Adopt one worker.** Two workers offered no measured throughput improvement,
approximately doubled memory and token cold-start use,and increased connections.
The r5pt0024 fix remains useful for deployment overlap and future verified
configuration changes; it is not authorization to run two production workers.

### Connection pools, shutdown and readiness

Keep pool_size5,max_overflow5,pool_timeout30,pre_ping and recycle1800. Normal
pool-acquisition P95 was tens of microseconds. One first-batch outlier reached
437ms and same-owner expiry bursts reached about200ms,alongside CPU saturation,
physical connect/query delays and lock waiters. Overall observed query maximum
was472ms. Pool timing subtracts measured physical connect duration but still
contains instrumentation/scheduling overhead; it is an upper bound on queuing,
not a claim of purely database pool contention. Local PG does not establish
Neon compute/connection headroom,remote locks or database wake-up latency.

Per worker,three active runtime pools have a theoretical30-connection maximum;
two admission-only receiver/checker engines each have the same configured10
maximum but normally retain one connection apiece. Thus the configured five-pool
ceiling is50 per worker,100 for two,or100/200 during old/new deployment overlap.
The observed pool inventory reached17 connections for one worker. Independent
checker/receiver psycopg connections are additional and must not be omitted.
Eight admitted upstream checks do not cap all waiting request DB sockets.
The sampled36/48 totals include synthetic fixture/admin connections and are
not advertised as pure application use. There is no basis to raise limits.

Retain Uvicorn's25-second drain and Render's30-second default. Application
lifespan cleanup in the real-process trials took0.41–1.05 seconds after requests
settled. Checks remain bounded at10 seconds; independent DB operations retain
connect5s/statement2s/lock1s. A pool wait may outlast the25-second drain,so
cancellation/fail-closed behavior remains necessary. These tests did not send
Linux SIGTERM during a live production request,and the Uvicorn drain timeout
does not bound every lifespan callback. No unconditional30-second guarantee is
claimed and no speculative larger shutdown setting is adopted.

A lightweight /health/ready handler returns empty204 only after bundle and
application startup admission succeeds; otherwise503. Readiness clears before
resource teardown. GET/HEAD on the exact raw path requires no cookies,Auth0
call or DB query. Render can select a verified alias Host,so this one public
constant probe is independent of the business Host guard. Encoded paths,
queries,other methods and every business route retain the exact guard.
The two readiness tests verify startup failure,teardown,no repeated resource
access,and that an internal Host cannot use the probe exception to access
session or application content. This signals application startup/readiness,
not continuous database health. Production TCP-to-HTTP adoption is still pending.

The paid plan allows private ingress from workspace/region peers. Exact Host
validation rejects ordinary internal-host requests but does not authenticate a
peer forging the canonical Host. Existing application authentication,CSRF and
session checks still apply; forwarding headers remain untrusted. Keep this
workspace trust boundary explicit. No network isolation or paid service was
added. The legacy Free-named class/environment values remain compatibility
names only.

### Browser/CDN cache contract

Only admitted content-hashed public JS/CSS/assets,successful GET/HEAD,status200,
and no Set-Cookie receive public,max-age=31536000,immutable. A server-owned
marker is set only after exact host/scheme/path and complete build admission.
The outer policy removes and replaces Cache-Control,CDN-Cache-Control and
Cloudflare-CDN-Cache-Control together. Every other application response uses
no-store in all three,including HTML,stable mark,authentication/session,
private reports/downloads,partial responses,redirects,unknown assets and errors.
The explicit outer500 handler emits no private exception text. Render ingress
errors and readiness also use all three no-store headers.

Local tests cover two synthetic owners and every one of the55 extensions in
Render's [Common static files list](https://render.com/docs/web-service-caching),
plus JSON/Markdown,against14 status codes. They also cover GET/HEAD,forged
high-priority public CDN headers,actual
static routes,session/reports,303,404,405,503 and unhandled500. Build-version
tests preserve immutable old cached bytes,select the new shell/graph on new
deployment,and restore exact old bytes on rollback. An uncached old lazy chunk
after deployment (or new chunk after rollback) is404/no-store; the existing
LazyWorkspaceBoundary displays its controlled load error and does not replay
business requests. Manual reload obtains the current shell. This is bounded
version compatibility,not indefinite availability of every historical chunk.

Anonymous production baseline at05:43/06:05 UTC showed root,stable mark,
session/reports errors,missing JS and405 as no-store/CF-Cache-Status:DYNAMIC.
The correct real assets index-d1oisviX.js and index-LemYBt4r.css returned200,
no-store,DYNAMIC,no Age,no CDN-Cache-Control,no Cloudflare-CDN-Cache-Control,
no Set-Cookie,Vary:Accept-Encoding. HTTP and www canonical301s were DYNAMIC
without Cache-Control or the two CDN headers; those provider-generated
redirects are outside the application middleware. Initial formatting failures
and two requests accidentally aimed at root were excluded from asset evidence.
Successful authenticated production download/cache coverage has not yet been
claimed. Keep Cache Profile None until final adoption and header verification.

### Token budget and unresolved provider rights

Keep24/day. With configured86400-second lifetime and the client's one-second
expiry margin,a continuously warm single worker needs about1–2 token acquisitions
per UTC day; two workers need2–4. Cold starts lose the process-local token and
each active cold worker can require one additional acquisition. Warm durable
observations survive process restart,as demonstrated,and defer token demand
until an expired observation needs a GET. Twenty-five cold starts in a day can
exceed24 even with a long token lifetime. If actual expires_in were3600,continuous
use can need25 per worker/day before restart headroom; in that case28/day would
cover one worker plus three extra cold starts,subject to separate approval.
Two workers with that lifetime would require roughly50 plus restart headroom.
No96/day change is proposed.

The Auth0 API configuration showed86400,but a newly issued production token's
actual expires_in remains unobserved. Do not turn configured lifetime into a
measured supplier fact. Free entitlements were rechecked natively: USD0,
25,000 users,1000 M2M/month,Database Connections Included and Custom SMTP Included.
Email Workflow was marked Trial (welcome/reset/verification); trial resets/OTP
worked but post-trial email,OTP and recovery continuation is unresolved.
The current [pricing table](https://auth0.com/pricing) marks Email Workflow
as excluded from Free. [Trial-expiry guidance](https://support.auth0.com/center/s/article/Question-regarding-the-Free-and-the-Trial-plan)
says Trial-marked features do not survive expiry. Older official repository
email documentation says basic workflows are Free and customization is paid;
the current [email documentation](https://auth0.com/docs/customize/email)
describes SMTP/workflows without resolving that entitlement distinction.
The [OTP documentation](https://auth0.com/docs/manage-users/user-accounts/verify-emails)
explains Universal Login,Flexible Identifiers and Identifier-First prerequisites,
but does not grant this tenant post-trial entitlement. Thus the exact existing
OTP/password-recovery flow remains unconfirmed after trial expiry; trial success
or SMTP inclusion is not sufficient evidence. Management API audience quota
treatment is separate from the application's24/day limit. No subscription
purchase or support message was sent.

### Verification and delivery boundary

Local results: the initial342 focused backend tests passed. The expanded complete
cache matrix then passed800 tests in33.47s; these groups overlap and are not
summed. Full strict mypy over547 source/test files passed after correcting the
test client's httpx2 response annotation. The initial11 typing errors in that
new file remain a corrected failure. Final Ruff check/format passed665 files.
The protected production build and frontend typecheck passed (606 modules).
Its existing791KB entry-chunk warning remains; no bundle-size benefit is claimed.

The canonical full frontend run completed with exit1 in1082.58s:1238 passed and
seven failed across77 files. All seven were reported test waiting timeouts at
5000ms; there were no assertion,worker/RPC or unhandled errors. The affected
cases were ITAD history regeneration (6420ms), ITAD successful product action
(5765ms), OpenCritic history regeneration (5498ms), its combined/initial-IGDB
success actions (7340/7420ms), and confirmed/unknown capacity deletion
(6519/5897ms). These reported durations are not production timings.

Cost review found existing scoped form/dialog/saved-pane queries, reused mounted
controls, and waits for the required completed/focus state. Remaining whole-page
queries assert global cardinality,focus or visibility and were preserved.
Only these seven local waiting budgets changed5000→10000ms. Parameterized
declarations register one row at a time where necessary to retain5000ms for the
unaffected partial/unavailable rows. Titles and every test callback remained
byte-identical, verified with the TypeScript AST against HEAD. An initial
diagnostic also compared enclosing describe callbacks and was rejected as an
overbroad comparison; the corrected test-only comparison passed all28 declarations.
No fixture,interaction,assertion,production code,helper,worker,pool,isolation,
parallelism,retry or global runner setting changed.

A zero-residual process preflight preceded the focused owning-file run:65/65
passed across the four files in15.15s. Additional full frontend run:
**NOT RERUN - local-wait-budget exception**, under AGENTS' measured cost-first
rule. This closes only the identified local waiting failures; the original full
failure remains recorded. Actual material CI remains required before deployment.
Complete backend/CLI/platform acceptance is CI-owned,not falsely claimed local.

Real Chrome loaded the identical protected production build twice per mode on
fresh task-owned loopback origins. Baseline no-store fetched entry JS791143B and
CSS38231B twice; optimized immutable policy fetched each once. The second visit
avoided two requests and829374 uncompressed response bytes. HTML537B and the
stable mark440B were fetched twice in both modes,with all three no-store headers.
The optimized asset responses used public,max-age=31536000,immutable in all three
headers; there is no local CDN,so no CF HIT claim or production latency claim.
The protected frontend correctly refused business startup on plain HTTP and made
no session request. This gate verifies actual-build resource reuse only;
authenticated behavior is covered by the separate synthetic/PG gates and awaits
bounded production header acceptance. No TLS/security exception was introduced.

Build-version tests separately verified old/new/rollback graphs. Frontend layout,
interaction and extension production bytes are unchanged; new real200%/download
native-picker acceptance is out of scope,not newly passed. Four cache tabs and
both loopback servers were closed. Server interruption exit1 is cleanup,not an
acceptance failure. Synthetic PG containers are stopped; retained artifacts are
synthetic metrics/catalogs and response headers only.

Documentation review covered AGENTS,HANDOFF,README,architecture,sample_report,
project-positioning and demo_walkthrough. README/architecture/positioning receive
the bounded cache/readiness/paid-instance explanation. The canonical sample and
demo actions are unchanged,so those two files require no modification.

Synthetic task PG containers were stopped after measured runs; artifacts retain
only synthetic metrics/catalogs,not live provider responses,cookies or credentials.
Production settings,code and database remain unchanged by this local work.
No performance guarantee or public launch is asserted.
