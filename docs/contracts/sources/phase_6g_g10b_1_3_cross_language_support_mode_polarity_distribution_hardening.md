# Phase 6G-G10B.1.3 — Cross-Language Support-Mode Polarity Distribution Hardening

## Classification and authority

Phase 6G-G10B.1.3 is an explicitly approved `backend-only bounded runtime
correction / G10B cross-language support-mode polarity-distribution alignment /
extractor guidance hardening / deterministic trust-contract regression closure /
synthetic-offline verification / zero new user story / no schema or API change`.

The resolved implementation baseline is GitHub pushed `main` commit
`7198532759e5c2d5875af94bd13388b582e1908c`, titled
`docs: record Phase 6G-G10B.1.2 push status`, with tree
`1ee0a058be680e812c2662bd3c0bf281b36fb0a1` and sole parent
`763acf0645c1417a62016680480a6c2627d07ff3`. GitHub connector, native fetch,
local `main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` resolved to
that same authority before the local-only
`codex/phase-6g-g10b-1-3-support-mode-polarity-hardening` branch was created.
The primary and feature worktrees were clean, no unmerged path existed, and no
local or remote target branch or corresponding pull request existed.

This correction is read after the shipped G10B runtime, G10B.1 population-
wording policy, G10B.1.1 actor-subject framing, and G10B.1.2 cross-language
reference-count distribution contracts. It changes none of those authorities.
G10B.1.3 aligns only provider guidance with the already implemented support-mode
polarity rule.

## Sanitized defect and existing validator authority

A schema-valid synthetic cross-language contested fact cited four distinct
bounded review items: two English positive items, one Simplified-Chinese positive
item, and one Simplified-Chinese negative item. It met the 4–8 total-reference
bound, the two-references-per-language rule, both-pair availability, and the
four-distinct-normalized-hash rule. Deterministic Python rejected it with
`Contested support requires both polarities in each language.` because English
had no negative support.

The exact baseline validator already iterated over every represented language,
derived that language's polarity set, and required it to equal
`{positive, negative}` for `support_mode=contested`. That validator remains
byte-identical in this correction. The defect was provider-guidance alignment,
not validator behavior, and no duplicate or replacement validator was created.

Global mixed polarity is not lawful cross-language contested support. English
positive-only plus Simplified-Chinese negative-only is globally mixed, but each
language is locally unmixed and the fact is rejected. The same rejection applies
when only English or only Simplified Chinese lacks one polarity.

## Canonical support-mode semantics

For language-specific facts, the existing semantics remain exact:

- `positive`: every cited locator is positive;
- `negative`: every cited locator is negative;
- `contested`: that one represented language cites at least one positive and at
  least one negative locator.

For cross-language facts, the existing G10B.1.2 count rule remains additive:
English contributes at least two references and Simplified Chinese contributes
at least two references. Support mode then applies independently to both
languages:

- `positive`: English and Simplified Chinese each cite only positive locators;
- `negative`: English and Simplified Chinese each cite only negative locators;
- `contested`: English independently cites positive and negative, and Simplified
  Chinese independently cites positive and negative.

The 4–8 unique-reference total, four distinct normalized review hashes, both
atomic language pairs, sample thresholds, exact prefixes, G10B.1 population
wording, G10B.1.1 subject framing, PII/NFKC, overlap, owner, locator, and budget
checks remain additive.

## Provider input and prompt v5

The G10B provider input retains `minimum_references_per_language` as
`english: 2` and `schinese: 2`. Its existing `support_mode_rules` now includes a
cross-language object with explicit positive, negative, and contested prose plus
a deterministic per-language polarity matrix. Both `english` and `schinese`
serialize `positive: [positive]`, `negative: [negative]`, and
`contested: [positive, negative]` from one typed immutable provider-policy tuple.
This is model input metadata only; it adds no Structured Outputs or public field.

Only the G10B extractor advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v5` and loads
`fact_extractor_selected_profile_player_feedback_v5.txt`. Prompt v5 preserves
every v4 rule and adds explicit invalid and lawful synthetic cross-language
positive, negative, and contested distributions. It instructs the model to choose
`support_mode` only after selecting lawful references, never treat global mixed
polarity as per-language contested support, and return an empty cross-language
slot when the required distribution cannot be supported.

The v1–v4 prompt bytes remain immutable. Their SHA-256 values are:

- v1: `e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`;
- v2: `1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`;
- v3: `536629eab319cfa46c3217dd175189c4b8d7d4cccd099ac5e61b8f5b882fa811`;
- v4: `3a4d824450029188ce84bcc4c73812357770a0a44319408313d6085d728386ae`;
- v5: `6f7426ee4fc2db9ab0e9c03b5328ffac5909d36ac115c549d7514c3f0af369c8`.

## Synthetic regression matrix

The regression suite uses synthetic fixtures only:

| Mode | English references | Simplified-Chinese references | Result |
| --- | --- | --- | --- |
| contested | positive ×2 | positive ×1 + negative ×1 | reject: English lacks negative |
| contested | positive ×1 + negative ×1 | negative ×2 | reject: Simplified Chinese lacks positive |
| contested | positive ×2 | negative ×2 | reject: global mix is locally unmixed |
| contested | positive ×1 + negative ×1 | positive ×1 + negative ×1 | accept |
| positive | positive ×2 | positive ×2 | accept |
| positive | positive ×2 | positive ×1 + negative ×1 | reject |
| negative | negative ×2 | negative ×2 | accept |
| negative | negative ×2 | positive ×1 + negative ×1 | reject |

Provider-level fake Structured Outputs tests prove each invalid contested shape
parses once, is rejected by deterministic trust validation, consumes the sole
fake output, uses `store=False`, and never reaches selection. The lawful
contested path reaches exactly one extraction plus one selector call. API
regression proves the invalid shape returns only the existing safe
`provider_execution` envelope with zero trusted IDs, selector calls, or
publication and no validator detail leakage.

## Compatibility, language, privacy, and subprocess hygiene

The runtime remains exactly twenty FastAPI method/path operations. The direct and
user-page G10B paths, request/response models, operation discriminants, coverage,
Source Records, section IDs/statuses, public schemas, generic/G4/G9B/G10B private
schemas, fact slots, budgets, selector, model, Responses API, and `store=False`
contract are unchanged. There is no retry, repair, fallback, second extractor,
or third model call.

Source language remains English plus Simplified Chinese. Model-authored facts,
the final automatic report, and React remain English. This phase adds no
translation, i18n, language selector, or localized report.

All repository evidence is sanitized and synthetic. No real review text, reviewer
identity, raw Steam payload, raw provider input/output, response ID, credential,
dashboard, account, browser state, or `.env` content is accessed or retained.
Every provider-sensitive pytest/CLI child is explicitly isolated; fixture CLI
forces both providers to `mock` and removes named provider, model, IGDB, and
storage variables without reading or printing their values.

## Exact non-goals

This correction changes no Steam Reviews transport, request order, language code,
pair atomicity, sampling, eligibility, dedupe, projection quota, Source Record,
coverage, `FactDraft`, `SourceReference`, Structured Outputs schema, fact slot,
section budget, primary selector, API operation, frontend, WebExtension,
execution-state UX, report selector, translation, model, persistence, history,
Project Record, refinement, deployment, authentication, multi-user behavior,
live-provider acceptance, tag, or GitHub Release.

## Verification and delivery record

Acceptance passed Ruff format over 252 files and lint, strict mypy over 161 source
files, 154 focused trust/provider/API tests, six exact schema/API/prompt static
tests, and clean plus seven-variable-hostile full pytest at 1,524 passed each. The
scrubbed fixture CLI produced six sources, twelve sections, sixteen claims, four
top findings, sixteen audit rows, zero provider calls, final LF, and no history or
Project Record. A zero-network PEP 427 source-package probe contained 112 unique
entries and all fifteen prompt resources; v1-v5 each appeared exactly once.

The unchanged frontend passed typecheck, a zero-overlap 42-file / 746-test Vitest
run, and a 607-module production build. The unchanged WebExtension passed
worktree-local offline dependency hydration, typecheck, a zero-overlap 12-file /
64-test Vitest run, and its 13-module production and 15-module acceptance builds.
Exact API/schema/hash/static, `store=False`, no-third-call, protected-tree,
diff/encoding/privacy, and external-temporary-root cleanup gates also passed.

Real Chrome, Edge, 320/390/640 responsive acceptance, Chrome 200%, native Save As,
live Steam, live IGDB, intentional live OpenAI acceptance, and the real manually
observed game gate are omitted—not passed because this backend-only correction
changes no frontend, browser, source-adapter, or public-response contract.

The approved delivery path is one local-only feature-branch material commit,
fast-forward-only merge into clean `main`, first push and complete read-back,
then a compact status correction limited to `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`, a second push, and final connector/native/
direct reconciliation. No remote feature branch, pull request, tag, or Release
is created.
