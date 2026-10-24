# Phase 6G-G10B — Steam User Reviews Bounded Bilingual Player-Feedback Source MVP Contract

> **Later bounded correction — Phase 6G-G10B.1.** G10B remains the base runtime
> authority. [G10B.1](phase_6g_g10b_1_bilingual_player_feedback_population_wording_prompt_and_trust_validator.md)
> aligns the player-feedback v2 prompt with the existing deterministic
> population-wording validator. It adds no source, operation, schema, retry,
> repair, frontend, or retention behavior.

## Classification and authority

Phase 6G-G10B is an explicitly approved backend, frontend, source-adapter,
provider-boundary, browser-continuation, test, and documentation runtime slice.
It implements the separately approved bounded player-feedback capability planned
by G10A and amended by G10A.1. G10A/G10A.1 remain the planning authority; this
document is the canonical shipped-runtime contract. Their historical planning
bodies remain intact.

G10B is additive. G9B remains the separate explicit IGDB + Steam Store limited
report, and G9B.2 remains the separate unchanged user-completed Steam product-page
handoff. G10B adds no accepted-evidence path, public schema migration, project or
report persistence, history, refinement, authentication, deployment, or general
Steam integration.

## Exact capability and operations

The local FastAPI inventory is exactly twenty method/path operations. G10B owns
only operations nineteen and twenty:

1. `POST /api/research-reports/igdb-steam-store-player-feedback`
2. `POST /api/research-reports/igdb-steam-store-player-feedback/user-page`

The direct request retains the exact five G9B fields: `igdb_id`,
`selected_title`, `steam_app_id`, `steam_expected_title`, and
`research_object_revision`. Its success discriminant is
`research_report_igdb_steam_store_player_feedback_run`.

The user-page route retains the G9B.2 strict `begin`/`submit`/`cancel` capsule
shape but uses capability-specific discriminants:

- `research_report_igdb_steam_store_player_feedback_browser_page_pairing`;
- `research_report_igdb_steam_store_player_feedback_browser_page_pairing_cancel`;
- `research_report_igdb_steam_store_player_feedback_browser_page_run`.

G10B owns a separate process-memory eligibility grant, coordinator, token, and
pairing namespace. A G9B.2 token cannot be submitted to G10B and a G10B token
cannot be submitted to G9B.2. Both capabilities share the existing selected
IGDB + Steam run guard so their source/model lifecycles cannot overlap.

All success and error responses remain strict `data`/`warnings`/`errors`
envelopes, carry `Cache-Control: no-store`, and stay below 1 MiB.

## Direct and browser architecture

The direct order is fixed:

1. configured OpenAI report-provider preflight;
2. exact-ID IGDB profile reacquisition and title parity;
3. one exact-AppID Steam Store product-page acquisition and title parity;
4. four bounded Steam User Reviews attempts in fixed order;
5. one combined private structured extraction;
6. deterministic trust, ownership, locator, and budget validation;
7. the unchanged membership-only primary selector;
8. deterministic report projection and current-response publication.

Required IGDB or Steam Store failure produces no report and no model call.
Review failure is independently atomic by language pair and can yield an exact
2-, 4-, or 6-Source-Record report.

The browser path is eligible only after the direct source returns the exact
same-AppID age-check classification. React explicitly begins the G10B pairing,
the unchanged WebExtension transfers only the current Steam product-page capsule,
and the backend validates that capsule before reacquiring IGDB and continuing
through the same review/report core. The raw capsule is not retained and a
pairing is single-use.

The production `webextension/` manifest, permissions, popup, service worker,
capture code, serializer, bridge protocol, marker/message fields, and bundle
entries are unchanged. The extension never requests Steam Reviews.

## Review transport

### October24 compatible Web API amendment

New application requests select `web_api_v1`:
`GET https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/`,
with one canonical `input_json` object containing `appid`, `filter:1`
(Recent), one-element `languages`, `cursor:"*"`, `review_type:1|2`
(positive/negative), `purchase_type:1` (All) and `num_per_page:20`.
The four-stratum order and all sampling, disclosure, timeout, response-size,
privacy, pair-isolation and no-retry boundaries below are unchanged.

Joint new-request scope binds
`english_schinese_positive_negative_first20_keep4_web_api_v1`; missing/old
scope fields preserve the old version and hash. A request grant permits only
its bound protocol. Saved/queued old requests and old report reading remain
compatible; no automatic endpoint fallback or repeated collection is permitted.
The new response is a message or its sole `response` wrapper, without the old
`success` field. Used fields remain strictly checked; missing disclosure
booleans are not silently false. Unknown/author fields remain discarded.
The [bounded source record](../../project/evidence-grounded-strategic-research.md#october24-bounded-source-follow-up)
owns dated wire evidence, failures and delivery status. This amendment changes
protocol selection and decoding only, not provider rights or public access.

### Preserved store_v1 request

The old bound protocol performs at most four credential-free GETs to
`https://store.steampowered.com/appreviews/{appid}` in this exact order:

1. `english` / `positive`;
2. `english` / `negative`;
3. `schinese` / `positive`;
4. `schinese` / `negative`.

Each URL has the exact ordered query:

```text
json=1&filter=recent&language=<language>&cursor=%2A&review_type=<polarity>&purchase_type=all&num_per_page=20
```

The request uses `Accept: application/json`, `Accept-Encoding: identity`, and
the repository-owned GMI User-Agent. It uses no Cookie, auth, proxy environment,
redirect follow, retry, repair, fallback, pagination, `day_range`, or
`filter_offtopic_activity`.

Each attempt has a 10-second timeout; the complete review stage has a 40-second
deadline. A response is bounded to 524,288 bytes, strict JSON and UTF-8, an
identity content encoding, and an application/json MIME type. Duplicate keys,
NaN/Infinity, invalid length, unsupported charset/encoding, redirects and
non-success status fail the owning response closed.

## Response, eligibility, and pair atomicity

Only these used fields are read: `language`, `review`, `timestamp_created`,
`timestamp_updated`, `voted_up`, `steam_purchase`, `received_for_free`, and
`written_during_early_access`. Author/account data, recommendation IDs, votes,
developer responses, and all unknown fields are discarded before projection.

Returned language and recommendation polarity must equal the owning request.
Malformed used fields fail the complete owning response. The per-item receive
ceiling is 8,000 Unicode scalars and 32,000 UTF-8 bytes. Eligible text is 20–800
Unicode scalars and at most 3,200 UTF-8 bytes; text is never truncated.

One primary omission bucket is assigned in this order: short, overlong, unsafe
or not meaningful, duplicate. English retains the established minimum-three
whitespace-token Unicode-alphanumeric predicate. `schinese` requires either:

- at least six Unicode-name CJK unified/compatibility ideograph scalars and at
  least eight Unicode-alphanumeric scalars; or
- the unchanged English whitespace-token predicate.

No language detector, tokenizer, NLP library, or Simplified/Traditional
reclassification is introduced. The October3 correction excludes the exact
observed Steam moderation notice as not meaningful player text, in the existing
unsafe/not-meaningful omission bucket. Matching uses normalized whitespace and
case, optionally removing one balanced italic BBCode wrapper; it does not remove
reviews merely discussing moderation. Original received counts, provider order,
sample caps and previously saved reports remain unchanged.

Dedupe is source-stratum-local and exact: NFC, CRLF/CR to LF, Python edge strip,
Unicode whitespace collapse to one ASCII space, Unicode casefold, then UTF-8
SHA-256. Provider order wins. Each stratum projects its first four eligible
unique reviews, with no borrowing across language or polarity. The private
canonical segment remains bounded to 7,500 scalars and 30,000 UTF-8 bytes.

A language pair publishes both positive and negative strata or neither. Positive
failure skips that pair's negative request. Negative failure discards the already
validated positive projection. The other language pair remains independently
eligible.

## Source Records and public coverage

Collected Source Records have this exact relative order:

1. `igdb_game_profile`;
2. `steam_store_app_page`;
3. `steam_user_reviews_recent_english_positive`;
4. `steam_user_reviews_recent_english_negative`;
5. `steam_user_reviews_recent_simplified_chinese_positive`;
6. `steam_user_reviews_recent_simplified_chinese_negative`.

Unavailable pairs contribute no Source Record. Review records expose exact
request identity, language/polarity, UTC retrieval and projected time range,
aggregate counts, platform, scope, UGC attribution, non-representativeness, and
count-only safe excerpts. They contain no review prose or reviewer identity.

Private item locators are exact projected local ordinals such as
`reviews[english:positive:01]` and
`reviews[schinese:negative:01]`. They are not provider review IDs.

The operation-level coverage label is
`Limited bilingual player-feedback research report`. It publishes an exact
source count of 2, 4, or 6; fixed maximum received/projected counts of 80/16;
per-pair status and per-stratum aggregate counts; and explicit false values for
representativeness, prevalence estimation, language-as-market-proxy, raw-review
retention, and independent triangulation.

## Private extraction and trust

The additive private preset is
`selected_igdb_steam_store_player_feedback_v1`. Existing G4 and G9B presets and
private schema hashes remain unchanged. The new total and publishable ordinary
fact caps are 32. Section caps are 7 game-profile, 4 positioning, 5 core, 4
strength, 4 weakness, 4 feedback-theme, zero competitor/recent/opportunity/next,
and 4 limitation facts.

The combined provider-only schema requires the five existing G9B base arrays
plus seven review arrays: two strength, two weakness, two language-specific
feedback, and one cross-language feedback family. Every array is required;
unsupported slots are empty. Review drafts are `quotation_summary` only and
carry a private `support_mode` of `positive`, `negative`, or `contested` that is
removed before generic/public fact conversion.

Deterministic Python validates exact source/language/polarity ownership, unique
references, 2–4 strength/weakness support, 2–8 language-specific support, 4–8
cross-language support, pair volume thresholds, support mode, 2+2 bilingual
references, four distinct normalized hashes, exact scope prefixes, prohibited
population wording, original and NFKC-shadow identity patterns, and quotation
overlap bounds of 20 English or 12 Chinese scalars. Any failure rejects the
complete extraction before trusted IDs or selector invocation. There is no
truncation, repair, retry, partial publication, or third model call.

Successful configured runs remain exactly one extraction plus the unchanged
primary selector, both with `store=False`. Review facts are optional primary
candidates; no review or language quota is imposed on the selector.

## Report and React behavior

React retains the existing G9B action and adds the explicit
`Generate bilingual player-feedback report` action with a conspicuous bounded
scope disclosure. It makes no request before click. Age-gate continuation uses
the capability-specific endpoint while preserving the one token-free DOM marker
and keeping the token only in a React ref.

The result shows pair status and positive/negative projected counts, then reuses
the exact twelve-section navigation, top findings, claim-to-fact-to-source
inspector, Report/Evidence/Markdown/JSON tabs, downloads, and focus contracts.
The inspector may show Source Record metadata and review item locators but never
review prose. Pending or failed reruns preserve the prior current response;
successful reruns replace it.

When no pair is collected, the three review sections are `source_unavailable`.
When at least one pair is collected but no lawful review fact exists, they are
`insufficient_evidence`. Lawful facts make only their owning sections available;
contested support is not automatically a cross-source conflict.

## Privacy, retention, and non-capabilities

One raw response is validated and projected before its raw body/text reference
is released. Review projections and serialized extraction input remain
request-scoped through structured parsing and trust validation, then their
application references are released. Only trusted aggregate facts reach the
selector and report.

Raw review text, projected review text after the trust boundary, authors,
SteamIDs, recommendation IDs, profiles, permalinks, developer responses,
screenshots, Cookie/session/account state, and raw capsule data do not enter the
public report, logs, errors, browser storage, project records, decision
continuity, report history, diagnostics, or repository fixtures. This is an
application no-retention claim, not a cryptographic secure-erase claim.

G10B is not comprehensive market research, China-market research, sentiment
measurement, a review score, prevalence, representative sampling, a crawler,
general Steam integration, competitor research, Route 4, history, persistence,
or refinement. Language is never treated as nationality, residence, region,
sales geography, or market preference.

## Offline acceptance and delivery record

All automated fixtures are synthetic and contain no copied live review prose.
The required gates cover transport, response models, Unicode eligibility,
sampling/dedupe, 2/4/6 projections, private schema and old-schema hashes, trust
and malicious output, report/API relationships, capability-isolated browser
pairing, React lifecycle, existing G2/G4/G9B/G9B.2 compatibility, WebExtension
protected-tree compatibility, full Python/frontend/extension suites, static
privacy/hash checks, and real local Chrome/Edge acceptance against fake sources.

Pre-delivery verification passed 218 focused Python tests, both clean and
hostile-provider 1,457-test full pytest suites, Ruff, strict mypy, fixture-default
CLI compatibility, the default-parallel 42-file / 746-test React suite and build,
and the unchanged 12-file / 64-test WebExtension suite plus both builds. Local
Chrome and Edge completed full and partial direct reports and the capability-
specific browser continuation. The two terminal browser reports produced six
Source Records each; their combined ledger contained eight review requests, two
extractor calls, two selector calls, and zero external requests. Exact 320/390/640
CSS-pixel responsive checks and real Chrome 200-percent zoom retained reflow,
actions, coverage, focus return, URL continuity, and clean consoles. Download
buttons were activated, while native Save As/disk read-back is not claimed.
Production extension detail views and the built manifest confirmed version
`0.1.0`, Manifest V3/service-worker packaging, exact `activeTab` plus `scripting`
permissions, and only the optional local GMI origin. Automated tests prove no
browser-storage writes; a separate native storage-inspector read-back was not
available through the browser-control sandbox and is not claimed.

The approved delivery path is direct fast-forward delivery from the local
`codex/phase-6g-g10b-bilingual-steam-player-feedback` branch, followed by the
normal compact two-file status correction. The material document records no
unperformed commit, merge, push, tag, Release, live-provider acceptance, or
native Save As claim; final immutable Git state belongs in `PROJECT_HANDOFF.md`
and the historical milestone ledger after delivery.
