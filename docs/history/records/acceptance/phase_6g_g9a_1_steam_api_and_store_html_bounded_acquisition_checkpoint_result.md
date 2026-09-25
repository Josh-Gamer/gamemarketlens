# Phase 6G-G9A.1 — Steam API and Store-HTML Bounded Acquisition Checkpoint Result

## 1. Final classification

**Partial**

The final, recordable user-authorized recovery execution completed one bounded
request per fixed path. The API request received HTTP `200` and passed its strict
projection. The Store HTML request received HTTP `200` and completed its bounded
body read, but its frozen strict parser returned `source_structure_changed` before
an identity-and-product-text projection could be published.

The first repository-task execution remains separately recorded as **Invalid**:
both responses reached HTTP `200`, but a runner defect produced
`protocol_internal_failure` before either bounded body read. A first corrected
execution then ran under explicit retry approval, but the orchestration layer did
not retain its sanitized stdout; it supplies no source conclusion. Neither earlier
execution is aggregated with the final recovery execution as sampling, trend,
success rate, provider reliability, or product evidence.

## 2. Authority

| Field | Recorded value |
| --- | --- |
| GitHub baseline SHA | `67e0cdfc0a02fc7de7641c33db98f38e45f8102e` |
| Baseline title | `docs: close Phase 6G-G8A.1 verification` |
| Baseline tree | `42ebe000e7887e3751da781b8cc05b8ecdaa2f68` |
| Baseline sole parent | `ef4ac0e15d44fbad629bf68969a2aeaeea900016` |
| Protocol | [Frozen G9A.1 protocol](../../../contracts/sources/phase_6g_g9a_1_steam_api_and_store_html_bounded_acquisition_checkpoint_protocol.md) |
| Protocol SHA-256 | `ff6416fe96034ed314eb2a64662dcbf1ba1a550dc5a5b7d8a9f7f5c3b94a898a` |
| Original execution namespace | `phase_6g_g9a_1_environment_capable_replacement_v1` |
| Original execution ID | `phase_6g_g9a_1_environment_capable_replacement_v1-20260806T053127Z` |
| First corrected namespace | `phase_6g_g9a_1_user_authorized_corrected_execution_v1` |
| First correction supplement SHA-256 | `71c7c99aa000b1e041c270416a96cdafa21a522ccb10228042555ade74c9a8ca` |
| First correction supplement size / freeze UTC | 1,161 bytes / `2026-08-06T05:34:47.0023784Z` |
| Recovery supplement SHA-256 | `3cf2ad3f19a1abf401c370bf46fc7d985763b39c26aae3d3a20b9fd2ee5e877c` |
| Recovery supplement size / freeze UTC | 1,258 bytes / `2026-08-06T05:39:32.4329777Z` |
| Final execution namespace | `phase_6g_g9a_1_user_authorized_result_recovery_v2` |
| Final execution ID | `phase_6g_g9a_1_user_authorized_result_recovery_v2-20260806T054125Z` |
| Fixed game / AppID | `Hades` / `1145360` |
| Original UTC window | `2026-08-06T05:31:27.636Z` to `2026-08-06T05:31:30.561Z` |
| Final UTC window | `2026-08-06T05:41:25.184Z` to `2026-08-06T05:41:28.266Z` |
| Environment class | `local_single_operator_environment_capable_replacement` |
| Original request attempts | 2 total; one A and one B |
| First corrected attempts | 2 total; stdout not retained, no projected conclusion |
| Final recovery attempts | 2 total; one A and one B |

The protocol file remained exact after every execution at the recorded SHA-256.
The user explicitly approved repeat attempts after the initial internal failure.
Two process-local corrective supplements bounded those extra executions without
editing the frozen protocol. The final classification applies only to the final
recordable two-request execution.

## 3. Execution chronology and separation

The earlier conversation attempt was blocked by its execution environment before
either path received an HTTP response. It produced no HTTP or source conclusion
and remains historical context only.

The initial repository-task execution then made exactly two requests. Both
received HTTP `200`, expected normalized MIME, and no redirect, but the runner
looked only at `HTTPSConnection.sock` after `getresponse()`. With the frozen
`Connection: close` header, Python may detach that attribute while the
`HTTPResponse` owns the readable socket. The runner therefore raised an internal
error before reading either body. This local socket-ownership defect—not Steam
response content—caused the two `protocol_internal_failure` results.

After the user explicitly approved repeat attempts, the correction permitted the
runner to use the response-owned socket, retained the same remaining read
deadline, and changed no request, source, parser, cap, projection, security, or
retention rule. One corrected execution ran, but its sanitized stdout was lost at
the orchestration boundary. It is recorded only as an unreportable corrective
execution and supplies no provider observation.

The user-approved recovery execution repeated exactly A then B once. It produced
the sanitized ledger below. No execution is combined with another as repeated
sampling, reliability evidence, success rate, or trend.

## 4. Exact request ledgers

### Initial Invalid execution

| Request | Attempted count | Response received | HTTP status | Redirect observed | MIME | Complete byte count | Body SHA-256 | Result category |
| --- | ---: | --- | ---: | --- | --- | ---: | --- | --- |
| A — Steam Web API player count | 1 | Yes | 200 | No | `application/json` | Not recorded | Not recorded | `protocol_internal_failure` |
| B — Steam Store AppID page | 1 | Yes | 200 | No | `text/html` | Not recorded | Not recorded | `protocol_internal_failure` |

Total Steam request attempts: **2**. Request A was attempted before Request B.
There was no third request, retry, redirect follow, alternate endpoint, alternate
AppID, search, detail follow-up, or fallback.

### Final recordable recovery execution

| Request | Attempted count | Response received | HTTP status | Redirect observed | MIME | Complete byte count | Body SHA-256 | Result category |
| --- | ---: | --- | ---: | --- | --- | ---: | --- | --- |
| A — Steam Web API player count | 1 | Yes | 200 | No | `application/json` | 45 | `ea3d40dd9413c21621560b68ddde09bf202be8e8d2507db7afd1bc8544e3692b` | None; strict projection succeeded |
| B — Steam Store AppID page | 1 | Yes | 200 | No | `text/html` | 172,331 | `aef66f9d740982fdeed02a01db8f9ac3dc7e404b4748d0758192ba98b3f9aacc` | `source_structure_changed` |

The final execution made **2** Steam request attempts, A before B. Across the
initial, unreportable corrected, and final recovery executions, this repository
task made **6** attempts total—three A and three B—only because the user
explicitly approved repetition after the runner failure and then approved
continuation when the first corrected stdout could not be recovered. The earlier
conversation environment-blocked attempts remain outside that task total. There
was no within-execution retry, redirect follow, alternate endpoint, alternate
AppID, search, detail follow-up, or fallback.

## 5. API result

In the final execution, Request A received HTTP `200`, normalized MIME
`application/json`, and no redirect at `2026-08-06T05:41:26.225Z`. The complete
bounded body was 45 bytes with SHA-256
`ea3d40dd9413c21621560b68ddde09bf202be8e8d2507db7afd1bc8544e3692b`.
Strict validation projected:

- `response.player_count`: `2784`;
- optional numeric `response.result`: `1`; and
- no typed failure category.

No raw JSON or other JSON field was saved, printed, or committed. This establishes
only single-case technical field feasibility at the recorded retrieval instant.
The player count remains a volatile time-point signal, not accepted evidence, a
durable market metric, official product description, source quality conclusion,
or provider-wide reliability evidence.

## 6. Store HTML result

In the final execution, Request B received HTTP `200`, normalized MIME
`text/html`, and no redirect at `2026-08-06T05:41:27.715Z`. The complete bounded
body was 172,331 bytes with SHA-256
`aef66f9d740982fdeed02a01db8f9ac3dc7e404b4748d0758192ba98b3f9aacc`.

The frozen parser then returned `source_structure_changed`. Because strict HTML
projection is atomic, no AppID binding, language, visible-title match, short-
description counts, About-text counts, truncation/limitation counts, or canonical
projection hash is published from that failed projection. The failure is a
single-page technical-contract observation, not a provider-wide rejection and
not evidence that the page lacks product copy.

No text excerpt, raw HTML, complete short description, complete About text,
header, source snapshot, or canonical projection is included. HTTP receipt and a
completed body hash do not resolve terms or reuse authority and do not establish
product-copy projection feasibility.

## 7. Protocol integrity

| Control | Recorded result |
| --- | --- |
| Final execution requests | Exactly A then B, one attempt each; total 2 |
| Task request history | Initial 2, unreportable corrected 2, final recovery 2; total 6 under explicit repeat approval |
| Redirects | None observed; none followed |
| Within-execution retry / fallback / pagination | None |
| Cookies / login / authentication | None |
| Credentials / API key / `.env` | None read or used |
| Proxy | Eight ambient proxy-variable names removed in process without value output; direct `http.client.HTTPSConnection` used |
| Browser / JavaScript | None |
| WAF, CAPTCHA, age-gate, region, or technical-control bypass | None |
| Alternate host, endpoint, AppID, search, or detail request | None |
| Body retention | No body, projection, cache, or temp file written; only permitted complete-body counts and hashes retained |
| Repository artifact boundary | Sanitized protocol/result/planning metadata only |
| Protocol after SHA-256 freeze | Unchanged; exact hash still matches |
| Repeat authority | Explicit user approval; two bounded corrective supplements, no frozen-protocol edit |
| Runner correction | Response-owned socket fallback plus remaining-deadline enforcement only |

Each program was passed through standard input to the exact worktree-local
interpreter. No `.py` file was created. The final execution emitted only the
sanitized projection ledger—no stack trace, environment, credential, header
collection, cookie, IP address, raw body, product text, or complete canonical
projection. No console preview content is reproduced in this repository result.

## 8. Product interpretation

The observations support only these bounded distinctions:

- **API technical observation:** one final HTTP `200` with expected normalized
  JSON MIME completed strict projection, including the time-point player count
  recorded above. This is technical field feasibility only.
- **HTML transport observation:** one HTTP `200` with expected normalized HTML
  MIME completed the bounded body read. The frozen structure contract then
  failed, so strict identity and product-text projection feasibility was not
  established.
- **Terms and reuse authority:** unresolved and unchanged. Technical response
  receipt is not permission.
- **Product adequacy:** not evaluated. No source projection or report was
  produced.
- **Provider-wide reliability:** no conclusion; this is one fixed object and the
  executions are corrective attempts, not a sample.
- **Production readiness:** not established and not approved.

The initial internal failure is not a Steam/provider rejection. The final
`source_structure_changed` result is also not a product-quality or provider-wide
conclusion. None of these observations becomes accepted report evidence.

## 9. G9B status

**G9B remains unapproved.**

The HTML strict projection did not succeed, so G9B is **not technically eligible
on this evidence**. The final `Partial` result does not authorize a contract
decision, implementation, source adapter, production Steam API path, Steam HTML
runtime, public API/schema/frontend migration, or two-source publication.

## 10. Preserved boundaries

This checkpoint preserves:

- exactly sixteen FastAPI method/path operations;
- unchanged `automatic_research_report_v1` and `general_game_report_v1`;
- unchanged current-analysis schema `3c.3`;
- unchanged G4 exact-ID IGDB request, singular `research_source`, one-source
  current-response profile report, and G7 presentation shell;
- one extraction plus one primary-fact selection, `store=False`, and zero retry,
  fallback, repair, or third model call;
- no runtime code, backend operation, public schema, frontend, source adapter,
  accepted-evidence expansion, report generation, history, refinement, or
  persistence; and
- G5 withdrawn/unexecuted, G6 planning authority, and G9B unapproved.

No automatic research report, Source Record, fact, claim, citation, section,
download, Project Record, or history item was generated.

## 11. Cleanup and retention

All diagnostic processes exited. Raw response variables and process-local source
state were discarded at process exit. No body, product-text projection,
diagnostic script, temp body, cache, or console preview was written to a file. No
repository source payload exists. The only retained source-derived values are the
sanitized, protocol-allowed body metadata and API projection fields in this
result.

No secret, credential, API key, `.env`, provider dashboard, browser, browser
storage, Project Record, automatic-report history, or persistent source snapshot
was used or retained. Repository retention is limited to the sanitized planning,
protocol, result, and index authority metadata approved for this slice.
