# Phase 6D-D1.3 — Silent Unknown-to-Base Taxonomy Contract Decision

## Purpose, status, outcome, and confidence

Phase 6D-D1.3 is the canonical `docs-only / taxonomy-contract decision /
repository-authority formalization` record for the silent unknown-to-base safety
rule exposed by the completed Phase 6D-D1 checkpoint. It formalizes an already
approved decision; it does not reopen the decision, change runtime, implement a
mapper, modify tests, or authorize a live provider call.

**Outcome: Alternative B+ — Conservative product-semantic unknown with explicit
provider-conflict ambiguity notes.**

**Confidence: moderate-high.**

D1.3 itself is decision authority only. At its publication, the runtime remained
unchanged pending separate approval. The later separately approved Phase
6D-D1.4 implementation follow-through is recorded below; it implements this
contract without changing the D1.3 outcome or retrospectively making D1.3 a
runtime slice.

## Repository authority

This decision was prepared from verified GitHub pushed `main`
`13501ed580ffe54ebad4c9256ab03a3e80be54ee` (`docs: record Phase 6D-D1.2 push
status`), with sole parent `7075ed216be2e46ed7a61eb7428398753f7a9abb`
and tree `e61f49e657c60c61e08f380364960d342bd2c7c1`. The D1.2 material authority is
`7075ed216be2e46ed7a61eb7428398753f7a9abb` (`docs: close Phase 6D-D1.2 Result
A`), with sole parent `c0433340ed461e64f940a5dafb00bef852df3e79` and tree
`189a0995e0753f8f9275967e9e8d42ab97238f03`.

The linked authorities are:

- [Phase 6D-D1 checkpoint result](igdb_real_data_product_checkpoint_result.md);
- [Phase 6D-D0 checkpoint protocol](igdb_real_data_product_checkpoint_protocol_planning.md);
- [Phase 6B-B4 identity resolver runtime approval](igdb_identity_only_resolver_runtime_approval_planning.md);
- [source-intake planning index](source_intake_planning_index.md); and
- [project handoff](../PROJECT_HANDOFF.md).

Fixed `v0.8-evidence-to-decision` authority remains annotated-tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`.

## Frozen prior conclusions

Phase 6D-D1 remains **Fail**, classified as **Valid Fail — quality thresholds
failed**, with **single-operator real-data product-proxy evidence**. Its frozen
metrics, thresholds, denominators, operator worksheet, call ledger, and terminal
result are not recalculated or replaced. The safe aggregate evidence remains:

| Metric | Frozen result |
| --- | ---: |
| Name Top-1 | 22/48 |
| Name Top-3 | 26/48 |
| Name Top-5 | 26/48 |
| Exact-ID safe-terminal completion | 12/12 |
| Exact-ID correct publication | 8/12 |
| Two-or-more disambiguating groups | 26/48 |
| Unexpected unknown | 23/27 |
| Entity-status unknown contribution | 23/27 |
| Entity-class unknown contribution | 0/27 |
| Silent unknown-to-base conversions | 7 |
| Operator final correctness | 7/12 |
| `identity_response_invalid` | 23 |
| Operational completion | 60/60 |

Any one silent unknown-to-base conversion remains sufficient for Fail. The seven
conversions are taxonomy projection failures, not seven operator wrong
selections.

Phase 6D-D1.2 remains **Result A — Both compatibility corrections accepted** for
only the `exact-01` release-date receive/public-projection separation and the
`name-21` optional `game_localizations.name` handling. D1.2 was not a D1 rerun,
did not recalculate D1, did not resolve taxonomy, status normalization, or search
coverage, did not prove general IGDB quality, and did not restore C1 as the
primary happy path.

C1 remains shipped and technically available only as an experimental or optional
bounded helper, not the primary game-name-first happy-path foundation.

## D1.3-time implementation facts

Read-only inspection of the Python, FastAPI, React, cross-language fixtures, and
focused tests at D1.3 formalization established these then-current facts:

- `_GAME_TYPE_MAP` mapped provider `main game` and `game` to public
  `main/base game`.
- A missing or explicit-null `game_type`, an unrecognized label, and the then-
  recognized unsupported demo/tool-like values mapped to `unknown`.
- Public `EntityClass` already supported one `unknown` value.
- The public candidate model did not retain raw provider taxonomy.
- `ambiguity_notes` merged missing, unrecognized, and intentionally unsupported
  taxonomy into one generic note and did not distinguish all D1.3 reason
  classes.
- Name and exact-ID modes used the same candidate projection and ranking path.
- Human confirmation was and remains a volatile identity confirmation; it does
  not create a separate taxonomy decision.
- Python and TypeScript ranking were coupled to public `entity_class` and
  preferred `main/base game` over recognized non-base classes and `unknown`
  after earlier title and hint criteria.

Those facts explain why D1.3 required a later separately approved hardening; they
are historical implementation context, not the post-D1.4 runtime description.

## Phase 6D-D1.4 implementation follow-through

Phase 6D-D1.4 implements the D1.3 decision without reopening it. Backend
projection now publishes `Main Game` and generic `Game` as `unknown`; missing,
explicit-null, unrecognized, and intentionally unsupported provider types remain
`unknown`; and a `Main Game` record with `version_parent`, `version_title`, or
`parent_game` remains available as `unknown` with the conflict note. The current
IGDB adapter has no automatic positive `main/base game` path, while the public
enum retains that value for compatibility.

The exact implemented taxonomy notes are:

| Internal contract name | Exact public ambiguity-note text |
| --- | --- |
| `provider_type_missing` | `IGDB did not supply a game type; the product-facing class remains unknown.` |
| `provider_type_unrecognized` | `IGDB returned a game type not recognized by the current product taxonomy; no class was inferred.` |
| `provider_type_unsupported` | `The provider game type is intentionally unsupported by the current product taxonomy; the class remains unknown.` |
| `provider_main_unverified` | `IGDB labels this record as Main Game, but product-semantic base-game status is not independently established.` |
| `provider_game_unverified` | `IGDB labels this record as Game, but product-semantic base-game status is not independently established.` |
| `provider_metadata_conflict` | `IGDB labels this record as Main Game, but provider-supplied version or parent metadata conflicts with publishing it as a base game.` |
| `insufficient_metadata` | `The available provider metadata is insufficient for a safe product-facing class.` |

`provider_game_unverified` is the concrete implementation detail for the generic
provider `Game` case, not a public reason field. Every current unknown taxonomy
projection receives exactly one primary taxonomy note, conflict takes precedence
over unverified Main Game, and `insufficient_metadata` remains an internal
complete-contract constant without a fabricated trigger.

A private typed backend projection preserves the frozen provider-native entity
rank—Main Game / Game, including conflict, before recognized non-base before
ordinary unknown—and discards that signal before publication. React local hint
reranking uses exact repository-owned main/game/conflict note constants for the
same private ordering, recomputes only local match reasons and selection IDs, and
preserves backend ambiguity notes exactly and idempotently. The frozen 48-case
Python and frontend expected order remains unchanged.

Name and exact-ID modes share class, primary taxonomy note, conflict behavior,
and confirmation requirements. Public candidate keys, models, fixed query
fields, API envelope, twelve operations, schema `3c.3`, Model D, provider,
evidence, analyzer, and persistence boundaries remain unchanged. Automated and
Connected Chrome acceptance used only synthetic/fake transport. D1 remains
**Valid Fail — quality thresholds failed**, its metrics were not recalculated,
and no D1 rerun occurred or became approved.

## Phase 6D-D1.5.1 bounded closure and D1.6 separation

D1.5.1 later closed the already selected D1.3 contract plus D1.4 implementation
as **Pass — Taxonomy post-hardening contract accepted**. Fresh attempt
`phase6d-d1-5-1-20260730T030220709Z`, contract
`igdb_taxonomy_post_hardening_contract_checkpoint_v2`, protocol SHA-256
`a36ec8e90ada45b1b4be74f6c593bdff0c229db02b964803e588fcf484f3ef0b`, produced
repository-external artifact
`gmi_phase6d_d1_5_1_taxonomy_post_hardening_contract_checkpoint_result_v2.json`,
32,784 bytes, SHA-256
`db46b98e70d46bce4495211ba8d36eebb0993719fc4cc8eff00295bcfdf12ddc`.

Read-only reconciliation confirmed 21/21 passed and observed, zero incomplete,
16/16 taxonomy projections and exact primary notes, zero silent conversion,
provider-rank leak, or raw-`game_type` leak, fixed query/fields and twelve
operations, exact 2/2/2/2 fake Model D calls, zero live call, credential read,
repository write, or v1 reuse, and passed privacy and cleanup.

This is a **bounded technical-contract closure**. It closes the taxonomy
projection track and React local-rerank parity track. It is not real IGDB
quality, search-coverage, released-status completeness, or provider-completeness
acceptance and does not rerun or recalculate D1.

The separate canonical [Phase 6D-D1.6 released-status decision](igdb_identity_released_status_contract_decision.md)
selects explicit-current-status authority plus a conservative released-only
fallback at medium confidence. That decision governs product `entity_status`,
not `entity_class`; status MUST NOT infer class. D1.6 does not reopen D1.3,
change this taxonomy decision, or implement runtime/tests. Search coverage and
adjacent tracks remain separately gated.

## Official IGDB findings and limitations

The only current external primary source used for this formalization is the
[official IGDB API documentation](https://api-docs.igdb.com/), reviewed on
2026-07-29. The following distinctions are normative for this record.

### Officially documented facts

- `games.game_type` is a reference to the current Game Type resource, and
  `games.game_status` is a reference to the current Game Status resource.
- Deprecated `games.category` points to `game_type`; deprecated `games.status`
  points to `game_status`.
- `parent_game`, `version_parent`, and `version_title` are documented
  relationship or version-context fields.
- The documentation describes `parent_game` for DLC, expansion, or bundle
  relationships and `version_parent` / `version_title` for versions or editions.

### Repository contract and product interpretation

- Provider-native metadata describes how IGDB represents a provider record; it
  does not, by itself, decide what product entity an analyst can safely treat
  that identity as.
- Missing or null provider metadata is not a positive assertion of base-game
  status.
- Presence of parent/version metadata is safe as a negative veto on base, but is
  not sufficient positive authority to select a precise child class.

### Inference and unresolved documentation uncertainty

The official documentation does not establish that `game_type` is a complete,
final, or unambiguous product-semantic taxonomy for this project. It does not
establish that missing/null `game_type` means base game, that `Main Game`
necessarily excludes every demo, special build, tool, or other product-semantic
ambiguity, or that absence of parent/version relations positively proves base.
It also does not establish the generic provider label `Game` as a product-
semantic base-game assertion. These are documentation limitations, not claims
that IGDB violates its own contract.

No Twitch authentication detail is materially changed by this taxonomy decision.
Model D remains outside D1.3 scope.

## Evidence interpretation

D1 observed seven successfully projected cases whose frozen product-semantic
class allowed unknown but whose public class became `main/base game`. The
provider-native classification, frozen product expectation, and published
product-facing classification are different evidence layers. Their disagreement
is a taxonomy disagreement; it is not automatically an operator error.

A false unknown is visible and correctable. A false base MUST NOT be silently
published. Aggregate D1 evidence is sufficient to decide this general safety
rule without publishing private case identities or adding a repository-external
D1.3 artifact.

## Root contract conflict

IGDB `game_type` expresses how IGDB labels a provider record. This project's
`entity_class` expresses what product entity an analyst can safely treat that
identity as. D1 proves those meanings cannot be treated as equivalent for
`main/base game`.

Provider-native `game_type` is an input signal, not final product-semantic
authority. Under the selected future contract and the current C1 query, fields,
public model, and identity-only confirmation contract, there is no valid
automatic positive path to `main/base game`.

## Alternatives comparison

| Alternative | Safety | Semantic honesty | Candidate availability | Operator clarity | Scope/API impact | Testability and extensibility | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A — Provider-native authority | Fails the observed false-base condition | Overstates provider taxonomy | Preserved | Apparently simple but misleading | Smallest | Deterministic but unsafe | Rejected |
| B — Conservative product-semantic unknown | Prevents silent false-base | Explicitly exposes uncertainty | Preserved | Clear fixed reasons | Bounded; no API/schema expansion required | Deterministic and compatible with later refinement | Selected as B+ |
| C — Dual-layer taxonomy | Can preserve both layers | Strong long-term model | Preserved | Potentially clearest | Changes Python model, FastAPI contract, React types/guards/presentation, and fixtures | Extensible but exceeds minimum route | Deferred |
| D — Hold pending case-level evidence | Leaves observed failure in place | Avoids a decision but not the risk | Preserved | Unresolved | No immediate implementation | Delays a testable rule | Rejected for D1.3 |

Alternative A preserves provider fidelity but repeats the D1 silent false-base
failure and treats provider taxonomy as stronger authority than the evidence
supports. Alternative B+ prevents silent false-base, preserves candidate
availability, uses the existing `unknown` and `ambiguity_notes` surface, remains
deterministic and bounded, and requires no API/schema expansion. Its accepted
cost is more false unknown, including ordinary real base games, until an
independently approved positive assertion exists.

Alternative C's provider-native plus product-facing dual layer has long-term
value but is deferred because it widens public Python and FastAPI contracts,
React types and presentation, and cross-language fixtures. Alternative D is
rejected because aggregate D1 evidence is sufficient for the general safety
rule, private case identities are unnecessary, and delay preserves an observed
Fail condition.

## Selected decision

The selected decision is **Alternative B+ — Conservative product-semantic
unknown with explicit provider-conflict ambiguity notes**, at **moderate-high**
confidence.

The decision narrows only the provider `Main Game` / `Game` to product
`main/base game` rule. Recognized non-base mappings remain frozen for this
decision; D1.3 does not newly validate their general semantics. Dual-layer public
taxonomy remains deferred.

## Normative taxonomy contract

### Provider-native authority and positive base condition

Provider-native `game_type` **MUST** be treated as an input signal and **MUST
NOT** be treated as final product-facing taxonomy authority. Provider `Main Game`
**MUST NOT** alone produce `main/base game`. Provider `Game` **MUST NOT** be
interpreted as a product-semantic base-game assertion.

A future implementation **MAY** publish `main/base game` only when all of these
conditions hold:

1. the provider supplies an explicit recognized main-game signal;
2. current explicit provider metadata contains no material conflict;
3. an independent, explicit, separately approved product-semantic base-game
   assertion exists;
4. that assertion is deterministic, documented, and testable; and
5. that assertion is not a title suffix, LLM judgment, exact-title match,
   one-result response, exact-ID lookup, ordinary human identity confirmation,
   local hint, or absence of a relationship field.

Current C1 has no condition 3, so its valid automatic positive path under this
contract is `none`.

### Recommended public projection

| Current provider/context | Required future public `entity_class` and ambiguity |
| --- | --- |
| Explicit `Main Game`, no relation conflict | `unknown` + `provider_main_unverified` |
| Explicit `Game` | `unknown` + generic/unrecognized reason |
| Missing `game_type` | `unknown` + `provider_type_missing` |
| Explicit null | `unknown` + `provider_type_missing` |
| Unrecognized provider type | `unknown` + `provider_type_unrecognized` |
| Demo/prologue/playtest/test server/dedicated server/tool/soundtrack/bonus content | `unknown` + `provider_type_unsupported` |
| `Main Game` plus `version_parent`, `version_title`, or `parent_game` | `unknown` + `provider_metadata_conflict` |
| Insufficient current metadata | `unknown` + `insufficient_metadata` |

A missing key, explicit null, unrecognized string, generic provider `Game`, and
recognized unsupported demo/tool-like value **MUST** publish `unknown`. A future
implementation **MUST NOT** fill taxonomy from title, slug, release status,
common-sense judgment, or an LLM.

### Distinct ambiguity reasons

Public `EntityClass` **MAY** remain a single `unknown`, but deterministic
`ambiguity_notes` **MUST** distinguish at least these conceptual/internal reason
classes or fixed-note categories:

| Reason | Fixed safe meaning |
| --- | --- |
| `provider_type_missing` | IGDB did not supply a game type; the product-facing class remains unknown. |
| `provider_type_unrecognized` | IGDB returned a game type not recognized by the current product taxonomy; no class was inferred. |
| `provider_type_unsupported` | The provider type is intentionally unsupported by the current product taxonomy; the class remains unknown. |
| `provider_main_unverified` | IGDB labels this record as Main Game, but product-semantic base-game status is not independently established. |
| `provider_metadata_conflict` | IGDB labels this record as Main Game, but provider-supplied version or parent metadata conflicts with publishing it as a base game. |
| `insufficient_metadata` | The available provider metadata is insufficient for a safe product-facing class. |

These names **MUST NOT** be inferred to require a new API field, public model
member, or schema change. They **MAY** map to fixed, bounded, safe plain-text
notes.

### Explicit provider conflict

When `game_type = Main Game` and any current queried `version_parent`,
`version_title`, or `parent_game` value is present, public class **MUST** be
`unknown` and the ambiguity note **MUST** state that provider metadata conflicts
with base publication. The system **MUST NOT** guess edition, version, DLC,
expansion, or bundle. A shape-valid candidate **MUST** remain publishable.
Relationship presence **MAY** veto base but **MUST NOT** become positive
reclassification authority.

### Cross-field inference boundary

| Input | Contract |
| --- | --- |
| `game_status` | **MUST NOT** infer `entity_class` |
| Release status | **MUST NOT** infer `entity_class` |
| `parent_game` | **MAY** veto base; **MUST NOT** select a specific child class |
| `version_parent` | **MAY** veto base; **MUST NOT** select `version/edition` |
| `version_title` | **MAY** veto base; **MUST NOT** select a specific class |
| Title suffix | **MUST NOT** infer class |
| Exact title match | **MUST NOT** infer class |
| One result | **MUST NOT** infer class |
| Exact IGDB ID | **MUST NOT** infer class |
| Local release/edition hint | **MUST NOT** infer class |
| LLM/common-sense judgment | **MUST NOT** infer class |
| Absence of relations | **MUST NOT** be positive base proof |

`match_reasons` **MUST** continue to express only identity matching or ranking
basis. Taxonomy uncertainty **MUST** enter `ambiguity_notes`. Exact title match
**MUST NOT** become a base-game reason. A provider-native statement **SHOULD** be
shown transparently when the existing safe surface permits it, but **MUST NOT**
be described as a final product claim.

## Candidate availability, confirmation, and parity

Taxonomy ambiguity alone **MUST NOT** fail candidate projection. A shape-valid,
identity-usable, taxonomy-unknown candidate **MUST** remain publishable, and
`unknown` **MUST** be described as an honest successful projection rather than a
runtime failure. Malformed provider data, unsafe text, duplicate IDs, an invalid
exact-ID response, response caps, and cleanup failures **MUST** remain fail
closed. D1.3 **MUST NOT** weaken candidate-set atomicity.

Human confirmation **MUST** confirm only provider-record identity and **MUST NOT**
confirm taxonomy. A user **MAY** confirm identity while retaining
`entity_class = unknown`. Confirmation **MUST NOT** convert unknown to base or
excuse a silent conversion. Any future human taxonomy confirmation requires a
separate explicit interaction, contract, and approval.

The same provider record in name and exact-ID modes **MUST** receive the same
product-facing taxonomy projection and the same taxonomy ambiguity reason.
Exact-ID lookup improves record discovery specificity, not taxonomy authority.
Candidate IDs **MAY** differ by request or mode, but semantic projection **MUST
NOT** differ.

## Ranking boundary

At D1.3 formalization, ranking consumed public `entity_class`. The prospective
hardening **MUST NOT** silently change candidate ordering and **MUST** prove
unrelated ordering fixtures remain unchanged. D1.3 allowed a private or
transient provider-native signal to preserve frozen ordering while tightening
public projection; otherwise implementation had to stop for a separate ranking
decision.

D1.3 neither approved nor rejected the then-current ranking and did not modify
it. D1.4 later satisfied this gate with a discarded private backend signal and
exact-note frontend parity while preserving the frozen 48-case order.

## Prospective checkpoint metrics

These definitions apply only to a future separately approved checkpoint. They
**MUST NOT** retrospectively recalculate D1 or alter D1.2.

A future silent unknown-to-base conversion **MUST** be counted only when all
three conditions hold:

```text
intended candidate successfully projected
frozen product-semantic class is unknown/unsupported/ambiguous
published product-facing class is main/base game
```

The conversion still counts when the provider says `Main Game` or the operator
confirms identity.

Future unknown-allowed cases **SHOULD** mean a manifest that explicitly permits
product-semantic class unknown plus successful projection of the intended
candidate. Reporting **MUST** separate `published unknown`, `published concrete
non-base`, and `published main/base`.

A future checkpoint **MUST** separately define the entity-class expected-known
denominator and the entity-status expected-known denominator. The recommended
denominator is successfully projected intended candidates whose frozen manifest
specifies a concrete expected value for that exact dimension.

Future taxonomy metrics **SHOULD** retain three layers: provider-native observed
classification, product-semantic expected classification, and published
product-facing classification. A disagreement is a taxonomy disagreement, not
automatically operator error.

D1 official metrics remain unchanged. D1.2 remains unchanged. No retrospective
alternative official metric is introduced.

## Public/runtime impact

### D1.3-time change

D1.3 itself changed documentation authority only. At that time, one later
bounded implementation remained separately approval-gated.

### D1.4 current follow-through

D1.4 later changed only the backend IGDB taxonomy projection, its focused tests,
and the minimum React local-rerank parity helper/tests. It added exact bounded
notes and a discarded private rank without adding a public field, endpoint,
operation, query field, enum member, schema change, provider/analyzer/evidence
change, or persistence path.

### D1.7 separate status-contract follow-through

D1.5.1 later closed the D1.4 taxonomy projection and React parity tracks. Under
the separate D1.6 released-status authority, D1.7 subsequently implements the
exact case-sensitive status mapper, conservative released-only fallback, and
service-owned frozen UTC instant. D1.7 also removes the status-derived backend
and React sort-key component because D1.6 prohibits status from becoming an
ordering signal. It retains D1.4's private entity rank, taxonomy projection,
exact notes, and React note passthrough.

This later status-only ordering correction does not rewrite D1.4's historical
implementation or checkpoint evidence. There is no ranking expansion or
unrelated ordering redesign; the sole ordering effect is removal of the
forbidden status-derived key. D1.7 neither reopens the taxonomy track nor proves
real IGDB quality, search coverage, released-status completeness, or provider
completeness.

### D1.8 closure and D1.9 separation

D1.8 later accepted only the D1.7 released-status synthetic/fake technical
contract. The [historical D1.9 v1 protocol and current Invalid
closure](igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
records a later separately approved exact-ID-only real-provider status attempt
with an independent 16-case status denominator. That attempt remains **Invalid —
protocol or evidence integrity breach** and supplies no accepted provider-quality
conclusion.

Phase 6D-D1.9.3 separately formalized an [active status-specific fresh-attempt v2
protocol](igdb_released_status_fresh_attempt_v2_protocol.md). After D1.9.4 selected
**Outcome 2 — Protocol correction required**, D1.9.5 closed deterministic-
selection and pre-live contract gaps, but temporarily placed the configured/
nonblank credential check after attempt creation. D1.9.6 selected **Outcome 2 —
Protocol correction required** for that sole lifecycle blocker. D1.9.7 restores
the credential gate to the pre-attempt boundary; a failed gate creates no attempt
or result and consumes no one-final-attempt authority. D1.9.5's selection/schema/
guard work remains unchanged. This does not reopen taxonomy, reinterpret or
change the D1.5.1 taxonomy-contract Pass, recalculate D1, or change D1.4's entity
projection or remaining rank dimensions. Execution readiness remains unassessed;
only a new read-only D1.9.8 re-review is eligible, and any v2 attempt remains
separately execution-approval-gated.

### Current unchanged boundaries

The public candidate model, generic React presentation, safe envelope, exactly
twelve method/path operations, schema `3c.3`, Model D, deterministic mock
default, optional OpenAI limited to competitor-summary generation,
deterministic provider-independent analyzers, current-run `cmp-*` / `fb-*`
accepted evidence, reports/exports, persistence, privacy, retention, and fixed
v0.8 tag and Release remain unchanged.

Dual-layer public taxonomy remains deferred and is not approved by D1.3 or
D1.4.

## D1.3 implementation acceptance criteria

These criteria governed a later separately approved implementation. D1.4
satisfies them without changing their normative meaning.

### Unit projection

Unit tests **MUST** cover `Main Game` to `unknown` plus provider-main-unverified,
`Game` to `unknown` plus a generic/unrecognized reason, missing key, explicit
null, unrecognized provider label, supported unsupported values, `Main Game`
with each relation conflict, status fields not altering class, relation absence
not proving base, recognized non-base mappings remaining unchanged, no title/
LLM/one-result/exact-ID inference, and safe bounded notes.

### Name/exact-ID parity

The same synthetic provider record in name and exact-ID modes **MUST** have the
same `entity_class` and taxonomy reason. Candidate ID may differ.

### Candidate availability and atomicity

Taxonomy unknown **MUST** return success with no API error solely for ambiguity.
Malformed data **MUST** remain an atomic failure. One valid ambiguous candidate
**MUST NOT** discard other valid candidates, and no candidate may auto-confirm.

### API and stable boundaries

Tests **MUST** prove exact public candidate keys and safe envelope unchanged,
`Cache-Control: no-store`, exactly twelve operations, at most one token /
validate / Games / revoke lifecycle, no query-field change, no retry, pagination,
second query, or fallback, no schema `3c.3` change, and no evidence,
persistence, report, or export leakage. Automated tests **MUST** use fake
transports only.

### Frontend

The unchanged response shape **MUST** remain accepted. `unknown` and fixed
ambiguity notes **MUST** display. An unknown identity **MAY** be confirmed, but
confirmation **MUST NOT** alter class; the confirmed summary **MAY** show
`unknown`. No browser persistence, new request, or taxonomy-approval claim is
allowed.

### Ranking

Unrelated fixture ordering **MUST** remain unchanged. D1.4 preserved the frozen
fixture ordering under its then-current contract. D1.7 later received separate
approval to remove only the status-derived backend and React sort-key component;
all other rank dimensions and tie-breaks remain unchanged. Any further ranking
change still requires separate approval.

## Repository-external evidence boundary

D1.3 requires no repository-external case-level artifact. It does not reproduce
private game identities, raw provider data, candidate titles, raw requests or
responses, credentials, tokens, or per-case D1 material. The safe aggregate D1
evidence and the official IGDB documentation are sufficient for this decision.

## Approved and unapproved boundaries

| Approved by D1.3 | Not approved by D1.3 |
| --- | --- |
| Alternative B+ decision authority | Runtime or test implementation |
| Conservative product-semantic unknown contract | Mapper, endpoint, query, schema, or model change |
| Distinct deterministic ambiguity reason contract | New public taxonomy field or dual-layer taxonomy |
| Candidate availability and identity-only confirmation rules | Taxonomy confirmation UI |
| Name/exact-ID parity and ranking non-change gates | Ranking change |
| Prospective metric definitions | D1 recalculation or rerun |
| Eligibility to consider one later bounded backend-only hardening | That hardening itself |

D1.3 approves no source acquisition, provider expansion, live search, query
change, operation, accepted evidence, analyzer, report/export, persistence,
privacy/retention, credential access, live call, deployment, tag, or Release
action.

## Current separate approval gates

D1.5.1 closed only the bounded taxonomy projection and React local-rerank parity
tracks. D1.6 is the separate released-status decision, and D1.7 is its bounded
runtime/test implementation. Neither changes the D1.5.1 taxonomy closure or
reopens the D1.4 historical evidence.

Search coverage, provider completeness, adjacent compatibility work, any further
ranking change, a second provider, source/evidence expansion, a D1 rerun,
deployment, tag, and Release remain separately gated. No D1 metric, threshold,
or denominator was changed or recalculated.

## Legal/authority limitation

This repository record is a bounded product-taxonomy decision based on the
frozen D1 aggregate evidence, current repository behavior, and the official IGDB
documentation reviewed on 2026-07-29. It is not legal advice, does not allege an
IGDB documentation or provider defect, does not grant commercial or live-
execution permission, and does not establish a universal game taxonomy. Any
material provider-documentation, query, schema, product-role, persistence,
commercial, or live-execution change requires fresh review and separate explicit
approval.
