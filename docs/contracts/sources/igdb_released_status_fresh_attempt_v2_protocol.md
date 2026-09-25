# Phase 6D-D1.9.7 — Credential Gate and One-Final-Attempt Lifecycle Authority Restoration

## 1. Outcome, confidence, and scope

Phase outcome:

> **Outcome 1 — Credential gate and one-final-attempt lifecycle authority restored; execution remains unapproved**

```text
Lifecycle-contract confidence:
high

Credential-governance confidence:
high

Execution readiness:
not assessed

Real-provider completeness:
not established
```

This document is the sole active contract for any future Phase 6D-D1.9 fresh-attempt v2 consideration. It is documentation and artifact authority only. It creates no inventory, candidate pool, case selection, credential check, attempt, result, sidecar, execution prompt, pre-live harness, live provider call, runtime change, test change, configuration change, remediation, or D1 rerun. Credential values and configured/nonblank status were not checked.

A separately approved read-only Phase 6D-D1.9.2 review selected **Outcome 3 — Protocol correction required** at high confidence. Phase 6D-D1.9.3 then formalized the separate active v2 namespace, seven distinct identities, seven-artifact and 64-ID historical authority, mandatory new-v2 sidecars, exact protocol authority, the zero-call guard requirement, and the configured/nonblank credential check before attempt creation. It did not approve execution. Phase 6D-D1.9.4 later selected **Outcome 2 — Protocol correction required** for selection and pre-live contract gaps while judging the then-current attempt lifecycle and credential governance satisfied.

Phase 6D-D1.9.5 correctly closed deterministic selection, ten-pool order, 3/2 pool minimums, selection seed and candidate digest, digest/integer-ID ordering, global exact-ID/title/product-family uniqueness, fixed v2 slots, closed inventory/result schemas, four synthetic guard fixtures, terminal precedence and strings, per-terminal next actions, serialization/publication, sidecars, thresholds, call budget, privacy, official-source, repository, seven-artifact, 64-ID exclusion, and product-learning authority. It temporarily moved the configured/nonblank credential check after attempt-ID creation, beyond that slice's approved selection/schema/guard correction scope.

The later read-only Phase 6D-D1.9.6 re-review selected **Outcome 2 — Protocol correction required**. Its only material blocker was that lifecycle ordering. Missing or blank local credentials are a pre-attempt readiness blocker, not provider or authentication uncertainty, and must not consume the one-final-attempt identity. Phase 6D-D1.9.7 restores only the original credential-before-attempt boundary and its direct terminal/publication relationships. It does not redesign or reopen the valid D1.9.5 contracts listed above, assess execution readiness, or approve inventory, candidate research, credentials, provider access, an attempt, a result, a harness, or execution-prompt preparation.

## 2. Historical authority and active-protocol separation

The canonical historical [D1.8 closure, D1.9 v1 protocol, D1.9 v1 Invalid closure, and D1.9.1 authority](igdb_released_status_checkpoint_closure_and_real_provider_protocol.md) remain immutable historical authority. Sections 10–25 of that document remain the attempt-bound v1 protocol. They are not the active v2 contract and are not repaired, overwritten, or repurposed here.

D1.9 v1 remains:

> **Invalid — protocol or evidence integrity breach**

Its observations remain invalid-attempt-only and establish no accepted real-provider released-status or provider-quality conclusion. The frozen v1 inventory, result, cases, attempt ID, terminal classification, and call ledger must never be reused by v2.

## 3. Official-source review

Official static sources were reviewed on **2026-07-31** without OAuth, IGDB, credential, provider-console, or live product calls:

- [IGDB API documentation](https://api-docs.igdb.com/), including setup, authentication, requests, request limits, Games, Game Status, Release Date, attribution, storage, and non-commercial guidance;
- [Twitch application registration](https://dev.twitch.tv/docs/authentication/register-app/);
- [Twitch client-credentials flow](https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/#client-credentials-grant-flow);
- [Twitch token validation](https://dev.twitch.tv/docs/authentication/validate-tokens/);
- [Twitch token revocation](https://dev.twitch.tv/docs/authentication/revoke-tokens/); and
- [Twitch Developer Services Agreement](https://legal.twitch.com/en/legal/developer-agreement/).

No material contradiction was found for documenting this local, single-user, non-commercial portfolio/evaluation protocol. IGDB still documents Twitch application credentials, backend POST requests, four requests per second, up to eight open requests, and separate Games, Game Status, and Release Date objects. Current storage and attribution guidance does not widen this protocol's no-retention boundary. Twitch continues to require protected application secrets and documents application registration, client credentials, validation, revocation, and developer responsibility.

This review is not legal advice and does not authorize execution. The user remains responsible for application eligibility, registration truthfulness, provider terms, credential security, and any required provider approval at the time of a future separately approved execution-readiness review.

## 4. Historical artifact authority and reconciliation

The following seven repository-external historical inputs are read-only authority:

| Canonical filename | Exact bytes | SHA-256 |
| --- | ---: | --- |
| `gmi_phase6d_d1_ground_truth_inventory_v2.json` | 78,364 | `8ae33c60c593a6d0b83dfa005d46b9a54b04ed3325711a9f5b50e25b3a0f3363` |
| `gmi_phase6d_d1_1_r1_projection_diagnostic_result.json` | 5,352 | `89c09cedda503a745aa57cc34a87fcda1a069cf22a173a7f7d4e586f3b014e23` |
| `gmi_phase6d_d1_1_r2_name_projection_diagnostic_result.json` | 4,511 | `17add19d2760f93d0b65227bf3e5e2a161de82712fe70dcbcc8a48353b2b55a8` |
| `gmi_phase6d_d1_2_two_case_post_hardening_acceptance_result.json` | 6,729 | `36ba718a0bccf1955a8e6281ab0d339034cf12c77ff403d42a8f93e3be577f65` |
| `gmi_phase6d_d1_2_fresh_protocol_clean_acceptance_result.json` | 8,786 | `f18266f3ec35281ff9c60969eaa099155beaf4003145697e1bf44c5e60360e9a` |
| `gmi_phase6d_d1_9_ground_truth_inventory_v1.json` | 17,619 | `9b6a0b5987baabbe803d4c9300c6d96751abecd887a0da015f33fe0c66659465` |
| `gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v1.json` | 20,420 | `549a3e7d5235e2bcf932c23840d001b03ff26f14f9c4e13f39f4fed580ce04f1` |

Canonical identity is established by exact bytes, SHA-256, UTF-8 without BOM, LF-only form with final LF, JSON contracts, canonical filename, attempt/inventory identity, and cross-artifact references. Upload suffixes such as `(1)` or `(2)` are ignored.

The verified private reconciliation is:

```text
Historical artifacts expected: 7
Historical artifacts verified: 7
Earlier D1/R1/R2/D1.2 unique intended IDs: 48
Invalid D1.9 v1 intended IDs: 16
Combined historical intended-ID count: 64
Duplicate count: 0
```

The IDs, titles, URLs, rationales, mappings, and rejected candidate pools remain private and repository-external. If exact-byte or cross-artifact reconciliation cannot prove exactly 64 unique historical intended IDs, the result is:

> **Historical overlap authority incomplete — no v2 execution eligibility**

## 5. Historical-sidecar and new-sidecar policy

For historical inputs only, separately supplied `.sha256` sidecars are preferred but not mandatory. Exact bytes may be accepted without a sidecar only when byte count, SHA-256, JSON identity, and cross-artifact authority match frozen repository authority. Upload suffixes are ignored. No replacement sidecar may be created, and no historical source file may be renamed, normalized, reserialized, or rewritten.

For every new v2 inventory or result, a `.sha256` sidecar is mandatory. It must be created immediately after the corresponding JSON exact bytes are frozen and must contain exactly:

```text
<64 lowercase hexadecimal SHA-256><two ASCII spaces><canonical filename><LF>
```

The sidecar must match the exact JSON bytes. Missing, malformed, or mismatched sidecars block attempt creation if discovered before creation and make a created attempt **Invalid — protocol or evidence integrity breach**. Post-freeze regeneration or replacement is forbidden.

## 6. Exact and distinct v2 identities

The active execution protocol contract is:

```text
igdb_released_status_real_provider_fresh_attempt_protocol_v2
```

The inventory artifact schema is:

```text
igdb_released_status_real_provider_checkpoint_inventory_v2
```

The inventory/checkpoint contract identity is:

```text
igdb_released_status_real_provider_checkpoint_v2
```

The result artifact schema is:

```text
igdb_released_status_real_provider_checkpoint_result_v2
```

The result artifact contract identity is:

```text
igdb_released_status_real_provider_checkpoint_result_contract_v2
```

The historical-overlap authority contract is:

```text
igdb_released_status_historical_overlap_authority_v2
```

The pre-live guard contract identity is:

```text
igdb_released_status_pre_live_result_contract_guard_v2
```

These identities are distinct and may not substitute for one another. In particular, neither the result artifact contract identity nor the inventory/checkpoint contract identity substitutes for the active protocol contract identity.

## 7. v2 artifact namespace

Only these future repository-external v2 files are permitted:

```text
gmi_phase6d_d1_9_ground_truth_inventory_v2.json
gmi_phase6d_d1_9_ground_truth_inventory_v2.json.sha256

gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json
gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json.sha256
```

The historical v1 files are immutable:

```text
gmi_phase6d_d1_9_ground_truth_inventory_v1.json
gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v1.json
```

A future v2 execution must not overwrite, append to, rename, or derive sidecar authority from v1; reuse the v1 inventory, case set, attempt ID, terminal classification, or call ledger; or continue any v1 artifact or process. D1.9.7 creates none of the v2 files.

## 8. One-final-attempt governance

Exactly one fresh v2 attempt may be considered for the unchanged D1.7 runtime. One-final-attempt governance begins only when a fresh v2 attempt ID is created after the configured/nonblank credential gate passes. A created attempt must state:

```text
new_attempt: true
continuation_of_prior_hold: false
continuation_of_invalid_v1: false
```

The attempt ID must match exactly:

```text
^phase6d-d1-9-v2-[0-9]{8}T[0-9]{9}Z$
```

The attempt-ID timestamp and `created_at_utc` are generated at the same transition, only after the guard, every preceding pre-attempt authority gate, and the configured/nonblank credential gate pass. No case, artifact, ledger, selection, result, process, or terminal classification continues from v1. No provider call occurs before attempt creation.

Authority mismatch, historical-artifact mismatch, pool insufficiency, selection-integrity preparation failure, inventory or inventory-sidecar failure, pre-live guard failure, missing or blank credentials, occupied v2 namespace, or repository/environment readiness blocking before attempt creation does not consume the final attempt. Each such event ends preparation with **Preparation blocked — no v2 attempt created**.

After attempt creation, token acquisition uncertainty, token validation uncertainty, provider or network uncertainty, revoke or cleanup uncertainty, a protocol/evidence-integrity breach, or a complete quality result can produce terminal authority. There is no automatic restart, replacement attempt, third attempt, or rerun after Pass, Valid Fail, Hold, or Invalid. Any later attempt requires new explicit user approval and a new read-only authority review.

No case may be replaced after inventory freeze. Denominator repair, silent resampling, result-influenced selection, execution designed to obtain a preferred threshold outcome, and treating any preparation command as attempt consumption are forbidden. D1.9.7 restores only this lifecycle relationship and does not approve an attempt.

## 9. Fixed sample, pool order, and slot namespace

The fixed sample remains 16 cases: 12 expected released and four controls. Pool order, required slots, minimum qualified pool size, case IDs, and global slot ordinals are exactly:

| Pool order | `pool_key` | Expected status | Required slots | Minimum qualified | Case IDs | Global ordinals |
| ---: | --- | --- | ---: | ---: | --- | --- |
| 1 | `established_standard_full_release` | `released` | 2 | 3 | `V2-R01`, `V2-R02` | 1, 2 |
| 2 | `established_multiplatform_full_release` | `released` | 2 | 3 | `V2-R03`, `V2-R04` | 3, 4 |
| 3 | `recent_full_release_within_18_months` | `released` | 2 | 3 | `V2-R05`, `V2-R06` | 5, 6 |
| 4 | `early_access_to_1_0_transition` | `released` | 2 | 3 | `V2-R07`, `V2-R08` | 7, 8 |
| 5 | `staggered_or_regional_full_release` | `released` | 2 | 3 | `V2-R09`, `V2-R10` | 9, 10 |
| 6 | `edition_remaster_or_rerelease` | `released` | 2 | 3 | `V2-R11`, `V2-R12` | 11, 12 |
| 7 | `early_access_control` | `Early Access` | 1 | 2 | `V2-C01` | 13 |
| 8 | `beta_control` | `beta` | 1 | 2 | `V2-C02` | 14 |
| 9 | `cancelled_control` | `cancelled` | 1 | 2 | `V2-C03` | 15 |
| 10 | `delisted_control` | `delisted` | 1 | 2 | `V2-C04` | 16 |

The case namespace is v2-only. No v1 case identity is permitted. If any released-family pool has fewer than three qualified candidates or any control pool has fewer than two, the only outcome is:

> **Preparation blocked — no v2 inventory frozen and no attempt created**

The minimum may not be reduced; another pool may not lend a candidate; families may not be merged; controls may not be substituted; and no execution prompt may define an exception.

All 16 selected cases must have globally distinct exact IGDB IDs, exact normalized titles, and canonical product-family keys; have zero overlap with all 64 historical intended IDs; and have no historical title or product-family overlap. Only safe counts, hashes, audit completion, and zero-overlap booleans may enter repository or safe result reporting. Candidate titles, IDs, mappings, sources, rationales, disqualified records, and pools remain private and repository-external.

## 10. Deterministic provider-blind selection authority

The sole selection identity is:

```text
igdb_released_status_provider_blind_sha256_pool_selection_v2
```

No future prompt or operator may define another method or use manual preference.

### 10.1 Qualification completion before hashing

Research and qualification use zero Twitch/IGDB API calls. Before any selection digest is calculated, all ten pools must have completed research and every discovered lead must be adjudicated. Reaching the minimum is not a reason to stop research. Expected IGDB outcome, v1 observation, likely-pass intuition, search rank, or source-strength scoring may not remove a qualified candidate. Prior provider outcomes may be used only to exclude historical cases.

Qualification requires provider-response-independent exact identity, public numeric IGDB-ID binding, exact-product first-party status evidence, freeze-date currentness, 64-ID exclusion, same-title exclusion, same-product-family exclusion, and the status-specific ground-truth rules in Section 11. Every qualified candidate enters the private inventory pool authority. Every disqualified lead enters the private closed disqualification record or an exact safe count/reason authority; none may disappear silently. Qualified and disqualified pools exist only in the private repository-external inventory, never in repository docs or the safe result.

### 10.2 Exact seed and candidate digest

Construct the UTF-8 selection seed with exact LF characters and no other bytes:

```text
selection_seed_material =
    protocol_authority.sha256
    + "\n"
    + repository_authority.main_sha
    + "\n"
    + "igdb_released_status_provider_blind_sha256_pool_selection_v2"
    + "\n"
```

For each qualified candidate construct:

```text
candidate_digest_material =
    selection_seed_material
    + pool_key
    + "\n"
    + decimal_exact_igdb_id_without_leading_zero
    + "\n"
```

`selection_digest` is `lowercase_hex_sha256(UTF-8(candidate_digest_material))`. Title, normalized title, provider result, candidate order, discovery order, search rank, source-strength score, and manual preference are forbidden digest inputs. `selection_seed_material_sha256` is the 64-lowercase-hex SHA-256 of the exact UTF-8 `selection_seed_material` and is retained in `selection_contract`.

### 10.3 Pool ordering and tie-break

Within each pool, qualified candidates are ordered by `selection_digest` ascending in lowercase ASCII hexadecimal order, then by `exact_igdb_id` ascending as an integer. No other tie-breaker is permitted. A duplicate exact ID or SHA-256 collision that prevents unique ordering produces only:

> **Preparation blocked — deterministic selection authority failed**

### 10.4 Global selection

Process pools strictly in the Section 9 order. Within each pool, walk the ordered qualified candidates and select the first candidate that does not reuse an exact IGDB ID, exact normalized title, or canonical product-family key selected earlier and does not overlap a historical exact ID, normalized title, or product family. Continue until the pool fills its exact slot count. Map selected candidates to that pool’s case IDs and global slot ordinals in order of selection.

A candidate skipped by a global uniqueness constraint remains qualified, unselected, and auditable. If uniqueness skips leave any pool unable to fill its slots, the only outcome is:

> **Preparation blocked — deterministic sample cannot be completed**

The selection method, uniqueness rules, or minimums may not change, and no likely-passing replacement research may begin to repair the outcome.

### 10.5 Text and family normalization

Exact normalized-title comparison is:

```text
Unicode NFKC
→ trim leading and trailing Unicode whitespace
→ collapse each run of Unicode whitespace to one ASCII space
→ Unicode casefold
```

`product_family_key` is a canonical private key frozen during qualification and independently reviewed before digest computation. Apply the same normalization pipeline to that key. It exists only for semantic family exclusion; it is not provider taxonomy, scoring, ranking, or public output. The source `product_family` label and normalized `product_family_key` both remain private.

D1.9.5 creates no candidate pool, performs no research, and selects no case.

## 11. Status-specific ground-truth rules

Every case requires exact-product identity, a numeric IGDB ID from independent public authority, at least one first-party status source accessible and reviewed at inventory freeze, an exact review date, a bounded rationale, and no dependence on future IGDB API output.

Released cases require affirmative first-party evidence that the exact product or edition fully released before freeze. An Early Access-to-1.0 case requires explicit first-party 1.0/full-release exit before freeze. An edition, remaster, or rerelease requires exact record and exact product-edition binding, not only base-game release evidence. A staggered or regional case requires exact scope and proof of a qualifying full release before freeze.

The Early Access control requires a freeze-date-current affirmative first-party statement that the exact product remains in Early Access. A historical Early Access launch announcement alone is insufficient when current status is unclear. A future 1.0 date after freeze may support but may not replace current affirmative Early Access evidence.

The beta control requires a freeze-date-current affirmative first-party statement that the exact product remains in beta. An older beta statement plus no later 1.0-exit statement found is insufficient. Historical beta launch material, an optional test branch, closed-beta history, or patch notes without current beta status are also insufficient.

The cancelled control requires an explicit first-party cancellation statement tied to the exact product. The freeze review must check for an affirmative first-party revival, resumption, or release that supersedes cancellation. Delay, indefinite delay, hiatus, or silence are insufficient.

The delisted control requires an official first-party delisting or withdrawal statement tied to the exact product, store or platform, relevant region, and effective date. The freeze review must check for relisting or scope reversal. A missing store page, temporary outage, regional unavailability, or search absence alone is insufficient.

Contradictory, stale, inaccessible, non-first-party-only, or product-mismatched status evidence blocks selection. Control-currentness is status-specific and must be rechecked at inventory freeze. Provider output never sets or revises expected ground truth. If any control lacks current affirmative authority under these rules:

> **Preparation blocked — no v2 attempt created**

No control may be weakened or substituted after the first live call.

## 12. Closed v2 inventory contract

Future inventory filename:

```text
gmi_phase6d_d1_9_ground_truth_inventory_v2.json
```

Every object defined in Sections 12–23 is closed. Keys are required, ordered exactly as listed, and use strict JSON types without coercion. Unknown keys, missing required keys, implicit defaults, duplicate object keys, `NaN`, positive or negative `Infinity`, and a JSON number outside its stated integer range are forbidden. `null` is forbidden unless a field explicitly permits it. Strings are UTF-8 and must contain neither an unpaired surrogate nor any C0/C1 control character. Arrays preserve their protocol-defined order. Every block has `additional keys: forbidden`.

### 12.1 Inventory top level

The exact top-level keys and types are:

| Key | JSON type | Contract |
| --- | --- | --- |
| `artifact_kind` | string | fixed `ground_truth_inventory` |
| `artifact_schema` | string | fixed `igdb_released_status_real_provider_checkpoint_inventory_v2` |
| `artifact_version` | integer | fixed `2` |
| `canonical_filename` | string | fixed `gmi_phase6d_d1_9_ground_truth_inventory_v2.json` |
| `contract_identity` | string | fixed `igdb_released_status_real_provider_checkpoint_v2` |
| `inventory_id` | string | matches `^gmi-phase-6d-d1-9-ground-truth-v2-[0-9]{8}T[0-9]{9}Z$` |
| `phase` | string | fixed `Phase 6D-D1.9` |
| `freeze_date` | string | calendar date `YYYY-MM-DD` |
| `frozen_at_utc` | string | UTC `YYYY-MM-DDTHH:MM:SS.sssZ` |
| `repository_authority` | object | exact Section 14 block |
| `protocol_authority` | object | exact Section 13 block |
| `historical_overlap_preflight` | object | exact Section 15 block |
| `official_source_review` | object | exact Section 12.2 block |
| `selection_contract` | object | exact Section 12.3 block |
| `cases` | array | exactly 16 exact Section 12.8 objects in case-ID order |

### 12.2 `official_source_review`

Exact keys are:

```text
reviewed_at_utc
reviewed_by
official_source_urls
material_contradiction_found
credential_check_performed
provider_or_oauth_calls
```

`reviewed_at_utc` is a non-null UTC millisecond timestamp. `reviewed_by` is the fixed string `single_operator`. `official_source_urls` is an array of exactly the six HTTPS URLs listed in Section 3, in that order, with the IGDB documentation URL first and the five Twitch URLs following. `material_contradiction_found` is `false`; `credential_check_performed` is `false`; and `provider_or_oauth_calls` is integer `0`. Additional keys are forbidden.

### 12.3 `selection_contract`

Exact required keys are:

```text
selection_method_identity
selection_seed_material_sha256
pool_order
released_pool_minimum_qualified_count
control_pool_minimum_qualified_count
candidate_qualification_complete
provider_calls_during_selection
prior_provider_outcomes_used_only_for_exclusion
no_threshold_seeking
independence_review_passed
historical_overlap_audit_passed
historical_title_family_exclusion_passed
global_distinct_exact_id_passed
global_distinct_title_passed
global_distinct_product_family_passed
selected_case_count
qualified_candidate_pools
```

Types and fixed values are:

```text
selection_method_identity: string, igdb_released_status_provider_blind_sha256_pool_selection_v2
selection_seed_material_sha256: string, 64 lowercase hexadecimal characters
pool_order: array of exactly the ten Section 9 pool_key strings in fixed order
released_pool_minimum_qualified_count: integer, 3
control_pool_minimum_qualified_count: integer, 2
candidate_qualification_complete: boolean, true
provider_calls_during_selection: integer, 0
prior_provider_outcomes_used_only_for_exclusion: boolean, true
no_threshold_seeking: boolean, true
independence_review_passed: boolean, true
historical_overlap_audit_passed: boolean, true
historical_title_family_exclusion_passed: boolean, true
global_distinct_exact_id_passed: boolean, true
global_distinct_title_passed: boolean, true
global_distinct_product_family_passed: boolean, true
selected_case_count: integer, 16
qualified_candidate_pools: array of exactly ten Section 12.4 objects in pool_order
```

Additional keys are forbidden.

### 12.4 `qualified_candidate_pools[]`

Each pool object has exactly:

```text
pool_key
expected_product_status
required_slot_count
minimum_qualified_candidate_count
qualification_complete
qualified_candidate_count
disqualified_candidate_count
candidate_pool_sha256
qualified_candidates
disqualified_candidates
```

`pool_key`, `expected_product_status`, `required_slot_count`, and `minimum_qualified_candidate_count` use the exact Section 9 row. `qualification_complete` is boolean `true`. `qualified_candidate_count` is a non-negative integer equal to `qualified_candidates.length` and is at least three for released-family pools or two for control pools. `disqualified_candidate_count` is a non-negative integer equal to `disqualified_candidates.length`. `candidate_pool_sha256` is exactly 64 lowercase hexadecimal characters. `qualified_candidates` is a finite array of all qualified Section 12.5 objects, ordered by Section 10.3. `disqualified_candidates` is a finite array of all disqualified Section 12.6 records, ordered by `candidate_reference` ascending in Unicode scalar order. The first six pool objects have exactly two selected candidates; the last four have exactly one. Additional keys are forbidden.

### 12.5 `qualified_candidates[]`

Each qualified candidate has exactly:

```text
exact_igdb_id
exact_title
normalized_title
product_family
product_family_key
identity_source_kind
identity_source_url
status_ground_truth_source_kind
status_ground_truth_source_url
supporting_status_source_urls
ground_truth_review_date
bounded_rationale
historical_exact_id_overlap
historical_title_or_product_family_overlap
selection_digest
selected
selected_case_id
selected_slot_ordinal
```

Types and constraints are:

- `exact_igdb_id`: non-null positive JSON integer; its digest representation is base-10 digits without a leading zero.
- `exact_title`, `product_family`: non-empty private strings of 1–240 Unicode scalars.
- `normalized_title`, `product_family_key`: non-empty private strings of 1–240 Unicode scalars equal to the Section 10.5 normalization output.
- `identity_source_kind`: fixed enum `public_numeric_igdb_id_binding`.
- `identity_source_url`, `status_ground_truth_source_url`: non-empty absolute HTTPS URLs.
- `status_ground_truth_source_kind`: one of `first_party_product_page`, `first_party_release_announcement`, `first_party_status_announcement`, `first_party_store_notice`, or `first_party_support_notice`.
- `supporting_status_source_urls`: array of zero through 12 unique absolute HTTPS URLs in reviewer-frozen order; present even when empty.
- `ground_truth_review_date`: calendar-date string `YYYY-MM-DD`, equal to the inventory `freeze_date`.
- `bounded_rationale`: private non-empty string of 1–1,000 Unicode scalars, with no credential, token, provider response, or arbitrary provider prose.
- `historical_exact_id_overlap`, `historical_title_or_product_family_overlap`: boolean `false`.
- `selection_digest`: 64 lowercase hexadecimal characters computed by Section 10.2.
- `selected`: boolean.
- `selected_case_id`: for selected candidates, the exact mapped Section 9 case ID; otherwise `null`.
- `selected_slot_ordinal`: for selected candidates, the mapped integer 1–16; otherwise `null`.

A selected candidate’s case ID and ordinal are unique. An unselected candidate has both nullable fields `null`; partial nullability is forbidden. Additional keys are forbidden.

### 12.6 `disqualified_candidates[]`

Each private disqualification record has exactly:

```text
candidate_reference
disqualification_reasons
```

`candidate_reference` is a non-empty stable private string of 1–128 Unicode scalars. `disqualification_reasons` is a non-empty ordered unique array drawn only from this precedence order:

```text
identity_binding_unproven
first_party_status_evidence_missing
status_evidence_stale
status_evidence_contradictory
product_scope_mismatch
freeze_date_currentness_failed
historical_exact_id_overlap
historical_title_overlap
historical_product_family_overlap
same_pool_duplicate_exact_id
same_pool_duplicate_normalized_title
same_pool_duplicate_product_family
status_specific_ground_truth_failed
source_inaccessible
qualification_contract_failure
```

Reasons appear in the order above. Additional keys are forbidden. No disqualified record enters repository docs or the safe result.

### 12.7 `candidate_pool_sha256`

The hashed payload is a closed JSON object with keys in exactly this order:

```text
pool_key
expected_product_status
required_slot_count
minimum_qualified_candidate_count
qualification_complete
qualified_candidate_count
disqualified_candidate_count
qualified_candidates
disqualified_candidates
```

It includes pool identity, qualification counts, every qualified-candidate audit field, and every disqualification record. It excludes `candidate_pool_sha256` itself, credentials, provider results, and all future attempt data. Canonical serialization is UTF-8; object keys in protocol order; array order preserved; no insignificant whitespace; `ensure_ascii = false`; no BOM; and no final LF inside the hashed payload. `candidate_pool_sha256` is the lowercase hexadecimal SHA-256 of those exact bytes.

### 12.8 `cases[]`

Each selected case is a closed object with exactly:

```text
case_id
frozen_family
exact_igdb_id
exact_title
normalized_title
product_family
product_family_key
expected_known
expected_product_status
identity_source_kind
identity_source_url
status_ground_truth_source_kind
status_ground_truth_source_url
supporting_status_source_urls
ground_truth_review_date
bounded_rationale
selection_method_identity
selection_digest
selection_slot_ordinal
prior_live_checkpoint_overlap
```

The array order is exactly `V2-R01` through `V2-R12`, then `V2-C01` through `V2-C04`. `case_id`, `frozen_family`, expected status, and ordinal match Section 9. Identity, title, family, source, review-date, rationale, and digest fields equal the selected Section 12.5 candidate. `expected_known` is boolean `true`. `selection_method_identity` is the Section 10 identity. `prior_live_checkpoint_overlap` is boolean `false`. No field is nullable and additional keys are forbidden.

The inventory is private and repository-external. Selected titles, IDs, URLs, rationales, candidate pools, and disqualification records must not enter repository docs or the safe result. D1.9.5 creates none of these records.

## 13. Exact `protocol_authority` block

Inventory and result each contain the same closed object with exactly:

```text
canonical_path
git_blob_sha
byte_count
sha256
contract_identity
```

Types and required values are:

```text
canonical_path: string, docs/igdb_released_status_fresh_attempt_v2_protocol.md
git_blob_sha: string, exactly 40 lowercase hexadecimal characters
byte_count: positive integer
sha256: string, exactly 64 lowercase hexadecimal characters
contract_identity: string, igdb_released_status_real_provider_fresh_attempt_protocol_v2
```

Additional keys and nulls are forbidden. A future execution must use the exact corrected protocol version on pushed `main`, read raw protocol bytes from Git, verify GitHub blob and local raw Git object equality, calculate the byte count and SHA-256 over those exact bytes, freeze the block before credential checking, and copy the identical immutable block into inventory and result. A 40-hex Git blob must never substitute for the 64-hex SHA-256 field.

The D1.9.3 protocol Git blob, byte count, and SHA-256 remain historical prior authority. The D1.9.5 protocol Git blob, byte count, and SHA-256 become historical prior authority after this D1.9.7 correction. The D1.9.7 implementation commit's corrected blob, exact bytes, and SHA-256 become current only after they exist and are pushed; pushed status authority records those existing facts without adding self-referential values to this protocol. Phase 6D-D1.9.8 must reverify the corrected pushed-main blob. A missing or mismatched block before attempt creation is a preparation blocker; after attempt creation it is `protocol_authority_mismatch` and Invalid.

## 14. Exact `repository_authority` block

Inventory and result each contain the same closed object with exactly:

```text
main_sha
main_title
main_parent
main_tree
fixed_release_tag
fixed_release_tag_object
fixed_release_peeled_commit
```

`main_sha`, `main_parent`, and `main_tree` are non-null 40-lowercase-hex Git object IDs; `main_title` is the exact non-empty sole-line commit subject; and the fixed Release values are exactly:

```text
fixed_release_tag: v0.8-evidence-to-decision
fixed_release_tag_object: a31416ecc23af36a00400ca8157bc08d4630fc52
fixed_release_peeled_commit: e9479b22df34756aa5e90702290fbe61b3efd5bb
```

Additional keys and nulls are forbidden. The block binds the exact pushed `main` accepted by a fresh Phase 6D-D1.9.8 read-only execution-readiness re-review. A moved or unreviewed baseline blocks attempt creation. Any runtime, test, configuration, dependency, or repository authority change after that review requires another read-only authority review and may not be silently accepted.

## 15. Exact historical-overlap blocks

Inventory key `historical_overlap_preflight` and result key `historical_authority` use the same closed schema and exactly these keys:

```text
contract_identity
authority_complete
historical_artifacts_expected
historical_artifacts_verified
historical_intended_id_count
historical_intended_id_duplicate_count
prior_invalid_d1_9_case_count
prospective_overlap_count
zero_overlap
```

Required strict types and values are:

```text
contract_identity: string, igdb_released_status_historical_overlap_authority_v2
authority_complete: boolean, true
historical_artifacts_expected: integer, 7
historical_artifacts_verified: integer, 7
historical_intended_id_count: integer, 64
historical_intended_id_duplicate_count: integer, 0
prior_invalid_d1_9_case_count: integer, 16
prospective_overlap_count: integer, 0
zero_overlap: boolean, true
```

Additional keys and nulls are forbidden. If any value cannot be proved before freeze, the only outcome is:

> **Preparation blocked — no v2 attempt created**

## 16. Closed zero-call pre-live result-contract guard

The guard identity remains `igdb_released_status_pre_live_result_contract_guard_v2`. It runs before credential configured/nonblank checking, attempt-ID creation, token acquisition, or any Twitch/IGDB/provider call. The guard, operator, future execution prompt, and any separately approved repository-external harness may not swap the credential gate and attempt-creation transition or offer an alternative order. The guard requires no repository modification, production-test change, runtime patch, live provider call, credential, `.env` access, or retained artifact. D1.9.7 does not implement or run a harness.

### 16.1 Guard coverage and exact result block

The in-memory guard validates exact inventory and result top-level key sets; every closed nested contract; protocol, repository, inventory, and historical authority; v2 namespace and sidecars; case namespace; no v1 reuse; no existing v2 overwrite; fixed denominators, families, call budget, privacy allowlist, terminal mapping and precedence; all per-terminal next actions; and contract-valid serialization for the four terminal paths.

The final result records a closed `pre_live_contract_guard` object with exactly:

```text
contract_identity
passed
protocol_authority_match
repository_authority_match
inventory_authority_match
historical_authority_match
exact_inventory_top_level_keys_passed
exact_result_top_level_keys_passed
exact_nested_contracts_passed
namespace_passed
sidecar_policy_passed
terminal_mapping_passed
privacy_allowlist_passed
no_v1_reuse_passed
no_existing_v2_overwrite_passed
next_action_mapping_passed
zero_provider_calls
```

`contract_identity` is the guard identity. Every other field is a strict non-null boolean fixed to `true`; additional keys are forbidden. `zero_provider_calls` describes the guard instant, before any later attempt operation.

### 16.2 Four synthetic terminal fixtures

The guard constructs exactly four non-retained, in-memory, schema-complete, zero-provider-call result fixtures. Their values are frozen below; a future prompt may not choose alternative counts, trigger identities, case states, or next actions. They use the already verified authority/inventory values, the Section 17–23 fixed scalar and audit values, the 16 exact v2 case IDs in case order, and these synthetic identities:

```text
pass_fixture:       phase6d-d1-9-v2-20000101T000000000Z
valid_fail_fixture: phase6d-d1-9-v2-20000101T000000001Z
hold_fixture:       phase6d-d1-9-v2-20000101T000000002Z
invalid_fixture:    phase6d-d1-9-v2-20000101T000000003Z
```

Fixture `created_at_utc` values are `2000-01-01T00:00:00.000Z`, `.001Z`, `.002Z`, and `.003Z` in the listed order; their respective `completed_at_utc` values are `.100Z`, `.101Z`, `.102Z`, and `.103Z`. These are contract-test values, not attempts or operational timestamps. Token, validate, games, revoke, total, retry, redirect, pagination, second-query, fallback, concurrency, and budget-breach ledger fields are all integer `0`; only the synthetic product-operation counts below vary. Credential-audit booleans synthetically model the Section 21.2 post-guard result values without performing a real credential check, and all fixtures are destroyed after validation.

A `candidate_published` fixture row uses the Section 17.6 candidate-published profile with candidate count `1`, requested-ID correctness `true`, multi-result `false`, `explicit_game_status`, no fallback note, attribution and confirmation `true`, cleanup confirmed, no latch, elapsed `0`, no safe error, and no protocol deviation unless explicitly stated. Its published status equals expected status and `expected_status_correct` is `true`, except an explicitly named released miss publishes `unknown`, has the generic-unknown note, and sets correctness `false`. A `not_started` row uses the exact Section 17.6 not-started profile. The exact fixture matrix is:

| Fixture | Projected cases | Product operations started/completed | Exact ratios: safe / requested / multi / released / controls / overall | Protocol deviations / zero tolerance | Triggered categories | Primary trigger and checks |
| --- | --- | --- | --- | --- | --- | --- |
| `pass_fixture` | all 16 `candidate_published`; only `V2-R01` is a released miss | `16/16` | `16/16`, `16/16`, `0/16`, `11/12`, `4/4`, `15/16` | `0`, `true` | `[Pass]` | `all_frozen_thresholds_met`; `[all_frozen_thresholds_met]` |
| `valid_fail_fixture` | all 16 `candidate_published`; only `V2-R01` and `V2-R02` are released misses | `16/16` | `16/16`, `16/16`, `0/16`, `10/12`, `4/4`, `14/16` | `0`, `true` | `[Valid Fail]` | `complete_run_quality_threshold_miss`; `[released_correctness_threshold_miss, overall_correctness_threshold_miss]` |
| `hold_fixture` | `V2-R01` is `safe_error` with `identity_upstream`, cleanup confirmed, elapsed `0`, and no deviation; the other 15 are `not_started` | `1/1` | `1/16`, `0/16`, `0/16`, `0/12`, `0/4`, `0/16` | `0`, `true` | `[Hold]` | `provider_or_network_uncertainty`; `[provider_or_network_uncertainty]` |
| `invalid_fixture` | same as `hold_fixture`, except `V2-R01.protocol_deviation` is `true` | `1/1` | `1/16`, `0/16`, `0/16`, `0/12`, `0/4`, `0/16` | `1`, `false` | `[Invalid, Hold]` | `selection_integrity_breach`; `[selection_integrity_breach]` |

For Pass and Valid Fail, latency is exactly minimum/p50/maximum `0/0/0`, status-path counts are explicit/fallback/no-published `16/0/0`, and all safe-error counts are `0`. For Hold and Invalid, latency is `0/0/0`, path counts are `0/0/16`, and only `identity_upstream` has safe-error count `1`. The Invalid fixture also retains the Hold condition to prove Invalid precedence.

Every fixture uses the exact Section 17 fixed top-level scalars, Section 17.3 execution-classification values, authority blocks supplied to the guard, and Section 22.7 `non_claims` array. The repository, protocol, historical, official-source, and inventory authority values must be mutually value-equal to their guard inputs; all four `inventory_authority` booleans are `true`. `sample_design` uses fixed `16/12/4/16/16/16` counts, all five audit booleans `true`, the sole selection identity, released-family values of `2`, and control values of `1`. Every `pre_live_contract_guard` boolean is `true`. Every credential audit uses its first two booleans `true` and its other six booleans `false`; every privacy audit uses `safe_projection_allowlist_passed: true` and its other seven booleans `false`; every repository-write audit uses its three clean/external-only booleans `true` and its five mutation booleans `false`; and every cleanup audit uses its first six booleans `true` and `cleanup_uncertainty: false`. The synthetic fixtures model a later contract-valid created attempt after a simulated successful credential gate; they perform no real credential check and prove no credential value, application standing, authentication, or provider readiness. They perform no cleanup operation, repository write, or provider call.

For each fixture, `terminal_precedence` is exactly `[Invalid, Hold, Valid Fail, Pass]`; `terminal_precedence_used.ordered_categories_considered` is the same array; `triggered_categories` is exactly the matrix value; and `selected_category` is its first member. `terminal_trigger.summary` is exactly its `trigger_identity`; its category, identity, and checks are exactly the matrix and Section 22 mapping. `terminal_result` and `next_gated_action` are the exact Section 22 strings for the selected category. No other field varies beyond the attempt timestamps, projected-case rows, aggregates, product-operation counts, and terminal values explicitly frozen in this subsection.

The guard must prove that all four exact schemas accept; terminal precedence selects the correct category; the exact terminal string, primary trigger identity, ordered triggered checks, and exact next action agree; provider calls remain zero; and no fixture or guard artifact is retained. A fixture is not real-provider evidence and may not be published as a result.

### 16.3 Guard failure before attempt creation

Any guard failure before attempt creation produces only:

> **Preparation blocked — no v2 attempt created**

The resulting facts are exactly:

```text
attempt ID: not created
credential check: not performed
provider calls: 0
result JSON: not created
result sidecar: not created
```

No guard-failure JSON may masquerade as an attempt result. The guard may not be bypassed, repaired after live calls, or rerun to continue a created attempt. A bypass after attempt creation is Invalid and is handled only through the publication matrix in Section 23.

## 17. Closed v2 result contract

Future result filename:

```text
gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json
```

### 17.1 Result top level

The exact top-level keys, in order, are:

```text
artifact_kind
artifact_schema
artifact_version
canonical_filename
contract_identity
checkpoint_contract_identity
phase
attempt_identity
evidence_label
execution_classifications
repository_authority
protocol_authority
inventory_authority
historical_authority
official_source_review
sample_design
pre_live_contract_guard
projected_cases
aggregate_metrics
call_ledger
credential_audit
privacy_audit
repository_write_audit
cleanup_audit
terminal_precedence
terminal_precedence_used
terminal_result
terminal_trigger
non_claims
next_gated_action
```

The first seven and `evidence_label` are non-null and fixed:

```text
artifact_kind: string, released_status_real_provider_checkpoint_result
artifact_schema: string, igdb_released_status_real_provider_checkpoint_result_v2
artifact_version: integer, 2
canonical_filename: string, gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json
contract_identity: string, igdb_released_status_real_provider_checkpoint_result_contract_v2
checkpoint_contract_identity: string, igdb_released_status_real_provider_checkpoint_v2
phase: string, Phase 6D-D1.9
evidence_label: string, single-operator real-provider released-status product-proxy evidence
```

Nested types are: `attempt_identity`, `execution_classifications`, `repository_authority`, `protocol_authority`, `inventory_authority`, `historical_authority`, `official_source_review`, `sample_design`, `pre_live_contract_guard`, `aggregate_metrics`, `call_ledger`, `credential_audit`, `privacy_audit`, `repository_write_audit`, `cleanup_audit`, `terminal_precedence_used`, and `terminal_trigger` are objects; `projected_cases`, `terminal_precedence`, and `non_claims` are arrays; `terminal_result` and `next_gated_action` are strings. Nulls and additional top-level keys are forbidden.

### 17.2 `attempt_identity`

Exact keys are:

```text
attempt_id
new_attempt
continuation_of_prior_hold
continuation_of_invalid_v1
created_at_utc
completed_at_utc
```

`attempt_id` matches `^phase6d-d1-9-v2-[0-9]{8}T[0-9]{9}Z$`. `new_attempt` is boolean `true`; both continuation booleans are `false`. `attempt_id` and `created_at_utc` are generated at the same post-credential-gate transition, only after both configured/nonblank checks pass. `created_at_utc` and `completed_at_utc` are non-null UTC millisecond timestamps; `completed_at_utc` is set only for a created attempt and is not earlier than creation. A failed credential gate creates no result artifact and therefore no `attempt_identity` object; the contract does not add a nullable no-attempt result. No v1 attempt ID is accepted. Additional keys and nulls are forbidden.

### 17.3 `execution_classifications`

Exact keys and values are:

```text
execution_class: string, fresh_v2_real_provider_released_status_product_proxy
single_operator: boolean, true
exact_id_only: boolean, true
sequential_operations: boolean, true
unchanged_d1_7_runtime: boolean, true
provider_response_blind_selection: boolean, true
one_final_attempt: boolean, true
no_d1_rerun: boolean, true
```

Additional keys and nulls are forbidden.

### 17.4 Result authority blocks

`repository_authority`, `protocol_authority`, `historical_authority`, and `official_source_review` use the exact Sections 14, 13, 15, and 12.2 closed schemas. Result `official_source_review` is byte-for-byte value-equal to the inventory block; it continues to record zero credential and provider/OAuth calls during that static review.

`inventory_authority` has exactly:

```text
basename
byte_count
sha256
sidecar_basename
contract_identity
inventory_id
frozen_before_credential_check_and_live_calls
sidecar_verified_before_attempt
repository_authority_match
protocol_authority_match
```

Required scalar contracts are:

```text
basename: string, gmi_phase6d_d1_9_ground_truth_inventory_v2.json
byte_count: positive integer
sha256: string, 64 lowercase hexadecimal characters
sidecar_basename: string, gmi_phase6d_d1_9_ground_truth_inventory_v2.json.sha256
contract_identity: string, igdb_released_status_real_provider_checkpoint_v2
inventory_id: string matching ^gmi-phase-6d-d1-9-ground-truth-v2-[0-9]{8}T[0-9]{9}Z$
frozen_before_credential_check_and_live_calls: boolean
sidecar_verified_before_attempt: boolean
repository_authority_match: boolean
protocol_authority_match: boolean
```

For Pass, Valid Fail, or Hold, all four booleans are `true`. A `false` value after attempt creation requires the corresponding Invalid trigger and cannot be repaired. Additional keys and nulls are forbidden.

### 17.5 `sample_design`

Exact keys are:

```text
case_denominator
released_denominator
controls_denominator
distinct_exact_igdb_ids
distinct_normalized_titles
distinct_product_families
first_party_status_source_requirement_passed
independent_ground_truth_passed
provider_response_blind_selection_passed
pool_minimums_passed
zero_overlap_passed
selection_method_identity
released_family_counts
control_counts
```

Denominators and distinct counts are fixed integers `16`, `12`, `4`, `16`, `16`, and `16`, respectively. The five audit fields are strict booleans and are `true` for Pass, Valid Fail, or Hold; any `false` after attempt creation requires an Invalid trigger. `selection_method_identity` is fixed to the Section 10 identity.

`released_family_counts` is a closed object with exactly the six released-family pool keys from Section 9, in pool order, each integer `2`. `control_counts` is a closed object with exactly `early_access_control`, `beta_control`, `cancelled_control`, and `delisted_control`, in that order, each integer `1`. Nulls and additional keys are forbidden.

### 17.6 `projected_cases[]`

The array contains exactly 16 closed safe objects in Section 12.8 case order. Each object has exactly:

```text
case_id
expected_product_status
operation_completed
safe_terminal_category
candidate_count
requested_id_correct
exact_id_multi_result
published_product_status
expected_status_correct
status_projection_path
fallback_note_present
fallback_note_count
generic_unknown_note_present
attribution_present
explicit_confirmation_required
cleanup_confirmed_before_publish
uncertainty_latch
elapsed_milliseconds
safe_error_category
protocol_deviation
```

Common contracts are:

- `case_id` and `expected_product_status` are non-null and match Section 9.
- `operation_completed`, all note/attribution/confirmation/cleanup/latch flags, and `protocol_deviation` are strict booleans.
- `safe_terminal_category` is exactly one of `candidate_published`, `safe_error`, or `not_started`.
- `published_product_status`, when non-null, is exactly one current runtime `EntityStatus`: `released`, `alpha`, `beta`, `Early Access`, `offline`, `cancelled`, `rumored`, `delisted`, or `unknown`.
- `status_projection_path`, when non-null, is exactly `explicit_game_status` or `release_date_fallback`.
- `safe_error_category`, when non-null, is exactly one current typed identity-runtime category: `identity_input`, `identity_configuration`, `identity_busy`, `identity_authentication`, `identity_timeout`, `identity_rate_limited`, `identity_upstream`, `identity_response_invalid`, or `identity_cleanup_uncertain`. Arbitrary provider prose and every non-identity API error category are forbidden.
- `elapsed_milliseconds`, when non-null, is a non-negative integer. `fallback_note_count` is always a non-negative integer.

Nullability and category rules are exact:

| Field group | `candidate_published` | `safe_error` | `not_started` |
| --- | --- | --- | --- |
| `operation_completed` | `true` | `true` | `false` |
| `candidate_count` | integer `1` | `null` | `null` |
| `requested_id_correct`, `exact_id_multi_result`, `expected_status_correct` | non-null booleans | all `null` | all `null` |
| `published_product_status`, `status_projection_path` | non-null enums | both `null` | both `null` |
| `fallback_note_present`, `generic_unknown_note_present` | booleans | both `false` | both `false` |
| `fallback_note_count` | integer `0` or `1` | `0` | `0` |
| `attribution_present`, `explicit_confirmation_required` | both `true` | both `false` | both `false` |
| `cleanup_confirmed_before_publish` | `true` | boolean; `false` only for cleanup uncertainty | `false` |
| `uncertainty_latch` | `false` | boolean | `false` |
| `elapsed_milliseconds` | non-negative integer | non-negative integer | `null` |
| `safe_error_category` | `null` | non-null identity error enum | `null` |
| `protocol_deviation` | boolean | boolean | `false` |

For `release_date_fallback`, `published_product_status` is `released`, `fallback_note_present` is `true`, `fallback_note_count` is `1`, and `generic_unknown_note_present` is `false`. For `explicit_game_status`, fallback presence is `false` and count is `0`. Any `protocol_deviation: true` requires an Invalid trigger. `identity_cleanup_uncertain` requires `cleanup_confirmed_before_publish: false` and `uncertainty_latch: true`. Additional keys are forbidden.

Final serialization independently recomputes per-case fields, aggregate metrics, call ledger, terminal trigger, precedence, and result. It must not trust an earlier in-memory terminal assignment. Any discrepancy is `terminal_recomputation_mismatch` or `result_contract_or_serialization_mismatch` and Invalid.

## 18. Attempt creation order

The only permitted sequence is:

```text
1. verify GitHub current authority
2. verify clean repository and unchanged runtime
3. recheck official IGDB/Twitch authority
4. verify seven historical artifacts
5. recover 64-ID private exclusion set
6. research and independently qualify candidate pools
7. select 16 provider-response-blind cases
8. build complete v2 inventory
9. bind repository authority
10. bind exact protocol_authority
11. verify 64-ID zero overlap
12. serialize inventory exact bytes
13. create and verify mandatory inventory sidecar
14. close inventory to edits
15. run zero-call pre-live result-contract guard
16. confirm credentials configured/nonblank only
17. create fresh v2 attempt ID
18. execute 16 sequential operations
19. independently recompute terminal result
20. serialize result exact bytes
21. create and verify mandatory result sidecar
22. cleanup and final repository audit
```

No attempt exists before step 17. No provider call exists before step 18. Any blocker through step 16 returns **Preparation blocked — no v2 attempt created**. No execution prompt, harness, operator, or later document may exchange steps 16 and 17, consume an attempt before step 17, or provide an alternative order.

## 19. Credential governance

A future execution requires one dedicated user-owned and user-controlled Twitch application for local, single-user, non-commercial portfolio/evaluation use. Only backend environment variables `GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET` are used. They are configured outside chat and repository.

The pre-attempt credential gate may check only:

```text
GMI_IGDB_CLIENT_ID:
configured and nonblank?
GMI_IGDB_CLIENT_SECRET:
configured and nonblank?
```

Values may never be printed, copied, hashed, serialized, logged, retained, placed in UI, command output, artifacts, screenshots, Git objects, or reports. Length, prefix, suffix, and any other secret-derived metadata are forbidden. The gate may not access `.env`, access the provider console, call a token endpoint, validate, revoke, call IGDB, or establish provider status. Application creation, rotation, revocation, and console work remain user actions. D1.9.7 performs no credential check.

Only when both settings are `configured: true` and `nonblank: true` may the transition create the fresh v2 attempt ID and generate its timestamp. A successful configured/nonblank gate is not authentication success, application-standing proof, provider availability proof, token validity proof, legal/compliance approval, or provider-readiness evidence.

If either setting is missing or blank, the only outcome is:

> **Preparation blocked — no v2 attempt created**

The safe final preparation facts are exactly:

```text
attempt_id_created: false
credential_check_performed: true
credential_values_printed_copied_hashed_serialized_logged_or_retained: false
env_file_accessed: false
provider_console_accessed: false
provider_calls: 0
result_json_created: false
result_sidecar_created: false
```

A failed credential gate creates no attempt ID, result JSON, result sidecar, result-level `credential_audit`, Hold terminal, attempt-like preparation artifact, or one-final-attempt consumption. It may not be represented as provider or authentication uncertainty or as a zero-call Hold artifact. After configuration is corrected, a future separately approved execution may restart the pre-attempt readiness gates because no attempt previously existed.

## 20. Unchanged runtime and closed `call_ledger`

The future attempt preserves exactly twelve API operations, `POST /api/game-identities/resolve`, exact-ID-only mode, 16 sequential product operations, at least one second between operation starts, the unchanged production service/adapter/transport/Model D/exact query/`IGDB_FIELDS`, one frozen UTC instant per operation, cleanup-before-publication, one-active-operation guard, uncertainty latch, no-store response, and a one-candidate maximum. No browser or React interaction is required. D1.9.7 changes none of this.

The closed `call_ledger` has exactly:

```text
product_operations_started
product_operations_completed
token
validate
games
revoke
total
retry
redirect
pagination
second_query
name_title_fallback
automatic_provider_fallback
concurrency
call_budget_breach
```

Every value is a non-negative JSON integer; `call_budget_breach` is limited to `0` or `1`. The ledger records actual calls even when they breach the contract. `product_operations_completed` is not greater than `product_operations_started`; `total` equals `token + validate + games + revoke`. The contract maxima are:

```text
product_operations_started: 16
product_operations_completed: 16
token: 16
validate: 16
games: 16
revoke: 16
total: 64
retry: 0
redirect: 0
pagination: 0
second_query: 0
name_title_fallback: 0
automatic_provider_fallback: 0
concurrency: 0
call_budget_breach: 0
```

A nonzero forbidden-call field, a value above a maximum, an inconsistent total, or `call_budget_breach: 1` requires `call_contract_breach` or `call_budget_breach` and Invalid. Additional keys and nulls are forbidden.

## 21. Closed aggregate and audit blocks

### 21.1 `aggregate_metrics`

Every ratio is a closed object with exactly `numerator` then `denominator`, both non-negative integers and numerator not greater than denominator. The closed `aggregate_metrics` object has exactly:

```text
safe_completion
requested_exact_id_correctness
multi_result
released_correctness
controls_correctness
overall_correctness
completed_operation_latency_milliseconds
status_projection_paths
safe_error_categories
protocol_deviation_count
zero_tolerance_checks_passed
```

The first six are ratio objects with fixed denominators `16`, `16`, `16`, `12`, `4`, and `16`, respectively. `multi_result.numerator` counts `true` values and must be zero for Pass. `protocol_deviation_count` is an integer 0–16. `zero_tolerance_checks_passed` is a boolean independently recomputed from protocol deviation, forbidden calls, retention/privacy, authority, sidecar, denominator/family, guard, cleanup, and serialization checks.

`completed_operation_latency_milliseconds` is a closed object with exactly:

```text
minimum
p50_nearest_rank
maximum
```

If zero operations completed, all three values are `null`. Otherwise all three are non-negative integers computed over completed-case `elapsed_milliseconds`, with `minimum <= p50_nearest_rank <= maximum`; nearest-rank p50 uses the sorted value at rank `ceil(0.50 * n)`.

`status_projection_paths` is a closed object with exact integer keys:

```text
explicit_game_status
release_date_fallback
no_published_candidate
```

The three counts are non-negative and sum to 16. No arbitrary path key is allowed.

`safe_error_categories` is a closed object with the nine Section 17.6 identity error category keys, in runtime order, each a non-negative integer. Their sum equals the number of `safe_error` cases. Additional aggregate, ratio, latency, projection-path, and error-category keys are forbidden.

### 21.2 `credential_audit`

Exact boolean keys are:

```text
configured_nonblank_check_performed
check_performed_after_guard_passed
secret_values_printed
secret_values_hashed
secret_values_serialized
secret_values_logged_or_retained
env_file_accessed
provider_console_accessed
```

For any created attempt, the first two are `true`; the remaining six are `false`. A created attempt implies that both configured/nonblank checks already passed before `attempt_id` and `created_at_utc` were generated, so a created-attempt result never represents missing or blank credentials. A failed credential gate creates no result-level `credential_audit`; only the safe preparation facts in Section 19 may be reported. Any prohibited-value `true` requires `privacy_or_secret_retention` and Invalid. Additional keys, nullable credential fields, secret-derived metadata, and nulls are forbidden.

### 21.3 `privacy_audit`

Exact boolean keys are:

```text
safe_projection_allowlist_passed
private_inventory_fields_copied_to_result
raw_provider_content_retained
credentials_or_tokens_retained
absolute_paths_retained
provider_screenshot_or_har_retained
full_stdout_stderr_retained
provider_stack_trace_retained
```

For Pass, Valid Fail, or Hold, the first is `true` and the remaining seven are `false`. A prohibited-value `true` or allowlist `false` requires `privacy_or_secret_retention` or `result_contract_or_serialization_mismatch` and Invalid. Additional keys and nulls are forbidden.

The safe result may retain only the Section 17.6 per-case allowlist plus the exact closed top-level/nested contract fields. It must not retain a title; exact, actual, candidate, or requested IGDB ID; candidate title; alias or localization; developer/publisher text; raw response; raw request/query; header; token/validate/revoke body; source-page body; arbitrary provider prose; complete candidate; credential/token; browser HAR; provider screenshot; full stdout/stderr; provider-bearing stack trace; absolute repository/user path; disqualified/qualified candidate pool; or private historical ID mapping. No additional per-case field is allowed.

### 21.4 `repository_write_audit`

Exact boolean keys are:

```text
repository_clean_before_attempt
runtime_changed
tests_changed
configuration_changed
dependencies_changed
repository_files_written_during_attempt
external_artifacts_only
repository_clean_after_cleanup
```

For Pass, Valid Fail, or Hold, the clean/external-only booleans are `true` and all mutation booleans are `false`. A contradictory value after attempt creation requires `runtime_test_configuration_or_repository_mutation` and Invalid. Additional keys and nulls are forbidden.

## 22. Closed terminal trigger taxonomy and next actions

Pass thresholds remain safe completion 16/16, requested-ID correctness 16/16, multi-result 0/16, released correctness at least 11/12, controls 4/4, overall at least 15/16, and every zero-tolerance check passed.

### 22.1 Precedence blocks

`terminal_precedence` is exactly this four-string array in this order:

```text
Invalid
Hold
Valid Fail
Pass
```

`terminal_precedence_used` is a closed object with exactly:

```text
ordered_categories_considered
triggered_categories
selected_category
```

`ordered_categories_considered` equals the exact four-string array above. `triggered_categories` is a non-empty ordered unique subset of that array. `selected_category` is the first member of `triggered_categories`. Additional keys and nulls are forbidden.

If any Invalid trigger exists, Invalid wins. With no Invalid, any Hold trigger wins. Only a complete run with neither Invalid nor Hold may resolve to Valid Fail or Pass. There is no Mixed terminal result.

### 22.2 Closed `terminal_trigger`

The object has exactly:

```text
trigger_identity
trigger_category
summary
triggered_checks
```

`trigger_category` is exactly `pass`, `valid_fail`, `hold`, or `invalid`. `trigger_identity` follows the selected category mapping below. `summary` is a non-empty safe string of 1–240 Unicode scalars derived only from the allowed check identities; it may contain no private case value, credential, raw provider content, arbitrary provider prose, or path. `triggered_checks` is a non-empty ordered unique array from the selected category’s exact list below. Additional keys and nulls are forbidden.

### 22.3 Pass mapping

```text
trigger_identity: all_frozen_thresholds_met
trigger_category: pass
triggered_checks: [all_frozen_thresholds_met]
terminal_result: Pass — real-provider released-status thresholds met
next_gated_action: Conduct a separately approved read-only Phase 6D-D1.9 v2 result-closure review before any authority formalization, product-role change, or further provider work.
```

### 22.4 Valid Fail mapping

`trigger_identity` is `complete_run_quality_threshold_miss`. `triggered_checks` is a non-empty ordered unique subset of this exact order:

```text
requested_exact_id_correctness_threshold_miss
multi_result_threshold_miss
released_correctness_threshold_miss
controls_correctness_threshold_miss
overall_correctness_threshold_miss
```

The exact strings are:

```text
trigger_category: valid_fail
terminal_result: Valid Fail — real-provider released-status thresholds failed
next_gated_action: Conduct a separately approved read-only Phase 6D-D1.9 v2 result-closure review before any remediation, rerun discussion, or product-role change.
```

A Valid Fail requires all 16 operations to be complete and auditable and no Invalid or Hold trigger.

### 22.5 Hold mapping

`trigger_identity` is the first member of `triggered_checks`. `triggered_checks` is a non-empty ordered unique subset of this exhaustive post-attempt order:

```text
authentication_uncertainty
provider_or_network_uncertainty
cleanup_uncertainty
external_authority_uncertainty
```

The exact strings are:

```text
trigger_category: hold
terminal_result: Hold — external or cleanup uncertainty prevents a complete conclusion
next_gated_action: Resolve the stated external or cleanup uncertainty, then obtain separate approval for a new read-only authority review; do not resume or silently continue this attempt.
```

A Hold result requires an existing attempt, no Invalid trigger, and a post-attempt external, authentication, provider, network, or cleanup uncertainty preventing a complete conclusion. Remaining cases may be `not_started`. Missing or blank credentials are pre-attempt blockers and may not use Hold or any alias such as `credential_missing`, `credential_blank`, `local_secret_unavailable`, `configuration_unavailable`, or `credential_preflight_failed`.

### 22.6 Invalid mapping

`trigger_identity` is the first member of `triggered_checks`. `triggered_checks` is a non-empty ordered unique subset of this exhaustive order:

```text
protocol_authority_mismatch
repository_authority_mismatch
inventory_authority_mismatch
inventory_sidecar_mismatch
result_sidecar_mismatch
v1_artifact_or_attempt_reuse
historical_overlap_detected
post_freeze_inventory_mutation
selection_integrity_breach
runtime_test_configuration_or_repository_mutation
call_contract_breach
call_budget_breach
privacy_or_secret_retention
denominator_family_threshold_or_precedence_mutation
pre_live_guard_bypass
post_attempt_guard_failure
result_contract_or_serialization_mismatch
terminal_recomputation_mismatch
unauditable_result
```

The exact strings are:

```text
trigger_category: invalid
terminal_result: Invalid — protocol or evidence integrity breach
next_gated_action: Close the v2 attempt as invalid through a separately approved read-only authority review; do not reuse any case, result, ledger, observation, or terminal classification.
```

### 22.7 Closed `non_claims`

`non_claims` is exactly this ordered array of strings:

```text
accepted_real_provider_conclusion
real_igdb_completeness
provider_completeness
search_or_ranking_conclusion
human_user_validation
d1_pass
d1_rerun
c1_primary_role_restoration
execution_readiness_approval
future_attempt_approval
remediation_approval
further_provider_work_approval
```

Additional values, reordering, duplicates, and nulls are forbidden. The array states that a result artifact is not accepted authority until a separately approved result-closure review; it does not erase truthful terminal evidence.

## 23. Closed cleanup and publication matrix

### 23.1 `cleanup_audit`

Cleanup-before-publication is mandatory. The closed block has exactly:

```text
cleanup_started
all_trusted_tokens_revoked
backend_or_harness_processes_stopped
temporary_captures_removed
raw_provider_content_removed
repository_clean_confirmed
cleanup_uncertainty
```

`cleanup_started` and `cleanup_uncertainty` are non-null booleans. The five middle fields are booleans or `null`; `null` is permitted only when `cleanup_uncertainty` is `true` and the fact cannot be safely established. For Pass or Valid Fail, `cleanup_started` and all five cleanup facts are `true`, and `cleanup_uncertainty` is `false`. Hold may have uncertainty `true` and one or more unknown fields `null`. Invalid may coexist with cleanup uncertainty because Invalid has precedence. Additional keys are forbidden.

Cleanup stops on the first authentication or cleanup uncertainty, revokes every trusted issued token, stops backend/harness processes, removes temporary captures/logs/caches, retains only approved external v2 artifacts and valid sidecars, confirms no `.env` or credential file entered Git, reconciles call totals, retains no raw provider content, and leaves provider-console actions to the user. Cleanup may not erase, repair, or rewrite the terminal classification.

### 23.2 Serialization and publication matrix

| State | Attempt | Provider calls | Result JSON | Result sidecar | Required behavior |
| --- | --- | ---: | --- | --- | --- |
| Pre-attempt authority/inventory/guard blocker | none | `0` | none | none | Report exact preparation blocker only. |
| Pre-attempt credential missing/blank | none | `0` | none | none | Report **Preparation blocked — no v2 attempt created**; permit later preparation restart after configuration is corrected. |
| Post-attempt Pass / Valid Fail / Hold / Invalid with valid serialization | exactly one | actual ledger | exactly one | exactly one | Preserve one-final-attempt rule. |
| Result serialization integrity failure | exactly one | actual ledger | no valid authoritative result | no valid sidecar | Invalid; delete provisional bytes; no repair/retry/replacement. |

Credential-gate failure may not enter post-attempt Hold or create a provisional attempt, provisional result, credential-failure sidecar, replacement attempt, or zero-call Hold artifact.

If result serialization cannot safely and completely satisfy the closed contract, the terminal classification is **Invalid — protocol or evidence integrity breach** and the trigger is `result_contract_or_serialization_mismatch`. The malformed or provisional bytes are not authoritative, must be deleted, and may not be hand-edited. No required field, denominator, family, trigger, or precedence may be removed or changed; provider operations may not be rerun; and no replacement attempt may be created.

For any contract-valid post-attempt publication, the result sidecar retains the unchanged Section 5 format: 64 lowercase hexadecimal SHA-256 characters, two ASCII spaces, the canonical result filename, and LF. It is created immediately after exact result bytes freeze and is verified before publication. Missing or mismatched post-attempt sidecar is Invalid and cannot be regenerated after freeze.

## 24. Frozen project, runtime state, and non-claims

The original D1 remains **Valid Fail — quality thresholds failed**. Its unexpected unknown is `23/27`; all D1 metrics, thresholds, denominators, and call-ledger values remain unchanged. D1.2 remains Result A only. D1.5.1 remains the taxonomy-contract Pass only. D1.8 remains the synthetic/fake released-status contract Pass only. D1.9 v1 remains **Invalid — protocol or evidence integrity breach**, and its observations remain invalid-attempt-only.

C1 remains an experimental or optional bounded helper and is not the primary game-name-first happy path. There is no accepted real-provider conclusion, real IGDB completeness, provider completeness, search/ranking conclusion, human-user validation, D1 Pass, D1 rerun, C1 primary-role restoration, execution-readiness approval, attempt approval, or remediation approval.

D1.9.7 creates no inventory, candidate pool, case record or selection, credential check, attempt ID, live Twitch/IGDB call, result, sidecar, guard harness, or checkpoint-execution prompt. It changes no runtime, test, dependency, configuration, API, schema, provider, analyzer, accepted evidence, report/export, persistence, privacy, or fixed v0.8 Release authority.

Phase 6D-D1.9.7 restores the configured/nonblank credential gate to the pre-attempt boundary. A failed credential gate creates no attempt or result and does not consume the one-final-attempt authority.

Exactly twelve API operations, `POST /api/game-identities/resolve`, public schema `3c.3`, deterministic mock default, OpenAI competitor-summary-only scope, deterministic analyzers, accepted current-run `cmp-*`/`fb-*` evidence, one Games query, no retry/redirect/pagination/second query/provider fallback, identity no-store/no persistence, Model D, source/evidence/report/export/Project Records boundaries, and fixed v0.8 Release authority remain unchanged.

## 25. Approval boundary

D1.9.5's deterministic selection, pool order and minimums, seed/digest and tie-break, case namespace, closed inventory/result schemas, four synthetic fixtures, terminal precedence, Pass/Valid Fail/Invalid mappings, thresholds, denominators, call budget, privacy, and sidecar authority remain unchanged. D1.9.7 approves only this docs-only lifecycle-protocol correction, configured/nonblank credential-gate ordering restoration, one-final-attempt lifecycle authority restoration, Hold-taxonomy consistency correction, publication-matrix alignment, and current documentation alignment.

D1.9.7 does not approve execution readiness, inventory creation, candidate research or pool construction, case selection, historical artifact access or rerun, credential configured/nonblank checking, `.env` access, provider-console work, Twitch/IGDB calls, attempt creation, result or sidecar creation, temporary harness implementation, checkpoint-execution-prompt preparation, runtime/test/configuration/dependency/schema work, remediation, D1 rerun, PR, tag, or Release. Execution remains unapproved.

No automatic attempt follows this document. Only a new read-only Phase 6D-D1.9.8 re-review may become eligible after the restored pushed-main lifecycle authority is verified. That re-review must independently reassess authority and readiness; it may not treat D1.9.7 as inventory feasibility, credential readiness, provider readiness, attempt approval, execution-prompt eligibility, or execution approval.

## 26. Exact next gate

> Conduct a separately approved Phase 6D-D1.9.8 Fresh-Attempt v2 Execution Readiness Re-review against the restored pushed-main lifecycle authority.
## 27. Phase 6D-D1.9.10 Invalid closure authority

The four exact frozen v2 files were independently reconciled without mutation:

- `gmi_phase6d_d1_9_ground_truth_inventory_v2.json`: 65,479 bytes, SHA-256
  `21a3eb8f8f017c807ed5bd17a539a4436e4b207d3a17c60d8a28443fd736a576`;
- `gmi_phase6d_d1_9_ground_truth_inventory_v2.json.sha256`: exact inventory
  sidecar;
- `gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json`:
  22,238 bytes, SHA-256
  `15d7cab478e3bc32d675a9e23713eff70b67fd8f70a6fe18d9933a7b58179517`;
- `gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json.sha256`:
  exact result sidecar.

Inventory `gmi-phase-6d-d1-9-ground-truth-v2-20260731T040636635Z` and attempt
`phase6d-d1-9-v2-20260731T040636645Z` bind the immutable execution-time protocol
authority recorded in Sections 13 and 14. The frozen result self-reported **Hold
— external or cleanup uncertainty prevents a complete conclusion**, with
`provider_or_network_uncertainty`. Phase 6D-D1.9.10 independently recomputed
triggered categories `[Invalid, Hold]`, rejected that self-reported terminal, and
selected:

> **Outcome 3 — Frozen v2 artifacts reconciled; self-reported Hold rejected and attempt closed as Invalid because historical product-family exclusion failed. Diagnostic eligibility not established.**

The authoritative terminal is **Invalid — protocol or evidence integrity
breach**. Primary trigger is `historical_overlap_detected`; additional supported
Invalid checks are `selection_integrity_breach`, `post_attempt_guard_failure`, and
`terminal_recomputation_mismatch`. Independent reconciliation found zero new exact-
ID overlap, zero new normalized-title overlap, and **at least two selected-case
historical product-family collisions**. It rejected the frozen inventory/result
assertions of zero historical overlap and a passing pre-live guard. No private
case, title, ID, URL, family, mapping, or rationale is disclosed here.

The inventory is an immutable invalid-attempt artifact whose sidecar validates
only its exact bytes; it does not establish valid selection or historical-overlap
authority. The result is an immutable self-reported-Hold artifact from an Invalid
attempt whose sidecar validates only its exact bytes; independent closure rejects
its terminal. All execution counts, metrics, ledger entries, cleanup facts, and
observations are invalid-attempt-only and supply no accepted provider-quality or
completeness conclusion. The attempt is consumed. Continuation and resume are
forbidden; case/result/ledger/observation reuse is forbidden; diagnostic
eligibility is not established; replacement attempt, rerun, remediation, and
further provider work are not authorized.

## 28. Phase 6D-D1.9.11 repository alignment boundary

Phase 6D-D1.9.11 records:

> **Outcome 1 — Fresh-attempt v2 Invalid closure formalized and repository authority aligned; self-reported Hold rejected; diagnostic eligibility remains not established.**

Closure-authority and artifact-identity confidence are high. Accepted provider-
quality evidence is none. This slice is docs-only and changes no frozen artifact,
sidecar, runtime, test, configuration, dependency, API, schema, provider,
analyzer, evidence path, persistence, or UI behavior. It performs no credential,
`.env`, provider-console, Twitch, OAuth, IGDB, diagnostic, continuation,
replacement-attempt, or rerun work.

The first 75,867 bytes of this file remain the immutable artifact-bound execution
protocol: Git blob `e8916657cd557a35929994835e7d96fddd7ba015`, SHA-256
`cffb94cbfd45817436e015fa69a76181126829b233f10c9d703439c35f37be3b`.
Only these closure sections follow that preserved prefix. The implementation
commit's new file blob is post-closure protocol-history document authority only;
it is not execution protocol authority, a replacement protocol, or a v3 protocol.
Future artifact authority remains bound to the historical execution blob above.

D1 remains **Valid Fail — quality thresholds failed** with `23/27` and every
original metric, threshold, denominator, and ledger unchanged. D1.2 remains Result
A only, D1.5.1 remains taxonomy-contract Pass only, D1.8 remains synthetic/fake
released-status contract Pass only, D1.9 v1 and v2 remain Invalid with observations
invalid-attempt-only, and C1 remains experimental or optional rather than primary.
There is no automatic next technical slice, new attempt, execution protocol,
diagnostic, remediation, continuation, replacement attempt, rerun, or further
provider work.

> **Stop. No diagnostic, remediation, continuation, replacement attempt, rerun, or further provider work is eligible without a separately approved read-only post-Invalid product-direction review.**
