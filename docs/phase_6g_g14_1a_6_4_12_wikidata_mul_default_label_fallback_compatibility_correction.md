# Phase 6G-G14.1A.6.4.12 — Wikidata `mul` Default-Label Fallback Compatibility Correction

## 1. Status and scope

This explicitly user-approved backend runtime correction starts from clean
pushed `main` `052dfebf33ecce682473fee6ce0631cd6f895a9d`, tree
`59c6ddfd5f31d286022595554a95a58f519489f7`, sole parent
`7b1509a0e561a9661e1b927699f12e7394ab70c1`. Local `main`, tracking,
fresh-fetch, and native direct-remote authority agreed at that commit before the
feature branch was created.

The slice corrects only strict Wikidata label projection when `wbgetentities`
returns a default label with actual language `mul` under a requested-language
map key. It changes no request, call budget, endpoint, retry, provider, public
schema, operation, health capability, matching rule, report contract,
persistence, frontend, or WebExtension behavior.

## 2. Diagnostic basis

The separately approved repository-write-free
G14.1A.6.4.11 one-search live diagnostic completed exactly six bounded
provider/token-lifecycle calls without retry. It isolated one otherwise safe
Wikidata match-enrichment entity to the `labels` stage. Temporary minimum
non-redaction established only the compatibility-relevant shape:

```text
labels map key: en
term members: for-language, language, value
language: mul
for-language: en
safe bounded text: accepted
selection: rejected before this correction
```

The protocol SHA-256 is
`0e9cfc9223129525f78e1b59ff969cc18e67fd3c5a7d445ea6ca865dce152c88`;
the execution-manifest SHA-256 is
`f14c6e43d4ed3792150cdd95aa3b67920ffb23282967749e05518c61c6ebfdff`.
No raw response, provider-returned label or claim value, credential, token,
provider URL, exception text, or machine-specific path enters the repository;
offline regressions use synthetic fixture values.

## 3. Upstream compatibility boundary

Wikidata documents `mul` as the API language code for default label and alias
values and states that default values are used where a language-specific value
is absent. MediaWiki documents that `wbgetentities` language fallback may return
an actual-language value under the requested map key and identifies that binding
with `for-language`.

Primary references:

- [Wikidata default values for labels and aliases](https://www.wikidata.org/wiki/Wikidata:MUL)
- [MediaWiki API: Presenting Wikidata knowledge](https://www.mediawiki.org/wiki/API:Presenting_Wikidata_knowledge)

This slice does not infer that any syntactically valid language is an authorized
fallback. It recognizes only the exact `mul` default-label case described below.

## 4. Runtime correction

The shared strict term projector retains its existing two-language-map bound,
closed member allowlist, language-code validation, scalar/UTF-8 bounds, HTML
rejection, and safe-text validation. It now has an explicit label-only mode.

In that mode, an actual `language=mul` term is lawful only when all of the
following hold:

1. the caller is one of the two existing labels-only projection paths;
2. `for-language` exists and is a valid language code;
3. normalized `for-language` exactly equals the normalized containing map key;
4. the value passes every existing bounded safe-text rule.

The selected-game/exact-QID profile projector and its aggregate match-enrichment
reuse, plus the existing linked-item labels-only projector, opt into that mode.
Requested-language selection remains first, followed by the existing English
fallback. A lawfully bound `mul` value may fill either selected label slot and
retains `mul` as its actual language.

Missing or mismatched `for-language` still fails closed. An arbitrary actual
language under a requested key remains unselectable. Unknown members, invalid
language strings, unsafe text, extra map entries, and malformed values retain
their existing rejection behavior.

Descriptions do not opt in and reject `mul`, including an otherwise exact
`for-language` binding. Alias projection remains unchanged and does not accept
fallback metadata. This slice does not add `mul` to the provider request, broaden
the response shape, or reinterpret descriptions or aliases.

## 5. Product and privacy effect

The correction allows already-requested, already-bounded Wikidata entities with
lawful default labels to reach their existing claim projection. Existing P31,
P577, and P5794 projections may therefore supply the same entity class, first
release year, and exact IGDB relation already consumed by the unchanged
provider-neutral matcher. Any resulting possible or strong relation is produced
only by those existing deterministic matching rules.

No fallback metadata becomes a public field, warning, log, report value, history
record, or persistence object. Raw provider material remains volatile. The
current inventory stays exactly 30 FastAPI method/path operations and 30 health
capabilities.

## 6. Offline regression contract

Owning synthetic coverage proves:

- the exact observed `en -> {language: mul, for-language: en}` label shape
  produces a safe title and retains claim enrichment;
- match enrichment retains its year, video-game classification, and exact IGDB
  identifier under that label shape;
- linked-item labels apply the same exact binding rule;
- missing and mismatched `for-language` fail closed;
- an arbitrary non-requested, non-English actual language remains rejected;
- descriptions do not gain `mul` fallback behavior; and
- existing source-language, unsafe-text, unknown-member, projection-stage,
  aggregate, and API regressions remain green.

All implementation verification is offline under the repository's existing
credential and outbound-network isolation. The separately approved live
acceptance occurs only after final pushed-main reconciliation and is not a test
input or prerequisite for the implementation.

## 7. Verification and live-gate boundary

Required material verification consists of repository-wide Ruff format and
lint, strict mypy over `src tests`, focused source/identity/aggregate/API tests,
clean and exact seven-variable-hostile full pytest, exact 30/30 inventory,
Markdown/relative-link and encoding/newline checks, privacy/static checks,
complete diff review, `git diff --check`, and repository-integrity checks.

The material candidate passes the four-file source/identity/aggregate/API suite
at 190/190, repository-wide Ruff format and lint over 200 files, strict mypy
over 200 `src tests` source files, and clean plus exact seven-variable-hostile
full pytest at 2,301/2,301 each. The hostile values are fixed synthetic
process-only values; no prior value is read, and the disposable process ends
with the test command.

Frontend, WebExtension, browser/real-Chrome, native-download, Steam, and model
gates are omitted—not passed—because their production contracts do not change.

The user separately approved exactly one repository-write-free post-delivery
single-search live acceptance with temporary minimum non-redaction. It must use
a new frozen protocol, manifest, attempt ID, the final pushed `main`, exactly one
aggregate search, the existing six-call budget, and zero retry/repair/fallback.
Its outcome is not predetermined and cannot be recorded as passed by this
implementation slice.

## 8. Delivery

Delivery uses the default direct fast-forward path: local feature branch,
verified material commit, fresh moved-main guard, fast-forward of local `main`,
push of `main`, compact pushed-status correction, and second push. No pull
request, remote feature branch, merge commit, force push, tag, GitHub Release,
asset, or repository-metadata action is part of the slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
