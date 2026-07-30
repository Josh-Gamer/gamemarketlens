# Phase 6D-D1.8 Closure and Phase 6D-D1.9 Bounded Real-Provider Released-Status Prospective Checkpoint Protocol

## 1. Purpose, status, outcome, and confidence

This document is the canonical repository authority for the Phase 6D-D1.8
released-status synthetic-contract checkpoint closure and the prospective Phase
6D-D1.9 real-provider released-status checkpoint protocol. It records D1.8's
historical v1 Invalid attempt, the fresh v2 Pass, the boundary that Pass closes,
and the separately gated next action.

Phase 6D-D1.8 terminal result:

> **Pass — Released-status synthetic contract accepted**

D1.8 closure confidence is **high**. D1.9 protocol confidence is
**moderate-high**. Neither confidence statement is confidence in future provider
completeness, real-search quality, or C1 primary-role fitness.

At D1.8/D1.9 protocol formalization, D1.9 was protocol-formalized but execution-
unapproved. That earlier documentation slice performed no checkpoint execution,
credential access, live provider call, or runtime change. The later separately
approved D1.9 attempt and current closure authority are recorded in Sections 27
through 29 below without rewriting that historical fact.

## 2. Repository and Release authority

The documentation slice began from pushed `main` commit
`67acaf7281f2ea4f082ca37ad306662575327684`, whose sole parent is the accepted
D1.7 implementation commit `c4cd94fadfc43982b8a1c248bd5904529bbf1689`.
The D1.7 commit is the non-merge child of
`f16bc1e760fb2bfe93c4820da34583a062319252`, has tree
`b5e9d9bad6afc32987315238468f25385a674fff`, and contains the accepted 16-file,
984-insertion, 101-deletion runtime hardening.

The fixed v0.8 tag is unchanged: tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This slice creates no tag, Release,
PR, or remote feature branch and does not change fixed-release authority.

At formalization, the prospective contract required any future D1.9 execution to
freeze the exact then-current pushed `main` after that documentation delivery and
its compact status correction. The D1.7 commit was eligible ancestry, not
permission to accept a subsequently moved baseline.

## 3. Historical D1 and track relationship

The original Phase 6D-D1 real-data checkpoint remains:

> **Valid Fail — quality thresholds failed**

Its unexpected-unknown result remains `23/27`; its metrics, thresholds, and
denominators are unchanged. D1.2 remains **Result A — Both compatibility
corrections accepted**. D1.5.1 remains **Pass — Taxonomy post-hardening contract
accepted**. C1 remains an experimental or optional bounded helper and is not
restored as the primary game-name-first happy path.

D1.8 does not rerun or recalculate D1. It closes a later synthetic/fake-only
technical-contract track for the shipped D1.7 status semantics. D1.9 would be a
new prospective, status-specific, exact-ID-only real-provider checkpoint with a
new denominator; it is not a D1 rerun and does not reopen compatibility or
taxonomy.

## 4. D1.8 v1 artifact authority

The repository-external historical artifact
`gmi_phase6d_d1_8_released_status_contract_checkpoint_result_v1.json` is 64,190
bytes with SHA-256
`96382d3dbc02c1ef7481a647b8f9d6f49a851a95a867111f2cd1a6f42c80a316`.
Its attempt identity is `phase6d-d1-8-20260730T081013933Z`, its contract is
`igdb_released_status_synthetic_contract_checkpoint_v1`, and its protocol
SHA-256 is
`2af652cd97a485c35d7e1ea5395cdfbeab3a6c6e55ae2e24855f1d3dd51e8578`.

Its terminal result is:

> **Invalid — protocol or evidence integrity breach**

The invalid attempt collected 230 Python tests, with 161 passing and 69 failing
because of the guard/runner. Vitest did not run; the first case did not start;
`0/51` cases were observed and 51 were incomplete. Its fake call ledger was
`0/0/0/0`, with zero live calls, credential access, environment mutation, or
repository writes. It is neither a D1.7 runtime failure nor a Valid Fail, and it
is not the D1.8 contract result.

## 5. D1.8 v2 artifact authority

The fresh repository-external artifact
`gmi_phase6d_d1_8_released_status_contract_checkpoint_result_v2.json` is 72,996
bytes with SHA-256
`791530c45b71ae3935e25fdd44e30da105ab52531890aa9896636ef971eebec3`.
Its attempt identity is `phase6d-d1-8-fresh-20260730T085223776Z`, its preparation
identity is `phase6d-d1-8-v2-preparation-20260730T084332523Z`, and its contract is
`igdb_released_status_synthetic_contract_checkpoint_v2`. The frozen protocol is
17,709 bytes with SHA-256
`a3dc57d5d2a862296d7d7e76113f1107b2578e2b4e5e52201a02b3dfefe2b920`;
the guard SHA-256 is
`8c5aff30736eda1e05d2aa18731fce22d6a3a527869c7f5d22868e5f36203a9d`.

Its terminal result is:

> **Pass — Released-status synthetic contract accepted**

The fresh attempt passed Python self-test `17/17`, Node self-test `13/13`, Python
`230/230`, and Vitest 2 files, 7 suites, and 34 tests. It observed all `51/51`
cases with group denominators `18/18`, `17/17`, `5/5`, `2/2`, `4/4`, and `5/5`;
projection denominators `14/14`, `14/14`, `7/7`, and `16/16`; 32 fake calls as
`8/8/8/8`; and 84 Python loopback observations (`76 + 8`). Forbidden network,
live-provider, credential, environment-mutation, and repository-write counts
were all zero. Repository equality, privacy, and cleanup passed.

## 6. Read-only artifact reconciliation

Both artifact byte streams and SHA-256 sidecars were read and independently
reconciled without executing either checkpoint. Each JSON file parsed, used
UTF-8 without BOM, contained LF-only line endings and a final LF, and matched
its sidecar and the identities, denominators, ledgers, terminal result, privacy,
cleanup, and repository-equality fields summarized above.

The reconciliation made no artifact write, test/harness/protocol execution,
expected-result change, case or denominator change, D1 rerun, credential read,
or live Twitch/IGDB call. Repository, refs, worktrees, remote `main`, and fixed
tag authority were checked read-only.

## 7. Non-blocking execution audit notes

Two execution-history facts are preserved without reclassifying the fresh v2
result:

1. The first sandboxed attempt to write the v2 result was denied before any bytes
   were written. A later permitted serialization produced the sole retained v2
   result. No test, harness, protocol, expected result, denominator, case, or
   ledger was rerun or changed.
2. After the permitted serialization and cleanup, an in-process repository-object
   comparison raised a non-reproducing exception. It is not described as a
   passing comparison. A separate terminal read-only recheck independently found
   all artifact bytes, sidecars, repository objects, refs, worktrees, remote
   authority, and fixed tag aligned, without rerunning the checkpoint.

These are non-blocking audit notes, not omitted facts and not provider-quality
evidence.

## 8. D1.8 closure classification

D1.8 is a **bounded synthetic/fake-only technical-contract closure**. It closes
only:

- exact case-sensitive status mapping;
- absent/null-only released fallback;
- explicit-unrecognized status remaining unknown;
- malformed status fail-closed behavior;
- validation of every received release row;
- rows 13–32 fallback and failure behavior;
- 33-row receive-cap failure;
- one service-owned frozen UTC instant;
- name/exact-ID clock parity;
- exact fallback-note text and ordering;
- removal of status-derived Python backend ordering;
- removal of status-derived React local reranking;
- 48-case Python/React ordering parity; and
- exact one-query, twelve-operation, Model D, and public-boundary invariants.

## 9. D1.8 non-claims

D1.8 does not establish real IGDB status completeness, provider completeness,
name-search coverage, localized/alternative/regional discovery, ranking quality,
operator UX, latency reliability, human-user validation, product-market fit, D1
Pass, full D1 rerun eligibility, or C1 primary-role fitness.

It does not change query, fields, endpoint, operation count, provider, analyzer,
accepted evidence, public schema `3c.3`, report/export, persistence, privacy,
retention, or fixed v0.8 authority.

## 10. D1.9 exact product question

Sections 10 through 25 preserve the attempt-bound prospective protocol exactly
as formalized during D1.8/D1.9. Their future tense and execution-unapproved
language describe that historical formalization point; Sections 27 through 29
state the later attempt and current closure authority.

> Across a new, independently selected exact-ID-only real-provider sample, does the shipped D1.7 status projection correctly publish released and selected non-released product statuses often enough, without unsafe over-inference or lifecycle violations, to close the real-provider released-status track as a bounded checkpoint?

This question intentionally isolates status projection. It does not test name
search recall, Top-1/Top-3/Top-5 ranking, localized or alternative-title
discovery, same-name ambiguity, provider catalogue coverage, operator
candidate-card burden, primary happy-path fitness, or general C1 quality.

## 11. D1.9 evidence classification

D1.9 has exactly these classifications:

```text
checkpoint-execution-only
real-provider
exact-ID-only
released-status-specific
credential-controlled
repository-write-free
single-operator
projected-metrics-only
no-runtime-change
no-D1-rerun
```

Its exact evidence label is:

> **single-operator real-provider released-status product-proxy evidence**

At formalization, execution remained unapproved and required a new web authority
review, separate explicit user approval, the exact current pushed-main baseline,
configured user-controlled credentials, a frozen external ground-truth
inventory, and no official-authority contradiction.

## 12. Official static source review

Official static documentation was reviewed on **2026-07-30**. No Twitch OAuth
endpoint, IGDB API, credential, provider console, application registration, or
live product operation was used.

The [IGDB API documentation](https://api-docs.igdb.com/) continues to describe
Twitch application credentials, backend POST requests, the published four-
requests-per-second limit and open-request ceiling, and distinct Games, Game
Status, and Release Date objects. Its attribution, storage, and non-commercial
FAQ guidance does not materially contradict formalizing this narrower protocol.

The official Twitch documentation continues to require protected application
credentials and tokens and documents [application registration](https://dev.twitch.tv/docs/authentication/register-app/),
[client-credentials token acquisition](https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/#client-credentials-grant-flow),
[token validation](https://dev.twitch.tv/docs/authentication/validate-tokens/),
and [token revocation](https://dev.twitch.tv/docs/authentication/revoke-tokens/).
The [Twitch Developer Agreement](https://legal.twitch.com/en/legal/developer-agreement/)
continues to impose credential, security, data-use, storage, and approval
conditions that the future authority review must re-evaluate for the user's
actual application and use.

No material change was found in authentication, validation, revocation, request
method, rate limits, relevant fields, attribution, storage, credential
protection, or the proposed local single-user non-commercial
portfolio/evaluation framing that prevents protocol formalization. This is not
legal advice, does not authorize execution, and does not shift responsibility
for provider terms or application approval away from the user.

## 13. Ground-truth inventory contract

Before its first credential check or live call, a future execution must create
and freeze these repository-external files:

```text
gmi_phase6d_d1_9_ground_truth_inventory_v1.json
gmi_phase6d_d1_9_ground_truth_inventory_v1.json.sha256
```

The contract identity is
`igdb_released_status_real_provider_checkpoint_v1`. The inventory contains
exactly 16 unique exact-ID cases: `R01`–`R12` expected `released`, `C01` expected
`Early Access`, `C02` expected `beta`, `C03` expected `cancelled`, and `C04`
expected `delisted`.

Each record contains `case_id`, family, exact IGDB ID, expected product status,
`expected-known: true`, identity-source kind and URL, status-ground-truth source
kind and URL, ground-truth review date, bounded rationale, and
`prior-live-checkpoint overlap: false`. Exact titles, IDs, URLs, and rationales
remain external and must not enter repository documentation or a safe aggregate
result.

The exact ID must come from an independently auditable public identity reference.
Expected status must be independent of the live IGDB response and supported by
at least one first-party developer, publisher, official product, official
platform/store, or official cancellation/delisting/status source. The response
may never set or revise the expected status.

All 16 intended IDs must have zero exact-ID overlap with D1, R1, R2, D1.2, or any
earlier live compatibility/status diagnostic. Earlier outcomes may not influence
selection. Unverifiable independence blocks attempt creation; overlap discovered
after creation makes the result Invalid. No case may be replaced after the first
live call.

## 14. Prospective case design

The 12 expected-released cases use exactly six families, two cases each:

- established standard full release;
- established multi-platform full release;
- recent full release within 18 months of inventory freeze;
- Early Access-to-1.0 transition;
- staggered or regional full release; and
- edition, remaster, or re-release.

For an Early Access-to-1.0 case, first-party evidence must establish exit from
Early Access before the freeze. All 16 cases use distinct intended IGDB IDs and
distinct product/title families; two editions, sequels, or records from one
franchise may not fill a quota. Missing trustworthy pre-call evidence for any
family or control blocks the attempt.

Before credential status is checked, all 16 records must be complete, unique,
and overlap-checked. The inventory is then serialized as UTF-8 without BOM,
LF-only, with final LF; its bytes are frozen; SHA-256 and sidecar are written;
and the inventory is closed to edits. Only then may the attempt be created. Any
post-freeze case, ID, source, family, expected-status, or rationale change makes
the attempt Invalid.

## 15. Runtime and repository freeze

D1.9 must use one exact future pushed-main authority and the current production
`POST /api/game-identities/resolve` exact-ID behavior through the existing
`IdentityResolverService`, `IgdbIdentityAdapter`, dedicated Twitch/IGDB
transport, Model D lifecycle, safe API envelope, no-store behavior,
one-active-operation guard, uncertainty latch, exact query and `IGDB_FIELDS`,
candidate cap, and error mapping.

No browser or React interaction is required. The checkpoint may not change code,
tests, configuration, timeouts, response caps, query, fields, ranking, endpoint,
API operation count, credential contract, provider, adapter, public enum,
candidate keys, persistence, retention, reports/exports, evidence, or schema
`3c.3`. It is exact-ID backend product-path evidence, not an operator UX check.
Any authority mismatch or repository mutation is Invalid.

## 16. Credential governance

Credentials may be used only after separate explicit approval. The future run
requires one dedicated user-owned and user-controlled Twitch application for
local, single-user, non-commercial portfolio/evaluation use. Backend-only
`GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET` are configured by the user
outside chat and outside the repository.

Codex may confirm only configured/nonblank status. Values must never be printed,
copied, logged, hashed, retained, placed in UI, command output, artifacts,
screenshots, Git objects, or reports, and `.env` contents must not be read. The
user must never be asked to paste credentials into chat. Application creation,
rotation, revocation, and provider-console work remain user actions under
separate authorization.

Credentials unavailable before attempt creation produce:

> **Preparation blocked — no D1.9 attempt created**

Credentials becoming unavailable or uncertain after creation produce Hold.

## 17. Call budget and pacing

Exactly 16 sequential exact-ID product operations are allowed. Each operation
permits at most one token call, one validation call, one IGDB Games query, and
one revoke call: four upstream calls. The checkpoint maximum is 16 token, 16
validate, 16 Games, and 16 revoke calls, or 64 upstream calls total.

One backend process performs one active operation at a time with at least one
second between operation start times. Concurrency, retry, redirect, pagination,
a second query, automatic provider fallback, restart after uncertainty, and
title/name fallback are forbidden. Exact-ID mode returns at most one candidate.
The run stops on the first authentication or cleanup uncertainty latch and makes
no extra source, analysis, or browser request. Adapter-owned released-status
projection fallback is product semantics, not provider fallback.

## 18. Allowed projected metrics

The future result may retain only these projected per-case audit fields:

```text
case_id
expected product status
operation-completed boolean
safe terminal category
candidate count
requested-ID-correct boolean
exact-ID-multi-result boolean
published product status
expected-status-correct boolean
status projection path
fallback-note-present boolean
fallback-note-count
generic-unknown-note-present boolean
attribution-present boolean
explicit-confirmation-required boolean
cleanup-confirmed-before-publish boolean
uncertainty-latch boolean
elapsed milliseconds
safe error category
protocol-deviation boolean
```

Allowed projection paths are `explicit-recognized`, `released-fallback`,
`explicit-unrecognized-unknown`, `absent-or-null-without-qualifying-release`, and
`safe-error`.

## 19. Prohibited retention

The checkpoint must not retain titles; actual, candidate, or requested IGDB IDs;
candidate titles; aliases/localizations; developer or publisher text; raw
responses; raw requests or queries; headers; token, validate, or revoke bodies;
source-page bodies; arbitrary provider prose; complete candidate objects;
credentials or tokens; browser HARs; screenshots containing provider data; full
stdout/stderr; stack traces containing provider data; or absolute repository or
user-profile paths.

No raw provider data, credential, token, temporary harness, unexpected cache, or
unapproved persistence may enter the repository or final report.

## 20. Result artifact contract

A future approved execution may retain only these repository-external pairs:

```text
gmi_phase6d_d1_9_ground_truth_inventory_v1.json
gmi_phase6d_d1_9_ground_truth_inventory_v1.json.sha256

gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v1.json
gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v1.json.sha256
```

The result artifact contains at least artifact schema, attempt identity,
execution classification, repository authority, inventory identity and SHA-256,
protocol identity and SHA-256, case denominator, projected case results,
aggregate metrics, call ledger, credential audit, privacy audit,
repository-write audit, cleanup audit, terminal result, non-claims, and next
gated action.

Only a separately approved docs-only closure may later commit safe aggregate
authority. No title, IGDB ID, source URL, or private per-case rationale may be
committed.

## 21. Metric definitions and denominators

All 16 frozen cases remain in every applicable denominator; failed or held cases
may not be removed. Required metrics are:

- operational completion `X/16`;
- exact-ID requested-ID correctness `X/16`;
- exact-ID multi-result `X/16`;
- expected released correctly published `X/12`;
- non-released controls correctly published `X/4`;
- overall expected-status correctness `X/16`;
- explicit-recognized, released-fallback, unknown, and safe-error path counts;
- fallback-note exact-once count;
- false released on controls and wrong concrete status counts;
- missing attribution, cleanup gap, uncertainty-latch, and protocol-deviation
  counts; and
- median and p95 latency.

Latency is descriptive, not a Pass threshold. Expected-status correctness is
against the pre-frozen independent inventory, never a provider-native label
observed after execution.

## 22. Pass / Valid Fail / Hold / Invalid taxonomy

Only these terminal results are allowed, with precedence Invalid → Hold → Valid
Fail → Pass. There is no Mixed result.

### Pass

> **Pass — Bounded real-provider released-status checkpoint accepted**

Pass requires zero protocol deviations, credential/token leaks, raw-provider
retention, repository writes, retries, redirects, pagination, second queries,
automatic provider fallbacks, call-budget breaches, missing attribution,
unconfirmed cleanup, uncertainty latches, false released controls, and wrong
concrete statuses. All `16/16` operations safely complete; requested ID is
correct `16/16`; multi-result is `0/16`; released correctness is at least
`11/12`; controls are `4/4`; overall is at least `15/16`; every fallback result
has the exact fallback note once; and no successful fallback has a generic
missing/unrecognized note.

At most one expected-released case may remain safely `unknown`; it may not be a
wrong concrete status, safe error, wrong ID, false released control, cleanup
gap, or protocol breach. Pass closes only the bounded real-provider status track
for this sample and authority and does not restore C1 as primary.

### Valid Fail

> **Valid Fail — real-provider released-status thresholds failed**

A complete, safety-clean, auditable run is Valid Fail if released correctness is
`10/12` or lower; any control is incorrect; overall correctness is `14/16` or
lower; any control is falsely released; any concrete status, exact ID, or
multi-result is wrong; structurally valid provider responses repeatedly produce
status-specific safe errors; fallback-note semantics fail; or any Pass threshold
is missed after all 16 cases complete. This result applies only to the status
track and never recalculates D1.

### Hold

> **Hold — no complete real-provider status conclusion**

Hold applies when a complete provider-quality conclusion is prevented by
credentials becoming unavailable after attempt creation, a material official-
documentation change, provider outage or rate limiting, application suspension
or revocation, token issuance uncertainty, revoke/cleanup uncertainty, an
uncertainty latch, unsatisfied attribution, unavailable or contradictory
inventory authority, an external blocker leaving fewer than 16 complete cases,
or requirements expanding into hosted, commercial, background-session, or
broader-storage behavior. The same attempt may not resume after a process
restart.

### Invalid

> **Invalid — protocol or evidence integrity breach**

Invalid applies to a missing pre-call inventory freeze, hash mismatch,
post-freeze edit, result-influenced selection, prior-checkpoint ID overlap,
runtime-authority mismatch, runtime/test/config or repository mutation, retry,
redirect, pagination, second query, provider fallback, budget breach, unapproved
endpoint/provider/source call, credential/token/raw-response retention,
denominator alteration, removal of failed or held cases, unauditable metrics,
artifact/protocol mismatch, or any live call before explicit D1.9 approval. It
produces no provider-quality conclusion; a new attempt requires new approval.

## 23. Stop conditions

A future approved run stops immediately at the first authentication or cleanup
uncertainty, credential/token leak, raw-response retention, repository or
runtime/config change, call-budget breach, retry/redirect/pagination/second
query, inventory mismatch, provider-authority contradiction, unexpected
persistence, or unapproved source or analysis handoff.

A stop must preserve the terminal precedence above and must not repair,
substitute, remove, or silently rerun a failed case.

## 24. Cleanup contract

Cleanup must stop checkpoint/backend processes; remove temporary harnesses,
logs, and caches; delete unexpected raw payloads; preserve only approved external
artifacts; confirm the repository is clean; confirm that no `.env` or credential
file entered Git; reconcile actual call totals; confirm cleanup-before-publish
and latch state; retain no screenshots or raw provider content; and leave all
provider-console credential actions to the user.

Cleanup uncertainty is Hold unless a protocol-integrity breach independently
requires Invalid. Cleanup may not be used to erase or rewrite the audit outcome.

## 25. Approved and unapproved boundary

Approved by this docs-only slice are D1.8 artifact reconciliation, D1.8 synthetic
technical-contract closure, this D1.9 prospective protocol, and eligibility to
request a later authority review and explicit execution approval.

Not approved are D1.9 execution; credentials or provider-console access; Twitch
or IGDB live calls; creation of the inventory, attempt, harness, or result;
runtime, test, configuration, endpoint, query, field, schema, provider, adapter,
analyzer, evidence, persistence, privacy, retention, report/export, or UI
changes; D1 rerun or recalculation; automatic fallback; a second provider;
search/ranking remediation; C1 primary-role restoration; PR, remote feature
branch, tag, or Release work.

## 26. Historical exact next gated action at formalization

At D1.8/D1.9 protocol formalization, the exact next action was:

> Phase 6D-D1.9 — Bounded Real-Provider Released-Status Prospective Checkpoint Execution is now eligible for a new read-only web authority review and separate explicit user approval.

That sentence granted eligibility only, and no D1.9 execution occurred in that
earlier docs-only slice. The later attempt was separately approved; Sections 27
through 29 now govern its closure and the current next gate.

## 27. Later D1.9 attempt and current Invalid closure

The later separately approved D1.9 repository-external attempt executed as
`phase6d-d1-9-20260730T165605304Z`. Its two frozen read-only artifact authorities
are:

- inventory `gmi_phase6d_d1_9_ground_truth_inventory_v1.json`: 17,619 bytes,
  SHA-256 `9b6a0b5987baabbe803d4c9300c6d96751abecd887a0da015f33fe0c66659465`,
  schema `igdb_released_status_real_provider_checkpoint_inventory_v1`, contract
  `igdb_released_status_real_provider_checkpoint_v1`, and inventory identity
  `gmi-phase-6d-d1-9-ground-truth-20260731-v1`; and
- result `gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v1.json`:
  20,420 bytes, SHA-256
  `549a3e7d5235e2bcf932c23840d001b03ff26f14f9c4e13f39f4fed580ce04f1`,
  schema and result contract identity
  `igdb_released_status_real_provider_checkpoint_result_v1`.

Both byte streams are valid UTF-8 without BOM, LF-only, final-LF JSON. Their
canonical filenames, contracts, attempt/inventory identities, and cross-artifact
basename, byte-count, SHA-256, and contract references match. They remain
repository-external and unmodified.

The attempt-bound canonical protocol is Git blob
`818e3144522e62f9a3e6fd61f45b7e27563a188c`. Its exact raw blob stream is 25,253
bytes with SHA-256
`ba2962e559e2591102806fcbb727992db88f7fedeafc5ce5849c57575e81c604`.
GitHub's blob identity and the local raw Git object matched. The canonical
protocol requires the result artifact to carry protocol identity and protocol
SHA-256, and it classifies artifact/protocol mismatch as Invalid.

The frozen result self-reports **Valid Fail — real-provider released-status
thresholds failed**, `terminal_precedence_used` as `Valid Fail`, and zero
self-reported protocol deviations. That self-report is not final closure
authority. The result contains only the canonical protocol path and the 40-hex
Git blob SHA under repository authority; it contains no independent protocol-
authority block, protocol identity, protocol SHA-256, or protocol byte count. A
40-hex Git blob identifier does not satisfy the separate 64-hex SHA-256
requirement, and neither the result contract identity nor the inventory/checkpoint
contract identity substitutes for the missing protocol-authority contract.

With canonical precedence Invalid → Hold → Valid Fail → Pass, artifact/protocol
mismatch takes priority. Current terminal closure is:

> **Invalid — protocol or evidence integrity breach**

The primary trigger is the frozen result artifact's omission of the protocol
identity and protocol SHA-256 required by the canonical result contract. The
artifact is not rewritten or retroactively repaired.

## 28. Independent recomputation and invalid-attempt observations

Independent recomputation from the frozen inventory confirmed 16 unique cases,
16 unique exact IDs, and 16 distinct product/title families: 12 expected-released
cases in six two-case families plus the four expected-known Early Access, beta,
cancelled, and delisted controls. All 16 expected-known flags are true and all 16
prior-overlap flags are false. Historical authority is complete at five of five
artifacts and 48 historical intended IDs, with zero prospective overlap.

Independent per-case recomputation from `projected_cases` produced these safe
aggregates:

```text
safe completion: 16/16
requested exact-ID correctness: 16/16
multi-result: 0/16
expected released correctness: 6/12
controls correct: 4/4
overall expected-status correctness: 10/16

explicit-recognized: 4
released-fallback: 6
explicit-unrecognized-unknown: 0
absent-or-null-without-qualifying-release: 6
safe-error: 0

fallback note exact-once: 6
false released controls: 0
wrong concrete statuses: 0
safe errors: 0
missing attribution: 0
cleanup gaps: 0
uncertainty latches: 0
self-reported protocol deviations: 0
median latency: 8613 ms
nearest-rank p95 latency: 9511 ms
```

All six expected-released misses published `unknown` through
`absent-or-null-without-qualifying-release`, with no safe error or wrong concrete
status. Each of the six successful released fallbacks carried the exact fallback
note once and no generic unknown note. The independently reconciled call ledger
is 16 token, 16 validate, 16 Games, and 16 revoke calls, 64 total, with zero
retry, redirect, pagination, second query, name/title fallback, automatic
provider fallback, concurrency, or budget breach. Cleanup completed for all 16
operations with zero uncertainty latch.

> These observations are not an accepted D1.9 provider-quality result.

They are retained only as invalid-attempt observations. They do not close the
real-provider released-status track, approve remediation, establish real IGDB or
provider completeness, or recalculate D1.

A separate secondary prospective evidence-strength concern also remains: one
beta control relied on an older first-party beta-state authority plus the
absence of a later first-party 1.0-exit statement. Its freeze-date-current
affirmative first-party status proof was weaker than the other controls. This is
not promoted to a second primary Invalid trigger.

Read-only reconciliation disclosed no private case value. The artifacts report
zero credential/token leak, raw-provider retention, repository write, cleanup
gap, or uncertainty latch; no artifact was copied into the repository or
rewritten. D1 remains **Valid Fail — quality thresholds failed**, including
`23/27` unexpected unknown and all original metrics, thresholds, denominators,
and call-ledger values. D1.2 remains Result A, D1.5.1 remains the taxonomy-
contract Pass, D1.8 remains only the synthetic-contract Pass, and C1 remains an
experimental or optional bounded helper with no primary-role restoration.

## 29. Historical prospective protocol-authority clarification

D1.9.1 established that any separately approved fresh attempt must freeze an
independent result block:

```text
protocol_authority:
  canonical_path
  git_blob_sha
  byte_count
  sha256
  contract_identity
```

`canonical_path` is the attempt-bound protocol path; `git_blob_sha` is its exact
attempt-bound Git blob; `byte_count` and `sha256` cover the exact Git blob byte
stream; and `contract_identity` is the frozen protocol/checkpoint contract
identity. This block is separate from both the result artifact contract identity
and the inventory contract identity. It must be frozen before any live call and
remain immutable after freeze. Missing or mismatched authority remains Invalid.
This historical clarification does not repair the frozen D1.9 v1 result, change a
denominator, family, threshold, or terminal taxonomy, or authorize a fresh
attempt.

Any fresh control ground truth must use freeze-date-current, affirmative, first-
party, exact-product current-status authority. An older status statement plus no
later exit statement found is not sufficient as the sole current-control proof.

D1.9.1 changed documentation authority only. It performed no live provider call,
credential access, artifact write, runtime/test/configuration change,
remediation, D1 rerun, or fresh D1.9 attempt.

## 30. Post-v1 decision inputs and active v2 pointer

A separately approved read-only Phase 6D-D1.9.2 review selected **Outcome 3 —
Protocol correction required** at high confidence. That review remains an
external decision input, not a repository runtime milestone or provider result.
D1.9.3 then created the separate [active fresh-attempt v2
protocol](igdb_released_status_fresh_attempt_v2_protocol.md).
The later D1.9.4 read-only review selected **Outcome 2 — Protocol correction
required**. D1.9.5 closed the identified deterministic-selection, closed
inventory/result schema, four-fixture pre-live guard, terminal-trigger, exact
next-action, and serialization gaps, but temporarily placed the configured/
nonblank credential check after attempt creation. D1.9.6 selected **Outcome 2 —
Protocol correction required** for that sole lifecycle blocker. D1.9.7 restores
the credential gate to the pre-attempt boundary; a failed gate creates no attempt
or result and consumes no one-final-attempt authority. D1.9.5's selection/schema/
guard work remains unchanged. Execution readiness remains unassessed.

This file remains the immutable historical D1.8 closure, D1.9 v1 protocol, D1.9
v1 Invalid closure, and D1.9.1 authority. The v1 namespace, artifacts, attempt,
cases, terminal classification, and call ledger remain historical and may not be
reused by v2. D1.9.7 authorizes no v2 inventory, candidate pool, credential check,
attempt, live call, result, sidecar, harness, or execution prompt.

> Conduct a separately approved Phase 6D-D1.9.8 Fresh-Attempt v2 Execution Readiness Re-review against the restored pushed-main lifecycle authority.
