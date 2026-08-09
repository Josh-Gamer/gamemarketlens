# Phase 6G-G10B.1.2 — Cross-Language Evidence Distribution Contract Hardening

## Classification and authority

Phase 6G-G10B.1.2 is an explicitly approved `backend-only bounded runtime
correction / cross-language evidence-distribution contract hardening / provider-
guidance alignment / synthetic-offline regression closure / zero new user story`.

> **Later correction:** Phase 6G-G10B.1.3 hardens provider guidance for the
> existing support-mode polarity-distribution rule. It does not modify the
> G10B.1 wording policy, G10B.1.1 subject framing, G10B.1.2 reference-count
> distribution, public or private schemas, source acquisition, frontend, or
> report language.

The resolved implementation baseline is GitHub pushed `main` commit
`886d68d8d0cef8015a428a4af868550159612ae2`, titled
`docs: record Phase 6G-G10B.1.1 push status`, with tree
`5eb95e0c101df7a101c00961152a0496816770d4` and sole parent
`74161d589a33ca8f3d725e897625af6b73905cb3`. Connector, native fetch, local
`main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` resolved to that
same authority before implementation. All repository worktrees were clean, no
conflicting Git operation was active, and the local-only branch
`codex/phase-6g-g10b-1-2-cross-language-evidence-hardening` was created from the
exact baseline.

This correction is read after the retained
[G10B.1 population-wording contract](phase_6g_g10b_1_bilingual_player_feedback_population_wording_prompt_and_trust_validator_alignment_correction.md)
and
[G10B.1.1 subject-framing contract](phase_6g_g10b_1_1_bounded_player_feedback_subject_framing_trust_alignment_and_typing_correction.md).
It changes neither authority. G10B.1.2 hardens only the existing cross-language
evidence-distribution rule and its provider guidance.

## Sanitized defect and bounded interpretation

A synthetic, private-schema-valid cross-language `player_feedback_signal` cited
one English review and three Simplified Chinese reviews. The total of four
references and the presence of both languages satisfied the provider-visible
shape, but deterministic Python rejected the complete extraction with
`Cross-language review support requires two references per language.` The fake
Structured Outputs parse occurred exactly once, consumed its sole synthetic
output, and made no selector call. No live provider, Steam, IGDB, browser,
account, raw review, reviewer identity, credential, or private provider payload
was used or retained.

The defect is a provider-guidance and executable-policy alignment gap, not a
request, response, source, sampling, pair-atomicity, quota, schema, or report
contract change. The correction therefore uses one explicit bounded distribution
policy rather than language detection, post-hoc fact repair, silent truncation,
or a new framework.

## Canonical distribution policy

The frozen Python-owned
`STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY` is the single executable
distribution authority. It declares:

- required collected pairs: `english` and `schinese`;
- minimum cited references per language: `english: 2` and `schinese: 2`.

For a cross-language `player_feedback_signal`, the unchanged total bound remains
4–8 unique lawful Source References. Both independently atomic language pairs
must be available, both languages must be cited, every language must contribute
at least two references, and the references must resolve to at least four
distinct normalized review hashes. Existing support-mode semantics still apply:
`positive` cites only positive strata, `negative` cites only negative strata, and
`contested` cites both polarities in every represented language. Existing sample
thresholds, source/locator binding, classification, scope prefix, population
wording, subject framing, PII, NFKC detection shadow, and quotation-overlap rules
remain additive.

Pair availability is derived only from the typed projected review metadata
already passed to the validator. A language pair is available only when both its
positive and negative stratum projections are present. Language is never inferred
from review prose. Every violation raises `FactProjectionValidationError` and
rejects the complete extraction before trusted fact IDs, primary selection, or
publication. There is no selective fact drop, repair, rewrite, regeneration,
retry, fallback, or Python-authored replacement fact.

## Player-feedback prompt v4 and provider input

The G10B extractor alone advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v4` and loads
`fact_extractor_selected_profile_player_feedback_v4.txt`. The v4 prompt retains
all v3 source, owner-slot, reference, language, polarity, support, prefix,
privacy, quotation, population-wording, subject-framing, and empty-array
constraints. It states that the appearance of both languages is insufficient,
that evidence distribution is part of the support contract, and that a lawful
cross-language fact requires at least two English and at least two Simplified
Chinese references. It instructs the provider to return an empty cross-language
slot when that distribution cannot be supported and supplies explicit synthetic
invalid and lawful distributions.

The existing `review_slot_contracts` provider input adds
`minimum_references_per_language` only to the cross-language slot, serialized
directly from the canonical Python policy as `{"english": 2, "schinese": 2}`.
No private Structured Outputs field is added. The Responses API boundary,
configured model, `store=False`, exactly one extraction plus the unchanged
primary selection, and every non-G10B prompt remain unchanged.

Prompt SHA-256 compatibility is:

- player-feedback v1: `e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`;
- player-feedback v2: `1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`;
- player-feedback v3: `536629eab319cfa46c3217dd175189c4b8d7d4cccd099ac5e61b8f5b882fa811`;
- player-feedback v4: `3a4d824450029188ce84bcc4c73812357770a0a44319408313d6085d728386ae`.

The v1, v2, and v3 bytes remain immutable. The packaged prompt inventory adds
v4 exactly once while retaining every earlier prompt asset.

## Synthetic acceptance matrix and failure semantics

The deterministic contract suite accepts `2+2`, `3+2`, `2+3`, and `3+3`
English/Simplified-Chinese reference distributions when all other current rules
are met. It rejects `1+3`, `3+1`, `1+4`, and `4+1` even though each case cites
both languages and reaches or exceeds the four-reference total. Separate tests
preserve the both-pairs-available requirement, four-distinct-hash rule, and
support-mode polarity rule.

A fake provider response shaped as a valid private Structured Outputs result
with a `1+3` distribution proves one successful schema parse followed by complete
deterministic rejection, consumption of the sole fake output, `store=False`, and
zero selector calls. A lawful `3+2` fake response proves the unchanged two-stage
provider path reaches the selector in exactly two `store=False` calls. The API
regression proves the invalid distribution returns only the existing safe
`provider_execution` envelope with `data: null`, no selector call, and no fact,
validator detail, review text, or trusted-ID leakage.

## Compatibility, privacy, and non-goals

The runtime remains exactly twenty FastAPI method/path operations. Direct and
user-page player-feedback requests and responses, coverage, Source Records,
section IDs and statuses, safe errors, four fixed language/polarity requests,
pair atomicity, sampling, normalized-hash semantics, draft and section budgets,
and the primary selector are unchanged. G4, G9B, G9B.2, G10B, G10B.1, and
G10B.1.1 remain otherwise unchanged.

The public export and synthesis schema hashes remain
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`.
The private generic, G4, G9B, and G10B hashes remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.

The report remains English. Raw reviews and reviewer identity remain request-
scoped and unpublished. Frontend production, WebExtension production,
dependencies, lockfiles, and `.codex/environments/environment.toml` remain byte-
identical to the baseline. This phase adds no source request, route, operation,
schema field, response field, language, translation, sentiment percentage,
prevalence, representativeness, nationality/region meaning, history, persistence,
Project Record, refinement, deployment, authentication, multi-user operation,
tag, or GitHub Release.

## Verification and delivery record

Accepted provider-sensitive verification was synthetic and offline. Pre-delivery
gates passed:

- Ruff format over 251 files and Ruff lint;
- repository-wide strict mypy over 161 production and test source files;
- 141 focused trust/provider/API tests and 38 exact schema, route-count, and
  static-contract tests;
- clean and seven-variable hostile-synthetic full pytest at 1,511 tests each,
  with only the existing Starlette/httpx deprecation warning;
- a scrubbed fixture-default CLI proof with `provider=mock`, `mode=offline`, six
  Source Records, twelve sections, sixteen claims and audit relationships, four
  top findings, final-LF Markdown/JSON, and no history or Project Record;
- exact twenty-operation, public/private schema-hash, and prompt-hash checks;
- a zero-network 111-entry PEP 427 wheel probe with exactly fourteen prompt
  resources and the recorded v1–v4 player-feedback prompt hashes;
- unchanged frontend typecheck, one successful default-parallel 42-file / 746-
  test Vitest run, and a 607-module production build; and
- unchanged WebExtension typecheck, one 12-file / 64-test Vitest run, and 13-
  module production plus 15-module acceptance builds.

The first non-widened focused pytest command completed its tests but Windows
sandboxing denied the external `basetemp` cleanup, so it is excluded as an
environment execution. The exact widened rerun exposed one new synthetic-test
setup issue: a polarity regression reused a normalized hash and therefore
correctly reached the existing distinct-hash guard first. The fixture reference
was changed to a distinct synthetic item, and the accepted focused gate then
passed without a production-code relaxation.

The first frontend Vitest outer wait expired while its two positively attributed
current-worktree Node processes were still active and no test failure had been
reported. The final result could no longer be observed through that closed tool
call, so only that exact residual process tree was stopped. Zero matching
processes was confirmed before the exact canonical command was rerun with only a
larger repository-external wait allowance. The unchanged command then passed in
617.2 seconds. Frontend and WebExtension postflight each confirmed zero matching
current-worktree Vitest processes. No worker, pool, timeout, retry, isolation,
reporter, assertion, dependency, lockfile, or test configuration changed.

The ignored WebExtension `node_modules` was restored only from the local npm
cache with `--offline --ignore-scripts`; package and lock hashes remained
unchanged. Real Chrome, Edge, responsive, Chrome 200%, native Save As, live
Steam, live IGDB, and live OpenAI gates are omitted—not passed because this
correction changes no frontend, browser, source-adapter, or public-response
contract.

Material delivery uses the approved direct fast-forward path. The verified
material commit is fast-forwarded to `main` and first-pushed alone. Only then may
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` receive the compact
pushed-status correction and a second `main` push. The feature branch remains
local-only. No pull request, tag, or GitHub Release is created.
