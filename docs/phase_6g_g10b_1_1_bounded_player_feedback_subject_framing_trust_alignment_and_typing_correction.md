# Phase 6G-G10B.1.1 — Bounded Player-Feedback Subject-Framing Trust Alignment and G10B Type Contract Correction

## Classification and authority

Phase 6G-G10B.1.1 is an explicitly approved `backend-only bounded runtime
correction / G10B trust-validator wording alignment / deterministic
subject-framing policy correction / Python typing contract hardening /
synthetic-offline regression closure / zero new user story`.

The resolved implementation baseline is GitHub pushed `main` commit
`010d82047d772bf4a5c930522792e7fdc649a922`, titled
`docs: record Phase 6G-G10B.1 push status`, with tree
`538237ce69d24fb1efd090c393bd15766c0b67f7` and sole parent
`c25e23b441864ea9d379a5126872dbfcd35d0485`. Connector, native fetch, local
`main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` resolved to that
same authority before implementation. All repository worktrees were clean, no
conflicting Git operation was active, and the local-only branch
`codex/phase-6g-g10b-1-1-subject-framing-typing-correction` was created from the
exact baseline.

This correction is read after the retained
[G10B.1 contract](phase_6g_g10b_1_bilingual_player_feedback_population_wording_prompt_and_trust_validator_alignment_correction.md).
G10B.1 remains the phrase-level population-wording authority. G10B.1.1 adds a
narrow subject-framing rule; it does not reopen the shipped transport, sampling,
fact, report, or UI design.

[G10B.1.2](phase_6g_g10b_1_2_cross_language_evidence_distribution_contract_hardening.md)
later hardens only the existing cross-language evidence-distribution rule and
provider guidance. It does not change G10B.1 wording, G10B.1.1 subject framing,
public or private schemas, source acquisition, or the English report-language
contract.

## Sanitized defect and bounded interpretation

A schema-valid player-feedback extraction used a generalized actor subject
instead of sample-centric framing and exposed a deterministic trust-contract
gap. Synthetic reproduction confirmed that phrases shaped like `players
praised`, `players found`, `some players criticized`, `users enjoyed`,
`reviewers disliked`, and `players in both languages praised` could pass the
G10B.1 phrase policy even when placed after the mandatory bounded-sample prefix.
Defect reproduction used only synthetic fixtures. No real review text or reviewer
identity was used, and no provider input, provider output, account state,
credential, or live-provider log was retained.

Adding every possible actor-and-verb combination to the prohibited phrase tuple
would create an unbounded lexical chase. The selected correction therefore
distinguishes the grammatical framing authority at deterministic, narrowly
defined clause boundaries: a review fact must not make the configured player,
user, reviewer, or community group the generalized subject. The existing exact
phrase and numeric-percentage checks remain additive and unchanged.

## Canonical policy and deterministic validation

The frozen Python-owned `STEAM_USER_REVIEW_WORDING_POLICY` remains the one
wording-policy authority. Its new
`forbidden_generalized_actor_subjects` field contains the ordered executable
values used by both deterministic validation and provider serialization:

- `Players`, `The players`, `Some players`, and `Many players`;
- `Users`, `The users`, and `Some users`;
- `Reviewers`, `The reviewers`, and `Some reviewers`;
- `The community` and `The Steam community`.

Detection is case-insensitive and applies only to the statement of a model-owned
review `FactDraft`, after the exact required language or cross-language scope
prefix. It recognizes a configured subject at the start of the scoped statement
or after a narrow deterministic clause boundary. The same test runs on the
original output and on its NFKC detection-only shadow. NFKC never rewrites,
normalizes, deduplicates, or publishes the statement.

The rule does not ban actor words. Sample-centric statements remain lawful when
the framing subject is, for example, `the cited reviews`, `the bounded sample`,
`the sampled feedback`, or `the cited items`, including statements that discuss
player expectations, contain references to users, or describe reviewer
frustration. The preferred-subject values are guidance rather than an allowlist.

Every violation still raises `FactProjectionValidationError` and rejects the
complete extraction before trusted fact IDs, primary selection, or publication.
There is no fact rewrite, selective drop, regeneration, retry, repair, fallback,
or Python-authored replacement fact. The public API retains its generic safe
`provider_execution` envelope and exposes no offending subject, raw output,
review text, regular expression, validator detail, or stack trace.

## Player-feedback prompt v3

The G10B extractor alone advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v3` and loads
`fact_extractor_selected_profile_player_feedback_v3.txt`. The v3 prompt retains
all v2 source, slot, reference, language, polarity, support, prefix, privacy,
quotation, and empty-array constraints. It adds explicit bounded-sample versus
population framing, invalid and lawful synthetic contrasts, the provider-supplied
subject policy, and the instruction to prefer an empty slot when no lawful fact
can be expressed.

The provider serializes the new ordered field from the same canonical Python
object inside the existing `review_wording_policy`; it does not maintain a
second list. The private Structured Outputs schema, Responses API boundary,
configured model, `store=False`, one extraction plus one primary selection, and
all non-G10B prompts remain unchanged.

Prompt SHA-256 compatibility is:

- player-feedback v1: `e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`;
- player-feedback v2: `1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`;
- player-feedback v3: `536629eab319cfa46c3217dd175189c4b8d7d4cccd099ac5e61b8f5b882fa811`.

The v1 and v2 bytes are preserved. The isolated wheel contains exactly thirteen
prompt resources, with v3 present exactly once and all older prompt assets
retained.

## Exact typing correction

`OpenAISelectedProfileStructuredFactExtractor.__init__` already accepted the
narrow `SelectedProfilePresetId` literal, but the unannotated assignment to
`self._preset_id` was widened by Pylance to `str`. Its later use at both
`_serialize_selected_profile_extractor_input(...)` and
`_convert_selected_profile_result(...)` therefore produced the two observed
argument warnings.

The instance field is now explicitly annotated as
`SelectedProfilePresetId`. This preserves the constructor-to-field-to-serializer-
to-converter literal chain. The alias still owns only
`selected_igdb_profile_v1` and `selected_igdb_steam_store_v1`; the separate
`selected_igdb_steam_store_player_feedback_v1` preset was not added to it. No
`Any`, `cast(Any, ...)`, `type: ignore`, Pyright suppression, or Pylance
suppression was introduced.

## Compatibility, privacy, and non-goals

The runtime remains exactly twenty FastAPI method/path operations. The direct and
user-page player-feedback routes, request bodies, response discriminants,
coverage, Source Records, section IDs and statuses, safe errors, G10B review
transport, four fixed language/polarity strata, pair atomicity, sampling, draft
and section budgets, support modes, and primary selector are unchanged. Public
and private schema hashes remain at their checked-in baselines. G4, G9B, and
G9B.2 behavior is unchanged.

The public export and synthesis schema hashes remain
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`.
The private generic, G4, G9B, and G10B hashes remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.

Frontend production, WebExtension production, dependencies, lockfiles, and
`.codex/environments/environment.toml` remain byte-identical to the baseline.
No live Steam or IGDB request was made. Raw reviews and reviewer identity remain
request-scoped and unpublished; this correction creates no history, persistence,
Project Records, refinement, deployment, authentication, or live-provider
acceptance claim.

This phase does not implement report-button consolidation, a default G10B UI
action, a report selector, frontend redesign, WebExtension changes, API or schema
migration, review transport/language/sampling/pair/quota/deduplication changes,
Source Record or support-mode changes, fact/section/report changes, model or
selector changes, retry, repair, fallback, a third model call, translation,
`tchinese`, `language=all`, sentiment percentages, prevalence estimation,
history, persistence, refinement, deployment, authentication, multi-user
operation, a tag, or a GitHub Release.

## Invalid CLI attempt and recovery integrity

One pre-delivery CLI verification attempt was invalid because its subprocess
inherited ambient research-report OpenAI configuration and made exactly two live
OpenAI calls. `load_settings(env_file=None)` did not read `.env`; no dashboard,
Steam, IGDB, account, Cookie, browser session, raw provider payload, provider
response identifier, or retained live report artifact was accessed or preserved.
The external Markdown/JSON and isolated temporary root were deleted. The attempt
is excluded from accepted verification evidence and supplies no reusable
live-provider, provider-quality, or checkpoint authority.

Recovery re-resolved the unchanged pushed baseline and preserved the current
feature worktree. Its complete tracked, untracked, and staged audit found only
the eight approved G10B.1.1 production, test, prompt, and contract paths, with no
generated report, provider dump, request log, model output, credential-shaped
value, online metadata, or unexpected diagnostic. The accepted replacement CLI
gate removed the named OpenAI, IGDB, and storage variables from its child,
explicitly forced both provider selectors to `mock`, and ran without `.env`.
It produced `provider=mock`, `mode=offline`, zero provider calls, six sources,
twelve sections, and no wording-policy, subject-policy, `support_mode`, history,
Project Record, or persistence leakage. Its external outputs were then deleted.

## Verification and delivery record

Except for the explicitly excluded invalid attempt above, accepted provider-
sensitive verification is synthetic and offline. Pre-delivery gates passed 129
focused trust/provider/API tests, 326 adjacent G2/G4/G9B/G9B.2/G10B tests, clean
and hostile-synthetic full pytest at 1,499 tests each, Ruff formatting and lint,
and strict mypy over 161 source files. The scrubbed fixture-default CLI result is
the sole accepted CLI evidence.

A zero-network PEP 427 probe contains 110 entries and exactly thirteen prompt
resources. Player-feedback v1 and v2 retain their approved hashes, v3 is present
exactly once at its recorded hash, and all earlier prompt assets remain present.
Frontend passed typecheck, one default-parallel 42-file / 746-test Vitest run,
and a 607-module production build. WebExtension passed typecheck, one 12-file /
64-test Vitest run, and 13-module production plus 15-module acceptance builds.
Both Vitest runs had zero current-worktree matching processes before launch and
after completion; no rerun, retry, worker, pool, timeout, isolation, reporter,
dependency, lockfile, or configuration change was used.

Real Chrome, Edge, responsive, Chrome 200%, native Save As, live Steam, live
IGDB, and live OpenAI acceptance gates are omitted—not passed because this
bounded correction changes no frontend, browser, source-adapter, or public-
response contract. The two accidental OpenAI calls are not an acceptance gate.
Material delivery uses the approved direct fast-forward path; pushed status is
recorded only after the first push in `PROJECT_HANDOFF.md` and the milestone
history.
