# Phase 6G-G10B.1.6A — Steam Review Pair Safe Failure Classification and Current-Response Warning Alignment

## Classification and starting authority

This slice is backend-only bounded runtime hardening, source-stage safe
observability, frontend-test-only verification, and offline-only delivery. It adds
no API operation, health capability, source request, model call, retry, repair,
fallback, public success-data field, report schema, history layout, React production
code, WebExtension production code, dependency, lockfile, or configuration change.

The starting pushed `main` authority is commit
`1b41514fd6470fb2ac51e5d16c989d388ed76aa0`, titled
`docs: correct G12.4A starting parent authority`, with tree
`a3a047c7a7842a40c7bc66abb10a67ec4a1ea79a` and sole parent
`769d59f1b159b63d29efd432b59400e2f321e0b2`. The fixed annotated v0.9 tag
object and peeled target remain unchanged.

## Sanitized user problem and information-loss point

A sanitized manually initiated run established only that English review acquisition
completed, the Simplified-Chinese pair was unavailable before extraction, extraction
therefore received English review sources only, and the final report truthfully
reported that bounded coverage. It does not establish the failed polarity, safe
source stage, number of provider reviews, or provider-wide quality. It is not evidence
of selector omission or React hiding a generated fact.

Before this correction, the pair collector caught expected source failures together
with broad `UnicodeError`, `ValueError`, and `TypeError` classes, then retained only
`source_unavailable` with empty strata. That boundary discarded the failed polarity
and safe failure class and could misclassify unrelated internal defects as ordinary
source unavailability.

## Private safe failure contract

`SteamUserReviewExpectedFailureCategory` is a closed private type with exactly:

- `request_timeout` for the bounded individual stratum request timeout;
- `request_transport` for an ordinary typed non-timeout transport failure;
- `upstream_status` for a non-200 upstream response;
- `response_contract` for bounded provider response validation failures; and
- `projection_contract` only for the final bounded private projection contract.

`SteamUserReviewExpectedFailure` carries only one category and uses one generic safe
message. It retains no caught exception, status, URL, header, response content,
review content, field detail, source identity, locator, local path, or credential.
Timeout and transport errors are translated at the request boundary. Provider JSON,
timestamp, scalar, byte, item, language, polarity, and other response invariants are
translated inside response validation. Final canonical segment bounds are translated
inside projection. Internal request identity, clock, argument, and programming errors
are not downgraded.

After the existing whole-stage cancellation mapping, any unclassified review-source
exception becomes the existing private `unknown_internal` pipeline failure. Direct
and browser routes then use their existing route-specific safe `unexpected_internal`
messages. Extraction, selection, publication, history capture, and Project Records
do not run after that failure.

## Process-memory pair result and legal empty responses

`SteamUserReviewPairFailure` is frozen and process-memory-only. It contains exactly
`language_code`, `failed_polarity`, and the closed category. The private pair result
has these invariants:

- a collected pair has exactly positive then negative strata, both matching its
  language, and no failure;
- an unavailable pair has empty strata and one matching failure;
- a positive expected failure skips the matching negative request;
- a negative expected failure discards the already validated positive projection;
  and
- the other language pair continues in fixed order without retry, replacement,
  pagination, quota borrowing, or fallback.

Valid empty responses and valid responses whose reviews are all short, overlong,
unsafe, or not meaningful remain collected and may lawfully produce zero projected
items. Responses containing only repeated copies of one otherwise lawful normalized
review also remain collected; the first unique lawful item may be projected while
later duplicates are omitted. In every lawful collected case, both strata remain
present and the pair has no failure. Later `insufficient_evidence` derivation remains
separate from `source_unavailable`.

## Current-response warnings

One unavailable pair produces one generic `ApiWarning` with category
`steam_review_pair_unavailable`. The exact message templates are:

```text
The {display_language} Steam review pair was unavailable because its {polarity} stratum request timed out. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum request did not complete safely. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum upstream response was unsuccessful. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum response did not satisfy the bounded response contract. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum response did not satisfy the bounded projection contract. The pair was omitted atomically.
```

Display languages are exactly `English` and `Simplified Chinese`; polarities are
exactly `positive` and `negative`. Ordered success warnings are English pair,
Simplified-Chinese pair, review-fact trust filtering, then exactly one history cleanup
or capture warning last. The complete source/trust prefix participates in the
existing worst-case envelope-size check before the single history capture.

Direct and browser-assisted operations use the same source classification, post-page
report core, warning projection, pair coverage, and call budgets. A browser pair
warning is a completed report, not a handoff failure or downstream report failure.

## Public, history, regeneration, and privacy boundaries

The private failure object is not part of public pair coverage, success data, report
Markdown, report JSON, Source Records, claims, facts, limitations, history metadata,
history list/read data, regeneration descriptors, scope hashes, or React result
types. History continues to retain only existing pair statuses and counts in safe
operation metadata. Metadata v2, lineage v2, four-file immutable bundles, global
latest five, v1 read compatibility, list/read/delete shapes, and descriptor-only
scope hashing are unchanged.

Warnings never vary by status, provider field, exception, or response content and
contain no status number, URL, query, header, body, review text, reviewer identity,
source ID, locator, field name/value, exception type/message, stack, local path, or
credential.

## Call budgets and verification

Both collected pairs retain at most four ordered review requests, one extraction, and
at most one selector call. Expected pair failure retains the existing pair-atomic
request pattern. Both pairs unavailable may lawfully publish the two-source base
report with one extraction and at most one selector. Unclassified failure and
whole-stage cancellation stop before extraction and selection. Every outcome has
zero retry, repair, fallback, alternate request, and diagnostic model call.

Verification uses only checked-in synthetic fixtures and injected transports and
services. It covers five-category classification, all four failed pair positions,
response and projection contracts, legal empty/ineligible results, unexpected
fail-closed behavior, stage cancellation, warning order and size accounting,
direct/browser parity, history non-retention, G10B.1.5 and G12.4A preservation,
frontend generic warning rendering, public privacy, request/inventory preservation,
and clean offline backend/frontend/WebExtension gates. Live providers and product
browser acceptance are omitted, not passed.

Closure verification passed 416 focused backend tests, Ruff format over 201 files,
Ruff lint, strict mypy over 193 source files, and both clean and exact hostile
seven-variable full pytest runs at 2,040 tests each. Canonical clean and hostile CLI
verification each covered seven paths and eight outputs. Frontend verification
passed 56 focused tests, 52 files and 860 tests under the default-parallel full run,
TypeScript typecheck, and the production build. The unchanged production graph
retained 636 transformed modules, 398 unique modules, 326 initial static-closure
modules, 12 dynamic-import edges, a 611,398-byte raw eager entry, and the existing
single visible primary/vendor size advisory. WebExtension verification passed
typecheck, 12 files and 69 tests, and both production and offline-acceptance builds.
The exact 26 operations and 26 health capabilities remain unchanged. Browser,
real-Chrome, screenshot-refresh, and all live-provider gates remain omitted—not
passed.

## Non-goals and delivery

This slice does not diagnose or work around a live Steam response, add retry or a new
request shape, add a language or source, change model behavior, persist diagnostics,
redesign pair cards, add regeneration, change Project Records, change the
WebExtension, begin G12.4B or G12.5, deploy, add authentication, or begin public/v1.0
work.

Delivery uses one local-only feature branch, one bounded material commit, direct
fast-forward integration to `main`, first push, compact status correction, second
push, and native/direct/GitHub reconciliation. It creates no pull request, remote
feature branch, merge commit, force push, tag, Release, or repository metadata
change. No executable tag or Release contract is part of this slice.
