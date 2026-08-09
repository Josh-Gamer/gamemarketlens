# Phase 6G-G10A — Bounded Player-Feedback Evidence Dimension Source Method and Trust Contract Planning

> **Later runtime relationship:** G10A and G10A.1 remain the planning authority.
> [Phase 6G-G10B](phase_6g_g10b_steam_user_reviews_bounded_bilingual_player_feedback_source_mvp_contract.md)
> is the separately approved implementation. This historical planning body remains
> intact and must be read as decision-time planning rather than current runtime
> status.

> **Later bilingual amendment:** G10A remains the historical method-selection
> authority. Current future runtime language/sampling authority is G10A read
> together with
> [G10A.1](phase_6g_g10a_1_bounded_english_and_simplified_chinese_steam_review_language_sampling_and_trust_contract_amendment.md).
> G10A.1 supersedes only the English-only language, request-strata, sampling,
> eligibility, Source Record, evidence-support, quotation-overlap, checkpoint, and
> target-user-acceptance portions. G10A's endpoint choice, exact AppID binding,
> UGC/privacy posture, aggregate-paraphrase-only rule, no raw retention, no
> prevalence, two-model-call ceiling, and G10B separate-approval boundary remain
> current. The English-only wording below is preserved as G10A decision-time
> history; it is not the latest future language/sampling contract.

**Project:** Game Market Intelligence Agent
**Repository:** `Josh-Gamer/game-market-intelligence-agent`
**Classification:** docs-only / planning-only / product-and-source decision / UGC sampling-and-trust contract / zero runtime
**Planning date:** 2026-08-08
**Repository authority reviewed:** `f95b243c90dc2eb837c1b4144eab3520e7ec4e35` — `docs: record Phase 6G-G9B.2.2 push status`
**Public-source research date:** 2026-08-08

---

## 1. Planning status and selected outcome

Phase 6G-G10A is complete as a repository planning contract. It changes no
runtime behavior and makes no provider request.

The selected outcome is:

> **Outcome 1 — Select Valve's documented Steam User Reviews — Get List method as the first automatic-report player-feedback source method, under a fixed two-request recent-English positive/negative sampling contract, request-scoped raw text, aggregate paraphrase-only publication, and explicit non-representativeness limits.**

The exact future source method is the documented public endpoint:

```text
GET https://store.steampowered.com/appreviews/{appid}
```

with two sequential, non-paginated requests over the exact already-reviewed Steam
AppID:

```text
positive:
?json=1
&filter=recent
&language=english
&cursor=%2A
&review_type=positive
&purchase_type=all
&num_per_page=20

negative:
?json=1
&filter=recent
&language=english
&cursor=%2A
&review_type=negative
&purchase_type=all
&num_per_page=20
```

The positive request occurs first and the negative request second. `day_range` is
not sent because Valve documents it as applicable only to `filter=all`.
`filter_offtopic_activity=0` is not sent; Valve's documented default exclusion of
off-topic activity therefore remains in effect.

This is one source method with two fixed sentiment strata. It is not two
independent evidence families, a representative sample, sentiment prevalence, a
review score, a crawler, a Store-page scrape, a Community-page scrape, or a
provider-wide acceptance result.

A future runtime implementation is eligible only through a separately approved
G10B slice. G10A itself approves no source request, adapter, API operation, public
schema change, model-call change, persistence, history, refinement, credential,
live checkpoint, tag, or Release.

---

## 2. Product problem and why this method is selected

The shipped selected-game automatic report currently combines:

1. one exact-ID IGDB game-profile source; and
2. one explicitly bound Steam Store product-page source.

That pair can support identity, profile, declared positioning, and declared core
experience. It cannot honestly establish what players repeatedly value, what they
repeatedly dislike, or which themes are contested. The resulting report therefore
leaves Strengths, Weaknesses and player pain points, and Player-feedback themes
uncollected, while Opportunities and risks and Agent summary and next checks lack
player-language premises.

Player feedback is the next highest-information evidence dimension selected by
G6 and confirmed by the post-G9B.2 product checkpoint. The Steam review method is
selected because:

- Valve documents a programmatic User Reviews Get List endpoint;
- the method binds directly to the exact Steam AppID already reviewed for G9B;
- it exposes review text, provider-owned recommendation polarity, language,
  timestamps, and bounded acquisition metadata;
- it needs no account, Cookie, API key, browser extension, page HTML, or arbitrary
  URL;
- it can add direct support for three high-value report sections without weakening
  semantic-support rules; and
- a two-stratum bounded sample makes positive and negative evidence available for
  analysis without pretending to estimate population sentiment.

The method is not selected because Steam reviews are complete or representative.
Valve itself describes reviews as one feedback channel, documents that reviews can
include product, value-proposition, business-practice, and community experience,
and documents off-topic/review-bomb behavior. Those characteristics make the
source useful but require prominent sampling and interpretation limits.

---

## 3. Official first-party evidence reviewed

G10A uses only official Valve/Steam first-party public material for the method and
trust decision:

1. [Steamworks — User Reviews - Get List](https://partner.steamgames.com/doc/store/getreviews?l=english)
   documents `GET store.steampowered.com/appreviews/<appid>?json=1`, the supported
   filters, language, cursor, review type, purchase type, page size, default
   off-topic filtering, and returned fields.
2. [Steamworks — User Reviews](https://partner.steamgames.com/doc/store/reviews)
   describes reviews as a customer feedback channel, explains display and review
   score distinctions, documents review bombing and off-topic moderation, and
   links the programmatic review API.
3. [Steam Subscriber Agreement](https://store.steampowered.com/subscriber_agreement/)
   identifies reviews as user-generated content and grants the relevant UGC
   license to Valve and its affiliates; it does not establish a blanket third-party
   republication license for GMI.
4. Valve's User Reviews documentation states that using a review in marketing
   material requires permission from that reviewer.

These sources support selecting the documented retrieval method. They do not
supply a legal opinion, a promise of indefinite endpoint stability, a general
right to republish review prose, a statistical representativeness claim, or a
provider permission conclusion beyond the documented programmatic method.

G10A therefore selects a conservative reuse posture:

```text
retrieve bounded review text for request-scoped analysis
→ discard author identity and unused account metadata
→ publish aggregate paraphrases only
→ retain no raw review text
→ reproduce no individual review quotation
```

Any future verbatim quotation, screenshot, review permalink, author attribution,
raw review archive, or marketing use requires a separate permission and product
contract.

---

## 4. Exact research-object binding

The future review source is eligible only for a selected research object that
already has the current G9B-style exact binding:

```text
confirmed IGDB game ID and selected title
+ analyst-reviewed Steam AppID and expected Steam title
+ successful exact-title Steam product-page validation
+ current composite research-object revision
```

The review adapter accepts no game name, search query, arbitrary URL, review URL,
Community Hub ID, DLC parent inference, edition inference, or model-proposed
identity.

Binding rules:

- `{appid}` is the same positive uint32 Steam AppID used by the validated Steam
  product-page source.
- The source does not independently discover or correct the AppID.
- Base game, DLC, demo, soundtrack, edition, and regional package identities are
  distinct AppIDs. No parent/base relationship is inferred.
- Changing the selected IGDB object, Steam AppID, expected title, or composite
  revision invalidates pending review work and any compatible current response.
- A review response contains no authority to override the selected title.
- Review Source Records and facts bind to the exact current research-object ID and
  revision.

This preserves one authoritative identity path and prevents cross-game review
leakage.

---

## 5. Exact future acquisition contract

### 5.1 Host, path, method, and order

Only these two requests are eligible:

```text
1. GET https://store.steampowered.com/appreviews/{appid}
   json=1
   filter=recent
   language=english
   cursor=*
   review_type=positive
   purchase_type=all
   num_per_page=20

2. GET https://store.steampowered.com/appreviews/{appid}
   json=1
   filter=recent
   language=english
   cursor=*
   review_type=negative
   purchase_type=all
   num_per_page=20
```

The query is constructed by code from fixed parameter values. The user supplies
no URL or query component. Query encoding uses `%2A` for the initial cursor.

### 5.2 Transport bounds

A future adapter must freeze and test all of the following:

- HTTPS only;
- exact host `store.steampowered.com`;
- exact path `/appreviews/{appid}`;
- no redirect follow;
- no retry;
- no fallback;
- no pagination;
- no Cookie, session, account, Steam credential, API key, or browser state;
- no ambient proxy credentials and `trust_env=False` or equivalent;
- `Accept: application/json`;
- `Accept-Encoding: identity`;
- exact `User-Agent: GameMarketIntelligenceAgent/0.1 (+https://github.com/Josh-Gamer/game-market-intelligence-agent)`;
- a ten-second maximum per request and a twenty-second maximum for the complete
  two-request review stage;
- at most 524,288 encoded response bytes per request;
- `application/json` with optional UTF-8 charset only;
- strict UTF-8 JSON;
- one response object and no JSON duplicate keys, NaN, or Infinity; and
- no raw-body logging, persistence, export, error echo, or diagnostic retention.

The future implementation may lower a bound after fake and separately approved
real-source evidence, but it may not widen a bound silently.

### 5.3 Atomic source-family collection

The first runtime contract is all-or-nothing at the player-feedback source-family
acquisition boundary:

- both fixed requests must complete with a valid documented response;
- a transport, MIME, UTF-8, JSON, response-shape, identity, polarity, or size
  failure in either stratum makes the whole player-feedback dimension
  `source_unavailable` for that run;
- no facts from the successful stratum publish when the other stratum fails;
- a valid response containing zero usable reviews is not a source failure; it is
  collected-but-insufficient evidence; and
- optional-source failure may permit a partial automatic report only under a
  separately approved coverage preset that exposes the missing dimension.

This prevents a one-sided transport failure from masquerading as a balanced
player-feedback sample.

---

## 6. Response projection and privacy minimization

### 6.1 Used fields

The future adapter may read only these documented review fields:

```text
language
review
timestamp_created
timestamp_updated
voted_up
steam_purchase
received_for_free
written_during_early_access
```

The adapter may read `success`, the returned review count, and the response cursor
only to validate the response. It does not use the returned cursor for another
request.

### 6.2 Discarded fields

The following are never copied into validated material, model input, Source
Records, facts, logs, errors, reports, or persistence:

```text
author.steamid
author.num_games_owned
author.num_reviews
author.playtime_forever
author.playtime_last_two_weeks
author.playtime_at_review
author.deck_playtime_at_review
author.last_played
recommendationid
votes_up
votes_funny
weighted_vote_score
comment_count
developer_response
timestamp_dev_responded
primarily_steam_deck
```

Unknown provider fields are bounded by the response-byte ceiling and discarded;
they do not become a forward-compatible evidence channel.

### 6.3 Required item validation

For every item considered for projection:

- `language` must be exactly `english`;
- `voted_up` must exactly match the request stratum;
- timestamps must be positive integers and `timestamp_updated` must not precede
  `timestamp_created`;
- the review must be a valid bounded string with no prohibited control data;
- the receive ceiling is 8,000 Unicode scalars and 32,000 UTF-8 bytes per review;
- no field is truncated; and
- malformed values in any used field fail the owning response closed.

Unused provider fields do not become validation authority.

---

## 7. Sampling, ordering, and text eligibility

### 7.1 Acquisition pool

Each response contains at most the requested 20 reviews, in Valve's documented
`recent` order. Provider order is preserved.

This yields a maximum acquisition pool of:

```text
20 recent English positive reviews
+ 20 recent English negative reviews
= 40 received review items
```

There is no pagination, random sampling, helpfulness reranking, model ranking,
score weighting, region inference, or cross-language expansion.

### 7.2 Analysis sample

Within each stratum, Python selects at most the first eight eligible unique review
items in provider order. Each canonical stratum segment is additionally capped at
7,500 Unicode scalars and 30,000 UTF-8 bytes so it remains inside the current
8,000-character validated-material boundary. If the next whole eligible item would
cross either segment ceiling, that item and every later item are omitted with a
count-only deterministic limitation; no review is truncated. The maximum
model-visible sample is therefore:

```text
8 positive
+ 8 negative
= 16 reviews
```

An item is eligible only when its original review text:

- contains 20–800 Unicode scalars;
- contains at most 3,200 UTF-8 bytes;
- contains at least three whitespace-delimited tokens with at least one Unicode
  alphanumeric character;
- is not empty, link-only, emoji-only, control-only, or repeated-character-only
  under a deterministic safe-text predicate; and
- is not an exact deterministic duplicate of an earlier eligible item.

No eligible item is text-truncated. Items outside the bounds are omitted and
counted in a deterministic limitation.

### 7.3 Duplicate policy

Duplicate detection is conservative and deterministic. It applies only to sample
membership, not to the review text supplied for an accepted item.

The duplicate key is derived from:

```text
Unicode NFC
→ CRLF/CR converted to LF
→ Python default edge strip
→ all Unicode whitespace runs collapsed to one ASCII space
→ Unicode casefold
→ UTF-8 SHA-256
```

The first item in provider order is retained. Later items with the same key are
omitted. There is no fuzzy, embedding, model, author, or semantic deduplication.

### 7.4 Effective time scope

The source time scope is not a fixed-day window. It is:

> latest available English positive and negative review strata at retrieval time,
> bounded to the first 20 received and first eight eligible unique items per
> stratum.

Each Source Record records the UTC retrieval time plus the oldest and newest
creation timestamps among its projected items. Positive and negative strata may
cover different effective time spans. The report must state that difference and
must not imply a common date window.

---

## 8. Language, region, platform, and acquisition scope

The first runtime contract is deliberately narrow:

- language: English only, through `language=english`;
- region: unspecified/global Steam endpoint response; no reviewer region exists in
  the selected fields and none is inferred;
- platform: Steam user-review ecosystem for the exact AppID;
- purchase: `purchase_type=all`, with `steam_purchase`, `received_for_free`, and
  Early Access flags retained only as aggregate sampling context;
- review polarity: Valve's `voted_up` boolean, not model sentiment;
- time: recent provider order at retrieval, not a fixed population window; and
- product scope: exact AppID only.

English is a source filter, not a reviewer nationality or market-region claim.
Steam feedback is not all-platform feedback. `purchase_type=all` mixes Steam
purchases, keys, free access, and other documented acquisition contexts; the report
must disclose that mix and must not compare it to the official Steam review score.

Language expansion, region-specific interpretation, all-language multilingual
extraction, platform comparison, or separate Steam-purchase-only analysis requires
a later contract.

---

## 9. Rating/text normalization and conflict policy

`voted_up` is the sole provider-owned recommendation polarity for this source.
The model may not relabel a positive item as negative or a negative item as
positive.

The review text is used only to identify themes within the provider-owned stratum.
The first runtime does not calculate sentiment, star ratings, review scores,
positive percentages, prevalence, weighting, or confidence.

Rules:

- `strength_signal` facts may use only positive-stratum review locators;
- `weakness_signal` facts may use only negative-stratum review locators;
- `player_feedback_signal` facts may use either stratum;
- a contested theme must cite at least one positive and one negative locator;
- a text/polarity tension remains part of the bounded source material and may
  produce a limitation, but it cannot silently change the provider label;
- no individual review becomes a report claim; and
- no fact may use “players,” “most players,” “the community,” “generally,” or a
  percentage as a population claim unless a later approved statistical contract
  supports it.

Permitted public wording is bounded, for example:

```text
Within the recent English review sample, multiple negative items mention ...
```

Prohibited wording includes:

```text
Players generally dislike ...
Most users report ...
The Steam community agrees ...
```

---

## 10. Spam, abuse, and review-bomb handling

Valve's documented default off-topic filtering remains active because the future
requests do not pass `filter_offtopic_activity=0`.

GMI adds only deterministic, non-semantic sample hygiene:

- safe text validation;
- minimum meaningful-text threshold;
- exact normalized duplicate removal;
- omission of link-only, control-only, emoji-only, and repeated-character-only
  items; and
- omission counts in limitations.

The first runtime does not claim to detect:

- coordinated product-related review campaigns;
- sarcasm;
- brigading that remains in Valve's response;
- paid or incentivized reviews;
- copied text with semantic variation;
- bots or fake accounts;
- malicious-but-well-formed prose; or
- representative sentiment.

No model-owned spam classifier is added. A visible deterministic limitation must
state that provider moderation/default filtering and conservative local hygiene do
not eliminate manipulation, off-topic material, or selection bias.

---

## 11. Quotation, paraphrase, and PII contract

### 11.1 Public-output rule

The automatic report publishes aggregate paraphrases only. It publishes no:

- verbatim review quotation;
- reviewer name, SteamID, profile URL, review ID, or permalink;
- review-text excerpt in a Source Record;
- screenshot;
- developer response;
- direct marketing testimonial; or
- raw review appendix.

### 11.2 Model-output validation

A future G10B implementation must reject the complete extraction result if any
fact statement, subject, limitation, or conflict label:

- contains a URL, email-like address, SteamID-like identifier, `@` handle, phone-
  like sequence, or other forbidden identity pattern;
- contains an exact contiguous 20-or-more-Unicode-scalar substring from any
  individual review after line-ending normalization; or
- contains a review-local ordinal presented as an external identity.

The overlap validator is deterministic and runs before trusted fact IDs.

### 11.3 Retention

Raw response bodies and projected review text are request-scoped process memory.
They are released after source-to-fact extraction succeeds or fails. They are not
retained in:

- automatic-report JSON;
- Markdown;
- Source Record safe excerpts;
- Project Records;
- report history;
- browser storage;
- logs;
- exceptions; or
- diagnostic artifacts.

A future report-history capability must continue to exclude raw reviews unless a
separate private/UGC retention contract is approved.

---

## 12. Source Record contract

A successful player-feedback stage creates exactly two ordered Source Records
after the existing IGDB and Steam Store records:

```text
1. identity_official_metadata / igdb_game_profile
2. official_product_page / steam_store_app_page
3. player_feedback / steam_user_reviews_recent_positive
4. player_feedback / steam_user_reviews_recent_negative
```

Each review Source Record contains:

- the exact research-object ID and revision;
- the exact Steam AppID;
- the exact documented endpoint and fixed query;
- UTC retrieval time;
- `language=English`;
- `platform=Steam`;
- no region claim;
- effective oldest/newest projected review timestamps;
- received, eligible, duplicate-omitted, unsafe/short/overlong-omitted, and
  projected counts;
- a hash of the bounded canonical aggregate material;
- a non-quoting safe excerpt such as “Eight recent English positive Steam reviews
  were included in the bounded analysis sample.”;
- Valve/Steam attribution and an explicit user-generated-content note; and
- a reuse note stating request-scoped analysis, aggregate paraphrase-only output,
  no author identity, no quotation, no raw retention, and no representative-market
  claim.

Fact locators use only local source ordinals such as:

```text
reviews[positive:01]
reviews[negative:04]
```

They do not expose provider review IDs or user identities.

The two review Source Records are distinct records but one `player_feedback`
source family and one upstream provider role. They do not count as independent
triangulation merely because positive and negative strata are separate requests.

---

## 13. Fact mapping and budgets

The future player-feedback source contributes only these fact types:

| Fact type | Maximum drafts | Source rule | Classification |
| --- | ---: | --- | --- |
| `strength_signal` | 4 | positive stratum only; at least two distinct review locators | `quotation_summary` |
| `weakness_signal` | 4 | negative stratum only; at least two distinct review locators | `quotation_summary` |
| `player_feedback_signal` | 4 | at least two distinct locators; contested themes use both strata | `quotation_summary` |
| `limitation` | 2 | deterministic sample/omission/non-representativeness projection | `observation` |
| **Total** | **14** | no silent truncation | — |

The future extractor receives a maximum of two bounded review segments, one per
stratum, with item-local ordinals and only the minimal retained flags. Each segment
has an exact fact-type, classification, source, and maximum-count allowlist.

The extractor may return zero facts. Python remains authoritative for:

- research-object binding;
- source-reference resolution;
- minimum-two-item support;
- positive/negative locator legality;
- contested-theme cross-stratum support;
- duplicate fact handling;
- fact IDs;
- section mapping;
- public claim text;
- public claim classification;
- section status; and
- total and per-section budgets.

The player-feedback source does not directly emit:

```text
competitor_signal
recent_development
opportunity_signal
risk_signal
next_check
product_positioning
game_profile
core_experience
```

Player-feedback facts may later become premises for supporting-only multi-source
opportunity/risk inference, but a single review family does not independently
establish an opportunity or risk. The current inference independence rule remains:
record diversity is not automatically evidence-role diversity.

A future G10B preset would raise the private ordinary-draft ceiling from the
current G9B 18-draft preset to at most 32 drafts:

```text
existing IGDB + Steam Store maximum: 18
player-feedback maximum:             14
future bounded total:                32
```

That future preset requires separate runtime approval and exact public-schema and
claim-budget proof. G10A does not change the current 18-draft runtime.

---

## 14. Report-section coverage

| Report section | G10A effect on a future runtime |
| --- | --- |
| Executive summary | Review facts become eligible ordinary primary candidates; no source-diversity quota is added. |
| Game profile | No direct review fact. |
| Product positioning | No direct review fact; player feedback may later contextualize declared positioning. |
| Core experience and differentiation | No direct review fact; review themes may later contextualize perceived experience. |
| Strengths | Directly eligible from repeated positive-stratum signals. |
| Weaknesses and player pain points | Directly eligible from repeated negative-stratum signals. |
| Player-feedback themes | Directly eligible from repeated positive, negative, or contested themes. |
| Competitor comparison | Remains `not_collected`; reviews do not create competitors. |
| Recent developments | Remains `not_collected`; reviews do not establish dated official developments. |
| Opportunities and risks | No direct review facts; later supporting-only multi-source inference may use review premises. |
| Agent summary and next checks | Remains separately gated; the review source does not create free next-check prose. |
| Evidence and limitations | Gains deterministic sample, language, acquisition, omission, and non-representativeness limitations. |

The future player-feedback dimension therefore directly targets three currently
missing high-value sections and materially improves the candidate fact pool for
the executive summary without manufacturing broader research coverage.

---

## 15. Minimum evidence thresholds and section statuses

A valid source response can still produce no publishable fact.

### Strengths

`strengths` can become `available` only when:

- at least three eligible positive reviews were projected; and
- at least one validated strength fact cites at least two distinct positive
  locators.

Otherwise the section is `insufficient_evidence` when collection succeeded.

### Weaknesses and player pain points

`weaknesses_and_player_pain_points` can become `available` only when:

- at least three eligible negative reviews were projected; and
- at least one validated weakness fact cites at least two distinct negative
  locators.

Otherwise the section is `insufficient_evidence` when collection succeeded.

### Player-feedback themes

`player_feedback_themes` can become `available` only when:

- at least six eligible reviews were projected across both strata; and
- at least one validated player-feedback fact cites at least two distinct
  locators.

A contested theme additionally requires one locator from each stratum.

### Status meanings

```text
not_collected
= the report preset did not attempt the player-feedback method

source_unavailable
= either fixed request failed transport or validation

insufficient_evidence
= both requests succeeded but the bounded sample supported no lawful claim

conflicting_sources
= validated feedback facts enter an explicit unresolved conflict group

available
= at least one lawful publishable claim exists; not adequacy or representativeness
```

A zero-review or low-volume game is therefore not a source failure. It is a valid
collected outcome with insufficient evidence.

---

## 16. Primary selection and synthesis boundary

G10A changes no selector semantics.

A future report continues to use:

```text
one bounded source-to-fact extraction call
one bounded primary-fact selection call
zero retry
zero fallback
zero repair
store=False
```

The second call may select lawful review facts among the ordinary candidates, but
it receives no source-diversity quota and no requirement to select a Steam review
fact. Python still publishes every lawful ordinary fact once and uses exact fact
text for public claims.

The correct response to a metadata-heavy Top findings result is first to add
higher-information facts and evaluate multiple reports. G10A does not force a
review fact into Top findings merely to make source coverage look diverse.

No third model role, sentiment model, spam model, ranking model, translation call,
summary repair call, or prevalence model is approved.

---

## 17. Freshness and current-response-only behavior

The future adapter performs fresh requests only after an explicit report action.
It has:

- no cache;
- no persisted cursor;
- no background refresh;
- no stale response fallback;
- no ETag/history store;
- no review edit/delete reconciliation; and
- no report history through G10A.

The report states the exact UTC retrieval time and effective projected timestamp
ranges. A review may be edited or removed after retrieval. The current response is
therefore a bounded observation at one retrieval time, not durable truth.

A failed or canceled run creates no Source Record, fact, claim, report, or history
record. A later approved history feature may retain only the public report bundle
and source/fact/claim manifest, not raw review text.

---

## 18. Future API and orchestration direction

G10A does not change the exact eighteen-operation API.

A future runtime must use a separate explicit report capability rather than
silently widening direct G9B. The reason is product honesty and compatibility:

- current G9B is an IGDB + Steam Store limited profile/storefront report;
- a review-enabled report has materially different UGC, sampling, privacy,
  limitation, source, and failure contracts; and
- existing G4/G9B/G9B.2 request/result bytes and recovery behavior must remain
  compatible.

G10B must separately decide the exact FastAPI path, request model, response
discriminant, operation number, React scope disclosure, and whether the selected
report is labelled a limited player-feedback research report or a broader preset.
It may not claim the full general-report preset while competitor and recent-
development dimensions remain uncollected.

The future orchestration order should remain deterministic:

```text
provider preflight
→ exact IGDB reacquisition and cleanup
→ exact Steam Store product-page acquisition or accepted browser handoff
→ two fixed Steam review requests
→ bounded review projection and raw-body release
→ one extraction call over declared source segments
→ trusted facts and deterministic publication
→ one primary selection
→ current-response report
```

No review request occurs merely because the user searches, confirms, reviews a
binding, opens Advanced tools, or prepares a browser handoff.

---

## 19. Automated test and fixture contract for a future runtime

All automated tests remain fake and offline. G10B must include at least:

### Request and transport

- exact positive and negative URLs and query order;
- positive request before negative request;
- exact AppID binding;
- no user-supplied URL;
- no redirects, retries, pagination, fallback, Cookies, auth, or ambient proxy;
- timeout and byte ceilings;
- MIME, UTF-8, JSON duplicate-key, NaN/Infinity, and status handling;
- one response failure causing all-or-nothing player-feedback unavailability; and
- zero model calls after source failure.

### Response projection

- 0, 1, 20, and more-than-20 returned review cases;
- positive/negative polarity mismatch;
- language mismatch;
- malformed and boundary timestamps;
- minimum/maximum receive text;
- eligible 20/800-scalar boundaries;
- UTF-8 byte boundaries;
- unknown-field discard;
- author/SteamID and unused-field non-retention;
- deterministic first-eight selection;
- exact duplicate normalization and first-item preservation;
- empty, link-only, emoji-only, control-only, repeated-character-only, short, and
  overlong omission counts;
- mixed Steam purchase/free/Early Access flags; and
- different positive/negative effective time spans.

### Trust and publication

- no review ID, SteamID, profile, URL, author metadata, or review text in Source
  Record safe excerpts;
- deterministic 20-scalar overlap rejection;
- URL/email/handle/phone/SteamID-like output rejection;
- positive-only strength and negative-only weakness locator enforcement;
- minimum-two-locator fact support;
- contested-theme cross-stratum support;
- per-type and total draft budgets;
- no opportunity/risk/competitor/recent-development/next-check fact from the
  review source;
- `not_collected`, `source_unavailable`, and `insufficient_evidence` distinctions;
- no prevalence wording;
- source/fact/claim relationship integrity;
- one extraction + one primary selection only;
- current G2/G4/G9B/G9B.2 exact compatibility;
- exact operation inventory selected by G10B;
- public schema/hash compatibility; and
- no raw body, review text, source snapshot, Project Record, browser storage, or
  history retention.

### Required fixture families

- adequate mixed sample;
- positive-only usable sample;
- negative-only usable sample;
- low-volume and zero-review sample;
- exact duplicates across and within strata;
- provider order differences;
- spam/template/link/emoji/control text;
- mixed-language and language-mismatch items;
- rating/text tension;
- Early Access and free-copy flags;
- off-topic filtering metadata;
- oversized response and oversized review;
- malicious prompt-injection review text;
- PII/identity-like text;
- malformed response and unknown fields;
- wrong AppID lifecycle state;
- source unavailable/rate-limited result; and
- extractor zero-fact output.

No live Steam, Twitch, IGDB, OpenAI, Wikidata, browser, account, Cookie, credential,
or provider challenge is permitted in automated verification.

---

## 20. Separately approved real-source checkpoint contract

G10A makes a later bounded real-source checkpoint eligible but does not authorize
it.

A future checkpoint must be protocol-first and use at least six predeclared games:

```text
2 modern high-volume titles
1 lower-volume independent title
1 legacy title
1 free-to-play title
1 unreleased or zero-review control
```

The protocol must freeze exact AppIDs, selection rationale, request count, source
method, clocks, artifact schema, privacy scrub, no raw review retention, and
Pass/Mixed/Fail/Hold/Invalid taxonomy before any request.

The maximum review-request budget is exactly twelve requests for the six cases:
one positive and one negative request per game, with no retry or pagination.
Any IGDB, Steam Store, or OpenAI calls require their own separately stated budget
and credentials permission.

The checkpoint evaluates:

- valid response availability;
- projection success;
- eligible sample counts;
- language and polarity conformity;
- duplicate/omission burden;
- fact support and section availability;
- source/fact/claim integrity;
- privacy/non-quotation behavior;
- report value over the two-source baseline; and
- whether the selected method is useful across high-, low-, free-to-play, legacy,
  and zero-review cases.

It does not establish statistical representativeness, all-Steam reliability,
provider permission beyond the documented method, or broader UGC reuse rights.

---

## 21. Target-user product acceptance contract

Independent product acceptance should occur only after a separately approved
G10B runtime and bounded real-source checkpoint.

Minimum design:

- at least three target-user-like participants other than the developer;
- at least two different reports reviewed per participant;
- at least one report with meaningful positive and negative themes;
- at least one low-volume or one-sided report;
- tasks covering Generate → section review → evidence inspection → download; and
- no exposure of raw review text or user identity.

Acceptance questions:

1. Can the participant identify one supported strength and one supported weakness?
2. Can the participant explain that the sample is recent, English-only, bounded,
   intentionally split by polarity, and not representative prevalence?
3. Can the participant distinguish official product claims from sampled player
   feedback?
4. Are the new sections more useful than the IGDB + Steam Store baseline?
5. Do sample limitations remain visible without overwhelming the primary report?
6. Are any themes misleading, overly broad, or unsupported by the evidence
   inspector?
7. Does the participant want history/refinement after seeing the richer report?

A later product acceptance should not pass if participants repeatedly interpret
sample balance as population sentiment, cannot distinguish official and player
sources, or find the new themes less useful than the added complexity.

---

## 22. Alternatives considered and rejected for the first runtime

### One mixed `review_type=all` request

Rejected because the returned recent page may be heavily one-sided and therefore
cannot reliably expose both strengths and weaknesses within a small fixed sample.
Two fixed strata improve bounded thematic coverage while remaining explicitly
non-prevalence.

### `filter=all` helpfulness sampling

Rejected because Valve documents a sliding `day_range` behavior that can broaden
time windows to find results. The first runtime favors transparent recent ordering
and reports its actual effective timestamp spans.

### Pagination or 100-review pages

Rejected because they increase UGC volume, privacy surface, response size,
extraction cost, and representativeness temptation without being necessary to
prove the product value of the dimension.

### `language=all`

Rejected for the first runtime because multilingual interpretation, translation,
language balance, and regional meaning need a separate contract. English-only is
narrower and testable.

### Steam Store or Community review HTML

Rejected because the official documented review-list method is more structured,
bounded, and testable than page scraping. G10A adds no HTML parser or browser path.

### Partner-only or account-authenticated review tooling

Rejected because GMI researches arbitrary selected games and must not depend on
publisher ownership, partner access, Steam accounts, or credentials.

### Third-party review aggregators, Reddit, forums, or social media

Rejected for the first player-feedback source because they introduce separate
identity, terms, moderation, sampling, privacy, attribution, and retention
contracts. They remain future source-specific possibilities, not fallback.

### Manual upload only

Retained as an Advanced correction/private-input path, but rejected as the next
default source method because it does not advance the game-name-to-report automatic
journey.

---

## 23. Compatibility and unchanged authority

G10A changes no runtime. The following remain exact:

- eighteen current API operations;
- G4, G9B, and G9B.2 routes and request/result contracts;
- G9B.2.1/G9B.2.2 semantic closure;
- `automatic_research_report_v1`;
- `general_game_report_v1`;
- current-analysis schema `3c.3`;
- twelve section IDs and five statuses;
- deterministic section allocation and public prose;
- `src-* → fact-* → claim-*` relationships;
- the extractor as the sole model-owned source-to-fact semantic classification
  boundary;
- the 1–5 primary-fact selector;
- the current G9B 18-draft preset;
- one extraction and one primary selection;
- two model calls on successful current report paths;
- `store=False`;
- no retry, fallback, or repair;
- current-response-only automatic reports;
- no automatic-report Project Record, history, reopen, or refinement;
- no raw source/capsule retention;
- WebExtension permissions and pairing;
- current-analysis `cmp-*` / `fb-*` evidence; and
- Manual Intake and Project Records privacy boundaries.

The existing current-analysis `fb-*` path does not automatically become an
automatic-report review source. A future bridge requires an explicit mapping and
refinement contract; G10A selects only the documented automatic public review
method.

---

## 24. Stop conditions for a future implementation

Stop and return for separate approval if implementation requires:

- a different review host, endpoint, query, language, page size, ordering, or
  purchase scope;
- pagination, retry, redirect, fallback, cache, or background refresh;
- arbitrary URLs or review discovery;
- Cookie, account, API key, browser state, or partner access;
- raw review, author, SteamID, review ID, profile, permalink, or screenshot
  retention;
- verbatim quotation or marketing use;
- a model-owned spam detector, sentiment relabeler, prevalence estimate, or
  representative-market claim;
- author-level weighting, helpfulness weighting, playtime weighting, review score,
  or cross-user profiling;
- multilingual or region-specific expansion;
- a third model call;
- direct opportunity/risk, competitor, recent-development, or next-check facts
  from the review source;
- silent expansion of G9B instead of an explicit review-enabled capability;
- public schema migration without exact compatibility approval;
- history, refinement, private-material retention, deployment, auth, or multi-user
  behavior; or
- live provider execution without a frozen separately approved protocol.

---

## 25. Planning acceptance criteria

G10A closes when:

1. exactly one source method is selected;
2. the host, path, parameters, request order, and non-pagination contract are
   frozen;
3. research-object binding uses the existing exact Steam AppID/title relationship;
4. language, platform, region, purchase, polarity, and time scope are explicit;
5. sample size, ordering, item eligibility, duplicate handling, and minimum
   evidence thresholds are explicit;
6. review-bomb/spam limits are honest and bounded;
7. rating/text normalization and contested-theme rules are explicit;
8. author identity and unused account metadata are excluded;
9. quotation, paraphrase, overlap, PII, retention, and attribution rules are
   frozen;
10. Source Record order, types, locators, and safe excerpts are defined;
11. fact-type, classification, source, section, and total budgets are defined;
12. source unavailable and insufficient evidence are distinguished;
13. offline fixture and test requirements are complete;
14. later real-source and target-user acceptance are separately gated;
15. current runtime/API/schema/provider/history/privacy authority remains
   unchanged; and
16. no live request, credential access, runtime file, tag, or Release change
   occurs.

All criteria are satisfied by this document.

---

## 26. Recommended next action

The next eligible action is a separately approved runtime contract and
implementation slice:

> **Phase 6G-G10B — Steam User Reviews Bounded Player-Feedback Source MVP**

G10B should implement only the exact G10A method through fake/offline verification,
add one explicit review-enabled current-response report capability, preserve the
existing report core and two-model-call ceiling, and keep raw review text
request-scoped and non-public. The exact G10B approval must separately freeze the
FastAPI operation, request/result discriminants, private coverage preset, React
scope disclosure, and delivery acceptance.

G10A does not itself approve G10B.

---

## 27. Closure statement

Phase 6G-G10A closes as **Outcome 1 — exact method selected**.

The selected principles are:

> **Use Valve's documented structured review method rather than scraping review pages.**

> **Balance the bounded analysis sample for thematic coverage, then state clearly that it cannot estimate player sentiment prevalence.**

> **Publish aggregate supported themes, not user identities or copied review prose.**

> **Add player-feedback information before adding orchestration, history, or more browser engineering around an underpowered report.**

No Steam, Twitch, IGDB, OpenAI, Wikidata, browser, account, credential, Cookie,
provider dashboard, live checkpoint, runtime adapter, API operation, public schema,
report history, persistence, tag, or GitHub Release action is part of this planning
slice.
