# Phase 6G-G9A.3 — Duplicate-Equivalent Visible-Title Contract Correction and Three-Observation Steam Store Acceptance Protocol

## 1. Classification

Phase 6G-G9A.3 is `non-production diagnostic-parser correction /
offline-contract verification / bounded live-source acceptance / three
pre-planned independent observations / zero product runtime integration`.

This slice corrects only the checked-in diagnostic harness's visible-title
contract, proves that bounded correction offline, freezes the corrected harness,
owning tests, and this protocol in one immutable material commit, and then runs
at most three sequential low-frequency observations of the fixed Hades Steam
Store page. It is not a production adapter, generic fetcher, crawler, scraping
framework, arbitrary-URL interface, G9B implementation, API/schema/frontend
migration, accepted-evidence expansion, report integration, multi-game
reliability checkpoint, or automation/reuse permission decision.

## 2. Repository and historical authority

| Field | Frozen value |
| --- | --- |
| Baseline SHA | `021791b4dd5fb1a4c313b233a2fb09c51eb68cda` |
| Baseline title | `docs: record Phase 6G-G9A.2.2.1 push status` |
| Baseline tree | `4a24ab544627b3f84045656b00a74a3e801f1994` |
| Baseline sole parent | `24c905cb8c4d00268d47eeb1b9aa64d67ebffa52` |
| G9A.2.2.1 protocol-freeze commit | `53d1db9191079d11346759fbb33dad60b6af143c` |
| G9A.2.2.1 result material commit | `24c905cb8c4d00268d47eeb1b9aa64d67ebffa52` |
| Harness material origin | `fe3b29cd9bdae954ae9850621a64b52039f2f69f` |
| Pre-correction harness blob | `d6c39b83d15dcc5354bb986f6ed531b753c02274` |
| Corrected harness blob to freeze | `77a1549b21d35de990c351b7ee12250c2e0858f4` |
| Corrected harness SHA-256 to freeze | `5f15e5f58fb7af381cea3eaf80efe18eea13fc385fd0ebd9d8b4e7db21e754cb` |
| Owning-test blob to freeze | `e62a23a007d1638ff50a2554ebd09e24d79fef52` |

G9A.1 remains Partial; G9A.2 remains Outcome C / Invalid; G9A.2.1 remains
Outcome 1 / harness-only Pass; the earlier uncommitted G9A.2.2 remains Invalid;
and G9A.2.2.1 remains valid Outcome A. No historical result is modified,
combined, or recalculated. G9A.2.2.1's sanitized `2 / 2 / 2` title-container
observation is the defect input for this correction only.

## 3. Exact duplicate-equivalent title correction

The selector remains the exact class token `apphub_AppName`. Text continues to
be normalized only by in-memory HTML-entity decoding, Unicode-whitespace
collapse to one ASCII space, and trimming, followed by exact case-sensitive
comparison with `Hades`. No raw title is retained.

The old title contract required exactly one selected container. The corrected
logical-title stage passes only when all three predicates hold:

```text
apphub_app_name_container_count in {1, 2}
apphub_app_name_nonempty_count == apphub_app_name_container_count
apphub_app_name_exact_hades_count == apphub_app_name_container_count
```

Failure precedence is frozen as follows:

1. zero containers → `visible_title_missing_or_empty`;
2. more than two containers → `visible_title_duplicate`;
3. nonempty count different from container count →
   `visible_title_missing_or_empty`;
4. exact-Hades count different from container count →
   `visible_title_mismatch_or_ambiguous`; and
5. otherwise no title failure.

One exact Hades container and two exact Hades containers pass. Zero containers,
any selected empty container, any normalized non-Hades title, mixed exact and
non-exact titles, and more than two containers fail closed under that order.
After this correction, `visible_title_duplicate` means more than two selected
title containers; it no longer means two content-equivalent containers.

The selector, language contract, canonical/OG identity contract, short-
description selector, About selector, heading selector, stage order, failure
enum names, sidecar schema, fixed host/path/AppID/title, transport, CLI authority,
timeouts, body cap, cleanup, and generic-URL prohibition remain unchanged.
Identity is an earlier independent stage. A successful phase observation requires
both `identity_binding_stage_passed == true` and
`visible_title_stage_passed == true`; title parsing cannot replace identity.

## 4. Legacy sidecar taxonomy

The existing `DecisionOutcome` enum and sidecar schema remain unchanged. When
all six structure stages pass, the historical G9A.2 classifier records:

```text
decision_outcome = Outcome B
first_failed_stage = none
failed_stage_count = 0
g9a3_parser_contract_correction_eligible = false
```

That Outcome B is legacy G9A.2 diagnosis taxonomy, not a G9A.3 phase failure.
G9A.3 success is determined by the separate predicate below and does not require
sidecar Outcome A. Any zero-failure sidecar with another outcome or eligibility
value is a harness-contract inconsistency and protocol-integrity failure.

## 5. Fixed request

Each observation uses the same request:

| Property | Frozen value |
| --- | --- |
| Method | `GET` |
| Scheme | `https` |
| Host | `store.steampowered.com` |
| Target | `/app/1145360/` |
| Game / AppID | `Hades` / `1145360` |
| Query / body | None / none |
| User-Agent | Existing checked-in G9A.1 diagnostic User-Agent |
| Connect / read / overall timeout | `3` / `8` / `10` seconds |
| Decompressed body cap | `1,048,576` bytes |
| Environment trust | `trust_env=false` |
| Redirect following | `false` |
| Retries | `0` |
| Cookies / proxy / credentials | None / none / none |

The HTTPS port is implicit `443`. No fourth request, retry, replacement,
alternate endpoint, AppID, parameter, User-Agent, timeout, client, browser,
JavaScript, curl, proxy, cookie, login, credential, API key, bypass, or other
provider/site is authorized.

## 6. Frozen three-observation plan

Exactly three independent observation slots are pre-planned and use these frozen
execution IDs:

| Slot | Frozen execution ID |
| ---: | --- |
| 1 | `phase_6g_g9a_3_observation_1_v1-20260806T151749Z-abdc9d52` |
| 2 | `phase_6g_g9a_3_observation_2_v1-20260806T151749Z-bef05c84` |
| 3 | `phase_6g_g9a_3_observation_3_v1-20260806T151749Z-50f115fc` |

Each slot uses its distinct repository-external empty sidecar owner, the same
committed protocol SHA-256, the same committed corrected harness blob, and the
same fixed request. Slots execute sequentially in order `1 → 2 → 3`, with zero
concurrency. Each execute invocation start must be at least 30 seconds after the
previous invocation start. Outer orchestration targets at least 35 seconds,
using a monotonic timer for start-to-start control; adjacent sidecar
`started_at_utc` values must independently differ by at least 30 seconds.

A spacing violation is a protocol-integrity failure. The consumed slot is not
repeated, no replacement execution ID is created, remaining slots stop, and the
phase is Invalid.

## 7. Independent observations, not retries

The three slots are fixed before any live request. A successful or failed prior
slot does not add, remove, reorder, replace, or change another slot. A safely
complete source/structure failure is retained and later pre-planned slots still
run with identical parameters. A protocol, harness, sidecar, secret, retention,
spacing, or other evidence-integrity breach stops all remaining slots
immediately. Failed slots are never hidden or selectively discarded, and there
is no fourth request.

## 8. Sidecar, command, and retention authority

The sole permitted command owner is current-worktree `.venv` Python invoked as:

```text
-m tools.diagnostics.steam_store_html_structure_harness execute
--allow-live-request
--execution-authority-id <frozen slot ID>
--protocol-path <absolute committed protocol path>
--protocol-sha256 <exact committed protocol SHA-256>
--sidecar-path <absolute slot-owned sidecar path>
--forbidden-root <absolute registered worktree root, repeated for every worktree>
```

Each sidecar has the exact existing `ready → request_started → complete` state
machine, 14 top-level keys, 9 request-ledger keys, and 28 sanitized observation
keys. Every sidecar is stored only in its fresh repository-external owner and is
strictly parsed by checked-in `parse_sidecar_bytes` and `validate_sidecar`.

Raw body bytes and decoded source text remain process-local. No raw title,
description, URL, heading, HTML, header, cookie, IP/TLS detail, credential,
environment value, exception, stack trace, or machine-private path may enter a
sidecar or repository file. Final sanitized facts and sidecar SHA-256 values are
cross-checked into the result; the checked-in cleanup helper then deletes each
exact sidecar, possible owned temp file, and empty owner. Verification roots and
the slice root are also deleted after their exact location is revalidated.

## 9. Successful-observation predicate

A slot is successful only when all of the following hold:

```text
state == complete
request_count == 1
attempted_count == 1
response_received == true
http_status == 200
redirect_observed == false
normalized_mime == text/html
byte_count is non-null
body_sha256 is valid
failure_category is null
first_failed_stage == none
failed_stage_count == 0
html_language_stage_passed == true
identity_binding_stage_passed == true
visible_title_stage_passed == true
short_description_stage_passed == true
about_container_stage_passed == true
about_heading_stage_passed == true
apphub_app_name_container_count in {1, 2}
apphub_app_name_nonempty_count == apphub_app_name_container_count
apphub_app_name_exact_hades_count == apphub_app_name_container_count
decision_outcome == Outcome B
g9a3_parser_contract_correction_eligible == false
```

The final two values are the required legacy sidecar semantics and do not make a
successful G9A.3 observation a phase Hold.

## 10. Deterministic phase outcome

**Pass — duplicate-equivalent visible-title contract accepted for the fixed
Hades page under three bounded observations** applies only when all three slots
execute in order and independently satisfy the successful-observation predicate,
with exactly three distinct execution IDs, exactly three complete valid
sidecars, adjacent start deltas of at least 30 seconds, exactly three provider
requests, no retry, and no fourth request.

**Hold — three-observation fixed-page acceptance not satisfied** applies when
all executed sidecars and protocol evidence are safe and complete, but any slot
has an HTTP, source, locale, identity, title, or other structure failure or
otherwise misses the success predicate. A source/structure failure does not
cancel later pre-planned slots.

**Invalid — protocol or evidence integrity breach** applies upon any
protocol/harness/test hash mismatch, post-freeze code change, missing/corrupt or
incomplete sidecar, execution-ID or protocol-SHA mismatch, extra request, retry,
spacing violation, redirect follow, unapproved proxy/credential/browser use,
raw retention, secret/private-path leak, result mismatch, cleanup failure, or
other integrity breach. Remaining slots stop immediately and no slot is redone.

## 11. Interpretation, G9B, and terms

A Pass proves only narrow technical stability of the corrected logical-title
contract for the fixed Hades page across these three bounded low-frequency
observations. It proves no multi-game or provider-wide reliability, permission,
automation/reuse right, production readiness, product adequacy, or source-adapter
readiness. No percentage or provider-wide rate is derived.

Under Pass, Hold, or Invalid, G9B remains unapproved, automation/reuse terms
remain unresolved, the Steam HTML automatic method receives no product-runtime
integration, and no production source adapter is approved.

## 12. Verification, freeze, and preserved boundaries

Before any live request, the corrected harness and owning tests must pass the
focused suite, Ruff format and lint, repository-wide strict mypy over
`src tests tools`, clean full pytest, hostile-synthetic full pytest, exact route
and schema gates, standalone offline self-check, static ownership/privacy audit,
encoding/EOL checks, cached/worktree diff checks, and exact three-path staged
scope. The corrected harness, tests, and this protocol then become one immutable
material commit with baseline `021791b4dd5fb1a4c313b233a2fb09c51eb68cda` as
sole parent. They may not be amended, rebased, or changed after freeze.

The application remains at exactly sixteen FastAPI method/path operations. G4
remains the sole selected-game automatic-report source and exact-ID IGDB source
with singular `research_source`. `automatic_research_report_v1`,
`general_game_report_v1`, current-analysis `3c.3`, one extraction plus one
primary-fact selection, `store=False`, and zero model retry/fallback/repair or
third call remain unchanged.

This slice adds no production runtime, API, public schema, frontend, accepted
evidence, report generation, automatic-report history, refinement, persistence,
Project Records, second source, or other-site authority. SteamDB remains
manual-reference / permission-only. No pull request, tag, or GitHub Release is
part of this protocol.
