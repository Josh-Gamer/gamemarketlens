# Phase 6G-G8A.3 — Selected-Profile Fact-Type Owner-Slot Extraction Contract Alignment

## Decision and confirmed residual gap

This approved backend runtime correction aligns the configured OpenAI extractor
used by selected G4, direct G9B, and G9B.2 with the owner-slot quotas that
deterministic Python already enforced after extraction. The later explicitly
authorized verification-harness stabilization changes one React test file only;
it adds deterministic readiness/focus waits and one local timeout for a two-run
integration case without changing production frontend behavior, global Vitest
configuration, workers, retries, or assertions. The slice adds no source, API
operation, public schema, primary user story, provider call, production frontend,
WebExtension, persistence, history, or live-provider authority.

G8A.2 remains closed and continues to own exact-one-reference alignment. Its flat
selected provider result exposed each segment's total maximum and allowed fact
types, but not each type's owner maximum. A Steam About output containing one
`product_positioning` and two `core_experience` drafts therefore satisfied the
model-visible total of three but exceeded Python's hidden core-experience maximum
of one. The extraction call completed, deterministic owner-slot validation failed,
the selector was not called, and the run returned the existing safe
`provider_execution` error with no partial publication.

The same latent mismatch existed in the one-source G4 summary: its segment total
was two, while Python allowed at most one product-positioning and one core-
experience draft. Two drafts of either type were structurally model-valid but
downstream-invalid.

## Exact private slot contracts

The selected provider now uses one ordinary strict object schema per preset. Every
slot field is required, every value is a homogeneous array, and an empty array is
the only zero-fact representation.

| Preset | Output slot | Owning segment | Fact type | Classification | Maximum |
| --- | --- | --- | --- | --- | ---: |
| `selected_igdb_profile_v1` | `igdb_summary_product_positioning` | IGDB summary | `product_positioning` | `quotation_summary` | 1 |
| `selected_igdb_profile_v1` | `igdb_summary_core_experience` | IGDB summary | `core_experience` | `quotation_summary` | 1 |
| `selected_igdb_profile_v1` | `igdb_storyline_core_experience` | IGDB storyline | `core_experience` | `quotation_summary` | 1 |
| `selected_igdb_steam_store_v1` | `igdb_summary_product_positioning` | IGDB summary | `product_positioning` | `quotation_summary` | 1 |
| `selected_igdb_steam_store_v1` | `igdb_storyline_core_experience` | IGDB storyline | `core_experience` | `quotation_summary` | 1 |
| `selected_igdb_steam_store_v1` | `steam_short_product_positioning` | Steam short description | `product_positioning` | `quotation_summary` | 1 |
| `selected_igdb_steam_store_v1` | `steam_about_product_positioning` | Steam About | `product_positioning` | `quotation_summary` | 2 |
| `selected_igdb_steam_store_v1` | `steam_about_core_experience` | Steam About | `core_experience` | `quotation_summary` | 1 |

The G4 summary remains two facts total only as a `1 + 1` split. Steam About
remains three facts total only as a `2 + 1` split. The existing
`ResearchFactBudgetPlanV1` and `OwnerSlotBudget` values remain Python authority;
the private schema maxima and model input are checked against those current plans
so drift fails closed.

Each private item freezes its fact type and `quotation_summary` classification and
requires exactly one `SourceReference`. Before generic conversion, the adapter
also requires the slot's exact source family/type, supplied source ID, registered
locator, and declared segment. A nonempty slot for an absent summary or storyline
fails; an absent segment with its required slot arrays empty is valid. Python never
fills a missing slot from another segment or silently replaces a bad reference.

## Model input, prompt, and deterministic conversion

The generic G1/G2 serializer is unchanged. A selected-only serializer adds the
preset ID and, for each supplied segment, its output-slot identities, fact types,
classification, per-slot maxima, and unchanged segment total. The selected prompt
is `openai-research-selected-profile-fact-extractor-v2`. It treats all supplied
material as untrusted data, requires every slot including empty arrays, forbids
cross-slot movement and quota substitution, preserves exact references, and keeps
cross-source corroboration, comparison, contradiction, conflict analysis, and
reconciliation outside this stage.

Successful private values flatten without ranking, merging, relabelling,
deduplication, dropping, or truncation. Slot-local array order is preserved. The
exact G4 order is summary positioning, summary core experience, then storyline
core experience. The exact G9B/G9B.2 order is IGDB summary positioning, IGDB
storyline core experience, Steam short positioning, Steam About positioning, then
Steam About core experience. The result is the unchanged generic
`FactExtractionResult` containing unchanged generic `FactDraft` values.

Existing `bind_extracted_drafts`, owner/locator/segment counts, section/total caps,
required Steam coverage, and canonical-duplicate validation remain authoritative.
Injected or future non-OpenAI providers therefore cannot bypass the Python
contract.

## Failure, calls, and compatibility

Schema or binding failure maps to exactly:

```text
The fact-extraction output did not satisfy the required structured contract.
```

The message contains no model output, source ID, locator, source text, slot name,
quota, validation detail, or stack. Failure consumes exactly one extraction call
and makes zero selector calls, trusted facts, or partial reports. Success remains
one extraction plus one primary selection with `provider_call_count = 2`. There is
no retry, repair, fallback, second extraction, third model call, overflow field,
drop, truncation, merge, or relabelling. Both production OpenAI adapters retain
`store=False`; the client retains its 30-second timeout and `max_retries=0`.

The public `FactDraft`, `FactExtractionResult`, Source Record, fact, claim, section,
report, request, response, and export schemas remain unchanged. Generic G1/G2
multi-reference extraction remains unchanged. The G4 15-draft and G9B/G9B.2
18-draft presets, 1–5 primary selector and prompt, exact eighteen API operations,
G2/G4/G9B migration authorities, source acquisition/cleanup order, Steam parser,
transport, browser capsule, pairing lifecycle, production React, privacy, current-
response-only behavior, and no-history/no-persistence boundary remain unchanged.

G9B.3.1 remains closed and continues to own Steam About structural-marker
compatibility. The one-source and later two-source reports remain independent
requests: the failed two-source attempt contained only its current materials and
failed after extraction but before selection. Refresh merely caused a fresh model
attempt; it did not repair frontend binding state.

## Verification and evidence limits

Verification is fully synthetic and offline. It covers both private schema shapes,
required empty arrays, exact maxima and literals, schema/input/current-budget
parity, deterministic flattening, wrong source/locator/slot and absent-segment
rejection, G4 same-type summary overflow, Steam About `1 + 2` and `3 + 0`
rejection, lawful `2 + 1` success, exact call counts, atomic G4/G9B/G9B.2 failure,
pairing consumption and replay rejection, the defensive injected-provider path,
generic compatibility, packaging, and unchanged frontend/WebExtension regressions.

The final owning suite passes 147 tests. Ruff format/lint, strict mypy over 150
sources, and both the clean and seven-variable hostile full Python suites pass at
1,377 tests. The fixture-default CLI preserves the current report contract and
leaks no private slot data. The isolated wheel contains the exact 11-file prompt
set. React passes typecheck, its 607-module production build, and the canonical
default-parallel 42-file / 742-test suite. Before stabilization, two complete runs
failed only in the unchanged browser-handoff workspace test: one at 741/742 and
one at 740/742. After explicit user authorization, the test now waits for the
production `requestAnimationFrame` focus transition and pairing readiness, while
the existing two-run case alone has a 10-second local budget; its focused 3/3 and
the canonical 742/742 run pass with zero scoped Vitest residue. WebExtension
passes typecheck, 12-file / 64-test Vitest, and its 13-module production and 15-
module acceptance builds.

The exact method/path inventory remains 18. Canonical SHA-256 values remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`
for generic `FactExtractionResult`,
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671`
for `AutomaticResearchReportExport`, and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`
for public `ReportSynthesisContent`. The new private G4 and G9B/G9B.2 schema
hashes are respectively
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`
and `5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`.

No credential or `.env` value is read, and no Twitch, IGDB, Steam, OpenAI,
Wikidata, browser-acceptance, or other live-provider request is made. The successful
007 and Vampire Crawlers manual smokes remain bounded prior observations and do
not become provider-wide acceptance. Real browser, responsive, download, native
Save As, and Chrome `200%` gates are omitted—not passed. Live-provider gates are
omitted—not passed.

Phase 6G-G10A.1 remains paused. Phase 6G-G10B remains unapproved and unimplemented.
Future review evidence may require multiple locators and is not constrained by
these current selected-profile private schemas.

The approved delivery path is one local-only feature branch, material commit,
clean fast-forward of `main`, first push, compact pushed-status correction in
`PROJECT_HANDOFF.md` and the milestone ledger, and second push. Actual first-push
commit/tree/stat facts are recorded by that compact correction. This slice is not
Release-qualified and supplies no tag or GitHub Release contract.
