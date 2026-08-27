# Phase 6G-G14.1A.6.4 — Bounded Wikidata Identity Enrichment and Composite Safe Match-Edge Correction

## 1. Classification, approval, and starting authority

Phase 6G-G14.1A.6.4 is an explicitly user-approved bounded runtime correction.
The user first authorized the implementation on the condition that the final
report state that authorization, then confirmed again: `我批准你修复`.
That approval activates the repository's direct fast-forward delivery envelope
for this slice. It does not authorize a live provider rerun, private evidence
access, a model call, a tag, or a GitHub Release.

The slice starts from clean GitHub pushed `main`
`62652bcd7fa04781c65f3a0a860c31bf83401859` (`docs: record Phase
6G-G14.1A.6.2 push status`), tree
`7aaf4526bcb6a7860484c34d907225be8cc59e0b`, with sole parent
`747905a7ca4ac185b4da3145178a1dac7cdec223`. Native fresh fetch,
`FETCH_HEAD`, local `main`, `origin/main`, direct remote `main`, and GitHub
read-back agreed before implementation with a clean worktree.

The predecessor
[G14.1A.6.2 authority](phase_6g_g14_1a_6_2_g14_1a_6_valid_fail_closure_e03_match_edge_diagnostic_decision_and_protocol_freeze.md)
remains the authority for the Valid-Fail closure and frozen diagnostic. The
subsequent repository-write-free G14.1A.6.3 execution established only the
sanitized diagnosis that the intended records were present but lacked a safe
cross-provider edge. It did not itself authorize or implement this correction.

## 2. Problem statement and corrected ownership

The original lightweight Wikidata identity search uses one
`wbsearchentities` request. That response supplies QID, label, and description,
but not structured P31 instance-of, P577 publication date, P5794 IGDB game ID,
or the requested/English term set needed for a safe multilingual edge.

The aggregate projection consequently assigned the following values literally:

```python
aliases=()
first_release_year=None
entity_class=None
external_identifiers=()
```

Those values were truthful for a discovery-only response, but they were not a
reasonable permanent implementation for the provider-neutral matching route.
They hid the difference between “the entity has no value” and “this request did
not retrieve the property,” and left no structured evidence from which to form
the missing safe edge.

This correction keeps standalone Wikidata discovery unchanged and gives only
the aggregate matching route one optional, bounded enrichment stage. The public
aggregate record now identifies whether its values came from
`discovery_only` or `bounded_match_enrichment` projection. It never treats an
unretrieved field as provider evidence.

## 3. Frozen provider and transport boundary

For one provider-neutral match request, the Wikidata identity service may make:

| Stage | Maximum calls | Request bound | Timeout cap | Response cap |
| --- | ---: | --- | ---: | ---: |
| Lightweight search | 1 | Existing maximum five rows | 5 seconds | 131,072 bytes |
| Match enrichment | 1 | One batch of 1–5 unique strict QIDs | 8 seconds | 1,572,864 bytes |

The Wikidata matching-mode overall deadline is 14 seconds and remains inside
the aggregate operation's existing 21-second overall deadline. There is no
retry, repair request, per-entity fan-out, fallback query, linked-label request,
or model call.

The optional enrichment request is one strict `wbgetentities` GET with:

- exact QIDs returned by the current bounded search;
- `props=labels|aliases|claims`;
- requested language plus English, with MediaWiki language fallback;
- `formatversion=2`, `uselang=en`, and `maxlag=5`; and
- the existing fixed Wikidata user agent and transport protections.

The standalone Wikidata identity endpoint continues to use exactly one search
call and does not request enrichment. A search-only injected client remains a
valid standalone client. If matching mode receives such a client, it retains
the discovery candidates and publishes one privacy-safe `identity_partial`
warning.

## 4. Structured projection contract

The enrichment stage reuses the existing strict exact-QID Wikidata game-profile
projector. Only the following bounded values cross into the match record:

| Aggregate field | Structured authority | Projection rule |
| --- | --- | --- |
| `aliases` | requested/English labels, aliases, and P1476 titles | Stable case-insensitive deduplication; maximum 12; the displayed discovery title is omitted from aliases |
| `first_release_year` | P577 publication date | Earliest valid year with precision of at least year, no before/after uncertainty, timezone zero, and range 1970–9999 |
| `entity_class` | P31 instance of | Exact P31 `Q7889` maps only to `video game`; otherwise `null` |
| IGDB external identifier | P5794 IGDB game ID | Exact positive decimal strings only; public source is `IGDB` |
| `game_likeness` | P31 instance of | Exact P31 `Q7889` is `likely_game`; otherwise the existing description classifier remains in force |

`entity_class="video game"` is deliberately not `main/base game`, `remake`,
or any other IGDB category. The correction does not infer “remake” from a title,
description, search hint, or release year. It also rejects `video game` as an
IGDB record class and rejects any enriched Wikidata class other than `video
game` or `null`.

Malformed or absent entity projections are omitted independently. If any
enrichment entity is omitted, or the whole enrichment request is unavailable,
the original discovery candidates remain usable, the affected values stay
empty, and `identity_partial` is emitted without a QID, title, raw response, or
other private value in the warning.

## 5. Safe edge correction

The existing exact shared Wikidata-QID strong edge remains unchanged. This
slice adds one symmetric identifier edge and one composite possible edge:

1. An exact Wikidata P5794 IGDB game ID equal to the current IGDB provider
   record ID forms `exact_shared_igdb_identifier`, a strong-match reason.
2. An exact normalized title-or-alias intersection plus the same exact
   structured release year forms
   `unique_exact_title_or_alias_and_release_year`, a possible-match reason.

Both edge families retain strict graph safety:

- identifier and title edges must resolve to unique one-to-one membership;
- one-to-many and multiple-incompatible-identifier shapes remain ambiguity;
- distinct version, parent, or other relation context remains a hard conflict;
- a `likely_non_game` Wikidata record cannot be grouped as the same game;
- when both records expose a year and the years differ, no title edge exists;
- when one side lacks a year, the pre-existing unique exact-title-or-alias rule
  remains available rather than converting missing data into a false conflict;
- no fuzzy string matching, transliteration, LLM judgment, search-hint match,
  manual forced merge, or title-derived remake inference is introduced.

If the same pair carries both exact QID and exact IGDB-ID evidence, it remains
one strong match with both reason codes. The implementation never publishes two
matches for that pair.

## 6. Public response and UI contract

The aggregate Wikidata provider record adds required provenance field
`projection_mode`, whose values are exactly `discovery_only` and
`bounded_match_enrichment`. Discovery-only records must still keep aliases,
year, entity class, and external identifiers empty. Enriched records may expose
only the bounded values in section 4, and their external identifiers may use
only source `IGDB`.

The React parser enforces the same provider-specific restrictions. The existing
original-record presentation already owned `First release year` and `Entity
class` rows; when enrichment supplies values it now renders the year and
`video game` instead of hiding the rows. No new view, workflow, endpoint, or
selection action is added.

The operation inventory remains exactly 30 FastAPI method/path operations and
30 health capabilities. Direct IGDB and Wikidata identity response schemas,
report schemas, selected-report behavior, report history/regeneration,
WebExtension production, Steam, OpenAI, persistence, authentication, and
deployment are unchanged.

## 7. Deterministic acceptance contract

Offline tests must prove at least:

- standalone Wikidata resolution remains exactly one search call;
- matching mode uses exactly one search plus at most one five-QID batch;
- requested and English terms, precise P577 year, P31 game classification, and
  P5794 IGDB ID project correctly;
- timeout, malformed response, partial entity, and missing optional enrichment
  capability retain discovery candidates and emit `identity_partial`;
- invalid, duplicate, empty, or more-than-five QID batches fail before I/O;
- exact reverse IGDB-ID matching forms a strong edge, while multiple IDs and
  one-to-many graphs remain unresolved;
- a synthetic multilingual 2023 record can match the 2023 candidate, while an
  otherwise identical 2005 candidate is excluded by year;
- a year mismatch does not merge;
- unproven enriched fields, wrong identifier sources, and cross-provider entity
  classes fail schema validation; and
- backend API and frontend parser/presentation publish and render the enriched
  fields without widening unrelated contracts.

All acceptance for this correction is synthetic, fixture-backed, or injected-
fake and offline. Browser, real-Chrome 200%, screenshot, native-download, and
live-provider gates are **OMITTED — NOT PASSED**. No IGDB, Twitch, Wikidata,
Steam, OpenAI, or other provider call is made by this implementation slice.

## 8. Verification result

All repository verification was offline:

- Ruff formatting and lint passed across 200 backend source and test files.
- Strict mypy passed across 200 backend source and test files.
- Full backend pytest passed 2,235/2,235.
- Frontend typecheck passed; canonical default-parallel Vitest passed 53 files
  and 871 tests; the production build transformed 639 modules and completed
  with the existing chunk-size advisory.
- WebExtension typecheck passed; Vitest passed 12 files and 69 tests; production
  and acceptance builds passed.
- `git diff --check` passed.

One initial frontend full-suite run was interrupted without a result after
running concurrently with the backend suite. It is excluded from gate evidence.
The clean, non-competing canonical rerun completed successfully in 586.88
seconds and is the recorded frontend result.

Browser, real-Chrome 200%, screenshot, native-download, and live-provider/model
gates remain **OMITTED — NOT PASSED**. The build's existing chunk-size advisory
is not promoted to a failure and is not represented as newly fixed.

## 9. Status boundary

The correction resolves the diagnosed implementation gap, but it does not
retroactively convert G14.1A.6.3 or G14.1A into a live Pass. A separate,
explicitly authorized live execution would be required to establish that the
actual Resident Evil 4 (2023 remake) provider records expose the expected P31,
P577, P5794, or multilingual term data and form the intended selectable match.

Until that evidence exists:

- G14.1A remains **Valid Fail**;
- its profile/identity Gate-1 portion remains not accepted;
- overall v1.0 Gate 1 remains not accepted; and
- G14.1B remains blocked, not eligible, and not started.

No tag or GitHub Release is part of this slice.
