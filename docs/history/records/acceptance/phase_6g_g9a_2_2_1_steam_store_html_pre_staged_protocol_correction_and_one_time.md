# Phase 6G-G9A.2.2.1 — Pre-Staged Protocol Static-Gate Correction and One-Time Steam Store Replay Result

## 1. Final decision

**Outcome A — Single bounded structural mismatch identified**

| Status | Final value |
| --- | --- |
| Observation | **Complete** |
| Source contract | **Hold** pending a separately approved G9A.3 decision |
| Invalid | **No** |
| Environment blocked | **No** |

The one-time replay completed the bounded response read and all six HTML
structure-stage evaluations. Exactly one stage failed, with first failure
`visible_title_duplicate`. This is a valid bounded parser-mismatch observation,
not source-adapter, production, terms, reliability, or product-adequacy
acceptance.

## 2. Authority

| Field | Recorded value |
| --- | --- |
| Baseline SHA | `2966a2694ca4e24700620fb057194b70738703cf` |
| Baseline title | `docs: record Phase 6G-G9A.2.1 push status` |
| Baseline tree | `b2f6cf54cb0a08c0838a82233a0c359019e266c3` |
| Baseline sole parent | `fe3b29cd9bdae954ae9850621a64b52039f2f69f` |
| Protocol freeze commit | `53d1db9191079d11346759fbb33dad60b6af143c` |
| Protocol freeze tree | `c0180951a997acd35dfba3bc39c39b1307e2ee79` |
| Protocol freeze sole parent | `2966a2694ca4e24700620fb057194b70738703cf` |
| Protocol | [Frozen G9A.2.2.1 protocol](../../../contracts/sources/phase_6g_g9a_2_2_1_steam_store_html_pre_staged_protocol_correction_and_one_time_replay.md) |
| Protocol byte count | `7,489` |
| Protocol SHA-256 | `e2d57d08b7e34db07edc3d3f76d031209454bdf4293dd4f01321a213af4afe09` |
| Harness material commit | `fe3b29cd9bdae954ae9850621a64b52039f2f69f` |
| Harness blob | `d6c39b83d15dcc5354bb986f6ed531b753c02274` |
| Execution ID | `phase_6g_g9a_2_2_1_one_time_replay_v1-20260806T141829Z-3dda5a09` |
| Exact UTC window | `2026-08-06T14:22:39.947Z` to `2026-08-06T14:22:43.701Z` |
| Final sidecar byte count | `1,745` |
| Final sidecar SHA-256 | `6901119a25f43fe779a9e26eb2299c1e9502638210a98eb8632786a2271c8491` |

The final sidecar was strictly parsed and validated through the checked-in
`parse_sidecar_bytes` and `validate_sidecar` functions. Its exact 14 top-level,
9 request-ledger, and 28 observation keys passed schema, protocol identity,
execution identity, hash, count, outcome, eligibility, and forbidden-content
checks. No prior-attempt observation was aggregated.

## 3. Prior invalid attempt

The previous G9A.2.2 attempt remains uncommitted and **Invalid**. Its protocol had
not passed the final staged gate before request, and its post-request cached diff
identified an EOF blank-line defect. Its sidecar signal was not reused, copied,
sampled, compared, or included in any statistic or conclusion here.

The old worktree remained untouched. The user's new authorization allowed exactly
one independent replay after a new protocol passed the staged gate and became an
immutable local commit.

## 4. Pre-live gates

- The protocol passed UTF-8-without-BOM, LF, exact-final-LF, no-extra-EOF-LF,
  trailing-whitespace, heading, fence, table, duplicate-heading, private-path,
  raw-content, complete-diff, worktree-diff, and cached-diff checks before the
  request.
- Staged and worktree protocol bytes were identical at 7,489 bytes and SHA-256
  `e2d57d08b7e34db07edc3d3f76d031209454bdf4293dd4f01321a213af4afe09`.
- The protocol-only commit existed before execution, had the pushed baseline as
  its sole parent, contained exactly one `100644` file, and matched the committed
  bytes and hash.
- The current-worktree `.venv` interpreter, editable metadata, package import,
  site-packages, harness material ancestry, exact harness blob, and zero
  harness/test diff passed.
- The focused harness gate completed at **115 passed**. An initial sandboxed
  invocation was denied access to the external pytest temp root before the gate
  could complete; it made zero provider requests. The same command then completed
  under the required external-temp filesystem authorization.
- The standalone checked-in self-check command was invoked once and returned
  `offline=true`, `passed=true`, `provider_request_count=0`,
  `synthetic_request_count=1`, `real_transport_construction_count=0`, and
  `artifacts_remaining=0`. The immutable execute command's built-in offline
  preflight also passed, as recorded by `offline_self_check_passed=true`.
- GitHub connector, native, and direct-remote read-back still resolved `main` to
  the exact baseline. The fresh sidecar owner was empty, the sidecar and its temp
  path did not exist, no Python diagnostic process existed, and provider request
  count was zero immediately before execute.

## 5. Request ledger

| Attempted count | Response received | HTTP status | Redirect observed | Normalized MIME | Retrieval UTC | Byte count | Body SHA-256 | Failure category |
| ---: | --- | ---: | --- | --- | --- | ---: | --- | --- |
| 1 | Yes | 200 | No | `text/html` | `2026-08-06T14:22:42.757Z` | 172,318 | `9a01a55ff2f3c17502ee18e7c01afaaefed2f7107f9acffa1826cef2ba3ffae0` | `visible_title_duplicate` |

Total request count: **1**. The checked-in execute command was invoked exactly
once. There was no shell retry, outer retry, second execute, redirect follow,
alternate endpoint, alternate AppID, browser, curl, fallback, or other provider
request.

## 6. Sanitized observations

All 28 sidecar-approved count and boolean fields were evaluated.

| Observation | Recorded value | Evaluation status |
| --- | ---: | --- |
| `html_element_count` | 1 | Evaluated |
| `html_lang_attribute_count` | 1 | Evaluated |
| `html_lang_present` | `true` | Evaluated |
| `html_primary_language_is_en` | `true` | Evaluated |
| `html_language_stage_passed` | `true` | Evaluated |
| `canonical_url_count` | 1 | Evaluated |
| `canonical_safe_url_count` | 1 | Evaluated |
| `canonical_appid_1145360_count` | 1 | Evaluated |
| `og_url_count` | 1 | Evaluated |
| `og_safe_url_count` | 1 | Evaluated |
| `og_appid_1145360_count` | 1 | Evaluated |
| `identity_url_total_count` | 2 | Evaluated |
| `identity_url_all_safe` | `true` | Evaluated |
| `identity_url_all_bound` | `true` | Evaluated |
| `identity_binding_stage_passed` | `true` | Evaluated |
| `apphub_app_name_container_count` | 2 | Evaluated |
| `apphub_app_name_nonempty_count` | 2 | Evaluated |
| `apphub_app_name_exact_hades_count` | 2 | Evaluated |
| `visible_title_stage_passed` | `false` | Evaluated |
| `short_description_container_count` | 1 | Evaluated |
| `short_description_nonempty_count` | 1 | Evaluated |
| `short_description_stage_passed` | `true` | Evaluated |
| `about_container_count` | 1 | Evaluated |
| `about_container_nonempty_count` | 1 | Evaluated |
| `about_container_stage_passed` | `true` | Evaluated |
| `about_heading_candidate_count` | 7 | Evaluated |
| `about_heading_exact_count` | 1 | Evaluated |
| `about_heading_stage_passed` | `true` | Evaluated |

No title text, raw language value, canonical or OG URL, description, About text,
heading text, or HTML snippet is recorded.

## 7. First failed stage

- Failed HTML structure stage count: **1**.
- First failed stage: `visible_title_duplicate`.

The bounded explanation is count/boolean-only: selected title containers were
`2`, nonempty selected containers were `2`, exact fixed-title matches were `2`,
and the visible-title stage boolean was `false`. The HTML-language, identity,
short-description, About-container, and About-heading stage booleans were all
`true`.

## 8. Eligibility

Outcome A makes **Phase 6G-G9A.3 separately eligible only**. G9A.3 is not approved
or implemented by this slice. Phase 6G-G9B remains unapproved.

This replay is terminal. No further replacement, request, rerun, alternate
client, alternate source, or replacement phase is authorized.

## 9. Terms and product interpretation

Automation and reuse terms remain unresolved. A technical response is not a
permission claim, production-readiness result, multi-game reliability result,
product-adequacy result, or source-adapter approval. The Steam HTML automatic
source contract remains on Hold pending any separately approved G9A.3 decision.

## 10. Protocol integrity and retention

The protocol commit and committed protocol bytes remained unchanged after the
request. Exactly one execute occurred and no rerun occurred. No raw body, decoded
source text, URL value, header, cookie, IP/TLS detail, credential, environment
value, exception text, stack trace, or machine-private path entered the sidecar
or repository.

Sidecar and owned temporary-root cleanup status: **Complete**. The checked-in
cleanup helper deleted the exact sidecar, its possible owned temp path, and its
empty owner. The focused-test, standalone-self-check, and slice temporary roots
were then deleted, and their absence plus zero remaining Python process was
verified before staging.

## 11. Preserved boundaries

The application remains at exactly sixteen FastAPI method/path operations. G4
remains the sole selected-game automatic-report source.
`automatic_research_report_v1`, `general_game_report_v1`, and current-analysis
`3c.3` remain unchanged.

This slice adds no code, test, dependency, API, schema, frontend, accepted
evidence, report generation, second automatic-report source, history, refinement,
persistence, generic Steam runtime, browser integration, or other-site authority.
SteamDB remains manual-reference / permission-only.
