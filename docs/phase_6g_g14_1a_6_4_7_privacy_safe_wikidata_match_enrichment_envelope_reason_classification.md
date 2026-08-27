# Phase 6G-G14.1A.6.4.7 — Privacy-Safe Wikidata Match-Enrichment Envelope Reason Classification

## 1. Classification, approval, and starting authority

Phase 6G-G14.1A.6.4.7 is an explicitly user-approved backend-only bounded
diagnostic-observability hardening and offline hostile-compatibility slice. The
user approved the exact named slice with `批准 Phase
6G-G14.1A.6.4.7 — Privacy-Safe Wikidata Match-Enrichment Envelope Reason
Classification`.

The slice starts from clean GitHub pushed `main`
`d12bc0913ab786c9b65dfe639db89ee7f7274ac6` (`docs: record Phase
6G-G14.1A.6.4.6 push status`), tree
`18539baf3a23558fd643fd25ce6444fc28dcabbe`, with sole parent
`80374ae74a703af9952bb61a75e417dfa88b0d77`. Local `main`, `origin/main`,
native fresh-fetch and direct-remote `main`, and GitHub connector read-back
agreed at ahead/behind `0/0`; the tracked tree and index were clean.

The slice preserves the bounded identity and enrichment behavior established by
[G14.1A.6.4](phase_6g_g14_1a_6_4_bounded_wikidata_identity_enrichment_and_composite_safe_match_edge_correction.md),
the per-entity projection classification in
[G14.1A.6.4.4](phase_6g_g14_1a_6_4_4_wikidata_match_enrichment_projection_failure_stage_classification_and_hostile_compatibility_coverage.md),
and the service-stage classification in
[G14.1A.6.4.6](phase_6g_g14_1a_6_4_6_privacy_safe_wikidata_search_and_match_enrichment_service_failure_stage_classification.md).
It authorizes no live provider request, credential or `.env` access, private
artifact read, compatibility correction, public schema, frontend, report,
browser, model, Steam, or WebExtension work.

## 2. Sanitized diagnostic motivation and closure boundary

A separately authorized repository-external, privacy-safe post-G14.1A.6.4.6
diagnostic made exactly one aggregate search. Wikidata search and match
enrichment, IGDB lookup, and the existing token lifecycle all completed their
bounded transports without retry, repair, or fallback. Wikidata retained five
discovery candidates but produced zero enrichments and zero per-entity
projection-failure counts. Its private service failure was exactly
`match_enrichment_envelope + identity_response_invalid`; count reconciliation
failed and the terminal remained **Diagnostic Inconclusive**.

The frozen diagnostic protocol SHA-256 was
`04bab279a7f39b4c14f2f5cd28d3db4a6fb30a4584c0f20ee20c4ecd2de26381`; its
execution-manifest SHA-256 was
`1249915f0d7fb395e025d0418774397043f1bf60cb7c11549ac70ae9852c1399`.
No raw provider payload, identifier, QID, key name, title, alias, description,
property value, URL, credential, exception text, or absolute artifact path is
retained or reconstructed here.

Current code proved that the stop occurred after a successful bounded JSON
mapping and before per-entity projection, but one stage still represented four
distinct envelope conditions. The retained evidence could not distinguish
them. This slice closes only that diagnostic observability gap; it does not
infer the destroyed response shape or select a compatibility change.

## 3. Closed content-free reason vocabulary

`match_enrichment_envelope` now owns this stable order:

```text
unexpected_top_level_member
entities_missing
entities_wrong_type
unrequested_entity_member
```

The reasons mean only:

| Fixed reason | Exact condition |
| --- | --- |
| `unexpected_top_level_member` | At least one top-level member is outside the existing `entities` / `success` allowlist |
| `entities_missing` | The top-level `entities` member is absent |
| `entities_wrong_type` | `entities` is present but is not an exact JSON object mapping |
| `unrequested_entity_member` | At least one `entities` member is outside the bounded requested-QID set |

The fixed reason contains no actual key, QID, count, value, payload fragment,
request value, endpoint, URL, path, header, exception text, or timing. Branch
precedence is the table order. A response with an unexpected top-level member is
classified there even if another envelope defect also exists; no multi-reason
record or content-bearing detail is created.

## 4. Valid envelope and projection separation

The pre-existing valid envelope remains an exact JSON mapping whose top-level
members are a subset of `entities` and `success`, with `entities` present as an
exact mapping and every returned entity key inside the requested set. A normal
`entities + success` response is explicitly covered.

An empty `entities` mapping is still a valid request-level envelope. Each absent
requested entity continues through the G14.1A.6.4.4 per-entity
`entity_missing + omitted_entity_count` path. Missing requested entities are
therefore not mislabeled as an envelope service failure. A non-mapping JSON root
continues to fail earlier at `match_enrichment_response`; transport, response,
and per-entity projection ownership remain unchanged.

## 5. Private propagation and validation

`WikidataIdentityServiceError` privately carries optional `envelope_reason`
beside its existing optional `failure_stage`. Both fields remain excluded from
the exception representation. The constructor requires the reason exactly when
the stage is `match_enrichment_envelope`, rejects a reason on every other stage,
and rejects any value outside the closed vocabulary.

Fail-soft `WikidataMatchEnrichmentServiceFailure` now contains exactly:

```text
stage
error_category
envelope_reason
```

It applies the same stage/reason invariant. The enrichment catch copies only the
validated fixed reason. It never copies provider material or exception text.
Non-envelope failures retain `envelope_reason=None`; successful and per-entity-
partial enrichment retain no service-failure record.

## 6. Public boundary and runtime invariants

The aggregate service continues to consume only Wikidata data, warnings, and
successful match enrichments. It does not consume or serialize the private
service-failure record, envelope reason, or projection-failure counts. Exact API
key and forbidden-string coverage proves the new field and every fixed reason
remain absent from aggregate JSON.

The slice changes no endpoint, public schema, operation, health capability,
provider status, warning, log, request action, parameter, property list,
language fallback, `uselang`, `formatversion`, `maxlag`, timeout, response cap,
user agent, concurrency, call budget, retry, repair, fallback, ordering,
grouping, selection, eligibility, report, export, persistence, retention,
frontend, or WebExtension behavior. Inventory remains exactly 30 FastAPI
method/path operations and 30 health capabilities.

## 7. Offline hostile coverage

Owning tests prove:

| Fixture | Expected private outcome |
| --- | --- |
| Documented `entities + success` mapping | Successful enrichment; no service failure |
| Non-mapping JSON root | `match_enrichment_response`; no envelope reason |
| Private unexpected top-level key/value | `unexpected_top_level_member` only; content absent from the record |
| Missing `entities` | `entities_missing` |
| List-valued `entities` containing private text | `entities_wrong_type`; content absent from the record |
| Unrequested private entity member | `unrequested_entity_member`; actual key/value absent from the record |
| Empty `entities` mapping | Existing per-entity `entity_missing` count; no service failure |
| Envelope stage without a reason | Constructor rejection |
| Reason on a non-envelope stage | Constructor rejection |
| Unknown private reason string | Constructor rejection |
| Aggregate API with a populated private reason | Exact public shape unchanged; field and reason absent |

The focused identity, aggregate, and aggregate-API suite passes 108/108. Focused
Ruff format/lint and strict mypy pass for the three owning files. All fixtures
are synthetic and offline; zero live or credential calls occur.

## 8. Verification contract

Before material delivery, the required offline gates are:

- repository-wide Ruff format and lint;
- repository-wide strict mypy;
- canonical full pytest with no skip, xfail, retry, worker reduction, timeout
  increase, or disabled parallelism;
- an exact seven-variable hostile full pytest run proving environment isolation;
- targeted public-boundary, inventory, Markdown, encoding/newline, privacy,
  diff, and repository-integrity checks.

The material candidate passes repository-wide Ruff format over 208 files and
lint, strict mypy over 206 source/test/tool files, and both clean and exact
seven-variable-hostile full pytest at 2,292/2,292. The hostile values are fixed
synthetic process-only values; no prior value is read, and the disposable
process clears them. Exact six-path scope, aggregate/API public-boundary and
30/30 inventory assertions, UTF-8 without BOM, LF/final-LF, Markdown fences and
relative links, private/secret-pattern scan, `git diff --check`, and repository
integrity also pass.

Frontend and WebExtension gates are omitted—not passed—because their production
contracts do not change. Live provider/model, browser/real-Chrome,
native-download, Steam, and post-hardening live acceptance are omitted—not
passed.

## 9. Gate state and next action

This hardening does not reinterpret any prior live result:

```text
Phase 6G-G14.1A.6.4.5: Diagnostic Inconclusive observations only
Phase 6G-G14.1A.6.4.6: Closed
Phase 6G-G14.1A.6.4.7: Closed after verified delivery
G14.1A: Valid Fail
Profile/Identity Gate 1: Not accepted
Overall Gate 1: Not accepted
G14.1B: Blocked, not eligible, not started
```

After verified delivery, the next eligible action is a separately approved,
repository-write-free, one-search diagnostic with a newly frozen protocol,
manifest, attempt ID, and call budget. It should first retain only the fixed
stage, category, `envelope_reason`, and existing aggregate counts. This slice
does not authorize that execution or any compatibility repair.

## 10. Delivery classification and explicit non-goals

Delivery uses the default direct fast-forward path: local feature branch,
verified material commit, fresh moved-main guard, fast-forward of local `main`,
push of `main`, compact pushed-status correction, and second push. No pull
request, remote feature branch, merge commit, force push, tag, GitHub Release,
asset, or repository-metadata action is part of the slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

This slice does not inspect a private artifact, relax redaction, run a live
request, access `.env` or credentials, accept arbitrary unknown response members,
change the provider request, add retry/backoff, implement a compatibility fix,
reselect Gate 1, or start G14.1B.
