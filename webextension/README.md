# GameMarketLens — Steam Page Handoff WebExtension

`GameMarketLens — Steam Page Handoff` 0.1.0 is an unpacked Chromium Manifest V3 extension
candidate for Chrome and Edge. It transfers one sanitized, request-scoped capsule
from the active user-completed Steam page to exactly one paired GMI React tab.
The production popup offers reuse of an existing pairing or the official
`https://gamemarketlens.com` destination by default. Production local targets
are hidden until the user enables Show local GameMarketLens targets under the collapsed
Advanced: local development section. The offline harness remains local only.
The author separately approved replacing
the historical Render-origin permission with this exact current domain. Old
Render-origin grants do not authorize the new domain. No wildcard or permission
category is added. It never calls the backend directly.
C17 retains its historical Chrome localhost receipt evidence. Later approved
installed Chrome Send and hosted MGS Delta report persistence were accepted on
October5; the author also confirmed installed Edge appearance in three languages.
See the [bounded final audit](../docs/project/phase6g-r4-r6-handoff-zh.md).
Receipt, saved publication and appearance are separate observations; Edge Send
and browser-store publication are not claimed.

**GameMarketLens** is the public brand. **Game Market Intelligence Agent / GMI**
remains the engineering and wire-protocol name. Both packages use the original
cut-aperture G raster exports from the [brand master](../frontend/brand/README.md).
R6 changes presentation and display names without expanding permissions or C17
capture, pairing, delivery and persistence authority.

The [three-language popup](../docs/project/extension-brand-languages.md) uses the
first supported browser preference (English, Simplified or Traditional Chinese).
Its language selector changes this open popup only, preserving the destination
and current feedback. It neither reads the website language nor stores a
preference. Check and Send remain explicit, with localized age/login/verification,
pairing and receipt messages. The popup always requires an English Steam page;
changing its interface language does not translate or capture that page.

## Build

From `webextension/`:

```powershell
npm install
npm run typecheck
npm test -- --run
npm run build
npm run build:test
```

Generated and untracked directories:

- `dist/chromium` — production Chrome/Edge unpacked package.
- `dist/chromium-test` — clearly labelled offline acceptance harness with one fixed loopback fixture identity.

## Load unpacked

In Chrome, open `chrome://extensions`; in Edge, open `edge://extensions`. Enable Developer mode, choose **Load unpacked**, and select the absolute `webextension/dist/chromium` directory. The production extension must display name `GameMarketLens — Steam Page Handoff`, version
`0.1.0`, permissions `activeTab` and `scripting`, plus the three exact optional
patterns listed below. R4 does not authorize installation, reload, hosted permission
grants or real Send; a later live contract must authorize those actions.

The offline harness is loaded separately from `webextension/dist/chromium-test` only for local fake acceptance. It retains only the two local GMI permissions and must display
`GameMarketLens — Steam Page Handoff — Offline Acceptance Harness`. Hosted target selection
is rejected before capture; diagnostic code cannot post fixtures to the hosted app. It accepts only `http://127.0.0.1:4179/offline-steam-product/1145360` and maps that fixture identity to a synthetic Steam final-page URL. The test adapter and fixture are absent from the production bundle.

## C17 optional joint-report flow

[C17](../docs/contracts/sources/phase_6g_c17_steam_candidates.md) keeps direct reports usable without
this extension. A [verified IGDB, Wikidata or Steam identity](../docs/project/native-steam-supplement.md)
can use its admitted Steam mapping; a similar title alone cannot establish it.
Review that mapping when needed, then choose Supplement Steam store page only
when desired. Open that exact product page.
Use Check page readiness or Send once: normal body is ready, a visible age form
requires the user's manual action, and login/verification/errors/wrong games
are separate outcomes. No verification form is read or operated automatically.
The production default is the official hosted GMI target. An explicit action
reuses its existing exact-origin permission and valid pairing; only a missing
grant requests that existing permission. Reuse an existing GMI pairing remains
a recovery option. For first local use, open Advanced: local development, enable
Show local GameMarketLens targets, select the exact local address, and explicitly Check or
Send. Only that address is requested when its grant is absent. Opening the
advanced section or enabling targets performs no permission check/request,
capture or send. Disabling local targets restores the official target if needed;
it does not revoke an existing browser grant. The preference is not persisted.
The offline package defaults to pairing reuse and accepts only the synthetic
fixture, while the production package accepts real Steam pages with a local
paired GMI destination. GMI received means its tab acknowledged the capsule. Generate new report with
supplement is a separate user action; only confirmed persistence means Saved.

The [R5 V2 implementation (subsequently adopted in production)](../docs/contracts/identity/phase_6g_r5_session_usability_implementation.md)
caps each pairing at the minimum of its original cap, session I at issuance and D.
Later ordinary activity can renew I but never extends an existing pairing.
A replaced/rotated/revoked/expired credential or changed scope needs explicit
re-pairing. No new extension permission or background activity is introduced.

For bounded localhost acceptance, run the frontend joint-report smoke in its extension
receipt-only scenario and the backend tools.verification.c17_steam_fixture
server. The latter serves only the fixed4179 synthetic page. The test build uses
activeTab/scripting and the existing local optional origins; no hosted permission
or live Steam request is part of this check. Installation or reload is manual
when browser policy prevents extension-management access.

## Preserved G9B.2 legacy flow

1. Run the existing direct limited report in GMI.
2. If the exact same-AppID age-check redirect is classified, press **Prepare browser handoff**.
3. Press **Open Steam page for manual verification** and manually complete every provider step.
4. On the final English Steam product page, open the extension popup. Popup open alone performs no capture.
5. Keep **GameMarketLens official website** selected, use pairing recovery, or explicitly enable local targets under **Advanced: local development**, then press **Send Steam page** (or the corresponding localized button). Grant only the selected origin if prompted. Opening the popup or changing the selection does not request permission or capture.
6. The extension validates the active final-page URL before, during, and after one top-frame capture; builds an inert allowlisted capsule; finds exactly one matching non-secret GMI marker; and posts one token-free message to the exact GMI origin.

## Fixed security and privacy boundary

The production manifest declares only `activeTab`, `scripting`, and optional
`http://127.0.0.1:5173/*`, `https://g18f.localhost:8443/*`, and
`https://gamemarketlens.com/*`. An explicit Check or Send reuses the selected
origin's existing grant, or requests only that origin when absent. Denied/revoked
permission prevents capture/post. Runtime checks
revalidate exact scheme/host/port, userinfo, marker/nonce/AppID/revision/expiry and
navigation before delivery; injected functions execute without module closures.
Multiple matching tabs fail, and `sent` is bridge acknowledgement, not saved-report
or model-settlement confirmation. It declares no `tabs` permission, Steam host permission, persistent content script, `cookies`, `history`, `storage`, web-request, native messaging, clipboard, download, `<all_urls>`, or externally-connectable authority.

The extension performs no fetch, XHR, backend call, storage write, background monitoring, navigation observation, screenshot, automatic capture, form action, date-of-birth action, challenge solving, Cookie/session/account import, retry loop, or raw-page display. Its module service worker is a one-action relay. After a worker interruption,
check GMI for receipt before preparing a fresh pairing; no automatic replay occurs.

Only the production Python parser establishes final AppID, canonical/OG URL, title, language, short description, About structure, text bounds, facts, source records, and report content. The raw capsule remains in request memory only and is not retained. Manual HTML upload, Firefox, Safari and store publication remain unsupported.
Authentication, research admission, persistence and history belong to the existing
BFF, not this extension. No broader Steam/provider acceptance is implied.
