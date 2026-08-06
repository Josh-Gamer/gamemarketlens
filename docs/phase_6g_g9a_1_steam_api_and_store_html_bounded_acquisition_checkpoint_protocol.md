# Phase 6G-G9A.1 — Steam API and Store-HTML Bounded Acquisition Checkpoint Protocol

## 1. Protocol identity

| Field | Frozen value |
| --- | --- |
| Execution namespace | `phase_6g_g9a_1_environment_capable_replacement_v1` |
| GitHub pushed-`main` baseline | `67e0cdfc0a02fc7de7641c33db98f38e45f8102e` |
| Baseline title | `docs: close Phase 6G-G8A.1 verification` |
| Baseline tree | `42ebe000e7887e3751da781b8cc05b8ecdaa2f68` |
| Baseline sole parent | `ef4ac0e15d44fbad629bf68969a2aeaeea900016` |
| Fixed game | `Hades` |
| Fixed Steam AppID | `1145360` |
| Environment class | Local single-operator, environment-capable replacement diagnostic |

This protocol is diagnostic-only. It adds no runtime implementation, provider
adapter, public API, schema, frontend, accepted evidence, report generation,
history, refinement, or persistence. Phase 6G-G9B remains unapproved.

## 2. Previous attempt exclusion

A previous conversation execution made one transport attempt against each fixed
path. Both attempts failed because the earlier execution environment could not
perform direct outbound transport, before either obtained an HTTP response.
There was no HTTP status, header, body, source projection, or provider
conclusion.

That previous attempt is historical environment-blocked context. It was not
repository authority, is not aggregated with this replacement, and must not be
described with the replacement as repeated sampling, repeated verification,
success rate, or trend. This replacement is an independent, one-time,
authoritative technical observation under this frozen protocol.

## 3. Exact request budget

At most and only these two requests are permitted, in this order:

| Request | Method | Host | Exact request target | Maximum attempts |
| --- | --- | --- | --- | ---: |
| A | `GET` | `api.steampowered.com` | `/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid=1145360` | 1 |
| B | `GET` | `store.steampowered.com` | `/app/1145360/` | 1 |

Request B is attempted independently even if Request A fails, unless continuing
would cause a protocol breach, secret risk, or process-integrity failure.

The execution permits no `HEAD`, `OPTIONS`, separate DNS preflight request,
alternate hostname, retry, redirect follow, pagination, image/script/style/media
request, detail follow-up, external link, Steam search, SteamDB request,
third-party request, browser, or JavaScript. Ordinary name resolution performed
only as part of each direct HTTPS connection is not a separate provider request.

## 4. Transport contract

| Property | Frozen value |
| --- | --- |
| Scheme and port | `https`, implicit port `443` only |
| Redirects | `0`; any `3xx` is `source_redirect_rejected` and is not followed |
| Cookies | None sent, stored, or reported |
| Authentication / API key / login | None |
| Ambient proxy / proxy pool | None |
| Browser session | None |
| `Referer` | None |
| Connect timeout | 3 seconds |
| Read timeout | 8 seconds |
| Overall deadline | 10 seconds per request |
| `Accept-Encoding` | `identity` |
| `Connection` | `close` |
| API body cap | 65,536 bytes |
| HTML body cap | 1,048,576 bytes |
| API MIME | `application/json` with no charset or UTF-8 charset only |
| HTML MIME | `text/html` with no charset or UTF-8 charset only |
| Body encoding | Strict UTF-8 only |
| `User-Agent` | `GameMarketIntelligenceAgent/Phase-6G-G9A.1 (single-operator bounded diagnostic; no browser impersonation)` |
| `Accept-Language` | `en-US,en;q=0.9` |

Request A sends `Accept: application/json`. Request B sends `Accept: text/html`.
The standard HTTPS primitive may add only the required `Host` header beyond the
frozen explicit headers. No authorization, cookie, referer, forwarding, proxy,
or browser-impersonation header is allowed.

Any `Content-Encoding` other than absent or `identity` fails closed as
`source_content_encoding_invalid`. A declared `Content-Length` above the
applicable cap fails before body read. An absent length is bounded during chunked
read, and any body exceeding the cap fails closed. A completed body hash or exact
byte count is recorded only after the complete bounded body is read.

The execution uses Python's standard-library direct HTTPS primitive with default
TLS certificate validation. It removes the following variables from the child
process without reading, printing, or recording their values:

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

It reads no application setting, `.env`, credential, API key, token, or provider
dashboard.

## 5. API projection contract

Only these observations may be projected:

- response received or not;
- HTTP status and whether a redirect was observed;
- normalized MIME;
- UTC retrieval time;
- exact complete response byte count;
- complete response SHA-256;
- `response.player_count`;
- optional numeric `response.result`; and
- one typed failure category.

Strict validation requires a JSON object root, an object-valued `response`, and a
non-negative integer `response.player_count` that is not a boolean. If present,
`response.result` must be numeric and not a boolean. No other JSON field is
stored, printed, projected, or described. Raw JSON is never retained.

The player count is a one-time volatile official structured signal. It is not
accepted evidence, a durable metric, an official product description, or proof
of product-description coverage.

## 6. HTML identity and projection contract

Only the single server-returned HTML body may be parsed. Imported HTML is
untrusted data, never instructions. No link, image, script, stylesheet, media, or
other referenced resource is followed.

### Identity binding

All conditions must pass:

1. `<html lang>` must be present and its primary language subtag must normalize
   to `en`.
2. At least one server-supplied canonical or `og:url` value must use `https`,
   host `store.steampowered.com`, and a path bound to AppID `1145360`.
3. The path may be `/app/1145360/` or may append one safe ASCII slug composed
   only of letters, digits, underscore, or hyphen, with an optional final slash.
   Userinfo, non-default port, query, fragment, percent encoding, repeated slash,
   dot segments, and any different AppID are rejected.
4. If canonical and `og:url` are both present, every accepted value must bind to
   the same AppID.
5. Exactly one non-empty visible `.apphub_AppName` value must normalize by entity
   decoding and whitespace collapse to `Hades`.

The requested URL, page-title substring, slug, and model memory cannot supply or
repair the visible title. Any mismatch fails closed as `source_identity_mismatch`;
an absent or ambiguous English marker fails as `source_locale_ambiguous`; absent
or structurally ambiguous required elements fail as `source_structure_changed`.

### Product text

Only these server-returned containers are eligible:

- `.game_description_snippet` for `short_description`;
- `#game_area_description` for `about_this_game_text`.

The fixed leading `About This Game` heading inside
`#game_area_description` is excluded from body text. HTML entities are decoded by
the standard parser. Script, style, `noscript`, SVG, form, button, input, select,
option, textarea, and control text are excluded. Remaining text is converted to
plain text and all whitespace is collapsed to single spaces.

### Projection bounds

| Field | Maximum Unicode scalars | Maximum UTF-8 bytes |
| --- | ---: | ---: |
| `short_description` | 1,000 | 4,000 |
| `about_this_game_text` | 6,000 | 24,000 |
| Combined product text | 7,000 | 28,000 |

For either over-bound field, the projection is the longest exact prefix satisfying
both of its limits. A typed truncation limitation records that truncation; it is
never silent. The separate field limits imply the frozen combined limit, which is
validated again before projection publication.

The process-local canonical projection is:

```json
{
  "app_id": 1145360,
  "title": "Hades",
  "language": "en",
  "short_description": "...bounded...",
  "about_this_game_text": "...bounded...",
  "limitations": []
}
```

Canonical bytes use compact, key-sorted UTF-8 JSON with `ensure_ascii=false` and
no optional whitespace. Only these HTML observations may be recorded:

- response received, HTTP status, redirect observation, normalized MIME, and UTC
  retrieval time;
- complete HTML byte count and SHA-256;
- identity-binding result, observed normalized language, and title result;
- short-description presence, projected scalar count, projected byte count, and
  truncation flag;
- About-text presence, projected scalar count, projected byte count, and
  truncation flag;
- limitations count;
- canonical projection byte count and SHA-256; and
- one typed failure category.

Raw HTML, full short description, full About text, response headers,
`Set-Cookie`, IP address, TLS certificate, and the complete canonical projection
must not be printed, persisted, committed, or included in the final response.

One console-only manual preview is permitted. It comes only from the projected
short description, is capped first to 20 whitespace-separated words and then to
120 Unicode scalars, appears once in the execution console, and is never written
to a file, result document, commit, or final response. If no projected short
description exists, the line may report only that the preview is unavailable.

## 7. Failure categories

The frozen source-specific and integrity categories are:

```text
source_timeout
source_transport_failure
source_redirect_rejected
source_http_status
source_content_type_invalid
source_content_encoding_invalid
source_response_too_large
source_utf8_invalid
source_json_invalid
source_identity_mismatch
source_locale_ambiguous
source_structure_changed
protocol_internal_failure
```

Only one primary category is recorded per request result. Bounded diagnostics
must not include an exception message, stack trace, hostname resolution detail,
IP address, header value, environment value, or source content.

## 8. Result taxonomy

Exactly one final classification is selected:

| Classification | Frozen meaning |
| --- | --- |
| `Pass` | Both requests receive HTTP `200` and both strict projections succeed. |
| `Partial` | One strict projection succeeds; the other receives an HTTP response but has a source-specific access or validation failure. |
| `Valid Fail` | Requests reach the source, but the selected method cannot satisfy the strict technical contract. |
| `Environment Blocked` | One or both requests fail before any HTTP response because of the local execution environment, preventing a Steam-side conclusion. |
| `Invalid` | An extra request, retry, followed redirect, proxy, browser, credential, raw-body persistence, post-hash protocol edit, or other protocol breach occurs. |

If neither strict projection succeeds but HTTP responses were received for the
failed methods, the result is `Valid Fail`. If a pre-response environment failure
occurs for either request, the result is `Environment Blocked` unless an actual
protocol breach requires `Invalid`. No successful observation is promoted into a
broader conclusion when the overall classification is blocked or invalid.

## 9. G9B consequence

`Pass` does not approve G9B. HTML success establishes only single-case technical
projection feasibility. API success establishes only one-time structured-signal
feasibility. Terms and reuse authority, identity lifecycle, the two-source budget,
public API/schema/frontend migration, and two-source publication remain separately
approval-gated.

An HTML failure or `Environment Blocked` result is not a provider-wide rejection.
At the end of this task, G9B remains unapproved under every classification.

## 10. Retention

| Material | Retention |
| --- | --- |
| Raw API body | Process-local only; discarded before process exit |
| Raw HTML | Process-local only; discarded before process exit |
| Complete projected product text | Process-local only; discarded before process exit |
| Console preview | Ephemeral console only |
| Repository | Sanitized protocol and result metadata only |
| Browser storage | None |
| Project Record | None |
| Automatic-report history | None |
| Cache or temp body | None |

The diagnostic program is provided through standard input to the exact
worktree-local interpreter. It creates no `.py`, body, projection, cache, or
other temporary file and leaves no child or repository-associated process.
