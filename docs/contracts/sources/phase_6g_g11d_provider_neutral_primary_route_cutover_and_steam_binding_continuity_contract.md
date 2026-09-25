# Phase 6G-G11D — Provider-Neutral Primary-Route Cutover and Steam-Binding Continuity

## Classification, authority, and implementation status

Classification:

```text
frontend-led bounded runtime
+ narrow backend capability/error-semantics alignment
+ ordinary primary-route migration
+ zero new API operation
+ zero new report source
+ zero public successful-report schema change
```

The implementation baseline is GitHub pushed `main`:

```text
SHA:
21777ff325c09699586767d89cead59471ea1a2c

Title:
docs: record Phase 6G-G11C.1 push status

Tree:
8abac19a05db82c3bde8e5208ac3b7d9eea62f32

Sole parent:
84a55cacdcdca821aa75c6286db19c1336c1f4b6
```

This contract is read after the current authorities for:

- G7/G7.1 primary-route information architecture;
- G9B and G9B.2 Steam Store binding and browser continuation;
- G10B bounded bilingual player-feedback direct and browser-continuation reports;
- G11A provider-neutral game-match aggregation and volatile selection;
- G11B/G11B.1 exact-QID Wikidata profile reporting and linked-item labels;
- G11C combined/partial IGDB + Wikidata report foundation; and
- G11C.1 technical-preview report-handoff and selection-invalidation closure.

At this baseline:

```text
23 FastAPI method/path operations
22 health capabilities

G11A closed
G11B / G11B.1 closed
G11C / G11C.1 closed

ordinary G7.1 primary route not yet cut over
```

This document freezes the G11D implementation contract. It is not evidence that
G11D is already implemented. Runtime capability exists only after a separately
approved implementation, complete verification, direct fast-forward delivery, and
final authority read-back.

If GitHub pushed `main` moves before implementation begins, implementation must
stop before any branch, worktree, file, commit, merge, or push action. The changed
paths from this baseline to the new pushed `main` must be inspected before the
contract can be applied.

---

## 1. User problem and shipped user story

The runtime already supports:

- provider-neutral IGDB/Wikidata match aggregation;
- explicit volatile selection of one game match;
- IGDB-only profile reports through G4;
- Wikidata-only profile reports through G11B/G11B.1;
- combined or one-source-partial IGDB + Wikidata profile reports through G11C;
- exact IGDB + Steam Store + bounded bilingual player-feedback reports through
  G10B direct and browser-continuation paths.

Those capabilities are split across two product paths:

1. the ordinary `Research a game` route remains provider-specific and
   IGDB-oriented; and
2. the Advanced technical preview owns a separate provider-neutral search,
   selection, and profile-report lifecycle.

The user therefore still encounters database-specific decisions before selecting
the game.

G11D ships this ordinary journey:

```text
Enter one game name
→ Search games
→ inspect unified game matches
→ Select one game
→ Generate profile report
→ optionally bind Steam when the selected game contains an exact IGDB member
→ Generate a separate Steam-backed player-feedback report
→ inspect evidence
→ download current-response Markdown or JSON
```

The user selects a game, not a database.

---

## 2. Hard product boundaries

G11D must preserve:

```text
exactly 23 FastAPI method/path operations
exactly 22 health capabilities
```

G11D adds no endpoint.

G11D preserves all successful public request and response schemas for:

- G4 IGDB-only profile report;
- G11B/G11B.1 Wikidata-only profile report;
- G11C combined/partial profile report;
- G9B/G9B.2 IGDB + Steam Store compatibility paths;
- G10B direct bilingual player-feedback report;
- G10B browser-continuation player-feedback report;
- `automatic_research_report_v1`;
- `general_game_report_v1`;
- G11C outer export; and
- current-analysis schema `3c.3`.

G11D does not add:

- a new profile source;
- a new Steam source;
- Wikidata-only Steam-backed reporting;
- a true IGDB + Wikidata + Steam combined report;
- source discovery or automatic Steam matching;
- agent assistance;
- a third OpenAI call;
- model tools or web access;
- retry, repair, or fallback models;
- report persistence or history;
- automatic-report Project Records;
- authentication, deployment, or multi-user behavior;
- live-provider acceptance;
- a pull request, tag, or GitHub Release unless separately and explicitly
  specified.

G11D remains current-response-only.

---

## 3. One ordinary provider-neutral identity owner

### 3.1 Authoritative selected identity

After G11D, the ordinary `Research a game` route has exactly one game-identity
authority:

```ts
SelectedGameIdentity
```

It retains the existing G11A semantics, including:

```text
selectedMatchId
displayTitle
matchClassification
sourceReferences
igdbId
wikidataQid
selectionRevision
aggregationRevision
explicitUserConfirmation
capabilities
```

The selected identity remains:

```text
React process memory only
no URL state
no history state
no localStorage
no sessionStorage
no IndexedDB
no Project Record
no backend selection registry
no report history
```

The implementation may use an App-owned hook, controller, or workspace component.
The component name is not contractual. The contractual rule is that there is one
mounted state owner for:

- aggregate search input;
- aggregate request/result;
- selected identity;
- selection revision;
- profile-report target and current result;
- Steam binding and handoff;
- Steam-backed current result; and
- terminal identity invalidation.

No second interactive provider-neutral search/select/report owner may remain in
Advanced tools.

### 3.2 Stateless authority disclosure

The backend does not store historical G11A aggregation responses or selected
identities.

Frontend-selected match IDs, aggregation revisions, selection revisions, and
member references remain stateless request bindings. Report services continue to
perform their existing fresh exact-source validation.

G11D must not claim that the backend:

- persisted the prior match response;
- proved that a submitted record appeared in a historical response;
- revalidated historical aggregation completeness; or
- created an identity registry.

---

## 4. Ordinary primary-route search

### 4.1 Search action

The ordinary route shows one game-name form with the primary action:

```text
Search games
```

The action sends exactly one existing aggregate request:

```text
POST /api/game-identities/matches/resolve
```

The ordinary route must not fan out from React into separate IGDB and Wikidata
name-search operations.

The current aggregate request may retain its existing bounded advanced hints:

```text
preferred language
platform
region
release or edition context
```

Search sends no report request.

### 4.2 Unified results

Successful search renders the existing provider-neutral match model, including:

- display title;
- source coverage badges;
- match classification;
- deterministic match reasons;
- ambiguity or relation notes;
- exact provider candidate links;
- provider-local status;
- optional original-record disclosures; and
- truthful profile-report capability.

Provider completion order is not ranking, confidence, truth priority, or source
quality.

No match is automatically selected.

### 4.3 Select action

Each selectable match exposes one action:

```text
Select <display title>
```

Selection:

- sends zero report requests;
- creates one new monotonic `selectionRevision`;
- freezes the match's exact member references;
- replaces any prior selected identity;
- clears incompatible profile-report state;
- clears all Steam binding, pairing, handoff, and Steam-result state; and
- moves focus to the selected-game summary.

A same-title selection is still a new identity instance when the match or
selection revision changes.

---

## 5. Selected-game summary and actions

The ordinary selected-game summary displays:

- selected display title;
- selected source coverage;
- match classification;
- profile-report source combination;
- Steam eligibility;
- `Change game`;
- `Clear game research`;
- `Use selected game for Manual research`; and
- the appropriate explicit Generate actions.

Provider-native IDs, match ID, aggregation revision, and selection revision may
appear inside an optional technical disclosure. They are not the default product
headline.

### 5.1 Change game

`Change game`:

- preserves the current search input;
- preserves the latest aggregate match result;
- clears the selected identity;
- clears profile-report state;
- clears Steam binding, pairing, handoff, and Steam-result state; and
- returns focus to the unified match list.

It sends zero requests.

### 5.2 Clear game research

`Clear game research`:

- clears game-name and advanced search inputs;
- clears the aggregate result;
- clears selected identity;
- clears both report families;
- clears Steam binding and handoff;
- closes inspectors;
- returns the ordinary state to its initial search-ready state; and
- sends zero requests.

It does not delete Manual research candidate work, Custom Analysis state, Project
Records, or browser drafts.

---

## 6. Profile-report dispatch

The ordinary route exposes one action:

```text
Generate profile report
```

The user does not choose the report provider.

Frontend dispatch is determined only from the exact selected membership:

| Selected identity | Existing operation |
| --- | --- |
| IGDB-only | G4 — `POST /api/research-reports/igdb-game-profile` |
| Wikidata-only | G11B — `POST /api/research-reports/wikidata-game-profile` |
| IGDB + Wikidata | G11C — `POST /api/research-reports/igdb-wikidata-game-profile` |
| Non-selectable or unresolved | No Generate action |
| Manual entered title | No automatic profile report |

Selection sends zero report requests. Generate sends exactly one request to the
selected operation.

The selected summary states the exact profile source scope:

```text
IGDB profile
Wikidata profile
IGDB + Wikidata profiles
```

The action label remains provider-neutral.

### 6.1 Existing requests remain exact

G4 continues to receive only its existing request:

```json
{
  "igdb_id": 1942,
  "selected_title": "Synthetic Quest",
  "research_object_revision": 3
}
```

G11B continues to receive its existing exact-QID selected-match request.

G11C continues to receive its existing stateless two-member selected-match
request.

G11D does not add provider-neutral fields to G4, G11B, or G10B public request
models.

---

## 7. Steam eligibility is a temporary compatibility boundary

### 7.1 Eligibility matrix

The existing Steam-backed G10B report is available only when the provider-neutral
selection contains an exact IGDB member:

| Selected identity | Profile report | Existing Steam-backed report |
| --- | --- | --- |
| IGDB-only | G4 | Available |
| Wikidata-only | G11B | Deferred |
| IGDB + Wikidata | G11C | Available through the selected exact IGDB member |
| Non-selectable/manual | Unavailable | Unavailable |

This is a G11D compatibility boundary for the already shipped IGDB-rooted
G9B/G10B architecture. It is not a permanent product principle.

### 7.2 Wikidata-only disclosure

For a Wikidata-only selected game, the UI must state:

```text
The Wikidata-only profile report is available.

Steam-backed reporting currently requires an IGDB member because the shipped
Steam report reacquires an exact-ID IGDB profile before collecting Steam Store
and player-feedback sources. Wikidata-only Steam attachment is a separately
gated follow-through.
```

The wording may be shortened only if it preserves all of these facts:

- the Wikidata profile report is currently available;
- Steam reporting is currently unavailable for that selection;
- the limitation comes from the shipped report contract;
- the limitation is deferred, not permanent; and
- no new Steam report is silently implied.

### 7.3 Combined-selection disclosure

For an IGDB + Wikidata selected game, the profile and Steam-backed reports remain
separate source combinations.

The UI must state:

```text
This Steam-backed report uses the selected game's exact IGDB member plus Steam
Store and bounded player-feedback sources.

It is separate from the IGDB + Wikidata profile report. It does not include,
replace, discard, or silently merge the Wikidata profile Source Record.
```

G10B must never be relabeled as a three-source or four-source combined report.

---

## 8. Provider-neutral Steam binding

### 8.1 Private binding model

G11D owns this frontend-private model or a semantically exact immutable
equivalent:

```ts
interface ProviderNeutralSteamBinding {
  selectedMatchId: string;
  aggregationRevision: string;
  selectionRevision: number;

  igdbMemberRecordId: string;
  igdbId: number;
  selectedIgdbTitle: string;

  steamAppId: number;
  steamExpectedTitle: string;
  bindingRevision: number;
}
```

The binding is not a public backend model.

### 8.2 Field authority

| Field | Authority |
| --- | --- |
| `selectedMatchId` | Current selected provider-neutral game |
| `aggregationRevision` | Current aggregate-response context |
| `selectionRevision` | Prevents same-title or stale-selection reuse |
| `igdbMemberRecordId` | Exact selected IGDB member |
| `igdbId` | Existing G10B exact-source acquisition authority |
| `selectedIgdbTitle` | Existing G10B fresh title-binding context |
| `steamAppId` | Explicit analyst-selected Steam product |
| `steamExpectedTitle` | Explicit analyst-reviewed Store title |
| `bindingRevision` | Steam request, handoff, and result lifecycle |

The binding must not contain or claim:

- backend historical aggregation verification;
- Wikidata evidence;
- automatic Steam discovery;
- a source-quality score;
- a report result;
- persistence; or
- provider truth priority.

### 8.3 Review and confirmation

Steam binding remains an explicit two-step local action:

```text
Review Steam binding
→ Confirm Steam binding
```

Review and Confirm send zero network requests.

Confirmation creates a new monotonic `bindingRevision`.

The frontend projects the private binding into the existing G10B public request:

```ts
{
  igdbId: binding.igdbId,
  selectedTitle: binding.selectedIgdbTitle,
  steamAppId: binding.steamAppId,
  steamExpectedTitle: binding.steamExpectedTitle,
  researchObjectRevision: binding.bindingRevision
}
```

No QID, selected match ID, aggregation revision, or member record ID is added to
the G10B public request.

---

## 9. Two explicit report families

G11D preserves two user-visible report actions:

```text
Generate profile report

Generate Steam-backed player-feedback report
```

Confirming a Steam binding must not hide or replace the profile action.

### 9.1 Current-response owners

The ordinary research state may own at most these two current responses:

```ts
profileResult:
  SelectedIgdbAutomaticResearchReportRunData
  | SelectedWikidataAutomaticResearchReportRunData
  | SelectedIgdbWikidataAutomaticResearchReportRunData
  | null

steamResult:
  SelectedIgdbSteamPlayerFeedbackResearchReportRunData
  | SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData
  | null
```

These are two current results, not history.

### 9.2 Visible result family

Only one shared automatic-report presenter may be visible at a time.

When both results exist, expose local actions such as:

```text
Review profile report
Review Steam-backed report
```

Switching result family:

- sends zero requests;
- preserves selected identity;
- preserves Steam binding;
- preserves both current results;
- closes the currently open inspector;
- selects the target family's default lawful tab or retained lawful tab;
- updates focus predictably; and
- writes no URL, history, or browser storage.

No duplicate report headings, inspector IDs, or conflicting DOM ownership may be
rendered.

---

## 10. Result compatibility keys

Result compatibility must check operation family and full current binding. Title
alone is never sufficient.

### 10.1 IGDB-only profile key

```text
profile:igdb
selectedMatchId
aggregationRevision
selectionRevision
igdbMemberRecordId
igdbId
selectedIgdbTitle
```

### 10.2 Wikidata-only profile key

```text
profile:wikidata
selectedMatchId
aggregationRevision
selectionRevision
wikidataMemberRecordId
wikidataQid
selectedTitle
requestedLanguage
```

### 10.3 Combined profile key

```text
profile:igdb-wikidata
selectedMatchId
matchClassification
aggregationRevision
selectionRevision
requestedLanguage
exact ordered member references
```

### 10.4 Steam-backed key

```text
steam:player-feedback
selectedMatchId
aggregationRevision
selectionRevision
igdbMemberRecordId
igdbId
selectedIgdbTitle
steamAppId
steamExpectedTitle
bindingRevision
```

An IGDB result cannot appear for a Wikidata-only or combined selection. A
Wikidata result cannot appear for an IGDB-only or combined selection. A combined
result cannot appear for a single-source selection. A Steam result cannot appear
for another binding revision, IGDB member, selected match, or Steam product.

Fact IDs and claim IDs are never compatibility authority.

---

## 11. State transition and invalidation matrix

### 11.1 Primary state transitions

| Event | Aggregate result | Selection | Profile result | Steam binding/result/handoff |
| --- | --- | --- | --- | --- |
| Search-input edit | Clear | Clear | Clear | Clear |
| Advanced search-hint edit | Clear | Clear | Clear | Clear |
| New Search | Replace or clear | Clear | Clear | Clear |
| Select another match | Preserve | Replace | Clear | Clear |
| Same-title reselect | Preserve | New revision | Clear | Clear |
| Change game | Preserve | Clear | Clear | Clear |
| Clear game research | Clear | Clear | Clear | Clear |
| Ordinary shell navigation | Preserve | Preserve | Preserve | Preserve |
| Ordinary profile failure | Preserve | Preserve | Preserve compatible result | Preserve |
| Profile success | Preserve | Preserve | Replace profile family | Preserve Steam family |
| Ordinary Steam failure | Preserve | Preserve | Preserve | Preserve compatible binding/result |
| Steam success | Preserve | Preserve | Preserve profile family | Replace Steam family |

A pending or failed run does not create history.

### 11.2 Whole-selection identity invalidation

A response proves the selected game is invalid when fresh exact-source validation
fails for the selected profile identity.

Whole-selection invalidation includes:

- G4 fresh exact-ID IGDB selected-title or selected-game mismatch;
- G11B fresh exact-QID Wikidata selected-title or QID scope mismatch;
- G11C source-local member drift;
- G11C explicit cross-source relation contradiction;
- G10B fresh exact-ID IGDB member mismatch with the selected provider-neutral game.

Required atomic transition:

```text
invalidate pending aggregate/report revisions
abort current profile and Steam requests
clear aggregate result
clear selected identity
clear profile result
clear Steam binding
clear Steam result
clear browser grant, pairing, handoff, and capsule state
close all inspectors
preserve the current game-name input
require Search games and Select again
focus Search games
announce bounded recovery
```

Suggested recovery message:

```text
Fresh source identity no longer matches the selected game.
Search games and select again.
```

Provider-private or upstream prose must not be displayed.

Manual research candidate work is not deleted.

### 11.3 Steam-binding-only invalidation

The selected game remains valid but the Steam binding becomes invalid when:

- the Steam AppID or expected title no longer matches the accepted product page;
- the browser-captured page identifies another Steam product;
- the submitted pairing or capsule belongs to another binding revision;
- the browser handoff uses another AppID; or
- Store title identity fails while the selected exact IGDB member remains valid.

Required transition:

```text
preserve aggregate result
preserve selected identity
preserve profile result
clear Steam binding
clear Steam result
clear Steam grant, pairing, handoff, and capsule state
restore or retain bounded Steam AppID/title inputs for review
focus Steam binding controls
announce Review and Confirm again
```

It must not force a new game search.

### 11.4 Ordinary Steam failure

The following do not clear a valid binding:

- source timeout;
- rate limiting;
- ordinary upstream failure;
- review-pair unavailability;
- ordinary invalid response;
- report-provider failure;
- busy;
- client network failure; or
- user cancellation.

The binding, compatible current Steam result, and retry action remain.

### 11.5 Age-gate continuation

`source_age_gate_required` preserves:

- selected identity;
- profile result;
- Steam binding;
- compatible Steam result; and
- explicit retry or browser-continuation eligibility.

It exposes the existing bounded workflow:

```text
Prepare browser handoff
→ Open Steam page for manual verification
→ user completes provider steps
→ extension explicitly sends current page to GMI
→ React submits through the existing G10B browser operation
```

GMI must not:

- follow the age-check redirect;
- automate a challenge;
- import Cookie, account, session, payment, or history state;
- let the extension call FastAPI directly;
- retain the raw capsule; or
- make the browser continuation a generic page connector.

---

## 12. Narrow backend error-semantics alignment

The unified frontend lifecycle must not infer identity scope from error prose.

G11D therefore aligns only selected-source identity errors while preserving
successful request and response models.

### 12.1 Exact categories

| Condition | Category | Field | Frontend result |
| --- | --- | --- | --- |
| G4 fresh selected IGDB mismatch | `source_identity_mismatch` | `selected_title` or `igdb_id` | Whole selection invalid |
| G11B fresh selected Wikidata mismatch | `source_identity_mismatch` | `selected_title` or `wikidata_qid` | Whole selection invalid |
| G11C member or relation mismatch | existing `source_identity_mismatch` | existing exact field | Whole selection invalid |
| G10B fresh selected IGDB mismatch | `source_identity_mismatch` | `selected_title` or `igdb_id` | Whole selection invalid |
| Steam Store AppID/title mismatch | `source_identity_mismatch` | `steam_app_id` or `steam_expected_title` | Binding only invalid |
| Browser page/pairing mismatch | `source_identity_mismatch` | exact Steam binding field | Binding only invalid |
| Malformed client request | `research_report_input` | malformed field | Run failure, not a fresh-source verdict |

Where an existing error envelope supports an optional field, that field must be
populated deterministically.

### 12.2 Compatibility boundary

This alignment:

- changes no successful response;
- adds no operation;
- changes no Source Record, fact, claim, report, or export;
- adds no provider call;
- adds no retry or fallback;
- does not expose validation detail; and
- does not reinterpret ordinary provider/source failures as identity mismatch.

G9B/G9B.2 remain API-compatible compatibility paths. G11D ordinary product
behavior uses current G10B direct/browser hierarchy.

---

## 13. Manual research handoff

### 13.1 Explicit action only

Selecting a provider-neutral game does not automatically rewrite Manual research.

The selected summary exposes:

```text
Use selected game for Manual research
```

The search form preserves a zero-request fallback:

```text
Can't find the right game?
Use entered title for Manual research
```

Both actions are explicit and send zero provider/report requests.

### 13.2 Exact private handoff

The cross-surface scope is exactly:

```ts
interface ManualResearchGameScope {
  title: string;
  scopeRevision: number;
}
```

No other identity field crosses into Manual research.

The handoff must exclude:

- QID;
- IGDB ID;
- match classification;
- match ID;
- aggregation revision;
- source references;
- capability codes;
- provider descriptions;
- provider links;
- Steam binding; and
- report results.

### 13.3 Revision and association

- Repeated activation for the same selection revision may idempotently focus the
  current manual scope.
- A new selection revision, even with the same title, creates a new
  `scopeRevision`.
- A newly confirmed entered title creates a new `scopeRevision`.
- Existing nonempty candidate work is preserved.
- Existing Manual Intake association rules remain authoritative.
- A nonempty unbound or stale workspace does not silently adopt the new title.
- Explicit reassociation or file-only continuation remains available.
- Custom handoff still carries only title and research objective when the current
  association permits it.
- Provider metadata never becomes Custom Analysis input or evidence.

### 13.4 Later identity invalidation

If the automatic selected identity later becomes invalid:

- existing Manual research candidate work remains;
- an already explicit analyst title scope remains analyst-supplied context;
- that scope is no longer presented as the current automatic-report selection;
- a new selected game requires another explicit title-only handoff; and
- no candidate, browser draft, Custom result, or Project Record is deleted.

---

## 14. Provider-specific route compatibility

The backend retains:

```text
POST /api/game-identities/resolve
POST /api/game-identities/wikidata/resolve
```

G11D does not:

- delete them;
- redirect them;
- reinterpret their response;
- deprecate them at the API level;
- combine them automatically; or
- convert them into report evidence.

They remain available for:

- compatibility tests;
- isolated provider diagnostics;
- separately approved provider-specific tools; and
- exact-ID IGDB compatibility.

### 14.1 Ordinary provider-specific name search

The old provider-group name-search UI no longer owns the ordinary route.

The ordinary route must not maintain a second provider-specific candidate state
beside the provider-neutral aggregate state.

### 14.2 Exact IGDB ID compatibility

An isolated Advanced tool may retain:

```text
Exact IGDB ID compatibility
```

It may use the existing provider-specific exact-ID resolver and existing G4
profile operation.

It must:

- remain current-response-only;
- not create or replace the ordinary `SelectedGameIdentity`;
- not bind Steam;
- not change ordinary search results;
- not enter Manual research or Custom automatically;
- not create persistence; and
- clearly identify itself as a provider-specific escape hatch.

---

## 15. Advanced Game identity diagnostics

The current interactive:

```text
Advanced tools
→ Examples and technical demos
→ Game match technical preview
```

must not remain a second independent search/select/report owner.

G11D converts it to a read-only diagnostic surface such as:

```text
Game identity diagnostics
```

It displays the ordinary owner's current:

- aggregate request;
- provider status;
- provider records;
- unified matches;
- match reasons;
- ambiguity and relation notes;
- capability codes and explanations;
- selected identity;
- selection and aggregation revisions;
- current profile dispatch family; and
- Steam eligibility.

The diagnostic surface:

- sends zero search requests;
- sends zero report requests;
- has no Select action;
- has no Generate action;
- cannot clear or replace ordinary state;
- cannot create a second result owner;
- writes no URL or browser storage; and
- directs the user to `Research a game` when no ordinary diagnostic state exists.

The separate exact-ID IGDB compatibility tool may remain interactive, but it is
not part of diagnostics and is not a second ordinary identity owner.

---

## 16. Capability-code migration

Python and TypeScript must share exact closed unions and exact explanation maps.

### 16.1 Runtime report reason codes

```text
current_igdb_profile_report_on_primary_route
current_wikidata_profile_report_on_primary_route
current_igdb_wikidata_profile_report_on_primary_route
identity_not_selectable
runtime_report_not_supported
```

Exact explanations:

```text
current_igdb_profile_report_on_primary_route:
The exact-ID IGDB profile report is available after explicit IGDB-only selection
on the primary Research a game route.

current_wikidata_profile_report_on_primary_route:
The exact-QID Wikidata profile report is available after explicit Wikidata-only
selection on the primary Research a game route.

current_igdb_wikidata_profile_report_on_primary_route:
The combined exact-ID IGDB and exact-QID Wikidata profile report is available
after explicit combined selection on the primary Research a game route.

identity_not_selectable:
This identity is not selectable, so no report route is available.

runtime_report_not_supported:
No shipped report operation supports this selected source combination.
```

The following current technical-preview literals must not survive in current
runtime capability projection:

```text
current_wikidata_profile_report_in_technical_preview
current_igdb_wikidata_profile_report_in_technical_preview
technical_preview_no_report_handoff
combined_report_not_implemented
non_selectable_identity_has_no_report_support
```

Historical contracts may retain delivery-time wording.

### 16.2 Report-generation reason codes

```text
identity_not_selectable
runtime_report_not_supported
explicit_generate_preflight_required
```

Exact explanations:

```text
identity_not_selectable:
This identity is not selectable, so report generation is unavailable.

runtime_report_not_supported:
No shipped report operation supports this selected source combination.

explicit_generate_preflight_required:
An explicit Generate action must complete current provider, source, identity,
guard, and binding preflight before report publication.
```

### 16.3 Truth table

| State | `runtime_report_supported` | `report_generation_ready` | Generation reason |
| --- | ---: | ---: | --- |
| Selectable IGDB-only | `true` | `false` | `explicit_generate_preflight_required` |
| Selectable Wikidata-only | `true` | `false` | `explicit_generate_preflight_required` |
| Selectable strong/possible combined | `true` | `false` | `explicit_generate_preflight_required` |
| Selectable future unsupported combination | `false` | `false` | `runtime_report_not_supported` |
| Unresolved/non-selectable | `false` | `false` | `identity_not_selectable` |

`report_generation_ready == false` is not a button-disable signal. It records that
the explicit Generate action has not yet completed current provider, source,
identity, guard, and binding preflight.

Generate is enabled only when:

```text
current selected identity exists
identity_selectable is true
runtime_report_supported is true
selection revision is current
the applicable request is not pending
```

---

## 17. Request, API, source, model, and schema invariants

G11D keeps:

```text
23 FastAPI method/path operations
22 health capabilities
```

G11D must preserve:

- all existing route paths;
- all successful operation discriminants;
- all successful request bodies;
- `Cache-Control: no-store`;
- the 1 MiB successful report-envelope limit;
- IGDB token acquire/validate/query/revoke cleanup;
- Wikidata exact-QID and linked-label behavior;
- G11C sequential IGDB → Wikidata behavior;
- Steam Store and Steam Reviews bounded requests;
- G10B direct/browser source order and pair atomicity;
- one extraction plus one primary-fact selection call;
- exactly two successful `store=False` OpenAI Responses calls;
- no tools;
- no web;
- no retry;
- no repair;
- no fallback model;
- no third call;
- raw response and browser-capsule non-retention;
- `automatic_research_report_v1`;
- `general_game_report_v1`;
- G11C outer export;
- current-analysis `3c.3`;
- WebExtension production permissions and protocol;
- Project Records boundaries; and
- no report history.

Capability-code and selected-source error-category alignment are the only
approved backend semantic changes.

---

## 18. Focus, announcements, cancellation, and stale completion

### 18.1 Search and selection

- Initial mount remains health-only.
- Search focuses the unified results heading after a successful result.
- Selection focuses the selected-game summary.
- `Change game` focuses the match list.
- `Clear game research` focuses the game-name input or Search action.
- No operation writes the URL or browser storage.

### 18.2 Report execution

- Selection and binding confirmation send zero report requests.
- Pending prevents duplicate requests within the same family.
- Profile and Steam requests have independent AbortController and monotonic
  revision ownership.
- A stale response never replaces a current result.
- A successful result focuses the visible shared report heading.
- Ordinary failure preserves the compatible current result and lawful inspector
  state.
- A successful replacement closes the replaced family's inspector and resets its
  lawful result tab.
- Switching visible result family closes the current inspector and restores
  deterministic focus.

### 18.3 Identity recovery

Whole-selection mismatch:

- announces the bounded search-and-select recovery message;
- removes all selected-game Generate actions;
- prevents stale retry;
- focuses `Search games`.

Binding-only mismatch:

- announces Review and Confirm again;
- preserves the selected-game profile result;
- focuses the Steam binding controls.

Announcements must use category/field contracts, not provider message prose.

---

## 19. Verification contract

All automated verification remains offline and uses injected fake clients,
fixtures, and loopback-only browser infrastructure.

### 19.1 Backend and static gates — mandatory

Verify:

- exactly 23 operations;
- exactly 22 health capabilities;
- exact Python/TypeScript capability-code and explanation parity;
- exact selected-source error category and field mappings;
- G4/G11B/G11C/G10B successful model and schema parity;
- no new endpoint;
- public automatic-report schema hashes unchanged;
- G11C outer export schema unchanged;
- analysis `3c.3` unchanged;
- exactly-two-call and `store=False` contracts;
- no third call;
- no source request or prompt/budget expansion;
- no persistence/history edge;
- no unexpected WebExtension production change.

### 19.2 Primary identity frontend gates — mandatory

Test:

1. initial mount requests health only;
2. `Search games` sends exactly one aggregate request;
3. ordinary search sends no provider-specific name-search request;
4. unified matches render in deterministic response order;
5. selection sends zero report requests;
6. same-title reselect creates a new selection revision;
7. input edit invalidates aggregate, selection, reports, and Steam binding;
8. new Search clears selection and both result families;
9. `Change game` preserves aggregate result and clears selected work;
10. `Clear game research` clears the full ordinary game state;
11. Advanced diagnostics sends zero requests;
12. no URL/history/storage mutation occurs.

### 19.3 Profile dispatch gates — mandatory

Test:

- IGDB-only → exact existing G4 request;
- Wikidata-only → exact existing G11B request;
- combined → exact existing G11C request;
- one generic **Generate profile report** action;
- non-selectable match has no Generate action;
- operation-aware target keys;
- G11C combined and partial successes;
- ordinary failure preserves compatible profile result;
- successful rerun replaces only profile result;
- source identity mismatch invalidates the whole selection;
- profile result remains independent from Steam result.

### 19.4 Steam gates — mandatory

Test:

- IGDB-only Steam eligibility;
- combined Steam eligibility through its exact IGDB member;
- Wikidata-only deferred disclosure and no binding action;
- exact private binding model;
- Review/Confirm send zero requests;
- exact G10B public request projection;
- binding revision monotonicity;
- profile action remains available after binding;
- direct G10B success;
- 2/4/6 Source Record coverage behavior remains unchanged;
- age-gate eligibility;
- browser pairing and extension continuation;
- pairing/capsule capability isolation;
- binding-only mismatch;
- whole-selection IGDB mismatch;
- ordinary failure preserves binding and compatible Steam result;
- binding change aborts and invalidates stale Steam work only;
- selection change clears binding and all Steam work;
- no claim that G10B includes Wikidata.

### 19.5 Result-family gates — mandatory

Test:

- profile and Steam current results can coexist;
- only one shared presenter is visible;
- switching result families sends zero requests;
- family switch closes the current inspector safely;
- each family's downloads remain exact;
- clearing binding clears only Steam family;
- whole-selection invalidation clears both families;
- profile success preserves Steam current result;
- Steam success preserves profile current result;
- no cross-family result leakage.

### 19.6 Manual research gates — mandatory

Test:

- selecting a game does not automatically alter Manual research;
- explicit selected-title handoff;
- explicit entered-title fallback;
- exact title-only scope crossing;
- no provider metadata crossing;
- same selection revision handoff is idempotent;
- same-title new selection creates a new manual scope revision;
- candidate work survives scope changes;
- existing explicit association review remains;
- file-only continuation remains;
- no Custom, Project Record, evidence, or browser-draft contract expansion.

### 19.7 Provider-specific compatibility gates — mandatory

Test:

- provider-specific backend routes remain callable and unchanged;
- no old endpoint redirect or reinterpretation;
- exact-ID IGDB compatibility remains isolated;
- exact-ID compatibility does not change ordinary selection;
- exact-ID compatibility does not bind Steam;
- Advanced diagnostics has no Select or Generate action.

### 19.8 Repository-wide gates — mandatory

Run and pass:

```text
Ruff format check
Ruff lint
strict mypy over src and tests
focused Python tests
clean full pytest
hostile provider-variable full pytest
frontend typecheck
focused Vitest
full default-parallel Vitest
frontend production build
WebExtension typecheck
WebExtension full tests
WebExtension production build
WebExtension acceptance build
schema/hash/route/capability static gates
encoding/EOL/mode checks
secret/private-path scan
complete diff review
git diff --check
staged-tree and committed-tree parity
temporary-root/process/listener cleanup
```

No test may be weakened, skipped, retried, or given reduced assertions to obtain
a pass.

### 19.9 Browser acceptance — mandatory

Use fake/offline dependencies only.

Chrome must cover:

- IGDB-only ordinary search/select/profile report;
- Wikidata-only ordinary search/select/profile report;
- combined ordinary search/select/profile report;
- G11C one-source partial;
- profile and Steam result-family switching;
- combined selection + exact IGDB-member Steam binding;
- direct G10B;
- age-gate browser continuation;
- whole-selection mismatch;
- binding-only mismatch;
- ordinary profile and Steam failure continuity;
- Manual research explicit handoff;
- Game identity diagnostics zero-request behavior;
- exact-ID IGDB compatibility;
- Report/Evidence/Markdown/JSON;
- claim and conflict inspectors;
- exact downloads;
- keyboard-only operation;
- focus and live-region recovery;
- clean console;
- loopback-only network ledger;
- zero horizontal overflow, clipping, or button overlap;
- zero URL/history/storage mutation.

Edge must cover at least:

- IGDB-only primary path;
- Wikidata-only primary path;
- combined profile path;
- Steam direct or browser critical path;
- whole-selection mismatch;
- binding-only mismatch; and
- ordinary failure continuity.

Responsive browser gates are mandatory at:

```text
320 CSS px
390 CSS px
640 CSS px
```

Real Chrome page zoom at exactly `200%` is mandatory. The acceptance record must
identify how the zoom state was established or independently proven, exercise
profile and Steam flows at that zoom, and verify focus, downloads, console,
loopback traffic, overflow, clipping, and button overlap.

No live IGDB, Twitch, Wikidata, Steam, or OpenAI request is permitted by this
acceptance contract.

---

## 20. Documentation alignment

The G11D material delivery includes this subject contract and updates only
authority surfaces whose current statements change.

Likely current-authority owners include:

```text
README.md
PROJECT_HANDOFF.md
docs/architecture.md
docs/project-positioning.md
docs/demo_walkthrough.md
docs/history/milestone_history.md
docs/provider_neutral_game_match_aggregation_and_report_eligible_selection_planning.md
current G11A/G11C/G11C.1 contracts where a current-runtime follow-through is needed
```

Historical delivery-time statements must not be rewritten as though G11D existed
earlier. Use explicit current-runtime follow-through notes where needed.

Current documentation after G11D must state:

- ordinary `Research a game` is provider-neutral;
- users select a game, not a database;
- profile dispatch is IGDB-only → G4, Wikidata-only → G11B, combined → G11C;
- Steam-backed reporting currently requires an exact IGDB member;
- that Steam restriction is a temporary shipped-contract boundary;
- Wikidata-only Steam attachment remains separately gated;
- a combined selection's Steam-backed report does not contain Wikidata;
- Manual research receives only explicit title scope;
- Advanced identity diagnostics are read-only;
- provider-specific APIs remain compatible;
- inventory remains 23 operations / 22 capabilities;
- reports remain current-response-only;
- no live-provider acceptance occurred.

Do not claim:

- Wikidata-only Steam-backed reporting;
- true IGDB + Wikidata + Steam reporting;
- historical aggregation verification;
- automatic provider fallback;
- automatic Steam matching;
- source truth or quality scoring;
- report history or persistence;
- live-provider acceptance;
- deployment, auth, or multi-user operation.

---

## 21. Deferred and separately gated capabilities

G11D does not permanently reject broader Steam support.

The following remain eligible only through separate approval and contract work:

### Wikidata-only Steam attachment

A future slice may define:

```text
Wikidata profile
+ explicitly bound Steam Store
+ bounded player-feedback sources
```

It requires a new request, source-scope, report-budget, partial-failure,
identity-binding, browser-continuation, export, and acceptance contract.

### True IGDB + Wikidata + Steam report

A future slice may define one truthful multi-source report containing:

```text
IGDB profile
Wikidata profile
Steam Store
bounded Steam reviews
```

G11D does not approximate this by labeling G10B as a combined report.

### Other deferred work

Also outside G11D:

- agent-assisted matching;
- report persistence/history;
- refinement or regeneration;
- additional providers;
- automatic Steam discovery;
- source scoring;
- deployment/auth;
- multi-user collaboration;
- brand/logo/motion work; and
- Release creation.

---

## 22. Implementation decomposition and delivery

G11D is one atomic runtime slice.

Recommended local sequence:

```text
single ordinary state owner
→ primary aggregate search and selection
→ profile dispatch migration
→ Steam binding migration
→ direct/browser G10B continuity
→ profile/Steam result-family separation
→ Manual research explicit handoff
→ capability/error alignment
→ Advanced diagnostics conversion
→ exact-ID compatibility placement
→ documentation alignment
→ complete verification
```

A split delivery that leaves two ordinary identity owners or temporarily removes
the shipped Steam workflow must not be pushed to `main`.

One or more local material commits may be used, but they belong to one G11D
delivery and must produce one verified, runnable final material tree.

The default delivery path is:

```text
local-only feature branch
→ material implementation and contract
→ complete verification
→ material commit or commits
→ fast-forward-only merge into clean main
→ first main push and read-back
→ compact pushed-status correction
→ status commit
→ second main push
→ final native/direct/GitHub reconciliation
```

The compact pushed-status correction is limited to:

```text
PROJECT_HANDOFF.md
docs/history/milestone_history.md
```

Do not create:

- a remote feature branch;
- a pull request;
- a merge commit;
- a tag;
- a GitHub Release; or
- Release metadata.

The final delivery report must include exactly:

```text
Delivery was authorized, but no executable tag or Release contract was part of
this slice.
```

---

## 23. Readiness and approval boundary

Architecture readiness:

```text
Ready
```

Backend/source/report prerequisites:

```text
Ready
```

Frontend state-ownership and migration contract:

```text
Ready with frozen implementation details
```

Steam continuity:

```text
Ready within the existing IGDB-member compatibility boundary
```

Wikidata-only Steam attachment:

```text
Explicitly deferred; not permanently rejected
```

Overall verdict:

```text
Ready for a separately approved atomic G11D runtime implementation.
```

This contract does not itself claim runtime completion.

---

## 24. Implementation and delivery record

Implementation and verification completed from pushed `main`
`21777ff325c09699586767d89cead59471ea1a2c` (`docs: record Phase
6G-G11C.1 push status`), tree
`8abac19a05db82c3bde8e5208ac3b7d9eea62f32`, sole parent
`84a55cacdcdca821aa75c6286db19c1336c1f4b6`.

The material implementation makes `GameResearchWorkspace` the ordinary provider-
neutral state owner; retains read-only Advanced identity diagnostics and an
isolated exact-ID IGDB compatibility workspace; dispatches the existing G4,
G11B, G11C, and G10B operations; owns one private exact-IGDB-member Steam binding;
separates profile and Steam result families; narrows Manual research handoff to
title plus scope revision; and aligns private capability/error fields without
adding an API operation, health capability, public schema, source family,
persistence, history, dependency, lockfile, or WebExtension production change.
The loopback acceptance harness was extended only with fake Steam dependencies.

Verification passed:

- Ruff format and lint over 179 files and strict mypy over 179 sources;
- clean and seven-variable hostile full pytest: 1,641 tests in each run, plus
  143 focused contract/schema/capability/error tests; the only warning was the
  existing Starlette/httpx deprecation;
- frontend typecheck, 46-file / 793-test default-parallel Vitest, and 607-module
  production build; the demonstrated heavy GameResearch group alone has a local
  15-second timeout while the global five-second default, assertions, workers,
  parallelism, and zero retry remain unchanged;
- WebExtension typecheck, 12-file / 64-test Vitest, 13-module production build,
  and 15-module acceptance build with zero production diff;
- exact 23 method/path operations, 22 health capabilities, public schema hashes
  `15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671`
  and `664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`,
  existing private selected-report schema hashes, analysis `3c.3`, and lockfiles
  unchanged;
- fake/offline Chrome and Edge covered IGDB-only, Wikidata-only, combined,
  partial-provider, direct Steam, whole-selection mismatch, binding-only mismatch,
  ordinary-failure continuity, diagnostics isolation, exact-ID compatibility,
  Manual handoff, result-family switching, Report/Evidence/Markdown/JSON,
  inspectors, focus recovery, and clean consoles;
- Chrome and Edge 320/390/640 CSS-pixel gates had document/body scroll width
  equal client width; no clipping or button overlap was observed;
- real Chrome page zoom was user-established at exactly 200% and independently
  measured as DPR 2.5 with a 768 CSS-pixel viewport. Profile and Steam flows,
  keyboard-only search/select/navigation, focus return, inspectors, family
  switching, console, overflow, clipping, overlap, and exact Markdown/JSON blob
  downloads passed at that zoom. CDP recorded the exact `.md` and `.json`
  filenames after the higher-level blob-download event API did not surface them;
- page requests remained loopback-only. No live IGDB, Twitch, Wikidata, Steam,
  or OpenAI request, credential, `.env`, provider dashboard, or private artifact
  was used.

Direct fast-forward delivery and final two-push authority reconciliation are
recorded after execution in `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; those two status files own the material and
status commit identities, push read-backs, ahead/behind, cleanliness, remote-
feature-branch/PR absence, and tag/Release non-mutation facts so this contract
does not prestate delivery or create a self-referential commit identity.

## G11D.1 current-runtime follow-through

[Phase 6G-G11D.1 — Primary-Shell Trust Copy, Current-Authority Reconciliation,
and Header Layout Correction](../reports/phase_6g_g11d_1_primary_shell_trust_copy_authority_and_header_layout_correction.md)
corrects only the current shell description and responsive header presentation.
It states all three existing profile dispatches, keeps the exact-IGDB-member Steam
result separate, and prevents header/action/health collisions at supported widths
and real Chrome 200%. It changes no G11D state owner, operation, provider request,
source, successful report schema, persistence, history, or WebExtension behavior.
