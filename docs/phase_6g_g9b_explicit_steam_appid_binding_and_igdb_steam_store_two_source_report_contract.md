# Phase 6G-G9B — Explicit Steam AppID Binding and IGDB + Steam Store Limited Two-Source Report

> **Later bounded continuation:** [Phase 6G-G9B.2](phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md)
> retains this direct seventeenth operation and adds one separate user-page
> eighteenth operation for an exact eligible same-AppID age-check outcome.
> Ordinary direct G9B success and every non-eligible redirect/error remain
> unchanged. G9B.2 is not broad Steam integration, discovery, crawling, challenge
> automation, browser-session import, persistence, or provider permission.
>
> **Later parser correction:** [Phase 6G-G9B.3.1](phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md)
> corrects the shared About-heading false negative for both this direct source and
> G9B.2 capsules. It adds no request, route, provider call, schema, permission, or
> retention authority.

## Classification and authority

Phase 6G-G9B is a `runtime implementation / local-only experimental source adapter / explicit-action limited two-source report` slice. It adds one bounded Steam Store product-page source beside the existing selected exact-ID IGDB game-profile source. It does not implement the general multi-source North-Star report, source search, history, persistence, refinement, market evidence, player evidence, or provider-wide acceptance.

The accepted operating risk is narrow: local-only, single-user, explicit-action, one-request, no-retry, no-crawl, no-retention, and visibly disclosed. Automation and reuse terms remain unresolved. Successful technical access is not Valve permission.

## Explicit Steam identity lifecycle

React accepts only a known positive uint32 Steam AppID and the expected Store display title. Input, Review, Cancel, and Confirm are local and make zero request. Confirm creates one App-owned volatile composite object:

```text
igdbId
selectedTitle
steamAppId
steamExpectedTitle
researchObjectRevision
```

The revision is monotonic across bind, clear, rebind, and selected-IGDB invalidation. Editing or clearing the binding and changing or clearing the IGDB selection invalidate the old composite, abort its active request, and prevent a late response from replacing current state. Shell navigation preserves a still-valid composite. No URL, history, browser-storage, Project Record, or report-history write occurs.

The existing **Generate profile report** action remains the separate G4 one-source path. Only **Generate limited report** invokes G9B.

## Seventeenth API operation

G9B adds only:

```text
POST /api/research-reports/igdb-steam-store-profile
```

The strict JSON request has exactly five keys:

```json
{
  "igdb_id": 1942,
  "selected_title": "Hades",
  "steam_app_id": 1145360,
  "steam_expected_title": "Hades",
  "research_object_revision": 9
}
```

IDs and revision are strict positive integers; Steam AppID is bounded to `1..4294967295`. Booleans, floats, numeric strings, extra keys, query parameters, multipart bodies, source text, URLs, paths, and provider settings are rejected. Titles are nonempty after bounded normalization and capped at 180 Unicode scalars and 720 UTF-8 bytes without case folding.

Success `data` has exactly six ordered keys:

```text
operation
research_sources
coverage
rendered_markdown
json_export
run_metadata
```

The operation is `research_report_igdb_steam_store_profile_run`. `research_sources` contains exactly ordered `igdb_game_profile` and `steam_store_product_page` projections. `coverage` is exact:

```json
{
  "report_label": "Limited multi-source research report",
  "source_count": 2,
  "collected_dimensions": [
    "identity_and_profile_metadata",
    "official_product_description"
  ],
  "not_collected_dimensions": [
    "player_feedback",
    "competitor_context",
    "recent_official_developments",
    "commercial_market_context"
  ],
  "independent_triangulation": false
}
```

The response uses the existing safe envelope, `Cache-Control: no-store`, and the existing 1 MiB projected-success cap. Any failure publishes `data: null`; there is no partial source, Markdown, JSON, or G4 fallback.

## Exact Steam Store request

The production adapter owns one fixed request per explicit G9B generation:

```text
GET https://store.steampowered.com/app/{positive_uint32_app_id}/
```

It uses implicit port 443, no query or body, fixed descriptive User-Agent, `Accept: text/html`, `Accept-Encoding: identity`, `Accept-Language: en-US,en;q=0.9`, and `Connection: close`. Redirect following, transport/application retries, ambient proxies, cookies, authentication, browser execution, JavaScript, search, pagination, secondary resources, alternate endpoints, and fallback are disabled.

Timeouts are connect 3 seconds, read 8 seconds, write 8 seconds, pool 3 seconds, and overall 10 seconds. Streamed bytes are capped at 1,048,576. Optional Content-Length must be strict ASCII decimal, must not exceed the cap, and must equal the completed byte count. MIME is normalized exact `text/html`; charset is absent or case-insensitive `utf-8`; content encoding is absent or case-insensitive `identity`; decoding is strict UTF-8.

HTTP redirects fail as `source_redirect_rejected`; 404/410 as `source_unavailable`; 429 as `source_rate_limited`; other non-200 responses as `source_http_status`. Timeout, transport, size, MIME, encoding, UTF-8, identity, structure, and parser errors are safe and contain no source text or transport detail.

## Production ownership and projection

Production code is owned by:

```text
src/game_market_intel/sources/steam_store_html.py
src/game_market_intel/sources/steam_store_transport.py
src/game_market_intel/sources/steam_store_product_page.py
src/game_market_intel/research_reports/steam_store_source_projection.py
src/game_market_intel/research_reports/steam_store_fact_projector.py
src/game_market_intel/services/selected_igdb_steam_research_report.py
src/game_market_intel/api/igdb_steam_store_report.py
```

`src/game_market_intel` never imports `tools.diagnostics`. The G9A.3 harness remains a historical diagnostic artifact; test-only parity runs a shared synthetic structure corpus independently through diagnostic and production parsers.

The private `steam_store_product_page_v1` projection contains only schema version, AppID, validated title, validated canonical URL, observed English language, bounded short description, bounded About text, deterministic limitation events, and aware-UTC retrieval time. It requires exactly one HTML root/lang/canonical/OG/short/About contract, exactly one first-nonempty normalized `About This Game` structural heading, and one or two nonempty exact-equivalent `apphub_AppName` titles. Later nonempty About content headings are projected as independent ordered block lines; empty headings are inert. Missing or duplicate markers, pre-marker nonempty headings, case-sensitive title mismatch, foreign AppID, unsafe URL shape, missing/duplicate containers, or ambiguous heading structure fails closed.

Canonical and OG URLs require exact HTTPS host, no userinfo, explicit port, query, fragment, percent-encoded path, or repeated slash, and only `/app/{id}/` or `/app/{id}/{ASCII-safe-slug}/`. HTML entities are decoded; text is NFC-normalized; inline whitespace collapses; About blocks use LF; the structural marker is omitted by capture identity while content-heading text remains. Script, style, form, control, frame, canvas, media, picture, and source subtrees are ignored.

Short description is capped at 500 scalars/2,000 bytes, About at 3,500/14,000, combined text at 4,000/16,000, and canonical projected JSON at 6,000/24,000. Necessary text truncation uses the longest bounded prefix plus one ellipsis and emits an exact typed limitation event. Title and identity fields are never truncated.

Raw HTML is held only long enough for strict UTF-8 decoding and projection, is removed before report work, is excluded from dataclass representations, and never enters a typed projection, Source Record, fact, claim, audit, response, export, log, cache, history, or persistence.

## Source Record, excerpt, locators, and budget

G9B publishes exactly two ordered Source Records:

1. existing `identity_official_metadata` / `igdb_game_profile`;
2. `official_product_page` / `steam_store_app_page`.

The Steam label is `Steam Store product page — <validated title>`. Attribution states that it is a Valve-hosted page whose product copy is developer/publisher-controlled Store marketing material. The reuse note states the accepted unresolved automation/reuse risk, that technical availability is not Valve permission, that Store copy is not independent verification/player sentiment/market-performance evidence, and that raw HTML and complete product copy are not retained or exported.

Content identity is the SHA-256 of stable canonical projected JSON, never raw HTML. Retrieval time is excluded from content identity and deterministic Source ID input. The public excerpt is a deterministic, incomplete prefix of the normalized short description capped at 200 scalars/800 bytes with one ellipsis; complete short/About copy is never public.

Registered Steam locators are:

```text
json:steam_store_product_page_v1#/short_description
json:steam_store_product_page_v1#/about_text
json:steam_store_product_page_v1#/projection_limitation_events
```

The private `selected_igdb_steam_store_v1` preset requires exact ordered IGDB and Steam slots. Its ordinary cap is 18: at most 13 IGDB drafts and 5 Steam drafts. Section caps are game profile 7, product positioning 4, core experience 5, evidence/limitations 2, and zero for strengths, weaknesses/pain points, player feedback, competitors, recent developments, opportunities/risks, and next checks.

Steam short copy may yield one `product_positioning` quotation summary. Steam About may yield two product-positioning and one core-experience quotation summaries total. A deterministic Python projector may add one Steam projection-limitation observation. Model-produced Steam observations, inferences, sentiment, strengths, weaknesses, competitors, recent developments, risks, opportunities, next checks, and game-profile facts are forbidden.

Publication requires at least one lawful IGDB game-profile fact and at least one publishable Steam-owned product-positioning or core-experience fact. Duplicate canonical drafts, owner/segment/section/total overages, unknown source/locator/type/schema, and missing required coverage fail closed. Non-null conflict-group facts are nonpublishable; there is no automatic winner or independent-triangulation claim.

## Atomic orchestration and provider ledger

The successful order is OpenAI configuration preflight, the unchanged exact-ID IGDB token/validate/Games/revoke lifecycle, selected-title validation, one Steam request, strict transport/HTML/AppID/title projection, raw-body discard, two ordered validated materials, deterministic projections, one bounded extraction over declared segments, owner/locator/budget validation, trusted IDs, one flat primary-fact selection, deterministic claims/sections/audit, Markdown/JSON, strict API cross-check, and one current response.

The external/provider ledger is exactly one Twitch token request, one validation, one IGDB Games request, one revoke, one Steam Store GET, one OpenAI extraction, and one OpenAI selection. Retry, fallback, repair, redirect follow, Steam search, alternate Steam request, and third model call are zero. G9B owns a full-run guard separate from G4 and uses the existing independent source guards. Cancellation closes active response/client state and publishes nothing.

G8A.2 aligns the configured selected-profile extractor with this source-local
budget. Each model-produced draft must carry exactly one reference to exactly one
declared IGDB or Steam text segment. Similar propositions from the two sources
must remain separate source-local drafts; the selected prompt forbids merged
support, corroboration, comparison, consensus, contradiction, and cross-source
inference. The provider validates that exact-one rule in a private strict schema,
then converts successful values to the unchanged generic `FactDraft`. Invalid
multi-reference output fails after the one extraction call with the same safe
provider error, zero selection calls, and atomic zero publication. Direct G9B and
the G9B.2 browser-handoff continuation share this corrected factory path.

G8A.3 separately exposes the existing per-fact-type owner maxima in the model
contract. The `selected_igdb_steam_store_v1` provider schema has required arrays
for IGDB summary positioning (1), IGDB storyline core experience (1), Steam short
positioning (1), Steam About positioning (2), and Steam About core experience (1).
The selected input carries those same current-plan maxima alongside each segment's
unchanged total. Exact source/locator/segment binding precedes deterministic
flattening in that order. Steam About `1 positioning + 2 core` and `3 positioning`
therefore fail after one extraction with zero selection and zero publication;
`2 positioning + 1 core` remains lawful. No budget, public schema, retry, repair,
fallback, or call count changes.

## React presentation

The confirmation alert dialog displays the exact AppID and expected title, focuses Confirm deterministically, returns focus to Review on Cancel/Escape, and moves focus to **Generate limited report** after Confirm. The limited scope shows collected and missing dimensions, current-response retention, `independent_triangulation = false`, and both risk disclosures. Change/Clear remain available during a run so they can invalidate and abort it. Duplicate Generate is disabled while active.

The third strict TypeScript result discriminant validates exact top-level/nested keys, source order and binding, coverage arrays and order, report/source/fact/claim/audit relationships, OpenAI online two-call metadata, required IGDB and Steam facts, Markdown equality, and exact canonical Steam URL. Success replaces the current selected-report result; same-composite failure preserves the prior result/tab/inspector. Both source families are inspectable through the existing focus-managed evidence inspector.

Downloads remain Blob-based and current-response-only with exact names:

```text
<safe-title>-igdb-<id>-steam-<appid>-limited-report.md
<safe-title>-igdb-<id>-steam-<appid>-limited-report.json
```

MIME, bytes, revocation, URL/history, storage, and ordinary-route continuity retain existing contracts.

## Verification and acceptance limits

All automated verification is fake-only and offline. It covers request construction, transport bounds, status mapping, parser structure/normalization/truncation, G9A.3 parity, no raw-body representation, exact source slots, owner/locator/type/segment/section/total budgets, required Steam coverage, atomic provider failures, guards/cancellation, API shapes and inventory, G2/G4 compatibility, migration-manifest identity, React lifecycle, stale handling, both-source evidence inspection, downloads, and lazy routing.

The implementation performs no live Steam, Twitch, IGDB, OpenAI, Wikidata, or site request and reads no credential or `.env` value. G9A.3's fixed-Hades observations established only bounded parser feasibility; G9B implementation is not live multi-game acceptance, target-user acceptance, provider-wide reliability, or Valve permission.

## Non-goals

G9B adds no Steam search, AppID guessing, arbitrary URL fetcher, crawler, browser impersonation, generic downloader, second Steam endpoint, retry/fallback, source ranking, source credibility score, sentiment/performance inference, current-analysis evidence, schema migration, Project Record, automatic-report history, persistence, refinement, replay, PDF, auth, deployment, multi-user behavior, or general multi-source capability. G4 remains a separate unchanged one-source operation. G2 fixtures, G4 request/response/query/fields, public automatic-report schemas, current-analysis schema `3c.3`, dependencies, and Environment configuration remain unchanged.
