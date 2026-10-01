# Research experience backlog and discovery priority

Role: implementation evidence for the discovery slice, and current remaining-work
guide for the author's approved nineteen-item backlog. Observation: 2026-10-01.
Base main: aa84d2b7d924c6b79781174eb4ab73691073f18a.
Git delivery/CI/deployment receipts belong to the rolling handoff and one ledger entry.

## Approved continuation and order

The author asked to finish the remaining backlog rather than stop after repairing
Genshin. Implement and deliver coherent slices: discovery/relevance; provider-neutral
report entry; preparation images and Steam access decisions; edition/base evidence;
reader-facing evidence/limits and translated report/PDF; initial-JS performance.
Existing completed work is preserved. The author owns local artifact retention.

| Item | Current disposition |
| --- | --- |
| 1 | Delivered GML login branding and account-preserving custom-domain migration |
| 2 | Delivered Library manage/delete mode; Research retains Library navigation |
| 3 | Eligibility explanations and bounded selected-product support exist; requested base research plus edition-specific pricing needs final implementation/acceptance audit |
| 4 | Delivered selection focus/scroll to preparation |
| 5 | Delivered collapse of other search results |
| 6 | Preparation artwork automatic loading remains open |
| 7 | Contextual Steam controls exist; pre-generation acquisition/age-gate decision remains open |
| 8 | Delivered unambiguous optional Steam supplement copy |
| 9 | Delivered Chinese heading punctuation and Methodology wrapping |
| 10 | Delivered game/language/date filenames without opaque report number |
| 11 | Readable Wikidata observations, collapsible web limitations and accurate reader-facing status remain open |
| 12 | Delivered bounded PDF screenshots and zero-image handling; prior PDF native-reader acceptance is author-reported, later web-ChatGPT recheck requested |
| 13 | Delivered Traditional UI and actual regional 400/500/600/700 fonts |
| 14 | AI-labelled English/Simplified/Traditional report and PDF translations remain open; source references and originals must survive |
| 15 | Unified three-language input delivered; discovery priority is this slice |
| 16 | Actual initial-JS reduction remains open; preserve validation and workspace state |
| 17 | Optional-alias validation fixed earlier; main-game discovery/relevance is this slice |
| 18 | Unified name/alias lookup and Chinese generation correction delivered; author now reports Unity report success |
| 19 | At least one verified game identity plus one substantive evidence stream, without mandatory IGDB, remains open |

A delivered UI language is not a translated report. A selected identity is not
substantive evidence. The above is not full public/human/Release acceptance.

## Observation and diagnosis

The author reports successful Assassin's Creed Unity generation after the preceding
language-boundary fix. This is user-reported acceptance, not a new captured report.

The connected Chrome research page showed a successful five-record IGDB result,
all update records, and a separate verified Wikidata Genshin game. Its first IGDB
record was A New Star Approaches, update ID256960. The main game was absent from
the five published candidates. Existing local ranking would prefer an exact main
title if received, but only sees the first bounded supplier window. No raw provider
body was inspected; whether the main game was outside that window is not directly
observed. The aggregate independently sorted primary matches alphabetically.

The public [Wikidata item](https://www.wikidata.org/wiki/Q65059474) explicitly
links genshin-impact to numeric IGDB ID119277 through P5794/P9043. This established
source relation is already interpreted by the bounded Wikidata projection.
[IGDB documentation](https://api-docs.igdb.com/#search) describes similarity search;
it is not a guarantee that a finite search window contains the desired base game.

## Narrow implementation amendment

For every supported input/UI language, wait at most the existing four-second
source-name allowance for the already-running Wikidata task. Among exact name/alias
matches, exactly one must be a structurally verified video game with exactly one
valid numeric IGDB identifier. Other same-name entities remain separate and visible;
they do not suppress this discovery lookup. Multiple verified same-name games,
no verified game, multiple IDs, a malformed ID, or merely similar title prevents
ID narrowing. If valid, the single
IGDB query uses that exact ID instead of fuzzy search. Its existing resolver
independently validates the returned ID/core shape and revokes the request token.
The aggregate remains a user name search; the exact-source candidate stays visible
for explicit user selection. Cross-source hard-conflict rules remain in force.

Without such a link, the prior bounded Han-to-source-name logic or original name
query applies. No extra query, retries, pagination, model call, endpoint, credential,
database migration or permit increase. Ordinary provider failure remains isolated;
unsafe token cleanup remains a stop. This supersedes only the prior Han-only
orchestration/order description in the unified-search record and older aggregation
ordering contract. Existing byte/count/time caps, provenance, source permissions
and selection/report boundaries remain.

Primary matches now rank by exact name/alias, prefix, contained term, other match;
within equal relevance, base-game context precedes editions/derivatives and updates,
then identity association and provider order decide ties. Alphabetical title is only
a late tie-breaker. An exact Deluxe/update query therefore precedes a similar base
title. No record is discarded by this ordering change.

## Verification and retained failures

Exact worktree Setup marker, sibling dependencies, interpreter/import/editable/site
authority passed. The first preflight invocation used the wrong distribution name
(game-market-intel); it failed before any write. Reading pyproject and using its actual
game-market-intelligence-agent name resolved the invocation error without installing
or repairing dependencies.

Focused discovery/unified/matching/API tests passed135 cases. New tests cover all
three interface preferences and English/short alias/both Han forms, one exact query
with token cleanup, ambiguous/malformed/unverified links, empty or wrong-ID/core
responses, no hidden retry, base/update ranking and explicit edition ranking.
Ruff format/lint and strict mypy passed over four changed owners. Initial formatting
checks found only new-test wrapping plus the adjusted old fixture's wrapping; literal
corrections resolved them. One prospective exact-edit postcondition rejected an
insertion span containing its old text before writing; a bounded surrounding span
was used. No product test failed in that initial local gate.

Initial material ccba462 passed CI36839074087/job110293507011: 10045 backend
tests/two skips, 634-file Linux/win32 typing, 814-file Ruff and guarded offline CLI.
Render dep-dav21q5g1s2s73d7gts0 was observed Live at ccba462. After the author
renewed account A's login, live Chinese 原神 search put the main Genshin Impact
first with a strong Wikidata/IGDB match. Selection prepared its identity and enabled
Generate; other results collapsed. No report was generated. English genshin still
returned updates and a disabled Wikidata game: other Genshin homonyms triggered
the original overly broad ambiguity rule. This is a failed live short-name check,
not a completed search acceptance.

The correction narrows ambiguity to structurally verified games while preserving
all other homonym records. Offline regression now covers unknown and verified
non-game homonyms, and still refuses two verified same-name games. The focused
four-file gate passed137 cases. An added test initially failed strict typing due
to an inferred fixed-length tuple; an explicit variadic enrichment annotation
resolved it. Ruff format/lint and two-file strict mypy passed. Final corrected
deployment and real short-name acceptance remain to be observed.

Full backend/type/static/CLI gates belong to actual material CI. Frontend/extension
suites are not locally repeated for this backend-only change. There is no DOM/CSS/
font/layout change, so new keyboard/reflow/native-download/real200% acceptance is not
triggered; their prior receipts are not relabelled as new evidence. Fresh public
search and deployed status remain to be observed after delivery. No generation,
deletion, export or user-file retention action was performed in this slice.

## Documentation review

Changed: this primary record, current source-support wording, unified-search
supersession pointer, docs navigation and compact handoff/ledger.
Reviewed unchanged: AGENTS/contributor modules, runtime baseline (no schema/member/
domain adoption), report/extension/PDF guides (no new behavior there), identity and
source contracts except the exact discovery-order amendment above. No supplier
support or report-language capability is newly claimed. Public stale-wording audit
and final native/connector reconciliation remain delivery requirements.
