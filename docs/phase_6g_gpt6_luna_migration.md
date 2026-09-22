# Phase 6G — R1/R4: GPT-6 Luna Execution and Cost-Policy Migration, Historical Ledger Compatibility and Controlled Cutover

Verified against the official OpenAI model, reasoning, caching and Standard pricing pages on **2026-09-22 UTC**. This is a model and cost compatibility increment within the existing Release route. It does not activate hosted research, public signup or the R5 five-minute session candidate.

## Authority and scope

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

## External cutover confirmation required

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
