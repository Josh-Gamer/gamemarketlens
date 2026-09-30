# Wikidata statement context in private joint reports

Status: normative bounded joint extension and implementation record, September30,
2026. The author asked to implement returned fields that the Hades II report
previously omitted. This slice starts from pushed main
659cfadf40799dbc626bd0493812d1ca537936c9 in the already assigned worktree.

## Scope and supersession

New private joint collection retains typed qualifiers and reference provenance
attached to the same best-rank statement. This supersedes only the joint use of
the G11B/G11B.1 rule that all non-P9043 qualifiers/references are discarded.
Identity/search and legacy single/combined profile callers keep that default;
P5794/P9043 numeric identity validation is unchanged. No Neon schema migration,
permission grant, source family, endpoint, retry, reference-page fetch, or broader
competitor/news/market-analysis capability is introduced.

The official [Wikibase JSON specification](https://doc.wikimedia.org/Wikibase/master/php/docs_topics_json.html),
[qualifier guidance](https://www.wikidata.org/wiki/Help:Qualifiers) and
[source guidance](https://www.wikidata.org/wiki/Help:Sources) were reviewed
September30. Qualifiers belong to individual statements; reference groups
describe their provenance, not independent verification or corroboration.
[Hades II's item](https://www.wikidata.org/wiki/Q115641620) provided the diagnostic
example of date statements with platform and release-stage conditions.
Repository fixtures remain synthetic, not copied provider/private responses.

## Implemented data path

- Optional `statement_contexts` stores each statement ID, rank, typed main value,
  qualifiers and separate reference groups with their supplied hash.
- Supported context properties: P17/P291/P400/P3831/P407/P437/P518,
  P155/P156/P248/P143, P580/P582/P585/P813, P854/P4656,
  P1545/P1733/P9043. Types are exact items, times, URLs, strings or external IDs.
  Main values retain the existing main-property vocabulary. Source precision,
  calendar, exact QID, and somevalue versus novalue remain explicit.
- Existing preferred-over-normal selection, twelve statements/property,
  64 received claims and structural receive limits remain. Optional context
  retains at most48 whole statements,12 snaks/group,4 reference groups/statement,
  and12,000 added bytes within the existing32,000-byte projection limit.
  Unsupported/invalid values and count/reference/content omissions are disclosed.
  At the final content limit, the valid original projection and its original
  omission disclosures take precedence over optional context.
- Existing metadata QIDs keep label priority; context QIDs follow them in the
  same at-most32-ID labels-only batch. No second batch, recursion or inferred
  labels. Missing labels retain QIDs; URLs are provenance only.
- Joint date/organization/platform/taxonomy/mode facts retain conditions and
  bounded reference descriptions. Their locator points to the retained context.
  Whole context rows that exceed the fact display budget remain in the source
  projection with an explicit display note. Facts/claims and source hashes are
  reconstructed from that projection when saved reports reopen.
- The existing model use gate applies to bounded joint metadata facts; source
  text stays untrusted and the model may only select existing fact IDs.
  No new tool, browsing, extraction or reference-fetch call is admitted.
- Absent optional context is excluded from serialization. Historical report
  bytes, source digests and wording remain unchanged. New empty context is
  distinguishable from the old absent field. The frontend accepts this exact
  optional addition while preserving all existing required-field checks.

OpenCritic's absent type, bounded critic/player samples, single-shop ITAD coverage
and unimplemented competitor/recent-development/risk analysis remain separate
limits. This change does not make their evidence complete.

## Verification and delivery record

Owners: source projection/service, deterministic joint facts/original validation,
generated browser schema and its finite compatibility guard. Local feedback:
128 focused backend tests passed across Wikidata source, context, joint export,
joint service and historical render. An additional malformed optional-time case
then passed with the11 context tests. Ten-root focused mypy passed and the final
affected five-root check passed after the parser guard. Seven-file Ruff passed.
Complete backend/Linux+win32 typing, CLI, frontend and extension gates belong to
the actual material CI, not an older run.

The first focused frontend run failed2 of17: its finite schema guard required
every declared field despite the field being optional in generated JSON schema.
The correction adds only this field to the existing historical compatibility
allowlist; the same17 tests then passed. Assertions were not weakened.
Initial local formatting failures were fixed with exact edits. One edit helper
postcondition used an overly broad replacement string; immediate full diff
confirmed only the intended statement variable changed before work continued.

Material30d8f58e2ad0e5cf34d4c113dd946db2ae2810f3 (tree
3d3d7842cf999dce8931d079c471260ec9264db7, parent659cfad) was committed,
fast-forwarded and pushed through the approved main-only delivery path.
Actual CI36748465797/job110000615665 passed:9834 backend tests/two skips,
621-file Linux/win32 typing, Ruff/format, two CLI paths/zero provider calls,
759 frontend and129 extension tests, both typechecks/builds and protected loader.
Render dep-dauk5l8ae00c73et62ag became Live on30d8f58; independent startup
was17:13:08.463327Z. New Hades II request7070e69d-4022-4f20-8f68-1db1b982bc76
failed503 at17:20:52.524900Z before saving: Wikidata projection internal_contract.
A bounded public exact-QID diagnostic reproduced13 retained contexts/13,718 bytes
passing collection, then failing the legacy intermediate material's8,000-character
limit. No raw response or credentials were persisted; the initial diagnostic import
order failed before HTTP and was corrected to the application's identity-first order.

The joint-only context path now uses a typed internal32,000-byte material bound,
matching the existing projection ceiling. Legacy/default callers retain8,000
characters and generic request/model limits do not change. Content, hashes and
source projections are preserved, not truncated. Synthetic large-context generation/
saved-roundtrip, legacy exclusion, scalar/UTF-8-byte limits and historical rendering
pass25 focused tests; five-root typing and three-file Ruff/format passed. Initial
format/unused-import checks occurred during an incomplete edit batch and were fixed;
two insertion anchors were rejected before their writes, then expanded explicitly.
The corrected public probe reaches all ten structured fact owners without error.
Correction95de3e217aab9de2bbe9bc845a1f758ce3f66687 (tree
81a9a4d3aeb22612b5e4ec33b22f23a4fcff9958, parent452169a) passed actual
CI36751674945/job110011604567:9861 backend/two existing skips,622-file
Linux/win32 typing, Ruff/format and two offline CLI paths/zero provider calls.
Unchanged frontend/extension were intentional backend-scope skips;30d8f58's
full frontend/extension acceptance above remains distinct. Render
dep-daukglo473hc739nc8vg became Live on95de3e2; startup17:36:49.442843Z
was independently observed. Complete local suites were not duplicated.

The fresh Hades II request6d12c11f-dd22-472f-ac37-bfebc844864c returned200
and saved report-3ea988d24d09:47 facts,37 claims and six acquired streams.
Its Wikidata projection retains13 statement contexts,21 qualifiers and six
reference groups, including four distinct publication-date statements, with no
projection omissions. Stream coverage is complete for IGDB/Wikidata/Store;
Reviews/OpenCritic/ITAD and overall coverage remain partial. Reopening used
fresh report and presentation GET200 and preserved the complete parsed export.
Old report-a15ef8e97153 also reopened200 with its original absent context and
unchanged parsed export before the joint-only bound correction. No saved bytes
were rewritten and no existing report was deleted.

Wikidata evidence filtering, keyboard open/Escape/focus return and wrapped date
context passed actual320/390/640 CSS-pixel checks with no page/dialog horizontal
overflow. The browser-wide viewport override did not affect the claimed tab;
it was reset, and tab-scoped metrics were calibrated to observed CSS widths
under the existing browser scale, then cleared. Real Chrome200% was not tested
or inferred from these widths; this change has no mandatory real-zoom trigger.
No new browser error/warning was observed during this successful verification.
The saved success screenshot is private and outside Git.

Mandatory entry-document review covered AGENTS, handoff, README, architecture
and its maintained guide, the relocated sample guide, positioning and walkthrough.
Stable workflows/public limits remain accurate; only source support and the
affected subject contract change. Handoff/ledger receive one compact final update.
No new PDF/native download, original-response byte proof or real Chrome200%
acceptance is claimed. Account A now retains5/5 reports. Existing reports were
preserved; any further saved-report test needs separately authorized space.
