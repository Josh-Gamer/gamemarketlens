# Phase 6G-G10B.1 — Bilingual Player-Feedback Population-Wording Prompt and Trust-Validator Alignment Correction

> **Later correction:** Phase 6G-G10B.1.1 adds a narrow deterministic
> generalized actor-subject framing check and the G10B player-feedback v3
> prompt, while preserving this phase's phrase-level policy and historical
> contract. It also corrects the separate selected-profile `Literal` field
> annotation without changing G10B preset ownership.

## Classification and authority

Phase 6G-G10B.1 is an explicitly approved `backend-only bounded runtime
contract correction / G10B multilingual extractor prompt alignment /
deterministic population-wording policy alignment / synthetic-offline regression
closure`. It adds zero user stories and is read with the base
[G10B runtime contract](phase_6g_g10b_steam_user_reviews_bounded_bilingual_player_feedback_source_mvp_contract.md),
the G10A.1 multilingual amendment, and the retained G10A method plan.

The resolved implementation baseline is GitHub pushed `main` commit
`cceb5dcdf4bf9cfe84a9b487db8a3c1fe2e8b69b`, titled
`docs: record Vitest process hygiene push status`, with tree
`3509e218076e943f0d2887c1faf48d3ab22670e9` and sole parent
`547dcfd98fb79a56e75e481f05c63b6c26333e62`. Connector, native fetch, local
`main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` resolved to that
same authority before implementation.

## Sanitized defect and definite trigger

A schema-shaped G10B extraction contained a prohibited population phrase and
was rejected by deterministic trust validation before primary selection. The
definite trigger was the case-insensitive phrase `players generally`. The
existing safe failure therefore produced zero trusted IDs, zero selector call,
and zero partial report.

This evidence establishes a prompt-to-validator alignment defect only. It does
not establish an IGDB binding failure, Steam Store title mismatch, Steam Reviews
transport failure, language-pair collection failure, Structured Outputs parsing
failure, or general model or endpoint failure. No raw diagnostic payload, live
review prose, reviewer identity, provider response, or source material is stored
in this repository.

## Selected correction

The deterministic validator remains fail-closed. One immutable Python-owned
wording policy now supplies both:

1. the case-insensitive prohibited-phrase checks and numeric-percentage check;
2. the provider-visible `review_wording_policy` metadata serialized for G10B
   review slots.

The provider-visible object has the fixed semantics:

```json
{
  "scope": "bounded_sample_only",
  "prohibited_population_phrases": ["stable canonical values"],
  "numeric_percentage_claims_forbidden": true,
  "preferred_sample_centric_subjects": ["stable sample-centric values"]
}
```

It contains no regex implementation, Python representation, internal exception,
runtime secret, environment value, local path, reviewer identity, or additional
raw review text. Its phrase order is deterministic. It applies only to
model-owned review facts and does not change lawful IGDB or Steam Store base-fact
wording.

## Exact validator preservation

The canonical policy retains the exact existing phrases:

- `Chinese players think`;
- `Western players think`;
- `China prefers`;
- `Global players agree`;
- `Players generally`;
- `Most users`;
- `The Steam community agrees`;
- `representative`;
- `market preference`;
- `national preference`;
- `prevalence`.

Numeric percentages remain prohibited. Case-fold inspection, original-output
inspection, the NFKC detection shadow, URL/email/SteamID/handle/phone/external-
ordinal patterns, English 20-scalar overlap, Simplified-Chinese 12-scalar
overlap, research-title overlap allowance, complete-extraction rejection, and
the safe public error are unchanged. The correction does not broadly reject
every occurrence of `player`, `players`, `reviewer`, `reviewers`, `user`, or
`users`.

## Versioned G10B prompt

The v1 player-feedback prompt remains byte-identical with SHA-256
`e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`.
G10B alone advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v2` and loads
`fact_extractor_selected_profile_player_feedback_v2.txt`.

The v2 prompt retains every v1 source, locator, language, polarity, support-mode,
reference, required-array, and empty-array rule. It explicitly requires the
Python-supplied wording policy, case-insensitive phrase avoidance, no numeric
population percentages, sample-centric grammatical subjects, and empty arrays
when no compliant supported fact can be expressed. It states that the fixed
scope prefix does not authorize a population generalization and uses synthetic
invalid/lawful contrasts only.

The generic extractor, G4/G9B selected-profile extractor, primary selector,
report synthesizer, configured model, OpenAI client, Responses API use, and
`store=False` remain unchanged. The private Structured Outputs schema is not
modified.

## No repair and safe failure

The success sequence remains:

```text
one extraction
-> deterministic trust validation
-> trusted IDs
-> one primary selector
```

The failure sequence remains:

```text
invalid model output
-> complete extraction rejection
-> zero selector call
-> zero trusted IDs
-> zero partial report
```

There is no regex replacement, post-parse rewrite, automatic phrase
substitution, regeneration, second extraction, prompt or schema retry, repair
call, fallback prompt/provider, silent slot emptying, partial acceptance, or
Python-authored replacement review fact. The external failure remains category
`provider_execution` with message `The fact-extraction output did not satisfy
the required structured contract.` It exposes no offending phrase, raw model
output, review text, validation detail, response ID, stack trace, or local path.

## Synthetic regression families

Offline fake-client tests cover the v1/v2 resource inventory and hashes, v2
loading and metadata, the canonical serialized policy, stable ordering, every
prohibited phrase under case-insensitive matching, percentage and NFKC shadow
rejection, preservation of PII and overlap boundaries, and the absence of a
broad actor-word ban. A schema-shaped synthetic output containing the definite
trigger is accepted by the fake parse boundary and then rejected before the
selector. An equivalent sample-centric output passes exact source, language,
polarity, support-mode, prefix, reference, threshold, wording, PII, overlap,
budget, and generic-conversion boundaries.

Existing direct and browser-assisted G10B, G2 fixture/default, G4, G9B, G9B.2,
generic extraction, primary selection, partial-language, no-pair, 2/4/6 Source
Record, no-leakage, and safe-envelope regression families remain authoritative.
All fixtures are synthetic and all provider clients are fake.

## Public compatibility and privacy

The API remains exactly twenty method/path operations, including the unchanged
direct and browser-assisted G10B paths. Request models, response discriminants,
envelope keys, errors, coverage, Source Records, section IDs/statuses,
`automatic_research_report_v1`, `general_game_report_v1`, and current-analysis
schema `3c.3` are unchanged. The G10B and existing generic/G4/G9B private schemas
remain unchanged.

Raw responses, model inputs, review projections, and review text remain
request/process-memory scoped. G10B.1 adds no logging, diagnostic retention,
history, persistence, Project Record, refinement, provider dashboard access,
account access, or live-provider acceptance.

## Exact non-goals

G10B.1 changes no Steam review transport, request order, pair atomicity, source
projection, eligibility, dedupe, quota, Simplified-Chinese predicate, Source
Record, fact slot, support mode, schema maximum, fact/section budget, report
projection, primary selector, API operation, frontend, WebExtension, model,
call count, translation, sentiment score, prevalence contract, history,
persistence, deployment, authentication, or multi-user behavior. It creates no
tag or GitHub Release.

## Verification and delivery record

Provider-sensitive verification used only synthetic fixtures, fake clients,
network guards, and test subprocesses with ambient provider variables removed
without reading their values. Pre-delivery gates passed:

- Ruff formatting over 249 files and Ruff lint;
- strict mypy over 161 source files;
- 249 focused provider/trust/G2/G4/G9B/G9B.2/G10B tests;
- clean and hostile-provider full pytest at 1,480 tests each, with only the
  existing Starlette/httpx deprecation warning;
- fixture-default CLI output with six sources, twelve sections, zero provider
  calls, and no history, Project Record, support-mode, or wording-policy leakage;
- exact twenty-operation and public/private schema-hash checks;
- unchanged frontend typecheck, one default-parallel 42-file / 746-test Vitest
  run, and a 607-module production build;
- unchanged WebExtension typecheck, one 12-file / 64-test Vitest run, and 13-
  module production plus 15-module acceptance builds; and
- a zero-network PEP 427 packaging probe built from the exact
  `pyproject.toml` package root with 109 entries and exactly twelve prompt files.

The WebExtension worktree initially lacked its ignored `node_modules`; its
lockfile was hydrated from the local npm cache with offline mode, adding no
tracked dependency, manifest, lockfile, configuration, or network change. The
first command stopped at typecheck before Vitest; a zero-residual process check
preceded the exact successful command. Frontend and WebExtension each completed
one successful Vitest invocation with zero residual current-worktree Vitest
processes afterward.

The packaging probe retained every earlier prompt, added only the v2
player-feedback prompt, and recorded v1/v2 SHA-256 values
`e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057` and
`1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`.
The private generic/G4/G9B/G10B hashes remained respectively
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.

Real Chrome, Edge, responsive, Chrome 200%, native Save As, and live Steam,
IGDB, and OpenAI gates are omitted—not passed because this correction changes no
frontend, browser, extension, source adapter, or public response behavior.

The selected delivery path is the local-only
`codex/phase-6g-g10b-1-population-wording-alignment` branch, one material commit,
direct fast-forward merge into clean `main`, first push, compact two-file status
correction, and second push. Exact verification counts, material commit/tree,
push read-back, and final refs belong to `PROJECT_HANDOFF.md` and the milestone
history after those events occur. No remote feature branch, pull request, tag,
or Release is part of this correction.
