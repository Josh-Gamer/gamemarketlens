# Phase 6G — R1/R4: GPT-6 Luna Execution and Cost-Policy Migration, Historical Ledger Compatibility and Controlled Cutover

Verified against the official OpenAI model, reasoning, caching and Standard pricing pages on **2026-09-22 UTC**. This is a model and cost compatibility increment within the existing Release route. It does not activate hosted research, public signup or the R5 five-minute session candidate.

## 2026-09-23 UTC — Actual controlled cutover

This section supersedes the external NOT RUN/unknown statuses in the original
code-slice checkpoint below. The author separately approved the exact account,
configuration, role/migration, policy, backup and two-call execution envelope.
Authorization was checked against evidence; it was not treated as proof.
The fixed window was **02:47:09–04:47:09 UTC**, without extension. Final database
inspection completed at **03:18:30 UTC**; cleanup and anonymous end observations
followed before the window ended.

### Authority, material and account

The starting and pre-mutation authority was pushed main
`eaf1a5b57d8fc5bb8bf803653336f36c5f80b21c`, tree
`d28eede917e54a31725cf50105053f7cd0c00cf6`, sole parent/runtime
`97487344c3ba5016da44add8c6cf4829cf3e5d49`. Native fresh fetch/FETCH_HEAD,
assigned HEAD, main/origin/main, direct remote and GitHub agreed, with clean
assigned/primary worktrees and 0/0 ahead/behind. No external MOVED MAIN was found.
Product CI35796846748/job106978016528 and status CI35797661032/job106980583014
were successful. Initial product CI35794876276 remains a failure, corrected by
the accepted material; this cutover does not rerun or relabel it.

Before DDL, Chrome verified the existing checksPass Auto-Deploy
`dep-dapgt2mgekts73dn7r6g` on runtime `97487344`, Live, with completed startup
and closed research. No manual deploy or restart was used. The current execution
reuses that delivered code and exact SDK2.54.0; no runtime, SQL, schema contract,
price, prompt, dependency or CI classifier was changed during this cutover.

The existing **Game Market Intelligence Agent** OpenAI project
`proj_2e5nUhHyPu7DRby0VkjaCV86` showed Global residency, Standard default tier,
200000 TPM / 500 RPM for the exact model and USD9.91 available credit. The author
confirmed the existing task key's project ownership; requests specified that
project. The one permitted exact-model metadata GET returned HTTP200,
`id=gpt-6-luna`, at 02:29:20.878430 UTC. No models.list, account enumeration,
key display or new key/project was used. Official model/pricing pages were
rechecked on 2026-09-23 UTC before dispatch and matched the rates below.

### Recovery copy and production transaction evidence

The exact production target was Neon project `spring-water-72485860`, branch
`br-square-heart-armkku0s`, direct endpoint `ep-restless-night-arv3aoeu`, database
`gmi_portfolio`, PostgreSQL18.6. Direct TLS identity/certificate verification and
existing principals were checked. Maintenance/read-only owner,
`gmi_portfolio_migration` and the narrow `gmi_portfolio_operator` had separate
transactions and duties. No broad Console principal performed the transition.

One pre-cutover branch **`br-plain-forest-arv6r305`**, named
`r1r4-gpt6-precutover-20260923T025937Z`, was created from that exact production
parent. The provider displayed creation at **02:59:59 UTC**. Parent LSN was
**not observed**; the UI copy action did not yield it and no LSN is inferred.
The author's separate increment allowed its automatically attached 0.25–2 CU
compute to be immediately set to fixed0.25 CU. Read-only verification at
03:02:06 UTC found r4it0016 and matching original-column digests for all12
baseline tables, including account/session/audit/ledger/report data. The sole
temporary compute `ep-bitter-glade-arvjucwr` was deleted and its empty Computes
page verified at03:03:22 UTC. Production compute was unchanged. The backup
branch remains without compute, with **2026-09-25T16:00:00Z** custody deadline;
no TTL or reminder. Free-plan headroom was verified; USD0 additional cloud
charges were authorized. Resource consumption is not claimed to be zero.
This is a verified same-project copy, not complete disaster-recovery/PITR proof.
No restore of old sessions/spend or downgrade is authorized.

At03:02:33 UTC the existing maintenance identity committed only the two required
NOLOGIN roles (`gmi_password_function_owner`, `gmi_password_receiver_runtime`)
and prescribed schema-owner membership (INHERIT false, SET true, ADMIN false).
No receiver LOGIN, HMAC secret or Action was created. Exactly one Alembic upgrade
committed at03:03:56 UTC:
**`r4it0016 -> r5ps0017 -> r1lm0018`**. Schema/catalog admission and the unchanged
baseline data passed read-back before the policy transition. Migration alone
left the old policy intact and `r5-fresh-auth-300-v1` inactive.

Exactly one operator transition committed at03:05:30 UTC, using the delivered
complete OLD_POLICY/NEW_POLICY and fixed request
**`395e3b96-fa55-40a8-a85f-011a28862e8f`**. Same-request read-only inspection
confirmed one durable receipt, outcome `transitioned`:

| Receipt field | Value |
| --- | --- |
| Old policy | `r3-hades-igdb-luna-2026-09-15-v1`, `gpt-5.6-luna`, `openai-direct-luna-standard-2026-09-14` |
| New policy | `r1r4-gpt6-luna-2026-09-23-v1`, `gpt-6-luna`, `openai-direct-gpt6-luna-standard-2026-09-23-v1` |
| Complete old JSON SHA-256 | `aeae8cc6e4d88e4a3a0d7b57807e536d0b275ca5ced1ef33f3c598f133ce51e2` |
| Complete new JSON SHA-256 | `5b653a8fdf72426494aae801425ecbf3bd5e1ddf3ccf2c25c7b2538d190b2a97` |
| Global before and after | enabled=false; limit1100635100; spent32454700; held0; active0; max_active1, money in usd_nano |

Final inspection at03:18:30 UTC reconfirmed r1lm0018, exact new policy, one
receipt, zero unfinished/unknown work and all25 old cost operations closed with
released slots. Global/owner limits, spend, eligibility and concurrency were
preserved. All11 non-control baseline table digests remained identical; the
control changed only its approved policy. Original-column projections account
for additive R5 columns. The preserved inventory was3 users,3 identities,
19 sessions,35 OIDC attempts,239 audit rows,1 disablement operation,10 report
rows (including deleted rows) and8 artifact rows/445831 bytes. These storage
counts do not replace the historical4/5 report or child PARTIAL acceptance.
Only database-computed counts/digests were retained; private rows, tokens,
emails and original report bodies were not exported.

R5 remained inactive, with issuer/tenant/connection/target/activation fields
null. No session restoration, reset/mail, credential rotation, public five-minute
activation, report generation or source work occurred in production.

### Effective local and Render configuration

The two approved backend.env paths did not exist and were not created. The
author changed Windows User `GMI_RESEARCH_REPORT_OPENAI_MODEL` to `gpt-6-luna`;
read-back confirmed it, with no Machine value and zero agent User-scope writes.
A credential-free child loaded the allowlisted User/Machine configuration:
research provider=openai, research model=gpt-6-luna; ordinary provider=mock and
OPENAI_MODEL unset. This did not construct a provider. The already-running task
process still inherited gpt-5.6-luna; existing processes must be reopened to
inherit the User change. The live test's explicit model is separate evidence,
not proof that every old process has refreshed. No secret or provider mode was
changed, no whole .env read/backup was made, and ordinary local execution does
not acquire production PG quota protection.

For Render service `srv-daj0dkm7bikc73aac6g0`, exactly one field was changed:
`GMI_BFF_REPORT_MODEL: gpt-5.6-luna -> gpt-6-luna`. No profile/window was refreshed.
Exactly **one Save and deploy** produced `dep-dapk4q8473hc73c0kjvg`, trigger
Environment updated, source `97487344c3ba5016da44add8c6cf4829cf3e5d49`,
Deploy succeeded | Live,40.9 seconds. Startup at03:07:56.503847 UTC completed
with SDK2.54.0, mode=closed, policy=null and ends_at=null. Saved model=gpt-6-luna,
research=closed and public_signup=false were read back. The second corrective
configuration deployment allowance was unused; manual deploy/restart and
Auto-Deploy changes were zero. This configuration deployment is a real production
side effect, separately counted from the earlier checksPass automatic deployment.

### Actual two-stage compatibility and task cost

One fixed small fictional source projection was supplied locally; no game source
was requested. The unchanged extractor-v2 and synthesizer-v6 strict contracts,
candidate fact IDs and evidence binding were used through the delivered raw
response/usage adapter and installed SDK2.54.0. Both actual response models were
exactly `gpt-6-luna`, tier `default`, status completed, HTTP200. Requests retained
medium/standard reasoning, tools=[]/none, disabled truncation and
store/stream/background=false. No sampling workaround or retry was used.

The separate task ledger operation `71772e6b-5407-47e1-86b8-fca105c4ee44` had
USD1.00 authorization, policy synthetic=false and full stage risk reservations.
Its fixed subwindow was03:13:45.907819–03:33:45.907819 UTC; both calls and closure
completed at03:13:56.661842 UTC. Stage2 followed trusted stage1 usage, lawful
settlement and successful strict schema/evidence validation.

| Stage | Input I | Cache read C | Cache write W | Output O | Reasoning within O | Actual usd_nano | Output cap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Extraction | 1423 | 0 | 1420 | 314 | 49 | 334800 | 4096 |
| Synthesis | 648 | 0 | 0 | 121 | 73 | 125300 | 6144 |
| Total actual cost | | | | | | **460100 = USD0.0004601** | |

Extraction: `3*100 + 1420*125 + 314*500 = 334800`.
Synthesis: `648*100 + 121*500 = 125300`. Both are below their stage reservations;
reasoning is not charged twice. Both structures passed, with3 bound extraction
facts and3 selected synthesis facts. Final task held=0, unknown=0. Exactly2
Responses POST and1 earlier metadata GET were used; game-source requests and
hosted reports were0. The unspent task allowance cannot be reused. These costs
are not written to or added to production global/owner spending. Safe request/
response IDs, usage, hashes and receipts are retained without raw prompts or
model text. This establishes this synthetic input's live interface, structured
output and cost compatibility, not multi-game quality, hosted E2E or v1.0.

### End observations, limitations and custody

Start anonymous homepage/capabilities observations were HTTP200, with signup
false. The one end homepage observation at03:18:55 UTC was HTTP200 with the same
537-byte SHA-256. The end capabilities request at03:18:56 UTC was **HTTP403**:
the task caller omitted Origin/Referer/Fetch metadata required by the existing
route. Offline read-back of that guard confirmed rejection of absent metadata.
It was not repeated under the one-end-observation allowance and is **NOT PASSED**;
this is not evidence that signup became enabled. Saved Render signup=false was
independently observed. No runtime defect or live end-to-end success was inferred
from that failed observation.

**Separately authorized capabilities follow-up:** after the author explicitly
permitted a retry, one additional anonymous GET at2026-09-23T03:29:28.365213Z
supplied the route's required same-origin Origin/Referer/Fetch metadata. It
returned **HTTP200**,67 bytes, valid `BffCapabilitiesEnvelope`,
`public_sign_up_enabled=false`, warnings0/errors0, and SHA-256
`27fcde5efb7f10d92eda8a8fae95881d8e8052bd87590892fac472c13b11ef7a`,
identical to the start observation. Completed03:29:30.224958Z within the original
fixed window. This closes the missing end capabilities read-back; the original
403 remains a failed caller attempt. There was one newly approved GET, zero
automatic retries/redirects, no authentication/cookies, configuration writes,
deployments or model calls. Its task-safe receipt has the existing09/30 16:00Z
custody limit. The bounded follow-up record uses one main-only documentation
commit; no recursive post-push status commit is needed.

Retained execution diagnostics: initial local credential form rejection occurred
before acceptance/DB work and was corrected; a partial Neon editor draft was
never executed; the operator preflight first omitted a required report-family
argument and its bounded read-only continuation passed. UI locator/copy failures
and an explicit UTF-8 readback correction remain diagnostics. Render's menu item
submitted the one deployment; a subsequent absent-button result was not a second
submission. No production DDL/transition commit was uncertain or retried, and no
paid model call failed or became unknown. Parent LSN remains unobserved.

The credential process exited0 and reported credentials cleared; its input tab
was absent at cleanup. Database connections and the live client were released;
the model process exited0. No task PG/container or background monitor was started
for this execution. New task-only safe usage/receipts are retained until
**2026-09-30T16:00:00Z**, separate from backup09/25 and existing Reviews09/25,
ITAD09/27 and registration-mail09/28 16:00Z deadlines. No deadline extension,
TTL, reminder or automatic disposition was created. The four disposed old Neon
copies remain unavailable, condition C closed, D1–D4 not restored, and the old
baseline/final-files lists' independent deadlines remain unknown.

Repository changes in this follow-through are acceptance/status documentation
and the necessary current architecture sentence only. Runtime/SQL/tests remain
unchanged; unrelated full product tests are NOT RERUN. R5 private activation,
OpenCritic professional reviews and remaining R1–R8/Release work remain separate
next slices. No public activation, broader quality claim or tag/Release follows.

## Original code-slice authority and scope

The starting pushed main was `12127e3eb6ef259e141342b6df93dfdcf595d8e0` (tree `bf275746ca530e401e36ab725e53e9692f7b4341`, sole parent `a6add1a7e60c22533963b8f2097cb358a873e978`). Native fetch/FETCH_HEAD, local main, origin/main, direct remote main and GitHub agreed; the assigned worktree was clean and 0/0 ahead/behind. This record concerns repository code and synthetic acceptance. Pushed SHA, actual CI and automatic deployment must be recorded only after their read-back.

[Official GPT-6 Luna model](https://developers.openai.com/api/docs/models/gpt-6-luna): exact model ID `gpt-6-luna`, Responses API and Structured Outputs, 1,050,000 context and 128,000 max output. [Reasoning](https://developers.openai.com/api/docs/guides/reasoning) retains `medium` and `standard`. [Pricing](https://developers.openai.com/api/docs/pricing) supplies the direct Global Standard rates below; [prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching) supplies separate cache read/write categories. These public pages do not establish access for this project's key or a dated model snapshot ID. Installed OpenAI Python SDK is 2.54.0; no version gate or dependency update was necessary.

## Future execution and frozen history

New protected cost execution selects only `gpt-6-luna`, the existing Responses two-stage extraction and synthesis, exact strict schemas, `reasoning={effort:medium,mode:standard}`, `service_tier=default`, `store/stream/background=false`, `truncation=disabled`, `tools=[]`, and `tool_choice=none`. Stage output caps remain 4096/6144, complete request cap 262144 bytes, project input admission boundary 922000, and full-context risk ceiling 1050000. The 922000 boundary is this project's limit, not an independently published OpenAI maximum. No tool, new source, extra stage, report family or quota is added.

Explicit `OPENAI_MODEL=gpt-5.6-luna` or `GMI_RESEARCH_REPORT_OPENAI_MODEL=gpt-5.6-luna` fails before local OpenAI client construction with the exact replacement field. A configured active BFF old model fails; a closed BFF with that old setting still loads for historical reads. Mock/unconfigured paths stay offline. Actual private configuration has not been read or changed. Config precedence remains the respective explicit local provider settings versus the separate protected `GMI_BFF_REPORT_MODEL`; there is no automatic cross-setting rewrite.

Frozen `openai-direct-luna-standard-2026-09-14` and `gpt-5.6-luna` remain parseable with their original four-rate short/long schedules and original JSON shape. Their existing operations can settle and close, but cannot receive a new execution permit. Original reports, metadata, original bytes, hashes, lineage and tombstones are untouched. Reviewed same-scope regeneration descriptors encode source identity/family/scope, not a fixed provider model. A later separately authorized child can therefore record its actual `gpt-6-luna` provider metadata while its parent remains unchanged; this migration itself grants no saved-parent/window or generation permission.

## Residual 5.6 identifier classification

| Residual owner | Meaning and disposition |
| --- | --- |
| `cost_policy.py`, frozen R3 policy and `r1lm0018` old-policy JSON | Historical ledger interpretation/CAS input; retain exact model, pricing and receipt serialization. |
| R3/R4 records and old `r3_*` verification tools | Dated evidence of the original model and prices; they grant no new dispatch. Current metadata/Store/ITAD/signup verifiers select the new synthetic policy. |
| Unit negative fixtures and SDK wrong-model case | Prove rejection of stale explicit model, unexpected response model and legacy receipt compatibility. |
| Local/Render/production effective configuration | Unread and unchanged in this code slice; check exact non-secret effective values only under the later confirmation. |

## Settlement and risk reservation

The new project pricing snapshot is `openai-direct-gpt6-luna-standard-2026-09-23-v1`; it is a project policy ID, not an OpenAI model snapshot. The policy version is `r1r4-gpt6-luna-2026-09-23-v1`.

| Entire request input tokens | Ordinary input | Cache read | Cache write | Output including reasoning |
| --- | ---: | ---: | ---: | ---: |
| `I <= 272000` USD/1M | 0.10 | 0.01 | 0.125 | 0.50 |
| `I > 272000` USD/1M | 0.20 | 0.02 | 0.25 | 0.75 |
| Short `usd_nano/token` | 100 | 10 | 125 | 500 |
| Long `usd_nano/token` | 200 | 20 | 250 | 750 |

For each stage independently: `ordinary=I-C-W`; `cost=ordinary*ordinary_rate+C*cache_read_rate+W*cache_write_rate+O*output_rate`. `I` includes cached reads/writes; `I` alone chooses the tier; reasoning is within `O`. Raw response model, default tier and exact integer usage shape/counts/billing categories are checked before SDK/Pydantic coercion. Missing/null/noninteger/contradictory or unrecognized data becomes unknown/hold. No cache-write zero-fill, price fallback or float money accumulation is used. MAX_MONEY/bigint checks remain.

| Risk reservation, never actual charge or allowance | Old 5.6 `usd_nano` | New 6 `usd_nano` |
| --- | ---: | ---: |
| Extraction `1050000*input_max + 4096*output_max` | 532372800 | 265572000 |
| Synthesis `1050000*input_max + 6144*output_max` | 536059200 | 267108000 |
| Combined held risk | 1068432000 | 532680000 |

New input reservation rate 250 is the **long cache-write maximum**, not the ordinary input settlement rate. Its `cached_input_rate=20` is a long-tier reference field. Since every accepted `I<=1050000`, `O<=stage cap`, and each actual category rate is at most 250 for input or 750 for output, actual cost for either accepted stage is at most its reservation. Python and the unchanged SQL reservation formula use the same policy fields. No positive allowance is created for a new owner, and a lower reservation grants no extra spend or concurrency.

## Additive database transition

`r1lm0018` has sole predecessor `r5ps0017`; the current production checkpoint was `r4it0016` at the starting record. Upgrading production therefore requires the complete `r4it0016 -> r5ps0017 -> r1lm0018` chain and existing role prerequisites; this code does not perform that migration on startup. R5 migration initializes inactive and does not activate `r5-fresh-auth-300-v1`.

The new operator-only function takes one request UUID plus the **complete exact old and new policy JSON**. It is deliberately restricted to this 5.6-to-6 pair. A separate read-only inspection function accepts the same identity and returns the durable receipt or the safe current state. The operator must be a login, non-admin principal inheriting the existing `gmi_operator_runtime` capability without SET ROLE or grant authority. No new principal or grant is created.

Inside the R5 password-policy barrier, configure advisory lock and cost control row lock, transition requires global disabled, exact old policy CAS, zero held/active, consistent global/owner spent totals, and no open/unsettled operation. Held, unknown and unfinished work reject the change. It changes only the control policy and inserts one RLS-protected receipt with request ID, old/new SHA-256, operator SHA-256 and preserved counter snapshot. Owner/global spent and limits, eligibility, max_active, all operation policy/state/reservation/spend, report records and R5 security state remain. The old configure contract still rejects a policy overwrite. Repeating the same request returns the receipt; conflicting content fails. Rollback leaves no receipt, uncertain commit requires read-only inspection of the **same** request ID, and an incomplete receipt blocks progress. Never retry with a new ID on uncertainty.

| Schema and effective configuration | Startup/read outcome | New paid work |
| --- | --- | --- |
| `r4it0016`, R5 disabled, explicit old model | Closed compatible historical reads | Denied |
| `r4it0016`, new model, old DB policy | Closed; no auto policy write | Denied |
| `r5ps0017` inactive | R5 disabled behavior retained | Subject to old/new policy gate |
| `r5ps0017` active candidate, synthetic only | Original auth time/D/credential transaction checks remain | Subject to R5 and cost gates |
| `r1lm0018`, old policy | Schema alone leaves policy and allowance unchanged | Denied |
| `r1lm0018`, explicit new policy and matching model | Closed until existing source/owner/window/allowance authorization | Only then potentially permitted |

Rollback means retaining a known compatible **closed** state or a forward fix. It cannot remove R5 schema, revive revoked sessions, erase the transition receipt, reset spending, or run an old binary against a switched policy.

## Verification and limits

The focused local unit/integration set passed **260 tests** after corrections to active fixtures/imports; Win32 mypy passed **471 source files**. Installed SDK 2.54.0 exercised actual raw Response parsing over `httpx.MockTransport`, exact two-stage JSON bodies, strict schema/request flags and 17 synthetic HTTP attempts including unknown usage/model/tier. Pytest's process-wide OpenAI guard remains intact; the SDK check runs in a canonical mock-only child with a self-tested no-socket guard. Zero model or game-source calls.

An exclusive loopback PostgreSQL 18.6 database passed real closed Web/BFF startup and anonymous/503 checks on `r4it0016` with both old and new model configuration, then the linear migration, exact catalog/three-role and standalone operator admission (19 tables, 192 columns, 333 constraints, 52 indexes, 76 policies, 34 functions, 3 triggers; fingerprint `653155daa33aeef84aa1c8bdd27335fbdb46dcf38d7ec099616ebfe43a8ecd48`), R5 inactive, old policy closed, wrong principal/old CAS, held/active/unknown rejection, rollback, committed receipt/idempotency and preserved ledger. Initial focused tests failed on stale active 5.6 fixtures and missing imports; corrected without dropping assertions. An expanded PG verifier first failed on a verifier-only unprivileged audit read, then was corrected to the synthetic admin and passed. After adding operator audit, its first fresh catalog admission identified the changed fingerprint; full PG18 read-back supplied the final fingerprint above and the fresh run passed. These first failures are retained as failures, not reported as first-pass acceptance. A separate fresh PG18 cost run passed eight named gates: old/new catalog shell admission, Python/SQL reserve parity and exactly-enough/one-unit-short budget, both stage threshold/reasoning/all-write bounds, installed-SDK unknown hold, dispatch/settle acknowledgement-loss, frozen legacy settlement/close, and final disabled ledger. Its first two local runs failed on stale expected error categories for SQL-known dispatch denials; the denials remain asserted, while actual commit-uncertainty cases retain their stricter unknown expectation. A third fresh run passed. The targeted R5/session/BFF/catalog/export/cost suite also passed after its initial three cases identified stale finite metadata limits (now 20 tables and 35 functions, matching the additive schema). Full CI, real provider quality and hosted acceptance remain separate.

## Original external confirmation boundary (superseded by the actual cutover above)

The following table and layer status preserve the pre-approval code-slice record.
They are historical, not the current execution status.

No key, private `.env`, Render secret, provider console, production DB, live source or model endpoint was read or changed. The following exact non-secret items require a **single later author confirmation** before any external action:

| Area | Current safe evidence / required confirmed action |
| --- | --- |
| A. OpenAI | Existing Game Market Intelligence Agent project; confirm this key's project membership, exact `gpt-6-luna` access, direct Global Standard applicability, quota/rate limits. An exact model metadata query may be approved, but does not prove Responses quality. No key display or account-wide enumeration. |
| B. Local | Identify the exact non-secret file/scope and effective `OPENAI_MODEL`, `GMI_RESEARCH_REPORT_OPENAI_MODEL` and any other used model field. Confirm precise old/new values and precedence, then edit only confirmed fields or have the author use their editor. Verify effective values only. |
| C. Render | Exact service `srv-daj0dkm7bikc73aac6g0`: confirm `GMI_BFF_REPORT_MODEL -> gpt-6-luna` and matching approved profile/policy version, Save and deploy count/window. Research and signup remain closed; R5 candidate remains inactive. No expired profile is refreshed. |
| D. Production PG | Confirm exact project/branch/database, fresh revision, full chain, eligible operator, old/new complete policy, spent/held/active/unknown baseline and final read-back. No broad console principal or ad hoc grant. |
| E. Recovery | Four disposed old copies are not backup. Confirm current recoverable schema/config/data route and original-file custody. If new backup is required, specify object, cost and retention separately; do not create it here. |
| F. Sequence | Closed and drained first; approved compatible deployment/migration/policy/config order; stop on uncertainty. No ledger reset, replay, manual restart or Auto-Deploy change. |
| G. Real model | Proposed single synthetic two-stage test: at most **2 model POST**, extraction max output **4096**, synthesis max output **6144** (combined configured maxima **10240**), **0 game-source calls**, **0 hosted reports**. Author must confirm those caps and set the total USD cap, execution window and receipt/usage retention before the first paid request. Failed attempts count. Task ledger is separate from production GMI ledger; no free-call assumption. |
| H. Final evidence | Local effective model, Render source/config, production policy/model/rates/closed state, unchanged historical spend/operation/report/account and R5 state. If approved, record actual request/response model, usage and cost without raw prompts, secrets or private report bodies. |

Current layer status: repository code and synthetic PG/SDK acceptance **local only**; production migration and policy transition **not run**; local/Render effective configuration **unknown/not changed**; project-key access **unknown**; live GPT-6 cost/quality **not run**. Full migration cannot be claimed until every applicable external layer is evidenced. R5 private activation and OpenCritic remain later separately authorized work; existing R1–R8 and Release gates remain.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
