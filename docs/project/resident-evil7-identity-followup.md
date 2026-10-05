# Resident Evil 7 base/edition identity follow-up

Role: bounded implementation and verification record, October5,2026 UTC.
This closes a reproduced residual under backlog items3/23; it does not undo
the accepted item3 edition/price implementation or add another numbered task.
The user explicitly ordered this repair before the final all30-item handoff.

## Reproduction and cause

On pushed main0faddf8cfd561e6b51e834471958102ee28dca88, a hosted
`resident evil 7` search returned three Wikidata and five IGDB records.
IGDB19562 (base),41626 (Deluxe) and Wikidata Q24577667 were unselectable,
while Collector's/Steelbook/Cloud records remained separate selectable results.
No report, translation or model call was made; inventory stayed3.

The public [Wikidata record](https://www.wikidata.org/wiki/Q24577667) lists
three statement-local P5794/P9043 slug/number pairs: base19562, Deluxe41626
and Gold57692. The existing complete, injective-pair resolver rejected the
colon in its English label `Resident Evil 7: Biohazard`. Aggregation then treated
all three IDs as unresolved fan-out. Separately, the Wikidata-to-many-IGDB
branch reused wording for the opposite IGDB-to-many-Wikidata direction.

## Correction and preserved boundaries

- The source-pair selector now accepts colon subtitle separators alongside
  spaces/hyphens. It retains every word, number and version suffix, and can
  select only an ID/URL already present in a complete, injective statement map.
  It neither invents provider URLs nor infers edition/base relationships.
- When the base IGDB record is present, its exact URL, type and relation context
  still must pass before combining it with Wikidata. Deluxe remains an
  independent provider record. All original Wikidata IDs remain inspectable.
- A Wikidata-only search may select this source-derived candidate for the
  existing fresh exact-ID preparation. It remains single-source, with report
  readiness pending; missing IGDB records are never fabricated as search results.
  Preparation rechecks URL/type/reverse IDs and preserves source permissions.
- Reverse fan-out has a distinct reason code and correct English/Simplified/
  Traditional text. Existing opposite-direction wording remains available for
  real IGDB-to-multiple-Wikidata conflicts and older responses.

No new provider calls, budgets, database/schema/role changes, identity guesses,
model calls or source/custody permission changes. There is no RE7-specific
runtime title table or edition suffix stripping. Existing saved reports and
edition pricing behavior are unchanged.

## Verification ownership and retained failures

Local Windows feedback owns exact Setup/interpreter authority, Ruff, focused
strict typing,115 focused backend regressions and three UI text-direction cases.
The added25 backend cases cover all three languages, source order, missing base
search records, distinct Deluxe IDs, colon variants, wrong numbers/version
suffixes/symbols, and positive/negative IGDB- and Wikidata-origin preparation.
Existing tests retain incomplete mappings, unknown qualifiers, wrong URLs/types/
reverse IDs, true identifier ambiguity and saved report round trips.

The first Python metadata probe used the wrong distribution name; the checked-in
pyproject name corrected that probe and exact editable authority passed without
dependency repair. Initial typing exposed test-only indirect imports and a
missing focused integration-module search path; direct imports and the explicit
test path corrected them. Initial Ruff formatting feedback was corrected by
literal edits. The first frontend fixture passed children instead of the required
UiText text prop; typing and all three tests failed, then passed after the fixture
correction, without changing production rendering or weakening assertions.
Early pytest/mypy feedback used default temp/cache locations and is not the
canonical acceptance receipt; the final run uses fresh validated external
pytest and mypy children. Artifacts are retained, not reported deleted.

Complete backend, dual-platform typing, CLI and applicable frontend/extension
tests/builds belong to actual material CI, not duplicate local runs.
This changes identity handling and text only: no React layout, typography,
breakpoint, modal or navigation changes. No new real200% or PDF acceptance is
claimed or triggered. Hosted search/selection/preparation still requires
post-deployment verification. Exact delivery, CI and online receipts are owned
by the current handoff and short ledger correction.

## First delivery and native-language residual

Material2446e352c8c51e90dd2130498db9e8e61a62122e passed full
CI37331214812/job111834493085:11534 backend/two existing skips,
814-file Linux/win32 typing,1048-file formatting, Ruff and guarded CLI;
103 frontend files/1235 tests and15 extension files/162 tests plus builds.
Exact Render dep-db1s498473hc739g097g was observed Live at15:30 UTC October5.
English search retained eight records in seven distinct matches. Base19562
prepared at15:32:27Z with all six streams and no exclusions. Deluxe41626
prepared at15:33:27Z with IGDB, Steam Store/Reviews and ITAD; OpenCritic
was no_data, not identity_conflict. Its edition/base pricing distinction
remained explicit. Chinese name search also returned the strong base pair.
Inventory stayed3; no report or model call occurred. The Deluxe screenshot
is JPEG SHA256 c42a08d5c7111ce5caa8c5d0c573a297332a9137b93cdbd3db2e71548c51340e.

The separate exact-QID Chinese entry still returned409 at15:35:36Z,
diagnostic8d53c925-253f-49e1-870f-88ce59564d54, identity_conflict.
This prevents treating the first deployment as complete native-entry acceptance.
A bounded public labels-only diagnostic confirmed that wbgetentities rejects
mixed-case zh-CN and zh-Hans as unrecognized language parameters and returns
English-only terms. Lowercase zh-cn/zh-hans returns 生化危机7;
zh-tw/zh-hant returns 惡靈古堡7：生化危機 for the same Q24577667.
Search already lowercased its language, but enrichment/native preparation did not.

The shared enrichment transport now lowercases only the outbound provider
language key. BCP47 UI/report locales, selected titles, IDs, finite language
maps, response caps, permits and request counts stay unchanged.
The same client serves ordinary/private discovery and exact native preparation.
The added provider-shaped regression runs the real transport parameter builder
and complete neutral preparation, verifying English/Simplified/Traditional
success, locale/title preservation through scope serialization, and unrelated
title rejection. Two script-code transport cases cover zh-Hans/zh-Hant.
Local107 focused tests pass; two-file strict typing and Ruff pass. Initial
red feedback also found a test-only selected_title/title field typo; that and
one long line were corrected. A wrong relative marker-listing path was corrected;
the schema2 Setup marker and exact editable authority were confirmed.
The follow-up was subsequently delivered as
3f4e302ae3af3599f26d31f083ceb694cc33c670. CI37336295371/job111851812209
passed11542 backend/two existing skips,814-file Linux/win32 typing,1048-file
formatting, Ruff and guarded CLI. Unchanged frontend/extension were scope-skipped.
Exact Render dep-db1sj85ckfvc73e5gab0 reached Live16:02:19Z October5.
Q24577667 native preparation returned200 with all six streams/no exclusions:
CN 生化危机7 at16:04:15Z revision128, TW 惡靈古堡7：生化危機
at16:05:48Z revision129. Both reported report_generated=false; presentation
and images returned200, the preparation heading was focused and Generate enabled.
Inventory stayed3; interface/report language restored to Simplified.
The earlier409 remains a failure with a subsequently proven cause.
Final status is also included in the [all30-item handoff](phase6g-r4-r6-handoff-zh.md).
