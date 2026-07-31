# Phase 6E-E2/E3 Wikidata identity fallback authority and runtime contract

## Status and decision lineage

Phase 6E-E2 was a web-only external decision input, not a repository runtime,
commit, tag, or Release. Its official-source review was performed on 2026-07-31.
That review selected a **Conditional Go** for one explicit, credential-free
Wikidata identity alternative. RAWG, MobyGames, a Steam catalogue/index, and
other providers remain held or deferred; they are not implemented here.

Phase 6E-E3 implements only that bounded alternative. Wikidata is not the
primary identity authority, and the existing default remains IGDB name mode.
The durable credential-free path remains provider-independent analyst-confirmed
setup. E3 adds no automatic IGDB-to-Wikidata fallback, provider aggregation,
source acquisition, evidence, report/export field, or persistence.

No live Wikidata entity request or live identity-quality acceptance occurred in
this implementation slice. Automated and browser verification use injected
fake data only. Any real-provider identity-quality checkpoint remains separately
approval-gated.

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
