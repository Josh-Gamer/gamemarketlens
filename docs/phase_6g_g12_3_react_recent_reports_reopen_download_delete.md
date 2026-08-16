# Phase 6G-G12.3 — React Recent Reports / Reopen / Download / Delete

## Classification and starting authority

Phase 6G-G12.3 is a `frontend-only runtime slice`, `history-API-consuming`,
`nested-lazy Saved work feature`. It changes no backend production route, history
storage contract, provider/source/model request, public report schema, dependency,
package lock, or Vite configuration.

Implementation started from pushed `main`
`74bb7e36651f69164289a7a04e9751c10bc69a2e`, tree
`fce23c25c115ee158b8b9a6359908b1cb4ea59bb`, sole parent
`ed340cd1dfae67621a50eea09dd63dd22b966fb1`. Maintenance.10B material
`ed340cd1dfae67621a50eea09dd63dd22b966fb1` remains the delivery-graph
authority. G12.1 owns immutable global-latest-five storage and canonical bytes;
G12.2 owns eligible capture plus the unchanged list/read/delete API.

The runtime inventory remains exactly 26 FastAPI method/path operations and 26
health capabilities. The fixed v0.9 annotated tag, target, Release, latest state,
body, and assets remain historical authority and are not modified by this slice.

## Saved work information architecture

Saved work still has exactly two branches:

```text
Saved work
├─ Recent reports              Available
└─ Custom Analysis records     Available
```

Opening the overview is request-free. `Open Recent reports` and `Open Custom
Analysis records` are independent explicit actions. The former may issue only the
history API requests described below; the latter retains the existing Project
Records behavior. Neither storage model, root, API state, or UI state is merged.

Top-level Saved work re-entry always returns to the overview. Each visited leaf
remains mounted but hidden, preserving lawful settled state. The two leaves own
separate visited flags, opener refs, focus revisions, active state, and request
cancellation. Leaving Saved work aborts an active leaf request without opening the
last leaf automatically on return. No leaf state enters URL/history, localStorage,
sessionStorage, or IndexedDB.

## Nested-lazy ownership

G12.3 extends, rather than weakens, Maintenance.10B:

```text
App eager entry
├─ eager primary Research a game and automatic-report presenter
├─ lazy Saved work shell
│  ├─ lazy Recent reports leaf
│  └─ lazy Project Records leaf
└─ lazy Advanced tools shell and leaves
```

`SavedWorkWorkspace` owns a dynamic import of
`lazy/RecentReportsEntry.tsx`. The entry only forwards the default export.
History models, API code, workspace state, and history adapter are absent from
the Saved work shell and initial static closure. Project Records is absent from
the Recent reports owner, and Recent reports is absent from the Project Records
owner. There is no preload, hover/idle fetch, service-worker cache, or module-load
request.

## Strict history client and validation

`automaticReportHistory.ts` is independent of Project Records types. It freezes
all seven generation-operation/report-family pairs and defines exact typed list,
read, delete, metadata, lineage, retention, source-summary, and operation-metadata
contracts. Validated public workspace state is never represented as an open
`Record<string, unknown>`.

The list guard requires exact keys and operation, no more than five unique report
IDs, exact operation/family pairing, strict UTC timestamps, valid report/research-
object IDs, exact lineage shape, backend order (`saved_at DESC`, `report_id ASC`
tie break) through a microsecond-preserving normalized UTC sort key, and exact
`global_latest_five` retention/count relationships. It
rejects missing/extra keys, duplicates, overflow, malformed lineage, bad ordering,
and count drift. React never sorts, filters, groups, paginates, or repairs it.

The read guard requires exact keys and reuses the strict public validators in
`automaticResearchReport.ts`. Six ordinary families must carry the inner
`automatic_research_report_v1` export; only the combined family may carry the
`selected_igdb_wikidata_research_report_v1` outer wrapper. It validates:

- exact stored outer/ordinary Markdown, strict UTF-16-to-UTF-8 text, no BOM or
  CR, and one existing final LF;
- history/report identity, research object, title, and generation time;
- public/outer schema and report-contract versions;
- exact safe Source Record summaries, provider metadata, and derived twelve-
  section status counts;
- full, IGDB-partial, and Wikidata-partial combined selection, coverage,
  publication-mode, source-ID, and conflict relationships;
- exact operation-specific safe metadata for IGDB, Wikidata, combined, Steam
  direct/browser, and player-feedback direct/browser families;
- initial or `rerun_same_scope` lineage plus immutable latest-five retention.

Any failure rejects the whole detail. The UI does not expose unknown JSON, repair
the payload, fall back to Markdown-only, or fabricate current-run fields such as
coverage, source handoff, run metadata, or history capture.

`automaticReportHistoryApi.ts` calls only:

```text
GET    /api/research-reports/history
GET    /api/research-reports/history/{encoded_report_id}
DELETE /api/research-reports/history/{encoded_report_id}
```

Requests have no query, body, `Content-Type`, retry, fallback, provider endpoint,
Project Records endpoint, or download endpoint. Every operation forwards its
`AbortSignal`, requires an OK data response, and applies the strict data guard;
detail/delete responses are also bound to the exact requested report ID.

## Recent reports runtime

First explicit leaf mount performs exactly one list request. Each later explicit
leaf entry and the `Refresh` action performs one fresh list request while keeping
the component mounted. A selected settled detail remains visible until the fresh
list resolves. It is retained only while its ID remains active; eviction or
deletion closes the inspector, clears detail, resets Report-tab state, focuses the
list heading, and announces that the report is no longer in the active latest
five. There is no poll or timer-based refresh.

The list preserves backend order and displays 0–5 items with deterministic UTC
text, human-readable family, saved/generated times, report ID, and generation
number. Its header states `N of 5 active reports` and `Global latest-five
retention`; this is not per-game history.

The workspace distinguishes:

- an unconfigured root, with no root value or filesystem path disclosed;
- a configured empty history, limited to eligible successful selected-game
  reports and separate from demos/Custom Analysis;
- safe record corruption/unsupported errors with no partial detail;
- safe network/backend envelope errors;
- `cleanup_pending`, where active state remains available while filesystem
  cleanup is still pending.

Independent AbortControllers, monotonic sequences, selected report identity,
mounted state, and active state cover initial/manual/re-entry lists, A→B detail
races, eviction, delete/read conflicts, inactive state, and unmount. Late stale
responses cannot restore an evicted or deleted report.

## Shared evidence-first presenter

`AutomaticResearchReportPresenter` is a presentation-only core. The existing
`AutomaticResearchReportResult` remains the current-response adapter and retains
capture status, current operation scope, current coverage/source-handoff panels,
filenames, and wording. `HistoricalAutomaticResearchReportResult` exists only in
the Recent reports lazy closure and supplies read-only history/lineage,
operation-specific safe metadata, stored outer/ordinary JSON, and history
filenames. It never casts the history read response to a current-run result.

The historical Report and Evidence views use the strictly validated inner report.
The JSON view/download uses the exact stored public value: inner for ordinary
families and outer wrapper for combined reports. Player-feedback history shows
only pair status and safe counts; it never invents stratum projections.
Browser-assisted history states that the source family was browser-assisted and
that raw browser material was not retained; it never constructs a capsule,
pairing, or source-handoff object.

Every presenter requires an owner-specific `idPrefix`. Heading, tab, panel,
section/index, claim, Top-finding, inspector, coverage, and ARIA relationships are
derived from it. Primary research, checked-in demo, exact-ID compatibility, and
saved history therefore remain unique even when mounted but hidden. Keyboard tab
navigation and focus lookups stay local to their presenter.

Current selected-result wording now says that capture status is authoritative,
saved reports may be reopened from Saved work → Recent reports, browser storage
is unused, and raw provider/review/browser material is not retained. Existing
`Saved to automatic-report history`, `Current response only`, and `Current
response available; history save failed` statuses are unchanged. Checked-in demos
remain current-response-only and never enter history.

## Reopen, exact downloads, and confirmed delete

Opening one item explicitly reads it and focuses the saved-report heading. The
detail states that it came from immutable local history and made no provider,
source, model, or generation request. It shows safe saved/generated identity,
operation/family, research object, root/parent/generation, refinement kind/note,
and operation-specific metadata. It cannot edit, rerun, refine, resave, reorder,
replace the primary report, write Project Records, or write browser storage.

The four tabs remain Report, Evidence, Markdown, and JSON. Selecting another
report closes the inspector and resets to Report; a lawful overview round trip and
successful refresh preserve the same report's tab/inspector state.

Downloads are browser-local:

```text
Markdown = response.rendered_markdown
JSON     = JSON.stringify(response.json_export, null, 2) + "\n"
```

Markdown is never trimmed, normalized, rerendered, or prefixed. JSON preserves
the parsed field order, adds exactly one final LF, and adds no wrapper. Filenames
use `<safe-title>-<report_id>-saved-report.{md,json}`; bytes, not names, are
artifact authority. The existing MIME/object-URL/activation/revocation helper is
unchanged. Current-result filenames and bytes are unchanged.

`Delete saved report` opens an accessible confirmation dialog showing title,
report ID, and saved time. It states that exactly one active record is removed,
lineage does not cascade, Project Records is unaffected, the app cannot undo it,
filesystem deletion is best-effort rather than secure erase, and backup/cloud
copies remain outside application control. Cancel sends no request and restores
the opener. Confirm sends one DELETE with duplicate submission disabled, aborts a
conflicting detail read, removes committed success locally, performs one list
refresh, and focuses the list. `cleanup_pending` never restores a committed
deletion. Failure preserves list/detail and delete ability without a retry loop.
Dialog-exit focus restoration is owned by the MUI transition `onExited`
lifecycle, so its FocusTrap cannot override the exact cancel opener or
successful-delete list heading.

## Focus, accessibility, responsive behavior, and privacy

Focus continuity covers Saved card → lazy heading, item → saved report heading,
detail → exact item opener, delete cancel → delete opener, delete success → list,
and Saved work back-navigation → exact leaf opener. Loading is semantic and
`aria-busy`; announcements are polite. Buttons, dialog, list selection, tabs,
sections, Top findings, and evidence inspector remain keyboard-operable. Hidden
presenters are not focus targets.

Existing MUI primitives and external CSS/CSS Modules provide a wide list/detail
grid and a one-column narrow layout. Long titles/IDs wrap, tabs retain their
existing responsive contract, actions do not overlap, and the dialog fits the
supported 320/390/640/768/1024/1280/1440 widths. No inline style, `sx`, `styled`,
Emotion CSS, generated-class selector, or new visual system is introduced.

The UI discloses plaintext local filesystem storage, no application-layer
encryption, no automatic TTL, best-effort deletion, no secure-erase guarantee,
and backup/cloud-sync limits. It never displays or infers the history root/path,
manifest, hash, byte count, scope hash, transaction, parent snapshot, raw provider
body/review/browser material, browser/account/session/payment state, credential,
prompt, stack, or internal error. Bounded public Source Records remain visible as
part of the validated report.

## Verification and preservation contract

Frontend verification owns strict model/API tests, all report families plus
combined full/partial fixtures, list ordering/lineage/key drift, read cross-object
failure, exact download bytes, deletion, cleanup pending, A→B races, eviction,
inactive/unmount cancellation, nested-lazy IA, presenter IDs/focus, current-report
regressions, typecheck, default-parallel full Vitest, production build, and
programmatic bundle composition.

Backend verification is preservation-only: exact 26/26 inventory, G12.2 capture
and history API, G12.1 storage/service/canonical bytes, Project Records, clean and
seven-variable-hostile full offline pytest, Ruff, strict mypy, and clean/hostile
offline CLI. Backend production source must have zero diff. The WebExtension
production source/config/manifest and protocol must remain byte-identical and pass
its existing typecheck, tests, and builds.

Browser acceptance uses only loopback FastAPI/Vite, repository-external explicit
history/Project roots, injected fake providers, and synthetic fixtures. It proves
health-only initial load, request-free Saved overview, independent leaf chunks/
APIs, read-only reopen, tabs/inspector, exact download activation, confirmed
delete plus one refresh, continuity/focus/URL/storage invariants, responsive
widths, clean console, and real visible Chrome 200%. Native Windows Save As remains
`OMITTED — NOT PASSED`; automated tests own filename, MIME, exact bytes, object URL,
and revocation.

The final frontend gate passed 52 files and 856 tests under default parallelism,
typecheck, and a 636-module production build. The build has 12 dynamic-import
edges. Its initial static JS closure remains 326 modules and 609,428 B raw /
180,588 B gzip, a 0.650% / 0.438% increase over Maintenance.10B and below the
1% stop threshold. The nested Recent reports leaf owns 32,423 B raw / 8,508 B
gzip JS plus 1,959 B raw / 727 B gzip CSS; the Saved work shell owns 4,607 B
raw / 1,605 B gzip JS. Total emitted JS is 928,799 B raw / 268,921 B gzip and
CSS is 65,926 B raw / 13,751 B gzip. History-only initial leakage, Project
Records ownership in Recent reports, and Recent reports ownership in Project
Records are zero. Exactly one chunk exceeds 500 kB: the existing eager primary/
vendor owner, whose advisory remains visible and unsuppressed.

Real Chrome was user-set and visibly confirmed at 200%. Under that state the
final delete lifecycle completed one DELETE plus one list refresh, waited for
the dialog to exit, and focused `H2#recent-reports-heading`; the page retained
its URL, 760 px client/scroll width equality, zero duplicate IDs, unchanged
browser-storage keys, and a clean console. The loopback WebExtension handoff
also completed with injected fixtures and no live provider traffic. The current
React screenshot truth audit refreshed
`docs/assets/current/react-provider-neutral-research-route.png`; the other two
reviewed current screenshots remained byte-identical.

## Non-goals and delivery

G12.3 adds no backend production change, route/capability/storage/schema/retention
change, save/download/bulk endpoint, provider/source/model request, regeneration,
rerun, refinement, lineage creation, edit, search/filter/pagination, bulk delete,
undelete, browser storage, URL routing, Project Records migration, dependency,
package/lock/Vite change, WebExtension production change, deployment/auth/multi-
user behavior, PR, tag, Release, or repository metadata action.

Delivery uses the approved direct fast-forward envelope: one local-only material
branch/commit, fresh moved-main check, fast-forward local main, first push of main,
compact pushed-status correction, second push of main, and final native/direct/
GitHub reconciliation. G12.4, G12.5, Stage B, public transition, and v1.0 work are
not started here.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
