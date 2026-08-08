# Phase 6G-G9B.2.2 — Python-Exact Attribute-Whitespace Candidate Observation Parity Correction

> **Later shared-parser correction (2026-08-08):** [G9B.3.1](phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md)
> changes only the production Python About-heading structure/projection semantics.
> This document's Python-exact attribute-whitespace, candidate-value, ordering,
> multiplicity, and OG/canonical authority remains unchanged.

Status: approved bounded runtime contract correction; closure requires the complete verification and delivery record below.

Classification: bounded runtime contract correction / WebExtension capture semantics / Python–ECMAScript attribute-whitespace parity / cross-language parser-parity regression closure / public-authority cleanup / no new operation / no permission expansion / no provider request.

## Authority, baseline, and relationship

The exact approved baseline is GitHub pushed `main` commit `0496dc44f951742df4fdd352252360b18d4c6452`, title `docs: record Phase 6G-G9B.2.1 push status`, tree `151494800634343db343d52f3442bc29eb7434f8`, with sole parent `e2ecf47521184d469957a34ada5c5c85c2a7cac1`. G9B.2 remains the shipped browser-handoff architecture and runtime authority. [G9B.2.1](phase_6g_g9b_2_1_webextension_parser_candidate_parity_and_ignored_subtree_exclusion_correction.md) correctly repaired canonical/OG candidate order and multiplicity, ordinary emptiness, one-element/one-candidate behavior, and ignored-subtree exclusion. This later correction changes only the remaining attribute-whitespace observation mismatch.

The current semantic authority is the combined [G9B.2 contract](phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md), G9B.2.1, and this G9B.2.2 correction. G9B.2.2 is not a new product capability, source, route, permission, capsule protocol, pairing model, React flow, schema, provider path, persistence model, history model, or browser-platform expansion. Historical G9B.2.1 delivery records remain accurate for their decision time; this correction supersedes only their then-current semantic-closure conclusion.

## Post-G9B.2.1 blocker

The production Python parser decides whether an attribute value is nonempty with default `str.strip()`. For canonical `rel`, it first applies that same edge stripping and then tokenizes only on exact ASCII whitespace. The G9B.2.1 TypeScript capture used ECMAScript `String.prototype.trim()` for both decisions. Those operations have different whitespace sets, so capture could still change the candidate multiset observed by Python and turn a fail-closed ambiguity into false success.

ECMAScript strips `U+FEFF ZERO WIDTH NO-BREAK SPACE`, while Python 3.12/3.13 `str.strip()` does not. A second canonical `href` or OG `content` containing only `U+FEFF` is therefore a nonempty Python candidate and must survive capture. Conversely, Python strips `U+001C` through `U+001F` and `U+0085`, while ECMAScript `trim()` does not. Those and the rest of Python's exact set must be treated as empty at attribute edges by capture.

## Exact Python strip authority

For the supported Python 3.12/3.13 runtimes, the complete default `str.strip()` whitespace set is:

- `U+0009`–`U+000D`;
- `U+001C`–`U+0020`;
- `U+0085`, `U+00A0`, and `U+1680`;
- `U+2000`–`U+200A`;
- `U+2028`, `U+2029`, and `U+202F`;
- `U+205F`; and
- `U+3000`.

`U+FEFF`, `U+180E`, and `U+200B` are explicit non-strip boundary points. Every strip code point is in the Basic Multilingual Plane; the injected implementation may therefore use a UTF-16 code-unit predicate and two-ended index scan without supplementary-plane handling. The shared fixture manifest owns the numeric code-point authority, and Python verifies it against the running supported interpreter's actual `character.strip() == ""` result.

## Production implementation boundary

The only approved production behavior change is inside the self-contained injected function in `webextension/src/capture/captureCurrentPage.ts`. A deterministic `isPythonStripWhitespace(codeUnit)` predicate and `stripPythonWhitespaceEdges(value)` scan replace the two ECMAScript-`trim()` decisions that affected marker/candidate emptiness and canonical-`rel` edges. The implementation does not use `trim`, `trimStart`, `trimEnd`, `\s`, Unicode property escapes, locale APIs, normalization, DOM text normalization, or browser-specific whitespace APIs.

No production Python parser, capsule validator, protocol, service, API, React, manifest, permission, dependency, lockfile, configuration, provider, report, schema, persistence, or history path changes.

## Canonical semantics

Attribute emptiness is exactly `value is not null` and the Python-compatible edge-stripped value is nonempty. A qualifying candidate retains and serializes the exact original `href`; it is never trimmed, normalized, replaced, deduplicated, selected, discarded by identity, or reordered.

Canonical marker recognition keeps the production Python order: Python-compatible edge strip of the complete `rel` value, split only on exact ASCII whitespace `tab`, `newline`, `form feed`, `carriage return`, or `space`, ignore empty tokens, ASCII-case-fold each token, and match the complete token `canonical`. Python-only Unicode whitespace inside the stripped value is not an internal token separator. `U+FEFF + "canonical" + U+FEFF` is not recognized.

## OG semantics

`name` and `property` use Python-compatible stripping only to decide whether the marker attribute is nonempty. Marker comparison then ASCII-case-folds the complete original attribute value; the value is not edge-stripped before comparison and is never tokenized. Therefore `og:url` surrounded by `U+001C`, `U+0085`, or `U+FEFF` does not match. If either complete marker matches, one element contributes at most one candidate even when both markers match. `content` uses only Python-compatible emptiness, and an accepted value retains its exact original code points.

## Shared Unicode-hostile fixture authority

`webextension/test-fixtures/parser-parity/manifest.json` remains the single TypeScript/Python case authority. Existing file-backed marker-variant, ordinary-empty, duplicate-canonical, duplicate-OG, foreign-identity, and ignored-subtree cases remain intact. Auditable JSON escapes and numeric code points add:

- a valid canonical plus a second exact `U+FEFF` canonical candidate, rejected as `source_structure_changed` from both raw source and capsule;
- a valid OG candidate plus a second exact `U+FEFF` OG candidate, rejected the same way;
- exact `U+001C` canonical and `U+0085` OG empty candidates, omitted while the lawful projection succeeds;
- canonical `rel` with `U+001C` and `U+0085` edges, recognized without changing its exact `href`;
- a `U+FEFF`-wrapped canonical marker, not recognized;
- internal `U+0085` in canonical `rel`, not treated as an ASCII token separator;
- Python-only-whitespace- and `U+FEFF`-wrapped OG markers, not recognized under complete-value comparison; and
- the full 29-code-point Python strip set plus `U+FEFF`, `U+180E`, and `U+200B` non-strip boundaries.

TypeScript constructs each shared source DOM, calls the real `captureCurrentSteamPage()`, compares the exact capsule, and verifies candidate order, multiplicity, exact values, stable before/after URL, and scalar/UTF-8 ceilings. A production-capture test exercises every manifest-declared code point without exporting the helper. Python sends the same manifest-owned raw source to `project_steam_store_html`, validates the exact capsule with `validate_steam_store_browser_capsule`, and sends that capsule to the same parser. Successful projections compare complete canonical content, validated material, Source Record excerpt, and unstructured segments; rejected source and capsule outcomes compare the exact category and publish no partial material.

## Preserved runtime, privacy, and retention boundaries

The local API remains exactly eighteen method/path operations. Direct G9B remains seventeenth, and `POST /api/research-reports/igdb-steam-store-profile/user-page` remains the sole eighteenth operation with unchanged strict begin/submit/cancel JSON shapes. The five-minute eligibility grant, ten-minute single-use pairing, token digest, nonce, replay/tombstone lifecycle, extension-to-paired-React-tab transfer, explicit active-tab action, and no direct extension-to-backend call remain unchanged.

The production package remains Manifest V3 `GMI Steam Page Handoff` version `0.1.0`, with only `activeTab`, `scripting`, and optional `http://127.0.0.1:5173/*`. It gains no Steam host, `tabs`, `<all_urls>`, Cookie, history, storage, webRequest, DNR, nativeMessaging, download, clipboard, content-script, externally-connectable, remote-code, or broad-CSP authority.

The report path remains IGDB-first/Steam-second, at most 18 drafts, exactly one extraction and one primary selection, two provider calls on success, `store=False`, no retry, fallback, repair, partial publication, Project Record, report history, source snapshot, raw capsule retention, or public-schema change. Public `3c.3`, `automatic_research_report_v1`, `general_game_report_v1`, deterministic evidence relationships, G2 fixture bytes, G4 compatibility, and ordinary direct-G9B behavior remain unchanged.

Capture remains explicit, top-frame-only, request-scoped, and limited to the current allowlisted capsule. It reads no Cookie, request header, account, payment, history, storage, clipboard, screenshot, other tab, or full document; performs no fetch, redirect follow, challenge interaction, DOB/form automation, background monitoring, retry, logging, persistence, or raw-capsule export.

## Verification and real-browser acceptance

Closure requires focused TypeScript/Python parity over the complete strip authority and all hostile cases; current capsule/handoff, G2, G4, direct-G9B, schema, provider-budget, retention, and exact eighteen-operation compatibility; Ruff format/lint; strict mypy; clean and hostile full pytest; fixture-default CLI; complete WebExtension typecheck/default-parallel Vitest/production and acceptance builds; frontend typecheck/default-parallel Vitest/build; static encoding, permission, privacy, dependency, and protected-path checks; and clean temp/process state. All automated work is synthetic, fake, and offline.

Because the production capture bundle changes, the exact material tree must be loaded independently in real desktop Chrome and Microsoft Edge. Each browser must inspect the production package permission ceiling, prove popup-open-no-capture and safe unrelated-page failure, and run both a Python-only-whitespace accepted flow and a `U+FEFF` duplicate-candidate `source_structure_changed` rejection through the offline harness, production capsule validator, and production Python parser. Each run requires its own fresh backend state and pairing, local-only traffic, clean console, no hostile or `OFFLINE_*` leakage, two fake report-provider calls only on accepted success, and zero provider calls after parser rejection. Existing responsive and real-Chrome-200% evidence may be reused only after exact identity proof for frontend, CSS, package/lock/config, API client, request/response contracts, marker/message shapes, and visible UI; such reuse is not a new pass.

No live Steam, Twitch, IGDB, OpenAI, Wikidata, provider dashboard, provider challenge, account/session state, credential, or external network event is permitted.

## Closure criterion and remaining non-capabilities

G9B.2 semantic closure is accepted only after G9B.2.1 candidate/ignored-subtree correction and this G9B.2.2 Python-exact attribute-whitespace parity correction both hold on the delivered tree. Closure requires exact Python-compatible attribute emptiness and canonical edge stripping, ASCII-only internal canonical tokenization, unchanged OG complete-value comparison, visible `U+FEFF` candidates, omitted Python-only-whitespace candidates, preserved candidate values/order/multiplicity, raw-source/capsule parity, unchanged Python parser and capsule validator, unchanged permissions and eighteen-operation inventory, complete offline verification, independent Chrome and Edge acceptance, local-only network evidence, and successful direct fast-forward delivery with two `main` pushes and final authority reconciliation.

This correction adds no live-provider permission or acceptance, provider-wide Steam support, manual HTML fallback, Firefox or Safari package, extension-store distribution, deployment, authentication, multi-user behavior, generic browser connector, broader source coverage, accepted-evidence expansion, report persistence/history, or report refinement. Each remains separately gated.
