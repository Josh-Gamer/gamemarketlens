# Phase 6G-G9A.2.2.1 — Pre-Staged Protocol Static-Gate Correction and One-Time Steam Store Replay Protocol

## 1. Classification

Phase 6G-G9A.2.2.1 is `diagnostic-only / single-operator /
one-live-request / checked-in-harness execution / pre-staged protocol correction /
zero code change / zero runtime integration / one-time terminal replay`.

This slice may create only this frozen protocol, one sanitized result, the
minimum source-intake planning-index update, and the separately bounded compact
status correction. It changes no harness, test, dependency, application code,
product operation, schema, frontend, evidence, report, history, refinement, or
persistence contract.

## 2. Explicit override authority

The previous Phase 6G-G9A.2.2 attempt remained uncommitted and **Invalid**. Its
sidecar observations are invalid-attempt-only. Its no-further-replacement rule
remains part of the historical record; the user's new instruction replaces that
rule only for one new fixed GET under this protocol. It implies no further
replacement.

The old G9A.2.2 worktree remains untouched. No prior observation, protocol,
result, sidecar value, staged file, or index edit is reused, copied, aggregated,
or treated as an input, sample, trend, reliability signal, or parser-eligibility
signal in this replay.

The frozen execution ID generated once before protocol freeze is
`phase_6g_g9a_2_2_1_one_time_replay_v1-20260806T141829Z-3dda5a09`.

## 3. Repository and harness authority

| Field | Frozen value |
| --- | --- |
| Baseline SHA | `2966a2694ca4e24700620fb057194b70738703cf` |
| Baseline title | `docs: record Phase 6G-G9A.2.1 push status` |
| Baseline tree | `b2f6cf54cb0a08c0838a82233a0c359019e266c3` |
| Baseline sole parent | `fe3b29cd9bdae954ae9850621a64b52039f2f69f` |
| Harness material commit | `fe3b29cd9bdae954ae9850621a64b52039f2f69f` |
| Harness path | `tools/diagnostics/steam_store_html_structure_harness.py` |
| Harness blob | `d6c39b83d15dcc5354bb986f6ed531b753c02274` |

The following paths are immutable throughout preparation, execution,
formalization, and delivery:

- `tools/__init__.py`;
- `tools/diagnostics/__init__.py`;
- `tools/diagnostics/steam_store_html_structure_harness.py`;
- `tests/unit/test_steam_store_html_structure_harness.py`;
- `pyproject.toml`; and
- `conftest.py`.

The checked-in harness remains non-production tooling, excluded from the Hatch
wheel, with no production import edge.

## 4. Protocol-preparation correction

The previous attempt's protocol did not pass the final staged gate before its
request. A post-request cached diff then exposed an EOF blank-line defect. This
slice corrects only that protocol-preparation order:

1. create the protocol before any request;
2. stage the protocol by itself;
3. pass both cached and worktree diff checks plus byte/newline gates;
4. prove the staged blob and worktree bytes are identical;
5. create the protocol-only local freeze commit; and
6. make no post-request amendment, rebase, recreation, replacement, newline
   change, or metadata change to that commit.

This is not a parser, selector, harness, source, transport, or product-runtime
correction.

## 5. Fixed request

| Property | Frozen value |
| --- | --- |
| Method | `GET` |
| Scheme | `https` |
| Host | `store.steampowered.com` |
| Target | `/app/1145360/` |
| Game / AppID | `Hades` / `1145360` |
| Query / body | None / none |
| Maximum attempts | `1` |
| Connect / read / overall timeout | `3` / `8` / `10` seconds |
| Decompressed body cap | `1,048,576` bytes |
| Environment trust | `trust_env=false` |
| Redirect following | `false` |
| Retries | `0` |
| Cookies / proxy / credentials | None / none / none |
| User-Agent | Fixed checked-in G9A.1 diagnostic User-Agent |

The request has implicit port `443`. No alternate endpoint, AppID, header plan,
HTTP client, redirect, retry, fallback, browser, JavaScript, credential, login,
cookie, proxy, generic fetcher, crawler, or other provider/site is allowed.

## 6. Execute command

The sole permitted live invocation is current-worktree `.venv` Python with:

```text
-m tools.diagnostics.steam_store_html_structure_harness execute
--allow-live-request
--execution-authority-id phase_6g_g9a_2_2_1_one_time_replay_v1-20260806T141829Z-3dda5a09
--protocol-path <absolute committed protocol path>
--protocol-sha256 <exact committed protocol SHA-256>
--sidecar-path <absolute external empty-owner sidecar path>
--forbidden-root <absolute registered worktree root, repeated for every root>
```

Every required flag is supplied exactly once except `--forbidden-root`, which is
supplied once for every worktree root registered at execution time. Calling
`run_diagnostic` directly or using another script, client, interpreter, or
environment is forbidden.

## 7. Sidecar

The authoritative sidecar lifecycle is exact `ready` → `request_started` →
`complete`; stdout is secondary. Raw data is forbidden. The earlier of execute
command invocation or publication of `request_started` permanently consumes the
only request budget.

A complete, strictly validated sidecar may express Outcome A, B, or C. A missing,
corrupt, incomplete, or unsafe sidecar means **Outcome C — One-time replay
invalid or environment-blocked**. There is no rerun under any sidecar state or
outcome.

## 8. Outcome contract

### Outcome A — Single bounded structural mismatch identified

Outcome A requires the existing harness contract to identify exactly one valid
bounded parser mismatch. It makes Phase 6G-G9A.3 separately eligible only; it
does not approve G9A.3. Phase 6G-G9B remains unapproved.

### Outcome B — No safely correctable single mismatch established

Outcome B establishes no single safe correction. The Steam HTML method remains
**Hold**, Phase 6G-G9A.3 is not eligible, and Phase 6G-G9B remains unapproved.

### Outcome C — One-time replay invalid or environment-blocked

Outcome C establishes no source conclusion. No further replacement is allowed,
Phase 6G-G9A.3 is not eligible, Phase 6G-G9B remains unapproved, and any future
work requires a separately approved product-direction review.

Once the execute command is invoked, this replay is terminal under every outcome:
there is no further replacement, request, retry, rerun, alternate method, or new
replacement phase.

## 9. Terms boundary

Under every outcome, automation and reuse terms remain unresolved. A technical
response is not a permission claim, production-readiness result, multi-game
reliability result, product-adequacy result, or source-adapter approval.

## 10. Retention and preserved boundaries

Raw body bytes and decoded source text remain process-local only. No raw body,
source text, response/request URL value, header, cookie, IP/TLS detail,
credential, environment value, exception text, stack trace, or machine-private
path may enter the sidecar or repository. The sanitized sidecar is temporary and
must be deleted with its exact owned temporary root after strict result
cross-check.

The application remains at exactly sixteen FastAPI method/path operations. G4
remains the sole selected-game automatic-report source.
`automatic_research_report_v1`, `general_game_report_v1`, and current-analysis
`3c.3` remain unchanged. This slice adds no accepted evidence, report generation,
automatic-report history, refinement, persistence, API/schema/frontend change,
generic Steam runtime, other-site authority, or second automatic-report source.
SteamDB remains manual-reference / permission-only.
