# Phase 6G-G9B.1.1 — Browser-Assisted Steam Page Handoff Authority Amendment

> **Later implementation relationship (2026-08-07):** G9B.1.1 remains the
> planning authority and decision boundary. [Phase 6G-G9B.2](phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md)
> later implemented its exact bounded local Chrome/Edge runtime with one separate
> user-page operation. Statements below that G9B.2 was unapproved, unimplemented,
> or had no extension are preserved as decision-time historical text, not current
> runtime truth. Manual HTML remains an unimplemented optional fallback; it was
> not restored as the primary path.

## 1. Status, authority, and exact amendment

Phase 6G-G9B.1.1 is complete only as a `docs-only / planning-authority
correction / browser-extension contract formalization / zero runtime / zero
operation / zero live request` slice. It changes no production code, frontend,
extension package, API operation, schema, provider, dependency, fixture, test,
configuration, evidence boundary, persistence, or history behavior.

The selected outcome is:

> Cross-browser WebExtension architecture with Chrome and Edge first;
> Firefox portability retained; Safari deferred to a separately approved
> compatibility slice.

This document is the canonical current planning authority for a future Steam
product-page handoff. The earlier [G9B.1 decision](phase_6g_g9b_1_steam_age_gate_redirect_classification_and_compatibility_decision.md)
remains the 2026-08-07 decision-time historical authority. G9B.1.1 preserves its
human-challenge, safety, privacy, provider-risk, evidence-classification, and
non-capability boundaries while superseding only its manual-file-only preferred
handoff, its deferral of extension DOM capture beyond G9B.2, its old G9B.2 phase
name and manual-file route contract, and manual upload as a mandatory or primary
UX.

The shipped [G9B two-source report](phase_6g_g9b_explicit_steam_appid_binding_and_igdb_steam_store_two_source_report_contract.md)
remains unchanged with exactly seventeen current FastAPI method/path operations.
Phase 6G-G9B.2 is unapproved and unimplemented. No extension package exists, no
browser permission has been requested, and no Steam page was requested in this
slice.

## 2. Evidence and decision classes

The amendment keeps these classes separate:

| Class | Authority in this amendment | What it does not establish |
| --- | --- | --- |
| Current shipped repository behavior | Exact G9B request, source, report, schema, and seventeen-operation baseline | Any extension, pairing, browser-page route, or redirect reclassification |
| G9B.1 historical authority | Decision-time challenge, privacy, provider-risk, evidence, and manual-handoff reasoning | The current preferred future handoff |
| Product-owner updated handoff preference | Select an explicit active-tab WebExtension as the primary next method | Runtime approval or technical acceptance |
| Prior read-only browser/deployment/security review | Same-origin, extension-permission, local-transfer, and deployment constraints | Provider permission, legal advice, or shipped behavior |
| Selected future architecture | Chrome/Edge-first cross-browser WebExtension, parser-preserving capsule, React-mediated transfer, and bounded pairing | Implemented code, installed permission, or successful provider access |
| Provider permission / legal / policy uncertainty | Automation, reuse, privacy, regional, and provider-terms risk remains unresolved | Permission to acquire, retain, reproduce, or publish Steam material |

Technical feasibility is not provider permission. Human completion and future
technical success would not establish truth, credibility, freshness,
representativeness, provider-wide support, or permission.

## 3. Ordinary web and same-origin conclusion

- A localhost React page can explicitly open a Steam tab but cannot read that
  tab's DOM.
- The same-origin policy prevents ordinary React code from reading the Steam
  document, body, `documentElement`, or `outerHTML`.
- Deployment to Vercel or another HTTPS host does not change that restriction.
  Hosting on Vercel does not by itself allow a normal React page to read another
  origin's tab.
- `window.postMessage` requires cooperating code in the Steam page or code
  injected by an extension.
- CORS can affect reading a network resource; it does not grant DOM access to
  another tab.
- A deployed backend could make an independent Steam request, but that request
  would not own the user's completed-challenge browser session.
- Importing a Cookie or session to copy that state remains prohibited.

Therefore, one user-gesture-triggered WebExtension is the selected bridge.

## 4. Browser target and portability

The first supported environment for a separately approved runtime is:

- current stable desktop Google Chrome;
- current stable desktop Microsoft Edge; and
- Windows 11, localhost, single user.

Chrome and Edge use the same Chromium Manifest V3 build. Firefox retains a
shared TypeScript core but requires a later separately approved port with
browser-specific manifest, background, messaging, and acceptance work. Safari
retains core portability where practical, while packaging, permission UX, app
wrapper, and distribution require a separate compatibility slice. The selected
description is **cross-browser WebExtension with Chrome/Edge-first delivery**,
not Chrome-only or permanently Chromium-only.

Planned code ownership is:

```text
webextension/
  core/
  adapters/
  manifests/
```

G9B.1.1 creates none of those directories or files. A future extension starts
at version `0.1.0`, uses handoff protocol `gmi_steam_page_handoff_v1`, and emits
capture protocol `steam_store_browser_parser_capsule_v1`. Extension code and
backend/frontend protocol are planned for this repository, but no code is
created by this docs slice.

## 5. Method comparison and decision

| Method | Decision | Reason |
| --- | --- | --- |
| A. Manual HTML-only file handoff | Optional product fallback; separately approval-gated | Retained as a contingency, but not primary, mandatory, or part of G9B.2 closure |
| B. Explicit active-tab WebExtension | Sole primary next method | Bounded explicit user gesture, exact current-tab scope, and parser-preserving transfer |
| C. Extension plus Native Messaging | Not selected | Native host, OS registration, and extra IPC exceed the local MVP |
| D. Bookmarklet or userscript | Not selected | Permission, CSP, origin, identity, distribution, and testability boundaries are not stable enough |
| E. Automated age form or age Cookie | Rejected | Violates the human-control, session, privacy, provider-risk, and product boundary |
| F. Playwright, Selenium, or WebView | Rejected | Would observe or control provider interaction and own browser/session risk |

Manual HTML-only runtime remains separately approval-gated and is not a G9B.2
closure criterion.

## 6. Automatic age-form submission decision

> Technically possible but rejected for this product.

The rejected path would introduce non-human-controlled provider interaction, an
application-owned or fabricated date of birth, session or Cookie creation,
regional differences, possible escalation to a stronger challenge, a fragile
undocumented workflow, and provider-terms and product risk. It is unnecessary
when manual completion plus an explicit capture action is available. This
planning authority intentionally contains no field names, selectors, date-of-
birth payload, Cookie names, challenge tokens, or executable automation steps.

## 7. Exact future runtime phase

The future eligible phase name is:

> **Phase 6G-G9B.2 — Chrome/Edge WebExtension-Assisted User-Completed Steam Product-Page Handoff MVP**

Its frozen classification is `full-stack bounded local runtime /
Chrome-Edge-first cross-browser WebExtension architecture / explicit active-tab
user action / React-mediated transfer / sole eighteenth operation /
current-response-only / no challenge automation / no browser-session import`.

G9B.1.1 makes only that bounded slice eligible for a separate explicit approval.
It does not approve or start G9B.2.

## 8. Future eligible redirect classifier

Current G9B behavior remains unchanged: every `3xx` is
`source_redirect_rejected`, no redirect is followed, no redirect body is parsed,
no Cookie is created or accepted, OpenAI does not start, and no partial report is
published.

A future G9B.2 classifier may treat only these exact statuses as eligible:

```text
301
302
303
307
308
```

Every condition must pass:

- `Location` occurs exactly once and is nonempty;
- its value is at most 2,048 ASCII bytes and contains no control character;
- it is an HTTPS absolute URL or a safe same-origin relative URL;
- resolution yields host exactly `store.steampowered.com`;
- userinfo and explicit port are absent;
- query and fragment are absent;
- percent encoding and repeated slash are absent;
- the path is exactly `/agecheck/app/{same_positive_uint32_app_id}/`; and
- the redirect AppID equals the submitted AppID.

Only that future eligible outcome is `source_age_gate_required`, with suggested
HTTP status `409`. The future runtime still does not follow that redirect or a
second redirect, parse the redirect body, create, accept, or replay a Cookie,
start OpenAI, or publish a partial report. Every other `3xx` remains
`source_redirect_rejected`.

## 9. Exact future user journey

1. The user explicitly runs the existing direct G9B action.
2. The future strict classifier returns `source_age_gate_required`.
3. React preserves the exact IGDB plus Steam binding, revision, and prior
   compatible result.
4. The user explicitly chooses **Prepare browser handoff**.
5. The backend consumes a short-lived eligibility grant and creates one pairing.
6. The user explicitly chooses **Open Steam page for manual verification**.
7. GMI opens only `https://store.steampowered.com/app/{confirmed_appid}/`.
8. GMI does not observe the Steam tab.
9. The user manually completes every provider challenge.
10. The user reaches the final exact Steam product page.
11. The user clicks the extension action.
12. Opening the popup does not capture.
13. The user clicks **Send current Steam page to GMI**.
14. `activeTab` applies only to that explicit action and current tab.
15. The extension validates the final tab URL and AppID before and after capture.
16. The extension creates exactly one bounded parser-preserving capsule in memory.
17. The extension sends it to one exact paired GMI React tab.
18. React adds its memory-only pairing secret and submits through the ordinary API client.
19. The backend performs all authoritative validation and projection.
20. The raw capsule reference is released immediately after projection.
21. The existing IGDB plus Steam two-source report core continues atomically.
22. No automatic G4 fallback occurs.

## 10. Extension packaging and exact permissions

The future Chromium manifest minimal permission set is:

```text
permissions:
- activeTab
- scripting

optional_host_permissions:
- http://127.0.0.1:5173/*

action:
- one explicit extension action/popup

background:
- Manifest V3 module service worker
```

Steam page access comes only from explicit `activeTab`; there is no persistent
Steam `host_permissions`. The exact optional localhost frontend-origin permission
exists only to locate and inject a one-time bridge into the paired GMI tab. The
extension does not call the localhost backend; React continues to use the
ordinary API client.

Future G9B.2 must not add `tabs`, `cookies`, `history`, `storage`, `webRequest`,
`declarativeNetRequest`, `nativeMessaging`, `clipboardRead`, `clipboardWrite`,
`downloads`, `<all_urls>`, Steam host permissions, persistent content scripts,
background browsing observation, or an externally connectable generic command
API. If `tabs` or another permission proves technically unavoidable,
implementation must stop for a separately approved planning amendment.

## 11. Explicit user-action contract

There is no capture on install, popup open, page load, or navigation; no
background monitoring or tab polling; no automatic click or form submission; no
challenge interaction; no screenshot; and no all-frame injection.

Capture requires two explicit user actions:

1. open the extension action or popup; and
2. activate **Send current Steam page to GMI**.

Only the second action may request optional permission, validate the tab, inject,
capture, and transfer.

## 12. Active-tab identity validation

Before and after capture, the extension validates:

- scheme exactly `https`;
- host exactly `store.steampowered.com`;
- no username, password, explicit port, query, fragment, percent-encoded path,
  or repeated slash;
- path only `/app/{positive_uint32_app_id}/` or
  `/app/{positive_uint32_app_id}/{ASCII_slug}/`;
- AppID equal to the confirmed composite; and
- top-level frame only.

It rejects `/agecheck/`, login, account, community, search, CAPTCHA/challenge,
consent, error, unrelated Store pages, wrong AppID, navigation races, title-only
identity, and ambiguous or missing GMI pairing.

## 13. Capture representation

The selected representation is:

> Parser-preserving sanitized HTML capsule

It is not complete `document.documentElement.outerHTML`, TypeScript-owned final
structured facts, or a TypeScript evidence/report parser. The capsule retains
only observations required by the current Python parser:

- one HTML root and language candidate data;
- every canonical-link candidate in original multiplicity and order;
- every `og:url` candidate in original multiplicity and order;
- every `apphub_AppName` candidate;
- every `game_description_snippet` candidate;
- every `game_area_description` candidate;
- About-subtree plain text plus heading, block, list, and line-break structure;
  and
- exact relevant text without title repair, fact extraction, or report interpretation.

It removes scripts, styles, forms, inputs, buttons, iframes, canvas, SVG, images,
audio, video, media, source, picture, comments, shadow DOM, event-handler
attributes, account/navigation/recommendation/review/purchase/price sections,
URL attributes other than canonical/OG identity values, and all unrelated page
content.

The bounds are exactly one top-document capture, at most 32,768 Unicode scalars,
at most 131,072 UTF-8 bytes, and at most 262,144 bytes for the complete JSON
request. There is no truncation: oversize fails. The capsule performs no
subresource fetch and contains no image/media bytes, Cookie/header/browser-
storage values, clipboard data, persistent extension storage, raw-capture log,
public-error excerpt, Source Record raw export, or history. The backend remains
authoritative and reuses the production Python Steam parser.

## 14. Exact transfer decision

The selected transfer is:

> Extension → exact paired GMI React tab → React ordinary API client → FastAPI

The extension does not POST directly to localhost FastAPI or a deployed backend,
and Native Messaging is not used. This avoids a backend host permission, backend
bearer token, and extension-specific CORS contract; keeps React as report-
lifecycle owner; and ensures the pairing secret never leaves React/backend. A
future deployed frontend may replace only the exact optional frontend origin in
a separate deployment slice.

The extension service worker is a stateless one-action relay with no pairing
authority, token storage, capture history, or reliance on long-lived global
state. Restart causes safe failure and requires an explicit retry.

## 15. Eligibility and pairing lifecycle

A future eligible direct-route result creates one process-memory eligibility
grant bound to the exact five-field composite. Its TTL is five minutes. Only one
grant is active per backend process; composite change, expiry, restart, or
consumption invalidates it; and it is never exposed to the extension.

A future begin stage creates:

- `pairing_id`: 16 cryptographically random bytes encoded base64url;
- `pairing_token`: 32 cryptographically random bytes encoded base64url; and
- `bridge_nonce`: 16 cryptographically random bytes encoded base64url.

The pairing TTL is ten minutes. It is bound to the exact five-field composite,
composite revision, and protocol; only one pairing is active per backend process;
and all state is process memory only. The backend stores only the SHA-256 token
digest. The token is single-use; a consumed replay tombstone lasts only until
original expiry. There is no Cookie authentication, URL token, DOM token,
token-in-log/error, or `localStorage`, `sessionStorage`, or IndexedDB use. The
token exists only in the backend response and React memory/ref. The extension
receives only a non-secret pairing marker. Wrong, stale, late, expired, or
replayed payloads fail closed.

## 16. Exact future backend route

The sole future eighteenth operation is:

```text
POST /api/research-reports/igdb-steam-store-profile/user-page
```

It uses a strict JSON discriminated union, not multipart.

### Begin request

Exact keys:

```text
handoff_stage
igdb_id
selected_title
steam_app_id
steam_expected_title
research_object_revision
```

`handoff_stage` is exactly `begin`. Begin requires and consumes a matching
unconsumed eligibility grant, creates one pairing, makes zero Steam, Twitch,
IGDB, or OpenAI request/call, and returns `Cache-Control: no-store`.

Its success operation is
`research_report_igdb_steam_store_browser_page_pairing`; success data contains
exactly `operation`, `pairing_id`, `pairing_token`, `bridge_nonce`, `expires_at`,
`capture_protocol`, and `research_object`.

### Submit request

Exact keys:

```text
handoff_stage
igdb_id
selected_title
steam_app_id
steam_expected_title
research_object_revision
pairing_id
pairing_token
bridge_nonce
capture_method
capture_protocol
page_url
page_html
```

Exact values are `handoff_stage: submit`,
`capture_method: webextension_active_tab`, and
`capture_protocol: steam_store_browser_parser_capsule_v1`.

Submit order is:

1. strict JSON and body-size validation;
2. exact pairing, token, composite, revision, expiry, and replay validation;
3. local research-report provider configuration preflight;
4. atomic token consumption;
5. strict capsule allowlist validation;
6. existing Python Steam-parser projection;
7. immediate release of the raw `page_html` reference;
8. exact-ID IGDB reacquisition and token cleanup;
9. exact IGDB-first and Steam-second validated materials;
10. unchanged generic report core;
11. exactly one extraction;
12. exactly one primary selection; and
13. atomic publication or no publication.

There is no retry, fallback, repair, third call, partial source, or partial report.

### Cancel request

Exact keys:

```text
handoff_stage
igdb_id
selected_title
steam_app_id
steam_expected_title
research_object_revision
pairing_id
pairing_token
bridge_nonce
cancel_reason
```

`handoff_stage` is `cancel`. `cancel_reason` permits only `user_cancelled` and
`source_age_assurance_unsupported`. The latter can arise only from the user's
explicit declaration in GMI; the extension and backend must not infer it from
account, Cookie, payment, or private browser state.

## 17. Result discriminant and exact top-level shape

Future success uses:

```text
research_report_igdb_steam_store_browser_page_run
```

Its exact top-level keys are:

```text
operation
research_sources
coverage
source_handoff
rendered_markdown
json_export
run_metadata
```

`research_sources`, `coverage`, JSON export, and metadata retain current G9B
strict relationships. `source_handoff` has exactly these values:

```text
method: webextension_active_tab
capture_protocol: steam_store_browser_parser_capsule_v1
explicit_user_action: send_current_steam_page
user_completion_attestation: manual_provider_access_outside_gmi
backend_fetched_accepted_page: false
challenge_automation_performed: false
cookie_or_account_state_imported: false
raw_capture_retained: false
```

The Source Record remains `official_product_page` / `steam_store_app_page`, but
its provenance and reuse note explicitly identify browser-assisted user-supplied
origin.

## 18. Future safe error categories

At minimum, the future contract freezes:

```text
source_age_gate_required                 409
source_browser_handoff_not_eligible      409
source_browser_handoff_expired           409
source_browser_handoff_replayed          409
source_browser_handoff_stale             409
source_browser_handoff_wrong_page        409
source_age_assurance_unsupported          409
source_response_too_large                413
input_validation                         400 or 422
source_identity_mismatch                 409
source_structure_changed                 502
research_report_busy                     409
```

Existing provider, citation, invalid-export, and unexpected-safe categories
remain unchanged. Errors never contain the pairing token, bridge nonce, raw
capsule, DOM excerpt, Cookie/account data, or stack trace.

## 19. React lifecycle contract

The planned conceptual states are:

```text
direct_idle
direct_running
source_age_gate_required
pairing_beginning
extension_status_unknown
waiting_for_capture
capture_received
browser_page_running
completed
failed
cancelled
expired
age_assurance_unsupported
```

The future UI preserves the selected IGDB object, Steam binding, composite
revision, and prior compatible result when age-gate completion is required.
**Prepare browser handoff** and **Open Steam page** are explicit. No window opens,
capture starts, or extension-detection claim occurs automatically. Absence is
presented conservatively: “Extension not yet confirmed — it may be unavailable,
not installed, or not yet activated.”

Selection, binding, or revision change cancels the pairing; late responses are
ignored; backend expiry is authoritative; generic failure preserves a prior
compatible result; and success replaces only the matching composite result. G4,
direct G9B, and browser-assisted G9B remain separate actions with no automatic G4
fallback. The workflow mutates no URL, history, `localStorage`, `sessionStorage`,
or IndexedDB. Focus and accessibility require runtime verification. A future UI
may describe manual HTML as a separately approval-gated optional fallback, but
G9B.1.1 implements no file control or upload route.

## 20. Privacy, security, and provenance

The future extension/backend must never intentionally collect or transmit Cookie
values, session state, request headers, browser history, other tabs,
`localStorage`, `sessionStorage`, IndexedDB, account credentials, username or
password, QR login, Steam Guard, OTP, payment/card/bank information, browser-
profile files, challenge images, screenshots, or media bytes.

Security invariants are final-product-page-only explicit action, URL validation
before and after capture, top-frame-only access, no persistent Steam permission,
no arbitrary tab or URL, no arbitrary localhost/backend command, no reusable
bearer token in the extension or page source, hostile-untrusted treatment of the
provider page, fail-closed capsule parsing, no application retention, and
immediate reference release after projection. The product does not claim
cryptographic secure erase.

Steam provenance states that the user manually completed provider access; one
explicit browser-assisted action supplied the page; the backend did not fetch the
accepted product-page HTML; the application did not automate or observe the
challenge; no Cookie or account state was imported; and capture was request-
scoped and current-response-only. Store copy remains developer/publisher-
controlled marketing material. Technical success is not provider permission and
does not prove truth, credibility, freshness, representativeness, or provider-
wide support.

## 21. Local versus future deployed boundary

G9B.2 remains localhost-only, local-single-user, one-backend-process, process-
memory pairing, no auth, no Vercel, no Docker, no deployment, no multi-user, and
no distributed pairing. The interface may remain conceptually transport-neutral.

A later deployed slice separately requires an exact HTTPS frontend optional host
permission, authenticated user ownership, CSRF protection, per-user pairing,
multi-worker shared short-lived state, rate limiting, abuse controls, deployed
CORS only when the API is cross-origin, retention/privacy policy, stable
extension IDs, and store distribution.

Deployment does not remove the need for the extension. A deployed backend request
is not the user's age-verified browser tab, and importing session/Cookie state to
make it equivalent remains forbidden.

## 22. Compatibility matrix

Future G9B.2 must preserve:

- exactly seventeen current operations until that runtime ships;
- current G2 fixture IDs and bytes;
- current G4 request and result bytes;
- current direct G9B success behavior and every current non-eligible `3xx`
  rejection;
- `automatic_research_report_v1`, `general_game_report_v1`, and current-analysis
  schema `3c.3`;
- source/fact/claim semantics, two ordered Source Records, the 18-draft budget,
  and the required Steam fact;
- exactly one extraction and one primary selection with `store=False`;
- zero retry, fallback, or repair;
- current-response-only behavior with no Project Record or history;
- no search, discovery, or auto-match; and
- no provider-permission claim.

Manual HTML-only handoff remains an optional product contingency, not primary,
mandatory, or part of G9B.2 closure, and its runtime remains separately approval-
gated.

## 23. Future verification matrix

### Extension

- valid Manifest V3 manifest and exact minimal/negative permission inventory;
- two explicit user gestures and active-tab-only capture;
- exact URL/AppID validation and rejection of wrong tab/AppID,
  agecheck/login/account/community/search/challenge/consent/error pages, and
  navigation races;
- top-frame-only access, exact capsule multiplicity/order, forbidden-node and
  attribute removal, scalar/UTF-8/size bounds, and no truncation;
- pairing-marker validation, permission-denial behavior, no Cookie/history/
  storage/network-observation permission, no persistent content script or
  background capture, and service-worker-restart safe failure;
- real Chrome and Edge acceptance; and
- Firefox and Safari status reported accurately as deferred.

### Backend

- exactly eighteen operations after runtime delivery, exact redirect status set,
  singleton `Location`, unsafe variants, zero redirect follow, and zero Cookie reuse;
- eligibility TTL/consumption and pairing entropy, digest, TTL, single use, and replay;
- exact stage request keys, request/capsule caps, current Python-parser reuse, and
  hostile capsule handling;
- exact AppID, title, canonical, OG, language, short-description, and About validation;
- immediate raw-reference release, exactly two Source Records, 18-draft and
  required-Steam-fact rules, exactly one extraction plus one primary selection,
  zero retry/fallback/repair, and atomic failure;
- current G2, G4, and direct-G9B compatibility; no persistence/history; and
- fully fake/offline automated tests.

### React

- exact age-gate-required presentation and preservation of binding/result;
- explicit-only external open; begin/wait/cancel/expiry pairing lifecycle;
- conservative extension-unknown/unavailable presentation; wrong tab/AppID,
  replay/stale/late response, and user-declared age-assurance-unsupported cases;
- successful continuation, no automatic fallback, no browser-storage/URL/history
  mutation, focus return, and accessibility; and
- 320/390/640 acceptance plus mandatory real Chrome 200% when the runtime UI qualifies.

### Real-browser acceptance

- Chrome and Edge unpacked load with exact permission inspection;
- fake product-page fixtures for automated contract tests;
- explicit **Send current page** action to the exact paired GMI tab;
- successful local report continuation plus wrong-page, permission-denied, expiry,
  and replay cases;
- clean console and exact network ledger; and
- no Cookie/account-state transfer or challenge automation.

Real Steam/provider acceptance remains separately permissioned and cannot enter
automated repository tests.

## 24. Stop conditions

Future G9B.2 must stop if it requires automatic age-form submission, fabricated
date of birth, CAPTCHA/OCR/challenge solver, Cookie/session import or replay,
login/Steam Guard/OTP/payment, persistent broad observation, `<all_urls>`,
history permission, arbitrary tab capture, arbitrary URL, arbitrary localhost or
backend command, background capture, automated browser/WebView, proxy/regional
bypass, generic crawler, undocumented Steam endpoint, third-party fallback, raw
HTML persistence, full product-copy export, a G4/direct-G9B compatibility break,
public-schema migration, report history/persistence, a provider-permission claim,
or inability to verify through fully fake/offline automated tests.

## 25. Closure and non-capability statement

G9B.1.1 concludes only that current G9B is unchanged; G9B.1 remains historical;
the WebExtension primary-handoff planning authority is frozen; manual HTML is an
optional separately gated fallback; Chrome/Edge are first; Firefox portability
is retained; Safari is separately gated; and automatic age-form submission is
technically possible but rejected. Exact future permissions, capsule, pairing,
route, result, privacy, provenance, compatibility, and verification contracts are
frozen. G9B.2 is only eligible for separate approval.

The following remain planned—not implemented:

- `source_age_gate_required`;
- `source_age_assurance_unsupported`;
- the eligible redirect classifier;
- eligibility grant and pairing service;
- extension, `activeTab`, and capture capsule;
- the eighteenth operation and begin/submit/cancel stages;
- browser-page result discriminant and React handoff states; and
- manual HTML fallback runtime.

No extension permission, browser action, provider request, runtime operation,
schema, evidence, persistence, history, deployment, or provider-permission
capability is created by this document.
