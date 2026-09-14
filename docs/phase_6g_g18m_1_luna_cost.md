# Phase 6G-G18M.1 - GPT-5.6 Luna-Only Research Cost Compatibility Correction

2026-09-14. Approved runtime correction, regression and direct fast-forward
main-only delivery. R2 is paused. The user's report model and confirmed Render
selection are `gpt-5.6-luna`; no environment value was read or changed.

## Root cause and material scope

G18M coupled real-model admission, capacity and linear settlement to a different
model, rejected reasoning/cache-write usage, and independently reserved money in
SQL. Merely admitting a new slug would leave incorrect settlement and unsafe
reservation prices. Installed SDK construction also coerces some invalid counters.

Three production owners change: research_reports/cost_policy.py,
research_reports/cost_provider.py and storage/postgresql/research_cost.py.
One Luna regression file, two bounded PG/SDK verification modules, root/backend
README, architecture and this authority form the material slice. The later status
correction is limited to PROJECT_HANDOFF and milestone history.

No Alembic revision, delivered migration, table/function body, catalog fingerprint,
API/BFF configuration, public schema, report bytes/history_capture contract,
frontend/extension source, dependency, CI classifier, Render setting or provider
source changes. The new verification modules and backend README are outside the
classifier's internal-only allowlist: material CI must run full frontend/build;
extension is outside the affected scope. No files move to avoid those checks.

## Adopted public contract

Checked on 2026-09-14 against official
[model details](https://developers.openai.com/api/docs/models/gpt-5.6-luna),
[Standard pricing](https://developers.openai.com/api/docs/pricing),
[reasoning](https://developers.openai.com/api/docs/guides/reasoning),
[prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching),
[Responses create](https://developers.openai.com/api/reference/resources/responses/methods/create)
and the installed OpenAI Python 2.54.0 source. No probing request or alternate
provider was used. Exact request and response ID is `gpt-5.6-luna`; no invented
snapshot or prefix match. Public sources identify that same current snapshot.

Capacity is 1,050,000 context, 922,000 maximum input and 128,000 maximum output.
Application stage caps remain independently finite, 16..32,768 per stage;
complete request JSON has its separate 1,024..4,194,304-byte bound. No production
stage budget is filled in automatically. Tests use 4,096/8,192 output tokens.

Standard OpenAI direct USD per million tokens:

| Context | Ordinary input | Cache read | Cache write | Entire output |
| --- | ---: | ---: | ---: | ---: |
| Input <=272,000 | 0.20 | 0.02 | 0.25 | 1.20 |
| Input >272,000 | 0.40 | 0.04 | 0.50 | 1.80 |

The complete input count, including cached/write tokens, selects the rate for
the entire request. This is not a marginal surcharge. The fixed schedule
`openai-direct-luna-standard-2026-09-14` is pricing evidence, not an allowance.
No Batch/Flex/Fast, regional/Azure or third-party prices are adopted.

## Execution, usage and frozen receipts

New protected paid admission and dispatch accept Luna only; synthetic-model is
retained for isolated fake-client tests. Raw SDK clients reject every synthetic
policy, non-direct URL, retries or redirects. Configuration must agree with
policy, request and response; it is never overwritten and no model defaults,
fallback, router or extra user controls are added. Original local/offline/legacy
provider configuration remains outside the protected paid path and is unchanged.

Requests explicitly pin documented defaults `reasoning.effort=medium` and
`reasoning.mode=standard`. The exact allowlist keeps store/stream/background
false, truncation disabled, default service tier, no tools and the same strict
schema. Stage output caps cover all generated tokens, including reasoning.

Real SDK calls use its raw-response create wrapper, then validate original JSON.
This prevents SDK counter coercion from hiding bool/string/float usage. Confirmed
usage settles before Response validation and the existing SDK structured parser.
No SDK version gate was removed and no dependency was upgraded.

Every counter must be an actual nonnegative integer; total=input+output,
reasoning<=output and cached+write<=input. Ordinary input=input-cached-write.
Output is billed once in full, including reasoning. Each cache category uses its
own price. Missing or null Luna cache-write usage, unknown billing fields and
contradictory counts retain occupancy. The SDK declares cache_write_tokens as a
required integer, so missing Luna writes are not interpreted as zero.

Incomplete, refusal and invalid JSON/schema results retain confirmed spend even
without a published report. Missing/untrusted usage, timeout, disconnect and
acknowledgement loss retain conservative holds. No retry, refund, continuation
revival or duplicate dispatch is introduced.

Old policy JSON omits the optional settlement field exactly as before. Its
original validation/settlement interpretation survives for frozen receipts;
new reserve/dispatch and provider construction reject the old real model.
Existing rows are never rewritten to Luna, reset or deleted. SQL settlement and
close continue to operate independently of current admission policy.

## Python and SQL bound

The unchanged SQL reads input_ceiling*input_rate+stage_output*output_rate.
For Luna, input_ceiling=1,050,000, input_rate=500 and output_rate=1,800
integer usd_nano/token are mandatory reservation maxima. cached_input_rate=40
is the long-context reference value; actual settlement exclusively uses the
named four-category schedule (short 200/20/250/1200; long 400/40/500/1800).

Every accepted input category costs <=500, accepted input<=922,000<1,050,000,
and output<=its stage cap at <=1,800. Therefore every accepted settlement is
bounded by that stage's reservation, including the all-cache-write long case.
Python and PG must reserve exactly the same amount. The test policy reserved
532,372,800 and 539,745,600 units, respectively. These are risk reservations,
not actual spend or user-approved budgets.

## Local and task-PG evidence

Current-worktree automatic Setup marker, editable/import/interpreter ownership
and process preflight passed; installed SDK is 2.54.0.
Final focused regression: 414 passed, one existing Starlette warning, 4.68s.
Affected src/tests typing: six selected files passed (three production, Luna test,
two required existing test imports). Ruff check/format passed six changed Python
files before documentation comments; final affected static read-back is separate.
Complete backend, both platform typing targets, canonical CLI and frontend:
NOT RERUN - CI-owned. No frontend/extension/native/download gate is claimed locally.

PostgreSQL 18.6 (180006), fresh labelled loopback-only exclusive cluster:
eight bounded groups passed using restricted roles. Old/new exact catalogs each
started synthetic protected shell/session and retained fixed503. Exact budget
boundary, Python/SQL reservations, both-stage threshold/write upper bounds,
one-use order, kill, real dispatch/settle commit-ack loss and frozen legacy
settlement/close passed. Actual SDK mock: 16 cases/17 HTTP attempts, both stages,
nonzero reasoning/mixed cache usage, incomplete/refusal/parse failures and all
unknown counter shapes. No socket transport or real model request occurred.

The final synthetic ledger retained spent=1,540,078,520, held=5,856,100,800,
active=11 and enabled=false. Eleven unknown operations remain held. Both task
containers are stopped; task-owned synthetic volumes/role state/evidence are
retained outside the repository. No prior G18M resource or historical matrix
was reset or reclassified.

Preserved failures: new synthesis fixture initially lacked candidates, then used
an invalid fact-ID shape; corrected without changing schema assertions. Initial
Ruff formatting/import findings and focused typing narrowing/import/path findings
were corrected. Combining standalone tools and tests in an extra typing invocation
exposed duplicate module naming; canonical affected src/tests typing passed.
SDK mock initially demonstrated bool coercion; validating wire JSON fixed it.
First PG attempt exceeded existing 16/4 concurrency limits in the new fixture;
four synthetic owners fixed it while retaining every database constraint.
Pre-write exact-edit postcondition failures changed no bytes. No test retry,
skip, timeout change or assertion reduction was used to obtain acceptance.

Material CI, hosted deployment and final Git authority must be recorded from
actual post-push evidence in the compact status record, never inferred here.

## Remaining route and boundaries

G18M.1 -> R2 approved Neon migration preparation/approval/wiring -> R3 explicit
total/user budgets, eligible users, games/call scope and activation -> R4 real
reports/bridge/owners/download/data protection -> R5 registration/verification/
recovery mail -> R6-R8 candidate/Release/maintenance. Model selection is complete;
price applicability review, actual budgets and live-call authorization remain open.

A-I, applicable G17AH/DA, retained failures and unrun gates keep their dispositions.
Neon writes/migrations/policies/quotas=0; source/model calls=0; accounts/login/mail=0.
No cloud resource, manual deploy/restart, R2 implementation, PR, tag or Release.
Research remains fixed503 and cannot yet generate hosted reports.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
