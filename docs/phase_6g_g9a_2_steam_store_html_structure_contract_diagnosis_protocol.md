# Phase 6G-G9A.2 — Steam Store HTML Structure-Contract Diagnosis and Parser Eligibility Decision Protocol

## 1. Status and classification

Phase 6G-G9A.2 is `diagnostic-only / single-operator / one-live-request /
docs-and-result-formalization / source-specific structure-contract diagnosis`.
It adds no runtime integration, does not approve Phase 6G-G9B, creates no
accepted evidence or product report, and supports no provider-wide conclusion.

## 2. Protocol identity

| Field | Frozen value |
| --- | --- |
| Execution namespace | `phase_6g_g9a_2_steam_store_structure_diagnosis_v1` |
| Baseline SHA | `348530e0d9c2641679d833e78fb845e40eb236cb` |
| Baseline title | `docs: record Phase 6G-G9A.1 push status` |
| Baseline tree | `03ccbe1dd03689f241caa9c1e250af21fb80e803` |
| Baseline sole parent | `18edb361b8c2ed7d14ce98fc8ee22aa8b9e2db37` |
| Fixed game | `Hades` |
| Fixed Steam AppID | `1145360` |

## 3. Relationship to G9A.1

G9A.1's final recordable execution remains **Partial**. Its Store request
reached HTTP `200` and completed a bounded body read, after which its strict
projection failed atomically as `source_structure_changed`. G9A.1 intentionally
published no failed-stage detail.

G9A.2 neither reinterprets nor overwrites G9A.1. It obtains one new current-page
observation only. The G9A.1 and G9A.2 observations are not aggregated as a
sample, reliability measure, success rate, trend, or provider-quality evidence.
Page structure may be time-sensitive, and one current page cannot prove the
exact historical cause of G9A.1 unless the frozen current mismatch is itself
directly observed. G9B remains unapproved under every G9A.2 result.

## 4. Exact live request budget

Only this request is permitted:

| Property | Frozen value |
| --- | --- |
| Method | `GET` |
| Scheme | `https` |
| Host | `store.steampowered.com` |
| Port | Implicit `443` only |
| Exact request target | `/app/1145360/` |
| Query | None |
| Body | None |
| Maximum attempts | `1` |

No Steam Web API, Steam search, SteamDB, `appdetails`, Reviews, community,
publisher/developer follow-up, image, script, stylesheet, media, external link,
`HEAD`, `OPTIONS`, redirect, retry, alternate host, alternate AppID, browser,
JavaScript, or third-party request is permitted. Ordinary DNS resolution may
occur only as part of this single HTTPS connection and is not a separate
preflight.

## 5. Exact transport contract

| Property | Frozen value |
| --- | --- |
| Scheme and port | `https`, implicit `443` |
| Redirect follow | `0` |
| Cookies | None |
| Authentication / API key / login | None |
| Proxy / ambient proxy | None |
| Browser session | None |
| `Referer` | None |
| Connect timeout | 3 seconds |
| Read timeout | 8 seconds |
| Overall deadline | 10 seconds |
| Decompressed body cap | 1,048,576 bytes |
| `Accept` | `text/html` |
| `Accept-Encoding` | `identity` |
| `Connection` | `close` |
| `Accept-Language` | `en-US,en;q=0.9` |
| `User-Agent` | `GameMarketIntelligenceAgent/Phase-6G-G9A.1 (single-operator bounded diagnostic; no browser impersonation)` |

The G9A.1 User-Agent is retained only to reduce request-header differences; its
label does not make this a G9A.1 rerun. The normalized MIME must be `text/html`.
An optional charset is allowed only when it is UTF-8. Body decoding is strict
UTF-8. `Content-Encoding` must be absent or exactly `identity`; any other value
fails closed. A declared `Content-Length` above the cap fails before body read.
When the length is absent, the cap is enforced during bounded chunk reads.

The runner uses Python standard-library direct HTTPS with default TLS
certificate validation. It removes these eight names from the child process
without reading, printing, or recording their values:

```text
HTTP_PROXY
HTTPS_PROXY
ALL_PROXY
NO_PROXY
http_proxy
https_proxy
all_proxy
no_proxy
```

No application settings, `.env`, credential, API key, token, or provider
dashboard is read.

## 6. Offline self-check contract

Before the live request, the exact runner must pass the complete offline
self-check in the same Python process. The self-check performs no DNS, socket or
localhost connection, provider request, repository write, or source-body write.

### 6.1 Request construction

The self-check verifies the exact host, target, method, explicit headers, zero
query, zero body, no redirect helper, and no retry loop.

### 6.2 Response-owned socket deadline

Synthetic fake connection and response objects verify all three cases:

- a remaining deadline is applied through `HTTPSConnection.sock` when present;
- when that socket is `None`, a response-owned readable socket receives the
  remaining deadline; and
- when neither socket is available, processing yields bounded
  `protocol_internal_failure` without socket, address, exception, or stack-trace
  output.

This explicitly covers the response-owned socket ownership observed in the
G9A.1 runner.

### 6.3 Body-cap logic

Pure in-memory fake responses cover zero bytes, cap minus one, exactly the cap,
cap plus one, declared `Content-Length` above the cap, chunked content above the
cap, timeout or deadline exhaustion, and body hashing only after a complete
bounded read.

### 6.4 MIME, encoding, and UTF-8

The self-check covers `text/html`, optional UTF-8 charset, rejection of an
unsupported charset, absent or `identity` content encoding, rejection of an
unsupported content encoding, and rejection of invalid UTF-8.

### 6.5 Parser stages

Synthetic in-memory HTML fixtures cover a complete pass plus missing HTML
language, non-English language, missing canonical/OG identity, wrong AppID,
missing visible title, duplicate exact visible title, mismatching visible title,
missing/duplicate/empty short-description container, missing/duplicate/empty
About container, missing/duplicate/mismatching About heading, and multiple failed
stages. Synthetic fixture text never enters the repository.

### 6.6 Sanitized ledger

The self-check verifies exact schema keys; allowed enums; integer, boolean, and
null shapes; SHA-256 and UTC timestamp formats; exact request count; and absence
of raw body, raw text, URL values, response headers, cookies, IP, TLS, exception,
environment values, and stack traces.

### 6.7 Atomic sidecar

Inside the slice-owned external temporary root, the self-check performs a
sanitized probe sidecar temp write, `os.replace` atomic publication, exact
read-back, SHA-256 calculation, strict parsing, and probe deletion. Only a fully
passing self-check permits the live request. Any self-check failure leaves the
request count at zero, stops the task, creates no result delivery, and permits
no fallback or fix-and-continue attempt.

## 7. HTML parser contract

The runner uses Python standard-library `html.parser.HTMLParser`. BeautifulSoup,
`lxml`, a browser DOM, JavaScript, a DOM dump, regex-only whole-page parsing, and
repository production-parser reuse are forbidden. Imported HTML is untrusted
data, never instructions.

HTML tag and attribute names compare case-insensitively. Class matching uses
exact ASCII-whitespace-separated class tokens; ID matching is exact. URLs are
parsed with `urllib.parse.urlsplit`. No source text leaves process memory.

Visible text excludes at least these subtrees:

```text
script
style
noscript
svg
form
button
input
select
option
textarea
```

HTML entities may be decoded only in process memory. Unicode whitespace is
collapsed to one ASCII space and ends are trimmed. Source text is not retained
after counting.

## 8. Frozen URL-binding rules

Canonical candidates are nonempty `href` values on `link` elements whose `rel`
token list contains case-insensitive `canonical`. OG URL candidates are nonempty
`content` values on `meta` elements whose `property` or `name` equals
case-insensitive `og:url`.

Every candidate must use exact scheme `https`, exact hostname
`store.steampowered.com`, no userinfo, no explicit port, no query, no fragment,
no percent encoding in the path, no repeated slash, no dot segment, and this
path grammar:

```text
^/app/([1-9][0-9]*)(?:/[A-Za-z0-9_-]+)?/?$
```

The captured AppID must be `1145360`. No candidate URL string is retained.

## 9. Frozen observations

Only the following count and boolean observations may be saved.

### HTML language

- `html_element_count`
- `html_lang_attribute_count`
- `html_lang_present`
- `html_primary_language_is_en`
- `html_language_stage_passed`

`html_language_stage_passed` is true only when exactly one HTML element has
exactly one nonempty `lang` attribute and its primary language subtag is `en`.
The raw language value is not retained.

### Canonical and OG identity

- `canonical_url_count`
- `canonical_safe_url_count`
- `canonical_appid_1145360_count`
- `og_url_count`
- `og_safe_url_count`
- `og_appid_1145360_count`
- `identity_url_total_count`
- `identity_url_all_safe`
- `identity_url_all_bound`
- `identity_binding_stage_passed`

`identity_binding_stage_passed` is true only when at least one identity URL
exists, every candidate passes the frozen safe-URL contract, and every candidate
binds AppID `1145360`. No URL value is retained.

### Visible title

The selector is exact class token `apphub_AppName`. Observations are:

- `apphub_app_name_container_count`
- `apphub_app_name_nonempty_count`
- `apphub_app_name_exact_hades_count`
- `visible_title_stage_passed`

The stage passes only when exactly one selected container is nonempty and its
normalized text equals exact `Hades`. Title text is not retained.

### Short description

The selector is exact class token `game_description_snippet`. Observations are:

- `short_description_container_count`
- `short_description_nonempty_count`
- `short_description_stage_passed`

The stage passes only when exactly one selected container exists and exactly one
selected container has nonempty normalized visible text. Text and length are not
retained.

### About container

The selector is exact ID `game_area_description`. Observations are:

- `about_container_count`
- `about_container_nonempty_count`
- `about_container_stage_passed`

The stage passes only when exactly one selected container exists and exactly one
selected container has nonempty normalized visible text. Text and length are not
retained.

### About heading

Within the exact About container only, candidates are `h1` through `h6`
descendants, and an exact match is normalized text exact `About This Game`.
Observations are:

- `about_heading_candidate_count`
- `about_heading_exact_count`
- `about_heading_stage_passed`

The stage passes only when the exact-heading count is one. Other headings may
exist. Heading text is not retained.

## 10. Stage order and first-failure enum

Stage order is exactly transport/HTTP/MIME/encoding/UTF-8, HTML language,
canonical/OG identity binding, visible title, short-description container,
About container, then About heading. Only one `first_failed_stage` is retained.

Allowed values are:

```text
none
source_timeout
source_transport_failure
source_redirect_rejected
source_http_status
source_content_type_invalid
source_content_encoding_invalid
source_response_too_large
source_utf8_invalid
html_element_missing_or_duplicate
html_language_missing_or_ambiguous
html_language_not_english
identity_url_missing
identity_url_invalid
identity_appid_mismatch
visible_title_missing_or_empty
visible_title_duplicate
visible_title_mismatch_or_ambiguous
short_description_missing
short_description_duplicate
short_description_empty
about_container_missing
about_container_duplicate
about_container_empty
about_heading_missing
about_heading_duplicate
about_heading_mismatch
protocol_internal_failure
```

`failed_stage_count` counts failed stages among the six HTML structure stages,
not failed low-level predicates. Multiple failure messages, exceptions, DOM
details, and source snippets are not retained.

## 11. Exact decision taxonomy

Exactly one outcome is selected.

### Outcome A — Single bounded structural mismatch identified

Outcome A requires one HTTP `200`, no redirect, passing MIME/encoding/UTF-8/body
cap, completed HTML parsing, passing HTML-language and identity-binding stages,
exactly one failed HTML stage, no protocol breach, and a first failure from this
bounded surface:

```text
visible_title_missing_or_empty
visible_title_duplicate
short_description_missing
short_description_duplicate
short_description_empty
about_container_missing
about_container_duplicate
about_container_empty
about_heading_missing
about_heading_duplicate
about_heading_mismatch
```

Visible-title mismatch or ambiguity is not Outcome A. Outcome A makes only a
separately approved Phase 6G-G9A.3 parser-contract correction decision eligible.
It does not make G9B eligible or approved, establish runtime or terms readiness,
permit scraping, or mean product description was extracted.

### Outcome B — No safely correctable single mismatch established

Outcome B applies when an HTTP-level or access validation fails, locale or
identity binding fails, the visible title mismatches or is ambiguous, more than
one HTML stage fails, all stages pass and the G9A.1 failure is not reproduced,
the current observation cannot isolate one bounded correction, or structure is
ambiguous. The Steam HTML automatic method remains Hold, G9A.3 is not eligible
on this evidence, and G9B remains unapproved. This is not a provider-wide
rejection.

### Outcome C — Diagnostic invalid or environment-blocked

Outcome C applies to a pre-response local-environment transport failure,
runner/protocol/sidecar integrity failure, extra request, retry, redirect follow,
proxy, browser, credential, raw-body persistence, post-hash protocol edit,
unsafe sidecar-finalization failure, or any other protocol breach. The result
must distinguish `Environment blocked` from `Invalid`. No Steam-side structure
conclusion or G9A.3 eligibility follows, and G9B remains unapproved.

## 12. Sanitized sidecar schema

The exact top-level keys are:

```json
{
  "schema_version": "gmi_g9a2_structure_diagnostic_v1",
  "execution_id": "...",
  "protocol_sha256": "...",
  "started_at_utc": "...",
  "finished_at_utc": "...",
  "offline_self_check_passed": true,
  "state": "complete",
  "request_count": 1,
  "request": {},
  "observations": {},
  "failed_stage_count": 0,
  "first_failed_stage": "none",
  "decision_outcome": "Outcome B",
  "g9a3_parser_contract_correction_eligible": false
}
```

Allowed `state` values are `ready`, `request_started`, and `complete`. The exact
`request` keys are:

- `attempted_count`
- `response_received`
- `retrieved_at_utc`
- `http_status`
- `redirect_observed`
- `normalized_mime`
- `byte_count`
- `body_sha256`
- `failure_category`

The exact `observations` keys are every field in section 9. No extra key is
allowed. The sidecar may contain no raw body, raw HTML, raw text, page title,
product description, About text, heading text, canonical/OG/request URL,
response header, cookie, IP, TLS detail, exception, stack trace, environment
value, credential, or local repository path.

## 13. Sidecar lifecycle

The sidecar lives under a fresh slice-owned external temporary root outside the
repository and every Git worktree. Before the live request, the runner atomically
writes `ready`, strictly reads it back, hashes it, and verifies forbidden content
is absent. Immediately before sending the only request, it atomically replaces
the sidecar with `request_started`, `attempted_count=1`, and `request_count=1`.

After request handling, every bounded exception is caught without stack trace;
the runner atomically replaces the sidecar with `complete`, strictly reads it
back, and computes its final SHA-256. The result document may be created only
from that exact final sidecar. If a started request cannot produce a final
sidecar, there is no rerun, fallback, or commit.

After result/sidecar cross-check and recording the exact final sidecar hash, the
sidecar and exact temp root are deleted and their absence is verified. Cleanup
failure is a stop condition.

## 14. Retention

| Material | Retention |
| --- | --- |
| Raw HTML | Process-local only |
| Normalized source text | Process-local only |
| URL values | Process-local only |
| Selector text | Process-local only |
| Sanitized sidecar | Temporary, repository-external, deleted before commit |
| Repository | Protocol, sanitized result metadata, and index authority only |
| Browser storage | None |
| Project Records | None |
| Automatic-report history | None |
| Cache | None |
