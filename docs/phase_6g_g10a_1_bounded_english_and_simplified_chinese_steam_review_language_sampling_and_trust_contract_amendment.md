# Phase 6G-G10A.1 — Bounded English and Simplified-Chinese Steam Review Language, Sampling, and Trust Contract Amendment

> **Later runtime relationship:** G10A and G10A.1 remain the planning authority.
> [Phase 6G-G10B](phase_6g_g10b_steam_user_reviews_bounded_bilingual_player_feedback_source_mvp_contract.md)
> is the separately approved implementation. This historical planning body remains
> intact and must be read as decision-time planning rather than current runtime
> status.

**Project:** Game Market Intelligence Agent
**Repository:** `Josh-Gamer/game-market-intelligence-agent`
**Classification:** docs-only / planning-only / multilingual UGC contract
amendment / language-aware sampling and fact-support alignment / zero runtime /
zero provider request / zero public-schema or API change
**Planning date:** 2026-08-09
**Repository authority reviewed:** `4efb9271ebaf862a9551ec4d57a73b64c1cd5b77`
— `docs: record Phase 6G-G8A.3 push status`
**Public-source research access date:** 2026-08-09

---

## 1. Status, authority, and exact outcome

Phase 6G-G10A.1 is complete only as a repository planning amendment. It makes no
runtime change and performs no Steam Reviews, product-page, model, browser, or
other provider request.

The unique selected outcome is:

> **Outcome 1A — Amend the future Steam player-feedback source contract from two recent-English strata to four independently bounded English and Simplified-Chinese language/polarity strata before G10B, while preserving a maximum of sixteen model-visible reviews, fourteen total player-feedback drafts, aggregate paraphrase-only publication, and explicit non-representativeness.**

The authority relationship is exact:

```text
current future Steam Reviews planning authority
= G10A base method/trust contract
+ G10A.1 bilingual amendment
```

[G10A](phase_6g_g10a_bounded_player_feedback_evidence_dimension_source_method_and_trust_contract_planning.md)
remains the historical method-selection authority. This amendment supersedes only
G10A's English-only language, request-strata, sampling, eligibility, Source Record,
evidence-support, quotation-overlap, checkpoint, and target-user-acceptance
portions. G10A's endpoint choice, exact AppID binding, UGC/privacy posture,
aggregate-paraphrase-only rule, no raw retention, no prevalence, two-model-call
ceiling, and G10B separate-approval boundary remain current.

G10A's original title, planning date, outcome, material delivery record, and
English-only decision-time body remain historical facts. G10A.1 does not rewrite
that history and does not become a runtime capability.

---

## 2. Product audience and interpretation boundary

The first future review-enabled design should be useful to both:

- Simplified-Chinese readers in mainland China; and
- English-language users globally.

The source contract nevertheless makes no demographic or market inference:

```text
Steam review language
≠ nationality
≠ residence
≠ sales region
≠ market representation
```

Valve's returned language is the language the reviewer indicated when authoring
the review. It is not a country, citizenship, account-region, purchase-region,
server-region, or market-share field. “Simplified Chinese sample” therefore means
only the bounded provider-labeled `schinese` sample for the exact AppID.

---

## 3. Official first-party evidence reverified

The amendment uses these official sources, accessed 2026-08-09:

1. [Steamworks — User Reviews - Get List](https://partner.steamgames.com/doc/store/getreviews?l=english)
   documents the `appreviews` method, one `language` string accepting an API
   language code or `all`, `recent` creation-time order, first-page cursor `*`,
   positive/negative `review_type`, default/up-to-20 page size, default exclusion
   of off-topic activity, returned `language`, and `voted_up` semantics.
2. [Steamworks — Languages Supported on Steam](https://partner.steamgames.com/doc/store/localization/languages?l=english)
   lists `english`, `schinese`, and `tchinese` as distinct API language codes.
3. [Steamworks — User Reviews](https://partner.steamgames.com/doc/store/reviews?l=english)
   documents the review context and states that marketing use of an individual
   review requires permission from that reviewer.
4. [Steam Subscriber Agreement](https://store.steampowered.com/subscriber_agreement/)
   describes Steam user-generated content and Valve's license; it supplies no
   blanket third-party republication authority for GMI.
5. [Python `unicodedata`](https://docs.python.org/3/library/unicodedata.html)
   documents `unicodedata.name(character, default)` against the Python runtime's
   Unicode Character Database.
6. [Python built-in string types](https://docs.python.org/3/library/stdtypes.html#str.isalnum)
   documents `str.isalnum()` character semantics.

The Get List documentation provides one named language code or `all`. It provides
no documented syntax for multiple named languages in one request: no comma-
separated value and no language array. `all` means all reviews; it does not reserve
independent English or Simplified-Chinese quotas. Simplified Chinese and
Traditional Chinese remain distinct through `schinese` and `tchinese`.

The documentation still supports the selected endpoint and language semantics.
No live `/appreviews/{appid}` request, product-page request, real AppID test, or
provider checkpoint occurred.

---

## 4. Exact amended acquisition contract

### 4.1 Sole eligible strata

The future review-enabled preset permits exactly:

1. English positive;
2. English negative;
3. Simplified Chinese positive; and
4. Simplified Chinese negative.

The exact provider language codes are:

```text
English: english
Simplified Chinese: schinese
```

The preset excludes `tchinese`, `language=all`, comma-separated languages,
language arrays, automatic language expansion, and model-proposed languages.

### 4.2 Exact fixed requests

```text
English positive:
GET https://store.steampowered.com/appreviews/{appid}
json=1
filter=recent
language=english
cursor=*
review_type=positive
purchase_type=all
num_per_page=20

English negative:
GET https://store.steampowered.com/appreviews/{appid}
json=1
filter=recent
language=english
cursor=*
review_type=negative
purchase_type=all
num_per_page=20

Simplified Chinese positive:
GET https://store.steampowered.com/appreviews/{appid}
json=1
filter=recent
language=schinese
cursor=*
review_type=positive
purchase_type=all
num_per_page=20

Simplified Chinese negative:
GET https://store.steampowered.com/appreviews/{appid}
json=1
filter=recent
language=schinese
cursor=*
review_type=negative
purchase_type=all
num_per_page=20
```

Code constructs the query from fixed values; users provide no URL or query
component. `day_range` is not sent. `filter_offtopic_activity=0` is not sent, so
Valve's documented default exclusion of off-topic activity remains in effect.

### 4.3 Order, request budget, and short-circuiting

The pair order is fixed:

```text
English pair
→ Simplified-Chinese pair
```

Each pair order is fixed:

```text
positive
→ negative
```

The review-source maximum is four attempted requests.

If a pair's positive request fails transport or validation:

```text
do not attempt that pair's negative request
→ mark that language pair source_unavailable
→ continue to the next planned language pair unless cancelled,
  identity-invalidated, or the total deadline expired
```

If positive succeeds and negative fails:

```text
discard both strata for that language pair
→ publish no Source Record or fact from that language
```

Continuing to the other preplanned pair is not fallback. Both pairs are members of
the fixed preset. There is no retry, redirect follow, alternate request, arbitrary
URL, pagination, Cookie, account, key, browser state, or ambient proxy authority;
`trust_env=False` or equivalent remains required.

### 4.4 Time, bytes, and response handling

Each attempted request retains G10A's:

- ten-second maximum;
- 524,288 encoded-byte response ceiling;
- `application/json` with optional UTF-8 charset only;
- strict UTF-8 JSON;
- no duplicate JSON keys; and
- no NaN or Infinity.

The four-request review source stage has a forty-second hard deadline:

```text
4 requests × 10 seconds = 40 seconds maximum
```

The old twenty-second two-request stage is superseded. Each raw response is
released as soon as its response validation and bounded projection finish. The
implementation must not retain four raw bodies as an aggregate cache.

---

## 5. Pair atomicity and partial-language coverage

### 5.1 Pair-level atomicity

Each language's positive/negative pair is one atomic collection unit:

```text
both responses valid
→ pair collected

either response invalid or unavailable
→ pair unavailable
→ no records or facts from either stratum
```

The contract forbids English-positive-only publication, `schinese`-negative-only
publication, or representing one successful polarity as a balanced language
sample.

### 5.2 Pair independence

The two pairs are independent. English may publish when the Simplified-Chinese pair
is unavailable, and the inverse is also allowed. The report must then preserve a
deterministic limitation naming the missing language coverage.

If neither pair is collected, the overall player-feedback dimension is
`source_unavailable`. If at least one pair is collected but the bounded material
supports no lawful fact, the owning review sections are `insufficient_evidence`.
Per-language coverage detail remains visible in either case.

### 5.3 Section-status derivation

A future G10B must freeze this priority:

```text
available
= at least one lawful publishable claim exists

insufficient_evidence
= at least one language pair was collected but no lawful claim exists

source_unavailable
= no language pair was collected successfully after the review preset attempted

not_collected
= the report preset did not attempt review collection

conflicting_sources
= an explicit unresolved validated conflict group only
```

Language difference, an absent theme, low volume, or one unavailable pair is not
itself `conflicting_sources`. If a section is available while another language is
unavailable or insufficient, a deterministic limitation must retain that gap.

---

## 6. Sampling, ordering, and fixed quotas

Each stratum receives at most 20 review items, with no pagination:

```text
4 strata × 20 received = 80 received maximum
```

Within each stratum, Python projects at most the first four eligible unique reviews
in Valve's `recent` provider order:

```text
4 English positive
+ 4 English negative
+ 4 Simplified-Chinese positive
+ 4 Simplified-Chinese negative
= 16 model-visible reviews maximum
```

The former `8 positive + 8 negative` English-only sample is not the current future
contract. Capacity is never borrowed among strata. If Simplified-Chinese negative
has one eligible review, it projects one; the missing three are not replaced by
English or another polarity. This prevents language weight from changing silently
by game, keeps coverage interpretable, and prevents a larger English sample from
masquerading as bilingual coverage.

Provider order remains local to each stratum. The design performs no cross-
language or cross-polarity ranking, helpfulness reranking, playtime weighting,
random sampling, model relevance ranking, source-score weighting, or prevalence
weighting.

G10A's item bounds remain exact:

```text
receive ceiling per review:
8,000 Unicode scalars
32,000 UTF-8 bytes

eligible text:
20–800 Unicode scalars
≤ 3,200 UTF-8 bytes

item truncation:
never
```

The existing per-stratum canonical segment cap is not expanded. Four items
naturally use less review-text aggregate than the former eight-item stratum; the
implementation must not increase item count merely to fill the segment ceiling.

---

## 7. Language-aware deterministic text eligibility

### 7.1 Shared safety gates

Every English and `schinese` item must be a valid bounded string, contain 20–800
Unicode scalars and no more than 3,200 UTF-8 bytes, contain no prohibited control
data, and be neither empty, link-only, emoji-only, control-only, repeated-
character-only, nor an exact deterministic duplicate. Items are never truncated.
These gates are sample hygiene, not a review-quality score or spam classifier.

### 7.2 English predicate

The G10A English meaningful-text predicate is unchanged. G10A.1 does not loosen
it, substitute Chinese rules, introduce a tokenizer, or alter existing token
normalization.

### 7.3 Simplified-Chinese predicate

A `schinese` item must not depend solely on three whitespace-delimited tokens. It
passes meaningful-text eligibility exactly when:

```text
A.
Han scalar count >= 6
AND
Unicode alphanumeric scalar count >= 8

OR

B.
the item passes the unchanged English whitespace-token predicate
for mixed or space-delimited Chinese/English text
```

For A, one Unicode scalar counts as Han exactly when:

```python
unicodedata.name(character, "").startswith(
    ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
)
```

The implementation uses the repository-supported Python runtime's Unicode
database. Unicode alphanumeric scalar count uses one-character `str.isalnum()`
semantics. Offline fixtures must cover supplementary-plane unified and
compatibility ideographs supported by that database.

This predicate is only a minimum meaningful-text gate. It is not language
recognition, Simplified-versus-Traditional classification, Chinese quality
judgment, nationality detection, or market inference. It requires no `jieba`, ICU,
third-party regex package, NLP model, or LLM language classifier.

### 7.4 Provider language ownership

Every returned item's `language` must exactly equal the owning request's
`english` or `schinese`; a mismatch fails the owning response closed. GMI does not
reclassify an item from glyph shape. A provider-labeled `schinese` item containing
Latin or Traditional characters remains provider-labeled `schinese` and must still
pass the deterministic gate. No nationality, region, or market is inferred.

---

## 8. Duplicate and translation-like text handling

Membership dedupe remains local to each language/polarity stratum and uses G10A's
exact key:

```text
Unicode NFC
→ CRLF/CR to LF
→ Python default edge strip
→ Unicode whitespace runs collapsed to one ASCII space
→ Unicode casefold
→ UTF-8 SHA-256
```

The first item in provider order is retained; later same-key items are omitted and
counted. There is no fuzzy, embedding, translated-text, semantic-equivalence,
author-level, or LLM duplicate classification.

Identical normalized text in different strata may remain in each Source Record's
received/projected accounting so that language quotas are not altered implicitly.
It must not create false cross-language independence. A cross-language fact is
lawful only when its locators also resolve to at least four distinct normalized-
text hashes.

Semantically equivalent translations cannot be detected reliably by this bounded
deterministic contract. A report limitation must state:

> Exact-text dedupe does not detect translated or semantically equivalent reviews.

---

## 9. Response projection and minimized material

G10A's used-field and discard lists remain current. The future adapter may project
only `language`, review text, creation/update timestamps, provider `voted_up`, and
the minimal Steam-purchase/free-copy/Early-Access flags. Author SteamID, author
account metadata, recommendation ID, helpfulness/funny scores, comments, developer
response, profile, and permalink remain excluded from validated material, model
input, Source Records, facts, logs, errors, output, and persistence.

The response's `language` and `voted_up` fields remain provider authority. The
model does not relabel either. Unused or unknown fields never become a forward-
compatible evidence channel.

---

## 10. Source Record and locator contract

### 10.1 Exact ordered records

Complete bilingual success yields at most six ordered Source Records:

```text
1. identity_official_metadata / igdb_game_profile
2. official_product_page / steam_store_app_page
3. player_feedback / steam_user_reviews_recent_english_positive
4. player_feedback / steam_user_reviews_recent_english_negative
5. player_feedback / steam_user_reviews_recent_simplified_chinese_positive
6. player_feedback / steam_user_reviews_recent_simplified_chinese_negative
```

This source-type vocabulary is frozen for future G10B planning. If a language pair
is unavailable, both records for that pair are absent and remaining records keep
their relative order.

### 10.2 Per-record metadata

Each review Source Record separately contains:

- exact research-object ID and revision;
- exact Steam AppID;
- exact endpoint and fixed query;
- provider language code;
- display language `English` or `Simplified Chinese`;
- recommendation polarity;
- UTC retrieval time;
- oldest/newest creation timestamps among projected items;
- received, eligible, projected, duplicate-omitted, unsafe/short/overlong-omitted,
  and segment-bound-omitted counts;
- `platform=Steam` and an explicit no-region statement;
- effective sample scope;
- an aggregate non-quoting safe excerpt; and
- UGC, reuse, non-representativeness, no-quotation, and no-raw-retention notes.

Safe excerpts contain deterministic counts only, for example:

> Four recent Simplified Chinese positive Steam reviews were included in the bounded analysis sample.

They contain no review prose, review/recommendation ID, author, profile, permalink,
or reviewer account metadata.

### 10.3 Exact locators

Future item locators are:

```text
reviews[english:positive:01]
reviews[english:negative:01]
reviews[schinese:positive:01]
reviews[schinese:negative:01]
```

The ordinal is projected provider-order local position, not a recommendation ID or
user identity.

The four records remain one Valve/Steam endpoint method, one exact AppID, and one
`player_feedback` source family with four sampling strata. They are not four
providers, four-source triangulation, or independent market confirmation. Same-
provider cross-language support remains one upstream provider role.

---

## 11. Fact types, owner slots, and total budgets

### 11.1 Public fact-type allowlist

Review material may contribute only:

```text
strength_signal
weakness_signal
player_feedback_signal
limitation
```

It may not directly emit `competitor_signal`, `recent_development`,
`opportunity_signal`, `risk_signal`, `next_check`, `product_positioning`,
`game_profile`, or `core_experience`.

### 11.2 Required model-owned slots

A future private review schema must use these required arrays:

| Output slot | Fact type | Maximum | Language scope |
| --- | --- | ---: | --- |
| `english_strength_signals` | `strength_signal` | 2 | English positive only |
| `schinese_strength_signals` | `strength_signal` | 2 | Simplified-Chinese positive only |
| `english_weakness_signals` | `weakness_signal` | 2 | English negative only |
| `schinese_weakness_signals` | `weakness_signal` | 2 | Simplified-Chinese negative only |
| `english_player_feedback_signals` | `player_feedback_signal` | 1 | English pair |
| `schinese_player_feedback_signals` | `player_feedback_signal` | 1 | Simplified-Chinese pair |
| `cross_language_player_feedback_signals` | `player_feedback_signal` | 2 | English + Simplified Chinese |

Every model-owned review fact has `classification=quotation_summary`.

```text
2 + 2 + 2 + 2 + 1 + 1 + 2 = 12 model-owned review drafts
```

Python may add at most two deterministic limitation observations. They are not
model output slots:

```text
12 quotation summaries
+ 2 deterministic limitations
= 14 player-feedback drafts maximum

current G9B maximum: 18
+ review addition:  14
= future preset:    32
```

The current G9B 18-draft preset remains unchanged.

### 11.3 Reference bounds

Language-specific strength facts cite two to four distinct locators from exactly
one language's positive stratum. Language-specific weakness facts cite two to four
distinct locators from exactly one language's negative stratum.

Language-specific player-feedback facts cite two to eight distinct locators from
exactly one language pair.

Cross-language player-feedback facts cite four to eight distinct locators total,
including at least two English and two `schinese` locators and at least four
distinct normalized-text hashes.

The generic public `FactDraft` keeps its current one-to-eight reference capacity.
The future review preset requires a separate private multi-reference schema; it
must not reuse G8A.3's current exact-one selected-profile schemas.

### 11.4 Private support mode

Each model-owned `player_feedback_signal` private item carries exactly one bounded
internal `support_mode`:

```text
positive
negative
contested
```

Python validates the mode rather than inferring it from statement prose:

- `positive`: every cited locator is positive;
- `negative`: every cited locator is negative;
- language-specific `contested`: at least one positive and one negative locator
  within that language; and
- cross-language `contested`: each language supplies at least one positive and one
  negative locator.

Cross-language positive or negative facts still require at least two locators per
language.

### 11.5 Projected-sample thresholds

Language-specific Strengths require the owning positive stratum to project at least
three items and the fact to cite at least two lawful locators. Language-specific
Weaknesses have the same threshold against the owning negative stratum.

A language-specific player-feedback theme requires at least six projected items
across that language pair and at least two lawful locators. A cross-language theme
requires at least three projected items in the English pair, at least three in the
`schinese` pair, and at least two English plus two `schinese` support locators.

Falling below a threshold is collected-but-insufficient evidence, not a transport
failure.

---

## 12. Public wording, section behavior, and representativeness

Future review fact statements use slot-owned exact scope prefixes:

```text
Within the recent English Steam review sample, ...

Within the recent Simplified Chinese Steam review sample, ...

Observed in both the recent English and Simplified Chinese
Steam review samples, ...
```

Private slot identity plus deterministic validation must enforce the prefix. An
invalid prefix fails; Python does not append or repair it.

The report forbids population claims such as “Chinese players think,” “Western
players think,” “China prefers,” “Global players agree,” “Players generally,”
“Most users,” “The Steam community agrees,” or “X% of players,” absent a later
statistical/region contract.

If a theme is supported only in one sample, the report may say:

> The theme was supported in the recent Simplified Chinese sample and was not established by the bounded English sample.

It must not say English reviewers disagreed unless lawful contested support proves
that tension. Absence is not disagreement.

Section ownership remains:

- language-specific positive signals → Strengths;
- language-specific negative signals → Weaknesses and player pain points;
- language-specific and cross-language feedback signals → Player-feedback themes;
- lawful review facts may remain ordinary primary candidates;
- an Executive-summary copy retains the full language scope;
- review facts do not directly fill competitor, recent-development,
  opportunity/risk, or next-check sections;
- language difference does not automatically produce `conflicting_sources`; and
- same-provider bilingual support is not independent-source inference.

---

## 13. Source language, fact language, and report language

The first future G10B contract distinguishes:

```text
source language
→ extracted fact language
→ final report/UI language
```

It freezes:

```text
source language: English + Simplified Chinese
model-authored fact statement language: English
final automatic report language: English
React/UI language: current English UI
```

The sole bounded extractor summarizes Chinese evidence into English
`quotation_summary` facts. Python validates source, language, polarity, reference,
scope-prefix, and budget contracts; it does not claim independent validation of
translation semantics.

This amendment authorizes no translation API, separate translation call, language-
detection call, third model stage, bilingual report, Chinese Markdown, React i18n,
or output-language selector.

---

## 14. Prompt, private schema, and selector implications

The future success path remains:

```text
one source-to-fact extraction
+ one primary-fact selection
= two model calls maximum
```

Both calls remain `store=False`, with zero retry, repair, or fallback.

The extractor input must deterministically declare, for each review segment:

- source ID and source type;
- exact locator family;
- provider language code and display language;
- recommendation polarity;
- local projected review ordinals;
- minimal retained flags and sample counts;
- output slot identities and per-slot maxima; and
- exact support/reference rules.

The model does not output or infer language metadata.

G8A.3 established that model-visible schema and Python owner budgets must agree.
The future review schema therefore requires every slot array, exact `maxItems`,
fact-type literals, exact `quotation_summary` classification, reference minima and
maxima, private `support_mode`, empty arrays when unsupported, empty language slots
for unavailable pairs, and an empty cross-language slot unless both language pairs
are collected. Exact source/locator binding is mandatory. There is no repair,
overflow, truncation, cross-slot substitution, or public private-type leakage.

The primary selector remains one to five supplied eligible fact IDs with membership
validation only. It gains no language quota, source-diversity quota, mandatory
review fact, report rewriting, or multilingual synthesis.

---

## 15. Quotation overlap, PII, privacy, and retention

### 15.1 Aggregate paraphrase only

The report continues to prohibit verbatim review quotations, testimonials, author
names, SteamIDs, recommendation IDs, profiles, permalinks, screenshots, developer
responses, and raw-review appendices.

### 15.2 Language-aware exact overlap

An extraction result is rejected on:

```text
English cited review:
any exact contiguous overlap of 20 or more Unicode scalars

Simplified-Chinese cited review:
any exact contiguous overlap of 12 or more Unicode scalars
```

A cross-language fact is checked against every cited review using that review's
threshold. G10A's overlap normalization remains otherwise unchanged. The exact
current research-object title may be a deterministic identity allowlist; it does
not disable overlap checking generally.

Any hit rejects the complete extraction result with no truncation, repair, retry,
selector call, trusted fact, or partial publication.

### 15.3 Detection-only NFKC shadow

Existing deterministic URL, email, SteamID, handle, and phone-like output
rejection runs over both:

1. original output text; and
2. an NFKC-normalized detection-only shadow.

This catches full-width digits, `＠`, and punctuation in identity-like patterns.
The shadow is used only for rejection, never for publication, dedupe, source
normalization, or fact rewriting.

G10A.1 adds no Chinese personal-name detector, NER, or identity classifier. Every
report limitation must state that deterministic pattern filtering cannot guarantee
removal of every personal name or identity-like phrase.

### 15.4 Request-scoped retention

Raw responses, projected review text, canonical review segments, and model input
containing review text remain request-scoped process memory. They never enter JSON
or Markdown export, Source Record safe excerpts, Project Records, report history,
browser storage, logs, exceptions, or diagnostic artifacts.

---

## 16. Future architecture and API requirements

### 16.1 Current runtime remains unchanged

```text
current FastAPI operation count: 18
current review-enabled runtime: none
```

G10A.1 changes no G4, G9B direct, G9B.2 user-page route, WebExtension, pairing,
capsule, `automatic_research_report_v1`, `general_game_report_v1`, schema `3c.3`,
G9B 18-draft preset, selected G8A.3 schema, React route, persistence, or history.

### 16.2 Separate future capability

G10B must not silently widen current G9B. A separate approval must freeze:

- the exact operation/path or other explicit capability shape;
- strict request model and response discriminant;
- source coverage metadata;
- how direct-product-page and browser-handoff inputs join one review-enabled core;
- four-request maximum and forty-second deadline;
- cancellation between language pairs;
- partial-language coverage;
- six-record maximum order;
- 32-draft preset;
- success envelope below one MiB;
- same-object prior-result preservation;
- no raw-review retention; and
- current-response-only behavior.

G10A.1 chooses no operation number or route.

### 16.3 Browser handoff remains product-page-only

G9B.2 continues to acquire and validate only a Steam product page. Future review
requests remain fixed JSON backend adapter calls with no Cookie, browser session,
extension fetch, or account state. Extension permissions, capsule protocol,
pairing, marker/message, and the Chrome/Edge package remain unchanged.

---

## 17. Future offline fixtures and verification contract

G10B automated tests must be fake and offline. In addition to G10A's response,
privacy, budget, and compatibility families, they must cover:

- exact four-request order and pair short-circuiting;
- cancellation/identity invalidation between pairs and forty-second deadline;
- one collected/one unavailable pair and both-pairs-unavailable results;
- pair atomicity after negative-request failure;
- 20-received/four-projected/no-borrowing bounds per stratum;
- English predicate byte compatibility;
- `schinese` A/B eligibility boundaries, supplementary-plane Han fixtures, and
  wrong-language fail-closed behavior;
- stratum-local exact dedupe and distinct-hash cross-language validation;
- translated/semantically equivalent limitation wording;
- exact six-record maximum order, omissions, metadata, safe excerpts, and locators;
- all seven required private slots, empty arrays, maxima, source/language/polarity
  binding, reference bounds, and support modes;
- 12 model-owned plus two deterministic limitation budget and 32 total preset;
- projected-sample thresholds and status priority;
- exact English/Simplified-Chinese/cross-language prefixes;
- 20-scalar English and 12-scalar Simplified-Chinese overlap rejection;
- original plus NFKC-shadow identity-pattern rejection;
- exact two-call maximum and selector membership only;
- exact eighteen-operation current inventory; and
- G2/G4/G9B/G9B.2/G8A.2/G8A.3 compatibility.

No automated fixture may call Steam, Twitch, IGDB, OpenAI, Wikidata, a browser,
provider dashboard, credential, or `.env` value.

---

## 18. Future real-source checkpoint amendment

G10A's six-game checkpoint remains separately approval-gated but its review request
maximum becomes:

```text
6 games × maximum 4 requests = 24 requests maximum
```

The protocol remains predeclared and protocol-first: exact AppIDs, zero retry,
zero pagination, no raw-review retention, separate credential permission, and a
Pass/Mixed/Fail/Hold/Invalid taxonomy frozen before execution.

The case set must include at least:

- one game expected to have meaningful English and `schinese` volume;
- one game expected to have low or zero `schinese` volume;
- one lower-volume independent title;
- one legacy title;
- one free-to-play title; and
- one unreleased or zero-review control.

No checkpoint is authorized by G10A.1.

---

## 19. Future target-user acceptance amendment

After a separately approved G10B and real-source checkpoint, product acceptance
must test whether participants understand that:

- English and Simplified-Chinese samples are separate strata;
- language is not nationality or market;
- the sample does not estimate prevalence;
- low/unavailable Chinese coverage does not mean Chinese players disagree;
- official product-page claims differ from review-sample themes;
- a cross-language theme needs at least two English plus two `schinese` locators;
  and
- raw review text and identity are not published.

The minimum report mix includes one report with adequate bilingual coverage, one
with weak or absent `schinese` coverage, and one with positive and negative themes.
G10A.1 executes no human acceptance.

---

## 20. Alternatives rejected or deferred

### English-only

Rejected as the first runtime default because it no longer matches the confirmed
mainland-China Simplified-Chinese plus global-English product audience.

### English, Simplified Chinese, and Traditional Chinese

Deferred. `tchinese` is a separate provider code; including it raises the request
maximum to six and expands Source Records, schemas, fixtures, and acceptance scope.
The first confirmed target does not require Traditional Chinese. It may be assessed
only through a separately approved amendment.

### `language=all`

Rejected because it guarantees no English or `schinese` quota, makes language mix
unpredictable, and obscures language-specific coverage and support.

### Translation preprocessing

Rejected because it adds a translation/third model stage and an implicit semantic
transformation. One bounded multilingual extractor is sufficient for the first
design.

---

## 21. Compatibility and unchanged authority

G8A.2 remains the exact-one-reference authority for current selected G4/G9B/G9B.2
extraction. G8A.3 remains the current selected-profile owner-slot authority. Their
private schemas are unchanged and do not constrain the separately designed future
multi-reference review schema. G9B.3.1 remains the Steam About structural-marker
compatibility authority.

All current runtime contracts remain exact:

- eighteen API operations;
- public schema `3c.3`;
- `automatic_research_report_v1` and `general_game_report_v1`;
- current G4 15-draft and G9B/G9B.2 18-draft presets;
- selected-profile exact-one references and model-visible owner slots;
- one extraction plus one primary selection and `store=False`;
- no retry, repair, fallback, or third model call;
- G4/G9B/G9B.2 routes, React behavior, and WebExtension permissions;
- current-response-only automatic reports;
- no automatic-report Project Record, persistence, history, reopen, or refinement;
  and
- no raw source, capsule, or review retention.

---

## 22. Exact non-goals

This slice authorizes no G10B; Steam `/appreviews` or product-page request; real
AppID test; Traditional Chinese; `language=all` runtime; review adapter, transport,
response model, projection code, FastAPI operation, React UI, WebExtension change,
public schema, runtime prompt, OpenAI call, model change, third call, translation,
language detector, `jieba`/ICU/NLP dependency, semantic dedupe, embedding,
sentiment percentage, review score, author/helpfulness/playtime weighting, market
or nationality inference, Chinese UI, i18n, bilingual Markdown, raw-review
retention, history, refinement, persistence, other UGC source, deployment, auth,
multi-user behavior, PR, tag, or Release.

---

## 23. Planning closure criteria

G10A.1 closes when:

1. Outcome 1A is the sole conclusion;
2. G10A history is retained and supersession scope is explicit;
3. official `english`/`schinese`/`tchinese` and one-language-or-`all` semantics are
   reverified;
4. four requests, order, pair atomicity, partial coverage, and forty-second source
   deadline are frozen;
5. 80 received, 16 projected, no borrowing, item bounds, and provider order are
   exact;
6. English and Simplified-Chinese eligibility and wrong-language handling are
   deterministic and dependency-free;
7. duplicate, translated-equivalence, and distinct-hash support limits are clear;
8. six-record order, metadata, safe excerpts, and locators are frozen;
9. fact slots, support modes, thresholds, 12 + 2 = 14 addition, and future 32 total
   are exact;
10. public scope prefixes, absence semantics, report language, and non-
    representativeness are frozen;
11. overlap, NFKC detection shadow, PII limitation, and request-scoped retention are
    exact;
12. future API/orchestration, checkpoint, fixtures, and target-user acceptance are
    separately gated;
13. G8A.2/G8A.3/G9B.3.1 and current eighteen-operation runtime remain unchanged;
    and
14. no runtime, live provider, credential, browser, tag, or Release action occurs.

The exact arithmetic reconciliation is:

```text
received:                         4 × 20 = 80
projected:                         4 × 4 = 16
model-owned review drafts: 2 + 2 + 2 + 2 + 1 + 1 + 2 = 12
deterministic review limitations:                    2
review total:                               12 + 2 = 14
future full preset:                        18 + 14 = 32
request deadline:         4 × 10 seconds = 40 seconds maximum
six-game checkpoint:       6 × 4 = 24 maximum requests
```

All planning criteria are satisfied by this amendment.

---

## 24. Closure statement

Phase 6G-G10A.1 closes as **Outcome 1A — bilingual language/sampling authority
amended before G10B**.

The bounded principles are:

> **Give English and Simplified Chinese fixed independent quotas; never let one language silently borrow another's capacity.**

> **Treat language as source metadata, not nationality, region, market, or prevalence.**

> **Require visible multi-review support and publish English aggregate paraphrases, never identities or copied review prose.**

> **Keep the current eighteen-operation product unchanged until a separate G10B contract and implementation are explicitly approved.**

No Steam Reviews, Steam product page, Twitch, IGDB, OpenAI, Wikidata, browser,
account, Cookie, credential, provider dashboard, real-source checkpoint, runtime
adapter, API operation, public schema, React, WebExtension, report history,
persistence, tag, or GitHub Release action is part of this amendment.
