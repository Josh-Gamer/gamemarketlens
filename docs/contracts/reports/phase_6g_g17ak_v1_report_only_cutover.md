# Phase 6G-G17AK — Automatic-Report-Only v1.0 Scope Rebaseline and Product Surface Cutover

Date: 2026-09-10. Explicitly approved product-scope reduction, bounded backend/
frontend implementation, current-authority alignment, acceptance and direct
fast-forward delivery. Independent closure/readiness review remains pending.
Status: bounded local implementation and required local acceptance are complete.
Material Git delivery is pending; no M, S or push exists at this pre-delivery checkpoint.
This is not a hosted deployment, authentication or PostgreSQL-composition slice.

## 1. Decision and incoming authority

The former **Owner-Isolated PostgreSQL Project Records Foundation** proposal is
**Withdrawn before implementation; not selected for hosted v1.0**. Native refs,
all-ref history and repository path/revision searches found no existing G17AK
delivery or conflict before this feature branch was created. No replacement
proposal file, five-table/43-column foundation, repository preparation, empty
migration placeholder or g17ak0014 is created. Reintroduction requires validated
user need and separate approval; there is no scheduled implementation or v1.1
commitment.

The accepted starting authority B is
`0a85dfcc19d0f41e7ca5c74eff07de42a83b56df`,
`docs: record Phase 6G-G17AJ push status`,
tree `3ad66af30826f2385cd62a07618d47b0ec01e1a9`,
sole parent `bd55d52e9f5e115c7ad697012de9b07d38e7a4ae`.
That G17AJ material parent is `feat: add owner-bound report history atomic publication`,
tree `620aea1568c8a6df3e18ea7fb6d9a1b2fdde2e10`,
sole parent `a731bf639f132b3171ed6fa5bef57a5acc64266f`.
Native Git and GitHub connector agreed on the resolved incoming commit.
Task-local fresh FETCH_HEAD, shared main/origin/main and direct remote agreed,
with zero ahead/behind and clean task/primary worktrees.

Incoming AGENTS blob `ad543a2c17011450b1e2cc8824df81164d80072b`,
G17AJ authority blob `5c5977321bdac9e0827948fb2cf220b7862594c1`, and
protected infrastructure tree `da480614d66255311f5b31f908c68d699f9db336`
matched the supplied baseline. Actual enumeration found 39 worktrees: 36 Windows
worktrees were clean; the three exact historical WSL exceptions remained
unverified, with no exception expansion, ownership or safe.directory change.

Supplied independent G17AJ review: **Pass — bounded source/contract review, with
repository-recorded execution evidence accepted**. This is supplied review,
not a rerun of tests/DB, private hashes, worktree inspection or full security audit.

## 2. Current product and authority split

Selected hosted promise:

> Sign in to a private account, select one game, generate a bounded
> evidence-backed report, inspect its evidence, then reopen, download,
> delete or regenerate the exact saved scope.

This is the hosted target under G15's **Bounded Hosted Research Workspace v1.0**,
**Model H — Privately Hosted Individual-Account v1.0**. The local implementation
in this slice remains filesystem-backed and unauthenticated. It does not
admit real accounts or compose existing internal PostgreSQL foundations.

| Capability | Disposition |
| --- | --- |
| Provider-neutral game-name search, original records, explicit selection and disambiguation | Retained ordinary product |
| IGDB-only, Wikidata-only, combined profile, Steam Store direct/browser and bilingual player-feedback direct/browser | All seven existing families retained |
| Scope, limitations, five section states, twelve sections, findings and claim → fact → source inspection | Retained unchanged |
| Current Markdown/JSON, latest-five history, reopen, exact saved downloads, confirmed single deletion, metadata-v1 compatibility and metadata-v2 same-scope regeneration/lineage | Retained unchanged |
| Required explicit Steam age-check access and paired user-page handoff | Retained; no challenge automation |
| Manual Intake/research, file/batch import, mapping approval, association and drafts | Legacy retained; not selected for hosted v1.0 |
| Steam News candidates, supplied-input Custom Analysis, Structured Review, shortlist/dispositions/notes, decision_brief_v1 | Legacy retained; not selected for hosted v1.0 |
| Project Records / D1 / Custom Analysis records | Legacy retained; Project PG/cloud continuity/migration not scheduled |
| Standalone identity diagnostics, Exact-ID IGDB compatibility, analysis examples and automatic-report technical-demo workbench | Explicit local engineering entry/CLI only; no replacement ordinary examples area |

Aggregate identity still reuses its original services. Evidence inspection is not
retired Structured Review. Automatic Report History is not Project Records.
News candidates do not establish a recent-developments source in automatic
reports, and legacy competitor analysis is not claimed as an automatic capability.
English UI/report, en/zh-Hans metadata and the independent English/Simplified-
Chinese review sampling contract remain distinct; language is not geography.

G17AK owns this product contraction and default/legacy cutover. G15 retains
applicable tiers and Gates 1–6. G16A retains report/account canonical artifacts,
owner/transaction/migration/recovery authority; its Project schemas remain
unscheduled legacy/future reference. G17AH alone retains restricted Auth0
provisioning, the original 34-row dispositions, DA1–DA6 and relevant development/
activation ordering. G17T retains all OIDC/C1, secret/session, transaction and
actual-provider contracts. G17AI/G17AJ historical implementation records are
unchanged; their forward Project-PG dependency is superseded prospectively here.

## 3. Fixed startup surfaces

`create_app(..., *, surface="automatic_reports")` validates the exact closed
string type/value before settings/dependency construction. Unknown, empty or
wrong-type values fail closed. Module-level `app=create_app()` uses that default.
No AppSettings/environment switch, query/header/Cookie switch, legacy mount,
alternate path, hidden-schema route or post-construction route filtering exists.

The automatic surface contains exactly these 16 method/path operations:

| Method | Path |
| --- | --- |
| GET | /api/health |
| POST | /api/game-identities/matches/resolve |
| POST | /api/research-reports/igdb-game-profile |
| POST | /api/research-reports/wikidata-game-profile |
| POST | /api/research-reports/igdb-wikidata-game-profile |
| POST | /api/research-reports/igdb-steam-store-profile |
| POST | /api/research-reports/igdb-steam-store-profile/user-page |
| POST | /api/research-reports/igdb-steam-store-player-feedback |
| POST | /api/research-reports/igdb-steam-store-player-feedback/user-page |
| GET | /api/research-reports/history |
| GET | /api/research-reports/history/{report_id} |
| DELETE | /api/research-reports/history/{report_id} |
| POST | /api/research-reports/history/{report_id}/regeneration-intents |
| POST | /api/research-reports/regeneration-intents/run |
| POST | /api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page |
| POST | /api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page |

The immutable inventories and original-order 16 capabilities are in
[product_surface.py](../../../backend/src/game_market_intel/api/product_surface.py);
the independent expected inventory is tested in
[test_product_surface.py](../../../backend/tests/unit/test_product_surface.py).
Capture is a capability rather than a new endpoint. Begin/submit/cancel stages
remain within existing operations. Future BFF route/capability counts require a
separate exact contract; neither 16/16 nor an invented 39/39 is a permanent goal.

The 14 excluded operations are the two analysis example paths, Custom preview/run,
Steam News fetch, two standalone identity resolvers, five Project create/list/
read/decision-context/delete operations and two research-report example paths.
They return normal safe 404 before application parsing or handler/service work,
including trailing slash and attempted client surface switches. HTTP transport
can receive bytes; this is absence of application parsing and side effects,
not a claim of zero network byte receipt. An existing Project root setting cannot
restore routes or instantiate Project persistence.

A detached legacy registration group is never included or mounted in the default
app. For the explicit legacy app, that same decorator group registers directly
on its router, preserving the original flat route structure under the installed
FastAPI. Handler/parser/service bodies and shared source/capture/regeneration
owners are unchanged. Health keeps its envelope, status and runtime="local-only";
docs/redoc/OpenAPI URLs remain disabled, while programmatic schemas match the
actual selected operations.

The no-argument [legacy factory](../../../backend/src/game_market_intel/api/legacy_app.py)
calls the same implementation with surface="legacy_workbench". It creates no
module-level legacy app. Local developer command, from backend:

```powershell
& .\.venv\Scripts\python.exe -m uvicorn `
  game_market_intel.api.legacy_app:create_legacy_app `
  --factory --host 127.0.0.1
```

This preserves exactly the original 30 operations and 30 capabilities. It is
local development/old-data access/regression infrastructure, not a second hosted
product or a substitute for actual authentication. Users must explicitly
configure existing data roots for their own legacy access.

## 4. React entry and continuity

The default App contains only Research a game and Recent reports. It retains the
brand, theme and health; no account/avatar/cloud-save placeholder is introduced.
The research workspace stays mounted while hidden. First explicit Recent reports
entry loads its existing lazy leaf and requests history; reentry retains its
existing explicit refresh contract. Heading focus, Back opener focus, polite
announcements, lazy failure recovery and leaf-owned cancellation/invalidation
remain. Navigation itself performs no generation, regeneration, save, delete,
URL/history write or browser-storage operation.

Manual handoff is an optional capability: the legacy shell supplies its original
callback, while the default supplies none and renders no dead button. No-match
help only suggests another name and existing language/platform/edition hints;
there is no mock/manual report fallback, arbitrary URL or new exact-ID workspace.

LegacyWorkbenchApp preserves B's old App with only its component-name adaptation.
Development-only legacy.html/legacy-main reuse the original theme/styles and
label their scope. Non-DEV refuses legacy startup. Production main, index and Vite
configuration remain unchanged, with no multi-page input or public legacy file.
Shared CSS/helpers may remain shared; isolation is checked through actual
module/artifact graphs and browser requests. The first graph retained one
technical-demo dynamic edge. The user-approved correction makes that lazy
import and its render condition DEV-only; the corrected graph contains no
legacy-exclusive workspace. Section 8 retains the failed attempt and correction.

## 5. Data custody and unchanged foundations

No real user/data inventory was performed. No old Project/Report root, personal
browser draft, .env or real credential was read. No data was deleted, uploaded,
migrated, merged, exported to cloud, dual-written or securely erased by this
cutover. LocalJsonStorage, ProjectPersistenceService, metadata-only/explicit D1
opt-in, draft v1, CLI, validators, fixtures and root formats remain intact.

If future approved hosted inventory discovers held legacy data, its custody,
export and deletion responsibilities must be explicitly resolved. Excluding a
workflow never erases those duties; it does not require first building Project PG.

Accepted internal G17AI/G17AJ capabilities remain: canonical BYTEA, shared
mappings, owner-bound repository/UoW, atomic metadata plus two-artifact
publication, user retention lock, latest-five, immutable lineage/tombstones,
exact replay/conflict, deletion and read-only ambiguous-commit reconciliation.
Existing accepted head remains g17aj0013: thirteen revisions, eight tables,
107 columns, 36 indexes, 32 policies, fourteen functions. These are preserved
repository acceptance records, not a PostgreSQL measurement performed here.

## 6. Complete remaining-work owner register

| Owner | Current state | Hard dependency | Next deliverable | Acceptance | Tier | Parallel eligibility | Blocking gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A. Report History / APP-DATA | G17AI/G17AJ internal PG foundation/publication accepted; app remains FS | Accepted owner/session and report contracts; applicable migration plan | BFF/service owner binding and report composition | Canonical bytes/hash, latest-five, lineage, replay/conflict/delete/reconciliation and owner-bound end-to-end continuity | Minimum | Offline composition may precede tenant convergence under approval | Real binding and migration/cutover acceptance before activation |
| B. Legacy analyst workflows / Product-custody | Local code/data contracts retained; Project proposal withdrawn before implementation | New validated user need and approval for any reintroduction | None scheduled; no five tables/repository/cloud continuity/Project-only migration | Preserve formats, D1 opt-in and actual held-data custody/export/delete | Not selected for hosted v1.0 | No scheduled implementation | Does not block report/BFF/release |
| C. AuthDB-4/operator/lifecycle / Account security | Remaining lifecycle work unimplemented | Least-privilege lifecycle M2M, provider event/operator/account contracts | First bounded lifecycle/operator slice | Authenticity/dedupe/replay/order, block/unblock/export/delete reconciliation, operator MFA/fresh step-up/recovery/registration breaker; 30-day grace/restricted cancellation/revoke/finalize/tombstones/reregistration; account/identity/report/artifact deletion; audit minimization/retention/purge and usage/quota/cost | Minimum | Parallel account/data work | Actual lifecycle principal and cross-domain convergence; no adapter for nonexistent hosted Project tables |
| D. Report migration/export/delete / DATA migration | No inventory, import or cutover | Report persistence/lifecycle, explicit bootstrap owner and backup plan; no Project prerequisite | Inventory → plan → stage → verify → activate → cutover | Backup/copy-first, stable IDs/exact bytes/hash/lineage, quarantine/idempotency/rollback/source preservation; invent no v1 fields or in-place rewrite; old report roots read-only, no indefinite dual-write; export completeness/status/expiry and backup-retention disclosure, no secure erase | Minimum | Planning and bounded report preparation may parallel BFF | Actual migration/export-delete/rollback acceptance |
| E. BFF / React accounts / APP | Accepted AuthDB/SessionSvc/OIDC/G17U/Action interfaces; composition absent | Accepted interfaces and synthetic settings for offline work | Next-priority candidate: bounded offline BFF then React accounts/report ownership | Opaque Cookie/CSRF/same-origin/session/recovery/abuse, exact operation transaction contracts, definite commit plus clean close before credential; actual target/6a/6b later | Minimum | Offline work does not wait for W8; no rebuilding accepted foundations | Actual 6a/6b and W8 for production |
| F. W3–W8 / Auth0-email-custody owners | Restricted profile and offline Action/scaffold exist; actual convergence incomplete | Named business/legal/security/billing owners and approved real work | Three environments, region/residency/reachability/plan/cost, permanent issuer/domain/origin/callback/namespace/settings, restricted actual entry/readback | Action full bytes/hash/runtime/deployed version/whole ordered binding; Resend actual account/key/DNS/templates/delivery/outage; separated login/provisioning/lifecycle principals; S1 rotation/revoke/recovery; normalizer/same-K2/mutation-epoch/cross-worker consistency; secret manager, remote state/locking/history/recovery; DA1–DA6 | Minimum | W3 → restricted W4/W5 → provider-only 6a alongside offline APP | Actual deployment acceptance and production W8; S3+SSE-KMS+use_lockfile remains leading candidate only |
| G. Selected sources / Source owner | Conditional targets; no new runtime in this slice | Per-source method/legal/commercial/identity approval | OpenCritic → IsThereAnyDeal → Gamalytic individual packets | Attribution/cache/retention/export-delete/cost/quota/exit, offline and separately approved live evidence; no silent fallback; OpenCritic not default full text, ITAD price/history not sales, Gamalytic estimates not official sales | Minimum at least one fully accepted new dimension; Preferred all three | Independent methods/runtime/acceptance track | Each source's actual gates; contraction does not waive new-dimension minimum |
| H. Hosting/managed PG/operations / O | No hosted runtime or actual restore delivered | Vendor/account/region/budget/TLS/roles/pools/migration owner and security contracts | Hosting/custody/observability/recovery packet | Secrets/access/Host-CORS/egress; redacted monitoring/alerts/abuse/quota; encrypted backup/PITR/portable export/isolated restore; canonical parity/RPO/RTO/retention/drills/incidents/exit | Minimum | Parallel platform/recovery preparation | Actual hosted security/recovery; no Project DB prerequisite |
| I. Product/support/release / Product owner | Default report-only local entry; release incomplete | Included accounts/report data/sources/lifecycle/ops/support and actual 6a/6b/W8 | Formative report/account work, real Gate2 and final candidate | Seven families, evidence/limitations and Steam user action; English prose vs metadata/review language; separate loopback unpacked/hosted extension/store matrices; browser/200%/downloads and final support evidence | Minimum; other Preferred/Post-v1.0 retained | Preparation can parallel implementation | Gates2–6 and separately authorized activation; no all-platform seven-family hosted claim without browser adaptation |

The convergence path is report-only entry → accepted-interface offline BFF →
React accounts plus owner-bound reports → report migration/export-delete/lifecycle.
Parallel W3–W8, source and hosting/recovery tracks meet with included product,
actual 6a/6b and formative evidence before Gates2–6 and authorized activation.
There is no Project PG → BFF/report migration/release arrow.

Gate1 remains Mixed/Narrow, closed with its limitations. Gate2 is mandatory:
at least three non-developers and four games total using contracted report/account
tasks; no retired Custom/decision task requirement and no AI/developer proxy
participants. Gate3 covers final-candidate security/legal/browser/200%/downloads,
owner isolation/report migration/restore/source/ops. Gate4 is independent
repository visibility. Gate5 freezes exact main/tree, scope/support/versions,
evidence hashes, migration/rollback and limitations. Gate6 needs a separately
Release-qualified executable tag/Release contract.

Historical pre-contraction estimates, not recalculated and not a current
remaining-work countdown: Gross Minimum34–61 / Preferred41–72; Critical14–24 /
16–27; Parallel20–37 / 25–45; Authentication9–14 / 11–17; AuthDB-4 4–7 included
in Data11–18; Data plus managed PG/recovery13–22 inclusive, not additive. No
mechanical subtraction, saved days, completion percentage or estimate-only
freeze follows. Required rotation/recovery remains Minimum. Email autolink/merge
remains forbidden. Teams/billing/federation/general crawling/bilingual UI/store
and other existing deferred boundaries remain Post-v1.0 or separately gated.

## 7. Security and evidence boundaries

G17AH's original 34-row meanings and proof README/SourceMap bytes are unchanged.
Scheduled generic proof expansion remains zero. Full L3, Proof-P1/P2 and strict-P0
internal observation remain incomplete; forbidden/deferred is not passed.
G17AG final full regression remains **OMITTED BY USER — NOT PASSED**. Failed
grants, quarantine, unknown outcomes and retention clocks are neither rewritten
nor restarted.

Issuer+subject, no email autolink, normalizer/same-K2, signup/signin intent
separation, at-most-one token POST per code, no automatic retry/second-secret
fallback, no UserInfo/refresh/custom audience/JWT-in-SPA, original per-operation
commit/rollback/close, provider/model outside DB and credential publication after
definite commit plus clean close remain unchanged. This is not anonymous hosted
approval, security reduction, account admission or a W8 waiver.

## 8. Acceptance record

On 2026-09-10 the user explicitly extended the write scope for two exact edits:
`backend/tests/test_offline_execution_contract.py` may select
`surface="legacy_workbench"` in its historical example isolation test, preserving
all original assertions; `frontend/src/AutomaticResearchReportResult.tsx` may
replace only the obsolete Saved work navigation phrase with Recent reports.
That approval alone granted no broader presenter, evidence or download behavior
change. The user subsequently approved repair and continuation of the reported
frontend and graph blockers, including the two DEV-only technical-demo guards.
The user then authorized reducing avoidable test costs first, with measured,
case-local test timeout increases only if needed, and explicitly requested this
principle in repository rules. AGENTS now records that standing exception while
preserving coverage, assertions, default workers/pool/parallelism, retries and
production/provider timeout contracts.

**LOCAL ACCEPTANCE COMPLETE — GIT DELIVERY PENDING.** The required local gates
below passed, with the explicitly bounded browser evidence reuse recorded below.
This pre-delivery checkpoint is not independent closure or a release-gate waiver.

| Gate | Observed result |
| --- | --- |
| Setup/interpreter/editable/import preflight | Passed for this worktree before execution; no manual installation/configuration change |
| Final focused backend | 242 passed, one warning, 31.42 seconds; final surface, late inventory corrections, seven-family regeneration and approved historical-example isolation |
| Ruff format / Ruff check | 342 files already formatted; all checks passed |
| Strict mypy src tests | No issues in 317 source files |
| Final full clean pytest | 5,395 passed, 26 warnings, 297.68 seconds |
| Full synthetic-hostile pytest | 5,395 passed, 26 warnings, 272.82 seconds; child-owned synthetic values and existing collection-early isolation/guards |
| Canonical offline CLI | Passed: seven paths, eight outputs, mock/fixture only, zero provider calls, active outbound guard; fresh external GUID output |
| Focused default App before final wording edit | Three passed; 7.81 seconds total after bounded query corrections |
| Full frontend attempt 1 | 873 passed, one failed; new continuity test exceeded its existing 5,000 ms limit; 1,059.21 seconds |
| Full frontend attempt 2 | Exit 1; 25 failed tests across nine files, 45 files passed; 1,505,092 ms outer process duration |
| Final frontend typecheck | Passed after the DEV-only graph correction and scoped test-query/focus edits |
| Normal production build | Passed after the DEV guard; 574 transformed modules; entry 592.15 kB, gzip 175.43 kB; existing >500 kB advisory retained |
| Actual production graph | First attempt failed; corrected build passed: one index entry, two JS chunks, 332 modules, zero forbidden legacy-exclusive workspace modules |
| Focused cost-reduction verification | 25 passed across nine files, 86.17 seconds; unchanged timeouts; 220 other cases filtered only for this focused command |
| Full frontend attempt 3 | Exit 1; 866 passed, eight failed across six files, 48 files passed; 1,088.43 seconds; seven test timeouts and one lazy-heading query timeout |
| Full frontend attempt 4 | Exit 1; 873 passed, one failed; 53 files passed; 1,068.20 seconds; a default one-second Saved work heading lookup in CustomAnalysis |
| Focused final Custom navigation correction | One passed, 54 other cases filtered; 6.94 seconds total, 2.14 seconds test time; final typecheck passed |
| Full frontend attempt 5 | Passed: all 874 tests in all 54 files, exit 0; 1,069.18 seconds (1,070.564 seconds outer duration), final Custom lazy-readiness correction; no Worker/RPC or unhandled error reported |
| Production preview legacy.html | SPA fallback displays default Research a game / Recent reports; only default resources and one health request, no legacy workspace request |
| Git delivery | **NOT STARTED**: no material/status commit, merge or push; status documents untouched |

The earlier clean-backend attempt had 5,386 passing and nine failing tests.
Eight failures were obsolete surface inventory expectations; the remaining
historical-example test needed the explicitly approved legacy selector. Those
corrections preserve all business assertions and are covered by both final full
backend runs. An initial final-clean launcher absence check failed before pytest
started because null assignment did not remove environment keys. Explicit removal
inside a new command-owned child proved all seven keys absent before execution.
No prior provider values were read or persisted.

Frontend attempt 2 included a repeated new-test timeout, heading lookup failures
and a legacy focus assertion that observed the preceding heading. The failed files
were App, App.reportOnly, RecentReportsWorkspace, ManualIntakeWorkspace,
ManualIntakeCandidateCards, CustomAnalysis, ManualIntakeCandidateSorting,
ManualIntakeBlockerNavigation and SteamBrowserHandoffWorkspace tests.

The bounded nine-file diagnostic selected those same 25 failed cases: 19 passed,
six timed out, 131.50 seconds. Measured timeout durations were 5,386 ms for default
App continuity, 25,845 ms for legacy navigation/catalogues, 6,294 ms for analyst
setup, 6,914/5,419 ms for history deletion/cancel/failure and 5,214 ms for isolated
Steam player-feedback pairing. CPU saturation and low available memory were
observed, but do not establish a universal cause. A two-case CPU-profile probe
passed in 17.31 seconds and produced only a mostly idle main-process profile;
it supplied no test-worker attribution. A temporary continuity timing probe
passed in 5.19 seconds total (2.26 seconds test time); no stage timings were
exposed by the reporter. All temporary timing statements were removed.

The cost correction scopes history-list/dialog/navigation queries, reuses still-
mounted form controls and confirmation buttons, and queries specific heading
elements while retaining accessible-name checks. Legacy navigation now waits for
actual focus after the lazy heading appears. Original request counts, privacy,
invalidation, reset, focus and result assertions remain; detached-control checks
were added where controls are reused. The corrected 25-case run passed in
86.17 seconds. Load differs between runs, so this is not a controlled performance
benchmark. Timeouts were unchanged for that run. The subsequent full attempt 3
still failed seven test budgets and one five-second lazy-heading lookup. No
worker/RPC or unhandled error was reported. It completed normally; no forced
termination, test retry or overlapping suite occurred.

Under the user's cost-first exception, final corrections wait for actual lazy
imports and heading visibility/focus, reuse result regions and filter/sort controls,
and preserve the existing cached/scoped batch helpers and full user interactions.
Seven demonstrated cases receive local test budgets; global configuration,
workers, pool, isolation, file parallelism, retries and reporter remain unchanged.

| Case | Prior full-run measurement | Old test budget | New local budget |
| --- | ---: | ---: | ---: |
| Default App selection/current report/history/Back | 5,049 ms after query scoping | 5,000 ms | 15,000 ms |
| Legacy navigation/catalogues | 25,635 ms after heading/focus correction | 25,000 ms | 60,000 ms |
| Legacy selected identity/diagnostic round trips | 15,886 ms | 15,000 ms | 30,000 ms |
| Two completed results, unique IDs and local associations | 6,448 ms | 5,000 ms | 15,000 ms |
| Blocker navigation with stale filter announcement | 83,382 ms with section caching | 60,000 ms | 120,000 ms |
| Five-card competitor primary-label/original ordering | 63,748 ms with section caching | 60,000 ms | 120,000 ms |
| Same-title reassociation before title-bearing handoff | 65,382 ms with cached/scoped batch helpers | 60,000 ms | 120,000 ms |

The Manual research heading lookup is corrected by waiting for lazy-import
settlement before querying and waiting for actual visible focus; its enclosing
15,000 ms test budget remains unchanged. The seven budgets are scheduling
allowances, not asserted product timing, a production timeout change or a
controlled benchmark. Full interaction counts, fixtures, substantive assertions,
privacy checks and acceptance scope are preserved.

The corrected eight-case run passed across six files in 37.51 seconds, with
135 other tests filtered only for that focused command. Its first selection
used an incorrect start anchor and matched zero tests (143 filtered, 8.44 seconds);
that execution is explicitly excluded, not a pass. The corrected selection ran
only after zero residual Vitest processes were verified. Full attempt 4 passed
873 tests and failed only the Custom draft navigation test: its Saved work
heading query used the default one-second lookup budget before lazy readiness
(4,789 ms test time; 15,000 ms enclosing budget was not exhausted). The seven
local-budget cases and corrected Manual heading case passed in that full run.

The final Custom test correction waits for actual dynamic-import settlement,
queries its h2 directly and verifies its accessible name, visible focus, retained
draft title and absent raw-file sentinel. It changes no timeout or production
code. The focused corrected case passed in 6.94 seconds total (2.14 seconds test
time), and final typecheck passed. Full attempt 5 then passed all 874 tests in
54 files in 1,069.18 seconds, exit 0, on those final bytes. This resolves the last
classified failure through the bounded readiness correction; focused results did
not replace the required full-suite gate. No further unchanged full run is needed.

The failed production edge was AutomaticResearchReportWorkspace →
lazy/AutomaticReportTechnicalDemoEntry → AutomaticReportTechnicalDemoWorkspace.
The initial external observer omitted this forbidden category; reviewing every
actual TSX module exposed the omission, which is retained as a failed graph gate.
The observer was corrected without repository configuration changes. After user
approval, only the lazy import and its render condition became DEV-only. The
normal production build and corrected actual graph then passed, preserving the
explicit development legacy behavior. Successful bundling and the safe preview
fallback alone were never counted as proof of full graph isolation.

Real Chrome acceptance used the user's explicit native 200% setting and
confirmation on the task page. The agent performed page interactions; it did not
claim an automated native zoom operation. Required actual CSS widths 320, 390,
640 and desktop 768/1280 had no horizontal overflow. A preliminary incorrectly
scaled 160 CSS-pixel probe was excluded rather than counted as 320. Viewport
overrides were reset, and CSS zoom remained 1.

Keyboard navigation, history/saved heading focus, Back opener focus, dialog focus
containment and cancel return, claim inspection, selected game/current report/
Evidence-tab continuity and separate saved-history detail were verified. Delete
and regeneration dialogs were cancelled without their mutation requests. The
seven families and successful delete/regeneration semantics are covered by backend
tests; the synthetic browser check does not claim real-provider regeneration.
The default page requested health only before explicit history entry; development
StrictMode produced two health effects. Explicit development legacy.html displayed
its local-development/historical-data notice. No legacy-exclusive workspace was
requested by the default page. Draft storage spies and a synthetic preexisting
draft passed in the App integration test; an unsupported browser initialization
probe did not provide browser-storage-spy evidence and is not counted as such.

Current and saved Markdown/JSON were downloaded through Chrome and only the new
task-owned download files were read back. Current files were downloaded again at
the user-confirmed 200% setting with identical bytes:

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Current Markdown | 162 | f58daa9fa064b5565c70f6649db76acb836807315be442e64918b73034ffb387 |
| Current JSON | 11069 | 229ec19aa88bc7ba157d026e89b7bd940c35fed8c32ab58c818be66276e48b76 |
| Saved Markdown | 76 | 2027df54e305c72a044b5fb93c7e3668c7f3a9bdf0f3825b2b04122a7c72cebc |
| Saved JSON | 6495 | a8e0d9b093f049e99dde03c82692450a48effd04cff5afe45c37f534866c0567 |

The final presenter wording was also read back in Chrome. Browser-control tools
later became unavailable in the active tool set, so no additional browser run
after the DEV guard is claimed. That guard preserves the tested DEV branch;
default navigation, report/evidence/history/download rendering and CSS bytes are
unchanged since browser acceptance. Its production difference is covered by the
corrected actual module graph and normal build. The earlier preview request
observation is retained as earlier-build evidence, not a new final-build browser
trace. These synthetic checks are not Gate2 non-developer samples, native Save As
acceptance, hosted extension support or an all-platform release gate.

At this checkpoint 50 approved paths are changed, including 39 source/test/HTML
files. UTF-8 without BOM, LF and exact readback checks passed for those code
files. LegacyWorkbenchApp equals B's App after the sole component-name
substitution. The only stable-rule change in AGENTS is the user's separately
requested cost-first, measured local test-budget exception. G17AH sections 5–6
retain SHA-256
12ad6351eebfc2254f04e0a25d8b32613b134c52cb81a3da5afca1930830e24a.
No infrastructure, migration, persistence, dependency/configuration, WebExtension,
handoff or milestone-history path changed.

The code-binding digest hashes UTF-8 lines `<file SHA-256>  <relative path>\n`
sorted by relative path for the changed source/test/HTML files. The task-owned
per-file manifest retains the individual hashes. Backend's 20 files bind to
7456dbd0594257d5a3b1880dbaceba695fb85a9cb8dd2732c9606a7d885289a5;
frontend's final 19 files bind to
5b3fcc0e8d78e93da8dd8a5d7cf26d42965277df3a760186629f8ac630a035e6;
the combined 39-file binding is
4560e7b8b7acfbf2d0cb36739fcca558e13f5bbfed41fea2281cccbba572d6b7.
A first updated manifest mistakenly included backend/README.md in the code
category and failed its binding check. The corrected source/test/HTML selection
matches every previously accepted backend file and its original 20-file digest;
no backend code changed and no backend test rerun was needed. That rejected
manifest remains excluded evidence. Final backend gates cover final backend
bytes. The fifth frontend full suite passed on the final 19-file frontend
binding; final typecheck and focused correction tests also passed. The production
build/graph bytes are unchanged by these test-only corrections. Prior browser
evidence retains the exact scope described above.

Task-owned synthetic evidence and temporary outputs are retained; nonessential
cleanup is omitted. After final frontend acceptance, fresh task-local FETCH_HEAD,
local HEAD/main/origin/main, native direct remote and GitHub connector still agree
on B's full identity, with zero ahead/behind. Final scope, primary/worktree and
protected-object checks precede M; no push readback is claimed at this checkpoint.

Real PostgreSQL, Terraform/Auth0 proof, actual sources/accounts, hosted restore,
Gate2 real users and production/Release gates are **OMITTED — NOT PASSED** here.
No new PG/verifier/infra/WebExtension/dependency/configuration bytes are authorized.

## 9. Delivery and stop boundary

The local feature is `codex/phase-6g-g17ak-v1-report-only-cutover`.
Material M has sole parent B and title
`feat: focus v1.0 on automatic reports and retire legacy surfaces`.
It contains approved material implementation/tests/docs only; handoff/history
push status is excluded. Mandatory gates precede a fresh moved-main guard, clean
primary B, --ff-only to M and the first main-only push:

```text
git push --no-follow-tags origin refs/heads/main:refs/heads/main
```

Only successful native/connector M readback permits S in PROJECT_HANDOFF.md and
docs/history/milestone_history.md, with title
`docs: record Phase 6G-G17AK push status` and actual M as sole parent. S records
completed M/first-push facts without predicting itself or the second push.
Final readback establishes B → M → S, clean task/primary and zero ahead/behind.
The feature stays local at M; no PR, remote feature or third status commit.

Fixed tag v0.9-provider-neutral-game-research remains protected:
annotated object3146118e5184a0ed50e0f26ab17e54443a47faa1,
peeled6f0f503a7367d5b3b5ccaf8d12fa8e583872c005, Release370723421.
No tag/Release/assets/visibility/metadata change is selected.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

Stop after this slice for independent G17AK closure/readiness review. Do not
start BFF, Project PG, migration, AuthDB-4, Auth0, sources, hosting or v1.0 release.
