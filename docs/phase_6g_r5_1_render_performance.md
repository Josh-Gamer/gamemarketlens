# Phase 6G — R5.1: Render Paid-Instance Performance Optimization

## Final production state — September 25, 2026

The approved performance adoption completed on the existing USD7/month single
instance: source33eb893, schema r5pt0024, HTTP /health/ready, synchronized safe
Blueprint and Common static files. Public JS/CSS produced edge HIT; private
responses remained no-store. One worker and existing pool limits remain.
Sections before section7 preserve dated preparation and local checkpoints;
their then-pending adoption statements are historical. Sections7–13 own the
approved production actions, final evidence, budgets, custody and limitations.
Public registration and research remain closed; this is not a public launch.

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
At the local checkpoint, production settings, code and database remain unchanged.
No performance guarantee or public launch is asserted.

### Blueprint correction after the author's review

The author identified that leaving the initialization recipe in place did not
finish deployment-configuration maintenance. The earlier decision to preserve
its hardcoded disabled mode is superseded by this bounded correction:
render.yaml now declares healthCheckPath=/health/ready and the existing
maxShutdownDelaySeconds=30, and uses sync:false for both GMI_BFF_MODE and
GMI_RENDER_INGRESS. The paid plan and one instance remain explicit. The
[Render specification](https://render.com/docs/blueprint-spec#prompting-for-secret-values)
says existing-service updates ignore sync:false variables. Thus the live enabled
mode and custom-origin ingress remain dashboard-owned instead of being reset to
bootstrap values. Other existing environment variables omitted from the file
are preserved; no credentials are put into the Blueprint.

Fresh creation still requires explicit configuration: the missing/default mode
is disabled with zero BFF routes, and cannot satisfy the production readiness
probe. This operational recipe is not a promise that an unconfigured new
service is ready. Auto Sync remains No. One manually reviewed Blueprint sync,
after code/CI/initial probe acceptance, replaces the earlier standalone health
Save proposal. Its preview must match the exact allowed changes below; an
unexpected environment,build,region,domain,scaling or resource difference stops it.

The correction changes render.yaml and its two existing contract tests only;
backend production and migration bytes remain those of739e54d. Related451 tests
passed in3.86s, two-file Ruff passed, and complete547-file strict typing passed.
Because shared deployment configuration changed after the prior full run,
a new canonical full frontend run started with zero residual processes. It
completed with exit1 in1120.10s:1242 passed and three waiting timeouts across77
files. Foreground burst coalescing took5118ms, the fourteen-section joint report
case5159ms, and the ITAD partial product action5316ms against5000ms budgets.
There were no assertion,worker/RPC or unhandled errors; every other case passed.
The prior seven corrected cases passed in this new complete run.

Cost review retained scoped form/navigation queries and mounted controls.
Remaining global queries verify current focus,visibility,cardinality or absence
across transitions; no redundant polling or repeated fixture setup was introduced.
Only these three cases' local waiting budgets changed5000→10000ms; ITAD's
unavailable row remains5000 and its previously corrected success row10000.
TypeScript AST comparison verified all16 test declarations' titles and callbacks
byte-identical against739e54d. Fixtures,interactions,assertions,production,shared
helpers and runner settings did not change after this full run. A fresh
zero-residual preflight preceded all three owning files:36/36 passed in14.47s.
Frontend typecheck also passed. Additional full frontend run:
**NOT RERUN - local-wait-budget exception**. This resolves those local waiting
failures only; neither failed full run is recorded as a pass or proof of broader
timing stability. Actual complete material CI remains mandatory before deployment.

The first append attempt was rejected before execution by automatic approval
review with only "blocked by policy". The author explicitly requested a retry.
No production action or repository mutation resulted from that rejected attempt.

## 7. 完整生产采用确认表 — 已批准

本表替代上一条未包含 Blueprint 同步的旧确认请求。
作者于2026-09-25 UTC回复“批准”，授权按本表执行；窗口、对象、预算及回退范围不变。
采用对象、固定 SHA 与完整回归/定向复验结果已记录在下节，供本次最终确认。
拟部署的应用源码与739e54d中的 backend/src 及迁移一致，分别固定为
7d81c47b303da564746a40995da626df5395c0b2、
2cce671e0f648d044172916d419c2eb54aa0778e；
修正后的 render.yaml blob 为 cf9c121b8da693c0fdc885f7afff1e27034d8d89。
其后只允许文档提交随行；改变运行内容必须重新界定确认对象。

| 项目 | 精确对象、动作及限制 |
| --- | --- |
| 执行窗口 | 2026-09-25 08:00–12:00 UTC，北京时间16:00–20:00。不自动延期；确认或准备晚于窗口则不启动。 |
| Git 与部署 | direct FF/main-only 推送最终固定提交及仅文档后续提交，完成适用完整 CI、正常 checksPass 自动部署及状态收尾。CI 失败不绕过，不开 PR、远程 feature、tag 或 Release。 |
| 现有 Render | 仅 srv-daj0dkm7bikc73aac6g0／gamemarketlens.com，Oregon。现有0.5c-512mb、USD7/月、0.5CPU、512MB、单实例、1 worker。先前已接受 Live 源码154152ef062c9a8e11644fa948f6060208486c4d，部署dep-daqscqavcj2c739pnvg0。 |
| Blueprint 同步 | 仅 exs-dairu8p5efls73en668g，Auto Sync 保持 No。新代码 Live 且 /health/ready 的 GET/HEAD 为204、三个缓存头均 no-store 后，最多一次 Manual Sync。仅允许付费计划和单实例声明与现状一致、健康路径空/TCP→/health/ready、平台关停默认30→显式30、两个已有模式改为 sync:false 管理方式。GMI_BFF_MODE、GMI_RENDER_INGRESS 及其他已有运行值必须保留。预览出现其他实际变更、新资源、凭据重设、费用或无法确认保留值就停止同步。不得同步旧初始化版本。 |
| 其余配置 | 保留 workers1、pool_size5、max_overflow5、pool_timeout30、应用 drain25秒、checksPass、现有五条文档构建过滤、build/start 命令及已有运行版本。不开 Auto Sync，不改研究/注册开关，不加 pre-deploy 迁移钩子，不另行修改环境变量。 |
| 正常部署总额 | 一次源码部署，加一次 Blueprint 同步和一次缓存 Save 可能关联的部署，合计最多3次。平台未触发则不手动补发；不任意 restart 或清构建缓存。 |
| 数据库对象 | Neon spring-water-72485860／br-square-heart-armkku0s／ep-restless-night-arv3aoeu／gmi_portfolio。先核实 r5pc0023 完整 catalog、回执76662436-23fa-4b50-bbb4-92cd4e49720e、required V2、全部合格应用用户、3000/24、八槽、注册false/version2、研究关闭且无在途、B disabled；不符即停止。 |
| SQL 迁移 | 新代码 Live 且旧实例停止后，由既有 gmi_portfolio_migration 执行一次事务 r5pc0023→r5pt0024。仅改 token 许可间隔10→1秒及两个对应版本检查，精确源码见 backend/alembic/versions/r5pt0024_token_pacing.py。核验完整 catalog、checker5/receiver4、策略和已用计数。一次提交；不确定仅只读核对。不重置预算、不重新采用策略、不新建角色、不扩大 scope。 |
| 恢复安排 | 新备份、新计算节点、新备份数据副本均0。使用已验证、保留当前策略/计数/观察/会话的精确逆迁移。既有 br-fancy-frog-ar13u4m1 与 br-quiet-morning-arz1h52x 的9月25日16:00UTC期限不变；不复制、延期或恢复陈旧备份。 |
| 缓存采用 | 部署和初始响应头验收期间保持 None。核实公开哈希文件、私有会话/报告/下载、重定向和错误，包含 Cache-Control、CDN-Cache-Control、Cloudflare-CDN-Cache-Control。覆盖通过后最多一次 Save：None→Common static files；随后读回公开缓存状态和私有 no-store。不能完整确认就保持或恢复 None。 |
| 现有 Auth0 | 同一 issuer https://dev-te4jlf78n2vyb8mg.us.auth0.com/，audience 为 issuer+api/v2/；标准连接con_pjymA3fa09Wp0T18／Username-Password-Authentication。复用 M2M gmi-r5-password-revalidation／ckkMTzufy1zIpC3z3NnOLWjAWAESQIKf，仅 read:users。应用按精确身份限制目标；不新增 app/grant/secret/登录方式。 |
| Live 供应商预算 | 最多12次 Management GET、2次 M2M token POST、2次正常登录：A 与既有 R5-registration-test-user 各一次。服务内、诊断、失败和不确定调用均计入，并计入持续日上限。改密、邮件、OTP、重发、provider test、压力测试、来源/模型调用、报告生成均0；正常登录意外要求邮件/OTP则停止该流程。 |
| 应用验收预算 | 最多60次定向应用 GET/HEAD/普通退出，含公开文件、就绪检查、未知文件错误及 canonical 重定向。两用户登录/列表/普通退出验证现有隔离。不删除或再生成报告、不撤销其他会话、不开放注册、不在生产故意注入500或运行负载发生器。 |
| 私有下载范围 | 仅 A 已有个人 Hollow Knight OpenCritic 根报告，按 owner、标题、family、根 lineage 唯一匹配，不唯一即停止；最多各下载一次已存 Markdown 和 JSON，不联系来源。先解析 Windows Downloads Known Folder，只关联新任务文件并核验大小/hash。正文、Cookie值、请求头不进入工具输出；只保留允许的响应状态、缓存/类型/长度及 Set-Cookie 是否存在等元数据。临时副本验完即清理，最迟12:00UTC；原件及9月30日期限不变。 |
| 持续运行 | 全部符合既有注册、身份验证及账号状态要求的本应用用户，仍限原正式连接。required=true、600秒、V2三十分钟idle/四小时absolute、敏感操作五分钟认证不变。每UTC日3000 GET／24 token、最多八个核查在途、GET和token许可均间隔一秒、核查总期限十秒，无自动上游重试。70/90%告警继续，过期/耗尽/不确定均拒绝放行；窗口结束不关闭安全服务。 |
| 凭据和证据 | 通过新的任务掩码窗口输入既有 migration/operator 直接连接串；operator仅只读核验，不改策略。不需要 owner密码或Auth0 secret。凭据不进入聊天、argv、仓库或日志；最迟12:00UTC清除任务内存和任务剪贴板。新去身份验收/响应头证据截止9月26日16:00UTC；旧期限不延长，不设自动清理或提醒。 |
| 费用和未决项 | 现有Render USD7/月，额外USD0；不购买实例、磁盘、套餐或其他服务，不接受overage。出现额外付费要求即停止。Auth0 Free试用结束后的现有邮件/OTP/恢复权益，以及新签发token实际expires_in仍未确认；维持24/day与已有条件化测算，不视作公开上线验收。 |
| 有界回退 | 必要时最多两次反向设置Save：Common→None、健康路径→空/TCP，各最多产生一次关联部署。先执行一次精确 r5pt0024→r5pc0023 逆事务并核对catalog/策略/计数，不确定只读；再最多一次Render回退至已接受源码154152e。回退相关部署最多3次。Blueprint Auto Sync仍No，记录临时健康配置差异，禁止再次同步将其覆盖。保留付费计划、全部用户3000/24、required V2和600秒；不恢复陈旧备份或删除凭据。 |
| 严重安全停止 | 仅在实际隐私/安全故障时，最多 Suspend 上述服务一次。保留持久会计和状态；表外恢复/前向修复、未知变更、费用、身份、catalog或权限扩大需具体增量确认。 |

执行顺序：fresh authority/state → 代码推送及成功CI → 新代码在旧r5pc0023上Live
→ 初查响应头与就绪接口 → 旧实例停止 → 一次迁移及完整核验
→ 一次受控Blueprint同步与健康读回 → 两账号与私有下载验收（缓存仍None）
→ 覆盖成立才启用Common static files → 缓存/私有no-store复核 → 退出、清理和Git状态收尾。

新代码兼容旧schema；必须等旧实例停止再迁移，因为旧代码不能对新catalog启动。
回退顺序与之相反。不得因追求性能降低安全要求，或因核查受阻擅自扩大操作范围。
完成仅表示现有受控服务的生产性能采用，不表示开放公众注册或保证生产吞吐。

## 8. 最终本地交付与确认状态

最终采用对象固定为本地材料提交 **aa206358d86e34c663e569b53457939f3d2c909f**，
tree **d29c2d34968ea50ccd48575f58ad55ceefcf7f8c**，父提交739e54d。
它包含修正后的Blueprint与局部测试等待预算；应用源码和迁移树仍与上节固定值相同。
本节状态记录只形成文档后续提交，不改变上述运行对象。

本地验收与全部原始失败见前文：451项Blueprint相关检查、完整547文件严格类型检查，
最新全量前端1242通过/3项等待超时后的36项定向复验，以及前端类型检查均已记录。
额外全量运行采用AGENTS的local-wait-budget例外，不能表述为全量零失败。
作者已批准本表；实际完整CI、main推送及生产性能采用进入本窗口执行，尚未完成。

提交前native fresh fetch、FETCH_HEAD、main、origin/main、direct remote与GitHub
均为d558135d191c844b8ea3f348f90654c680bf95e7，main与origin/main为0/0，
主worktree干净；本地材料提交后本worktree也干净。没有远程feature、PR、tag或Release。
采用前状态为154152e/r5pc0023/Cache None；外部执行权限以已批准的本表为限。

## 9. 已批准窗口的生产执行记录

2026-09-25T08:37:30.953208Z，只读预检通过：r5pc0023完整catalog为
be048630a780d5da09682ed4732fcaad0c493c199b79fb5fd24027b25f778299；
既有容量回执及前驱相符，required/application/3000/24/8、V2、
注册false/version2、研究关闭且排空、B disabled均保持，checker5/receiver4
权限成立。在途0，当日GET2/token1，四个告警false，本窗口供应商调用增量0/0。

前两次任务连接在5秒上限失败；仅任务工具改为20秒后连接成立。
第一次成功连接被错误的后端pg_stat_ssl判断阻断；改用客户端实际TLS状态，
继续强制verify-full及channel_binding=require。角色预检也纠正了将既有
owner ADMIN-only成员误算为运行LOGIN的假设，仍严格核对唯一窄LOGIN、
无额外角色/宽权限及五/四函数。所有失败均为只读、无生产变更。
该次Neon界面显示ACTIVE且约三分钟前启动；冷启动仅为可能因素，
不能将一次成功认定为单一原因，应用生产超时保持原值。

材料及文档后续提交已direct FF/main-only推送至
33eb893bf914ab0350d77dcfdd4b29bf50c47f64，
tree c3d5995f4e1391737fea23e42a3d98985c421d3c，父883f3b2。
native fresh fetch/FETCH_HEAD/main/origin/main/direct remote及GitHub一致，
两worktree干净，main与origin/main为0/0。没有PR、远程feature、tag或Release。

实际完整CI36114075270/job108003916489成功，09:00:58Z完成必需步骤核验：
9434后端通过、2项既有skip，547文件Linux/win32严格类型检查、665文件格式检查、
七条CLI/八个输出且mock-only/零provider调用。前端test:all为77文件/1245项全通过，
942.46秒；扩展14文件/129项通过，生产构建和受保护bundle校验成功。
这些是实际材料CI结果，前述两次本地原始失败仍保留，不改写为通过。

09:02–09:05UTC的Render Deploys/Events核验未见本次新部署，Live为154152e。
实际Auto-Deploy仍After CI Checks Pass、五条文档过滤完整、Blueprint Sync paused。
末端33eb893仅改PROJECT_HANDOFF及本记录，匹配忽略路径，故过滤是可能原因；
事件页未提供明确跳过原因，不把推断当作已确认。尚无性能迁移/配置Save/
Blueprint同步/应用验收/供应商调用，Cache仍None。

## 10. 源码部署触发方式的增量确认 — 已批准

作者于本次续行回复“确认”，批准以下一次触发方式替代；执行窗口及其他上限不变。

仅将第7节中的一次源码自动部署替换为至多一次Render原生
Manual Deploy → Deploy latest commit；执行前main必须仍精确为
33eb893bf914ab0350d77dcfdd4b29bf50c47f64，且上述完整CI成功。
这份源码/迁移/render.yaml与原批准固定材料的对应树完全相同。
如果迟到的自动部署已开始，则沿用它，不再手动触发。

仍只操作srv-daj0dkm7bikc73aac6g0；保留checksPass、构建过滤和全部环境值，
不使用Deploy specific commit（它会改变自动部署设置），不清构建缓存或restart。
仍占原正常部署总额中的源码1次，合计最多3次，不额外增加部署次数。
窗口仍为2026-09-25 08:00–12:00UTC，原live12 GET/2 token/2次登录及应用60次、
持续3000/24、额外USD0、当前USD7/月、单实例、注册关闭、回退与保管均不变。
新代码Live和旧实例停止后，继续原表迁移/同步/缓存验收顺序。

需要此增量确认的直接依据是第7节“平台未触发则不手动补发”。
此项仅替换触发方式，其余已批准权限保持原范围。

## 11. 源码部署后的生产读回

09:14UTC触发一次已批准的latest-commit部署dep-dar3mr3tqb8s73fdlokg，
源码33eb893，构建成功，09:15:36启动完成、09:15:40 Live。
旧实例blqlh于09:16:39记录Application shutdown complete；
新实例48ntq已接流量。随后native direct main与GitHub仍为33eb893。

初始12次公开请求完成：ready GET/HEAD204，HTML200，哈希JS/CSS200，
固定图标200，未知JS404，匿名session/reports403及不支持的HEAD405。
除两项哈希资源返回public,max-age=31536000,immutable外，应用响应的
Cache-Control及CDN-Cache-Control均为no-store；均DYNAMIC、无Age或Set-Cookie。
平台HTTP/www根重定向301仅指向公开canonical根，DYNAMIC、无Cookie/缓存头，
没有私有内容。所有响应实际值均记录，不把平台重定向说成应用no-store。

第三个源站头Cloudflare-CDN-Cache-Control在客户端不可见；
[Cloudflare官方合同](https://developers.cloudflare.com/cache/concepts/cdn-cache-control/)
明确它只供Cloudflare消费且不会向下游转发。固定部署源码及本地完整矩阵证明
源站三个缓存头同策略；生产边缘直接观察到前两个，第三个按该平台规则不可见。
这是分层记录，不能声称在公网直接读到了三个头。Cache Profile此时仍None，
目前的DYNAMIC尚不能证明启用Common后的命中或私有排除；该部分另行验收。

09:19:05.442815Z，单次r5pc0023→r5pt0024迁移commit_confirmed。
完整catalog为0fad2debbd347ed506d18d40f199132bdb9243833df254ed4cde6dd12d386f85；
仅三函数体改变，策略/安全/注册/预算/ACL前后完全一致；checker5/receiver4、
V2、application3000/24/8、注册false/version2、B disabled和研究closed/drained保持。
09:22:29.013314Z独立只读复核同一catalog通过，当日GET2/token1、增量0/0。

Blueprint Manual Sync exe-dar3pcflot8c73ebhb20预览只有两项实际变更：
maxShutdownDelaySeconds30、healthCheckPath=/health/ready。付费计划/单实例
已经与实际一致，未预览任何环境变量或费用变更。09:20UTC批准应用该预览；
关联部署dep-dar3pgm0tbcc738t9a5g在09:21:23启动完成、09:21:30 Live，
源码仍33eb893。云端健康路径已读回，后续GET/HEAD204且no-store/DYNAMIC。
Auto Sync=No、Auto-Deploy=After CI Checks Pass、Cache=None均读回。
正常部署在该检查点为2/3；Common及私有验收按以下记录继续。

## 12. 有界私有响应与下载验收

A于09:40UTC前完成本次唯一正常登录。已确认会话200、本人报告列表200且5份，
唯一匹配Hollow Knight/igdb_opencritic_critic_evidence/initial根谱系。
详情及Markdown、JSON原始下载均200，Cache-Control/CDN-Cache-Control均no-store、
CF-Cache-Status=DYNAMIC、无Age、无磁盘/Service Worker缓存。
普通退出200后应用显示Signed out；注册仍不可用。没有删除、生成或撤销其他会话。

详情的调试响应体不可取得，Network记录ERR_ABORTED；已核对传输实现finally主动
abort/cancel清理。没有重读详情或重复下载。改用正常页面显示的原始Markdown，
以及JSON视图加源码规定的结尾换行，在内存计算预期字节数/SHA-256。
Windows Downloads Known Folder解析后先快照，只关联本次新文件及合法碰撞后缀；
前端自身原始artifact完整性检查也报告Original verified。磁盘读回为：

| 原始文件 | 字节数 | SHA-256 | 结果 |
| --- | ---: | --- | --- |
| Markdown | 22388 | aa55f0197fc4fcc70a717a9916b87d873257dd65db5a22cc124a666c4fa6b1c1 | 大小与预期摘要一致，本次副本立即删除 |
| JSON | 91027 | 046b1e7950681965167b1a468ec0754f9d4b0f367ce6b0e07fb65fb0b75062a4 | 大小与预期摘要一致，本次副本立即删除 |

各下载恰好一次；无正文、Cookie值或请求头进入证据输出，不代表原生Save As对话框验收。
09:47:26.009075Z的A后只读核验为GET3/token2、本窗口增量1/1。
测试账号随后完成第二且最后一次正常登录，会话200、列表200且0份；
与A的5份报告隔离。09:54:14Z复核为当日GET4/token2、窗口增量2/1，
完整catalog、策略、ACL、关闭状态及四个false告警均保持，在途0。

## 13. Common采用、最终预算与收尾

09:59UTC在既有服务保存一次None→Common static files，原生设置页读回成功。
该操作没有触发第三次部署；10:01UTC Deploys仍以Blueprint部署
 dep-dar3pgm0tbcc738t9a5g为Live，源码33eb893。正常部署总数2/3，
没有额外restart、purge、回退或Suspend。

随后的四次无Cookie公开GET实测结果：

| 响应 | Cache-Control / CDN-Cache-Control | CF-Cache-Status | Age |
| --- | --- | --- | --- |
| 哈希CSS首次 / 第二次，均200 | public, max-age=31536000, immutable | MISS / HIT | 无 / 11 |
| 哈希JS首次 / 第二次，均200 | public, max-age=31536000, immutable | MISS / HIT | 无 / 11 |
| 未知哈希JS，404 | no-store | BYPASS | 无 |
| 测试账号报告列表，200，0份 | no-store | DYNAMIC | 无 |
| 测试账号普通退出及匿名capabilities，200 | no-store | DYNAMIC | 无 |

公开文件和404无Set-Cookie。浏览器私有响应证据中的Cookie字段仅表示
Network.responseReceived可见响应头是否含该字段，不能证明实际响应不存在
Set-Cookie；从未读取或保存其值。Cloudflare专用CDN头的消费规则见第11节。
测试账号已正常退出，页面显示Signed out及注册不可用；任务应用标签已关闭。
公开HIT证明边缘缓存生效；少量远程请求含本机传输成本，不据此宣称延迟SLA。
无生产故意500或跨用户私有下载；完整错误/扩展名矩阵属于本地模拟证据。

10:02:09.443499Z最终只读核验仍为r5pt0024及固定完整catalog：
required/application3000/24/8、V2、注册false/version2、研究closed/drained、
B disabled、checker5/receiver4、零在途，GET4/token2，四个告警false。
本性能窗口实际2/12 Management GET、1/2 token、2/2正常授权；
定向应用请求采用保守59/60记账，包含每次未观测原生认证往返预留10次，
不把两次浏览器本地磁盘命中算成外部请求。公开post批次4次和404一次均只执行一次。
没有改密、邮件、OTP、重发、真实压力测试、来源/模型调用或报告生成。

10:02:30.046985Z任务输入窗口报告cleared、clipboard_cleared=true；
输入及启动器两个任务PID均已退出。两个原始下载任务副本已逐一删除，
网络记录已停止，私有正文/标识映射已释放。仅保留去身份响应头、计数及
大小/摘要证据至9月26日16:00UTC；本地工具及模拟产物按原记录保留，
没有创建自动清理、提醒或后台工作。既有两个备份仍按9月25日16:00UTC
到期，不声称已删除，也没有延期；其他既有证据期限不变。

本次生产优化采用完成，额外USD0、现有USD7/月、单实例。源码部署、
精确迁移、Blueprint同步、HTTP健康路径和Common缓存均已实际执行，
不存在本片内尚待采用的性能设置。保留一进程、原连接池及25/30秒关停；
回退仍按第7节精确逆迁移及允许的旧代码/缓存/健康设置顺序，未实际触发。
剩余限制是100用户同时过期不能都在十秒内通过1 GET/秒的全局上限，
Auth0试用后邮件/OTP/恢复权益和新token实际expires_in尚未确认，
以及Windows合成负载不能保证Linux生产性能。公众注册和研究均未开放。

本次收尾只更新本记录、PROJECT_HANDOFF及历史台账，不修改已部署运行树。
AGENTS、README、architecture、sample_report、project-positioning和
 demo_walkthrough已按受影响范围复核；现有稳定能力说明不需再次修改。
生产后文档的Git提交/状态校正由handoff记录，材料完整CI证据见第9节；
文档收尾不重复运行重型运行测试，不将省略项目算作通过。

Delivery was authorized, but no executable tag or Release contract was part of this slice.
