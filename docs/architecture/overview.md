# Architecture overview

Status: current structural guide at the documentation baseline. Adopted platform/schema/session facts live in [runtime baseline](../project/runtime-baseline.md); acceptance and grants remain separate from implementation.

The Python modular monolith keeps domain/services independent of CLI, FastAPI, React and provider transports. There is one bounded report pipeline with typed source/evidence/projection/synthesis/publication owners; thin delivery surfaces use that same analysis path.

The [target architecture](../../PROJECT_HANDOFF.md#goal-4--strategic-research-product-completion)
retains the modular monolith, Python Workers and PostgreSQL. The
[source coverage and evidence model](../../PROJECT_HANDOFF.md#source-coverage)
defines future acceptance across ordinary, experimental and strategic
research. A successful prototype does not change the production workflow.

| Surface | Composition / authority |
| --- | --- |
| CLI | [cli.py](../../backend/src/game_market_intel/cli.py); formal `research-report list/run` and explicit-root `projects list/show/delete`; two-path offline verifier owns credential-free report acceptance |
| Default local API | [api/app.py](../../backend/src/game_market_intel/api/app.py); filesystem report-only16/16, no implicit accounts/PG |
| Local held-data maintenance | [api/local_data_app.py](../../backend/src/game_market_intel/api/local_data_app.py); explicit-root5 operations/four capabilities for read/delete only, loopback only; legacy generation/capture and React workbench retired, formats/custody retained |
| Protected application | [bff_application_config.py](../../backend/src/game_market_intel/api/bff_application_config.py) and owned resources/database composition; finite configuration, closed defaults, owner/session authorization |
| Protected static delivery | [protected_web_app.py](../../backend/src/game_market_intel/api/protected_web_app.py), [web_bundle.py](../../backend/src/game_market_intel/api/web_bundle.py); build-bound finite public files on the same BFF |
| Existing platform entry | [render_entry.py](../../backend/src/game_market_intel/api/render_entry.py); actual platform adoption belongs to dated records, not a guessed route count |
| React | React/TypeScript/Vite with Tailwind, Base UI/shadcn-style primitives and custom GameMarketLens components; finite Home/Research/Library/Methodology/Account/Login/saved-report routes; local/protected startup profiles, same-origin transport and session epoch boundaries |
| Protected administration | Optional `/administration` route; stable user/issuer/subject grants, a separately owned restricted database pool, bounded metadata projections and audited actions; activation is independent of code deployment |
| WebExtension | Explicit active-tab Steam capsule and exact-origin permission/pairing; separate formal and offline packages |

The [private-access profile](../project/activated-feature-access.md) composes
IGDB/Wikidata discovery, owner-specific membership and immutable selection
manifests with joint research. The adopted [runtime baseline](../project/runtime-baseline.md)
owns actual authorization, session and platform settings. The
[current daily product policy](../project/daily-product-admission.md) owns ordinary
account limits and separately granted long-lived exemptions; the earlier
[test-account policy](../project/test-account-product-policy.md) retains its dated
scope. Saved reports remain until manual deletion, independently of daily
successful-report and dispatched-request allowances. Authentication, owner
isolation, usage accounting and supplier/service limits remain independent.
Provider-local exclusions
preserve partial evidence without weakening main-game/session checks. Finite
image grants and caches retain separate custody. The compatible
[A-only SC2 trial](../project/a-only-research-trial.md) remains available when
explicitly configured; migration alone grants no membership.

Read [reports and sources](reports-and-sources.md), [identity and data](identity-and-data.md), [local development](../guides/local-development.md) and [legacy](../guides/legacy/README.md) for subsystem details. The [contract catalog](../contracts/README.md) retains detailed phase IDs and mixed implementation/evidence paragraphs without changing their authority.

## Model execution and recovery

The protected website binds one stored model response to each committed stage
permit. Operation/stage/request digests correlate bounded diagnostics; private
inputs and raw errors are excluded. Unknown usage retains its reservation.
Execution occupancy, fee settlement and successful report publication have
independent state transitions.

Root research, strategy and translation share the durable model queue. Waiting
holds no database connection or monetary reservation. Queue expiry, cancellation,
unknown commits and late workers are fenced; recovering a provider response does
not recreate or publish a failed report. See [execution accounting](../project/durable-research-scheduling.md),
[automatic recovery](../project/automatic-model-recovery.md) and
[product coordination](../project/daily-product-admission.md).

Initial selected-language work belongs to the original product request and can
continue after socket loss while the process lives. Saved originals remain
readable when a later language stage fails. Reopening reads status and does not
silently resubmit work. This is not process-restart continuation; see
[server-owned language](../project/server-owned-report-language.md).

Current scheduled source composition uses owner-fair, provider-scoped turns
and short accounting transactions. Legacy exclusion remains for explicitly
admitted predecessor/local fixtures. Exact principal/catalog admission precedes
the central immutable [capability registry](../../backend/src/game_market_intel/api/bff_application_capabilities.py);
it cannot admit unknown versions or replace privilege validation.
[Runtime convergence](../project/runtime-capability-convergence.md) records
completed consolidation and retained callers. [Source fairness](../project/source-acquisition-fairness.md)
owns scheduling limits; the runtime baseline owns actual adoption.

Finite plan and session budgets are checked before dispatch. Historical
reservations, calibrated cost ceilings, source permissions, recovery leases and
audit records keep their own versioned contracts. Startup neither migrates nor
enables new policy. Do not interpret compatibility code as currently enabled
production behavior.

## Feature-to-code navigation

These are principal entry points, not a second API catalog. Methods and paths
come from [the protected transport](../../frontend/src/bffTransport.ts) and
backend route registration. Current means available only within the configured
controlled-access profile; conditional capabilities still require their own
authorization. Existing detailed responsibility and source contracts remain
authoritative.

| Feature / state | Frontend entry | API method and path | Backend owner | Principal tests | External dependencies |
| --- | --- | --- | --- | --- | --- |
| Account / current | [AccountSessionBoundary](../../frontend/src/AccountSessionBoundary.tsx), [AccountSecurityPanel](../../frontend/src/AccountSecurityPanel.tsx) | GET /api/v1/session; GET /api/v1/sessions; POST /api/v1/auth/logout | [bff_session_http](../../backend/src/game_market_intel/api/bff_session_http.py), authentication/ | [session API](../../backend/tests/integration/test_bff_session_api.py), AccountSessionBoundary.test.tsx | Auth0, PostgreSQL |
| Search and preparation / current | [ResearchPreparation](../../frontend/src/components/ResearchPreparation.tsx) | POST /api/v1/game-identities/matches/resolve; POST /api/v1/game-identities/trial/prepare | [direct HTTP](../../backend/src/game_market_intel/api/bff_direct_research_http.py), bff_trial_runtime | [direct API](../../backend/tests/integration/test_bff_direct_research_api.py), TrialResearchWorkspace.test.tsx | IGDB, Wikidata, admitted source bindings |
| Generate / current | [JointReportWorkspace](../../frontend/src/JointReportWorkspace.tsx) | POST /api/v1/research-reports/available-sources; GET /api/v1/research-products/{request_id} | bff_direct_research_http, [joint_game_evidence](../../backend/src/game_market_intel/services/joint_game_evidence.py), owned_product_request | direct API, JointReportWorkspace.test.tsx | Source support matrix, OpenAI, PostgreSQL |
| Library and reader / current | [RecentReportsWorkspace](../../frontend/src/RecentReportsWorkspace.tsx) | GET /api/v1/reports; GET or DELETE /api/v1/reports/{report_id} | [history HTTP](../../backend/src/game_market_intel/api/bff_report_history_http.py), report history adapters | [history API](../../backend/tests/integration/test_bff_report_history_api.py), RecentReportsWorkspace.test.tsx | PostgreSQL; no model call for reads |
| Language / current | [ReportLanguagePanel](../../frontend/src/ReportLanguagePanel.tsx) | GET or POST /api/v1/reports/{report_id}/translation | [bff_report_translation](../../backend/src/game_market_intel/api/bff_report_translation.py) | [translation API](../../backend/tests/integration/test_bff_report_translation.py), ReportLanguagePanel.test.tsx | OpenAI only for admitted new translation; PostgreSQL |
| PDF and artwork / current | JointReportWorkspace, protected transport pdf/presentation | POST /api/v1/reports/{report_id}/pdf or /presentation | history HTTP, image/cache owners | [PDF API](../../backend/tests/integration/test_bff_report_pdf.py), durable visual cache tests | PDF renderer; admitted IGDB media/cache; no model for export |
| Strategy / conditionally enabled | [StrategyResearch](../../frontend/src/StrategyResearch.tsx), [StrategyReader](../../frontend/src/StrategyReader.tsx) | GET or POST /api/v1/reports/{report_id}/strategy | history HTTP, strategic research services | reportOwnedStrategy.test.tsx, strategyResearch.test.tsx | Admitted model work, PostgreSQL |
| Administrator allowances / conditional grant | [AdministrationAccounts](../../frontend/src/AdministrationAccounts.tsx), [AdministrationAllowance](../../frontend/src/AdministrationAllowance.tsx) | POST /api/v1/administration/allowance/accounts, /read, /preview, /change | [allowance HTTP](../../backend/src/game_market_intel/api/bff_administration_allowance.py), administration identity | [allowance HTTP tests](../../backend/tests/unit/test_bff_administration_allowance.py), AdministrationAllowance.test.tsx | Restricted PostgreSQL role, recent Auth0 confirmation |
| Notifications/review / conditional grant | [AdministrationIncidents](../../frontend/src/AdministrationIncidents.tsx), [AdministrationNotificationBatch](../../frontend/src/AdministrationNotificationBatch.tsx) | POST /api/v1/administration/incidents/notifications, /notification-prepare, /notification-apply | [incident HTTP](../../backend/src/game_market_intel/api/bff_administration_incidents.py), notification/recovery owners | [notification HTTP tests](../../backend/tests/unit/test_bff_administration_notifications.py), AdministrationNotifications.test.tsx | Restricted PostgreSQL role; separately admitted response lookup |
| Optional Steam page supplement / current, explicit user action | [JointSteamSupplementPanel](../../frontend/src/JointSteamSupplementPanel.tsx), [extension popup](../../webextension/src/popup/main.ts) | POST /api/v1/research-reports/available-sources with finite steam_supplement actions; extension posts a paired capsule to the exact site tab, not directly to a new API | [bff_joint_supplement](../../backend/src/game_market_intel/api/bff_joint_supplement.py), direct research HTTP, [joint_steam_supplement](../../backend/src/game_market_intel/services/joint_steam_supplement.py) | [panel](../../frontend/src/JointSteamSupplementPanel.test.tsx), [extension orchestrator](../../webextension/tests/orchestrator.test.ts), [backend supplement](../../backend/tests/unit/test_joint_steam_supplement.py) | Chrome/Edge extension permission, active public Steam page, finite pairing; no background collection |
| B competition / conditional, not adopted | [Unified reader and Evidence](../../frontend/src/CompetitionReader.tsx); existing generation seam | GET or POST /api/v1/reports/{report_id}/strategy; B execution requires SC32 | [protected extension](../../backend/src/game_market_intel/api/bff_competition_extension.py), [owned product](../../backend/src/game_market_intel/services/owned_competition_product.py), [formal PDF](../../backend/src/game_market_intel/publication/competition.py) | [reader](../../frontend/src/CompetitionReader.test.tsx), [PDF](../../backend/tests/unit/test_competition_reader_pdf.py), [protected HTTP](../../backend/tests/integration/test_bff_competition_extension_api.py); [B record](../project/competition-product-integration.md) owns acceptance | Existing source/model schedulers and PostgreSQL; candidate budgets are not production policy |
| Retained local records / historical formats, supported read/delete | No retired React workbench | Explicit-root local API/CLI only | [local_data_app](../../backend/src/game_market_intel/api/local_data_app.py), cli.py | [legacy guide](../guides/legacy/README.md) | Local filesystem; no restored generation/capture |

## Suggested first five source files

Read these in order for the standard controlled product path:

1. [App.tsx](../../frontend/src/App.tsx): public/protected routing and workspace
   composition; follow its session boundary before reading private UI state.
2. [JointReportWorkspace.tsx](../../frontend/src/JointReportWorkspace.tsx):
   preparation, generation, saved result and report presentation ownership.
3. [bffTransport.ts](../../frontend/src/bffTransport.ts): finite method/path,
   size and session-epoch contracts used by the workspace.
4. [bff_direct_research_http.py](../../backend/src/game_market_intel/api/bff_direct_research_http.py):
   authenticated route handling, admission and dispatch into the owned runtime.
5. [joint_game_evidence.py](../../backend/src/game_market_intel/services/joint_game_evidence.py):
   bounded source/evidence collection and report orchestration.

Then consult [resource composition](../../backend/src/game_market_intel/api/bff_application_resources.py)
for injected transports, pools and shutdown. This is a reading path, not a second
inventory of every helper. Update the feature map only when entry points,
registered routes or ownership actually change.

## API grouping recommendation

A future incremental grouping could use auth/session, research/continuation,
reports/publication and administration subpackages, with application composition
and cross-cutting HTTP errors outside those groups. Domain/services and storage
must not import HTTP groups; composition injects their dependencies.

Do not mechanically move files now. For example, report-history registration
imports PDF/translation/presentation inside route handlers, while PDF imports
history HTTP failure helpers lazily. Grouping those modules without extracting
that shared boundary risks a circular import. String entry points, render_entry,
CLI, OpenAPI registration, import-mocking tests, verifier scripts and the finite
CI classifier also need explicit review. Preserve import-compatible facades and
route tests during a separately approved migration, then remove facades only
with proved callers and rollback coverage. This batch neither relocates APIs
nor deletes code. [Runtime convergence](../project/runtime-capability-convergence.md#october-13-maintenance-recheck--analysis-only)
owns the evidence-based retention candidates, separately from this recommendation.

## Interface preferences

The React language and appearance providers own public presentation preferences only.
Explicitly marked interface copy uses an exact translation catalog; interpolated
game names and report/source originals are not translated. Preference changes do
not remount the workspace or authorize private requests. Han fonts are bounded,
self-hosted CN/TW variable shards covering each pinned regional source cmap,
with actual400–700 outlines and explicit OS fallback outside that coverage.
English, Simplified and Traditional UI catalogs preserve exact key/placeholder
semantics. The existing Latin font files and English path wordmark remain unchanged. PDF v5 changes branding and structured price formatting,
not canonical originals, source permissions or report admission.

## Build and deployment boundaries

Protected application builds bind profile, finite public files, hashes and dependency graph; private descriptors/source maps/legacy entry points are not public static assets. No frontend credentials, runtime npm build or second static service is introduced. Public immutable JS/CSS cache policy and private/error no-store semantics have separate owners.

Existing main CI classifies whole pushes. Only root AGENTS/HANDOFF/PHASE_CONTEXT/README and docs/** are documentation exclusions. Workspace README changes remain business inputs; no filter/classifier was changed to disguise them. CI success only accepts the selected gates. Normal existing automation may deploy an accepted business-classified push. R6
adds finite brand/font/static graph validation and an independently authorized,
owner-bound no-store report-image bridge. It grants no manual deploy/restart,
Blueprint mutation or production image access.

## Research workflow design

The [orchestration assessment](research-orchestration.md) compares the current scheduler, explicit transitions in the existing stack and LangGraph against six GML recovery decisions. It recommends explicit transitions and defines an offline test before changing dispatch.

## Supersession and preserved reference

The earlier architecture mixed adopted structures, proposals and execution logs. Its exact source survives in [bounded original volumes](../archive/pre-reorganization-2026-09-25/architecture/README.md). Statements such as uncomposed PostgreSQL, future BFF and Free-host preparation describe their original checkpoints. The current structural owners above and dated runtime baseline supersede those current-status interpretations only; unique contract/security/data requirements remain in the detailed contracts and [responsibility register](../project/responsibilities.md).
