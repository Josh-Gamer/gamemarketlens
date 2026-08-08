# Phase 6G-G9B.2.1 — WebExtension Parser-Candidate Parity and Ignored-Subtree Exclusion Correction

> **Later correction relationship (2026-08-08):** G9B.2.1 remains the delivered
> authority for candidate order/multiplicity, ordinary emptiness, one-element/one-
> candidate behavior, and ignored-subtree exclusion. A later read-only review found
> the remaining ECMAScript `trim()` versus Python `str.strip()` Unicode whitespace
> difference. [G9B.2.2](phase_6g_g9b_2_2_python_exact_attribute_whitespace_candidate_observation_parity_correction.md)
> is the bounded follow-up correction. Current G9B.2 semantic closure requires both
> corrections; this note does not rewrite G9B.2.1 delivery history.
>
> **Later shared-parser correction (2026-08-08):** [G9B.3.1](phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md)
> separately corrects the production Python About-heading false negative while
> preserving this slice's candidate order/multiplicity and ignored-subtree
> authority. It does not rewrite G9B.2.1 delivery history.

Status: implemented bounded runtime contract correction.

Classification: bounded runtime contract correction / WebExtension capture semantics / cross-language parser-parity regression closure / public-authority cleanup / no new operation / no permission expansion / no provider request.

## Authority, baseline, and relationship

The approved baseline is GitHub pushed `main` commit `12252ff7ee3d107cfd907ef1b2d33e724cf632f8`, title `docs: record Phase 6G-G9B.2 push status`, tree `8ffb3cf2eb032c5f1a127fa206c1b6aaf22f8f48`, with sole parent `34668b42caac16ef8e4f79fb5b610e4895e2c9cc`. At that baseline the production capture blob is `d30457706c54367432bb86dafa0512ae6d250a75`, the production Python Steam parser blob is `b24ee2a3d331e7ed4931d7993d3f139a2e77b99e`, the production Chromium manifest blob is `f9584a9de9ec1505f6b9619ad32a0d03780bd023`, and the [G9B.2 contract](phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md) blob is `426ac0aa9134d38a8caebee839204372c379d1bf`.

G9B.2 remains the shipped architecture and runtime authority for the user-completed Steam page handoff. This correction makes the production capture implementation satisfy G9B.2's original parser-preserving intent. Runtime truth includes both contracts. G9B.2.1 is not a new product capability, operation, route, permission, parser, capsule format, UI flow, report shape, provider path, or persistence model.

## Closure blocker and root cause

The baseline TypeScript capture recognized a canonical link only when `rel` was exactly lowercase `canonical`, and recognized OG URL metadata only when `name` or `property` was exactly lowercase `og:url`. It emitted all matching marker attributes on an OG element, included empty candidate attributes, and collected title and short-description content from the candidate element's unfiltered `textContent`. Its About serializer excluded many unsafe elements but did not mirror the complete production Python ignored-tag set, notably omitting `noscript`.

The production Python `_SteamStoreParser` instead splits every nonempty `rel` with exact ASCII whitespace `tab`, `newline`, `form feed`, `carriage return`, or `space`; ASCII-case-folds the tokens; and observes the nonempty `href` of every element containing the `canonical` token. It ASCII-case-folds each complete nonempty `name` and `property` value, observes `content` once per OG-bearing meta element even when both markers match, and preserves every nonempty canonical and OG candidate in input order. Python then requires exactly one canonical and one OG value and fails closed on ambiguity or identity mismatch.

The mismatch could discard a mixed-case or multi-token candidate, collapse two observed candidates to one, and turn a Python ambiguity failure into a false acceptance. Unfiltered title, short-description, or About text could also reintroduce script, style, `noscript`, form, media, or other parser-ignored subtree text into report input.

## Canonical and OG candidate correction

The injected `captureCurrentSteamPage()` function remains self-contained. It now uses a local deterministic ASCII case-fold helper and explicit `[\t\n\f\r ]+` canonical-token splitting. Missing, empty, or whitespace-only `rel` and `href` values contribute no candidate. Each qualifying link contributes exactly one exact observed `href`; values are not trimmed, normalized, deduplicated, selected, or reordered. Synthetic serialization remains `<link rel="canonical" href="...">`.

For each meta element, the function independently reads `name` and `property`, ignores missing or whitespace-only markers, performs no token splitting, and ASCII-case-folds the complete marker value. If either marker is exactly `og:url`, one nonempty exact observed `content` value is retained. A meta element whose `name` and `property` both match still contributes exactly one candidate. Synthetic serialization is deterministically normalized to `<meta property="og:url" content="...">`. Empty content contributes no candidate; duplicates and foreign values remain in DOM order for Python to reject.

The extension remains a bounded transport projection rather than an identity authority. It never resolves ambiguity, chooses a first candidate, deduplicates an exact duplicate, discards a foreign candidate, or changes production Python validation.

## Ignored-subtree exclusion

The injected function owns the exact current production Python ignored-tag set:

- `audio`, `button`, `canvas`, `form`, `iframe`, `input`, `noscript`, `option`;
- `picture`, `script`, `select`, `source`, `style`, `svg`, `textarea`, `video`.

A deterministic child-node collector now traverses title and short-description candidates in DOM order. Text nodes contribute their exact DOM text, ignored elements contribute nothing from their complete subtree, ordinary elements recurse, and other node types contribute nothing. Capture performs no whitespace normalization, Unicode normalization, title repair, fact extraction, or semantic parsing; existing escaping occurs only while creating the inert capsule. Production Python remains normalization and validation authority.

The About serializer checks the complete parser ignored set before its existing allowlist/flatten logic, so ignored wrappers never leak descendant text. It retains only the existing `h1`–`h6`, `p`, `div`, `span`, `br`, `ul`, `ol`, `li`, `dl`, `dt`, `dd`, `blockquote`, `pre`, `strong`, `em`, `b`, and `i` structure. Existing additional privacy exclusions for `object`, `embed`, `img`, and `template` remain. Ordinary non-ignored wrappers are flattened without attributes. No allowed tag, page-content region, shadow-DOM traversal, style processing, form state, unsafe DOM API, or script execution was added.

## Shared hostile fixture family

`webextension/test-fixtures/parser-parity/manifest.json` is the single case authority used by TypeScript and Python. It binds each case ID to one source DOM fixture, one exact expected capsule payload, AppID, expected title, outcome category, success projection when applicable, ignored sentinels, visible sentinels, and ordered canonical/OG candidate expectations.

The family includes:

- `accepted-marker-variants`, with mixed-case, multi-token ASCII-whitespace canonical recognition, one mixed-case OG element carrying both markers but contributing one candidate, parser-ignored sentinels in title/short/About, and preserved heading, paragraph, division, line break, unordered/ordered lists, description list, blockquote, and preformatted structure;
- `accepted-empty-candidates`, proving whitespace-only `href` and `content` values contribute zero candidates while the remaining exact identity succeeds;
- `rejected-duplicate-canonical`, preserving two ordered canonical candidates for `source_structure_changed`;
- `rejected-duplicate-og`, preserving two ordered OG candidates for `source_structure_changed`;
- `rejected-foreign-identity`, preserving one foreign canonical candidate for `source_identity_mismatch`.

The TypeScript suite builds each source DOM under one exact synthetic production-form Steam URL, calls the real capture function, compares the generated capsule payload byte-for-byte with the checked-in payload, and verifies candidate count/order, one-element/one-candidate behavior, empty-candidate omission, ignored-sentinel absence, visible-text retention, unchanged before/after URL, and unchanged size ceilings.

The Python suite sends the same raw source fixtures directly to `project_steam_store_html`, validates each expected capsule through `validate_steam_store_browser_capsule`, then sends it to the same parser. Success projections must match in AppID, canonical URL, language, title, short description, About text, limitation events, canonical dictionary, canonical content serialization, validated-material content, public safe excerpt, and unstructured segments. Rejection categories must match exactly for raw source and capsule. Ignored sentinels must remain absent from projection text, canonical content, browser validated material, Source Record excerpt, and unstructured segments.

All fixtures are checked-in synthetic UTF-8/LF text. They contain no live Steam content, credential, Cookie, account/payment content, provider response, external-fetch dependency, or private path.

## Preserved runtime and privacy boundaries

`steam_store_browser_parser_capsule_v1` remains unchanged: one inert synthetic HTML document, one root, one language candidate, candidate order and multiplicity preservation, 32,768 Unicode-scalar and 131,072 UTF-8-byte ceilings, and no truncation. Capture remains top-frame-only, explicit, single-use, and request-scoped, with no fetch, Cookie/header/storage/clipboard access, logging, persistence, raw-document copy, TypeScript fact extraction, or report parsing.

The only production runtime source changed by G9B.2.1 is `webextension/src/capture/captureCurrentPage.ts`. The production Python parser, capsule validator, redirect classifier, eligibility grant, pairing coordinator, TTLs, token/nonce/digest/replay lifecycle, direct and browser report services, FastAPI route and strict begin/submit/cancel contracts, React lifecycle, frontend, report core, schemas, manifests, permissions, package declarations, lockfiles, and build configuration remain byte-identical to the baseline.

The local API remains exactly eighteen method/path operations. G2, G4, direct G9B, public schema `3c.3`, `automatic_research_report_v1`, `general_game_report_v1`, the 18-draft two-source budget, exactly one extraction plus one primary selection, `provider_call_count=2`, `store=False`, atomic publication, current-response-only behavior, and no Project Record/report history/raw-capsule retention are unchanged.

The production unpacked package remains `GMI Steam Page Handoff` version `0.1.0`, Manifest V3, with only `activeTab`, `scripting`, and optional `http://127.0.0.1:5173/*`. G9B.2.1 adds no `tabs`, Steam host, `<all_urls>`, Cookie, history, storage, webRequest, DNR, nativeMessaging, persistent content script, remote code, or store-distribution permission.

## Verification and browser acceptance boundary

Automated verification is fully fake/offline. It covers shared fixture parity, current parser/capsule/browser-handoff tests, G2/G4/direct-G9B and exact eighteen-operation compatibility, Ruff, strict mypy over `src tests`, clean and hostile full pytest, scrubbed fixture-default CLI list/run, frontend typecheck/default-parallel Vitest/build, WebExtension typecheck/default-parallel Vitest/production and test builds, manifest/bundle isolation, static privacy/security checks, exact production-file blob parity, and external temp cleanup.

Because the production capture bundle changes, delivery acceptance reloads the exact production and offline test builds independently in real desktop Chrome and Microsoft Edge. Each production inspection must confirm name, version, Manifest V3, exact permission ceiling, popup-open-no-capture, safe unrelated-page failure, and no external request. Each browser must also complete the full local fake age-gate-to-browser-result flow through the corrected mixed-case/multi-token/ignored-sentinel fixture and production Python parser, with ordered sources, correct handoff provenance, clean console, local-only traffic, and no ignored sentinel in the visible report, Evidence, Markdown, JSON, or Source Record excerpt.

Frontend production, CSS, package/lock/config, UI fixtures, backend request/response shapes, and marker/message shapes remain byte-identical. G9B.2 responsive and real-Chrome-200% evidence may therefore be reused only after exact identity proof. G9B.2.1 reruns extension functional acceptance in Chrome and Edge; it does not describe the unrerun responsive or real-200% checks as new passes.

No live Steam, Twitch, IGDB, OpenAI, or Wikidata request; provider challenge; Cookie/account state; external network event; provider permission conclusion; or live-provider acceptance is part of this correction.

## Semantic closure criterion and remaining non-capabilities

At G9B.2.1 delivery, semantic closure was accepted when the corrected production capture preserved every then-covered Python-observable canonical and OG candidate in order and multiplicity, excluded every parser-ignored subtree from title/short/About, passed its raw-source/capsule success and rejection parity, preserved the exact production boundaries above, and completed both Chrome and Edge production and offline functional acceptance. The later Unicode attribute-whitespace difference is corrected by G9B.2.2; current closure requires both bounded corrections. Any missing browser proof, failed automated gate, external-provider event, scope expansion, or changed protected production file leaves the current closure on Hold.

This correction adds no manual HTML fallback, Firefox or Safari package, extension-store publication, deployment, authentication, multi-user/distributed pairing, persistence, report history, broad provider/source coverage, provider permission claim, or live-source acceptance. Every provider challenge remains user-completed outside GMI, and adjacent work requires separate approval.
