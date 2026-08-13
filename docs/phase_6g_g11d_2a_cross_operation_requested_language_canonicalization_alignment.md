# Phase 6G-G11D.2A — Cross-Operation Requested-Language Canonicalization Alignment

## Classification

This phase is a backend-only bounded runtime contract correction and an ordinary-route report-handoff prerequisite for G11D. It aligns requested-language canonicalization across operations without adding a primary user story, API path, request field, public schema, source, provider, model, report, frontend, WebExtension, persistence, or history capability.

## Exact starting authority

The independently resolved pushed `main` baseline is commit `fb25390113dc622523cea1e7d9d300d7ce945ac6` (`docs: record Phase 6G-G11D.1 push status`), tree `89d37e241f852b4508c877662e4765464d50b1a8`, with sole parent `980a06791b63c795ef865c9fa3b471755ff8d55d`.

The stopped G11D.2 frontend/readability branch is preserved as separate work. This prerequisite uses an independent local-only branch and the direct fast-forward delivery path.

## Stop-condition reproduction

The baseline synthetic reproduction established three facts without provider, model, credential, or live-network activity:

- `GameIdentityMatchResolveRequest` accepted and retained exact canonical `zh-Hans`.
- `SelectedWikidataResearchReportRequest` rejected the same value.
- `SelectedIgdbWikidataResearchReportRequest` rejected the same value.

The mismatch prevented the aggregate-selected identity from handing its exact requested language to either existing selected-report operation.

## Canonical authority and root cause

`normalize_language_tag` in `src/game_market_intel/identity/models.py` remains the sole shared syntax and casing authority. It validates bounded tag-like ASCII input and canonicalizes the primary language subtag to lower case, a four-letter script subtag to title case, a two-letter region subtag to upper case, and other valid subtags to lower case. Thus `zh-Hans` is canonical while `zh-hans` is normalizable but not an exact canonical downstream handoff value.

Aggregate identity remains the user-input normalization boundary. Its current request and provider-request behavior are unchanged.

The G11B selected Wikidata request instead owned an extra lower-case equality rule. The G11C combined request owned a separate lower-case-only regular expression. Both rejected canonical script casing even though the upstream aggregate contract lawfully owned it.

## Shared exact-canonical design

A single internal helper, `validate_canonical_language_tag`, is adjacent to `normalize_language_tag`. It calls the existing normalizer, maps malformed values to the stable safe message `invalid normalized language`, compares the canonical result with the original input, rejects any difference, and returns an exact canonical string unchanged.

Both selected-report request validators call that helper directly. They do not copy syntax logic, add a language regular expression, repair case, trim input, or silently rewrite a selected-report request.

## Exact handoff and regression matrix

The aligned contract accepts exact canonical examples including:

| Exact value | Expected selected-report result |
| --- | --- |
| `en` | accepted unchanged |
| `en-US` | accepted unchanged |
| `zh-Hans` | accepted unchanged |
| `zh-Hant-TW` | accepted unchanged |
| `sr-Latn-RS` | accepted unchanged by the shared helper |

It rejects non-canonical-but-normalizable examples such as `EN`, `en-us`, `zh-hans`, `zh-HANS`, `zh-hant-tw`, `sr-latn-rs`, and canonical-looking values with leading or trailing whitespace. It also rejects empty, single-character-primary, malformed-separator, underscore, control-character, non-ASCII, over-bound, and non-string inputs.

Synthetic service and API regressions prove that exact `zh-Hans` crosses aggregate ownership into the Wikidata-only and combined request models, then reaches Wikidata acquisition unchanged and exactly once. The combined path retains its existing IGDB acquisition lifecycle, Wikidata-then-IGDB selected-member binding, two Source Records on success, lawful one-source partial publication, and current mismatch semantics. Rejected selected-report input makes no source or model call.

## Unchanged boundaries

This phase changes no API method/path operation, health capability, request field list, response field, public automatic-report schema, current-analysis schema, report fact/claim/section contract, rendered Markdown, source method, provider transport, OpenAI prompt/model/preset/budget, fixture or sample, package manifest or lockfile, frontend production file, or WebExtension production file.

The exact inventory remains 23 method/path operations and 22 health capabilities. Provider-neutral aggregate normalization, G11B.1 linked-label fallback order, G11C source acquisition order and partial-publication semantics, and current-response ownership remain unchanged.

## Verification contract

Mandatory verification consists of the pre/post synthetic reproduction, Ruff formatting and lint, strict mypy over `src` and `tests`, owning focused pytest, clean full pytest, seven-variable-hostile full pytest, static inventory/schema/blob parity, unchanged frontend typecheck/full Vitest/build, unchanged WebExtension typecheck/tests/build/build:test, Markdown/static integrity, and task-owned external-temp cleanup.

Browser functional, responsive, real-Chrome 200%, screenshot, and native-download gates are omitted—not passed because frontend/browser production behavior is unchanged. Live Wikidata, IGDB/Twitch, Steam, OpenAI, and real-game gates are omitted—not passed; zero live request is mandatory.

## Delivery path and material record

The bounded material is prepared on an independent local-only 2A branch for:

```text
clean pushed main
→ independent local-only 2A branch/worktree
→ bounded material implementation and offline verification
→ material commit
→ fresh moved-main check
→ direct fast-forward of local main
→ first push and authority read-back
→ compact pushed-status correction
→ second push
→ final native/direct/GitHub reconciliation
```

The material commit and pushed delivery facts are recorded only after their corresponding actions succeed. `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` remain first-push status-correction files and are not part of the material-stage changes.

## Explicit non-goals

This phase does not implement G11D.2B frontend search controls or report readability, a preferred-language selector, English/Simplified-Chinese UI options, UI or report translation, persisted language preference, browser-locale detection, Steam review-language changes, Wikidata search or linked-label method changes, IGDB transport changes, new sources/providers/routes/fields/schemas, Markdown escaping, G11E, unified IGDB/Wikidata/Steam reporting, persistence/history/reopen/refinement/regeneration/comparison, Project Records, WebExtension behavior, dependency changes, tags, or GitHub Releases.

G11D.2B must be regenerated and executed from the new pushed main after this prerequisite is delivered; the stopped attempt's old baseline must not be reused.

## Later-runtime follow-through

The canonicalization correction and original G11D.2A baseline above remain frozen historical facts. The approved later G11D.2B material scope limits the ordinary UI to English (`en`) and Simplified Chinese (`zh-Hans`), while backend canonical language support remains broader. That presentation slice changes no backend validator, API operation, schema, source, or provider, and does not rewrite this phase's original tests or delivery-time scope.
