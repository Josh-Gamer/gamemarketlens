# Phase 6E-E2/E3 historical Wikidata authority and E5 discovery migration

## Current status and decision lineage

The [October4 protected subtitle-search amendment](../../project/provider-title-recall.md)
replaces only the initial prefix parameter profile for Han-containing protected
BFF discovery. It keeps one five-QID search and the existing exact enrichment
budgets; the separate legacy E5 prefix operation below is unchanged.

Phase 6E-E2 was a web-only external decision input, not a repository runtime,
commit, tag, or Release. It selected a **Conditional Go** for one explicit,
credential-free Wikidata identity alternative. Phase 6E-E3 implemented the sole
thirteenth operation with a rich full-claims candidate contract and fake-only
verification. E3 added no automatic fallback, source acquisition, evidence,
report/export field, or persistence.

The repository-external E3.1 diagnostic later selected **Result C — No minimal
hardening eligible**: the ten-entity response crossed the former body cap, while
zero of the first five entities satisfied the rich projection. Phase 6E-E4 then
made a web-only, read-only product decision for provider-neutral progressive
search over the existing Wikidata and IGDB routes; E4 was not a repository
implementation or milestone.

E5 is the current runtime contract. It retains the route and exactly thirteen
FastAPI operations but replaces only initial Wikidata discovery with one fixed
`wbsearchentities` request, `limit=5`, and lightweight direct label/optional-
description candidates. React now starts Wikidata and configured IGDB from one
explicit game-name Search, publishes nonempty groups in completion order without
cross-provider merge or ranking, and requires explicit candidate or manual title
confirmation. Confirmed identity and research objective are separate volatile
values, so objective editing never invalidates identity.

The canonical current details are in
[the E5 provider-neutral progressive identity search contract](../reports/provider_neutral_progressive_identity_search_contract.md).
E3 had no live Wikidata acceptance. E5 permits only a bounded Hades compatibility
case, which cannot establish general Wikidata or cross-provider identity quality.
RAWG, MobyGames, Steam catalogue search, future providers, claims enrichment, and
post-selection enrichment remain separately approval-gated.

The remainder of this document records the superseded E2/E3 contract as
historical authority. Present-tense wording below is scoped to the E3 milestone
and is not the current E5 initial discovery behavior.

## Official authority reviewed on 2026-07-31

The frozen contract was reconciled against these official static sources:

- [Wikibase API](https://www.mediawiki.org/wiki/Wikibase/API)
- [API search and discovery](https://www.mediawiki.org/wiki/API:Search_and_discovery)
- [Wikidata data access](https://www.wikidata.org/wiki/Help:Data_access)
- [Wikidata licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)
- [Wikimedia User-Agent policy](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy)
- [Wikimedia API usage guidelines](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines)
- [MediaWiki API etiquette](https://www.mediawiki.org/wiki/API:Etiquette)
- [MediaWiki maxlag parameter](https://www.mediawiki.org/wiki/Manual:Maxlag_parameter)
- [Wikidata WikiProject Video games](https://www.wikidata.org/wiki/Wikidata:WikiProject_Video_games)
- Wikidata properties [P178](https://www.wikidata.org/wiki/Property:P178),
  [P123](https://www.wikidata.org/wiki/Property:P123),
  [P400](https://www.wikidata.org/wiki/Property:P400),
  [P577](https://www.wikidata.org/wiki/Property:P577),
  [P856](https://www.wikidata.org/wiki/Property:P856), and
  [P1733](https://www.wikidata.org/wiki/Property:P1733)

The review confirmed the Action API operation family, `wbsearchentities` and
`wbgetentities`, CC0 structured-data terms, meaningful User-Agent requirement,
rate/maxlag conventions, and the class/property identifiers used below. It made
no live data request.

## Local operation

E3 adds the sole thirteenth current FastAPI method/path operation:

```text
POST /api/game-identities/wikidata/resolve
```

The strict request contains exactly:

```json
{
  "game_name": "1-120 normalized Unicode scalars, at most 480 UTF-8 bytes",
  "language": "optional canonical 2-35 character ASCII language tag; default en"
}
```

Unknown request keys and query parameters fail with `identity_input` / HTTP 400.
The helper is called only by the explicit **Search Wikidata** action. Search on
type, search on mode change, search after IGDB failure, retries, pagination, and
a second provider invocation are forbidden.

A success uses the shared safe envelope. Its data object contains exactly:

```text
operation: wikidata_identity_resolve
provider: wikidata
request_mode: name
requested_language
candidates
attribution: Wikidata / https://www.wikidata.org/ / CC0
```

Every candidate contains only the bounded public projection: deterministic local
candidate ID, source, QID, canonical title, aliases, description, entity class,
developer/publisher/platform labels, publication-date display values, one safe
official-website display string, Steam AppID display strings, match reasons,
ambiguity notes, derived QID provenance URL, and `requires_confirmation: true`.
The complete local envelope is capped at 196,608 bytes.

## Fixed upstream transport

Production transport is credential-free and uses only:

```text
GET https://www.wikidata.org/w/api.php
User-Agent: GameMarketIntelligenceAgent-Wikidata/0.1 (https://github.com/Josh-Gamer/game-market-intelligence-agent)
Accept: application/json
Accept-Encoding: gzip
```

It sends no auth, cookies, or ambient proxy credentials. Redirects, retry,
pagination, continuation, and parallel stage execution are disabled. `maxlag=5`
is present on every request. Requested language is lower-cased upstream; entity
language selection is requested language followed by English, without duplicate
English.

One explicit lookup makes at most three serial requests:

1. one `wbsearchentities` request, `type=item`, `limit=10`;
2. one `wbgetentities` batch for at most ten result QIDs with only labels,
   descriptions, aliases, and claims;
3. when required, one `wbgetentities` label batch for at most 32 distinct direct
   P178/P123/P400 related-item QIDs.

The stage time caps are 5, 7, and 4 seconds under one 16-second monotonic overall
deadline. Decompressed response-body caps are respectively 131,072, 524,288, and
262,144 bytes.

## Class and claim projection

Only direct P31 values in this fixed class allowlist can publish:

| QID | Public class |
| --- | --- |
| Q7889 | `video_game` |
| Q16070115 | `video_game_compilation` |
| Q209163 | `expansion` |
| Q1066707 | `downloadable_content` |
| Q865493 | `mod` |

Multiple supported values use the priority downloadable content, expansion,
mod, compilation, then video game, with a fixed ambiguity note. Q7058673 series
and every unsupported class are omitted. There is no subclass traversal.

Only direct claims P31, P178, P123, P400, P577, P856, and P1733 are projected.
Deprecated statements are ignored; preferred statements precede normal
statements. Qualifiers, references, sitelinks, and all other claim properties are
not projected. A malformed used allowlisted statement omits that candidate
atomically rather than publishing a partial identity.

P577 accepts positive Gregorian years 1-9999 and displays only supported year,
year-month, or full-date precision. It never infers release status. P856 displays
the first safe HTTP/S standard-port URL as plain text and never fetches or follows
it. P1733 displays canonical positive uint32 decimal strings as plain text and
does not validate Steam ownership or existence. All public lists are stably
deduplicated and capped at twelve.

Candidate order is deterministic: exact canonical-title match, exact alias
match, original search ordinal, then numeric QID. At most five candidates publish.
Partial omissions produce count-only warnings that do not reveal omitted QIDs or
labels.

## Errors, volatility, and confirmation

The Wikidata helper has an independent one-active-lookup guard. Its safe public
error mapping is:

| Category | HTTP |
| --- | ---: |
| `identity_input` | 400 |
| `identity_busy` | 409 |
| `identity_rate_limited` | 429 |
| `identity_response_invalid` | 502 |
| `identity_timeout` | 503 |
| `identity_upstream` | 503 |

A 429, `Retry-After` on a non-success response, MediaWiki `ratelimited`, or
`maxlag` maps to rate limited without retry. Wikidata never emits IGDB credential,
authentication, token-cleanup, or uncertainty-latch errors.

Candidates and raw responses are request/process-memory-only, `no-store`, and
non-evidence. Every candidate requires an explicit **Confirm Wikidata identity**
action. Confirmation sends only the existing E1 setup allowlist to the parent:

```text
title
businessQuestion
confirmationKind: wikidata_candidate
revision
```

QID, source/provider metadata, aliases, related labels, dates, website, Steam
AppIDs, reasons, and notes stay component-local. Only title and research objective
may enter the approved E1 Custom handoff, where they remain user-supplied scope.
No Wikidata field enters Custom requests, Project Records, D1, source candidates,
accepted evidence, analysis, reports, exports, or the decision brief.

Editing the objective clears confirmation but preserves the current candidate
list and performs no request. Mode/query/reset/unmount changes cancel or
invalidate the active request; stale responses cannot publish. An IGDB
error may suggest Wikidata as a next explicit option, but it never changes mode
or invokes Wikidata automatically.
