# Phase 6G-G14.1A.6.4.4 — Privacy-Safe Wikidata Match-Enrichment Projection Failure-Stage Classification and Hostile Compatibility Coverage

## 1. Classification, approval, and starting authority

Phase 6G-G14.1A.6.4.4 is an explicitly user-approved backend-only bounded
diagnostic-observability hardening and offline hostile-compatibility slice. It
starts from clean GitHub pushed `main`
`bb5c088429fb4d2303bba4dea448f238ca63491f` (`docs: record Phase
6G-G14.1A.6.4.2 push status`), tree
`d850ee74aa29aac315eca46d19779b99c7fe85fb`, with sole parent
`2de814be3308306b7fff885f01e477793bbfdc6c`. Native fresh fetch,
`FETCH_HEAD`, local `main`, `origin/main`, direct remote `main`, and GitHub
read-back agreed at the start with ahead/behind `0/0`, a clean worktree, no
remote feature branch, and no open pull request.

The slice preserves the runtime and matching contract established by
[G14.1A.6.4](phase_6g_g14_1a_6_4_bounded_wikidata_identity_enrichment_and_composite_safe_match_edge_correction.md)
and the term fallback correction established by
[G14.1A.6.4.2](phase_6g_g14_1a_6_4_2_wikidata_source_language_fallback_projection_compatibility_correction.md).
It adds only private, content-independent failure-stage classification and
count-only service diagnostics. It authorizes no live provider, model, browser,
Steam, or WebExtension execution.

## 2. User-provided sanitized G14.1A.6.4.3 evidence boundary

The only G14.1A.6.4.3 evidence available to this slice is a **user-provided
sanitized execution observation**. It is not private-artifact read-back, raw
response verification, independent reproduction, or provider-wide evidence.
The destroyed raw provider response was not read, reconstructed, retained, or
inferred from synthetic fixtures.

The implementation distinguishes four evidence classes:

- GitHub-verifiable current-code facts come from pushed repository code and
  tests at the resolved starting authority.
- User-provided sanitized live observations are recorded only as the bounded
  G14.1A.6.4.3 execution facts below.
- Offline synthetic test evidence proves deterministic code behavior, not the
  contents or quality of a live provider response.
- External primary-source contract evidence comes only from the pinned official
  Wikimedia repository mirror reviewed in section 5.

## 3. Sanitized G14.1A.6.4.3 Valid Fail terminal

Phase 6G-G14.1A.6.4.3 — Resident Evil 4 Remake Post-source-language Correction
Live Match Acceptance executed against authority
`bb5c088429fb4d2303bba4dea448f238ca63491f`. Its protocol SHA-256 was
`632eb965a09f89d3599d76f08db8ff005bfe17d9695510acbac843d7b0365eca` and
its execution-manifest SHA-256 was
`59b9f32700d9eb6b62f9611532b0dcbe9eefb7b0859d6d913f549598baffae00`.

The one fresh, explicitly authorized attempt used one search for Resident Evil
4 with platform PC, release/edition hint `2023 remake`, language `zh-Hans`, and
no region. It made exactly six successful provider calls: one Wikidata search,
one Wikidata match-enrichment request, one Twitch token call, one Twitch
validation call, one IGDB games call, and one Twitch revoke call. Retry,
repair, fallback, report, OpenAI, Steam, and WebExtension counts were all zero.

The user confirmed the fresh intended IGDB and Wikidata targets. The IGDB target
remained the intended 2023 remake. Wikidata enrichment completed, but every
returned Wikidata candidate remained `discovery_only`; the intended Wikidata
record retained null year and entity class, no safe cross-provider group formed,
and only generic `identity_partial` remained. Raw provider material was
discarded, the repository-write-free execution stayed clean, and the terminal
was **Valid Fail**. No provider-native identifier from that execution is
recorded here or elsewhere by this slice.

## 4. Current generic `identity_partial` observability gap

Before this hardening, matching-mode projection was already safely fail-soft:
one malformed entity was omitted, other valid enrichments survived, discovery
candidates remained available, and public output exposed only
`identity_partial`. Internally, however, the service retained only one aggregate
omitted count. It could not distinguish a missing requested entity, a labels
shape failure, an aliases shape failure, a property-specific claim failure, the
existing content bound, or a post-projection construction failure.

That gap made a future privacy-safe diagnostic unable to report which fixed
semantic phase failed without regaining raw response access. This slice closes
only that internal observability gap. Stage metadata is not a match signal and
cannot affect ordering, grouping, selection, eligibility, or report support.

## 5. Primary-source contract review

The read-only review used the official Wikimedia GitHub mirror
`wikimedia/mediawiki-extensions-Wikibase` at pinned commit
`3f35c3c95d4045f8f9a6a487047bda37077d4f61`, file
[`repo/includes/Api/ResultBuilder.php`](https://github.com/wikimedia/mediawiki-extensions-Wikibase/blob/3f35c3c95d4045f8f9a6a487047bda37077d4f61/repo/includes/Api/ResultBuilder.php).
Only `addEntitySerializationFallbackInfo`,
`getTermsSerializationWithFallbackInfo`, and
`filterEntitySerializationUsingLangCodes` were inspected.

The pinned code applies fallback metadata enrichment to `labels` and
`descriptions`. The same injection path does not apply that metadata to
`aliases`; aliases are only filtered by requested language in the reviewed
function. This evidence supports keeping aliases strict. No Wikidata Action API
request, entity fetch, provider payload retention, or upstream implementation
copy occurred.

## 6. Fixed failure-stage vocabulary

The closed internal vocabulary and its stable order are:

```text
entity_missing
entity_envelope
labels
descriptions
aliases
claims_envelope
instance_of_claims
publication_date_claims
developer_claims
publisher_claims
platform_claims
genre_claims
series_claims
game_mode_claims
official_website_claims
monolingual_title_claims
steam_external_identifier_claims
igdb_external_identifier_claims
projection_finalize
content_bound
exact_qid_projection_unclassified
match_enrichment_post_projection
```

These strings contain no dynamic value, identifier, title, alias, property
identifier, URL, path, exception message, or raw field value. Their semantic
mapping to the existing allowlisted projection is fixed in Python.

## 7. Shared exact-QID projector stage ownership

The private typed `WikidataGameProfileProjectionStage` authority owns the closed
vocabulary. `WikidataGameProfileProjectionError` now safely carries
`stage: WikidataGameProfileProjectionStage | None`; existing raise sites without
an explicit stage remain valid and error text remains content-free.

Every projection error leaving `project_wikidata_game_profile()` has a non-null
stage. Entity envelope, labels, descriptions, aliases, claims envelope, every
allowlisted property family, final typed assembly, and the existing content byte
bound each own their narrow phase. An otherwise unexpected unstaged projection
failure becomes `exact_qid_projection_unclassified`. The projector remains
atomic and publishes no partial entity after any stage failure.

All prior entity, term, alias, claim, statement, snak, rank, datatype,
qualifier/reference, QID/numeric-ID, time/calendar, URL, monolingual-text,
external-ID, text/HTML, and byte validations remain unchanged. Public source
errors and linked-item-label behavior remain unchanged.

## 8. Internal match-enrichment failure-count contract

The frozen private `WikidataMatchEnrichmentProjectionFailureCount` contains
exactly two fields:

```text
stage
omitted_entity_count
```

The count is a strict integer from 1 through `MAX_SEARCH_ROWS`. The tuple added
to `WikidataIdentityServiceResult` defaults empty, includes only nonzero stages,
contains one row per stage in frozen order, and can never sum above the bounded
requested candidate count.

For each requested entity, absence maps to `entity_missing`; a staged shared
projector failure keeps its exact stage; an unstaged projector failure maps to
`exact_qid_projection_unclassified`; and failure after successful profile
projection maps to `match_enrichment_post_projection`. No failed entity,
identifier, title, raw mapping, exception, or message is retained in the count
result. Successful matching, search-only, standalone resolve, and transport-only
enrichment failure all return an empty count tuple.

## 9. Public API and schema non-exposure

The private count tuple is not part of `WikidataIdentityResolveData`, FastAPI
models, aggregate provider records, warnings, frontend contracts, health
capabilities, report inputs, report outputs, or logs. Aggregate/API owning tests
prove the exact existing public envelope/data/provider-record keys,
`Cache-Control: no-store`, generic warning shape, valid-provider isolation, and
absence of stage/count metadata.

The only public limitation remains the existing `identity_partial` category and
message. No new warning category, API field, endpoint, schema, operation, or
health capability exists. Inventory remains exactly 30 FastAPI method/path
operations and 30 health capabilities.

## 10. Aliases strict compatibility decision

Aliases continue to accept exactly this row shape:

```json
{
  "language": "<valid language code>",
  "value": "<bounded safe text>"
}
```

`source-language`, `for-language`, `source`, unknown members, missing required
members, invalid languages, unsafe text, excessive rows, and invalid mapping or
list shapes all fail the entity projection at stage `aliases`. This slice does
not infer that labels/descriptions fallback metadata applies to aliases and does
not add any aliases compatibility allowlist.

## 11. Hostile fixture matrix

Offline primary-source-contract-backed fixtures prove:

| Fixture family | Expected result |
| --- | --- |
| Entity, label, description, alias, and claims-envelope drift | Atomic failure at the exact fixed stage |
| P31, P577, P178, P123, P400, P136, P179, P404, P856, P1476, P1733, P5794 drift | Atomic failure at the corresponding property stage |
| Existing content cap | `content_bound` |
| Synthetic final assembly failure | `projection_finalize` |
| Unstaged synthetic projector failure | `exact_qid_projection_unclassified` |
| Ordinary and duplicate aliases | Stable bounded projection |
| More than 12 but no more than 64 aliases | Existing count-only projection limitation |
| More than 64 aliases | Atomic `aliases` failure |
| Alias fallback/unknown/missing/invalid/unsafe shapes | Atomic `aliases` failure |
| One bad and one valid entity | Valid enrichment retained plus one fixed count row |
| Five same-stage failures | One row with omitted count 5 |
| Mixed missing/label/alias/identifier failures | Frozen stage order and exact omitted sum |
| Synthetic post-projection failure | `match_enrichment_post_projection` |
| Enrichment transport timeout | Generic `identity_partial`, empty stage counts |

Privacy assertions use obviously synthetic private strings and prove they do
not appear in error text, count representations/canonical forms, warnings, API
JSON, or the safe error envelope.

## 12. Verification contract and results

All verification was offline and used the current worktree-local automatic
Environment:

- focused projector, identity/match-enrichment, aggregate, API, and inventory
  coverage passed 168/168 tests;
- Ruff format check passed 208 files and Ruff lint passed;
- repository-wide strict mypy passed 200 source and test files;
- canonical clean full pytest passed 2,279/2,279;
- canonical hostile-Process full pytest passed 2,279/2,279 after the seven
  synthetic provider variables were removed from that process;
- the full count is 39 tests above the 2,240-test predecessor baseline, with
  zero skip, xfail, retry, worker reduction, timeout increase, or disabled
  parallelism;
- frontend typecheck passed, default-parallel Vitest passed 53 files and 871
  tests, and the production build transformed 639 modules with the existing
  visible chunk advisory;
- WebExtension typecheck passed, Vitest passed 12 files and 69 tests, and both
  production and acceptance builds passed; and
- changed-path, diff, public-boundary, Markdown, encoding, newline, privacy,
  inventory, and no-production-diff checks passed before material delivery.

Live Wikidata/IGDB/Twitch/Steam/OpenAI:
**OMITTED — NOT PASSED**.

Browser/real-Chrome/native-download:
**OMITTED — NOT PASSED**.

Post-correction live acceptance:
**OMITTED — NOT PASSED**.

## 13. Unchanged runtime, source, and matching boundaries

This slice changes no search or enrichment request parameter, query, field,
property list, language fallback, `uselang`, `maxlag`, timeout, deadline,
response-byte cap, call budget, retry, repair, fallback, source guard, provider
concurrency, match edge, relation conflict, ambiguity rule, entity
classification, game-likeness policy, selection eligibility, combined-report
eligibility, report acquisition, history, regeneration, frontend, or
WebExtension production behavior.

Stage metadata cannot influence ordering, grouping, selection, report support,
or any public output. P31, P577, and P5794 retain their existing authority.

## 14. Gate-1 and G14.1B status

The terminal chain remains:

```text
Phase 6G-G14.1A.6.4: Closed
Phase 6G-G14.1A.6.4.1: Valid Fail
Phase 6G-G14.1A.6.4.2: Closed
Phase 6G-G14.1A.6.4.3: Valid Fail
Phase 6G-G14.1A.6.4.4: Closed
G14.1A: Valid Fail
Profile/Identity Gate 1: Not accepted
Overall Gate 1: Not accepted
G14.1B: Blocked, not eligible, not started
```

This hardening does not reselect any prior terminal.

## 15. Git delivery classification

Delivery uses the explicitly approved direct fast-forward path: a local-only
feature branch, one material commit, a fresh moved-main guard, fast-forward of
clean local `main`, first push and read-back, then a compact two-file pushed-
status correction and second push. No pull request, remote feature branch,
merge commit, force push, tag, GitHub Release, asset, or repository-metadata
action is authorized.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 16. Exact next separately gated live diagnostic

The only next eligible action is a separately approved, repository-write-free,
one-search, privacy-safe Wikidata match-enrichment failure-stage live
diagnostic. It may report only the frozen stage/count result and generic bounded
execution facts. It may not retain or expose raw provider material.

That diagnostic is future and unexecuted. No compatibility correction should be
selected until its sanitized result receives a separate read-only product-
direction decision.

## 17. Explicit non-goals

This slice does not run or authorize a live request, read credentials or `.env`,
inspect private browser/provider state, reconstruct G14.1A.6.4.3 raw material,
generate a report, start G14.1B, modify a public API/schema, modify a provider
request, widen aliases or another allowlist, change matching policy, or create a
pull request, tag, Release, or repository metadata.
