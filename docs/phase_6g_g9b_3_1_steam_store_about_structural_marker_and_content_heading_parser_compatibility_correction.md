# Phase 6G-G9B.3.1 — Steam Store About Structural-Marker and Content-Heading Parser Compatibility Correction

Status: approved backend-only bounded runtime correction; delivery closure requires the verification and authority reconciliation below.

Classification: shared Steam Store Python parser / direct G9B and G9B.2 capsule semantic parity / false-negative compatibility closure / no new source / no new API operation / no permission or provider-call expansion / zero live-provider execution.

## Authority, baseline, and relationship

The exact approved baseline is GitHub pushed `main` commit `d0eaf273913147c44b48f2abe978e161e26e437f`, title `docs: record Phase 6G-G8A.2 push status`, tree `51d5066301b9e3db6460437930961cf2a59c4f61`, with sole parent `3239251fc4e9cc585bda9442bd83cb28f646a2f4`. G8A.2 remains closed.

Phase 6G-G9B.3 was conversation-only diagnostic evidence and created no standalone repository artifact or milestone. Its sole approved defect input was a sanitized one-page observation: all identity, language, title, short-description, and About-container stages passed; the About container had five descendant headings, one exact `About This Game` marker, four non-marker headings, and one empty non-marker heading; the production parser then reproduced only `source_structure_changed` with `The Steam Store About heading contract changed.` No response body, decoded HTML, Store copy, screenshot, body hash, DOM dump, provider log, or private path is retained here.

G9B.3.1 corrects the shared runtime parser semantics used by both direct G9B raw HTML and validated G9B.2 browser capsules. It is read together with the [G9B contract](phase_6g_g9b_explicit_steam_appid_binding_and_igdb_steam_store_two_source_report_contract.md), [G9B.2 handoff contract](phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md), [G9B.2.1 candidate and ignored-subtree correction](phase_6g_g9b_2_1_webextension_parser_candidate_parity_and_ignored_subtree_exclusion_correction.md), and [G9B.2.2 Python-exact attribute-whitespace correction](phase_6g_g9b_2_2_python_exact_attribute_whitespace_candidate_observation_parity_correction.md). Their historical delivery facts remain unchanged.

## Root cause

The baseline `html.parser.HTMLParser` implementation captured every descendant `h1`–`h6` inside the exact `#game_area_description` container, normalized each heading with NFC plus Unicode-whitespace collapse and edge stripping, and excluded every heading's text from the About body capture. It then required the total heading count and value count to equal one and the sole value to equal `About This Game`.

That implemented “the entire About container has one heading” instead of “the About structure has exactly one marker.” Merely changing the count comparison to `>= 1` would preserve a second defect by silently dropping lawful content-heading text, so it is not the delivered correction.

## Corrected heading contract

Only descendant `h1`–`h6` elements inside the exact `#game_area_description` container are candidates. Tag level carries no semantic rank or source role. Every candidate retains the existing inline normalization: Unicode NFC, all Unicode whitespace runs collapsed to one ASCII space, then edge strip. Marker comparison is exact, case-sensitive `About This Game`; case variants, punctuation variants, and synonyms do not match.

The contract succeeds only when:

- the About container remains unique and its projected body is nonempty;
- heading captures and their private DOM ordinals are complete and internally consistent;
- exactly one nonempty heading is the exact marker;
- that marker is the first nonempty heading in the container;
- every other nonempty heading occurs after the marker; and
- zero or more empty headings may occur before or after the marker without producing content or changing the first-nonempty decision.

Missing marker, duplicate marker, a nonempty content heading before the marker, nested/ambiguous heading structure, or capture/ordinal inconsistency continues to fail closed as exact `source_structure_changed` with the existing safe message `The Steam Store About heading contract changed.` No public category or parser detail is added.

## About projection

The structural marker is omitted by its heading-capture identity, not by final-text search or replacement. Every nonempty non-marker heading after it contributes its normalized inline text as an independent block line at its exact DOM position. Heading order and duplicate labels are preserved. No tag, prefix, colon, number, Markdown marker, role metadata, semantic deduplication, or rewriting is added. Empty headings contribute no line or placeholder.

Existing paragraph, `div`, list, and other block boundaries remain authoritative. Content-heading text is part of `about_text` and therefore remains subject to the existing deterministic `ABOUT_SCALARS`, `ABOUT_BYTES`, `COMBINED_SCALARS`, `COMBINED_BYTES`, `CANONICAL_SCALARS`, and `CANONICAL_BYTES` bounds. The existing longest-prefix-plus-ellipsis limitation event remains unchanged; a content heading is never silently skipped to fit a bound.

The `_IGNORED_TAGS` set is unchanged. Ignored descendants of a content heading cannot contribute to the heading value, About text, canonical content, validated material, Source Record excerpt, unstructured segments, model input, safe error, or log. Headings outside the About container do not affect its marker count or projection.

## Implementation and parity

The sole production behavior change is private to `src/game_market_intel/sources/steam_store_html.py`. A private heading record carries the capture's DOM ordinal and normalized value. Content text is inserted into the active About capture only when that exact heading capture finalizes and is nonempty and non-marker. A private validator then proves ordinal completeness, exact-one marker, and first-nonempty-marker order. There is no global string removal, public type, export, schema, protocol, API, service, dependency, or parser-stack change.

The shared parser-parity manifest adds one file-backed synthetic success case with mixed heading levels, two content headings, an empty heading, an ignored child sentinel, and ordinary body before and after headings. It also adds synthetic missing-marker, duplicate-marker, and pre-marker-content rejection cases. TypeScript calls the unchanged production `captureCurrentSteamPage()` and proves exact capsule bytes, retained heading tags/order/emptiness, ignored-child exclusion, unchanged URL, candidate, scalar, and byte behavior. Python sends each raw source and validated capsule through the same `project_steam_store_html()` authority and compares the complete projection, limitation events, canonical content, validated material, Source Record excerpt, and unstructured segments, or the exact rejection category.

Previously accepted single-marker fixtures remain byte-compatible. The checked-in G9B migration manifest is not changed. G9B.2.1 candidate order/multiplicity and ignored-subtree cases and G9B.2.2 Python `str.strip()`, OG complete-value, ASCII-tokenization, `U+FEFF`, and Python-only-whitespace cases remain intact.

## Direct and browser integration

Synthetic/fake direct G9B coverage exercises `SteamStoreProductPageService`, the corrected parser, validated-material construction, and the selected IGDB plus Steam report core. A multi-heading page publishes two ordered Source Records, preserves the content-heading About segment, derives the Steam digest/excerpt from that projection, calls extraction once and selection once, reports `provider_call_count=2`, stays within the unchanged 18-draft preset and one-megabyte envelope, and exposes no raw HTML. All three structural rejections stop before either model stage and publish no partial result.

Synthetic/fake G9B.2 coverage sends the accepted capsule through the existing strict grant, begin, and submit path, shared capsule validator and Python parser, raw-reference release, IGDB reacquisition, and two-call report core. Operation and `source_handoff` shapes, IGDB-first/Steam-second order, no backend fetch, and no raw retention remain exact. Rejected capsules consume the single-use pairing under the existing post-consumption failure lifecycle, call neither report provider, publish no partial result, reject replay, and require a new direct eligibility attempt.

## Preserved compatibility and acceptance boundary

The API remains exactly eighteen method/path operations: direct G9B is seventeenth and the G9B.2 user-page route is eighteenth. Public `3c.3`, `steam_store_product_page_v1`, `steam_store_browser_parser_capsule_v1`, `automatic_research_report_v1`, and `general_game_report_v1` shapes are unchanged. G2 fixtures, G4 behavior, deterministic IDs, citation validation, fixed sections/statuses, G4's 15-draft preset, G9B/G9B.2's 18-draft preset, exactly one extraction plus one primary selection, two-call maximum, `store=False`, zero retry/repair/fallback, current-response-only output, no automatic-report Project Record/history, and no raw HTML/capsule/source-snapshot retention remain unchanged.

Production WebExtension capture, manifest, version, permissions, package/lock files, capsule protocol, pairing lifecycle, API and service orchestration, React/frontend production, persistence, and privacy surfaces remain byte-identical. Real Chrome, Edge, responsive, download, native Save As, and real-Chrome-200% gates are therefore omitted—not passed for this slice. All automated verification is synthetic, fake, credential-free, and offline. No live Steam, Steam Reviews, IGDB, Twitch, OpenAI, Wikidata, provider dashboard, account challenge, credential, or `.env` access is permitted or accepted.

## Verification and delivery record

Automated verification passed 328 focused parser, source-service, raw/capsule, direct G9B, browser-handoff, API, migration, and compatibility tests; Ruff format over 234 files; Ruff lint; strict mypy over 150 sources; and clean plus seven-variable-hostile full pytest at 1,357 passed each. Fixture-default CLI list/run produced exact `automatic_research_report_v1` / `general_game_report_v1` output, zero provider calls, final LF, and no history or Project Record. Public schema hashes remained `15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and `664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`; the API inventory remained exactly eighteen operations.

The unchanged WebExtension passed typecheck, 12-file / 64-test Vitest, a 13-module production build, and a 15-module acceptance build. The unchanged frontend passed typecheck, 42-file / 742-test canonical Vitest, and a 607-module build. Exact 20-path scope, sole production-parser diff, protected blobs/trees, G9B migration manifest, public schemas, package/locks, production permissions, UTF-8 without BOM, LF/final LF, trailing whitespace, file mode, relative links, synthetic-fixture privacy, and `git diff --check` gates passed. The existing Starlette/httpx deprecation and frontend chunk-size warning remain non-failing dependency/build warnings.

Real Chrome/Edge, responsive, download, native Save As, and real Chrome `200%` gates were omitted—not passed because no browser/frontend production surface changed. Live-provider gates were omitted—not passed; no Steam, Steam Reviews, IGDB, Twitch, OpenAI, Wikidata, provider-dashboard, account/challenge, credential, or `.env` access occurred.

Material commit, tree, parent, exact scope, parser blob, parity-manifest blob and SHA-256, new fixture blobs, verification counts, and first-push facts are recorded by the compact post-push status correction. That correction also records the final pushed authority while intentionally not self-recording its own SHA in repository text.

## Remaining boundaries

The successful 007 manual smoke remains valid and separate. A later user-controlled Vampire Crawlers rerun may serve as a manual product smoke, but no live-provider acceptance or provider-wide Steam reliability or permission conclusion is part of G9B.3.1. Phase 6G-G10A.1 remains paused. Phase 6G-G10B remains unapproved and unimplemented. No live smoke, player-feedback source, new operation, schema migration, capsule version, browser permission, UI, history, refinement, persistence, deployment, authentication, multi-user behavior, tag, or Release is authorized here.
