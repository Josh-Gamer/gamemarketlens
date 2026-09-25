# Phase 6G-G11C.1 — Technical-Preview Report-Handoff and Selection-Invalidation Closure

## Classification and authority

This is a frontend-only Advanced-tools runtime correction with fake/offline test
support and current-authority documentation. It adds no primary user story,
backend operation, provider, source, schema, model behavior, persistence edge, or
primary-route cutover. The exact starting GitHub pushed `main` is
`d730c0a28f919d003e47dba3c1265ed6776fc9ce`, titled
`docs: record Phase 6G-G11C push status`, with tree
`57b09fc05631761babdf4cba01f80e34862e5b54` and sole parent
`fe76538f308e204fb78277cc8aaa43e02e6ff049`.

G11C.1 closes two current technical-preview defects:

1. a selectable IGDB-only provider-neutral match truthfully advertised G4 support
   but had no preview-local Generate handoff; and
2. a fresh combined `source_identity_mismatch` was presented like an ordinary
   retryable report failure even though its volatile selection was no longer valid.

## Exact IGDB-only handoff

The workspace derives an IGDB report selection only when a selected identity and
its aggregate result exist, both `identity_selectable` and
`runtime_report_supported` are true, `source_coverage_available` is exactly
`["igdb"]`, classification is `single_source`, the IGDB ID is a positive safe
integer, and the Wikidata QID is `null`. The exact existing G4 client object is:

```ts
{
  provider: "igdb",
  sourceGameId: selected.igdbId,
  title: selected.displayTitle,
  selectionRevision: selected.selectionRevision
}
```

Selection sends no report request. **Generate IGDB-only report** calls only the
existing `POST /api/research-reports/igdb-game-profile` client, whose JSON remains
exactly `igdb_id`, `selected_title`, and `research_object_revision`. The response
remains `SelectedIgdbAutomaticResearchReportRunData` and is rendered by the shared
`AutomaticResearchReportResult` owner with the existing Report, Evidence,
Markdown, JSON, claim inspector, focus, and browser-local download contracts.

Compatibility is operation- and route-scoped in addition to the exact selected
identity key. IGDB keys include the route, selected match ID, aggregation revision,
selection revision, exact IGDB ID, and selected title. Wikidata keys include their
route, selected match ID, aggregation revision, selection revision, QID, and
requested language. Combined keys include their route, selected match ID,
classification, aggregation revision, selection revision, requested language, and
exact ordered member references. No fact or claim ID owns selection compatibility.

Pending disables duplicate Generate while retaining a compatible prior result.
Success atomically replaces it, resets to Report, closes the prior inspector,
announces completion, and focuses the result heading. Ordinary failure preserves
the selected identity, aggregate result, compatible same-operation report, tab,
and lawful inspector continuity. A first failure truthfully states that no report
was published. Input edit, new Resolve, selection change, Clear selected, Clear
preview, cancel, or unmount invalidates stale work through the existing revision
and AbortSignal ownership.

## Combined terminal identity invalidation

Only a current, non-stale response from
`research_report_igdb_wikidata_game_profile_run` whose envelope contains exact
category `source_identity_mismatch` triggers terminal invalidation. Field and
message prose are not authority. The lifecycle does not apply to ordinary source,
provider, busy, network, invalid-response, identity, or report errors; successful
`combined`, `igdb_partial`, and `wikidata_partial` responses are publications.

The terminal transition invalidates and releases match/report request ownership,
clears selected identity, aggregate result and envelope, prior report, target key,
report envelope/state, claim/difference inspector state and opener references,
resets the report tab to Report, clears the remembered Select-button target,
preserves current input values, and returns the match workspace to idle. It
announces the bounded recovery message:

```text
Fresh source identity no longer matches the selected game.
Resolve game matches and select again.
```

Focus then moves to **Resolve game matches**. No stale match card, Generate action,
prior report, inspector, upstream prose, URL/history/storage mutation, or late
invalidated completion survives. The user must issue a new Resolve and Select.
Every non-mismatch combined failure preserves the selected identity, aggregate
result, compatible report, retry action, and ordinary focus continuity. A partial
success replaces the prior compatible report normally.

## Frozen compatibility and boundaries

The primary G7.1 route, G4, G11B, G11B.1, and G11C backend/report contracts are
unchanged. The runtime remains exactly 23 FastAPI method/path operations and 22
health capabilities. Production Python under `src/game_market_intel/**`, public
automatic-report schemas, analysis `3c.3`, model prompts/calls, source projections,
capability reasons, dependencies, lockfiles, Environment configuration, and
WebExtension production remain byte-identical to the starting baseline. Successful
G4/G11B/G11C publications retain their existing exactly-two-call behavior.

G11D, provider-neutral primary-route cutover, Steam binding migration, agent
assistance, third sources, automatic retry/fallback, historical aggregation
verification, source truth/credibility claims, persistence/history, Project
Records, deployment, auth, and live-provider acceptance remain separately gated.
No IGDB, Wikidata, Steam, Twitch, or OpenAI live request; credential, `.env`,
provider dashboard, or private artifact access is authorized.

## Verification and browser matrix

Automated regression owns IGDB selection/no-request/action exclusivity, exact G4
request and AbortSignal, pending duplicate suppression, shared presenter/focus and
exact downloads, first and compatible-prior failure, retry, selection-revision and
input/Resolve/Clear invalidation, type-aware operation ownership, combined mismatch
with and without a prior report, category-only behavior across representative
fields, inspector clearing, safe announcement/focus recovery, ordinary combined
failure continuity, partial-success replacement, and existing G11B/G11C paths.

The fake loopback harness uses the existing G4 service for the IGDB-only path and
synthetic G11C services for combined success, ordinary failure, terminal mismatch,
and one-source partial success. Browser acceptance covers Chrome and Edge, exact
320/390/640 CSS-pixel reflow, clean console and loopback-only page traffic, the
shared views/inspectors/downloads, and mandatory real Chrome at exactly 200% zoom.
It is not live-provider acceptance.

## Delivery record

Delivery is direct fast-forward only from one local-only feature branch. The
material commit, tree, exact scope, complete automated/browser gate results, first
`main` push/read-back, compact status-only commit, second push, and final
native/direct/GitHub reconciliation are recorded in `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` after successful delivery. No remote feature
branch, pull request, merge commit, tag, GitHub Release, or Release metadata is
created.
## G11D current-runtime follow-through

[G11D](../sources/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
later superseded this Advanced-preview state owner with one ordinary provider-
neutral `Research a game` owner. It retains G11C.1's exact existing G4 request
reuse and compatible-result continuity while applying fresh profile-source
identity mismatch to the whole current selection.
