# GMI — Steam Page Handoff WebExtension

`GMI — Steam Page Handoff` 0.1.0 is a local, unpacked Chromium Manifest V3 extension shared by Google Chrome and Microsoft Edge. It transfers one sanitized, request-scoped parser capsule from the active user-completed Steam product page to exactly one paired GMI React tab at `http://127.0.0.1:5173`. It never calls the backend directly.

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

In Chrome, open `chrome://extensions`; in Edge, open `edge://extensions`. Enable Developer mode, choose **Load unpacked**, and select the absolute `webextension/dist/chromium` directory. The production extension must display name `GMI — Steam Page Handoff`, version `0.1.0`, permissions `activeTab` and `scripting`, plus optional site access only for `http://127.0.0.1:5173/*`.

The offline harness is loaded separately from `webextension/dist/chromium-test` only for local fake acceptance. It has the same permission ceiling and must display `GMI — Steam Page Handoff — Offline Acceptance Harness`. It accepts only `http://127.0.0.1:4179/offline-steam-product/1145360` and maps that fixture identity to a synthetic Steam final-page URL. The test adapter and fixture are absent from the production bundle.

## User flow

1. Run the existing direct limited report in GMI.
2. If the exact same-AppID age-check redirect is classified, press **Prepare browser handoff**.
3. Press **Open Steam page for manual verification** and manually complete every provider step.
4. On the final English Steam product page, open the extension popup. Popup open alone performs no capture.
5. Press **Send current Steam page to GMI**. Grant only the exact local GMI-origin permission if prompted.
6. The extension validates the active final-page URL before, during, and after one top-frame capture; builds an inert allowlisted capsule; finds exactly one matching non-secret GMI marker; and posts one token-free message to the exact GMI origin.

## Fixed security and privacy boundary

The production manifest declares only `activeTab`, `scripting`, and optional `http://127.0.0.1:5173/*`. It declares no `tabs` permission, Steam host permission, persistent content script, `cookies`, `history`, `storage`, web-request, native messaging, clipboard, download, `<all_urls>`, or externally-connectable authority.

The extension performs no fetch, XHR, backend call, storage write, background monitoring, navigation observation, screenshot, automatic capture, form action, date-of-birth action, challenge solving, Cookie/session/account import, retry loop, or raw-page display. Its module service worker is a one-action relay. A worker interruption requires another explicit Send action.

Only the production Python parser establishes final AppID, canonical/OG URL, title, language, short description, About structure, text bounds, facts, source records, and report content. The raw capsule remains in request memory only and is not retained. Manual HTML upload, Firefox, Safari, store publication, deployment, authentication, multi-user behavior, persistence, history, and broader Steam/provider integration are not implemented.
