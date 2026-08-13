# Phase 6G-G11C.2 — Combined-Report Outer Markdown Hostile-Text Escaping Hardening

## Classification and starting authority

This is an approved backend-only runtime/export-safety hardening slice with one
test-backed hostile-text regression and narrow current-authority alignment. Its
exact starting GitHub pushed `main` is
`3b3ffce3a4f2c93ce7639c94472a2c552637c968`, titled
`docs: record Maintenance.2 push status`, with tree
`184909c92e35fc330bde3a6579cbfbb20d3c0000` and sole parent
`96c04acdb7cbebe430374dc1864f9d2bae39de72`.

Fresh native Git, direct-remote, and GitHub reads agreed on that authority before
implementation. Delivery uses one local-only feature branch and the direct
fast-forward path. No pull request, remote feature branch, merge commit, tag, or
GitHub Release is part of this slice.

## Defect and final owner

The G11C API/export module builds a G11C-owned outer Markdown prefix around the
already completed automatic report. The prior table helper replaced only pipes
and physical line breaks, while conflict values and locators used one fixed pair
of single backticks. Valid bounded user-, provider-, and source-derived text could
therefore create apparent table columns, links, images, emphasis, raw HTML,
autolinks, or prematurely closed code spans. JSON remained valid, but downloaded
Markdown could be structurally misleading.

The repair is owned only by the final G11C API projection and outer-render
boundary:

```text
G11C typed result
→ unchanged public JSON projection
→ context-specific G11C outer Markdown escaping
→ unchanged inner automatic-report Markdown
```

Source adapters, Pydantic validation, comparison, fact projection, synthesis,
the shared report core, and frontend rendering do not own this presentation
escaping and remain unchanged.

## Context-specific escaping contract

Dynamic text intended for one physical Markdown line first receives only
deterministic CRLF, CR, and LF-to-space normalization. It is not truncated,
case-folded, compatibility-normalized, deduplicated, or otherwise semantically
rewritten.

Dynamic table cells then encode Markdown control characters as literal character
references after single-line normalization. The mapping covers original
ampersands, backslashes, pipes, backticks, emphasis markers, brackets,
parentheses, image markers, angle brackets, and strikethrough markers. The
character-by-character mapping cannot double-escape references introduced by the
same helper. Ordinary safe prose remains readable.

Dynamic inline literals use complete code spans. The renderer determines the
longest consecutive backtick run in the normalized content, chooses a fence one
backtick longer, and adds interior padding when content begins or ends with a
backtick or space. Every canonical value is rendered as its own independently
balanced span before completed spans are joined with static punctuation; the
locator receives a separate span. Values without a backtick or edge ambiguity
retain the ordinary single-backtick representation.

The boundary covers every dynamic G11C outer value: requested-source provider,
status, source ID, error code, and explanation; conflict field, group ID, status,
provider, canonical values, and locator; and selected match ID, selected title,
classification, aggregation revision, selection revision, and fresh cross-source
relation.

## JSON-original and inner-report invariants

Escaping never writes back into `selection_binding`, `source_coverage`,
`conflict_groups`, facts, claims, Source Records, the nested report JSON export,
or any other public JSON field. Public JSON retains each validated original value
exactly, including hostile punctuation and physical line breaks permitted by the
owning model.

`report_result.report.rendered_markdown` remains conceptually the authoritative
inner automatic-report Markdown; in the current model this is the exact
`report_result.markdown`/nested report `markdown` value already validated for
identity. The outer renderer applies its established `.strip()` boundary and
appends that resulting inner text byte-for-byte without escaping or rewriting it.
The combined rendered Markdown contains no carriage return from outer dynamic
text and ends with exactly one LF.

## Hostile regression and verification contract

One deterministic offline typed-result/API-projection regression covers pipes,
backslashes, one-, two-, three-, four-, and five-backtick runs, forged headings,
ordered and unordered lists, blockquotes, emphasis, links, images, raw HTML,
autolinks, ampersands, CRLF, lone CR, lone LF, an edge space, an edge backtick,
multiple conflict values, and a hostile locator. It proves all of the following:

- the baseline fails the intended outer-structure contract after JSON validation;
- public JSON retains hostile explanation, selected title, canonical values, and
  locator exactly;
- the repaired prefix contains only the intended headings, table, source rows,
  difference groups, observations, selection metadata, and separator;
- the chosen table entities and code-span fences are asserted exactly;
- no dynamic physical line creates a heading, row, list, quote, or fence;
- an ordinary safe value retains its one-backtick form;
- lawful one-source partial source-error text uses the same safe table boundary;
- the stripped inner report is appended exactly; and
- the completed Markdown has exactly one final LF.

Required verification is offline: Ruff format and lint, strict mypy over `src`
and `tests`, directly owning/focused Python tests, clean full pytest, the exact
hostile ambient-provider full pytest, static parity, unchanged frontend typecheck/
Vitest/build, and unchanged WebExtension typecheck/Vitest/build/build:test. Test
and type-check artifacts use one verified repository-external task-owned root
that is removed exactly after all gates.

Browser functional acceptance, real Chrome 200%, native Windows Save As,
screenshot refresh, and live-provider gates are omitted—not passed. No IGDB,
Twitch, Wikidata, Steam, OpenAI, or other live-provider request and no credential,
`.env`, dashboard, cookie, session, or private-artifact read is authorized.

## Unchanged contracts and explicit non-goals

The runtime remains exactly 23 FastAPI method/path operations and 22 health
capabilities. The existing combined operation, request/response fields and order,
one-MiB successful-envelope cap, `Cache-Control: no-store`,
`automatic_research_report_v1`, `general_game_report_v1`, analysis schema `3c.3`,
combined and lawful one-source-partial publication, three-group maximum, separate
IGDB/Wikidata Source Records, source order/deadlines, identity semantics, exact
two-call `store=False` model path, prompts, models, presets, budgets, and current-
response-only behavior are unchanged.

This slice does not create a repository-wide Markdown sanitizer; modify any other
report family or the inner generic renderer; reject source punctuation; add HTML
rendering or frontend sanitization; change sources, providers, queries,
transports, prompts, facts, claims, comparisons, schemas, API versions,
persistence, history, refinement, Steam attachment, true three-source reporting,
brand work, deployment, or Release preparation.
