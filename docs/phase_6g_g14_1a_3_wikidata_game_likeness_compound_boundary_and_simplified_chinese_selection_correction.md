# Phase 6G-G14.1A.3 — Wikidata Game-Likeness Compound-Boundary and Simplified-Chinese Selection Correction

## Classification and starting authority

This approved slice is a backend-only bounded runtime correction. It starts from
GitHub pushed `main` commit `ccf808f1d701d6b682cf107a30d0418f10859767`
(`docs: record native evidence governance status`), tree
`fb21b76b5e2282d02812574470c415e5c0d8d360`, with sole parent
`7be44df8317e05ce2401104a9724038997016d8d`.

The slice changes only deterministic Wikidata identity-presentation
classification, its owning backend tests, and this subject record. It adds no
primary user story, provider request, transport, operation, capability, public
field, schema, report family, source, prompt, model call, persistence, history,
frontend production behavior, WebExtension behavior, or live-provider authority.
The production inventory remains exactly 30 FastAPI method/path operations and
30 health capabilities.

## Product defect and bounded correction

The existing high-precision English policy treats the standalone words `person`
and `human` as likely non-game signals. Its generic word-boundary expression also
matches those tokens inside hyphenated gameplay compounds such as `first-person`,
`third-person`, and `non-human`. A description that also contains `video game`
therefore becomes mixed and incorrectly remains non-selectable.

The existing policy also applies only English phrases. An exact `zh-Hans`
aggregate request can therefore receive a clear Simplified-Chinese game
description while the corresponding Wikidata-only identity remains `uncertain`
and non-selectable.

The correction is intentionally narrow:

- existing English positive and negative phrase lists remain present;
- exact `first person`, `first-person`, `third person`, and `third-person`
  gameplay phrases are removed only from the non-game phrase scan;
- `person` and `human` use a compound-safe boundary that does not match through a
  hyphen;
- exact `zh-Hans` additionally recognizes only `电子游戏`, `视频游戏`,
  `计算机游戏`, and `电脑游戏` as high-precision game phrases;
- exact `zh-Hans` additionally recognizes only `电影`, `小说`, `歌曲`,
  `音乐专辑`, `电视剧`, `电视电影`, `电视节目`, and `虚构人物` as
  high-precision non-game phrases;
- English phrase detection remains active for every requested language, including
  `zh-Hans`;
- positive-only remains `likely_game`, negative-only remains `likely_non_game`,
  mixed or unmatched material remains `uncertain`.

The policy does not add the generic Chinese word `游戏`, does not transliterate,
does not use fuzzy matching, and does not make all `uncertain` records selectable.

## Request-language ownership

`GameIdentityMatchResolveRequest.language` remains the canonical aggregate-owned
requested language. `_project_wikidata_records` passes that exact value to the
private classifier. The classifier defaults to the historical English-only policy
for direct internal callers that omit the keyword, while exact `zh-Hans` enables
the additional checked-in phrase sets.

No requested language is inferred from description text, browser locale,
nationality, residence, market, or Steam review language. The existing public
reason codes remain unchanged:

```text
wikidata_description_missing
wikidata_high_precision_game_phrase
wikidata_high_precision_non_game_phrase
wikidata_description_not_classifiable
```

## Verification contract

Owning offline tests must cover at least:

- `first-person` and `third-person` descriptions with an explicit game phrase;
- space-separated `first person` and `third person` gameplay wording;
- a hyphenated `non-human` compound with an explicit game phrase;
- standalone `person` and `human` remaining non-game signals;
- mixed film/game and fictional-person/game descriptions remaining `uncertain`;
- Simplified-Chinese positive-only, negative-only, mixed, and generic-unmatched
  descriptions;
- a `zh-Hans` Wikidata-only service result becoming selectable;
- the no-store FastAPI envelope retaining the existing public shape and reason
  codes;
- exact 30-operation and 30-capability inventory.

Mandatory delivery verification is Ruff format/lint, strict mypy over `src` and
`tests`, owning unit and API tests, clean full pytest, seven-variable-hostile full
pytest with exact Process restoration, and exact inventory/schema/static checks.
Unchanged frontend typecheck, canonical default-parallel full Vitest, production
build, and unchanged WebExtension gates remain regression gates when the current
environment is healthy. Browser, real-Chrome 200%, screenshot, native-download,
and live-provider gates are omitted—not passed because no frontend/browser method
or provider request changes.

## Privacy, evidence, and non-goals

Tests use synthetic descriptions and injected fake services only. The slice reads
no `.env`, credential, provider dashboard, raw provider response, raw report,
Source ID, locator, model input/output, Cookie, session, account, or payment state.
It performs zero live Wikidata, IGDB/Twitch, Steam, OpenAI, or other provider
requests.

This phase does not diagnose or correct the separate Resident Evil 4 IGDB invalid-
response observation, change IGDB request/projection behavior, begin G14.1B, rerun
G14.1A product evidence, add a source family, widen report content, translate the
UI or generated report, change history/regeneration, implement Stage B, or perform
v1.0 Release work.

## Delivery path

The approved delivery path is direct fast-forward through one isolated local-only
feature branch:

```text
resolved pushed main
→ bounded backend implementation and offline verification
→ material commit
→ fresh moved-main check
→ fast-forward local main
→ push main
→ native/direct/GitHub read-back
→ compact PROJECT_HANDOFF.md and milestone-history status correction
→ second push and final reconciliation
```

No pull request, remote feature branch, merge commit, force push, tag, GitHub
Release, asset, or repository-metadata action is part of this slice. Delivery is
authorized, but no executable tag or Release contract is present.
