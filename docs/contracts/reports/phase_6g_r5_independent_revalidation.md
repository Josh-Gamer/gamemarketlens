# Phase 6G — R5: Independent Password-Change Revalidation and Controlled Production V2 Adoption

## Subsequent bounded contract increment

The [September26 typed-observation record](../../project/r5-new-account-password-observation.md) supersedes only the unconditional rejection of a missing top-level reset field, after exact r5na0027 installation and explicit adoption. It defines qualified absence, trusted first binding and monotonic refusal; null/malformed/contradicted inputs and all other security, privacy, budget and original failed/unrun gates remain. The dated observations below are preserved, not refreshed by this pointer.

## 2026-09-24 UTC — historical approved continuation checkpoint

The author approved independent on-demand password-state revalidation and, after
one exact external-parameters confirmation, production V2 adoption in this task.
Account callback error pages and full closure remain separate. This continuation
supersedes older planning statements requiring a separate implementation slice;
it does not supersede historical failures or grant unconfirmed external actions.

Starting main `35dccb571b8029e2ea64124bf4fd0285ebc5cee7`,
tree `e761e7b34c163faff70b5be9bbf153f8737bad14`, sole parent/runtime
`03ac7958ddc8bb94ee82c27e44c44b0c6b39db99` were verified by native fetch,
FETCH_HEAD, main, origin/main, direct remote and GitHub. Runtime tree
`0473b79f647133034119cb9e3681360a356bbaf7` has parent `19d56a0`.
Assigned worktree was clean and main ahead/behind 0/0. A fresh local branch owns
this slice; direct FF/main-only delivery, actual material CI and external adoption
remain pending. Production archive remains r4oc0019/active V1, not a fresh DB read.

## Supplier facts, selected design and outstanding live evidence

Official sources were read afresh on 2026-09-24 UTC. No Management API user GET,
token POST, real authentication/reset, provider configuration or production SQL
was performed for this table.

| Subject | Supplier fact | Selected project design | Still requires live evidence |
| --- | --- | --- | --- |
| Exact target | [Get a User](https://auth0.com/docs/api/management/v2/users/get-users-by-id) accepts URL-encoded ID and fields/include_fields. [Exact-user guide](https://auth0.com/docs/manage-users/user-search/get-users-by-id-or-email) describes immediate consistency for successful writes. | Exact bound issuer/subject only; no email lookup/search/export. Fixed host and audience. | Formal tenant/connection, field-selection response and approved identities. |
| Password time | [Profile schema](https://auth0.com/docs/manage-users/user-accounts/user-profiles/user-profile-structure) identifies a database-only date-time absent at account creation. | Only the top-level property. Missing/null/invalid/future/regressed values fail closed; absence is not a safe never-reset assertion. Preserve fractional precision and conservative ceil cutoff. | Actual timestamp precision and visibility after the selected self-service reset. |
| Other paths | [Password guide](https://auth0.com/docs/authenticate/database-connections/password-change) distinguishes interactive reset and direct Dashboard/API change. Social/enterprise reset belongs to the IdP. | Standard adopted database connection only; reject linked/multiple identities. | Administrator, API, import/custom DB and external IdP paths are NOT VERIFIED; one self-service test cannot cover them. |
| Search | [Auth0 Support](https://support.auth0.com/center/s/article/User-Search-and-last-password-reset) excludes this property from searchable fields. | No scanning or periodic jobs. | None; search is outside this implementation. |
| Token | [Management tokens](https://auth0.com/docs/secure/tokens/access-tokens/management-api-access-tokens) fixes the Management audience, configurable lifetime (default24h), and separate audience quota rules. [Production tokens](https://auth0.com/docs/secure/tokens/access-tokens/management-api-access-tokens/get-management-api-access-tokens-for-production) uses a backend M2M client. | Independent M2M, read:users only; reuse actual expiry conservatively; no retry/redirect/logged bearer. The scope may read tenant users; exact targeting is an application restriction. | Actual app/grant, lifetime, tenant plan, rate headroom and USD0 terms. |
| Freshness | No documented password-method-specific elapsed-time SLA was established. | valid_until=request start+600s, including HTTP/lock/commit delay; strict expiry, no stale grace. No activity or auth_time renewal from checks. | End-to-end15-minute worst-case guarantee NOT ESTABLISHED. |

## Implementation and verification ownership

Reuse V2 I/D, signed fresh-auth proof, monotonic cutoff, original user/session/cost
locks and existing R4/C17 owners. Add one migration after r5su0021, independent
observation provenance, bounded persistent claims/budgets and a separate narrow
execution capability. Preserve receiver's four functions and immutable migrations.
Exact catalogs, operator transition and strict wire admission must match the new
revision; never broaden unknown revision acceptance.

Provider I/O occurs outside user/session/cost locks. Completion rechecks identity,
request/version, expiry, owner/cutoff and original authorization. At most one
in-flight check per identity, with persistent tenant admission and budgets; failed
or unknown calls consume their permits. No safety success is inferred from memory
or an uncertain commit. Old graph/configuration/SQL cannot bypass adopted policy.

Ordinary logout and lawful settle/close do not depend on provider availability.
Protected reads, issuance, explicit business admission, each source/model dispatch,
publication, sensitive intent consumption and actual C17 submit retain their own
transaction guards. Freshness failure is unavailable, not proof of a password
change; original valid credential, I/D, disabled-account and cutoff refusals remain.

Local work owns interpreter health, focused lint/types/tests, dedicated synthetic
PG/migration/roles/concurrency and actual components. Actual material CI owns full
applicable suites. Initial interpreter probe used the wrong distribution name;
correcting it to pyproject's game-market-intelligence-agent passed editable-root,
module, interpreter and site checks without environment changes.

## 2026-09-24 UTC — material implementation and local evidence

The additive `r5ir0022` follows unchanged `r5su0021`. Four forced-RLS tables
own required policy, shared UTC-day budgets, request provenance and observations.
The separate NOLOGIN capability `gmi_password_revalidation_runtime` exposes only
state/claim/permit/complete/confirm to its independently provisioned LOGIN; it
has no table DML, schema CREATE or operator privilege. The receiver remains at
four executable functions. Complete catalog SHA-256 is
`01f867adaffc16f830b2c23c9fe58cc6bf0abb9aff06b5faed398a7eb48e6f13`,
including three session triggers; finite counts are 29 tables, 284 columns,
488 constraints, 73 indexes, 91 policies and 54 functions.

Configuration adds only `GMI_BFF_PASSWORD_REVALIDATION_MODE`,
`GMI_BFF_PASSWORD_REVALIDATION_CLIENT_ID`,
`GMI_BFF_PASSWORD_REVALIDATION_CLIENT_SECRET` and
`GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL`. Disabled mode reads no optional
secret and constructs no Management client. Candidate startup requires an exact
separate principal, fixed Auth0 binding and matching persisted requirement.
The operator helper atomically adopts V2 and required compensation behind the
original closed/drained barrier and fixed request receipt. The former seven-
argument transition refuses on this revision. Installation alone keeps V1.

The client/gateway and existing BFF, auth/UoW, source/cost and joint execution
owners preserve the original worker and execution deadline. The 10-second
check includes token, GET and DB work, with a reserved bounded cancellation
drain. Tenant admission permits one check at a time and a five-second crash
drain; GET/token minimum spacing is one/ten seconds. Persistent daily limits
are operator inputs, with no refund after unknown completion. Export adds only
owned request provenance; raw profile, token, secret and digest are excluded.

Local acceptance on dedicated PG 18.6 attempt 20 passed 38 named gates plus the
additive migration chain. It first starts the actual configured graph at
`r4oc0019` with active V1 and zero Management client construction, then upgrades
through `r4jg0020`, `r5su0021` and `r5ir0022`. It covers no-notification
cutoff, both notification/read orderings, fractional monotonicity, actual
post-commit reconciliation, concurrent workers, Windows query cancellation,
expiry/lock deadlines, disabled/rotated/revoked sessions, limits and principals.
Actual BFF requests prove 401/409/503, explicit retry and ordinary logout.
Actual source/model/publication owners preserve legal settle/close. Reused C17
HTTP/collector/PG assertions prove submit revalidation, a new input-scope root,
original-byte preservation and replay refusal. All provider/source/model traffic
is synthetic MockTransport; synthetic daily caps are 24 GET and six token permits,
not proposed live or ongoing-service authorization.

Focused suites passed 222 tests for client/config/export/security compatibility,
50 existing graph/joint/policy tests, and 102 changed-test cases; these overlap
and are not summed. Ruff format/lint passed; strict affected typing passed
37 files after the test-helper correction. Actual material CI, deployment and
production adoption remain pending at this checkpoint; full local suites are
not repeated because actual CI owns them.

Earlier attempts remain failures. Fixture errors included unique PKCE reuse,
rate/drain timing, signed-auth attempt chronology, required wire fields and old
schema/config literals. Windows cancellation exposed closed-socket polling and
a still-active PG query; bounded cancellation and selector cleanup fixed both.
An expanded C17 fixture initially reached the offline SDK-constructor guard;
the accepted case reuses its wire assertions through MockTransport while the
guard stays active. A focused typing failure in the test Mapping helper was
corrected without changing production behavior. No assertions, retries, skips,
worker contracts or production timeouts were weakened.

The external confirmation table must name actual objects, budgets, UTC window,
configuration/deploy count, ongoing service authority and custody before the first
new external mutation or business API call. V1 remains the production archive
until fresh authorized verification proves otherwise. Real supplier signal,
production wiring, production no-notification causality and worst-case 15-minute
latency are separate acceptance items; none has been executed in this slice.

## 2026-09-24 UTC — material delivery and verification correction

Material `232b7eccfdb2d288250e8b268d3bcfc80972ba10`, tree
`9af6238419677d8360aef30a580042377714c845`, sole parent `35dccb5`, was
committed on the assigned feature and delivered by direct FF/main-only push.
Native fresh fetch/FETCH_HEAD/main/origin/main/direct remote and GitHub matched;
ahead/behind was 0/0 and both worktrees were clean.

Actual CI `36047192565` / job `107793534020` failed: 7 failed, 8592 passed,
2 skipped. Full typing and lint/format passed, but CLI was consequently skipped;
this run is NOT accepted. Three historical fixtures still expected the former
metadata limits, lacked the independent-policy metadata response, or omitted the
new optional gateway argument. Test-only correction `b1fb8e1a1f0f7431c9500bffedde665ad32fbc51`,
tree `85d1afa03d834d58373ca0fd527bcef54e64b71e`, parent `232b7ec`, preserves
all assertions and exact bounds. Its 73 focused cases, three-file Ruff/format and
six-file typing passed. A first focused mypy invocation omitted source roots and
failed import discovery; including the actual three source owners passed without
configuration or code changes. No production, migration or verifier bytes changed.
The correction was direct-FF pushed and native/direct/GitHub refs matched at 0/0.
Replacement material CI `36048533436` / job `107797996044` passed: 8599 backend
cases, two existing skips, 540-file Linux and win32 typing, Ruff format/lint and
seven canonical offline CLI paths. Frontend/extension steps were out of scope
and skipped under the unchanged classifier, not reported as passed.

Targeted console metadata at approximately 19:25-19:30 UTC matched the exact
Render service and Neon project/production branch/endpoint. Render is Free with
After CI Checks Pass and an available Suspend Web Service control; maintenance
mode requires a paid instance and is not an authorized recovery method. Its live
source was still `03ac795` / `dep-daql6hvlot8c73agb600`. Neon shows Free,
PostgreSQL18, 0.25-2CU, six-hour history retention, 3 branches, 9.94CU-hours,
35.09MB storage and 284.9MB network usage. These are UI observations, not a new
accepted recovery guarantee or SQL/catalog/policy read.

Both old precutover backup branches remain listed, without attached compute;
their existing Sep25T16Z custody deadline is unchanged. Existing role labels
`gmi_portfolio_operator` and `gmi_portfolio_migration` were read without credentials.
Auth0 Dashboard requires the author to sign in; actual tenant plan, M2M/grant,
lifetime and quota headroom cannot yet be freshly established. The exact external
confirmation table remains unsubmitted. Separately gated provider/config mutations,
Management business/token calls, production SQL and real authentication/reset
remain unrun.
No credentials, old private helpers/receipts, cookies or storage were accessed.

Normal checksPass Auto-Deploy `dep-daqnn7rncjis73ars1ug` accepted source
`b1fb8e1a1f0f7431c9500bffedde665ad32fbc51` and reached Deploy succeeded/Live.
Its startup receipt is `2026-09-24T19:37:57.819942Z`, research mode `closed`,
policy/end null, followed by Application startup complete. The service-live marker
shows 19:38:04 UTC (the Console displayed GMT+8). No manual deployment, restart,
configuration Save, migration, transition or new Management client was requested.
Code deployment does not establish fresh production schema/policy or V2 adoption.
At 19:38:36 UTC the earliest existing custody deadline remained Sep25T16Z; no old
object was read, copied, deleted or extended. Later continuation must recheck UTC.

## Custody and retained boundaries

Fresh clock at start was 2026-09-24T17:23:10Z. Reviews and two old backups expire
Sep25T16Z; R5 reset evidence Sep26T16Z; ITAD Sep27T16Z; registration mail Sep28T16Z;
GPT-6/OpenCritic originals/receipts Sep30T16Z. Recheck actual UTC before external
work and closing. No old private artifacts, helpers, receipts or .env were read.
No copying, deletion, extension, TTL or reminder is authorized implicitly.
Service credentials and durable security records have separate ongoing custody.

G17AH remains the sole34-row/DA authority; G17AG is OMITTED BY USER — NOT PASSED.
DA/6a/6b/W8 remain open; generic proof scheduled=0. B remains disabled. Research,
global quotas and signup stay closed. No games, models, reports, extra funding,
full closure, callback error pages, PR, remote feature branch, tag or Release.

The final scoped documentation review covered AGENTS, handoff, README, backend
README, architecture, positioning, walkthrough and history. Current public V1
statements remain accurate because production adoption is still pending; older
inactive/unimplemented passages are dated historical checkpoints, superseded by
this continuation for code status. Sample reports retain their original evidence.
No whole-repository review or new acceptance claim is implied. Task-owned synthetic
PG containers are stopped; synthetic external verification artifacts are retained.
No live-data artifact had been created at that checkpoint. Existing short-term
custody deadlines do not apply to service credentials or durable security records.

## 2026-09-24 UTC — section 7 approved external confirmation

At approximately 20:26 UTC the author explicitly replied “批准按完整表执行”.
The original approved table is preserved below. Subsequent explicit requests to
advance external operations and then the password-reset subwindow amend only
those times: external operations **2026-09-24 20:30-22:30 UTC** and reset
**20:30-21:40 UTC** (Beijing September25 04:30-06:30 and 04:30-05:40).
Conditional A reset, finite live/ongoing budgets, recovery and custody remain
unchanged. The backup's exact approved name remains unchanged despite its old
21:00 label; actual creation time must be recorded separately.

Execution began with the one dedicated M2M `gmi-r5-password-revalidation`,
client ID `ckkMTzufy1zIpC3z3NnOLWjAWAESQIKf`, in the approved tenant. Creation
selected only `read:users`; subsequent Client Access showed 1/273 permissions.
A navigation race exposed the initial secret in a tool response from Quickstart.
The incident was disclosed immediately; that value was never used in an API call
or copied into repository/local task files. The author explicitly approved one
secret rotation for this exact M2M. At approximately20:43 UTC the final rotation
confirmation was submitted once; the dialog subsequently closed and Credentials
returned to masked state, with Client Secret (Post) unchanged. No second rotation
or old-secret test is authorized. No success toast was retained, so completion
must not be overstated as independently verified by that UI observation alone.
The new value is author-custodied through the provider UI and this task's fresh
masked input, never read back by the agent.

At the20:49 UTC checkpoint, Management GET/token, production SQL/migration,
Render config saves, authentication and resets are all zero; production adoption
is still pending. A new task-only in-memory input process and finite read-only
preflight/client adapter are prepared outside the repository, without old helper,
receipt or .env access. Approval alone proves no acceptance gate.

After the author signed in, targeted nonsecret console reads at 20:10-20:22 UTC
resolved the former Auth0 login blocker. No new provider/config mutation,
Management business GET/token POST, production SQL, actual GMI authentication or
password reset has occurred. This table is a proposal, not an execution receipt.
Native fetch/FETCH_HEAD/main/origin/main/direct remote and GitHub still agree on
`dd5f3e3e5bed5a4436627bcfbd7778cadf003244`, tree
`45e2c944a81eccb10c0ed5af89ac035ed5ab37ac`, sole parent
`b1fb8e1a1f0f7431c9500bffedde665ad32fbc51`, clean and 0/0 before this record edit.
Accepted material CI and ordinary checksPass deployment above remain unchanged.

The following is the one concrete external-operations confirmation table.
Approval includes the stated conditional branches and maxima; it never permits
a larger scope, another account, wider grant, paid service or an expired window.
Provider-assigned IDs are captured after creation and bound to the exact named
object before any use; they cannot truthfully be supplied before creation.

| 项目 | 已核实事实与本次待确认的精确操作 |
| --- | --- |
| A — 正式目标 | Render `srv-daj0dkm7bikc73aac6g0`，origin `https://gamemarketlens.com`。Neon `spring-water-72485860 / br-square-heart-armkku0s / ep-restless-night-arv3aoeu / gmi_portfolio`。Auth0 issuer `https://dev-te4jlf78n2vyb8mg.us.auth0.com/`；正式连接 `con_pjymA3fa09Wp0T18 / Username-Password-Authentication`。只覆盖 A 与已有 R5-registration-test-user；subject/owner 从可信现有 GMI 绑定定向解析，私密映射不进仓库。B 保持 disabled。 |
| A — 套餐、字段、速率 | Team `team-rogk6ld` 当前 **Free、USD0**；Development 租户另显示 10 天试用权益。配额页：外部活跃用户 3/25000、M2M 0/1000，每 24 小时刷新，不能视为即时余额。正式连接的自定义数据库和导入均关闭，signup 关闭，Email OTP 与 Change Password (Code) 模板启用，现有原生 Resend 已选中。只接受顶层 `last_password_reset` 与单一正式 auth0 identity；缺失/null/坏值/未来/回退均不当作安全。官方 Free Management 限额为 burst 2、持续 2/s；本应用 GET 至少间隔 1s。即时剩余额度尚未知，仅从首个获批 GET 的限额头读取，不为探测另发请求。 |
| A/B — Management 与 M2M | audience 固定 `https://dev-te4jlf78n2vyb8mg.us.auth0.com/api/v2/`；API 当前最大 token lifetime 86400s、RS256、Per-app authorization。两个已有应用均为 client access 0/273，无适用 M2M；Create Application 可用。最多新建 **1 个 `gmi-r5-password-revalidation` M2M**，仅 grant `read:users`，记录生成的 client ID 后固定接线。该 scope 可覆盖 tenant 用户；两身份/字段白名单是应用限制，并非单用户 scope。无 Dashboard 临时测试 token。 |
| B — 安全输入与保管 | 新 M2M secret、新 LOGIN 密码由作者在供应商 UI、Render 秘密字段及本任务掩码输入中直接输入并私下保管。必要的既有 owner/migration/operator 和实际 runtime 连接也仅由作者重新安全输入；不读旧 .env、旧 helper/回执、浏览器 cookie/storage。临时执行仅内存使用凭据，不写 argv、聊天、日志或仓库；结束清除任务进程内凭据。 |
| C — 数据库权限及迁移 | 已见管理身份 `gmi_portfolio_owner`、迁移 `gmi_portfolio_migration`、operator `gmi_portfolio_operator`。owner 仅执行一次窄角色配置事务：新增 NOLOGIN `gmi_password_revalidation_runtime` 与独立 LOGIN **`gmi_password_revalidation_r5`**；均 NOSUPERUSER/NOCREATEDB/NOCREATEROLE/NOREPLICATION/NOBYPASSRLS。LOGIN 仅一个 runtime membership，INHERIT TRUE、SET FALSE、ADMIN FALSE；无直接表 DML/CREATE/operator 权限。迁移身份一次执行 **r4oc0019 → r4jg0020 → r5su0021 → r5ir0022**，不改旧 migration，不安装后自动采用。新增能力最终只可执行 state/claim/permit/complete/confirm 五函数，receiver 仍为四函数。 |
| C — Render 字段与接线顺序 | 新增 `GMI_BFF_PASSWORD_REVALIDATION_MODE=candidate`、`GMI_BFF_PASSWORD_REVALIDATION_CLIENT_ID=<上述新建对象实际ID>`、`GMI_BFF_PASSWORD_REVALIDATION_CLIENT_SECRET=<作者安全输入>`、`GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL=<同一生产DB、独立LOGIN、TLS、connect_timeout=5>`。**恰好两次配置 Save/deploy 上限**：①安装完整 schema 后，四字段一起保存，以现有 V1 验证 candidate graph；②原子采用成功后，将既有 `GMI_BFF_RESEARCH_SESSION_POLICY` 改为下述 V2 并部署匹配 graph。两次均须核对源码、startup 与实际权限；不手动任意 Deploy/Restart。 |
| C — 原子策略采用 | Fresh SQL 先证明原 schema、active V1、research/global/signup closed、无在途/held/unsettled 工作及精确 catalog；不读取旧报告原件。operator 仅调用已接受的 helper，expected **`r5-fresh-auth-300-v1`**，target **`r5-research-idle1800-absolute14400-v2`**，同时 required=true、两 owner allowlist 与持续预算。固定 request ID **`cefdcb10-60f2-4682-90fc-1ea7b28fca48`**；至多一次提交，不确定只读核对同 ID。采用后、第二次部署前，旧配置拒绝新发行，不存在无补偿四小时放行。旧 V1 行不重标、不延寿。 |
| D — 本次 live 总预算 | **Management exact-user GET ≤24、M2M token POST ≤4、正常用户授权流程 ≤8、真实 reset ≤2**；失败、人工诊断和部署后自动触发的独立核查都计入本次总数，不能拿持续预算绕过测试上限。GET 预分配：两身份基线 2、reset 后可见性最多 4、正常 V2/600s/撤销观察最多 16、最终复核 2；token 预分配：定向基线 1、首次 V2 运行 1、过期/冷启动备用 2，均非必须用完。游戏来源、模型、新报告、生产研究额度、额外费用均 **0 / USD0**；不升级、购买或接受 overage。 |
| D — 两次 reset 与邮件 | **测试身份一次**正常自助 reset，用于页面完成、API 可见、独立 provenance/cutoff 和旧会话拒绝的分层时序；**A 最多一次，仅当首次定向读取证实顶层改密时间缺失时**，在 V1 下由作者正常自助 reset 建立可验证基线；A 已有有效字段则省略第二次。每个实际 reset 只触发一次初始 Change Password (Code) 邮件，最多 **2 封恢复邮件/2 个 OTP**，作者在原生 UI 输入 OTP/新密码。Code 邮件可以同时含恢复链接，不另触发 Link 邮件。新增 signup/verification/welcome/MFA 邮件 0，resend/provider test 0；出现额外挑战、异常邮件或需要第三次 reset 即停，不猜一次 reset 总有固定邮件数。 |
| D — 有限真实接受 | 在现有正常 UI 中验证新 V2 发行的签名 auth_time 与 DB I/D；同一普通 session 超过旧 300s 后仍可访问；主动活动推进 I、被动检查不推进 I、D 固定。测试身份在五分钟后验证敏感操作 409，正常 fresh-auth 回来只恢复确认，再显式执行一次 other 与一次 all 撤销；必要普通 logout 仍允许。仅撤销本次已核对属于测试身份的会话，A 的 reset 影响另按上一行明确范围。四小时实等不执行。 |
| E — 固定窗口与停止通道 | **2026-09-24 21:00–23:00 UTC**（北京时间 9/25 05:00–07:00），reset 子窗口 **21:20–22:10 UTC**。仅在确认和安全输入准备好后进入；未能在窗口内完成则停止新增操作并报告，不自行滚动延长。正常计划：1 M2M 创建/窄 grant、1 备份分支、1 角色配置事务、1 完整迁移链、1 原子 transition、2 Render Save/deploy。采用前阻断保留 V1；采用后若 matching graph 无法成立，最多 **1 次 Suspend Web Service**，不通过删除补偿配置放宽。Suspend 会暂时中断全部 HTTP；先保留已确认的 drained 屏障，恢复需前向修复，不授权任意 Resume/Restart。窗口结束不自动关闭成功采用的 V2/补偿。 |
| F — 独立的持续运行授权 | 仅 A 与已有正式测试身份，正式连接；每身份观察从请求开始最多 **600s**，按需运行，无扫描/heartbeat/新 worker。tenant 最大在途 **1**，总检查期限 **10s**，GET 至少隔 **1s**、token 至少隔 **10s**。UTC 每日 GET 上限 **320**、token 上限 **24**；两身份持续每 600s 访问的基准约 288 GET/日，留 32 次失败/边界余量，月 GET 最多 9920（31日）。token 按真实 expires_in 安全复用，日预算跨重启持久；24/日最多 744/31日。本 Management 内部 audience 的 token 官方不计入 custom-audience token quota；0/1000 报表仍非实时保证。超额、429、冷启动/网络/字段/commit 不确定且观察已过期时 fail closed，不自动续费/加额/重试；已有未过期观察只用到原截止。作者保管长期 secret 并负责故障决策；超过 24 次冷启动取 token 可能影响当日可用性。 |
| G — 新备份与恢复 | 当前 Free、6h history、3 个分支，两旧备份无 compute；这些 UI 事实不是恢复演练通过。迁移前最多新建 **`r5-independent-precutover-20260924T210000Z`**，仅从当前 production 复制当前 data+schema；手工保管截止 **2026-09-25T16:00:00Z**，不晚于其中 Reviews 的既有期限。界面默认 Auto-delete=After 1 day，拟明确选择 **Never** 仅代表不设自动 TTL，不代表无限保留。若平台自动附加一个 compute，授权只删除该新备份分支上的这个新 endpoint，最终必须无 compute；不得碰 production endpoint。新 branch/endpoint 实际 ID 创建后定向记录，USD0，出现付费要求即停。复制前若发现已到期或无法确认可复制的数据即停；不复制旧备份、不恢复 D1–D4、不自动 restore。故障保留审计/cutoff，使用安全暂停和前向修复。 |
| G — 新证据与既有保管 | 本次新测试邮件/OTP 与私密安全回执单独授权至 **2026-09-26T16:00:00Z**，由作者保管；不保存 raw profile/token/password/email 正文到仓库。只归档去身份化计数、UTC 时间、结果与必要审计引用。既有 Reviews/两旧备份 9/25、旧 reset 9/26、ITAD 9/27、注册邮件 9/28、GPT-6/OpenCritic 原件/回执 9/30，均 16:00Z，保持原期限；baseline/final-files 期限仍未知。长期服务 secret、LOGIN、Action、必要安全观察/审计按既有持续数据责任保留，不套短期邮件期限；本片不新增清理器/TTL/提醒，不默延旧资料。 |
| H — 采用边界 | 按需核查证明的是下一受保护访问前的安全门，不承诺无人访问时定时撤销全部行。正式标准数据库自助 reset 的实际供应商可见性待本次验证；管理员/API/import/social/enterprise 路径仍未验。600s 本地复用与 10s 预算有合成证据，**总体十五分钟最坏上界未成立**。保留 Action/receiver 正常运行，不全 tenant 解绑、不删除 cutoff、不加测试绕过；生产“通知完全丢失”因果项明确 **NOT RUN**，用真实供应商信号与任务专属 PG 无通知场景分别记录。V2 是全局持久策略，两允许身份都须通过补偿；其他未允许 owner 不获得新放行。任何不可接受的字段/身份/权限/费用/恢复缺口均在采用前停下。 |

## 2026-09-24 UTC — live preflight, registration increment and credential incident

Documentation delivery `1ef6640b1d637473a3d36d8b664736ad5a177e14` completed
through direct FF/main-only push. Fresh native/direct/GitHub matched tree
`3b13684d64f7c9f52890ea1cec619656b8a469e3`, parent `0931b5433f412838b0c6b37fd316232ca648d7c0`,
clean and 0/0. Docs CI `36057803375` succeeded; accepted runtime/CI are unchanged.

The first masked owner input failed URL parsing twice before a database
connection. The author closed that process, which cleared its credentials, then
re-entered a valid direct owner URL. Native DNS/TCP5432 and PostgreSQL TLS1.3
verification succeeded. Two initial five-second connections and a later
five-second connection timed out; bounded fifteen-second local diagnostics
connected successfully. This task-helper budget is separate from the unchanged
five-second production configuration. No proxy, TLS weakening or alternate
provider channel was used. These failures are not passed acceptance.

Read-only production SQL confirmed r4oc0019, its exact complete catalog, active
`r5-fresh-auth-300-v1` with the approved issuer/tenant/connection/origin, closed
and drained research, two exact active trusted bindings, one disabled owner and
availability of the new role names. No report body or raw identity was exported.

The database registration singleton differs from the prior navigation/provider
closure: `registration_enabled=true`, version1, last changed
`2026-09-13T05:18:03.504321Z`. Render's signup flag is only a navigation
capability; Auth0 closure is a separate layer. At approximately21:07 UTC the
author explicitly approved one additional conditional update of singleton1 to
false/version2, with the existing A binding as actor and reason
`phase-6g-r5-close-registration-before-v2`, after the approved backup.
The exact old version/time must still match, at most one commit is allowed and
an unknown commit permits only read-back. **This update has not executed.**

One baseline attempt at21:04:52.506511Z sent a token POST; Auth0 returned HTTP401
at21:04:59.334263Z. No access token was accepted and no user GET was sent.
Subsequent in-memory shape/equality checks established that the supplied
Management-secret field contained the same complete Neon owner URL as the first
input field. The task helper failed to reject that credential-kind mismatch
before transmitting it as `client_secret` to the fixed Auth0 token endpoint.
Thus the production owner connection password was sent once to the wrong service.
No raw value appeared in tool output, chat, repository or local task receipts,
but that does not undo its unintended transmission.

The incident was immediately disclosed, all provider/database mutation work was
stopped, the new credential-holding task process was terminated, and the
unsubmitted backup form was canceled. A targeted, separate confirmation was
requested for one production `gmi_portfolio_owner` password reset in
`spring-water-72485860 / br-square-heart-armkku0s`; no owner reset has executed
at this checkpoint. The helper now rejects URL/Client-ID/masked inputs and
database-value reuse in the Management-secret field before network access.
The prior failed token attempt remains charged across any fresh input process.

Current task totals: M2M creation1; its approved secret-rotation submission1;
token POST1 (failed), Management user GET0, authentication0, reset/email0,
backup creation0, DB role/configuration/migration/transition writes0 and Render
config Save/deploy0. Production remains V1; adoption and its required live gates
are incomplete. Both existing and newly granted permissions retain their fixed
windows and original budget/custody constraints.

## 2026-09-24 21:29 UTC — rotation recovery and field-selection blocker

The author personally rotated the production owner password and reported
completion at approximately21:13 UTC. A newly entered owner URL passed read-only
connection, exact catalog and V1/drained/binding checks at21:17:57Z. Rotation is
author-attested; the former password was not retained or retried. Nine synthetic
helper guards passed before client construction, counters or network.

A correctly supplied current M2M secret obtained a token. Cumulative token POSTs
are2 (one earlier401 and one success). Five exact-A user GETs returned HTTP400,
all charged against24; no successful profile was retrieved. The first two used
the implemented dotted identity selectors, the next two used
`user_id,last_password_reset,identities`, and the fifth requested only
`last_password_reset`. At21:28:50.546616Z, bounded in-memory error classification
established `invalid_query_string` and a19-field server allowlist including
user_id/identities but excluding last_password_reset. No raw error/profile,
subject, token or secret was recorded. A's reset state is UNKNOWN, not absent;
its conditional reset is not triggered.

The public exact-user API documentation describes fields/include_fields and a
top-level reset property, but the observed endpoint rejects that property in its
include list. This live compatibility blocker remains despite synthetic/client
CI acceptance. No production parser or required-check policy has been weakened.
The author authorized increasing the finite token budget if needed; no increase
has been exercised and the local cap remains4.

Checkpoint `52860247c0e4b607369d35054fba446d5cb271df` has tree
`0b8fa6353cf4e168d7a77102cfcdcbd15b33b853`, parent
`1ef6640b1d637473a3d36d8b664736ad5a177e14` and successful docs CI36059941009.
Fresh native/direct/GitHub main matched, clean and0/0 before these edits.
Production remains r4oc0019/active V1 with DB registration true/version1.
Backup, DB closure/roles/migration/transition, Render config saves,
authentication, reset and email counts remain zero. Reset ends21:40 UTC and
external operations end22:30 UTC; neither window has been extended.

### Bounded selector amendment — APPROVED; diagnostic condition satisfied

At approximately21:31 UTC the author explicitly approved the following diagnostic
and its conditional implementation. The exact-A diagnostic returned200 at
21:31:43.219420Z with only user_id/identities, one exact database identity and no
reset property. This satisfied the otherwise exact missing-reset condition below:

- Same fixed exact-user endpoint, issuer, audience, read:users-only M2M and
  trusted A/test bindings; no search, email lookup, added endpoint/IdP-token scope,
  mutation, additional user or unfiltered full-profile request.
- First, one exact-A diagnostic GET with `include_fields=false` and exactly:
  `phone_number,email,email_verified,picture,username,name,nickname,created_at,app_metadata,user_metadata,last_ip,last_login,logins_count,updated_at,blocked,family_name,given_name`.
- Exclude these17 known unrelated fields. This is not a server-side necessary-field
  allowlist: optional/future fields could enter bounded process memory. Never
  emit/store their names or values, raw body or full profile; discard on shape
  failure. Preserve8192-byte/five-level JSON/ten-second bounds, no redirects/
  retries, permit counters and safe status/count/boolean-only diagnostics.
- Preserve the exact top-level set `user_id,last_password_reset,identities` and
  single exact four-property database identity. Additional/linked/social/missing/
  null/invalid data never becomes a valid observation. A diagnostic may identify
  only an otherwise exact missing-reset shape; production still fails closed.
- Only if that diagnostic yields the required shape (or an otherwise exact
  missing-reset shape), implement this same selector for both approved bindings
  and continuing on-demand service. Required local/material-CI acceptance,
  deployment and strict parsing remain. Otherwise stop with V1 retained and no
  automatic full-profile fallback.
- Original24-GET finite cap, separate320-GET/24-token daily continuing budgets,
  USD0, mutation counts and custody remain. Approval does not extend either
  fixed window or authorize an expired reset.

### 21:35 UTC — approved selector observations and bounded correction

The exact test binding returned200 at21:33:26.611457Z with the unchanged strict
shape and valid reset timestamp. A's exact missing baseline triggered its one
already approved normalization reset. The author reported completing self-service
A reset, one recovery email and one initiated login flow. One subsequent exact-A
GET returned200 at21:35:07.441228Z with reset21:34:11.266Z and the required
strict shape. This proves visibility at that observation, not the first instant
of visibility or any universal supplier SLA. The normal Action remains active.

Cumulative counts: token POST2, user GET8 (five400, three200), initiated auth1,
password reset1 and recovery email1. No resend/provider test, backup, DB write,
migration, policy transition or Render config Save/deploy has occurred.
The test identity's purposeful revocation reset remains unexecuted.

The bounded production correction changes only the fixed selector to the
approved17-field exclusion query; parser, permissions, limits, schema and
catalogs are unchanged. Five new rejection cases cover optional/future top-level
fields and nested profile/token fields. The request regression independently
checks the exact literal query and false inclusion flag. Local focused tests
passed42; Ruff format/lint passed648 files and affected strict typing passed3
files. Actual material CI is pending. Complete local backend/CLI/frontend/PG were NOT
RERUN: CI owns applicable full suites; unchanged migration/PG gates retain their
earlier evidence. Frontend/extension assets are unchanged.

README, project positioning, demo walkthrough and sample report were reviewed
without changes because their capability/adoption boundaries remain accurate.
Architecture, phase record, handoff and history are updated. Three literal-edit
guard failures stopped before writes and were corrected with narrower context;
they are not test or runtime failures.

The author explicitly approved extending only the reset-subwindow end from
21:40 to22:15 UTC on2026-09-24 for accepted-code deployment, compensated V2
adoption and the remaining test-identity reset. External end stays22:30 UTC;
reset/auth/email/call counts, exact objects, USD0 and custody do not increase.
Required checks remain prerequisites and the finite reset cap remains2 (one used).

## 2026-09-24 22:25 UTC — accepted selector delivery and continuation window

Selector material `0832d1047e3d007203d9dd6fea929ba69a31b9ea` was delivered
by direct FF/main-only push, tree `f58ac7bcb0fb5988185a2e535a5de579e393433d`,
parent `52860247c0e4b607369d35054fba446d5cb271df`. Fresh native fetch,
FETCH_HEAD/main/origin/main, direct remote and GitHub agree; worktree clean,0/0.
CI36062704643 / job107845179491 succeeded:8604 tests passed, two existing skips,
540-file Linux/win32 typing, Ruff and seven offline CLI paths/eight outputs,
zero provider calls. Frontend/extension gates were outside scope, not passes.
Render shows this exact source Live in normal Auto-Deploy
`dep-daqpjo7avr4c73bs5q9g`; startup21:47:11.987437Z reports research closed,
policy/ends_at null, SDK2.54.0. The live log marker is21:47:19Z. No manual deploy,
restart or environment Save was performed.

Read-only principal preflight passed at21:40:48Z: the existing owner has
CREATEROLE without superuser, migration has sole schema-owner membership with
SET true/INHERIT false/ADMIN false, and operator has sole operator-runtime
membership with INHERIT true/SET false/ADMIN false. These are capability checks,
not role creation or migration.

A Computer Use attempt stopped because it could not establish the browser URL
for its policy check. No UI action from that attempt is treated as completed.
The author subsequently explicitly directed continuation through Chrome
integration. Its existing extension binding and task tabs were freshly verified;
no browser profile, cookies, storage, history or credential value was read.
The missing local skill entry was not proof that the existing integration was
unavailable. Production adoption has not occurred.

After the22:15 reset end elapsed, the author explicitly approved this continuation:
external operations2026-09-24T22:30:00Z through2026-09-25T00:00:00Z; reset
subwindow2026-09-24T22:30:00Z through23:45:00Z. This changes only timing, allowing
the remaining approved backup, registration closure, narrow roles, chain,
two config deployments, atomic adoption and live gates. Carry forward token2/4,
GET8/24, auth1/8, reset1/2, recovery email1/2 and OTP1/2; the OTP count is
conservatively reserved for A's author-performed reset, not separately observed.
No counter resets or extra mutations; USD0 and all exact objects/custody remain.
The same private input process may hold its current credentials in RAM through
the approved continuation end, then clear them. No raw value is exported.
The backup deadline remains2026-09-25T16:00Z and new private evidence deadline
remains2026-09-26T16:00Z; no earlier custody deadline is extended.

The official contracts below remain distinct from console observations:
[Free API limits](https://auth0.com/docs/troubleshoot/customer-support/operational-policies/rate-limit-policy/rate-limit-configurations/free-public),
[Management token audience/lifetime/quota](https://auth0.com/docs/secure/tokens/access-tokens/management-api-access-tokens),
and [email workflow templates](https://auth0.com/docs/customize/email/email-templates).
No reset-method-specific visibility SLA or permanent Free OTP entitlement was
established. The table does not authorize a plan upgrade after the trial.

A label-based read-only template selector timed out with no match; selecting the
freshly inspected native select ID succeeded. A Neon navigation timed out before
the page finished loading; fresh same-tab state resolved it. These browser-tool
incidents are not provider, email or production acceptance. No failed action was
replayed as a provider mutation.

## 2026-09-24 22:42 UTC — production schema installed; V1 retained

Fresh native fetch/FETCH_HEAD/main/origin/main, direct remote and GitHub agreed
on82acd64d25d6e3383b35ec4e7ab0b6f3daf70e75, tree
f5d4e7bf8f7bb27e235f29ef0bdc0606b2d75de6, sole parent0832d10, clean and0/0.
Its documentation CI36067679098 succeeded. Runtime material, accepted full CI
and normal deployment remain the selector delivery recorded above.

Chrome created the one approved backup at22:33:52Z:
`r5-independent-precutover-20260924T210000Z`,
branch `br-fancy-frog-ar13u4m1`, parent production
`br-square-heart-armkku0s`, current data+schema. Neon attached
`ep-green-sound-arm7l1cd`; the specifically authorized removal was submitted
once, and the backup Computes page subsequently showed no compute. Free plan,
Never auto-delete and six-hour history were observed. Never is not unlimited
custody: the manual deadline remains2026-09-25T16:00Z. No restore was attempted.

The registration CAS committed once at22:36:35Z: singleton1 is now
registration_enabled=false/version2, with the approved actor/reason. The narrow
NOLOGIN/LOGIN creation transaction committed once at22:37:15Z. Existing PUBLIC
CONNECT was read-only verified; no extra database grant was needed. The existing
migration identity installed the unchanged complete r4oc0019→r4jg0020→r5su0021
→r5ir0022 chain in one transaction, committing at22:39:27Z. Exact catalog
admission passed before commit and on the independent read-back. The new
`gmi_password_revalidation_r5` login passed accepted principal admission at
22:39:57Z: sole constrained membership, no broad table/CREATE privileges and
exactly the five intended executable functions.

At22:40:56Z, read-only reconciliation confirmed r5ir0022, active V1,
registration false/version2, independent required=false, no adopted owners or
budget, zero independent observations and no automatic Management calls. The
22:42Z evidence sample preserved A's original V1 session deadline; the existing
Action receipt applied A's reset at21:34:11.696850Z. That notification is not
independent-revalidation causal evidence. The test identity has no new session
in this continuation.

Render's four approved candidate fields are prepared but unsaved. The author
must privately paste the current M2M secret and the derived new-LOGIN URL from
the task's masked handoff; only explicit author Copy actions use the clipboard,
and a Clear task copy button is provided. Secret values remain in private RAM;
the helper neither returns them to tools nor persists them to task files. The URL uses the accepted postgresql+psycopg driver,
sslmode=verify-full and connect_timeout=5; Render's existing trusted CA setting
continues to apply. The session-policy key is absent in current Render fields,
so V1 uses its existing default; the approved second Save will add that exact
key with the approved V2 value.

Atomic adoption, both config Save/deploys, test reset and V2 live acceptance
remain unexecuted. Current manual totals remain token2/4, GET8/24, auth1/8,
reset1/2 and recovery email1/2; OTP1/2 remains conservatively reserved.
All original source/model/research restrictions, USD0, fixed continuation end,
reset end and custody limits remain. The repository-external task helpers and
deidentified receipts are retained; current credentials remain only in the
approved process RAM through00:00Z. This is a production-schema checkpoint,
not completed V2 adoption at that checkpoint.

## 2026-09-24 23:17 UTC — compensated production V2 adopted; live acceptance continuing

Fresh native/direct/GitHub authority agreed on
6580aa750fcedfc767f5ba702c6c1bdd7b577941, tree
a6b00b35e3be57cc8eaf5ee49d23f6e96c198d5d, parent82acd64, clean and0/0.
Documentation CI36069826956 succeeded. Its runtime is identical to accepted
selector material0832d10; only handoff, history and this phase record differ.

The author privately supplied both Render secrets; task-copy cleanup is recorded below.
The first approved configuration Save deployed candidate
`dep-daqqjomgekts739dv6s0` from6580aa7, Live with startup22:55:03.032015Z.
Read-only candidate-graph verification preceded atomic adoption. The operator
submitted fixed request `cefdcb10-60f2-4682-90fc-1ea7b28fca48` once.
The durable transition receipt records22:57:05.572932Z; the local commit receipt
uses a separately measured clock22:57:05.536173Z. These clocks are not a strict
cross-system ordering proof. Read-back confirmed active V2, independent
required=true, the exact two approved owners/client/connection, and320GET/24token
per UTC day. Research remains closed/drained, registration false/version2,
and the disabled-owner count remains one.

The second approved Save added the previously absent exact session-policy key
with `r5-research-idle1800-absolute14400-v2`. Deployment
`dep-daqqltmgekts739e68cg` from6580aa7 is Live, startup22:59:46.589625Z.
Both startups report research closed, policy/end null and SDK2.54.0. The two
configuration Save/deploy allowance is exhausted. No arbitrary manual deploy,
restart, rollback, Suspend or Resume occurred.

The exact post-migration catalog hash is
01f867adaffc16f830b2c23c9fe58cc6bf0abb9aff06b5faed398a7eb48e6f13:
29tables/284columns/488constraints/73indexes/91policies/54functions/3triggers.
New LOGIN five-function admission passed; notification receiver remains four.

The initial actual test V2 session has signed auth_time1790290900
(23:01:40Z), creation23:01:48.841960Z, idle23:31:48.841960Z and fixed
absolute/deadline2026-09-25T03:01:40Z. It has rotation0 and the exact V2 policy.
A's earlier V1 row, auth_time and21:40:30Z deadline were unchanged. A passive
session check left I/D unchanged. Report-list activity moved I first to
23:33:54.508917Z, then23:38:25.429508Z; D and auth_time did not move.
The latter successful empty0/5 report-list refresh occurred at23:08:25.429508Z,
405 seconds after the same authentication, without an intervening login.
No game search, provider research, model or report generation was performed.

A staged all-session confirmation submitted after300 seconds displayed
"Sign in again to confirm this action. Your ordinary session remains available."
This is the existing UI branch restricted to409/reauthentication_required;
the unchanged unrevoked session and pending intent were independently read.
There was no retained wire-level HTTP capture: browser console had no409 log
and server access logging is disabled. These are UI/DB evidence, not a claimed
network trace. The intent was cancelled; ordinary access then succeeded above.
A new normal purpose-bound authentication returned to confirmation only.
At23:10:45Z both sessions remained unrevoked and the all intent remained pending.
The replacement session's auth_time is23:09:52Z, fixed D03:09:52Z.
That intent was subsequently cancelled to test explicit other-session revocation.

Independent runtime provenance is separate from Action notifications.
The first exact test read started23:01:48.011169Z, received23:01:48.663737Z,
decision23:01:48.699307Z, confirmed23:01:48.806162Z and expires
23:11:48.011169Z:600 seconds from start, not completion. A second read started
23:15:01.903961Z and expires23:25:01.903961Z, retaining the same prior reset.
The first two runtime reads reused one token. Manual targeted reads9/10 at
22:53Z returned strict200 for A/test and reused the existing manual token.
At23:16Z totals are manualGET10/token2 plus runtimeGET2/token1, auth4/8
(the fourth flow is in progress), reset1/2 and recovery email1/2.
Actual other/all confirmation and the test reset remain pending at this checkpoint.

Full four-hour real waiting and isolated production notification-loss causality
remain NOT RUN. Dedicated synthetic no-notification gates remain accepted.
The supplier reset-visibility SLA is unestablished, so a15-minute end-to-end
worst-case guarantee is not established. Normal Action cutoff remains immediate;
this evidence must not be attributed to the independent path.

## 2026-09-24 23:30 UTC — finite live acceptance complete and credentials cleared

Explicit other-session confirmation revoked only test-session-1 at
23:17:45.490146Z with user_revoked_session. Its intent was consumed; the current
session and other test session remained unrevoked. One subsequent explicit
all-session confirmation consumed its own intent and revoked test-session-2/3
at23:18:12.824043Z with user_revoked_all_sessions. The UI became Signed out.
A and its historical V1 row were unchanged.

A new test-session-4 was issued at23:19:33.397795Z with signed auth_time
23:19:31Z, idle23:49:33.397795Z and fixed D03:19:31Z. After its sensitive
five-minute period naturally elapsed, a normal purpose-bound sign-in opened
the provider recovery page while retaining that GMI session. No second all
revocation was submitted. The author completed the single approved test reset
and reported one recovery email and one code entry, without resend.
The page-completion report was received by23:26:45Z; exact completion time
was not independently captured.

| Separate signal | Actual timestamp/result |
| --- | --- |
| Supplier top-level reset | 2026-09-24T23:26:25.266Z |
| Manual exact-user GET | started23:26:45.937234Z; HTTP200 received23:26:52.565879Z; strict identity/shape accepted |
| Action receipt | received23:26:25.798791Z; decision23:26:25.929968Z; applied |
| Monotonic cutoff | ceil-second1790292386; old session auth_time1790291971 is below it |
| Retained old session use | returning to the normal application showed Signed out; no cookie/storage inspection or replacement |
| Independent runtime read | started23:27:48.511178Z; received23:27:48.934056Z; decision23:27:48.967932Z; confirmed23:27:49.021005Z |
| Independent validity | until23:37:48.511178Z, exactly600 seconds from start; observed the new reset value |

The old row still has revoked_at=null: cutoff admission, not a claim of eager
row revocation, explains the refusal. Action committed before either new
independent read; this production refusal is Action-causal evidence only.
The independent read has its own request/observation provenance and confirms
real post-reset provider visibility and production wiring. Dedicated PG proves
the no-notification causal path; isolated production notification loss remains
NOT RUN. This one successful latency is not a supplier or15-minute SLA.

The author's final new-password login produced test-session-5 at
23:27:49.095122Z, auth_time23:27:47Z, idle23:57:49.095122Z and D03:27:47Z.
The UI was Signed in with saved reports0/5 and no pending applicable action.
Ordinary logout, without step-up, committed23:28:20.409138Z with user_logout
and returned Signed out. The unconsumed pre-reset intent remains a historical
credential-bound pending row until its fixed23:34:49.645876Z deadline; it was
not accepted for the post-reset session and was not manually rewritten.

Final read-only reconciliation completed23:29:42.800475Z: exact r5ir0022 catalog
PASS, active V2, independent required=true, exact two owners/client/connection,
320GET/24token per UTC day, fixed transition receipt, registration false/version2,
research closed/drained and one disabled owner. Three runtime checks created
separate request provenance and one latest observation row for the test owner.
The production secrets, narrow LOGIN and ongoing service remain in place.

| Finite live budget, including failures and automatic calls | Used / cap |
| --- | --- |
| Exact-user GET | 14/24: manual11 plus runtime3 |
| Token POST | 3/4: manual2 including the preserved401 incident, runtime1 |
| Initiated normal authorization flows | 7/8, including the recovery-entry flow |
| Password resets | 2/2: one A normalization, one test revocation check |
| Recovery emails | 2/2, author-attested |
| OTP | 2/2 conservatively accounted: A reserved, test one author-attested entry |
| Explicit other/all revocations | 1/1 each |
| Config Save/deploy | 2/2 |
| Resend/provider test/source/model/new report/research grant | 0 |
| Incremental paid spend | USD0 |

Token-cap expansion permission was not exercised. No real pressure test, new
account, public signup opening, plan purchase or overage occurred. The separate
daily320/24 continuing authority is active and does not expire with this live
window. On-demand checks fail closed when required evidence or budget is absent.

Cleanup was verified, not inferred from the author's paste acknowledgment:
the task-owned Render handoff window was still open and was closed, the clipboard
was cleared without reading it, then the main masked-input window closed through
its normal shutdown. Safe status records closed at23:30:23.799171Z; both task
processes exited. This releases their credentials/tokens; it is not a secure
memory-erasure guarantee. The credentials, backup, application and Render-log
task tabs were closed. The two nonsecret Auth0 plan/quota task tabs are retained
only for the separately approved capacity slice's entitlement review.

The new backup deadline remains2026-09-25T16:00Z, with no compute and no automatic
TTL. New test email/OTP/private evidence ends2026-09-26T16:00Z. Necessary
repository-external synthetic artifacts and deidentified task helpers/receipts
remain under their existing custody; no automatic deletion or extension.
Earlier Reviews/two backups Sep25, reset Sep26, ITAD Sep27, registration Sep28
and GPT-6/OpenCritic Sep30 all retain16:00Z deadlines. Baseline/final-files
deadlines remain unknown; D1-D4 are not restored. Long-lived service secrets
and durable security records have their separate continuing responsibilities.

Runtime/PG/full suites were NOT RERUN for this documentation reconciliation:
accepted material CI36062704643 and the separately recorded PG evidence remain
the runtime gates. The original failures/skips and unrun gates are preserved.
README, positioning, walkthrough and sample report were reviewed; architecture,
session contract/implementation, password-safety continuation, handoff and history
are aligned. This is compensated V2 adoption and bounded live acceptance,
not public launch, full R5/account lifecycle closure or a four-hour real wait.
The newly approved public-test capacity slice has separate implementation and
production-approval boundaries and has not changed this production policy.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
