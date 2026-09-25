# Phase 6G-G18F - React Account/Session and Protected Report Workflow Integration

## Successor review and bounded correction

The supplied independent review of final pushed G18F S
`4d680b175bd78d8167f15954bde0e09387f723d0` verified the remote identity/parent
chain and retained the recorded bounded evidence, but found that ordinary
hidden-to-visible revalidation hard-clears the report workspace. That review
deferred G18F product closure for this defect. The
[G18F.1 correction](phase_6g_g18f_1_foreground_continuity.md) now records the
implemented separation and its bounded native acceptance; independent
closure/readiness remains separate. This supplied review was not a
whole-repository security audit and did not rerun the 984/83/6313 suites, PG,
browser or native cleanup. It is not a complete unconditional G18F Pass.

The historical records below remain unchanged: completed user Send, saved-byte
downloads and real 200% evidence are not revoked. The specific trigger for
every historical marker disappearance is not known. Preflight, pending and
final-cleanup paragraphs describe different times. Old roots/keys were removed;
their historical trust and approvals confer no new G18F.1 TLS qualification.

## Historical status and authority

The explicitly approved candidate is implemented locally. Final frontend full
regression passed60 files and984 tests. Mandatory bounded native acceptance
subsequently passed in the user's approved Chrome profile at the trusted exact
HTTPS origin: real account/Cookie behavior, protected history, native extension
Send through React/BFF/task-PG, exact disk downloads, reflow, keyboard/focus and
user-established real200%. The final native run exited0 after the complete
canonical PostgreSQL matrix and owned database cleanup, with zero mandatory
skips. Both temporary Windows roots, task leaf keys and task database credentials
were removed; task services/container were stopped and removed. At this material
freeze no commit or push has occurred. Subsequent actual M/S identities and
completed push/readbacks belong to PROJECT_HANDOFF.md and milestone history.
Independent G18F closure/readiness and production acceptance remain separate.

Final pre-delivery reads on2026-09-12 through native Git and the GitHub
connector again resolved remote main to B, with the exact title/tree/sole parent.
Fresh task FETCH_HEAD and shared HEAD/main/origin/main matched. The existing
v0.9-provider-neutral-game-research tag retained both recorded objects; a fresh
connector read of Release370723421 confirmed its original title/tag, published
non-prerelease state and zero assets. No remote authority moved during repair.
The restricted sandbox account initially rejected the primary repository as
foreign-owned. Repeating the read under its actual Windows owner passed for all
39 other Windows worktrees, all clean; the same three historical WSL exceptions
remain unverified. No safe.directory, identity, proxy or Git setting changed.

Verified B: 05ccf70fee083823603d14ce6045d16c5feef7b5, title
`docs: record Phase 6G-G18E push status`, tree
3625ec5a8477bce02336937e886f8846847aed4b, sole parent
a8c0e6e5c99158721afb16478e7d6b99d203c047. Native fresh task FETCH_HEAD,
shared main/origin/main, direct remote and GitHub connector agree. The approved
local-only branch is codex/phase-6g-g18f-react-protected-reports.

Supplied independent G18E review: **Pass - bounded source/contract and
remote-delivery review, with repository-recorded execution evidence accepted**.
This is supplied review, not a new execution of G18E tests, PostgreSQL, browser,
private evidence or a whole-repository security audit. No G18E.1 blocker was
reported. G18E's historical failures, corrections, omissions and acceptance remain.

G17AK owns product scope; G17AH owns the sole current 34-row disposition and
DA1-DA6. G15 tiers/Gates1-6 and G16A data/recovery remain. This slice grants no
actual Auth0/Resend/source/model request, credential/private-proof access,
production activation, migration, deployment, dependency installation or new API.

## Preflight observations

- Existing assigned task worktree reused; no second worktree created. Initial
  detached HEAD was clean at verified B. All 40 registered Windows worktrees
  were clean; exactly three historical WSL working-directory exceptions remain
  unverified. Task and primary have distinct FETCH_HEAD files and shared refs.
- Schema-v2 Setup marker root and all six manifest/lock/supporting-README hashes
  matched. Python 3.13.11 executable, editable direct_url, imports and package
  sites resolve to this worktree. pip check and both npm dependency inventories
  passed. Setup marker postdates checkout's latest backend README commit.
  No marker, dependency, Environment, safe.directory or network setting changed.
- Initial restricted native HTTPS read failed to connect on port443. Allowlisted
  Process/User/Machine proxy and Git transport variables were unset; Git proxy
  configuration had no matching entries. DNS returned an address, independently
  of transport success. Platform-approved execution completed exact native reads
  and fresh fetch; no command-scoped proxy override was needed. The failed read
  is excluded from authority evidence.
- Existing PostgreSQL18.6 images are present. This is availability evidence,
  not a started task database or PostgreSQL acceptance.
- The user explicitly authorized necessary certificate installation and trust
  changes, then requested a retry. The first attempt could not complete its
  system confirmation; only its owned import/probe processes were stopped, the
  absent trust entry was verified, and its leaf private key was deleted. The
  retry's Windows warning subject and public fingerprint were inspected and
  confirmed. A fresh CurrentUser Root store read verified exactly one certificate
  with thumbprint 77D4684374419B3A3AF0FCEBD7BA1CBD972AF06B, no private key,
  expiring 2026-09-12 15:17:12 Asia/Shanghai. Its critical constraints limit the
  one-day task root to loopback/localhost; the root private key never persisted.
  The same-process post-import read failed; independent fresh-process reads
  succeeded. No broader trust or production readiness is claimed.
- Native Windows control subsequently stopped because it could not confidently
  identify the browser URL. On explicit user request, Chrome integration was
  used. Its first open failed with connection-refused because the prior probe
  had stopped. Restarting the same owned probe after fingerprint and issuer
  checks produced a real Chrome page at https://127.0.0.1:8443/ displaying
  Secure context: true, without a certificate interstitial.
- The user then explicitly authorized the original Chrome profile. This replaces
  the original independent-profile requirement for G18F acceptance. Task-created
  tabs and the exact task origin remain the boundary; no personal history,
  unrelated pages, credentials, or old private-proof material is authorized.
  Chrome integration's CDP remains scoped to the current tab origin. Existing
  Vite HTTP/changeOrigin and the extension's http://127.0.0.1:5173-only target
  still require the approved bounded configuration. Actual BFF/PG workflow,
  Secure-Cookie, extension Send, native200% and native download acceptance are
  **NOT EXECUTED**; the successful TLS probe does not substitute for them.

## Material manifest fixed before code edits

These paths define the bounded implementation plan, not completed changes.
A path is changed only when its listed responsibility is necessary. Any necessary
manifest correction is recorded before that path is edited. Status-only
PROJECT_HANDOFF.md and docs/history/milestone_history.md are excluded from M.

| Action | Exact path | Responsibility / necessity | Gate |
| --- | --- | --- | --- |
| Add | frontend/src/applicationProfile.ts | Closed startup local/protected configuration; refuse unsafe overrides | A |
| Add | frontend/src/applicationProfile.test.ts | Missing/local/protected/invalid profile and origin cases | A |
| Add | frontend/src/bffWire.ts | Independent strict session/auth/history/research wire DTOs and guards | A/B |
| Add | frontend/src/bffWire.test.ts | Actual wire shapes, binding, reordered keys and rejected extras | A |
| Add | frontend/src/bffTransport.ts | Exact same-origin operations, byte/time limits and saved-artifact integrity | A/B |
| Add | frontend/src/bffTransport.test.ts | Request ledger, limits, errors, redirects and exact-byte downloads | A/B |
| Add | frontend/src/accountSession.ts | Monotonic epoch, memory-only session/c1 and bounded serialized account operations | B |
| Add | frontend/src/accountSession.test.ts | Deferred account/race/invalidation/rotation cases | B |
| Add | frontend/src/AccountSessionBoundary.tsx | Shared React session gate, lifecycle/cross-tab invalidation and account panel | A/B/D |
| Add | frontend/src/AccountSessionBoundary.test.tsx | Four states, StrictMode, controls, lifecycle and privacy | A/B |
| Add | frontend/src/AccountSessionBoundary.module.css | Scoped responsive account panel styling | A/D |
| Add | frontend/src/reportWorkflow.tsx | Thin typed local/protected transport and pure presentation adaptation | A/B |
| Add | frontend/src/reportWorkflow.test.tsx | Shared workflow integration and protected zero-anonymous-request ledger | A/B |
| Modify | frontend/src/main.tsx | Resolve the startup profile and compose the same App through session boundary | A/D |
| Modify | frontend/src/App.tsx | Keep shared product shell; local-only health and epoch-bound destinations | A/B/D |
| Modify | frontend/src/GameMatchTechnicalPreviewWorkspace.tsx | Existing search/select/profile workflow uses typed selected transport | A/B/D |
| Modify | frontend/src/AutomaticResearchReportWorkspace.tsx | Existing Steam binding/continuation uses current protected transport | A/B/D |
| Modify | frontend/src/AutomaticResearchReportResult.tsx | Shared presenter separates current report/capture and exact saved downloads | A/D |
| Modify | frontend/src/RecentReportsWorkspace.tsx | Public owner-history view, explicit refresh/open/delete and scope | A/B/D |
| Modify | frontend/src/HistoricalAutomaticResearchReportResult.tsx | Display actual protected summary/lineage without invented filesystem fields | A/D |
| Modify | frontend/src/AutomaticReportRegenerationWorkspace.tsx | Server-issued same-scope intent; direct/browser continuation with current epoch | A/B/D |
| Modify | frontend/src/automaticReportHistory.ts | Pure history presentation types where needed; preserve local validation | A |
| Modify | frontend/src/automaticReportHistoryApi.ts | Existing local adapter remains distinct from protected history | A |
| Modify | frontend/src/automaticReportRegeneration.ts | Reuse pure request/binding helpers and preserve local contracts | A/B |
| Modify | frontend/src/automaticResearchReport.ts | Share substantive result guards without fabricated history fields | A |
| Modify | frontend/src/gameIdentityMatches.ts | Object-key-order-independent strict shared aggregate validation | A |
| Modify | frontend/src/steamBrowserHandoff.ts | Exact public bridge fields independent of JSON property order; original binding retained | A/B |
| Modify | frontend/src/steamBrowserHandoff.test.ts | Exact key sets: accept reordered fields, retain missing/extra/oversize/binding rejection | A/B |
| Modify | frontend/src/AutomaticResearchReportExecutionState.test.tsx | Added after full-suite finding: own missing jsdom scroll API and verify completed-result focus | A/B |
| Modify | frontend/src/CustomAnalysis.test.tsx | Added after measured 60s and 25s full-suite timeouts: scope existing replacement/metadata queries and await lazy readiness without changing assertions or budgets | A |
| Modify | frontend/src/App.test.tsx | Added after two full-suite cold-lazy heading lookup failures: await actual module readiness in existing shell round-trip cases, preserving every assertion including focus and all budgets | A |
| Modify | frontend/src/ManualIntakeWorkspace.test.tsx | Added after measured 60s full-suite timeout: scope draft controls in the existing storage case without changing assertions or budget | A |
| Modify | frontend/src/steamBrowserHandoffResult.test.ts | Added after full-suite findings: align JSON key-order expectation and make missing-field rejection explicit | A/B |
| Modify | frontend/src/downloadText.ts | Current-response lifecycle-safe download cleanup where required | A/B/D |
| Modify | frontend/src/LazyWorkspaceBoundary.tsx | Currentness for deferred navigation focus where required | B/D |
| Modify | frontend/vite.config.ts | Closed public profile build and qualified configuration seam; no trust bypass | A/D |
| Modify | backend/alembic.ini | Added by the user's subsequent deprecation-warning repair request: explicit OS path separator, preserving the single current path and all database objects | C |
| Add | backend/tools/verification/g18f_protected_workflow.py | Bounded synthetic OIDC/source/model and real-PG acceptance using existing resources | C/D |
| Add | backend/tests/unit/test_g18f_protected_workflow.py | Offline verification-owner contract and cleanup tests | C |
| Modify | backend/tools/verification/postgresql_foundation.py | Reuse existing canonical PG acceptance resources for G18F matrix | C |
| Modify | backend/tests/unit/test_postgresql_foundation_verifier.py | Canonical verifier preservation and G18F accounting | C |
| Add | docs/phase_6g_g18f_react_protected_reports.md | Actual contract, evidence, blockers and remaining responsibility register | Review |
| Modify | AGENTS.md | Short G18F current relationship only after actual implementation | Review |
| Add | frontend/README.md | Public profile/entry and qualification boundary; the path is absent at B, so the manifest action is corrected before creation | Review |
| Modify | backend/README.md | Bounded verification entry and existing resource composition | Review |
| Modify | docs/architecture.md | Actual shared React/BFF relationship and remaining production gates | Review |

The initial TLS probe qualified browser trust for https://127.0.0.1:8443 only.
Actual native composition then failed before server startup: existing BFF/OIDC
origin validation rejects IP literals. One bounded diagnostic reproduced the
failure and located BffAuthenticationHttpConfig's unchanged canonical-origin
guard; its exception output contained types and repository frames only. Both
failed attempts are excluded from acceptance. The first cleanup was read back
as zero gmi schemas and zero extra roles.

The corrected task origin is https://g18f.localhost:8443. Existing BFF and OIDC
configuration validators accept this name without runtime changes; a dedicated
unit check covers that prerequisite. Automated approval initially rejected
installation of its new public root because the thumbprint differed from the
earlier confirmation. The user subsequently explicitly approved the exact
fingerprint 3DF3A72D127A607C8AA38B1160EBF3CB36D73597. Approval was resolved then;
installation remained unverified until the later assistance and readback below.

The first authorized command referenced an absent filename and changed no trust.
After reading the actual task file inventory, the exact task-root.cer was used.
The .NET import waited on a Windows confirmation; only its ownership-verified
process was stopped before a Windows certutil attempt for the same certificate.
Computer Use inspected the warning's full subject and matching fingerprint.
Both the input attempt and one bounded window-activation recovery failed with
`failed to activate captured window`. A fresh Root-store read still found zero
entries for that fingerprint, and Chrome reported ERR_CERT_AUTHORITY_INVALID
for the corrected hostname. After the user arranged desktop/local assistance,
certutil completed with exit0. A fresh read verified the exact approved root,
no private key and expiry 2026-09-12 17:40:29 Asia/Shanghai. An old interstitial
tab could not be attached; a fresh task-created Chrome tab opened the corrected
origin normally and displayed Secure context:true. Native trust is qualified;
the probe remains separate from application acceptance. No interstitial,
certificate-validation or Windows protection bypass was used. Original-profile
permission remains sufficient and is not requested again.

The extension replaced its provisional HTTPS IP target with this single hostname
in the paths below, preserving original HTTP loopback support and production/
synthetic source-page separation. Its prior 74-test pass/builds bind only the
provisional target. Final hostname bytes passed77 tests, typecheck and both
production13-module/acceptance15-module builds. The user confirmed loading the
exact chromium-test directory in the original Chrome profile. Actual extension
Send remains unexecuted and is not inferred from that loading confirmation.

| Action | Exact path | Responsibility / necessity | Gate |
| --- | --- | --- | --- |
| Modify | webextension/manifests/chromium/manifest.json | Add only the exact qualified HTTPS optional host | Extension/D |
| Modify | webextension/manifests/chromium-test/manifest.json | Same exact optional target in the synthetic package | Extension/D |
| Modify | webextension/src/core/contracts.ts | Closed two-origin target inventory | Extension/D |
| Modify | webextension/src/adapters/chromium.ts | Query only those exact targets | Extension/D |
| Modify | webextension/src/adapters/offlineAcceptanceDiagnostics.ts | Exact target permission/query diagnostics | Extension |
| Modify | webextension/src/popup/main.ts | Explicit request for the closed optional target set | Extension/D |
| Modify | webextension/src/bridge/postCapture.ts | Post only to the current allowlisted exact origin | Extension/D |
| Modify | webextension/src/bridge/readMarker.ts | Refuse marker reads outside the exact target origin including port | Extension/D |
| Modify | webextension/tests/manifest.test.ts | Exact new permission ceiling | Extension |
| Modify | webextension/tests/chromiumAdapter.test.ts | Exact target-query contract | Extension |
| Modify | webextension/tests/offlineAcceptanceDiagnostics.test.ts | Exact permission inventory | Extension |
| Modify | webextension/tests/popup.test.ts | Explicit permission request inventory | Extension |
| Modify | webextension/tests/bridge.test.ts | Both target origins and foreign-origin refusal | Extension |
| Modify | webextension/tests/sourceSecurity.test.ts | Closed origin and no-network/source isolation checks | Extension |

An earlier TLS probe reported cssVisualViewport.zoom=2 and scale=1. A later
fresh hostname tab reported zoom=1 and scale=1; the earlier value does not bind
the new tab or establish application acceptance. The latter read completed only
after an unexpectedly long browser-tool call. Browser security policy rejected
chrome://extensions/; the user subsequently completed the exact unpacked loading.
A fresh task tab recovered Chrome integration after two stale attachment failures.

Windows Computer Use later found the exact task Chrome window, but its state
capture was stopped by tool safety policy because the current browser URL could
not be determined confidently enough. No subsequent Windows UI input was sent.
At that checkpoint the protected application and all native behavior gates were
unexecuted. Trusted TLS, extension loading and offline/PG results did not
substitute for native acceptance.

On2026-09-11 the user manually opened the exact HTTPS URL and reported
ERR_CONNECTION_REFUSED. Fresh scoped reads found the owned probe still listening
on127.0.0.1:8443, with one established connection and five CloseWait entries;
bounded direct IPv4 and IPv6 connection attempts both returned refusal.
Its unchanged single-threaded HTTPServer and the accumulated connections are
consistent with a stalled probe. The precise peer/request cause was not proven.
The URL provided earlier had not been freshly checked for responsiveness.

Fresh ownership checks bound the listener and its parent to this task's probe;
only those two processes were stopped, and both required ports were verified
free. The existing task PG container remained available. The exact approved root
3DF3A72D127A607C8AA38B1160EBF3CB36D73597 was still trusted, unexpired and without
a stored private key. No certificate, trust, firewall or proxy setting changed.

The existing protected build and unchanged native verifier were then launched
with the existing synthetic task PG and TLS resources. At20:40 the verifier
reported native-server readiness. Chrome integration attached to the user's
exact task tab, observed its connection-error page, reloaded that same URL and
read the actual Game Market Intelligence Agent account boundary: no confirmed
session, Check session again, Sign in and Sign up. This establishes application
startup and initial unauthenticated rendering only. No OIDC/Cookie/CSRF flow,
extension Send, responsive/native200% or filesystem-download behavior is claimed.
This native entry was stopped through its owned stop marker within the original
one-hour budget, before correcting the form-policy defect recorded below. It
exited0 with the complete PostgreSQL18.6 canonical matrix, thirteen-revision
lifecycle, role/security cleanup and zero mandatory skips. Its final line
explicitly required independent review of browser evidence. That PG result does
not pass the incomplete native workflow; earlier completed PG verification
retains its independent recorded result.

Later native observations on the same frozen application build established the
real top-level BFF sign-up transition to the synthetic identity page. Only
visible page text was read there; full authorization URLs and hidden fields were
not exported. The task transaction Cookie was observed with Secure, HttpOnly,
SameSite=Lax, Path=/ and the exact task hostname. No Cookie value was printed,
and this transaction Cookie does not establish an application session.

Cancel synthetic authorization failed with Chrome ERR_BLOCKED_BY_CLIENT.
One retry explicitly requested by the user failed at the same submission.
A subsequent user-requested bounded diagnosis found that even GET access to
/__g18f/authorize was blocked by the client, whereas /__g18f/control loaded
normally. Browser event/log inspection did not identify the interceptor.
Neither cancellation, callback completion nor sign-in is counted as passed.
No route rename, interception bypass or security-setting change was used.

The initial anonymous account boundary was inspected at320,390 and640 CSS-pixel
viewports, with screenshots and DOM geometry: document scroll/client widths
matched305/305,375/375 and625/625 respectively, and all three buttons stayed
inside each viewport. Native Tab traversal reached Check session again,
Sign in and Sign up in order with visible focus. The original viewport was
restored. This limited anonymous-page evidence does not cover authenticated
reports, dialogs, downloads or real Chrome200%; the measured zoom baseline was1.

A fresh Windows Computer Use read-only toolbar capture again stopped under its
URL-confidence safety policy, before any Windows UI input. The user then supplied
the extension-menu screenshot. It revealed a site-enabled content blocker, but
its involvement is unproven. The user confirmed pausing AdBlock for only the
task hostname. A fresh Sign up -> Cancel synthetic authorization attempt still
failed with ERR_BLOCKED_BY_CLIENT. The user then confirmed restoring that site's
original ad blocking. The bounded pause did not resolve the failure; no specific
interceptor has been identified, and other browser/tool safety settings remain
unchanged.

The user independently opened the same submission URL in an incognito window
and supplied its method_not_allowed JSON response. The Chrome integration could
select that exact user-opened task tab and read the same response. The fixture
registers this path for POST only, so this GET observation proves reachability
in that window, not successful authorization. A fresh UI-driven Sign up -> Cancel
in the user-opened window still produced ERR_BLOCKED_BY_CLIENT on submission.
Those attempts did not establish a callback or application session. The user's
subsequent manual comparison returned HTTP403 instead of a client block. Source
inspection identified a concrete fixture conflict: its no-referrer document
policy makes native form POSTs send Origin:null under the
[Fetch Origin algorithm](https://fetch.spec.whatwg.org/#append-a-request-origin-header),
while the unchanged fixture requires the exact HTTPS origin. This explains a
403 path; no specific cause is asserted for the earlier client blocks.

The bounded repair changes only the synthetic HTML page policy to strict-origin,
preserving Origin for HTTPS form submissions while excluding authorization paths
and queries from Referer. Redirect/error responses retain no-referrer. The exact
HTTPS/Host/Origin/Sec-Fetch-Site checks, original BFF handlers, routes, callback,
single-use attempts and body bounds remain. Tests explicitly retain rejection of
Origin:null and verify both form-page and callback policies. The new assertions
first failed against the original verifier in8 cases (11 passed, one upstream
warning,2.22s), then both verifier-owner files passed52 tests after the repair
(one upstream warning,2.27s). Ruff format/check passed394 files, full strict mypy
passed368 src/tests files, and clean full pytest passed6,313 tests with one
upstream warning in284.51s. The first amended synthetic-hostile full run also
reported6,313 passed/one warning in240.86s, but its enclosing PowerShell command
exited1 when the post-test key-presence assertion failed after the .NET null
setter. That complete command is not counted as passed; the exact removal cause
was not inferred. A separate seven-key synthetic probe using PowerShell
Remove-Item Env: passed with zero remaining Process keys and no User/Machine
environment writes. The corrected complete hostile command then exited0:
6,313 tests passed with one upstream warning in240.95s, followed by explicit
confirmation that zero synthetic hostile Process keys remained. The code was
unchanged between these runs. The corrected native server then started using the
same approved task resources. The user-opened incognito tab had been closed, so
the still-open original Chrome task tab was used.

On this frozen build, real Chrome observed the synthetic authorization page with
Referrer-Policy:strict-origin and the original sign-up API with no-referrer.
Cancel submitted POST with the exact HTTPS Origin and Sec-Fetch-Site:same-origin,
received303 to the original callback, then303 to the app, followed by200
bootstrap and an anonymous UI. No403 or ERR_BLOCKED_BY_CLIENT occurred in this
corrected cancellation. Synthetic account A subsequently completed the original
registration/callback chain, opened the protected workspace, and had the task
application Cookie with Secure, HttpOnly, SameSite=Lax and Path=/; values were
not exported.

The same Chrome session completed Wikidata search/explicit selection, direct
report generation, saved history, reopen, same-scope regeneration and explicit
Refresh/Open of a generation1 child with the generation0 parent/root IDs and
metadata/lineage v2. Escape cancelled the delete dialog, preserved both records
and returned focus to its trigger. Confirming deletion removed only the synthetic
child, retained the parent and moved focus to Recent reports. Rotation kept the
same session row while clearing the displayed reports and game input. Synthetic
account B then completed registration, showed no old A content and listed zero
reports. A direct top-level attempt to read A's known report path was blocked by
the browser integration; it is not counted as a server cross-owner denial test.
After returning to the app, normal sign-out removed the protected workspace and
the task application Cookie.

These observations are a bounded native subset, not full gateD. The search
also exposed a separate fixture defect: the synthetic IGDB identity transport
returned the broader report-source payload, which the unchanged strict identity
adapter rejected. Wikidata remained available and the UI accurately disclosed
partial coverage. The service then stopped gracefully with exit0, the complete
canonical PG summary, role/security cleanup and zero mandatory skips before the
fixture edit. Extension Send, native disk downloads, real200% and the remaining
native matrix are still incomplete.

The identity-only fixture correction is confined to the canonical PG verifier:
query_games now returns only allowed identity fields for the same synthetic
IGDB1942/title. The source-report payload and production adapter remain intact.
The canonical search case now requires both providers to complete with exactly
one record each and the exact IGDB1942/WikidataQ42 IDs; a nonempty partial result
can no longer pass this case. Ruff format/check passed394 files, full strict
mypy passed368 src/tests files, and both verifier-owner test files passed52 tests
(one upstream warning,2.06s). The unchanged full pytest/CLI/frontend checks retain
their previous byte-bound results; the changed nested fixture and strengthened
assertions require the new complete canonical PG/native run. Its first attempt
stopped before server startup with bff_direct_research_http_failed. The added
identity assertion incorrectly expected string"1942"; the unchanged strict
IgdbProviderIdentityRecord and its projection use integer1942. The assertion was
corrected to that exact public type, without widening the provider checks. A
read-only task-PG cleanup check then found zero gmi schemas and zero extra roles;
both native ports were unused. The failed intermediate verifier SHA256 was
cd7d4cff0fc993188666d7759a6ae2a8e55689d25ba7dcfffc0cf80961af475d. The earlier
pre-identity-fix PG-verifier SHA256 was
ec6f715308fe2bdfc104062baae48baff8ce0f90ddbe4d03fae6c2515a49b84f. Corrected
canonical PG execution subsequently reached native readiness at22:08:24 after
all pre-native matrices; the bounded run later completed its final lifecycle
and cleanup successfully, as recorded below. The integer-corrected verifier also passed Ruff394,
strict mypy368 and both verifier-owner files52 tests (one warning,2.16s).
Real Chrome then completed synthetic account A registration, returned both
identity providers completed with one record each, selected the combined match,
and generated a saved combined IGDB/Wikidata report with2/2 sources and fresh
relation revalidated. At320/390/640 CSS-pixel widths the report controls stayed
within the document width (client/scroll widths305/305,375/375,625/625). Screenshots
confirmed readable wrapping, and evidence-inspector keyboard close returned
focus to its originating Inspect evidence button. The viewport was restored;
Chrome's authoritative layout metrics still showed page zoom1, so none of these
observations is real200% acceptance. A native age-gate response and explicit
Prepare browser handoff reached Waiting for extension on the exact AppID1145360;
protected disk downloads and real200% remain pending; no successful native
extension-to-BFF submission has yet been established. The first pairing expired
before the user acted. A fresh user-requested pairing was created at22:44:17
with expiry22:54:17. The user's extension screenshot subsequently showed exact
permission granted, one matching tab, one marker read and zero valid markers.
At22:52:46 the inspected GMI page had no marker or selection and showed a session
observation at22:52:15, before that pairing's expiry. This supports lifecycle
invalidation as the current diagnosis: returning the GMI document to visible
unconditionally revalidates the session and clears private work. The exact
intervening user/tool focus sequence was not captured, so it is not asserted.
No extension permission or marker-validation guard was relaxed. After the user
confirmed keeping GMI foreground, a new pairing at22:58 had an existing DOM
marker, matching protocols/AppID/revision, valid22-character public identifiers
and expiry23:08:42. The next user screenshot still reported zero valid markers.
This attempt did not settle the focus-sequence diagnosis. Network observation
returned no retained events and is not evidence of an absent submission. A later
BFF history read showed only the previously saved combined report and no Steam
report. A further generation returned research_rate_limited; this is consistent
with the unchanged registry rejecting another initial flow while that session's
pairing remains active, and was not bypassed or recorded as successful.

The current canonical PG/native run subsequently ended under its original
one-hour budget, with the owned stop marker preserved, exit0, every canonical
matrix/lifecycle/security/role cleanup passed and zero mandatory skips. Both
native listeners were then verified absent. These final PG results bind the
integer-corrected verifier hashes below; native extension acceptance is still
incomplete.

A bounded diagnostic-only correction in the existing offline extension adapter
adds a separate exact-origin-gated read of marker-element presence and document
visibility. The popup reports only aggregate counts, labelled diagnostics v2;
no marker value, credential, capsule, owner or page text is added to diagnostics.
The production graph excludes this helper. The existing read/parse/post rules,
permissions, target inventory, worker capture, BFF and frontend remain unchanged.
The extra snapshot is a separate observation, not an atomic reconstruction of
the preceding Send. Its new tests distinguish absent elements, rejected markers,
failed state reads and origin navigation without inspecting an unapproved DOM.
Typecheck passed. The first full extension command stopped before test discovery
because sandboxed esbuild could not read ancestor/config directories; zero
residual worktree Vitest processes were verified. The unchanged command in an
allowed execution context passed12 files/83 tests,4.53s at23:12:22, exit0.
Production13-module and acceptance15-module builds passed209ms/225ms. Production
JavaScript contains zero v2 diagnostic occurrences. Backend/frontend full checks
retain their previous byte bindings and were not redundantly rerun for this
isolated diagnostic change. The user confirmed reloading the existing unpacked
acceptance directory. A fresh native run reused four byte-verified task TLS
files and the unchanged approved public root; prior markers were preserved,
ports were free and the same labelled PG container was verified. After canonical
pre-native checks it reached readiness around23:18. Synthetic account A signed
up through the real callback, the age-gate scene was selected, and a fresh
explicit pairing had a present, format-valid public marker with expiry23:31:22.
The assistant kept the turn open through the whole pairing window and did not
operate the GMI tab while waiting. No operator result arrived during that window.
After23:31:22, the page showed Expired with the Steam binding still present,
no marker and no saved-report notice. This establishes expiry without an
observed accepted capture; it does not prove whether the user pressed Send or
identify the earlier defect. That server subsequently reached its one-hour
runtime budget without a stop marker and exited1 with the safe
`bff_direct_research_http_failed` summary. This run is **FAILED**, not a final
canonical-PG Pass. On September12 around02:08, read-only checks found both
native ports absent and zero task gmi schemas/extra roles after cleanup. The
previous completed canonical run's Pass retains its own byte and run binding.

When the user was ready to Send again, a fresh owned run directory received only
four hash-equal copies of the existing task TLS files. The exact approved public
root remained trusted, without a private key, and unexpired; no trust setting
changed. The same labelled task-PG container was verified. The unchanged verifier
bytes reached native readiness around02:14 on September12. An HTTP preflight of
the exact offline source returned200, no redirect,1192 bytes, HTML/no-store and
no Content-Disposition. Synthetic A completed the real registration callback;
the normal search, exact selection, Steam binding, source guard and explicit
Prepare path established a present marker with expiry02:27:18. Before that
expiry, the user supplied a native popup screenshot showing diagnostics v2:
permission granted, exact-query tab IDs1, marker reads1, valid markers0,
state reads1, exact origins1, marker elements0 and visible targets0. This
confirms a successful exact-origin state read with an absent marker element;
it is no longer just an unclassified marker-parse failure. It does not establish
when or why the element disappeared. A subsequent GMI DOM read around02:21
showed Checking your session, visible state and no Steam binding or marker.
Source inspection confirms that a hidden-to-visible transition invokes session
revalidation and private-state cleanup. No event trace proves which transition
caused this attempt's failure, and the later diagnostic read itself may affect
visibility. No extension or BFF acceptance is claimed.

The next attempt isolated browser-control transitions without changing the
required session boundary: the user performed sign-in, selection, binding,
Prepare and explicit offline Send entirely manually while the agent refrained
from reading Chrome. The supplied native popup screenshot confirmed sending to
the exact paired GMI tab. The agent then revalidated the session and opened
Recent reports through the real BFF: one saved browser-assisted IGDB + Steam
bilingual player-feedback report was present, generated at18:26:37.652502Z and
saved at18:26:37.677721Z on September11 (02:26 local September12). Its report ID
is `report-69778f6f3ad5`, research object `game-16f42d7f782f`, generation0,
initial refinement, metadata/lineage2, and six collected sources. The protected
detail request returned200; the reopened report contained the exact synthetic
offline product description. This establishes user-operated native extension
Send -> React -> BFF -> task-PG publication -> protected history/reopen for this
family and these bytes. It supports browser-control/visibility interaction as a
factor in prior failures, without proving the exact triggering event. No
automatic replay, marker injection, timeout extension, permission change or
session-guard relaxation was introduced.

The same protected detail declared stored Markdown21482 bytes with SHA256
`541ce1e6e7482c459202aa1218624dbc40d5e955ff422be3d6d6b0b0b207fd34`
and JSON53712 bytes with SHA256
`2af6b93a60924519f69f671b13ea23bbfa8afff93e5a5f9aa4d149dd74df6529`.
The exact Known Folder Downloads mapping and pre-action zero matching files
were checked, along with the existing empty task download destination. The
explicit saved-Markdown button issued the protected artifact GET and received
200/text-markdown. Initial disk readback found no matching file; the user was
asked to complete any native Save As dialog to the prepared task directory.
The user subsequently identified Chrome's actual custom download directory;
only files bearing this task's exact report ID were inspected. The first
Markdown file was created at18:30:59.797333Z and matched the declared21482 bytes
and SHA256. A snapshot of that actual directory contained one Markdown and no
JSON. The saved-JSON button then produced a new53712-byte file at18:34:50.259045Z
with the declared JSON hash. One explicit repeat of the idempotent saved-
Markdown download completed after this correct-destination snapshot, creating
the observed `(1).md` collision suffix at18:35:08.492512Z with the same21482
bytes and hash. Both protected artifact GETs returned200. This proves browser
download completion by disk readback, including the corrected pre-action
snapshot; HTTP responses and the download bubble alone were not used as proof.
No native Save As dialog was exercised: **NOT EXECUTED**, and not separately
mandatory under AGENTS. The existing Chrome download settings were preserved.
The three synthetic files remain at the user's actual custom destination.

The user explicitly set only the GMI site's real Chrome page zoom to200% and
confirmed the exact value in browser UI. Before in-page acceptance, CDP
Page.getLayoutMetrics independently reported cssVisualViewport.zoom2 and scale1;
it still reported zoom2 afterward. Report, Markdown and JSON views had document
client/scroll widths760/760 CSS pixels with zero out-of-bounds controls. The
regeneration and delete dialogs remained within the768-pixel modal document,
with a640-pixel dialog, bounded vertical content scrolling and visible actions.
At200%, opening evidence focused its heading; Tab reached Close evidence and
Enter returned focus to the originating Inspect evidence control. Regeneration
and deletion were cancelled with Escape and returned focus to their triggers;
no intent-creation, generation or DELETE request was sent. Report tabs remained
usable. A specifically enabled Runtime/Log observation window around delete
cancellation and JSON/Markdown navigation recorded zero errors/warnings and
zero task requests. This is user-established, independently observed real zoom
with agent-performed in-page acceptance, not automated zoom setting or a CSS/
viewport proxy. Final explicit sign-out removed the private workspace and left
zero Cookie names for the exact task origin. The newest native run received its
owned stop marker before the one-hour budget. The final canonical verifier
subsequently exited0: PostgreSQL18.6/180006, headg17aj0013,13 revisions,
8 tables/107 columns/36 indexes/32 policies/14 functions, all BFF matrices,
full lifecycle/security/role cleanup passed and zero mandatory skips. Read-only
post-run checks found zero gmi schemas, zero extra roles and zero listeners on
the two native ports. The exact labelled ephemeral task-PG container was then
stopped and removed after verifying no bind/volume mount; no image or volume
was removed. Docker reported its `--time` flag deprecated in favor of
`--timeout`; the cleanup itself exited0. Six remaining task leaf-key files and
one task database credential JSON were deleted by exact validated paths.
Public TLS manifests and stop markers remain; no private material was retained
in the repository. Windows PowerShell's exact root removal failed with the
user-root-store UI restriction and left the certificate present. The system
certificate utility then removed both exact task roots after the user's
corresponding Windows confirmations; both commands exited0. A fresh store read
confirmed zero entries for both recorded fingerprints. One intermediate
read-only PowerShell command had a parse error before execution; its corrected
read is the qualifying result. No unrelated root or browser setting was changed.

The completed native run's stop marker remains intact. A new task-owned run
directory contains four byte-verified copies of only this task's existing TLS
materials, reusing the user-approved public root fingerprint and unchanged leaf.
No root key was generated or copied, no certificate was installed, and no trust
setting changed. Before restart, both native ports were free, the exact public
root was still valid, and the same labelled task PG container was running.

The prior verifier SHA256 was
447c2148596d4f5294cb9ca2ec4ed655bf45fefebed15f68400bf208fb412278 and its test
SHA256 was e181248f050f892adedc9d6766181b36b43970fa623e9aeb79b54129085a6e56;
earlier acceptance results remain bound to those bytes. The changed verifier and
test require their own final acceptance binding below.

The candidate changes no backend production handler, schema, migration, RLS,
grant, core algorithm, provider/model/prompt, dependency/lock, CI, Environment or
infrastructure. The separately requested one-line Alembic path parsing change
is recorded below.

The current working-tree manifest audit found54 changed paths, all inside the
60-path plan; neither status document changed. Six planned paths proved
unnecessary and remain byte-unchanged: automaticReportHistory.ts,
automaticReportHistoryApi.ts, gameIdentityMatches.ts, downloadText.ts,
LazyWorkspaceBoundary.tsx and test_postgresql_foundation_verifier.py. They are
not material changes merely because they appear in the prospective plan.

## Implemented candidate contract

Missing/local startup selects the existing local product. Only the literal
protected profile selects the same App inside AccountSessionBoundary; empty or
unknown values fail closed. Protected startup requires HTTPS and forbids a
nonempty VITE_GMI_API_BASE. No query/storage selector or anonymous fallback is
used, and the ordinary default remains local.

The transport owns 23 fixed JSON operations and the two report artifact kinds.
Paths remain under /api/v1: session/sessions/auth, game-identities/matches/resolve,
reports and research-reports. The original callback remains server navigation.
Requests use same-origin credentials, no-store and redirect:error; GET has no
body or Content-Type. Sign-up/sign-in send {} without c1, then navigate to the
unchanged validated server authorization URL. Other mutations require the
current memory-only c1. Strict DTOs accept reordered exact keys but reject
missing/unknown fields, invalid relationships and oversized responses.
The response ceilings are 16KiB errors/session, 64KiB control/history lists,
512KiB search, 16MiB report projections and 1MiB saved artifacts; streamed work,
fatal UTF-8 decoding and JSON depth/node counts are bounded.

The four UI states are checking/authenticated/anonymous/unavailable. Private
work is discarded before invalidation listeners run. Monotonic epoch plus
observation and operation/scope revisions guard responses, old401, finally,
focus, timers, bridge messages and downloads. Account mutations are serialized;
same-row rotation still changes the epoch. Uncertain mutations close private
access and require explicit checking, without automatic replay. Cross-tab
signals carry only invalidation; foreground, page lifecycle and bfcache restore
revalidate the session. c1, pairing secrets, raw captures and private reports
are not browser-persisted.

| Report family | Initial path | Exact-scope regeneration |
| --- | --- | --- |
| IGDB profile | Explicit IGDB selection, direct pipeline | Fresh server intent, direct run |
| Wikidata profile | Explicit Wikidata selection, direct pipeline | Fresh server intent, direct run |
| Combined IGDB + Wikidata | Explicit aggregate selection, existing full/partial result | Fresh server intent, direct run |
| IGDB + Steam store | Existing direct family | Fresh server intent, direct run |
| IGDB + Steam store browser | Existing eligible continuation | Fresh server intent, original browser begin/submit/cancel |
| Player feedback direct | Ordinary Steam-bound Generate report | Fresh server intent, direct run |
| Player feedback browser | Eligible direct failure then explicit extension Send | Fresh server intent, original browser begin/submit/cancel |

The shared presenters keep a valid current result separate from saved status.
The five protected statuses remain saved, save_unavailable, commit_uncertain,
committed_response_unavailable and conflict. Uncertainty never asserts absence
or authorizes regeneration replay. History uses actual public summary/detail
DTOs, latest-five, immutable lineage, explicit refresh/open/delete and readable
metadata-v1 without regeneration. Saved Markdown/JSON comes from the exact GET
artifact path and must match declared bytes and SHA256; current-response
downloads retain their separate meaning. Native disk readback passed for both
stored formats with exact bytes/hash. Native Save As was NOT EXECUTED and is
not a separate mandatory gate under the applicable AGENTS contract.

Original handoff origin/source/pairing/nonce/AppID/revision/expiry checks and
single-use capture remain. The extension supports the original HTTP target and
only the added https://g18f.localhost:8443 target, with explicit optional host
permission; synthetic source-page support remains confined to chromium-test.
No extra provider traffic, cookie/history/webRequest permission or automated
capture is introduced. User-operated real extension Send and its React/BFF/PG
publication/history path passed with the approved offline product fixture.
This establishes bounded loopback acceptance, not live Steam, hosted-extension
or browser-store support.

## Mandatory acceptance matrix

A: frontend `npm run typecheck`, focused owning-file `npm test -- --run <files>`,
canonical `npm test -- --run` and local/protected `npm run build`. Use explicit
nonsecret profile settings only; do not read real .env. Canonical full Vitest
keeps default workers/pool/isolation/timeouts/retries and an external waiting
allowance of at least30minutes. Inspect task Vitest processes before every run.
Record actual commands, test counts, module graphs and source bindings afterward.
Fixtures belong to the added tests. Budgets derive from current AGENTS and BFF
response limits, not historical test counts.

B: deterministic deferred promises/barriers cover late success/error/finally,
same-row rotation, cross-user equal report IDs, two sessions, cross-tab signals,
pagehide/pageshow/bfcache/foreground, hidden/lazy/focus callbacks, bridge expiry,
old401 and download cleanup. No random retry, private storage or token rendering.

C: current canonical `python -m tools.verification.postgresql_foundation` plus
its G18F composition matrix use only owned real PG18.6 and synthetic transports.
Backend Ruff format/check, full strict mypy src/tests, focused tests, clean/full
synthetic-hostile pytest and `python -m tools.verification.offline_cli_smoke`
retain current canonical boundaries. Exact command options and task-owned output
roots are selected from the actual verifier CLI before execution; no execution
or case count is preclaimed. Heavy gates run serially. Four old explicit auth-PG
entries are individually NOT RERUN unless actually executed in this slice.

D: trusted same-origin HTTPS + native Chrome in task-created tabs of the original
profile (explicit user amendment) + actual BFF/task-PG:
Secure/HttpOnly Cookie behavior, OIDC top navigation/callback/bootstrap, account
invalidation, bridge explicit Send, exact native download disk bytes/hash,
keyboard/focus/dialog/announcements,320/390/640 CSS-pixel reflow and actual200%.
Viewport/CSS zoom, ASGI headers, synthetic capsules and Blob creation do not
substitute for native gates. Record source-bound native evidence only after
qualification and frozen tested bytes. Current status: PASSED within the bounded
synthetic/task-PG scope. Actual HTTPS authentication/cancellation, Cookie flags,
saved history/reopen/regeneration/delete, account invalidation and320/390/640
reflow were observed in the earlier completed runs. The final completed run
adds user-operated native extension Send through React/BFF/publication/history,
exact stored Markdown/JSON disk readback and user-established, independently
observed real200% interaction/focus/dialog/console/network acceptance. The
separate native Save As dialog is NOT EXECUTED, not required by AGENTS. This is
not actual-provider6b, hosted support, production or independent closure review.

Evidence is bound to production/test/verifier bytes with separate Git blob SHA
and file SHA256 fields once the corresponding candidate checks are complete.
Required-gate failures block delivery; omissions are never passed. Original
failures, corrections and justified reruns remain explicit.

## User-requested deprecation repair

During final acceptance the user explicitly requested deprecation-warning fixes.
That bounded amendment adds only `backend/alembic.ini`'s `path_separator = os`.
The existing single `prepend_sys_path = .` still parses as exactly `["."]`, and
head remains g17aj0013. No dependency, migration, Environment, warning filter or
installed package is changed. This follows the documented
[Alembic path separator contract](https://alembic.sqlalchemy.org/en/latest/changelog.html).

The ten existing migration/model test files responsible for24 repeated Alembic
warnings passed63 tests in1.55s, with `-W error::DeprecationWarning:alembic` and a
fresh external basetemp. No warnings were emitted. A separate parser/head check
also passed with all deprecations treated as errors. The preceding clean/hostile
full regressions retain their pre-amendment warning counts. The focused result
binds the amended configuration. The subsequent full canonical PG matrix also
passed against this configuration, including the complete thirteen-revision
lifecycle and cleanup with zero mandatory skips.

The remaining TestClient warning comes from installed Starlette1.6.0 reading
`anyio.abc.BlockingPortal` under AnyIO4.15.1. On2026-09-11, the
[upstream main source](https://github.com/Kludex/starlette/blob/main/starlette/testclient.py)
uses `anyio.from_thread.BlockingPortal`, while
[PyPI's current release](https://pypi.org/project/starlette/) remains1.6.0.
No released fix was found. This upstream warning remains visible; no vendored
patch, downgrade, source-branch installation or suppression is introduced.

## Candidate source bindings

The following are distinct Git blob SHA-1 and file SHA256 identities, read from the
current candidate after the pending-versus-completed scroll correction.
They do not turn a pending or failed gate into a pass. The extension final
offline gates and the 47-test shared-workspace pass bind the corresponding
unchanged entries. Backend final fixture and amended-config qualification are
recorded below. Final frontend full regression passed against these unchanged
source/test bytes; bounded native acceptance subsequently passed with the final
extension diagnostic bytes and unchanged frontend/backend candidate. Any later
runtime or test edit requires refreshed binding and affected checks.
No private artifact is included.

| Owner | Path | Git blob SHA-1 | File SHA256 |
| --- | --- | --- | --- |
| Configuration | backend/alembic.ini | 09c797812e5b2dc5e66d9097b6c9cde2363dfcac | e92582c743fce40d0137d10671031c1428ef2acd5d296df419719e0abe1d356e |
| Production (startup) | frontend/src/applicationProfile.ts | 91ba6697dc5fefb8ab0e4c2b11141d2afd192824 | 92b3e7894f5e35b90e28506d1f739dc1d4de1918a9192f9709ffdfbe8ec2065e |
| Production | frontend/src/bffWire.ts | df86ea6770db44732507bfe5026b175692e5354c | 1fa0bc87d323df9a5d1adfdf9ca5ebfa97244c8a73882d3038ca33f4436d229e |
| Production | frontend/src/bffTransport.ts | d07a4e01df1c873758a5154af5618bb25869b479 | 92cc44cb229a68a786c8dc853e6040daddfc0aa6d2faa14546d6ca8352097a94 |
| Production | frontend/src/accountSession.ts | cce7c940c48dacd2e50480fc34c1c276e5f9503c | f6300f9f85d1cd1db0acad06106f96c56106cd070ac4f2745e1584899c976d41 |
| Production | frontend/src/AccountSessionBoundary.tsx | 918540d6faf9609b83beb0e09879172cf03486de | 690dfc6e3f475b6118611606dad95386cdd5e576e5ed4548f57e4479b4de2420 |
| Production | frontend/src/reportWorkflow.tsx | 5e207e8ab067f1d85b92d045e5182de1275bb493 | 29564432d5d05385130c8f1d441d59b654ece72b970eaed61ffda44f1757682d |
| Production | frontend/src/AutomaticResearchReportWorkspace.tsx | a2fa16c4e267e36ee085a0e454b361a23dc1e4ef | 78ea8c53bc26b79ad83681ea5db585a00c381564748aa9b622f8a688394618fe |
| Production | frontend/src/AutomaticReportRegenerationWorkspace.tsx | af68099f16f8e2f52694326b577ab5be6be064d3 | 9812156e7adc566714fbf61044590d8fcf627a80d1d2b699b828f1d201250588 |
| Production | frontend/src/RecentReportsWorkspace.tsx | f71b29af9f9c600184447ed39ae12d578836997d | bdb7470a45e135a38e9f22214a0b919329dd29269543123455af8960a939d8e7 |
| Test | frontend/src/reportWorkflow.test.tsx | 359b918872c4897f7b3e1e66d574b2f71eeb8715 | e84686cf02c20f00e80ffcd6556428043644a73d54093bcae5c08e4a5bc73dbc |
| Test | frontend/src/accountSession.test.ts | f73e65cc75ffc8965cd1a6c44e2401a9b155f001 | 3de76d91c7d51262ffa88a48a58dbaee64b73546acc26552ebc4602bcadf0904 |
| Test | frontend/src/bffTransport.test.ts | c891f1f6b613dec406945d14ff9fde4832f93743 | 04cb285ced4a622bc31514db3a4fa9b7b01d1223263f5c846b6b677f94fedda0 |
| Test | frontend/src/SteamBrowserHandoffWorkspace.test.tsx | 58a16f46e501909f327ff0bafcb805c2ee31e28a | 25998914cae3e5b3710817b6457fe8e4f8c1eade89d0d3c0a9ec8a2717b45254 |
| Test | frontend/src/App.test.tsx | a25e5a244c1a225d797524ea2e12cdf3a4558466 | 2fcd70804e9351214b65f3e8d67f9856a5b52886a60cd32aed96f3dbfb4fa20d |
| Test | frontend/src/CustomAnalysis.test.tsx | 7cc24f0971e41e08be75adc728a463261b9ed66c | 63a4e8660cfaf5f3569bbafb5c1e094b8880dfe66f15c70c70e794bab62148bd |
| Test | frontend/src/ManualIntakeWorkspace.test.tsx | 5adf8aea40b24521caa422559d73886e89528d5d | 9902d7f564ddb2e321a8445c1d9293a018fb0f09b234478956f93c31059a577b |
| Verifier (canonical PG) | backend/tools/verification/postgresql_foundation.py | 59329a4b304969842f3d8ea442ab1f579ea733bf | 0a64995e441305a8a9efb51b952c3e7cee9a5133d45daf69e9d5935770372a27 |
| Verifier | backend/tools/verification/g18f_protected_workflow.py | 76d4314d41912d2cc3e8d18e6f4336b0d6dcf6cb | 670296cfca97bef759510a1f37c185b5575e1324d15dc7722033035a9d80ad6c |
| Test | backend/tests/unit/test_g18f_protected_workflow.py | a79a2b5383e00cdff7d6d3c7a1ef9b81d6051d43 | 7e29f09a5e601707d0eb7fc9105c6208c3b33aed201fdc13ad330f1231ec8158 |
| Production | webextension/src/core/contracts.ts | aa1a84fefdb72d4700928c3f1452c5e7324eb688 | c65e7218ba19e0229ea488fd5f8657660b34d7f9292e4104eae5cf511327263e |
| Production | webextension/src/bridge/readMarker.ts | 25febad44226a1a12c9225bf229f042f2f1962a7 | 87271db697a4250172124a120d710ebe7f56eb0cd7d05cba82dd9d88260b4701 |
| Test | webextension/tests/bridge.test.ts | 0813b10cd169c63898e63c65130c19ad24c7664b | f05979e65aca03c3d81bc4639fe5fce70fe51ec508f0a0cfac1b3bf352039d36 |
| Test | webextension/tests/sourceSecurity.test.ts | ba53723bdcb50c6266a8cb0255e27c789169e562 | a234926f6e62a698e7818eacdc716fea192269eb7ac8c30cb1f87e6d1f09a4d0 |
| Production | webextension/manifests/chromium/manifest.json | 363064e5e60e0beb3b7c951de358b3e290a96532 | 1883c53743de821ca5739ae5bf75e9a4ecbc6834fb0b490d01eb1f67f15d9c9a |
| Production | webextension/manifests/chromium-test/manifest.json | dafa66b9c222cb65be6d82778c7f5c6cb947f8e0 | 818b845f66a3493bf946e6654c7d8cc1613f220db7c299ce5839254adef5069b |
| Offline diagnostic | webextension/src/adapters/offlineAcceptanceDiagnostics.ts | 300521f686ba2ff5be6e7080655b6ed8131c7d5a | f3676daec99f6ac7d63098b680b3b8b13842792041403d63d5a02a91cb3160b6 |
| Test | webextension/tests/offlineAcceptanceDiagnostics.test.ts | 2fc26e67c7637a3f0493375758824634c006cb7c | 74cb985714e4f75c0d693bce0d4b36873bc10d05936d879e869022409f024f02 |

## Verification record

The following are executions in this task, not inherited G18E evidence.
The earlier backend pass set below preceded the final gmi-mark.svg fixture
correction; its observed results remain recorded. The refreshed set after that
correction is recorded separately below. Its clean/hostile runs precede the later
user-requested Alembic configuration amendment, covered by the explicit63-test
warning gate and final canonical PG check. The extension offline gates and the
final frontend full regression passed. The subsequent bounded native gates and
final canonical-PG cleanup passed as recorded above.
After the final frontend pass, all26 recorded Git blob/SHA256 pairs matched
current bytes, the54 changed paths stayed inside the60-path plan, both status
documents remained unchanged, and git diff --check passed. HEAD/main/origin/main
still resolved to B; no commit or delivery operation occurred.

| Gate / exact invocation from its workspace | Actual result and limit |
| --- | --- |
| Backend `python -m ruff format --check .` / `python -m ruff check .` | Passed; 394 files already formatted, no production formatter writes |
| Backend `python -m mypy src tests --cache-dir <fresh-external-child>` | Passed; strict full graph, 368 source files |
| Backend `python -m pytest tests/unit/test_g18f_protected_workflow.py tests/unit/test_postgresql_foundation_verifier.py --basetemp <fresh-external-child>` | 52 passed, one warning, 2.46s |
| Backend `python -m pytest --basetemp <fresh-clean-child>` | 6,313 passed, 25 warnings, 246.07s |
| Backend same full command with the seven canonical synthetic-hostile provider variables and its distinct fresh basetemp | 6,313 passed, 26 warnings, 212.09s; owned variables removed in finally |
| Backend `python -m tools.verification.offline_cli_smoke --output-root <fresh-external-GUID-child>` | Passed: seven CLI paths, eight output files, zero provider calls, active outbound-network guard |
| Backend `python -m tools.verification.postgresql_foundation` | Passed on owned PostgreSQL18.6; complete canonical matrix and cleanup, mandatory skips=0 |
| Frontend final `npm run typecheck` | Passed after the App/Custom lazy-readiness corrections |
| Frontend explicit local `npm run build` | Passed: 581 modules, index-CfKv9w7w.js657.16kB and RecentReportsEntry-D9WXKTAO.js36.46kB; 3.83s |
| Frontend explicit protected `npm run build` | Passed: 581 modules, index-hZ_zKVh8.js657.40kB and RecentReportsEntry-CDgN1Lyn.js36.46kB; 3.11s; retained for native acceptance |
| Frontend `npm run test -- --run src/AccountSessionBoundary.test.tsx src/reportWorkflow.test.tsx src/AutomaticReportRegenerationWorkspace.test.tsx src/RecentReportsWorkspace.test.tsx src/AutomaticResearchReportWorkspace.test.tsx src/GameMatchTechnicalPreviewWorkspace.test.tsx` | 6 files, 126 tests passed; 58.12s, 2026-09-11 18:18:51 Asia/Shanghai |
| Frontend full `npm run test -- --run`, started18:20:22 | Exit1: 55/60 files, 979/984 tests passed, five failures and one unhandled error; 1,257.23s |
| Frontend full `npm run test -- --run`, started18:53:03 | Exit1: 58/60 files, 981/984 tests passed, three failures, no unhandled errors; 1,379.19s |
| Frontend `npm run test -- --run src/SteamBrowserHandoffWorkspace.test.tsx src/AutomaticResearchReportExecutionState.test.tsx src/reportWorkflow.test.tsx`, started18:51:31 | Passed: 3 files, 47 tests; 19.95s after pending/completed scroll correction |
| Extension `npm run typecheck` and `npm run test -- --run`, started18:46:16 | Passed: 12 files, 77 tests; 7.42s, default execution |
| Extension `npm run build` / `npm run build:test` | Passed: production13 modules, acceptance15; no suppressed advisory |
| Final frontend full `npm run test -- --run`, started20:06:06 | Passed: 60/60 files, 984/984 tests, exit0; 1,154.50s after the second full run's repairs |
| Native G18F BFF/PG browser matrix | Passed within synthetic/task-PG scope: real HTTPS auth/cancel/Cookie, saved-history/regeneration/delete, account invalidation,320/390/640 reflow, user-operated extension Send/publication/reopen, exact stored Markdown/JSON disk bytes/hash and user-established real200% interaction/focus/console; native Save As NOT EXECUTED and not separately mandatory |

Final backend fixture refresh used the same exact commands and fresh, distinct
external roots:

| Gate | Result after the SVG fixture correction |
| --- | --- |
| Ruff format/check | Passed: 394 files already formatted |
| Strict mypy src/tests | Passed: 368 source files |
| Focused verifier owners | 52 passed, one upstream warning; 4.12s |
| Full clean pytest | 6,313 passed, 25 warnings; 320.12s |
| Full synthetic-hostile pytest | 6,313 passed, 25 warnings; 257.66s |
| Canonical offline CLI | Passed: seven paths, eight files, zero provider calls |
| Final canonical task PG after Alembic amendment | Passed: complete PostgreSQL18.6 matrix, thirteen-revision lifecycle, all BFF/source/ownership checks and owned cleanup; mandatory skips=0 |

The two frontend builds retained the Vite warning for a chunk above500kB; no
threshold or splitting configuration was changed to suppress it. Both used
explicit VITE_GMI_APP_PROFILE and an empty VITE_GMI_API_BASE, with Vite envDir
loading disabled by the existing isolated configuration and owned variables
removed in finally. No real .env was read.

All qualifying Python invocations used the exact current-worktree
`backend/.venv/Scripts/python.exe`. External pytest/mypy roots were resolved
dynamically, proved outside the repository and all Windows worktrees, and passed
UTF-8-without-BOM exact read/write/delete and directory cleanup probes. Focused,
clean, hostile and mypy children were fresh and distinct. Their dynamically
resolved machine paths are not published. Artifacts are retained for the task;
removal is not claimed. Earlier exploratory in-repository pytest basetemps and
default-cache mypy runs are excluded from canonical Windows qualification.

The first canonical CLI invocation used a child named `cli` under the GUID
parent. Source inspection and an absent-directory readback established that the
verifier rejected the basename before output creation or CLI execution; its
basename itself requires a GUID. The corrected fresh GUID-named child passed.
The first attempt remains excluded. An earlier targeted mypy invocation omitted
the full src/tests graph and produced missing-import errors plus four genuine
KeyUsage None/bool mismatches. The mismatches were corrected; only the later
full strict graph is qualifying evidence.

Two native preparation attempts failed before server startup because the
provisional IP origin violated existing BFF/OIDC configuration. The second was
one bounded diagnostic, emitting types and repository frames rather than
private values. Both attempts are excluded. Cleanup after each was independently
read back as zero gmi schemas and zero extra roles before the next canonical
run. The corrected canonical PG run passed with head g17aj0013, 13 revisions,
8 tables, 107 columns, 36 indexes, 32 policies and 14 functions; 27 auth-owner
ACL groups, 11 runtime EXECUTE signatures, 8 capability roles and 4 engine
families. Report foundation/publication negative cases were 225/112.
BFF transaction-fault/auth/history/direct/continuation cases were 15/20/29/25/27.
Direct source/model logical calls were 24/22; continuation calls were 58/58,
all synthetic. From-zero, isolation, mutation, lifecycle, downgrade/re-upgrade,
pool/concurrency and owned cleanup passed. This is not native G18F or managed-PG
production acceptance.

The four older explicit auth-PG entry points are individually:
`test_current_session_service_postgresql.py` — NOT RERUN;
`test_oidc_authentication_handoff_postgresql.py` — NOT RERUN;
`test_oidc_authorization_initiation_postgresql.py` — NOT RERUN;
`test_oidc_callback_orchestration_postgresql.py` — NOT RERUN.
Default collection/skip behavior is not their actual execution. The canonical
PG matrix above has its own explicit executed meaning.

Earlier component batches preserved their failed results: 88/89, then 87/88,
then 115/117. Corrections preserved the local completed regeneration result on
parent clearing, waited for the real dialog transition in its owning test, and
stopped unchanged child Steam binding from stealing initial selection focus.
The subsequent owning workspace run passed 70 tests. The later 126-test batch
includes seven protected regeneration families, duplicate confirmation/capture,
fresh server intent routing, stale epoch/parent/hidden intent disposal and late
delete-response disposal. No timeout, worker, retry, assertion-removal or
production-contract reduction was used to obtain that pass.

The first complete frontend run failed two reordered-key expectations, the
page-received scroll assertion, two existing 60s cases (Custom replacement
64.098s, Manual draft association68.248s), and a missing jsdom scrollIntoView
API. Key-order tests now retain explicit missing/extra rejection, execution-state
tests own the missing API and verify focus, and pending capture scroll is
currentness-guarded. The first scroll repair exposed duplicate scrolling for an
immediately completed submit; its queued pending-state reveal is now tied to
the exact still-pending controller, released only by that request's finally.

Cost review scoped queries to the existing completed-result and draft/candidate
sections, reused the existing equivalent scoped Manual fixture helper and
cached the evidence heading in focus waits. No assertion, timeout, worker,
retry, production Manual/Custom behavior or global test configuration changed.
A two-case diagnostic first passed Manual but exposed a cold lazy-module wait
in Custom's record opener; the helper now waits for dynamicImportSettled and
queries the record section. The six-file repair run then passed27/28 selected
tests (140 unselected by the explicit name filter), failing only the duplicate
scroll described above. Filtered diagnostics remain distinct from full-suite passes.

The second full run completed naturally in1,379.19s with981/984 tests passing.
Its two App failures were missing lazy-loaded headings, not failed focus
assertions; the Custom metadata-pending case exceeded its unchanged25s budget.
The two App navigation points now await dynamicImportSettled. The Custom case
reuses the existing scoped/readiness-aware project opener and its still-mounted
handoff control. All original focus, privacy, request-count and blocking
assertions remain. The exact three-case diagnostic passed at19:43:41 in16.06s;
69 other cases in those files were unselected by its explicit name filter.
The final full run began at20:06:06 and completed naturally with60/60 files and
984/984 tests passed, exit0, in1,154.50s. A fresh task-scoped process read had
confirmed zero Vitest processes before launch. Default workers, pool, isolation,
file parallelism, timeouts and retries remained unchanged; the external waiting
allowance was at least30minutes. No frontend production/test bytes changed
during this run. Earlier failed runs remain recorded rather than overwritten.

Five exact-edit proposals were stopped before writing: one old foundation block
matched twice, one test insertion and two documentation insertions retained
their entire old literal, and one later source-binding row used the wrong label.
The second documentation refusal occurred while adding the final source-binding
readback. The later row-label mismatch was reported and the actual current row
was read before a new exact proposal. Expanded unique context and replacements
that fully removed the old literal corrected the proposals; byte readbacks and
full per-file Git diffs followed successful writes. The failed proposals are not
counted as code changes or test failures.

## Remaining A-I responsibilities

These are the nine retained product responsibilities, not a second Auth0
research-disposition matrix. Parallel eligibility means a future bounded slice
may be approved independently; it grants no simultaneous implementation scope.
All nine remain open.

### A - Report and protected product loop

Current state: G17AI/J and G18A-E are retained, and this G18F candidate adds
the shared React account boundary, typed transport, epoch isolation, public
history and seven-family exact-scope regeneration. Bounded synthetic/task-PG
native bridge/publication/history, protected disk downloads and real200%
acceptance passed. Actual resource/configuration, applicable filesystem cutover,
full hosted end-to-end and user-comprehension work remain open.
Authority: G17AK, G17AH and G18A-F. Hard dependencies: accepted BFF interfaces,
independent G18F closure/readiness and a later accepted actual target. Next
deliverable: independent closure/readiness review followed by separately
approved actual-target acceptance, without rebuilding preceding slices.
Acceptance: source-bound seven-family flows,
owner/session isolation, actual browser support and meaningful report use.
Tier: Minimum. Parallel: bounded offline work can precede W8. Blocking gates:
actual 6b and the applicable Gate2/3/5 and production-admission obligations.

### B - Legacy and held-data custody

Current state: Advanced/Manual/Custom/Structured Review/decisions/Projects are
not selected for hosted v1.0; Project PG, repository and cloud migration have
no schedule. Existing code, tests, CLI, formats, metadata-only behavior and
explicit local opt-in remain. No absence of existing data is assumed.
Authority: G17AK and G16A custody rules. Hard dependency: approved inventory of
actually held data and accountable custody decisions. Next deliverable: bounded
export/delete/retention handling where such data exists, without automatically
reading, deleting, uploading or merging it. Acceptance: approved custody and
compatibility behavior, without maintaining a second cloud product.
Tier: retained custody is Minimum where applicable; product reinstatement needs
new need evidence and approval. Parallel: inventory planning may proceed
independently. Blocking gate: applicable data/custody release acceptance.

### C - AuthDB-4, operator and account lifecycle

Current state: lifecycle/operator implementation remains outside G18F.
Authority: G16H, G17AH and G15. Hard dependencies: an independent least-privilege
lifecycle M2M principal, authenticated operator enrollment, MFA/fresh step-up
and recovery, and provider-event authenticity. Ordinary login is not fresh
step-up; public operator signup, support impersonation and routine access to
others' reports remain excluded. Next deliverable: bounded event dedupe/replay/
out-of-order handling; block/unblock/export/delete reconciliation and unknown/
partial-outcome convergence; registration breaker; deletion request, 30-day
grace, restricted cancellation, session revocation, finalization, tombstones and
reregistration. Auth0/account/identity/report/artifact state must converge.
Acceptance also retains minimized audit/retention/purge and usage/quota/cost/
abuse controls; no adapter is built for a nonexistent hosted Project table.
Tier: necessary controls are Minimum. Parallel: separately bounded lifecycle
work may proceed. Blocking gates: chiefly DA5/Gate3 and actual account admission.

### D - Report migration, account export and deletion

Current state: no data migration or account export/delete lifecycle is executed
here; two report-artifact downloads do not provide a complete account export.
Authority: G16A, G17AK, G17AH and G15. Hard dependencies: explicit bootstrap owner,
custody approval and backup-before-import. Next deliverable: inventory -> plan ->
stage -> verify -> activate -> cutover, with copy-first stable IDs, canonical
bytes/hashes/lineage, idempotent batches, quarantine and invisible staging.
Metadata-v1 fields/descriptors must not be invented or rewritten in place.
Old roots remain read-only without indefinite dual read/write or fallback;
rehearse rollback and retain source data at first cutover. Browser drafts never
silently synchronize. Acceptance: applicable migration and rollback parity,
complete export/status/expiry, and deletion with backup-retention disclosure
without secure-erase claims. Tier: Minimum. Parallel: independent of Project PG.
Blocking gates: applicable data/recovery acceptance and Gates3/5.

### E - BFF, React and effective application configuration

Current state: explicit G18A-E composition and this shared React candidate exist;
default filesystem 16/16, legacy 30/30, session 0/6, auth 0/9 and report BFF
0/13, 0/19, 0/25 inventories remain. No production launcher or default cutover
is introduced. Authority: G17AK, G17AH and G18A-F. Hard dependencies: actual
secret/settings injection, owned production resources, trusted proxy/TLS/origin,
readiness/liveness and effective rate/quota/abuse controls. Next deliverable:
choose and accept routing/restart/rolling-release behavior for process-memory
registries, plus sensitive callback-URL logging controls. A synthetic single
process does not select a production routing strategy. Acceptance: effective
configuration and actual 6b on an accepted real target. Tier: Minimum.
Parallel: may proceed alongside real tenant preparation. Blocking gates:
DA3/4/5, actual 6b, Gate3 and production admission.

### F - W3-W8, Auth0, email and custody

Current state: no actual provider/account/resource is accessed or provisioned
by G18F. Resend whole-object external ownership remains selected.
Authority: G17AH's restricted profile, G16H and G15. Hard dependencies: real
business/security/legal/billing/operations owners; dev/staging/prod isolation;
region/residency and CN/HK/global-English reachability; plan/entitlement/cost;
permanent issuer/domain/origin/callback/namespace; actual IDs and password/OTP/
reset/SSO/TTL/attack/bot settings; inventory/adoption/unowned-object/exit decisions.
Next deliverable: separately approved W3 inputs and restricted W4/W5 convergence.
Email scope retains account/domain/key/least privilege, SPF/DKIM/DMARC,
From/Reply-To support or explicit absence, English OTP/reset templates, delivery/
bounce/complaint/suppression/quota/outage/recovery. Actions require full rendered
bytes/profile/hash/runtime/deployed version and whole ordered post-login binding,
redeploy impact and reviewed rollback; an Action ID is not an immutable pin.

Acceptance retains separate login/provisioning/lifecycle principals, audiences
and permissions; S1 quiesce/drain/propagation/rotation/canary/revoke/recovery;
key/normalizer/mutation-epoch/cross-worker consistency; actual secret manager
and remote state/locks/history/backups/plans/local recovery/retention. Encryption
does not replace required secret omission. S3/SSE-KMS/use_lockfile remains a
leading candidate, not deployment fact. W4 actual configuration, W5 readback,
W6/W7 provider-only 6a, W8 permanent-issuer/zero-user readiness, later actual 6b
and DA1-6 remain. Tier: Minimum. Parallel: W3, restricted W4/W5 and approved
provider-only 6a need no complete React. Blocking gates: W8 and actual DA1-6/
production-admission acceptance.

### G - Selected sources

Current state: OpenCritic -> IsThereAnyDeal -> Gamalytic remains the selected
portfolio; this slice makes no live source request and adds no source dimension.
Authority: G15/G17AH source selection and the existing report/evidence contract.
Hard dependencies per source: method/legal/commercial/identity/platform/edition/
country/entitlements, attribution/cache/retention/export-delete, cost/rate/quota
and exit. Next deliverable: a separately approved bounded source with model-visible
field limits, partial/unavailable behavior, offline and independently approved
live acceptance, and report-version/evidence continuity. Acceptance never treats
ITAD price as sales, Gamalytic estimates as official sales/revenue, or OpenCritic
as full-text entitlement; no silent fallback.
Tier: Minimum requires at least one completely accepted new dimension; Preferred
requires all three individually accepted. Zero new dimensions needs a new
rebaseline; ITAD and Gamalytic are not automatically both launch hard gates.
Parallel: method/legal/runtime planning may proceed. Blocking gates: included
source acceptance and Gates2/3/5.

### H - Hosting, managed PostgreSQL, operations and recovery

Current state: task PostgreSQL acceptance is not managed-PG or hosted-production
acceptance. Authority: G16A, G15 and G17AH. Hard dependencies: actual vendor/
account/runtime/region/budget; PG version/TLS/roles/pools/migration owner;
secrets/access/domain/proxy/Host-CORS/egress. Next deliverable: redacted logs/
metrics/traces/alerts and audit/quota/abuse operation, excluding callback
code/state/token URLs from ordinary access logs; encrypted backup/PITR/portable
export and an isolated restore with canonical byte/hash parity.
Acceptance retains RPO/RTO/retention, drills/runbooks/incidents/escalation, named
owners and exit. Queue/workers/object storage are selected only for demonstrated
needs. Tier: Minimum. Parallel: bounded hosting/recovery planning may proceed.
Blocking gates: actual restore is a DA6/Gate3 hard gate, alongside production
security and operations acceptance.

### I - Product, support and Release

Current state: bounded G18F native acceptance passed; independent G18F review,
actual formative work and hosted support acceptance remain open. Authority:
G15/G17AK/G17AH and the release gates below. Hard dependencies: actual target
users and accepted included account/data/source/operations/support.
Next deliverable: validate report information value and comprehension, not only
buttons/HTTP: seven families/evidence/limitations/Steam user action, current
versus saved reports, account/recovery/session and export/delete/grace.
Acceptance retains actual keyboard/focus/screen-reader/native200%/downloads and
Chrome/Edge/Windows support. Loopback unpacked, hosted extension and browser-store
packages are separate scopes. Every all-family hosted claim needs its applicable
browser-assisted acceptance; failure requires an explicit support rebaseline,
never silently dropping a family. Gate1 Mixed/Narrow, Vite/advisory/CSS/performance
limits remain; closed jsdom/Browserslist maintenance is not reopened. Old waivers
do not cover the final candidate. Tier: Minimum and applicable Preferred/Post-v1
boundaries remain. Parallel: bounded formative/support preparation may proceed.
Blocking gates: Gates2-6 and separately authorized production activation.

## Auth0 disposition, deployment acceptance and release roadmap

[G17AH Section5](../../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md#5-current-disposition-of-all-34-research-responsibilities)
was read in full and remains the only current 34-row disposition authority.
The complete retained set is A1 A2; B1 B2; C1 C2 C3 C4 C5 C6; D1 D2 D3 D4 D5;
E1 E2 E3; F1 F2 F3 F4 F5 F6 F7; G1 G2 G3 G4 G5; H1 H2 H3 H4.
Actual reachability, Minimum controls, evidence limits, owners/gates and reopen
conditions are unchanged. No competing table, proof README or SourceMap change.

Generic proof scheduled slices remain zero. Full L3/Proof-P1/P2 are incomplete;
strict-P0 internal attempt/retry observation remains unknown/unimplemented.
A smaller matrix is not Full L3 and excluded/deferred does not mean passed.
Reachable Minimum safety responsibilities cannot be deferred as a whole.
Reopening generic research needs an actual selected operation, reachable risk,
insufficient existing controls, minimal necessary evidence and product/Release
contribution, followed by explicit new approval.

G17AG final amended-byte full regression remains **OMITTED BY USER — NOT PASSED**.
The four failed grants, quarantine/non-reusable status, B2UH forbidden boundary,
API null/engine{} and serial corrections, old platform limits and private custody
remain. No old private evidence is read, cleaned or reused, nor is its retention
clock reset. These new tests cannot retroactively pass that historical gate.

DA1 retains actual deployment allowlist, single writer and non-bypassable entry.
DA2 retains real secret/state/locks/history/backup/plan/recovery custody.
DA3 retains full actual configuration/Read/computed fields/Action/version/binding
readback. DA4 retains effective retry/time/call/cancel bounds, partial/lost
outcomes, complete protected artifacts, termination and read-only reconciliation.
DA5 retains actual6a/6b, Cookie/CSRF/session/owner/RLS/operator/lifecycle.
DA6 retains real operations/mail/quota/monitoring/backup/PITR/isolated restore and
parity. No whole class passes through React/task-PG/synthetic substitution;
Full L3 is neither renamed into DA gates nor used to cancel necessary controls.

Delivered order remains G17AK report-only -> G18A session HTTP -> G18B OIDC HTTP
-> G18C owner history -> G18D direct/capture -> G18E browser/seven-family
regeneration. This candidate is G18F React/account-session/protected integration,
then independent G18F closure/readiness review. Later work retains actual
browser/bridge/support, migration/lifecycle/export-delete, actual Auth0/Resend/
custody, accepted sources, hosting/managed-PG/security/operations/recovery,
real formative research, Gates2-6 and separately authorized activation.

Offline BFF/React may precede W8. Provider-only6a needs an actual configured
target, not complete React. Actual6b needs implemented BFF/React and an accepted
actual target. W8 remains the production-issuer/zero-user/readiness gate; real
user admission also needs data/security/recovery and Release acceptance.
Neither Full L3 nor Project PG is a universal prerequisite.

- Gate1: retain G14.2 Mixed/Narrow without reopening or upgrading its result.
- Pre-Gate2: included account/data/source/operations/support, threat model,
  applicable offline/live and migration/recovery/formative work.
- Gate2: mandatory >=3 non-developers and >=4 games; AI/developer proxies do not
  count. Tasks cover account, report, evidence, history, regeneration, failure
  and export/delete/grace comprehension.
- Gate3: final-candidate dependencies/licenses/vulnerabilities/Vite; auth/CSRF/
  operator/RLS/cross-user; browser/accessibility/native200%/downloads; PG from-zero/
  migration/rollback/backup/PITR/restore/parity; export-delete/source legal-live-
  cost-quota and operations.
- Gate4: independent repository-visibility decision.
- Gate5: exact main/tree/scope/support/versions/evidence IDs and hashes,
  migration/rollback/limitations and Release proposal.
- Gate6: separately Release-qualified executable contract before tag/Release.

Minimum includes necessary accounts/BFF/React/security/operator/lifecycle,
PG reports/latest-five/canonical/lineage, applicable migration/export-delete/
grace/audit/quota/abuse, hosted TLS/secrets/observability/backup/PITR/restore,
at least one accepted new dimension, formative research and Gates2-6.
Preferred includes each of three accepted sources, separately approved provider
logout, maturity above Minimum and an independently accepted hosted extension.
Necessary rotation/recovery/security is not Preferred; that label cannot waive
applicable browser support for an all-seven-family hosted claim.
Post-v1 or separate approval retains teams/orgs/sharing/billing/federation/linked
identity, unselected ordinary MFA/back-channel logout/sync/offline accounts,
general crawling/arbitrary URLs/more sources/bilingual UI-report/browser store
and unselected object storage. Advanced/Project is not selected, with no v1.1
restoration promise. Email automatic linking/merge remains forbidden.

Historical estimates remain Gross34-61/41-72, Critical14-24/16-27,
Parallel20-37/25-45, Authentication9-14/11-17, AuthDB-4 4-7 included in Data11-18,
and Data+managedPG/recovery13-22 inclusive. These are **Historical pre-contraction;
not recalculated; not a current remaining-work countdown**. Do not subtract
delivered slices mechanically, add overlapping axes, double-count AuthDB-4,
or count M/S/tests/SQL revisions as extra slices.

## Delivery boundary

The authorized path remains direct B -> M -> S, two main-only pushes, with the local-only feature at M. No PR,
remote feature push, new tag or Release. S changes only the two status documents
after M's complete first readback. Existing v0.9 annotated/peeled objects match
3146118e5184a0ed50e0f26ab17e54443a47faa1 and
6f0f503a7367d5b3b5ccaf8d12fa8e583872c005. Release370723421 was read through
GitHub: published/non-prerelease, original body and zero assets; no mutation.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
