# Unified English, Simplified and Traditional game search

Role: implementation evidence and narrow current search amendment.
Observation date: 2026-10-01. Base: 5b055ef80aaf97fa6de205385dcddb501485e4dd.
This is the explicitly approved items15/18 search slice. Delivery and full CI
receipts belong to the current handoff. It does not certify live search quality.

The later [discovery-priority amendment](research-experience-backlog.md) supersedes
only this record's Han-only scheduling and alphabetical aggregate ordering:
all input languages may use one uniquely linked exact IGDB identifier, and
relevance/base-edition context precedes title ordering. The October5
[publisher-name amendment](multilingual-discovery-improvements.md#stage-a--mirage-regional-official-name-gap)
adds reviewed regional query synonyms, superseding the no-maintained-mapping
statement below for this finite discovery catalog. Its
[Stage B](multilingual-discovery-improvements.md#stage-b--reviewed-local-names-retrieve-native-records)
also permits complete reviewed names to retrieve a native ID through the same
single-query resolver. Catalog rows do not create candidates or identity edges;
all real source/edition/conflict checks persist.

## Adopted behavior and boundaries

Research has one name input and no search-language dropdown. Every interface
accepts English, Simplified and Traditional names. The current interface selects
only the preferred provider label language on the next explicit search:
en / zh-Hans / zh-Hant. It never filters allowed input scripts. Changing interface
language preserves query, results, selection and report, and makes no request.
The submitted query remains the aggregate's requested name.

For a Han-script query, the aggregate waits at most four seconds for the already
running Wikidata search/enrichment. Exactly one enriched video-game entity and
no other game/unknown candidate permits its already projected Latin-script name
to become the single IGDB query. A same-name novel remains separate and
non-selectable. Missing/ambiguous/invalid names or a failed/slow Wikidata response
retain the original IGDB query. Non-Han requests retain concurrent dispatch.
No AI translation, hand-maintained game mapping, second query, retry or pagination
is introduced. Search can still miss a name absent from both source indexes.

This supersedes only G11A's unconditional concurrent-dispatch clause and the
previous two-option ordinary UI control, including the historical G11D language
hint presentation. The 21-second aggregate deadline, bounded provider counts,
durable permits, cancellation cleanup, original-query revision and conflict/ID
checks remain. A borrowed name finds candidates; it does not establish identity
or automatically select/merge them. Chinese game/non-game descriptions are
classified independently of label preference. A language-code substring in a
localized title (for example en in Garden) no longer boosts ranking.

TrialSelection and JointScope.locale, their frontend types and schema mirror
admit zh-TW alongside en/zh-CN. This is preparation metadata, not translated report
prose. No PostgreSQL migration, new source, report family, stored-original rewrite,
review-stratum change or geographic interpretation is introduced. The separate
item14 report localization and item19 provider-neutral report-entry changes are
still open; current private joint preparation still requires verified IGDB.

## Source errors and item17

Empty search results now explain that the keyword did not match, rather than
implying the provider lacks the game. Invalid source data receives a localized
processing-error explanation, preserving other providers' results.
The private runtime now wires the existing finite IGDB projection-code observer.
Its test proves only a safe stage code is logged and token revocation/admission
cleanup still run; no query, raw body, IDs, source title or secret is logged.

The author's Genshin failure remains of UNKNOWN exact cause. Read-only Render
log inspection found no matching projection event because this private-runtime
hook was missing. This slice does not raise projection limits or claim that
Genshin is fixed. Fresh authorized live diagnosis and actual Unity/Chinese-name
acceptance remain unperformed at this record's observation.

## Local verification and retained failures

Current-worktree Setup/interpreter/editable package and sibling dependencies
were verified before execution. No dependency repair or install ran.
Focused backend feedback passed436 cases, then the extended unified-search file
passed29 cases including three UI-language preferences, both Han scripts,
novel/ambiguous/unenriched alternatives, slow-source continuation and cancellation.
Schema round trips retain country/currency and fixed review evidence boundaries.
Ruff format/lint and focused strict mypy over three owners passed after corrections.

The initial five-file frontend run had88 passes and one failure: a protected
Chinese fixture returned en instead of the request's new zh-Hans preference,
then hit the legacy fallback shape. Correcting the fixture's declared language
made the affected three-file rerun pass49 tests. Other focused search/ranking
cases already passed, including all nine interface/input combinations and
preservation of selected/report state. TypeScript typecheck passed.
No assertions, workers, isolation, retries or timeouts were weakened.
Earlier Ruff line-length/format and four test-only mypy annotation/import errors
were corrected; failed attempts remain failures. Exact-edit guards rejected
several prospective replacements before writing; wider literal spans resolved
them. One mistyped PowerShell count and missing-path read were tooling errors,
not product evidence. The initial wrong package-distribution preflight lookup
was corrected to the installed project's actual name.

The external synthetic app uses actual React/CSS and fake protected operations;
real fetch throws. IAB acceptance covered keyboard search/selection/focus,
retained state after switching CN to TW, English empty-input validation, and
320/390/640 CSS-pixel reflow without horizontal overflow or clipped controls.
No console warnings/errors were observed. The prior exact-tab user-established
Chrome200% was preserved; an additional in-page search at768 CSS pixels showed
no overflow or console errors. No new automated browser-zoom claim is made.

Native CDP PNG signatures, IHDR dimensions and bounded chunks were verified:
320x850 f86e8e75f7d185033c1956845b05b60ca981f8d6911f6726fd53bcd3c1ec61ba;
390x850 f8d129843b9baac17ae036a13758112379bcf884e81818738d87cabac0f80f8c;
640x850 351ac8a9a17539d6443b2b5746594fa1afe9a7928b55aee0115e96938921f308.
Images remain in the task-owned external gml-search-verification temporary root;
the user owns retention. Temporary IAB viewport overrides were reset.

Complete backend/frontend/extension/build/CLI and both platform typing suites
are NOT RERUN locally - CI-owned. No live provider/model request, report creation,
deletion, PDF download, credential operation or new production migration ran.

Initial material3b6bdca reached main through native fast-forward delivery.
CI36829588063/job110262897025 passed811-file Ruff,631-file strict Linux/win32
typing,9967 backend/two skips and both guarded offline CLI paths. Frontend
finished811/812: App.reportOnly still expected the removed "refine the language"
hint. Its assertion was aligned to the new name/alias copy; all four owning-file
tests passed locally. The failed CI remains failed, later build/extension gates
were not run, and automatic deployment was not accepted. The corrected material
must receive its own complete CI; no unchanged failing job is retried.

## Documentation review

AGENTS, README, architecture/positioning compatibility entries and current guides,
demo walkthrough and the relocated legacy sample were reviewed. Their broader
boundaries remain unchanged. Only the affected workflow/source guide and G11A
orchestration clause change; this is the primary record. Handoff and one compact
ledger entry own delivery status. Historical failed/omitted gates and public-use
limits remain. Delivery is direct native feature/fast-forward/main, without a PR,
tag or executable Release specification.
