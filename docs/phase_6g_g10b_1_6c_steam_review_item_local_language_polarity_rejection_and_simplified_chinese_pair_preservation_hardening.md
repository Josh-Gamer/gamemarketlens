# Phase 6G-G10B.1.6C — Steam Review Item-Local Language/Polarity Rejection and Simplified-Chinese Pair Preservation Hardening

## Decision and scope

This approved runtime-hardening slice changes only the disposition of a
structurally valid Steam review item whose type-correct returned `language` or
`voted_up` value does not match the requested stratum. Such an item is omitted
locally. It no longer rejects the complete stratum or atomically discards the
language pair.

Every missing field, wrong type, invalid UTF-8 value, invalid timestamp,
auxiliary-flag defect, receive-bound defect, or timestamp-conversion failure
remains fatal. The closed G10B.1.6B.1 reason/substage mapping and the existing
pair-unavailable public warning remain authoritative for those failures.

This slice changes no provider request, query, header, order, timeout, response
limit, projection threshold, fact-support threshold, prompt, model call, retry,
repair, fallback, operation, capability, public success-data schema, report
schema, history version/layout, regeneration descriptor, lineage scope, Project
Record, dependency, Environment setting, frontend production source, or
WebExtension production source.

## Three-stage item contract

Each received review item follows one shared deterministic pipeline.

### Stage A — complete structural preflight

Before considering the requested stratum identity, the source validates:

1. item object shape and every required field;
2. `language` and `voted_up` types;
3. review-text type and strict UTF-8 encodability;
4. created and updated timestamp types, positivity, and ordering;
5. the three auxiliary Boolean flag types;
6. receive-time scalar and UTF-8 byte bounds; and
7. UTC timestamp conversion.

Any failure rejects the stratum with its existing exact private
response-contract reason. A type-correct mismatch cannot hide a structural
defect because the value gate is reached only after the complete preflight.

### Stage B — exact requested-stratum value gate

After Stage A succeeds, the source compares the item with the requested exact
language and recommendation polarity. A mismatch in either or both values:

- omits the item exactly once;
- increments one private bounded count exactly once; and
- prevents the item from entering normalization, deduplication, eligibility,
  projection, Source Records, model input, facts, claims, or reports.

The count is named
`language_or_polarity_mismatch_omitted_count`. It is process-memory authority
only and is not part of the canonical stratum count dictionary.

### Stage C — unchanged lawful-item projection

Matching items continue through the existing normalization, meaningful-text,
short/overlong/unsafe, deterministic deduplication, stable provider-order,
four-item projection, contiguous locator, auxiliary-count, and timestamp-range
rules. The frozen accounting identities are:

```text
received
= language-or-polarity mismatch omitted
 + short omitted
 + overlong omitted
 + unsafe omitted
 + duplicate omitted
 + eligible

eligible
= projected + segment-bound omitted
```

Every count is an exact non-Boolean integer bounded by the existing receive
maximum. Projected and auxiliary projected counts retain their existing tighter
bounds.

## Pair availability and zero survivors

A stratum that completes structural validation is successful even when all of
its received items are locally omitted and it projects zero items. If both
polarities complete, their language pair remains `collected`; both stratum Source
Records remain present and the normal four-request collection order is unchanged.

If either stratum has a fatal failure, the existing pair-atomic rule discards
both strata. No item-omission warning is published for a discarded stratum; the
response publishes only the pair-unavailable warning owned by the fatal failure.

## Current-response warning contract

One collected stratum with a nonzero private count publishes one generic success
warning with category:

```text
steam_review_item_contract_omission
```

For count `1`, the exact message is:

```text
The {display_language} {polarity} Steam review stratum omitted 1 returned item because its language or recommendation polarity did not match the requested stratum. Only matching items remained eligible for projection.
```

For count greater than `1`, the exact message is:

```text
The {display_language} {polarity} Steam review stratum omitted {count} returned items because their language or recommendation polarity did not match the requested stratum. Only matching items remained eligible for projection.
```

The exact warning order is:

1. English positive item omission;
2. English negative item omission;
3. Simplified Chinese positive item omission;
4. Simplified Chinese negative item omission;
5. English pair unavailable;
6. Simplified Chinese pair unavailable;
7. review-fact trust filtering; and
8. one history cleanup or capture warning last.

The direct and browser-assisted routes call the same source projection and the
same item/source/trust warning composer. The complete prefix is passed once into
the existing single history-capture response helper, so envelope-size validation
includes every warning and no second history save occurs.

## Evidence semantics

When both Simplified-Chinese strata remain collected, their lawful surviving
items retain the existing evidence semantics. A Simplified-Chinese strength or
weakness fact still requires the existing single-language sample and citation
thresholds. A cross-language fact still requires both collected language pairs,
the existing minimum projected samples, and at least two distinct cited items per
language. Fact-local G10B.1.5 trust filtering remains unchanged.

Collection does not guarantee a fact. Zero survivors or insufficient lawful
support produces the existing truthful insufficient-evidence result without a
fabricated claim.

## Serialization, retention, and privacy

The rejected item, its returned values, the mismatch kind, the private count,
and the transient warning category/message are absent from:

- canonical stratum counts and Source Record content;
- public coverage and success-data fields;
- provider/model inputs and prompts;
- structured facts, claims, sections, Markdown, and JSON reports;
- history metadata-v2 and lineage-v2 bundles;
- regeneration descriptors and scope hashes;
- Project Records, telemetry, logs, exception strings, and private projection
  representations.

History stores only the final validated report bundle. Reopening may therefore
show lawful Chinese evidence that survived, but never the transient omission
warning or count. Identical requests with different omission counts retain
byte-identical regeneration descriptors and scope hashes.

## Frontend and browser boundary

The existing generic `ApiWarning` rendering is sufficient. Direct and
browser-assisted successful reports remain completed, retain normal result focus,
and may show a Simplified-Chinese pair card as `Collected`. The frontend does not
parse the warning category or prose into state, makes no extra request, and gains
no new result type. Frontend production TypeScript/CSS and WebExtension production
files remain byte-identical.

## Offline acceptance evidence

Synthetic tests cover every language/polarity and mismatch kind, a double
mismatch counted once, first/middle/last/multiple positions, stable survivor
order and locators, every neighboring structural-fatal class, exact count
accounting, maximum receive-bound zero-survivor collection, pair-atomic warning
suppression, exact singular/plural warning text and order, six-source Chinese and
cross-language publication, trust filtering, direct/browser parity, history
non-retention, descriptor/scope stability, G10B.1.6A/B.1 preservation, and the
unchanged generic frontend success path.

No live Steam, IGDB, OpenAI, browser-provider, credential, `.env`, or private
artifact access is authorized or used by this contract.

Final material-tree verification passed 197 focused source/response-contract
unit tests and 44 focused direct/browser API tests; Ruff format/lint over 202
files; strict mypy over 194 source files; clean and seven-variable-hostile full
offline pytest at 2,161/2,161 each; and clean/hostile canonical CLI verification
at seven paths, eight outputs, zero provider calls, with the outbound guard
active. Frontend verification passed typecheck, 58 focused generic-warning owner
tests, one canonical default-parallel 52-file/862-test Vitest run, and the
636-module production build with the existing single chunk-size advisory.
Programmatic Rollup inspection retained 398 unique modules, 326 eager modules,
12 dynamic edges, the 611,398-byte eager entry, and zero secondary-owner leakage.
WebExtension verification passed typecheck, 12-file/69-test Vitest, and the
13-module production and 15-module acceptance builds.

One pre-command CLI attempt was excluded because its output child name did not
satisfy the verifier's GUID rule; no CLI path ran. One first canonical frontend
run was excluded after two unchanged `App` lazy-owner timing failures; the owner
file then passed 17/17 in one diagnostic run and a fresh unchanged canonical
suite passed 862/862. No retry mechanism, worker override, timeout change, skip,
assertion weakening, or configuration change was introduced.

Browser, real-Chrome 200%, native picker/Save As, and live-provider gates were
omitted—not passed. The affected frontend behavior is already covered by the
unchanged generic success-warning renderer and focused completed-state/focus tests;
this slice changes no browser-owned production code.

## Delivery boundary

Delivery uses the approved direct fast-forward path: one local feature branch,
one material commit, fast-forward integration into `main`, first `main` push,
then a compact status-only correction limited to `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`, followed by a second `main` push and fresh
authority reconciliation. This slice creates no pull request, remote feature
branch, tag, GitHub Release, or repository-metadata change.
