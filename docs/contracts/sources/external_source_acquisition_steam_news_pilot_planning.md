# Phase 6A-A0 — External Source Acquisition Direction and Official Steam News Pilot Contract Planning

## Current implementation and product-result closure — Phase 6A-A1 and A1.2

Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP is the bounded
experimental vertical slice authorized from this A0 contract. Phase 6A-A1.2 —
Bounded Steam News Response Validation Compatibility Hardening closes two
response-shape defects without adding a user story, source method, endpoint, or
operation:

- local operation: `POST /api/source-candidates/steam-news/fetch`, still the sole
  eleventh method/path operation;
- upstream operation: fixed public keyless
  `GET https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/` only;
- request scope: 1–5 unique known AppIDs, unchanged `count=5` and
  `maxlength=1200`;
- transport: no redirects, retries, auth, cookies, environment proxy trust,
  pagination, discovery, or candidate-URL following; concurrency, per-AppID time,
  overall time, response-byte, MIME, UTF-8, JSON, URL, and field safety remain
  bounded;
- excerpt compatibility: matching content is normalized and fully safety-checked
  against an internal 2,048-Unicode-scalar / 8,192-UTF-8-byte receive ceiling,
  then deterministically projected to the longest exact prefix within the
  unchanged public 1,200-scalar / 4,800-byte cap, with no synthetic ellipsis;
- AppID compatibility: a valid foreign-AppID item is omitted immediately without
  mapping or reading its other fields; matching candidates preserve original
  response ordinals and only matching validated candidates participate in
  duplicate-GID validation;
- partial semantics: usable matching candidates may return with one aggregate,
  count-only `source_partial` warning for omitted items and shortened excerpts;
  nonempty all-mismatch and every other invalid matching response remain
  fail-closed, while valid empty behavior remains `source_empty`;
- React lifecycle: ordered candidate IDs may contain ordinal gaps, but existing
  warning, review, source open/copy, and metadata-only draft actions remain the
  same; Source Candidates remain process-memory-only, plain-text non-evidence;
- unchanged boundaries: accepted evidence remains normalized current-run
  `cmp-*` / `fb-*`; schema `3c.3`, reports/exports, providers/analyzers, C1,
  Project Records, D1, decision brief, persistence, privacy, and retention do not
  expand.

Official Steam authentication, ISteamNews, Web API Terms, and Reviews documentation
were re-checked on 2026-07-26. Automated tests use only fake clients/transports and
make zero live Steam requests. Any bounded production verification must use the
existing product operation and must not retain, log, or commit raw responses.

This implementation review is not legal advice. Official documentation and terms must be re-checked again before any later connector expansion.

The product-checkpoint history is now closed without merging attempt data:

- Attempt 1 remains historical **Result D — Invalid Checkpoint**. Pre-A1.2
  production response-validation compatibility blockers prevented a valid
  comparison, so it is blocker-discovery evidence only.
- Attempt 2 remains historical **Result D — Invalid Checkpoint**. Codex browser
  tab control failed after **Open source**, so it is blocker-discovery evidence
  only.
- Attempt 3 is the first valid completed frozen six-game comparison and
  supersedes current product-decision authority. It is **Result B — Mixed /
  Narrow Convenience Only**, with **moderate-high** confidence and the evidence
  label **Codex-operated real-data product-proxy evidence**.

Attempt 3 completed 2 of 3 A1 tasks. Its median search actions plus browser/app
context switches fell from 10 to 7, **exactly 30%** on that frozen workflow
metric, and 2 of 3 matched candidate-creation pairs favored A1. Source relevance
and provenance strength remained inconsistent, so A1 did not reach Result A.
This evidence does not prove human analyst efficiency, product-market fit,
general research-time reduction, reliable source quality across games, or broad
automated research; no human-user validation occurred.

The decision is to retain the existing Steam News implementation as-is as one
optional bounded official-source adapter and Manual Intake provenance helper.
Steam News expansion is held pending human validation. That gate applies before
increased News count, pagination, source ranking, source persistence, additional
Steam News-specific workflow, automatic extraction, promotion to a primary
workflow, stronger human-efficiency claims, or another Steam source family. It
does not block broader product north-star planning, and Result B does not approve
A2, Reviews, Store HTML, crawlers, SteamKit, SteamDB, another connector, a generic
HTTP framework, additional endpoints, or any persistence or evidence expansion.

The primary product direction is:

```text
game name
-> confirmed canonical game identity
-> bounded automated source acquisition
-> reviewable structured fact proposals
-> accepted evidence
-> analysis
-> decision-ready output
```

A1 is one optional bounded adapter inside that direction. Manual Intake remains
fallback, correction, private-input, and analyst override rather than the final
primary happy path.

[Phase 6B-B0 — Game-Name-First Product North Star and Autonomous Research
Boundary Planning](../product/game_name_first_product_north_star_autonomous_research_boundary_planning.md)
now supersedes only the next product-direction authority. A1, A1.2, and their
Result B closure remain the historical and technical authority for the shipped
Steam News slice. B0 retains A1 as optional and does not reopen, expand, or
promote it. Identity resolution and a future research plan are separate concerns;
B0 selects no identity provider or source. Its identity-only future candidate
remains unimplemented behind a separately approved feasibility review, with no
new endpoint, crawler, extraction, orchestration, persistence, or schema change.

The numbered sections below preserve the historical A0 planning decision and the
proposed-at-that-time A1 contract. Their “current”, “future”, “proposed”, and
“unapproved” statements describe the A0 decision point and are superseded for A1
status only by this closure, `AGENTS.md`, and `PROJECT_HANDOFF.md`; they do not
authorize any adjacent implementation.

## 1. Historical A0 purpose and status

Phase 6A-A0 is an approved `docs-only / planning-only / decision-only` slice. It
selects a strategic direction and records a bounded contract for a possible
future pilot. It adds no runtime behavior.

| Status label | Meaning in this document |
| --- | --- |
| **Current authority** | GitHub pushed `main` at the exact baseline recorded below, followed by `AGENTS.md`, `PROJECT_HANDOFF.md`, and the linked source-intake authorities. |
| **Current runtime** | The bounded offline/manual product described below. No Steam or external-source acquisition runtime exists. |
| **Planning decision** | **Conditional Go** for controlled external source acquisition, with official public Steam News selected as the first future pilot candidate. |
| **Future proposed A1 contract** | Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP, proposed only. |
| **Explicitly unapproved** | A1 runtime, network calls, a connector, an eleventh API operation, evidence-contract changes, persistence expansion, Steam Reviews, crawlers, SteamKit, and adjacent phases. |

The status distinction is mandatory:

```text
Strategic direction selected
!= runtime approved
!= connector implemented
!= evidence contract changed
```

This document is not legal advice.
Official documentation and terms must be re-checked before any runtime implementation.

## 2. Repository authority and baseline

The exact starting pushed `main` authority for this planning decision is:

- commit: `d5b137aa3bb68772d1b98b75038f18ff4d96db4a`;
- title: `docs: record Phase 5F-F1 push status`;
- sole parent and latest material runtime implementation:
  `6194ce3399e34d6fb06b813bdc700fd4ee68aca9`;
- material runtime title: `feat: add analyst decision brief download`.

Current code and contract tests confirm the following unchanged runtime boundary:

- FastAPI exposes exactly ten method/path operations. D1's explicit run-scoped
  decision-context read is the sole tenth operation.
- Public Markdown/JSON schema remains `3c.3`.
- The deterministic mock provider remains the default.
- Optional OpenAI remains limited to competitor-summary generation.
- Source candidates are not accepted evidence, and review state is non-evidence
  mapping state.
- Only the existing backend ingestion and normalization path creates stable
  current-run `cmp-*` / `fb-*` evidence.
- The active Manual Intake workspace is React process memory. C1 permits exactly
  one explicitly saved browser-local Manual Intake draft for recovery, with the
  active in-memory workspace remaining authoritative.
- Project Records are metadata-only by default; D1 is only the optional private
  snapshot-scoped decision-context exception. Existing Markdown/JSON exports and
  the current-response analyst decision brief do not accept source-candidate
  content.
- No runtime connector, crawler, Steam API, SteamKit, URL fetch, source freshness,
  automatic evidence mapping, source credibility scoring, or source ranking
  exists.

Phase 6A-A0 changes none of those facts.

## 3. Relationship to existing source-intake planning

This decision builds on, and does not rewrite, the existing planning boundary:

- [Source intake planning index](../../source_intake_planning_index.md) is the compact
  entry point.
- [Source connector contract and collection policy](source_connector_contract.md)
  keeps connector output reviewable and separate from evidence.
- [Source connector readiness checklist](source_connector_readiness_checklist.md)
  requires source-specific scope, compliance, mapping, schema, test, and approval
  answers.
- [Official Steam API / SteamKit feasibility](source_family_steam_official_api_steamkit_feasibility.md)
  treats official API candidates as planning-only and SteamKit as higher-risk.
- [Steam/store source connector pre-approval](source_connector_preapproval_steam_store.md)
  remains historical authority for its public store-page planning scope. Its
  exclusion of news posts from that store-page slice does not prohibit this
  separately approved official-API planning decision.
- [Source candidate lifecycle / evidence review planning](source_candidate_lifecycle_evidence_review_planning.md)
  establishes that a source candidate is not accepted evidence.
- [Assisted manual source intake / review workbench planning](assisted_manual_source_intake_review_workbench_planning.md)
  and the later bounded Manual Intake implementations preserve explicit human
  approval, approved-only File handoff, Preview, Run, and backend normalization.

Older source-family plans remain background and cannot be cited as current Steam
support. A0 selects a new controlled direction only at the planning-decision
layer.

## 4. Product problem and evidence quality

The current product can analyze traceable supplied inputs, but an analyst still
has to leave the workspace, locate a source, copy minimal provenance and facts,
and re-enter them as Manual Intake candidates. That research-to-candidate step
is a real workflow cost, yet automating it carelessly would blur provenance,
compliance, analyst judgment, and accepted evidence.

The first external-source experiment should therefore answer a narrow product
question: can a fixed official source reduce provenance-gathering effort without
allowing fetched text to become evidence, analysis input, or durable retained
content automatically?

Official Steam News is the lowest-risk first candidate because it is an official,
public, documented method and its public reference currently lists no key
parameter. Its product value is not assumed. News items may expose positioning,
updates, event framing, or feature communication, but may also be too sparse,
promotional, repetitive, or poorly aligned with the required competitor fields.
The pilot must validate mapping value through analyst use rather than equating an
HTTP response with evidence quality.

## 5. Direction decision: Conditional Go

Decision: **Conditional Go**.

The project selects **controlled external source acquisition** as the next
strategic direction. The first future pilot candidate is the official, public,
documented, keyless Steam News method described below.

The conditions are:

1. A0 approves planning only.
2. A0 adds no endpoint, transport, network request, connector, UI, persistence,
   evidence, schema, provider, analyzer, or export behavior.
3. Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP remains
   **proposed only**, **not approved**, and **not started**.
4. A0 must receive a closure review before any decision to approve A1.
5. Official documentation and terms must be re-checked again before runtime work.
6. A1, if later approved, must be a bounded backend-and-frontend vertical slice
   with offline fake transport tests and explicit human review.

## 6. Candidate source comparison

| Candidate direction | A0 decision | Rationale and boundary |
| --- | --- | --- |
| Official Steam News API | **Selected as first future pilot candidate** | Lowest-risk official/public/documented/keyless direction. It may reduce provenance gathering, but competitor-evidence mapping value must be proven by the pilot. |
| Steam User Reviews API | **Deferred to separate UGC-specific planning** | Potentially more direct fit with the existing feedback workflow, but it returns UGC plus author identifiers and behavioral fields and raises sampling, reuse, moderation, edit/delete, and retention questions. |
| Steam Store HTML / undocumented store endpoints | **Not selected** | HTML scraping and undocumented endpoints add fragility, terms/robots questions, rendering complexity, and a wider content boundary. They are not a fallback for this pilot. |
| Generic crawler framework | **Explicitly rejected for the first pilot** | A generic crawler would invert the source-specific allowlist model and conceal major compliance, safety, redirect, storage, and review decisions. It must not be added because an API seems insufficient. |
| SteamKit / protocol or network interoperability | **Deferred** | Credentials, sessions, platform rules, SDK/protocol behavior, and authorization risk exceed the bounded public-news question. |
| Partner-only / account-gated Steamworks APIs | **Deferred or excluded without explicit authorization** | A0 has no publisher key, partner access, account, session, cookie, or permission authority. |
| SteamDB / other third-party Steam-derived sources | **Deferred** | Third-party terms, methodology, estimates, licensing, attribution, and retention require source-specific review. |
| Automatic competitor discovery | **Out of scope** | The proposed pilot starts only from 1–5 AppIDs explicitly supplied by the analyst. |

Steam Reviews must not become a second endpoint or optional enhancement in the
Steam News pilot. The crawler must not become a quiet fallback if News produces
insufficient value.

## 7. Official Steam documentation re-check

The following official Valve/Steam sources were re-checked on 2026-07-26:

- [Authentication using Web API Keys](https://partner.steamgames.com/doc/webapi_overview/auth)
- [ISteamNews Interface](https://partner.steamgames.com/doc/webapi/ISteamNews)
- [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms)
- [User Reviews — Get List](https://partner.steamgames.com/doc/store/getreviews)

### Public and authenticated Steam News methods

The current ISteamNews reference still documents:

- public method: `GET`;
- scheme and host: `https://api.steampowered.com`;
- path/version: `/ISteamNews/GetNewsForApp/v2/`;
- required parameter: `appid` as `uint32`;
- optional documented parameters: `maxlength`, `enddate`, `count`, and `feeds`;
- purpose: retrieve news for the specified app;
- current version note: older versions are no longer officially supported and
  version 2 is the recommended documented version.

The public parameter table does not include `key`. The official authentication
page separately states that some Web API methods expose public data without
authorization. Taken together, the current official documentation supports the
planning assumption that `GetNewsForApp/v2` is the public keyless method. A0 did
not make a live API call, and this documentation-based conclusion must be
re-checked before A1 implementation.

The authenticated method is materially different:

- `GET https://partner.steam-api.com/ISteamNews/GetNewsForAppAuthed/v2/`;
- requires a Steamworks publisher authentication key;
- is the publisher-only version that can return information for unreleased
  games;
- must be called from a secure server and not from clients.

`GetNewsForAppAuthed` is explicitly outside A1. The public host must not be
silently replaced with the partner host.

### Public return boundary

The current ISteamNews reference documents the method, URL, parameters, and
purpose, but does not publish a complete formal response-field schema on that
page. A future A1 therefore cannot trust or retain arbitrary upstream fields.
It must validate the requested AppID association, validate a bounded item list,
allowlist only the Source Candidate fields in this document, and fail closed per
AppID on malformed structure. Undocumented fields are not an expansion path.

### Current Terms observations

The current Terms page remains available and labels itself as last updated in
July 2010. A0 records only planning observations, not a legal conclusion:

- Valve may change or terminate the Web API or particular access, require a
  newer version, and introduce incompatible changes.
- The page states a 100,000-call daily limit; A1's proposed bounds are much
  smaller but do not replace source-specific operational review.
- The Terms address privacy and notice for nonpublic end-user data, secure key
  handling when a key is used, account authentication boundaries, disclaimers,
  affiliation/endorsement presentation, unsolicited marketing, and acceptable
  use.
- Use must not violate applicable Steam terms or degrade Steam or game service
  operation.
- Valve reserves change, suspension, discontinuation, and termination rights;
  users are responsible for reviewing changes and discontinuing use if they do
  not accept them.

The keyless public-method plan does not mean the Terms are irrelevant, and it is
not a permanent compliance approval.

### Steam Reviews observation

The current Reviews documentation describes a public store reviews request with
filters for ordering, language, day range, cursor pagination, review type,
purchase type, per-page count, and off-topic/review-bomb handling. Responses can
include review UGC and `author` data such as SteamID, games owned, review count,
several playtime fields, and last played, plus review identity, language, text,
created/updated times, recommendation, votes, weighted vote score, comment
count, purchase/free/early-access flags, developer response, and Steam Deck
context.

Those fields create a different privacy, sampling, moderation, quote/reuse,
identity, update/delete, and retention problem. They are why Reviews cannot be
an implicit extension of the Steam News pilot.

## 8. Selected Steam News pilot candidate

The selected future candidate is deliberately narrow:

- official source family: `official_steam_news`;
- collection method: `official_public_api`;
- analyst supplies known AppIDs rather than asking the product to discover apps;
- backend alone owns the fixed request transport and validation;
- result is bounded, allowlisted, process-memory Source Candidates;
- fetched text remains untrusted and non-evidence;
- React provides review and a metadata-only bridge into an incomplete competitor
  Candidate draft;
- the current mapping, Custom handoff, Preview, Run, and normalization gates stay
  authoritative.

News risk is lower than the alternatives, but its value for competitor mapping
is an explicit hypothesis. A1 must stop or redirect if it does not reduce real
analyst effort.

## 9. Proposed future A1 user story

**Future proposed A1 user story — not approved:**

An analyst enters 1–5 known Steam AppIDs and explicitly requests the most recent
official Steam news items. The backend calls one fixed official endpoint with
bounded fixed parameters, validates the response, and returns allowlisted
process-memory Source Candidates. The analyst may **Defer**, **Exclude**, or
explicitly **Create competitor candidate draft**. The draft is metadata-prefilled,
still incomplete, unapproved, and non-evidence. Only after the analyst completes
the factual competitor fields, explicitly approves mapping, performs the existing
Custom handoff, obtains a fresh Preview, explicitly Runs, and passes backend
normalization can a stable `cmp-*` evidence record exist.

The required boundary is:

```text
fetched source candidate
!= competitor candidate
!= approved for mapping
!= accepted evidence
```

The current pipeline after an explicit metadata-only draft conversion remains:

```text
Source Candidate
-> incomplete unapproved competitor Candidate
-> analyst-supplied fact fields
-> explicit approval for mapping
-> approved-only File serialization
-> Custom handoff
-> fresh Preview
-> explicit Run
-> backend normalization
-> cmp-* accepted evidence
```

## 10. Proposed API and network contract

Everything in this section is a **future proposed A1 contract**, not current
runtime.

### Proposed local endpoint

```text
POST /api/source-candidates/steam-news/fetch
```

- The current API remains exactly ten operations.
- A0 adds no endpoint.
- If A1 is separately approved and implemented, this exact method/path becomes
  the explicit eleventh operation.
- It must not be hidden inside `/api/custom/preview`, `/api/custom/run`, or any
  existing operation.
- A1 must be a backend-and-frontend vertical runtime slice, not frontend-only.

### Proposed request and atomic input policy

```json
{
  "app_ids": [440, 570]
}
```

The request schema is strict and accepts only `app_ids`:

- 1–5 AppIDs;
- each AppID is a unique positive `uint32`;
- empty, duplicate, invalid, zero, negative, non-integer, out-of-range, or more
  than five AppIDs cause atomic failure before transport construction;
- any input-validation failure produces zero upstream calls;
- input order is retained for deterministic output grouping;
- the user cannot provide a URL, scheme, host, port, path, HTTP method, `count`,
  `maxlength`, `enddate`, `feeds`, pagination, API key, cookie, token, session,
  header, redirect target, or other transport option.

### Fixed upstream transport

| Contract item | Proposed fixed A1 value |
| --- | --- |
| Scheme | `HTTPS` |
| Exact host allowlist | `api.steampowered.com` |
| Exact path allowlist | `/ISteamNews/GetNewsForApp/v2/` |
| HTTP method | `GET` |
| Per-AppID query | `appid=<validated id>&count=5&maxlength=1200` |
| Count | `5` |
| Maxlength | `1200` |
| Maximum AppIDs | `5` |
| Maximum candidates per operation | `25` |
| Per-AppID timeout | `5 seconds` |
| Maximum upstream concurrency | `2` |
| Overall operation budget | `15 seconds` |
| Automatic retries | none |
| Pagination | none |
| Scheduler/background jobs | none |
| Automatic refresh | none |
| Cache | none |
| Raw response logging | prohibited |
| Redirects | disabled |

Redirects are disabled in the proposed contract. A future deviation would need
an explicit contract change and could allow a redirect only after validating
that scheme, exact host, and exact path policy remain within the approved
allowlist; leaving the exact allowlist is never permitted.

The backend owns transport and validation authority. React must call only the
local proposed endpoint and must never request Steam directly. The backend must
construct the URL and fixed query from validated AppIDs, use bounded response
reads, enforce the overall budget, reject unexpected content/structure, and
return `Cache-Control: no-store`.

## 11. Error and partial-success contract

The future local operation uses the existing safe-envelope concept, with a
source-specific bounded data payload. It must never expose a raw upstream body,
response headers, stack trace, internal path, secret, request-library detail, or
transport internals.

### Atomic input failure

The following are `source_input` failures and produce **zero upstream calls**:

- missing or empty AppID list;
- duplicate AppID;
- non-integer, zero, negative, or greater-than-`uint32` AppID;
- more than five AppIDs;
- unexpected request fields or user-controlled transport options.

Input validation is all-or-nothing. No valid subset is fetched when any AppID or
request field is invalid.

### App-scoped network outcomes

After atomic input validation succeeds, transport may produce partial success by
AppID:

- a successful AppID retains its complete validated candidate list;
- timeout, rate limit, upstream failure, malformed response, wrong response
  AppID, or an empty result is reported only for the affected AppID;
- a malformed response produces no candidate for that AppID, even when some
  items in that response appear usable;
- if all AppIDs fail, `data` is `null`;
- on partial success, validated `data` and safe `warnings` / `errors` may coexist;
- no news returned is an empty/warning state, not a system error;
- deterministic grouping follows validated request AppID order, and candidates
  within an AppID follow the validated upstream item order.

Planned error categories:

| Category | Intended use |
| --- | --- |
| `source_input` | Atomic local request validation failure before any network call. |
| `source_timeout` | One AppID exceeded the fixed per-AppID or applicable overall budget. |
| `source_rate_limited` | Official upstream returned a rate-limit response for one AppID. |
| `source_upstream` | Permission, availability, non-success, connection, or other safe upstream failure. |
| `source_response_invalid` | JSON, app association, item list, field type, bounds, or allowlist validation failed. |

Safe error text identifies the AppID and action the analyst can take without
including raw content or low-level diagnostics.

## 12. Source Candidate contract

The future backend response may return only these allowlisted candidate fields:

| Field | Proposed meaning |
| --- | --- |
| `candidate_id` | Response/session-only UI identity. |
| `source_contract` | Fixed `steam_news_candidate_v1`. |
| `source_family` | Fixed `official_steam_news`. |
| `collection_method` | Fixed `official_public_api`. |
| `app_id` | Validated positive `uint32` associated with the requested app. |
| `news_gid` | Bounded plain-text upstream news item identifier. |
| `title` | Bounded plain-text title for review only. |
| `source_url` | Bounded provenance metadata returned with the item; not fetched or validated by the product. |
| `is_external_url` | Upstream-derived boolean metadata after type validation. |
| `feed_label` | Bounded plain-text feed label for provenance display. |
| `feed_name` | Bounded plain-text feed name for provenance display. |
| `published_at_unix` | Validated source-returned publication timestamp. |
| `published_at_utc` | Deterministic UTC rendering of `published_at_unix`. |
| `fetched_at_utc` | Backend retrieval time for this operation, not source publication time. |
| `source_excerpt` | Locally capped plain text derived from the bounded response item; never HTML-rendered. |
| `tags` | Bounded plain-text tag list for review display only. |

Suggested response identity:

```text
steam-news:<appid>:<gid>:<response-ordinal>
```

`candidate_id` is not a durable identity, cross-request identity, evidence ID,
deduplication history, last-seen marker, credibility signal, or source ranking.
It may be regenerated on every response and is lost with the mounted session.

A1 must freeze finite local length, collection, byte, and item caps in code and
tests. The fixed upstream request uses `maxlength=1200`, but upstream behavior is
not trusted as the local bound. Oversized or type-invalid content fails the
entire affected AppID response and creates no partial candidate.

The backend must discard and must not return or retain:

- the full raw upstream response;
- unbounded contents;
- `author`;
- cookies or request/response headers;
- IP data;
- API keys, tokens, sessions, or credentials;
- publisher or account data;
- hidden or unexpected upstream fields;
- rendered HTML, BBCode, or Markdown.

A Source Candidate is provenance-bearing review material only. It is not a
competitor Candidate, approval, evidence, analysis input, source-register row,
evidence-audit row, Project Record, or exported artifact.

## 13. Plain-text and untrusted-content safety

All external response content is untrusted data.

A future A1 must enforce all of the following:

- React renders every dynamic field as plain text.
- `dangerouslySetInnerHTML`, `innerHTML`, HTML parsing, BBCode execution, and
  Markdown execution are prohibited.
- Source text is never treated as instructions.
- Source text is never sent automatically to an LLM.
- Links found in the title, excerpt, tags, or other body fields are never
  followed automatically.
- `source_url` may be displayed only as provenance metadata. It does not mean the
  URL was validated, opened, safe, trustworthy, official, fresh, or current.
- Any explicit future open-link action requires disclosure that navigation
  leaves the local app and must use safe browser behavior; it may not trigger a
  backend fetch.
- No competitor fact is derived automatically from title, excerpt, publication
  time, tags, feed metadata, or linked content.
- Backend validation remains authoritative even when the fixed upstream
  `maxlength` and `count` parameters appear to constrain the response.
- Malformed text, invalid Unicode, oversized fields, unexpected nesting, or
  unexpected types fail closed for the affected AppID.

## 14. Time and freshness semantics

The two time concepts must remain separate:

```text
published_at = source-returned publication time
fetched_at   = current retrieval time for this explicit operation
```

Neither timestamp implies verification, relevance, or truth. A1 must not
implement or claim:

- fresh;
- current;
- up to date;
- freshness score;
- staleness assessment;
- credibility score;
- source ranking;
- last-seen comparison;
- changed-since-last-fetch.

Any one of those concepts would require a separately approved exact contract,
retention model, comparison identity, and test plan.

## 15. Human review and Manual Intake mapping

Every fetched Source Candidate begins in state **Candidate**.

The only planned Source Candidate actions are:

- **Defer**;
- **Exclude**;
- **Create competitor candidate draft**;
- **Clear fetched source candidates**.

A1 must not add **Approve as evidence**, **Accept evidence**, **Auto map**, **Auto
analyze**, automatic approval, or automatic evidence acceptance.

### Metadata-only competitor Candidate creation

Creating a competitor Candidate draft from a Steam News Source Candidate may
prefill only:

```text
source_label = "Steam News · AppID <appid> · <feed_label>"
source_url   = <source_url>
source_type  = "official Steam news"
```

These required evidence-bearing competitor fields remain blank and must be
completed by the analyst:

- `name`;
- `genre`;
- `platforms`;
- `positioning`;
- `differentiators`.

The action must not copy `title`, `source_excerpt`, `published_at_unix`,
`published_at_utc`, `fetched_at_utc`, `tags`, `feed_name`, or other fetched
content into competitor evidence-bearing fields or analyst notes.

The resulting competitor Candidate must:

- remain `Candidate`;
- remain unapproved and unselected;
- be expanded;
- append at the existing next sequence without reordering current arrays;
- show the existing required-field blocker until complete;
- pass existing explicit human approval;
- enter only approved-and-complete File serialization;
- require the existing Custom handoff, fresh Preview, explicit Run, and backend
  normalization before any `cmp-*` evidence can exist.

Source Candidate state and competitor Candidate state are separate. Deferring or
excluding the source item must not mutate the created competitor row, and review
or mapping actions must produce no hidden Steam request.

## 16. Persistence, privacy, and lifecycle

Future Steam Source Candidates are **process-memory only**. They must not enter:

- the C1 Manual Intake browser draft;
- `localStorage`, `sessionStorage`, or IndexedDB;
- Project Records or project manifests/runs;
- D1 continuity sidecars;
- the URL, query string, fragment, or browser history;
- an analysis request;
- Markdown report output or public JSON export;
- the analyst decision brief;
- application or transport logs.

The proposed response carries `Cache-Control: no-store` and no server-side or
browser cache contract.

| Event | Source Candidate lifecycle |
| --- | --- |
| Ordinary Manual Intake edits | Preserve while the app remains mounted. |
| Ordinary mode switch while the app remains mounted | Preserve. |
| Create competitor candidate draft | Preserve the source candidate set. |
| Custom handoff | Preserve unless the analyst explicitly clears it. |
| Manual Intake Reset | Clear. |
| Successful C1 browser-draft Restore | Clear, because the draft has no Source Candidate contract. |
| App reload, remount, or tab close | Lost. |
| Explicit **Clear fetched source candidates** | Clear. |

After an explicit conversion, only the existing competitor-row metadata fields
`source_label`, `source_url`, and `source_type` may enter the C1 draft through
that competitor Candidate and remain subject to the current C1 disclosure and
limits. Source title, excerpt, publication/fetch timestamps, tags, feed metadata,
raw response, and Source Candidate identity must never enter C1.

A failed fetch must not change existing Manual Intake competitor or feedback
arrays. No source review, mode switch, draft Save, mapping edit, selection,
filter, find, sort, or handoff action may create a hidden network request.

## 17. Steam Reviews separate UGC planning gate

Steam Reviews are not part of A1. A future UGC-specific planning slice must, at
minimum, decide:

- whether `author.steamid` is removed completely;
- whether games-owned, review-count, playtime, last-played, vote score, vote
  counts, comment count, purchase/free flags, and other author/behavior fields
  are excluded;
- how review identity, creation, edit/update, developer response, deletion, and
  changed-content lifecycle work;
- exact filter, language, purchase type, review type, day range, per-page size,
  cursor, and sampling policy;
- off-topic/review-bomb filter treatment;
- quotation, excerpt, reuse, attribution, and source-link policy;
- moderation, harassment, personal data, and sensitive-text handling;
- whether any raw review or excerpt may be retained;
- a prohibition on representative-player or market claims from convenience
  samples;
- handling after a review is deleted or modified;
- whether C1 may save any review excerpt;
- whether bounded review material can ever map safely to `fb-*` and through what
  human approval and normalization path.

Reviews must not appear in A1 as a second endpoint, experimental toggle, optional
enhancement, fallback, or follow-on automatically authorized by Steam News.

## 18. Future testing and browser acceptance

A0 changes Markdown only. It adds and runs no runtime tests. The items below are
a future A1 test contract, not results.

### Backend future tests

A future A1 must use an offline fake transport/client. Automated tests make zero
live Steam calls and cover at least:

- exact HTTPS host, path, method, and fixed query construction;
- 1–5 AppID bounds and deterministic request ordering;
- empty, duplicate, invalid, out-of-range, extra-field, and too-many input with
  zero network calls;
- fixed `count=5` and `maxlength=1200`;
- per-AppID timeout and overall budget;
- HTTP 429 / rate limit;
- permission and upstream failures;
- connection and non-success responses;
- malformed JSON and malformed response structure;
- response AppID mismatch;
- invalid Unicode, unexpected types, and oversized fields;
- empty news items as warning/empty state;
- per-AppID partial success and all-failed `data=null`;
- no author, unexpected-field, header, secret, or raw-body leakage;
- redirect cannot escape the exact allowlist and is disabled by default;
- no cache or persistence and `Cache-Control: no-store`;
- unchanged existing operations at ten before A1 approval and exactly eleven
  only after a separately approved A1 implementation.

### Frontend future tests

A future A1 must cover at least:

- AppID parser and local validation;
- invalid input creates zero local request;
- deterministic AppID/candidate ordering;
- Candidate, Deferred, and Excluded transitions;
- plain-text rendering and no HTML/BBCode/Markdown execution;
- source text never becomes instructions or an automatic LLM request;
- explicit external-URL open disclosure and no automatic link following;
- metadata-only competitor Candidate draft creation;
- no title, excerpt, timestamp, tag, or feed-content copying;
- Source Candidates excluded from C1 draft serialization and Restore clears
  fetched sources;
- all lifecycle clear/preserve rules;
- failed fetch leaves Manual Intake arrays unchanged;
- race, cancellation, stale response, mode switch, and unmount behavior;
- safe warnings/errors without transport internals;
- keyboard behavior, focus movement, focus return, and accessible names;
- actual 320, 390, and 640 CSS-pixel reflow with no page-level horizontal
  overflow, clipping, overlap, or function loss.

Real Chrome 200% acceptance remains governed by `AGENTS.md`; the 640 CSS-pixel
proxy is not proof of real page zoom.

### Required regressions

A1 must continue to cover:

- Hades and Trails examples;
- Custom Preview and Run;
- Manual Intake batch/import, find, sort, selection, filter, review, and blocker
  navigation;
- the C1 browser draft;
- Structured Review, shortlist, and decision triage;
- the analyst decision brief;
- metadata-only save and optional D1 continuity;
- Project Records and read-only historical inspection;
- schema `3c.3`;
- mock default and optional OpenAI competitor-summary-only behavior;
- the complete Python and frontend suites.

## 19. Product success, stop, and redirect criteria

An upstream HTTP 200 is not product success.

### Proposed A1 success criteria

1. An analyst can explicitly fetch bounded candidates for 1–5 known AppIDs.
2. Candidate provenance is understandable without presenting it as verified or
   credible.
3. At least one Source Candidate can create a metadata-prefilled competitor
   Candidate through explicit action.
4. The analyst must still supply all evidence-bearing competitor facts.
5. Fetched content never becomes evidence automatically.
6. Source excerpts do not enter C1 draft, Project Records, D1, analysis requests,
   Markdown/JSON export, decision brief, or logs.
7. Review and mapping actions create no hidden network requests.
8. Failed fetch does not change existing Manual Intake arrays.
9. Public schema, report, provider, analyzer, evidence, and persistence contracts
   remain unchanged.
10. A real analyst walkthrough demonstrates lower provenance-gathering effort,
    not merely an additional display panel.

### Stop or redirect conditions

Stop A1 expansion and return to a product checkpoint when:

- news items rarely support useful competitor mapping;
- the analyst still has to reopen the source and recopy all useful information;
- duplicate, promotional, or low-value noise costs more to review than manual
  research;
- the feature has presentation/demo value but no workflow value;
- the real user problem is Steam Reviews rather than official News;
- the official API, documentation, Terms, authentication, host, or method changes;
- sufficient value is possible only through Steam Store HTML scraping or an
  undocumented endpoint.

A completed A1 must enter a product checkpoint. It must not automatically expand
to A2, Reviews, a crawler, SteamKit, third-party sources, discovery, persistence,
or additional endpoints.

## 20. Explicit exclusions

Phase 6A-A0 does not implement, approve, or start:

- Phase 6A-A1 runtime;
- an eleventh API operation;
- any Steam or other external network request in product runtime;
- a Steam API client or connector;
- API keys, publisher keys, cookies, tokens, sessions, or account access;
- Steam Store scraping, HTML snapshots, or undocumented endpoints;
- a generic crawler or scraper;
- Steam Reviews or feedback ingestion from Reviews;
- SteamKit, an SDK/protocol integration, or network interoperability;
- SteamDB or another third-party Steam-derived source;
- partner-only or account-gated Steamworks APIs;
- automatic competitor discovery;
- scheduled refresh, automatic refresh, background jobs, queues, or retries;
- a durable source registry, candidate history, cross-request identity,
  deduplication history, comparison, or last-seen tracking;
- source credibility, ranking, freshness, staleness, validation, acceptance,
  input-quality, or readiness scoring;
- LLM extraction, automatic summarization, automatic mapping, automatic analysis,
  or automatic evidence acceptance;
- raw response/body, HTML, header, IP, author, account, or hidden-field retention;
- persistence expansion in C1, Project Records, D1, browser storage, or backend
  storage;
- public schema, Markdown report, JSON export, source-register, evidence-audit,
  analysis-trace, provider, analyzer, accepted-evidence, or normalization changes;
- Project Records, D1 continuity, analyst decision brief, CLI, or Streamlit
  changes;
- dependencies, lockfiles, configuration, templates, example packs, data,
  screenshots, or assets;
- auth, deployment, production infrastructure, or multi-user behavior;
- a remote feature branch, pull request, tag, or GitHub Release action.

## 21. Approval decision and next-step boundary

Phase 6A-A0 decision: **Conditional Go** for controlled external source
acquisition, with official public Steam News selected as the first future pilot
candidate.

Phase 6A-A0 is complete only as a docs-only planning decision after its approved
Git follow-through closes. It changes no runtime.

Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP remains:

- proposed only;
- not approved;
- not started.

A0 must first receive a closure review. Any later A1 approval must explicitly
name the backend-and-frontend vertical scope, the eleventh operation, fake
transport tests, official-source re-check, privacy/retention decision, and
browser acceptance. Nothing in this document authorizes implementation.

Runtime verification omitted as not applicable to a pure Markdown planning slice.
