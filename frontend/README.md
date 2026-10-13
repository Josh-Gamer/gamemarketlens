# GameMarketLens React workspace

The R6 main application retains React, TypeScript and Vite, with Tailwind CSS,
Base UI interaction primitives, shadcn-style source components and original
GameMarketLens presentation. The homepage links to Research, Library, Methodology
and Account; report URLs reopen saved originals through the existing owner guards.
Node 24.21.0 is pinned for the frontend build. The legacy React workbench and its
exclusive MUI/Emotion dependencies are retired. The protected bundle still rejects
those dependencies. [Backend retirement](../docs/project/legacy-backend-retirement.md)
preserves explicit-root held-data read/delete and compatibility duties.
See [frontend retirement](../docs/project/legacy-frontend-retirement.md). R6 delivery is tracked in the
[whole-site record](../docs/project/gamemarketlens-website-redesign.md).

The main interface supports English, Simplified Chinese and Traditional Chinese.
Its first language follows the browser's first preference; explicit Hans selects
Simplified, Hant/TW/HK/MO selects Traditional, and an explicit selection persists
separately from Light, Dark or Follow system. Self-hosted Latin fonts retain the
existing English style. Regional Source Han Sans CN/TW variable shards provide
real Chinese400/500/600/700 weights and complete pinned-source glyph coverage. The brand
wordmark remains English. The compact menu preserves the same destinations and
preferences; neither preference repeats research or changes saved originals.
See the [interface implementation and acceptance record](../docs/project/gamemarketlens-interface-preferences.md)
and [regional typography](../docs/project/traditional-interface-typography.md),
including [font provenance](src/assets/fonts/README.md). Structured prices display two
decimals in the site and joint PDF; canonical supplier precision remains intact.

The implemented protected profile wraps the same research/report business owners
and has later bounded hosted adoption. Current deployment and open
acceptance limits are owned by the [runtime baseline](../docs/project/runtime-baseline.md)
and [source support](../docs/product/source-support.md). G18F bounded native acceptance passed, including
user-operated extension Send, exact protected disk downloads and real Chrome
200% interaction. See the [G18F record](../docs/contracts/reports/phase_6g_g18f_react_protected_reports.md)
for evidence boundaries and the handoff for delivery; production activation and
independent closure/readiness remain separate.

## Native game and source identities

The workspace follows the server's admitted canonical sources. Verified
Wikidata-only matches and exact Steam/Wikidata IDs can prepare native research;
an identity-only result still cannot publish without substantive evidence.
Missing OpenCritic/ITAD records use bounded inspection and explicit confirmation,
with visible source links, conflict blocking and cancellation focus return.
Native typed-original bindings and saved legacy documents have separate closed
validation paths. See the [native-entry record](../docs/project/research-experience-backlog.md#item19--native-entry-and-independent-collection)
for synthetic browser/PG acceptance and separate production adoption.

## Private report artwork

`PrivateGameVisual` automatically requests the saved report's `/presentation`
route with current same-origin/CSRF authority. The server releases an admitted
cached image or consumes its finite acquisition before provider work; failure
or restart does not restore a claim. Separate Web/PDF permissions and expiry
remain. Preference changes do not renew acquisition. Current owner checks and
hard invalidation/finite expiry clear private Blobs; public immutable asset
caching does not apply. See [automatic saved visuals](../docs/project/security-contract-visual-automation.md)
and [durable cache](../docs/project/durable-saved-report-visual-cache.md).

`PreparedGameVisual` separately requests one image after a private identity
with a verified IGDB binding is prepared. Its exact-selection POST has no saved
report ID and adds no report, evidence or model call. Missing/failed images keep
Generate available. One durable manifest claim,15-minute expiry and current
owner/session guards bound every request; hard invalidation clears the Blob.
See [preparation artwork](../docs/project/preparation-artwork.md) for the
independent optional database extension and separate adoption evidence.

## Public startup profile

Missing `VITE_GMI_APP_PROFILE`, or the exact value `local`, retains the local
filesystem API. The exact value `protected` selects the existing report BFF.
Empty and unknown values fail before application API requests. URL parameters,
browser storage, navigation and request failures cannot switch the profile.

Protected mode requires a valid HTTPS page origin and same-origin relative
`/api/v1` requests. A nonempty `VITE_GMI_API_BASE` is rejected. Cookies use
browser credentials; session and CSRF state remain in memory. No OIDC tokens,
credentials, owner IDs or provider configuration belong in frontend settings.

Explicit profile builds and tests disable Vite environment-file loading.
For a task-owned protected build in PowerShell:

```powershell
try {
  $env:VITE_GMI_APP_PROFILE = 'protected'
  $env:VITE_GMI_API_BASE = ''
  npm run build
} finally {
  Remove-Item Env:VITE_GMI_APP_PROFILE -ErrorAction SilentlyContinue
  Remove-Item Env:VITE_GMI_API_BASE -ErrorAction SilentlyContinue
}
```

Use `local` for the explicit local build. Vite's existing HTTP development
proxy belongs only to local mode. Protected assets must be served on the same
trusted HTTPS origin as the BFF; starting the Vite HTTP server does not establish
that contract. The task fixture uses `https://g18f.localhost:8443`; it is not a
production launcher, accepted hosted origin, or default-entry cutover.

### Build-bound same-origin Web delivery

[G18H](../docs/contracts/operations/phase_6g_g18h_protected_web_delivery.md) adds the build-only
`src/build/webBundle.ts` plugin. Each ordinary local/protected Vite build emits
`.vite/manifest.json` and a private `gmi-web-bundle.json`. The descriptor binds
the resolved profile, root base, sorted public files, eager/lazy dependencies,
byte counts and SHA256 values. A same-build HTML profile marker is also hashed.
Do not copy or relabel a descriptor onto a pre-existing build.

The [management inventory amendment](../docs/project/protected-administration-policy.md#finite-management-build-inventory)
permits 65 public files; the 2 MiB general member and 64 KiB descriptor limits remain.
The [regional Han amendment](../docs/project/traditional-interface-typography.md#finite-font-admission)
sets a 24 MiB total, 18 MiB combined named regional fonts and 1 MiB per such WOFF;
all other members together remain bounded to 8 MiB, with ordinary WOFF at 64 KiB.
The root HTML, hashed JS/CSS/SVG/font assets, exact brand PNG/ICO aliases and
closed webmanifest are supported. CSS font/image and HTML/manifest/OG references
must all belong to the validated dependency graph. Public icon aliases remain
updateable; only admitted hashed resources receive immutable caching. Legacy
HTML entries, source maps and arbitrary public files are outside this contract. Recent reports stays lazy and the existing bundle-size warning remains.
Generated outputs stay ignored and are not Release assets.

Use a fresh task-owned output when separate builds are required:
`npm run build -- --outDir dist/<task-build>`, with the explicit profile above.
Point the [backend Web entry](../backend/README.md#same-origin-protected-web-entry)
at the complete protected output. It rejects local, incomplete, mixed or changed
bytes; replacing disk files affects only a subsequent successful application
startup. These hashes establish build consistency, not a supply-chain signature.

### Portfolio deployment build

[G18I](../docs/contracts/operations/phase_6g_g18i_portfolio_free_deploy.md) uses one repository-root
Render build: install backend production dependencies, run frontend `npm ci`,
then build with `VITE_GMI_APP_PROFILE=protected` and empty `VITE_GMI_API_BASE`.
The backend serves the complete validated output on the same HTTPS origin.
No frontend credential, second static service or runtime npm build is added.
Render research remains closed at the last recorded observation. The historical
R3 profile below is a retained finite configuration contract, not today's complete
source catalog or current opening permission. R3 permits one configured author to search
Hades in English and explicitly choose **Generate IGDB-only report** within a
fixed UTC window. The action projects a unique, valid IGDB member from the
current match, preserving its original classification and other source members.
It never searches, selects, generates or changes report family automatically.
An invalid, ambiguous, stale or non-Hades selection disables the action with an
explanation. Existing local/offline/legacy report actions remain available.
Server configuration and persistent costs govern hosted execution; no private
owner, window, provider credential or allowance belongs in `VITE_*` values.

## Current Generate entry and retained Steam workflows

The current product uses one **Generate report** entry. The server selects an
existing family from the admitted profile, scope and available evidence;
[joint14](../docs/project/joint-live-readiness.md) is separately implemented and
awaits real acceptance. Older explicit Store/player-feedback actions remain
bounded workflow history, not a second current public Generate entry.
After an exact IGDB/Steam binding, Store-only scope uses `steam_store_profile`,
includes IGDB + Store and excludes player reviews/full price analysis. The
player-feedback capability retains its own scope. Both reuse result/evidence,
save notices and history; search, binding or capability changes never generate.

A classified age gate requires explicit **Prepare browser handoff**, manual
provider handling and separate extension Send. Pairing secrets remain in memory;
the DOM marker has only its existing bounded non-secret fields. Binding/capability
changes and hard session invalidation clear old work. Soft checks keep the report
readable with operations gated; queued pairing expiry cannot abort an already
consumed and submitted request. Real component/workflow tests cover both capabilities.
Offline tests do not accept real hosted Send; hosted research stays closed.
Server configuration remains the final gate.

## Account and report behavior

The existing session owner still distinguishes checking, anonymous, authenticated and
unavailable states. [R4 account UX](../docs/contracts/identity/r4_account_ux_session_revalidation.md)
keeps the public brand and navigation mounted across them. Confirmed sessions
show **Signed in** beside the independent Account navigation link. The Account
page contains sign-out and security controls; session inventory loads only on
request. Ordinary foreground checks keep the public header and same-epoch report
readable while actions are disabled; account security details stay hidden/inert.
A failed check presents
one explanation and an explicit retry without claiming the session expired. Session ID/times, manual
check and rotation are further folded under **Session details / Advanced**.
Anonymous users see **Sign in**; unavailable checks offer **Retry session check**,
disabled while pending. Initial and soft checks offer no authorization action.
[R5 public signup](../docs/contracts/identity/phase_6g_r5_public_signup_activation.md) adds **Create
account** only after a strict, same-origin capability read explicitly enables it.
Default Render configuration keeps that action hidden. One bounded read per
transport includes cached failure; unavailable registration never disables Sign in.
The capability cannot change session identity or epoch. Both actions use the
existing empty POST, server-returned navigation URL and original BFF callback.
The account help explains verification, expired-flow restart, first activation,
provider password recovery and separate research eligibility.
Private work is discarded on session invalidation,
rotation, relevant page lifecycle events and a minimal peer-tab invalidation
signal. An uncertain account mutation requires an explicit new check. The
[G18F.1 correction](../docs/contracts/reports/phase_6g_g18f_1_foreground_continuity.md) separates
ordinary foreground and explicit session checks from those hard boundaries.
[Same-session reading continuity](../docs/project/session-reading-continuity.md)
keeps the report/research candidate visible and accessible while checking. A native
disabled fieldset blocks forms; capture guards block private click/keyboard actions.
Scrolling, text selection/copy and keyboard reading remain available. Portals,
bridge submission and new private requests stay gated. Only a fresh strict BFF
response with the same session ID, c1, creation and absolute expiry restores
actions. Normal touch fields may advance. Failure, uncertainty or changed
credentials destroys the candidate permanently.
Account security content retains R4's hidden/inert presentation and measured SVG
spacer. The report needs no replacement placeholder or forced focus move. Focus
lost through native disabling returns with `preventScroll` only if its node is
still valid and the user has not chosen another focus. Hard invalidation unmounts
the private tree, dimensions and focus references. Portal confirmations expire
at every check and require a new explicit confirmation after resumption.

Already dispatched results and downloads wait for that confirmation within
their original byte/time limits and original scope. There is no automatic
retry, new intent, refreshed pairing or capture replay. Saved files already on
disk cannot be revoked by the app. Bounded native acceptance covers these
continuity and isolation paths; actual hosted/provider acceptance remains separate.

The bounded [G18F.2 correction](../docs/contracts/reports/phase_6g_g18f_2_handoff_settlement.md)
separates pairing admission from request settlement. Capture admission closes
replay synchronously and clears the marker through the workspace state update;
even an already queued expiry callback cannot cancel the original submit.
Unconsumed pairings still expire while checking. Submitted requests retain
their original deadline, scope and hard-invalidation rules, including scope
changes after marker removal.
A failed or unknown response never starts a replacement pairing automatically
and does not establish that the server saved nothing. Its original hidden/inert
presentation is narrowly superseded by the report reading-continuity amendment;
the pairing/settlement boundaries remain unchanged.
This correction retains its own historical acceptance record.

Current generation remains separate from history capture. Saved, unavailable,
uncertain, committed-response-unavailable and conflict capture outcomes remain
distinct; none automatically repeats generation. A saved download reads the
actual owner-bound artifact and checks byte count and SHA256 before handing
those bytes to the browser. Browser completion and native disk verification
remain separate acceptance obligations.

History uses the actual public BFF summary, detail and lineage. Metadata-v1
reports remain readable without gaining invented regeneration metadata.
Metadata-v2 regeneration obtains a fresh server intent for the immutable
parent's exact scope and uses the existing direct or Steam browser workflow.
The saved scope determines its existing Steam capability; current Generate
does not introduce a duplicate initial store-only action.

## Verification and support boundary

Use existing worktree-local dependencies prepared by Codex Environment Setup.
Do not install or upgrade dependencies as a verification side effect.

The sole retained Vitest project is `reports`. Both `npm run test:reports` and
`npm run test:all` collect every retained frontend test; `npm run test` keeps its
watch behavior. The retired workbench has no test command.

Use focused local regressions for affected behavior; actual material CI owns the
complete applicable suite. Shared changes, configuration/dependencies and unknown
paths retain the full gate. Default-entry, old-route rejection, retained-draft,
account, transport, report, image, PDF and mixed identity/API assertions remain.
Only tests exclusive to the retired UI and clients were removed.

Use `npm run test -- list --filesOnly --json` to compare actual collection with
the complete file inventory: no missing or duplicate tests. Runner defaults,
workers, isolation, retries and timeout policies are unchanged.

Windows execution, fresh process inventory, default Vitest workers/isolation/
retries and global timeouts, local cost-first timeout exceptions, and external
wait budgets follow [verification selection](../docs/contracts/contributing/verification-selection.md#frontend-report-and-legacy-test-selection).
Local and protected builds are both required. Unit tests and DOM-created
captures do not establish native extension Send, browser Cookie behavior,
actual 200% zoom, or downloaded disk bytes. The unpacked loopback extension,
a hosted extension and a browser-store package have separate support gates.
Actual Auth0/Resend, managed PostgreSQL, account lifecycle, migration, selected
sources, recovery, user research and release acceptance remain separately gated.
