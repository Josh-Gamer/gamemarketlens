# Phase 6G-G11B — Exact-QID Wikidata Profile Source and Wikidata-Only Report MVP

Current applicability: the separately authorized [private joint statement-context
extension](../../project/wikidata-statement-context.md) supersedes only joint
collection's qualifier/reference omission. This legacy profile contract and its
identity/transport/call boundaries otherwise remain.
The [Wikidata response-bound amendment](../../project/wikidata-profile-response-bound.md)
supersedes only the primary response byte ceiling; joint permits still follow
their independently admitted schema.

## Classification, baseline, and authority

Classification: approved bounded backend/report-source/frontend runtime slice.

The implementation baseline is `2a907d1413284f69cc7ce955a90a13cd77dcabdb`
(`docs: record git transport environment governance status`), tree
`5c2965ab0ec663f075ae36a1eb80fcfc29b82ba9`, with sole parent
`a261b9519d0b063310abf2177adff43d6544970d`.

[G11](../reports/provider_neutral_game_match_aggregation_and_report_eligible_selection_planning.md)
remains family planning authority. [G11A](../reports/phase_6g_g11a_provider_neutral_game_match_aggregation_selected_identity_foundation_contract.md)
remains authority for provider-neutral aggregation and volatile selection. This
contract is the runtime authority only for a selectable Wikidata-only match,
fresh exact-QID acquisition, and its one-source current-response report. G11C
combined IGDB + Wikidata behavior remains unimplemented and separately gated.

## Shipped user story and boundary

In **Advanced tools → Examples and technical demos → Provider-neutral game match
technical preview**, the user can:

1. explicitly resolve current provider-neutral matches;
2. explicitly select one selectable Wikidata-only match;
3. explicitly choose **Generate Wikidata-only report**;
4. review the current report, evidence, Markdown, and JSON; and
5. download the current Markdown or JSON in the browser.

Selection sends no report request. An IGDB-only match continues to its existing
runtime role and receives no G11B handoff. A combined IGDB + Wikidata match stays
unsupported. No primary-route cutover, persistence, history, project record,
search query change, or public report-schema migration is included.

## Official documentation review gate

The transport and property review was completed on 2026-08-11 before runtime
editing. The reviewed official sources were:

- Wikibase Action API and current `wbgetentities` module help;
- MediaWiki API error, JSON v2, maxlag, etiquette, access-policy, and rate-limit
  documentation;
- Wikibase JSON data format, data model, and Wikidata statement-rank help;
- Wikidata structured-data CC0 licensing and data-access documentation; and
- official Wikidata property pages for `P31`, `P577`, `P178`, `P123`, `P400`,
  `P136`, `P179`, `P404`, `P856`, `P1476`, `P1733`, and `P5794`.

No live item/entity request was made during that review or implementation gate.

## Exact source request

`HttpxWikidataGameProfileClient` performs one credential-free GET to
`https://www.wikidata.org/w/api.php` with this exact ordered parameter tuple:

```text
action=wbgetentities
format=json
formatversion=2
ids=<exact QID>
props=labels|descriptions|aliases|claims
languages=<requested>|en  (or en when requested language is en)
languagefallback=1
uselang=en
maxlag=5
```

The QID must match `^Q[1-9][0-9]*$`. The client uses a descriptive repository
User-Agent, `Accept: application/json`, gzip acceptance, empty cookies, no auth,
`trust_env=False`, no redirects, no retries, no pagination, no fallback request,
and no linked-item label request. The stage timeout is 8 seconds, the overall
timeout is 10 seconds, and the decompressed body ceiling is 524,288 bytes.
Declared and streamed overflow fail closed. `429`, `maxlag`, and Retry-After rate
signals map to a no-retry rate-limit error; other non-200 responses are upstream
errors. Only JSON media type and strict UTF-8 JSON are accepted.

The existing E5 `wbsearchentities` source file, request, query, response contract,
and operation are unchanged.

## Atomic entity projection

The response must contain exactly one entity under the requested QID. Its ID and
type must be the exact requested item; missing, deleted, redirected, substituted,
extra, or malformed entities fail the complete operation. Labels, descriptions,
aliases, and each present allowlisted property are strictly validated. Unknown
claim properties are ignored and never copied.

Each allowlisted property accepts at most 64 received statements and projects at
most 12 best-rank values in source order. Preferred rank wins when present;
otherwise normal rank is used. Deprecated, somevalue, and novalue statements are
omitted with typed limitation events. Qualifiers and references are structurally
bounded but are neither interpreted nor retained; their presence is disclosed.
Projection excess is disclosed; receive-bound excess fails atomically.

The allowlist and datatypes are fixed:

| Property | Meaning | Datatype |
| --- | --- | --- |
| `P31` | instance of | Wikibase item |
| `P577` | publication date | time |
| `P178` | developer | Wikibase item |
| `P123` | publisher | Wikibase item |
| `P400` | platform | Wikibase item |
| `P136` | genre | Wikibase item |
| `P179` | part of series | Wikibase item |
| `P404` | game mode | Wikibase item |
| `P856` | official website | URL |
| `P1476` | title | monolingual text |
| `P1733` | Steam application ID | external identifier |
| `P5794` | IGDB game ID | external identifier |

Item values retain only the exact QID and exact Wikidata entity URL. They are
never named without a second request. Time values retain exact source time,
precision, calendar model, before, after, and timezone; display never invents
precision. URLs must be HTTP(S), parseable, credential-free, and control-free.
Monolingual text and external identifiers are bounded normalized values with no
HTML. The canonical title is the direct requested-language label, then official
English fallback; absence fails.

The private `WikidataGameProfileProjectionV1` is serialized as compact,
key-sorted UTF-8 JSON with a 32,000-byte cap. It contains only the projection and
explicit typed limitations—not raw response JSON, unknown properties, qualifiers,
references, cookies, credentials, or search records. Raw bytes are discarded
after projection.

## Selected-match and source identity binding

The sole new request is strict and extra-forbid:

```json
{
  "wikidata_qid": "Q42",
  "selected_title": "Synthetic Quest",
  "selected_match_id": "gim-0123456789ab",
  "aggregation_revision": "agr-0123456789ab",
  "selection_revision": 1,
  "requested_language": "en"
}
```

`selected_title` must equal, under the existing conservative NFKC/casefold/
trim/collapsed-whitespace comparison, the returned canonical label, a returned
alias, or a returned `P1476` title. There is no fuzzy, substring,
transliteration, guessed-ID, or rank-only match. Drift produces
`source_identity_mismatch` before any OpenAI or report call.

The Research Object uses canonical source `Wikidata`, the exact QID, exact entity
URL, canonical returned title, and selected revision. One separate Source Record
uses existing family label `identity_official_metadata`, source type
`wikidata_game_profile`, exact QID provider ID, returned title language, UTC
retrieval time, Wikidata attribution, CC0 reuse context, and no platform, region,
or published timestamp.

## Deterministic facts and OpenAI boundary

`WikidataStructuredFactProjector` owns fixed slots for identity, instance,
publication time, organizations, platforms, taxonomy/series, official/external
IDs, game modes, source scope, and projection limitations. Item-valued statements
are rendered only as “Wikidata references item Q…”. No linked name, factual
corroboration, credibility conclusion, market inference, or missing value is
invented.

Only one bounded description segment may enter the selected-only extractor. The
private preset is `selected_wikidata_profile_v1`; the prompt version is
`openai-research-selected-wikidata-profile-fact-extractor-v1`. Its required
result object contains one array with maximum one `product_positioning` /
`quotation_summary` draft and exactly one reference to the description locator.
Empty output is valid. Raw claims, projection JSON, qualifiers, references,
unresolved QIDs, or any second source are not model input.

Provider configuration is preflighted before source acquisition. A successful
run makes exactly two OpenAI Responses calls total: the extractor and the existing
flat 1–5 primary-fact-ID selector. Both use `store=False`; there is no tool use,
web search, repair, retry, second extractor, or partial publication. Shared Python
continues to own IDs, section allocation, claim text, coverage, evidence audit,
rendering, and export.

Coverage is collected only for game profile, optional product positioning, game
modes/core experience, and evidence/limitations. Strengths, weaknesses, player
feedback, competitors, recent developments, opportunities/risks, and next checks
are `not_collected`; missing optional values never become claims.

## API, concurrency, frontend, and invalidation

The sole new operation is:

```text
POST /api/research-reports/wikidata-game-profile
operation: research_report_wikidata_game_profile_run
```

This brings the local FastAPI inventory to exactly 22 method/path operations.
The response uses the existing current report schema and presenter, contains one
Wikidata Source Record, is measured under the existing 1 MiB success cap, and is
`Cache-Control: no-store`. It never returns raw provider data.

One process-local active guard covers preflight, acquisition, extraction,
selection, and publication. Duplicate work returns 409; cancellation releases
the guard. There is no uncertainty latch because no credential cleanup exists.

The React G11A workspace remains mounted across Advanced leaf round trips.
Resolve, input edit, selection change, clear, cancel, and unmount abort or ignore
stale report work and clear incompatible results. Pending and failed retries keep
the prior compatible result. Success replaces atomically, opens Report, closes
the inspector, announces completion, and focuses the result heading. The existing
twelve-section navigation, evidence inspector, Markdown/JSON tabs, downloads,
keyboard behavior, and focus return are reused unchanged.

## Explicit non-goals

G11B adds no G11C combined report, IGDB fallback, primary-route cutover, identity
search request change, Wikidata search-to-evidence reuse, second source, linked-
item label request, source scoring, truth/credibility/freshness assertion,
persistence, history, Project Record, URL/browser storage, schema migration,
deployment, auth, live acceptance request, tag, or Release.

## G11B.1 current-runtime follow-through

The statements above record what G11B shipped at its own delivery. They are not
rewritten retroactively. [Phase 6G-G11B.1 — Bounded Wikidata Linked-Item Label
Resolution and Readability Hardening](phase_6g_g11b_1_bounded_wikidata_linked_item_label_resolution_readability_hardening.md)
later adds at most one optional labels-only `wbgetentities` batch for the first 32
stable unique QIDs already present in the seven item-valued property families.
Requested-language, English, then exact-QID fallback is deterministic; QIDs and
entity URLs always remain, and optional-stage failure preserves the primary
projection. The composite remains one community-maintained Wikidata Source Record
and changes no primary request, allowlist, public schema, API operation, model-call
count, primary route, persistence/history boundary, or G11C status.

## G11C.1 current-runtime follow-through

The G11B statements above retain their delivery-time truth. [Phase 6G-G11C.1 —
Technical-Preview Report-Handoff and Selection-Invalidation Closure](../reports/phase_6g_g11c_1_technical_preview_report_handoff_and_selection_invalidation_closure.md)
later completes only the separate IGDB-only preview handoff by reusing G4 and adds
terminal invalidation only for the combined G11C response category
`source_identity_mismatch`. The Wikidata-only G11B request, result, error, retry,
selection, source, label, model-call, and presenter contracts remain unchanged.

## G11D current-runtime follow-through

[G11D](phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
later reuses this exact-QID operation from ordinary `Research a game` when the
selected provider-neutral identity is Wikidata-only. G11B source acquisition,
evidence, schema, current-response, and failure contracts remain unchanged; such a
selection remains ineligible for the separate exact-IGDB-member Steam binding.
