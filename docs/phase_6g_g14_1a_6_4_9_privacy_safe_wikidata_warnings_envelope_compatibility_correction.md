# Phase 6G-G14.1A.6.4.9 — Privacy-Safe Wikidata Warnings Envelope Compatibility Correction

## 1. Approval, classification, and starting authority

Phase 6G-G14.1A.6.4.9 is an explicitly user-approved backend-only runtime
compatibility correction. It starts from clean GitHub pushed `main`
`21de3d1f76782c6a3b524c444d51e6ed5e50b139` (`docs: record Phase
6G-G14.1A.6.4.7 push status`), tree
`54fa51d195a041bf1cc2f0c06ca394aa44fb344e`, with sole parent
`0f5b72f388dc8a859ac892f9e8ed459d69d28c22`. Local `main`,
`origin/main`, native fresh-fetch and direct-remote `main`, and GitHub
connector read-back agreed at ahead/behind `0/0`; both the approved worktree
and the registered `main` worktree were clean.

The approved scope is one exact compatibility change in the existing Wikidata
match-enrichment response projection, its offline hostile regression coverage,
and affected architecture and authority documentation. It adds no endpoint,
request, provider, source, report, schema, persistence, retry, repair, fallback,
frontend, browser, model, Steam, or WebExtension behavior.

## 2. G14.1A.6.4.8 diagnostic evidence

The separately approved repository-write-free
`Phase 6G-G14.1A.6.4.8 — Single-Search Wikidata Envelope-Reason Live
Diagnostic` executed one frozen aggregate search and exactly six bounded
provider/token-lifecycle calls, with no retry. Its protocol SHA-256 was
`2ec6579595a866e8a23c0afc061903999980d502ca7565b9fec364a714d1ce27`;
its execution-manifest SHA-256 was
`32d71500b4ba96b70b180ebade1856ddc7d9e6e6cb80acab1ff1ea577fd2243b`.

The fixed private classification was:

```text
match_enrichment_envelope
identity_response_invalid
unexpected_top_level_member
```

Under the user's temporary minimum non-redaction authority, the diagnostic
retained only the exact unexpected top-level member name `warnings`. It
retained no member value, raw response, credential, token, header, request body,
provider-native identifier, title, alias, description, URL, exception, or
machine-specific path. Repository-external evidence reconciled one consumed
aggregate attempt and six completed calls; transient scripts and the transient
root were destroyed.

## 3. Official upstream contract

The official MediaWiki Action API
[Errors and warnings](https://www.mediawiki.org/wiki/API:Errors_and_warnings)
documentation defines `warnings` as top-level non-fatal response metadata.
For the current legacy warning format with `formatversion=2`, the member is a
module-grouped object whose inner message member is named `warnings`.

The live shape is therefore a documented provider response member rather than
an arbitrary unknown extension. The correction remains exact to that one member
name and does not create an open-ended metadata policy.

## 4. Runtime correction

The match-enrichment projection now permits only this bounded top-level set:

```text
entities
success
warnings
```

The projection does not index, inspect, copy, interpret, validate, publish, log,
or persist the `warnings` value. It uses only the member name to recognize
official Action API metadata and otherwise proceeds through the existing
`entities` path. The parsed response remains request-scoped and is released
after the service call.

All existing fail-closed boundaries remain:

- `entities` is required;
- `entities` must be an exact mapping;
- every returned entity member must belong to the bounded requested-QID set;
- every top-level member other than `entities`, `success`, or `warnings`
  still produces `unexpected_top_level_member`;
- missing, wrong-type, and unrequested-entity envelopes retain their existing
  fixed reasons and precedence;
- non-mapping JSON roots still fail earlier at
  `match_enrichment_response`.

No new failure reason, public warning, or response field is added.

## 5. Privacy and public boundary

A valid `entities + success + warnings` response may now produce lawful match
enrichments with no match-enrichment service-failure record. The provider
`warnings` value is not converted into a
`WikidataIdentityServiceWarning`, aggregate warning, API warning, log,
report field, history field, diagnostic record, or persistence object.

The private G14.1A.6.4.7 service-stage and envelope-reason records remain
unchanged. An official `warnings` member combined with any other unknown
top-level member still fails as `unexpected_top_level_member`, and neither
the official warning value nor the unknown key/value enters the safe diagnostic
representation.

FastAPI schemas, public response keys, provider statuses, matching, ordering,
grouping, selection, report eligibility, reports, exports, history, lineage,
health, logs, frontend, and WebExtension contracts remain unchanged. Inventory
remains exactly 30 FastAPI method/path operations and 30 health capabilities.

## 6. Offline regression contract

Owning synthetic tests prove:

| Fixture | Required outcome |
| --- | --- |
| Valid `entities + success + warnings` | One lawful enrichment; no service failure or public warning |
| Private value nested below `warnings` | Value absent from the returned service representation |
| `warnings` plus another unknown top-level member | Existing `unexpected_top_level_member` failure |
| Missing `entities` | Existing `entities_missing` failure |
| Wrong-type `entities` | Existing `entities_wrong_type` failure |
| Unrequested entity member | Existing `unrequested_entity_member` failure |

All tests remain offline under collection-early credential and network
isolation. This implementation slice performs no live provider/model request
and reads no credential value.

## 7. Verification and gate state

Required material verification consists of repository-wide Ruff format and
lint, repository-wide strict mypy over `src tests`, focused identity/
aggregate/API tests, clean and exact seven-variable-hostile full pytest,
Markdown and relative-link validation, exact 30/30 inventory checks, UTF-8
without BOM and LF/final-LF checks, privacy/static checks, complete diff review,
`git diff --check`, and repository-integrity verification.

The material candidate passes the four-file owning identity/aggregate/API suite
at 114/114, repository-wide Ruff format over 208 files and lint, strict mypy
over 200 `src tests` source files, and clean plus exact seven-variable-hostile
full pytest at 2,293/2,293 each. The hostile values are fixed synthetic
process-only values; no prior value is read, and the disposable process clears
them.

Frontend and WebExtension runtime gates are omitted—not passed—because their
production and public contracts do not change. Browser/real-Chrome,
native-download, Steam, live-provider/model, and post-correction live acceptance
are omitted—not passed.

This correction does not itself accept a live product gate:

```text
Phase 6G-G14.1A.6.4.8: Diagnostic Complete
Phase 6G-G14.1A.6.4.9: Closed after verified delivery
G14.1A: Valid Fail pending separately approved post-correction live acceptance
Profile/Identity Gate 1: Not accepted
Overall Gate 1: Not accepted
G14.1B: Blocked, not eligible, not started
```

The next eligible provider action is a separately approved, repository-write-
free, one-search post-correction acceptance attempt with a new frozen protocol,
manifest, attempt ID, and call budget. This slice does not authorize that live
execution or reinterpret its result in advance.

## 8. Delivery

Delivery uses the default direct fast-forward path: local feature branch,
verified material commit, fresh moved-main guard, fast-forward of local
`main`, push of `main`, compact pushed-status correction, and second push.
No pull request, remote feature branch, merge commit, force push, tag, GitHub
Release, asset, or repository-metadata action is part of the slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
