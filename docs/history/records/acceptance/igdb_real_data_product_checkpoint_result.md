# Phase 6D-D1 — Bounded IGDB Real-Data Product Checkpoint Result

## Purpose, status, and authority

This document is the canonical repository result and closure authority for the
completed Phase 6D-D1 bounded IGDB real-data product checkpoint. It records only
safe aggregate evidence from the frozen, repository-external artifacts. It does
not change runtime, approve remediation, or authorize another live execution.

- Terminal result: **Fail**.
- Classification: **Valid Fail — quality thresholds failed**.
- Evidence label: **single-operator real-data product-proxy evidence**.
- Official authority review date: **2026-07-29**.

The prior D1 Hold and the prior C1.5 Invalid attempt remain separate historical
attempts. They are not combined with this completed result.

## Attempt, inventory, and repository baseline

| Authority item | Frozen value |
| --- | --- |
| Attempt ID | `phase6d-d1-20260729T041629346Z` |
| Inventory ID | `gmi-phase-6d-d1-ground-truth-20260728-v2` |
| Inventory SHA-256 | `8ae33c60c593a6d0b83dfa005d46b9a54b04ed3325711a9f5b50e25b3a0f3363` |
| Repository baseline | `7ec0f5c3c9926e6c922082d3ecc951cbd191aa45` |
| Checkpoint contract | `igdb_real_data_checkpoint_v1` |

The inventory remains repository-external. Its private case inputs, intended
identities, verification material, and per-case data are not reproduced here.

## Artifact identities

| Repository-external artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `gmi_phase6d_d1_ground_truth_inventory_v2.json` | 78,364 | `8ae33c60c593a6d0b83dfa005d46b9a54b04ed3325711a9f5b50e25b3a0f3363` |
| `gmi_phase6d_d1_checkpoint_result.json` | 77,672 | `7c77e1b0f2c33a40a305267a51df2f6650416cd26a18478dec9c6864aae3dfe9` |
| `gmi_phase6d_d1_projected_metrics.json` | 75,771 | `f4f82ce38dd087c7b86bd5fa19a4b89c44acf08245a6fcbefb2db15ec06710d6` |
| `gmi_phase6d_d1_operator_worksheet.json` | 3,913 | `d95017d87e6bbb3679a028245d6db498761715dd9e12a4aa3ad1a22ee4d4b7e2` |
| `gmi_phase6d_d1_cleanup_checklist.json` | 430 | `29539527bf7ade7a85594b4b9d1f5d4ca4d82d40bf1fa00d885d3c8bdf931ed3` |

The four result artifacts use, respectively,
`igdb_real_data_checkpoint_result_v1`,
`igdb_real_data_checkpoint_projected_metrics_v1`,
`igdb_real_data_checkpoint_operator_worksheet_v1`, and
`igdb_real_data_checkpoint_cleanup_v1`. Exact-byte and cross-file validation
confirmed UTF-8 without BOM, LF-only line endings, final LF, valid JSON, one
attempt ID, and the frozen inventory and repository identities.

## Evidence classification and terminal taxonomy

This is one bounded, single-operator product-proxy checkpoint. It is not
human-user validation, representative market measurement, a production
reliability study, or evidence that every IGDB use case fails.

The execution completed all 60 product operations, stayed within the frozen
call ledger, reported no protocol deviation, and completed cleanup. The result
is therefore not Hold or Invalid. Multiple frozen Fail thresholds were met, so
the terminal classification is **Valid Fail — quality thresholds failed**.

This result must not be rewritten as provider rejection, Twitch or IGDB
permission failure, Model D failure, general IGDB failure, or a final provider-
replacement decision.

## Aggregate metrics

### Case and quality results

| Metric | Result |
| --- | ---: |
| Name cases | 48 |
| Exact-ID cases | 12 |
| Operator cases | 12 |
| Total product operations | 60 |
| Name Top-1 | 22/48 |
| Name Top-3 | 26/48 |
| Name Top-5 | 26/48 |
| Exact-ID safe-terminal completion | 12/12 |
| Exact-ID correct publication | 8/12 |
| Exact-ID wrong identity publication | 0 |
| Exact-ID multi-result publication | 0 |
| Two-or-more disambiguating groups | 26/48 |
| Unexpected unknown | 23/27 (85.2%) |
| Silent unknown-to-base conversion | 7 |
| Operator final correctness | 7/12 |
| Manual identity fallback | 5/12 |
| Known Steam AppID fallback | 0/12 |
| Safe no-match | 2 |
| `identity_response_invalid` | 23 |
| Operational completion | 60/60 |
| Median latency | 7,014 ms |
| P95 nearest-rank latency | 8,509 ms |
| Missing attribution | 0 |
| Silent auto-confirm | 0 |
| Cleanup unconfirmed | 0 |
| Uncertainty latch | 0 |

### Call ledger

| Call or deviation | Count |
| --- | ---: |
| Token | 60 |
| Validate | 60 |
| Games | 60 |
| Revoke | 60 |
| Total upstream | 240 |
| Retry | 0 |
| Redirect | 0 |
| Pagination | 0 |
| Second query | 0 |
| Fallback | 0 |
| Concurrency | 0 |
| Protocol deviations | 0 |

## Cleanup and privacy audit

The backend and frontend were stopped. The temporary harness plus stdout and
stderr captures were deleted, and the repository was clean. Cleanup was fully
confirmed.

The artifacts retain no credential or token value, raw provider data, browser
identity storage, raw request, raw response, candidate object, or candidate
title. The checkpoint did not change the repository during execution.

## Fail threshold triggers

The executed D0 taxonomy yields Fail independently through each of these safe
aggregate results:

- Name Top-5 is 26/48, at or below the Fail boundary of 41/48.
- Two-group completeness is 26/48, at or below the Fail boundary of 28/48.
- Unexpected unknown is 23/27 (85.2%), above the Fail boundary of 20%.
- Operator final correctness is 7/12, at or below the Fail boundary of 8/12.
- Seven silent unknown-to-base conversions occurred; any one is a Fail.

Healthy operational completion, cleanup, attribution, confirmation, and latency
do not override those quality and taxonomy failures.

## Aggregate failure decomposition

### Atomic projection availability

`identity_response_invalid` occurred in 23/60 operations: 19/48 name operations
and 4/12 exact-ID operations. These were cleanup-confirmed safe failures, not
protocol deviations or cleanup failures.

Name operations decompose into 19 safe errors, two safe no-match outcomes, and
27 non-empty successfully projected responses. The intended identity was present
in 26 of those 27 responses. Within the 26 intended-present responses, Top-1 was
22/26 and Top-3 and Top-5 were both 26/26.

Current aggregate evidence therefore does not support treating local candidate
ranking as the primary root cause. Overall Top-5 failure is dominated by atomic
projection availability, plus two no-match outcomes and one non-empty response
without the intended identity. This does not prove that ranking is perfect,
that IGDB search is generally good, or that projection repair guarantees Pass.

### Operator availability

Seven operator cases had usable candidates, and all seven ended correct. Five
operator cases had no usable candidate path: four safe projection errors and one
safe no-match. The checkpoint metric remains a valid 7/12 Fail, but the five
incorrect tasks were availability failures rather than observed wrong selections
from usable candidate cards. Current evidence does not justify operator-UX
hardening.

### Taxonomy contract

The 23/27 unexpected-unknown result is entirely concentrated in entity-status
unknown output; entity-class unknown contributed 0/27. The evidence points to
release-status completeness or normalization, not broad entity-class unknown
output.

All seven successfully projected unknown-allowed cases were published as
main/base game. That exposes a provider-native versus product-semantic taxonomy
contract conflict and is not safely repairable through a broad string map.

### Bounded projection counterfactual

Current Name Top-5 is 26/48. Even if all 19 current name safe errors became
Top-5 successes, the maximum would be 45/48, below the Pass threshold of 46/48.
Projection compatibility hardening is necessary but insufficient: at least one
search-coverage miss would still need resolution, and taxonomy Fail conditions
would remain.

## Product decision

C1 remains shipped and technically available, but it must not be treated as the
primary game-name-first happy-path foundation. Current real-data evidence
supports only an experimental or optional bounded-helper role pending separately
approved compatibility and taxonomy remediation.

Exact IGDB ID, known Steam AppID, explicit manual selection, and Manual Intake
remain user-controlled fallback and analyst-override paths. The result changes
C1's supported product role; it does not remove the implementation.

## Remediation decision

The approved decision is **Outcome 2 — Decompose before remediation**.

| Priority | Decision area |
| --- | --- |
| P0 | Atomic projection field-path isolation |
| P0 | Name-mode non-target-candidate contamination isolation |
| P0 | Taxonomy contract decision for silent unknown-to-base conversion |
| P1 | Released-status completeness or normalization contract |
| P1 | Localized, alternative, and regional search coverage |
| Hold | Ranking changes |
| Hold | Operator UX changes |
| Hold | Broad query-field expansion |
| Hold | Second query |
| Hold | Pagination |
| Hold | Automatic fallback |
| Hold | Provider replacement |
| Hold | Provider aggregation |
| Hold | Full D1 rerun |

## Metric wording limitation

The artifact's unexpected-unknown denominator is 27 successfully projected
expected-known intended candidates. D0 wording can also be read as referring to
every frozen expected-known case. This ambiguity must be clarified prospectively
before a future checkpoint, but it does not change this Fail because the recorded
rate exceeds the Fail threshold under the executed artifact contract. No
retrospective alternative official metric is introduced here.

Other limitations include the single-operator design, one frozen case inventory,
and one bounded provider path. The later R1/R2 diagnostics isolate exactly two
compatibility paths; they do not decompose or resolve every remaining error,
search-coverage miss, or taxonomy condition.

## Post-D1 diagnostic and C1.4 remediation follow-through

R1 and R2 are repository-external diagnostic evidence, not a D1 rerun. They are
bound to the later pushed-main diagnostic baseline and retain no private case
value, raw provider response, query text, candidate ID, candidate title,
credential, or token in this public record.

| Artifact | Identity and classification |
| --- | --- |
| `gmi_phase6d_d1_1_r1_projection_diagnostic_result.json` | 5,352 bytes; SHA-256 `89c09cedda503a745aa57cc34a87fcda1a069cf22a173a7f7d4e586f3b014e23`; contract `igdb_projection_failure_path_diagnostic_v1`; attempt `phase6d-d1-1-r1-20260729T072720066Z`; overall **Hold — No diagnostic conclusion** |
| `gmi_phase6d_d1_1_r2_name_projection_diagnostic_result.json` | 4,511 bytes; SHA-256 `17add19d2760f93d0b65227bf3e5e2a161de82712fe70dcbcc8a48353b2b55a8`; contract `igdb_name_projection_failure_path_diagnostic_v1`; attempt `phase6d-d1-1-r2-20260729T081752377Z`; overall **Result A — Non-target contamination confirmed** |

R1's completed `exact-01` case-level finding is valid even though the artifact's
overall result remains Hold: exact-ID mode reproduced the intended candidate's
first failure at candidate index 0 and `$[0].release_dates` as
`array_cap_exceeded`, with 13 rows observed against 12 allowed and cleanup
confirmed before publish. Its second case did not execute, so R1 is not a complete
two-case Result A.

R2's `name-21` finding received 19 candidates and reproduced the first failure on
non-target candidate index 1 at `$[1].game_localizations[0]` as
`missing_required_key`, with one missing key, a distinct category from R1, and
cleanup confirmed before publish.

The shipped C1.4 implementation repairs only those two diagnosed compatibility
defects. It separates a 32-row raw `release_dates` receive bound from the
unchanged 12-row public projection while validating all received rows, and it
permits a strictly validated `game_localizations` reference whose optional
`name` key is absent. Present fields, empty-row rejection, candidate-set
atomicity, query, ranking, public models, schema, Model D, and the exactly
twelve-operation surface remain unchanged. C1.4 verification used only synthetic
payloads and fake transports; no credentials were accessed and no Twitch or IGDB
call was made.

At C1.4 delivery, a separately approved post-hardening live acceptance was still
required to retest only `exact-01` and `name-21`. The later D1.2 section below
records that independent acceptance. Neither C1.4 nor D1.2 changes D1's **Valid
Fail — quality thresholds failed**, restores C1 as the primary happy path, or
claims that all 23 `identity_response_invalid` outcomes, Name Top-5, taxonomy,
localized-title recall, or remaining failures are fixed. No full D1 rerun is
approved.

## Post-D1.2 two-case live acceptance follow-through

D1.2 is a separate post-hardening acceptance, not a D1 rerun. D1's 60-case
metrics, thresholds, denominators, operator worksheet, and **Valid Fail — quality
thresholds failed** remain unchanged. R1 and R2 diagnosed only the
`release_dates` receive/public-projection coupling and optional
`game_localizations.name` path; C1.4 repaired only those two compatibility
defects.

The prior D1.2 attempt `phase6d-d1-2-20260729T111213244Z` remains independent
**Invalid — Protocol breach**. Its exact-byte-verified artifact, observations,
and ledger were not reused or combined. The valid fresh attempt is
`phase6d-d1-2-fresh-20260729T115503773Z`, recorded in repository-external
`gmi_phase6d_d1_2_fresh_protocol_clean_acceptance_result.json`, 8,786 bytes,
SHA-256
`f18266f3ec35281ff9c60969eaa099155beaf4003145697e1bf44c5e60360e9a`, contract
`igdb_two_case_post_hardening_acceptance_v2`.

The fresh attempt executed `exact-01` and then `name-21`, started and completed
two product operations, and made exactly two token, two validate, two Games, and
two revoke calls: eight upstream calls total. Retry, redirect, pagination, second
query, fallback, concurrency, additional case, and protocol deviation all
remained zero.

- `exact-01` completed safely as
  `compatibility_accepted_intended_correct`, publishing exactly one intended
  correct candidate with 12 public release rows and cleanup before publication.
  This accepts the C1.4 release-date receive/projection separation against the
  original live provider shape.
- `name-21` completed safely as
  `compatibility_accepted_intended_present`, publishing five candidates with the
  intended identity present and cleanup before publication. This accepts the
  C1.4 optional localization-name handling against the original live
  non-target-candidate shape.

The output-hygiene probe and live baseline comparison passed: probe and live
stdout were empty, live stderr stayed within baseline, no harness output or
absolute repository path was visible, all four captures were deleted, and no
warning or capture content was retained. Cleanup was confirmed for every
acquired token. The sanitized artifact retains no raw provider data, private
identity, credential, token, request/response, candidate title, or candidate ID.
The acceptance made no repository or Git/GitHub write.

This closes only the two frozen C1.4 compatibility questions as **Result A — Both
compatibility corrections accepted**. It does not resolve taxonomy, status
normalization, broader search coverage, remaining failures, ranking, operator
UX, or D1, and it does not restore C1 as the primary game-name-first happy path.
No third D1.2 attempt is required or authorized. At the D1.2 closure, the next
eligible review was only a separately approved docs-only taxonomy-contract
decision for silent unknown-to-base conversion; D1.2 did not approve or implement
it.

## Phase 6D-D1.3 taxonomy-contract follow-through

D1.3 later formalized **Alternative B+ — Conservative product-semantic unknown
with explicit provider-conflict ambiguity notes** at **moderate-high** confidence.
It does not rerun or recalculate D1, change the D1 Fail, or alter D1.2's exact
two-compatibility-path Result A.

The seven frozen silent conversions show the contract conflict: provider-native
`game_type` is an input signal, while public `entity_class` is the product-
semantic claim an analyst may safely use. Provider `Main Game` or generic `Game`
therefore cannot independently establish product-facing `main/base game`. Under
the D1.3 contract and C1 query/model/confirmation boundary, there is no valid
automatic positive base path.

At D1.3 formalization, a future mapper was required to project missing, null,
generic, unrecognized, unsupported, unverified-main, provider-conflict, or
insufficient metadata to `unknown` with a distinct deterministic safe ambiguity
reason. Presence of `parent_game`, `version_parent`, or `version_title` could veto
base but could not guess a precise child class. Taxonomy ambiguity alone had to
preserve a shape-valid candidate; `unknown` is an honest successful projection
rather than an API failure.

Human confirmation remains identity-only. It may confirm a provider record while
public taxonomy stays unknown, and it must not convert unknown to base. Name and
exact-ID modes must produce the same product-facing taxonomy and ambiguity reason
for the same provider record. D1.3 did not change or approve ranking; it required
a later hardening to preserve unrelated ordering or stop for a separate ranking
decision.

The prospective silent-conversion definition, unknown-allowed outcome split,
separate entity-class and entity-status expected-known denominators, and provider-
native / product-expected / published three-layer comparison apply only to a
future separately approved checkpoint. They do not introduce a retrospective D1
metric.

D1.3 changed documentation authority only. At its publication, the mapper,
tests, query, public model and response shape, React presentation, exactly twelve
operations, schema `3c.3`, Model D, provider/analyzer/evidence, report/export,
persistence, privacy, retention, and fixed v0.8 authority remained unchanged;
D1.4 was still separately approval-gated.

## Phase 6D-D1.4 bounded taxonomy follow-through

D1.4 later implemented that projection contract prospectively. Current backend
projection publishes provider `Main Game` and generic `Game` as `unknown` with
fixed unverified notes, and publishes `Main Game` plus version/parent context as
`unknown` with the fixed conflict note. Missing, explicit-null, unrecognized, and
intentionally unsupported provider types retain distinct fixed unknown notes.
Taxonomy ambiguity remains a successful, confirmation-required candidate rather
than an API error, and no current IGDB input automatically publishes
`main/base game`.

A discarded private backend signal and exact-note frontend parity preserve the
frozen provider-native candidate ordering while React local hint revisions keep
backend ambiguity notes unchanged. Public candidate keys, query fields, API
shape, exactly twelve operations, schema `3c.3`, Model D, provider/analyzer/
evidence, report/export, persistence, privacy, retention, and fixed v0.8
authority remain unchanged. Verification used only synthetic payloads and fake
transports and made no live Twitch or IGDB call.

This hardens the class of defect represented by the seven silent conversions; it
does not alter the original seven D1 observations. The official D1 result
remains **Valid Fail — quality thresholds failed** with every original metric,
threshold, denominator, worksheet, and call ledger unchanged. The metrics were
not recalculated, D1 was not rerun, and D1.4 does not claim that D1 would now
pass.

## Phase 6D-D1.5.1 bounded technical-contract closure

D1.5.1 later closed the D1.3/D1.4 synthetic/fake-only contract as **Pass —
Taxonomy post-hardening contract accepted**. The fresh attempt
`phase6d-d1-5-1-20260730T030220709Z` used contract
`igdb_taxonomy_post_hardening_contract_checkpoint_v2` and protocol SHA-256
`a36ec8e90ada45b1b4be74f6c593bdff0c229db02b964803e588fcf484f3ef0b`.
Repository-external artifact
`gmi_phase6d_d1_5_1_taxonomy_post_hardening_contract_checkpoint_result_v2.json`
is 32,784 bytes with SHA-256
`db46b98e70d46bce4495211ba8d36eebb0993719fc4cc8eff00295bcfdf12ddc`.

Read-only reconciliation confirmed 21/21 cases passed and observed with zero
incomplete, 16/16 taxonomy projections and exact primary notes, zero silent
unknown-to-base conversion, zero provider-rank or raw-`game_type` leak, fixed
query/fields and exactly twelve operations, a 2/2/2/2 fake Model D ledger, zero
live call, credential read, repository write, or v1 reuse, and passed privacy and
cleanup.

This **bounded technical-contract closure** closes the taxonomy projection and
React local-rerank parity tracks only. It is not real IGDB quality, search-
coverage, released-status completeness, or provider-completeness acceptance. It
is not a D1 rerun or recalculation.

## Phase 6D-D1.6 released-status contract follow-through

The canonical [D1.5.1 closure and D1.6 decision](../../../contracts/sources/igdb_identity_released_status_contract_decision.md)
selects **explicit-current-status authority + conservative released-only
fallback** at **medium** confidence. Product `entity_status` is distinct from
provider strings and from `entity_class`. An exact frozen `game_status.status`
allowlist is highest priority; fuzzy, alias, similar, case-folded, or guessed
mapping is prohibited.

Only a missing or JSON-null `game_status` may be eligible for future `released`
fallback. At least one structurally valid release row must have
`status.name = Full Release`, a valid machine `date`, and a date not later than
one UTC evaluation instant frozen at resolve-operation start for the entire
candidate set. Explicit unrecognized game status remains `unknown`. `Full
Release` is the current repository contract's exact provider value, not a
permanent IGDB enum commitment.

`first_release_date`, human text, title, exact-ID hit, one result, local hints,
and human identity confirmation cannot independently infer `released`. Release
rows cannot infer any other status. The fallback requires the fixed provenance/
ambiguity note, name/exact-ID parity, an injected test clock, and no ordering or
local-rerank use.

D1.6 changed documentation authority only. At its closure no released-status
fallback, exact-allowlist enforcement, clock injection, status-ordering removal,
or related test was implemented. Future status metrics use an independent
prospective expected-known denominator and do not recalculate D1's 23/27.

## Phase 6D-D1.7 prospective runtime remediation follow-through

D1.7 subsequently implements only the bounded D1.6 runtime contract. The adapter
now enforces the exact case-sensitive status allowlist, preserves absent/null/
explicit state, retains safe explicit unrecognized status as `unknown`, and uses
an all-received-row private signal for the conservative released-only fallback.
`IdentityResolverService` freezes one injected UTC epoch instant before token
acquisition and passes it through the whole name or exact-ID projection. The
exact fallback note is emitted once only when fallback publishes `released`.
Backend and React rank keys no longer contain status; there is no ranking
expansion or unrelated ordering redesign, and the sole ordering effect is
removal of the forbidden status-derived sort-key component.

This prospective hardening is tested with synthetic/fake-only inputs, injected
clocks, and fake transports. It makes no live Twitch/IGDB call, reads no
credential, and does not use or regenerate D1 artifacts. It addresses the future
released-status runtime contract only: it does not change the D1 result, rerun or
recalculate D1, modify the worksheet or call ledger, or reinterpret the recorded
23/27 unexpected-unknown result. Search coverage, provider completeness, real
released-status completeness, and C1 primary-role restoration remain open and
separately gated. Any prospective status checkpoint must use D1.6's independent
expected-known denominator rather than a D1 denominator.

## Phase 6D-D1.8 closure and Phase 6D-D1.9 separate-track relationship

Phase 6D-D1.8 later accepted the shipped D1.7 synthetic/fake-only technical
contract as **Pass — Released-status synthetic contract accepted**. It did not
rerun this checkpoint, recalculate any metric, alter `23/27`, or supply real-
provider quality evidence. D1 remains **Valid Fail — quality thresholds failed**.

The canonical [historical D1.9 v1 protocol and closure](../../../contracts/sources/igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
records the first separately approved 16-case exact-ID-only status attempt as
**Invalid — protocol or evidence integrity breach**. Its observations remain
invalid-attempt-only.

### Phase 6D-D1.9 v2 artifact and terminal authority

The [fresh-attempt v2 protocol history](../../../contracts/sources/igdb_released_status_fresh_attempt_v2_protocol.md)
records the separate D1.9.3–D1.9.8 contract and readiness lineage. D1.9.9 then
executed one separately approved final attempt. Its immutable inventory is
`gmi_phase6d_d1_9_ground_truth_inventory_v2.json`, 65,479 bytes, SHA-256
`21a3eb8f8f017c807ed5bd17a539a4436e4b207d3a17c60d8a28443fd736a576`;
its immutable result is
`gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json`,
22,238 bytes, SHA-256
`15d7cab478e3bc32d675a9e23713eff70b67fd8f70a6fe18d9933a7b58179517`.
Both exact sidecars verify. The inventory ID is
`gmi-phase-6d-d1-9-ground-truth-v2-20260731T040636635Z`; attempt
`phase6d-d1-9-v2-20260731T040636645Z` ran from
`2026-07-31T04:06:36.645Z` through `2026-07-31T04:07:05.704Z`. Both artifacts
bind pushed `main` `0acfd13728b468b97594d1f6914f7a10b28cf5c2` and immutable
execution-protocol blob `e8916657cd557a35929994835e7d96fddd7ba015`, 75,867
bytes, SHA-256
`cffb94cbfd45817436e015fa69a76181126829b233f10c9d703439c35f37be3b`.

The frozen result self-reported **Hold — external or cleanup uncertainty prevents
a complete conclusion**, selected category `Hold`, and trigger
`provider_or_network_uncertainty`. D1.9.10 independently recomputed triggered
categories `[Invalid, Hold]`, rejected the self-reported terminal, and selected
**Invalid — protocol or evidence integrity breach**. Primary trigger is
`historical_overlap_detected`; additional supported Invalid checks are
`selection_integrity_breach`, `post_attempt_guard_failure`, and
`terminal_recomputation_mismatch`. The independent historical reconciliation
found zero new exact-ID overlap, zero new normalized-title overlap, and **at least
two selected-case historical product-family collisions**. It therefore rejected
the inventory/result assertions of zero historical overlap and a passing pre-live
guard without disclosing any private case identity or mapping.

Invalid-attempt-only execution facts are three completed operations and 13
`not_started`; token/validate/games/revoke are `3/3/3/3`, total calls `12`, and
retry/redirect/pagination/second-query/name-title fallback/automatic provider
fallback/concurrency/call-budget breach are all zero. Projected aggregates are
safe completion `3/16`, requested exact-ID correctness `2/16`, multi-result
`0/16`, released correctness `1/12`, controls correctness `0/4`, and overall
correctness `1/16`. Latency minimum/p50 nearest-rank/maximum is
`6469/7413/8397 ms`; projection paths are explicit status `1`, release-date
fallback `1`, and no published candidate `14`. `identity_response_invalid` is
`1`; every other safe-error category and artifact-reported protocol-deviation
count is zero. Cleanup reports every trusted token revoked, processes stopped,
temporary captures and raw provider content removed, repository clean, and no
cleanup uncertainty.

Those counts are observations from an Invalid attempt, not accepted provider-
quality evidence, diagnostic input, provider-completeness evidence, D1 Pass/Fail
input, or future selection authority. The inventory is an **immutable invalid-
attempt artifact** whose sidecar proves only its exact bytes; it does not establish
valid selection or historical-overlap authority. The result is an **immutable
self-reported-Hold artifact from an Invalid attempt** whose sidecar proves only
its exact bytes; independent closure rejects its terminal. The attempt is consumed;
continuation and resume are forbidden, case/result/ledger/observation reuse is
forbidden, diagnostic eligibility is not established, and no replacement attempt,
rerun, remediation, or further provider work is authorized. D1.9.11 formalizes
**Outcome 1 — Fresh-attempt v2 Invalid closure formalized and repository authority
aligned; self-reported Hold rejected; diagnostic eligibility remains not
established**.

D1.8 synthetic Pass, D1.9 v1 Invalid, and D1.9 v2 Invalid are distinct authorities.
Neither D1.9 attempt reruns D1, changes `23/27`, merges a denominator, or tests the
original name-search or ranking questions.

## Stable and approval boundaries

The original D1 closure changed no runtime. C1.4 changes only the two nested
adapter-validation boundaries described above. The local FastAPI wrapper
remains exactly twelve method/path operations, and
`POST /api/game-identities/resolve` remains the sole twelfth operation. Public
schema `3c.3`, deterministic mock default, optional OpenAI
competitor-summary-only scope, provider-independent deterministic
analyzers, and accepted evidence limited to current-run `cmp-*` / `fb-*` remain
unchanged.

Model D remains token → validate → one Games query → revoke, with one active
lookup, the uncertainty latch, no retry, no redirect, no pagination, no second
query, no automatic fallback, no identity persistence, no raw-response
retention, and no report/export or Project Records expansion. A1 remains the
sole source-acquisition request. The fixed `v0.8-evidence-to-decision` tag and
Release remain unchanged.

At the original D1 closure, this result did not approve a diagnostic or any
remediation. The later R1/R2 evidence authorized only C1.4, and the later D1.2
acceptance closed only the two exact C1.4 compatibility gates. Those authorities
approved no taxonomy change, status normalization, search-coverage change,
remaining-failure diagnostic, ranking or operator-UX change, fallback, provider
change, D1 rerun, endpoint or schema change, provider/analyzer/evidence change,
or persistence, privacy, or retention expansion. D1.4 is the later separate
taxonomy-only runtime approval, D1.5.1 is its bounded technical-contract closure,
and D1.6 is the later docs-only released-status decision. D1.7 is the separately
approved bounded implementation of that status contract; it grants no adjacent
runtime or product authority.

## Current separate track authority and approval gates

The three results remain separate:

- Original D1 remains **Valid Fail — quality thresholds failed**, including the
  unchanged `23/27` unexpected-unknown result and every original metric,
  threshold, denominator, and call-ledger value.
- D1.8 remains **Pass — Released-status synthetic contract accepted** only for
  the bounded synthetic/fake technical contract.
- The D1.9 v1 real-provider status attempt remains **Invalid — protocol or
  evidence integrity breach** because its frozen result omitted required protocol
  identity and protocol SHA-256 authority.
- The D1.9 v2 real-provider status attempt remains **Invalid — protocol or
  evidence integrity breach** because independent closure found historical
  product-family exclusion failure and rejected its self-reported Hold.

Both D1.9 attempts' observations remain invalid-attempt-only. They are not merged
into D1 and do not establish an accepted provider-quality, real-provider
completeness, or released-status result. Search coverage, localized-title,
alternative-title and regional discovery, provider completeness, ranking or
operator-UX changes beyond removal of the forbidden status key, query-field
expansion, second query, pagination, retry, automatic provider fallback, provider
replacement or aggregation, C1 primary-role restoration, and a full D1 rerun
remain separately gated. Diagnostic eligibility for v2 is not established; no
continuation, replacement attempt, remediation, rerun, or further provider work
is approved. No D1 rerun or recalculation occurred in D1.5.1, D1.6, D1.7, D1.8,
or either D1.9 attempt.

## Official-authority and legal limitation

This repository record is a product-checkpoint authority based on the exact
frozen artifacts and the official-source review already completed for the
approved execution. It is not legal advice, does not make a general provider
compliance or reliability determination, and grants no permission beyond the
bounded contracts recorded here. Any changed provider terms, schema, commercial
scope, credential model, or live-execution design requires fresh review and
separate approval.
