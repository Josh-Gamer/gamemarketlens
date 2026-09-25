# Phase 6G-G9A.3 — Duplicate-Equivalent Visible-Title Contract Correction and Three-Observation Steam Store Acceptance Result

## 1. Final phase decision

**Pass — duplicate-equivalent visible-title contract accepted for the fixed Hades
page under three bounded observations**

| Status | Final value |
| --- | --- |
| Three pre-planned slots | **Complete: 3 of 3** |
| Successful observation predicates | **3 of 3** |
| Protocol or evidence-integrity breach | **No** |
| Steam HTML product runtime | **Not approved or integrated** |
| G9B | **Unapproved** |
| Automation/reuse terms | **Unresolved** |

This Pass is a fixed-Hades-page, three-observation technical parser result only.
It is not multi-game or provider-wide reliability, permission, production
readiness, product adequacy, or source-adapter approval.

## 2. Repository and correction authority

| Field | Recorded value |
| --- | --- |
| Baseline SHA | `021791b4dd5fb1a4c313b233a2fb09c51eb68cda` |
| Baseline title | `docs: record Phase 6G-G9A.2.2.1 push status` |
| Baseline tree | `4a24ab544627b3f84045656b00a74a3e801f1994` |
| Baseline sole parent | `24c905cb8c4d00268d47eeb1b9aa64d67ebffa52` |
| Parser/protocol material commit | `640483c2615807a83509f0e655ec00788455d428` |
| Material title | `test: accept duplicate-equivalent Steam titles` |
| Material tree | `be76174d987392e0131d474bcefd5563413ee29b` |
| Material sole parent | `021791b4dd5fb1a4c313b233a2fb09c51eb68cda` |
| Corrected harness blob | `77a1549b21d35de990c351b7ee12250c2e0858f4` |
| Corrected harness SHA-256 | `5f15e5f58fb7af381cea3eaf80efe18eea13fc385fd0ebd9d8b4e7db21e754cb` |
| Owning-test blob | `e62a23a007d1638ff50a2554ebd09e24d79fef52` |
| Protocol | [Frozen G9A.3 protocol](../../../contracts/sources/phase_6g_g9a_3_duplicate_equivalent_visible_title_contract_and_three_observation_acceptance.md) |
| Protocol blob | `b5759446e163953d174904ae355a6b32bfc32697` |
| Protocol byte count | `13,032` |
| Protocol SHA-256 | `0ba99b6a8ebe0915690e24525437cb04a17efedbd0d6dc0025d9980c44e96ef7` |

The material commit contains exactly the corrected non-production harness, its
owning tests, and the frozen protocol. The Hatch wheel still packages only
`src/game_market_intel`; no production import edge or package expansion exists.
G9A.1, G9A.2, G9A.2.1, the earlier uncommitted G9A.2.2, and G9A.2.2.1 retain
their historical outcomes without reinterpretation or aggregation.

## 3. Exact correction

The selector remains exact class token `apphub_AppName`, and normalized title
comparison remains exact case-sensitive `Hades`. The old rule required exactly
one title container. The corrected logical-title stage accepts one or two
containers only when every selected container is nonempty and every normalized
value is exact `Hades`:

```text
apphub_app_name_container_count in {1, 2}
apphub_app_name_nonempty_count == apphub_app_name_container_count
apphub_app_name_exact_hades_count == apphub_app_name_container_count
```

Failure precedence is exact: zero containers →
`visible_title_missing_or_empty`; more than two → `visible_title_duplicate`;
any empty selected container → `visible_title_missing_or_empty`; any nonexact or
mixed selected value → `visible_title_mismatch_or_ambiguous`; otherwise no title
failure. Identity remains the separate earlier stage. Selector, schema,
transport, request, stage order, failure names, retention, and cleanup contracts
are unchanged.

## 4. Offline verification and material freeze

- Focused owning harness gate: **124 passed** on the final pre-freeze bytes and
  again on the committed tree.
- Ruff format: **201 files already formatted**; Ruff lint passed.
- Strict mypy over `src tests tools`: **131 source files**, zero errors.
- Clean full pytest: **1,121 passed**, with the one existing Starlette/httpx
  deprecation warning.
- Hostile-synthetic full pytest: **1,121 passed**, with the same existing warning;
  all seven provider/credential and eight proxy sentinels were process-local and
  cleared in `finally`, with no network/OpenAI guard trigger or leak.
- Exact route/schema/ownership gate: **12 passed**, including four independent
  exact-sixteen-operation inventories, automatic/current schema checks, and
  tools-only import/wheel ownership.
- Standalone self-check returned `offline=true`, `passed=true`, one synthetic
  request, zero provider requests, zero real-transport constructions, and zero
  remaining artifacts; the committed tree repeated that result.
- Encoding, LF/final-LF, trailing-whitespace, static ownership/privacy, exact
  three-path scope, cached/worktree diff, staged/worktree byte, tree, blob, and
  parent checks passed before the material commit.

Provider-request count remained zero until the immutable material commit existed
and all live preflight gates passed.

## 5. Observation schedule

| Slot | Execution ID | Invocation start UTC | Sidecar `started_at_utc` | Previous sidecar-start delta | Spacing |
| ---: | --- | --- | --- | ---: | --- |
| 1 | `phase_6g_g9a_3_observation_1_v1-20260806T151749Z-abdc9d52` | Not durably retained; bounded no later than sidecar start | `2026-08-06T15:35:22.962Z` | — | First slot |
| 2 | `phase_6g_g9a_3_observation_2_v1-20260806T151749Z-bef05c84` | `2026-08-06T15:37:16.895Z` | `2026-08-06T15:37:17.324Z` | 114.362 s | Pass |
| 3 | `phase_6g_g9a_3_observation_3_v1-20260806T151749Z-50f115fc` | `2026-08-06T15:38:18.116Z` | `2026-08-06T15:38:18.427Z` | 61.103 s | Pass |

Slot 1's outer invocation UTC/QPC values were held in the PowerShell process but
were not printed because a post-request supplemental string guard exited after
the checked-in parser and schema validator had already accepted the complete
sidecar. That guard had matched the allowed schema key
`apphub_app_name_exact_hades_count`; it was corrected only in the read-only
projection. The sidecar was not changed or deleted, and no request was repeated.
The exact sidecar start remains authoritative and both adjacent sidecar deltas
exceed 30 seconds.

For conservative monotonic control, Slot 2 began 67.436 seconds after a monotonic
checkpoint taken only after Slot 1 had finished and passed read-only validation.
Slot 3 began 57.450 seconds after the equivalent post-Slot-2 checkpoint. These
stronger causal bounds exceed the 35-second orchestration target and prove the
start-to-start minimum without treating response completion as the prior start.
All slots were sequential and no background execution occurred.

## 6. Exact request ledgers

| Slot | Attempted | Response | HTTP | Redirect | MIME | Retrieval UTC | Bytes | Body SHA-256 | Failure |
| ---: | ---: | --- | ---: | --- | --- | --- | ---: | --- | --- |
| 1 | 1 | Yes | 200 | No | `text/html` | `2026-08-06T15:35:25.004Z` | 172,345 | `67bb8b7b4709ef2c240290500c5f31115a84221397491cc5329d8b3a89676dc0` | None |
| 2 | 1 | Yes | 200 | No | `text/html` | `2026-08-06T15:37:19.651Z` | 172,349 | `58c57583fdc9d6a982f031937b57b1b65e6ce9fb6919fc430e410a1d1843f628` | None |
| 3 | 1 | Yes | 200 | No | `text/html` | `2026-08-06T15:38:20.354Z` | 172,351 | `2976148f8963d708dff158070d6e623ec472a803d6d3c43379f414f75e0fbe93` | None |

Exactly three real provider requests occurred: one per pre-planned slot. There
was no retry, redirect follow, alternate endpoint/AppID, browser, proxy,
credential, fallback, other provider/site request, or fourth request. No URL
value, header, cookie, IP/TLS detail, raw body, or source text is recorded.

## 7. Sanitized structure-observation matrix

| Observation field | Slot 1 | Slot 2 | Slot 3 | Evaluation status |
| --- | ---: | ---: | ---: | --- |
| `html_element_count` | 1 | 1 | 1 | Evaluated |
| `html_lang_attribute_count` | 1 | 1 | 1 | Evaluated |
| `html_lang_present` | `true` | `true` | `true` | Evaluated |
| `html_primary_language_is_en` | `true` | `true` | `true` | Evaluated |
| `html_language_stage_passed` | `true` | `true` | `true` | Passed |
| `canonical_url_count` | 1 | 1 | 1 | Evaluated |
| `canonical_safe_url_count` | 1 | 1 | 1 | Evaluated |
| `canonical_appid_1145360_count` | 1 | 1 | 1 | Evaluated |
| `og_url_count` | 1 | 1 | 1 | Evaluated |
| `og_safe_url_count` | 1 | 1 | 1 | Evaluated |
| `og_appid_1145360_count` | 1 | 1 | 1 | Evaluated |
| `identity_url_total_count` | 2 | 2 | 2 | Evaluated |
| `identity_url_all_safe` | `true` | `true` | `true` | Evaluated |
| `identity_url_all_bound` | `true` | `true` | `true` | Evaluated |
| `identity_binding_stage_passed` | `true` | `true` | `true` | Passed |
| `apphub_app_name_container_count` | 2 | 2 | 2 | Evaluated |
| `apphub_app_name_nonempty_count` | 2 | 2 | 2 | Evaluated |
| `apphub_app_name_exact_hades_count` | 2 | 2 | 2 | Evaluated |
| `visible_title_stage_passed` | `true` | `true` | `true` | Passed |
| `short_description_container_count` | 1 | 1 | 1 | Evaluated |
| `short_description_nonempty_count` | 1 | 1 | 1 | Evaluated |
| `short_description_stage_passed` | `true` | `true` | `true` | Passed |
| `about_container_count` | 1 | 1 | 1 | Evaluated |
| `about_container_nonempty_count` | 1 | 1 | 1 | Evaluated |
| `about_container_stage_passed` | `true` | `true` | `true` | Passed |
| `about_heading_candidate_count` | 7 | 7 | 7 | Evaluated |
| `about_heading_exact_count` | 1 | 1 | 1 | Evaluated |
| `about_heading_stage_passed` | `true` | `true` | `true` | Passed |

All 28 count/boolean fields were evaluated in every slot. No raw title,
description, URL, heading, or HTML is present.

## 8. Logical-title acceptance

| Slot | Containers | Nonempty | Exact Hades | Logical title | Identity |
| ---: | ---: | ---: | ---: | --- | --- |
| 1 | 2 | 2 | 2 | Pass | Pass |
| 2 | 2 | 2 | 2 | Pass | Pass |
| 3 | 2 | 2 | 2 | Pass | Pass |

Each observation independently satisfies both required identity and title-stage
predicates. The duplicate-equivalent title result does not bypass or duplicate
identity logic.

## 9. First failed stages

| Slot | Failed stage count | First failed stage | Bounded explanation |
| ---: | ---: | --- | --- |
| 1 | 0 | `none` | All six stages passed |
| 2 | 0 | `none` | All six stages passed |
| 3 | 0 | `none` | All six stages passed |

No source or structure failure was hidden or discarded.

## 10. Legacy sidecar outcomes

| Slot | Sidecar outcome | G9A.3 correction eligibility | G9A.3 observation predicate |
| ---: | --- | --- | --- |
| 1 | `Outcome B` | `false` | Success |
| 2 | `Outcome B` | `false` | Success |
| 3 | `Outcome B` | `false` | Success |

Zero-failure Outcome B and false correction eligibility are the required legacy
G9A.2 classifier semantics. They are not a G9A.3 Hold. The phase Pass is derived
separately from the frozen G9A.3 predicate and does not reinterpret any earlier
phase.

## 11. Product and terms interpretation

The accepted evidence is limited to the fixed Hades page and these three bounded
low-frequency observations. It establishes no multi-game or provider-wide
reliability and no rate or percentage. It grants no automation or reuse
permission; terms remain unresolved. It is not production readiness, product
adequacy, a source-adapter approval, or G9B readiness. G9B remains unapproved.

## 12. Retention and cleanup

| Slot | Sidecar bytes | Sidecar SHA-256 | Strict cross-check |
| ---: | ---: | --- | --- |
| 1 | 1,699 | `055cfca3a67b338424b0df4dd308bd7c1cce86f389a0cdc594cfba423f1f375e` | Passed |
| 2 | 1,699 | `0b8b5c9053dd68b421302a7d5178d5b01279dcc9e09cdcb127dcbe1743f963ea` | Passed |
| 3 | 1,699 | `d0cd2ba8480beaac8665a90865a35410a0aa4436fca21e9d0565d4429929c576` | Passed |

Cleanup status: **Complete**. The checked-in cleanup helper deleted each exact
sidecar, any possible same-owner temporary file, and all three empty observation
owners. The focused, full, hostile, mypy, and standalone-self-check children and
the exact slice root were then deleted after location revalidation. Their
absence, zero remaining Python/pytest/harness processes, and zero repository
diagnostic JSON/HTML artifacts were verified before staging.

No raw response, decoded source, credential, `.env`, provider dashboard, header,
cookie, exception, stack trace, or private machine path was read into the result
or retained in the repository.

## 13. Preserved boundaries

The application remains at exactly sixteen FastAPI method/path operations. G4
remains the sole selected-game automatic-report source and one exact-ID IGDB
source with singular `research_source`. `automatic_research_report_v1`,
`general_game_report_v1`, current-analysis `3c.3`, one extraction plus one
primary-fact selection, `store=False`, and zero model retry/fallback/repair or
third call remain unchanged.

This slice adds no production runtime, API, schema, frontend, accepted evidence,
report generation, automatic-report history, refinement, persistence, Project
Records, second source, or other-site authority. SteamDB remains manual-reference
/ permission-only. No pull request, tag, or GitHub Release is part of this result.
