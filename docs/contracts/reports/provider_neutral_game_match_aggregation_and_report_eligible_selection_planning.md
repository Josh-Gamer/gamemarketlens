# Phase 6G-G11 — Provider-Neutral Game Match Aggregation and Report-Eligible Selection Planning

## 1. Classification, baseline, and authority

Classification: `docs-only / planning-only / product-and-architecture contract`.

This planning authority is based on exact implementation baseline
`a33ee3ad8045ca3c687756ad8b69c0867fcef6f0` (`docs: record command-runner
proxy governance status`), tree
`db9b982c0d7b06740074b448cdcb2cc9a75e1a67`, with sole parent
`a706c16080997e7b908e9293da2549660c8a59fd`.

At this planning document's baseline, G11 implemented no runtime. It changed no
then-current Search action, provider call, React state, API operation, public or
private schema, source adapter, report, report eligibility, persistence, or history
behavior. The API at that baseline had exactly twenty method/path operations.

Authority remains deliberately split:

- [G0](../product/game_name_to_automatic_research_report_north_star_rebaseline_planning.md)
  remains the overall future product north-star authority.
- [G6](../product/phase_6g_g6_multi_source_report_coverage_and_north_star_information_architecture_planning.md)
  remains the broader multi-source coverage and North-Star information-
  architecture planning authority.
- [E5, as later clarified by G7.1](provider_neutral_progressive_identity_search_contract.md),
  remains historical authority for the bounded provider-specific identity services
  and the pre-cutover React workflow.
- [G4](../sources/selected_igdb_game_profile_automatic_report_contract.md),
  [G9B](../sources/phase_6g_g9b_explicit_steam_appid_binding_and_igdb_steam_store_two_source_report_contract.md),
  and [G10B](../sources/phase_6g_g10b_steam_user_reviews_bounded_bilingual_player_feedback_source_mvp_contract.md)
  remain selected-game report runtime authorities. The shipped
  [G11C contract](../sources/phase_6g_g11c_combined_igdb_wikidata_conflict_aware_report_foundation_contract.md)
  is execution authority for combined/partial reports. [G11D](../sources/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
  owns the current ordinary provider-neutral route and compatible profile dispatch.

G11 becomes the future planning authority only for provider-neutral identity
records, game-match aggregation, provider-neutral selected identity, report
eligibility across identity-source combinations, a future exact-QID Wikidata
profile source, and a future combined IGDB + Wikidata structured-source report.
G11A, G11B, and G11C were defined as separately approvable runtime slices.

Runtime status addendum: [Phase 6G-G11A](phase_6g_g11a_provider_neutral_game_match_aggregation_selected_identity_foundation_contract.md)
is now implemented as the approved deterministic, zero-agent isolated technical
preview. It adds only `POST /api/game-identities/matches/resolve`, bringing the API
to twenty-one operations at its delivery, and one preview-local volatile selected
identity. [Phase 6G-G11B](../sources/phase_6g_g11b_exact_qid_wikidata_profile_source_wikidata_only_report_mvp_contract.md)
is now implemented as the separately explicit exact-QID Wikidata-only report path.
It adds `POST /api/research-reports/wikidata-game-profile` as operation twenty-two,
  one allowlisted `wbgetentities` profile source, and one current response. G11C is
  now implemented as operation twenty-three with stateless combined selection
  binding, fresh exact-source revalidation, truthful one-source partial coverage,
  and conservative deterministic differences. The implemented
  [Phase 6G-G11D](../sources/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
  runtime cuts the provider-neutral owner over to the ordinary primary route,
  reuses the three existing profile-report dispatches, and carries the existing
  Steam-backed path through a volatile exact-IGDB-member binding. It adds no API
  operation, provider request shape, report schema, persistence, or history.

## 2. Planning baseline before G11A

At the G11 planning baseline, the G7.1 route was:

```text
one game-name input
→ one explicit Search games action
→ React independently calls Wikidata and configured IGDB
→ each provider owns its status
→ nonempty provider groups append in completion order
→ no cross-provider merge, deduplication, reconciliation, or ranking
→ every provider record requires explicit confirmation
```

Completion order records timing only. It is not relevance, quality, or provider
precedence. Empty, unavailable, failed, and canceled states remain provider-
specific. Current candidate rows are volatile discovery material, not evidence.

Current confirmation roles are different by design:

| Current candidate | Candidate navigation | Current confirmation result | Current automatic-report effect |
| --- | --- | --- | --- |
| IGDB | Exact candidate URL only when the validated provider slug is linkable | Creates the current title/kind/revision confirmation and the separate `SelectedAutomaticReportResearchObject` | Enables the current exact-ID IGDB-backed automatic report after a separate Generate action |
| Wikidata | Exact QID URL | Continues request-free to Advanced → Manual research | Does not create the current automatic-report object |
| Entered title | Secondary zero-request fallback | Continues request-free to Advanced → Manual research | Does not create the current automatic-report object |

The current report runtime is also narrower than G11's target:

- G4 is the IGDB-only selected game-profile report.
- G9B is the explicitly bound IGDB + Steam Store limited report.
- G10B is the explicitly bound IGDB + Steam Store + bounded bilingual player-
  feedback report.
- The local FastAPI surface at the planning baseline had exactly twenty
  method/path operations.
- There is no Wikidata report source, provider-neutral selected-game runtime,
  cross-provider identity aggregation, report history, or report persistence.

The current `ConfirmedGameIdentity` remains title, confirmation kind, and
revision only. The current `SelectedAutomaticReportResearchObject` remains an
IGDB-only provider/source-game-ID/title/selection-revision value. G11 does not
reinterpret or modify either current object.

## 3. Future target workflow and product invariant

G11 selects this future workflow:

```text
enter one game name
→ search multiple bounded identity providers
→ normalize each response into provider identity records
→ non-destructively aggregate records that may represent the same game
→ separate same-game, related-but-distinct, and unresolved records
→ show unified game matches with expandable original source records
→ user explicitly selects one selectable game match
→ create one provider-neutral selected-game identity
→ generate the best currently supported report for that selected game
→ show collected, missing, unavailable, failed, and conflicted source coverage
```

The product invariant is:

> The user selects which game, not which database.

Only a game-match result that passes deterministic game-match eligibility and is
explicitly selected by the user may enter the future automatic-report path. A
raw provider row, a possible film/novel/person result, or an unresolved non-game
row must never silently become a report object.

The target coverage is intentionally incremental:

- an IGDB-only selected game has an IGDB-backed report path;
- a Wikidata-only selected game has the separately explicit G11B Wikidata-backed
  report path inside the technical preview;
- an IGDB + Wikidata selected game has the explicit G11C combined/partial
  structured-source technical-preview report;
- an optional explicit Steam binding may add Store and bounded review dimensions;
- report coverage is derived from separately reacquired and revalidated sources;
- search metadata itself never becomes report evidence.

## 4. Three-layer identity object model

The three layers below must remain distinct. None is an alias for another.

### 4.1 Future `ProviderIdentityRecord`

`ProviderIdentityRecord` represents one normalized record returned by one
identity-discovery provider. It is not a confirmed game.

| Planned field | Meaning and boundary |
| --- | --- |
| `record_id` | Internal deterministic ID for this normalized record inside one aggregation revision |
| `provider` | Provider discriminator; initially current IGDB or Wikidata only |
| `provider_record_id` | Exact provider-native ID, retained as source-specific identity context |
| `display_title` | Safely projected provider title; not cross-provider canonical truth |
| `aliases` / `localized_titles` | Ordered values only when supplied and safely projected by that provider |
| `entity_url` | Optional candidate-specific validated navigation URL; never a fetched report source |
| `release_context` | Optional source-local dates/years/status context with precision retained |
| `organization_context` | Optional provider-local developer/publisher context |
| `platform_context` | Optional ordered provider-local platform context |
| `entity_class` / `entity_status` | Optional provider-local taxonomy/status; no cross-provider equivalence is implied |
| `external_identifiers` | Optional allowlisted provider-supplied identifiers, namespaced by identifier system |
| `provider_relation_context` | Provider-native parent/version/edition/relation values without cross-provider reinterpretation |
| `description` | Optional bounded discovery prose, explicitly untrusted as a factual profile |
| `provenance` | Provider, discovery method, attribution/licensing context, and request-local observation metadata |
| `search_ordinal` / `provider_order` | Original order needed for inspection and deterministic tie-breaking |
| `matching_projection` | Python-owned normalized comparison tokens and typed comparison fields; it never overwrites source values |
| `raw_record_available` | Internal request-lifecycle marker only; raw payload is adapter-scoped and discarded after strict projection |

The future record contract freezes these rules:

- records are request-scoped, volatile identity-discovery material;
- records are not accepted evidence, report Source Records, selected games, or
  automatic confirmations;
- missing values are uncertainty, not an automatic conflict;
- provider-specific fields must not be presented as cross-provider unified fact;
- every valid normalized record remains available for original-record expansion;
- raw provider payloads never enter the public response, agent input, storage,
  report core, logs, or history.

### 4.2 Future `GameIdentityMatch`

`GameIdentityMatch` is a non-destructive view over one or more provider records
that may represent one selectable game. It does not erase its members.

| Planned field | Meaning and boundary |
| --- | --- |
| `match_id` | Deterministic ID derived from the aggregation revision, classification, and sorted member record IDs |
| `display_title` | Deterministically selected presentation title; not a new evidence fact |
| `member_record_ids` | Frozen ordered references to the original normalized provider records |
| `match_classification` | `strong_match`, `possible_match`, `single_source`, `related_but_distinct`, or `unresolved` |
| `game_likeness` | `likely_game`, `uncertain`, or `likely_non_game` |
| `match_reasons` | Ordered deterministic reason codes plus separately labeled optional assistive reasons |
| `ambiguity_notes` | Safe explanation of missing, conflicting, or insufficient identity context |
| `relation_notes` | `same_game`, `related_but_distinct`, or `unresolved_relation` relationships to other matches |
| `source_badges` / `source_links` | Provider membership and candidate-specific navigation without evidence meaning |
| `selectable` | Python-owned eligibility result and reason; only selectable matches receive the primary Select action |
| `ranking_inputs` | Visible deterministic tier, provider ordinals, evidence-strength class, and stable tie key; no hidden percentage |
| `aggregation_revision` | Request-local revision that owns this immutable aggregate result |
| `original_records` | Expandable references or embedded normalized records in their original provider order |

`related_but_distinct` never authorizes a base game and its edition, remake,
remaster, DLC, or bundle to share one selected identity. It can classify a
distinct selectable match relative to another match, or a non-selectable
relationship presentation, while the distinct works keep separate match IDs.

Aggregation means grouping, not deletion. “Duplicate removed” is prohibited
language when the original record remains part of the result. Likely-non-game,
unresolved, and safely unaggregated records may move to a secondary area, but
they must remain inspectable.

### 4.3 Future `SelectedGameIdentity`

`SelectedGameIdentity` represents the user's explicit choice of one game match.
It is scope authority, not evidence.

| Planned field | Meaning and boundary |
| --- | --- |
| `selected_match_id` | Exact selected match from one immutable aggregation result |
| `display_title` | User-visible selected title for scope and continuity |
| `member_source_references` | Frozen provider plus provider-native ID references from the selected match |
| `igdb_source_game_id` | Optional exact IGDB ID only when a selected member supplies it |
| `wikidata_qid` | Optional exact QID only when a selected member supplies it |
| `selection_revision` | App/session-owned monotonic revision incremented for every explicit selection |
| `aggregation_revision` | Exact immutable aggregation revision from which selection occurred |
| `explicit_user_confirmation` | Required marker proving a user action created this selection |
| `source_coverage_capability` | Deterministic projection of identity-selectable, runtime-supported, coverage-available, and generation-ready states |
| `ownership` | Volatile single-session owner; no URL, browser storage, Project Record, cache, or history persistence |
| `invalidation_reason` | Safe reason when search, source membership, selection, clear, reset, or incompatible binding replaces it |

The selected identity never imports search prose into a report, never inserts
provider metadata into Custom Analysis, and never confers factual acceptance.
Title equality alone is insufficient authority for an exact provider source.

## 5. Aggregation ownership decision

G11 compares three future ownership options:

| Criterion | React-only aggregation | Backend orchestration and aggregation | React fan-out then backend reconciliation |
| --- | --- | --- | --- |
| Authoritative validation | Split between TypeScript UI and provider clients | One strict Python validation boundary | Provider responses cross a second client/server trust boundary |
| Future provider count | React complexity grows per provider | Bounded service owns configured provider set | React fan-out and reconciliation payload both grow |
| Deterministic matching | Duplicated or UI-owned domain policy | Shared Python/domain policy | Domain policy is backend-owned but inputs are client-composed |
| Optional agent assistance | Harder to isolate from presentation state | Bounded server-side projection and validator | Possible, but trust input is assembled by React |
| Credential/provider isolation | React still calls local routes separately | Backend contains all provider/credential behavior | React remains orchestration-aware |
| Stale-response handling | Multiple frontend generations | One request revision plus server cancellation | Two-stage frontend generation and reconcile lifecycle |
| Request count | Two current local calls | One local aggregate call coordinating bounded providers | Current calls plus one reconciliation call |
| Partial-provider failure | Progressive but UI policy-heavy | Per-provider terminal states in one response | Reconcile request may be blocked or repeated after partial results |
| Testability | UI-heavy matrix | Domain, service, API, and UI layers can be tested independently | Requires cross-stage fixture orchestration |
| Progressive UX | Natural provider status progression | Status presentation is progressive only if separately designed; final matches can remain atomic | Progressive providers but delayed reconcile step |
| Public API complexity | No new operation, more frontend contract | One strict new operation | One new operation plus reuse of both provider response contracts |
| Trust boundary | Browser owns grouping authority | Backend owns grouping; React owns presentation and selection | Browser selects reconciliation inputs |
| Original-record preservation | Possible but UI discipline-dependent | Required by response validator | Possible but duplicates response material across calls |

G11 selects:

> Backend-owned aggregation service and strict response contract, with React
> owning presentation and explicit user selection.

The planned ordinary-search operation is:

```text
POST /api/game-identities/matches/resolve
```

Its future responsibilities are bounded to one game-name request plus approved
hints, coordination of current bounded identity services, per-provider terminal
status, strict record normalization, deterministic aggregation, optional bounded
ambiguity-assistance input/output validation, and a no-store response containing
provider statuses, provider records, unified matches, warnings, and safe errors.
It performs no report generation or persistence.

Current provider-specific operations remain compatibility and Advanced paths and
retain their independently bounded contracts. G11A must not silently delete
them. The then-current twenty-operation inventory remained unchanged by this
planning slice; any later operation change required a separately approved runtime slice
and an exact updated route-inventory gate.

## 6. Deterministic-first matching contract

Deterministic rules always run before any optional agent contribution. Python
owns hard matches, hard conflicts, record preservation, selectability, match IDs,
and final tier ordering.

| Signal or case | Deterministic treatment | Maximum same-game effect | Notes |
| --- | --- | --- | --- |
| Shared allowlisted external identifier | Strong positive unless an explicit incompatible entity/relation conflict exists | `strong_match` | Identifier system and value must both match exactly |
| Exact canonical-title match | Positive but insufficient alone | `possible_match` | Never `strong_match` by title alone |
| Alias or localized-title match | Positive but insufficient alone | `possible_match` | Preserve language and provider provenance |
| Release-year agreement | Strengthens an existing title/alias candidate | `possible_match` without stronger identifier | Precision differences remain visible |
| Developer or publisher agreement | Strengthens an existing candidate | `possible_match` without stronger identifier | Organization names require bounded normalization; no invented equivalence |
| Platform overlap | Weak supporting signal | `possible_match` | Platform absence or differing coverage is not automatically conflict |
| Provider-native version or parent relation | Obey exact source-local relation semantics | Relation-specific | A distinct-version relation blocks silent same-game merge |
| Missing metadata | Neutral uncertainty | No promotion or demotion by itself | Missing is not conflict |
| Explicit conflicting metadata | Classify soft or hard under an allowlisted conflict taxonomy | Hard conflict blocks aggregation | Source-specific values remain inspectable |
| Same title, different game | Keep separate matches | No merge | Differing stable IDs plus incompatible year/developer context is a hard separation case |
| Original and remake | `related_but_distinct` | No merge | Separate selectable matches when each is game-like |
| Original and remaster | `related_but_distinct` by default | No merge by default | Same selectable work requires an explicit future allowlisted relation contract |
| Port and original release | `unresolved_relation` or `related_but_distinct` by default | No merge by default | `same_game` is allowed only when an exact relation contract proves one selectable work |
| Edition or version | `related_but_distinct` by default | No merge by default | Entitlement/content differences remain visible |
| DLC or expansion | `related_but_distinct` | No merge | Never inherits base-game selectability |
| Bundle | `related_but_distinct` | No merge | Containment is not game identity |
| Franchise or series relation | Relationship note only | No merge | Same franchise is not same game |
| Likely non-game result | Preserve in secondary results | Non-selectable | Never silently discarded or converted into a game |

Additional frozen rules are:

1. A strong shared identifier can support `strong_match`; title equality cannot.
2. The current lightweight Wikidata label/description usually supports only
   `possible_match` or `single_source` unless another reliable shared identifier
   is present.
3. Missing metadata is uncertainty. Explicit incompatible metadata is conflict.
4. A hard conflict cannot be overridden by similarity, provider order, agent
   suggestion, or user-visible ranking.
5. Original provider order remains inspectable even when unified ranking differs.
6. Unified ranking is deterministic before any optional assistive hint.
7. No public or private hidden confidence percentage is part of the contract.
8. Deterministic reason codes and conflict classes must be enumerated and tested
   in G11A before production use.

## 7. Version, edition, and related-record model

G11 freezes three relation outcomes:

- `same_game`: records can be members of one selectable match because an
  allowlisted deterministic rule establishes the same selectable work;
- `related_but_distinct`: records describe related works or products and must
  not be selected as one game;
- `unresolved_relation`: available context cannot safely choose either outcome.

Provider-native parent/version relations stay source-specific. Related records
may appear together visually, but each distinct likely-game work keeps a separate
match and Select action. An agent cannot convert `related_but_distinct` or a hard
conflict into `same_game`.

| Synthetic relation | Default future result | Why |
| --- | --- | --- |
| Base game vs Deluxe Edition | `related_but_distinct` | Edition entitlement/content may differ |
| Original vs remake | `related_but_distinct` | Different work/version lineage |
| Original vs remaster | `related_but_distinct` | Title similarity does not prove one selectable work |
| PC port vs original release | `unresolved_relation` until an allowlisted exact relation proves sameness; otherwise `related_but_distinct` | Platform release semantics vary by provider |
| DLC vs base game | `related_but_distinct` | Add-on is not the base game |
| Standalone expansion vs base game | `related_but_distinct` | Standalone product remains separately selectable |
| Bundle vs contained game | `related_but_distinct` | Containment is not identity |
| Sequel with similar title | `related_but_distinct` | Series relation is not same-game identity |
| Same title, different year/developer | Separate matches with a hard conflict note | Explicit incompatible context blocks merge |

The UI must explain why records were not merged and keep every original source
record expandable.

## 8. Bounded agent-assisted ambiguity policy

### 8.1 Mandatory deterministic baseline

- Aggregation must work without an agent.
- Deterministic results remain publishable when assistance is absent or fails.
- Python/domain code owns hard matches and hard conflicts.
- An agent is never the sole authority for exact source IDs, same-game truth,
  selectability, selected identity, or report coverage.

### 8.2 Allowed future role

Only a bounded normalized projection of the deterministic ambiguous subset may
enter an assistive call. It may include namespaced IDs, titles/aliases, typed
year/organization/platform/relation fields, deterministic reason codes, and a
bounded discovery-description excerpt explicitly labeled untrusted. It excludes
raw provider payloads, credentials, tokens, private data, and report evidence.

Allowed structured outputs are:

- `possible_same_game`;
- `related_but_distinct`;
- `likely_non_game`;
- `uncertain`;
- bounded reason codes and safe explanation drafts.

An assistive result may recommend grouping for ambiguous records, recommend
secondary presentation, explain possible sameness or relation, or supply a
secondary ordering hint only within a deterministic-safe tier.

### 8.3 Forbidden future role

An agent must not delete a record; invent an ID, URL, metadata, or relationship;
override a hard match or conflict; confirm a game; select report sources; resolve
factual conflict; browse or call tools; use model memory as evidence; convert
description prose into a trusted fact; publish confidence percentages; or
silently suppress uncertainty.

### 8.4 Selected rollout and execution bounds

G11A is selected as a deterministic MVP with zero agent calls. A separately
approved G11A-family follow-through may activate the already modeled assistance
seam only after a checked-in synthetic evaluation proves that record retention,
hard-conflict rejection, failure fallback, and deterministic ordering remain
unchanged.

Any later activation is limited to zero or one call per explicit aggregated
Search, only when a nonempty deterministic ambiguous subset exists. It uses
structured output, `store=False`, no tools/web, fixed record/text byte caps, no
retry, repair, fallback, or second call, deterministic validation, and a safe
warning on absence, timeout, provider failure, or invalid output. Failure leaves
the deterministic matches byte-for-byte unchanged.

## 9. Unified result presentation and publication timing

Provider status is progressive. For each configured provider React shows one of:
`searching`, `completed`, `empty`, `unavailable`, `failed`, or `canceled`.
Provider failure remains isolated and source-specific.

G11 selects a bounded terminal-provider aggregation barrier for selectable
matches:

- provider status updates may appear progressively;
- unified selectable matches publish only after every configured provider reaches
  a terminal state or the overall bounded deadline expires;
- a partial provider failure does not block safe results from another provider;
- users never select against a provisional list that can silently merge or
  reorder beneath them.

The primary future list is organized by game match, not provider group. Each
match shows display title, source badges, candidate-specific links, safely
available release/developer/platform context, match classification, grouping
reasons, ambiguity/relation warnings, a Select action only when selectable, and
expandable original provider records.

A secondary **Ambiguous and other results** area preserves unresolved,
likely-non-game, related-but-distinct, and safely unaggregated records. It is
accessible by keyboard, announces result counts and provider failures, and never
hides a record merely because it is non-selectable.

## 10. Partial-provider failure contract

| Terminal outcome | Match publication | Selection | Required user-visible state |
| --- | --- | --- | --- |
| Both providers succeed | Aggregate all valid records | Safe selectable matches allowed | Both completed plus unified coverage |
| IGDB succeeds, Wikidata empty | Publish IGDB-derived matches | Safe likely-game single-source matches allowed | Wikidata empty; no multi-source implication |
| Wikidata succeeds, IGDB unavailable | Publish Wikidata-derived matches | Safe likely-game single-source matches allowed, but runtime report support remains phase-dependent | IGDB unavailable and current/future report capability distinguished |
| One provider fails | Preserve and aggregate the other provider's valid records | Safe matches remain selectable | Source-specific error and partial identity coverage |
| One provider times out | Treat timed-out provider as terminal unavailable/failed under the frozen G11A taxonomy | Safe other-provider matches remain selectable | Deadline and incomplete-provider warning |
| One provider canceled | Preserve terminal results from the other provider | Safe other-provider matches remain selectable | Canceled source state; no retry |
| Both empty | Publish no match | No selection | Empty state plus manual fallback |
| Both fail | Publish no match | No selection | Both safe errors plus manual fallback |
| Agent unavailable | Publish deterministic results unchanged | Deterministic selectability unchanged | Optional safe assistive-warning only after an assisted slice exists |
| Agent returns invalid output | Reject the complete assistive result | Deterministic selectability unchanged | No repair/retry; deterministic results remain |

No provider result becomes accepted evidence, no report request begins during
Search, and a partial identity result must not be described as complete multi-
source agreement. There is no automatic provider fallback request.

## 11. Report eligibility and coverage model

The future UI and service must expose four distinct decisions:

| State | Question answered | Owner |
| --- | --- | --- |
| `identity_selectable` | Is this match safely game-like and unambiguous enough for explicit selection? | Deterministic aggregation policy |
| `runtime_report_supported` | Does the shipped runtime currently support a report path for this selected source combination? | Capability registry/versioned service policy |
| `source_coverage_available` | Which exact selected profile sources can be attempted after reacquisition? | Selected identity plus configured provider availability |
| `report_generation_ready` | Are confirmation, revision, configuration, binding, and current source prerequisites valid now? | Report preflight |

These states must never collapse into one `eligible` boolean.

| Selected identity | Current baseline | Target behavior and gate |
| --- | --- | --- |
| IGDB-only | Current G4 profile report is supported through the current IGDB-only selection | Remains IGDB-backed under provider-neutral selection after separately approved integration |
| Wikidata-only | G11B supports an explicit preview-local exact-QID current-response report | Wikidata-backed profile report; no primary-route cutover |
| IGDB + Wikidata | G11C supports an explicit combined/partial current-response report | No primary-route cutover; conflicts and coverage remain visible |
| Any runtime-supported selected game + explicit Steam binding | Current binding requires the IGDB selection and can add Store/review dimensions | Future attachment is revision-bound to provider-neutral selection and remains explicit |
| One selected profile source fails on report reacquisition | G11C may publish explicit partial coverage when one validated source remains | Never treat the remaining source as a fallback or truth winner |
| All selected profile sources fail | No report | Fail without report, Markdown, JSON, facts, or claims |

Every safely selected game match must eventually have a report path, but that is
a staged product target rather than current runtime truth. Search result metadata
is not report evidence. Report generation reacquires exact provider entities and
creates separate validated Source Records. Selection never guarantees source
truth, source availability, or report completeness.

Coverage must distinguish collected, unavailable, failed, missing, and conflicted
sources. One provider must not silently substitute for another. Source conflicts
remain visible unless deterministic authority explicitly exists. An agent cannot
choose factual truth between IGDB and Wikidata, and two structured databases do
not automatically constitute independent triangulation.

## 12. Future exact-QID Wikidata report-source seam

G11 defines but does not implement a bounded exact-QID Wikidata selected-entity
structured profile source.

The current `wbsearchentities` response remains discovery-only. Its QID, label,
and description do not become report facts. Only an explicit selected-game
confirmation followed by an explicit Generate action may start future report
acquisition.

The future source boundary is:

- one separately approved exact-QID entity request;
- no broad SPARQL search in the initial source slice;
- a strict property allowlist, fixed response/time/byte bounds, redirects
  disabled, and no retry unless separately approved;
- raw entity response discarded after deterministic projection;
- deterministic structured projection before any report stage;
- community-maintained / CC0 attribution and no official developer/publisher
  statement implication;
- missing properties remain missing and are never completed from model memory;
- a Wikidata Source Record remains separate from an IGDB Source Record;
- source-local conflicts remain visible.

The implemented G11B property families are labels/aliases, description,
instance/type, release date, developer, publisher, platform, genre,
series/franchise, game mode, official website, external identifiers, and
version/edition relationships. This list does not approve any property ID or
public field.

G11B.1 retains those exact property families and the primary request. For the
seven item-valued families only, it resolves a stable prefix of at most 32 unique
linked QIDs through one optional same-source labels-only batch. Exact QIDs and
entity URLs remain canonical, unresolved values fall back to QIDs, and the
composite remains one source rather than independent triangulation. This bounded
readability correction is the G11C human-readable source-local comparison
prerequisite; it does not implement combined comparison.

Before G11B implementation, official Wikidata documentation was reviewed to
freeze the exact allowlisted property IDs and select bounded `wbgetentities`
transport. G11 did not fabricate those IDs or preselect the
transport from memory.

## 13. Future combined IGDB + Wikidata report seam

G11C must reacquire each selected exact provider entity through its own bounded
adapter. Search records never cross the report publication boundary.

The planned combined request carries the selected match ID, aggregation revision,
selection revision, frozen provider/native-ID member references, the requested
bounded report preset, and any optional Steam binding plus binding revision. The
backend must validate exact membership and revision compatibility before it
reacquires sources; a title string is never sufficient request authority.

The future combined seam freezes:

- canonical Source Record order for evaluation: IGDB profile, Wikidata profile,
  explicitly bound Steam Store, then explicitly requested bounded Steam review
  strata;
- order is presentation/contract order, not source priority or truth precedence;
- source-local deterministic observations and attribution;
- explicit conflict groups containing the disputed field/role and each source-
  local observation;
- no silent conflict winner and no agent conflict resolution;
- one combined coverage summary;
- minimum one validated profile source for any publication;
- partial-source publication only when the preset permits it and every missing or
  failed selected source is explicit;
- top findings and claims must resolve through facts to their exact Source Record;
- a conflict finding may cite both source-local observations but must not imply a
  resolved value;
- `independent_triangulation` remains false unless a later evidence-role contract
  proves genuine independence;
- optional Steam binding attaches to the provider-neutral selection revision;
- abort and stale-result rules follow exact selected identity and binding
  revisions;
- output remains current-response-only unless a later history slice changes it.

The suggested Source Record ordering must be revalidated in G11C against the
then-current public response and presenter. G11 does not change current report
bytes or source order.

## 14. Selection revision and invalidation

- Every explicit match selection increments an App-owned monotonic selection
  revision.
- Selecting the same displayed title again is still a new selection.
- Member record IDs and provider-native references are frozen for that revision.
- Later search results cannot mutate an already selected match.
- New Search, Change game, Clear, Reset, or identity replacement invalidates the
  selected identity and aborts stale bound work.
- An incompatible report result is cleared.
- A compatible prior result during pending/failure follows current G10B.2
  continuity only when exact source identity, selection revision, and binding
  revision remain compatible.
- Steam binding attaches to one selected-game revision. Changing selected source
  membership invalidates it.
- Selection has no URL/history, browser-storage, Project Record, cache, or report-
  history persistence.
- Manual Intake drafts and Project Records never recreate or auto-select it.

## 15. Delivery decomposition

| Phase | Classification | User outcome | Primary-route status |
| --- | --- | --- | --- |
| Phase 6G-G11A — Provider-Neutral Game Match Aggregation and Selected-Identity Foundation | implemented backend-and-frontend bounded runtime foundation / current IGDB + Wikidata identity providers / normalized records / non-destructive deterministic aggregation / zero agent or LLM calls / no report-source expansion | Inspect unified matches and explicitly select a provider-neutral game identity in an isolated technical preview | G7.1 remains the current primary route; no cutover |
| Phase 6G-G11B — Exact-QID Wikidata Profile Source and Wikidata-Only Report MVP | implemented backend/report-source/frontend bounded runtime / exact selected QID / one strict community-maintained structured source / deterministic projection / Wikidata-only automatic profile report | Generate a bounded Wikidata-only profile report from an explicitly selected exact QID | Preview/report path only; no general primary-route cutover |
| Phase 6G-G11B.1 — Bounded Wikidata Linked-Item Label Resolution and Readability Hardening | implemented backend/report-source hardening / at most one 32-ID same-source labels-only batch / deterministic requested-language-English-QID fallback | Read linked item values as safe labels plus retained QIDs when available, with QID-only fallback | Same G11B preview/report path; no cutover |
| Phase 6G-G11C — Combined IGDB + Wikidata Conflict-Aware Report Foundation | implemented Advanced-tools bounded runtime / provider-neutral selected game / two separate structured profile sources / partial coverage / visible differences | Explicitly generate a conflict-aware combined or partial current-response report | Technical preview only; no cutover or Steam migration |
| Phase 6G-G11D — Provider-Neutral Primary-Route Cutover and Steam-Binding Continuity | implemented frontend-led bounded runtime plus narrow capability/error alignment / one ordinary provider-neutral state owner / existing profile dispatches / exact-IGDB-member Steam binding | Search, select, generate, inspect, download, and optionally bind Steam through one ordinary game workspace | Provider-neutral primary owner; no new operation, schema, source, persistence, or history |

### 15.1 G11A execution contract

| Dimension | Planned boundary |
| --- | --- |
| User problem | Current results are provider rows, so users must reason about databases rather than games |
| Production scope | New backend aggregation operation, strict normalized records/statuses/matches, deterministic grouping, original-record expansion, provider-neutral volatile selection, revision/invalidation, isolated technical preview |
| API impact | Add `POST /api/game-identities/matches/resolve`; retain both provider-specific operations as compatibility/Advanced paths; update exact inventory only in the approved implementation |
| Schema impact | New strict identity-match request/response and internal three-layer models; no report schema or current identity-model reinterpretation |
| Provider/source impact | Coordinate only the current bounded IGDB and Wikidata identity services; no report Source Record and no new provider |
| Privacy/retention | No-store, request-scoped raw responses, volatile normalized records/matches/selection, no browser storage or persistence |
| Tests | Fake-only normalization, deterministic decision matrix, record-preservation, hard-conflict, partial-provider, stale-revision, API inventory, React selection/focus tests |
| Browser gates | Isolated preview at keyboard, 320/390/640 reflow, and real Chrome 200%; no live-provider acceptance in the implementation gate unless separately approved |
| Prerequisites | Separate runtime approval; exact bounds/reason-code taxonomy; provider-service cancellation contract; synthetic fixture matrix; public response cap |
| Non-goals | Agent execution, Wikidata report source, combined report, primary-route replacement, persistence, history, accepted evidence |
| Go/no-go | Go only if every valid record remains inspectable, match IDs/order are deterministic, partial failure is safe, no Wikidata-only result appears report-ready, and the current G7.1 route remains intact |

At their respective deliveries, G11A, G11B, and G11C remained an isolated
technical preview/internal foundation and did not replace G7.1. G11D later
completed that separately approved primary-route cutover without changing their
provider, source, operation, or report-core contracts.

### 15.2 G11B execution contract (implemented)

| Dimension | Implemented boundary |
| --- | --- |
| User problem | A safely selected Wikidata-only game has no automatic-report path |
| Production scope | Exact selected QID, one bounded community-maintained structured profile source, deterministic projection, separate Source Record, Wikidata-only current-response profile report and explicit scope UI |
| API impact | One exact-QID current-response report operation, `POST /api/research-reports/wikidata-game-profile`; exactly twenty-two total operations |
| Schema impact | Strict private Wikidata projection and source-local fact contract; public report compatibility must be proven without changing current schemas unless G11B explicitly approves a versioned change |
| Provider/source impact | One exact-QID primary request plus G11B.1's at-most-one bounded same-source labels-only batch; no SPARQL broad search, recursive expansion, provider fallback, or IGDB combination |
| Privacy/retention | Raw entity bytes request-scoped and discarded; no-store current response; no identity/report persistence or history |
| Tests | Official-shape fake fixtures, exact-QID/allowlist/size/time/redirect failure cases, deterministic projection, missing-property behavior, Source Record and claim support, API inventory and current-route compatibility |
| Browser gates | Wikidata-only scope, Generate/preflight/failure/download/evidence inspection, keyboard/focus/reflow/real Chrome 200% |
| Prerequisites | Completed official documentation review; fixed property IDs; `wbgetentities`; attribution text; response budget; separately approved live acceptance protocol if desired |
| Non-goals | Combined-source conflicts, SPARQL search, provider-wide quality claim, history, persistence, source credibility score |
| Go/no-go | Go only if exact-QID acquisition is bounded, every public fact resolves to the Wikidata Source Record, missing fields remain missing, and no current search record is reused as evidence |

### 15.3 G11C execution contract

The earlier broad primary-route-cutover proposal in this planning document was
narrowed by the approved final execution contract. The shipped
[G11C runtime contract](../sources/phase_6g_g11c_combined_igdb_wikidata_conflict_aware_report_foundation_contract.md)
is authoritative wherever this older planning text conflicts with it.

| Dimension | Planned boundary |
| --- | --- |
| User problem | A selectable combined IGDB + Wikidata match needs one truthful conflict-visible current-response report |
| Production scope | Advanced-tools technical preview only; stateless binding, exact-source reacquisition, explicit partial coverage, and conservative conflict groups |
| API impact | One new `POST /api/research-reports/igdb-wikidata-game-profile` operation; G4/G11B/G9B/G10B remain unchanged |
| Schema impact | One operation-specific outer `selected_igdb_wikidata_research_report_v1`; the nested public automatic-report schema remains unchanged |
| Provider/source impact | Exact-ID IGDB then exact-QID Wikidata within one bounded source stage; no Steam attachment or additional source family |
| Privacy/retention | Current-response-only, no-store, raw source discard, volatile selection/binding, no history/persistence |
| Tests | One/two-source success, every partial/failure pair, conflicts, source order, no false triangulation, top-finding support, stale selection/binding, route migration and compatibility |
| Browser gates | Advanced preview selection, partial/failure continuity, conflict/evidence inspection, downloads, focus, 320/390/640 reflow, real Chrome 200% |
| Prerequisites | G11A deterministic foundation; G11B exact-QID source; G11B.1 bounded linked-item readability; frozen conflict schema; current G4/G9B/G10B compatibility map; bounded orchestration and cancellation contract |
| Non-goals | Primary-route cutover, Steam binding migration, agent assistance, report history, latest-five retention, additional source families, factual conflict resolution, market inference, auth/deployment/multi-user behavior |
| Go/no-go | Deliver only if combined capability truth is exact; one-source partial publication is explicit; zero validated sources publish nothing; and all prior routes remain compatible |

## 16. Synthetic decision examples

All names and IDs below are fictional test data, not claims about real games or
providers.

| # | Synthetic input | Deterministic result |
| --- | --- | --- |
| 1 | IGDB-synthetic record and Wikidata-synthetic record share one allowlisted external ID for “Project Lantern” | `strong_match`; both original records remain expandable |
| 2 | Two records have only the exact title “Project Harbor” | `possible_match`, never strong |
| 3 | Exact “Project Cedar” title plus compatible year and developer | Stronger deterministic `possible_match`; no confidence percentage |
| 4 | Exact “Project Meridian” title but incompatible year and developer | Separate matches with hard-conflict notes |
| 5 | “Project Vale” base game and “Project Vale Deluxe Edition” | Separate `related_but_distinct` matches |
| 6 | “Project Ember” original and “Project Ember Remade” | Separate `related_but_distinct` matches |
| 7 | One game-like IGDB-synthetic record only | Selectable `single_source`; current IGDB capability may be projected truthfully |
| 8 | One likely-game Wikidata-synthetic record only | Selectable `single_source`; G11B report support is true while readiness remains explicit-action dependent |
| 9 | Search rows classified as likely film, novel, or person | Preserved as non-selectable secondary records |
| 10 | Wikidata unavailable and IGDB succeeds | IGDB matches publish with partial identity coverage |
| 11 | IGDB unavailable and Wikidata succeeds | Wikidata matches publish; selectable likely-game records expose G11B report support |
| 12 | Agent suggests merging same-title records that have a deterministic hard conflict | Suggestion rejected; deterministic separate matches remain |
| 13 | Agent unavailable | Deterministic match bytes, order, and selectability remain unchanged |
| 14 | Selected combined match; IGDB reacquisition fails and Wikidata validates | G11C may publish a Wikidata partial with explicit missing IGDB coverage |
| 15 | Selected combined match; both profile sources fail | No Source Record, report, Markdown, JSON, fact, or claim publication |

Additional relation fixtures must cover PC port, remaster, standalone expansion,
bundle containment, sequel similarity, missing metadata, source-order reversal,
and duplicate-title provider completion order.

## 17. Privacy, retention, and trust boundaries

- Provider search responses are request-scoped; raw responses are not persisted.
- Normalized provider records, matches, and selected identity are volatile.
- No browser storage, Project Record, report history, identity cache/index,
  cross-user state, or background job is introduced.
- Agent input contains no credentials, tokens, raw provider payload, browser/account
  state, private local path, or report evidence.
- Candidate links are navigation context and are not fetched as evidence.
- Report sources are separately reacquired and validated after explicit Generate.
- Manual title remains user-supplied scope, not provider identity evidence.
- Provider record text never becomes accepted evidence or Custom Analysis input.
- No user account, Cookie, session, browser profile, provider dashboard, or private
  artifact is accessed by this planning slice.

## 18. Explicit current non-goals and deferrals

At its planning baseline, G11 changed none of the following then-current contracts:

- the then-current twenty-operation API;
- E5 React fan-out and completion-ordered provider groups;
- G7.1 role labels, candidate links, and manual fallback;
- IGDB query/fields/request behavior or Wikidata `wbsearchentities` request;
- current provider count, identity models, `ConfirmedGameIdentity`, or
  `SelectedAutomaticReportResearchObject`;
- G4, G9B, G9B.2, or G10B report/handoff behavior;
- public/private schemas, prompts, models, call budgets, report bytes, persistence,
  history, WebExtension, frontend, backend, auth, deployment, or multi-user state;
- live-provider acceptance.

G11A has now frozen its exact runtime models, limits, reason codes, allowlisted
Wikidata crosswalk, relation taxonomy, and 12-hex IDs in the implementation
contract. The following remain explicit later decisions or prerequisites:

- exact Wikidata property IDs and EntityData versus `wbgetentities` transport;
- live provider-quality validation;
- a broad provider registry;
- Steam search, automatic matching, or automatic binding;
- report history or latest-five persistence;
- source credibility scoring;
- market, prevalence, sales-region, nationality, or strategic inference.

## 19. Prerequisites, open questions, and planning acceptance

G11 freezes the architecture and safety direction while leaving these bounded
implementation decisions to their named phase:

| Decision | Owning phase and prerequisite |
| --- | --- |
| Exact record/match response caps and reason-code enum | Resolved by implemented G11A; 10 records, 10 matches, 20 relations, 512 KiB envelope |
| Allowlisted external-identifier systems and crosswalk rules | Resolved by implemented G11A; exact normalized Wikidata system plus exact valid QID only |
| Hard-conflict taxonomy and relation allowlist | Resolved by implemented G11A and its synthetic matrix |
| Public match-ID syntax and digest length | Resolved by implemented G11A as deterministic `gim-` plus 12 lowercase hex |
| Agent-assistance activation and evaluation thresholds | Separately approved G11A-family follow-through, not initial G11A |
| Exact Wikidata property IDs and request transport | Resolved by implemented G11B after official documentation review; fixed `wbgetentities` plus twelve allowlisted properties |
| Exact G11B operation path and any public report versioning | Resolved by implemented G11B as `POST /api/research-reports/wikidata-game-profile`; existing public report schema retained |
| Combined conflict-group schema and compatibility/deprecation plan | Resolved by implemented G11C outer wrapper; no primary-route cutover or existing-response reinterpretation |
| Whether suggested Source Record order remains correct | Resolved by G11C as IGDB then Wikidata in the report; selection request members remain Wikidata then IGDB |

Planning acceptance requires that current and future language remain distinct;
the three identity layers remain separate; aggregation is non-destructive;
deterministic rules and partial-provider behavior are executable as tables;
agent authority is subordinate and optional; every selectable source combination
has a truthful staged report-capability projection; and G11A/B/C can be approved,
implemented, tested, or rejected independently without pretending this document
is shipped behavior.

## 20. Closure statement

Phase 6G-G11 selects a backend-owned, deterministic-first, non-destructive staged
identity aggregation boundary and a provider-neutral explicit selection model.
G11A ships the isolated aggregation/selection preview, G11B adds its separately
explicit exact-QID Wikidata-only report action, and G11B.1 hardens same-source
linked-item readability without adding an operation. G11C adds the separately
explicit conflict-aware combined/partial report as operation twenty-three.
G11D now owns the primary identity runtime and dispatches G4, G11B, or G11C from
one provider-neutral selection. Exact-IGDB-member Steam binding separately reuses
G10B. Search records remain identity material, never report evidence.
