# Phase 6G-G14.1A.6.4.6 — Privacy-Safe Wikidata Search and Match-Enrichment Service Failure-Stage Classification

## 1. Classification, approval, and starting authority

Phase 6G-G14.1A.6.4.6 is an explicitly user-approved backend-only bounded
diagnostic-observability hardening and offline hostile-compatibility slice. The
user approved the exact product direction with `批准 补足“search/enrichment
服务级失败阶段”的脱敏分类。` It starts from clean GitHub pushed `main`
`d776eb8e54aa288d350d639e1ca570f7a03a6759` (`docs: record Phase
6G-G14.1A.6.4.4 push status`), tree
`4334ca85c1d739e2d706b7bf8130519ec5de3b60`, with sole parent
`40eb3b0f34dc6ff92561a068b2d7bdea5ae90c29`. Local `main`, `origin/main`,
the detached starting HEAD, native direct remote `main`, and GitHub read-back
agreed; the tracked tree and index were clean.

The slice preserves the bounded search and match-enrichment behavior established
by [G14.1A.6.4](phase_6g_g14_1a_6_4_bounded_wikidata_identity_enrichment_and_composite_safe_match_edge_correction.md),
the fallback correction in
[G14.1A.6.4.2](phase_6g_g14_1a_6_4_2_wikidata_source_language_fallback_projection_compatibility_correction.md),
and the per-entity projection-stage counts in
[G14.1A.6.4.4](phase_6g_g14_1a_6_4_4_wikidata_match_enrichment_projection_failure_stage_classification_and_hostile_compatibility_coverage.md).
It authorizes no live provider, credential, `.env`, model, Steam, WebExtension,
browser, report, public-schema, or retry work.

## 2. Sanitized diagnostic motivation and evidence boundary

Two repository-external, privacy-safe diagnostic observations exposed distinct
service-level gaps. One completed both Wikidata transports but returned bounded
discovery candidates with zero enrichments, zero per-entity projection-failure
counts, and generic `identity_partial`; successful enrichments plus omissions
could not reconcile to discovered candidates. A later fresh attempt stopped
earlier with the safe typed category `identity_rate_limited` at search and never
entered match enrichment.

Those observations contain no provider-native identifier, title, alias,
description, property value, URL, credential, raw response, or exception text.
They are diagnostic motivation, not product acceptance, provider-wide evidence,
or authority to infer the destroyed response shape. This slice does not read or
copy repository-external evidence artifacts and does not reproduce a live call.

## 3. Closed service-level failure-stage vocabulary

Search owns this stable order:

```text
search_deadline
search_transport
search_response
search_projection
search_finalize
search_unclassified
```

Match enrichment owns this stable order:

```text
match_enrichment_capability
match_enrichment_deadline
match_enrichment_transport
match_enrichment_response
match_enrichment_envelope
match_enrichment_unclassified
```

The strings are content-independent. They contain no identifier, provider
payload, request value, response value, endpoint, URL, path, header value,
exception message, or timing. They are diagnostic metadata only and cannot
affect ordering, grouping, selection, eligibility, report support, warnings, or
public output.

## 4. Search failure ownership

`WikidataIdentityServiceError` privately carries an optional validated
`failure_stage`. Its representation excludes that field, and existing four
positional fields remain compatible. Busy-guard errors remain outside a provider
search stage and retain `None`.

The bounded search path assigns:

| Fixed stage | Owned boundary |
| --- | --- |
| `search_deadline` | Overall deadline exhausted before a transport invocation |
| `search_transport` | Timeout, bounded-response transport rejection, upstream transport failure, or unexpected transport exception |
| `search_response` | Response bytes, rate-limit/upstream status, content type, JSON decoding/root mapping, or provider API error |
| `search_projection` | Invalid bounded search-list envelope |
| `search_finalize` | Final typed search-result construction or projected response-byte bound |
| `search_unclassified` | Unexpected search projection/candidate construction failure |

The existing public category and message remain unchanged. Search still performs
at most one transport call and never retries.

## 5. Match-enrichment fail-soft ownership

Match enrichment cannot rely only on a raised exception because the existing
service intentionally catches failures, preserves discovery candidates, and
returns generic `identity_partial`. The private
`WikidataMatchEnrichmentServiceFailure` therefore contains exactly:

```text
stage
error_category
```

`stage` must be one fixed match-enrichment service stage. `error_category`
retains only the existing fixed typed category and is `None` only when the
configured client lacks the match-enrichment capability.

The bounded path assigns:

| Fixed stage | Owned boundary |
| --- | --- |
| `match_enrichment_capability` | Search-only client has no enrichment capability |
| `match_enrichment_deadline` | Overall deadline exhausted before enrichment transport invocation |
| `match_enrichment_transport` | Timeout, bounded-response transport rejection, upstream transport failure, or unexpected transport exception |
| `match_enrichment_response` | Response bytes, rate-limit/upstream status, content type, JSON decoding/root mapping, or provider API error |
| `match_enrichment_envelope` | Invalid bounded entities envelope before per-entity projection |
| `match_enrichment_unclassified` | Unexpected service-level failure outside a classified boundary |

Successful enrichment and per-entity projection omissions retain
`match_enrichment_service_failure=None`. A service-level failure keeps the
existing empty projection-failure count tuple; the two evidence families are
never conflated.

## 6. Projection-stage separation

The G14.1A.6.4.4 per-entity vocabulary remains unchanged. Missing entities,
shared exact-QID projector stages, content bounds, unclassified projector
failures, and post-projection failures still produce only ordered
`stage + omitted_entity_count` rows.

Service-level stages answer where the request-wide search or enrichment path
stopped. Projection-stage counts answer how many requested entities were omitted
after a valid enrichment envelope entered per-entity projection. No candidate-
level stage mapping exists, and service failures do not manufacture per-entity
omission counts.

## 7. Public boundary and runtime invariants

The aggregate service continues to consume only Wikidata data, warnings, and
successful match enrichments. It does not copy service failure stages or
per-entity counts. FastAPI models, response envelopes, provider status keys,
warnings, frontend contracts, report inputs/outputs, logs, health capabilities,
and download/history/regeneration surfaces remain unchanged.

The slice changes no endpoint, schema, operation, capability, source request,
query, property list, language fallback, `uselang`, `maxlag`, timeout, deadline,
response cap, user agent, concurrency, call budget, retry, repair, fallback,
matching rule, ordering, grouping, selection, report eligibility, or persistence.
Inventory remains exactly 30 FastAPI method/path operations and 30 health
capabilities.

## 8. Offline hostile coverage

Offline owning tests prove:

| Fixture family | Expected private classification |
| --- | --- |
| Search deadline before transport | `search_deadline` |
| Search transport timeout | `search_transport` + `identity_timeout` |
| Search 429, `Retry-After`, non-200, wrong media type, and `maxlag` | `search_response` + existing typed category |
| Oversized search row list | `search_projection` |
| Synthetic search finalization failure | `search_finalize` |
| Synthetic unexpected search projection failure | `search_unclassified` |
| Search-only client in matching mode | `match_enrichment_capability` + no category |
| Enrichment deadline before transport | `match_enrichment_deadline` + `identity_timeout` |
| Enrichment transport timeout | `match_enrichment_transport` + `identity_timeout` |
| Enrichment 429 or wrong media type | `match_enrichment_response` + existing typed category |
| Invalid enrichment entities envelope | `match_enrichment_envelope` + `identity_response_invalid` |
| Synthetic unexpected enrichment failure | `match_enrichment_unclassified` + `identity_response_invalid` |
| Successful or per-entity projection-partial enrichment | no service failure record |

Privacy fixtures include obvious synthetic private text and prove it cannot enter
the fixed failure record, safe exception representation, warning, aggregate JSON,
or API response. Exact aggregate/API key assertions prove both private diagnostic
surfaces remain unexposed.

## 9. Verification contract and results

All verification is offline and uses the checked-in worktree-local environment.
The focused Wikidata identity, aggregate, and aggregate-API suite passed 104/104.
Ruff format/lint and focused strict mypy passed for the three owning files.

Before material delivery, the required gates are:

- repository-wide Ruff format and lint;
- repository-wide strict mypy;
- canonical full pytest with no skip, xfail, retry, worker reduction, timeout
  increase, or disabled parallelism;
- targeted public-boundary, inventory, Markdown, encoding/newline, diff, and
  repository-integrity checks.

Frontend and WebExtension gates are omitted—not passed—because no frontend,
WebExtension, public schema, or browser behavior changes. Live provider/model,
browser/real-Chrome, native download, Steam, and post-hardening live acceptance
are omitted—not passed.

## 10. Gate state and next action

This hardening does not reselect a prior live terminal:

```text
Phase 6G-G14.1A.6.4: Closed
Phase 6G-G14.1A.6.4.1: Valid Fail
Phase 6G-G14.1A.6.4.2: Closed
Phase 6G-G14.1A.6.4.3: Valid Fail — aligned
Phase 6G-G14.1A.6.4.4: Closed
Phase 6G-G14.1A.6.4.5: Diagnostic Inconclusive observations only
G14.1A: Valid Fail
Profile/Identity Gate 1: Not accepted
Overall Gate 1: Not accepted
G14.1B: Blocked, not eligible, not started
```

After verified delivery, the next eligible live action is a separately approved,
repository-write-free, one-search, privacy-safe diagnostic with a new frozen
protocol, manifest, attempt ID, and call budget. It may copy only the fixed
search exception stage/category or match-enrichment service failure plus the
existing aggregate count fields. No live execution is authorized by this slice.

## 11. Delivery classification and explicit non-goals

Delivery uses the default direct fast-forward path: local feature branch,
verified material commit, fresh moved-main guard, fast-forward of local `main`,
push of `main`, compact pushed-status correction, and second push. No pull
request, remote feature branch, merge commit, force push, tag, GitHub Release,
asset, or repository-metadata action is part of the slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

This slice does not run a live request, read `.env`, consume provider
credentials, add automatic retry/backoff, expose retry-after values, implement a
compatibility correction, change provider requests, retain raw material, widen a
projection allowlist, reselect Gate 1, or start G14.1B.
