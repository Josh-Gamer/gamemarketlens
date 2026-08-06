# Phase 6G-G9A.2.1 — Steam Store Diagnostic Harness Integrity Correction and Replacement Eligibility Decision

## 1. Classification and authority

Phase 6G-G9A.2.1 is `tooling-only / offline-only / zero-live-provider-request /
non-production diagnostic harness / bounded code-and-tests /
replacement-eligibility decision / zero product runtime integration`.

The repository baseline is GitHub pushed `main` commit
`8151499735d6bddfe3bf1d4794900d75fec7f268` (`docs: record Phase
6G-G9A.2 push status`), tree `7d4c2951fbd2cbf4cd2b922dd45299a766f7a509`,
with sole parent `c54f450d4aad2d4616b60430a17a0396a9aee130`.

This slice made zero Steam, Steam Web API, SteamDB, other-site, DNS, or public
network requests. Phase 6G-G9A.2 remains **Outcome C — Diagnostic invalid or
environment-blocked**, execution status **Invalid**. Its HTTP `200` observation,
missing complete bounded byte count and hash, `protocol_internal_failure`, and
not-evaluated structure stages are unchanged and receive no retroactive
reinterpretation.

## 2. Problem

The earlier one-shot stdin runners repeatedly failed their harness-integrity
contract. G9A.2 received HTTP `200` / `text/html` with no redirect but failed
before bounded body completion and every structure stage. No Steam-side
structure conclusion exists. The demonstrated blocker was diagnostic-harness
integrity, not a proven current Steam structure mismatch.

## 3. Selected supported strategy

The accepted harness uses only supported public interfaces from the declared
dependencies:

- `asyncio.timeout()` owns the complete request, response-header, and streamed
  body lifecycle under the 10-second overall deadline;
- HTTPX `AsyncClient`, `AsyncHTTPTransport(retries=0)`, public response streaming,
  and explicit response/client close own transport and bounded reads;
- `trust_env=False`, zero retries, and disabled redirect following prevent
  ambient proxy and implicit follow-up behavior;
- injected `AsyncBaseTransport` and synthetic byte streams own every offline test
  and self-check; and
- no private socket, response, connection-pool, or transport implementation
  surface is used.

The implementation is checked-in tools-only code. It does not become a product
source adapter or reusable URL downloader.

## 4. Fixed request contract

The future diagnostic execution contract is immutable: one `GET` over HTTPS with
implicit port `443` to exact host `store.steampowered.com` and exact target
`/app/1145360/`, no query or body, fixed game `Hades`, fixed AppID `1145360`, and
the frozen G9A.1 diagnostic User-Agent. Explicit headers remain `Accept:
text/html`, `Accept-Encoding: identity`, `Accept-Language: en-US,en;q=0.9`, and
`Connection: close`.

Limits remain 3 seconds connect, 8 seconds read, 10 seconds overall, and
1,048,576 bytes. Redirects, retries, proxies, cookies, login, credentials,
authentication, arbitrary headers, alternate hosts, alternate AppIDs, URL
arguments, and follow-up resources remain prohibited. This slice did not execute
that live request.

## 5. Harness and test ownership

The accepted implementation is owned only by:

- `tools/__init__.py`;
- `tools/diagnostics/__init__.py`;
- `tools/diagnostics/steam_store_html_structure_harness.py`; and
- `tests/unit/test_steam_store_html_structure_harness.py`.

The two package initializers and harness identify the code as non-production
diagnostic tooling with no import-time network behavior. The Hatch wheel target
remains exactly `src/game_market_intel`; `tools` is excluded. No file under
`src/game_market_intel`, FastAPI, product CLI, Streamlit, or React imports this
module.

## 6. Sidecar and retention

The strict sidecar lifecycle is exact `ready` → `request_started` → `complete`.
`ready` has request count zero. `request_started` is atomically published with
`request_count=1` and `attempted_count=1` immediately before the sole transport
invocation. Every bounded post-start result publishes `complete` while preserving
that exactly-one ledger.

Publication uses a same-directory owned temporary file, UTF-8 without BOM,
deterministic JSON, flush, supported `fsync`, `os.replace`, exact byte read-back,
strict duplicate/extra-key rejection, and SHA-256. Cleanup helpers delete only
the exact sidecar, exact owned temporary file, and exact empty slice-owned root;
they refuse unrelated content, paths outside the owner, and reparse ambiguity.

Raw body, decoded source text, title/description/About/heading text, URL values,
headers, cookies, IP/TLS details, exception text, stack traces, environment
values, credentials, and private paths never enter the sidecar or repository.
Body bytes and decoded text remain process-local only and are not written to
disk.

## 7. Verification

- Focused harness gate: **115 passed**.
- Ruff format: **197 files already formatted**.
- Ruff lint: **passed**.
- Strict mypy over `src tests tools`: **131 source files passed**.
- Clean full pytest: **1112 passed**, with the one existing Starlette/httpx
  deprecation warning.
- Hostile-synthetic full pytest: **1112 passed**, with the same one existing
  warning and process-local fake provider, credential, and proxy values.
- Exact route/public-schema/offline identity gate: **11 passed**, including four
  exact sixteen-operation inventories.
- Offline CLI self-check: passed once with one synthetic request, zero provider
  requests, zero real-transport constructions, and zero remaining artifacts.
- Import ownership, wheel exclusion, public-interface static audit, one-send-site,
  timeout, streaming, connection-close, incomplete-read, parser parity, sidecar
  state/failure injection, cleanup, and sanitization gates passed.
- The pytest offline network guard did not trigger. No live provider client or
  real transport was constructed.
- Each harness-owned sidecar and temporary owner was deleted. The exact
  delivery-owned external verification root is deleted and its absence verified
  before staging.

Frontend typecheck, Vitest, frontend build, browser, responsive, real Chrome
`200%`, download, native Save As, FastAPI product smoke, Streamlit product smoke,
and product CLI smoke were omitted—not passed because this slice changes only
non-production Python tooling, its offline tests, and Markdown.

## 8. Final decision

**Outcome 1 — Diagnostic harness integrity contract accepted**

Phase 6G-G9A.2.1 is **Pass — diagnostic harness integrity contract accepted**.
The complete offline integrity contract is implementable with the current
declared dependencies and supported public HTTPX/asyncio interfaces. This is
harness acceptance only; it is not Steam HTML technical acceptance, parser
correction, source reliability, reuse/terms resolution, or product runtime
acceptance.

## 9. Future eligibility

Phase 6G-G9A.2.2 becomes **eligible for separate approval only**. This document
does not approve or authorize its execution or any live request. Phase 6G-G9A.3
remains **not eligible**, because G9A.2 still contains no valid structure-stage
observation. Phase 6G-G9B remains **unapproved**.

## 10. Preserved boundaries

The application remains at exactly sixteen FastAPI method/path operations. G4
remains the sole selected-game automatic-report source and the one exact-ID IGDB
source with singular `research_source`. `automatic_research_report_v1`,
`general_game_report_v1`, and current-analysis `3c.3` remain unchanged, as do one
extraction plus one primary-fact selection, `store=False`, and zero model retry,
fallback, repair, or third call.

This slice adds no product runtime, source adapter, generic Steam runtime, API,
schema, frontend, accepted evidence, report, automatic-report history,
refinement, persistence, provider expansion, or second source. SteamDB remains
manual-reference / permission-only. Every other site remains separately gated.
