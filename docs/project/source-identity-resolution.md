# Source identity URL compatibility and conflict guidance

Role: implementation and bounded verification evidence for approved item23.
Observed: 2026-10-02. Starting pushed authority:
7200d81447dd9e6e469045e45172cdbb6297bc0a. Delivery and deployed acceptance receipts
belong to the rolling handoff and this slice's ledger entry.

## Diagnosis and scope

The author's God of War (2018) selection failed with diagnostic
1c7146c1-0423-4628-97a9-bd3e5f02a32f. Its filtered Render log reported
trial_preparation_stop, phase scope, reason identity_conflict at
2026-10-02T05:10:38.545706Z; no generation or save followed. The visible match
linked Wikidata Q18345138 and IGDB19560, but its IGDB candidate had no strict URL.
One authorized account A reproduction failed with
fe32d6d3-be9d-4b8c-8ef1-bff58e832a02; account A retained3/5 reports.

The official [IGDB game page](https://www.igdb.com/games/god-of-war--1) has a
legitimate repeated-hyphen slug. Discovery's single-hyphen grammar discarded
that URL, while preparation required it. The existing source-profile URL
validator already permitted repeated internal hyphens. Unknown IGDB taxonomy
remains unknown; this repair does not relabel MainGame as base_game.

The author also requested an audit for other valid URLs being excluded. This
covered supported game-identity/provenance URL paths in IGDB, Wikidata, Steam,
OpenCritic and IsThereAnyDeal, their browser guards, and edition/base references.
It is not an exhaustive claim about every public URL, redirect or provider asset.

## Narrow compatibility amendment

IGDB discovery, both identity projections, edition/base references and their
browser guards now share the existing profile-compatible lower-ASCII grammar:
one to200 characters, alphanumeric first/last, internal hyphens may repeat.
Original URL, numeric ID and title remain intact. Query, fragment, extra path,
encoded separators, wrong host and overlong slug remain invalid. Existing
optional trailing-slash behavior in profile/edition links remains.

The audit additionally found OpenCritic detail projection and browser validation
rejected a terminal slash. Both now admit exactly one optional terminal slash
on /game/ID and /game/ID/slug, retaining the original URL and exact expected ID.
Extra path segments, repeated trailing slashes, wrong IDs/hosts, query/fragment
and encoded separators remain rejected. No URL fetch or redirect following is
introduced by these validators.

This supersedes only those overly narrow IGDB/OpenCritic path checks. Schema
r6pv0035/SC6, source families, permissions, bytes/count/time budgets, database,
credentials, source-local identity proofs and evidence requirements are unchanged.
No migration, model-based identity matching or title-only join is introduced.

## Other URL forms and intentional boundaries

- Steam manual input accepts bare app routes, a cosmetic title, an optional final
  slash and language/tracking query parameters, extracting the exact AppID.
  Canonical source projections preserve admitted app routes.
- The extension's final page-capture URL intentionally retains its stricter
  query/fragment-free HTTPS exact-host/AppID and active-page equality contract.
  Manual link acceptance does not establish capture eligibility. This audit
  does not claim that a language-query Steam page can be captured unchanged.
- Wikidata canonical links are derived from exact QIDs, not translated names.
- IsThereAnyDeal native references admit the existing www/non-www game/info
  routes and optional slash; UUID identity remains separate from the cosmetic slug.
- General HTTP, arbitrary host aliases, malformed paths and redirects are not
  automatically trusted merely because they can open in a browser.

## Unavailable-result guidance

Unresolved conflicts now explain that the result cannot be selected and direct
the user to another verified game result. Non-game records and unverified game
identities receive distinct explanations. English, Simplified and Traditional
Chinese are supported, including old server explanations rendered by the new UI.
Raw records and source links remain inspectable. No inactive Resolve action,
source-exclusion bypass or automatic merge is introduced.

## Local verification and retained failures

Exact worktree Setup, sibling dependencies and editable Python authority passed.
Ruff format/lint and focused strict mypy passed for changed Python owners.
Five identity/policy/edition test files passed; four frontend identity/edition/
presentation files passed72 cases. The expanded source URL audit and its source
owners passed141 backend cases and56 frontend cases. TypeScript checking passed.
Cases cover valid repeated-hyphen links across search/selection/preparation,
edition references and report guards, plus wrong identity/path rejection.

The loopback-only synthetic fixture imported the actual workspace, styles and
language provider.320/390/640 CSS-pixel checks passed with no horizontal overflow;
keyboard Enter expanded source details and Tab reached source links. Blocked
results had no selection action. The390px Traditional result screenshot was
native PNG, decoded/validated and visually reviewed:
identity-conflict-390.png,390x1100,
SHA256 fcce65b728d50ca0eafef199a7ef5277dd6b8af29b93bb8ea0cb8d42f9b91507.
It is held in the author's external task temp directory, not committed.
Viewport overrides were reset and the fixture server stopped.

Initial literal-edit guards rejected prospective spans before writing; bounded
spans resolved them. New-test formatting checks required literal wrapping fixes.
The external fixture first had Windows module-path/plugin-path errors and an
invalid synthetic reason code, then lacked its root style wrapper; these were
fixture-only corrections. HMR emitted a duplicate createRoot warning after the
wrapper edit, retained as a fixture limitation. The early unstyled screenshot is
not accepted evidence. No product assertion was weakened or retried to obtain a pass.

Full backend/Linux-win32 typing/frontend/extension/CLI/build gates are owned by
actual material CI, not repeated locally. Real200%, native Save As/download,
new report generation and live OpenCritic collection were not run for this
bounded compatibility/copy change. Live God of War selection after deployment
remains a separate acceptance step; synthetic cases do not establish that result.

Documentation review: contributor and current entry files, README, architecture,
positioning, walkthrough and source contracts retain their existing source/privacy
boundaries. The legacy docs/sample_report.md path is absent; current docs index
owns its replacement navigation. Only this primary record, backlog/index navigation
and the handoff/ledger delivery snapshot need updates. Historical failed and omitted
gates remain unchanged.
