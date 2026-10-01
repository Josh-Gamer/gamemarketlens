# Phase 6G-G11A — Provider-Neutral Game Match Aggregation and Selected-Identity Foundation

## Classification and baseline

Classification: `backend-and-frontend bounded runtime foundation`.

The implementation baseline is pushed `main` commit
`317f273a8e907dbaecfca34322b5f5cf6ab68118` (`docs: record Phase
6G-G11 push status`), tree `27cff2a32c0fc5384f62602f0082ce9893af0a28`,
with sole parent `c2561a7363f9a13734278d5e315de95f635e7ff3`.

G11A implements one isolated technical preview over the current bounded IGDB and
Wikidata identity services. G7.1 remains the primary `Research a game` runtime.
At G11A delivery, G11B and G11C were not implemented. This slice adds no report source, report
handoff, agent or LLM call, persistence, history, provider-quality conclusion, or
live-provider acceptance.

Subsequent [G11B](../sources/phase_6g_g11b_exact_qid_wikidata_profile_source_wikidata_only_report_mvp_contract.md)
adds only a separately explicit Wikidata-only report action after G11A selection.
It does not retroactively widen G11A aggregation or reuse identity search records
as report evidence. G11C remains unimplemented.

## Operation and request

The sole new operation is:

```text
POST /api/game-identities/matches/resolve
```

At G11A delivery the local FastAPI method/path inventory was exactly 21 operations. The operation
sets `Cache-Control: no-store`, accepts no query parameters, and uses one strict
`GameIdentityMatchResolveRequest`:

- `game_name`: current 1–120-scalar / 480-byte name contract;
- `language`: current normalized language-tag contract, default `en`;
- optional `platform`, `region`, and `release_or_edition`: current IGDB name-mode
  bounds;
- `extra="forbid"`;
- no exact provider ID, QID, URL, provider selector, agent/report setting, upload,
  packet, or source text.

The request constructs the existing `NameIdentityRequest` and
`WikidataIdentityResolveRequest`; it does not copy or weaken their validation.

## Service ownership and orchestration

`GameIdentityMatchService` depends only on the current `IdentityResolverService`
and `WikidataIdentityService`. `create_app()` injects the aggregate service when
supplied; its default instance reuses the already resolved provider-service
instances. The aggregate service never owns provider transports, credentials,
report services, browser state, or storage.

One aggregate request:

1. acquires a one-active-request process guard;
2. creates one request-scoped task for each current provider service;
3. invokes each service at most once with no retry or pagination; English/non-Han
   queries run concurrently. The October1 [unified-search amendment](../../project/unified-trilingual-search.md)
   allows a Han-name IGDB task to wait at most four seconds for a unique verified
   Wikidata game's existing Latin-script name, then use it for that single query;
   ambiguity, failure or a slow response keeps the original input;
4. applies a fixed 21-second aggregate deadline;
5. cancels and awaits unfinished tasks;
6. propagates outer cancellation after canceling and awaiting both tasks;
7. publishes in fixed Wikidata-then-IGDB order, never completion order.

An aggregate overlap returns safe HTTP 409 `identity_busy`. Strict request failure
returns HTTP 400 `identity_input`. Aggregate validation failure publishes no
partial malformed data. Completed provider attempts return HTTP 200 even when one
or both providers are empty, unavailable, failed, or safely observed as canceled.

## Provider terminal states and partial coverage

Each response contains exactly two provider statuses in fixed order: `wikidata`,
then `igdb`. Terminal states are `completed`, `empty`, `unavailable`, `failed`,
and `canceled`. `searching` exists only as local React pending presentation.

- nonempty valid candidates become `completed`;
- valid zero candidates become `empty`;
- absent IGDB configuration becomes `unavailable`;
- timeout, busy, rate limit, upstream, authentication, cleanup uncertainty, or
  invalid response becomes `failed` under the provider's current safe category;
- provider detail, raw bodies, exception representations, paths, credentials, and
  request URLs never enter public data.

One provider failure never deletes another provider's valid records. Safe warnings
are fixed category/count statements for no matches, partial coverage, failure
count, and unavailable count.

## Provider records

The strict discriminated `ProviderIdentityRecord` union contains IGDB and Wikidata
records. A record ID is `pir-<12 lowercase hex>` derived from a canonical payload
containing the normalized request, provider, current candidate ID, and exact
provider-native ID. It uses neither time, randomness, process hashes, nor task
arrival order.

IGDB records retain the exact positive integer ID, current candidate ID, canonical
and alternative/localized titles, strict candidate URL, UTC first-release year,
developer/publisher/platform values, entity class/status, external identifiers,
version/parent context, provider order, and attribution from the current strict
`IdentityResolveData`. Their description is `null`; their `likely_game` label is
only current IGDB Games identity context.

Wikidata records retain the exact QID, current candidate ID, display title, exact
QID URL, bounded description, provider order, Wikidata attribution, and CC0 label
from the current strict `WikidataIdentityResolveData`. Fields absent from the
lightweight response stay empty or `null`; descriptions never backfill metadata or
become report facts.

Both record types are volatile identity-discovery material. They are not accepted
evidence, source-truth verification, credibility assessment, or provider-wide
quality validation. Raw provider payloads are not published or retained.

## Deterministic game-likeness and matching

IGDB records are `likely_game` because they come from the existing IGDB Games
identity contract. Wikidata descriptions use a small checked-in NFKC/casefold/
phrase-boundary policy: explicit video/computer-game phrases may yield
`likely_game`; explicit film, novel, person/human, album, song, or television-work
phrases may yield `likely_non_game`; missing, non-English, mixed, or unrecognized
descriptions yield `uncertain`. This is selection presentation, not evidence.

Cross-provider matching uses NFKC, casefold, trim, and collapsed Unicode
whitespace. It retains punctuation, numbers, and edition/version terms and uses no
transliteration, substring, fuzzy score, probability, hidden ranking, or agent.

The stages are fixed:

1. One unique exact allowlisted IGDB Wikidata external ID to one exact QID, with
   no hard conflict, creates `strong_match`.
2. One unique bidirectional exact normalized canonical/title/alias edge, with no
   hard conflict, creates `possible_match`; title equality is never strong.
3. One-to-many, incompatible identifiers, relation/version ambiguity, or hard
   conflict keeps every involved record as an independent `unresolved` match.
4. Every remaining record becomes `single_source`.

Typed hard-conflict reasons cover incompatible identifier edges, one-to-many
identifier/title fan-out, likely-game versus likely-non-game context, and exact
provider-native version/parent context that requires distinct works. Missing
metadata and title mismatch alone are not conflicts.

Same-provider records never merge. If an IGDB version/parent target is also in the
response, separate matches receive a `related_but_distinct` inter-match edge. A
missing target produces only a fixed source-local note and no request. Inter-match
relations are limited to `related_but_distinct` and `unresolved_relation`; they may
not be self, duplicate, or dangling.

Aggregation revisions are `agr-<12 lowercase hex>` over normalized request,
terminal status classes, and ordered record IDs. Match IDs are
`gim-<12 lowercase hex>` over aggregation revision, classification, and sorted
member IDs. Provider records, primary matches, secondary matches, and relations
have fixed deterministic ordering.

## Preservation and response validation

The strict backend and frontend validators enforce:

- at most 10 provider records, 10 matches, and 20 relations;
- unique record IDs, match IDs, and provider/native IDs;
- every provider record referenced by exactly one match, never omitted or doubled;
- resolved one- or two-member cardinality and distinct providers for two members;
- exactly two members for strong/possible and one for single-source/unresolved;
- resolved, non-self, non-duplicate relations;
- exact provider order and status counts;
- capability/source membership consistency;
- a 524,288-byte UTF-8 successful-envelope cap.

The backend serializes and measures before publication; overflow fails closed with
no truncation or record deletion. The frontend requires exact keys, discriminants,
bounds, IDs, URLs, arrays, request name/language parity, and the same byte cap. An
unknown, extra, missing, or malformed field rejects the complete response.

## Capability truth and volatile selection

Each match exposes four independent states:

- `identity_selectable`;
- `runtime_report_supported`;
- `source_coverage_available`;
- `report_generation_ready`.

Strong, possible, IGDB-only, and high-precision likely-game Wikidata-only matches
are selectable when they are `likely_game`. Unresolved, likely-non-game, and
uncertain Wikidata-only matches are not. A selectable IGDB-only match truthfully
reports current runtime report support because G4 exists on the primary route.
At G11A delivery, Wikidata-only support was false because G11B was not implemented;
the implemented G11B capability registry now makes support true only for selectable
Wikidata-only matches. Combined IGDB + Wikidata support remains false because G11C
is not implemented. Source coverage is
identity membership only. `report_generation_ready` is false for every G11A match
because readiness is established only by the separate explicit G11B action, never
by aggregation or selection alone.

Only an explicit React `Select` creates `SelectedGameIdentity`, owned solely by
`GameMatchTechnicalPreviewWorkspace`. It contains the match ID, display title,
exact member references, optional IGDB ID/QID, aggregation revision, a page-session
monotonic positive selection revision, explicit confirmation, and frozen
capabilities. Every Select increments the revision. New Resolve, input
invalidation, Clear preview, or destruction clears selection. It never modifies
the current primary-route identity, `SelectedAutomaticReportResearchObject`, or
Steam binding and never enters storage, URL/history, Project Records, or reports.

## Isolated React preview

The preview is the third leaf at:

```text
Advanced tools → Examples and technical demos → Game match technical preview
```

The four top-level Advanced tools and the G7.1 primary route remain unchanged.
Opening the preview focuses its heading and performs no identity, catalogue, or
report request. Only `Resolve game matches` sends one aggregate POST.

The UI displays local Wikidata/IGDB Searching rows, terminal provider states,
primary selectable matches, secondary ambiguous/non-game/uncertain results,
match reasons, source counts, capability truth, and native `<details>` disclosures
for every original record and exact candidate link. Links are not fetched or
opened automatically. Select focuses the selected summary; Clear returns focus;
success focuses unified results; Cancel aborts, ignores stale completion, preserves
the prior successful result, clears selection, and returns focus to Resolve.
Input edits invalidate the result without a request. Because App keeps the owner
mounted, ordinary demo-leaf round trips preserve valid result and selection state
without touching primary-route state.

## G11D current-runtime follow-through

G11A remains the authority for deterministic provider-record normalization,
non-destructive match aggregation, and provider-neutral volatile selection.
[G11D](../sources/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
later moved that same owner onto ordinary `Research a game`; it did not change the
G11A operation, provider queries, record/match models, persistence boundary, or
zero-agent aggregation behavior.

## Privacy, verification, and non-goals

G11A reads no model setting, imports no OpenAI adapter, defines no prompt, and
performs zero agent/LLM/report calls. Metadata fixes agent/report call counts at
zero, report/evidence creation at false, raw-payload retention at false, and
persistence at `none`. Automated tests use strict fakes; browser acceptance uses
only loopback React/FastAPI and in-memory provider services.

Owning verification covers request/response models, projection, classification,
hard conflicts, ambiguity, relations, deterministic order/bytes, partial-provider
outcomes, guard/cancellation, API inventory/no-store/size, frontend fail-closed
guards, lifecycle, selection/focus, and App isolation. Full Python, frontend, and
unchanged WebExtension gates plus Chrome, Edge, 320/390/640 reflow, and real Chrome
200% acceptance are delivery gates.

For slower local hardware, only the eight tests that exceeded their existing
per-test budgets receive targeted local timeout increases. Global Vitest timeout,
parallelism, worker, retry, and assertion contracts remain unchanged.

G11A itself does not implement G11B, G11C, a Wikidata report source, combined report,
report schema/source/fact/claim changes, primary-route cutover, Steam matching,
provider query/field/transport changes, agent assistance, retry, persistence,
history, cache, background work, auth, deployment, or live-provider acceptance.
