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

D1.3 is decision authority only. The current runtime remains unchanged, and the
current mapper continues to behave as described below until a later separately
approved bounded backend-only hardening ships.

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

## Current implementation facts

Read-only inspection of the current Python, FastAPI, React, cross-language
fixtures, and focused tests establishes these current facts:

- `_GAME_TYPE_MAP` maps provider `main game` and `game` to public
  `main/base game`.
- A missing or explicit-null `game_type`, an unrecognized label, and the current
  recognized unsupported demo/tool-like values already map to `unknown`.
- Public `EntityClass` already supports one `unknown` value.
- The public candidate model does not retain raw provider taxonomy.
- Current `ambiguity_notes` merge missing, unrecognized, and intentionally
  unsupported taxonomy into one generic note and do not distinguish all D1.3
  reason classes.
- Name and exact-ID modes use the same candidate projection and ranking path.
- Human confirmation is a volatile identity confirmation that stores the
  returned candidate locally; it does not create a separate taxonomy decision.
- Current Python and TypeScript ranking are coupled to public `entity_class` and
  prefer `main/base game` over recognized non-base classes and `unknown` after
  earlier title and hint criteria.

These are implementation facts, not a claim that D1.3 is already fixed. The
current mapper still behaves as before until a later separately approved
backend-only hardening ships.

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

Current ranking consumes public `entity_class`. Future hardening **MUST NOT**
silently change candidate ordering and **MUST** prove current unrelated ordering
fixtures remain unchanged. It **MAY** use a private or transient provider-native
signal to preserve frozen ordering while tightening public projection. If
ordering cannot remain unchanged, implementation **MUST** stop for a separate
ranking decision.

D1.3 neither approves nor rejects current ranking and does not modify it. It only
prevents taxonomy scope leakage into a later hardening.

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

### Current change

The current change is documentation authority only.

### Future hardening may modify

A separately approved future hardening may modify
`src/game_market_intel/identity/igdb.py`, focused identity tests, and possibly
internal deterministic reason handling.

### Future hardening should not require

It should not require a new endpoint or operation, query-field expansion, a new
public candidate field, an `EntityClass` enum change, an API response-shape or
schema `3c.3` change, a React type change, a provider/analyzer/evidence change,
or a persistence change.

### Current unchanged

The runtime mapper, tests, public candidate model, React presentation, safe
envelope, exactly twelve method/path operations, schema `3c.3`, Model D,
deterministic mock default, optional OpenAI limited to competitor-summary
generation, deterministic provider-independent analyzers, current-run `cmp-*` /
`fb-*` accepted evidence, reports/exports, persistence, privacy, retention, and
fixed v0.8 tag and Release remain unchanged.

Dual-layer public taxonomy remains deferred and is not approved by D1.3.

## Future implementation acceptance criteria

These criteria govern only a later separately approved implementation.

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

Unrelated fixture ordering **MUST** remain unchanged. If it cannot, the future
implementation **MUST** stop for separate ranking approval.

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

## Exact next eligible action

> A separately approved bounded backend-only taxonomy projection hardening
> candidate may now be considered against the D1.3 canonical contract.

That candidate is not approved, not implemented, and not prepared as a Codex
implementation prompt by this task. No D1 rerun is approved.

## Legal/authority limitation

This repository record is a bounded product-taxonomy decision based on the
frozen D1 aggregate evidence, current repository behavior, and the official IGDB
documentation reviewed on 2026-07-29. It is not legal advice, does not allege an
IGDB documentation or provider defect, does not grant commercial or live-
execution permission, and does not establish a universal game taxonomy. Any
material provider-documentation, query, schema, product-role, persistence,
commercial, or live-execution change requires fresh review and separate explicit
approval.
