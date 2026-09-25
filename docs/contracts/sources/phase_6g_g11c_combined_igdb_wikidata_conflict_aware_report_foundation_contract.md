# Phase 6G-G11C — Combined IGDB + Wikidata Conflict-Aware Report Foundation

## Classification, baseline, and authority

Classification: approved bounded backend/report-core/API/frontend runtime slice.

The implementation baseline is pushed `main`
`d54d10a044581599cac009a57741a9390944084f`, tree
`08220dd01ea028e9ba950c990cbee87acc5089bf`, with sole parent
`6c9556ed09fa61bd85f5e19373da8b05f1e975df`.

[G11](../reports/provider_neutral_game_match_aggregation_and_report_eligible_selection_planning.md)
remains family planning authority. G11A remains authority for provider-neutral
aggregation and volatile selection; G11B/G11B.1 remain authority for the
one-source exact-QID path. This contract owns only the G11C Advanced-tools
combined/partial current-response report. It does not cut over the primary route.

## User story and fixed operation

After resolving and explicitly selecting one selectable `strong_match` or
`possible_match` with exactly one Wikidata member followed by one IGDB member,
the user may explicitly choose **Generate combined report**. The new no-store
operation is:

```text
POST /api/research-reports/igdb-wikidata-game-profile
operation: research_report_igdb_wikidata_game_profile_run
```

This is method/path operation 23 and health capability 22. Selection and match
aggregation still make no report or model request. The primary G7.1 route, G4,
G11B, G9B/G10B, WebExtension, persistence/history, and public automatic-report
and analysis `3c.3` schemas are unchanged.

## Exact request and stateless binding

The strict request has exactly these fields in this order:

1. `selected_match_id`;
2. `selected_title`;
3. `match_classification`;
4. `aggregation_revision`;
5. `selection_revision`;
6. `member_source_references`; and
7. `requested_language`.

`member_source_references` is exactly `[Wikidata, IGDB]`. Each member carries
only `provider`, `record_id`, `provider_record_id`, and
`selected_record_title`. The service recomputes `g11a-match-v1` from the
aggregation revision, classification, and sorted member record IDs. The selected
title must equal the selected IGDB record title, which is G11A's combined-match
display-title rule. Any mismatch fails before source or model calls.

No server-side selection cache, aggregation snapshot, persistence, or history is
consulted. The outer binding records
`stateless_self_consistency_and_fresh_source_revalidation` and always sets
`historical_aggregation_revalidated` to `false`.

## Preflight, source order, and partial publication

The operation acquires its non-blocking G11C full-run guard, preflights the
configured selected-profile OpenAI path, then performs fresh source work in this
fixed order under one 36-second source-stage deadline:

1. one existing exact-ID IGDB profile lifecycle; then
2. one existing exact-QID Wikidata entity lifecycle, including its optional
   bounded same-source linked-label batch.

IGDB configuration, busy, or cleanup-uncertain errors invalidate the whole run.
Ordinary source errors use only the existing codes
`identity_authentication`, `source_timeout`, `source_rate_limited`,
`source_upstream`, and `source_response_invalid`. If exactly one source succeeds,
the operation may publish `igdb_partial` or `wikidata_partial`; if neither source
succeeds, it publishes no report. Partial publication still makes exactly the
same two report-provider calls after one-source material validation.

Coverage is always ordered IGDB then Wikidata and records requested count 2,
collected count 1 or 2, publication mode, `independent_triangulation: false`,
per-source status/error/explanation, and any comparison limitation code.

## Fresh relation and selection invalidation

Fresh cross-source relation has three internal outcomes:

- `revalidated`: the strong relation's selected IGDB ID occurs in fresh
  Wikidata `P5794`, or a possible match retains an exact normalized fresh title
  intersection;
- `relation_unverified`: a source is unavailable, the strong relation has no
  current `P5794`, or the possible relation lacks a fresh title intersection;
- `contradicted`: a strong relation has fresh nonempty `P5794` values that omit
  the selected IGDB ID.

Only source-local member drift or `contradicted` invalidates the whole selection
with `source_identity_mismatch`. `relation_unverified` is publishable when at
least one source is available and produces the exact
`cross_source_relation_unverified` warning. The public successful binding exposes
only `revalidated` or `relation_unverified` because contradiction never
publishes.

## Research object and G11C Source Records

Every successful combined or partial run uses one stable provider-neutral
research object:

```text
canonical_source: Provider-neutral selected game identity
canonical_source_id: <selected_match_id>
canonical_url: https://www.wikidata.org/wiki/<selected QID>
revision: <selection_revision>
```

Source Records are ordered IGDB then Wikidata when both exist. Their time scopes
are exactly:

```text
Current G11C exact-ID IGDB game-profile snapshot
Current G11C exact-QID Wikidata entity and bounded linked-label snapshot
```

Their reuse notes and deterministic scope facts are G11C-specific for both
combined and partial publication. They must not reuse G4 one-source, G9B
Steam-specific, or G11B no-second-provider claims. Neither source is a fallback,
truth winner, or independent triangulation. The Wikidata label stage remains part
of the same Wikidata Source Record and creates no additional model input.

## Deterministic comparison and conflict authority

Only these fields may produce unresolved-difference groups, in this order and at
most once each:

1. `release_date`;
2. `platform`; and
3. `game_mode`.

Each group has `cfg-<12 lowercase hex>`, status `unresolved_difference`, exactly
two observations ordered IGDB then Wikidata, and exactly two tagged structured
facts. The group ID is derived before fact IDs from
`g11c-conflict-group-v1`, the selected-match binding, comparison field, status,
and complete ordered observations. It never includes a fact or claim ID, so ID
generation has no cycle.

The complete `SourceReference.locator` is authoritative. Exact locators are:

```text
json:igdb_game_profile_source_v1#/first_release_date
json:wikidata_game_profile_source_v1#/publication_dates
json:igdb_game_profile_source_v1#/platforms
json:wikidata_game_profile_source_v1#/platforms
json:igdb_game_profile_source_v1#/game_modes
json:wikidata_game_profile_source_v1#/game_modes
```

Release comparison accepts only Gregorian Wikidata values with zero before,
after, and timezone offsets and precision 9, 10, or 11. Canonical values are
`YYYY`, `YYYY-MM`, or `YYYY-MM-DD`; IGDB is UTC `YYYY-MM-DD`. Wikidata values
are unique ordered `(canonical value, precision)` pairs. Equality respects the
Wikidata precision, and every represented Wikidata value must be compatible with
the IGDB day to avoid a group.

Platform and game-mode values use NFKC, case folding, trim, and internal
whitespace collapse, followed by unique lexical ordering. Exact canonical tuples
must match to avoid a group. A group is permitted only when both source-local
facts exist and fully express the compared values: IGDB fact rendering has no
truncation limitation, every Wikidata item has an English label, and no relevant
property-bound limitation exists. Otherwise that field produces no group and
outer coverage records `source_local_fact_representation_incomplete` once.

## IDs, conflicts, and shared report core

The provider-neutral research-object ID is stable for the same selection. A
source ID is stable when that source's canonical exact-source material is
unchanged. An unaffected ordinary fact ID is stable when its complete fact
payload is unchanged. No global partial-to-combined fact or claim-ID promise
exists. When a previously ordinary comparison fact enters or leaves a conflict
group, its fact ID deterministically migrates because the conflict group is part
of its payload.

The unchanged shared core owns the section-status priority:

```text
available -> conflicting_sources -> coverage-derived status
```

Conflict-tagged facts are not publishable claims. Other lawful facts in the same
section keep that section `available`. Existing Wikidata
`WIKIDATA_SELECTOR_PRIVATE_OWNER_KEYS` apply without modification to the G11C
combined and Wikidata-partial presets.

The private preset is `selected_igdb_wikidata_profile_v1`. It owns exact IGDB
and Wikidata source slots, G11C scope-owner slots, the three conflict-owner pairs,
and 26/15/11 total and publishable draft caps for combined/IGDB-partial/
Wikidata-partial publication. Model extraction has four fixed source-local slots:
three existing IGDB summary/storyline slots and one Wikidata description slot.

## Model boundary and outer export

A successful publication makes exactly two OpenAI Responses calls: one extraction
and one primary-fact selection. Both use `store=False`, no tools, no browsing, no
repair, no retry, and no third call. The extractor prompt version is exactly:

```text
openai-research-selected-igdb-wikidata-profile-fact-extractor-v1
```

The existing nested `automatic_research_report_v1` report remains unchanged.
G11C wraps it in the operation-specific
`selected_igdb_wikidata_research_report_v1` JSON object containing exactly
`schema_version`, `selection_binding`, `source_coverage`, `conflict_groups`,
`report`, and `markdown`. The outer Markdown owns source coverage and unresolved
differences and ends with the exact nested report Markdown. Downloads expose the
outer Markdown/JSON while the report and evidence views use the nested report.

## Capability truth and frontend boundary

Python and TypeScript freeze the same runtime reason codes and explanations.
Combined selectable matches use
`current_igdb_wikidata_profile_report_in_technical_preview` and state that the
combined exact-ID/exact-QID report is available only after explicit combined
selection. Every supported selectable identity remains
`report_generation_ready: false` with
`explicit_generate_preflight_required`: the explicit Generate action must still
complete current provider, source, identity, guard, and binding preflight.
Nonselectable identities use `identity_not_selectable`; an otherwise selectable
unsupported combination uses `runtime_report_not_supported`.

The frontend exposes the action only for the current compatible two-member
selection. It fails closed on malformed response structure, binding, source order,
coverage, conflict ordering/locators, nested relationships, prompt version, or
two-call metadata. The focus-managed difference inspector returns focus to its
opener. Current-response continuity is retained only for the exact compatible
selection key.

## Explicit exclusions and delivery

This slice adds no G11D, primary-route cutover, agent assistance, third source,
Steam binding migration, WebExtension change, public report-schema migration,
analysis change, persistence/history, Project Record integration, live-provider
acceptance, credential or `.env` inspection, remote feature branch, PR, tag, or
Release. Delivery uses one local-only feature branch and direct fast-forward
`main` delivery only after all required static, unit, integration, frontend,
Chrome, Edge, 320/390/640 CSS-pixel, and real Chrome 200% gates pass.

## G11C.1 current-runtime follow-through

The statements above retain G11C delivery-time truth. [Phase 6G-G11C.1 —
Technical-Preview Report-Handoff and Selection-Invalidation Closure](../reports/phase_6g_g11c_1_technical_preview_report_handoff_and_selection_invalidation_closure.md)
later makes only two frontend lifecycle corrections. First, an eligible explicit
IGDB-only preview selection reuses the existing G4 operation and shared presenter;
it creates no new API operation, source, schema, or model call. Second, only the
current combined operation envelope category `source_identity_mismatch` now clears
the volatile selection, aggregate result, prior report, and inspectors, preserves
input values, and requires a new Resolve/Select with focus recovery. Ordinary
failures preserve compatible continuity, and a successful `igdb_partial` or
`wikidata_partial` remains a successful replacement. Inventory stays exactly 23
operations and 22 health capabilities; G7.1 stays primary and G11D stays gated.

## G11D current-runtime follow-through

[G11D](phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
later reused this exact combined/partial operation from the ordinary provider-
neutral route. G11C source-local reacquisition, partial-publication, conflict,
schema, and current-response rules remain unchanged. A Steam binding on a
combined selection still produces the separate existing IGDB + Steam report and
does not add Wikidata to that report.
