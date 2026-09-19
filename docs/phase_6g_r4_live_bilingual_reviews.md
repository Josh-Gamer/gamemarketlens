# Phase 6G — R4: Bounded Live Bilingual Steam Reviews Direct and Hosted Browser-Send Acceptance

2026-09-18 UTC. This record preserves the actual outcome of one author-approved
production slice over owner A and two exact games, plus the author's later narrow
approval to diagnose and correct the Hades publication failure and retry Hades
once. It does not create another source family, change the G17AH 34-row authority,
or authorize a future production run.

The Witcher 3: Wild Hunt completed the hosted Chrome `feedback_browser` path.
The first Hades direct operation completed source and model work but failed the
publication-validation boundary. Investigation found that synthesis constrained
fact IDs only by syntax, not by exact membership in that operation's candidate
inventory. The bounded correction made the provider response schema operation-
specific; a single authorized Hades retry then saved and verified the direct
`feedback` report.

The first Witcher pairing expired before the user pressed Send. The author
explicitly authorized one replacement pairing and pressed Send once. The first
Hades failure and the later correction/retry remain visible rather than being
rewritten as an uninterrupted pass.

Product code changed only for the separately approved Hades correction. Final
production research mode is `closed`; global admission and A eligibility are
false; held, active and unknown cost counts are zero.

## Authority and production baseline

Fresh native Git authority before the live operation resolved pushed `main` to
`22717b631130f547ff91b18fb80a15ab53a10767`, tree
`03cf60b7a28f8c2892c50e7d76e337ee7597f1f4`, sole parent
`77e27248bda2986e1489551f5f84535c0b8cbb4f`. `FETCH_HEAD`, local `main`,
`origin/main` and direct remote `main` agreed; ahead/behind was 0/0 and the
assigned and main worktrees were clean. No Git operation or lock was in progress.

The production correction is material `150e1cde526bc6b644b6c8755dcc0751a6f5962e`,
tree `921acbdef83cbc925276d52efaa46645dcf356d9`. Test-contract alignment is
`1f1a3db4a4a3bc523a987bdeb070c7727981706f`. The first material CI
[35366718888](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35366718888)
failed because three integration tests still asserted the former static response-
model identity. This was retained as a real failure. The bounded test correction
changed no product behavior. Final material CI
[35368044648](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35368044648),
job 105675144164, passed on exact `1f1a3db` in 6m15s.

The live phases used Render service `srv-daj0dkm7bikc73aac6g0`, schema
`r4ad0015`, model `gpt-5.6-luna`, OpenAI SDK 2.54.0, policy
`r3-hades-igdb-luna-2026-09-15-v1` and settlement policy
`openai-direct-luna-standard-2026-09-14`. No model, SDK, policy, price
calculation or fallback changed.

Owner A was active. Owner B remained disabled and was not restored or used. The
initial safe state was research closed, global disabled, A ineligible and
held/active/unknown all zero. Global and A each had spent **10,006,630 usd_nano**.
One shared authorized increment of **2,140,000,000 usd_nano** made both cumulative
caps exactly **2,150,006,630 usd_nano**. These were parallel controls over one
allowance, not two allowances. Spent was not reset and `max_active` remained 1.

## Exact user-directed report deletion

Before any source or model request, the normal protected owner-scoped product
path verified and deleted exactly these two active owner-A reports, separately:

| Report | Verified identity/family | Result |
| --- | --- | --- |
| `report-20e565687637` | Hades, IGDB-only | user-deleted under the existing lifecycle contract |
| `report-194c5761fc2c` | Hades, Wikidata-only | user-deleted under the existing lifecycle contract |

No direct SQL deletion or lifecycle rewrite was used. Existing tombstone, audit
and billing semantics remain; local downloads and independent backups were not
deleted. Separate read-back after both actions ended at exactly 3/5 active roots:

- `report-5535f7c1f7df` — combined Hades;
- `report-b168612ef89f` — Store direct Hades;
- `report-5dee1e54b2fb` — Store browser Witcher.

No other report was deleted, retired, modified or evicted.

## Phase A — Witcher hosted browser Reviews

The Phase A window was `2026-09-18T15:05:49Z` through
`2026-09-18T15:45:49Z`, mode `steam_feedback_selected`, families `feedback` and
`feedback_browser`. Deployment `dep-daml6ntbedkc73c6b7mg` reached Live. Startup
boot `9ff20c579461489e9a3ffce5ba559279` at
`2026-09-18T15:09:24.963696Z` reported the exact mode, policy, end and SDK.

The ordinary product flow selected **The Witcher 3: Wild Hunt**, IGDB **1942**,
Steam AppID **292030**, canonical Store title
**The Witcher 3: Wild Hunt - Complete Edition**, current research revision **4**.
Product and Store names were not treated as interchangeable.

The first ordinary direct attempt returned the real application classification
`source_age_gate_required`. A fresh `player_feedback` pairing was prepared, but
it expired before the author pressed Send. That attempt failed. After the author
explicitly approved one retry, the expired pairing was cancelled, one additional
ordinary direct attempt independently returned the same genuine classification,
and one fresh replacement pairing was created. There was one Send total.

The accepted extension candidate used the selected **GMI portfolio hosted**
destination and only `https://gmi-portfolio.onrender.com/*` for that action. It
had no `<all_urls>`, persistent Steam host permission, Cookie/account import or
storage export, and used capability `player_feedback`. The author pressed
**Send current Steam page to GMI** once on the visible AppID 292030 page. The
accepted capsule used `webextension_active_tab`; the browser Store leg caused
zero server Store GETs and retained no raw capsule.

| Field | Actual result |
| --- | --- |
| Report | `report-dc91b20c3512` |
| Generated / saved | `2026-09-18T15:20:39.955201Z` / `2026-09-18T15:20:40.171440Z` |
| Family | `igdb_steam_store_player_feedback_browser_page` |
| Operation | `research_report_igdb_steam_store_player_feedback_browser_page_run` |
| Research revision / generation | 4 / initial root generation 0 |
| Sources | 6: exact IGDB, user-supplied Store page and four Reviews strata |
| Reviews | English positive/negative and Simplified-Chinese positive/negative; 4 projected items each, 16 total |
| Model | extraction + synthesis, online `gpt-5.6-luna`, `provider_call_count=2`, prompt v6 |
| Evidence graph | 23 facts, 28 claims, 12 sections, 28 audit rows; 8 available, 4 `not_collected`, 0 other statuses |
| Spend | **6,859,350 usd_nano = USD 0.00685935** |

The report was reopened exactly once. Each protected original interface was
read exactly once and matched saved metadata:

| Original | UTF-8 bytes | SHA-256 |
| --- | ---: | --- |
| Markdown | 37,231 | `ef3cdf9e13a5bece9a580d2535beec79fcec77776a3d403e154b778b1ac2e0cb` |
| JSON | 93,922 | `05c7196127a8fafa82794e9cbe67afa464987cc2264892767052abc0b275dcf9` |

Metadata/lineage version 2, owner, family, initial generation and source links
were consistent. Claim-to-fact-to-source paths kept IGDB, Store copy and Reviews
provenance distinct. The report retained fixed-sample and non-representative
limitations, made no nationality/market inference and exposed no raw review or
author-identity fields. No browser Blob, Windows Save As or local report file was
created.

Phase A then closed. Deployment `dep-damlessri2ms73dqo62g` reached Live; boot
`129381a71ec9468eb8946541276d5b5c` at
`2026-09-18T15:25:10.206045Z` reported `closed`, null policy/end and SDK 2.54.0.
Read-back showed four active reports, spent **16,865,980**, held/active/unknown
zero, global disabled and A ineligible.

## Phase B — first Hades direct attempt and failure

The first Hades window was `2026-09-18T15:28:17Z` through
`2026-09-18T16:08:17Z`, mode `steam_feedback_selected`, family `feedback`.
Deployment `dep-damli5ek1f9s739gt0j0` reached Live; boot
`24a6f3b57ce148ecbc332a25d937abe5` at
`2026-09-18T15:32:24.622399Z` reported the exact window, policy and SDK.

The ordinary product flow cleared the Witcher binding, searched **Hades** once,
selected **Hades**, IGDB **113112**, and bound Steam AppID **1145360**, title
**Hades**. Generate was invoked once. One Store request, the four ordered Reviews
request hooks and one extraction plus one synthesis request were recorded.

| Stage | Input | Cached input | Cache-write input | Output | Reasoning | Spend |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Extraction | 8,502 | 3,836 | 4,663 | 2,825 | 1,147 | 4,633,070 usd_nano |
| Synthesis | 2,560 | 0 | 2,557 | 533 | 465 | 1,279,450 usd_nano |

Both model stages settled, for **5,912,520 usd_nano**. The product returned
`REPORT_RESULT_UNAVAILABLE`; publication validation rejected the generated
result and no report was saved. The original failed response was not retained
and is unavailable for this verification. The request used `store=false`; that
setting does not establish zero retention in every provider system.

## Bounded diagnosis and correction

The provider's static `ReportFactSelectionPlan` schema required fact IDs to match
the repository's syntactic ID pattern, but it did not constrain the model to the
exact candidate IDs supplied by the current operation. A syntactically valid but
out-of-inventory ID could settle at the provider and fail at publication
validation. Attribution of this particular failure is an inference from the
verified code defect and failure boundary, not a verbatim recovery of an
erroneous ID from the unavailable original response.

The correction in
`backend/src/game_market_intel/research_reports/providers/openai_provider.py`
builds an operation-specific Pydantic response type whose fact IDs are a
`Literal` union of the exact current candidate inventory and whose maximum
selection is bounded by `min(5, candidate_count)`. It converts the validated
dynamic response back to the existing static domain plan. The new unit
regression rejects the synthetic `fact-ffffffffffff` (not a recovered live value);
three integration files were aligned to
the dynamic subclass and the earlier invalid-stage boundary.

Affected Ruff, strict mypy and 71 selected integration tests passed locally; a
related combined selection passed 324 tests. One default temporary-directory
permission failure after 104 tests was excluded as an environment incident; the
unchanged workspace-basetemp rerun passed. The correction did not change model,
prompt, pricing, source, retry, cost, publication or evidence semantics.

The corrected commit auto-deployed closed as `dep-dammdajncjis73dppukg`.
Startup `2026-09-18T16:30:18.348398Z`, boot
`028ad1baec004ce9a4eec2a837348aa0`, reported `closed`.

## Phase B retry — successful Hades direct Reviews

The author explicitly approved one Hades retry after the correction. The retry
window was `2026-09-18T16:32:06Z` through `2026-09-18T17:12:06Z`, with the same
mode, family, model, policy, owner, `max_active=1` and cumulative cap. Deployment
`dep-dammfnqjnfac73b867g0` reached Live on exact `1f1a3db`; boot
`3c874c494b9a48328479dbb912cc7144` at
`2026-09-18T16:35:13.898019Z` reported the exact configuration.

Fresh preflight showed spent **22,778,500**, held/active/unknown zero and four
active roots. The ordinary product flow searched Hades once, checked the strong
unified match IGDB 113112 / Wikidata Q59756366, selected it, verified bound Steam
AppID 1145360 and invoked Generate exactly once. No browser fallback, child,
second retry or third game followed.

| Field | Actual result |
| --- | --- |
| Report | `report-f9a32bce6da6` |
| Generated / saved | `2026-09-18T16:58:54.122618Z` / `2026-09-18T16:58:54.363271Z` |
| Family | `igdb_steam_store_player_feedback` |
| Operation | `research_report_igdb_steam_store_player_feedback_run` |
| Generation / metadata / lineage | initial root 0 / version 2 / version 2 |
| Sources | 6: exact IGDB, direct Store and four Reviews strata |
| Reviews | English positive 4, English negative 4, Simplified-Chinese positive 2, Simplified-Chinese negative 4 |
| Model | extraction + synthesis, online `gpt-5.6-luna`, `provider_call_count=2` |
| Sections | 8 available, 4 `not_collected`; no insufficient/source-unavailable/conflict sections |
| Spend | **6,267,050 usd_nano = USD 0.00626705** |

The report was reopened exactly once. Each protected original interface was read
exactly once through the authenticated same-origin product session:

| Original | HTTP/content type | UTF-8 bytes | SHA-256 |
| --- | --- | ---: | --- |
| Markdown | 200 / `text/markdown; charset=utf-8` | 36,233 | `8190abbafcec6bbf60162a34adbed3055f840b5f16982259b0109ae19de30d83` |
| JSON | 200 / `application/json` | 91,864 | `12bce4cd3abaa6495249efea751f2d61bc26b6b47f6f18edd3e672f42e237959` |

No local download was created. The report carried
`REVIEW_FACT_TRUST_FILTERING`: some model facts were excluded by deterministic
trust validation, and only surviving facts were published.

## Requests, cost and content evidence

Six model calls settled across the complete slice: two Witcher, two first-attempt
Hades and two retry Hades. Incremental spend was
**19,038,920 usd_nano = USD 0.01903892**. Final spent rose from 10,006,630 to
**29,045,550 usd_nano**, far below the single shared cumulative cap. No refund,
reset or second allowance was used.

Independently evidenced business actions were: one Witcher search/binding; two
genuine Witcher direct age-gate classifications because of the approved pairing
retry; one accepted hosted Send; one initial Hades search/binding/generation; and
one post-correction Hades search/binding/generation. Hooks and cost settlement are
reported as attempts or settlements, not automatically relabelled as every
remote response arrival. Failed attempts remain included.

The Witcher report supplied four projected reviews in each of four strata. The
Hades report supplied 14 projected reviews across all four strata. Hades retained
English-positive evidence about engaging/absorbing play, English-negative evidence
about repetitive progression and limited variety, and Simplified-Chinese negative
evidence about repetitive runs and difficulty understanding upgrade combinations.
Cross-language synthesis praised presentation/action while retaining repetition
concerns. Both reports state that the bounded samples are not representative;
language is not nationality, region or market; exact-text deduplication has limits;
and trust filtering can remove candidate facts.

One earlier terminal paste was corrupted and ended in a local Python
`SyntaxError`; it opened no gate and dispatched no source or model request. One
private operator helper revision queried an owner-inaccessible table and another
needed the existing verify-full CA/channel-binding settings; neither changed the
ledger. The corrected task-owned helper opened and closed the exact cost gates,
and all helper files were removed before delivery.

## Final closure and custody

The final operator read-back at `2026-09-18T17:03:33.117786Z` showed global
`enabled=false`, A `eligible=false`, global and A spent **29,045,550**, held 0,
active 0, unknown 0, `max_active=1` and unchanged cumulative cap. Active history
was exactly 5/5:

- `report-f9a32bce6da6` — new Hades direct Reviews root;
- `report-dc91b20c3512` — new Witcher browser Reviews root;
- `report-5dee1e54b2fb` — prior Store browser Witcher;
- `report-b168612ef89f` — prior Store direct Hades;
- `report-5535f7c1f7df` — prior combined Hades.

Final Render closure deployment `dep-dammuhqd0e5s7382htf0` succeeded and reached
Live on exact `1f1a3db`. Startup boot `75648a4f3fdc4eab89310d694a4fc8c4`
at `2026-09-18T17:06:53.634565Z` reported `closed`, null policy/end and SDK
2.54.0, followed by application startup complete. No research action followed.

The three retained old reports keep their existing deadline
`2026-09-22T16:29:28.551199Z`. Existing backup branches and local original copies
retain their own independent deadlines and were not touched. The new Witcher and
Hades Reviews roots and necessary private safe receipts are retained through
`2026-09-25T16:00:00Z`. There is no TTL, reminder or automatic deletion; cost
ledgers and audit records are not assigned that report deadline.

## Acceptance boundary

**PASSED:**

- exact owner-scoped deletion of the two authorized reports and 3/5 capacity
  read-back;
- exact Witcher identity/binding, genuine GMI age gate, one replacement pairing,
  one explicit hosted Send, bilingual four-strata root, reopen and originals;
- diagnosis and correction of the Hades exact-candidate schema boundary;
- one authorized Hades retry, bilingual four-strata direct root, reopen and
  protected original byte/hash checks;
- all six model settlements, final cost closure and final Render `closed` startup;
- local affected verification and final GitHub material CI.

**PARTIAL:**

- content quality remains bounded to two exact games and small, nonrepresentative
  English/Simplified-Chinese samples;
- request accounting where privacy-safe hooks prove attempts but not every remote
  arrival or a complete whole-slice transport total.

**FAILED (retained):**

- the first Witcher pairing expired before Send;
- the first Hades direct result failed publication validation after source/model
  settlement and saved no report;
- the first material CI failed on stale static-model integration assertions before
  the bounded test correction.

**NOT RUN / NOT ACCEPTED:**

- children/regeneration, third game, second Send, Hades browser fallback or a
  second Hades retry;
- native Save As/filesystem download, Edge or Chrome Web Store packaging;
- representative player sentiment, general Steam access/reuse or commercial
  redistribution permission;
- public signup/mail, real owner export, scoped full deletion, new providers,
  human R6 candidate, R7 Release or R8 support.

The next candidate is a separate review of the 5/5 capacity hard guard and
user-directed report deletion UX. It is not authorized or started here. The
seven continuing workstreams, OpenCritic/IsThereAnyDeal/Gamalytic branch,
G17AH sole 34-row authority and G17AG **OMITTED BY USER — NOT PASSED** remain.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
