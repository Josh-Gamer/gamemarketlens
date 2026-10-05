# Item30 — Multilingual discovery and similarity evaluation

Role: approved work scope, current narrow search amendment and implementation
evidence. Observed October5,2026. Original items1-29 and their evidence remain;
this item reuses relevant delivered search/identity corrections.

## Scope and completion boundaries

Preserve original input and version semantics while consistently handling
Unicode/full-width, case, punctuation and spaces. Digits, Delta/Δ and edition
context must not be lost. Script conversion may aid retrieval but cannot stand
in for different regional official names.

Implement finite source-backed supplementary queries when initial retrieval
misses the target, with deduplication, request/deadline/response caps, durable
admission/accounting and cancellation. Do not add requests only at HTTP level.
Keep reliable aliases with name, language/region, exact reviewed source IDs,
official/reliable provenance and verification date. Official pages verify search
aliases; they do not become admitted report evidence sources.

Ordinary/private entry and all three interface languages share core logic;
supplier-permission differences remain. Fuzzy candidates/ranking never establish
identity. Exact IDs, cross-links, editions, original/remake/remaster/port,
different AppIDs and real conflicts retain independent checks.

Evaluate PostgreSQL pg_trgm in an authorized isolated environment against a
normalization-plus-verified-alias baseline. Compare GIN/GiST applicability,
short Chinese queries, typos, ranking and maintenance. Report top1/top5 target
recall, wrong-game/version candidates, latency, external request counts and
applicable resource costs with dataset/environment/measurement limitations.
No unmeasured speed benefit is claimed. A reasoned adoption/non-adoption decision
completes this evaluation; production extension, migration or role changes are
not authorized by evaluation alone and require a concrete reviewed plan under
the existing migration contract. No new paid service or model call.

Use a fixed reproducible set including Mirage's three reported Simplified
spellings, English and Taiwan official names; 食蛇者 and source-backed Delta/Δ;
spacing/punctuation/full-width, short Chinese, typos, homonyms, versions and
negative cases. Verify ordinary/private entry and three interface languages,
offline/CI/deployment and bounded hosted search. Apply UI acceptance only if UI
changes. No report generation or canceled ten-game/Hollow Knight batch.
Keep private-safe diagnostics distinguishing normalization/query branch, empty
provider results, timeout, candidate rejection and identity conflicts.

## Stage A — Mirage regional official-name gap

Before repair, hosted 刺客信条：幻景 returned zero Wikidata and IGDB records.
English assassin's creed mirage returned Wikidata Q113675008 and IGDB215060.
The retained IGDB alternative/localized names contained no Chinese name.
The live Wikidata all-languages table labelled zh-cn 刺客信条：幻象; its
Chinese aliases did not contain 幻景. This is an observed source-name gap,
not proof that generic colon removal alone fixes retrieval.

On October5 the publisher's [Simplified page](https://zh-cn.ubisoft.com/acm/)
visibly used 刺客信条：幻景. The publisher's
[Taiwan page](https://www.ubisoft.com/zh-tw/game/assassins-creed/mirage)
used 刺客教條：幻象. These are regional names, not interchangeable claims
about the correct Simplified title.

The shared GameIdentityMatchResolveRequest provider-query boundary now uses
a finite reviewed publisher-name catalog. Complete names with optional colon
and spaces use the verified English search title. Original input, requested
label language and platform/region/edition hints remain. The catalog retains
both regional names, exact reviewed source IDs, provenance URLs and date.
Runtime lookup uses only the search title; it never supplies those IDs to
binding, creates candidates, rewrites source labels or adds report facts.
Ambiguous catalog query targets fall back to the original normalized query.
Partial names, version suffixes and unlisted names do not acquire a base-game
rewrite. No generic translation or per-game control-flow branch.

This narrowly supersedes the October1 unified-search record's statement that
no hand-maintained mapping is introduced: reviewed publisher query synonyms
are now admitted at this shared boundary. It does not admit a hand-maintained
identity binding. Existing source-derived alias discovery remains independent.
No extra source request, retry, provider, model, database or permission is added
in Stage A. Ordinary BFF and private trial already share this request/service;
the IGDB-only permission branch still cannot query Wikidata.

Local verification: Setup/dependency presence and exact editable Python
authority passed. Across the focused runs,197 distinct search/resource cases
passed, including39 new regional-query, original-input, hint, permission,
empty-source and unlinked-source cases. The existing possible-match result for
equal names without IDs remains possible, not strong. Three-file Ruff/format
and focused win32 typing passed. Complete backend/dual-platform typing/CLI are
material-CI owned; frontend/extension/layout/real200% are unchanged/not triggered.
Material932d87c798d60652c29f096f9b5a0b7d085a21a3 passed complete
CI37308751527/job111758700535:11437 backend/two existing skips,809-file
Linux/win32 typing, Ruff and guarded CLI. Render dep-db1pfiff3r2c73c9nm1g
was Live12:29:23Z. Five hosted queries (three Simplified variants, Taiwan title
under English UI, English colon title under Traditional UI) all returned
Q113675008/IGDB215060 as a strong match. Independent DLC stayed separate.
Inventory stayed3; no report/model call. Website language restored to Simplified.
The compact handoff/ledger receipt owns filtered search/display evidence.

Retained local failures: the initial preflight used the wrong distribution
name; correcting it to the installed pyproject name verified the environment
without installation. Before implementation27 new positive/service cases
reproduced the missing-name behavior. Three negative expectations initially
ignored existing colon/space normalization; corrected expectations retain the
no-base-rewrite assertion. One service fixture expected two rows instead of
the existing possible-match grouping; the corrected check explicitly rejects
promotion to strong match. Two test typing errors (heterogeneous chained tuple
comparison and a mistaken capability attribute) were fixed. Formatting-only
differences were corrected with literal edits. No existing assertion, timeout
or provider guard was relaxed. Read-only wrong-path/glob probes made no changes.

Documentation review: source-support and unified-search wording now distinguish
reviewed query synonyms from source-recorded identity aliases. Backlog appends
item30 without renumbering; handoff/ledger will receive one delivery receipt.
AGENTS, runtime baseline, source grants, root README, reports/PDF and extension
contracts remain unchanged: this adds no public access or report capability.

## Stage B — Reviewed local names retrieve native records

This narrowly supersedes Stage A's runtime-query-only restriction: a unique
complete reviewed title may now choose its reviewed IGDB ID as a retrieval
hint. The shared service queries that ID through the existing resolver, checks
the returned exact ID, cardinality and core fields, and only then publishes
the actual provider candidate. It does not create a record from the catalog,
inject a Wikidata edge, select a report or override real identifier conflicts.

The local key handles NFKC width, case, spacing and presentation punctuation.
Digits, Delta/Δ and meaningful symbols remain; names with edition suffixes,
partial names and separate edition hints cannot silently pin the base game.
Conflicting catalog subjects fall back to ordinary discovery. The catalog
currently covers the two reviewed regional Mirage names plus their English
title; this is a maintainable mechanism, not a complete game catalog or a claim
of offline/source-independent research. Unreviewed games still need available
source indexes. No dynamic cross-account cache or raw-response retention is added.

One native-ID query replaces the existing single IGDB games query. The same
21-second aggregate deadline, transport stages, response limits, token cleanup
and durable admission/accounting remain. Ordinary/private entry and the
IGDB-only permission branch share the same core; IGDB-only never adds Wikidata.
The existing at-most-one source-derived Wikidata supplementary lookup remains
under its adopted r8da0037 allowance, original deadline and exact-link-only
aggregation. Its admission, timeout and cancellation regressions are reused,
not bypassed with an unaccounted extra HTTP request.

The HTTP diagnostic observer emits a fixed content-free projection under the
existing request ID: normalization/name expansion flags, IGDB query branch,
whether the Wikidata alias lookup ran, provider terminal/error state and warning
counts, retained record/match counts, hard-conflict and ambiguity counts.
No names, source IDs, raw provider objects or credentials are serialized.
The sink is request-local, reset on exit, and observer failure does not alter
search results or authorization. Caller cancellation still drains tasks;
an incomplete provider branch is explicitly not_completed.

Local Windows feedback:263 distinct focused cases pass, including72 new tests.
The new native-ID fixtures cover all three UI languages, eight complete title
variants, both permission branches, empty/wrong/multiple/invalid provider rows,
catalog ambiguity, edition preservation, durable permits/bytes and token
cleanup after success/timeout/cancellation/permission failure. Real competing
identifier edges remain unselectable; HTTP receipts correlate and do not leak
names/secrets or request context. Seven-file win32 typing and affected
Ruff/format pass. Full backend/dual-platform typing/CLI remain material-CI
owned; frontend/layout/200% are unchanged and not newly triggered.
Material delivery/CI/deployment/hosted native-query observation are pending.

Retained local failures: the first shell literal lost a smart apostrophe before
writing; UTF-8 readback exposed it and the exact-edit transport now preserves
it. Initial formatting/lint issues and one heterogeneous tuple equality typing
error were corrected. New guard fixtures first expected cancellation as failed
and an out-of-response QID as a conflict; current contracts instead distinguish
canceled and retain outside-response links as notes. The corrected fixture
retains both competing QIDs and verifies all three records remain unresolved,
with the exact one_to_many_identifier_ambiguity reason. No production conflict,
timeout or permission guard was weakened. Read-only wrong-path/glob probes
made no changes.

Documentation review: this record owns the narrow Stage B amendment; source
support and unified-search pointers distinguish local retrieval from source
identity evidence. The original task index/navigation now consistently says30.
No schema, source grant, custody, report, account or public-access change.

## Remaining item30 work

The full fixed evaluation set, isolated pg_trgm baseline comparison and final
recommendation remain pending. No pg_trgm performance measurement, production
adoption or model integration has occurred. Reviewed native-ID retrieval
reduces name-index dependence only for catalog-covered complete names.
