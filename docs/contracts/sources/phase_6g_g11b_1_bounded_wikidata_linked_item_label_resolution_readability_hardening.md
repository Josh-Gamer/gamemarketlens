# Phase 6G-G11B.1 — Bounded Wikidata Linked-Item Label Resolution and Readability Hardening

## Classification, baseline, and authority

Current applicability: the [response-bound amendment](../../project/wikidata-profile-response-bound.md)
supersedes only the primary response ceiling. Linked-label bounds, call counts
and identity/projection checks remain.

This is a `backend/report-source bounded runtime hardening / G11B linked-item
readability correction / G11C prerequisite / zero new primary user story / no API
operation or public schema change` slice.

Implementation started from pushed `main`
`a316b4da1f364c4f878515724ec0d4f944077805` (`docs: record Phase 6G-G11B push
status`), tree `87224c04069416c4fa90792192c5f0378cb4381b`, with sole parent
`762eede8169b9759c852b38533b40f394658dc1d`. G11B remains the authority for the
exact-QID Wikidata-only report user story. This contract changes only the
same-source readability stage and its deterministic presentation. G11C remains
unimplemented and separately gated.

## Official-documentation review

On 2026-08-11, before production editing, the following current official
Wikimedia, Wikidata, and MediaWiki documentation was reviewed read-only:

- [Wikibase API](https://www.mediawiki.org/wiki/Wikibase/API) and the
  source-generated `wbgetentities` module help linked from the Action API;
- [Wikidata data access](https://www.wikidata.org/wiki/Wikidata:Data_access);
- [Presenting Wikidata knowledge](https://www.mediawiki.org/wiki/API:Presenting_Wikidata_knowledge);
- [API etiquette](https://www.mediawiki.org/wiki/API:Etiquette);
- [maxlag](https://www.mediawiki.org/wiki/Manual:Maxlag_parameter);
- [Wikimedia User-Agent policy](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy/en);
- [Wikimedia API usage guidelines](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines/en); and
- the official Action API and newer REST/GraphQL comparison material linked from
  Wikidata data-access guidance.

The review confirmed that `wbgetentities` accepts grouped pipe-separated IDs;
ordinary small-group access documents up to 50 entities, so the frozen 32-ID
ceiling fits one request; `props=labels`, `languages`, and
`languagefallback=1` remain supported; returned fallback terms retain an actual
language that must be checked; and descriptive User-Agent, gzip, serial requests,
and `maxlag=5` remain appropriate. The documentation also describes newer API
families and notes that Action API may not be the fastest current-state access
path. That is a transport-choice caveat, not a deprecation or conflict with this
one-batch correction. No live entity, search, SPARQL, GraphQL, REST, provider, or
other data request occurred during the review.

## Unchanged primary exact-QID stage

The G11B primary request remains byte- and parameter-order compatible:

```text
action=wbgetentities
format=json
formatversion=2
ids=<exact selected QID>
props=labels|descriptions|aliases|claims
languages=<requested>|en
languagefallback=1
uselang=en
maxlag=5
```

When the requested language is `en`, `languages=en`. Endpoint, headers,
credential-free behavior, empty cookies, `trust_env=False`, disabled redirects,
8-second stage timeout, 10-second primary bound, 524,288-byte decompressed cap,
hard-error mapping, title binding, allowlist, rank behavior, and statement bounds
are unchanged. A primary failure remains a complete source/report failure.

## Stable linked-QID collection and sole batch

After strict primary projection, deterministic Python visits only these existing
item fields in this exact family order:

```text
P31  instance_of
P178 developers
P123 publishers
P400 platforms
P136 genres
P179 series
P404 game_modes
```

Best-rank source order and repeated projected values remain unchanged. A separate
request tuple deduplicates exact QIDs by first occurrence only. Zero QIDs means
zero label request and no manufactured label-stage limitation. At most the first
32 stable unique QIDs enter one labels-only GET; later item values retain exact
QIDs and entity URLs and receive a count-only request-bound limitation. There is
no pagination, fan-out, second batch, fallback request, retry, or recursive
expansion.

The sole optional request has this exact ordered parameter tuple:

```text
action=wbgetentities
format=json
formatversion=2
ids=<QID1|QID2|...|QIDn>
props=labels
languages=<requested>|en
languagefallback=1
uselang=en
maxlag=5
```

For requested English, `languages=en`. It accepts 1–32 validated unique QIDs in
stable order and uses the existing endpoint and descriptive User-Agent,
`Accept: application/json`, gzip, no auth, empty cookies, `trust_env=False`, and
disabled redirects. The label-stage timeout is 5 seconds, its declared and
streamed decompressed cap is 262,144 bytes, and the composite source lifecycle is
bounded to 16 seconds. Cancellation propagates and releases the existing active
guard.

## Strict optional response and language selection

The complete optional response is validated for JSON MIME, declared and streamed
length, strict UTF-8, object root, safe MediaWiki error shape, requested membership,
exact item/QID identity, bounded term maps, bounded safe text, and the absence of
HTML, unsafe control text, unrequested entities, redirects, or substitutions.
Response object order never becomes ordering authority; results are reconstructed
by the request tuple.

For each requested item, deterministic selection is:

1. a term whose actual language exactly matches the requested language;
2. otherwise a term whose actual language is exactly English; or
3. otherwise no label and the exact QID-only fallback.

An English fallback under the requested key is accepted only when the term's
declared language is `en`. Arbitrary third languages, translation,
transliteration, model-generated names, descriptions, aliases, and inferred names
are rejected. Every item retains exact `qid` and `entity_url`; `label` and
`label_language` are explicit nullable private keys.

Missing, deleted, unlabelled, or safely absent requested items remain unresolved.
Malformed data anywhere rejects the complete optional response. Timeout,
transport failure, 429, maxlag, Retry-After, non-200, invalid MIME/UTF-8/JSON,
byte overflow, wrong or extra identity, and other label-stage failures retain the
validated QID-only primary projection, emit one sanitized count-only
`linked_item_labels_unavailable` event, make no retry, and do not change HTTP 200
eligibility for the otherwise valid report.

## One canonical source projection

`WikidataItemValue` is a private immutable item with exact `qid`, `entity_url`,
nullable `label`, and nullable actual `label_language`. The final
`WikidataGameProfileProjectionV1` remains one source-local exact-QID projection.
It contains the primary fields, optionally resolved labels, and typed limitation
events. The one Source Record remains:

```text
source_family = identity_official_metadata
source_type = wikidata_game_profile
provider_source_id = <exact selected QID>
```

The label batch creates no second Source Record, source family, triangulation,
provider fallback, or canonical URL. CC0 and community-maintained attribution
remain unchanged and do not imply an official developer or publisher statement.

The source digest and `safe_excerpt` derive from the exact final canonical
composite text used by deterministic facts, including retained labels, their
actual languages, and typed limitations. One UTC `retrieved_at` records completion
of the composite acquisition, including soft fallback. Primary and label response
bytes are request-scoped and discarded after projection.

Existing generic material limits and the 32,000-byte Wikidata canonical-source
limit are not widened. If optional labels would cross a current content bound,
the implementation retains the stable requested-QID prefix of whole safe labels,
degrades later labels to exact QID-only values, and emits one count-only
`linked_item_labels_content_bound` event. It never silently truncates a label.

## Deterministic facts and evidence

Resolved items render as:

```text
Wikidata references item "Synthetic Studio" (Q100)
```

Unresolved items render as:

```text
Wikidata references item Q100
```

QIDs always remain visible; entity URLs, labels, and actual languages remain
locator-resolvable in the one source's evidence projection. Repeated property
values and property/source order remain intact. Conditional count-based fact
limitations appear only where relevant, and typed request/unavailable/content
limits are surfaced by the deterministic projection-limitation fact. The old
unconditional “labels were not resolved” text is removed.

The source-scope fact now states one exact-QID entity plus at most one same-source
label batch, with no second provider, SPARQL, recursion, provider fallback, or
linked claims/descriptions/aliases acquisition. Existing fact types, owners,
budgets, section allocation, source references, and classification remain fixed.
A label creates no fact, inference, corroboration, or provider-agreement claim.

## Model, API, schema, and retention boundaries

Linked labels, QIDs, item objects, primary/label projection JSON, claims,
qualifiers, references, raw responses, and label-stage limitation details do not
enter OpenAI. The selected extractor still receives only the bounded description
under preset `selected_wikidata_profile_v1` and prompt
`openai-research-selected-wikidata-profile-fact-extractor-v1`. A successful run
still makes exactly one extraction call and one primary-fact-ID selection call;
both use `store=False`, no tools, no web, no retry, no repair, and no fallback
model. There is no selector call after extraction failure and no model call after
identity mismatch.

The six-field request, `POST /api/research-reports/wikidata-game-profile`,
`research_report_wikidata_game_profile_run`, public `automatic_research_report_v1`,
`general_game_report_v1`, analysis schema `3c.3`, response envelope, cache policy,
one-Source-Record result, and two-call provider metadata remain unchanged. The
inventory remains exactly 22 method/path operations and 21 health capabilities.
There is no public label field, operation, capability, persistence, history,
Project Record, browser storage, archive, or raw-source publication.

## Synthetic verification and browser acceptance

The frozen offline matrix covers stable collection and deduplication, zero/one/
32/overflow IDs, reversed response order, requested/English/QID fallback, actual
term language, safe-text bounds, each soft transport/payload outcome, strict
primary failures, deterministic digest/locator/fact rendering, stable label-prefix
content fallback, cancellation, two-call model isolation, API/route/schema/source
invariants, response size, and G1/G2/G4/G9B/G9B.2/G10B/G11A/WebExtension
compatibility.

Browser acceptance uses only injected fake dependencies for all-resolved,
partial, label-stage-unavailable, and primary-failure scenarios in Chrome, with
success/failure continuity smoke in Edge, deterministic 320/390/640 CSS-pixel
reflow, downloads, evidence focus/return, console and loopback network ledgers,
and a separately proven real-Chrome 200% gate. No live-provider acceptance is
authorized or claimed.

## Delivery record and explicit non-goals

The approved delivery path is local-only feature branch → material commit →
fast-forward-only merge to `main` → first `main` push → compact status correction
limited to `PROJECT_HANDOFF.md` and milestone history → second `main` push. Exact
material/status SHAs and verification counts are recorded in those status
surfaces after delivery. No remote feature branch, PR, merge commit, tag, GitHub
Release, or Release metadata is part of this slice.

G11B.1 adds no G11C combined report, second provider, source scoring, truth/
quality/freshness claim, property family, primary-route cutover, identity search
change, SPARQL, GraphQL, REST migration, recursive expansion, model-memory naming,
agent assistance, frontend production redesign, dependency, lockfile, Environment,
WebExtension production change, live request, credential access, persistence, or
history.

## G11D current-runtime follow-through

[G11D](phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
later dispatches the unchanged G11B/G11B.1 report from the ordinary route for a
Wikidata-only selected identity and through G11C for combined selection. This
hardening still adds no operation, provider family, public schema, persistence,
history, or Steam eligibility.
