# Phase 6B-B2 — Steam Store HTML Name-Lookup Experimental Spike Contract Planning

## 1. Purpose and status

Phase 6B-B2 is an approved `docs-only / planning-only /
experimental-contract-only / compliance-and-architecture-boundary-only` slice.
It answers whether a later, separately approved runtime spike should make one
user-triggered Steam Store search-page request and project at most five volatile
identity candidates. It does not implement or approve that runtime.

**Selected outcome: Outcome 2 — Hold Steam HTML Runtime Experiment.**

**Confidence: moderate-high.**

Research date: **2026-07-27**.

No live Steam candidate lookup occurred. This research made no request to a
Steam Store `/search/` URL containing a game name, no `/app/<appid>/` request,
no Reviews request, no community request, and no candidate identity API request.
No Steam account, login, cookie, API key, token, client secret, or other
credential was used or created. No parser, crawler, fixture, endpoint, provider,
schema, evidence, persistence, cache, catalogue, index, background job, or
runtime behavior is added.

This document is planning and risk analysis, not legal advice.

## 2. Repository authority and baseline

B2 was prepared against GitHub pushed `main` at
`7aa214c86316e834e9825100657b2a430d44df1a` (`docs: record Phase 6B-B0 push
status`), whose sole parent is
`7b575e12bfdac4e8d11a0f96d6b000931c6d08a9`. The B0 material commit is that
sole parent, with tree `477aa57b6fc4a00bc05a1f85aea9f75ae1dd2232`.
The starting commit changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` to record B0 delivery status, so it does not
alter B2 authority.

The fixed `v0.8-evidence-to-decision` authority remains annotated tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` peeled to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`.

Current stable boundaries remain facts, not B2 deliverables:

- exactly eleven FastAPI method/path operations;
- public Markdown/JSON schema `3c.3`;
- deterministic mock provider by default;
- optional OpenAI limited to competitor-summary generation;
- deterministic provider-independent analyzers;
- accepted evidence limited to normalized current-run `cmp-*` / `fb-*`;
- A1 Steam News as the sole implemented external source request and sole
  eleventh operation;
- A1 retained as-is, with Steam News expansion held pending human validation;
- existing Manual Intake, C1, Project Records, D1, privacy, retention, and
  no-raw-input/full-report-snapshot boundaries; and
- no identity or identity-candidate persistence.

B2 adds no twelfth operation.

## 3. Prior B0 and B1 decision context

B0 remains closed and is not reopened. Its north star remains:

```text
game name
→ confirmed canonical game identity
→ bounded automated source acquisition
→ reviewable structured fact proposals
→ accepted evidence
→ analysis
→ decision-ready output
```

The primary user remains a game publishing / portfolio market analyst. Guided
autonomy, identity-first direction, explicit confirmation, and the current
evidence/provider/schema/persistence boundaries remain unchanged.

A prior read-only B1 feasibility review is decision input, not a repository
milestone and not an implemented, committed, merged, or pushed capability. B2
independently rechecked every Steam/Valve fact on which its decision depends.
The retained input is that IGDB appears to be the strongest formal
cross-platform identity-provider candidate but still needs a separate terms,
commercial/research-use, attribution, OAuth/client-secret, token-lifecycle, and
entity-taxonomy contract review. It is not a permanent sole source.

## 4. User intent and experiment hypothesis

The user wished to test whether a deliberately disposable Steam-specific route
could reduce the need to know an AppID before starting:

```text
explicit user-entered game name
→ one unauthenticated Steam Store search-page request
→ parse at most five volatile Steam AppID candidates
→ visible Steam provenance and ambiguity
→ mandatory explicit confirmation
```

The product hypothesis is narrow: search-page-only metadata might be enough to
put the intended Steam AppID inside a five-candidate confirmation list without
account state, detail-page fan-out, catalogue ingestion, persistence, or silent
selection. B2 does not test that hypothesis because live retrieval is outside
scope.

## 5. Explicit acknowledgement that this is HTML scraping

The proposed route is **bounded HTML scraping / automated page retrieval**. A
Steam Store page is an official Valve-hosted page, but that does not make its
HTML an official API, an officially supported lookup, or licensed commercial
data access. The route would depend on undocumented page structure and could
break or become noncompliant without a code change.

`robots.txt` is an automated-crawler instruction surface, not a grant of
permission, a license, terms approval, or legal advice. The absence of a
`Disallow` rule for one path does not authorize retrieval or reuse.

## 6. Current official Steam API direction

Official sources reviewed on 2026-07-27:

- [Steamworks IStoreService interface](https://partner.steamgames.com/doc/webapi/IStoreService?l=english),
  including `IStoreService/GetAppList`;
- [Steamworks ISteamApps interface](https://partner.steamgames.com/doc/webapi/ISteamApps?language=english),
  including deprecated `ISteamApps/GetAppList` and
  `GetPartnerAppListForWebAPIKey`;
- [Steamworks Web API Overview](https://partner.steamgames.com/doc/webapi_overview);
- [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms);
- [Steam Subscriber Agreement](https://store.steampowered.com/subscriber_agreement/?l=english);
- [Steam Store robots.txt](https://store.steampowered.com/robots.txt); and
- [Valve Privacy Policy](https://store.steampowered.com/privacy_agreement/).

Findings:

1. The reviewed official Web API reference documents no bounded game-name search
   that returns five identity candidates.
2. Current `IStoreService/GetAppList/v1` requires any Web API key. It returns an
   AppID-ordered bulk list, uses `last_appid` for continuation, defaults
   `max_results` to 10,000, caps it at 50,000, and exposes include flags for
   games, DLC, software, videos/series, and hardware. Games are included by
   default.
3. The official documentation marks `ISteamApps/GetAppList/v2` deprecated
   because it can no longer scale to Steam's item count and directs users to
   `IStoreService/GetAppList`.
4. `GetPartnerAppListForWebAPIKey/v2` requires a publisher Web API key, must be
   called from a secure server, and returns AppIDs associated with that key. Its
   documented type filter includes `game`, `application`, `tool`, `demo`, `dlc`,
   and `music`; it is not a public cross-publisher name-search method.
5. A public official API route would therefore require bulk catalogue retrieval,
   continuation/pagination, local name matching, an index or equivalent scan,
   and a refresh policy. Those are intentionally outside B2 and the contemplated
   one-request experiment.

The official API direction does not validate Store HTML retrieval and does not
supply a Store-search HTML contract.

## 7. Current official terms and robots findings

### Subscriber Agreement automation language

The current Steam Subscriber Agreement defines a Subscriber relationship and,
in its Online Conduct, Cheating and Automation section, prohibits scripts, bots,
macros, or other non-human-controlled systems from interacting with Steam
Content and Services in any manner. Its examples concern account creation,
gameplay statistics, rewards/progress, and adjudication, but the introductory
wording is broader than those examples. The agreement also limits Content and
Services use and commercial exploitation except where otherwise permitted.

Whether an unauthenticated, explicit-user-triggered backend GET of a public
Store search page is legally within every defined term and every user's
agreement is not resolved by the official pages reviewed. B2 does not narrow the
language by inference. The broad automation wording is a material compliance
blocker for proceeding without clearer authorization or counsel.

### Web API Terms scope

The Steam Web API Terms license access to the Steam Web API and distribution of
Steam Data through an application identified with an API key. They impose API
key, acceptable-use, change, and termination conditions. That license does not
state that it covers arbitrary Steam Store HTML, `/search/` page retrieval, or
HTML reuse. B2 therefore cannot use the Web API Terms as Store HTML permission.

The API Terms also reserve Valve's ability to change, suspend, or discontinue an
API or terminate access. Even for an actual Web API integration, terms and
availability are change-sensitive.

### Current robots policy

The current eleven-line Store `robots.txt` declares `User-Agent: *` and lists
specific disallowed paths including `/share/`, `/news/externalpost/`, selected
account/token/login/join paths, `/account/ackgift/`, `/email/`, and `/widget/`.
It does not currently list `/search/` or `/app/` as disallowed.

That omission is neither affirmative permission nor an HTML automation license.
Terms, copyright, server behavior, Valve instructions, and other applicable law
remain independent. A future material restriction for `/search/`, `/app/`, or a
broader Store path would invalidate the route immediately.

### Privacy relevance

The Privacy Policy confirms that Valve processes visitor/request information and
may share information such as IP address and requested Steam content with its
network providers. The held contract therefore avoids accounts, user Steam data,
cookies, telemetry containing game-name queries, and retention. Privacy
minimization does not cure the separate terms issue.

### Missing official permission

The reviewed official sources contain no explicit public license authorizing
unauthenticated automated retrieval and reuse of Steam Store search-page HTML for
this experiment. That absence is recorded as unresolved authority, not filled
with third-party commentary and not converted into a legal conclusion.

## 8. Terms uncertainty and legal-advice limitation

The official record is simultaneously clear and incomplete:

- the Subscriber Agreement contains broad automation restrictions;
- its exact application to this accountless, one-user-action Store HTML request
  is not specifically explained;
- the Web API Terms license Web API use, not Store HTML;
- `robots.txt` does not disallow `/search/` today but grants no permission;
- no official public Store HTML automation license was found; and
- terms, robots rules, HTML structure, blocking behavior, and service
  availability can change or terminate.

A local portfolio experiment would still carry unresolved terms risk.
Commercial, public, hosted, multi-user, production, background, batch, or
scaled deployment remains prohibited by this planning authority. This document
is not legal advice and makes no finding that the experiment is lawful.

## 9. Decision outcome and confidence

**Outcome 2 — Hold Steam HTML Runtime Experiment.**

**Confidence: moderate-high.**

The outcome is selected because an official agreement uses broad prohibitive
automation language and no reviewed official source supplies a Store HTML
retrieval license that produces an acceptable risk posture. The experiment's
technical bounds could conceptually be made narrow, but compliance is a product
requirement, not an implementation detail.

The following Outcome 1 preconditions therefore fail:

- no clear official-prohibition blocker: **not satisfied** because the current
  Subscriber Agreement's broad automation language is directly relevant and its
  Store-page scope is unresolved;
- acceptable official-authority risk posture: **not satisfied** because no
  official public Store HTML automation license was found; and
- separately approvable live spike today: **not satisfied** until the terms are
  rechecked and the authority gap is resolved.

No runtime experiment is approved. The remaining sections preserve the smallest
technical contract that would have to be reconsidered if official authority
later changed; they are disabled planning reference, not implementation
instructions or permission to call Steam.

## 10. Why this is not an official API integration

The hypothetical request would target `store.steampowered.com/search/`, not a
documented Steamworks Web API host/method. The query field and response DOM would
be Store presentation behavior, not a versioned response schema. Valve's
ownership of the page does not confer official API support, stability, reuse
rights, or commercial authorization. B2 never calls this an official API or an
officially supported lookup.

## 11. Relation to IGDB

IGDB is not a permanent sole source. It remains the strongest identified formal
cross-platform provider candidate, subject to a separate contract review for
terms, commercial/research use, attribution, OAuth/client-secret handling,
token lifecycle, and incomplete entity taxonomy.

Steam HTML would have been a Steam-specific experimental route, not a replacement
for IGDB. B2 does not approve simultaneous adapters, source aggregation,
candidate merging, cross-provider deduplication, adapter discovery, a registry,
a generic connector framework, or a generic fetcher. A future provider-neutral
resolver may still implement one separately approved adapter at a time.

## 12. Relation to current Steam News A1

A1 remains the sole implemented external source request and sole eleventh API
operation. Its fixed `ISteamNews/GetNewsForApp/v2/` transport, volatile
non-evidence Source Candidates, retain-as-is decision, and human-validation gate
remain unchanged. Steam HTML identity candidates would not be Steam News Source
Candidates and could never silently fall back to Steam News.

B2 authorizes no Steam News expansion, Reviews ingestion, app-page retrieval,
or twelfth operation.

## 13. Required user workflow

If the compliance blocker were resolved and a later runtime slice separately
approved, the only acceptable workflow would be:

```text
user enters a game name and optional local hints
→ user explicitly triggers one lookup
→ backend performs at most one allowlisted Store HTML request
→ backend validates and projects at most five volatile candidates
→ UI shows Steam provenance, match reasons, and ambiguity as plain text
→ every candidate remains requires_confirmation: true
→ user explicitly confirms one candidate or refines/falls back
```

Name-only resolution never silently confirms. One candidate, exact visible-title
match, or first source result never changes that invariant.

## 14. Conceptual request contract

Disabled future request shape:

| Field | Status | Contract |
| --- | --- | --- |
| `game_name` | Required | Unicode NFC; trim surrounding whitespace; 1–120 Unicode scalar values; at most 480 UTF-8 bytes; reject C0 controls and empty/whitespace-only values. |
| `platform` | Optional local-only hint | Display ambiguity or deterministic post-retrieval ordering only. |
| `region` | Optional local-only hint | Display ambiguity only; never bypass a region gate. |
| `language` | Optional local-only hint | Display ambiguity only unless a later official parameter review separately approves transport use. |
| `release_or_edition` | Optional local-only hint | Display ambiguity or visible-metadata ordering only. |

Unexpected fields fail validation. Invalid input causes zero upstream transport.
Optional hints must not become undocumented upstream query parameters.

## 15. Exact upstream transport boundary

The disabled future allowlist would be:

```text
scheme: https
host: store.steampowered.com
path: /search/
method: GET
query: term=<percent-encoded normalized game_name>
```

No extra query parameter is allowlisted. These planning bounds have not been
verified against a live Steam search response.

A future review could consider only all of the following together:

- one request per explicit user action and maximum one Store HTML request;
- no pagination or candidate-detail request;
- no redirects and no retry;
- no fallback to another host;
- no cookies, account, login, credentials, API key, or Steam account state;
- no proxy pool and no trust in environment proxy configuration;
- no browser-session reuse, Referer spoofing, browser/Chrome impersonation,
  identity hiding, or rate-limit evasion;
- no CAPTCHA handling or anti-bot bypass;
- no JavaScript, Playwright, Selenium, or browser automation;
- no age-gate or region-gate bypass;
- no scheduled, background, batch, bulk, prefetch, or speculative call;
- total timeout at most 8 seconds and a separately bounded connect timeout;
- decompressed response size at most 1 MiB;
- status 200 only;
- `text/html` content type only;
- UTF-8 or an explicitly and safely declared supported encoding only;
- request/response-local processing only;
- no raw HTML or response-header logging, except safe status/category counts;
- local response `Cache-Control: no-store`; and
- no raw upstream response returned to React.

A redirect, challenge, gate, unsupported encoding, unexpected content type, or
need for an extra request fails closed.

## 16. HTML response validation

Before parsing, a future adapter would have to verify status, redirect absence,
content type, declared encoding, decompressed byte cap, and challenge/gate
signals. It would then require the expected result-container and candidate-row
structure. Missing, duplicated, contradictory, or materially changed required
structure fails the whole response closed; it never triggers heuristic salvage.

Optional release and platform text may be absent without invalidating an
otherwise valid row. Required AppID and title failures invalidate that item.
A page that resembles CAPTCHA, consent, age, region, login, or anti-bot content
is a hard stop, not a zero-match result.

## 17. Parser posture

The smallest acceptable parser posture is Python standard-library
`html.parser.HTMLParser` with source-specific state and exact structural
expectations. It permits no JavaScript, browser automation, regex-only
whole-document parsing, or best-effort fallback after structural mismatch.

BeautifulSoup, lxml, selectolax, Playwright, Selenium, or any other new
dependency is not approved. If standard-library parsing cannot distinguish valid
rows and failure pages safely, that is a spike stop condition requiring a new
review, not permission to add a dependency. B2 creates no parser, prototype, or
fixture.

## 18. Candidate extraction and safe projection

At most five unique candidates may be returned after validation and AppID
deduplication. The projection allowlist is:

- response-local candidate ID;
- validated Steam AppID;
- visible plain-text title;
- canonicalized Steam Store app URL;
- original source ordinal;
- visible release string when present;
- visible platform indicators when present;
- source family;
- retrieval method;
- retrieval timestamp;
- visible deterministic match reason;
- ambiguity notes;
- `entity_class`; and
- `requires_confirmation: true`.

An AppID must be a strict positive uint32 decimal value from `1` through
`4294967295`. It may come only from an allowlisted row attribute or a canonical
`/app/<appid>/` URL. If both exist, they must match. Invalid, missing,
conflicting, or ambiguous AppID data fails that item closed. The projected URL is
constructed as `https://store.steampowered.com/app/<validated-appid>/`; arbitrary
upstream `href` values are never forwarded or followed.

Candidate title is normalized surrounding-whitespace plain text, with unsafe
controls rejected and a fixed future cap of 200 Unicode scalar values and 800
UTF-8 bytes. It receives no HTML or Markdown interpretation and is never rendered
with `dangerouslySetInnerHTML`. Visible release text, if retained, would use a
separate 120-scalar / 480-byte plain-text cap. Platform indicators must come from
a future exact allowlist of visibly present values.

Deduplication is by AppID, preserving the first valid upstream order. The
five-result limit is applied only after validation and deduplication.

The adapter must not collect or return price, discount, review score, review
count, tags, description, screenshots, image bytes, recommendation data, user
data, account data, cookies, raw HTML, or full page text.

## 19. Entity classification and ambiguity limits

Search-page HTML may not reliably distinguish a base game from an edition, DLC,
expansion, demo, prologue, playtest, tool, dedicated server, soundtrack, bundle,
remake/remaster, or regional listing.

`entity_class: unknown` is mandatory whenever visible search-page-only metadata
cannot support an allowlisted classification. The candidate must include a
specific ambiguity note. LLM guessing, title-suffix guessing, regex guessing,
silently treating each AppID as a base game, and exact-title auto-confirmation
are prohibited.

Whether search-page-only metadata can reach safe entity understanding is a core
future learning question. If it cannot, the route stops; detail-page fan-out is
not an available repair.

## 20. Candidate ordering and visible match reasons

No opaque score is permitted. A future resolver may use this visible,
deterministic sequence only when the relevant data is present:

1. exact normalized visible-title match;
2. case-insensitive exact match;
3. visible-title prefix match;
4. visible-title substring match;
5. platform-hint match against visibly present platform data;
6. release/edition-hint match against visibly present text;
7. source order; and
8. AppID tie-break.

Steam's page order may be preserved as source order but is not a confidence or
credibility score. No ordering position can confirm identity.

## 21. Explicit confirmation contract

The invariant is:

```text
all name-only results
→ requires_confirmation: true
→ no automatic confirmation
```

The UI would show AppID, title, Steam provenance, visible match reason,
`entity_class`, and ambiguity before a native explicit confirmation action.
Zero, one, or five candidates produce the same confirmation requirement.
Confirmation is not evidence acceptance, source approval, or analysis.

## 22. Identity correction and invalidation

A corrected future identity would increment an identity revision, clear old
candidates, and invalidate identity-bound future state. It would not change
current accepted evidence, create analysis input, rewrite Project Records, or
persist an identity history.

A projected identity candidate is not accepted evidence, `cmp-*`, `fb-*`, a
research-content Source Candidate, a Structured Fact Proposal, a verified fact,
analysis, recommendation, or source-credibility score.

## 23. Security and SSRF boundary

Transport ownership would be backend-only; React must never issue the Store
request. Scheme, host, path, method, and sole query name are compile-time/exact
allowlist values. The user supplies only validated `game_name`, never a URL.
SSRF is impossible by construction because no arbitrary host, path, port,
scheme, redirect, or candidate URL is accepted or followed.

The safe envelope returns allowlisted candidate fields and category/count
diagnostics only. It never returns raw HTML, response headers, arbitrary links,
or exception details. All text is untrusted plain text with fixed scalar/byte
caps and control rejection.

## 24. Privacy and retention

The disabled future contract requires:

- game-name query in request/process memory only;
- raw HTML in request memory only;
- no raw-body or response-header logging;
- no HTML, candidate, query, search-history, source-snapshot, or catalogue
  persistence;
- no C1 browser draft, Project Records, D1, local JSON, IndexedDB,
  `localStorage`, cache, index, or cross-workspace retention;
- no cookies, account identifiers, Steam user data, or secret fields;
- no telemetry containing game-name queries;
- safe category/count diagnostics only; and
- `Cache-Control: no-store` on the local response.

No retention or privacy expansion is approved.

## 25. Compliance and anti-circumvention boundary

The compliance posture is:

- `robots.txt` is not permission;
- an official website is not an official API;
- a local portfolio experiment is not production authorization;
- commercial, public, hosted, multi-user, and production deployment remain
  prohibited;
- no circumvention, rate-limit evasion, identity hiding, scraping at scale,
  background collection, proxy rotation, or anti-bot bypass;
- terms and robots policy must be rechecked immediately before any future live
  spike;
- any official objection, request to stop, blocking response, material robots
  restriction, or terms change invalidates the route; and
- this planning document is not legal advice.

Because B2 selects Hold, a terms recheck alone is necessary but not sufficient;
a later approval must also explain why the official-authority blocker has been
resolved.

## 26. Failure and fallback matrix

Every failure is fail-closed and creates no candidate persistence, evidence,
analysis, provider call, or secondary request.

| Condition | Required result |
| --- | --- |
| Invalid input or unexpected field | Reject locally; zero upstream transport. |
| Zero matches | Return an explicit empty state; do not invent or broaden. |
| More than five plausible matches | Validate/deduplicate/order, return at most five, and disclose truncation/ambiguity. |
| Duplicate AppID | Preserve first valid occurrence; omit later duplicates. |
| Missing, malformed, nonpositive, overflow, or ambiguous AppID | Omit item; fail response if safe structure cannot be established. |
| Attribute/URL AppID conflict | Omit item as conflicting; never choose one source silently. |
| Missing or unsafe title | Omit item; never use HTML or arbitrary href as substitute. |
| Malformed HTML or changed required structure | Fail whole response closed. |
| Non-HTML, redirect, unsupported encoding, or oversized response | Fail whole response closed. |
| Timeout, outage, 403, 429, or 5xx | Fail closed; no retry or alternate host. |
| CAPTCHA, challenge, consent, age, region, or login page | Hard stop; no bypass and no zero-match interpretation. |
| Missing optional release/platform metadata | Keep valid candidate with explicit unavailable/ambiguity note. |
| Unknown entity type | Set `entity_class: unknown`; mandatory confirmation remains. |
| Terms or robots change | Disable route and return for compliance review before any request. |

No silent fallback may query a search engine, SteamDB, another website,
undocumented API, detail page, browser automation, IGDB, Steam News, or a cached
catalogue. Permitted user-directed recovery is limited to refining the name or
local hints, entering a known AppID, explicit manual identity selection, Manual
Intake, or a later separately approved IGDB adapter.

## 27. Offline testing contract

B2 creates no tests or fixtures. Any later approved spike would require fully
offline tests with an injected fake transport/client, hand-authored minimal HTML
fixtures, zero live Steam requests, no committed full Steam page snapshot, no
copyrighted bulk page capture, and no real user/account data.

Required fixture classes:

- one valid result;
- five valid results;
- six-plus rows with exact cap;
- duplicate AppID;
- missing AppID;
- attribute/URL AppID mismatch;
- malformed AppID;
- missing title;
- unsafe/control text;
- malicious HTML/text;
- unexpected nested markup;
- changed class/structure;
- missing optional release/platform;
- unknown entity type;
- CAPTCHA/challenge page;
- redirect response;
- non-HTML response;
- oversized response;
- timeout;
- 403;
- 429;
- 5xx; and
- empty result.

Required assertions:

- exact one-request maximum;
- zero transport on invalid input;
- no redirects or retries;
- no cookie or auth header;
- exact host/path/query allowlist;
- exact five-result cap;
- deterministic order;
- strict AppID validation and canonical URL construction;
- plain-text rendering;
- no raw HTML or log leak;
- no evidence creation or storage;
- no Steam News or provider call;
- no schema change; and
- identity-revision invalidation without touching accepted evidence.

Pytest and frontend tests must have no live network.

## 28. Frozen evaluation set

A future separately approved evaluation would freeze exactly 48 cases before
implementation tuning:

| Case class | Count |
| --- | ---: |
| Exact canonical title | 6 |
| Localized or alternate title | 5 |
| Same-name games | 5 |
| Sequel/original ambiguity | 4 |
| Remake/remaster | 4 |
| Definitive/complete/deluxe edition | 5 |
| DLC/expansion | 5 |
| Demo/prologue | 3 |
| Tool/server/playtest | 3 |
| Soundtrack/bonus content | 2 |
| Regional/platform listing | 3 |
| Delisted/Early Access | 3 |
| **Total** | **48** |

The evaluation set must record intended Steam AppID, intended entity class when
known, ambiguity expectations, and why the case belongs in the primary user's
workflow. It must not be executed under B2.

## 29. Technical and human success gates

All values below are proposed future gates, not current results:

- intended Steam AppID in top five at least 95%;
- silent wrong-game confirmation equals 0;
- explicit confirmation equals 100%;
- candidate provenance completeness equals 100%;
- exact maximum one upstream HTML request equals 100%;
- page fan-out, pagination, catalogue/index/cache/background work all equal 0;
- unknown entity is never silently classified as a base game;
- structural mismatch fail-closed equals 100%;
- no source/evidence/schema/provider/persistence leakage;
- at least five primary-user participants;
- at least three tasks per participant;
- human correct confirmation at least 95%;
- ambiguity recovery at least 90%; and
- ordinary external web search required for at most 20% of tasks.

If search-page-only metadata cannot plausibly meet these gates, the route stops.
Detail-page fan-out, hidden scoring, extra sources, persistence, or assumed
future tuning cannot convert a failed gate into approval.

## 30. Route comparison

| Route | Identity coverage | Authority/stability posture | Operational shape | B2 disposition |
| --- | --- | --- | --- | --- |
| A — IGDB formal cross-platform adapter | Cross-platform; taxonomy still incomplete | Formal API candidate; terms, attribution, OAuth/client-secret, token lifecycle, and use case require separate review | One provider-neutral resolver adapter at a time | Most promising next formal route; not approved or implemented by B2. |
| B — bounded Steam HTML experimental adapter | Steam-specific; page metadata may be ambiguous | Undocumented HTML plus unresolved broad automation terms and no explicit Store HTML license | Hypothetical one-request, five-candidate, no-store experiment | **Hold**. |
| C — Steam official catalogue plus local index | Steam catalogue with documented type filters | Official API direction, but key, continuation, bulk retrieval, matching/index, and refresh are required | Catalogue/index/cache/refresh architecture | Outside B2 and not approved. |
| D — manual AppID/source-specific-ID fallback | Exact when analyst knows the ID | No automated identity resolution | Manual control with explicit confirmation | Retained control/fallback. |

IGDB is not permanent or exclusive. B2 authorizes no multi-adapter resolver,
aggregation, or cross-provider merging.

## 31. Architecture ownership

The modular monolith remains selected. If both the compliance blocker and a
later runtime review were resolved, conceptual ownership would be:

```text
React
→ collect name/local hints and show plain-text bounded candidates
→ explicit confirmation only

FastAPI
→ strict local transport and safe envelope only

Shared Python identity resolver
→ validation, deterministic ordering, ambiguity, result bounds, revision invalidation

One experimental Steam HTML adapter
→ exact host/path/query, transport bounds, HTML validation, safe projection
```

This is held conceptual ownership, not a current runtime node or endpoint. B2
does not plan or approve a generic crawler, scraper platform, generic HTTP
connector, browser-automation service, plugin framework, adapter registry,
multi-source aggregator, background worker, scheduled sync, database/index
service, RAG, vector store, LangChain, LangGraph, or LlamaIndex.

## 32. Approved and unapproved matrix

| Approved by B2 planning | Not approved by B2 |
| --- | --- |
| Official-source research record dated 2026-07-27. | Any Store search, app-page, Reviews, community, or candidate API request. |
| Outcome 2 Hold and moderate-high confidence. | Runtime spike or twelfth API operation. |
| Disabled one-request/five-candidate conceptual contract. | Parser, crawler, fixture, dependency, FastAPI route, React UI, or test. |
| Mandatory explicit confirmation and `entity_class: unknown`. | Auto-confirmation, LLM/title/regex entity guessing, or opaque score. |
| Backend-only exact host/path/query and SSRF boundary as future review criteria. | Generic connector, scraper, browser automation, multi-adapter registry, or aggregation. |
| Process-memory/no-store/privacy conditions as future review criteria. | Cache, catalogue, index, persistence, background job, telemetry, or raw HTML storage. |
| Manual AppID and Manual Intake fallback. | Silent IGDB, Steam News, search-engine, SteamDB, or detail-page fallback. |
| IGDB as the next formal cross-platform planning candidate. | IGDB implementation, credentials, terms acceptance, or multi-provider merge. |
| Current runtime boundaries retained exactly. | Schema/provider/analyzer/evidence/privacy/retention/persistence changes. |

No remote feature branch, pull request, tag, Release, or production deployment is
approved by the product contract.

## 33. Stop conditions

Any future reconsideration must stop before or during a live spike if any of the
following applies:

- official terms clearly prohibit the route or the current authority gap remains
  unresolved;
- Valve/Steam asks the project to stop;
- robots policy materially restricts the path;
- a 403, 429, challenge, CAPTCHA, consent, age, region, or login page appears;
- account, cookie, login, browser impersonation, JavaScript, Playwright,
  Selenium, anti-bot bypass, proxy rotation, age/region bypass, or identity
  hiding becomes necessary;
- product-detail fan-out, pagination, full catalogue, local index/cache,
  persistence, or background refresh becomes necessary;
- HTML structure cannot fail closed safely;
- AppID cannot be reliably extracted;
- the intended target is materially missed from the top five;
- entity ambiguity permits unsafe confirmation;
- commercial, public, hosted, multi-user, or production deployment becomes
  necessary;
- a second external source would be queried silently; or
- a new dependency or storage system becomes necessary without separate
  approval.

Because B2 selects Hold, the first stop condition is already active. No live
spike may begin from this document.

## 34. Exact next action

> Hold Steam Store HTML identity lookup and return to a separately approved IGDB
> identity-source contract planning slice, while retaining manual AppID and
> Manual Intake fallback.

This was B2's sole then-next action. B2 did not execute it and did not provide or
authorize a runtime implementation prompt.

## 35. Later Phase 6B-B4 relationship

The IGDB identity-source review selected by B2 was later performed as the
web-only, read-only B3 external decision input and is first recorded in
[Phase 6B-B4 — IGDB Identity-Only Resolver Runtime Approval](igdb_identity_only_resolver_runtime_approval_planning.md).
B3 is not repository authority and has no file, commit, milestone row, runtime,
credential, token, or live request of its own.

B4 formalizes **Outcome 1 — Approve a Bounded Future Implementation Slice** at
**moderate-high** confidence for one provider-neutral identity resolver operation
with one explicit IGDB adapter and strict request-scoped Model D token cleanup.
That decision does not alter B2's **Outcome 2 — Hold Steam HTML Runtime
Experiment**, approve Steam HTML runtime, or make IGDB runtime current.

Manual AppID and Manual Intake remain explicit fallback/control paths. The
current runtime remains exactly eleven operations; no Steam HTML lookup, IGDB
adapter, credential, token, identity persistence, evidence, source acquisition,
analysis, schema/provider/analyzer change, generic framework, catalogue, index,
cache, or background job exists.

Exact next action after B4 formalization:

> Prepare a separately approved Codex implementation prompt for the exact bounded
> IGDB identity-only resolver slice, without creating credentials or making live
> IGDB/Twitch calls during automated verification.

That action is not executed by B4.
