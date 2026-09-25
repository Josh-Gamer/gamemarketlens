# Phase 6E-E5 provider-neutral progressive identity search contract

## Authority and decision lineage

Phase 6E-E4 was a web-only, read-only product and architecture decision. It was
not a repository implementation, commit, tag, Release, or milestone row. E4
selected one game-name entry with React-owned bounded fan-out over the two
already implemented provider-specific identity operations.

Phase 6E-E3.1 was a repository-external real-response diagnostic. It selected
**Result C — No minimal hardening eligible**. Its frozen observations were:

- `wbsearchentities` returned HTTP 200 with ten valid unique QIDs;
- the ten-entity full-claims response was 683,700 decompressed bytes and crossed
  the former 524,288-byte production cap;
- a first-five entity response stayed under that cap, but zero of those entities
  satisfied the E3 rich projection;
- the Hades item `Q59756366` was fifth in that frozen search;
- no repository file, provider-quality conclusion, or live acceptance changed.

E5 implements the separately approved E4 decision and supersedes only E3's
initial Wikidata discovery contract. E3 remains historical evidence that the
rich full-claims approach shipped and then failed the bounded real-Hades
compatibility question. E5 does not reopen E3.1 as a claims-parser diagnostic.

Later `Phase 6G-G3 — IGDB Existing-Response Candidate Disambiguation Presentation
Hardening` changes only how React presents already validated IGDB candidate fields.
It does not revise the E5 orchestration contract or either provider operation.

`Phase 6G-G4 — Selected IGDB Game-Profile Source-to-Automatic-Report MVP` also
leaves both identity operations unchanged. Explicit IGDB confirmation separately
creates one automatic-report-only volatile ID/title/selection revision in App;
manual or Wikidata confirmation does not. This value is not a change to the public
confirmed-identity shape, provider order, confirmation epoch/association, handoff,
draft, or persistence. Only a later explicit Generate action uses it to call the
independent exact-ID G4 source/report operation.

Later `Phase 6G-G7 — North-Star Primary Route and Advanced Tools Shell MVP`
recomposes the same single E5 identity owner into the default `Research a game`
path. Explicit IGDB confirmation exposes the G4 one-source scope on that path;
Continue focuses the scope without a request. Manual research and the optional
research objective move to the secondary Advanced area, but their state and
handoff ownership do not change. G7 adds no identity request, provider, search,
confirmation, source, API, persistence, URL/history, or browser-storage behavior.

Later [Phase 6G-G11](provider_neutral_game_match_aggregation_and_report_eligible_selection_planning.md)
became planning authority for normalized provider records, non-destructive game-
match aggregation, and provider-neutral selected identity. G11A first shipped that
owner in an isolated technical preview; G11B/G11B.1 added the exact-QID Wikidata
profile path and linked-item readability; G11C added combined/partial reporting.
[G11D](../sources/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
now supersedes E5/G7.1 ordinary-route ownership with one aggregate Search and one
provider-neutral selected identity. E5 remains historical authority for the two
bounded provider-specific identity services and its delivery-time workflow.

## E5/G7.1 delivery-time user workflow

At E5/G7.1 delivery, the `Research a game` primary route exposed this workflow:

```text
enter one game name
→ activate one Search
→ React starts Wikidata and configured IGDB independently
→ each source publishes its own status
→ each nonempty source group appears when that source completes
→ later nonempty groups append without reordering earlier groups
→ explicitly confirm one provider candidate or the entered title manually
→ for IGDB, optionally continue to the one-source profile scope and explicitly generate
→ or open Advanced → Manual research to revise the optional objective and prepare
  the existing approved-only Custom Analysis handoff
```

The primary surface has no IGDB-name, Wikidata-name, or analyst-confirmed radio
modes. It performs no search on mount, type, focus, blur, provider failure, or
objective edit. Native form submission and the `Search games` button invoke the
same action.

Historically, Phase 6F-F1 made this workflow the always-visible `Find and
confirm game` entry to the then-default Research Workspace. G7 retains that
single panel on the current `Research a game` primary route. Before the first
Search, provider status and the no-search explanation remain compact. Advanced →
Manual research reveals the existing intake workbench, while Advanced → Examples
and technical demos owns the two separate checked-in catalogues. No second game-
name input, search state, identity workflow, request trigger, provider orchestration,
confirmation path, or handoff path exists.

The static source roster is compile-time bounded to:

- Wikidata — credential-free community-maintained discovery;
- IGDB — optional configured identity helper.

There is no runtime provider registry, dynamic discovery, connector framework,
or new provider.

## React orchestration and progressive groups

One valid name Search starts exactly one frontend request to each current route:

```text
POST /api/game-identities/wikidata/resolve
POST /api/game-identities/resolve  (mode: name)
```

The requests have separate `AbortController` instances and publish independently;
there is no `Promise.all()` publication gate. One generation number invalidates
older work. New Search, input edit, confirmation, explicit cancel, exact-ID
action, reset, restore, successful handoff, inactive transition, and unmount
cancel the applicable pending requests. Late stale completions cannot mutate
provider state, result groups, confirmed identity, objective, storage, URL, or
navigation state.

A source receives an arrival sequence only when it completes with at least one
valid candidate. Nonempty groups append in completion order and never reorder.
Completion order records timing only; it is not a quality or relevance ranking.
Provider-internal order remains authoritative.

Empty, unavailable, failed, and canceled sources update only their own status and
do not create an empty result group. `identity_configuration` from the unchanged
IGDB operation is presented as IGDB unavailable rather than a global failure.
A completed group remains reviewable and confirmable when the other source is
empty, unavailable, failed, or canceled.

E5 performs no cross-provider deduplication, title merge, ID reconciliation,
provider precedence, unified ranking, scoring, automatic selection, or metadata
combination. Identical titles from Wikidata and IGDB remain separate candidates
in separate source groups.

### G3 existing-response IGDB presentation

For each already validated IGDB candidate, React keeps these existing values
visible on the card: source ID, game type, status, a fail-closed UTC first-release
year, and any version title, version-parent name, or parent-game name. Missing
release or relation values are stated without inference. Developers, publishers,
platforms, status notes, and the explicit confirmation action keep their existing
semantics.

A uniquely named native disclosure for each IGDB candidate presents the already
returned `alternative_titles`, `localized_titles`, `match_reasons`, and
`ambiguity_notes` in provider order. Opening or closing it performs no provider
request and writes no URL/history, browser storage, persistence, handoff, evidence,
or analysis state. The accompanying trust text describes IGDB/repository-projected
identity context, not independent verification, accepted evidence, or quality
scoring. The generic `About IGDB` link remains provider-wide and is not a
candidate-specific source-detail link.

G3 does not reorder either source groups or candidates, combine metadata across
providers, change confirmation, add scoring or automatic selection, or modify
`gameIdentity.ts`, `api.ts`, the public response, backend models, `IGDB_FIELDS`,
the IGDB query, transport, lifecycle, or routes.

### G7.1 provenance and current-route role correction

G3's generic-link statement remains the historical boundary at its delivery.
G7.1 later separates stable provider-wide `About Wikidata` and `About IGDB` links
from candidate-owned navigation. Wikidata candidates keep their exact QID anchor.
IGDB candidate provenance retains provider, source ID, and provider homepage and
adds `entity_url: string | null`. A non-null value is derived only from the current
provider-returned slug when it matches `[a-z0-9]+(?:-[a-z0-9]+)*`, yielding exactly
`https://www.igdb.com/games/<slug>`. Missing or safely non-linkable slugs publish
`null`; malformed or unsafe text retains the existing fail-closed projection. React
never substitutes the homepage for a missing record link and instead presents
neutral unavailable copy. Rendering these links makes no request, and they remain
provenance/navigation context rather than evidence, verification, or validation.

G7.1 also makes the current action roles explicit. The entered-title fallback is
inside the secondary `Can't find the right game?` disclosure. It and Wikidata
confirmation cancel stale search work, publish only the existing title/kind/revision
identity, keep the automatic-report selection null, and invoke App-owned, request-
free Advanced → Manual research navigation and heading focus. Only explicit IGDB
confirmation creates the existing exact-ID report selection, stays on the primary
route, and exposes request-free `Continue to profile report`; Generate remains a
separate explicit request. There is still no cross-provider aggregation,
reconciliation, ranking, fallback, or automatic selection.

## Advanced and manual paths

Collapsed `Advanced search options` contains preferred language, IGDB platform,
region, and release/edition hints, plus exact IGDB ID. Language is sent to both
name requests; the other hints are sent only to IGDB. Editing an advanced field
performs no request, invalidates the current result/identity generation, and
preserves the objective draft.

`Resolve exact IGDB ID` cancels the active name generation and calls only the
unchanged exact-ID mode of `POST /api/game-identities/resolve`. It publishes an
IGDB group through the same presentation and still requires explicit
confirmation. It never calls Wikidata.

For every locally valid game name, `Use “<title>” for manual research` is the
guaranteed credential-free terminal fallback inside the secondary disclosure. It
makes zero provider requests, cancels pending work, ignores late responses, uses
the normalized entered title, publishes `analyst_supplied`, and opens Advanced →
Manual research with the visible wording
`Analyst-confirmed — not externally verified`.

## Confirmation and objective ownership

Every provider candidate requires explicit local confirmation. Manual Intake owns
the separate volatile identity and objective values plus a private confirmation
instance and whole-candidate-workspace association:

```ts
interface ConfirmedGameIdentity {
  title: string;
  confirmationKind:
    | "analyst_supplied"
    | "igdb_candidate"
    | "wikidata_candidate";
  revision: number;
}

researchObjective: string
confirmationEpoch: number // workspace-local and monotonic
workspaceAssociation: { confirmationEpoch: number; title: string } | null
```

Provider confirmation publishes only title, confirmation kind, and revision. No
QID, IGDB ID, provenance, candidate metadata, raw envelope, epoch, or association
enters the parent identity value. `ManualIntakeWorkspace` increments its epoch only
for a new explicit non-null confirmation. Title and panel revision are not
association authority, so a new confirmation—including the same title—cannot
inherit prior candidate scope.

The objective is optional user-supplied research scope, not identity evidence,
accepted evidence, or provider input. It is capped at 500 JavaScript UTF-16 code
units, stays controlled and volatile, and is trimmed only at handoff. Objective
editing makes zero requests and does not revise or clear confirmed identity,
provider results, the epoch, or a current workspace association.

The first atomic candidate commit into an empty workspace associates with the
identity instance current at commit time. A first commit without identity is
Unbound. Adding to a nonempty Unbound or stale workspace preserves that state,
including for async import and Steam News-created drafts. Candidate work and any
prior association record survive `Change game` and other identity invalidation;
removing the final candidate clears the association. `Clear game setup` still
cancels pending provider work and clears identity inputs/results/objective, while
Reset also clears all candidate work and returns workspace scope to Empty.

## Manual Intake handoff and privacy

Confirmed identity, objective, confirmation epoch, and workspace association
remain outside Manual Intake browser draft v1, its dirty calculation, localStorage,
sessionStorage, IndexedDB, Project Records, and backend persistence. Successful
Restore clears identity/objective, replaces candidates as Unbound, and never infers
scope from saved values. Save, Replace, Clear, and association actions do not
serialize or unexpectedly mutate association. The applied-handoff lifecycle clears
identity/objective but retains prior association context; a later confirmation
therefore requires a fresh explicit association.

The existing handoff allowlist remains unchanged:

```text
handoffId
competitorFile
feedbackFile
competitorCount
feedbackCount
title
businessQuestion
```

When candidate mappings are associated with the exact current confirmation epoch,
`title` is its title and `businessQuestion` is the trimmed objective. Without a
confirmed identity, ordinary handoff remains available and both fields are empty.
With a current identity but Unbound/stale mappings, ordinary title-bearing handoff
is blocked: an accessible alertdialog can revalidate and update only the volatile
association, or `Continue file-only` explicitly sends both fields empty through
the same App overwrite path. The association is an analyst-controlled page-session
scope decision, not verification or evidence, and the action makes no network or
storage write. Approved-only fresh Files and counts are unchanged. No association
or provider metadata enters generated files, Custom requests, Project Records, D1,
current-analysis reports/exports, decision briefs, or accepted `cmp-*` / `fb-*`
evidence. G4's separate automatic-report-only object contains only confirmed IGDB
ID/title/revision and never uses this association or handoff. Custom still requires
a fresh Review Inputs action before Run.

## Lightweight Wikidata route migration

E5 retains the thirteenth operation and its exact path:

```text
POST /api/game-identities/wikidata/resolve
```

The strict local body still accepts only `game_name` and optional `language`
(default `en`). The route remains explicit, no-store, credential-free, volatile,
and protected by its own one-active guard.

One local resolve performs exactly one upstream GET:

```text
https://www.wikidata.org/w/api.php

action=wbsearchentities
format=json
formatversion=2
search=<normalized game name>
language=<normalized lower-case language>
uselang=<normalized lower-case language>
type=item
limit=5
maxlag=5
```

The fixed descriptive User-Agent, JSON/gzip headers, redirects disabled,
`trust_env=False`, no auth, no supplied cookies, no retry, no pagination, 5-second
stage timeout, 6-second overall monotonic deadline, and 131,072-byte decompressed
search cap remain frozen. `search-continue` is ignored. No `wbgetentities`,
related-label request, EntityData, SPARQL, Wikipedia, official-site, or Steam
request exists in this path.

The local response keeps its exact top-level data keys and projects at most five
candidates with exactly:

```text
candidate_id
source
wikidata_id
display_title
description
identity_provenance
requires_confirmation
```

`display_title` is the provider-returned plain-text discovery label.
`description` is optional plain-text discovery context. Neither field verifies a
canonical game nor infers class, release status, developer, publisher, platform,
official site, or Steam identity. E3 rich fields are absent rather than retained
as empty compatibility fields.

Rows require a valid QID and safe direct label. Missing or empty description
becomes `null`; an unsafe optional description becomes `null` and increments only
a count-based partial warning. Invalid row/QID/label is omitted. Unknown and HTML
display fields are ignored. First QID occurrence wins, original upstream order is
preserved, and there is no local relevance ranking. Candidate IDs are deterministic
from provider, normalized query, normalized language, original ordinal, and QID.

The route retains the safe `identity_input`, `identity_busy`,
`identity_rate_limited`, `identity_timeout`, `identity_upstream`, and
`identity_response_invalid` mappings. An empty/all-omitted search returns HTTP 200
with `identity_no_matches` and, when applicable, a count-only `identity_partial`
warning. It never produces IGDB credential categories.

## Stable boundaries

At its delivery, E5 left the local FastAPI surface at exactly thirteen method/path
operations. G2 later added only its checked-in catalogue/run pair as operations
fourteen/fifteen; G3 added none. G4 now adds only the selected exact-ID IGDB game-
profile report as the sole sixteenth operation. It adds no identity aggregator,
provider-list route, streaming, background job, identity provider, source
candidate, accepted `cmp-*` / `fb-*` evidence, current-analysis report/export field,
schema `3c.3` change, persistence, cache, history, auth, deployment, dependency, or
Streamlit/CLI parity work.

Later separately bounded report and browser-continuation slices bring the current
surface to exactly twenty method/path operations. G7.1 adds none: operations twelve
and thirteen retain their method/path ownership, and operations fourteen through
twenty remain unchanged.

G11A later adds only `POST /api/game-identities/matches/resolve` as operation
twenty-one. It coordinates the unchanged operations twelve and thirteen only inside
its isolated Advanced technical preview; this E5/G7.1 primary-route contract and
all provider request/query/field behavior remain unchanged.

G11B later adds `POST /api/research-reports/wikidata-game-profile` as operation
twenty-two. It performs a fresh exact-QID profile acquisition only after an
explicit preview-local Wikidata-only report action; it does not change this
identity search operation, its request, or its candidate response.

G11C later adds combined/partial reporting as operation twenty-three, and G11D
then promotes G11A aggregation into ordinary `Research a game`. Current React sends
one `POST /api/game-identities/matches/resolve` per explicit Search; it no longer
publishes provider groups independently. The underlying provider-specific routes,
queries, projections, and privacy boundaries documented here remain compatible.

The existing IGDB request count, fields/query, route, Model D token lifecycle,
guard/latch, ordering, status/taxonomy projection, no-store behavior, and optional
or experimental positioning are unchanged. G7.1's sole public identity correction
is the additive nullable candidate provenance `entity_url`; the envelope and every
other candidate field remain unchanged. A1
remains the sole current-analysis Source Candidate acquisition method; G4's
independent exact-ID IGDB profile is the sole automatic-report live source.
Accepted current-analysis evidence remains normalized current-run `cmp-*` / `fb-*`
created only by backend ingestion and normalization. Schema `3c.3`, deterministic
mock default, optional OpenAI
competitor-summary-only scope, D1, and D1.9 remain unchanged.

## Acceptance and remaining uncertainty

E5 permits only two live Wikidata upstream calls: one direct local-route Hades
case and one connected-browser Hades case. Each must be exactly one
`wbsearchentities` request, with zero entity, related-label, retry, or pagination
calls. The public compatibility target is `Q59756366` within the first five
results. No live IGDB, Twitch, Steam, credential, or `.env` access is part of E5.

Even a passing Hades case establishes only one bounded compatibility example.
Wikidata is community-maintained; broad search quality, identity reconciliation,
post-selection enrichment, provider precedence, and automatic information-to-
evidence conversion remain unvalidated and separately approval-gated. Future
providers and any post-selection metadata work require separate bounded approval.
