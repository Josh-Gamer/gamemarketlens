# GMI — Steam Page Handoff WebExtension

`GMI — Steam Page Handoff` 0.1.0 is an unpacked Chromium Manifest V3 extension
candidate for Chrome and Edge. It transfers one sanitized, request-scoped capsule
from the active user-completed Steam page to exactly one paired GMI React tab at
the explicitly selected target: `http://127.0.0.1:5173`,
`https://g18f.localhost:8443`, or `https://gmi-portfolio.onrender.com`.
It never calls the backend directly. R4 prepares the exact hosted target in code
and offline builds; real Chrome permission/activeTab/hosted Send is not accepted.

**Game Market Intelligence Agent** is the canonical public product name, and **GMI** is its approved short form. Both unpacked packages include repository-owned raster icons derived from the canonical [`frontend/public/gmi-mark.svg`](../frontend/public/gmi-mark.svg) vector source; the mark is decorative and visible text remains the product-name authority.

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

In Chrome, open `chrome://extensions`; in Edge, open `edge://extensions`. Enable Developer mode, choose **Load unpacked**, and select the absolute `webextension/dist/chromium` directory. The production extension must display name `GMI — Steam Page Handoff`, version
`0.1.0`, permissions `activeTab` and `scripting`, plus the three exact optional
patterns listed below. R4 does not authorize installation, reload, hosted permission
grants or real Send; a later live contract must authorize those actions.

The offline harness is loaded separately from `webextension/dist/chromium-test` only for local fake acceptance. It retains only the two local GMI permissions and must display
`GMI — Steam Page Handoff — Offline Acceptance Harness`. Hosted target selection
is rejected before capture; diagnostic code cannot post fixtures to the hosted app. It accepts only `http://127.0.0.1:4179/offline-steam-product/1145360` and maps that fixture identity to a synthetic Steam final-page URL. The test adapter and fixture are absent from the production bundle.

## User flow

1. Run the existing direct limited report in GMI.
2. If the exact same-AppID age-check redirect is classified, press **Prepare browser handoff**.
3. Press **Open Steam page for manual verification** and manually complete every provider step.
4. On the final English Steam product page, open the extension popup. Popup open alone performs no capture.
5. Choose Local, Protected local, or GMI portfolio hosted, then press **Send current Steam page to GMI**. Grant only that selected origin if prompted. Opening the popup or changing the selection does not request permission or capture.
6. The extension validates the active final-page URL before, during, and after one top-frame capture; builds an inert allowlisted capsule; finds exactly one matching non-secret GMI marker; and posts one token-free message to the exact GMI origin.

## Fixed security and privacy boundary

The production manifest declares only `activeTab`, `scripting`, and optional
`http://127.0.0.1:5173/*`, `https://g18f.localhost:8443/*`, and
`https://gmi-portfolio.onrender.com/*`. Each explicit Send requests only the
selected origin. Denied/revoked permission prevents capture/post. Runtime checks
revalidate exact scheme/host/port, userinfo, marker/nonce/AppID/revision/expiry and
navigation before delivery; injected functions execute without module closures.
Multiple matching tabs fail, and `sent` is bridge acknowledgement, not saved-report
or model-settlement confirmation. It declares no `tabs` permission, Steam host permission, persistent content script, `cookies`, `history`, `storage`, web-request, native messaging, clipboard, download, `<all_urls>`, or externally-connectable authority.

The extension performs no fetch, XHR, backend call, storage write, background monitoring, navigation observation, screenshot, automatic capture, form action, date-of-birth action, challenge solving, Cookie/session/account import, retry loop, or raw-page display. Its module service worker is a one-action relay. A worker interruption requires another explicit Send action.

Only the production Python parser establishes final AppID, canonical/OG URL, title, language, short description, About structure, text bounds, facts, source records, and report content. The raw capsule remains in request memory only and is not retained. Manual HTML upload, Firefox, Safari and store publication remain unsupported.
Authentication, research admission, persistence and history belong to the existing
BFF, not this extension. No broader Steam/provider acceptance is implied.
