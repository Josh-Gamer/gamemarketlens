# Phase 6G-G12.5 — End-to-End Same-Scope Regeneration, Lineage, Source-Outcome Variability, and History-Continuity Acceptance

## Classification and starting authority

Phase 6G-G12.5 is an acceptance-led cross-layer closure slice. It adds no product capability. Its purpose is to prove the already-shipped G12.4B same-scope regeneration story across the real API, report services, history capture/storage/read boundary, React presentation, browser handoff protocol, and all seven report families. Production runtime, public schemas, source families, storage layout, retention policy, provider behavior, WebExtension permissions/protocol, and the exact 30-operation/30-capability inventory remain byte-identical.

The starting pushed-main authority was commit `0ac34428c854362e83066156a31d154de0eb31c5`, tree `c516c34fc77abfabd11db48c2f7a45439e409573`, with sole parent `0fcc712f2f475765ad8844c3535f5e9d3c9b8f7b`. G12.4B remains closed as the runtime capability owner. G12.4B.1 remains a closed docs-only authority correction with zero runtime effect. The invalid parent value corrected by G12.4B.1 has zero occurrences in current tracked content. The fixed v0.9 annotated tag and GitHub Release remain unchanged and do not gain post-v0.9 behavior.

Closure classification:

```text
Pass — acceptance completed with production byte-identical
```

## No-new-capability boundary

The accepted user story remains exactly:

```text
Generate an eligible selected-game report
→ save it to latest-five history
→ reopen it
→ explicitly Regenerate same scope
→ reacquire sources freshly
→ inspect the current regenerated response
→ explicitly refresh history
→ reopen the immutable saved child
→ download or delete records independently
```

G12.5 changes only the canonical end-to-end acceptance suite, the bounded loopback acceptance harness, and this subject record. It adds no route, capability, public field, schema/version, storage file, source/provider request, user action, retry, timeout, worker/pool override, dependency, package configuration, or runtime fallback. No production defect was reproduced, so no production correction was made.

## Canonical acceptance architecture

The new principal integration suite uses the actual `create_app()` composition, strict public request and response parsers, operation-specific report services, current-response projections, `capture_successful_automatic_report`, `AutomaticReportHistoryService`, `AutomaticReportHistoryStorage`, and metadata-v2/lineage-v2 save/read path. Injection is limited to fake source transports/clients, deterministic provider stages, deterministic source-outcome plans, and a task-owned repository-external history root. It does not replace canonical capture or seed ordinary successful parents through private storage.

The existing loopback acceptance app gained only process-start outcome plans for combined full/partial publication and player-feedback 6/4/2 coverage. These controls remain test-only, loopback-only, outside `create_app()` production inventory, and unavailable to production imports.

## All-seven-family parent-to-child matrix

Every existing family completed an ordinary saved parent followed by a same-scope saved child:

| Family | Parent path | Regeneration path | Result |
| --- | --- | --- | --- |
| IGDB game profile | direct | direct intent run | Pass |
| Wikidata game profile | direct | direct intent run | Pass |
| IGDB + Wikidata conflict-aware profile | direct | direct intent run | Pass |
| IGDB + Steam Store profile | direct | direct intent run | Pass |
| Browser-assisted IGDB + Steam Store profile | fresh browser handoff | fresh regeneration handoff | Pass |
| IGDB + Steam bilingual player feedback | direct | direct intent run | Pass |
| Browser-assisted IGDB + Steam bilingual player feedback | fresh browser handoff | fresh regeneration handoff | Pass |

For each row, acceptance proved ordinary history capture, active metadata-v2 eligibility, zero report/source/provider work during intent creation, exact execution-family continuity, fresh operation-specific acquisition, a new report identity and timestamp, exact private same-scope continuity, a metadata-v2/lineage-v2 `rerun_same_scope` child, exact immediate-parent and inherited-root lineage, a one-step generation increment, immutable parent artifacts, and readable child artifacts. Private descriptors and scope fingerprints remain backend-only assertions and are not reproduced here.

## Multi-generation lineage and source-outcome variability

One combined-report chain completed three generations: generation 0 collected both IGDB and Wikidata, generation 1 lawfully published an IGDB-only partial result, and generation 2 lawfully published a Wikidata-only partial result. Each generation used the same selected match, requested language, ordered provider membership, and private scope; reacquired sources freshly; produced distinct lawful current content; linked only to its immediate parent; and inherited the original root. The grandchild remained readable without recursive root or first-child reads and remained readable after those older records disappeared.

One direct player-feedback chain completed the fixed 6/4/2 Source Record matrix: both language pairs collected, one language pair collected, and only the IGDB plus Steam Store base sources collected. Every fresh run retained the exact four review requests in fixed order, no pagination, no retry, no quota borrowing, language-pair atomicity, count-only coverage, and no raw review or reviewer identity retention. Browser-assisted feedback also completed lawful full and partial outcomes with a fresh Store capsule and fresh bounded review acquisition.

Item-local omission, unavailable-language-pair projection, and review fact trust filtering preserved surviving lawful facts. Warning ordering remained deterministic: existing source/coverage/omission/filtering warnings retained their contract order and a history-capture warning, when present, remained last. No prior warning, failure, source outcome, fact, claim, prose, or captured page became regeneration scope.

## Current/saved parity and history continuity

For every family, successful `history_capture = saved` current artifacts and reopened saved artifacts matched exactly for report JSON and Markdown. Download serialization matched both representations. Parent files remained byte-identical after child creation.

React acceptance proved that a regenerated current response appears before any history refresh, receives one reveal and heading focus, remains visible through explicit Refresh, and never auto-opens the child. The stale list retained the selected parent; explicit Refresh exposed the saved child while preserving the parent selection; only an explicit Open action selected the child. Public lineage then showed the exact generation increment.

Global latest-five acceptance proved deterministic oldest-first eviction, readable surviving children, parent deletion without child loss, child deletion without parent or unrelated-record loss, and a readable grandchild after older generations disappeared. Pre-execution parent deletion performed zero report work. Deletion after generation began retained a valid current response, returned save failure, emitted the capture warning last, and saved no rootless child. Cleanup-pending deletion remained committed and unavailable for regeneration until explicit reconciliation.

Metadata-v1 records remained exactly readable, proactively unavailable for regeneration, and byte-identical. Metadata-v2 cleanup-pending records remained proactively unavailable. No implicit migration, rewrite, repair, or metadata-version exposure occurred.

## Intent and browser authority lifecycle

Acceptance covered active, consumed, cancelled, replayed, expired, capacity-bounded, and process-restart-invalidated intents; one-active-intent-per-parent; exact parent revalidation; and zero source/provider/model work during intent creation. Browser acceptance covered a new pairing/token/nonce/context for each ordinary and regeneration attempt, immediate listener readiness, submit-once behavior, replay rejection, cancellation, expiry, stale-parent rejection, and strict isolation among ordinary profile, ordinary player feedback, regeneration profile, and regeneration player-feedback capability domains.

A wrong browser capability was rejected without consuming the valid intent. The correct capability then paired, cancellation was terminal, and replay was rejected. An ordinary accepted capsule completed once and was rejected on replay. Browser submit responses and logs exposed no secret, capsule, raw page, private descriptor, scope fingerprint, intent identity, or storage root.

## Synthetic browser and responsive acceptance

The integrated loopback browser setup used the production React app, loopback FastAPI, an explicit repository-external history root, injected fake sources/providers, the Chromium test WebExtension build, and an extensionless synthetic Steam-like product page. The fixture returned `200`, no redirect, `text/html; charset=utf-8`, exact `Content-Length`, `Cache-Control: no-store`, and no attachment disposition. No live provider or credential access occurred.

At 320, 390, 640, 768, 1024, 1280, and 1440 CSS px, both the saved-detail/confirmation state and browser-handoff state had zero root horizontal overflow. Refresh, Delete, Regenerate, download, status, title, confirmation, and handoff controls remained contained and non-overlapping. Confirmation and handoff actions fit, current-versus-saved labels remained readable, and native focus remained visible. No viewport-specific component tree was created.

The automated Chrome scenario set completed a representative direct flow and both browser-family parent-to-child flows. It also covered explicit Refresh, explicit child Open, current-result survival, latest-five eviction, parent/child deletion independence, intent and pairing replay/cancel/capability isolation, source-outcome presentation, deterministic warning order, all four result tabs, evidence-inspector return focus, section/top-finding round trips, download activation, and loopback-only application resource origins. Canonical backend and React acceptance additionally own deterministic expiry, metadata-v1 unavailable, cleanup-pending unavailable, race, exact download-byte, and storage-zero-mutation edges without weakening timing or retry contracts.

The application tabs produced zero console errors and zero warnings. Resource origins remained loopback-only. The synthetic source fixture's deliberate script sentinels were classified separately from the application ledger; they did not enter the sanitized capsule, application state, report, history, documentation, or checked-in evidence.

## User-controlled visible-Chrome acceptance

One user-controlled synthetic/injected acceptance completed at exact visible Chrome zoom levels of 100% and 200%. It is not live-provider acceptance, provider-wide acceptance, independent target-user validation, or statistical/all-game evidence.

At 100%, independent geometry read-back confirmed the requested zoom through device pixel ratio, outer width, inner CSS width, visual viewport scale, and equal document scroll/client width. The user performed the first explicit **Send current Steam page to GMI** action. The browser-assisted player-feedback parent completed once, saved successfully, received result-heading focus, appeared only after explicit Recent reports entry, reopened explicitly, and exposed Regenerate same scope.

At 200%, independent DPR/CSS geometry changed exactly as expected. The confirmation disclosure and actions fit without horizontal overflow; confirmation occurred exactly once; and a fresh capability-matched pairing entered the already-listening immediate-Send state. The user performed the second explicit Send action from a fresh synthetic page. Exactly one current regenerated result completed and received heading focus. All four result tabs, evidence-inspector focus return, section/top-finding focus return, responsive actions, and download controls worked. History remained stale until explicit Refresh; Refresh exposed the saved child without auto-opening it and preserved the current response; the child was then explicitly opened with the public 0-to-1 generation increment and backend-owned lineage continuity.

The visible application console was clean, application resource origins were loopback-only, and the exact app URL plus browser history/storage cardinalities remained unchanged from the recorded baseline. No report identity, source/fact/claim identity, locator, pairing/intent identity, capsule, page HTML, raw review, provider payload, history root, or local path is retained in this record.

## Verification

All verification was credential-free and offline:

- backend: 11 focused G12.5 end-to-end cases; 340 focused predecessor/history/regeneration/report-family cases; Ruff format and lint; strict mypy across 200 files; 2,200 clean full pytest cases; 2,200 exact seven-variable-hostile full pytest cases; exact 30 operations and 30 capabilities; clean and hostile canonical offline CLI, each with 7 paths, 8 outputs, fixture/mock mode, zero provider calls, and outbound guard;
- frontend: typecheck; 16 focused regeneration/history cases; 101 automatic-report owner cases; 47 Steam/App/Saved-work owner cases; one canonical default-parallel run with 53 files and 869 tests; production build with 639 modules;
- bundle ownership: Saved work remained lazy, Recent reports remained nested lazy, regeneration remained owned only by Recent reports, Project Records remained separate, and initial load remained health-only; 401 unique modules, 326 eager modules, 12 dynamic edges, 15 chunks, 611,651 eager raw bytes, and 181,195 eager gzip bytes; the existing visible `>500 kB` advisory remained unsuppressed;
- WebExtension: typecheck, 12 files and 69 tests, production build, test build, exact source/config/manifest/permission/protocol identity, and two consecutive production builds with 10 output files reproduced by exact length and digest;
- static: production backend/frontend/WebExtension tracked paths byte-identical; UTF-8 without BOM, LF, final LF, no trailing whitespace, file modes, Markdown headings/fences/table/relative links, privacy sentinels, invalid-authority occurrence, and `git diff --check` all passed.

The exact production inventory remains 30 FastAPI method/path operations and 30 health capabilities. Public report identifiers, report schemas, history layout/version, latest-five retention, source requests, provider prompts/models/budgets, and WebExtension production permissions/protocol remain unchanged.

## Privacy, retention, and omitted gates

History remains plaintext on the configured local filesystem, without application-layer encryption or automatic TTL. Deletion remains best effort without secure-erase guarantees; backup and cloud-sync behavior remain outside application control. Browser storage and URL routing remain outside report retention.

The following are **OMITTED — NOT PASSED**: live IGDB/Twitch, Wikidata, Steam Store, Steam Reviews, OpenAI, or other-provider execution; provider-wide or multi-game live-provider acceptance; native Windows Save As/filesystem completion; independent target-user validation; Chrome Web Store or Edge Add-ons distribution; Firefox; Safari; Docker; deployment; authentication; multi-user operation; public transition; v1.0 release candidate; and external security/performance/load acceptance.

## Non-goals and delivery

G12.5 implements no new report family, unified three-provider report, competitor/recent/commercial evidence, source/provider, arbitrary refinement, scope/source editing, comparison, bulk/scheduled/background regeneration, retry/fallback/repair, queue, multi-worker sharing, new history root, retention expansion, pinning/search/pagination, v1 migration, schema/report/prompt/model change, raw-review retention, browser storage, URL routing, Project Records/Manual Intake integration, WebExtension expansion, localization, Docker, deployment, authentication, multi-user behavior, public transition, version bump, tag, Release, asset, or repository-metadata change.

The approved delivery path is direct fast-forward only: local feature branch → material commit → fast-forward local `main` → first push → compact update of only `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` → second push → native/direct/GitHub reconciliation. No pull request or remote feature branch is created. No tag or GitHub Release action is part of this slice.

G12.5 is closed. Stage B source/content expansion is not started. The v1.0 product-scope and operating-model freeze is eligible next and not started.
