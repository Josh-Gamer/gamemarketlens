# Phase 6G-G9B.2 — Chrome/Edge WebExtension-Assisted User-Completed Steam Product-Page Handoff MVP

Status: implemented bounded local runtime on current `main` after the delivery record is complete.

Classification: full-stack bounded local runtime / Chrome-Edge-first cross-browser WebExtension architecture / explicit active-tab user action / React-mediated transfer / sole eighteenth operation / current-response-only / no challenge automation / no browser-session import.

## Authority and relationship

This contract remains the shipped architecture and runtime authority for the G9B.2 implementation, read together with the later [G9B.2.1 candidate/ignored-subtree correction](phase_6g_g9b_2_1_webextension_parser_candidate_parity_and_ignored_subtree_exclusion_correction.md), [G9B.2.2 Python-exact attribute-whitespace correction](phase_6g_g9b_2_2_python_exact_attribute_whitespace_candidate_observation_parity_correction.md), and [G9B.3.1 shared About-heading parser correction](phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md). The earlier [G9B.1.1 authority amendment](phase_6g_g9b_1_1_browser_assisted_steam_page_handoff_authority_amendment.md) remains the planning authority and exact decision boundary. Historical planned wording remains decision-time text; current runtime truth belongs here, in the bounded corrections, and in current `main`.

### Later G9B.2.1 correction relationship

G9B.2.1 changes only production capture recognition of canonical and OG candidates and exclusion of parser-ignored text subtrees. It preserves DOM order and multiplicity without candidate deduplication or selection, and it changes no operation, permission, capsule protocol, API, pairing, React, report, privacy, or retention contract. The parser-preserving design recorded here was always the intended contract; G9B.2.1 makes the production capture implementation satisfy that bounded candidate/subtree correction without rewriting G9B.2 delivery history.

### Later G9B.2.2 correction relationship

Post-G9B.2.1 read-only review found that ECMAScript `trim()` and Python `str.strip()` do not share an exact Unicode whitespace set. G9B.2.2 changes only the injected capture's marker/candidate emptiness and canonical-`rel` edge stripping to the exact supported Python semantics. It retains original candidate values, ASCII-only internal canonical tokenization, complete-value OG comparison, and every G9B.2/G9B.2.1 boundary. G9B.2 semantic closure is current only after both corrections; historical delivery records remain unchanged.

### Later G9B.3.1 correction relationship

The conversation-only G9B.3 diagnostic isolated a separate production-Python false negative: one exact structural marker plus later content headings was rejected because the parser required one total heading and discarded all heading text. G9B.3.1 changes only that shared parser. The marker must be the exact first nonempty heading; later nonempty headings enter About text in DOM order; empty headings are inert; missing, duplicate, and pre-marker structures still fail closed. Production capture, capsule protocol, permission, route, pairing, React, provider calls, schemas, privacy, and retention remain unchanged.

### Later G8A.3 correction relationship

G8A.3 changes only the shared selected-profile OpenAI extraction boundary inherited from direct G9B. Its preset-specific required arrays expose the unchanged Steam About two-positioning/one-core owner split, preserve exact-one references, and validate exact segment binding before generic conversion. Invalid overflow occurs after pairing consumption, uses one extraction and zero selection, publishes nothing, and leaves replay rejected under the existing lifecycle. The capsule, parser, permission, operation, request/response, source handoff, raw-capture release, React, privacy, and retention contracts remain unchanged.

The original G9B direct operation remains the seventeenth FastAPI method/path operation. G9B.2 adds one separate user-page operation and changes only one direct failure classification: an exact eligible same-AppID Steam age-check redirect becomes `source_age_gate_required`. Ordinary direct 200 success and every non-eligible redirect/error remain compatible.

Manual HTML upload is not implemented. Firefox, Safari, extension-store distribution, deployment, authentication, multi-user behavior, persistence, report history, broader provider/source coverage, and general browser automation remain separately gated.

## Exact shipped baseline

The local API has exactly eighteen method/path operations. Public `automatic_research_report_v1`, `general_game_report_v1`, and analysis schema `3c.3` are unchanged. G2 fixture bytes, G4 request/result bytes, and ordinary direct G9B success remain unchanged. The browser-assisted path retains the G9B 18-draft budget, exactly one extraction, exactly one primary-fact selection, `store=False`, all-or-nothing publication, IGDB-first/Steam-second source order, and current-response-only retention.

No startup credential read occurs because this route exists. No source snapshot, raw capsule, Project Record, browser storage, report history, or application persistence is created.

## Direct redirect classification

The transport still performs one exact no-query Steam Store GET with `follow_redirects=False`, `trust_env=False`, no Cookie, no retry, no fallback, no proxy, no redirect-body parse, and no second request. Its private response projection retains all `Location` occurrences only long enough for classification and never exposes `Location` or `Set-Cookie` publicly.

Only statuses 301, 302, 303, 307, and 308 enter the pure classifier. Eligibility requires exactly one nonempty ASCII `Location` no longer than 2,048 encoded bytes; no control; an HTTPS absolute URL or safe single-slash same-origin path; exact `store.steampowered.com` with no userinfo, port, query, fragment, percent, backslash, or repeated slash; and exact `/agecheck/app/{same-positive-uint32-AppID}/` including final slash and case. Success is HTTP 409 category `source_age_gate_required` with the fixed safe statement that no redirect was followed and no challenge was automated.

All other 3xx statuses and all malformed, duplicate, foreign-host, foreign-AppID, encoded, case-varied, extra-segment, or otherwise non-exact locations remain `source_redirect_rejected`. They create no grant. The eligible outcome invokes no OpenAI call and publishes no partial report.

## Process-memory coordinator

One app-instance-owned, thread-safe coordinator owns one five-minute eligibility grant, one ten-minute pairing, and bounded consumed/cancelled replay tombstones until original expiry. It uses injected monotonic and aware-UTC clocks and cryptographically secure token generation. It uses no module-global mutable singleton, filesystem, database, environment secret, browser storage, Cookie, cache, index, background job, or network call.

The grant binds IGDB ID, selected title, Steam AppID, expected Steam title, and research-object revision. It is created by the outer direct G9B service only after provider preflight, exact IGDB reacquisition/title parity, IGDB cleanup, and exact age-gate classification. A new eligible outcome replaces the prior grant and invalidates an older pairing; begin atomically consumes the grant.

Begin issues a canonical 22-character pairing ID from 16 random bytes, a canonical 43-character pairing token from 32 random bytes, and a canonical 22-character bridge nonce from 16 random bytes. Backend memory stores only the pairing ID, SHA-256 token digest, nonce, composite, protocol identities, monotonic timestamps, aware-UTC display expiry, and state. Token comparison is constant-time. Pairing token fields are excluded from dataclass/model representation; plaintext exists only while assembling the no-store begin response and in a React ref.

Submit and cancel atomically consume the pairing. Exact replays remain tombstoned until original expiry. Wrong tokens do not reveal comparison detail. The direct and browser-assisted services share one full limited-report run guard.

## Sole eighteenth operation

`POST /api/research-reports/igdb-steam-store-profile/user-page` is the sole eighteenth method/path operation. It accepts only `application/json`, absent/identity content encoding, no query, strict UTF-8, one JSON object, no duplicate keys, no NaN/Infinity, exact ordered stage keys, and no unknown fields. The complete encoded request is streamed under 262,144 bytes. All responses, including errors, carry `Cache-Control: no-store`; validation never returns Pydantic input detail.

### Begin

`handoff_stage=begin` plus the exact five-field composite consumes one matching grant and returns ordered operation, pairing ID, pairing token, bridge nonce, expiry, capture protocol, and research object. It performs zero Steam, Twitch, IGDB, OpenAI, parser, capsule, or persistence work.

### Submit

`handoff_stage=submit` adds exact canonical pairing fields, `capture_method=webextension_active_tab`, `capture_protocol=steam_store_browser_parser_capsule_v1`, final page URL, and page HTML. Page URL is bounded to 2,048 Unicode scalars/8,192 UTF-8 bytes; capsule is bounded to 32,768 scalars/131,072 bytes; nothing is truncated.

Execution validates the strict request and unconsumed pairing; preflights report providers without consumption; acquires the shared run guard; atomically revalidates/consumes; validates the final URL and inert capsule; runs the existing Python parser; releases application references to raw capsule text; reacquires and cleans up the exact IGDB profile; validates title identity; creates IGDB-first and Steam-second materials; and invokes the generic report core once. Provider preflight failure leaves the pairing usable. Every failure after consumption requires a new direct eligible outcome and pairing.

### Cancel

`handoff_stage=cancel` validates the exact pairing and accepts only `user_cancelled` or `source_age_assurance_unsupported`. User cancellation returns the minimal success shape. The age-assurance declaration invalidates first and returns HTTP 409 `source_age_assurance_unsupported`; it is based only on the user’s explicit action and never inferred from account, Cookie, payment, or private browser state. Cancel performs no provider, source, parser, or report work.

Safe categories are `source_age_gate_required`, `source_browser_handoff_not_eligible`, `source_browser_handoff_expired`, `source_browser_handoff_replayed`, `source_browser_handoff_stale`, `source_browser_handoff_wrong_page`, `source_age_assurance_unsupported`, `source_response_too_large`, `input_validation`, `source_identity_mismatch`, `source_structure_changed`, and `research_report_busy`, with existing provider/export/internal mappings preserved. Public errors contain no token, digest, nonce, raw HTML, DOM excerpt, redirect location, Cookie/account data, path, stack, or validation input dump.

## Final-page and capsule authority

Both extension and backend independently require exact HTTPS `store.steampowered.com`, no userinfo/port/query/fragment/encoding/backslash/repeated slash, exact positive uint32 paired AppID, and only `/app/{AppID}/` or `/app/{AppID}/{ASCII A-Z a-z 0-9 _ - slug}/`. Age-check, login, account, checkout, community, search, consent, challenge, error, unrelated Store, wrong-AppID, or navigation-race pages fail.

The production extension never transfers the complete document. It uses DOM traversal, `textContent`, exact allowlisted attributes, explicit escaping, and a deterministic safe serializer to build one inert synthetic HTML5 document. It retains only root language, ordered/multiple canonical and OG candidates, ordered/multiple visible-title candidates, ordered/multiple short-description candidates, and ordered/multiple About candidates with the minimum approved text/block/list/line-break structure. Scripts, styles, forms, inputs, buttons, frames, embedded/media/image/SVG/canvas content, comments, templates, event/style attributes, navigation, account, recommendations, reviews, purchase/cart/price content, unrelated URLs, shadow DOM, and unrelated page content are excluded.

The capsule has no subresource reference except canonical/OG identity values, initiates no fetch, and carries no Cookie/header/storage/clipboard/extension/pairing-token value. It remains request-scoped memory and is never rendered, logged, returned in errors, persisted, exported, used as evidence text, or placed in a Source Record. Oversize fails rather than truncates.

A strict pure Python allowlist validator rejects forbidden tags/attributes, URL-bearing attributes, interactive/media content, root ambiguity, malformed markup, and bounds before calling the unchanged `project_steam_store_html` semantic parser. That production parser remains final authority for root/language, canonical/OG multiplicity and value, AppID, title count/equivalence/parity, short description, About container/heading/text, bounds, and canonical serialization. Non-English pages fail; GMI does not change Steam language.

## Browser-assisted report and provenance

Success uses discriminant `research_report_igdb_steam_store_browser_page_run` and ordered fields `operation`, `research_sources`, `coverage`, `source_handoff`, `rendered_markdown`, `json_export`, and `run_metadata`. `source_handoff` fixes method `webextension_active_tab`, capture protocol `steam_store_browser_parser_capsule_v1`, explicit action `send_current_steam_page`, manual-provider-access attestation, and six false retention/automation/import/fetch facts required by the public result contract.

The Steam Source Record remains `official_product_page` / `steam_store_app_page` with exact AppID and validated final URL. Its distinct attribution/reuse note states that the user manually completed provider access outside GMI, explicitly supplied one request-scoped page, the backend did not fetch accepted HTML or automate/observe the challenge, no Cookie/session/account state was imported, the raw capsule was not retained, Store copy is marketing material, and technical success is not provider permission or evidence of truth, credibility, freshness, representativeness, usefulness, or provider-wide support. Digest and safe excerpt derive from the bounded validated projection, never the raw capsule. The existing report renderer carries this provenance; `source_handoff` does not enter the automatic-report export schema.

## React lifecycle

The existing `AutomaticResearchReportWorkspace` remains the sole state owner. Direct ordinary success/failure is unchanged. Exact age-gate classification preserves the selected IGDB object, Steam binding, and prior compatible result; it does not automatically begin, open Steam, capture, or call OpenAI.

**Prepare browser handoff** explicitly calls begin once. The pairing token lives only in a React ref. One hidden marker exposes only protocols, pairing ID, bridge nonce, AppID, revision, and expiry. It never exposes the token, title, credential, or page content. The marker and ref clear on success, terminal failure, cancel, expiry, selection/binding/revision invalidation, reset, and unmount.

**Open Steam page for manual verification** explicitly opens only `https://store.steampowered.com/app/{AppID}/` with `noopener,noreferrer`, retains no window reference, and observes no navigation. UI copy says extension availability is unknown, every provider step is manual, account/payment-linked assurance is unsupported, only the current English structure is accepted, and credentials/Cookies must not be supplied.

A window-message listener exists only while waiting. It accepts one exact ordered `gmi.steam-page-handoff.capture.v1` message only from `event.source===window` and the exact current origin, with exact protocols, pairing ID, nonce, AppID, revision, bounds, and active unconsumed state. The message has no token. Submit snapshots the ref token only for request construction and never renders/logs the page. Success replaces only the matching composite result, resets Report/inspector state, and focuses the result. Failure clears pairing/capture state, preserves the prior result, and requires a new direct run. Late, duplicate, stale, and wrong messages do not submit.

Frontend expiry is presentation-only; backend monotonic state is authority. Explicit cancel and explicit unsupported-assurance actions are keyboard operable. Focus/announcement behavior is deterministic after age-gate detection, begin, cancel, expiry, and success. Existing report navigation, top-finding, inspector, download, and focus contracts remain. Handoff state writes no localStorage, sessionStorage, IndexedDB, URL, or history.

## WebExtension 0.1.0

`webextension/` builds one shared Chromium Manifest V3 package for unpacked desktop Chrome and Edge. The production manifest is exactly:

- name `GMI Steam Page Handoff`, version `0.1.0`;
- permissions `activeTab` and `scripting`;
- optional host permission `http://127.0.0.1:5173/*`;
- one action popup;
- one module service worker.

It declares no `tabs` permission, Steam host permission, persistent content script, Cookie/history/storage/webRequest/DNR/nativeMessaging/download/clipboard permission, `<all_urls>`, externally-connectable surface, remote code, eval, or broad CSP exception.

Popup open performs no capture or backend call. Only **Send current Steam page to GMI** requests the exact optional GMI origin and starts one action. The worker queries one active current-window tab; validates its URL; injects one top-frame capture; validates location before/inside/after; queries only exact local GMI tabs; reads only the non-secret marker; requires exactly one current matching AppID/revision marker; injects one one-time bridge; and posts to exact `http://127.0.0.1:5173`, never `*`. It makes no fetch/XHR, backend call, storage write, monitoring/listener, alarm, navigation observation, retry loop, screenshot, subframe read, or background browse.

The pure core owns URL/marker/message/capsule/result contracts. Only the Chromium adapter owns `chrome.*`. The worker holds no durable authority, token, history, or capture. A restart fails safely and requires another explicit action.

## Offline acceptance harness and verification boundary

`npm run build` produces untracked `webextension/dist/chromium`; `npm run build:test` produces untracked `webextension/dist/chromium-test`. The test build is visibly labelled Offline Acceptance Harness, retains the same permission ceiling, and alone contains one fixed loopback page identity adapter for AppID 1145360 plus a checked-in synthetic page. The production entry graph and production bundle contain no test adapter, fixture, or loopback identity.

The harness preserves the production capture, marker, bridge, React, API, capsule validator, Python parser, IGDB fake, provider fake, report core, result, and download paths after its isolated identity mapping. It creates no production fixture endpoint and performs no external request.

Automated verification is fully fake/offline. Mandatory delivery acceptance separately loads the production and test builds unpacked in real desktop Chrome and Microsoft Edge; exercises the full fake handoff and failure cases; checks React 320/390/640 reflow; and checks real Chrome 200% page zoom under user-established visible browser authority when automation cannot prove browser chrome. The exact completed gate counts and browser evidence belong in `PROJECT_HANDOFF.md` and the milestone ledger, not in this stable contract.

No live Steam/Twitch/IGDB/OpenAI/Wikidata request, provider challenge, account state, Cookie, provider permission, provider-quality conclusion, or live-provider acceptance is part of G9B.2.

## Non-capabilities and stop conditions

G9B.2 is only local Windows 11 unpacked Chrome/Edge development delivery. It is not Steam challenge automation, automatic DOB/form completion, login/payment assurance, CAPTCHA/OCR, browser-profile import, session replay, crawling, generic fetching, discovery, auto-match, fallback, manual HTML upload, source history, report history, deployment, authentication, or multi-user operation.

Runtime or delivery must stop on a requirement for `tabs`, persistent Steam host permission, `<all_urls>`, Cookie/history/storage/webRequest/DNR/nativeMessaging, automatic provider interaction, live provider access, weakened URL identity, test code in production, raw-capture/token leakage, direct/G4/G2 compatibility drift, schema migration, call-budget expansion, operation count other than eighteen, incomplete Chrome/Edge/320/390/640/200% gates, failed automated verification, dirty/unrelated work, moved-main overlap, non-fast-forward delivery, or remote divergence.
