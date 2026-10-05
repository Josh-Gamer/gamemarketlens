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
Material4ab6a494cef97ce4aaaad01137c85241314e82c7 passed full
CI37314820948/job111778783777:11509 backend/two existing skips,813-file
Linux/win32 typing, Ruff and guarded offline CLI. Unchanged frontend/extension
were scope-skipped. Render dep-db1q71dckfvc73e1p2cg was Live13:20:00Z.
Three hosted searches across all three interface languages confirm the
reviewed_title_id branch and exact Q113675008/IGDB215060. The full-width English
query also uses the admitted source-derived Wikidata supplement. Zero conflicts;
independent DLC stays separate. The compact handoff/ledger owns request IDs,
13:28-13:32Z observations and screenshot hash. Inventory3/no report or model call.
An expired session401 was resolved using authorized Chrome saved credentials;
Simplified login and return language remained correct. The unavailable CDP
response body and stale intermediate locator are tool limitations, not ignored
product errors; visible source IDs and server receipts provide acceptance.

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

## Stage C — Isolated pg_trgm comparison and decision

Decision: retain the shipped normalized reviewed-alias/native-ID path; do not
enable pg_trgm in production in this item. Similarity improves typo/partial
candidate recall in this fixture, but it does not supply missing regional names
or prove game/version identity. The current two-row reviewed production catalog
does not justify a database migration, extension privilege or new service.

### Reproducible scope

[Executable SQL](../../backend/tools/verification/trgm_discovery_evaluation.sql)
contains the complete36-query set,31 alias rows for15 fixture subjects and20,000
synthetic scale fillers. Only the reviewed Mirage and observed MGS strings
reproduce public-name examples; all fixture IDs, edition aliases and controls
are evaluation data, not a newly approved production alias catalog. The two
different 食蛇者 subjects and two synthetic 回声 subjects deliberately test
ambiguity. Empty/unrelated names and invented sequels are negative controls.

The final SQL refuses any database name except gml_title_eval and never drops
existing tables. Run only in a fresh task-owned PostgreSQL18.6 container with
network=none, no published ports,1 CPU/384MiB and256MiB temporary PGDATA; copy
the SQL into that container and run psql -X -qAt -v ON_ERROR_STOP=1 against its
fresh gml_title_eval database over the Unix socket. No production credentials,
data, providers or model calls are used. Original script SHA256:
a2613dd85a8bdca733313773cdef5d50b448fb3b19d8e5d89bcfa5ed6b33aecf.

Observed image ID4ef4dbc939d61acea57712655ddb4b4ab27419c913f94cca0cd57cb3ea3c2280;
PostgreSQL18.6 Debian/x86_64, pg_trgm1.6, libc en_US.utf8. Chinese show_trgm
actually returns trigrams in this locale. Thirty measured repetitions follow
one discarded warm-up for every query/method. Five methods produce5,580 retained
observations per complete run. Candidate outputs are stable across repetitions;
all stored keys were independently compared with shipped reviewed_title_key.
The final checked-in script ran successfully in a fresh isolated database and
reproduced every candidate result from the exploratory run. No outbound request.

The baseline is indexed equality over normalized labels and known aliases.
GIN and GiST use similarity_threshold=0.3 and return at most five distinct
subjects, ordered by maximum alias similarity then fixture ID. The ordered
GiST/filter variant considers50 rows before deduplication. The separate genuine
GiST KNN variant takes50 nearest aliases before applying0.3 and deduplicating.
EXPLAIN confirmed actual Index Scan for the latter; the filtered ordered variant
chose bitmap scan plus sort and is not mislabeled as an executed KNN index plan.
This follows the [official pg_trgm operators/index documentation](https://www.postgresql.org/docs/current/pgtrgm.html).

### Recall and incorrect candidates

| Method | Top1 target /30 | Top5 target /30 | Unique-intent top1 /27 | Queries with other-game/version candidates /30 | Other candidates in target top5 | Negative queries returning candidates /6 |
| --- | --- | --- | --- | --- | --- | --- |
| Exact normalized aliases |22 (73.3%)|22 (73.3%)|20 (74.1%)|0|0|0|
| GIN similarity |28 (93.3%)|28 (93.3%)|25 (92.6%)|24|32|2|
| GiST similarity |28 (93.3%)|28 (93.3%)|25 (92.6%)|24|32|2|
| GiST ordered filter50 |28 (93.3%)|28 (93.3%)|25 (92.6%)|24|32|2|
| GiST KNN50 then threshold |28 (93.3%)|28 (93.3%)|25 (92.6%)|24|32|2|

Three multi-target queries are scored as any intended target for top1/top5;
all intended targets were present on the same22/28 successful queries. They are
not claims of uniquely resolved identity. Unique-intent queries have no incorrect
top1 in this small fixture, but the negative cases make automatic selection unsafe.

All reported Mirage spelling/width/punctuation variants match via normalized
aliases. Similarity additionally recalls the two misspellings, Hollow Knigt,
MGS Delta/Δ prefixes and 食蛇着. Bare mirage and two-character 幻景 still miss
at0.3: trigram overlap with a long title is insufficient. 食蛇者 correctly returns
both fixture original and remake; it must not automatically choose the remake.
Episode1-2 also returns Episode12 under similarity despite distinct exact keys.
The invented Mirage2 returns the base title at0.8636; the invented MGS6 returns
both MGS3 and Delta at0.5. These demonstrate why high similarity cannot replace
the existing identifier/edition/AppID checks.

### Latency, resources and limits

All times below are server-side milliseconds for34 nonempty normalized queries,
1,020 samples per method in the final reproducibility run. They include the query
planning/execution inside PL/pgSQL, exclude Docker transport and external providers,
and are warm-cache/fixed-order observations on this machine.

| Method | p50 ms | p95 ms |
| --- | --- | --- |
| Exact normalized aliases |0.059|0.138|
| GIN similarity |0.308|0.623|
| GiST similarity |2.811|4.938|
| GiST ordered filter50 |2.906|5.868|
| GiST KNN50 then threshold |3.385|5.971|

Original exploratory nonempty results were exact0.056/0.106, GIN0.298/0.645,
GiST2.809/5.034 and ordered GiST2.880/5.100 (p50/p95). Their inclusion avoids
cherry-picking the later run. The original all36-query GIN p95 was21.560ms:
empty/punctuation-only keys averaged26.818/24.974ms. Those stress measurements
remain retained; a future caller must reject empty keys before fuzzy querying.
The other34-query table does not claim those original queries were optimized.

Observed B-tree/GIN/GiST index bytes were1,007,616/1,138,688/2,752,512;
table2,269,184 bytes; initial build times121.838/136.084/167.462ms.
A post-run container snapshot was124MiB of384MiB, not peak memory, and NetIO0B.
All methods make zero provider requests in this isolated experiment. This does
not measure or promise online latency, provider-request savings, broad-catalog
recall, cold cache, concurrency, write/vacuum cost or multilingual production
collations. Twenty thousand repetitive fillers are scale controls, not a
representative game catalog; relevance has only15 fixture subjects.

For a future reviewed catalog large enough to justify PostgreSQL, GIN merits
consideration for bounded threshold candidate lookup. GiST supports true KNN,
but its default12-byte signature and this dataset performed worse; that is not
a universal ranking. Index tuning, migration/role/custody review, stale-ID policy,
alias provenance maintenance and a representative labeled corpus would be needed.
A suffix/substring path needs its own ambiguity and query limits, especially for
short Chinese; lowering one threshold is not a substitute. None is silently
enabled here. An in-memory reviewed catalog remains simpler at current size.

### Verification and retained failures

Exploratory export first used removed PostgreSQL18 lc_ctype GUC syntax after
all measurements had completed. Reading pg_database.datctype fixed export
without replaying measurements. The next export parser incorrectly selected only
the last line of multiline JSON; decoding the complete output fixed that.
The first new-file construction reduced the guard's dollar quoting; complete
diff review caught it before execution and an exact edit restored it.
Original failures and measurements remain in the task-owned external evidence
folder. The corrected final SQL completed with empty stderr; stable candidates,
query/alias counts and normalized keys were independently verified.

This slice changes only a diagnostic SQL artifact and evidence documents.
No app behavior, dependencies, source permissions, schema adoption or UI changes.
Complete applicable material CI remains the delivery gate; frontend/extension
and new browser/200%/PDF checks are not triggered. Stage A/B hosted evidence and
ordinary/private shared-core regressions remain applicable and are not relabeled
as a36-query production batch. Goal continues with the remaining30-item audit;
the canceled ten-game and Hollow Knight automatic batches stay canceled.
