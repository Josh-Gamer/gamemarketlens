# Phase 6G-G10B.1.6B.1 — Steam Review Response-Contract Safe Substage Classification and Compatibility Evidence Hardening

## Classification

Phase 6G-G10B.1.6B.1 is a bounded backend diagnostic-hardening and compatibility-evidence slice. It refines only the private, process-memory classification of Steam User Reviews responses that the existing G10B path already rejects as `response_contract`. It changes the current-response warning for that category from one generic response-contract message to one of seven safe coarse-substage messages.

This slice adds no source, request, operation, public response field, report schema, model call, retry, repair, fallback, persistence, history capability, frontend production behavior, WebExtension behavior, or provider acceptance. Steam response compatibility relaxation is not approved.

## Starting authority

The implementation starts from pushed `main` commit `ba8496134973cab6a9cebbc0c25dbaee3fe08591`. Phase 6G-G10B.1.6A remains the historical authority for the five private expected-failure categories, pair atomicity, removal of broad collection-level built-in exception downgrading, and the source-before-trust-before-history warning order. This slice does not rewrite that historical contract; it adds a narrower current authority for the existing `response_contract` category.

The approved product decision is the separately supplied Phase 6G-G10B.1.6B.1 delivery contract. The current G10B, G10B.1.5, G10B.1.6A, G12.1–G12.4A, report-history, and Maintenance.10B authorities otherwise remain unchanged.

## Sanitized incident authority

The sole incident authority used here is intentionally coarse:

- one browser-assisted player-feedback report completed successfully;
- both English strata were collected;
- the Simplified-Chinese positive request completed far enough for the negative request to be attempted;
- the Simplified-Chinese negative stratum produced the private `response_contract` category;
- pair atomicity removed the already completed Simplified-Chinese positive projection;
- the public report, extractor input, and selector candidates therefore contained no Simplified-Chinese review source.

That evidence does not identify the failed check, review count, projected-review count, missing header or field, language or polarity relationship, or the correctness of any current validator. It does not support a provider-wide claim about Simplified Chinese.

No raw response, review text, header value, source identifier, locator, report identifier, provider log, or model output is part of this authority or repository evidence.

## Approved decision: Verdict B

The approved decision is:

> B — Safe response-contract diagnostic refinement required before compatibility hardening.

Consequently, this slice records safe classification evidence only. It performs no compatibility fix, captures no live response, and accepts no response that the starting implementation rejected.

## Zero compatibility relaxation

All request and response boundaries remain fail closed:

- request order remains English positive, English negative, Simplified-Chinese positive, Simplified-Chinese negative;
- the exact GET target, query, headers, timeouts, no-retry behavior, and per-language pair atomicity remain unchanged;
- header, body, JSON, item, language, polarity, timestamp, and review-text validators retain their existing acceptance predicates;
- strict UTF-8, duplicate-key rejection, non-finite-number rejection, receive limits, lawful omission rules, timestamp conversion, and final projected-segment limits remain unchanged;
- an unexpected implementation exception remains an internal whole-report failure rather than a pair-unavailable result;
- valid empty, short, eligible-overlong, unsafe, duplicate, and later projection-cap omissions remain lawful collected outcomes;
- final canonical projected-segment scalar or byte failure remains `projection_contract`, with no response diagnostic.

The diagnostic answers only which existing rejection point fired. It is not evidence that a validator should be relaxed.

## Seven coarse substages and closed private reasons

`SteamUserReviewResponseContractSubstage` is the exact closed set:

1. `response_headers`
2. `response_body_bounds`
3. `json_envelope`
4. `review_item_shape`
5. `review_language_or_polarity`
6. `review_timestamp`
7. `review_text_bounds`

`SteamUserReviewResponseContractReason` is also closed. Every reason has exactly one substage, with no unknown, other, generic, or fallback value:

| Private reason | Coarse substage |
| --- | --- |
| `content_encoding` | `response_headers` |
| `content_type_media` | `response_headers` |
| `content_type_parameters` | `response_headers` |
| `content_length_syntax` | `response_headers` |
| `content_length_declared_limit` | `response_body_bounds` |
| `streamed_body_limit` | `response_body_bounds` |
| `response_body_type` | `response_body_bounds` |
| `response_body_limit` | `response_body_bounds` |
| `content_length_mismatch` | `response_body_bounds` |
| `utf8_decode` | `json_envelope` |
| `json_syntax` | `json_envelope` |
| `duplicate_json_key` | `json_envelope` |
| `non_finite_json_number` | `json_envelope` |
| `top_level_object` | `json_envelope` |
| `success_field` | `json_envelope` |
| `reviews_array` | `json_envelope` |
| `received_item_limit` | `json_envelope` |
| `cursor_shape` | `json_envelope` |
| `query_summary_shape` | `json_envelope` |
| `returned_count` | `json_envelope` |
| `review_item_object` | `review_item_shape` |
| `required_fields` | `review_item_shape` |
| `auxiliary_flag_types` | `review_item_shape` |
| `language_type_or_value` | `review_language_or_polarity` |
| `polarity_type_or_value` | `review_language_or_polarity` |
| `created_timestamp` | `review_timestamp` |
| `updated_timestamp` | `review_timestamp` |
| `timestamp_conversion` | `review_timestamp` |
| `review_text_type` | `review_text_bounds` |
| `review_text_utf8` | `review_text_bounds` |
| `review_text_scalar_limit` | `review_text_bounds` |
| `review_text_byte_limit` | `review_text_bounds` |

A frozen diagnostic object derives its substage from the reason through the canonical mapping. Callers cannot supply an independent substage. An invalid or unmapped reason is an internal construction error.

## Deterministic validation order

Response headers and the JSON envelope preserve their established validation order. Within every review item, the exact order is:

1. review item object;
2. required consumed fields;
3. language type and value;
4. review-text type;
5. review-text strict UTF-8 encoding;
6. created timestamp;
7. updated timestamp;
8. three auxiliary Boolean flags;
9. polarity Boolean and value;
10. receive scalar limit;
11. receive UTF-8 byte limit;
12. lawful normalization, eligibility, safety, duplication, and cap omissions;
13. provider timestamp conversion before a trusted projection is appended.

Multi-defect fixtures prove that the first failing check in this order owns the private reason. JSON decoding catches only the expected strict-UTF-8, ordinary JSON-syntax, duplicate-key, and non-finite-number paths. Narrow typed sentinels distinguish the last two. Unexpected `TypeError`, `ValueError`, or another implementation exception is not broadly converted to `response_contract`.

## Private diagnostic invariants

`SteamUserReviewExpectedFailure` and `SteamUserReviewPairFailure` enforce the same invariant:

- `category == "response_contract"` requires one diagnostic;
- every other category requires the diagnostic to be absent.

The canonical response-contract exception constructor accepts only a private reason and builds the frozen diagnostic from the closed mapping. Pair collection copies that diagnostic without changing it. The pair diagnostic field is excluded from `repr`; the expected exception keeps the byte-identical generic string `The bounded Steam Reviews source failed safely.`. Expected provider translations do not retain the caught provider exception as cause, context, message, representation, or provider-derived attribute.

The diagnostic exists only while the current operation is in memory. It is not a Pydantic model and is not added to frontend or public types.

## Exact public warning contract

The public warning category remains `steam_review_pair_unavailable`. The four non-response messages remain byte-identical.

For `response_contract`, each substage maps to exactly one public label:

| Coarse substage | Public label |
| --- | --- |
| `response_headers` | `response-header requirements` |
| `response_body_bounds` | `response-body limits` |
| `json_envelope` | `JSON-envelope requirements` |
| `review_item_shape` | `review-item shape requirements` |
| `review_language_or_polarity` | `review language-or-polarity requirements` |
| `review_timestamp` | `review-timestamp requirements` |
| `review_text_bounds` | `review-text limits` |

The exact response-contract template is:

```text
The {display_language} Steam review pair was unavailable because its {polarity} stratum did not satisfy the bounded {public_label}. The pair was omitted atomically.
```

The exact private reason is never public. All reasons in the same substage produce a byte-identical warning.

## Direct/browser parity and warning order

Direct and browser-assisted player-feedback routes call the same report core and warning projection. Synthetic integration coverage proves that all seven substages yield the same category and exact message on both routes.

Warning order remains:

1. English source-pair warning, when present;
2. Simplified-Chinese source-pair warning, when present;
3. trust-filtering warning, when present;
4. history warning, when present.

The complete source/trust prefix is still captured once before the existing history-owned warning envelope is calculated.

## Non-retention and privacy

Private reasons, substages, diagnostics, failure objects, and failed-polarity fields do not enter:

- public coverage;
- rendered Markdown or JSON report content;
- current-response public fields other than the safe coarse warning text;
- history metadata, list, reopen, or regeneration inputs;
- regeneration descriptors or lineage hashes;
- Project Records;
- logs or persistent diagnostic artifacts.

Raw reviews and provider bodies remain volatile and unretained under the existing G10B contract. Tests and documentation use only synthetic values. The repository contains no real incident source identifier, locator, report identifier, raw response, review text, provider log, or model output from the incident.

## Acceptance matrix

Acceptance requires all of the following offline evidence:

- exact and exhaustive reason/substage literal sets and mapping;
- frozen canonical diagnostic construction and mismatched-construction rejection;
- exact classification at every existing header, body, JSON, item, language/polarity, timestamp, and text rejection point;
- both streamed and projected body defenses;
- strict JSON sentinels and unexpected-exception passthrough;
- deterministic multi-defect item order;
- exception and pair diagnostic invariants, generic string, safe representation, and empty cause/context;
- unchanged lawful omission and projection-contract behavior;
- pair atomicity and fixed request order;
- byte-identical non-response warnings;
- one exact public label per substage and identical warning for reasons in the same substage;
- direct/browser response parity for all seven substages;
- source, trust, and history warning order;
- report, history, descriptor, lineage, and Project Record non-retention;
- unchanged report schemas, operation count, model identifiers, 26/26 prompt-contract relationship count, and history metadata contract;
- byte-identical frontend production, WebExtension, screenshot, dependency, lockfile, and environment-owned surfaces;
- clean and hostile-environment backend suites plus frontend and WebExtension verification;
- permanent deletion of the single external task root after verification.

All provider-facing and browser-network gates are intentionally omitted because this slice authorizes zero live provider activity.

## Non-goals

This slice does not:

- determine the exact cause of the sanitized incident;
- declare any Steam response shape compatible or incompatible beyond existing validators;
- relax Content-Type, Content-Encoding, Content-Length, body, JSON, item, language, polarity, timestamp, or review-text rules;
- capture or replay a live response;
- add a manual rerun, automatic rerun, retry, repair, fallback, telemetry, logging, or persistence path;
- add or modify a public schema, operation, source, provider query, report family, model call, prompt model identifier, report identifier, history format, or Project Record;
- change frontend production, WebExtension, screenshots, dependencies, lockfiles, environment configuration, tags, Releases, or repository metadata.

One future user-controlled manual rerun may use the safe coarse warning as compatibility evidence, but that rerun is outside this delivery and would not itself authorize compatibility relaxation or live-provider acceptance.

## Delivery contract

The approved path is direct fast-forward delivery: a local-only feature branch produces one material commit, verified `main` fast-forwards to that commit and is pushed, and only after first-push reconciliation a compact status commit updates `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` before the second `main` push.

No pull request, remote feature branch, merge commit, force push, tag, GitHub Release, or repository-metadata action belongs to this slice. The fixed `v0.9-provider-neutral-game-research` tag and recorded Release authority remain unchanged.
