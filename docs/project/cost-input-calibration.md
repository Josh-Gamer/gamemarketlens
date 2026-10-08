# Versioned maximum-input cost calibration

Role: Phase6G R1/R4/R6 implementation evidence, observed October7, 2026.
Base: ec390c933622a8c77d287d983e13f32038546508.
Delivery path: codex/cost-input-ceiling, direct fast-forward main.
Production adoption is separate; handoff/ledger own actual Git and CI receipts.

## Proven bound and unchanged accounting

The former policy reserved 1,050,000 input tokens, the full context capacity.
The official [GPT-6 Luna specification](https://developers.openai.com/api/docs/models/gpt-6-luna)
was checked October7: context1,050,000, maximum input922,000 and maximum
output128,000. The successor reserves that documented maximum input without
guessing tokens from characters, omitting instructions/schema/metadata or
assuming cache hits. Complete serialized-request byte limits, disabled truncation,
default service tier, prohibited tools and stage output limits remain enforced.

The [standard pricing schedule](https://developers.openai.com/api/docs/pricing)
checked on the same date retains USD per million tokens:
short input/cache-read/cache-write/output0.10/0.01/0.125/0.50;
above272,000 input tokens0.20/0.02/0.25/0.75.
Reservation uses the maximum input rate0.25 and output0.75, including reasoning.
Actual settlement still uses the frozen named schedule and actual usage/cache
fields. Unknown usage is not zero and retains its original monetary hold.

The additive policy is r1r4-gpt6-luna-max-input-v2 with
responses-max-input-v1. Translation inherits .translation-v1; the separately
granted strategic two-stage plan uses strategic-core-gpt6-v2. Old policies,
operations, request bindings, receipts and actual settlement remain unchanged.
The default old constructor is deliberately retained for predecessor profiles;
only an explicitly adopted control selects the successor.

| Complete chain | Prior USD reserve | Calibrated USD reserve |
| --- | ---: | ---: |
| Root extraction4096 + synthesis6144 output | 0.532680 | 0.468680 |
| One language presentation, output32768 | 0.287076 | 0.255076 |
| Strategic synthesis16384 + review8192 | 0.543432 | 0.479432 |
| Root plus one language | 0.819756 | 0.723756 |
| Three roots, each with one language | 2.459268 | 2.171268 |
| Root plus strategy/review plus one language | 1.363188 | 1.203188 |

Each stage saves exactly128,000 ×250 usd_nano = USD0.032 of protective
reservation. These are provable upper bounds, not observed bills or typical
cost estimates. Existing strategic activation remains independent; the table
does not claim all paths are currently active in one public workflow.
Source/image quotas and any separately authorized paid services are independent.

A tighter request-specific bound would require verified token counting of the
complete constructed request, including instructions and strict schema. The
[official input-count endpoint](https://developers.openai.com/api/docs/guides/token-counting)
was reviewed but not called or enabled. No new dependency, model request, output
quality reduction, billing estimate extrapolation or cache assumption was used.
Public daily money/attempt parameters require the separate user decision and
acceptance retained in the active Goal; this table alone does not configure them.

## SC19 and atomic adoption boundary

Migration r1ci0050 follows r4fr0049 and admits only the exact SC18 catalog.
It requires closed, drained model admission and installs two operator-only
functions, updates six existing function definitions and advances the marker
to gml-security-v19-cost-input. It changes no table or policy data automatically.
The exact catalog SHA256 is
be4201aa6cf3f67bdf360a8ebc0105637d2d2e5354edacc84f0c753de3b24c2e.
Existing SC18 startup remains independently supported during rollout.

calibrate_model_cost_policy(uuid) accepts only the exact old root and optional
old translation policies, no active/queued/recovering work and no enabled strategy
plan. It locks both controls and atomically changes only their policies while
appending an immutable transition receipt. Spent/held amounts, platform limit,
active/max-active counts, owner membership, source grants and all historical
rows stay exact. The caller is a restricted operator login, not a supplied actor.
Application/public/unrelated/privileged login shapes are denied.

Same request UUID returns the original receipt without another change, including
concurrent same-UUID submissions. A different UUID after transition is denied.
inspect_model_cost_calibration(uuid) is read-only and returns the exact receipt
or not_committed/unknown; an uncertain client result does not authorize blind
replay. No startup migration, automatic activation or downgrade is supplied.
Future strategy grants require the exact matching v2 policy; old grants are not
rewritten or activated.

A production run requires its own approved window after material CI/deployment:
verify current recovery point and exact catalog; drain and close existing
admission under the established operator procedure; migrate using the existing
migration role; calibrate with one recorded UUID; restore the exact prior
admission state; independently read back catalog, receipt, unchanged balances
and limits. Stop on mismatch or ambiguous outcome. The schema and policy steps
are separately transactional; do not claim a whole multi-role rollout is one
transaction. No production SQL, fee settlement, service upgrade or provider call
was executed for this October7 repository slice. Production then remained SC18.
The separately approved [October8 adoption](cost-recovery-production-adoption.md)
subsequently verified SC20, calibrated root/translation policies and enabled
bounded automatic recovery while preserving old fees and holds.

## Verification and failures

Changed owners: cost policy/admission, strategic plan pairing, migration and
every restricted startup/catalog consumer. Local feedback is focused;
actual material CI owns complete applicable offline suites.

- Final390 focused regressions passed, including16 new calibration cases, all
  affected migration graphs, cost/provider controls and BFF profile consumers.
  Earlier160 focused tests also passed; these counts are not additive coverage.
- Focused strict typing passed30 source/test files. Ruff/format passed31 affected
  files; the final native-case edit needed one additional blank line and then
  passed its format recheck. No workers/retries/assertions were weakened.
- Fresh isolated PostgreSQL18.6: exact migration rollback, unchanged business
  data and original function definitions; real restricted migration; frozen
  catalog; application/auth/preauth/password/operator profile admission.
- Native policy cases: rollback both controls, two concurrent identical requests
  yielding one receipt, read-only lookup/replay, stale/zero UUID denial, wrong-role
  denial, enabled/active/strategy/mixed-policy guards, preserved265572000-unit unknown hold and
  released execution slot, unchanged historical tables and max2.
- Actual durable queue plus new root reserve/close uses468680000 units;
  old-policy dispatch/close establishes the retained unknown hold.
  New translation and strategic configuration pass; mismatched strategy versions
  fail. Full new translation/strategy paid execution was not run. Platform money
  limit still rejects an unaffordable request. Granting PUBLIC either new function
  makes exact catalog admission fail; rollback restores admission.
- Native first attempt failed because its fixture omitted the required queue.
  The second failed because a test SQL literal was parsed as a bind parameter.
  Both fixture faults were corrected without altering production guards; the
  third native run passed. Initial typing missed two existing test fixture
  modules; including those exact dependencies fixed the selection.
- One log redirection targeted a missing artifact directory before Python
  started; it is NOT PASSED. Pre-execution JavaScript/PowerShell syntax and
  missing-path reads made no repository changes. Initial format/import findings
  were fixed by exact edits; original failures remain in external task evidence.
- No fresh UI layout, real200%, formal trilingual PDF or native download was
  required by this backend-only policy slice. Those gates are NOT RERUN,
  not passed. Full local suites are NOT RERUN - CI-owned.

External task artifacts: cost-input-ceiling/pytest-final.log,
typing.log, typing-second.log, catalog-first/catalog.json,
native-first.log, native-second.log, native-third.log,
native-third/catalog.json and native-third/acceptance.json.
They contain synthetic verification metadata; no production credentials or
private report inputs are committed. Task PostgreSQL artifacts are retained.

## Documentation and remaining Goal

This primary record, architecture's stable policy boundary, docs index and
compact handoff/ledger describe the change. The earlier artwork record and
runtime baseline receive the separately dated gmltest3 readback correction;
this does not refresh old production schema/balance observations.
AGENTS, root README, compatibility architecture/positioning/walkthrough,
reports/sources guide, sample classification and report workflow were reviewed
without changes: no public signup, report shape, source support, PDF contract,
account deletion/recovery or Release responsibility changes.

Original gmltest3's saved-report readback is now evidenced in the
[artwork record](library-artwork-scheduling.md). Earlier paid generation and
later corrected readback are distinct checkpoints, not a new paid concurrency
run or sustained/FIFO proof. Finite automatic unknown-cost disposition,
public daily parameters, full fairness/capacity acceptance, stable loading/footer,
admin center and unified-report A–D remain open. E retains separate authority.
