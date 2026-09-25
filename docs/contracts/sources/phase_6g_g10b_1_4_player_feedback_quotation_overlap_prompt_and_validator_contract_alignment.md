# Phase 6G-G10B.1.4 — Player-Feedback Quotation-Overlap Prompt and Validator Contract Alignment

## Classification and authority

This is a backend-only, offline-only contract correction with no new user story.
Its starting repository authority is pushed `main` commit
`dcf1a485a005a69c5bc6d21a9ec77096262d7702`, tree
`0c7456b93b7a77915784458e9951eb538decbda8`, with sole parent
`4ed53b1feac35aba491d46b1bb95df6b127cc616`.

The sanitized diagnostic trigger was one model-owned English player-feedback field
sharing exactly 20 contiguous characters with one cited synthetic review. The
review text, model output, provider response, source identifiers, locators, and any
reviewer data were not retained. No live Steam, IGDB, Twitch, Wikidata, or OpenAI
request was authorized or used as accepted evidence, and the diagnostic does not
establish provider quality.

## Contract correction

The prior v5 extractor prompt required aggregate English paraphrases and prohibited
quotations, while the deterministic validator alone owned exact rejection
thresholds. G10B.1.4 closes that guidance gap without changing the validator
boundary.

`SteamUserReviewQuotationOverlapPolicy` and
`STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY` are the single frozen Python authority
for both validation and provider serialization:

| Contract element | Exact value |
| --- | --- |
| Comparison unit | Contiguous Unicode scalar values |
| Checked fields | `subject`, `statement`, non-null `limitation`, non-null `conflict_group` |
| Review scope | Only reviews cited by that fact |
| English rejection threshold | 20; a shared run of 19 is below this boundary |
| Simplified-Chinese rejection threshold | 12; a shared run of 11 is below this boundary |
| Research-title exception | Existing exact behavior preserved |
| Line endings, case, normalization | Existing exact behavior preserved |
| No compliant paraphrase | Owning slot must be empty |

The generic checked-field metadata does not authorize a non-null review
`conflict_group`; the existing review contract still requires it to be null. The
validator obtains each threshold through the canonical policy helper. The strict,
JSON-safe `review_wording_policy.quotation_overlap_policy` provider input is
serialized from the same authority and contains no review text or dynamic provider
value.

## Prompt and fail-closed behavior

Only the player-feedback extractor advances from v5 to v6. Prompt resources v1–v5
remain byte-identical. V6 retains sample-centric wording, actor-subject and
population restrictions, cross-language reference distribution, per-language
support-mode polarity, slot ownership, reference bounds, and no-repair/no-retry
rules. New synthetic examples distinguish the 19/20 English and 11/12
Simplified-Chinese boundaries and state that below-threshold overlap is not by
itself sufficient for a lawful fact.

An overlap violation still rejects the complete extraction after the sole
extraction call and before trusted fact IDs or the primary selector. It produces
the unchanged safe `provider_execution` response, zero partial report, zero history
capture, and zero Project Record. There is no retry, repair call, fallback,
paraphraser, truncation, invalid-fact deletion, or slot substitution. Successful
runs retain the maximum of one extraction and one selector call with `store=False`.

## Regression and preservation contract

Synthetic offline regressions cover the immutable policy and exact serialized
metadata, 19/20/21 English and 11/12/13 Simplified-Chinese boundaries, every lawful
non-null checked field, cited-only scope, title exception, CRLF behavior, and
unchanged case/NFKC behavior. Provider tests lock v1–v6 resources and prompt
versions. Direct and browser-assisted API regressions require the same safe 502,
one extraction, zero selector, no collision detail, and no history output.

Public and private schemas, all operation and capability identifiers, source
requests, review sampling and pair atomicity, fact/section budgets, report bytes for
existing lawful fixtures, history, Project Records, frontend, WebExtension,
dependencies, lockfiles, and Environment configuration remain unchanged. Live
provider gates and native Save As remain omitted, not passed; the coordinated
delivery separately requires offline static, backend, frontend, WebExtension,
browser, responsive, and exact real-Chrome 200% verification.

## Delivery and fixed v0.9 authority

Delivery uses the approved two-material-commit direct fast-forward path. This slice
is the first material commit, titled
`fix: align player feedback quotation overlap contract`; it contains no
Maintenance.10C identity change. No pull request, feature-branch push, tag, Release,
or repository-metadata change is authorized.

The fixed annotated tag `v0.9-provider-neutral-game-research` remains at tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled commit
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. The published GitHub Release
`v0.9 — Provider-Neutral Game Research` remains published, non-draft,
non-prerelease, latest, and asset-free. Its tag-time body remains historical and is
not rewritten by this correction.
