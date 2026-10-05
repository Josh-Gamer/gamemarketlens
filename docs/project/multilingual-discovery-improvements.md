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
CI, deployment and hosted corrected-query acceptance are pending.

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

## Remaining item30 work

Stage A is not completion of the broader item. Finite supplementary-query
admission/diagnostics, the full fixed evaluation set, isolated pg_trgm baseline
comparison and final recommendation remain pending. No pg_trgm performance
measurement, production adoption or model integration has occurred.
